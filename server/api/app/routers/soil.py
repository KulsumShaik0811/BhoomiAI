from typing import Annotated

import base64

import cv2
import numpy as np
from pydantic import ValidationError

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, UPLOAD_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import SoilImage, SoilTest, User
from ..schemas import AnalysisOut, FertilizerPlanIn, SoilImageOut, SoilTestIn, SoilTestOut
from ..services.image_processing import (
    InvalidImage,
    decode_and_validate,
    delete_files,
    image_path,
    normalise_lighting,
    process_upload,
    resize_max_side,
)
from ..services.ml_predict import get_engine, reload_models
from ..services.consistency import check as check_consistency
from ..services.fertilizer_plan import plan as fertilizer_plan
from ..services.report import build_report_pdf
from ..services.weather import WeatherError, fetch_climate
from ..services.soil_analysis import analyse

router = APIRouter(prefix="/soil", tags=["soil"])


# ---------- lab values ----------
@router.post("/tests", response_model=SoilTestOut, status_code=status.HTTP_201_CREATED)
def create_test(
    body: SoilTestIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    test = SoilTest(user_id=user.id, **body.model_dump())
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


@router.get("/tests", response_model=list[SoilTestOut])
def list_tests(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = (
        select(SoilTest)
        .where(SoilTest.user_id == user.id)
        .order_by(SoilTest.created_at.desc(), SoilTest.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return db.scalars(stmt).all()


@router.get("/tests/{test_id}", response_model=SoilTestOut)
def get_test(
    test_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    test = db.scalar(select(SoilTest).where(SoilTest.id == test_id, SoilTest.user_id == user.id))
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Soil test not found")
    return test


@router.get("/tests/{test_id}/analysis", response_model=AnalysisOut)
def get_analysis(
    test_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Rule-based nutrient ratings, health score and advice for one saved soil test."""
    test = db.scalar(select(SoilTest).where(SoilTest.id == test_id, SoilTest.user_id == user.id))
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Soil test not found")
    result = analyse(
        nitrogen=test.nitrogen,
        phosphorus=test.phosphorus,
        potassium=test.potassium,
        ph=test.ph,
        organic_matter=test.organic_matter,
        moisture=test.moisture,
    )
    return {"test_id": test.id, "field_name": test.field_name, **result}


# ---------- machine-learning predictions ----------
@router.get("/ml/status")
def ml_status(user: User = Depends(get_current_user)):
    """Which ML models are trained and loadable."""
    engine, error = get_engine()
    if engine is None:
        return {"available": False, "reason": error}
    return {"available": True, "models": engine.status()}


@router.post("/ml/reload")
def ml_reload(user: User = Depends(get_current_user)):
    """Reload models from disk after training, without restarting the server."""
    reload_models()
    return ml_status(user)


@router.get("/tests/{test_id}/predict")
def predict(
    test_id: int,
    crop: str | None = Query(None, max_length=50, description="Crop to get a fertilizer recommendation for"),
    image_id: int | None = Query(None, description="Photo to use; defaults to the latest photo saved with this test"),
    temperature: float | None = Query(None, ge=-10, le=60),
    humidity: float | None = Query(None, ge=0, le=100),
    rainfall: float | None = Query(None, ge=0, le=6000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Crop and fertilizer recommendations that merge the lab values with the soil photo."""
    test = db.scalar(select(SoilTest).where(SoilTest.id == test_id, SoilTest.user_id == user.id))
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Soil test not found")

    stmt = select(SoilImage).where(SoilImage.user_id == user.id)
    if image_id is not None:
        stmt = stmt.where(SoilImage.id == image_id)
    else:
        stmt = stmt.where(SoilImage.soil_test_id == test.id).order_by(SoilImage.created_at.desc(), SoilImage.id.desc())
    image = db.scalars(stmt.limit(1)).first()
    if image_id is not None and image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")

    engine, error = get_engine()
    if engine is None:
        return {"available": False, "reason": error, "test_id": test.id}

    image_bgr = None
    if image is not None:
        path = image_path(UPLOAD_DIR, "processed", image.processed_file)
        if path.is_file():
            image_bgr = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)

    lab = {
        "nitrogen": test.nitrogen, "phosphorus": test.phosphorus, "potassium": test.potassium,
        "ph": test.ph, "organic_matter": test.organic_matter, "moisture": test.moisture,
    }
    extras = {"temperature": temperature, "humidity": humidity, "rainfall": rainfall}
    result = engine.predict_all(lab, image_bgr=image_bgr, crop=crop, extras=extras)
    fert = result.get("fertilizer") or {}
    if fert.get("available"):
        result["consistency"] = check_consistency(analyse(**lab)["ratings"], fert["top"])
    return {"available": True, "test_id": test.id, "image_id": image.id if image else None, **result}


# ---------- analyse without saving, and PDF reports ----------
def _read_upload(file: UploadFile) -> bytes:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Image too large (max {MAX_UPLOAD_MB} MB)")
    return data


def _preview_inputs(data: bytes, form: dict) -> tuple[SoilTestIn, np.ndarray]:
    """Validate the lab values and the photo of an unsaved analysis. Nothing is written to disk."""
    try:
        lab = SoilTestIn(**form)
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "; ".join(e["msg"] for e in exc.errors()))
    try:
        processed = normalise_lighting(resize_max_side(decode_and_validate(data)))
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return lab, processed


def _weather(temperature, humidity, rainfall) -> dict:
    return {"temperature": temperature, "humidity": humidity, "rainfall": rainfall}


@router.post("/fertilizer-plan")
def fertilizer_plan_for(body: FertilizerPlanIn, user: User = Depends(get_current_user)):
    """Kg, bags and rupee cost of urea, DAP and MOP for a crop and field area. Nothing is saved."""
    ratings = analyse(**body.model_dump(include={"nitrogen", "phosphorus", "potassium", "ph", "organic_matter", "moisture"}))["ratings"]
    levels = {r["key"]: r["level"] for r in ratings if r["key"] in ("nitrogen", "phosphorus", "potassium")}
    prices = {"urea": body.urea_price, "dap": body.dap_price, "mop": body.mop_price}
    return fertilizer_plan(body.crop, levels, body.area_acres, prices)


@router.get("/weather")
def local_weather(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    user: User = Depends(get_current_user),
):
    """Recent local weather (temperature, humidity, monthly rainfall) for the crop model. Nothing is stored."""
    try:
        return fetch_climate(lat, lon)
    except WeatherError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc))


def _lab_dict(t) -> dict:
    return {
        "nitrogen": t.nitrogen, "phosphorus": t.phosphorus, "potassium": t.potassium,
        "ph": t.ph, "organic_matter": t.organic_matter, "moisture": t.moisture,
    }


def _predict_for(lab: dict, image_bgr, crop: str | None, extras: dict | None = None,
                 explain: bool = False, ratings: list[dict] | None = None) -> dict:
    engine, error = get_engine()
    if engine is None:
        return {"available": False, "reason": error}
    result = engine.predict_all(lab, image_bgr=image_bgr, crop=crop, extras=extras or {}, explain=explain)
    fert = result.get("fertilizer") or {}
    if ratings and fert.get("available"):
        result["consistency"] = check_consistency(ratings, fert["top"])
    return {"available": True, **result}


def _heatmap_jpeg(prediction: dict) -> bytes | None:
    """The Grad-CAM picture from a prediction, as JPEG bytes (for the PDF)."""
    heat = (prediction or {}).get("heatmap") or {}
    url = heat.get("image") if heat.get("available") else None
    if not url or "," not in url:
        return None
    try:
        return base64.b64decode(url.split(",", 1)[1])
    except ValueError:
        return None


def _jpeg(img: np.ndarray | None) -> bytes | None:
    if img is None:
        return None
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes() if ok else None


def _pdf_response(pdf: bytes, name: str) -> Response:
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/analyze")
def analyze_unsaved(
    file: Annotated[UploadFile, File(description="JPEG or PNG soil photo")],
    nitrogen: Annotated[float, Form()],
    phosphorus: Annotated[float, Form()],
    potassium: Annotated[float, Form()],
    ph: Annotated[float, Form()],
    organic_matter: Annotated[float, Form()],
    moisture: Annotated[float, Form()],
    field_name: Annotated[str | None, Form(max_length=100)] = None,
    crop: Annotated[str | None, Form(max_length=50)] = None,
    temperature: Annotated[float | None, Form(ge=-10, le=60)] = None,
    humidity: Annotated[float | None, Form(ge=0, le=100)] = None,
    rainfall: Annotated[float | None, Form(ge=0, le=6000)] = None,
    explain: Annotated[bool, Form(description="Include the Grad-CAM heat map (off by default)")] = False,
    user: User = Depends(get_current_user),
):
    """Analysis and recommendations for a photo plus lab values. Nothing is saved: use /tests and /images for that."""
    lab, processed = _preview_inputs(
        _read_upload(file),
        dict(field_name=field_name, nitrogen=nitrogen, phosphorus=phosphorus, potassium=potassium,
             ph=ph, organic_matter=organic_matter, moisture=moisture),
    )
    analysis = analyse(**lab.model_dump(exclude={"field_name"}))
    prediction = _predict_for(_lab_dict(lab), processed, crop, extras=_weather(temperature, humidity, rainfall),
                              explain=explain, ratings=analysis["ratings"])
    return {"analysis": {"field_name": lab.field_name, **analysis}, "prediction": prediction}


@router.post("/report")
def report_unsaved(
    file: Annotated[UploadFile, File(description="JPEG or PNG soil photo")],
    nitrogen: Annotated[float, Form()],
    phosphorus: Annotated[float, Form()],
    potassium: Annotated[float, Form()],
    ph: Annotated[float, Form()],
    organic_matter: Annotated[float, Form()],
    moisture: Annotated[float, Form()],
    field_name: Annotated[str | None, Form(max_length=100)] = None,
    crop: Annotated[str | None, Form(max_length=50)] = None,
    temperature: Annotated[float | None, Form(ge=-10, le=60)] = None,
    humidity: Annotated[float | None, Form(ge=0, le=100)] = None,
    rainfall: Annotated[float | None, Form(ge=0, le=6000)] = None,
    user: User = Depends(get_current_user),
):
    """PDF report for an analysis that has not been saved."""
    lab, processed = _preview_inputs(
        _read_upload(file),
        dict(field_name=field_name, nitrogen=nitrogen, phosphorus=phosphorus, potassium=potassium,
             ph=ph, organic_matter=organic_matter, moisture=moisture),
    )
    analysis = analyse(**lab.model_dump(exclude={"field_name"}))
    prediction = _predict_for(_lab_dict(lab), processed, crop, extras=_weather(temperature, humidity, rainfall),
                              explain=False, ratings=analysis["ratings"])
    pdf = build_report_pdf(
        analysis=analysis, lab=_lab_dict(lab), prediction=prediction, photo_jpeg=_jpeg(processed),
        field_name=lab.field_name, user_name=user.name, crop=crop,
    )
    return _pdf_response(pdf, "bhoomiai-soil-report.pdf")


@router.get("/tests/{test_id}/report")
def report_saved(
    test_id: int,
    crop: str | None = Query(None, max_length=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """PDF report for a saved soil test (uses the photo saved with it, if any)."""
    test = db.scalar(select(SoilTest).where(SoilTest.id == test_id, SoilTest.user_id == user.id))
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Soil test not found")
    image = db.scalars(
        select(SoilImage)
        .where(SoilImage.user_id == user.id, SoilImage.soil_test_id == test.id)
        .order_by(SoilImage.created_at.desc(), SoilImage.id.desc())
        .limit(1)
    ).first()
    image_bgr = None
    if image is not None:
        path = image_path(UPLOAD_DIR, "processed", image.processed_file)
        if path.is_file():
            image_bgr = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)

    lab = _lab_dict(test)
    analysis = analyse(**lab)
    prediction = _predict_for(lab, image_bgr, crop, explain=False, ratings=analysis["ratings"])
    pdf = build_report_pdf(
        analysis=analysis, lab=lab, prediction=prediction, photo_jpeg=_jpeg(image_bgr),
        field_name=test.field_name, user_name=user.name, crop=crop,
        created_at=test.created_at,
    )
    return _pdf_response(pdf, f"bhoomiai-soil-report-{test.id}.pdf")


# ---------- images ----------
@router.post("/images", response_model=SoilImageOut, status_code=status.HTTP_201_CREATED)
def upload_image(
    file: Annotated[UploadFile, File(description="JPEG or PNG soil photo")],
    field_name: Annotated[str | None, Form(max_length=100)] = None,
    soil_test_id: Annotated[int | None, Form()] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if soil_test_id is not None:
        owns_test = db.scalar(
            select(SoilTest.id).where(SoilTest.id == soil_test_id, SoilTest.user_id == user.id)
        )
        if owns_test is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Soil test not found")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)  # never read more than the limit
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Image too large (max {MAX_UPLOAD_MB} MB)"
        )

    try:
        stored = process_upload(data, UPLOAD_DIR)
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))

    image = SoilImage(
        user_id=user.id,
        soil_test_id=soil_test_id,
        field_name=field_name,
        original_file=stored.original_file,
        processed_file=stored.processed_file,
        width=stored.width,
        height=stored.height,
    )
    try:
        db.add(image)
        db.commit()
    except Exception:
        db.rollback()
        delete_files(UPLOAD_DIR, stored)  # don't leave orphan files behind
        raise
    db.refresh(image)
    return image


@router.get("/images", response_model=list[SoilImageOut])
def list_images(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = (
        select(SoilImage)
        .where(SoilImage.user_id == user.id)
        .order_by(SoilImage.created_at.desc(), SoilImage.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return db.scalars(stmt).all()


@router.get("/images/{image_id}/file")
def get_image_file(
    image_id: int,
    variant: str = Query("processed", pattern="^(processed|original)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    image = db.scalar(select(SoilImage).where(SoilImage.id == image_id, SoilImage.user_id == user.id))
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    name = image.processed_file if variant == "processed" else image.original_file
    path = image_path(UPLOAD_DIR, variant, name)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image file is missing")
    return FileResponse(path, media_type="image/jpeg")

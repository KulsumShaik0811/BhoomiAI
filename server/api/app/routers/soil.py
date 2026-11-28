from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, UPLOAD_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import SoilImage, SoilTest, User
from ..schemas import SoilImageOut, SoilTestIn, SoilTestOut
from ..services.image_processing import InvalidImage, delete_files, image_path, process_upload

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

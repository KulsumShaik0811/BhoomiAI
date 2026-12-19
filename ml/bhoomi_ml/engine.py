"""Inference engine used by the API. Loads whatever models have been trained and degrades
gracefully: anything missing is reported in `notes`, never raised."""

from __future__ import annotations

import io
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from . import fusion
from .common import (
    MODELS_DIR, NUTRIENTS, OM_TO_OC, canonical_crop, canonical_soil, load_json, to_dataset_scale,
)
from .features import extract as extract_features


def _bundle(name: str):
    path = MODELS_DIR / f"{name}.joblib"
    if not path.is_file():
        return None
    try:
        return joblib.load(path)
    except Exception as exc:  # corrupt file or incompatible scikit-learn version
        return {"error": f"{name}: {type(exc).__name__}: {exc}"}


class Engine:
    def __init__(self) -> None:
        self._cache: dict[str, object] = {}
        self._cnn = None
        self._cnn_tried = False
        self._ensemble = None
        self._ensemble_tried = False

    # ---------- loading ----------
    def bundle(self, name: str):
        if name not in self._cache:
            self._cache[name] = _bundle(name)
        b = self._cache[name]
        return None if (b is None or "error" in b) else b

    def reload(self) -> None:
        self._cache.clear()
        self._cnn, self._cnn_tried = None, False
        self._ensemble, self._ensemble_tried = None, False

    def status(self) -> dict:
        return {
            "crop": self.bundle("crop") is not None,
            "fertilizer": self.bundle("fertilizer") is not None,
            "dose": self.bundle("dose") is not None,
            "soil_ensemble": self.bundle("soil_ensemble") is not None,
            "soil_cnn": (MODELS_DIR / "soil_cnn.pt").is_file(),
            "soil_baseline": self.bundle("soil_baseline") is not None,
        }

    # ---------- inputs ----------
    @staticmethod
    def _row(b: dict, lab: dict, extras: dict, notes: list, assumed: list) -> dict:
        """Build one feature row on the dataset's scale; fill missing optional inputs with the training median."""
        row = {}
        for f in b["features"]:
            if f in NUTRIENTS:
                v = lab[f]
                row[f] = to_dataset_scale(v, f, b["quantiles"][f]) if b.get("scale") == "quantile" else float(v)
            elif f == "organic_carbon":
                row[f] = float(lab["organic_matter"]) / OM_TO_OC
            elif f in lab:
                row[f] = float(lab[f])
            elif extras.get(f) is not None:
                row[f] = float(extras[f])
            else:
                row[f] = float(b["medians"][f])
                assumed.append(f)
        return row

    # ---------- photo -> soil type ----------
    def _load_cnn(self):
        if self._cnn_tried:
            return self._cnn
        self._cnn_tried = True
        meta = load_json(MODELS_DIR / "soil_cnn.json")
        weights = MODELS_DIR / "soil_cnn.pt"
        if not meta or not weights.is_file():
            return None
        try:
            import torch
            from .cnn import build_cnn

            model, _ = build_cnn(meta["arch"], len(meta["classes"]), pretrained=False)
            model.load_state_dict(torch.load(weights, map_location="cpu"))
            model.eval()
            self._cnn = (model, meta)
        except Exception:  # torch not installed, or weights do not match
            self._cnn = None
        return self._cnn

    def _load_ensemble(self):
        if self._ensemble_tried:
            return self._ensemble
        self._ensemble_tried = True
        b = self.bundle("soil_ensemble")
        if b is None:
            return None
        try:
            import torch  # noqa: F401  (the networks need it; without it we fall back)
            from .ensemble import SoilEnsemble

            self._ensemble = SoilEnsemble(b)
        except Exception:
            self._ensemble = None
        return self._ensemble

    def soil_from_image(self, image_bgr: np.ndarray) -> tuple[dict | None, str]:
        """Return ({class: probability}, source) or (None, reason). Class names are as trained."""
        ens = self._load_ensemble()
        if ens is not None:
            try:
                return ens.predict(image_bgr), "ensemble"
            except Exception:  # e.g. network weights not downloadable: use the next model down
                self._ensemble = None

        cnn = self._load_cnn()
        if cnn is not None:
            import torch
            from PIL import Image

            from .cnn import preprocess_pil

            model, meta = cnn
            rgb = image_bgr[..., ::-1]
            x = preprocess_pil(Image.fromarray(np.ascontiguousarray(rgb)), meta.get("img_size", 224))
            with torch.no_grad():
                p = torch.softmax(model(x), dim=1)[0].numpy()
            return {c: float(v) for c, v in zip(meta["classes"], p)}, "cnn"

        base = self.bundle("soil_baseline")
        if base is not None:
            p = base["model"].predict_proba(extract_features(image_bgr)[None, :])[0]
            return {str(c): float(v) for c, v in zip(base["classes"], p)}, "baseline"
        return None, "No soil-photo model is trained yet."

    def explain_soil(self, image_bgr: np.ndarray) -> dict:
        """Grad-CAM heat map for the CNN's soil-type answer. Never raises: failures come back as a reason."""
        cnn = self._load_cnn()
        if cnn is None:
            return {"available": False, "reason": "The heat map needs the CNN soil model and PyTorch."}
        try:
            from PIL import Image

            from .cnn import preprocess_pil
            from .explain import gradcam, overlay_heatmap, to_data_url, to_jpeg

            model, meta = cnn
            rgb = image_bgr[..., ::-1]
            x = preprocess_pil(Image.fromarray(np.ascontiguousarray(rgb)), meta.get("img_size", 224))
            cam, idx, prob = gradcam(model, x, meta["arch"])
            jpeg = to_jpeg(overlay_heatmap(image_bgr, cam))
            return {
                "available": True,
                "image": to_data_url(jpeg),
                "soil": meta["classes"][idx],
                "probability": round(prob, 3),
            }
        except Exception as exc:  # the recommendation must still work if the explanation fails
            return {"available": False, "reason": f"Heat map failed ({type(exc).__name__}: {exc})"}

    @staticmethod
    def canonical_soil_probs(raw: dict) -> dict:
        """Merge class names such as 'Clayey' / 'clay soil' into canonical soil types; drop unknown ones."""
        out: dict[str, float] = {}
        for name, p in raw.items():
            c = canonical_soil(name)
            if c:
                out[c] = out.get(c, 0.0) + p
        return out

    # ---------- crops ----------
    def crops(self, lab: dict, soil_probs: dict | None = None, extras: dict | None = None, top_k: int = 3) -> dict:
        b = self.bundle("crop")
        if b is None:
            return {"available": False, "reason": "Crop model is not trained yet."}
        notes, assumed = [], []
        row = self._row(b, lab, extras or {}, notes, assumed)
        proba = b["model"].predict_proba(pd.DataFrame([row])[b["features"]])[0]
        probs = {str(c): float(p) for c, p in zip(b["classes"], proba)}

        fused = False
        if soil_probs:
            probs, fused = fusion.apply_soil_prior(probs, soil_probs)
            if not fused:
                notes.append("Photo soil type was not recognised, so only lab values were used.")
        ranked = sorted(probs.items(), key=lambda kv: -kv[1])[:top_k]
        if assumed:
            notes.append(f"Typical values were assumed for: {', '.join(assumed)}.")
        return {
            "available": True,
            "top": [{"crop": c, "probability": round(p, 3)} for c, p in ranked],
            "used_photo": fused,
            "assumed": assumed,
            "notes": notes,
        }

    # ---------- fertilizer ----------
    def fertilizer(self, lab: dict, crop: str | None, soil_probs: dict | None = None,
                   extras: dict | None = None, top_k: int = 3) -> dict:
        b = self.bundle("fertilizer")
        if b is None:
            return {"available": False, "reason": "Fertilizer model is not trained yet."}
        if not crop:
            return {"available": False, "reason": "Choose a crop to get a fertilizer recommendation."}
        notes, assumed = [], []
        base_row = self._row(b, lab, extras or {}, notes, assumed)
        base_row["crop"] = canonical_crop(crop)
        if base_row["crop"] not in b["crops"]:
            notes.append(f"'{crop}' is not in the fertilizer training data; the result is less reliable.")

        known_soils = b["soils"]
        weights = {s: p for s, p in (soil_probs or {}).items() if s in known_soils}
        used_photo = bool(weights)
        if not weights:  # no usable photo: average over the soil types seen in training
            weights = {s: 1.0 / len(known_soils) for s in known_soils}
            if soil_probs:
                notes.append("Photo soil type was not recognised by the fertilizer model.")
            else:
                notes.append("No soil photo was used; the answer averages over all soil types.")
        z = sum(weights.values())

        classes = list(b["classes"])
        agg = np.zeros(len(classes))
        for soil, w in weights.items():
            row = {**base_row, "soil_type": soil}
            proba = b["model"].predict_proba(pd.DataFrame([row])[b["columns"]])[0]
            agg += (w / z) * proba
        ranked = np.argsort(agg)[::-1][:top_k]
        if assumed:
            notes.append(f"Typical values were assumed for: {', '.join(assumed)}.")
        return {
            "available": True,
            "top": [{"fertilizer": str(classes[i]), "probability": round(float(agg[i]), 3)} for i in ranked],
            "used_photo": used_photo,
            "assumed": assumed,
            "notes": notes,
        }

    # ---------- dose (rice, STCR-style regression) ----------
    def dose(self, lab: dict, extras: dict | None = None) -> dict:
        b = self.bundle("dose")
        if b is None:
            return {"available": False, "reason": "Dose model is not trained yet."}
        notes, assumed = [], []
        row = self._row(b, lab, extras or {}, notes, assumed)
        pred = b["model"].predict(pd.DataFrame([row])[b["features"]])[0]
        out = {t: round(max(float(v), 0.0), 1) for t, v in zip(b["targets"], pred)}
        if assumed:
            notes.append(f"Typical values were assumed for: {', '.join(assumed)}.")
        return {"available": True, "doses": out, "crop": b.get("crop_note", ""), "assumed": assumed, "notes": notes}

    # ---------- everything ----------
    def predict_all(self, lab: dict, *, image_bgr: np.ndarray | None = None, crop: str | None = None,
                    extras: dict | None = None, explain: bool = False) -> dict:
        soil = None
        soil_probs = None
        if image_bgr is not None:
            raw, source = self.soil_from_image(image_bgr)
            if raw is not None:
                soil_probs = self.canonical_soil_probs(raw)
                top = sorted(raw.items(), key=lambda kv: -kv[1])[:3]
                soil = {
                    "source": source,
                    "top": [{"soil": c, "probability": round(p, 3)} for c, p in top],
                    "recognised": bool(soil_probs),
                }
            else:
                soil = {"source": None, "reason": source}
        heatmap = self.explain_soil(image_bgr) if (explain and image_bgr is not None) else None
        return {
            "models": self.status(),
            "soil": soil,
            "heatmap": heatmap,
            "crops": self.crops(lab, soil_probs, extras),
            "fertilizer": self.fertilizer(lab, crop, soil_probs, extras),
            "dose": self.dose(lab, extras) if (crop is None or canonical_crop(crop) == "paddy") else {
                "available": False, "reason": "The dose model covers rice (paddy) only."},
        }


def decode_image(data: bytes) -> np.ndarray | None:
    import cv2
    return cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)

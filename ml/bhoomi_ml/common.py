"""Paths, column naming and unit handling shared by every script and the API."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ML_DIR = Path(__file__).resolve().parents[1]

# BHOOMI_ML_HOME lets tests and experiments use a separate data/models folder.
HOME = Path(os.getenv("BHOOMI_ML_HOME", ML_DIR))
DATA_RAW = HOME / "data" / "raw"
DATA_IMAGES = HOME / "data" / "images"  # your downloaded photos, one folder per class
DATA_IMAGES_CLEAN = HOME / "data" / "images_clean"  # output of prepare_images.py
DATA_PROCESSED = HOME / "data" / "processed"
MODELS_DIR = HOME / "models"
REPORTS_DIR = HOME / "reports"

# Soil health card anchors. Keep in sync with server/api/app/services/soil_analysis.py
LOW_HIGH = {
    "nitrogen": (280.0, 560.0),
    "phosphorus": (10.0, 25.0),
    "potassium": (108.0, 280.0),
}
NUTRIENTS = tuple(LOW_HIGH)
OM_TO_OC = 1.724  # organic matter % -> organic carbon %

# Feature sets: "app" uses only what the BhoomiAI form collects.
CROP_FEATURES = {
    "app": ["nitrogen", "phosphorus", "potassium", "ph"],
    "full": ["nitrogen", "phosphorus", "potassium", "ph", "temperature", "humidity", "rainfall"],
}
FERT_NUMERIC = {
    "app": ["nitrogen", "phosphorus", "potassium", "moisture"],
    "full": ["nitrogen", "phosphorus", "potassium", "moisture", "temperature", "humidity"],
}
DOSE_FEATURES = ["nitrogen", "phosphorus", "potassium", "ph", "organic_carbon"]

# Physically possible ranges, used to drop obviously broken rows.
BOUNDS = {
    "nitrogen": (0, 5000), "phosphorus": (0, 5000), "potassium": (0, 10000),
    "ph": (0, 14), "moisture": (0, 100), "humidity": (0, 100),
    "temperature": (-10, 60), "rainfall": (0, 6000),
    "organic_carbon": (0, 20), "ec": (0, 50),
}

# Column names found in public datasets -> the names used here.
ALIASES = {
    "n": "nitrogen", "nitrogen": "nitrogen", "available_n": "nitrogen",
    "p": "phosphorus", "phosphorus": "phosphorus", "phosphorous": "phosphorus", "available_p": "phosphorus",
    "k": "potassium", "potassium": "potassium", "available_k": "potassium",
    "ph": "ph", "soil_ph": "ph",
    "temperature": "temperature", "temparature": "temperature", "temp": "temperature",
    "humidity": "humidity", "rainfall": "rainfall", "moisture": "moisture",
    "organic_carbon": "organic_carbon", "oc": "organic_carbon", "ec": "ec",
    "soil_type": "soil_type", "soil": "soil_type",
    "crop_type": "crop", "crop": "crop", "label": "crop",
    "fertilizer_name": "fertilizer", "fertilizer": "fertilizer",
}

SOIL_SYNONYMS = {
    "alluvial": "alluvial", "black": "black", "red": "red", "laterite": "laterite", "lateritic": "laterite",
    "sandy": "sandy", "sand": "sandy", "loamy": "loamy", "loam": "loamy", "sandy_loam": "loamy",
    "loamy_sand": "sandy", "clay": "clay", "clayey": "clay", "yellow": "yellow", "peat": "peat",
}
CROP_SYNONYMS = {
    "rice": "paddy", "groundnut": "ground nuts", "groundnuts": "ground nuts",
    "oilseeds": "oil seeds", "oilseed": "oil seeds", "millet": "millets", "pulse": "pulses",
}


def norm_name(name: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def canonical_soil(name: object) -> str | None:
    """'Clayey', 'clay soil', 'Black_Soil' -> 'clay' / 'black'. None if not recognised."""
    s = re.sub(r"[^a-z]+", " ", str(name).lower()).replace("soil", "").strip().replace(" ", "_")
    return SOIL_SYNONYMS.get(s)


def canonical_crop(name: object) -> str:
    s = re.sub(r"\s+", " ", str(name).strip().lower())
    return CROP_SYNONYMS.get(s, s)


def ensure_dirs() -> None:
    for d in (DATA_RAW, DATA_IMAGES, DATA_PROCESSED, MODELS_DIR, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def save_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def load_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ---------- unit conversion: app (soil health card units) -> a dataset's own scale ----------
def to_dataset_scale(value: float, nutrient: str, q: dict) -> float:
    """Map an app value onto a dataset's scale.

    The card's low and high cut-offs are anchored to the dataset's 33rd and 67th percentiles,
    then the value is interpolated linearly and clipped to the dataset's min/max. This is a
    heuristic used when a public dataset's N/P/K are not in soil health card units; the units
    of most public crop datasets are not documented.
    """
    lo, hi = LOW_HIGH[nutrient]
    slope = (q["q67"] - q["q33"]) / (hi - lo)
    out = q["q33"] + (float(value) - lo) * slope
    return float(min(max(out, q["min"]), q["max"]))

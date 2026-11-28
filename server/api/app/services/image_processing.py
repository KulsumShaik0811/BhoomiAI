"""Validation, normalisation and OpenCV preprocessing for uploaded soil photos."""

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG"}
MAX_PIXELS = 40_000_000  # reject decompression bombs before decoding
MIN_SIDE = 64
MAX_SIDE = 1024  # longest side after normalisation
JPEG_QUALITY = 90


class InvalidImage(ValueError):
    """Raised with a user-facing message when an upload is rejected."""


@dataclass
class StoredImage:
    original_file: str  # file names, relative to the upload directory
    processed_file: str
    width: int
    height: int


def decode_and_validate(data: bytes) -> np.ndarray:
    """Check the real file format (not the filename or Content-Type) and decode to BGR."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt, (w, h) = im.format, im.size  # reads the header only
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise InvalidImage("File is not a valid image")

    if fmt not in ALLOWED_FORMATS:
        raise InvalidImage("Only JPEG and PNG images are allowed")
    if w * h > MAX_PIXELS:
        raise InvalidImage("Image resolution is too large")
    if min(w, h) < MIN_SIDE:
        raise InvalidImage(f"Image is too small (minimum {MIN_SIDE}px on each side)")

    # IMREAD_COLOR applies the EXIF orientation (phone photos) and drops any alpha channel.
    img = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise InvalidImage("Image could not be decoded")
    return img


def resize_max_side(img: np.ndarray, max_side: int = MAX_SIDE) -> np.ndarray:
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1:
        return img
    return cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)


def normalise_lighting(img: np.ndarray) -> np.ndarray:
    """Even out shadows and glare with CLAHE on the lightness channel only.

    Hue and saturation are left alone on purpose: soil colour is one of the main signals
    for the CNN, so a full white-balance step would remove information.
    """
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def _write_jpeg(path: Path, img: np.ndarray) -> None:
    if not cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]):
        raise OSError(f"Could not write {path}")


def process_upload(data: bytes, upload_dir: Path) -> StoredImage:
    """Validate, resize and preprocess an upload; save both versions as JPEG."""
    img = resize_max_side(decode_and_validate(data))
    processed = normalise_lighting(img)

    originals = upload_dir / "originals"
    processed_dir = upload_dir / "processed"
    originals.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    name = f"{uuid.uuid4().hex}.jpg"  # server-generated: the client never picks a path
    _write_jpeg(originals / name, img)
    try:
        _write_jpeg(processed_dir / name, processed)
    except OSError:
        (originals / name).unlink(missing_ok=True)
        raise

    h, w = img.shape[:2]
    return StoredImage(original_file=name, processed_file=name, width=w, height=h)


def image_path(upload_dir: Path, variant: str, file_name: str) -> Path:
    folder = "processed" if variant == "processed" else "originals"
    return upload_dir / folder / file_name


def delete_files(upload_dir: Path, stored: StoredImage) -> None:
    image_path(upload_dir, "original", stored.original_file).unlink(missing_ok=True)
    image_path(upload_dir, "processed", stored.processed_file).unlink(missing_ok=True)

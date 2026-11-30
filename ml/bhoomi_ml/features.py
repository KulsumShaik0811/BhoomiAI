"""Hand-crafted colour and texture features from a soil photo (BGR uint8 image).

Used by the lightweight baseline classifier, and as the fallback when the CNN is not trained.
Soil colour (Munsell-like hue, value, chroma) and surface texture are what separate soil types.
"""

from __future__ import annotations

import cv2
import numpy as np

SIZE = 224


def _lbp_hist(gray: np.ndarray, bins: int = 16) -> np.ndarray:
    """Uniform-ish local binary pattern histogram, 8 neighbours, pure numpy."""
    g = gray.astype(np.int16)
    c = g[1:-1, 1:-1]
    code = np.zeros_like(c, dtype=np.uint8)
    shifts = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    for bit, (dy, dx) in enumerate(shifts):
        nb = g[1 + dy : g.shape[0] - 1 + dy, 1 + dx : g.shape[1] - 1 + dx]
        code |= ((nb >= c).astype(np.uint8) << bit)
    hist, _ = np.histogram(code, bins=bins, range=(0, 256))
    return hist / max(hist.sum(), 1)


def extract(img_bgr: np.ndarray) -> np.ndarray:
    img = cv2.resize(img_bgr, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    feats: list[float] = []
    for ch in range(3):  # colour statistics in LAB
        v = lab[..., ch]
        feats += [v.mean(), v.std(), np.percentile(v, 10), np.percentile(v, 90)]

    h, _ = np.histogram(hsv[..., 0], bins=12, range=(0, 180))
    s, _ = np.histogram(hsv[..., 1], bins=6, range=(0, 256))
    feats += list(h / h.sum()) + list(s / s.sum())

    lap = cv2.Laplacian(gray, cv2.CV_32F)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    feats += [lap.var(), np.abs(gx).mean(), np.abs(gy).mean()]  # coarse vs fine surface texture
    feats += list(_lbp_hist(gray))
    return np.asarray(feats, dtype=np.float32)


def read_image(path) -> np.ndarray | None:
    data = np.fromfile(str(path), dtype=np.uint8)  # works with non-ASCII Windows paths
    return cv2.imdecode(data, cv2.IMREAD_COLOR)

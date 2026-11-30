"""Grad-CAM: shows which parts of a soil photo pushed the CNN towards its soil-type answer.

torch is imported lazily. Everything after the heat map is computed (overlay, JPEG) needs only numpy and OpenCV.
"""

from __future__ import annotations

import base64

import numpy as np


def target_layer(model, arch: str):
    """The last convolutional stage: it still has spatial positions, and already knows about whole objects."""
    if arch.startswith("efficientnet"):
        return model.features[-1]
    if arch.startswith("resnet"):
        return model.layer4
    raise ValueError(f"Grad-CAM is not set up for architecture {arch!r}")


def gradcam(model, x, arch: str, class_idx: int | None = None):
    """Return (cam, class_index, probability). cam is a 2-D array scaled to 0..1 (small, e.g. 7x7).

    x is a normalised tensor [1, 3, H, W]. class_idx defaults to the model's own top class.
    """
    import torch

    layer = target_layer(model, arch)
    store: dict = {}

    def on_forward(_module, _inputs, output):
        store["act"] = output.detach()
        # A tensor hook (not a module backward hook): safe with the in-place activations in EfficientNet.
        output.register_hook(lambda grad: store.__setitem__("grad", grad.detach()))

    handle = layer.register_forward_hook(on_forward)
    try:
        model.eval()
        with torch.enable_grad():
            model.zero_grad(set_to_none=True)
            logits = model(x)
            idx = int(logits.argmax(dim=1)) if class_idx is None else int(class_idx)
            logits[0, idx].backward()
    finally:
        handle.remove()

    act, grad = store["act"][0], store["grad"][0]  # [channels, h, w]
    weights = grad.mean(dim=(1, 2))  # how much each channel mattered for this class
    cam = torch.relu((weights[:, None, None] * act).sum(dim=0)).cpu().numpy()
    peak = float(cam.max())
    cam = cam / peak if peak > 0 else np.zeros_like(cam)
    prob = float(torch.softmax(logits.detach(), dim=1)[0, idx])
    return cam.astype(np.float32), idx, prob


def overlay_heatmap(image_bgr: np.ndarray, cam: np.ndarray, max_side: int = 512, strength: float = 0.65) -> np.ndarray:
    """Blend a JET colour map onto the photo. Unimportant areas stay as the original photo."""
    import cv2

    h, w = image_bgr.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    img = cv2.resize(image_bgr, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA) if scale < 1 else image_bgr
    ih, iw = img.shape[:2]

    cam = np.clip(cv2.resize(cam.astype(np.float32), (iw, ih), interpolation=cv2.INTER_CUBIC), 0.0, 1.0)
    heat = cv2.applyColorMap((cam * 255).astype(np.uint8), cv2.COLORMAP_JET).astype(np.float32)
    a = (strength * cam)[..., None]
    out = img.astype(np.float32) * (1.0 - a) + heat * a
    return np.clip(out, 0, 255).astype(np.uint8)


def to_jpeg(img_bgr: np.ndarray, quality: int = 80) -> bytes:
    import cv2

    ok, buf = cv2.imencode(".jpg", img_bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise OSError("Could not encode the heat map")
    return buf.tobytes()


def to_data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")

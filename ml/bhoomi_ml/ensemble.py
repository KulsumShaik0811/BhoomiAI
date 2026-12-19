"""Soil-photo ensemble: several frozen pretrained networks (each followed by a small classifier) plus the
colour/texture model, averaged. This is the "vote_all+colour" model from scripts/benchmark_soil.py.
torch is imported lazily, so machines without it simply fall back to the other soil models."""

from __future__ import annotations

import numpy as np

from .features import extract as extract_colour

NORM_MEAN, NORM_STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def strip_head(model):
    """Replace the final classification layer with identity so the network outputs its embedding.
    (Same logic as scripts/benchmark_soil.py, so training and prediction embeddings match.)"""
    import torch.nn as nn

    if hasattr(model, "fc"):
        model.fc = nn.Identity()
    elif hasattr(model, "classifier"):
        if isinstance(model.classifier, nn.Sequential):
            model.classifier[-1] = nn.Identity()
        else:
            model.classifier = nn.Identity()
    elif hasattr(model, "heads"):
        model.heads = nn.Identity()
    elif hasattr(model, "head"):
        model.head = nn.Identity()
    else:
        raise ValueError("Do not know how to remove this network's classifier")
    return model


class TorchEmbedder:
    """Loads each backbone once and turns one RGB photo into an embedding (flips averaged)."""

    def __init__(self) -> None:
        self._models: dict[str, object] = {}

    def __call__(self, arch: str, rgb: np.ndarray, size: int = 224, tta: bool = True) -> np.ndarray:
        import torch
        from PIL import Image
        from torchvision import models, transforms as T

        if arch not in self._models:
            self._models[arch] = strip_head(models.get_model(arch, weights="DEFAULT")).eval()
        tf = T.Compose([T.Resize((size, size)), T.ToTensor(), T.Normalize(NORM_MEAN, NORM_STD)])
        x = tf(Image.fromarray(np.ascontiguousarray(rgb)).convert("RGB")).unsqueeze(0)
        views = [x, x.flip(-1), x.flip(-2)] if tta else [x]
        with torch.inference_mode():
            return torch.stack([self._models[arch](v) for v in views]).mean(0).numpy()[0]


class SoilEnsemble:
    """bundle: {"classes", "members": [{"arch", "img", "model"}], "colour_model", "tta"} (see train_soil_ensemble.py)."""

    def __init__(self, bundle: dict, embed_fn=None) -> None:
        self.bundle = bundle
        self.classes = [str(c) for c in bundle["classes"]]
        self.embed_fn = embed_fn or TorchEmbedder()

    def _aligned(self, model, proba: np.ndarray) -> np.ndarray:
        """Put a model's probabilities into the ensemble's class order."""
        out = np.zeros(len(self.classes))
        for col, c in enumerate(model.classes_):
            out[self.classes.index(str(c))] = proba[col]
        return out

    def predict(self, image_bgr: np.ndarray) -> dict[str, float]:
        rgb = np.ascontiguousarray(image_bgr[..., ::-1])
        parts = []
        for m in self.bundle["members"]:
            emb = self.embed_fn(m["arch"], rgb, m.get("img", 224), self.bundle.get("tta", True))
            parts.append(self._aligned(m["model"], m["model"].predict_proba(emb[None, :])[0]))
        colour = self.bundle.get("colour_model")
        if colour is not None:
            parts.append(self._aligned(colour, colour.predict_proba(extract_colour(image_bgr)[None, :])[0]))
        p = np.mean(parts, axis=0)
        return {c: float(v) for c, v in zip(self.classes, p)}

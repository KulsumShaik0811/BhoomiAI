"""Small helpers shared by the training scripts."""

from __future__ import annotations

from datetime import datetime, timezone

import joblib
import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.metrics import confusion_matrix

from .common import MODELS_DIR, REPORTS_DIR, ensure_dirs, save_json


def save_confusion_png(y_true, y_pred, labels, path, title: str, tick_labels=None) -> None:
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    ticks = list(tick_labels) if tick_labels is not None else list(labels)
    n = len(labels)
    size = max(5, min(14, 0.5 * n + 3))
    fig, ax = plt.subplots(figsize=(size, size))
    ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(n), ticks, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(n), ticks, fontsize=8)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(title)
    if n <= 15:
        for i in range(n):
            for j in range(n):
                if cm[i, j]:
                    ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8,
                            color="white" if cm[i, j] > cm.max() / 2 else "black")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)


def save_bundle(name: str, bundle: dict, metrics: dict) -> None:
    """Write models/<name>.joblib and reports/<name>_metrics.json."""
    ensure_dirs()
    bundle = {**bundle, "sklearn": sklearn.__version__, "trained": datetime.now(timezone.utc).isoformat(), "metrics": metrics}
    joblib.dump(bundle, MODELS_DIR / f"{name}.joblib")
    save_json(REPORTS_DIR / f"{name}_metrics.json", {k: v for k, v in bundle.items() if k != "model"})
    print(f"Saved models/{name}.joblib and reports/{name}_metrics.json")


def top_features(model, names: list[str]) -> dict | None:
    imp = getattr(model, "feature_importances_", None)
    if imp is None and hasattr(model, "named_steps"):
        imp = getattr(model.named_steps.get("clf"), "feature_importances_", None)
        names = list(model.named_steps["prep"].get_feature_names_out()) if imp is not None else names
    if imp is None or len(imp) != len(names):
        return None
    order = np.argsort(imp)[::-1][:10]
    return {str(names[i]): round(float(imp[i]), 4) for i in order}

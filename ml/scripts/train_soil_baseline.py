"""Train a light soil-type classifier from colour and texture features (no deep learning needed).

    python scripts/prepare_images.py
    python scripts/train_soil_baseline.py

It is the comparison point for the CNN, and the fallback the app uses when torch is not installed.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import DATA_IMAGES, DATA_IMAGES_CLEAN, REPORTS_DIR
from bhoomi_ml.features import extract, read_image
from bhoomi_ml.training import save_bundle, save_confusion_png

EXT = {".jpg", ".jpeg", ".png"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=None, help="folder with one sub-folder per class")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    src = Path(args.data) if args.data else (DATA_IMAGES_CLEAN if DATA_IMAGES_CLEAN.is_dir() else DATA_IMAGES)
    X, y = [], []
    for cdir in sorted(p for p in src.iterdir() if p.is_dir()) if src.is_dir() else []:
        for f in sorted(cdir.rglob("*")):
            if f.suffix.lower() in EXT:
                img = read_image(f)
                if img is not None:
                    X.append(extract(img))
                    y.append(cdir.name)
    if len(set(y)) < 2:
        raise SystemExit(f"Need at least 2 class folders with photos in {src}. Run scripts/prepare_images.py first.")
    X, y = np.vstack(X), np.array(y)
    counts = {str(c): int((y == c).sum()) for c in sorted(set(y))}
    print(f"{len(y)} photos from {src}: {counts}")
    if min(counts.values()) < 5:
        raise SystemExit("Each class needs at least 5 photos.")

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=args.seed)
    model = RandomForestClassifier(400, n_jobs=-1, class_weight="balanced", random_state=args.seed).fit(X_tr, y_tr)
    pred = model.predict(X_te)
    acc, f1 = accuracy_score(y_te, pred), f1_score(y_te, pred, average="macro")
    print(f"Held-out accuracy {acc:.3f}, macro-F1 {f1:.3f}")
    save_confusion_png(y_te, pred, sorted(set(y)), REPORTS_DIR / "soil_baseline_confusion.png", "Soil type (colour/texture baseline)")

    final = RandomForestClassifier(400, n_jobs=-1, class_weight="balanced", random_state=args.seed).fit(X, y)
    save_bundle("soil_baseline", {"kind": "soil_baseline", "model": final, "classes": [str(c) for c in final.classes_]}, {
        "photos": int(len(y)), "per_class": counts, "test_accuracy": round(float(acc), 4), "test_macro_f1": round(float(f1), 4),
        "report": classification_report(y_te, pred, output_dict=True, zero_division=0),
    })


if __name__ == "__main__":
    main()

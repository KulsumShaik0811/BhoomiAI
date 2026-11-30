"""Train the crop recommendation model from data/processed/crop.csv.

    python scripts/prepare_data.py
    python scripts/train_crop.py                  # features the app collects: N, P, K, pH
    python scripts/train_crop.py --features full  # also temperature, humidity, rainfall

The public crop datasets are very easy to separate (published accuracies are often above 98%),
so a high score here shows the pipeline works, not that the advice is right for a real field.
Read reports/crop_metrics.json, especially accuracy_with_10pct_noise.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import CROP_FEATURES, DATA_PROCESSED, REPORTS_DIR
from bhoomi_ml.prep import decide_scale, nutrient_quantiles
from bhoomi_ml.training import save_bundle, save_confusion_png, top_features


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", choices=["app", "full"], default="app")
    ap.add_argument("--scale", choices=["auto", "none", "quantile"], default="auto")
    ap.add_argument("--fast", action="store_true", help="skip the slow gradient-boosting candidate")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    path = DATA_PROCESSED / "crop.csv"
    if not path.is_file():
        raise SystemExit("data/processed/crop.csv not found. Run scripts/prepare_data.py first.")
    df = pd.read_csv(path)
    feats = CROP_FEATURES[args.features]
    missing = [f for f in feats if f not in df]
    if missing:
        raise SystemExit(f"The crop dataset has no {missing} column(s). Use --features app.")

    X, y = df[feats], df["crop"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=args.seed)
    print(f"{len(df)} rows, {y.nunique()} crops, features: {feats}")

    cands = {
        "random_forest": RandomForestClassifier(300, n_jobs=-1, random_state=args.seed),
        "extra_trees": ExtraTreesClassifier(300, n_jobs=-1, random_state=args.seed),
    }
    if not args.fast:
        cands["hist_gradient_boosting"] = HistGradientBoostingClassifier(max_iter=150, random_state=args.seed)

    cv = StratifiedKFold(n_splits=min(5, int(y_tr.value_counts().min())), shuffle=True, random_state=args.seed)
    cv_scores = {}
    for name, m in cands.items():
        s = cross_val_score(m, X_tr, y_tr, cv=cv, scoring="accuracy", n_jobs=1)
        cv_scores[name] = {"mean": round(float(s.mean()), 4), "std": round(float(s.std()), 4)}
        print(f"  CV {name:24} {s.mean():.3f} ± {s.std():.3f}")
    best = max(cv_scores, key=lambda k: cv_scores[k]["mean"])

    model = cands[best].fit(X_tr, y_tr)
    pred = model.predict(X_te)
    rng = np.random.default_rng(args.seed)
    noisy = X_te * rng.normal(1.0, 0.10, X_te.shape)  # about 10% lab measurement error
    metrics = {
        "model": best,
        "features": feats,
        "rows": int(len(df)),
        "cv": cv_scores,
        "test_accuracy": round(float(accuracy_score(y_te, pred)), 4),
        "test_macro_f1": round(float(f1_score(y_te, pred, average="macro")), 4),
        "majority_class_accuracy": round(float(DummyClassifier().fit(X_tr, y_tr).score(X_te, y_te)), 4),
        "accuracy_with_10pct_noise": round(float(accuracy_score(y_te, model.predict(noisy))), 4),
        "top_features": top_features(model, feats),
        "per_class": classification_report(y_te, pred, output_dict=True, zero_division=0),
    }
    print(f"Best: {best}. Held-out accuracy {metrics['test_accuracy']:.3f}, "
          f"macro-F1 {metrics['test_macro_f1']:.3f}, with 10% noise {metrics['accuracy_with_10pct_noise']:.3f}")
    save_confusion_png(y_te, pred, sorted(y.unique()), REPORTS_DIR / "crop_confusion.png", f"Crop model ({best})")

    final = cands[best].fit(X, y)  # refit on all rows for deployment
    scale = decide_scale(df, args.scale)
    print(f"N/P/K scale handling: {scale}")
    save_bundle("crop", {
        "kind": "crop", "model": final, "features": feats, "classes": [str(c) for c in final.classes_],
        "quantiles": nutrient_quantiles(df), "scale": scale, "medians": X.median().to_dict(),
    }, metrics)


if __name__ == "__main__":
    main()

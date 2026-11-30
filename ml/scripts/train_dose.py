"""Train the fertilizer DOSE model (Urea / DAP / MOP amounts) from data/processed/dose.csv.

    python scripts/train_dose.py

Meant for the AgriNet-style rice dataset, whose targets were computed from Soil Test Crop
Response (STCR) equations. Those targets are (near) linear in the soil values, so a plain linear
model may fit as well as a forest; the script compares both and tells you if the targets look
formula-derived. In that case the "model" is mostly recovering a formula you could cite directly.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import DATA_PROCESSED, DOSE_FEATURES
from bhoomi_ml.prep import decide_scale, nutrient_quantiles
from bhoomi_ml.training import save_bundle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", choices=["auto", "none", "quantile"], default="auto")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    path = DATA_PROCESSED / "dose.csv"
    if not path.is_file():
        raise SystemExit("data/processed/dose.csv not found. Run scripts/prepare_data.py first.")
    df = pd.read_csv(path)
    feats = [f for f in DOSE_FEATURES if f in df]
    targets = [c for c in df.columns if c.startswith("target_")]
    X, Y = df[feats], df[targets]
    print(f"{len(df)} rows, features {feats}, targets {targets}")

    cv = KFold(5, shuffle=True, random_state=args.seed)
    cands = {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "random_forest": RandomForestRegressor(300, n_jobs=-1, random_state=args.seed),
    }
    results = {}
    for name, m in cands.items():
        pred = cross_val_predict(m, X, Y, cv=cv)
        results[name] = {
            t: {"mae": round(float(mean_absolute_error(Y[t], pred[:, i])), 2), "r2": round(float(r2_score(Y[t], pred[:, i])), 4)}
            for i, t in enumerate(targets)
        }
        results[name]["mean_mae"] = round(float(np.mean([results[name][t]["mae"] for t in targets])), 2)
        print(f"  {name:14} mean MAE {results[name]['mean_mae']:.2f}   " +
              "  ".join(f"{t}: R2 {results[name][t]['r2']:.3f}" for t in targets))
    best = min(results, key=lambda k: results[k]["mean_mae"])
    linear_r2 = min(results["ridge"][t]["r2"] for t in targets)
    note = ""
    if linear_r2 > 0.95:
        note = "A linear model explains the targets almost perfectly: they look formula-derived (STCR). Cite the formula; use the model only as a fast approximation."
        print("Note:", note)

    final = cands[best].fit(X, Y)
    scale = decide_scale(df, args.scale)
    print(f"Best: {best}. N/P/K scale handling: {scale}")
    save_bundle("dose", {
        "kind": "dose", "model": final, "features": feats, "targets": targets,
        "crop_note": "rice (paddy); targets from STCR equations for a 5.5 t/ha yield on alluvial soils",
        "quantiles": nutrient_quantiles(df), "scale": scale, "medians": X.median().to_dict(),
    }, {"model": best, "candidates": results, "rows": int(len(df)), "note": note})


if __name__ == "__main__":
    main()

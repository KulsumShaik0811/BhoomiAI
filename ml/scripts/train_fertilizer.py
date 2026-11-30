"""Train the fertilizer recommendation model from data/processed/fertilizer.csv.

    python scripts/train_fertilizer.py

The model takes soil type and crop as inputs next to the lab values. At prediction time the soil
type comes from the photo (see bhoomi_ml/fusion.py). To make the model tolerate photo mistakes,
a share of the training rows get a random soil type (--soil-noise). The report shows accuracy with
correct soil types and with 20% of them wrong, so you can see how much the photo matters.

The public fertilizer dataset is small (about 100 rows in its best-known version): treat the
numbers as a pipeline demonstration, and collect or request more data before real use.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import DATA_PROCESSED, FERT_NUMERIC
from bhoomi_ml.prep import decide_scale, nutrient_quantiles
from bhoomi_ml.training import save_bundle, top_features

CAT = ["soil_type", "crop"]


def make_pipeline(kind: str, num: list[str], seed: int) -> Pipeline:
    prep = ColumnTransformer(
        [("num", "passthrough", num), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)]
    )
    cls = RandomForestClassifier if kind == "random_forest" else ExtraTreesClassifier
    return Pipeline([("prep", prep), ("clf", cls(300, n_jobs=-1, random_state=seed))])


def with_soil_noise(df: pd.DataFrame, rate: float, rng: np.random.Generator) -> pd.DataFrame:
    """Add copies of `rate` of the rows with a different, random soil type."""
    soils = df["soil_type"].unique()
    if rate <= 0 or len(soils) < 2:
        return df
    extra = df.sample(frac=rate, random_state=int(rng.integers(1 << 31))).copy()
    extra["soil_type"] = [rng.choice([s for s in soils if s != old]) for old in extra["soil_type"]]
    return pd.concat([df, extra], ignore_index=True)


def shuffle_soil(df: pd.DataFrame, share: float, rng: np.random.Generator) -> pd.DataFrame:
    df = df.copy()
    soils = df["soil_type"].unique()
    if len(soils) < 2:
        return df
    idx = rng.choice(len(df), size=int(round(share * len(df))), replace=False)
    for i in idx:
        df.iloc[i, df.columns.get_loc("soil_type")] = rng.choice([s for s in soils if s != df.iloc[i]["soil_type"]])
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", choices=["app", "full"], default="app")
    ap.add_argument("--scale", choices=["auto", "none", "quantile"], default="auto")
    ap.add_argument("--soil-noise", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    path = DATA_PROCESSED / "fertilizer.csv"
    if not path.is_file():
        raise SystemExit("data/processed/fertilizer.csv not found. Run scripts/prepare_data.py first.")
    df = pd.read_csv(path)
    num = [c for c in FERT_NUMERIC[args.features] if c in df]
    for need in ("nitrogen", "phosphorus", "potassium"):
        if need not in num:
            raise SystemExit(f"Missing column {need} in the fertilizer dataset.")
    columns = num + CAT
    X, y = df[columns], df["fertilizer"]
    rng = np.random.default_rng(args.seed)
    print(f"{len(df)} rows, {y.nunique()} fertilizers, features: {columns}")

    counts = y.value_counts()
    folds = min(5, int(counts.min()))
    splitter = (StratifiedKFold(folds, shuffle=True, random_state=args.seed) if folds >= 2
                else KFold(5, shuffle=True, random_state=args.seed))

    results = {}
    for kind in ("random_forest", "extra_trees"):
        clean_acc, wrong_acc, f1s = [], [], []
        for tr, va in splitter.split(X, y):
            train_df = with_soil_noise(df.iloc[tr], args.soil_noise, rng)
            m = make_pipeline(kind, num, args.seed).fit(train_df[columns], train_df["fertilizer"])
            val = df.iloc[va]
            pred = m.predict(val[columns])
            clean_acc.append(accuracy_score(val["fertilizer"], pred))
            f1s.append(f1_score(val["fertilizer"], pred, average="macro"))
            wrong = shuffle_soil(val, 0.2, rng)
            wrong_acc.append(accuracy_score(val["fertilizer"], m.predict(wrong[columns])))
        results[kind] = {
            "accuracy": round(float(np.mean(clean_acc)), 4), "accuracy_std": round(float(np.std(clean_acc)), 4),
            "macro_f1": round(float(np.mean(f1s)), 4),
            "accuracy_with_20pct_wrong_soil": round(float(np.mean(wrong_acc)), 4),
        }
        r = results[kind]
        print(f"  {kind:14} acc {r['accuracy']:.3f} ± {r['accuracy_std']:.3f}   "
              f"macro-F1 {r['macro_f1']:.3f}   with 20% wrong soil {r['accuracy_with_20pct_wrong_soil']:.3f}")
    best = max(results, key=lambda k: results[k]["accuracy"])

    final_df = with_soil_noise(df, args.soil_noise, rng)
    final = make_pipeline(best, num, args.seed).fit(final_df[columns], final_df["fertilizer"])
    scale = decide_scale(df, args.scale)
    print(f"Best: {best}. N/P/K scale handling: {scale}")
    metrics = {
        "model": best, "features": columns, "rows": int(len(df)), "folds": folds,
        "candidates": results, "soil_noise": args.soil_noise,
        "smallest_class": int(counts.min()), "top_features": top_features(final, columns),
        "warning": "Small dataset: cross-validated scores have wide error bars." if len(df) < 500 else "",
    }
    save_bundle("fertilizer", {
        "kind": "fertilizer", "model": final, "features": num, "columns": columns,
        "classes": [str(c) for c in final.named_steps["clf"].classes_],
        "crops": sorted(df["crop"].unique().tolist()), "soils": sorted(df["soil_type"].unique().tolist()),
        "quantiles": nutrient_quantiles(df), "scale": scale, "medians": df[num].median().to_dict(),
    }, metrics)


if __name__ == "__main__":
    main()

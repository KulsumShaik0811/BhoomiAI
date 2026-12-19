"""Train the soil-photo ensemble that won the benchmark and save it for the app.

    python scripts/benchmark_soil.py          # first: it caches the embeddings this script reuses
    python scripts/train_soil_ensemble.py

Fits one classifier on each backbone's embeddings plus the colour/texture forest on ALL photos, and writes
models/soil_ensemble.joblib. The app uses it first, then falls back to the fine-tuned CNN, then the baseline.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark_soil import DEFAULT_ARCHS, EXT, NATIVE_SIZE, cached_embeddings  # same folder as this script
from bhoomi_ml.benchmark import make_forest, make_logreg
from bhoomi_ml.common import DATA_IMAGES, DATA_IMAGES_CLEAN, load_json, REPORTS_DIR
from bhoomi_ml.features import extract, read_image
from bhoomi_ml.training import save_bundle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=None)
    ap.add_argument("--archs", nargs="+", default=DEFAULT_ARCHS, help="must match the benchmark run")
    ap.add_argument("--no-tta", action="store_true")
    args = ap.parse_args()

    src = Path(args.data) if args.data else (DATA_IMAGES_CLEAN if DATA_IMAGES_CLEAN.is_dir() else DATA_IMAGES)
    paths, y = [], []
    for d in sorted(p for p in src.iterdir() if p.is_dir()):
        for f in sorted(d.rglob("*")):
            if f.suffix.lower() in EXT:
                paths.append(f)
                y.append(d.name)
    y = np.array(y)
    print(f"{len(paths)} photos, {len(set(y))} classes")

    members = []
    for arch in args.archs:
        size = NATIVE_SIZE.get(arch, 224)
        X = cached_embeddings(arch, paths, size, not args.no_tta, DATA_IMAGES.parent / "embeddings")
        members.append({"arch": arch, "img": size, "model": make_logreg().fit(X, y)})
        print(f"  fitted {arch}")
    colour = make_forest().fit(np.vstack([extract(read_image(p)) for p in paths]), y)

    bench = load_json(REPORTS_DIR / "soil_benchmark.json") or {}
    cv = (bench.get("results") or {}).get("vote_all+colour")
    save_bundle("soil_ensemble", {
        "kind": "soil_ensemble", "classes": [str(c) for c in sorted(set(y))], "members": members,
        "colour_model": colour, "tta": not args.no_tta,
    }, {"photos": len(paths), "per_class": {c: int((y == c).sum()) for c in sorted(set(y))},
        "cross_validated": cv})
    print("The app will use it after you restart uvicorn (or call POST /soil/ml/reload).")


if __name__ == "__main__":
    main()

"""Compare ways of classifying soil photos, fairly, on ALL your photos.

    python scripts/prepare_images.py                       # once, if data/images_clean is missing
    python scripts/benchmark_soil.py                       # about 15 to 40 minutes on a laptop CPU
    python scripts/benchmark_soil.py --archs efficientnet_b0 resnet50 convnext_tiny efficientnet_v2_s

What it does
1. Finds near-duplicate photos (and photos filed under two soil types) and keeps every duplicate group on one
   side of each split, so copies cannot leak from training into testing.
2. Turns each photo into an embedding with several pretrained networks (frozen, flips averaged), plus the
   colour/texture features the baseline uses. Embeddings are cached in data/embeddings, so re-runs are fast.
3. Trains a simple classifier on each, scores it with 5-fold grouped cross-validation over every photo, then tries
   soft-voting ensembles of the best ones.
4. Writes reports/soil_benchmark.json and reports/soil_benchmark.md, and a confusion matrix of the best model.

Read the "95% interval" column: differences smaller than the interval are noise, not improvements.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.benchmark import (duplicate_groups, make_forest, make_logreg, oof_probabilities, soft_vote, summarise,
                                 wilson_interval)
from bhoomi_ml.common import DATA_IMAGES, DATA_IMAGES_CLEAN, REPORTS_DIR, ensure_dirs, load_json, save_json
from bhoomi_ml.features import extract, read_image
from bhoomi_ml.training import save_confusion_png

EXT = {".jpg", ".jpeg", ".png"}
DEFAULT_ARCHS = ["efficientnet_b0", "resnet50", "convnext_tiny", "mobilenet_v3_large"]
NATIVE_SIZE = {"efficientnet_v2_s": 384}


def _strip_head(model):
    """Replace the final classification layer with identity so the network outputs its embedding."""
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


def embed(arch, paths, img, batch=32, tta=True):
    import torch
    from PIL import Image
    from torchvision import models, transforms as T

    model = _strip_head(models.get_model(arch, weights="DEFAULT")).eval()
    tf = T.Compose([T.Resize((img, img)), T.ToTensor(), T.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))])
    out = []
    with torch.inference_mode():
        for i in range(0, len(paths), batch):
            xs = []
            for p in paths[i:i + batch]:
                with Image.open(p) as im:
                    xs.append(tf(im.convert("RGB")))
            x = torch.stack(xs)
            views = [x, x.flip(-1), x.flip(-2)] if tta else [x]  # soil has no "up": flips are free extra views
            out.append(torch.stack([model(v) for v in views]).mean(0).numpy())
            print(f"\r  {arch}: {min(i + batch, len(paths))}/{len(paths)}", end="", flush=True)
    print()
    return np.vstack(out)


def cached_embeddings(arch, paths, img, tta, cache_dir):
    cache_dir.mkdir(parents=True, exist_ok=True)
    f = cache_dir / f"{arch}_{img}_{'tta' if tta else 'plain'}.npz"
    names = np.array([str(p) for p in paths])
    if f.is_file():
        z = np.load(f, allow_pickle=False)
        if len(z["names"]) == len(names) and (z["names"] == names).all():
            print(f"  {arch}: using cached embeddings")
            return z["X"]
    t0 = time.time()
    X = embed(arch, paths, img, tta=tta)
    np.savez_compressed(f, X=X, names=names)
    print(f"  {arch}: {X.shape[1]} features, {time.time() - t0:.0f}s")
    return X


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=None)
    ap.add_argument("--archs", nargs="+", default=DEFAULT_ARCHS)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--no-tta", action="store_true", help="skip the flipped views (3x faster, slightly less accurate)")
    ap.add_argument("--dup-bits", type=int, default=12, help="max differing bits (of 256) to call two photos duplicates")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    try:
        import torch  # noqa: F401
        import torchvision  # noqa: F401
    except ImportError as exc:
        raise SystemExit(f"{exc}\nInstall PyTorch first: pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu")
    ensure_dirs()

    src = Path(args.data) if args.data else (DATA_IMAGES_CLEAN if DATA_IMAGES_CLEAN.is_dir() else DATA_IMAGES)
    dirs = sorted(p for p in src.iterdir() if p.is_dir()) if src.is_dir() else []
    paths, y = [], []
    for d in dirs:
        for f in sorted(d.rglob("*")):
            if f.suffix.lower() in EXT:
                paths.append(f)
                y.append(d.name)
    if len(set(y)) < 2:
        raise SystemExit(f"No class folders with photos in {src}")
    y = np.array(y)
    classes = sorted(set(y))
    counts = {c: int((y == c).sum()) for c in classes}
    print(f"{len(paths)} photos, {counts}")

    print("Looking for duplicate photos...")
    groups, dup = duplicate_groups(paths, y, max_bits=args.dup_bits)
    print(f"  {dup['groups_with_copies']} groups of near-identical photos ({dup['photos_in_copy_groups']} photos), "
          f"largest group {dup['largest_group']}, same photo in two classes: {dup.get('cross_class_pairs', 0)}")
    for a, b in dup.get("cross_class_examples", []):
        print(f"    check: {a}  <->  {b}")

    print("Colour and texture features...")
    cf = [extract(read_image(p)) for p in paths]
    colour = np.vstack(cf)

    members = {}  # name -> (features, model factory)
    members["colour_texture_rf"] = (colour, make_forest)
    emb = {}
    for arch in args.archs:
        try:
            emb[arch] = cached_embeddings(arch, paths, NATIVE_SIZE.get(arch, 224), not args.no_tta, DATA_IMAGES.parent / "embeddings")
        except Exception as exc:  # one failing download should not lose the others
            print(f"  skipping {arch}: {exc}")
            continue
        members[f"{arch}_lr"] = (emb[arch], make_logreg)
    if len(emb) > 1:
        members["all_embeddings_lr"] = (np.hstack(list(emb.values())), make_logreg)
    if emb:
        members["all_embeddings+colour_lr"] = (np.hstack(list(emb.values()) + [colour]), make_logreg)

    print(f"\n{args.folds}-fold grouped cross-validation on every photo...")
    results, oof = {}, {}
    for name, (X, factory) in members.items():
        t0 = time.time()
        probs, folds = oof_probabilities(X, y, groups, factory, n_splits=args.folds, seed=args.seed)
        oof[name] = probs
        results[name] = summarise(probs, y, classes, folds)
        print(f"  {name:28s} accuracy {results[name]['accuracy']:.3f}  macro-F1 {results[name]['macro_f1']:.3f}  ({time.time() - t0:.0f}s)")

    # soft-voting ensembles of the best single models
    singles = sorted((n for n in results if not n.startswith("all_")), key=lambda n: -results[n]["accuracy"])
    for k in (2, 3):
        if len(singles) >= k:
            name = f"vote_top{k}"
            oof[name] = soft_vote([oof[n] for n in singles[:k]])
            results[name] = summarise(oof[name], y, classes)
            results[name]["members"] = singles[:k]
            print(f"  {name:28s} accuracy {results[name]['accuracy']:.3f}  macro-F1 {results[name]['macro_f1']:.3f}  {singles[:k]}")
    emb_names = [n for n in results if n.endswith("_lr") and not n.startswith("all_")]
    if len(emb_names) >= 2:
        oof["vote_all_embeddings"] = soft_vote([oof[n] for n in emb_names])
        results["vote_all_embeddings"] = summarise(oof["vote_all_embeddings"], y, classes)
        results["vote_all_embeddings"]["members"] = emb_names
        # same, plus the colour model: soil colour is a strong cue the networks may under-use
        oof["vote_all+colour"] = soft_vote([oof[n] for n in emb_names] + [oof["colour_texture_rf"]])
        results["vote_all+colour"] = summarise(oof["vote_all+colour"], y, classes)
        results["vote_all+colour"]["members"] = emb_names + ["colour_texture_rf"]

    ranked = sorted(results.items(), key=lambda kv: (-kv[1]["accuracy"], -kv[1]["macro_f1"]))
    best_name, best = ranked[0]

    ref = load_json(REPORTS_DIR / "soil_cnn_metrics.json") or {}
    ref_note = ""
    if "test_acc" in ref:
        n_ref = round(sum(ref.get("per_class", {}).values()) * 0.15) or 180
        lo, hi = wilson_interval(round(ref["test_acc"] * n_ref), n_ref)
        ref_note = (f"Fine-tuned {ref.get('arch', 'CNN')} from train_soil_cnn.py: test accuracy {ref['test_acc']:.3f} on about {n_ref} photos "
                    f"(95% interval {lo:.3f} to {hi:.3f}), a single split, so only roughly comparable.")

    lines = ["# Soil photo model benchmark", "",
             f"{len(paths)} photos, {len(classes)} classes. Scored by {args.folds}-fold grouped cross-validation "
             f"(duplicates kept together). Duplicate groups found: {dup['groups_with_copies']}; same photo in two classes: {dup.get('cross_class_pairs', 0)}.", "",
             "| Model | Accuracy | 95% interval | Macro-F1 | Balanced acc. |", "|---|---|---|---|---|"]
    for name, r in ranked:
        lines.append(f"| {name} | {r['accuracy']:.3f} | {r['ci95'][0]:.3f} to {r['ci95'][1]:.3f} | {r['macro_f1']:.3f} | {r['balanced_accuracy']:.3f} |")
    lines += ["", f"**Best:** {best_name} (accuracy {best['accuracy']:.3f}). Per-class recall: {best['recall_per_class']}", ""]
    if ref_note:
        lines.append(ref_note)
    (REPORTS_DIR / "soil_benchmark.md").write_text("\n".join(lines), encoding="utf-8")
    save_json(REPORTS_DIR / "soil_benchmark.json", {"photos": len(paths), "per_class": counts, "duplicates": dup,
                                                    "folds": args.folds, "results": results, "reference": ref_note})
    pred = np.asarray(classes)[oof[best_name].argmax(1)]
    save_confusion_png(y, pred, classes, REPORTS_DIR / "soil_benchmark_confusion.png", f"Best: {best_name} (cross-validated)")

    print("\n" + "\n".join(lines[-8:]))
    print("\nSaved reports/soil_benchmark.md, soil_benchmark.json, soil_benchmark_confusion.png")
    print("Send me reports/soil_benchmark.md and I will build the winner into the app.")


if __name__ == "__main__":
    main()

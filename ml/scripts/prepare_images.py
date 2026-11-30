"""Validate and clean the soil photos.

Put photos in ml/data/images/<class_name>/*.jpg  (one folder per soil type), then run:

    python scripts/prepare_images.py

Writes cleaned copies to ml/data/images_clean/<class_name>/ and reports/image_quality.json.
It drops unreadable files, tiny images and exact duplicates, and shrinks big photos to 512 px
on the longest side (training resizes to 224 px anyway). Class folder names should be soil
types such as black, red, alluvial, laterite, sandy, loamy, clay, so photos can be merged
with the lab values.
"""

import argparse
import hashlib
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import DATA_IMAGES, DATA_IMAGES_CLEAN, REPORTS_DIR, canonical_soil, save_json
from bhoomi_ml.features import read_image

EXT = {".jpg", ".jpeg", ".png"}
MIN_SIDE, MAX_SIDE = 64, 512


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default=str(DATA_IMAGES))
    ap.add_argument("--dst", default=str(DATA_IMAGES_CLEAN))
    args = ap.parse_args()
    src, dst = Path(args.src), Path(args.dst)

    classes = sorted(p for p in src.iterdir() if p.is_dir()) if src.is_dir() else []
    if not classes:
        raise SystemExit(f"No class folders in {src}. Create one folder per soil type and put photos inside.")

    seen: dict[str, str] = {}
    report = {}
    for cdir in classes:
        stats = {"found": 0, "kept": 0, "unreadable": 0, "too_small": 0, "duplicates": 0}
        out_dir = dst / cdir.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted(cdir.rglob("*")):
            if f.suffix.lower() not in EXT or not f.is_file():
                continue
            stats["found"] += 1
            digest = hashlib.md5(f.read_bytes()).hexdigest()
            if digest in seen:
                stats["duplicates"] += 1
                continue
            seen[digest] = str(f)
            img = read_image(f)
            if img is None:
                stats["unreadable"] += 1
                continue
            h, w = img.shape[:2]
            if min(h, w) < MIN_SIDE:
                stats["too_small"] += 1
                continue
            scale = MAX_SIDE / max(h, w)
            if scale < 1:
                img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(out_dir / f"{digest[:12]}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
            stats["kept"] += 1
        stats["recognised_soil_type"] = canonical_soil(cdir.name)
        report[cdir.name] = stats
        flag = "" if stats["recognised_soil_type"] else "   <- name not recognised, cannot be merged with lab values"
        print(f"{cdir.name:20} kept {stats['kept']:4} of {stats['found']:4}  "
              f"(unreadable {stats['unreadable']}, small {stats['too_small']}, duplicate {stats['duplicates']}){flag}")
        if 0 < stats["kept"] < 50:
            print(f"{'':20} warning: under 50 photos; the CNN will overfit, so add more or use more augmentation")

    save_json(REPORTS_DIR / "image_quality.json", report)
    print(f"Wrote cleaned images to {dst}")


if __name__ == "__main__":
    main()

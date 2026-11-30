"""Clean the raw CSV datasets and write ml/data/processed/*.csv plus reports/data_quality.json.

    python scripts/prepare_data.py                       # uses default file names in data/raw/
    python scripts/prepare_data.py --crop data/raw/my_crops.csv --crop-rename "Crop Name=crop"

Default file names in data/raw/:
    crop_recommendation.csv   columns like N, P, K, temperature, humidity, ph, rainfall, label
    fertilizer.csv            columns like Temparature, Humidity, Moisture, Soil Type, Crop Type, Nitrogen, Potassium, Phosphorous, Fertilizer Name
    agrinet.csv               rice soil-fertility data with Target_Urea / Target_DAP / Target_MOP columns
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import CROP_FEATURES, DATA_PROCESSED, DATA_RAW, REPORTS_DIR, ensure_dirs, save_json
from bhoomi_ml.prep import (
    canonicalise_categories, class_balance, clean_numeric, decide_scale, load_table, require,
)


def prep_crop(path, rename):
    df = load_table(path, rename)
    require(df, CROP_FEATURES["app"] + ["crop"], "Crop dataset")
    numeric = [c for c in CROP_FEATURES["full"] if c in df]
    df, rep = clean_numeric(df, numeric, ["crop"])
    df = canonicalise_categories(df)
    rep.update(class_balance(df["crop"]), features=numeric, scale_decision=decide_scale(df))
    df.to_csv(DATA_PROCESSED / "crop.csv", index=False)
    return rep


def prep_fertilizer(path, rename):
    df = load_table(path, rename)
    require(df, ["nitrogen", "phosphorus", "potassium", "soil_type", "crop", "fertilizer"], "Fertilizer dataset")
    numeric = [c for c in ("nitrogen", "phosphorus", "potassium", "moisture", "temperature", "humidity") if c in df]
    df, rep = clean_numeric(df, numeric, ["soil_type", "crop", "fertilizer"])
    df = canonicalise_categories(df)
    rep.update(class_balance(df["fertilizer"]), features=numeric, scale_decision=decide_scale(df))
    rep["soil_types"] = sorted(df["soil_type"].unique().tolist())
    df.to_csv(DATA_PROCESSED / "fertilizer.csv", index=False)
    return rep


def prep_dose(path, rename):
    df = load_table(path, rename)
    targets = [c for c in df.columns if str(c).startswith("target_")]
    if not targets:
        raise SystemExit(f"Dose dataset: no column starting with 'target_'. Columns found: {list(df.columns)}")
    require(df, ["nitrogen", "phosphorus", "potassium", "ph"], "Dose dataset")
    numeric = [c for c in ("nitrogen", "phosphorus", "potassium", "ph", "organic_carbon", "ec") if c in df] + targets
    df, rep = clean_numeric(df, numeric, [])
    rep.update(features=numeric, targets=targets, scale_decision=decide_scale(df))
    df.to_csv(DATA_PROCESSED / "dose.csv", index=False)
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crop", default=str(DATA_RAW / "crop_recommendation.csv"))
    ap.add_argument("--fertilizer", default=str(DATA_RAW / "fertilizer.csv"))
    ap.add_argument("--dose", default=str(DATA_RAW / "agrinet.csv"))
    ap.add_argument("--crop-rename", nargs="*", default=[], metavar="OLD=NEW")
    ap.add_argument("--fert-rename", nargs="*", default=[], metavar="OLD=NEW")
    ap.add_argument("--dose-rename", nargs="*", default=[], metavar="OLD=NEW")
    args = ap.parse_args()

    ensure_dirs()
    report, any_done = {}, False
    for name, fn, path, rn in [
        ("crop", prep_crop, args.crop, args.crop_rename),
        ("fertilizer", prep_fertilizer, args.fertilizer, args.fert_rename),
        ("dose", prep_dose, args.dose, args.dose_rename),
    ]:
        if not Path(path).is_file():
            print(f"[skip] {name}: {path} not found")
            continue
        report[name] = fn(path, rn)
        any_done = True
        r = report[name]
        print(f"[ok]   {name}: {r['rows_in']} rows -> {r['rows_out']} "
              f"(missing {r['dropped_missing']}, duplicates {r['dropped_duplicates']}, out-of-range {r['dropped_out_of_range']}); "
              f"N/P/K scale: {r['scale_decision']}")
        if r.get("min_per_class", 99) < 30:
            print(f"       warning: smallest class has only {r['min_per_class']} rows; expect unstable results")
    if not any_done:
        raise SystemExit("No datasets found. Put the CSV files in ml/data/raw/ (see ml/README.md).")
    save_json(REPORTS_DIR / "data_quality.json", report)
    print("Wrote data/processed/*.csv and reports/data_quality.json")


if __name__ == "__main__":
    main()

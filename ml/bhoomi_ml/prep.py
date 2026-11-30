"""Loading and cleaning tabular datasets."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ALIASES, BOUNDS, LOW_HIGH, NUTRIENTS, canonical_crop, canonical_soil, norm_name


def load_table(path: str | Path, rename: list[str] | None = None) -> pd.DataFrame:
    """Read a CSV and rename its columns to the names used in this project.

    rename: extra mappings as "their_column=our_column" for columns the built-in aliases miss.
    """
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f"File not found: {path}\nDownload the dataset and put the CSV there (see ml/README.md).")
    df = pd.read_csv(path)
    extra = {}
    for pair in rename or []:
        old, _, new = pair.partition("=")
        extra[norm_name(old)] = new.strip()
    names = [norm_name(c) for c in df.columns]
    final = [extra.get(n) or ALIASES.get(n, n) for n in names]
    dupes = sorted({n for n in final if final.count(n) > 1})
    if dupes:
        raise SystemExit(f"Two columns map to the same name {dupes}. Columns found: {list(df.columns)}")
    df.columns = final

    for col in ("crop", "soil_type"):
        if col in df:
            df[col] = df[col].astype(str).str.strip().str.lower()
    if "fertilizer" in df:
        df["fertilizer"] = df["fertilizer"].astype(str).str.strip()
    return df


def require(df: pd.DataFrame, cols: list[str], what: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise SystemExit(
            f"{what}: missing column(s) {missing}.\nColumns found after renaming: {list(df.columns)}\n"
            f"Use --rename \"their_name={missing[0]}\" for columns with other names."
        )


def clean_numeric(df: pd.DataFrame, numeric: list[str], keep: list[str]) -> tuple[pd.DataFrame, dict]:
    """Keep needed columns, coerce numbers, drop empty/duplicate/impossible rows. Returns (df, report)."""
    report = {"rows_in": int(len(df))}
    df = df[[c for c in dict.fromkeys(numeric + keep) if c in df.columns]].copy()
    for c in numeric:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    before = len(df)
    df = df.dropna()
    report["dropped_missing"] = int(before - len(df))

    before = len(df)
    df = df.drop_duplicates()
    report["dropped_duplicates"] = int(before - len(df))

    before = len(df)
    for c in numeric:
        lo, hi = BOUNDS.get(c, (float("-inf"), float("inf")))
        df = df[(df[c] >= lo) & (df[c] <= hi)]
    report["dropped_out_of_range"] = int(before - len(df))

    report["rows_out"] = int(len(df))
    return df.reset_index(drop=True), report


def class_balance(series: pd.Series) -> dict:
    counts = series.value_counts()
    return {
        "classes": int(counts.size),
        "min_per_class": int(counts.min()) if counts.size else 0,
        "max_per_class": int(counts.max()) if counts.size else 0,
        "counts": {str(k): int(v) for k, v in counts.items()},
    }


def nutrient_quantiles(df: pd.DataFrame) -> dict:
    out = {}
    for n in NUTRIENTS:
        if n in df:
            s = df[n]
            out[n] = {
                "q33": float(s.quantile(0.33)), "q67": float(s.quantile(0.67)),
                "min": float(s.min()), "max": float(s.max()),
            }
    return out


def decide_scale(df: pd.DataFrame, mode: str = "auto") -> str:
    """'none' when the dataset's N/P/K already look like soil health card units, else 'quantile'."""
    if mode in ("none", "quantile"):
        return mode
    cols = [n for n in NUTRIENTS if n in df]
    if not cols:
        return "none"
    in_card_range = 0
    for n in cols:
        lo, hi = LOW_HIGH[n]
        med = float(df[n].median())
        in_card_range += int(lo * 0.5 <= med <= hi * 1.5)  # median within a generous card-sized band
    return "none" if in_card_range == len(cols) else "quantile"


def canonicalise_categories(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "soil_type" in df:
        df["soil_type"] = [canonical_soil(s) or s for s in df["soil_type"]]
    if "crop" in df:
        df["crop"] = [canonical_crop(c) for c in df["crop"]]
    return df

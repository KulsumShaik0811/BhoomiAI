"""Generate FAKE data in the same layout as the real datasets, to test the pipeline end to end.

    python scripts/make_synthetic.py

The numbers and images are random. NEVER report results from this data. It exists so you can run
every script before the real datasets are downloaded. Column names copy the real public datasets
(including their spelling quirks) to exercise the renaming code.
"""

import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.common import DATA_IMAGES, DATA_RAW, ensure_dirs

CROPS = ["rice", "maize", "chickpea", "kidneybeans", "pigeonpeas", "mothbeans", "mungbean", "blackgram", "lentil",
         "pomegranate", "banana", "mango", "grapes", "watermelon", "muskmelon", "apple", "orange", "papaya",
         "coconut", "cotton", "jute", "coffee"]
FERTS = ["Urea", "DAP", "14-35-14", "28-28", "17-17-17", "20-20", "10-26-26"]
SOILS = ["Sandy", "Loamy", "Black", "Red", "Clayey"]
FERT_CROPS = ["Maize", "Sugarcane", "Cotton", "Tobacco", "Paddy", "Barley", "Wheat", "Millets", "Oil seeds", "Pulses", "Ground Nuts"]


def crop_csv(rng):
    rows = []
    for i, crop in enumerate(CROPS):
        m = rng.uniform([5, 5, 5, 15, 30, 4.8, 40], [130, 140, 200, 35, 95, 7.8, 250])
        for _ in range(100):
            v = m * rng.normal(1.0, 0.12, 7)
            rows.append(dict(N=v[0], P=v[1], K=v[2], temperature=v[3], humidity=min(v[4], 100), ph=min(v[5], 13.9),
                             rainfall=v[6], label=crop))
    pd.DataFrame(rows).round(3).to_csv(DATA_RAW / "crop_recommendation.csv", index=False)


def fertilizer_csv(rng, n=400):
    rows = []
    for _ in range(n):
        N, P, K = rng.integers(4, 43), rng.integers(0, 43), rng.integers(0, 20)
        soil = rng.integers(len(SOILS))
        pattern = int(N < 18) + 2 * int(P < 18) + 4 * int(K < 8)  # which nutrients are low
        fert = (pattern + soil // 2) % len(FERTS)
        if rng.random() < 0.08:
            fert = rng.integers(len(FERTS))
        rows.append({"Temparature": rng.integers(25, 38), "Humidity ": rng.integers(50, 73), "Moisture": rng.integers(25, 65),
                     "Soil Type": SOILS[soil], "Crop Type": FERT_CROPS[rng.integers(len(FERT_CROPS))],
                     "Nitrogen": N, "Potassium": K, "Phosphorous": P, "Fertilizer Name": FERTS[fert]})
    pd.DataFrame(rows).to_csv(DATA_RAW / "fertilizer.csv", index=False)


def agrinet_csv(rng, n=258):
    N, P, K = rng.uniform(120, 320, n), rng.uniform(5, 40, n), rng.uniform(80, 320, n)
    df = pd.DataFrame({"pH": rng.uniform(5.5, 8.8, n), "EC": rng.uniform(0.1, 1.5, n), "OC": rng.uniform(0.2, 1.0, n),
                       "N": N, "P": P, "K": K})
    df["Target_Urea"] = np.clip((4.0 * 5.5 * 20 - 0.55 * N) * 0.9 + rng.normal(0, 1, n), 0, None)  # STCR-style: linear
    df["Target_DAP"] = np.clip(120 - 2.2 * P + rng.normal(0, 1, n), 0, None)
    df["Target_MOP"] = np.clip(90 - 0.25 * K + rng.normal(0, 1, n), 0, None)
    df.round(3).to_csv(DATA_RAW / "agrinet.csv", index=False)


def images(rng, per_class=50):
    spec = {  # name: (BGR base colour, blur sigma, noise amplitude)
        "black": ((45, 45, 50), 1.2, 22), "red": ((60, 80, 150), 2.0, 28), "alluvial": ((105, 135, 165), 1.5, 18),
        "sandy": ((140, 180, 205), 0.6, 35), "clay": ((70, 95, 120), 3.0, 14),
    }
    for name, (bgr, sigma, amp) in spec.items():
        out = DATA_IMAGES / name
        out.mkdir(parents=True, exist_ok=True)
        for i in range(per_class):
            base = np.array(bgr, np.float32) * rng.uniform(0.8, 1.2)
            noise = cv2.GaussianBlur(rng.normal(0, 1, (256, 256, 3)).astype(np.float32), (0, 0), sigma) * amp * 3
            light = np.linspace(rng.uniform(0.85, 1.0), rng.uniform(1.0, 1.15), 256, dtype=np.float32)[None, :, None]
            img = np.clip((base + noise) * light, 0, 255).astype(np.uint8)
            cv2.imwrite(str(out / f"{name}_{i:03d}.jpg"), img)


def main():
    ensure_dirs()
    rng = np.random.default_rng(0)
    crop_csv(rng)
    fertilizer_csv(rng)
    agrinet_csv(rng)
    images(rng)
    print(f"Wrote synthetic CSVs to {DATA_RAW} and images to {DATA_IMAGES}")


if __name__ == "__main__":
    main()

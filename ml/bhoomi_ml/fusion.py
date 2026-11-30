"""Merging the photo with the lab values.

No public dataset pairs soil photos with lab readings, so the two are merged at prediction
time, not in a single trained network:

* Photo -> soil-type probabilities (CNN, or the colour/texture baseline).
* Fertilizer model: trained WITH soil type as an input. At prediction time we average its
  output over the photo model's soil-type probabilities, so a doubtful photo gives a hedged answer.
* Crop model: the public crop datasets have no soil type, so the photo's soil type re-weights
  the crop probabilities with an agronomic prior (the table below).

The table is a starting point from general agronomy. Have an agronomist or your mentor confirm it.
"""

from __future__ import annotations

SOIL_CROP_SUITABILITY = {
    "alluvial": ["rice", "maize", "jute", "banana", "lentil", "chickpea", "mungbean", "papaya"],
    "black": ["cotton", "chickpea", "pigeonpeas", "maize", "grapes", "orange", "pomegranate", "blackgram", "mungbean"],
    "red": ["pigeonpeas", "mothbeans", "mungbean", "blackgram", "mango", "pomegranate", "maize", "orange"],
    "laterite": ["coffee", "coconut", "mango", "banana"],
    "sandy": ["watermelon", "muskmelon", "mothbeans", "coconut", "pomegranate"],
    "loamy": ["maize", "banana", "papaya", "grapes", "apple", "orange", "mango", "lentil", "chickpea", "kidneybeans"],
    "clay": ["rice", "jute", "banana"],
}


def apply_soil_prior(crop_probs: dict[str, float], soil_probs: dict[str, float], boost: float = 0.6):
    """Re-weight crop probabilities by how well each crop suits the (uncertain) soil type.

    factor(crop) = 1 + boost * P(soil is a type that suits the crop)
    Returns (new_probs normalised, applied: bool). Skipped if no soil class is recognised.
    """
    known = {s: p for s, p in soil_probs.items() if s in SOIL_CROP_SUITABILITY}
    total = sum(known.values())
    if total <= 0:
        return dict(crop_probs), False
    known = {s: p / total for s, p in known.items()}

    out = {}
    for crop, p in crop_probs.items():
        suit = sum(w for s, w in known.items() if crop in SOIL_CROP_SUITABILITY[s])
        out[crop] = p * (1.0 + boost * suit)
    z = sum(out.values()) or 1.0
    return {c: v / z for c, v in out.items()}, True

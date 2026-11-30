"""Rule-based soil analysis from lab values.

Ratings follow the ranges commonly used on Indian Soil Health Cards (ICAR / state soil
testing labs). They are the baseline for the recommendation engine, and the benchmark the
trained model will later be compared against. Check the exact cut-offs with your mentor
or local agricultural university before publishing, because some states use their own.

    Nitrogen   (available N, alkaline permanganate)  kg/ha  low < 280   high > 560
    Phosphorus (available P, Olsen)                  kg/ha  low < 10    high > 25
    Potassium  (available K, ammonium acetate)       kg/ha  low < 108   high > 280
    Organic carbon                                    %      low < 0.5   high > 0.75
    pH                                                       see PH_BANDS below

The app collects organic *matter*; organic carbon = organic matter / 1.724 (Van Bemmelen factor).
"""

from dataclasses import dataclass

OM_TO_OC = 1.724

# (low_below, high_above) for each nutrient
THRESHOLDS = {
    "nitrogen": (280.0, 560.0),
    "phosphorus": (10.0, 25.0),
    "potassium": (108.0, 280.0),
    "organic_carbon": (0.5, 0.75),
}

# (upper bound, key, label), checked in order
PH_BANDS = [
    (5.5, "strongly_acidic", "Strongly acidic"),
    (6.5, "acidic", "Acidic"),
    (7.5, "neutral", "Neutral"),
    (8.5, "alkaline", "Alkaline"),
    (float("inf"), "strongly_alkaline", "Strongly alkaline"),
]

LEVEL_POINTS = {"low": 40, "medium": 75, "high": 100}
PH_POINTS = {"strongly_acidic": 35, "acidic": 70, "neutral": 100, "alkaline": 70, "strongly_alkaline": 35}

NUTRIENT_LABELS = {
    "nitrogen": "Nitrogen (N)",
    "phosphorus": "Phosphorus (P)",
    "potassium": "Potassium (K)",
    "organic_matter": "Organic matter",
}

# Qualitative advice only. Exact doses depend on the crop and yield target, which the
# recommendation engine will add once a crop is chosen.
NUTRIENT_ADVICE = {
    "nitrogen": {
        "low": "Nitrogen is low. Plan a nitrogen source such as urea in split doses, and add compost or green manure. Legume crops in the rotation also help.",
        "high": "Nitrogen is high. Skip extra nitrogen fertilizer this season to avoid waste and leaching.",
    },
    "phosphorus": {
        "low": "Phosphorus is low. Apply a phosphorus source such as single super phosphate (SSP) or DAP at sowing, placed near the roots.",
        "high": "Phosphorus is high. You can skip phosphorus fertilizer for now.",
    },
    "potassium": {
        "low": "Potassium is low. Apply muriate of potash (MOP), and return crop residues to the field where possible.",
        "high": "Potassium is high. Potassium fertilizer is not needed now.",
    },
    "organic_matter": {
        "low": "Organic matter is low. Add farmyard manure or compost, grow green manure crops, and keep crop residues in the field.",
        "high": "Organic matter is good. Keep adding residues and compost to maintain it.",
    },
}

PH_ADVICE = {
    "strongly_acidic": "Soil is strongly acidic. Liming (agricultural lime) is usually needed, and nutrient uptake is poor until pH improves.",
    "acidic": "Soil is acidic. Consider light liming and organic manure, and choose acid-tolerant crops.",
    "neutral": "pH is in the ideal range for most crops.",
    "alkaline": "Soil is alkaline. Add organic matter, and consider gypsum or elemental sulphur if the problem is persistent.",
    "strongly_alkaline": "Soil is strongly alkaline. Gypsum, organic matter and good drainage are needed. Have the soil checked for salinity or sodicity.",
}


@dataclass
class Rating:
    key: str  # nitrogen | phosphorus | potassium | organic_matter | ph
    label: str
    value: float
    unit: str
    level: str  # low | medium | high  (for pH: the band key)
    level_label: str
    advice: str


def _level(value: float, low: float, high: float) -> str:
    if value < low:
        return "low"
    if value > high:
        return "high"
    return "medium"


def _ph_band(ph: float) -> tuple[str, str]:
    for upper, key, label in PH_BANDS:
        if ph <= upper:
            return key, label
    raise AssertionError("unreachable")  # the last band is unbounded


def _nutrient_rating(key: str, value: float) -> Rating:
    low, high = THRESHOLDS[key]
    level = _level(value, low, high)
    advice = NUTRIENT_ADVICE[key].get(level, f"{NUTRIENT_LABELS[key]} is in the medium range. Maintain with balanced fertilizer.")
    return Rating(key, NUTRIENT_LABELS[key], value, "kg/ha", level, level.capitalize(), advice)


def _health_label(score: int) -> str:
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 55:
        return "Fair"
    return "Poor"


def analyse(*, nitrogen: float, phosphorus: float, potassium: float, ph: float, organic_matter: float, moisture: float) -> dict:
    """Return ratings, a 0-100 soil health score and plain-language advice."""
    organic_carbon = organic_matter / OM_TO_OC

    ratings = [
        _nutrient_rating("nitrogen", nitrogen),
        _nutrient_rating("phosphorus", phosphorus),
        _nutrient_rating("potassium", potassium),
    ]

    om_low, om_high = THRESHOLDS["organic_carbon"]
    om_level = _level(organic_carbon, om_low, om_high)
    ratings.append(
        Rating(
            "organic_matter", NUTRIENT_LABELS["organic_matter"], organic_matter, "%",
            om_level, om_level.capitalize(),
            NUTRIENT_ADVICE["organic_matter"].get(om_level, "Organic matter is medium. Keep adding compost and residues."),
        )
    )

    band, band_label = _ph_band(ph)
    ratings.append(Rating("ph", "pH", ph, "", band, band_label, PH_ADVICE[band]))

    points = [LEVEL_POINTS[r.level] for r in ratings if r.key != "ph"] + [PH_POINTS[band]]
    score = round(sum(points) / len(points))

    # Most urgent first: strongly off-range pH, then nutrients rated low, then the rest.
    def urgency(r: Rating) -> int:
        if r.key == "ph":
            return 0 if r.level in ("strongly_acidic", "strongly_alkaline") else (1 if r.level != "neutral" else 3)
        return 1 if r.level == "low" else 3

    urgent = [r for r in sorted(ratings, key=urgency) if urgency(r) < 3]
    actions = [r.advice for r in urgent]
    # Keys let the app show the same advice in Hindi or Kannada: "<rating>.<level>", e.g. "nitrogen.low", "ph.acidic".
    action_keys = [f"{r.key}.{r.level}" for r in urgent]
    if not actions:
        actions = ["Your soil is in good shape. Maintain it with balanced fertilizer and regular organic matter."]
        action_keys = ["all_good"]

    return {
        "health_score": score,
        "health_label": _health_label(score),
        "ratings": [r.__dict__ for r in ratings],
        "actions": actions,
        "action_keys": action_keys,
        "moisture": moisture,
        "organic_carbon": round(organic_carbon, 2),
        "method": "rules",
    }

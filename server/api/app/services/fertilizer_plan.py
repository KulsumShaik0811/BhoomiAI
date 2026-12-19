"""Fertilizer quantity and cost plan for a crop, from the soil test ratings.

How it works (every step is a plain, checkable rule):
1. Start from a typical recommended dose per crop, in kg of N, P2O5 and K2O per hectare (CROP_DOSE).
2. Adjust each nutrient by the soil test rating: low +25%, medium as is, high -50% (ADJUST),
   the usual Soil Health Card practice of feeding more where the soil is poor and less where it is rich.
3. Turn nutrients into fertilizer bags: DAP (18-46-0) covers phosphorus and gives some nitrogen,
   urea (46% N) covers the rest of the nitrogen, MOP (60% K2O) covers potassium.
4. Multiply by the field area and the prices.

CROP_DOSE holds typical figures for the whole country. They are indicative and NEED confirmation by an
agronomist or the state recommendation for the crop and variety. Prices are approximate defaults the user edits.
"""

HA_PER_ACRE = 0.4047

# kg per hectare: (N, P2O5, K2O)
CROP_DOSE = {
    "paddy": (120, 60, 40),
    "wheat": (120, 60, 40),
    "maize": (120, 60, 40),
    "cotton": (100, 50, 50),
    "sugarcane": (250, 100, 120),
    "millets": (60, 30, 30),
    "pulses": (20, 40, 20),
    "oil seeds": (60, 40, 20),
    "ground nuts": (25, 50, 25),
    "barley": (60, 30, 20),
}
# No plan: tobacco needs a chloride-free potash source and variety-specific doses.
SPECIAL = {"tobacco"}

ADJUST = {"low": 1.25, "medium": 1.0, "high": 0.5}

# Nutrient content of the fertilizers, as a fraction
UREA_N = 0.46
DAP_N, DAP_P2O5 = 0.18, 0.46
MOP_K2O = 0.60

BAG_KG = {"urea": 45, "dap": 50, "mop": 50}
# Approximate prices in rupees per kg. They change, so the app lets the user edit them.
DEFAULT_PRICES = {"urea": 6.0, "dap": 27.0, "mop": 34.0}


def _key(crop: str) -> str:
    return " ".join(str(crop).strip().lower().split())


def plan(crop: str, levels: dict, area_acres: float = 1.0, prices: dict | None = None) -> dict:
    """levels: {"nitrogen": "low|medium|high", "phosphorus": ..., "potassium": ...}"""
    key = _key(crop)
    if key in SPECIAL:
        return {"available": False, "reason_key": "special", "reason": "Tobacco needs a chloride-free potash source and a variety-specific dose. Ask your local agriculture office."}
    if key not in CROP_DOSE:
        return {"available": False, "reason_key": "unsupported", "reason": "No fertilizer plan for this crop yet."}

    price = {**DEFAULT_PRICES, **{k: float(v) for k, v in (prices or {}).items() if v is not None and k in DEFAULT_PRICES}}
    base_n, base_p, base_k = CROP_DOSE[key]
    adj = {
        "nitrogen": ADJUST[levels.get("nitrogen", "medium")],
        "phosphorus": ADJUST[levels.get("phosphorus", "medium")],
        "potassium": ADJUST[levels.get("potassium", "medium")],
    }
    need_n, need_p, need_k = base_n * adj["nitrogen"], base_p * adj["phosphorus"], base_k * adj["potassium"]

    dap = need_p / DAP_P2O5
    urea = max(0.0, need_n - dap * DAP_N) / UREA_N
    mop = need_k / MOP_K2O
    per_ha = {"urea": urea, "dap": dap, "mop": mop}

    ha = area_acres * HA_PER_ACRE
    total = {k: v * ha for k, v in per_ha.items()}
    cost = {k: total[k] * price[k] for k in total}
    r1 = lambda d: {k: round(v, 1) for k, v in d.items()}

    # Cereals and other N-hungry crops: split the urea. A small urea dose goes in all at sowing.
    split_urea = urea > 20
    return {
        "available": True,
        "crop": crop,
        "area_acres": area_acres,
        "target_per_ha": {"n": round(need_n), "p2o5": round(need_p), "k2o": round(need_k)},
        "adjustment": {k: levels.get(k, "medium") for k in adj},
        "per_ha_kg": r1(per_ha),
        "total_kg": r1(total),
        "bags": {k: round(total[k] / BAG_KG[k], 1) for k in total},
        "bag_kg": BAG_KG,
        "prices_per_kg": price,
        "cost": {**{k: round(v) for k, v in cost.items()}, "total": round(sum(cost.values()))},
        "schedule": {"urea_basal_fraction": round(1 / 3, 2) if split_urea else 1.0, "urea_split": split_urea},
        "n_from_dap_kg_per_ha": round(dap * DAP_N, 1),
    }

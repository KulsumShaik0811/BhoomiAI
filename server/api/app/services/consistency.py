"""Compare the ML fertilizer suggestions with the rule-based nutrient ratings and flag disagreements.

The rules follow the Soil Health Card ranges, so they win: the ML model was trained on a very small dataset.
"""

import re

NAMES = {"nitrogen": "nitrogen", "phosphorus": "phosphorus", "potassium": "potassium"}

# Single-nutrient or well-known products. Unknown names are not checked, never guessed.
KNOWN = {
    "urea": {"nitrogen"},
    "dap": {"nitrogen", "phosphorus"},          # 18-46-0
    "ssp": {"phosphorus"},
    "mop": {"potassium"},
    "potash": {"potassium"},
    "muriate of potash": {"potassium"},
}


def supplies(fertilizer: str) -> set[str]:
    """Nutrients a fertilizer name provides: 'DAP' -> N, P; '17-17-17' -> N, P, K; '20-20' -> N, P (20-20-0)."""
    name = fertilizer.strip().lower()
    if name in KNOWN:
        return set(KNOWN[name])
    nums = re.fullmatch(r"(\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))(?:-(\d+(?:\.\d+)?))?", name)
    if nums:
        values = [float(g) if g is not None else 0.0 for g in nums.groups()]  # N-P-K; a missing last number is 0
        return {n for n, v in zip(("nitrogen", "phosphorus", "potassium"), values) if v > 0}
    return set()


def check(ratings: list[dict], suggestions: list[dict]) -> list[dict]:
    """Warnings for the fertilizer suggestions, most important first. Empty when nothing disagrees.

    Each warning is {kind, fertilizer, nutrients, message}: the app translates from kind + nutrients,
    and `message` is the English text (used by the PDF and as a fallback).
    """
    level = {r["key"]: r["level"] for r in ratings if r["key"] in NAMES}
    low = [n for n, lv in level.items() if lv == "low"]
    warnings: list[dict] = []

    for s in suggestions:
        name = s["fertilizer"]
        excess = [n for n in supplies(name) if level.get(n) == "high"]
        if excess:
            warnings.append({
                "kind": "excess", "fertilizer": name, "nutrients": excess,
                "message": f"{name} supplies {' and '.join(excess)}, but your soil test rates "
                           f"{'it' if len(excess) == 1 else 'them'} High. The rule-based advice says "
                           f"{'it is' if len(excess) == 1 else 'they are'} not needed.",
            })

    top = suggestions[0]["fertilizer"] if suggestions else None
    if top and low:
        provided = supplies(top)
        if provided and not (provided & set(low)):
            warnings.append({
                "kind": "uncovered", "fertilizer": top, "nutrients": low,
                "message": f"Your {' and '.join(low)} {'is' if len(low) == 1 else 'are'} rated Low, but {top} does not "
                           f"supply {'it' if len(low) == 1 else 'them'}. Follow the 'What to do' advice for the low nutrients.",
            })
    return warnings

import pytest

from app.services.fertilizer_plan import plan

MEDIUM = {"nitrogen": "medium", "phosphorus": "medium", "potassium": "medium"}


def test_paddy_medium_soil_one_acre():
    p = plan("Paddy", MEDIUM, area_acres=1)
    assert p["available"]
    assert p["target_per_ha"] == {"n": 120, "p2o5": 60, "k2o": 40}
    # 60 kg P2O5 / 0.46 = 130.4 kg DAP, which also gives 23.5 kg N, so urea covers the other 96.5 kg N
    assert p["per_ha_kg"]["dap"] == pytest.approx(130.4, abs=0.1)
    assert p["per_ha_kg"]["urea"] == pytest.approx(209.8, abs=0.1)
    assert p["per_ha_kg"]["mop"] == pytest.approx(66.7, abs=0.1)
    # one acre is 0.4047 ha
    assert p["total_kg"]["dap"] == pytest.approx(130.4 * 0.4047, abs=0.1)


def test_low_rating_adds_25_percent_and_high_halves():
    low = plan("wheat", {**MEDIUM, "nitrogen": "low"})["target_per_ha"]["n"]
    high = plan("wheat", {**MEDIUM, "phosphorus": "high"})["target_per_ha"]["p2o5"]
    assert low == 150
    assert high == 30


def test_cost_uses_default_and_custom_prices():
    default = plan("maize", MEDIUM, area_acres=2)
    custom = plan("maize", MEDIUM, area_acres=2, prices={"urea": 10, "dap": None})
    assert default["prices_per_kg"] == {"urea": 6.0, "dap": 27.0, "mop": 34.0}
    assert custom["prices_per_kg"]["urea"] == 10 and custom["prices_per_kg"]["dap"] == 27.0
    assert custom["cost"]["total"] > default["cost"]["total"]
    assert default["cost"]["total"] == sum(default["cost"][k] for k in ("urea", "dap", "mop")) or abs(
        default["cost"]["total"] - sum(default["cost"][k] for k in ("urea", "dap", "mop"))) <= 2


def test_area_scales_quantities_linearly():
    one, three = plan("cotton", MEDIUM, 1), plan("cotton", MEDIUM, 3)
    assert three["total_kg"]["urea"] == pytest.approx(one["total_kg"]["urea"] * 3, abs=0.3)


def test_urea_never_negative_when_dap_already_gives_enough_nitrogen():
    p = plan("pulses", {**MEDIUM, "phosphorus": "low"})  # N 20, P2O5 50 -> DAP gives about 19.6 kg N
    assert p["per_ha_kg"]["urea"] >= 0
    p2 = plan("ground nuts", {**MEDIUM, "phosphorus": "low"})
    assert p2["per_ha_kg"]["urea"] >= 0


def test_small_nitrogen_doses_are_applied_at_sowing():
    assert plan("pulses", MEDIUM)["schedule"]["urea_split"] is False
    assert plan("paddy", MEDIUM)["schedule"]["urea_split"] is True


def test_unsupported_and_special_crops():
    assert plan("tobacco", MEDIUM) == {**plan("tobacco", MEDIUM), "available": False, "reason_key": "special"}
    assert plan("dragon fruit", MEDIUM)["reason_key"] == "unsupported"


def test_crop_name_is_case_and_space_insensitive():
    assert plan("  OIL   seeds ", MEDIUM)["available"]

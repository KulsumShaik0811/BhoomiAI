import pytest

from app.services.soil_analysis import analyse

GOOD = dict(nitrogen=400, phosphorus=18, potassium=200, ph=7.0, organic_matter=1.0, moisture=20)


def level(result, key):
    return next(r["level"] for r in result["ratings"] if r["key"] == key)


@pytest.mark.parametrize(
    "key,value,expected",
    [
        ("nitrogen", 279, "low"), ("nitrogen", 280, "medium"), ("nitrogen", 560, "medium"), ("nitrogen", 561, "high"),
        ("phosphorus", 9, "low"), ("phosphorus", 10, "medium"), ("phosphorus", 25, "medium"), ("phosphorus", 26, "high"),
        ("potassium", 107, "low"), ("potassium", 108, "medium"), ("potassium", 280, "medium"), ("potassium", 281, "high"),
    ],
)
def test_nutrient_boundaries(key, value, expected):
    assert level(analyse(**{**GOOD, key: value}), key) == expected


def test_organic_matter_converted_to_carbon():
    r = analyse(**{**GOOD, "organic_matter": 1.724})
    assert r["organic_carbon"] == 1.0


def test_low_organic_matter():
    assert level(analyse(**{**GOOD, "organic_matter": 0.5}), "organic_matter") == "low"


@pytest.mark.parametrize("ph,expected", [(4.5, "strongly_acidic"), (6.0, "acidic"), (7.0, "neutral"), (8.0, "alkaline"), (9.0, "strongly_alkaline")])
def test_ph_bands(ph, expected):
    assert level(analyse(**{**GOOD, "ph": ph}), "ph") == expected


def test_good_soil_scores_high_and_needs_no_action():
    r = analyse(**GOOD)
    assert r["health_score"] >= 70
    assert r["action_keys"] == ["all_good"]


def test_poor_soil_scores_lower_and_lists_actions():
    poor = analyse(nitrogen=100, phosphorus=3, potassium=50, ph=4.8, organic_matter=0.3, moisture=10)
    assert poor["health_score"] < analyse(**GOOD)["health_score"]
    assert len(poor["actions"]) == len(poor["action_keys"]) >= 3
    assert poor["action_keys"][0].startswith("ph.")  # strongly off-range pH is the most urgent


def test_score_in_range_and_actions_match_keys():
    for n in (0, 300, 700):
        r = analyse(**{**GOOD, "nitrogen": n})
        assert 0 <= r["health_score"] <= 100
        assert len(r["actions"]) == len(r["action_keys"])

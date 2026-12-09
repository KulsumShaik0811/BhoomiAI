import pytest

from app.services.weather import WeatherError, summarise


def test_summarise_uses_recent_days_and_monthly_rain():
    daily = {
        "temperature_2m_mean": [10.0] * 60 + [30.0] * 30,   # only the last 30 days count
        "relative_humidity_2m_mean": [20.0] * 60 + [80.0] * 30,
        "precipitation_sum": [1.0] * 90,                     # 90 mm in 90 days = 30 mm a month
    }
    assert summarise(daily) == {"temperature": 30.0, "humidity": 80.0, "rainfall": 30.0}


def test_missing_values_are_skipped():
    daily = {"temperature_2m_mean": [None, 20.0], "relative_humidity_2m_mean": [60.0, None], "precipitation_sum": [None, 3.0]}
    out = summarise(daily)
    assert out["temperature"] == 20.0 and out["humidity"] == 60.0 and out["rainfall"] == 30.0 * 3.0 / 1


def test_empty_data_raises():
    with pytest.raises(WeatherError):
        summarise({"temperature_2m_mean": [], "relative_humidity_2m_mean": [], "precipitation_sum": []})

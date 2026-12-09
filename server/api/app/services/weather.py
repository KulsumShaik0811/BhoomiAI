"""Local weather for the crop model, from Open-Meteo (free, no key). Only numbers leave this module:
the coordinates are used for one request and are never stored.

The public crop datasets give temperature (deg C), relative humidity (%) and rainfall (mm). Their rainfall
column is not documented clearly, so we send the average MONTHLY rainfall of the last 90 days, which matches
the 20 to 300 mm range seen in them. Check this against your dataset before trusting the crop numbers.
"""

import json
import urllib.error
import urllib.parse
import urllib.request

URL = "https://api.open-meteo.com/v1/forecast"
RECENT_DAYS = 30   # temperature and humidity: average of the last 30 days
RAIN_DAYS = 90     # rainfall: total of the last 90 days / 3 = average per month


class WeatherError(Exception):
    pass


def _mean(values):
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def summarise(daily: dict) -> dict:
    """Open-Meteo `daily` block (oldest day first) -> {temperature, humidity, rainfall}."""
    temp = _mean(daily.get("temperature_2m_mean", [])[-RECENT_DAYS:])
    hum = _mean(daily.get("relative_humidity_2m_mean", [])[-RECENT_DAYS:])
    rain_days = [v for v in daily.get("precipitation_sum", [])[-RAIN_DAYS:] if v is not None]
    if temp is None or hum is None or not rain_days:
        raise WeatherError("No weather data for this location")
    rainfall = sum(rain_days) * (30.0 / len(rain_days))  # scale to a 30-day month if fewer than 90 days came back
    return {"temperature": round(temp, 1), "humidity": round(hum, 1), "rainfall": round(rainfall, 1)}


def fetch_climate(lat: float, lon: float, timeout: float = 8.0) -> dict:
    query = urllib.parse.urlencode({
        "latitude": round(lat, 3), "longitude": round(lon, 3),
        "daily": "temperature_2m_mean,relative_humidity_2m_mean,precipitation_sum",
        "past_days": 90, "forecast_days": 1, "timezone": "auto",
    })
    try:
        with urllib.request.urlopen(f"{URL}?{query}", timeout=timeout) as resp:
            data = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise WeatherError("Weather service is not reachable right now") from exc
    daily = data.get("daily")
    if not isinstance(daily, dict):
        raise WeatherError("Weather service returned no data")
    return summarise(daily)

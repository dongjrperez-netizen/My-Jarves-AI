"""Weather from Open-Meteo (free, no API key)."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

from anthropic import beta_tool

from jarvis import config

WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "rain showers", 81: "rain showers", 82: "violent rain showers", 85: "snow showers", 86: "snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "thunderstorm with hail",
}


def _get_json(url: str) -> dict:
    """Fetch JSON; raises OSError (URLError) when offline."""
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-assistant"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


@beta_tool
def get_weather(city: str = "") -> str:
    """Get the current weather and the 3-day forecast for a city.

    Args:
        city: City name, e.g. "Manila" or "Cebu City". Leave empty to use the user's home city.
    """
    city = city.strip() or config.HOME_CITY
    if not city:
        return "No city given and no home city is set. Ask the user which city."
    try:
        return _forecast(city)
    except OSError as err:
        return f"Could not reach the weather service: {err}"


def _forecast(city: str) -> str:
    geo = _get_json(
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode({"name": city, "count": 1})
    )
    if not geo.get("results"):
        return f"Could not find a place called {city!r}."
    place = geo["results"][0]
    data = _get_json(
        "https://api.open-meteo.com/v1/forecast?"
        + urllib.parse.urlencode({
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 3,
        })
    )
    cur = data["current"]
    daily = data["daily"]
    result = {
        "place": f"{place['name']}, {place.get('country', '')}".strip(", "),
        "now": {
            "condition": WEATHER_CODES.get(cur["weather_code"], "unknown"),
            "temperature_c": cur["temperature_2m"],
            "feels_like_c": cur["apparent_temperature"],
            "humidity_percent": cur["relative_humidity_2m"],
            "wind_kmh": cur["wind_speed_10m"],
        },
        "forecast": [
            {
                "date": daily["time"][i],
                "condition": WEATHER_CODES.get(daily["weather_code"][i], "unknown"),
                "high_c": daily["temperature_2m_max"][i],
                "low_c": daily["temperature_2m_min"][i],
                "rain_chance_percent": daily["precipitation_probability_max"][i],
            }
            for i in range(len(daily["time"]))
        ],
    }
    return json.dumps(result)

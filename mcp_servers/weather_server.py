"""Standalone read-only Open-Meteo MCP server."""
import json
import math
import unicodedata
import httpx
from mcp.server.fastmcp import FastMCP
from services.contracts import ToolFailure, ok, fail
from services.upstream import fetch

mcp = FastMCP("Open-Meteo")
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"

# Common aliases, not an exhaustive gazetteer.
ALIASES = {"астана":"Astana", "астане":"Astana", "алматы":"Almaty",
           "лондон":"London", "лондоне":"London", "париж":"Paris",
           "париже":"Paris", "москва":"Moscow", "москве":"Moscow",
           "нур-султан":"Astana", "нур-султане":"Astana"}


def normalize(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                            if not unicodedata.combining(c)).split())


def load_json(client, url, params):
    try:
        result = json.loads(fetch(client, url, params))
        if not isinstance(result, dict) or result.get("error"):
            raise ValueError("invalid upstream payload")
        return result
    except (ValueError, TypeError) as exc:
        raise ToolFailure("invalid_response") from exc


def number(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("invalid number")
    return value


def lookup(city, day, client):
    # Accept one optional country qualifier, e.g. Paris, France.
    city_name, _, country = city.partition(",")
    city_name = ALIASES.get(city_name.strip().lower(), city_name.strip())
    places = load_json(client, GEOCODE, {"name": city_name, "count": 10, "language": "en"}).get("results", [])
    # Avoid substituting a fuzzy match for a nonexistent city.
    exact = [p for p in places if normalize(p["name"]) == normalize(city_name)]
    if country.strip():
        exact = [p for p in exact if normalize(country.strip()) in
                 (normalize(p.get("country", "")), normalize(p.get("country_code", "")))]
    # Some local-language names are returned in the geocoder's local language.
    if not exact and not country.strip() and city_name.isascii() is False:
        local_places = load_json(client, GEOCODE, {"name": city_name, "count": 10, "language": "ru"}).get("results", [])
        exact = [p for p in local_places if normalize(p["name"]) == normalize(city_name)]
    if not exact:
        raise ToolFailure("city_not_found")
    p = exact[0]  # geocoder ranking; resolved country is always displayed
    d = load_json(client, FORECAST, {
        "latitude": p["latitude"], "longitude": p["longitude"],
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone":"auto", "forecast_days":2,
        "temperature_unit":"celsius", "wind_speed_unit":"kmh"})
    i = int(day == "tomorrow")
    daily = {"time": d["daily"]["time"][i]}
    for key in ("weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max"):
        daily[key] = number(d["daily"][key][i])
    current = None
    if i == 0:
        current = {"time": d["current"]["time"]}
        for key in ("temperature_2m", "apparent_temperature", "weather_code", "wind_speed_10m"):
            current[key] = number(d["current"][key])
        if current["temperature_2m"] is None:
            raise ToolFailure("invalid_response")
    if not isinstance(daily["time"], str) or (current and not isinstance(current["time"], str)):
        raise ToolFailure("invalid_response")
    if i and daily["temperature_2m_max"] is None:
        raise ToolFailure("invalid_response")
    return {"city": p["name"], "country": p.get("country", ""), "day": day,
            "daily": daily, "current": current, "timezone": d["timezone"],
            "source":"https://open-meteo.com/", "matching_locations": len(exact)}


@mcp.tool()
def get_weather(city: str, day: str = "today") -> dict:
    """Read current modeled weather or tomorrow's forecast for a named city."""
    if day not in ("today", "tomorrow") or not city.strip() or len(city) > 120:
        return fail("invalid_request")
    try:
        with httpx.Client(follow_redirects=False) as client:
            return ok(lookup(city, day, client))
    except ToolFailure as exc:
        return fail(exc.code, exc.retryable)
    except (KeyError, TypeError, ValueError, IndexError):
        return fail("invalid_response")


if __name__ == "__main__":
    mcp.run(transport="stdio")

"""Custom local OpenWeather FastMCP stdio server for WayfareOS V2+."""

import logging
import os
from typing import Any

import requests
from mcp.server.fastmcp import FastMCP

from wayfareos.config import configure_ssl

logger = logging.getLogger(__name__)

# ======================== Constants & Server ========================

OPENWEATHER_CURRENT_URL: str = "https://api.openweathermap.org/data/2.5/weather"
OPENWEATHER_FORECAST_URL: str = "https://api.openweathermap.org/data/2.5/forecast"
REQUEST_TIMEOUT_SECONDS: int = 20
FORECAST_ENTRY_LIMIT: int = 5

mcp = FastMCP("Weather MCP Server")


# ======================== Helpers ========================


def get_openweather_api_key() -> str:
    """Read OPENWEATHER_API_KEY dynamically at request time."""
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENWEATHER_API_KEY is missing from the project .env file.")
    return api_key


def _request_json(
    url: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Execute a bounded GET request against OpenWeather without leaking appid."""
    configure_ssl()
    try:
        response = requests.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as exc:
        failed_response = getattr(exc, "response", None)
        status_code = getattr(failed_response, "status_code", None)
        # Never embed raw exception text because request URLs contain appid.
        logger.warning(
            "OpenWeather request failed (%s, status=%s)",
            type(exc).__name__,
            status_code,
        )
        suffix = f" (HTTP {status_code})" if status_code is not None else ""
        raise RuntimeError(f"OpenWeather request failed{suffix}.") from None
    except ValueError as exc:
        logger.warning("OpenWeather returned invalid JSON.")
        raise RuntimeError("OpenWeather returned invalid JSON.") from exc

    if not isinstance(data, dict):
        raise TypeError("OpenWeather returned an unexpected response format.")

    return data


# ======================== MCP Tools ========================


@mcp.tool()
def get_current_weather(city: str) -> dict[str, Any]:
    """Return current metric weather details for a city."""
    cleaned_city = city.strip()
    if not cleaned_city:
        raise ValueError("city cannot be empty")

    data = _request_json(
        OPENWEATHER_CURRENT_URL,
        {
            "q": cleaned_city,
            "appid": get_openweather_api_key(),
            "units": "metric",
        },
    )

    main = data.get("main") or {}
    weather_list = data.get("weather") or [{}]
    wind = data.get("wind") or {}

    return {
        "city": data.get("name", cleaned_city),
        "temperature_c": main.get("temp"),
        "feels_like_c": main.get("feels_like"),
        "humidity": main.get("humidity"),
        "condition": weather_list[0].get("description", "unknown"),
        "wind_speed": wind.get("speed"),
    }


@mcp.tool()
def get_forecast(city: str) -> dict[str, Any]:
    """Return the first five three-hour metric forecast entries for a city."""
    cleaned_city = city.strip()
    if not cleaned_city:
        raise ValueError("city cannot be empty")

    data = _request_json(
        OPENWEATHER_FORECAST_URL,
        {
            "q": cleaned_city,
            "appid": get_openweather_api_key(),
            "units": "metric",
        },
    )

    entries: list[dict[str, Any]] = []
    for item in (data.get("list") or [])[:FORECAST_ENTRY_LIMIT]:
        weather_list = item.get("weather") or [{}]
        entries.append(
            {
                "datetime": item.get("dt_txt"),
                "temperature_c": (item.get("main") or {}).get("temp"),
                "condition": weather_list[0].get("description", "unknown"),
            }
        )

    city_info = data.get("city") or {}
    return {
        "city": city_info.get("name", cleaned_city),
        "forecast": entries,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")

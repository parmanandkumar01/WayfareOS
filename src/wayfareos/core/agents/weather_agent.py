"""Weather and forecast specialist node using the custom Weather FastMCP server."""

import logging
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.mcp_client import (
    extract_destination,
    forecast_mcp_search,
    run_async,
    sanitize_mcp_error,
    weather_mcp_search,
)
from wayfareos.core.state import StateNodeFn, TravelState

logger = logging.getLogger(__name__)

DestinationFn = Callable[[str], str]
WeatherToolFn = Callable[[str], Any]


def _format_current_weather(payload: Any) -> str:
    """Format current weather dict cleanly for prompts and UI."""
    if not isinstance(payload, dict):
        return str(payload)

    city = payload.get("city", "Unknown")
    temp = payload.get("temperature_c", "N/A")
    feels = payload.get("feels_like_c", "N/A")
    humidity = payload.get("humidity", "N/A")
    condition = payload.get("condition", "unknown")
    wind = payload.get("wind_speed", "N/A")

    return (
        f"- **City:** {city}\n"
        f"- **Temperature:** {temp} °C (feels like {feels} °C)\n"
        f"- **Condition:** {condition}\n"
        f"- **Humidity:** {humidity}%\n"
        f"- **Wind:** {wind} m/s"
    )


def _format_forecast(payload: Any) -> str:
    """Format short-term forecast list cleanly for prompts and UI."""
    if not isinstance(payload, dict):
        return str(payload)

    entries = payload.get("forecast")
    if not isinstance(entries, list) or not entries:
        return "No forecast entries returned."

    lines = [
        (
            f"- {entry.get('datetime', 'N/A')}: "
            f"{entry.get('temperature_c', 'N/A')} °C, "
            f"{entry.get('condition', 'unknown')}"
        )
        for entry in entries
        if isinstance(entry, dict)
    ]
    return "\n".join(lines) if lines else "No forecast entries returned."


def make_weather_agent(
    llm: Any | None = None,
    destination_fn: DestinationFn | None = None,
    current_weather_fn: WeatherToolFn | None = None,
    forecast_fn: WeatherToolFn | None = None,
) -> StateNodeFn:
    """Build the V2+ weather specialist node (counts destination LLM call)."""
    resolve_destination: DestinationFn = destination_fn or (
        lambda query: extract_destination(query, llm=llm)
    )
    fetch_current: WeatherToolFn = current_weather_fn or (
        lambda city: run_async(weather_mcp_search(city))
    )
    fetch_forecast: WeatherToolFn = forecast_fn or (
        lambda city: run_async(forecast_mcp_search(city))
    )

    def weather_agent(state: TravelState) -> dict[str, Any]:
        llm_calls = state.get("llm_calls", 0)
        city = "destination"

        try:
            city = resolve_destination(state["user_query"])
            llm_calls += 1
        except Exception as exc:
            sanitized = sanitize_mcp_error(exc)
            logger.exception("Destination extraction failed (%s).", sanitized)
            return {
                "weather_results": (
                    "Live weather lookup skipped because the destination could not be extracted. "
                    "Verify the forecast before departure."
                ),
                "messages": [AIMessage(content="Weather lookup skipped.")],
                "llm_calls": llm_calls,
            }

        try:
            current_data = fetch_current(city)
            forecast_data = fetch_forecast(city)
            weather_results = (
                f"**Current Weather ({city})**\n"
                f"{_format_current_weather(current_data)}\n\n"
                f"**Short-Term Forecast ({city})**\n"
                f"{_format_forecast(forecast_data)}"
            )
        except Exception as exc:
            sanitized = sanitize_mcp_error(exc)
            logger.exception("Weather MCP failed for '%s' (%s).", city, sanitized)
            weather_results = (
                f"Live weather information for {city} is temporarily unavailable. "
                "Give brief general seasonal guidance and advise checking the forecast "
                "before departure."
            )

        return {
            "weather_results": weather_results,
            "messages": [AIMessage(content="Weather information processed.")],
            "llm_calls": llm_calls,
        }

    return weather_agent

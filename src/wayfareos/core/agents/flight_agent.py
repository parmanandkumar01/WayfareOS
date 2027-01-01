"""Flight specialist node for WayfareOS V1."""

from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.state import StateNodeFn, TravelState
from wayfareos.core.tools.flight_tool import search_flights

FlightSearchFn = Callable[[str], str]


def make_flight_agent(
    search_fn: FlightSearchFn | None = None,
) -> StateNodeFn:
    """Build the V1 flight agent node (no LLM call, so llm_calls is unchanged)."""
    resolver = search_fn or search_flights

    def flight_agent(state: TravelState) -> dict[str, Any]:
        flight_data = resolver(state["user_query"])
        return {
            "flight_results": flight_data,
            "messages": [AIMessage(content="Flight results fetched.")],
        }

    return flight_agent

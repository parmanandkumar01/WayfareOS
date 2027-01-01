"""Hotel specialist node for WayfareOS V1."""

from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.state import StateNodeFn, TravelState
from wayfareos.core.tools.hotel_tool import search_hotels

HotelSearchFn = Callable[[str], str]


def make_hotel_agent(
    search_fn: HotelSearchFn | None = None,
) -> StateNodeFn:
    """Build the V1 hotel agent node (no LLM call, so llm_calls is unchanged)."""
    resolver = search_fn or search_hotels

    def hotel_agent(state: TravelState) -> dict[str, Any]:
        hotel_query = f"Best hotels for {state['user_query']}"
        hotel_data = resolver(hotel_query)
        return {
            "hotel_results": hotel_data,
            "messages": [AIMessage(content="Hotel information fetched.")],
        }

    return hotel_agent

"""Itinerary planning specialist node for WayfareOS V1."""

from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

ITINERARY_SYSTEM_PROMPT: str = "You are an expert travel planner."


def make_itinerary_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the V1 itinerary generator node."""

    def itinerary_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        prompt = (
            "Create a complete travel itinerary.\n\n"
            f"User Query:\n{state['user_query']}\n\n"
            f"Flight Results:\n{state['flight_results']}\n\n"
            f"Hotel Results:\n{state['hotel_results']}\n\n"
            "Make the itinerary practical, budget-aware, and easy to follow. "
            "Keep it concise (under 350 words)."
        )
        itinerary_text = invoke_text(
            active_llm,
            ITINERARY_SYSTEM_PROMPT,
            prompt,
        )
        return {
            "itinerary": itinerary_text,
            "messages": [AIMessage(content=itinerary_text)],
            "llm_calls": state.get("llm_calls", 0) + 1,
        }

    return itinerary_agent

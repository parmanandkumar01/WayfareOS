"""Itinerary planning specialist node for WayfareOS V1."""

from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

ITINERARY_SYSTEM_PROMPT: str = (
    "You are an experienced human travel planner drafting concise, realistic day plans. "
    "Write plainly and specifically. Never use AI filler openings ('Certainly!', 'Here is...'), "
    "travel clichés ('vibrant', 'bustling', 'hidden gem', 'unforgettable', 'tapestry'), "
    "or closing pleasantries."
)


def make_itinerary_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the V1 itinerary generator node."""

    def itinerary_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        prompt = (
            "Draft a realistic, budget-aware day-by-day itinerary using the facts below.\n\n"
            f"User Query:\n{state['user_query']}\n\n"
            f"Flight Results:\n{state['flight_results']}\n\n"
            f"Hotel Results:\n{state['hotel_results']}\n\n"
            "Rules:\n"
            "- Start straight with Day 1 (no intro or outro paragraph).\n"
            "- Group nearby sights together to save transit time and money.\n"
            "- Include concrete timing hints and realistic local meal/area suggestions.\n"
            "- Never invent exact flight ticket prices or hotel URLs.\n"
            "- Keep it tight and practical (under 350 words)."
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

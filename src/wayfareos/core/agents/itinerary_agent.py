"""Itinerary planning specialist node for WayfareOS V1, V2, and V3."""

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
    """Build the itinerary generator node (includes weather when available)."""

    def itinerary_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        constraints = state.get("trip_constraints") or {}
        constraints_block = f"\nTrip Constraints:\n{constraints}\n" if constraints else ""
        weather_text = state.get("weather_results", "").strip()
        weather_block = f"\nWeather Results:\n{weather_text}\n" if weather_text else ""
        budget_text = state.get("budget_results", "").strip()
        budget_block = f"\nBudget Analysis:\n{budget_text}\n" if budget_text else ""

        prompt = (
            "Draft a realistic, budget-aware day-by-day itinerary using the facts below.\n\n"
            f"User Query:\n{state['user_query']}\n"
            f"{constraints_block}\n"
            f"Flight Results:\n{state.get('flight_results', '')}\n\n"
            f"Hotel Results:\n{state.get('hotel_results', '')}\n"
            f"{weather_block}"
            f"{budget_block}\n"
            "Rules:\n"
            "- Start straight with Day 1 (no intro or outro paragraph).\n"
            "- Group nearby sights together to save transit time and money.\n"
            "- Include concrete timing hints and realistic local meal/area suggestions.\n"
            "- Adjust outdoor timing/packing hints if weather data is provided.\n"
            "- Align choices with the budget analysis when provided.\n"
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
            "approval_request": (
                "Review the draft itinerary. Approve it to generate the final plan, "
                "or add feedback to revise it."
            ),
            "messages": [AIMessage(content=itinerary_text)],
            "llm_calls": state.get("llm_calls", 0) + 1,
        }

    return itinerary_agent

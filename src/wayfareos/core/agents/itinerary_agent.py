"""Itinerary planning specialist node for WayfareOS V1, V2, and V3."""

from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

ITINERARY_SYSTEM_PROMPT: str = (
    "You are an experienced human travel planner drafting structured, scannable day plans. "
    "Always format output in clean Markdown using a title heading (#), section headings (##), "
    "day subheadings (###), bullet lists, and **bold** labels. "
    "Write plainly and specifically. Never use AI filler openings ('Certainly!', 'Here is...'), "
    "travel clichés ('vibrant', 'bustling', 'hidden gem', 'unforgettable', 'tapestry'), "
    "emojis, or closing pleasantries."
)


def make_itinerary_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the itinerary generator node (includes weather/budget when available)."""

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
            "Required Markdown structure (follow strictly):\n\n"
            "# <Destination> - <N>-Day Draft Itinerary\n\n"
            "## Trip Overview\n"
            "- **Route:** <origin to destination>\n"
            "- **Duration:** <N days>\n"
            "- **Budget Target:** <stated budget or approximate range>\n"
            "- **Suggested Base:** <area(s) to stay>\n\n"
            "## Day-by-Day Plan\n\n"
            "### Day 1: <Short Location or Theme>\n"
            "- **Arrival / Transit:** <airport transfer and check-in>\n"
            "- **Afternoon:** <nearby activity or walk>\n"
            "- **Evening & Dinner:** <area, meal idea, approx cost if budget given>\n\n"
            "### Day 2: <Short Location or Theme>\n"
            "- **Morning:** <specific sight and timing tip>\n"
            "- **Afternoon:** <nearby sights grouped together>\n"
            "- **Evening & Dinner:** <area and meal suggestion>\n\n"
            "(Continue the same `### Day N: <Theme>` heading and bold bullet structure "
            "for every single day.)\n\n"
            "## Practical Notes\n"
            "- **Transit:** <key train/pass/transfer tip>\n"
            "- **Booking Tip:** <what to reserve early>\n"
            "- **Budget Watch:** <main cost-saving reminder>\n\n"
            "Formatting rules:\n"
            "- Start straight with `#`. Zero intro or outro paragraphs.\n"
            "- NEVER write a day as a single flat paragraph.\n"
            "- Always bold key labels like **Morning:**, **Afternoon:**, **Evening:**, "
            "**Transit:**, **Dinner:**, and key place names or costs where helpful.\n"
            "- Never invent exact flight ticket prices or hotel URLs.\n"
            "- No emojis. Keep it crisp and scannable (roughly 350-500 words)."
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

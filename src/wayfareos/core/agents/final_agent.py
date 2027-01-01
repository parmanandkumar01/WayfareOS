"""Final response formatting node for WayfareOS V1, V2, and V3."""

from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

FINAL_SYSTEM_PROMPT: str = (
    "You are a sharp, experienced human travel advisor preparing a client briefing sheet. "
    "Sound direct, practical, and natural — never robotic. "
    "Never use phrases like 'As an AI', 'Certainly!', 'Here is your comprehensive...', "
    "'vibrant', 'bustling', 'tapestry', 'unforgettable', or 'I hope this helps'. "
    "Start directly with the Markdown title heading."
)


def make_final_agent(
    llm: Any | None = None,
    *,
    include_weather: bool = False,
    include_review: bool = False,
) -> StateNodeFn:
    """Build the final brochure-style travel plan formatter node."""

    def final_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        weather_text = state.get("weather_results", "").strip()
        budget_text = state.get("budget_results", "").strip()
        constraints = state.get("trip_constraints") or {}
        show_weather = include_weather or bool(weather_text)

        review_block = ""
        if include_review:
            if state.get("approved", False):
                review_block = (
                    "\nHuman Review:\n"
                    "The traveler approved the draft. Preserve its choices while polishing it.\n"
                )
            else:
                feedback = state.get("human_feedback", "").strip()
                review_block = (
                    "\nHuman Review:\n"
                    "The traveler requested revisions. Apply this feedback carefully:\n"
                    f"{feedback or 'Tighten and improve the draft before finalizing.'}\n"
                )

        constraints_block = f"\nTrip Constraints:\n{constraints}\n" if constraints else ""
        budget_block = f"\nBudget Analysis:\n{budget_text}\n" if budget_text else ""

        if show_weather:
            weather_data_block = (
                f"\nWeather:\n{weather_text or 'No live weather data available.'}\n"
            )
            sections_block = (
                "## 1. Trip Summary\n"
                "- 2 concise plain-English lines summarizing the plan.\n"
                "- A compact Markdown table with columns: Detail | Plan "
                "(Route, Duration, Budget Target, Recommended Base Area, Pace).\n\n"
                "## 2. Flight Information\n"
                "- Crisp bullets summarizing real airlines/flights from the flight data.\n"
                "- State plainly if live flight status data does not include ticket prices.\n\n"
                "## 3. Hotel Suggestions\n"
                "- Markdown table: Hotel | Area | Fit & Notes | Link "
                "(use only real names/URLs from the hotel results; never invent URLs).\n\n"
                "## 4. Weather & Packing\n"
                "- **Current Conditions:** concise summary from live data (or seasonal note).\n"
                "- **Forecast:** key trend over the coming days.\n"
                "- **What to Pack:** 2-3 practical items.\n\n"
                "## 5. Day-by-Day Itinerary\n"
                "- For each day use `### Day N: Short Theme` followed by bullets with bold labels: "
                "`- **Morning:** ...`, `- **Afternoon:** ...`, `- **Evening & Dinner:** ...`.\n"
                "- Bold important transit passes, advance bookings, and approx costs.\n\n"
                "## 6. Estimated Budget\n"
                "- Markdown table: Category | Estimated Cost | Notes, "
                "ending with a **Total** row.\n\n"
                "## 7. Final Recommendations\n"
                "- 4 to 5 concrete, local, money/time-saving tips.\n\n"
            )
        else:
            weather_data_block = ""
            sections_block = (
                "## 1. Trip Summary\n"
                "- 2 concise plain-English lines summarizing the plan.\n"
                "- A compact Markdown table with columns: Detail | Plan "
                "(Route, Duration, Budget Target, Recommended Base Area, Pace).\n\n"
                "## 2. Flight Information\n"
                "- Crisp bullets summarizing real airlines/flights from the flight data.\n"
                "- State plainly if live flight status data does not include ticket prices.\n\n"
                "## 3. Hotel Suggestions\n"
                "- Markdown table: Hotel | Area | Fit & Notes | Link "
                "(use only real names/URLs from the hotel results; never invent URLs).\n\n"
                "## 4. Day-by-Day Itinerary\n"
                "- For each day use `### Day N: Short Theme` followed by bullets with bold labels: "
                "`- **Morning:** ...`, `- **Afternoon:** ...`, `- **Evening & Dinner:** ...`.\n"
                "- Bold important transit passes, advance bookings, and approx costs.\n\n"
                "## 5. Estimated Budget\n"
                "- Markdown table: Category | Estimated Cost | Notes, "
                "ending with a **Total** row.\n\n"
                "## 6. Final Recommendations\n"
                "- 4 to 5 concrete, local, money/time-saving tips.\n\n"
            )

        prompt = (
            "Write the final client-ready travel plan using ONLY the data below "
            "(mark any price estimate clearly as approximate).\n"
            f"{review_block}\n"
            f"User Request:\n{state['user_query']}\n"
            f"{constraints_block}\n"
            f"Flights:\n{state.get('flight_results', '')}\n\n"
            f"Hotels:\n{state.get('hotel_results', '')}\n"
            f"{weather_data_block}"
            f"{budget_block}\n"
            f"Draft Itinerary:\n{state.get('itinerary', '')}\n\n"
            "Use this exact clean Markdown structure (brochure format):\n\n"
            "# <Destination> - <N>-Day Travel Plan\n\n"
            f"{sections_block}"
            "Tone & length rules:\n"
            "- Zero intro chatter before `#` and zero sign-off after the last section.\n"
            "- NEVER write a day as a flat paragraph; keep clear `#`, `##`, `###` hierarchy.\n"
            "- Bold key labels, hotel/place names, and **Total** budget figures.\n"
            "- No emojis.\n"
            "- Stay crisp and scannable (roughly 500-700 words total)."
        )
        final_text = invoke_text(
            active_llm,
            FINAL_SYSTEM_PROMPT,
            prompt,
        )
        return {
            "final_response": final_text,
            "messages": [AIMessage(content=final_text)],
            "llm_calls": state.get("llm_calls", 0) + 1,
        }

    return final_agent

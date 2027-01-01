"""Final response formatting node for WayfareOS V1."""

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
) -> StateNodeFn:
    """Build the V1 final response formatter node."""

    def final_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        prompt = (
            "Write the final client-ready travel plan using ONLY the data below "
            "(mark any price estimate clearly as approximate).\n\n"
            f"User Request:\n{state['user_query']}\n\n"
            f"Flights:\n{state['flight_results']}\n\n"
            f"Hotels:\n{state['hotel_results']}\n\n"
            f"Draft Itinerary:\n{state['itinerary']}\n\n"
            "Use this exact clean Markdown structure (TripMate brochure format):\n\n"
            "# <Destination> — <N>-Day Travel Plan\n\n"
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
            "- For each day use `### Day N — Short Theme` followed by tight "
            "`- **Morning:** ...`, `- **Afternoon:** ...`, `- **Evening:** ...` bullets.\n\n"
            "## 5. Estimated Budget\n"
            "- Markdown table: Category | Estimated Cost | Notes, ending with a **Total** row.\n\n"
            "## 6. Final Recommendations\n"
            "- 4 to 5 concrete, local, money/time-saving tips.\n\n"
            "Tone & length rules:\n"
            "- Zero intro chatter before `#` and zero sign-off after section 6.\n"
            "- Minimal emojis (none in body paragraphs).\n"
            "- Stay crisp and scannable (roughly 450-650 words total)."
        )
        final_text = invoke_text(
            active_llm,
            FINAL_SYSTEM_PROMPT,
            prompt,
        )
        return {
            "messages": [AIMessage(content=final_text)],
            "llm_calls": state.get("llm_calls", 0) + 1,
        }

    return final_agent

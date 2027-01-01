"""Final response formatting node for WayfareOS V1."""

from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

FINAL_SYSTEM_PROMPT: str = "You are a professional AI travel booking assistant."


def make_final_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the V1 final response formatter node."""

    def final_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        prompt = (
            "Generate the final travel response for the user.\n\n"
            f"User Request:\n{state['user_query']}\n\n"
            f"Flights:\n{state['flight_results']}\n\n"
            f"Hotels:\n{state['hotel_results']}\n\n"
            f"Itinerary:\n{state['itinerary']}\n\n"
            "Format the final answer cleanly using these sections:\n\n"
            "1. Trip Summary\n"
            "2. Flight Information\n"
            "3. Hotel Suggestions\n"
            "4. Day-by-Day Itinerary\n"
            "5. Estimated Budget\n"
            "6. Final Recommendations\n\n"
            "Important:\n"
            "- Be clear and practical (roughly 450-650 words total).\n"
            "- Mention that live flight APIs may not provide ticket prices when unavailable.\n"
            "- Keep the response useful for real travel planning."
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

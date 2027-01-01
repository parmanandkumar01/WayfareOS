"""Human-in-the-Loop approval interrupt node for WayfareOS V3."""

from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import interrupt

from wayfareos.core.state import TravelState

DEFAULT_APPROVAL_REQUEST: str = (
    "Review the draft itinerary. Approve it to generate the final plan, "
    "or add feedback to revise it."
)


def human_approval_agent(state: TravelState) -> dict[str, Any]:
    """Pause execution via LangGraph interrupt() and capture human decision."""
    # Never wrap interrupt() in try/except because LangGraph uses it to pause.
    review = interrupt(
        {
            "question": "Do you approve this itinerary?",
            "draft_itinerary": state.get("itinerary", ""),
            "approval_request": state.get("approval_request") or DEFAULT_APPROVAL_REQUEST,
            "selected_agents": state.get("selected_agents", []),
            "supervisor_reasoning": state.get("supervisor_reasoning", ""),
            "expected_response": {
                "approved": True,
                "feedback": "Optional revision feedback",
            },
        }
    )

    if isinstance(review, dict):
        approved = bool(review.get("approved", False))
        human_feedback = str(review.get("feedback", "")).strip()
    else:
        approved = bool(review)
        human_feedback = ""

    return {
        "approved": approved,
        "human_feedback": human_feedback,
        "messages": [AIMessage(content="Human review step completed.")],
    }

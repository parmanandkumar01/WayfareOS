"""Travel budget feasibility analyst node for WayfareOS V3."""

import logging
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

logger = logging.getLogger(__name__)

BUDGET_SYSTEM_PROMPT: str = (
    "You are a practical human travel budget analyst. "
    "Write plainly and concisely with no filler or marketing clichés. "
    "Label every estimate clearly as approximate when live prices are unavailable."
)


def make_budget_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the V3 budget feasibility analyst node."""

    def budget_agent(state: TravelState) -> dict[str, Any]:
        llm_calls = state.get("llm_calls", 0)
        prompt = (
            "Assess whether this trip fits the stated budget.\n\n"
            f"User Query:\n{state['user_query']}\n\n"
            f"Trip Constraints:\n{state.get('trip_constraints', {})}\n\n"
            f"Flight Results:\n{state.get('flight_results', '')}\n\n"
            f"Hotel Results:\n{state.get('hotel_results', '')}\n\n"
            f"Weather Results:\n{state.get('weather_results', '')}\n\n"
            "Return clean structured Markdown (under 240 words, no emojis):\n"
            "### Cost Breakdown (Approximate)\n"
            "- Compact table: Category | Approx Cost | Notes (end with **Total** row)\n\n"
            "### Main Risk Areas\n"
            "- **<Risk>:** concise note\n\n"
            "### Money-Saving Adjustments\n"
            "- **<Action>:** concrete swap or timing change\n\n"
            "### Verdict\n"
            "- **Overall Feasibility:** Feasible / Tight / Stretch - one-line reason."
        )

        try:
            active_llm = llm if llm is not None else get_llm()
            budget_text = invoke_text(
                active_llm,
                BUDGET_SYSTEM_PROMPT,
                prompt,
            )
            llm_calls += 1
        except Exception as exc:
            logger.exception("Budget analyst failed (%s).", type(exc).__name__)
            budget_text = (
                "Automated budget analysis is temporarily unavailable. "
                "Verify live flight and hotel rates manually before booking."
            )

        return {
            "budget_results": budget_text,
            "messages": [AIMessage(content="Budget assessment processed.")],
            "llm_calls": llm_calls,
        }

    return budget_agent

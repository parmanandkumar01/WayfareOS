"""Flight specialist nodes for WayfareOS V1 (REST) and V2+ (MCP + fallback)."""

import logging
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import get_llm, invoke_text
from wayfareos.core.mcp_client import aviation_mcp_call, run_async, sanitize_mcp_error
from wayfareos.core.state import StateNodeFn, TravelState
from wayfareos.core.tools.flight_tool import search_flights

logger = logging.getLogger(__name__)

FlightSearchFn = Callable[[str], str]
AviationCallFn = Callable[[str, dict[str, Any] | None], Any]

FLIGHT_MCP_SYSTEM_PROMPT: str = (
    "You are a concise, experienced human flight advisor. "
    "No filler openings, no AI clichés, and never invent exact live ticket prices."
)


def make_flight_agent(
    search_fn: FlightSearchFn | None = None,
) -> StateNodeFn:
    """Build the V1 flight agent node (no LLM call, so llm_calls is unchanged)."""
    resolver = search_fn or search_flights

    def flight_agent(state: TravelState) -> dict[str, Any]:
        flight_data = resolver(state["user_query"])
        return {
            "flight_results": flight_data,
            "messages": [AIMessage(content="Flight results fetched.")],
        }

    return flight_agent


def make_mcp_flight_agent(
    llm: Any | None = None,
    aviation_call_fn: AviationCallFn | None = None,
    fallback_search_fn: FlightSearchFn | None = None,
) -> StateNodeFn:
    """Build the V2+ flight agent using AviationStack MCP with safe REST fallback."""
    mcp_caller: AviationCallFn = aviation_call_fn or (
        lambda tool_name, tool_args=None: run_async(
            aviation_mcp_call(tool_name, tool_args=tool_args)
        )
    )
    fallback_resolver = fallback_search_fn or search_flights

    def mcp_flight_agent(state: TravelState) -> dict[str, Any]:
        query = state["user_query"]
        llm_calls = state.get("llm_calls", 0)

        try:
            airports = mcp_caller("list_airports", None)
            airlines = mcp_caller("list_airlines", None)

            prompt = (
                "Give practical flight guidance for this trip using the MCP reference data.\n\n"
                f"User Query:\n{query}\n\n"
                f"Airport Reference (truncated):\n{str(airports)[:2500]}\n\n"
                f"Airline Reference (truncated):\n{str(airlines)[:2500]}\n\n"
                "Cover concisely (bullets, under 180 words):\n"
                "1. Likely departure & arrival airports\n"
                "2. Airlines serving the route\n"
                "3. Typical flight duration\n"
                "4. Approximate fare range (label clearly as approximate)\n"
                "5. Peak-season warning & booking timing tip"
            )
            active_llm = llm if llm is not None else get_llm()
            flight_data = invoke_text(
                active_llm,
                FLIGHT_MCP_SYSTEM_PROMPT,
                prompt,
            )
            llm_calls += 1
        except Exception as exc:
            sanitized = sanitize_mcp_error(exc)
            logger.exception("AviationStack MCP failed (%s); trying REST fallback.", sanitized)
            try:
                fallback_data = fallback_resolver(query)
                flight_data = (
                    f"{fallback_data}\n\n"
                    "_Note: Flight MCP was temporarily unavailable, "
                    "so direct REST fallback was used._"
                )
            except Exception as fallback_exc:
                fallback_err = sanitize_mcp_error(fallback_exc)
                logger.exception("Flight REST fallback also failed (%s).", fallback_err)
                flight_data = (
                    "Live flight search is temporarily unavailable. "
                    "Provide general route and airline guidance and mark it clearly "
                    "as non-live advice."
                )

        return {
            "flight_results": flight_data,
            "messages": [AIMessage(content="Flight recommendations processed.")],
            "llm_calls": llm_calls,
        }

    return mcp_flight_agent

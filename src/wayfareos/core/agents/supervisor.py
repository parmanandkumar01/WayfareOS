"""Input guardrail and dynamic supervisor routing for WayfareOS V3."""

import logging
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from wayfareos.core.llm import extract_json_object, get_llm, invoke_text
from wayfareos.core.state import StateNodeFn, TravelState

logger = logging.getLogger(__name__)

# ======================== Routing Constants ========================

AGENT_ORDER: tuple[str, ...] = (
    "flight_agent",
    "hotel_agent",
    "weather_agent",
    "budget_agent",
    "itinerary_agent",
)

KNOWN_AGENTS: frozenset[str] = frozenset(AGENT_ORDER)

ROUTE_MAP: dict[str, str] = {
    "guardrail_blocked": "guardrail_blocked",
    "flight_agent": "flight_agent",
    "hotel_agent": "hotel_agent",
    "weather_agent": "weather_agent",
    "budget_agent": "budget_agent",
    "itinerary_agent": "itinerary_agent",
}

DEFAULT_BLOCKED_MESSAGE: str = (
    "WayfareOS only handles travel-planning requests. "
    "Ask about a destination, flights, hotels, weather, budget, or itinerary."
)

GUARDRAIL_SYSTEM_PROMPT: str = (
    "You are the input guardrail for a travel-planning application. Return strict JSON only."
)

SUPERVISOR_SYSTEM_PROMPT: str = (
    "You route work to travel specialist agents. Return strict JSON only."
)


# ======================== Helpers ========================


def empty_constraints() -> dict[str, Any]:
    """Return a fresh empty trip constraints dictionary."""
    return {
        "destination": "",
        "origin": "",
        "duration": "",
        "budget": "",
        "travel_style": "",
        "special_preferences": [],
    }


def _filter_constraints(raw: Any) -> dict[str, Any]:
    """Merge only recognized keys from parsed LLM constraints."""
    constraints = empty_constraints()
    if isinstance(raw, dict):
        for key in constraints:
            if key in raw:
                constraints[key] = raw[key]
    return constraints


def _ordered_selected_agents(state: TravelState) -> list[str]:
    """Return allowlisted selected agents in canonical execution order."""
    selected = state.get("selected_agents") or []
    return [agent for agent in AGENT_ORDER if agent in selected and agent in KNOWN_AGENTS]


# ======================== Supervisor Node ========================


def make_supervisor_agent(
    llm: Any | None = None,
) -> StateNodeFn:
    """Build the V3 guardrail + dynamic routing supervisor node."""

    def supervisor_agent(state: TravelState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_llm()
        query = state["user_query"]
        llm_calls = state.get("llm_calls", 0)

        guardrail_prompt = (
            "Determine whether the request below is about travel planning or travel info.\n"
            "Valid requests cover destinations, flights, hotels, weather, budgets, visas, "
            "transit, sightseeing, food, packing, or itineraries.\n"
            "Block clearly unrelated requests and harmful or illegal requests.\n"
            "Do not block valid travel requests just because details are missing.\n\n"
            'Return strict JSON only:\n{"allowed": true, "reason": ""}\n\n'
            f"User request:\n{query}"
        )

        # Fail open on transient parser/format issues so valid trips still run.
        allowed = True
        guardrail_reason = ""
        try:
            guardrail_raw = invoke_text(
                active_llm,
                GUARDRAIL_SYSTEM_PROMPT,
                guardrail_prompt,
            )
            llm_calls += 1
            guardrail_result = extract_json_object(guardrail_raw)
            allowed = bool(guardrail_result.get("allowed", True))
            guardrail_reason = str(guardrail_result.get("reason", "")).strip()
        except Exception as exc:
            logger.exception("Guardrail fallback allowed request (%s).", type(exc).__name__)
            allowed = True
            guardrail_reason = "Guardrail check fell back to allowing the request."

        if not allowed:
            reason = guardrail_reason or DEFAULT_BLOCKED_MESSAGE
            return {
                "guardrail_allowed": False,
                "guardrail_reason": reason,
                "selected_agents": [],
                "trip_constraints": empty_constraints(),
                "supervisor_reasoning": reason,
                "final_response": reason,
                "messages": [AIMessage(content=f"Guardrail blocked request: {reason}")],
                "llm_calls": llm_calls,
            }

        supervisor_prompt = (
            "Choose only the specialist agents needed for this travel request.\n\n"
            "Available agents:\n"
            "- flight_agent: flights, airports, airlines, routes, airfare, or booking tips\n"
            "- hotel_agent: hotels, stays, neighborhoods, or accommodation\n"
            "- weather_agent: weather, climate, season, forecast, or packing advice\n"
            "- budget_agent: cost estimates, affordability, or budget feasibility\n"
            "- itinerary_agent: integrated travel plan (always include)\n\n"
            "Return strict JSON only:\n"
            "{\n"
            '  "selected_agents": ["flight_agent", "hotel_agent", "weather_agent", '
            '"budget_agent", "itinerary_agent"],\n'
            '  "trip_constraints": {\n'
            '    "destination": "",\n'
            '    "origin": "",\n'
            '    "duration": "",\n'
            '    "budget": "",\n'
            '    "travel_style": "",\n'
            '    "special_preferences": []\n'
            "  },\n"
            '  "reasoning": ""\n'
            "}\n\n"
            f"User request:\n{query}"
        )

        try:
            supervisor_raw = invoke_text(
                active_llm,
                SUPERVISOR_SYSTEM_PROMPT,
                supervisor_prompt,
            )
            llm_calls += 1
            parsed = extract_json_object(supervisor_raw)
            requested = parsed.get("selected_agents", [])
            if not isinstance(requested, list):
                requested = []

            selected_agents = [
                name for name in AGENT_ORDER if name in requested and name in KNOWN_AGENTS
            ]
            if "itinerary_agent" not in selected_agents:
                selected_agents.append("itinerary_agent")

            constraints = _filter_constraints(parsed.get("trip_constraints"))
            reasoning = str(parsed.get("reasoning", "")).strip()
        except Exception as exc:
            logger.exception("Supervisor fallback selected full pipeline (%s).", type(exc).__name__)
            selected_agents = list(AGENT_ORDER)
            constraints = empty_constraints()
            reasoning = "Supervisor parsing fell back to running all specialists in sequence."

        return {
            "guardrail_allowed": True,
            "guardrail_reason": guardrail_reason,
            "selected_agents": selected_agents,
            "trip_constraints": constraints,
            "supervisor_reasoning": reasoning,
            "messages": [AIMessage(content="Supervisor created the execution plan.")],
            "llm_calls": llm_calls,
        }

    return supervisor_agent


# ======================== Guardrail Blocked Node ========================


def guardrail_blocked_agent(state: TravelState) -> dict[str, Any]:
    """Return the blocked guardrail message without invoking specialists."""
    reason = state.get("final_response") or state.get("guardrail_reason") or DEFAULT_BLOCKED_MESSAGE
    return {
        "final_response": reason,
        "messages": [AIMessage(content=reason)],
    }


# ======================== Dynamic Routing Functions ========================


def route_from_supervisor(state: TravelState) -> str:
    """Route blocked queries to guardrail_blocked, else first selected agent."""
    if not state.get("guardrail_allowed", True):
        return "guardrail_blocked"

    selected = _ordered_selected_agents(state)
    return selected[0] if selected else "itinerary_agent"


def route_after_agent(current_agent: str) -> Callable[[TravelState], str]:
    """Build conditional edge router moving to the next selected specialist."""
    if current_agent not in KNOWN_AGENTS:
        raise ValueError(f"Unknown agent '{current_agent}'.")

    current_index = AGENT_ORDER.index(current_agent)

    def _route(state: TravelState) -> str:
        selected = _ordered_selected_agents(state)
        for next_agent in AGENT_ORDER[current_index + 1 :]:
            if next_agent in selected:
                return next_agent
        return "itinerary_agent"

    return _route

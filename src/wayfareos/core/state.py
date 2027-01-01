"""Shared LangGraph state schema for WayfareOS (V1 -> V2 -> V3)."""

import operator
from typing import Annotated, Any, Protocol, TypedDict

from langchain_core.messages import AnyMessage


class TravelState(TypedDict, total=False):
    """State passed across WayfareOS specialist agents."""

    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str

    # V3 Supervisor and input guardrail fields
    guardrail_allowed: bool
    guardrail_reason: str
    selected_agents: list[str]
    trip_constraints: dict[str, Any]
    supervisor_reasoning: str

    # Specialist outputs
    flight_results: str
    hotel_results: str
    weather_results: str
    budget_results: str
    itinerary: str

    # V3 Human-in-the-Loop and final output fields
    approval_request: str
    approved: bool
    human_feedback: str
    final_response: str

    llm_calls: int


class StateNodeFn(Protocol):
    """Protocol for LangGraph node callables accepting `state` positionally or by keyword."""

    def __call__(self, state: TravelState) -> dict[str, Any]: ...

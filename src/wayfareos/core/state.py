"""Shared LangGraph state schema for WayfareOS (V1 -> V2 -> V3)."""

import operator
from typing import Annotated, Any, Protocol, TypedDict

from langchain_core.messages import AnyMessage


class TravelState(TypedDict, total=False):
    """State passed across WayfareOS specialist agents."""

    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str
    flight_results: str
    hotel_results: str
    weather_results: str
    itinerary: str
    llm_calls: int


class StateNodeFn(Protocol):
    """Protocol for LangGraph node callables accepting `state` positionally or by keyword."""

    def __call__(self, state: TravelState) -> dict[str, Any]: ...

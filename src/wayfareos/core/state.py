"""Shared LangGraph state schema for WayfareOS."""

import operator
from typing import Annotated, Any, Protocol, TypedDict

from langchain_core.messages import AnyMessage


class TravelState(TypedDict):
    """State passed across WayfareOS V1 specialist agents."""

    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str
    flight_results: str
    hotel_results: str
    itinerary: str
    llm_calls: int


class StateNodeFn(Protocol):
    """Protocol for LangGraph node callables accepting `state` positionally or by keyword."""

    def __call__(self, state: TravelState) -> dict[str, Any]: ...

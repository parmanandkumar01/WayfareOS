"""WayfareOS V1 sequential multi-agent travel planning graph."""

import uuid
from typing import Any, cast

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from wayfareos.core.agents.final_agent import make_final_agent
from wayfareos.core.agents.flight_agent import FlightSearchFn, make_flight_agent
from wayfareos.core.agents.hotel_agent import HotelSearchFn, make_hotel_agent
from wayfareos.core.agents.itinerary_agent import make_itinerary_agent
from wayfareos.core.checkpointer import get_checkpointer
from wayfareos.core.state import TravelState

# ======================== Graph Builder ========================


def build_v1_graph(
    checkpointer: Any,
    llm: Any | None = None,
    flight_search_fn: FlightSearchFn | None = None,
    hotel_search_fn: HotelSearchFn | None = None,
) -> Any:
    """Compile START -> flight -> hotel -> itinerary -> final -> END."""
    # ty does not yet match TypedDict classes against LangGraph's structural StateLike bound.
    graph: StateGraph[Any] = StateGraph(cast(Any, TravelState))

    graph.add_node("flight_agent", make_flight_agent(search_fn=flight_search_fn))
    graph.add_node("hotel_agent", make_hotel_agent(search_fn=hotel_search_fn))
    graph.add_node("itinerary_agent", make_itinerary_agent(llm=llm))
    graph.add_node("final_agent", make_final_agent(llm=llm))

    graph.add_edge(START, "flight_agent")
    graph.add_edge("flight_agent", "hotel_agent")
    graph.add_edge("hotel_agent", "itinerary_agent")
    graph.add_edge("itinerary_agent", "final_agent")
    graph.add_edge("final_agent", END)

    return graph.compile(checkpointer=checkpointer)


# ======================== Public Runner ========================


def run_travel_agent(
    user_input: str,
    thread_id: str | None = None,
    *,
    compiled_graph: Any | None = None,
    database_url: str | None = None,
) -> dict[str, Any]:
    """Execute the V1 travel planner graph for a single user request."""
    cleaned_input = user_input.strip()
    if not cleaned_input:
        raise ValueError("Travel request message cannot be empty.")

    resolved_thread_id = (thread_id or "").strip() or f"trip_{uuid.uuid4().hex}"
    config: RunnableConfig = {
        "configurable": {
            "thread_id": resolved_thread_id,
        }
    }

    active_graph = (
        compiled_graph
        if compiled_graph is not None
        else build_v1_graph(checkpointer=get_checkpointer(database_url=database_url))
    )

    result = active_graph.invoke(
        {
            "messages": [HumanMessage(content=cleaned_input)],
            "user_query": cleaned_input,
            "flight_results": "",
            "hotel_results": "",
            "itinerary": "",
            "llm_calls": 0,
        },
        config=config,
    )

    messages = result.get("messages", [])
    final_answer = str(messages[-1].content) if messages else ""

    return {
        "thread_id": resolved_thread_id,
        "answer": final_answer,
        "flight_results": result.get("flight_results", ""),
        "hotel_results": result.get("hotel_results", ""),
        "itinerary": result.get("itinerary", ""),
        "llm_calls": result.get("llm_calls", 0),
    }

"""WayfareOS V2 MCP-powered multi-agent travel planning graph."""

import uuid
from typing import Any, cast

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from wayfareos.core.agents.final_agent import make_final_agent
from wayfareos.core.agents.flight_agent import (
    AviationCallFn,
    FlightSearchFn,
    make_mcp_flight_agent,
)
from wayfareos.core.agents.hotel_agent import (
    HotelMcpFn,
    HotelSearchFn,
    make_mcp_hotel_agent,
)
from wayfareos.core.agents.itinerary_agent import make_itinerary_agent
from wayfareos.core.agents.weather_agent import (
    DestinationFn,
    WeatherToolFn,
    make_weather_agent,
)
from wayfareos.core.checkpointer import get_checkpointer
from wayfareos.core.state import TravelState

# ======================== Graph Builder ========================


def build_v2_graph(
    checkpointer: Any,
    llm: Any | None = None,
    *,
    aviation_call_fn: AviationCallFn | None = None,
    flight_fallback_fn: FlightSearchFn | None = None,
    hotel_mcp_fn: HotelMcpFn | None = None,
    hotel_fallback_fn: HotelSearchFn | None = None,
    destination_fn: DestinationFn | None = None,
    current_weather_fn: WeatherToolFn | None = None,
    forecast_fn: WeatherToolFn | None = None,
) -> Any:
    """Compile START -> flight -> hotel -> weather -> itinerary -> final -> END."""
    graph: StateGraph[Any] = StateGraph(cast(Any, TravelState))

    graph.add_node(
        "flight_agent",
        make_mcp_flight_agent(
            llm=llm,
            aviation_call_fn=aviation_call_fn,
            fallback_search_fn=flight_fallback_fn,
        ),
    )
    graph.add_node(
        "hotel_agent",
        make_mcp_hotel_agent(
            mcp_search_fn=hotel_mcp_fn,
            fallback_search_fn=hotel_fallback_fn,
        ),
    )
    graph.add_node(
        "weather_agent",
        make_weather_agent(
            llm=llm,
            destination_fn=destination_fn,
            current_weather_fn=current_weather_fn,
            forecast_fn=forecast_fn,
        ),
    )
    graph.add_node("itinerary_agent", make_itinerary_agent(llm=llm))
    graph.add_node("final_agent", make_final_agent(llm=llm, include_weather=True))

    graph.add_edge(START, "flight_agent")
    graph.add_edge("flight_agent", "hotel_agent")
    graph.add_edge("hotel_agent", "weather_agent")
    graph.add_edge("weather_agent", "itinerary_agent")
    graph.add_edge("itinerary_agent", "final_agent")
    graph.add_edge("final_agent", END)

    return graph.compile(checkpointer=checkpointer)


# ======================== Public Runner ========================


def run_travel_agent_v2(
    user_input: str,
    thread_id: str | None = None,
    *,
    compiled_graph: Any | None = None,
    database_url: str | None = None,
) -> dict[str, Any]:
    """Execute the V2 MCP-powered travel planner graph for a user request."""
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
        else build_v2_graph(checkpointer=get_checkpointer(database_url=database_url))
    )

    result = active_graph.invoke(
        {
            "messages": [HumanMessage(content=cleaned_input)],
            "user_query": cleaned_input,
            "flight_results": "",
            "hotel_results": "",
            "weather_results": "",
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
        "weather_results": result.get("weather_results", ""),
        "itinerary": result.get("itinerary", ""),
        "llm_calls": result.get("llm_calls", 0),
    }

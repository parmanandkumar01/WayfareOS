"""WayfareOS V3 graph: Supervisor, Guardrails, MCP, Budget, and HITL."""

import uuid
from collections.abc import Mapping
from typing import Any, cast

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from wayfareos.core.agents.approval_agent import human_approval_agent
from wayfareos.core.agents.budget_agent import make_budget_agent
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
from wayfareos.core.agents.supervisor import (
    ROUTE_MAP,
    empty_constraints,
    guardrail_blocked_agent,
    make_supervisor_agent,
    route_after_agent,
    route_from_supervisor,
)
from wayfareos.core.agents.weather_agent import (
    DestinationFn,
    WeatherToolFn,
    make_weather_agent,
)
from wayfareos.core.checkpointer import get_checkpointer
from wayfareos.core.state import TravelState

# ======================== Serialization Helpers ========================


def _extract_interrupt_payload(result: Mapping[str, Any]) -> dict[str, Any] | None:
    """Extract the first LangGraph interrupt payload if execution paused."""
    interrupts = result.get("__interrupt__") or []
    if not interrupts:
        return None

    first = interrupts[0]
    payload = getattr(first, "value", first)
    return payload if isinstance(payload, dict) else {"value": payload}


def _serialize_v3_result(
    result: Mapping[str, Any],
    thread_id: str,
) -> dict[str, Any]:
    """Normalize paused, blocked, or completed V3 state for UI/API consumers."""
    messages = result.get("messages") or []
    last_message = str(messages[-1].content) if messages else ""
    interrupt_payload = _extract_interrupt_payload(result)

    if interrupt_payload is not None:
        answer = str(interrupt_payload.get("draft_itinerary") or result.get("itinerary", ""))
        approval_request = str(
            interrupt_payload.get("approval_request") or result.get("approval_request", "")
        )
        itinerary_text = answer
    else:
        answer = str(result.get("final_response") or last_message)
        approval_request = str(result.get("approval_request", ""))
        itinerary_text = str(result.get("itinerary", ""))

    return {
        "thread_id": thread_id,
        "answer": answer,
        "requires_approval": interrupt_payload is not None,
        "approval_request": approval_request,
        "flight_results": result.get("flight_results", ""),
        "hotel_results": result.get("hotel_results", ""),
        "weather_results": result.get("weather_results", ""),
        "budget_results": result.get("budget_results", ""),
        "itinerary": itinerary_text,
        "selected_agents": result.get("selected_agents", []),
        "trip_constraints": result.get("trip_constraints", empty_constraints()),
        "supervisor_reasoning": result.get("supervisor_reasoning", ""),
        "guardrail_allowed": result.get("guardrail_allowed", True),
        "guardrail_reason": result.get("guardrail_reason", ""),
        "approved": result.get("approved"),
        "human_feedback": result.get("human_feedback", ""),
        "llm_calls": result.get("llm_calls", 0),
    }


# ======================== Graph Builder ========================


def build_v3_graph(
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
    """Compile supervisor -> dynamic specialists -> itinerary -> HITL -> final."""
    graph: StateGraph[Any] = StateGraph(cast(Any, TravelState))

    graph.add_node("supervisor", make_supervisor_agent(llm=llm))
    graph.add_node("guardrail_blocked", guardrail_blocked_agent)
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
    graph.add_node("budget_agent", make_budget_agent(llm=llm))
    graph.add_node("itinerary_agent", make_itinerary_agent(llm=llm))
    graph.add_node("human_approval", human_approval_agent)
    graph.add_node(
        "final_agent",
        make_final_agent(
            llm=llm,
            include_weather=True,
            include_review=True,
        ),
    )

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", route_from_supervisor, cast(Any, ROUTE_MAP))
    graph.add_conditional_edges(
        "flight_agent",
        route_after_agent("flight_agent"),
        cast(Any, ROUTE_MAP),
    )
    graph.add_conditional_edges(
        "hotel_agent",
        route_after_agent("hotel_agent"),
        cast(Any, ROUTE_MAP),
    )
    graph.add_conditional_edges(
        "weather_agent",
        route_after_agent("weather_agent"),
        cast(Any, ROUTE_MAP),
    )
    graph.add_conditional_edges(
        "budget_agent",
        route_after_agent("budget_agent"),
        cast(Any, ROUTE_MAP),
    )
    graph.add_edge("itinerary_agent", "human_approval")
    graph.add_edge("human_approval", "final_agent")
    graph.add_edge("final_agent", END)
    graph.add_edge("guardrail_blocked", END)

    return graph.compile(checkpointer=checkpointer)


# ======================== Public Runners ========================


def run_travel_agent_v3(
    user_input: str,
    thread_id: str | None = None,
    *,
    compiled_graph: Any | None = None,
    database_url: str | None = None,
) -> dict[str, Any]:
    """Start a V3 run; stops at guardrail_blocked or pauses at human_approval."""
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
        else build_v3_graph(checkpointer=get_checkpointer(database_url=database_url))
    )

    result = active_graph.invoke(
        {
            "messages": [HumanMessage(content=cleaned_input)],
            "user_query": cleaned_input,
            "guardrail_allowed": True,
            "guardrail_reason": "",
            "selected_agents": [],
            "trip_constraints": empty_constraints(),
            "supervisor_reasoning": "",
            "flight_results": "",
            "hotel_results": "",
            "weather_results": "",
            "budget_results": "",
            "itinerary": "",
            "approval_request": "",
            "approved": False,
            "human_feedback": "",
            "final_response": "",
            "llm_calls": 0,
        },
        config=config,
    )
    return _serialize_v3_result(result, resolved_thread_id)


def resume_travel_agent_v3(
    thread_id: str,
    approved: bool,
    feedback: str = "",
    *,
    compiled_graph: Any | None = None,
    database_url: str | None = None,
) -> dict[str, Any]:
    """Resume a paused V3 LangGraph thread after human approval or revision."""
    resolved_thread_id = thread_id.strip()
    if not resolved_thread_id:
        raise ValueError("thread_id is required to resume a travel plan.")

    cleaned_feedback = feedback.strip()
    if not approved and not cleaned_feedback:
        raise ValueError("Please provide revision feedback when requesting changes.")

    config: RunnableConfig = {
        "configurable": {
            "thread_id": resolved_thread_id,
        }
    }

    active_graph = (
        compiled_graph
        if compiled_graph is not None
        else build_v3_graph(checkpointer=get_checkpointer(database_url=database_url))
    )

    result = active_graph.invoke(
        Command(
            resume={
                "approved": approved,
                "feedback": cleaned_feedback,
            }
        ),
        config=config,
    )
    return _serialize_v3_result(result, resolved_thread_id)

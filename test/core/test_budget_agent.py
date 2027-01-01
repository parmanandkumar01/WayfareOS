"""Offline unit tests for budget analyst agent and double-fallback resilience."""

from typing import Any

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core.agents.budget_agent import make_budget_agent
from wayfareos.core.agents.flight_agent import make_mcp_flight_agent
from wayfareos.core.agents.hotel_agent import make_mcp_hotel_agent
from wayfareos.core.agents.itinerary_agent import make_itinerary_agent


class _FakeLLM:
    def __init__(self, reply: str = "", error: Exception | None = None) -> None:
        self._reply = reply
        self._error = error
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.calls.append(messages)
        if self._error is not None:
            raise self._error
        return AIMessage(content=self._reply)


def test_budget_agent_includes_context_and_increments_llm_calls() -> None:
    fake_llm = _FakeLLM(reply="Overall feasibility: Feasible")
    node = make_budget_agent(llm=fake_llm)

    out = node(
        {
            "user_query": "7 days Japan under 2 lakhs",
            "trip_constraints": {"destination": "Japan", "budget": "2 lakhs"},
            "flight_results": "DEL -> NRT",
            "hotel_results": "Shinjuku stay",
            "weather_results": "18 C clear",
            "llm_calls": 2,
        }
    )

    assert out["budget_results"] == "Overall feasibility: Feasible"
    assert out["llm_calls"] == 3
    prompt = str(fake_llm.calls[0][-1].content)
    assert "2 lakhs" in prompt
    assert "DEL -> NRT" in prompt
    assert "Shinjuku stay" in prompt
    assert "18 C clear" in prompt


def test_budget_agent_degrades_gracefully_on_llm_error() -> None:
    fake_llm = _FakeLLM(error=RuntimeError("Groq timeout"))
    node = make_budget_agent(llm=fake_llm)

    out = node({"user_query": "Dubai 4 days", "llm_calls": 1})

    assert "temporarily unavailable" in out["budget_results"]
    assert out["llm_calls"] == 1


def test_mcp_flight_and_hotel_agents_survive_double_failure(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("AVIATIONSTACK_API_KEY", "SECRET_AV_KEY")
    clean_env.setenv("TAVILY_API_KEY", "SECRET_TAV_KEY")

    def fail_av(tool_name: str, tool_args: dict[str, Any] | None = None) -> Any:
        raise RuntimeError("MCP down SECRET_AV_KEY")

    def fail_rest(query: str) -> str:
        raise RuntimeError("REST down SECRET_AV_KEY")

    flight_out = make_mcp_flight_agent(
        aviation_call_fn=fail_av,
        fallback_search_fn=fail_rest,
    )({"user_query": "DEL to DXB", "llm_calls": 0})

    assert "non-live advice" in flight_out["flight_results"]
    assert "SECRET_AV_KEY" not in flight_out["flight_results"]
    assert flight_out["llm_calls"] == 0

    def fail_tav(query: str) -> Any:
        raise RuntimeError("Tavily MCP down SECRET_TAV_KEY")

    def fail_sdk(query: str) -> str:
        raise RuntimeError("Tavily SDK down SECRET_TAV_KEY")

    hotel_out = make_mcp_hotel_agent(
        mcp_search_fn=fail_tav,
        fallback_search_fn=fail_sdk,
    )({"user_query": "Dubai hotels"})

    assert "non-live advice" in hotel_out["hotel_results"]
    assert "SECRET_TAV_KEY" not in hotel_out["hotel_results"]


def test_itinerary_agent_injects_constraints_and_budget_when_present() -> None:
    fake_llm = _FakeLLM(reply="Day 1 plan")
    node = make_itinerary_agent(llm=fake_llm)

    node(
        {
            "user_query": "Tokyo 3 days",
            "trip_constraints": {"travel_style": "budget"},
            "flight_results": "DEL -> NRT",
            "hotel_results": "Hostel",
            "weather_results": "Cool",
            "budget_results": "Feasibility: Tight",
            "llm_calls": 0,
        }
    )

    prompt = str(fake_llm.calls[0][-1].content)
    assert "travel_style" in prompt
    assert "Feasibility: Tight" in prompt

"""Offline unit tests for WayfareOS V3 guardrail, supervisor, and JSON parsing."""

import json
from typing import Any, cast

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core.agents.supervisor import (
    AGENT_ORDER,
    guardrail_blocked_agent,
    make_supervisor_agent,
    route_after_agent,
    route_from_supervisor,
)
from wayfareos.core.llm import extract_json_object
from wayfareos.core.state import TravelState


class _FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        idx = len(self.calls)
        self.calls.append(messages)
        return AIMessage(content=self._responses[idx])


def test_extract_json_object_parses_embedded_and_rejects_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parsed = extract_json_object('Result:\n```json\n{"allowed": true}\n```')
    assert parsed == {"allowed": True}

    with pytest.raises(ValueError, match="JSON object"):
        extract_json_object("No braces here")

    with pytest.raises(ValueError, match="Expecting property name"):
        extract_json_object("{not valid json}")

    monkeypatch.setattr(json, "loads", lambda _: ["not", "an", "object"])
    with pytest.raises(TypeError, match="must be an object"):
        extract_json_object('{"a": 1}')


def test_supervisor_routes_partial_request_and_filters_unknown_agents() -> None:
    fake_llm = _FakeLLM(
        responses=[
            json.dumps({"allowed": True, "reason": "Weather travel query"}),
            json.dumps(
                {
                    "selected_agents": ["weather_agent", "crypto_agent", "hotel_agent"],
                    "trip_constraints": {
                        "destination": "Tokyo",
                        "origin": "Delhi",
                        "duration": "4 days",
                        "extra_unwanted": "ignored",
                    },
                    "reasoning": "Only hotel and weather info requested.",
                }
            ),
        ]
    )
    node = make_supervisor_agent(llm=fake_llm)

    out = cast(
        TravelState,
        node({"user_query": "Best hotels and weather in Tokyo for 4 days", "llm_calls": 0}),
    )

    assert out["guardrail_allowed"] is True
    assert out["selected_agents"] == ["hotel_agent", "weather_agent", "itinerary_agent"]
    assert out["trip_constraints"]["destination"] == "Tokyo"
    assert "extra_unwanted" not in out["trip_constraints"]
    assert out["llm_calls"] == 2
    assert route_from_supervisor(out) == "hotel_agent"
    assert route_after_agent("hotel_agent")(out) == "weather_agent"
    assert route_after_agent("weather_agent")(out) == "itinerary_agent"


def test_supervisor_blocks_off_topic_request() -> None:
    fake_llm = _FakeLLM(
        responses=[
            json.dumps({"allowed": False, "reason": "Not a travel request."}),
        ]
    )
    node = make_supervisor_agent(llm=fake_llm)

    out = cast(
        TravelState,
        node({"user_query": "Write a sorting algorithm in C++", "llm_calls": 0}),
    )

    assert out["guardrail_allowed"] is False
    assert out["selected_agents"] == []
    assert out["llm_calls"] == 1
    assert route_from_supervisor(out) == "guardrail_blocked"

    blocked = guardrail_blocked_agent(out)
    assert blocked["final_response"] == "Not a travel request."


def test_supervisor_fallbacks_on_malformed_json() -> None:
    fake_llm = _FakeLLM(
        responses=[
            "not json at all",
            "still not json",
        ]
    )
    node = make_supervisor_agent(llm=fake_llm)

    out = cast(
        TravelState,
        node({"user_query": "Plan a 5-day Dubai trip", "llm_calls": 0}),
    )

    assert out["guardrail_allowed"] is True
    assert out["selected_agents"] == list(AGENT_ORDER)
    assert out["llm_calls"] == 2
    assert route_from_supervisor(out) == "flight_agent"


def test_route_after_agent_rejects_unknown_node() -> None:
    with pytest.raises(ValueError, match="Unknown agent"):
        route_after_agent("mystery_agent")

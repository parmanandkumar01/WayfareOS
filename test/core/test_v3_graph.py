"""Offline unit tests for WayfareOS V3 graph with Guardrail and HITL resume."""

import json
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core.checkpointer import create_sqlite_checkpointer
from wayfareos.core.graphs.v3_graph import (
    build_v3_graph,
    resume_travel_agent_v3,
    run_travel_agent_v3,
)


class _FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        idx = len(self.calls)
        self.calls.append(messages)
        return AIMessage(content=self._responses[idx])


def test_v3_graph_blocks_off_topic_query_without_running_specialists(
    tmp_path: Path,
) -> None:
    saver, conn = create_sqlite_checkpointer(tmp_path / "v3_block.db")
    try:
        called: list[str] = []
        fake_llm = _FakeLLM(
            responses=[json.dumps({"allowed": False, "reason": "Off-topic coding request."})]
        )
        graph = build_v3_graph(
            checkpointer=saver,
            llm=fake_llm,
            aviation_call_fn=lambda tool, args=None: called.append("flight"),
            hotel_mcp_fn=lambda query: called.append("hotel"),
            destination_fn=lambda query: called.append("weather") or "Tokyo",
        )

        result = run_travel_agent_v3(
            user_input="Invert a binary tree in Python",
            thread_id="blocked_1",
            compiled_graph=graph,
        )

        assert result["guardrail_allowed"] is False
        assert result["requires_approval"] is False
        assert result["answer"] == "Off-topic coding request."
        assert called == []
        assert result["llm_calls"] == 1
    finally:
        conn.close()


def test_v3_graph_pauses_for_hitl_and_approves(tmp_path: Path) -> None:
    saver, conn = create_sqlite_checkpointer(tmp_path / "v3_approve.db")
    try:
        fake_llm = _FakeLLM(
            responses=[
                json.dumps({"allowed": True, "reason": "Valid travel request"}),
                json.dumps(
                    {
                        "selected_agents": ["hotel_agent", "weather_agent", "itinerary_agent"],
                        "trip_constraints": {"destination": "Kyoto", "duration": "3 days"},
                        "reasoning": "Only hotels and weather requested.",
                    }
                ),
                "DRAFT_KYOTO_ITINERARY",
                "FINAL_APPROVED_KYOTO_PLAN",
            ]
        )
        skipped_calls: list[str] = []

        graph = build_v3_graph(
            checkpointer=saver,
            llm=fake_llm,
            aviation_call_fn=lambda tool, args=None: skipped_calls.append("flight"),
            hotel_mcp_fn=lambda query: "MOCK_KYOTO_HOTELS",
            destination_fn=lambda query: "Kyoto",
            current_weather_fn=lambda city: {
                "city": city,
                "temperature_c": 16,
                "feels_like_c": 15,
                "humidity": 60,
                "condition": "cloudy",
                "wind_speed": 2.0,
            },
            forecast_fn=lambda city: {"city": city, "forecast": []},
        )

        draft = run_travel_agent_v3(
            user_input="Hotels and weather for 3 days in Kyoto",
            thread_id="kyoto_hitl_1",
            compiled_graph=graph,
        )

        assert draft["requires_approval"] is True
        assert draft["answer"] == "DRAFT_KYOTO_ITINERARY"
        assert draft["selected_agents"] == ["hotel_agent", "weather_agent", "itinerary_agent"]
        assert skipped_calls == []

        final = resume_travel_agent_v3(
            thread_id="kyoto_hitl_1",
            approved=True,
            compiled_graph=graph,
        )

        assert final["requires_approval"] is False
        assert final["approved"] is True
        assert final["answer"] == "FINAL_APPROVED_KYOTO_PLAN"
        final_prompt = str(fake_llm.calls[3][-1].content)
        assert "approved the draft" in final_prompt
    finally:
        conn.close()


def test_v3_graph_resumes_with_revision_feedback(tmp_path: Path) -> None:
    saver, conn = create_sqlite_checkpointer(tmp_path / "v3_revise.db")
    try:
        fake_llm = _FakeLLM(
            responses=[
                json.dumps({"allowed": True, "reason": ""}),
                json.dumps(
                    {
                        "selected_agents": ["budget_agent", "itinerary_agent"],
                        "trip_constraints": {"destination": "Goa", "budget": "25000 INR"},
                        "reasoning": "Budget and itinerary focus.",
                    }
                ),
                "BUDGET_ASSESSMENT_GOA",
                "DRAFT_GOA_PLAN",
                "FINAL_REVISED_GOA_PLAN",
            ]
        )

        graph = build_v3_graph(checkpointer=saver, llm=fake_llm)

        paused = run_travel_agent_v3(
            user_input="3 days Goa budget 25000 INR",
            thread_id="goa_revise_1",
            compiled_graph=graph,
        )
        assert paused["requires_approval"] is True
        assert paused["budget_results"] == "BUDGET_ASSESSMENT_GOA"

        revised = resume_travel_agent_v3(
            thread_id="goa_revise_1",
            approved=False,
            feedback="Add one relaxed beach morning and cut hotel spend.",
            compiled_graph=graph,
        )
        assert revised["requires_approval"] is False
        assert revised["approved"] is False
        assert revised["human_feedback"] == "Add one relaxed beach morning and cut hotel spend."
        assert revised["answer"] == "FINAL_REVISED_GOA_PLAN"
        final_prompt = str(fake_llm.calls[4][-1].content)
        assert "relaxed beach morning" in final_prompt
    finally:
        conn.close()


def test_resume_validates_thread_and_rejection_feedback(tmp_path: Path) -> None:
    saver, conn = create_sqlite_checkpointer(tmp_path / "v3_val.db")
    try:
        graph = build_v3_graph(checkpointer=saver, llm=_FakeLLM(responses=[]))

        with pytest.raises(ValueError, match="thread_id is required"):
            resume_travel_agent_v3("   ", approved=True, compiled_graph=graph)

        with pytest.raises(ValueError, match="revision feedback"):
            resume_travel_agent_v3("t1", approved=False, feedback="  ", compiled_graph=graph)
    finally:
        conn.close()

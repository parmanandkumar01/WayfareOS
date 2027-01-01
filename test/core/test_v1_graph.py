"""Unit tests for the WayfareOS V1 sequential LangGraph workflow."""

from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core.checkpointer import create_sqlite_checkpointer
from wayfareos.core.graphs.v1_graph import build_v1_graph, run_travel_agent


class _FakeLLM:
    """Minimal chat model double recording prompts in order."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        idx = len(self.calls)
        self.calls.append(messages)
        return AIMessage(content=self._responses[idx])


def test_v1_graph_executes_all_nodes_persists_state_and_counts_llm_calls(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "v1_test.db"
    saver, conn = create_sqlite_checkpointer(db_path)
    try:
        flight_queries: list[str] = []
        hotel_queries: list[str] = []

        def fake_flights(query: str) -> str:
            flight_queries.append(query)
            return "MOCK_FLIGHTS: DEL -> NRT AI306"

        def fake_hotels(query: str) -> str:
            hotel_queries.append(query)
            return "MOCK_HOTELS: Hotel Gracery Shinjuku"

        fake_llm = _FakeLLM(
            responses=[
                "MOCK_ITINERARY: Day 1 Shinjuku, Day 2 Asakusa",
                "MOCK_FINAL: 1. Trip Summary ... 6. Final Recommendations",
            ]
        )

        graph = build_v1_graph(
            checkpointer=saver,
            llm=fake_llm,
            flight_search_fn=fake_flights,
            hotel_search_fn=fake_hotels,
        )

        result = run_travel_agent(
            user_input="Plan a 3-day Tokyo trip from Delhi",
            thread_id="thread_abc",
            compiled_graph=graph,
        )

        assert flight_queries == ["Plan a 3-day Tokyo trip from Delhi"]
        assert hotel_queries == ["Best hotels for Plan a 3-day Tokyo trip from Delhi"]
        assert result["thread_id"] == "thread_abc"
        assert result["flight_results"] == "MOCK_FLIGHTS: DEL -> NRT AI306"
        assert result["hotel_results"] == "MOCK_HOTELS: Hotel Gracery Shinjuku"
        assert result["itinerary"] == "MOCK_ITINERARY: Day 1 Shinjuku, Day 2 Asakusa"
        assert result["answer"] == "MOCK_FINAL: 1. Trip Summary ... 6. Final Recommendations"
        # Only itinerary_agent and final_agent invoke the LLM (not flight/hotel tools).
        assert result["llm_calls"] == 2
        assert len(fake_llm.calls) == 2

        itinerary_prompt = str(fake_llm.calls[0][-1].content)
        assert "MOCK_FLIGHTS" in itinerary_prompt
        assert "MOCK_HOTELS" in itinerary_prompt

        final_prompt = str(fake_llm.calls[1][-1].content)
        assert "MOCK_ITINERARY" in final_prompt

        snapshot = graph.get_state({"configurable": {"thread_id": "thread_abc"}})
        assert snapshot.values["itinerary"] == "MOCK_ITINERARY: Day 1 Shinjuku, Day 2 Asakusa"
    finally:
        conn.close()


def test_run_travel_agent_generates_thread_id_and_rejects_empty_input(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "v1_empty.db"
    saver, conn = create_sqlite_checkpointer(db_path)
    try:
        graph = build_v1_graph(
            checkpointer=saver,
            llm=_FakeLLM(responses=["Draft", "Final"]),
            flight_search_fn=lambda _: "Flights",
            hotel_search_fn=lambda _: "Hotels",
        )

        with pytest.raises(ValueError, match="cannot be empty"):
            run_travel_agent("   ", compiled_graph=graph)

        result = run_travel_agent("Dubai 3 days", compiled_graph=graph)
        assert result["thread_id"].startswith("trip_")
        assert len(result["thread_id"]) > 10
    finally:
        conn.close()

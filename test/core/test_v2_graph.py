"""Offline unit tests for WayfareOS V2 MCP LangGraph workflow."""

from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from wayfareos.core.checkpointer import create_sqlite_checkpointer
from wayfareos.core.graphs.v2_graph import build_v2_graph, run_travel_agent_v2


class _FakeLLM:
    """Minimal chat model double recording prompts across V2 nodes."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        idx = len(self.calls)
        self.calls.append(messages)
        return AIMessage(content=self._responses[idx])


def test_v2_graph_runs_all_five_agents_and_counts_llm_calls(tmp_path: Path) -> None:
    db_path = tmp_path / "v2_test.db"
    saver, conn = create_sqlite_checkpointer(db_path)
    try:
        fake_llm = _FakeLLM(
            responses=[
                "MOCK_FLIGHT_GUIDE: DEL -> NRT",
                "MOCK_ITINERARY: Day 1 Shinjuku",
                "MOCK_FINAL: 7-section plan",
            ]
        )

        aviation_calls: list[str] = []

        def fake_aviation(tool_name: str, tool_args: dict[str, Any] | None = None) -> Any:
            aviation_calls.append(tool_name)
            return [{"iata": "DEL"}, {"iata": "NRT"}]

        graph = build_v2_graph(
            checkpointer=saver,
            llm=fake_llm,
            aviation_call_fn=fake_aviation,
            hotel_mcp_fn=lambda q: {
                "results": [
                    {
                        "title": "Hotel Gracery",
                        "url": "https://example.com/gracery",
                        "content": "Shinjuku stay",
                    }
                ]
            },
            destination_fn=lambda q: "Tokyo",
            current_weather_fn=lambda city: {
                "city": city,
                "temperature_c": 18.5,
                "feels_like_c": 18.0,
                "humidity": 52,
                "condition": "clear sky",
                "wind_speed": 3.2,
            },
            forecast_fn=lambda city: {
                "city": city,
                "forecast": [
                    {
                        "datetime": "2027-02-01 09:00:00",
                        "temperature_c": 19.0,
                        "condition": "sunny",
                    }
                ],
            },
        )

        result = run_travel_agent_v2(
            user_input="Plan a 5-day Tokyo trip from Delhi",
            thread_id="v2_thread_1",
            compiled_graph=graph,
        )

        assert aviation_calls == ["list_airports", "list_airlines"]
        assert result["thread_id"] == "v2_thread_1"
        assert "MOCK_FLIGHT_GUIDE" in result["flight_results"]
        assert "Hotel Gracery" in result["hotel_results"]
        assert "18.5 °C" in result["weather_results"]
        assert "clear sky" in result["weather_results"]
        assert "sunny" in result["weather_results"]
        assert result["itinerary"] == "MOCK_ITINERARY: Day 1 Shinjuku"
        assert result["answer"] == "MOCK_FINAL: 7-section plan"
        # flight_agent (LLM) + weather_agent (destination) + itinerary + final = 4
        assert result["llm_calls"] == 4

        final_prompt = str(fake_llm.calls[2][-1].content)
        assert "## 4. Weather & Packing" in final_prompt
        assert "## 7. Final Recommendations" in final_prompt
        assert "18.5 °C" in final_prompt
    finally:
        conn.close()


def test_v2_graph_falls_back_gracefully_when_mcp_servers_fail(
    clean_env: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    clean_env.setenv("OPENWEATHER_API_KEY", "SECRET_OW_VALUE")
    db_path = tmp_path / "v2_fallback.db"
    saver, conn = create_sqlite_checkpointer(db_path)
    try:
        fake_llm = _FakeLLM(responses=["Draft", "Final"])

        def fail_aviation(tool_name: str, tool_args: dict[str, Any] | None = None) -> Any:
            raise RuntimeError("uvx failed")

        def fail_hotel(query: str) -> Any:
            raise RuntimeError("tavily MCP down")

        def fail_weather(city: str) -> Any:
            raise RuntimeError("failed with SECRET_OW_VALUE")

        graph = build_v2_graph(
            checkpointer=saver,
            llm=fake_llm,
            aviation_call_fn=fail_aviation,
            flight_fallback_fn=lambda _: "REST_FLIGHTS_OK",
            hotel_mcp_fn=fail_hotel,
            hotel_fallback_fn=lambda _: "SDK_HOTELS_OK",
            destination_fn=lambda _: "Dubai",
            current_weather_fn=fail_weather,
            forecast_fn=fail_weather,
        )

        result = run_travel_agent_v2(
            user_input="Dubai 3 days",
            compiled_graph=graph,
        )

        assert "REST_FLIGHTS_OK" in result["flight_results"]
        assert "SDK_HOTELS_OK" in result["hotel_results"]
        assert "temporarily unavailable" in result["weather_results"]
        assert "SECRET_OW_VALUE" not in result["weather_results"]
        # flight_agent fell back without calling LLM -> weather(1) + itinerary(1) + final(1) = 3
        assert result["llm_calls"] == 3
    finally:
        conn.close()


def test_run_travel_agent_v2_rejects_empty_input(tmp_path: Path) -> None:
    db_path = tmp_path / "v2_empty.db"
    saver, conn = create_sqlite_checkpointer(db_path)
    try:
        graph = build_v2_graph(checkpointer=saver, llm=_FakeLLM(responses=[]))
        with pytest.raises(ValueError, match="cannot be empty"):
            run_travel_agent_v2("   ", compiled_graph=graph)
    finally:
        conn.close()

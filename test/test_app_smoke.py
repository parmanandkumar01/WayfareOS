"""Offline Streamlit smoke tests for WayfareOS UI (V1, V2, and V3 HITL)."""

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

import wayfareos.app as app_module
from wayfareos.components.results_view import build_export_filename

MAIN_PATH = str(Path(__file__).resolve().parent.parent / "main.py")


def test_build_export_filename_sanitizes_thread_id() -> None:
    assert build_export_filename("trip_abc123") == "wayfareos_plan_trip_abc123.md"
    assert build_export_filename("../../evil!") == "wayfareos_plan_evil.md"
    assert build_export_filename("!!!") == "wayfareos_plan_trip.md"


def test_app_renders_v3_default_and_handles_sample_prompt() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    assert not app_test.exception
    assert any("Plan your next trip" in md.value for md in app_test.markdown)
    assert any("Mode: V3" in md.value for md in app_test.markdown)
    assert any(btn.label == "Check connections" for btn in app_test.button)

    japan_btn = next(btn for btn in app_test.button if btn.label == "Japan, 7 days")
    japan_btn.click().run(timeout=10)

    assert not app_test.exception
    prompt_value = app_test.text_area[0].value
    assert prompt_value is not None
    assert "Japan" in prompt_value


def test_app_shows_friendly_error_on_empty_submit() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    submit_btn = next(btn for btn in app_test.button if btn.label == "Build itinerary")
    submit_btn.click().run(timeout=10)

    assert not app_test.exception
    assert len(app_test.error) == 1
    assert "trip request" in app_test.error[0].value.lower()


def test_app_v3_hitl_pause_validation_and_approve(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("LLM_PROVIDER", "gemini")
    clean_env.setenv("GEMINI_API_KEY", "dummy-key")
    clean_env.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    draft_payload: dict[str, Any] = {
        "thread_id": "v3_ui_thread",
        "answer": "# Tokyo Draft\n\nDay 1 Shibuya",
        "requires_approval": True,
        "approval_request": "Review draft before finalizing.",
        "flight_results": "DEL to NRT",
        "hotel_results": "Hotel Gracery",
        "weather_results": "18 C clear",
        "budget_results": "Feasible",
        "itinerary": "Day 1 Shibuya",
        "selected_agents": ["flight_agent", "hotel_agent", "budget_agent", "itinerary_agent"],
        "trip_constraints": {"destination": "Tokyo", "budget": "2 lakhs"},
        "supervisor_reasoning": "Full trip requested.",
        "guardrail_allowed": True,
        "guardrail_reason": "",
        "approved": False,
        "human_feedback": "",
        "llm_calls": 4,
    }
    final_payload: dict[str, Any] = {
        **draft_payload,
        "answer": "# Tokyo Final Plan\n\nApproved!",
        "requires_approval": False,
        "approved": True,
        "llm_calls": 5,
    }

    monkeypatch.setattr(app_module, "run_travel_agent_v3", lambda **_: dict(draft_payload))
    monkeypatch.setattr(app_module, "resume_travel_agent_v3", lambda **_: dict(final_payload))

    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)
    app_test.text_area[0].set_value("Plan 4 days in Tokyo from Delhi").run(timeout=10)
    next(btn for btn in app_test.button if btn.label == "Build itinerary").click().run(timeout=10)

    assert not app_test.exception
    assert any("Guardrail passed" in md.value for md in app_test.markdown)
    assert any("Review draft itinerary" in md.value for md in app_test.markdown)

    # Empty revision feedback should display a friendly validation error.
    next(btn for btn in app_test.button if btn.label == "Revise with feedback").click().run(
        timeout=10
    )
    assert len(app_test.error) == 1
    assert "revision feedback" in app_test.error[0].value.lower()

    # Approving resumes and hides the approval panel.
    next(btn for btn in app_test.button if btn.label == "Approve and finalize").click().run(
        timeout=10
    )
    assert not app_test.exception
    assert any("Tokyo Final Plan" in md.value for md in app_test.markdown)
    assert not any(btn.label == "Approve and finalize" for btn in app_test.button)

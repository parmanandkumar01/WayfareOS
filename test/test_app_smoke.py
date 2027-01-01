"""Offline Streamlit smoke tests for WayfareOS V1 UI."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from wayfareos.components.results_view import build_export_filename

MAIN_PATH = str(Path(__file__).resolve().parent.parent / "main.py")


def test_build_export_filename_sanitizes_thread_id() -> None:
    assert build_export_filename("trip_abc123") == "wayfareos_plan_trip_abc123.md"
    assert build_export_filename("../../evil!") == "wayfareos_plan_evil.md"
    assert build_export_filename("!!!") == "wayfareos_plan_trip.md"


def test_app_renders_empty_state_and_handles_quick_prompt() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    assert not app_test.exception
    assert len(app_test.title) == 1
    assert "Plan Your Perfect Trip" in app_test.title[0].value
    assert len(app_test.info) == 1

    japan_btn = next(btn for btn in app_test.button if btn.label == "Japan Trip")
    japan_btn.click().run(timeout=10)

    assert not app_test.exception
    prompt_value = app_test.text_area[0].value
    assert prompt_value is not None
    assert "Japan trip" in prompt_value


def test_app_shows_friendly_error_on_empty_submit() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    submit_btn = next(btn for btn in app_test.button if btn.label == "Generate Travel Plan")
    submit_btn.click().run(timeout=10)

    assert not app_test.exception
    assert len(app_test.error) == 1
    assert "enter a travel request" in app_test.error[0].value.lower()

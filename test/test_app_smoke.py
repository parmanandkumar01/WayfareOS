"""Offline Streamlit smoke tests for WayfareOS V1 UI."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from wayfareos.components.results_view import build_export_filename

MAIN_PATH = str(Path(__file__).resolve().parent.parent / "main.py")


def test_build_export_filename_sanitizes_thread_id() -> None:
    assert build_export_filename("trip_abc123") == "wayfareos_plan_trip_abc123.md"
    assert build_export_filename("../../evil!") == "wayfareos_plan_evil.md"
    assert build_export_filename("!!!") == "wayfareos_plan_trip.md"


def test_app_renders_hero_and_handles_quick_prompt() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    assert not app_test.exception
    assert any("Plan Your Perfect Trip with AI" in md.value for md in app_test.markdown)

    japan_btn = next(btn for btn in app_test.button if btn.label == "Japan Trip")
    japan_btn.click().run(timeout=10)

    assert not app_test.exception
    prompt_value = app_test.text_area[0].value
    assert prompt_value is not None
    assert "Japan trip" in prompt_value


def test_app_shows_friendly_error_on_empty_submit() -> None:
    app_test = AppTest.from_file(MAIN_PATH)
    app_test.run(timeout=10)

    submit_btn = next(btn for btn in app_test.button if btn.label == "Generate Plan")
    submit_btn.click().run(timeout=10)

    assert not app_test.exception
    assert len(app_test.error) == 1
    assert "enter your travel request" in app_test.error[0].value.lower()

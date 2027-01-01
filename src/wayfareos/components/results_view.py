"""Structured itinerary view with download, copy text, and detail tabs."""

import html
import re
from collections.abc import Mapping
from typing import Any

import streamlit as st

# ======================== Helpers ========================


def build_export_filename(thread_id: str) -> str:
    """Return a sanitized Markdown export filename derived from thread_id."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", thread_id)[:24] or "trip"
    return f"wayfareos_plan_{safe_id}.md"


def _render_report_sheet(content: str, fallback: str) -> None:
    """Render Markdown inside a clean white brochure panel."""
    with st.container(key="pdf_sheet"):
        st.markdown(content or fallback)


def _result_heading(result: Mapping[str, Any]) -> str:
    """Choose a clear heading reflecting guardrail, draft, or final state."""
    if not bool(result.get("guardrail_allowed", True)):
        return "Request blocked"
    if bool(result.get("requires_approval")):
        return "Draft travel plan"
    return "Travel plan"


# ======================== Results Renderer ========================


def render_results_view(
    result: Mapping[str, Any] | None,
    error_message: str | None,
) -> None:
    """Render error message or structured travel plan card."""
    if error_message:
        st.error(error_message)

    if result is None:
        return

    thread_id = str(result.get("thread_id", ""))
    answer = str(result.get("answer", ""))
    flight_results = str(result.get("flight_results", ""))
    hotel_results = str(result.get("hotel_results", ""))
    weather_results = str(result.get("weather_results", ""))
    budget_results = str(result.get("budget_results", ""))
    itinerary = str(result.get("itinerary", ""))
    llm_calls = int(result.get("llm_calls", 0))
    workflow_label = str(result.get("workflow_version", "V3"))
    heading = _result_heading(result)

    safe_thread_text = html.escape(thread_id or "-")
    safe_mode_text = html.escape(workflow_label)
    safe_heading = html.escape(heading)

    with st.container(key="result_section"):
        header_col, action_col = st.columns(
            [3.2, 1.3],
            vertical_alignment="center",
        )
        with header_col:
            st.markdown(
                f"""
                <div class="wf-card-header" style="margin-bottom: 6px;">
                    <div>
                        <h2>{safe_heading}</h2>
                        <p>
                            Thread: {safe_thread_text} |
                            Mode: {safe_mode_text} |
                            LLM calls: {llm_calls}
                        </p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with action_col, st.container(key="download_md_btn"):
            st.download_button(
                label="Download Markdown",
                data=answer,
                file_name=build_export_filename(thread_id),
                mime="text/markdown",
                width="stretch",
            )

        tab_plan, tab_flights, tab_hotels, tab_weather, tab_budget, tab_itinerary = st.tabs(
            [
                "Itinerary",
                "Flights",
                "Hotels",
                "Weather",
                "Budget",
                "Working notes",
            ]
        )

        with tab_plan:
            _render_report_sheet(
                answer,
                "No final travel plan was returned.",
            )
            with st.expander("Raw Markdown for copy"):
                st.code(
                    answer,
                    language="markdown",
                )

        with tab_flights:
            st.markdown(flight_results or "No flight data available.")

        with tab_hotels:
            st.markdown(hotel_results or "No hotel data available.")

        with tab_weather:
            st.markdown(
                weather_results or "Weather lookup runs in V2 and V3 workflow modes when selected."
            )

        with tab_budget:
            st.markdown(
                budget_results or "Budget analysis runs in V3 mode when selected by the supervisor."
            )

        with tab_itinerary:
            st.markdown(itinerary or "No working draft available.")

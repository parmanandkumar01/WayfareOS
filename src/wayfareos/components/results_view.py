"""Travel plan output component with tabs, copy view, and Markdown export."""

import re
from collections.abc import Mapping
from typing import Any

import streamlit as st

# ======================== Helpers ========================


def build_export_filename(thread_id: str) -> str:
    """Return a sanitized Markdown export filename derived from thread_id."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", thread_id)[:24] or "trip"
    return f"wayfareos_plan_{safe_id}.md"


# ======================== Results Renderer ========================


def render_results_view(
    result: Mapping[str, Any] | None,
    error_message: str | None,
) -> None:
    """Render error, empty state, or structured multi-tab travel plan."""
    if error_message:
        st.error(error_message)

    if result is None:
        st.info(
            "Choose a quick prompt above or describe your destination, dates, "
            "and budget, then click **Generate Travel Plan**."
        )
        return

    thread_id = str(result.get("thread_id", ""))
    answer = str(result.get("answer", ""))
    flight_results = str(result.get("flight_results", ""))
    hotel_results = str(result.get("hotel_results", ""))
    itinerary = str(result.get("itinerary", ""))
    llm_calls = int(result.get("llm_calls", 0))

    st.divider()
    st.markdown("### Your AI Travel Plan")

    metric_col1, metric_col2, metric_col3 = st.columns(3)
    with metric_col1:
        st.metric(
            label="Thread ID",
            value=thread_id[:16] + ("..." if len(thread_id) > 16 else ""),
        )
    with metric_col2:
        st.metric(
            label="LLM Calls",
            value=llm_calls,
        )
    with metric_col3:
        st.metric(
            label="Workflow",
            value="V1 Linear",
        )

    st.download_button(
        label="Download Plan (.md)",
        data=answer,
        file_name=build_export_filename(thread_id),
        mime="text/markdown",
        width="stretch",
    )

    tab_plan, tab_flights, tab_hotels, tab_itinerary = st.tabs(
        [
            "Travel Plan",
            "Flights",
            "Hotels",
            "Draft Itinerary",
        ]
    )

    with tab_plan:
        st.markdown(answer or "No final travel plan was returned.")
        with st.expander("Copy-Friendly Markdown"):
            st.code(
                answer,
                language="markdown",
            )

    with tab_flights:
        st.markdown(flight_results or "No flight data available.")

    with tab_hotels:
        st.markdown(hotel_results or "No hotel data available.")

    with tab_itinerary:
        st.markdown(itinerary or "No draft itinerary available.")

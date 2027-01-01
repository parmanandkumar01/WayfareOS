"""Sidebar component showing readiness status and session controls."""

from collections.abc import Callable

import streamlit as st

from wayfareos.config import get_default_origin_iata, get_env_status

# ======================== Constants ========================

KEY_LABELS: tuple[tuple[str, str], ...] = (
    ("GROQ_API_KEY", "Groq LLM"),
    ("AVIATIONSTACK_API_KEY", "AviationStack"),
    ("TAVILY_API_KEY", "Tavily Search"),
    ("OPENWEATHER_API_KEY", "OpenWeather (V2)"),
)


# ======================== Sidebar Renderer ========================


def render_sidebar(
    thread_id: str | None,
    on_new_trip: Callable[[], None],
) -> None:
    """Render environment status booleans, defaults, and trip reset action."""
    env_status = get_env_status()
    persistence_mode = "PostgreSQL" if env_status["DATABASE_URL"] else "Local SQLite"

    with st.sidebar:
        st.markdown("### ✈️ WayfareOS")
        st.caption("Version **V1** · Multi-Agent Travel Planner")
        st.divider()

        st.markdown("**Runtime Settings**")
        st.write(f"Default origin: `{get_default_origin_iata()}`")
        st.write(f"Persistence: `{persistence_mode}`")
        if thread_id:
            st.write(f"Thread: `{thread_id}`")

        st.button(
            "Start New Trip",
            on_click=on_new_trip,
            width="stretch",
        )

        st.divider()
        st.markdown("**API Key Readiness**")
        for env_key, label in KEY_LABELS:
            badge = "✅" if env_status[env_key] else "⚠️"
            st.write(f"{badge} {label}")

        st.caption("Values are never shown — presence flags only.")

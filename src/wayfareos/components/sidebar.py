"""Sidebar component with version switcher, connection checks, and reset control."""

from collections.abc import Callable, Mapping
from typing import Any

import streamlit as st

from wayfareos.config import get_default_origin_iata, get_env_status

# ======================== Constants ========================

WORKFLOW_MODES: tuple[str, ...] = (
    "V3 (Supervisor, Guardrails, HITL)",
    "V2 (MCP and weather)",
    "V1 (Direct APIs)",
)

KEY_LABELS: tuple[tuple[str, str], ...] = (
    ("GEMINI_API_KEY", "Gemini"),
    ("GROQ_API_KEY", "Groq"),
    ("AVIATIONSTACK_API_KEY", "AviationStack"),
    ("TAVILY_API_KEY", "Tavily"),
    ("OPENWEATHER_API_KEY", "OpenWeather"),
)


# ======================== Sidebar Renderer ========================


def render_sidebar(
    thread_id: str | None,
    workflow_mode_key: str,
    mcp_health: Mapping[str, Mapping[str, Any]] | None,
    on_new_trip: Callable[[], None],
    on_check_mcp: Callable[[], None],
) -> str:
    """Render workflow selector, runtime settings, connection checks, and key flags."""
    env_status = get_env_status()
    persistence_mode = "PostgreSQL" if env_status["DATABASE_URL"] else "SQLite"

    with st.sidebar:
        st.markdown("### WayfareOS")
        st.caption("Trip planner workspace")
        st.divider()

        selected_mode = st.selectbox(
            label="Version",
            options=WORKFLOW_MODES,
            key=workflow_mode_key,
        )

        st.markdown("**Settings**")
        st.write(f"Origin airport: `{get_default_origin_iata()}`")
        st.write(f"Storage: `{persistence_mode}`")
        if thread_id:
            st.write(f"Thread: `{thread_id}`")

        st.button(
            "New trip",
            on_click=on_new_trip,
            width="stretch",
        )

        st.divider()
        st.markdown("**MCP servers**")
        st.button(
            "Check connections",
            on_click=on_check_mcp,
            width="stretch",
        )

        if mcp_health is None:
            st.caption("Run a check to verify Tavily, AviationStack, and Weather.")
        else:
            for server_name, info in mcp_health.items():
                is_ok = bool(info.get("ok"))
                if is_ok:
                    tools = info.get("tools") or []
                    tools_text = ", ".join(tools) if tools else "none"
                    st.write(f"**{server_name}**: Connected (`{tools_text}`)")
                else:
                    error_text = str(info.get("error") or "Connection failed")
                    st.write(f"**{server_name}**: Unavailable ({error_text})")

        st.divider()
        st.markdown("**API keys**")
        for env_key, label in KEY_LABELS:
            state_text = "Ready" if env_status[env_key] else "Missing"
            st.write(f"**{label}**: {state_text}")

        st.caption("Only presence status is displayed.")

    return selected_mode

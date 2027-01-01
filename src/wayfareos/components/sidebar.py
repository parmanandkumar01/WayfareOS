"""Sidebar component with workflow switcher, MCP health panel, and resets."""

from collections.abc import Callable, Mapping
from typing import Any

import streamlit as st

from wayfareos.config import get_default_origin_iata, get_env_status

# ======================== Constants ========================

WORKFLOW_MODES: tuple[str, ...] = (
    "V2 (MCP + Weather)",
    "V1 (Direct REST/SDK)",
)

KEY_LABELS: tuple[tuple[str, str], ...] = (
    ("GROQ_API_KEY", "Groq LLM"),
    ("AVIATIONSTACK_API_KEY", "AviationStack"),
    ("TAVILY_API_KEY", "Tavily Search"),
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
    """Render version switcher, runtime defaults, key flags, and MCP diagnostics."""
    env_status = get_env_status()
    persistence_mode = "PostgreSQL" if env_status["DATABASE_URL"] else "Local SQLite"

    with st.sidebar:
        st.markdown("### ✈️ WayfareOS")
        st.caption("Version **V2** · LangGraph + MCP")
        st.divider()

        selected_mode = st.selectbox(
            label="Workflow Version",
            options=WORKFLOW_MODES,
            key=workflow_mode_key,
        )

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
        st.markdown("**MCP Server Health**")
        st.button(
            "Check MCP Connections",
            on_click=on_check_mcp,
            width="stretch",
        )

        if mcp_health is None:
            st.caption("Click above to probe Tavily, AviationStack, and Weather MCP.")
        else:
            for server_name, info in mcp_health.items():
                is_ok = bool(info.get("ok"))
                icon = "✅" if is_ok else "❌"
                tools = info.get("tools") or []
                if is_ok:
                    tools_text = ", ".join(tools) if tools else "no tools"
                    st.write(f"{icon} **{server_name}** — `{tools_text}`")
                else:
                    error_text = str(info.get("error") or "Connection failed")
                    st.write(f"{icon} **{server_name}** — {error_text}")

        st.divider()
        st.markdown("**API Key Readiness**")
        for env_key, label in KEY_LABELS:
            badge = "✅" if env_status[env_key] else "⚠️"
            st.write(f"{badge} {label}")

        st.caption("Values are never shown — presence flags only.")

    return selected_mode

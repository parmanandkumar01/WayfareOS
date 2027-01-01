"""Thin Streamlit orchestrator for WayfareOS V2 (with V1 mode toggle)."""

import logging
import os

import streamlit as st

from wayfareos.components.planner_input import render_planner_input
from wayfareos.components.results_view import render_results_view
from wayfareos.components.sidebar import WORKFLOW_MODES, render_sidebar
from wayfareos.components.styles import TRIPMATE_CSS
from wayfareos.config import setup_logging
from wayfareos.core.graphs.v1_graph import run_travel_agent
from wayfareos.core.graphs.v2_graph import run_travel_agent_v2
from wayfareos.core.llm import is_rate_limit_error
from wayfareos.core.mcp_client import check_mcp_servers, run_async

logger = logging.getLogger(__name__)

# ======================== Session State Keys ========================

PROMPT_KEY: str = "prompt_input"
RESULT_KEY: str = "trip_result"
ERROR_KEY: str = "trip_error"
THREAD_KEY: str = "thread_id"
MODE_KEY: str = "workflow_mode"
MCP_HEALTH_KEY: str = "mcp_health"
CHECK_MCP_FLAG_KEY: str = "run_mcp_health_check"


def _init_session_state() -> None:
    """Initialize required Streamlit session keys once per browser session."""
    defaults: dict[str, object] = {
        PROMPT_KEY: "",
        RESULT_KEY: None,
        ERROR_KEY: None,
        THREAD_KEY: None,
        MODE_KEY: WORKFLOW_MODES[0],
        MCP_HEALTH_KEY: None,
        CHECK_MCP_FLAG_KEY: False,
    }
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value


def _reset_trip_session() -> None:
    """Clear current trip state safely via button callback."""
    st.session_state[PROMPT_KEY] = ""
    st.session_state[RESULT_KEY] = None
    st.session_state[ERROR_KEY] = None
    st.session_state[THREAD_KEY] = None


def _request_mcp_health_check() -> None:
    """Trigger an isolated MCP connection probe on the next rerun."""
    st.session_state[CHECK_MCP_FLAG_KEY] = True


# ======================== App Orchestrator ========================


def run_app() -> None:
    """Render and coordinate the WayfareOS V2 Streamlit interface."""
    setup_logging()
    st.set_page_config(
        page_title="WayfareOS — AI Travel Planner",
        page_icon="✈️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(TRIPMATE_CSS, unsafe_allow_html=True)
    _init_session_state()

    if st.session_state[CHECK_MCP_FLAG_KEY]:
        st.session_state[CHECK_MCP_FLAG_KEY] = False
        with st.sidebar, st.spinner("Checking MCP servers..."):
            st.session_state[MCP_HEALTH_KEY] = run_async(check_mcp_servers())

    selected_mode = render_sidebar(
        thread_id=st.session_state[THREAD_KEY],
        workflow_mode_key=MODE_KEY,
        mcp_health=st.session_state[MCP_HEALTH_KEY],
        on_new_trip=_reset_trip_session,
        on_check_mcp=_request_mcp_health_check,
    )

    use_v2 = selected_mode == WORKFLOW_MODES[0]
    version_tag = "V2" if use_v2 else "V1"

    st.markdown(
        f"""
        <section class="wf-hero">
            <div class="wf-badge">
                ✈️ WayfareOS {version_tag} — Multi-Agent Travel Planner with LangGraph &amp; MCP
            </div>
            <h1>Plan Your Perfect Trip with AI</h1>
            <p>
                Search flights, discover hotels, check live weather via MCP,
                and generate a complete travel itinerary.
            </p>
        </section>
        """,
        unsafe_allow_html=True,
    )

    submitted, user_prompt = render_planner_input(prompt_key=PROMPT_KEY)

    if submitted:
        cleaned_prompt = user_prompt.strip()
        st.session_state[ERROR_KEY] = None

        if not cleaned_prompt:
            st.session_state[ERROR_KEY] = "Please enter your travel request first."
        elif not os.getenv("GROQ_API_KEY", "").strip():
            st.session_state[ERROR_KEY] = (
                "GROQ_API_KEY is missing. Please configure it in your .env file."
            )
        elif not os.getenv("GROQ_MODEL", "").strip():
            st.session_state[ERROR_KEY] = "GROQ_MODEL is missing. Please set it in your .env file."
        else:
            runner = run_travel_agent_v2 if use_v2 else run_travel_agent
            spinner_text = (
                "Planning flights, hotels, weather (MCP), and itinerary..."
                if use_v2
                else "Planning flights, hotels, and itinerary..."
            )
            try:
                with st.spinner(spinner_text):
                    result = runner(
                        user_input=cleaned_prompt,
                        thread_id=st.session_state[THREAD_KEY],
                    )
                result["workflow_version"] = version_tag
                st.session_state[RESULT_KEY] = result
                st.session_state[THREAD_KEY] = result["thread_id"]
            except ValueError as exc:
                st.session_state[ERROR_KEY] = str(exc)
            except Exception as exc:
                logger.exception(
                    "%s travel planning failed with %s",
                    version_tag,
                    type(exc).__name__,
                )
                if is_rate_limit_error(exc):
                    st.session_state[ERROR_KEY] = (
                        "Groq rate limit reached (output tokens per minute exceeded). "
                        "Wait ~60 seconds, set GROQ_MAX_TOKENS=900 in .env, or switch "
                        "GROQ_MODEL, then try again."
                    )
                else:
                    st.session_state[ERROR_KEY] = (
                        "Something went wrong while generating your travel plan. "
                        "Please check server logs and API connectivity, then try again."
                    )

    render_results_view(
        result=st.session_state[RESULT_KEY],
        error_message=st.session_state[ERROR_KEY],
    )

    st.markdown(
        """
        <div class="wf-footer">
            Built with Python, uv, Streamlit, LangGraph, Groq, Tavily, AviationStack,
            OpenWeather and MCP
        </div>
        """,
        unsafe_allow_html=True,
    )

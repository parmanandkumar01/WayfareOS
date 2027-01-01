"""Thin Streamlit orchestrator for WayfareOS V1."""

import logging
import os

import streamlit as st

from wayfareos.components.planner_input import render_planner_input
from wayfareos.components.results_view import render_results_view
from wayfareos.components.sidebar import render_sidebar
from wayfareos.components.styles import TRIPMATE_CSS
from wayfareos.config import setup_logging
from wayfareos.core.graphs.v1_graph import run_travel_agent
from wayfareos.core.llm import is_rate_limit_error

logger = logging.getLogger(__name__)

# ======================== Session State Keys ========================

PROMPT_KEY: str = "prompt_input"
RESULT_KEY: str = "trip_result"
ERROR_KEY: str = "trip_error"
THREAD_KEY: str = "thread_id"


def _init_session_state() -> None:
    """Initialize required Streamlit session keys once per browser session."""
    defaults: dict[str, object] = {
        PROMPT_KEY: "",
        RESULT_KEY: None,
        ERROR_KEY: None,
        THREAD_KEY: None,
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


# ======================== App Orchestrator ========================


def run_app() -> None:
    """Render and coordinate the WayfareOS V1 Streamlit interface."""
    setup_logging()
    st.set_page_config(
        page_title="WayfareOS — AI Travel Planner",
        page_icon="✈️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(TRIPMATE_CSS, unsafe_allow_html=True)
    _init_session_state()

    render_sidebar(
        thread_id=st.session_state[THREAD_KEY],
        on_new_trip=_reset_trip_session,
    )

    st.markdown(
        """
        <section class="wf-hero">
            <div class="wf-badge">
                ✈️ WayfareOS — A Multi-Agent Travel Planner with LangGraph
            </div>
            <h1>Plan Your Perfect Trip with AI</h1>
            <p>
                Search flights, discover hotels, and generate a complete travel
                itinerary using a multi-agent LangGraph system.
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
            try:
                with st.spinner("Planning flights, hotels, and itinerary..."):
                    result = run_travel_agent(
                        user_input=cleaned_prompt,
                        thread_id=st.session_state[THREAD_KEY],
                    )
                st.session_state[RESULT_KEY] = result
                st.session_state[THREAD_KEY] = result["thread_id"]
            except ValueError as exc:
                st.session_state[ERROR_KEY] = str(exc)
            except Exception as exc:
                logger.exception(
                    "V1 travel planning failed with %s",
                    type(exc).__name__,
                )
                if is_rate_limit_error(exc):
                    st.session_state[ERROR_KEY] = (
                        "Groq rate limit reached (output tokens per minute exceeded). "
                        "Wait ~60 seconds, set GROQ_MAX_TOKENS=700 in .env, or switch "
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
            Built with Python, uv, Streamlit, LangGraph, Groq, Tavily and AviationStack
        </div>
        """,
        unsafe_allow_html=True,
    )

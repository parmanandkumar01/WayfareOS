"""Thin Streamlit orchestrator for WayfareOS (V1, V2, and V3 modes)."""

import logging
import os

import streamlit as st

from wayfareos.components.approval_panel import render_approval_panel
from wayfareos.components.execution_plan import render_execution_plan
from wayfareos.components.planner_input import render_planner_input
from wayfareos.components.results_view import render_results_view
from wayfareos.components.sidebar import WORKFLOW_MODES, render_sidebar
from wayfareos.components.styles import APP_CSS
from wayfareos.config import setup_logging
from wayfareos.core.graphs.v1_graph import run_travel_agent
from wayfareos.core.graphs.v2_graph import run_travel_agent_v2
from wayfareos.core.graphs.v3_graph import resume_travel_agent_v3, run_travel_agent_v3
from wayfareos.core.llm import get_llm_provider, is_rate_limit_error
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
FEEDBACK_KEY: str = "approval_feedback"
CLEAR_FEEDBACK_FLAG_KEY: str = "clear_approval_feedback"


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
        FEEDBACK_KEY: "",
        CLEAR_FEEDBACK_FLAG_KEY: False,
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
    st.session_state[FEEDBACK_KEY] = ""
    st.session_state[CLEAR_FEEDBACK_FLAG_KEY] = False


def _request_mcp_health_check() -> None:
    """Trigger an isolated MCP connection probe on the next rerun."""
    st.session_state[CHECK_MCP_FLAG_KEY] = True


def _mode_tag(selected_mode: str) -> str:
    """Map sidebar mode label to short version tag."""
    if selected_mode == WORKFLOW_MODES[0]:
        return "V3"
    if selected_mode == WORKFLOW_MODES[1]:
        return "V2"
    return "V1"


def _friendly_error(exc: Exception) -> str:
    """Convert backend exceptions into safe user-facing messages."""
    if is_rate_limit_error(exc):
        return (
            "LLM rate limit or quota reached. Wait about 60 seconds "
            "or check your model/quota settings in .env, then retry."
        )
    return (
        "Could not generate the plan right now. "
        "Check the terminal logs and API keys, then try again."
    )


def _check_llm_env() -> str | None:
    """Validate active LLM provider key and model presence without exposing values."""
    try:
        provider = get_llm_provider()
    except ValueError as exc:
        return str(exc)

    if provider == "gemini":
        if not os.getenv("GEMINI_API_KEY", "").strip():
            return "GEMINI_API_KEY is missing. Add it to your .env file and restart."
        if not os.getenv("GEMINI_MODEL", "").strip():
            return "GEMINI_MODEL is missing. Set it in your .env file and restart."
        return None

    if not os.getenv("GROQ_API_KEY", "").strip():
        return "GROQ_API_KEY is missing. Add it to your .env file and restart."
    if not os.getenv("GROQ_MODEL", "").strip():
        return "GROQ_MODEL is missing. Set it in your .env file and restart."
    return None


# ======================== App Orchestrator ========================


def run_app() -> None:
    """Render and coordinate the WayfareOS Streamlit interface."""
    setup_logging()
    st.set_page_config(
        page_title="WayfareOS - Travel Planner",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(APP_CSS, unsafe_allow_html=True)
    _init_session_state()

    # Clear feedback before approval text_area is instantiated on this rerun.
    if st.session_state[CLEAR_FEEDBACK_FLAG_KEY]:
        st.session_state[FEEDBACK_KEY] = ""
        st.session_state[CLEAR_FEEDBACK_FLAG_KEY] = False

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
    version_tag = _mode_tag(selected_mode)

    st.markdown(
        """
        <header class="wf-masthead">
            <div class="wf-wordmark">WayfareOS</div>
            <h1>Plan your next trip</h1>
            <p>
                Enter a route, trip length, and budget to build a practical
                day-by-day plan with flights, hotels, weather, and budget review.
            </p>
        </header>
        """,
        unsafe_allow_html=True,
    )

    submitted, user_prompt = render_planner_input(
        prompt_key=PROMPT_KEY,
        mode_label=f"Mode: {version_tag}",
    )

    if submitted:
        cleaned_prompt = user_prompt.strip()
        st.session_state[ERROR_KEY] = None

        env_error = _check_llm_env()
        if not cleaned_prompt:
            st.session_state[ERROR_KEY] = "Please enter a trip request first."
        elif env_error is not None:
            st.session_state[ERROR_KEY] = env_error
        else:
            if version_tag == "V3":
                runner = run_travel_agent_v3
                spinner_text = "Running supervisor, specialists, and drafting itinerary..."
                run_thread_id: str | None = None
            elif version_tag == "V2":
                runner = run_travel_agent_v2
                spinner_text = "Fetching flights, hotels, and weather..."
                run_thread_id = st.session_state[THREAD_KEY]
            else:
                runner = run_travel_agent
                spinner_text = "Fetching flights and hotels..."
                run_thread_id = st.session_state[THREAD_KEY]

            try:
                with st.spinner(spinner_text):
                    result = runner(
                        user_input=cleaned_prompt,
                        thread_id=run_thread_id,
                    )
                result["workflow_version"] = version_tag
                st.session_state[RESULT_KEY] = result
                st.session_state[THREAD_KEY] = result["thread_id"]
                st.session_state[CLEAR_FEEDBACK_FLAG_KEY] = True
            except ValueError as exc:
                st.session_state[ERROR_KEY] = str(exc)
            except Exception as exc:
                logger.exception(
                    "%s travel planning failed with %s",
                    version_tag,
                    type(exc).__name__,
                )
                st.session_state[ERROR_KEY] = _friendly_error(exc)

    render_execution_plan(st.session_state[RESULT_KEY])
    render_results_view(
        result=st.session_state[RESULT_KEY],
        error_message=st.session_state[ERROR_KEY],
    )

    decision, feedback = render_approval_panel(
        result=st.session_state[RESULT_KEY],
        feedback_key=FEEDBACK_KEY,
    )
    if decision is not None:
        current_result = st.session_state[RESULT_KEY] or {}
        active_thread_id = str(
            current_result.get("thread_id") or st.session_state[THREAD_KEY] or ""
        )
        approved = decision == "approve"
        if not approved and not feedback.strip():
            st.session_state[ERROR_KEY] = "Please add revision feedback before requesting changes."
            st.rerun()

        try:
            with st.spinner("Finalizing your travel plan..."):
                updated = resume_travel_agent_v3(
                    thread_id=active_thread_id,
                    approved=approved,
                    feedback=feedback,
                )
            updated["workflow_version"] = "V3"
            st.session_state[RESULT_KEY] = updated
            st.session_state[THREAD_KEY] = updated["thread_id"]
            st.session_state[ERROR_KEY] = None
            st.session_state[CLEAR_FEEDBACK_FLAG_KEY] = True
            st.rerun()
        except ValueError as exc:
            st.session_state[ERROR_KEY] = str(exc)
            st.rerun()
        except Exception as exc:
            logger.exception("V3 HITL resume failed with %s", type(exc).__name__)
            st.session_state[ERROR_KEY] = _friendly_error(exc)
            st.rerun()

    st.markdown(
        """
        <div class="wf-footer">
            WayfareOS. Built with Python, Streamlit, LangGraph, and MCP.
        </div>
        """,
        unsafe_allow_html=True,
    )

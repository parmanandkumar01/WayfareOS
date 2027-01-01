"""Human-in-the-Loop draft review panel for WayfareOS V3."""

import html
from collections.abc import Mapping
from typing import Any

import streamlit as st


def render_approval_panel(
    result: Mapping[str, Any] | None,
    feedback_key: str,
) -> tuple[str | None, str]:
    """Render Approve/Revise controls when a V3 thread pauses for review."""
    if result is None or not bool(result.get("requires_approval")):
        return None, ""

    prompt_text = str(
        result.get("approval_request")
        or "Approve the draft to produce the final itinerary, or enter revision feedback."
    )
    safe_prompt = html.escape(prompt_text)

    with st.container(key="approval_card"):
        st.markdown(
            f"""
            <div class="wf-card-header" style="margin-bottom: 10px;">
                <div>
                    <h2>Review draft itinerary</h2>
                    <p>{safe_prompt}</p>
                </div>
                <div class="wf-mode-label">Human review</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        feedback = st.text_area(
            label="Revision feedback",
            key=feedback_key,
            height=96,
            placeholder="Example: reduce hotel cost and keep one relaxed morning.",
            label_visibility="collapsed",
        )

        approve_col, revise_col = st.columns(2)
        with approve_col, st.container(key="approve_btn"):
            approved_clicked = st.button(
                "Approve and finalize",
                width="stretch",
            )
        with revise_col, st.container(key="revise_btn"):
            revise_clicked = st.button(
                "Revise with feedback",
                width="stretch",
            )

    if approved_clicked:
        return "approve", feedback
    if revise_clicked:
        return "revise", feedback
    return None, feedback

"""Trip input form component with plain sample requests."""

import html

import streamlit as st

# ======================== Sample Requests ========================

SAMPLE_PROMPTS: tuple[tuple[str, str], ...] = (
    (
        "Japan, 7 days",
        (
            "Plan a 7-day trip to Japan from Delhi with flights, hotels, "
            "and sightseeing under 2 lakhs."
        ),
    ),
    (
        "Dubai, 5 days",
        "Plan a 5-day trip to Dubai from Delhi with flights, hotels, and sightseeing.",
    ),
    (
        "Thailand, 7 days",
        "Plan a 7-day trip to Thailand from Delhi with budget hotels and sightseeing.",
    ),
    (
        "Flight lookup",
        "Give me all country flight info.",
    ),
)


# ======================== Callbacks ========================


def _apply_sample_prompt(
    prompt_key: str,
    prompt_text: str,
) -> None:
    """Populate the text area safely via callback before widget render."""
    st.session_state[prompt_key] = prompt_text


# ======================== Input Renderer ========================


def render_planner_input(
    prompt_key: str,
    mode_label: str,
) -> tuple[bool, str]:
    """Render clean trip request card with textarea, submit button, and examples."""
    safe_mode = html.escape(mode_label)
    with st.container(key="planner_card"):
        st.markdown(
            f"""
            <div class="wf-card-header">
                <div>
                    <h2>Trip details</h2>
                    <p>Include destination, origin city, number of days, and rough budget.</p>
                </div>
                <div class="wf-mode-label">{safe_mode}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        input_col, btn_col = st.columns(
            [4.3, 1.2],
            vertical_alignment="bottom",
        )
        with input_col:
            user_prompt = st.text_area(
                label="Trip request",
                key=prompt_key,
                height=118,
                placeholder="Example: 7 days in Japan from Delhi, budget around 2 lakhs.",
                label_visibility="collapsed",
            )
        with btn_col, st.container(key="send_btn"):
            submitted = st.button(
                "Build itinerary",
                type="primary",
                width="stretch",
            )

        with st.container(key="quick_prompts_row"):
            columns = st.columns(len(SAMPLE_PROMPTS))
            for col, (label, preset_text) in zip(columns, SAMPLE_PROMPTS, strict=True):
                with col:
                    st.button(
                        label,
                        key=f"sample_prompt_{label.lower().replace(', ', '_').replace(' ', '_')}",
                        on_click=_apply_sample_prompt,
                        args=(prompt_key, preset_text),
                        width="stretch",
                    )

    return submitted, user_prompt

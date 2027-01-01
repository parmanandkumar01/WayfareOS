"""TripMate-styled planner input card with Online pill and quick prompts."""

import streamlit as st

# ======================== Quick Prompt Presets ========================

QUICK_PROMPTS: tuple[tuple[str, str], ...] = (
    (
        "Japan Trip",
        (
            "Plan a complete 7 days Japan trip from Delhi including flights, "
            "hotels and sightseeing under 2 lakhs."
        ),
    ),
    (
        "Dubai Trip",
        "Plan a 5 days Dubai trip from Delhi with flights, hotels and sightseeing.",
    ),
    (
        "Thailand Trip",
        "Plan a 7 days Thailand trip from Delhi with budget hotels and sightseeing.",
    ),
    (
        "Global Flights",
        "Give me all country flight info.",
    ),
)


# ======================== Callbacks ========================


def _apply_quick_prompt(
    prompt_key: str,
    prompt_text: str,
) -> None:
    """Populate the text area safely via callback before widget render."""
    st.session_state[prompt_key] = prompt_text


# ======================== Input Renderer ========================


def render_planner_input(prompt_key: str) -> tuple[bool, str]:
    """Render TripMate-style glass planner card with textarea, CTA, and pills."""
    with st.container(key="planner_card"):
        st.markdown(
            """
            <div class="wf-card-header">
                <div>
                    <h2>Where do you want to go?</h2>
                    <p>Example: Plan a complete 7 days Japan trip from Delhi under 2 lakhs.</p>
                </div>
                <div class="wf-status-pill">
                    <span class="wf-status-dot"></span>
                    Online
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        input_col, btn_col = st.columns(
            [4.4, 1.15],
            vertical_alignment="bottom",
        )
        with input_col:
            user_prompt = st.text_area(
                label="Travel Request",
                key=prompt_key,
                height=132,
                placeholder=(
                    "Plan a complete 7 days Japan trip including flights, "
                    "hotels and sightseeing under 2 lakhs..."
                ),
                label_visibility="collapsed",
            )
        with btn_col, st.container(key="send_btn"):
            submitted = st.button(
                "Generate Plan",
                type="primary",
                width="stretch",
            )

        with st.container(key="quick_prompts_row"):
            columns = st.columns(len(QUICK_PROMPTS))
            for col, (label, preset_text) in zip(columns, QUICK_PROMPTS, strict=True):
                with col:
                    st.button(
                        label,
                        key=f"quick_prompt_{label.lower().replace(' ', '_')}",
                        on_click=_apply_quick_prompt,
                        args=(prompt_key, preset_text),
                        width="stretch",
                    )

    return submitted, user_prompt

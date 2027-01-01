"""Supervisor execution plan and guardrail status card for WayfareOS V3."""

import html
from collections.abc import Mapping
from typing import Any

import streamlit as st

AGENT_LABELS: dict[str, str] = {
    "flight_agent": "Flights",
    "hotel_agent": "Hotels",
    "weather_agent": "Weather",
    "budget_agent": "Budget",
    "itinerary_agent": "Itinerary",
}


def _format_constraints(constraints: Any) -> str:
    """Summarize non-empty supervisor constraints as a single plain-text line."""
    if not isinstance(constraints, Mapping):
        return ""

    parts: list[str] = []
    for key, label in (
        ("destination", "Destination"),
        ("origin", "Origin"),
        ("duration", "Duration"),
        ("budget", "Budget"),
        ("travel_style", "Style"),
    ):
        value = str(constraints.get(key) or "").strip()
        if value:
            parts.append(f"{label}: {html.escape(value)}")
    return " | ".join(parts)


def render_execution_plan(result: Mapping[str, Any] | None) -> None:
    """Render guardrail status, reasoning, and selected agent chips for V3 results."""
    if result is None or str(result.get("workflow_version", "")) != "V3":
        return

    allowed = bool(result.get("guardrail_allowed", True))
    badge_class = "wf-guardrail-pass" if allowed else "wf-guardrail-block"
    badge_text = "Guardrail passed" if allowed else "Guardrail blocked"

    reasoning = str(result.get("supervisor_reasoning") or "").strip()
    safe_reasoning = html.escape(reasoning) if reasoning else ""
    selected = result.get("selected_agents") or []

    chips_html = "".join(
        f'<span class="wf-chip">{html.escape(AGENT_LABELS.get(str(name), str(name)))}</span>'
        for name in selected
    )
    constraints_line = _format_constraints(result.get("trip_constraints"))
    constraints_html = (
        f'<div class="wf-meta-line">{constraints_line}</div>' if constraints_line else ""
    )
    reasoning_html = f"<p>{safe_reasoning}</p>" if safe_reasoning else ""

    with st.container(key="execution_plan_card"):
        st.markdown(
            f"""
            <div class="wf-card-header" style="margin-bottom: 8px;">
                <div>
                    <h2>Execution plan</h2>
                    {reasoning_html}
                </div>
                <span class="{badge_class}">{badge_text}</span>
            </div>
            <div class="wf-agent-chips">{chips_html}</div>
            {constraints_html}
            """,
            unsafe_allow_html=True,
        )

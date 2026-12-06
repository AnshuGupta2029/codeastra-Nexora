"""Reusable brand, navigation, and status UI components for BriefReady."""

import html
import streamlit as st

from src.config import has_gemini_api_key
from ui.state import (
    KEY_ANALYSIS,
    KEY_CURRENT_PAGE,
    PAGE_ANALYSIS_RESULTS,
    PAGE_CREATE_BRIEF,
    PAGE_OVERVIEW,
    navigate_to,
)

STATUS_DEFINITIONS = {
    "CONFIRMED": {
        "symbol": "✓",
        "css_class": "br-status-confirmed",
        "label": "CONFIRMED",
        "description": "Explicitly stated in the request and verified against an original phrase.",
    },
    "UNCLEAR": {
        "symbol": "?",
        "css_class": "br-status-unclear",
        "label": "UNCLEAR",
        "description": "Mentioned in the request, but vague, incomplete, or unverified.",
    },
    "MISSING": {
        "symbol": "—",
        "css_class": "br-status-missing",
        "label": "MISSING",
        "description": "Important project details or decisions not supplied yet.",
    },
}


def render_wordmark_html() -> str:
    """Return the BriefReady geometric + typographic wordmark and tagline markup."""
    badge_text = "Gemini Ready" if has_gemini_api_key() else "Hybrid · Offline Ready"
    return f"""
<div class="br-wordmark-wrap">
    <svg width="34" height="34" viewBox="0 0 34 34" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <rect x="1.25" y="1.25" width="31.5" height="31.5" rx="2" stroke="#141821" stroke-width="1.5" fill="#FCFBF8"/>
        <line x1="7" y1="10" x2="15" y2="10" stroke="#9AA1AD" stroke-width="1.6" stroke-dasharray="2.2 2"/>
        <line x1="7" y1="17" x2="13" y2="17" stroke="#9AA1AD" stroke-width="1.6" stroke-dasharray="2.2 2"/>
        <line x1="7" y1="24" x2="16" y2="24" stroke="#9AA1AD" stroke-width="1.6"/>
        <path d="M18.5 10H27M18.5 17H27M18.5 24H25" stroke="#1A4BFF" stroke-width="2" stroke-linecap="square"/>
    </svg>
    <div>
        <div class="br-wordmark-title">
            BriefReady<span class="br-proto-tag">{html.escape(badge_text)}</span>
        </div>
        <div class="br-wordmark-tagline">Evidence-linked project briefs without silent assumptions.</div>
    </div>
</div>
"""


def render_transformation_motif() -> str:
    """Return a subtle geometric motif depicting unstructured text becoming a structured brief."""
    return """
<div class="br-motif-box">
    <svg width="100%" height="58" viewBox="0 0 340 58" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Diagram showing an unstructured request moving into a structured brief">
        <rect x="1" y="6" width="112" height="46" rx="2" fill="#EFECE5" stroke="#D8D3C8"/>
        <line x1="12" y1="19" x2="72" y2="19" stroke="#7A818E" stroke-width="2" stroke-dasharray="4 3"/>
        <line x1="12" y1="29" x2="96" y2="29" stroke="#7A818E" stroke-width="2" stroke-dasharray="2 3"/>
        <line x1="12" y1="39" x2="60" y2="39" stroke="#7A818E" stroke-width="2"/>
        <path d="M126 29H196" stroke="#1A4BFF" stroke-width="1.75"/>
        <path d="M191 24L197 29L191 34" stroke="#1A4BFF" stroke-width="1.75" stroke-linecap="square"/>
        <circle cx="161" cy="29" r="3.5" fill="#1A4BFF"/>
        <rect x="210" y="6" width="129" height="46" rx="2" fill="#FCFBF8" stroke="#141821" stroke-width="1.4"/>
        <rect x="220" y="16" width="6" height="6" fill="#15803D"/>
        <line x1="232" y1="19" x2="324" y2="19" stroke="#141821" stroke-width="2"/>
        <rect x="220" y="26" width="6" height="6" fill="#B45309"/>
        <line x1="232" y1="29" x2="306" y2="29" stroke="#141821" stroke-width="2"/>
        <rect x="220" y="36" width="6" height="6" stroke="#B91C1C" stroke-width="1.5"/>
        <line x1="232" y1="39" x2="292" y2="39" stroke="#7A818E" stroke-width="1.75" stroke-dasharray="3 2"/>
    </svg>
</div>
"""


def render_status_badge(status_key: str, custom_description: str | None = None) -> str:
    """Render an accessible status block for CONFIRMED, UNCLEAR, or MISSING."""
    spec = STATUS_DEFINITIONS[status_key]
    desc = html.escape(custom_description if custom_description is not None else spec["description"])
    label = html.escape(spec["label"])
    symbol = html.escape(spec["symbol"])
    return (
        f'<div class="br-status-item {spec["css_class"]}" role="note" aria-label="{label} status">'
        f'<div class="br-status-badge"><span aria-hidden="true">{symbol}</span><span>{label}</span></div>'
        f'<p class="br-status-desc">{desc}</p>'
        f"</div>"
    )


def render_navigation() -> None:
    """Render the editorial masthead with wordmark and 3-page navigation."""
    current_page = st.session_state.get(KEY_CURRENT_PAGE, PAGE_OVERVIEW)
    has_analysis = st.session_state.get(KEY_ANALYSIS) is not None
    results_label = "Analysis Results" if not has_analysis else "Analysis Results ✓"

    with st.container(key="br_masthead"):
        col_brand, col_nav = st.columns([2.6, 2.4], vertical_alignment="center")
        with col_brand:
            st.markdown(render_wordmark_html(), unsafe_allow_html=True)

        with col_nav:
            with st.container(
                key="br_nav_buttons",
                horizontal=True,
                horizontal_alignment="right",
                vertical_alignment="center",
            ):
                st.button(
                    "Overview",
                    key="nav_overview_btn",
                    type="primary" if current_page == PAGE_OVERVIEW else "secondary",
                    on_click=navigate_to,
                    args=(PAGE_OVERVIEW,),
                )
                st.button(
                    "Create Brief",
                    key="nav_create_btn",
                    type="primary" if current_page == PAGE_CREATE_BRIEF else "secondary",
                    on_click=navigate_to,
                    args=(PAGE_CREATE_BRIEF,),
                )
                st.button(
                    results_label,
                    key="nav_results_btn",
                    type="primary" if current_page == PAGE_ANALYSIS_RESULTS else "secondary",
                    on_click=navigate_to,
                    args=(PAGE_ANALYSIS_RESULTS,),
                )


def render_footer() -> None:
    """Render a minimal editorial footer reflecting current engine configuration."""
    engine_note = (
        "Google Gemini API configured · Python evidence verification active"
        if has_gemini_api_key()
        else "Offline rules-based engine active · Session-only (no database storage)"
    )
    st.markdown(
        f"""
<div class="br-footer">
    <span>BriefReady · Team Nexora · CodeAstra India 2026</span>
    <span>{html.escape(engine_note)}</span>
</div>
""",
        unsafe_allow_html=True,
    )

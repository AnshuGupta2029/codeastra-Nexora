"""Overview page for BriefReady (The Clarity Workspace)."""

import streamlit as st

from src.config import has_gemini_api_key
from ui.components import render_status_badge, render_transformation_motif
from ui.state import PAGE_CREATE_BRIEF, navigate_to


def render_overview_page() -> None:
    """Render the BriefReady Overview page."""
    col_hero, col_specimen = st.columns([1.55, 1.0], gap="large", vertical_alignment="top")

    with col_hero:
        st.markdown(
            """
<div class="br-eyebrow">The Clarity Workspace · Evidence-Linked Brief Builder</div>
<h1 class="br-hero-title">Make every project start with clarity.</h1>
<p class="br-lead">
    Turn informal client emails and chat messages into structured, editable project
    briefs—showing what is explicitly confirmed, what wording is vague, and what still
    needs your client's answer.
</p>
""",
            unsafe_allow_html=True,
        )
        st.button(
            "Create a Brief",
            key="hero_create_brief_cta",
            type="primary",
            on_click=navigate_to,
            args=(PAGE_CREATE_BRIEF,),
        )

    with col_specimen:
        specimen_html = (
            '<div class="br-specimen-panel">'
            '<div class="br-specimen-label">Three-State Evidence Language</div>'
            + render_transformation_motif()
            + '<div class="br-status-row">'
            + render_status_badge("CONFIRMED")
            + render_status_badge("UNCLEAR")
            + render_status_badge("MISSING")
            + "</div></div>"
        )
        st.markdown(specimen_html, unsafe_allow_html=True)

    st.markdown(
        """
<div class="br-section-header">
    <div class="br-eyebrow">Workflow Sequence</div>
    <h2 class="br-section-title">From scattered message to shared project definition</h2>
</div>
<div class="br-sequence-grid">
    <div class="br-sequence-step">
        <div class="br-step-index">01 — CAPTURE</div>
        <h3 class="br-step-title">Capture the request</h3>
        <p class="br-step-body">
            Paste the client's original email or chat message intact as the
            single source of truth for every check.
        </p>
    </div>
    <div class="br-sequence-step">
        <div class="br-step-index">02 — VERIFY</div>
        <h3 class="br-step-title">Verify every quote</h3>
        <p class="br-step-body">
            Extract deliverables, features, constraints, dates, and duties—and verify
            every citation against the original wording in Python.
        </p>
    </div>
    <div class="br-sequence-step">
        <div class="br-step-index">03 — CLARIFY</div>
        <h3 class="br-step-title">Surface ambiguity</h3>
        <p class="br-step-body">
            Highlight vague terms such as "modern" or "quickly" alongside unsettled
            decisions and prioritised client questions.
        </p>
    </div>
    <div class="br-sequence-step">
        <div class="br-step-index">04 — DELIVER</div>
        <h3 class="br-step-title">Edit and export</h3>
        <p class="br-step-body">
            Refine the draft brief, deliverables checklist, and questions—keeping
            unresolved fields marked To be confirmed—then copy or export.
        </p>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )

    st.markdown(
        """
<div class="br-section-header">
    <div class="br-eyebrow">Core Engineering Pillars</div>
    <h2 class="br-section-title">No silent assumptions. Every claim traceable.</h2>
</div>
<div class="br-cap-grid">
    <div class="br-cap-item">
        <div class="br-cap-tag">Improvement 01 · Python Guardrail</div>
        <h3 class="br-cap-name">Deterministic Evidence Verification</h3>
        <p class="br-cap-desc">
            Every cited quotation is checked in Python against the original request.
            Unsupported Confirmed claims are flagged and downgraded to Unclear automatically.
        </p>
    </div>
    <div class="br-cap-item">
        <div class="br-cap-tag">Improvement 02 · Side-by-Side</div>
        <h3 class="br-cap-name">Visual Requirement Traceability</h3>
        <p class="br-cap-desc">
            Inspect the highlighted original request beside structured requirements,
            vague phrases, verification badges, and classification reasons.
        </p>
    </div>
    <div class="br-cap-item">
        <div class="br-cap-tag">Improvement 03 · Hybrid Pipeline</div>
        <h3 class="br-cap-name">Gemini + Rules-Based Fallback</h3>
        <p class="br-cap-desc">
            Uses Google Gemini structured JSON when configured, with automatic fallback
            to deterministic Python extraction and clear mode disclosure.
        </p>
    </div>
    <div class="br-cap-item">
        <div class="br-cap-tag">Privacy · Session-Only MVP</div>
        <h3 class="br-cap-name">Zero Permanent Storage</h3>
        <p class="br-cap-desc">
            No accounts, no database, and no request history saved across sessions.
            Clear your workspace in one click at any time.
        </p>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )

    status_title = (
        "Active Engine · Google Gemini API + Python Verification Ready"
        if has_gemini_api_key()
        else "Active Engine · Offline Rules-Based Mode (No API Key Required)"
    )
    status_body = (
        "A Gemini API key is configured. BriefReady will run structured Gemini extraction "
        "followed by deterministic Python evidence verification, with automatic rules-based "
        "fallback if the API is unavailable."
        if has_gemini_api_key()
        else "No external Gemini API key is currently configured. BriefReady runs completely "
        "in local deterministic rules-based mode so you can analyze requests, verify evidence, "
        "edit briefs, and export results without external API dependencies."
    )
    st.markdown(
        f"""
<div class="br-notice-band" role="status">
    <div class="br-notice-title">{status_title}</div>
    <p class="br-notice-body">{status_body}</p>
</div>
""",
        unsafe_allow_html=True,
    )

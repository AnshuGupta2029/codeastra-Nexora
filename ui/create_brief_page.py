"""Create Brief page for BriefReady (request intake and analysis trigger)."""

import html
import streamlit as st

from src.config import (
    MAX_REQUEST_LENGTH,
    SUPPORTED_GEMINI_MODELS,
    has_gemini_api_key,
)
from ui.components import render_status_badge
from ui.state import (
    KEY_ANALYSIS,
    KEY_CAPTURED_REQUEST,
    KEY_CAPTURE_FEEDBACK,
    KEY_MODE_PREFERENCE,
    KEY_REQUEST_DRAFT,
    KEY_SAMPLE_CHOICE,
    KEY_SELECTED_MODEL,
    PAGE_ANALYSIS_RESULTS,
    SAMPLE_REQUEST_TEXT,
    SAMPLE_REQUESTS,
    analyze_request,
    clear_request_state,
    load_sample_request,
    navigate_to,
    restore_request_draft,
    sync_request_draft,
)


def render_create_brief_page() -> None:
    """Render the Create Brief request-intake workspace."""
    restore_request_draft()

    st.markdown(
        """
<div class="br-eyebrow">Create Brief · Step 01 Request Intake</div>
<h1 class="br-page-title">Start with the client's exact words.</h1>
<p class="br-lead">
    Paste an informal email, chat message, or discovery note. BriefReady separates
    verified facts from vague phrasing and missing decisions without inventing assumptions.
</p>
""",
        unsafe_allow_html=True,
    )

    col_workspace, col_guidance = st.columns([1.8, 1.0], gap="large", vertical_alignment="top")

    with col_workspace:
        # Sample selector row
        sample_col, sample_btn_col = st.columns([2.5, 1.1], vertical_alignment="bottom")
        with sample_col:
            st.selectbox(
                "Sample Client Request Preset",
                options=list(SAMPLE_REQUESTS.keys()),
                key=KEY_SAMPLE_CHOICE,
            )
        with sample_btn_col:
            st.button(
                "Insert Sample",
                key="insert_sample_btn",
                type="secondary",
                on_click=load_sample_request,
                use_container_width=True,
            )

        st.text_area(
            "Client Project Request",
            key=KEY_REQUEST_DRAFT,
            height=240,
            on_change=sync_request_draft,
            placeholder=SAMPLE_REQUEST_TEXT,
            help="Paste the raw client email, chat message, or project note without editing out unclear wording.",
        )

        draft_text = st.session_state.get(KEY_REQUEST_DRAFT, "")
        char_count = len(draft_text)
        word_count = len(draft_text.split()) if draft_text.strip() else 0
        extra_notes: list[str] = []
        if char_count > 0 and not draft_text.strip():
            extra_notes.append("whitespace only")
        if char_count > MAX_REQUEST_LENGTH:
            extra_notes.append(f"exceeds {MAX_REQUEST_LENGTH:,} character limit")
        note_suffix = f" · {', '.join(extra_notes)}" if extra_notes else ""

        st.markdown(
            f'<div class="br-meta-counter" aria-live="polite">'
            f"{char_count:,} / {MAX_REQUEST_LENGTH:,} characters · {word_count:,} words"
            f"{html.escape(note_suffix)}"
            f"</div>",
            unsafe_allow_html=True,
        )

        # Processing engine controls
        gemini_available = has_gemini_api_key()
        mode_col, model_col = st.columns([1.6, 1.2], vertical_alignment="bottom")
        with mode_col:
            mode_labels = {
                "auto": (
                    "Auto (Gemini AI + Python Verification)"
                    if gemini_available
                    else "Auto (Offline Rules-Based — No API Key)"
                ),
                "rules_based": "Offline Rules-Based Only (Local)",
            }
            st.radio(
                "Analysis Engine",
                options=["auto", "rules_based"],
                format_func=lambda val: mode_labels[val],
                key=KEY_MODE_PREFERENCE,
                horizontal=True,
            )
        with model_col:
            if gemini_available and st.session_state.get(KEY_MODE_PREFERENCE) != "rules_based":
                st.selectbox(
                    "Gemini Model",
                    options=list(SUPPORTED_GEMINI_MODELS),
                    key=KEY_SELECTED_MODEL,
                )

        with st.container(
            key="create_brief_actions",
            horizontal=True,
            vertical_alignment="center",
            gap="small",
        ):
            st.button(
                "Analyze Request",
                key="capture_request_btn",
                type="primary",
                on_click=analyze_request,
            )
            st.button(
                "Clear Session",
                key="clear_request_btn",
                type="secondary",
                on_click=clear_request_state,
            )
            if st.session_state.get(KEY_ANALYSIS) is not None:
                st.button(
                    "View Current Results →",
                    key="view_existing_results_btn",
                    type="secondary",
                    on_click=navigate_to,
                    args=(PAGE_ANALYSIS_RESULTS,),
                )

        feedback = st.session_state.get(KEY_CAPTURE_FEEDBACK)
        if feedback:
            fb_type = feedback.get("type", "error")
            fb_msg = html.escape(feedback.get("message", ""))
            if fb_type == "success":
                css_cls = "br-feedback-success"
                label = "ANALYSIS READY"
            elif fb_type == "info":
                css_cls = "br-feedback-warning"
                label = "SESSION CLEARED"
            else:
                css_cls = "br-feedback-error"
                label = "INPUT CHECK"
            st.markdown(
                f"""
<div class="br-feedback-box {css_cls}" role="status" aria-live="polite">
    <div class="br-status-badge">{label}</div>
    <div>{fb_msg}</div>
</div>
""",
                unsafe_allow_html=True,
            )

        st.markdown(
            """
<div class="br-notice-band" role="note">
    <div class="br-notice-title">Privacy &amp; Data Handling Notice</div>
    <p class="br-notice-body">
        BriefReady stores no user accounts, database records, or permanent request history;
        your text stays in this browser session only and can be cleared anytime.
        When Gemini AI mode is active, pasted text is sent to the Google Gemini API under
        Google's applicable API data-use and retention terms. Select
        <strong>Offline Rules-Based Only</strong> above to process text strictly locally.
    </p>
</div>
""",
            unsafe_allow_html=True,
        )

    with col_guidance:
        captured_len = len(st.session_state.get(KEY_CAPTURED_REQUEST, ""))
        session_status_text = (
            f"Last analyzed request in session ({captured_len:,} characters)."
            if captured_len > 0
            else "No request analyzed yet in this session."
        )

        guidance_html = (
            '<div class="br-guidance-panel">'
            '<div class="br-specimen-label">Guidance · What to Paste</div>'
            '<h3 class="br-guidance-heading">Keep the client\'s exact wording</h3>'
            '<ul class="br-guidance-list">'
            "<li>Paste the raw email, WhatsApp/Slack message, or discovery note as received.</li>"
            "<li>Include mentions of pages, features, deadlines, budgets, or who supplies copy/assets.</li>"
            "<li>Keep vague words like &ldquo;modern&rdquo;, &ldquo;simple&rdquo;, or &ldquo;ASAP&rdquo; intact so BriefReady can flag them.</li>"
            "</ul>"
            '<div class="br-specimen-label" style="margin-top: 1.1rem;">Classification Rules</div>'
            '<div class="br-status-row">'
            + render_status_badge("CONFIRMED", "Verified verbatim phrase in the request.")
            + render_status_badge("UNCLEAR", "Mentioned, but ambiguous or unverified.")
            + render_status_badge("MISSING", "Not stated yet; marked To be confirmed.")
            + "</div>"
            + f'<div class="br-meta-counter" style="margin-top: 1rem; margin-bottom: 0;">{html.escape(session_status_text)}</div>'
            + "</div>"
        )
        st.markdown(guidance_html, unsafe_allow_html=True)

"""Analysis Results page for BriefReady (traceability, editing, checklist, export)."""

from __future__ import annotations

import html
import json
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

from src.brief_export import (
    export_brief_pdf_bytes,
    format_brief_plaintext,
    format_checklist_plaintext,
    format_editable_brief_plaintext,
    format_questions_plaintext,
    resolved_unresolved_fields,
)
from src.schemas import TO_BE_CONFIRMED
from src.traceability import build_highlighted_request_html
from ui.components import render_status_badge
from ui.state import (
    KEY_ANALYSIS,
    KEY_EDIT_ACCEPTANCE,
    KEY_EDIT_BUDGET,
    KEY_EDIT_CONTENT_ASSETS,
    KEY_EDIT_OVERVIEW,
    KEY_EDIT_RESPONSIBILITIES,
    KEY_EDIT_SCOPE,
    KEY_EDIT_TIMELINE,
    KEY_EDIT_TITLE,
    KEY_REQUEST_DRAFT,
    PAGE_CREATE_BRIEF,
    clear_for_another_request,
    deliverable_done_key,
    deliverable_notes_key,
    navigate_to,
    question_text_key,
    seed_brief_edits,
    sync_brief_edits_to_shadow,
)

_STATUS_ORDER = ("Confirmed", "Unclear", "Missing")
_STATUS_KEYS = {
    "Confirmed": "CONFIRMED",
    "Unclear": "UNCLEAR",
    "Missing": "MISSING",
}


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _compact_html(markup: str) -> str:
    """Strip leading indentation per line so CommonMark never creates <pre><code> blocks."""
    return "".join(line.strip() for line in markup.splitlines() if line.strip())


def _section(eyebrow: str, title: str) -> None:
    st.markdown(
        _compact_html(
            f"""
            <div class="br-section-header">
                <div class="br-eyebrow">{_esc(eyebrow)}</div>
                <h2 class="br-section-title">{_esc(title)}</h2>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _requirement_lookup(brief: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in brief.get("requirements") or []}


def _verification_badge_html(item: dict[str, Any]) -> str:
    ver_status = item.get("verification_status")
    if ver_status == "verified":
        return '<span class="br-ver-pill br-ver-verified">Quote Verified</span>'
    if ver_status == "downgraded":
        return '<span class="br-ver-pill br-ver-downgraded">Downgraded (Unverified Quote)</span>'
    if ver_status == "unverified":
        return '<span class="br-ver-pill br-ver-unverified">Quote Rejected</span>'
    return ""


def _render_mode_and_validation_banners(payload: dict[str, Any]) -> None:
    """Display active processing mode, verification status, and any warnings/errors."""
    mode = payload.get("mode", "rules_based")
    model_used = payload.get("model_used")
    fallback_used = bool(payload.get("fallback_used"))
    fallback_reason = payload.get("fallback_reason")

    if mode == "gemini":
        st.markdown(
            _compact_html(
                f"""
                <div class="br-gemini-banner" role="status">
                    <div class="br-notice-title">Google Gemini AI ({_esc(model_used or "Gemini")}) + Deterministic Python Verification</div>
                    <p class="br-notice-body">Requirements were structured by Gemini and independently verified in Python against the original client wording.</p>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
    else:
        banner_title = (
            "Rules-Based Fallback Active — Not Live AI"
            if fallback_used
            else "Offline Rules-Based Analysis — Not Live AI"
        )
        reason_line = (
            f" {_esc(fallback_reason)}"
            if fallback_reason
            else " Results were generated deterministically without calling an external AI model."
        )
        st.markdown(
            _compact_html(
                f"""
                <div class="br-proto-banner" role="status">
                    <div class="br-notice-title">{banner_title}</div>
                    <p class="br-notice-body">{reason_line}</p>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    brief = payload.get("brief")
    if payload.get("is_valid") and brief:
        st.markdown(
            _compact_html(
                """
                <div class="br-feedback-box br-feedback-success" role="status">
                    <div class="br-status-badge">✓ EVIDENCE CHECK PASSED</div>
                    <div>All Confirmed items carry Python-verified quotations from the original client request.</div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
    else:
        errors = payload.get("errors") or ["The brief failed validation."]
        items = "".join(f"<li>{_esc(error)}</li>" for error in errors)
        st.markdown(
            _compact_html(
                f"""
                <div class="br-feedback-box br-feedback-error" role="alert">
                    <div class="br-status-badge">! VALIDATION WARNING</div>
                    <div>Do not treat this brief as ready. Validation reported:</div>
                    <ul class="br-guidance-list">{items}</ul>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    warnings = payload.get("warnings") or []
    if warnings:
        warning_items = "".join(f"<li>{_esc(w)}</li>" for w in warnings)
        st.markdown(
            _compact_html(
                f"""
                <div class="br-feedback-box br-feedback-warning" role="status">
                    <div class="br-status-badge">? VERIFICATION &amp; GUARDRAIL NOTICES</div>
                    <ul class="br-guidance-list">{warning_items}</ul>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )


def _render_kpi_strip(brief: dict[str, Any]) -> None:
    reqs = brief.get("requirements") or []
    confirmed_n = sum(1 for r in reqs if r.get("status") == "Confirmed")
    unclear_n = sum(1 for r in reqs if r.get("status") == "Unclear")
    missing_n = sum(1 for r in reqs if r.get("status") == "Missing")
    vague_n = len(brief.get("vague_terms") or [])
    questions_n = len(brief.get("clarification_questions") or [])

    st.markdown(
        _compact_html(
            f"""
            <div class="br-kpi-strip" aria-label="Analysis summary counts">
                <div class="br-kpi-card"><div class="br-kpi-num">{confirmed_n}</div><div class="br-kpi-label">Confirmed</div></div>
                <div class="br-kpi-card"><div class="br-kpi-num">{unclear_n}</div><div class="br-kpi-label">Unclear</div></div>
                <div class="br-kpi-card"><div class="br-kpi-num">{missing_n}</div><div class="br-kpi-label">Missing</div></div>
                <div class="br-kpi-card"><div class="br-kpi-num">{vague_n}</div><div class="br-kpi-label">Vague Phrases</div></div>
                <div class="br-kpi-card"><div class="br-kpi-num">{questions_n}</div><div class="br-kpi-label">Client Questions</div></div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _render_traceability_tab(brief: dict[str, Any], original: str, draft: str) -> None:
    """Side-by-side original highlighted request and classified requirements."""
    col_source, col_analysis = st.columns([1.05, 1.35], gap="large", vertical_alignment="top")

    requirements = brief.get("requirements") or []
    vague_terms = brief.get("vague_terms") or []

    with col_source:
        st.markdown(
            '<div class="br-specimen-label">Original Client Request · Highlighted Traceability</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            _compact_html(
                """
                <div class="br-legend-row" aria-label="Highlight legend">
                    <span class="br-hl-confirmed">Confirmed Evidence</span>
                    <span class="br-hl-unclear">Unclear Reference</span>
                    <span class="br-hl-vague">Vague Wording</span>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        highlighted_html = build_highlighted_request_html(original, requirements, vague_terms)
        st.markdown(
            f'<div class="br-trace-source">{highlighted_html}</div>',
            unsafe_allow_html=True,
        )
        if draft.strip() and draft.strip() != original.strip():
            st.markdown(
                _compact_html(
                    """
                    <div class="br-notice-band">
                        <div class="br-notice-title">Draft differs from analyzed text</div>
                        <p class="br-notice-body">Your Create Brief text box has newer edits. Return to Create Brief and choose Analyze Request to re-run analysis on the updated wording.</p>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

    with col_analysis:
        st.markdown(
            '<div class="br-specimen-label">Extracted Requirements &amp; Evidence Verification</div>',
            unsafe_allow_html=True,
        )
        status_filter = st.pills(
            "Filter by Classification",
            options=list(_STATUS_ORDER),
            default=list(_STATUS_ORDER),
            selection_mode="multi",
            key="traceability_status_filter",
        )
        active_statuses = status_filter if status_filter else list(_STATUS_ORDER)

        if not requirements:
            st.markdown(
                '<p class="br-empty-line">No requirements were extracted from this request.</p>',
                unsafe_allow_html=True,
            )
            return

        for status in _STATUS_ORDER:
            if status not in active_statuses:
                continue
            group = [item for item in requirements if item.get("status") == status]
            st.markdown(
                f'<div class="br-result-count">{_esc(status)} · {len(group)}</div>',
                unsafe_allow_html=True,
            )
            if not group:
                st.markdown(
                    f'<p class="br-empty-line">No {status.lower()} items.</p>',
                    unsafe_allow_html=True,
                )
                continue

            cards: list[str] = []
            for item in group:
                evidence = item.get("evidence") or None
                quote = evidence.get("quote") if isinstance(evidence, dict) else None
                reason = item.get("reason")
                ver_badge = _verification_badge_html(item)

                reason_html = (
                    f'<p class="br-step-body"><strong>Reason:</strong> {_esc(reason)}</p>'
                    if reason
                    else ""
                )
                if quote:
                    evidence_html = (
                        '<div class="br-quote-label">Evidence Quotation</div>'
                        f'<div class="br-quote">“{_esc(quote)}”</div>'
                    )
                else:
                    evidence_html = (
                        '<div class="br-quote-label">Evidence Quotation</div>'
                        '<p class="br-empty-line">No verified quote. '
                        "Requires client clarification before assuming.</p>"
                    )
                cards.append(
                    '<div class="br-result-card">'
                    + render_status_badge(_STATUS_KEYS[status], item.get("description") or "")
                    + f'<div class="br-result-meta">{_esc(item.get("id"))} · {_esc(item.get("category"))}{ver_badge}</div>'
                    + reason_html
                    + evidence_html
                    + "</div>"
                )
            st.markdown("".join(cards), unsafe_allow_html=True)


def _render_ambiguity_and_decisions_tab(brief: dict[str, Any]) -> None:
    col_vague, col_dec = st.columns([1.0, 1.0], gap="large", vertical_alignment="top")

    with col_vague:
        _section("Ambiguity", "Vague wording detected")
        terms = brief.get("vague_terms") or []
        if not terms:
            st.markdown(
                '<p class="br-empty-line">No ambiguous or vague expressions were flagged.</p>',
                unsafe_allow_html=True,
            )
        else:
            cards = []
            for term in terms:
                evidence = term.get("evidence") or {}
                quote = evidence.get("quote") if isinstance(evidence, dict) else None
                note = evidence.get("source_note") if isinstance(evidence, dict) else None
                clarify = term.get("what_needs_clarification")
                s_q = term.get("suggested_question")
                quote_html = f'<div class="br-quote">“{_esc(quote)}”</div>' if quote else ""
                note_html = f'<div class="br-result-meta">{_esc(note)}</div>' if note else ""
                clarify_html = (
                    f'<p class="br-step-body"><strong>Needs clarification:</strong> {_esc(clarify)}</p>'
                    if clarify
                    else ""
                )
                question_html = (
                    f'<p class="br-step-body"><strong>Suggested question:</strong> {_esc(s_q)}</p>'
                    if s_q
                    else ""
                )
                cards.append(
                    '<div class="br-result-card">'
                    + f'<div class="br-result-term">“{_esc(term.get("term"))}”</div>'
                    + note_html
                    + f'<p class="br-step-body"><strong>Why ambiguous:</strong> {_esc(term.get("reason"))}</p>'
                    + clarify_html
                    + question_html
                    + quote_html
                    + "</div>"
                )
            st.markdown("".join(cards), unsafe_allow_html=True)

    with col_dec:
        _section("Open Choices", "Unsettled project decisions")
        decisions = brief.get("unsettled_decisions") or []
        if not decisions:
            st.markdown(
                '<p class="br-empty-line">No unsettled project decisions were detected.</p>',
                unsafe_allow_html=True,
            )
        else:
            lookup = _requirement_lookup(brief)
            cards = []
            for decision in decisions:
                related_id = decision.get("related_requirement_id")
                if related_id and related_id in lookup:
                    related = lookup[related_id]
                    related_html = (
                        f'<div class="br-result-meta">Linked: {_esc(related_id)} · '
                        f'{_esc(related.get("status"))} · {_esc(related.get("description"))}</div>'
                    )
                else:
                    related_html = (
                        '<div class="br-result-meta">Open decision requiring client confirmation</div>'
                    )
                cards.append(
                    '<div class="br-result-card">'
                    + f'<div class="br-result-term">{_esc(decision.get("topic"))}</div>'
                    + f'<div class="br-result-meta">{_esc(decision.get("id"))}</div>'
                    + f'<p class="br-step-body">{_esc(decision.get("description"))}</p>'
                    + related_html
                    + "</div>"
                )
            st.markdown("".join(cards), unsafe_allow_html=True)


def _render_editable_brief_tab(brief: dict[str, Any]) -> None:
    _section("Editable Brief", "Project brief draft (unresolved items marked To be confirmed)")
    st.markdown(
        '<p class="br-empty-line">Only verified Confirmed facts populate confirmed sections. '
        "Edits stay saved across reruns without altering underlying requirement statuses.</p>",
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.0, 1.0], gap="medium")
    with col_left:
        st.text_input("Project Title", key=KEY_EDIT_TITLE)
        st.text_area("Project Summary / Overview", key=KEY_EDIT_OVERVIEW, height=110)
        st.text_area("Scope", key=KEY_EDIT_SCOPE, height=95)
        st.text_input("Timeline", key=KEY_EDIT_TIMELINE)
    with col_right:
        st.text_input("Budget & Commercial", key=KEY_EDIT_BUDGET)
        st.text_area("Responsibilities (one per line)", key=KEY_EDIT_RESPONSIBILITIES, height=95)
        st.text_area("Content & Assets (one per line)", key=KEY_EDIT_CONTENT_ASSETS, height=95)
        st.text_area("Acceptance Criteria (one per line)", key=KEY_EDIT_ACCEPTANCE, height=95)

    sync_brief_edits_to_shadow()
    edits = _current_edits(brief)

    goals = brief.get("confirmed_goals") or []
    deliverables = brief.get("confirmed_deliverables") or []
    features = brief.get("confirmed_features") or []
    constraints = brief.get("confirmed_constraints") or []
    unresolved = resolved_unresolved_fields(brief, edits)

    goal_html = "".join(f"<li>{_esc(item)}</li>" for item in goals) or f"<li>{_esc(TO_BE_CONFIRMED)}</li>"
    deliv_html = "".join(f"<li>{_esc(item)}</li>" for item in deliverables) or f"<li>{_esc(TO_BE_CONFIRMED)}</li>"
    feat_html = "".join(f"<li>{_esc(item)}</li>" for item in features) or f"<li>{_esc(TO_BE_CONFIRMED)}</li>"
    constraint_html = "".join(f"<li>{_esc(item)}</li>" for item in constraints) or f"<li>{_esc(TO_BE_CONFIRMED)}</li>"
    unresolved_html = "".join(f"<li>{_esc(item)}</li>" for item in unresolved) or "<li>None recorded.</li>"

    st.markdown(
        _compact_html(
            f"""
            <div class="br-readout-grid">
                <div>
                    <div class="br-specimen-label">Confirmed Objectives &amp; Deliverables</div>
                    <ul class="br-guidance-list">{goal_html}{deliv_html}</ul>
                </div>
                <div>
                    <div class="br-specimen-label">Confirmed Features &amp; Constraints</div>
                    <ul class="br-guidance-list">{feat_html}{constraint_html}</ul>
                </div>
                <div>
                    <div class="br-specimen-label">Outstanding / Unresolved Fields</div>
                    <ul class="br-guidance-list">{unresolved_html}</ul>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _render_deliverables_and_questions_tab(brief: dict[str, Any]) -> None:
    col_deliv, col_questions = st.columns([1.0, 1.0], gap="large", vertical_alignment="top")

    with col_deliv:
        _section("Checklist", "Editable deliverables checklist")
        deliverables = brief.get("deliverables") or []
        if not deliverables:
            st.markdown(
                '<p class="br-empty-line">No deliverables were explicitly stated in the request. None were invented.</p>',
                unsafe_allow_html=True,
            )
        else:
            for item in deliverables:
                evidence = item.get("evidence") or {}
                quote = evidence.get("quote") if isinstance(evidence, dict) else None
                status = item.get("status") or "Missing"
                status_key = _STATUS_KEYS.get(status, "MISSING")
                quote_html = (
                    f'<div class="br-quote">“{_esc(quote)}”</div>'
                    if quote
                    else '<p class="br-empty-line">No evidence quote (To be confirmed).</p>'
                )
                card_html = (
                    '<div class="br-result-card">'
                    + render_status_badge(status_key, item.get("title") or "")
                    + f'<div class="br-result-meta">{_esc(item.get("id"))} · Status: {_esc(status)}</div>'
                    + quote_html
                    + "</div>"
                )
                st.markdown(card_html, unsafe_allow_html=True)
                st.checkbox(
                    f"Mark “{item.get('title')}” complete",
                    key=deliverable_done_key(item["id"]),
                )
                st.text_input(
                    f"Notes · {item.get('title')} ({item.get('id')})",
                    key=deliverable_notes_key(item["id"]),
                )

    with col_questions:
        _section("Client Follow-Up", "Prioritised editable questions")
        questions = brief.get("clarification_questions") or []
        lookup = _requirement_lookup(brief)
        if not questions:
            st.markdown(
                '<p class="br-empty-line">No clarification questions needed. All key items are confirmed.</p>',
                unsafe_allow_html=True,
            )
        else:
            for question in questions:
                qid = question.get("id", "")
                priority = str(question.get("priority") or "Medium")
                target_id = question.get("target_requirement_id")
                target = lookup.get(target_id, {})
                rationale = question.get("rationale")
                target_line = _esc(target_id)
                if target:
                    target_line = (
                        f'{_esc(target_id)} · {_esc(target.get("status"))} · '
                        f'{_esc(target.get("description"))}'
                    )
                rationale_html = (
                    f'<div class="br-result-meta">Why this matters: {_esc(rationale)}</div>'
                    if rationale
                    else ""
                )
                q_html = (
                    '<div class="br-result-card">'
                    + f'<div class="br-priority br-priority-{_esc(priority).lower()}">{_esc(priority)} Priority</div>'
                    + f'<div class="br-result-meta">{_esc(qid)} · Addresses {target_line}</div>'
                    + rationale_html
                    + "</div>"
                )
                st.markdown(q_html, unsafe_allow_html=True)
                st.text_area(
                    f"Edit question {qid}",
                    key=question_text_key(qid),
                    height=78,
                )


def _current_edits(brief: dict[str, Any]) -> dict[str, Any]:
    notes: dict[str, str] = {}
    done: dict[str, bool] = {}
    for item in brief.get("deliverables") or []:
        item_id = item["id"]
        notes[item_id] = st.session_state.get(
            deliverable_notes_key(item_id),
            item.get("notes") or TO_BE_CONFIRMED,
        )
        done[item_id] = bool(st.session_state.get(deliverable_done_key(item_id), False))

    q_edits: dict[str, str] = {}
    for q in brief.get("clarification_questions") or []:
        qid = q["id"]
        q_edits[qid] = st.session_state.get(question_text_key(qid), q.get("question") or "")

    return {
        "project_title": st.session_state.get(KEY_EDIT_TITLE, brief.get("project_title")),
        "overview": st.session_state.get(KEY_EDIT_OVERVIEW, brief.get("overview")),
        "scope": st.session_state.get(KEY_EDIT_SCOPE, brief.get("scope")),
        "timeline": st.session_state.get(KEY_EDIT_TIMELINE, brief.get("timeline")),
        "budget": st.session_state.get(KEY_EDIT_BUDGET, brief.get("budget")),
        "responsibilities": st.session_state.get(
            KEY_EDIT_RESPONSIBILITIES,
            "\n".join(brief.get("responsibilities") or []),
        ),
        "content_and_assets": st.session_state.get(
            KEY_EDIT_CONTENT_ASSETS,
            "\n".join(brief.get("content_and_assets") or []),
        ),
        "acceptance_criteria": st.session_state.get(
            KEY_EDIT_ACCEPTANCE,
            "\n".join(brief.get("acceptance_criteria") or []),
        ),
        "deliverable_notes": notes,
        "deliverable_done": done,
        "questions": q_edits,
    }


def _render_copy_button(text: str, button_label: str, element_id: str) -> None:
    payload = json.dumps(text)
    safe_label = html.escape(button_label)
    components.html(
        f"""
        <div style="font-family: 'Plus Jakarta Sans', sans-serif; display:flex; align-items:center; gap:0.75rem;">
          <button id="btn-{element_id}" type="button" style="
            background:#1A4BFF;color:#ffffff;border:1px solid #1A4BFF;
            border-radius:3px;font-weight:600;padding:0.5rem 1.05rem;
            cursor:pointer;font-size:0.88rem;">{safe_label}</button>
          <span id="msg-{element_id}" style="font-size:0.84rem;color:#14532D;"></span>
        </div>
        <script>
        (function() {{
          const text = {payload};
          const btn = document.getElementById("btn-{element_id}");
          const msg = document.getElementById("msg-{element_id}");
          btn.addEventListener("click", async () => {{
            try {{
              await navigator.clipboard.writeText(text);
              msg.textContent = "Copied to clipboard";
            }} catch (err) {{
              try {{
                const area = document.createElement("textarea");
                area.value = text;
                document.body.appendChild(area);
                area.select();
                document.execCommand("copy");
                area.remove();
                msg.textContent = "Copied to clipboard";
              }} catch (err2) {{
                msg.textContent = "Use the copy icon on the preview block below.";
              }}
            }}
          }});
        }})();
        </script>
        """,
        height=50,
    )


def _render_export_tab(brief: dict[str, Any], payload: dict[str, Any]) -> None:
    _section("Copy & Export", "Ready-to-send outputs")
    edits = _current_edits(brief)

    questions_text = format_questions_plaintext(brief, edits)
    brief_only_text = format_editable_brief_plaintext(brief, edits)
    checklist_text = format_checklist_plaintext(brief, edits)
    combined_text = format_brief_plaintext(brief, edits, analysis_meta=payload)

    dl_col1, dl_col2 = st.columns([1, 1], gap="small")
    with dl_col1:
        st.download_button(
            "Download Combined Brief (.txt)",
            data=combined_text.encode("utf-8"),
            file_name="briefready_project_brief.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with dl_col2:
        try:
            pdf_bytes = export_brief_pdf_bytes(brief, edits, analysis_meta=payload)
            st.download_button(
                "Download Project Brief (.pdf)",
                data=pdf_bytes,
                file_name="briefready_project_brief.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception:
            st.info("PDF export is unavailable for this text; plain-text export remains ready below.")

    export_choice = st.radio(
        "Preview & Copy Output Section",
        options=[
            "Clarification Questions",
            "Editable Project Brief",
            "Deliverables Checklist",
            "Complete Combined Output",
        ],
        horizontal=True,
        key="export_section_choice",
    )

    if export_choice == "Clarification Questions":
        _render_copy_button(questions_text, "Copy Clarification Questions", "copy_questions")
        st.code(questions_text, language=None, wrap_lines=True, height=300)
    elif export_choice == "Editable Project Brief":
        _render_copy_button(brief_only_text, "Copy Project Brief", "copy_brief_only")
        st.code(brief_only_text, language=None, wrap_lines=True, height=340)
    elif export_choice == "Deliverables Checklist":
        _render_copy_button(checklist_text, "Copy Deliverables Checklist", "copy_checklist")
        st.code(checklist_text, language=None, wrap_lines=True, height=300)
    else:
        _render_copy_button(combined_text, "Copy Combined Output", "copy_combined")
        st.code(combined_text, language=None, wrap_lines=True, height=380)


def render_analysis_results_page() -> None:
    """Render the dedicated Analysis Results page."""
    st.markdown(
        _compact_html(
            """
            <div class="br-eyebrow">Analysis Results · Evidence, Editing &amp; Export</div>
            <h1 class="br-page-title">Requirement Traceability &amp; Draft Brief</h1>
            """
        ),
        unsafe_allow_html=True,
    )

    payload = st.session_state.get(KEY_ANALYSIS)
    if not payload:
        st.markdown(
            _compact_html(
                """
                <div class="br-notice-band">
                    <div class="br-notice-title">No analysis in session yet</div>
                    <p class="br-notice-body">Paste a client project request on the Create Brief page and choose <strong>Analyze Request</strong> to view evidence-linked classifications, vague wording, editable brief fields, and client follow-up questions.</p>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        st.button(
            "Go to Create Brief",
            key="empty_results_go_create_btn",
            type="primary",
            on_click=navigate_to,
            args=(PAGE_CREATE_BRIEF,),
        )
        return

    _render_mode_and_validation_banners(payload)
    brief = payload.get("brief")
    if not brief:
        return

    seed_brief_edits(brief, reset=False)
    sync_brief_edits_to_shadow()
    _render_kpi_strip(brief)

    tab_trace, tab_ambiguity, tab_brief, tab_checklist, tab_export = st.tabs(
        [
            "Side-by-Side Traceability",
            "Vague Terms & Decisions",
            "Editable Brief",
            "Checklist & Questions",
            "Copy & Export",
        ]
    )

    with tab_trace:
        _render_traceability_tab(
            brief,
            payload.get("original_request") or brief.get("original_request") or "",
            st.session_state.get(KEY_REQUEST_DRAFT, ""),
        )

    with tab_ambiguity:
        _render_ambiguity_and_decisions_tab(brief)

    with tab_brief:
        _render_editable_brief_tab(brief)

    with tab_checklist:
        _render_deliverables_and_questions_tab(brief)

    with tab_export:
        sync_brief_edits_to_shadow()
        _render_export_tab(brief, payload)

    st.markdown("<div style='margin-top:1.5rem;'></div>", unsafe_allow_html=True)
    act_col1, act_col2 = st.columns([1.2, 1.8], gap="small")
    with act_col1:
        st.button(
            "← Edit Original Request",
            key="back_to_create_btn",
            type="secondary",
            on_click=navigate_to,
            args=(PAGE_CREATE_BRIEF,),
        )
    with act_col2:
        st.button(
            "Clear Session & Analyze Another Request",
            key="analyze_another_btn",
            type="secondary",
            on_click=clear_for_another_request,
        )


# Backward-compatible helper name
render_analysis_results = render_analysis_results_page

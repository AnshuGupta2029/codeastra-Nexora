"""Plain-text, Markdown, checklist, questions, and PDF export utilities for BriefReady.

Edits override editable narrative/question/checklist fields only.
Requirement confirmation statuses and verified evidence quotes remain as analyzed.
"""

from __future__ import annotations

from typing import Any

from fpdf import FPDF

from src.schemas import TO_BE_CONFIRMED


def _line(value: str | None, fallback: str = TO_BE_CONFIRMED) -> str:
    text = (value or "").strip()
    return text if text else fallback


def _bullet_block(items: list[str], empty: str) -> str:
    if not items:
        return empty
    return "\n".join(f"- {item}" for item in items)


def _mode_banner(analysis_meta: dict[str, Any] | None) -> str:
    if not analysis_meta:
        return "ANALYSIS MODE: RULES-BASED"
    mode = str(analysis_meta.get("mode") or "rules_based").lower()
    if mode == "gemini":
        model_used = analysis_meta.get("model_used") or "Gemini API"
        return f"ANALYSIS MODE: GOOGLE GEMINI ({model_used}) + PYTHON EVIDENCE VERIFICATION"
    if analysis_meta.get("fallback_used"):
        return "ANALYSIS MODE: RULES-BASED FALLBACK (NOT LIVE AI)"
    return "ANALYSIS MODE: RULES-BASED (OFFLINE DETERMINISTIC)"


def format_questions_plaintext(brief: dict[str, Any], edits: dict[str, Any] | None = None) -> str:
    """Format prioritized clarification questions for copying into an email or chat."""
    edits = edits or {}
    q_edits = edits.get("questions") or {}
    questions = brief.get("clarification_questions") or []
    if not questions:
        return "No clarification questions needed. All key items are confirmed."

    lines: list[str] = [
        "Hi,",
        "",
        "Thank you for sharing your project request. Before we finalize scope and timeline, could you please clarify the following points?",
        "",
    ]
    for idx, q in enumerate(questions, start=1):
        qid = q.get("id", f"Q-{idx:03d}")
        text = _line(q_edits.get(qid), q.get("question") or "")
        priority = q.get("priority") or "Medium"
        rationale = q.get("rationale")
        lines.append(f"{idx}. [{priority}] {text}")
        if rationale:
            lines.append(f"   Why this matters: {rationale}")
    lines.extend(["", "Best regards,"])
    return "\n".join(lines)


def format_checklist_plaintext(brief: dict[str, Any], edits: dict[str, Any] | None = None) -> str:
    """Format the editable deliverables checklist."""
    edits = edits or {}
    notes_by_id = edits.get("deliverable_notes") or {}
    done_by_id = edits.get("deliverable_done") or {}
    deliverables = brief.get("deliverables") or []
    if not deliverables:
        return "DELIVERABLES CHECKLIST\nNo deliverables were stated in the request."

    lines: list[str] = ["DELIVERABLES CHECKLIST", ""]
    for item in deliverables:
        item_id = item.get("id", "")
        mark = "x" if done_by_id.get(item_id, item.get("completed", False)) else " "
        notes = _line(notes_by_id.get(item_id), item.get("notes") or TO_BE_CONFIRMED)
        evidence = (item.get("evidence") or {}).get("quote")
        lines.append(f"[{mark}] {item.get('title')} ({item.get('status')})")
        lines.append(f"    Notes: {notes}")
        if evidence:
            lines.append(f'    Evidence: "{evidence}"')
        else:
            lines.append("    Evidence: None (To be confirmed)")
    return "\n".join(lines)


def resolved_unresolved_fields(
    brief: dict[str, Any],
    edits: dict[str, Any] | None = None,
) -> list[str]:
    """Filter out unresolved-field notices that the user has explicitly filled in."""
    edits = edits or {}
    unresolved = list(brief.get("unresolved_fields") or [])

    title_val = _line(edits.get("project_title"), brief.get("project_title") or TO_BE_CONFIRMED)
    timeline_val = _line(edits.get("timeline"), brief.get("timeline") or TO_BE_CONFIRMED)
    budget_val = _line(edits.get("budget"), brief.get("budget") or TO_BE_CONFIRMED)
    resp_val = _line(edits.get("responsibilities"), TO_BE_CONFIRMED)
    content_val = _line(edits.get("content_and_assets"), TO_BE_CONFIRMED)
    accept_val = _line(edits.get("acceptance_criteria"), TO_BE_CONFIRMED)

    filtered: list[str] = []
    for entry in unresolved:
        lower = entry.casefold()
        if lower.startswith("project title:") and title_val != TO_BE_CONFIRMED:
            continue
        if (lower.startswith("timeline:") or lower.startswith("date:")) and timeline_val != TO_BE_CONFIRMED:
            continue
        if (lower.startswith("budget:") or "budget has not been specified" in lower) and budget_val != TO_BE_CONFIRMED:
            continue
        if lower.startswith("responsibility:") and resp_val != TO_BE_CONFIRMED:
            continue
        if lower.startswith("content:") and content_val != TO_BE_CONFIRMED:
            continue
        if lower.startswith("acceptance_criteria:") and accept_val != TO_BE_CONFIRMED:
            continue
        filtered.append(entry)
    return filtered


def format_editable_brief_plaintext(
    brief: dict[str, Any],
    edits: dict[str, Any] | None = None,
) -> str:
    """Format only the structured project brief sections (without raw requirement dump)."""
    edits = edits or {}
    title = _line(edits.get("project_title"), brief.get("project_title") or TO_BE_CONFIRMED)
    overview = _line(edits.get("overview"), brief.get("overview") or TO_BE_CONFIRMED)
    scope = _line(edits.get("scope"), brief.get("scope") or TO_BE_CONFIRMED)
    timeline = _line(edits.get("timeline"), brief.get("timeline") or TO_BE_CONFIRMED)
    budget = _line(edits.get("budget"), brief.get("budget") or TO_BE_CONFIRMED)
    responsibilities = _line(
        edits.get("responsibilities"),
        "\n".join(brief.get("responsibilities") or []) or TO_BE_CONFIRMED,
    )
    content_assets = _line(
        edits.get("content_and_assets"),
        "\n".join(brief.get("content_and_assets") or []) or TO_BE_CONFIRMED,
    )
    acceptance = _line(
        edits.get("acceptance_criteria"),
        "\n".join(brief.get("acceptance_criteria") or []) or TO_BE_CONFIRMED,
    )
    unresolved = resolved_unresolved_fields(brief, edits)

    sections: list[str] = [
        f"PROJECT BRIEF: {title}",
        "",
        "PROJECT SUMMARY",
        overview,
        "",
        "OBJECTIVES",
        _bullet_block(brief.get("confirmed_goals") or [], f"- {TO_BE_CONFIRMED}"),
        "",
        "SCOPE",
        scope,
        "",
        "CONFIRMED DELIVERABLES",
        _bullet_block(brief.get("confirmed_deliverables") or [], f"- {TO_BE_CONFIRMED}"),
        "",
        "FEATURES & FUNCTIONALITY",
        _bullet_block(brief.get("confirmed_features") or [], f"- {TO_BE_CONFIRMED}"),
        "",
        "CONSTRAINTS",
        _bullet_block(brief.get("confirmed_constraints") or [], f"- {TO_BE_CONFIRMED}"),
        "",
        "TIMELINE",
        timeline,
        "",
        "BUDGET",
        budget,
        "",
        "RESPONSIBILITIES",
        responsibilities,
        "",
        "CONTENT & ASSETS",
        content_assets,
        "",
        "ACCEPTANCE CRITERIA",
        acceptance,
        "",
        "OUTSTANDING QUESTIONS / UNRESOLVED FIELDS",
        _bullet_block(unresolved, "- None recorded."),
    ]
    return "\n".join(sections)


def format_brief_plaintext(
    brief: dict[str, Any],
    edits: dict[str, Any] | None = None,
    analysis_meta: dict[str, Any] | None = None,
) -> str:
    """Build a complete combined plain-text report from analysis data plus user edits."""
    edits = edits or {}
    original = brief.get("original_request", "")
    sections: list[str] = [
        "BRIEFREADY — EVIDENCE-LINKED PROJECT BRIEF",
        _mode_banner(analysis_meta),
        "",
        "ORIGINAL CLIENT REQUEST",
        original,
        "",
        format_editable_brief_plaintext(brief, edits),
        "",
        "REQUIREMENT ANALYSIS",
    ]

    requirements = brief.get("requirements") or []
    if not requirements:
        sections.append("No requirements were extracted.")
    for requirement in requirements:
        evidence = requirement.get("evidence") or {}
        quote = evidence.get("quote") if isinstance(evidence, dict) else None
        ver_status = requirement.get("verification_status")
        ver_tag = f" | Verification: {ver_status}" if ver_status else ""
        sections.append(
            f"[{requirement.get('status')}] {requirement.get('id')} "
            f"({requirement.get('category')}{ver_tag}) — {requirement.get('description')}"
        )
        if requirement.get("reason"):
            sections.append(f"  Reason: {requirement.get('reason')}")
        if quote:
            sections.append(f'  Evidence: "{quote}"')
        else:
            sections.append("  Evidence: none.")

    sections.extend(["", "VAGUE LANGUAGE"])
    vague_terms = brief.get("vague_terms") or []
    if not vague_terms:
        sections.append("No vague terms were flagged.")
    for term in vague_terms:
        evidence = term.get("evidence") or {}
        sections.append(f"- {term.get('term')}: {term.get('reason')}")
        if term.get("what_needs_clarification"):
            sections.append(f"  Needs clarification: {term.get('what_needs_clarification')}")
        if term.get("suggested_question"):
            sections.append(f"  Suggested question: {term.get('suggested_question')}")
        if evidence.get("quote"):
            sections.append(f'  Evidence: "{evidence.get("quote")}"')

    sections.extend(["", "UNSETTLED DECISIONS"])
    decisions = brief.get("unsettled_decisions") or []
    if not decisions:
        sections.append("No unsettled decisions were detected.")
    for decision in decisions:
        sections.append(f"- {decision.get('id')}: {decision.get('topic')}")
        sections.append(f"  {decision.get('description')}")
        related = decision.get("related_requirement_id")
        if related:
            sections.append(f"  Related requirement: {related}")

    sections.extend(["", "CLARIFICATION QUESTIONS", format_questions_plaintext(brief, edits)])
    sections.extend(["", format_checklist_plaintext(brief, edits)])
    sections.extend([
        "",
        "Note: User edits refine narrative text, checklist notes, and question wording without altering verified requirement classifications.",
    ])
    return "\n".join(sections)


def _pdf_safe(text: str) -> str:
    """Transliterate characters outside Latin-1 cleanly for core PDF Helvetica font."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2026": "...",
        "\u2192": "->",
        "\u2713": "[OK]",
        "\u20b9": "INR ",
        "\u20ac": "EUR ",
        "\u00a3": "GBP ",
    }
    out = text
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def export_brief_pdf_bytes(
    brief: dict[str, Any],
    edits: dict[str, Any] | None = None,
    analysis_meta: dict[str, Any] | None = None,
) -> bytes:
    """Render the edited project brief, checklist, and questions to a clean PDF."""
    text = format_brief_plaintext(brief, edits=edits, analysis_meta=analysis_meta)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(16, 16, 16)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(20, 24, 33)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        pdf.epw,
        8,
        _pdf_safe("BriefReady -- Project Brief & Requirement Analysis"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(92, 99, 112)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 5.5, _pdf_safe(_mode_banner(analysis_meta)), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    section_headers = {
        "ORIGINAL CLIENT REQUEST",
        "PROJECT SUMMARY",
        "OBJECTIVES",
        "SCOPE",
        "CONFIRMED DELIVERABLES",
        "FEATURES & FUNCTIONALITY",
        "CONSTRAINTS",
        "TIMELINE",
        "BUDGET",
        "RESPONSIBILITIES",
        "CONTENT & ASSETS",
        "ACCEPTANCE CRITERIA",
        "OUTSTANDING QUESTIONS / UNRESOLVED FIELDS",
        "REQUIREMENT ANALYSIS",
        "VAGUE LANGUAGE",
        "UNSETTLED DECISIONS",
        "CLARIFICATION QUESTIONS",
        "DELIVERABLES CHECKLIST",
    }

    for raw_line in text.splitlines()[2:]:
        line = _pdf_safe(raw_line)
        if not line.strip():
            pdf.ln(2.5)
            continue
        pdf.set_x(pdf.l_margin)
        if line.strip() in section_headers or line.startswith("PROJECT BRIEF:"):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(26, 75, 255)
            pdf.multi_cell(pdf.epw, 6, line, new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(20, 24, 33)
            pdf.set_font("Helvetica", "", 10)
        else:
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(20, 24, 33)
            pdf.multi_cell(pdf.epw, 5.5, line, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())

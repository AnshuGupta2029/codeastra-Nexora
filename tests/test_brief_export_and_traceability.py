"""Tests for copy/export helpers and side-by-side HTML traceability."""

from src.analyzer import analyze_client_request
from src.brief_export import (
    export_brief_pdf_bytes,
    format_brief_plaintext,
    format_checklist_plaintext,
    format_editable_brief_plaintext,
    format_questions_plaintext,
)
from src.traceability import build_highlighted_request_html, collect_traceability_spans


def test_export_formats_include_user_edits_and_preserve_evidence() -> None:
    source = (
        "Build a modern website for my bakery. I need a homepage and contact page "
        "with a booking feature. Ready quickly."
    )
    outcome = analyze_client_request(source, mode_preference="rules_based")
    assert outcome.build_result.brief is not None
    brief_dict = outcome.build_result.brief.model_dump(mode="json")

    first_deliv_id = brief_dict["deliverables"][0]["id"]
    first_q_id = brief_dict["clarification_questions"][0]["id"]
    edits = {
        "project_title": "Artisan Bakery Website",
        "overview": "Custom edited overview",
        "scope": "Homepage + Contact + Booking",
        "timeline": "Target Q1 2027",
        "budget": "To be confirmed",
        "responsibilities": "Client provides photos",
        "content_and_assets": "To be confirmed",
        "acceptance_criteria": "Mobile responsive",
        "deliverable_notes": {first_deliv_id: "Confirmed hero layout"},
        "deliverable_done": {first_deliv_id: True},
        "questions": {first_q_id: "Edited client question text?"},
    }

    q_txt = format_questions_plaintext(brief_dict, edits)
    assert "Edited client question text?" in q_txt

    chk_txt = format_checklist_plaintext(brief_dict, edits)
    assert "[x] " in chk_txt
    assert "Confirmed hero layout" in chk_txt

    brief_txt = format_editable_brief_plaintext(brief_dict, edits)
    assert "Artisan Bakery Website" in brief_txt
    assert "Custom edited overview" in brief_txt
    assert "Project title: To be confirmed" not in brief_txt

    full_txt = format_brief_plaintext(
        brief_dict,
        edits,
        analysis_meta={"mode": "rules_based", "fallback_used": False},
    )
    assert "RULES-BASED" in full_txt
    assert "Artisan Bakery Website" in full_txt
    assert source in full_txt

    pdf_bytes = export_brief_pdf_bytes(brief_dict, edits)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


def test_traceability_highlighting_escapes_html_and_avoids_overlaps() -> None:
    source = "Build a <script>alert(1)</script> modern website with a homepage quickly."
    outcome = analyze_client_request(source, mode_preference="rules_based")
    assert outcome.build_result.brief is not None
    brief = outcome.build_result.brief.model_dump(mode="json")

    spans = collect_traceability_spans(
        source,
        brief["requirements"],
        brief["vague_terms"],
    )
    # Check strictly non-overlapping and sorted
    for i in range(1, len(spans)):
        assert spans[i].start >= spans[i - 1].end

    rendered = build_highlighted_request_html(
        source,
        brief["requirements"],
        brief["vague_terms"],
    )
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
    assert "br-hl-vague" in rendered
    assert "br-hl-confirmed" in rendered

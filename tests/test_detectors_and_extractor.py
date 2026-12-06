"""Tests for rules-based extractor, vague-term detector, and decision detector."""

from src.decision_detector import detect_unsettled_decisions
from src.requirement_extractor import (
    extract_requirements,
    generate_clarification_questions,
)
from src.schemas import RequirementCategory, RequirementStatus
from src.vague_detector import detect_vague_terms


def test_empty_and_whitespace_input() -> None:
    assert extract_requirements("") == []
    assert extract_requirements("   \n\t  ") == []
    assert detect_vague_terms("") == []
    assert detect_vague_terms("   \n ") == []
    assert detect_unsettled_decisions("") == []
    assert detect_unsettled_decisions("   ") == []


def test_simple_vague_request() -> None:
    text = "Build a modern website quickly."
    reqs = extract_requirements(text)

    assert any(
        r.category == RequirementCategory.DELIVERABLE and r.status == RequirementStatus.CONFIRMED
        for r in reqs
    )
    assert any(
        r.category == RequirementCategory.DATE
        and r.status == RequirementStatus.UNCLEAR
        and r.evidence is not None
        and r.evidence.quote.lower() == "quickly"
        for r in reqs
    )
    assert any(
        "budget" in r.description.lower() and r.status == RequirementStatus.MISSING
        for r in reqs
    )
    assert any(
        r.category == RequirementCategory.RESPONSIBILITY and r.status == RequirementStatus.MISSING
        for r in reqs
    )

    vague = detect_vague_terms(text)
    terms = {v.term.lower() for v in vague}
    assert "modern" in terms
    assert "quickly" in terms
    for v in vague:
        assert v.what_needs_clarification
        assert v.suggested_question
        assert v.evidence is not None and v.evidence.quote in text


def test_detailed_client_request() -> None:
    text = (
        "Hi team, we need a 5-page website built in React by December 20, 2026. "
        "Required pages: Homepage, About page, Services page, Portfolio page, and Contact page "
        "with a contact form and booking feature. "
        "Our goal is to increase online bookings by 30%. Budget is $4,500. "
        "Our marketing lead will provide all copy, logo, and photos. "
        "Acceptance criteria: responsive on mobile and desktop and passes WCAG accessibility checks."
    )
    reqs = extract_requirements(text)

    confirmed_descs = {r.description for r in reqs if r.status == RequirementStatus.CONFIRMED}
    assert "Homepage" in confirmed_descs
    assert "Contact page" in confirmed_descs
    assert "Booking feature" in confirmed_descs
    assert "Contact form" in confirmed_descs
    assert any("December 20, 2026" in d for d in confirmed_descs)
    assert any("$4,500" in d for d in confirmed_descs)
    assert any(r.category == RequirementCategory.RESPONSIBILITY and r.status == RequirementStatus.CONFIRMED for r in reqs)
    assert any(r.category == RequirementCategory.GOAL and r.status == RequirementStatus.CONFIRMED for r in reqs)
    assert any(r.category == RequirementCategory.ACCEPTANCE_CRITERIA and r.status == RequirementStatus.CONFIRMED for r in reqs)

    # Should NOT flag budget or timeline as unsettled decisions since both are settled
    decisions = detect_unsettled_decisions(text, requirements=reqs)
    topics = " ".join(d.topic.lower() for d in decisions)
    assert "project budget" not in topics
    assert "project timeline" not in topics
    assert "number of pages" not in topics


def test_ambiguous_deadlines_and_vague_expressions() -> None:
    text = (
        "We want a simple, clean, professional site with basic features, etc. "
        "Need it ASAP or soon for a few pages."
    )
    reqs = extract_requirements(text)
    date_reqs = [r for r in reqs if r.category == RequirementCategory.DATE]
    assert len(date_reqs) == 1
    assert date_reqs[0].status == RequirementStatus.UNCLEAR

    vague = detect_vague_terms(text)
    found_terms = {v.term.lower() for v in vague}
    assert {"simple", "clean", "professional", "basic", "asap", "soon"}.issubset(found_terms)
    assert any("etc" in t or "few pages" in t for t in found_terms)


def test_unsettled_decisions_explicit_and_implicit() -> None:
    text = (
        "Build a website with a homepage and booking feature. "
        "We haven't decided on the exact design yet, and we're not sure whether to use Stripe or PayPal."
    )
    reqs = extract_requirements(text)
    decisions = detect_unsettled_decisions(text, requirements=reqs)
    topics = [d.topic for d in decisions]
    assert any("Design" in t for t in topics)
    assert any("Payment" in t for t in topics)
    assert any("budget" in t.lower() for t in topics)
    assert any("timeline" in t.lower() for t in topics)

    questions = generate_clarification_questions(reqs)
    assert len(questions) >= 2
    assert questions[0].priority.value == "High"

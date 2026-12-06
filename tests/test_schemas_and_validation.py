"""Tests for Pydantic schemas, evidence verification, and brief validation."""

import pytest
from pydantic import ValidationError

from src.brief_builder import build_project_brief
from src.schemas import (
    TO_BE_CONFIRMED,
    ClarificationQuestion,
    DeliverableItem,
    EvidenceReference,
    ExtractedRequirement,
    QuestionPriority,
    RequirementCategory,
    RequirementStatus,
)
from src.validator import (
    validate_project_brief,
    validate_requirement,
    verify_and_sanitize_requirements,
    verify_evidence_reference,
)


def test_valid_evidence_quotation_exact_whitespace_case_and_punctuation() -> None:
    source = "We need a “Homepage”,\n  a Contact Page — and mobile-friendly layout."

    exact = verify_evidence_reference(source, EvidenceReference(quote="a Contact Page"))
    assert exact.is_verified is True
    assert exact.match_type == "exact"

    ws = verify_evidence_reference(source, EvidenceReference(quote="Homepage”, a Contact Page"))
    assert ws.is_verified is True
    assert ws.match_type == "whitespace_normalized"

    ci = verify_evidence_reference(source, EvidenceReference(quote="A CONTACT PAGE"))
    assert ci.is_verified is True
    assert ci.match_type == "case_insensitive_normalized"

    punct = verify_evidence_reference(
        source,
        EvidenceReference(quote='"Homepage", a Contact Page - and mobile-friendly layout'),
    )
    assert punct.is_verified is True
    assert punct.match_type == "punctuation_normalized"
    # Preserves original quote untouched
    assert punct.quote == '"Homepage", a Contact Page - and mobile-friendly layout'


def test_fabricated_evidence_quotation_fails_verification() -> None:
    source = "Build a modern website quickly with a homepage and contact page."
    res = verify_evidence_reference(
        source,
        EvidenceReference(quote="Must integrate Stripe subscriptions and Salesforce CRM"),
    )
    assert res.is_verified is False
    assert res.match_type == "not_found"


def test_missing_evidence_on_confirmed_requirement_fails_validation() -> None:
    source = "Build a homepage by December 20, 2026."
    req = ExtractedRequirement(
        id="REQ-001",
        category=RequirementCategory.DELIVERABLE,
        description="Homepage",
        status=RequirementStatus.CONFIRMED,
        evidence=None,
    )
    val = validate_requirement(source, req)
    assert val.is_valid is False
    assert val.needs_correction is True
    assert any("no evidence quote" in err.lower() for err in val.errors)


def test_pydantic_validation_failures() -> None:
    # Missing requirement with evidence must fail Pydantic validation
    with pytest.raises(ValidationError):
        ExtractedRequirement(
            id="REQ-001",
            category=RequirementCategory.BUDGET,
            description="Budget missing",
            status=RequirementStatus.MISSING,
            evidence=EvidenceReference(quote="Budget is $1,000"),
        )

    # Confirmed requirement with needs_clarification=True must fail
    with pytest.raises(ValidationError):
        ExtractedRequirement(
            id="REQ-002",
            category=RequirementCategory.DELIVERABLE,
            description="Homepage",
            status=RequirementStatus.CONFIRMED,
            evidence=EvidenceReference(quote="homepage"),
            needs_clarification=True,
        )

    # Extra unknown field forbidden
    with pytest.raises(ValidationError):
        DeliverableItem(
            id="DEL-001",
            title="Homepage",
            status=RequirementStatus.CONFIRMED,
            unknown_field="bad",  # type: ignore[call-arg]
        )


def test_verify_and_sanitize_downgrades_unsupported_confirmed_claim() -> None:
    source = "Build a website with a homepage and contact form."
    reqs = [
        ExtractedRequirement(
            id="REQ-001",
            category=RequirementCategory.DELIVERABLE,
            description="Homepage",
            status=RequirementStatus.CONFIRMED,
            evidence=EvidenceReference(quote="homepage"),
        ),
        ExtractedRequirement(
            id="REQ-002",
            category=RequirementCategory.FEATURE,
            description="Payment gateway",
            status=RequirementStatus.CONFIRMED,
            evidence=EvidenceReference(quote="client wants Stripe checkout"),  # fabricated!
            reason="Extracted by AI.",
        ),
        ExtractedRequirement(
            id="REQ-003",
            category=RequirementCategory.DATE,
            description="Timeline missing",
            status=RequirementStatus.CONFIRMED,
            evidence=None,  # missing evidence on Confirmed!
        ),
    ]

    sanitized, warnings = verify_and_sanitize_requirements(source, reqs)
    assert len(sanitized) == 3
    assert sanitized[0].status == RequirementStatus.CONFIRMED
    assert sanitized[0].verification_status == "verified"

    assert sanitized[1].status == RequirementStatus.UNCLEAR
    assert sanitized[1].needs_clarification is True
    assert sanitized[1].evidence is None
    assert sanitized[1].verification_status == "downgraded"

    assert sanitized[2].status == RequirementStatus.UNCLEAR
    assert sanitized[2].needs_clarification is True
    assert sanitized[2].verification_status == "downgraded"
    assert len(warnings) == 2


def test_brief_generation_and_to_be_confirmed_enforcement() -> None:
    source = "I need a homepage and contact page."
    reqs = [
        ExtractedRequirement(
            id="REQ-001",
            category=RequirementCategory.DELIVERABLE,
            description="Homepage",
            status=RequirementStatus.CONFIRMED,
            evidence=EvidenceReference(quote="homepage"),
        ),
        ExtractedRequirement(
            id="REQ-002",
            category=RequirementCategory.DATE,
            description="Deadline not specified",
            status=RequirementStatus.MISSING,
        ),
    ]
    questions = [
        ClarificationQuestion(
            id="Q-001",
            question="What is the target deadline?",
            priority=QuestionPriority.HIGH,
            target_requirement_id="REQ-002",
        )
    ]

    result = build_project_brief(source, requirements=reqs, clarification_questions=questions)
    assert result.is_valid is True
    assert result.brief is not None
    assert result.brief.project_title == TO_BE_CONFIRMED
    assert result.brief.timeline == TO_BE_CONFIRMED
    assert result.brief.budget == TO_BE_CONFIRMED
    assert "Homepage" in result.brief.confirmed_deliverables
    assert any(TO_BE_CONFIRMED in item for item in result.brief.unresolved_fields)

    val = validate_project_brief(result.brief)
    assert val.is_valid is True

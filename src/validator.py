"""Requirement validation and deterministic evidence verification for BriefReady.

Verifies that extracted requirements, deliverables, and vague-term citations
are grounded in the original client request without inventing replacement
quotes or silently accepting unsupported claims.
"""

from __future__ import annotations

import re
from typing import Literal, Sequence

from pydantic import Field

from src.schemas import (
    BriefBaseModel,
    EvidenceReference,
    ExtractedRequirement,
    ProjectBrief,
    RequirementStatus,
    VagueTerm,
)

MatchType = Literal[
    "exact",
    "whitespace_normalized",
    "case_insensitive_normalized",
    "punctuation_normalized",
    "none",
    "not_found",
]

_SMART_PUNCTUATION_TABLE = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ",
    }
)


class EvidenceVerificationResult(BriefBaseModel):
    """Result of checking a single evidence quote against the original request."""

    is_verified: bool = Field(
        ...,
        description="True when the evidence quote matches text in the original request.",
    )
    quote: str | None = Field(
        default=None,
        description="Exact original evidence quote preserved without modification.",
    )
    match_type: MatchType = Field(
        ...,
        description="How the quote matched (or why verification did not succeed).",
    )
    message: str = Field(
        ...,
        min_length=1,
        description="Human-readable explanation of the verification outcome.",
    )


class RequirementValidationResult(BriefBaseModel):
    """Validation outcome for a single extracted requirement."""

    requirement_id: str = Field(
        ...,
        min_length=1,
        description="Identifier of the validated ExtractedRequirement.",
    )
    status: RequirementStatus = Field(
        ...,
        description="Requirement status evaluated during validation.",
    )
    is_valid: bool = Field(
        ...,
        description="True when the requirement satisfies status and evidence rules.",
    )
    needs_correction: bool = Field(
        ...,
        description="True when the requirement must be corrected or clarified before acceptance.",
    )
    evidence_verification: EvidenceVerificationResult | None = Field(
        default=None,
        description="Outcome of checking the requirement's evidence against the original text.",
    )
    errors: list[str] = Field(
        default_factory=list,
        description="Validation error messages explaining why the requirement is invalid.",
    )


class BriefValidationResult(BriefBaseModel):
    """Aggregated validation outcome for an entire ProjectBrief."""

    is_valid: bool = Field(
        ...,
        description="True when all requirements and evidence references pass validation.",
    )
    total_requirements: int = Field(
        ...,
        ge=0,
        description="Total number of requirements checked in the brief.",
    )
    valid_requirement_ids: list[str] = Field(
        default_factory=list,
        description="IDs of requirements that passed validation.",
    )
    invalid_requirement_ids: list[str] = Field(
        default_factory=list,
        description="IDs of requirements that failed validation and need correction.",
    )
    requirement_results: list[RequirementValidationResult] = Field(
        default_factory=list,
        description="Per-requirement validation results.",
    )
    other_evidence_errors: list[str] = Field(
        default_factory=list,
        description="Evidence errors found on vague terms or deliverables.",
    )
    errors: list[str] = Field(
        default_factory=list,
        description="Combined list of all validation errors in the brief.",
    )

    def get_invalid_requirements(self) -> list[RequirementValidationResult]:
        """Return only the requirement validation results that failed."""
        return [result for result in self.requirement_results if not result.is_valid]


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace (spaces, tabs, newlines) into single spaces."""
    return " ".join(text.split())


def normalize_punctuation_and_case(text: str) -> str:
    """Normalize smart punctuation, outer quotes, spacing, and case safely.

    Used as a fallback verification pass when an AI model reproduces a quote
    with curly-quote, dash, or minor punctuation formatting differences.
    """
    translated = text.translate(_SMART_PUNCTUATION_TABLE)
    collapsed = normalize_whitespace(translated)
    # Strip wrapping quotation marks that models occasionally include around quotes.
    stripped = collapsed.strip().strip("\"'`")
    # Normalize spaces around common punctuation and collapse repeated punctuation.
    normalized = re.sub(r"\s+([,.;:!?])", r"\1", stripped)
    # Strip trailing sentence punctuation from quote comparison only.
    normalized = normalized.rstrip(".,;:")
    return normalized.casefold()


def _punctuation_contains(original_request: str, quote: str) -> bool:
    """Return True when quote matches inside original_request after punctuation/case normalization."""
    norm_quote = normalize_punctuation_and_case(quote)
    if not norm_quote or len(norm_quote) < 2:
        return False

    norm_request = normalize_punctuation_and_case(original_request)
    if norm_quote in norm_request:
        return True

    # Also compare stripping internal punctuation differences (e.g., hyphens vs spaces).
    soft_request = re.sub(r"[^\w\s$₹€£%+./-]", " ", original_request.translate(_SMART_PUNCTUATION_TABLE))
    soft_quote = re.sub(r"[^\w\s$₹€£%+./-]", " ", quote.translate(_SMART_PUNCTUATION_TABLE))
    soft_request = normalize_whitespace(soft_request).casefold()
    soft_quote = normalize_whitespace(soft_quote).casefold()
    return bool(soft_quote and len(soft_quote) >= 2 and soft_quote in soft_request)


def verify_evidence_reference(
    original_request: str,
    evidence: EvidenceReference | None,
) -> EvidenceVerificationResult:
    """Verify whether an EvidenceReference quote appears in the original client request.

    Preserves the exact quote and never generates replacement evidence.
    """
    if evidence is None:
        return EvidenceVerificationResult(
            is_verified=False,
            quote=None,
            match_type="none",
            message="No evidence quote was provided.",
        )

    exact_quote = evidence.quote
    if not original_request or not original_request.strip():
        return EvidenceVerificationResult(
            is_verified=False,
            quote=exact_quote,
            match_type="not_found",
            message="Original client request is empty; evidence quote cannot be verified.",
        )

    if exact_quote in original_request:
        return EvidenceVerificationResult(
            is_verified=True,
            quote=exact_quote,
            match_type="exact",
            message="Verified: exact substring match in original request.",
        )

    normalized_request = normalize_whitespace(original_request)
    normalized_quote = normalize_whitespace(exact_quote)

    if normalized_quote and normalized_quote in normalized_request:
        return EvidenceVerificationResult(
            is_verified=True,
            quote=exact_quote,
            match_type="whitespace_normalized",
            message="Verified: matched original request after whitespace normalization.",
        )

    if normalized_quote and normalized_quote.casefold() in normalized_request.casefold():
        return EvidenceVerificationResult(
            is_verified=True,
            quote=exact_quote,
            match_type="case_insensitive_normalized",
            message="Verified: matched original request after whitespace and case normalization.",
        )

    if _punctuation_contains(original_request, exact_quote):
        return EvidenceVerificationResult(
            is_verified=True,
            quote=exact_quote,
            match_type="punctuation_normalized",
            message="Verified: matched original request after punctuation and case normalization.",
        )

    return EvidenceVerificationResult(
        is_verified=False,
        quote=exact_quote,
        match_type="not_found",
        message=f"Unverified: quote '{exact_quote}' was not found in the original request.",
    )


def verify_requirement_evidence(
    original_request: str,
    requirement: ExtractedRequirement,
) -> EvidenceVerificationResult:
    """Verify an ExtractedRequirement's evidence quote against the original client request."""
    return verify_evidence_reference(original_request, requirement.evidence)


def verify_and_sanitize_requirements(
    original_request: str,
    requirements: Sequence[ExtractedRequirement],
) -> tuple[list[ExtractedRequirement], list[str]]:
    """Independently verify evidence quotes and downgrade unsupported Confirmed claims.

    - Confirmed items with missing or unverified evidence are downgraded to Unclear
      (needs_clarification=True), their unverified quote is rejected (set to None),
      and a verification warning is recorded.
    - Unclear items with unverified evidence have their unverified quote rejected
      and a warning recorded.
    - Missing items with any evidence have that quote stripped and a warning recorded.
    """
    sanitized: list[ExtractedRequirement] = []
    warnings: list[str] = []

    for req in requirements:
        if req.status == RequirementStatus.MISSING:
            if req.evidence is not None:
                warnings.append(
                    f"Verification rejected quote on Missing requirement '{req.id}': "
                    "Missing items cannot cite original quotes."
                )
                sanitized.append(
                    ExtractedRequirement(
                        id=req.id,
                        category=req.category,
                        description=req.description,
                        status=RequirementStatus.MISSING,
                        evidence=None,
                        needs_clarification=True,
                        reason=req.reason,
                        verification_status="unverified",
                        verification_note="Quote rejected because Missing items cannot cite evidence.",
                    )
                )
            else:
                sanitized.append(
                    req.model_copy(
                        update={
                            "verification_status": "not_applicable",
                            "verification_note": "No quote expected for Missing item.",
                        }
                    )
                )
            continue

        ev_result = verify_evidence_reference(original_request, req.evidence)

        if req.status == RequirementStatus.CONFIRMED:
            if req.evidence is None or not ev_result.is_verified:
                bad_quote = req.evidence.quote if req.evidence else "none provided"
                warnings.append(
                    f"Downgraded '{req.id}' ({req.description}) from Confirmed to Unclear: "
                    f"evidence quote could not be verified ({bad_quote})."
                )
                base_reason = req.reason or "Originally marked Confirmed by extraction."
                sanitized.append(
                    ExtractedRequirement(
                        id=req.id,
                        category=req.category,
                        description=req.description,
                        status=RequirementStatus.UNCLEAR,
                        evidence=None,
                        needs_clarification=True,
                        reason=(
                            f"{base_reason} Downgraded to Unclear because the cited quotation "
                            "could not be verified in the original client request."
                        ),
                        verification_status="downgraded",
                        verification_note=ev_result.message,
                    )
                )
            else:
                sanitized.append(
                    req.model_copy(
                        update={
                            "verification_status": "verified",
                            "verification_note": ev_result.message,
                        }
                    )
                )
            continue

        # Status is UNCLEAR
        if req.evidence is not None and not ev_result.is_verified:
            warnings.append(
                f"Rejected unverified quote on Unclear requirement '{req.id}': {ev_result.message}"
            )
            sanitized.append(
                req.model_copy(
                    update={
                        "evidence": None,
                        "verification_status": "unverified",
                        "verification_note": ev_result.message,
                    }
                )
            )
        elif req.evidence is not None:
            sanitized.append(
                req.model_copy(
                    update={
                        "verification_status": "verified",
                        "verification_note": ev_result.message,
                    }
                )
            )
        else:
            sanitized.append(
                req.model_copy(
                    update={
                        "verification_status": "not_applicable",
                        "verification_note": "No evidence quote provided.",
                    }
                )
            )

    return sanitized, warnings


def verify_and_sanitize_vague_terms(
    original_request: str,
    vague_terms: Sequence[VagueTerm],
) -> tuple[list[VagueTerm], list[str]]:
    """Verify evidence quotes on VagueTerm items and reject unverified quotes."""
    sanitized: list[VagueTerm] = []
    warnings: list[str] = []
    for item in vague_terms:
        if item.evidence is None:
            sanitized.append(item)
            continue
        ev_result = verify_evidence_reference(original_request, item.evidence)
        if not ev_result.is_verified:
            warnings.append(
                f"Rejected unverified quote on vague term '{item.term}': {ev_result.message}"
            )
            sanitized.append(item.model_copy(update={"evidence": None}))
        else:
            sanitized.append(item)
    return sanitized, warnings


def validate_requirement(
    original_request: str,
    requirement: ExtractedRequirement,
) -> RequirementValidationResult:
    """Validate an ExtractedRequirement's status rules and evidence grounding."""
    errors: list[str] = []
    evidence_result = verify_requirement_evidence(original_request, requirement)

    if requirement.status == RequirementStatus.CONFIRMED:
        if requirement.evidence is None:
            errors.append(
                f"Confirmed requirement '{requirement.id}' has no evidence quote and must be corrected or downgraded."
            )
        elif not evidence_result.is_verified:
            errors.append(
                f"Confirmed requirement '{requirement.id}' has unsupported evidence: {evidence_result.message}"
            )
        if requirement.needs_clarification:
            errors.append(
                f"Confirmed requirement '{requirement.id}' cannot have needs_clarification=True."
            )

    elif requirement.status == RequirementStatus.UNCLEAR:
        if requirement.evidence is not None and not evidence_result.is_verified:
            errors.append(
                f"Unclear requirement '{requirement.id}' has unsupported evidence: {evidence_result.message}"
            )
        if not requirement.needs_clarification:
            errors.append(
                f"Unclear requirement '{requirement.id}' must have needs_clarification=True."
            )

    elif requirement.status == RequirementStatus.MISSING:
        if requirement.evidence is not None:
            errors.append(
                f"Missing requirement '{requirement.id}' must not contain an evidence quote."
            )
        if not requirement.needs_clarification:
            errors.append(
                f"Missing requirement '{requirement.id}' must have needs_clarification=True."
            )

    is_valid = len(errors) == 0
    return RequirementValidationResult(
        requirement_id=requirement.id,
        status=requirement.status,
        is_valid=is_valid,
        needs_correction=not is_valid,
        evidence_verification=evidence_result,
        errors=errors,
    )


def validate_project_brief(brief: ProjectBrief) -> BriefValidationResult:
    """Validate all requirements and evidence references inside a ProjectBrief."""
    requirement_results: list[RequirementValidationResult] = []
    valid_ids: list[str] = []
    invalid_ids: list[str] = []
    all_errors: list[str] = []
    other_evidence_errors: list[str] = []

    if not brief.original_request.strip():
        all_errors.append("ProjectBrief original_request cannot be empty.")

    for requirement in brief.requirements:
        result = validate_requirement(brief.original_request, requirement)
        requirement_results.append(result)
        if result.is_valid:
            valid_ids.append(requirement.id)
        else:
            invalid_ids.append(requirement.id)
            all_errors.extend(result.errors)

    for vague_term in brief.vague_terms:
        if vague_term.evidence is not None:
            ev_result = verify_evidence_reference(
                brief.original_request,
                vague_term.evidence,
            )
            if not ev_result.is_verified:
                msg = (
                    f"Vague term '{vague_term.term}' has unsupported evidence: "
                    f"{ev_result.message}"
                )
                other_evidence_errors.append(msg)
                all_errors.append(msg)

    for deliverable in brief.deliverables:
        if deliverable.status == RequirementStatus.CONFIRMED:
            if deliverable.evidence is None:
                msg = (
                    f"Confirmed deliverable '{deliverable.id}' has no evidence quote "
                    "and must be corrected or downgraded."
                )
                other_evidence_errors.append(msg)
                all_errors.append(msg)
                continue
            ev_result = verify_evidence_reference(
                brief.original_request,
                deliverable.evidence,
            )
            if not ev_result.is_verified:
                msg = (
                    f"Confirmed deliverable '{deliverable.id}' has unsupported evidence: "
                    f"{ev_result.message}"
                )
                other_evidence_errors.append(msg)
                all_errors.append(msg)
            continue

        if deliverable.status == RequirementStatus.MISSING and deliverable.evidence is not None:
            msg = (
                f"Missing deliverable '{deliverable.id}' must not contain an evidence quote."
            )
            other_evidence_errors.append(msg)
            all_errors.append(msg)
            continue

        if deliverable.evidence is not None:
            ev_result = verify_evidence_reference(
                brief.original_request,
                deliverable.evidence,
            )
            if not ev_result.is_verified:
                msg = (
                    f"Deliverable '{deliverable.id}' has unsupported evidence: "
                    f"{ev_result.message}"
                )
                other_evidence_errors.append(msg)
                all_errors.append(msg)

    return BriefValidationResult(
        is_valid=len(all_errors) == 0,
        total_requirements=len(brief.requirements),
        valid_requirement_ids=valid_ids,
        invalid_requirement_ids=invalid_ids,
        requirement_results=requirement_results,
        other_evidence_errors=other_evidence_errors,
        errors=all_errors,
    )

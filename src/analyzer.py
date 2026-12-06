"""Hybrid analysis orchestrator for BriefReady.

Combines Google Gemini structured extraction with deterministic Python
evidence verification, deterministic vague-term/decision augmentation, and
automatic fallback to the transparent rules-based extractor.
"""

from __future__ import annotations

from typing import Any, Callable, Literal

from pydantic import Field

from src.brief_builder import BriefBuildResult, build_project_brief
from src.config import MAX_REQUEST_LENGTH, get_configured_model, has_gemini_api_key
from src.decision_detector import detect_unsettled_decisions
from src.gemini_client import (
    GeminiClientError,
    GeminiExtractionResult,
    extract_with_gemini,
)
from src.requirement_extractor import (
    extract_requirements,
    generate_clarification_questions,
)
from src.schemas import (
    TO_BE_CONFIRMED,
    AnalysisMode,
    BriefBaseModel,
    ClarificationQuestion,
    EvidenceReference,
    ExtractedRequirement,
    GeminiExtractionPayload,
    QuestionPriority,
    RequirementStatus,
    UnsettledDecision,
    VagueTerm,
)
from src.vague_detector import detect_vague_terms
from src.validator import (
    verify_and_sanitize_requirements,
    verify_and_sanitize_vague_terms,
)

ModePreference = Literal["auto", "gemini", "rules_based"]


class AnalysisOutcome(BriefBaseModel):
    """Complete result returned by the hybrid analysis pipeline."""

    is_valid: bool
    mode: AnalysisMode
    model_used: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    verification_warnings: list[str] = Field(default_factory=list)
    build_result: BriefBuildResult


def _merge_vague_terms(
    original_request: str,
    ai_terms: list[VagueTerm],
) -> list[VagueTerm]:
    """Combine verified AI vague terms with deterministic vague-term detections."""
    det_terms = detect_vague_terms(original_request)
    merged: list[VagueTerm] = []
    seen_keys: set[str] = set()

    for term in [*ai_terms, *det_terms]:
        key = " ".join(term.term.split()).casefold()
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        merged.append(term)
    return merged


def _merge_decisions(
    original_request: str,
    requirements: list[ExtractedRequirement],
    ai_decisions: list[UnsettledDecision],
) -> list[UnsettledDecision]:
    """Combine AI unsettled decisions with deterministic decision detection."""
    det_decisions = detect_unsettled_decisions(
        original_request,
        requirements=requirements,
        include_implicit=True,
    )
    merged: list[UnsettledDecision] = []
    seen_topics: set[str] = set()

    for decision in [*ai_decisions, *det_decisions]:
        topic_key = " ".join(decision.topic.split()).casefold()
        if topic_key in seen_topics:
            continue
        seen_topics.add(topic_key)
        merged.append(
            UnsettledDecision(
                id=f"DEC-{len(merged) + 1}",
                topic=decision.topic,
                description=decision.description,
                related_requirement_id=decision.related_requirement_id,
            )
        )
    return merged


def _convert_gemini_payload(
    original_request: str,
    payload: GeminiExtractionPayload,
) -> tuple[
    list[ExtractedRequirement],
    list[VagueTerm],
    list[UnsettledDecision],
    list[ClarificationQuestion],
    str,
    list[str],
]:
    """Convert raw Gemini payload into verified domain models."""
    verification_warnings: list[str] = []

    raw_requirements: list[ExtractedRequirement] = []
    id_remap: dict[str, str] = {}
    seen_req_ids: set[str] = set()

    for idx, item in enumerate(payload.requirements, start=1):
        norm_id = item.id.strip() or f"REQ-{idx:03d}"
        if norm_id in seen_req_ids:
            norm_id = f"REQ-{idx:03d}"
        seen_req_ids.add(norm_id)
        id_remap[item.id] = norm_id

        quote = (item.evidence_quote or "").strip() or None
        # Construct without raising on Missing+quote so the Python verifier can
        # explicitly record and strip any fabricated Missing quote.
        if item.status == RequirementStatus.MISSING and quote is not None:
            verification_warnings.append(
                f"Verification stripped quote on Missing requirement '{norm_id}': "
                "Missing items must not cite evidence."
            )
            quote = None

        raw_requirements.append(
            ExtractedRequirement(
                id=norm_id,
                category=item.category,
                description=item.description,
                status=item.status,
                evidence=EvidenceReference(quote=quote) if quote else None,
                needs_clarification=item.status != RequirementStatus.CONFIRMED,
                reason=item.reason,
            )
        )

    verified_requirements, req_warnings = verify_and_sanitize_requirements(
        original_request,
        raw_requirements,
    )
    verification_warnings.extend(req_warnings)

    req_by_id = {req.id: req for req in verified_requirements}

    raw_vague_terms: list[VagueTerm] = []
    for item in payload.vague_terms:
        rel_id = id_remap.get(item.related_requirement_id or "", item.related_requirement_id)
        if rel_id not in req_by_id:
            rel_id = None
        quote = (item.evidence_quote or "").strip() or None
        raw_vague_terms.append(
            VagueTerm(
                term=item.term,
                reason=item.reason,
                what_needs_clarification=item.what_needs_clarification,
                suggested_question=item.suggested_question,
                evidence=EvidenceReference(quote=quote) if quote else None,
                related_requirement_id=rel_id,
            )
        )

    verified_vague, vague_warnings = verify_and_sanitize_vague_terms(
        original_request,
        raw_vague_terms,
    )
    verification_warnings.extend(vague_warnings)
    merged_vague = _merge_vague_terms(original_request, verified_vague)

    ai_decisions: list[UnsettledDecision] = []
    for idx, item in enumerate(payload.unsettled_decisions, start=1):
        rel_id = id_remap.get(item.related_requirement_id or "", item.related_requirement_id)
        if rel_id not in req_by_id or req_by_id[rel_id].status == RequirementStatus.CONFIRMED:
            rel_id = None
        ai_decisions.append(
            UnsettledDecision(
                id=f"DEC-{idx}",
                topic=item.topic,
                description=item.description,
                related_requirement_id=rel_id,
            )
        )
    merged_decisions = _merge_decisions(original_request, verified_requirements, ai_decisions)

    # Filter/repair clarification questions so every question points to an Unclear/Missing item.
    questions: list[ClarificationQuestion] = []
    covered_req_ids: set[str] = set()
    used_q_text: set[str] = set()

    for item in payload.clarification_questions:
        target_id = id_remap.get(item.target_requirement_id, item.target_requirement_id)
        target_req = req_by_id.get(target_id)
        if target_req is None or target_req.status == RequirementStatus.CONFIRMED:
            continue
        q_norm = " ".join(item.question.split()).casefold()
        if q_norm in used_q_text:
            continue
        used_q_text.add(q_norm)
        covered_req_ids.add(target_id)
        questions.append(
            ClarificationQuestion(
                id=f"Q-{len(questions) + 1:03d}",
                question=item.question,
                priority=item.priority,
                target_requirement_id=target_id,
                rationale=item.rationale,
            )
        )

    # Ensure downgraded or uncovered Unclear/Missing requirements still get follow-up questions.
    uncovered = [
        req
        for req in verified_requirements
        if req.status != RequirementStatus.CONFIRMED and req.id not in covered_req_ids
    ]
    if uncovered:
        fallback_qs = generate_clarification_questions(uncovered)
        for fq in fallback_qs:
            q_norm = " ".join(fq.question.split()).casefold()
            if q_norm in used_q_text:
                continue
            used_q_text.add(q_norm)
            questions.append(
                ClarificationQuestion(
                    id=f"Q-{len(questions) + 1:03d}",
                    question=fq.question,
                    priority=fq.priority,
                    target_requirement_id=fq.target_requirement_id,
                    rationale=fq.rationale,
                )
            )

    priority_order = {
        QuestionPriority.HIGH: 0,
        QuestionPriority.MEDIUM: 1,
        QuestionPriority.LOW: 2,
    }
    questions.sort(key=lambda q: priority_order[q.priority])
    questions = [
        q.model_copy(update={"id": f"Q-{idx:03d}"})
        for idx, q in enumerate(questions, start=1)
    ]

    # Guard project_title: only keep non-TBC title if at least one Confirmed item exists.
    has_confirmed = any(r.status == RequirementStatus.CONFIRMED for r in verified_requirements)
    title = (payload.project_title or TO_BE_CONFIRMED).strip()
    if not has_confirmed or not title:
        title = TO_BE_CONFIRMED

    return (
        verified_requirements,
        merged_vague,
        merged_decisions,
        questions,
        title,
        verification_warnings,
    )


def analyze_client_request(
    raw_request: str,
    *,
    mode_preference: ModePreference = "auto",
    model_name: str | None = None,
    gemini_extractor: Callable[..., GeminiExtractionResult] = extract_with_gemini,
) -> AnalysisOutcome:
    """Validate input, run Gemini or rules-based analysis, verify evidence, and build brief."""
    if not isinstance(raw_request, str) or not raw_request.strip():
        return AnalysisOutcome(
            is_valid=False,
            mode=AnalysisMode.RULES_BASED,
            build_result=BriefBuildResult(
                brief=None,
                validation=None,
                is_valid=False,
                errors=["Please paste a client project request before analyzing."],
            ),
        )

    cleaned_request = raw_request.strip()
    if len(cleaned_request) > MAX_REQUEST_LENGTH:
        return AnalysisOutcome(
            is_valid=False,
            mode=AnalysisMode.RULES_BASED,
            build_result=BriefBuildResult(
                brief=None,
                validation=None,
                is_valid=False,
                errors=[
                    f"Request is too long ({len(cleaned_request):,} characters). "
                    f"Please keep pasted requests under {MAX_REQUEST_LENGTH:,} characters."
                ],
            ),
        )

    fallback_used = False
    fallback_reason: str | None = None
    active_model: str | None = None

    should_try_gemini = mode_preference == "gemini" or (
        mode_preference == "auto" and has_gemini_api_key()
    )

    if should_try_gemini:
        try:
            extraction = gemini_extractor(
                cleaned_request,
                model_name=model_name or get_configured_model(),
            )
            (
                requirements,
                vague_terms,
                decisions,
                questions,
                project_title,
                verification_warnings,
            ) = _convert_gemini_payload(cleaned_request, extraction.payload)

            build_result = build_project_brief(
                cleaned_request,
                requirements=requirements,
                clarification_questions=questions,
                project_title=project_title,
                vague_terms=vague_terms,
                unsettled_decisions=decisions,
            )
            combined_warnings = [*verification_warnings, *build_result.warnings]
            build_result = build_result.model_copy(update={"warnings": combined_warnings})
            return AnalysisOutcome(
                is_valid=build_result.is_valid,
                mode=AnalysisMode.GEMINI,
                model_used=extraction.model_name,
                fallback_used=False,
                verification_warnings=verification_warnings,
                build_result=build_result,
            )
        except GeminiClientError as exc:
            fallback_used = True
            fallback_reason = exc.user_message
        except Exception:
            fallback_used = True
            fallback_reason = (
                "Gemini analysis encountered an unexpected error. Switched to rules-based analysis."
            )
    elif mode_preference == "auto":
        fallback_used = False
        fallback_reason = "No Gemini API key configured; running offline rules-based analysis."

    # Rules-based path (explicitly chosen or automatic fallback)
    requirements = extract_requirements(cleaned_request)
    verified_requirements, verification_warnings = verify_and_sanitize_requirements(
        cleaned_request,
        requirements,
    )
    questions = generate_clarification_questions(verified_requirements)
    build_result = build_project_brief(
        cleaned_request,
        requirements=verified_requirements,
        clarification_questions=questions,
    )
    combined_warnings = [*verification_warnings, *build_result.warnings]
    build_result = build_result.model_copy(update={"warnings": combined_warnings})

    return AnalysisOutcome(
        is_valid=build_result.is_valid,
        mode=AnalysisMode.RULES_BASED,
        model_used=active_model,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
        verification_warnings=verification_warnings,
        build_result=build_result,
    )

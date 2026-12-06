"""Central brief-building orchestration for BriefReady.

Combines extracted requirements, deliverables, clarification questions,
vague-term detection, unsettled decision detection, and evidence validation
into a structured ProjectBrief without inventing unstated details.
"""

from __future__ import annotations

from typing import Sequence

from pydantic import Field, ValidationError

from src.decision_detector import detect_unsettled_decisions
from src.schemas import (
    TO_BE_CONFIRMED,
    BriefBaseModel,
    ClarificationQuestion,
    DeliverableItem,
    ExtractedRequirement,
    ProjectBrief,
    RequirementCategory,
    RequirementStatus,
    UnsettledDecision,
    VagueTerm,
)
from src.vague_detector import detect_vague_terms
from src.validator import (
    BriefValidationResult,
    validate_project_brief,
    validate_requirement,
)


class BriefBuildResult(BriefBaseModel):
    """Structured output returned by `build_project_brief` for UI or app callers."""

    brief: ProjectBrief | None = Field(
        default=None,
        description="Built ProjectBrief when schema construction succeeded; otherwise None.",
    )
    validation: BriefValidationResult | None = Field(
        default=None,
        description="Validation details returned by `validate_project_brief()`.",
    )
    is_valid: bool = Field(
        ...,
        description="True when the brief was built cleanly and passed all validation checks.",
    )
    errors: list[str] = Field(
        default_factory=list,
        description="Clear validation or reference errors accessible to the calling app.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Non-fatal notices (for example, duplicate questions removed or downgraded claims).",
    )


def _normalize_question_text(text: str) -> str:
    """Normalize whitespace and casing for duplicate-question detection."""
    return " ".join(text.split()).lower()


def _deduplicate_questions(
    questions: Sequence[ClarificationQuestion],
) -> tuple[list[ClarificationQuestion], list[str], list[str]]:
    """Remove duplicate question text while preserving order and reporting ID conflicts."""
    unique_questions: list[ClarificationQuestion] = []
    seen_texts: set[str] = set()
    seen_ids: dict[str, str] = {}
    warnings: list[str] = []
    errors: list[str] = []

    for question in questions:
        normalized_text = _normalize_question_text(question.question)
        if normalized_text in seen_texts:
            warnings.append(
                f"Duplicate clarification question skipped ('{question.id}'): '{question.question}'."
            )
            continue

        if question.id in seen_ids:
            errors.append(
                f"Duplicate clarification question id '{question.id}' with different question text."
            )
            continue

        seen_texts.add(normalized_text)
        seen_ids[question.id] = normalized_text
        unique_questions.append(question)

    return unique_questions, warnings, errors


def _check_unique_ids(items: Sequence[object], label: str) -> list[str]:
    """Return clear error messages for any duplicate IDs in a collection."""
    seen: set[str] = set()
    errors: list[str] = []
    for item in items:
        item_id = getattr(item, "id")
        if item_id in seen:
            errors.append(f"Duplicate {label} id '{item_id}'.")
        else:
            seen.add(item_id)
    return errors


def _validate_question_references(
    questions: Sequence[ClarificationQuestion],
    requirements: Sequence[ExtractedRequirement],
) -> list[str]:
    """Verify that every clarification question targets a Missing or Unclear requirement."""
    req_by_id = {req.id: req for req in requirements}
    errors: list[str] = []

    for question in questions:
        target = req_by_id.get(question.target_requirement_id)
        if target is None:
            errors.append(
                f"Clarification question '{question.id}' references unknown requirement "
                f"'{question.target_requirement_id}'."
            )
        elif target.status == RequirementStatus.CONFIRMED:
            errors.append(
                f"Clarification question '{question.id}' targets Confirmed requirement "
                f"'{target.id}'; questions must reference Missing or Unclear requirements."
            )

    return errors


def _derive_brief_fields(
    original_request: str,
    requirements: Sequence[ExtractedRequirement],
    unsettled_decisions: Sequence[UnsettledDecision],
    project_title: str | None,
) -> dict[str, object]:
    """Derive summary brief fields strictly from verified Confirmed requirements."""
    verified_confirmed: list[ExtractedRequirement] = []
    unresolved_fields: list[str] = []

    for req in requirements:
        if req.status == RequirementStatus.CONFIRMED:
            if validate_requirement(original_request, req).is_valid:
                verified_confirmed.append(req)
        else:
            unresolved_fields.append(
                f"{req.category.value}: {req.description} ({TO_BE_CONFIRMED})"
            )

    confirmed_goals = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.GOAL
    ]
    confirmed_deliverables = [
        req.description
        for req in verified_confirmed
        if req.category in (RequirementCategory.DELIVERABLE, RequirementCategory.PAGE)
    ]
    confirmed_features = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.FEATURE
    ]
    confirmed_constraints = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.CONSTRAINT
        and "budget" not in req.description.casefold()
    ]
    confirmed_budgets = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.BUDGET
        or (
            req.category == RequirementCategory.CONSTRAINT
            and "budget" in req.description.casefold()
        )
    ]
    if confirmed_budgets:
        for b in confirmed_budgets:
            if b not in confirmed_constraints:
                confirmed_constraints.append(b)

    responsibilities = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.RESPONSIBILITY
    ]
    content_and_assets = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.CONTENT
    ]
    acceptance_criteria = [
        req.description
        for req in verified_confirmed
        if req.category == RequirementCategory.ACCEPTANCE_CRITERIA
    ]

    confirmed_dates: list[str] = []
    for req in verified_confirmed:
        if req.category != RequirementCategory.DATE:
            continue
        if req.evidence is not None and req.evidence.quote.strip():
            confirmed_dates.append(req.evidence.quote)
        else:
            confirmed_dates.append(req.description)

    resolved_title = (
        project_title.strip()
        if project_title and project_title.strip()
        else TO_BE_CONFIRMED
    )
    timeline = "; ".join(confirmed_dates) if confirmed_dates else TO_BE_CONFIRMED
    budget = "; ".join(confirmed_budgets) if confirmed_budgets else TO_BE_CONFIRMED

    scope_parts: list[str] = []
    if confirmed_deliverables:
        scope_parts.append("Deliverables/Pages: " + ", ".join(confirmed_deliverables))
    if confirmed_features:
        scope_parts.append("Features: " + ", ".join(confirmed_features))
    scope = "; ".join(scope_parts) if scope_parts else TO_BE_CONFIRMED

    overview_items = [
        req.description
        for req in verified_confirmed
        if req.category
        in (
            RequirementCategory.GOAL,
            RequirementCategory.DELIVERABLE,
            RequirementCategory.PAGE,
            RequirementCategory.FEATURE,
        )
    ]
    overview = (
        "Confirmed details: " + "; ".join(overview_items)
        if overview_items
        else TO_BE_CONFIRMED
    )

    if resolved_title == TO_BE_CONFIRMED:
        unresolved_fields.append(f"Project title: {TO_BE_CONFIRMED}")
    if timeline == TO_BE_CONFIRMED and not any(
        req.category == RequirementCategory.DATE for req in requirements
    ):
        unresolved_fields.append(f"Timeline: {TO_BE_CONFIRMED}")
    if budget == TO_BE_CONFIRMED and not any(
        req.category == RequirementCategory.BUDGET
        or (
            req.category == RequirementCategory.CONSTRAINT
            and "budget" in req.description.casefold()
        )
        for req in requirements
    ):
        unresolved_fields.append(f"Budget: {TO_BE_CONFIRMED}")

    for decision in unsettled_decisions:
        entry = f"Decision ({decision.topic}): {TO_BE_CONFIRMED}"
        if entry not in unresolved_fields:
            unresolved_fields.append(entry)

    return {
        "project_title": resolved_title,
        "overview": overview,
        "scope": scope,
        "timeline": timeline,
        "budget": budget,
        "confirmed_goals": confirmed_goals,
        "confirmed_deliverables": confirmed_deliverables,
        "confirmed_features": confirmed_features,
        "confirmed_constraints": confirmed_constraints,
        "responsibilities": responsibilities,
        "content_and_assets": content_and_assets,
        "acceptance_criteria": acceptance_criteria,
        "unresolved_fields": unresolved_fields,
    }


def build_deliverable_items(
    requirements: Sequence[ExtractedRequirement],
) -> list[DeliverableItem]:
    """Build checklist rows from stated deliverable, page, and feature requirements only."""
    items: list[DeliverableItem] = []
    seen_titles: set[str] = set()

    for requirement in requirements:
        if requirement.category not in (
            RequirementCategory.DELIVERABLE,
            RequirementCategory.PAGE,
            RequirementCategory.FEATURE,
        ):
            continue

        title_key = " ".join(requirement.description.split()).casefold()
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)

        if (
            requirement.status == RequirementStatus.CONFIRMED
            and requirement.evidence is not None
        ):
            notes = requirement.evidence.quote
        else:
            notes = TO_BE_CONFIRMED

        items.append(
            DeliverableItem(
                id=f"DEL-{len(items) + 1:03d}",
                title=requirement.description,
                status=requirement.status,
                evidence=requirement.evidence,
                notes=notes,
                completed=False,
            )
        )

    return items


def build_project_brief(
    original_request: str,
    requirements: Sequence[ExtractedRequirement] | None = None,
    deliverables: Sequence[DeliverableItem] | None = None,
    clarification_questions: Sequence[ClarificationQuestion] | None = None,
    project_title: str | None = None,
    vague_terms: Sequence[VagueTerm] | None = None,
    unsettled_decisions: Sequence[UnsettledDecision] | None = None,
) -> BriefBuildResult:
    """Build and validate a structured ProjectBrief from a client request."""
    if not original_request or not original_request.strip():
        return BriefBuildResult(
            brief=None,
            validation=None,
            is_valid=False,
            errors=["Original client request cannot be empty."],
        )

    req_list = list(requirements) if requirements is not None else []
    if deliverables is None:
        deliv_list = build_deliverable_items(req_list)
    else:
        deliv_list = list(deliverables)
    raw_questions = (
        list(clarification_questions) if clarification_questions is not None else []
    )

    deduped_questions, warnings, pre_errors = _deduplicate_questions(raw_questions)
    pre_errors.extend(_check_unique_ids(req_list, "requirement"))
    pre_errors.extend(_check_unique_ids(deliv_list, "deliverable"))
    pre_errors.extend(_validate_question_references(deduped_questions, req_list))

    if pre_errors:
        return BriefBuildResult(
            brief=None,
            validation=None,
            is_valid=False,
            errors=pre_errors,
            warnings=warnings,
        )

    resolved_vague_terms = (
        list(vague_terms) if vague_terms is not None else detect_vague_terms(original_request)
    )
    resolved_decisions = (
        list(unsettled_decisions)
        if unsettled_decisions is not None
        else detect_unsettled_decisions(original_request, requirements=req_list)
    )
    derived = _derive_brief_fields(
        original_request=original_request,
        requirements=req_list,
        unsettled_decisions=resolved_decisions,
        project_title=project_title,
    )

    try:
        brief = ProjectBrief(
            original_request=original_request,
            project_title=derived["project_title"],
            overview=derived["overview"],
            scope=derived["scope"],
            timeline=derived["timeline"],
            budget=derived["budget"],
            confirmed_goals=derived["confirmed_goals"],
            confirmed_deliverables=derived["confirmed_deliverables"],
            confirmed_features=derived["confirmed_features"],
            confirmed_constraints=derived["confirmed_constraints"],
            responsibilities=derived["responsibilities"],
            content_and_assets=derived["content_and_assets"],
            acceptance_criteria=derived["acceptance_criteria"],
            unresolved_fields=derived["unresolved_fields"],
            requirements=req_list,
            vague_terms=resolved_vague_terms,
            unsettled_decisions=resolved_decisions,
            deliverables=deliv_list,
            clarification_questions=deduped_questions,
        )
    except ValidationError as exc:
        schema_errors = [err["msg"] for err in exc.errors()]
        return BriefBuildResult(
            brief=None,
            validation=None,
            is_valid=False,
            errors=schema_errors,
            warnings=warnings,
        )

    validation = validate_project_brief(brief)
    return BriefBuildResult(
        brief=brief,
        validation=validation,
        is_valid=validation.is_valid,
        errors=list(validation.errors),
        warnings=warnings,
    )

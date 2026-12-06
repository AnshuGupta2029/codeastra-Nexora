"""Pydantic v2 data schemas for BriefReady.

Defines the core structured models for evidence-linked requirement analysis,
deliverables checklists, client clarification questions, Gemini structured
extraction payloads, and the editable project brief without silently inventing
unstated details.
"""

from enum import Enum
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Standard marker used across the brief when a detail is not yet confirmed.
TO_BE_CONFIRMED = "To be confirmed"


class AnalysisMode(str, Enum):
    """Processing engine used to analyze a client request."""

    GEMINI = "gemini"
    RULES_BASED = "rules_based"


class RequirementCategory(str, Enum):
    """Supported categories for requirements extracted from a client request."""

    DELIVERABLE = "deliverable"
    FEATURE = "feature"
    PAGE = "page"
    CONSTRAINT = "constraint"
    DATE = "date"
    BUDGET = "budget"
    RESPONSIBILITY = "responsibility"
    CONTENT = "content"
    GOAL = "goal"
    ACCEPTANCE_CRITERIA = "acceptance_criteria"


class RequirementStatus(str, Enum):
    """Evidence-based confirmation status for extracted items."""

    CONFIRMED = "Confirmed"
    UNCLEAR = "Unclear"
    MISSING = "Missing"


class QuestionPriority(str, Enum):
    """Priority level for follow-up questions sent to the client."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class BriefBaseModel(BaseModel):
    """Shared base model enforcing clean whitespace handling and strict fields."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )


class EvidenceReference(BriefBaseModel):
    """Links an extracted point back to a phrase in the original client request."""

    quote: str = Field(
        ...,
        min_length=1,
        description="Relevant phrase quoted from the original client request.",
    )
    source_note: str | None = Field(
        default=None,
        description="Optional context explaining how the quote relates to the item.",
    )


class ExtractedRequirement(BriefBaseModel):
    """Single requirement, constraint, or missing detail parsed from a request."""

    id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the requirement (e.g., 'REQ-001').",
    )
    category: RequirementCategory = Field(
        ...,
        description="Requirement category.",
    )
    description: str = Field(
        ...,
        min_length=1,
        description="Plain description of what was stated, unclear, or missing.",
    )
    status: RequirementStatus = Field(
        ...,
        description="Classification status: Confirmed, Unclear, or Missing.",
    )
    evidence: EvidenceReference | None = Field(
        default=None,
        description="Supporting quote from the request when available; forbidden for Missing items.",
    )
    needs_clarification: bool = Field(
        default=False,
        description="Indicates whether this item requires follow-up with the client.",
    )
    reason: str | None = Field(
        default=None,
        description="Concise explanation of why the item received this classification.",
    )
    verification_status: str | None = Field(
        default=None,
        description="Python evidence verification outcome: verified, downgraded, unverified, or not_applicable.",
    )
    verification_note: str | None = Field(
        default=None,
        description="Explanation produced by deterministic Python evidence verification.",
    )

    @model_validator(mode="after")
    def validate_status_rules(self) -> "ExtractedRequirement":
        """Prevent fabricated quotes on Missing items and keep clarification flags consistent."""
        if self.status == RequirementStatus.MISSING and self.evidence is not None:
            raise ValueError(
                "Missing requirements must not contain an evidence quote."
            )

        # Default needs_clarification automatically from status when omitted.
        if "needs_clarification" not in self.model_fields_set:
            object.__setattr__(
                self,
                "needs_clarification",
                self.status != RequirementStatus.CONFIRMED,
            )
            return self

        if (
            self.status in (RequirementStatus.UNCLEAR, RequirementStatus.MISSING)
            and not self.needs_clarification
        ):
            raise ValueError(
                "Unclear and Missing requirements must have needs_clarification=True."
            )

        if self.status == RequirementStatus.CONFIRMED and self.needs_clarification:
            raise ValueError(
                "Confirmed requirements cannot have needs_clarification=True."
            )

        return self


class VagueTerm(BriefBaseModel):
    """Ambiguous word or phrase in the client request that needs concrete definition."""

    term: str = Field(
        ...,
        min_length=1,
        description="Vague word or expression found in the request (e.g., 'modern', 'simple', 'ASAP').",
    )
    reason: str = Field(
        ...,
        min_length=1,
        description="Brief explanation of why the wording is ambiguous.",
    )
    what_needs_clarification: str | None = Field(
        default=None,
        description="Specific concrete detail that needs clarification from the client.",
    )
    suggested_question: str | None = Field(
        default=None,
        description="Client-ready question to resolve this vague expression.",
    )
    evidence: EvidenceReference | None = Field(
        default=None,
        description="Optional quote showing where the vague term appears in the request.",
    )
    related_requirement_id: str | None = Field(
        default=None,
        min_length=1,
        description="Optional ID of the extracted requirement affected by this vague term.",
    )


class UnsettledDecision(BriefBaseModel):
    """Important project decision that the client request does not resolve."""

    id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the unsettled decision (e.g., 'DEC-1').",
    )
    topic: str = Field(
        ...,
        min_length=1,
        description="Short name of the open decision (e.g., 'Content ownership').",
    )
    description: str = Field(
        ...,
        min_length=1,
        description="Explanation of what remains undecided and why it matters.",
    )
    related_requirement_id: str | None = Field(
        default=None,
        min_length=1,
        description="Optional ID of the related Missing or Unclear requirement.",
    )


class DeliverableItem(BriefBaseModel):
    """Single item in the editable project deliverables checklist."""

    id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the deliverable item (e.g., 'DEL-001').",
    )
    title: str = Field(
        ...,
        min_length=1,
        description="Short title describing the deliverable.",
    )
    status: RequirementStatus = Field(
        ...,
        description="Confirmation status of the deliverable (Confirmed, Unclear, or Missing).",
    )
    evidence: EvidenceReference | None = Field(
        default=None,
        description="Supporting quote from the request when available; forbidden if Missing.",
    )
    notes: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Confirmed details or 'To be confirmed' when unresolved.",
    )
    completed: bool = Field(
        default=False,
        description="Checklist state for tracking deliverables during review.",
    )

    @model_validator(mode="after")
    def validate_deliverable_evidence(self) -> "DeliverableItem":
        """Prevent fabricated evidence quotes on Missing deliverables."""
        if self.status == RequirementStatus.MISSING and self.evidence is not None:
            raise ValueError(
                "Missing deliverables must not contain an evidence quote."
            )
        return self


class ClarificationQuestion(BriefBaseModel):
    """Prioritised question linked to a Missing or Unclear requirement."""

    id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the question (e.g., 'Q-001').",
    )
    question: str = Field(
        ...,
        min_length=1,
        description="Clear question the user can copy and send to the client.",
    )
    priority: QuestionPriority = Field(
        default=QuestionPriority.MEDIUM,
        description="Priority level for client follow-up (High, Medium, or Low).",
    )
    target_requirement_id: str = Field(
        ...,
        min_length=1,
        description="ID of the Missing or Unclear requirement this question addresses.",
    )
    rationale: str | None = Field(
        default=None,
        description="Optional short note explaining why clarifying this point matters.",
    )


def _ensure_unique_ids(items: Iterable[object], label: str) -> None:
    """Validate that all items in a collection have unique `id` values."""
    seen: set[str] = set()
    for item in items:
        item_id = getattr(item, "id")
        if item_id in seen:
            raise ValueError(f"Duplicate {label} id found: '{item_id}'.")
        seen.add(item_id)


class ProjectBrief(BriefBaseModel):
    """Complete structured, editable project brief generated from one client request."""

    original_request: str = Field(
        ...,
        min_length=1,
        description="Original client project request text pasted by the user.",
    )
    project_title: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Project title using confirmed details, or 'To be confirmed'.",
    )
    overview: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Summary based only on confirmed details, or 'To be confirmed'.",
    )
    scope: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Confirmed scope boundaries, or 'To be confirmed'.",
    )
    timeline: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Confirmed deadline or schedule, or 'To be confirmed'.",
    )
    budget: str = Field(
        default=TO_BE_CONFIRMED,
        min_length=1,
        description="Confirmed budget or commercial constraint, or 'To be confirmed'.",
    )
    confirmed_goals: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed project goals and expected outcomes.",
    )
    confirmed_deliverables: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed deliverables and pages.",
    )
    confirmed_features: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed features and functionality.",
    )
    confirmed_constraints: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed technical or scope constraints.",
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed client or developer responsibilities.",
    )
    content_and_assets: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed content and asset details.",
    )
    acceptance_criteria: list[str] = Field(
        default_factory=list,
        description="Explicitly confirmed acceptance criteria or definition of done.",
    )
    unresolved_fields: list[str] = Field(
        default_factory=list,
        description="Areas intentionally marked 'To be confirmed' pending client input.",
    )
    requirements: list[ExtractedRequirement] = Field(
        default_factory=list,
        description="Extracted requirements classified as Confirmed, Unclear, or Missing.",
    )
    vague_terms: list[VagueTerm] = Field(
        default_factory=list,
        description="Vague words or phrases flagged in the original request.",
    )
    unsettled_decisions: list[UnsettledDecision] = Field(
        default_factory=list,
        description="Key project decisions left unresolved by the request.",
    )
    deliverables: list[DeliverableItem] = Field(
        default_factory=list,
        description="Deliverables checklist built from the request analysis.",
    )
    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list,
        description="Prioritised list of clarification questions for the client.",
    )

    @model_validator(mode="after")
    def validate_brief_references(self) -> "ProjectBrief":
        """Enforce unique IDs and valid links to Missing or Unclear requirements."""
        _ensure_unique_ids(self.requirements, "requirement")
        _ensure_unique_ids(self.unsettled_decisions, "unsettled decision")
        _ensure_unique_ids(self.deliverables, "deliverable")
        _ensure_unique_ids(self.clarification_questions, "clarification question")

        req_by_id = {req.id: req for req in self.requirements}

        for question in self.clarification_questions:
            target = req_by_id.get(question.target_requirement_id)
            if target is None:
                raise ValueError(
                    f"Clarification question '{question.id}' references unknown requirement '{question.target_requirement_id}'."
                )
            if target.status == RequirementStatus.CONFIRMED:
                raise ValueError(
                    f"Clarification question '{question.id}' cannot target Confirmed requirement '{target.id}'."
                )

        for vague_term in self.vague_terms:
            if (
                vague_term.related_requirement_id is not None
                and vague_term.related_requirement_id not in req_by_id
            ):
                raise ValueError(
                    f"Vague term '{vague_term.term}' references unknown requirement '{vague_term.related_requirement_id}'."
                )

        for decision in self.unsettled_decisions:
            if (
                decision.related_requirement_id is not None
                and decision.related_requirement_id not in req_by_id
            ):
                raise ValueError(
                    f"Unsettled decision '{decision.id}' references unknown requirement '{decision.related_requirement_id}'."
                )

        return self


# ---------------------------------------------------------------------------
# Gemini Structured Output Schemas (validated independently in Python)
# ---------------------------------------------------------------------------


class GeminiRequirementItem(BaseModel):
    """Raw requirement object returned by Gemini before Python verification."""

    model_config = ConfigDict(str_strip_whitespace=True)

    id: str = Field(..., min_length=1)
    category: RequirementCategory
    description: str = Field(..., min_length=1)
    status: RequirementStatus
    evidence_quote: str | None = Field(
        default=None,
        description="Exact verbatim substring copied from the client request; null for Missing items.",
    )
    reason: str = Field(
        ...,
        min_length=1,
        description="Why this item is Confirmed, Unclear, or Missing.",
    )


class GeminiVagueTermItem(BaseModel):
    """Raw vague-expression item returned by Gemini before Python verification."""

    model_config = ConfigDict(str_strip_whitespace=True)

    term: str = Field(..., min_length=1)
    evidence_quote: str | None = Field(default=None)
    reason: str = Field(..., min_length=1)
    what_needs_clarification: str = Field(..., min_length=1)
    suggested_question: str = Field(..., min_length=1)
    related_requirement_id: str | None = Field(default=None)


class GeminiDecisionItem(BaseModel):
    """Raw unresolved-decision item returned by Gemini."""

    model_config = ConfigDict(str_strip_whitespace=True)

    topic: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    related_requirement_id: str | None = Field(default=None)


class GeminiQuestionItem(BaseModel):
    """Raw clarification-question item returned by Gemini."""

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(..., min_length=1)
    priority: QuestionPriority = Field(default=QuestionPriority.MEDIUM)
    target_requirement_id: str = Field(..., min_length=1)
    rationale: str | None = Field(default=None)


class GeminiExtractionPayload(BaseModel):
    """Top-level structured JSON response expected from the Gemini API."""

    model_config = ConfigDict(str_strip_whitespace=True)

    project_title: str = Field(default=TO_BE_CONFIRMED)
    requirements: list[GeminiRequirementItem] = Field(default_factory=list)
    vague_terms: list[GeminiVagueTermItem] = Field(default_factory=list)
    unsettled_decisions: list[GeminiDecisionItem] = Field(default_factory=list)
    clarification_questions: list[GeminiQuestionItem] = Field(default_factory=list)

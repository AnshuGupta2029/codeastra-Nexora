"""Deterministic, rule-based unsettled decision detection for BriefReady.

Identifies unresolved choices and implicit missing decisions in a client
request, classifies them by decision category, preserves exact original
wording, avoids flagging decisions already settled in the request, and
returns structured UnsettledDecision objects.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import Sequence

from src.schemas import (
    ExtractedRequirement,
    RequirementCategory,
    RequirementStatus,
    UnsettledDecision,
)


class DecisionCategory(str, Enum):
    """Supported categories for unresolved project decisions."""

    TECHNOLOGY = "Technology"
    DESIGN = "Design"
    SCOPE = "Scope"
    TIMELINE = "Timeline"
    BUDGET = "Budget"
    CONTENT = "Content"
    PAYMENT = "Payment"
    APPROVAL = "Approval"
    OTHER = "Other"


@dataclass(frozen=True)
class UncertaintyRule:
    """Rule describing an uncertainty expression pattern."""

    label: str
    pattern: re.Pattern[str]
    requires_context: bool


@dataclass(frozen=True)
class CategoryRule:
    """Rule mapping domain keywords to a DecisionCategory and topic label."""

    category: DecisionCategory
    topic_label: str
    keywords: tuple[str, ...]
    related_requirement_categories: tuple[RequirementCategory, ...]
    keyword_patterns: tuple[re.Pattern[str], ...] = ()

    def __post_init__(self) -> None:
        if not self.keyword_patterns:
            object.__setattr__(
                self,
                "keyword_patterns",
                tuple(_compile_phrase(keyword) for keyword in self.keywords),
            )


def _compile_phrase(phrase: str) -> re.Pattern[str]:
    """Compile a case-insensitive whole-phrase regex with flexible whitespace/apostrophes."""
    tokens = phrase.strip().split()
    escaped_tokens = [
        re.escape(token).replace(r"\'", r"['’]")
        for token in tokens
    ]
    joined = r"\s+".join(escaped_tokens)
    return re.compile(rf"(?<![A-Za-z0-9_]){joined}(?![A-Za-z0-9_])", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Declarative Rules (kept separate from detection logic)
# ---------------------------------------------------------------------------

STRONG_UNCERTAINTY_RULES: tuple[UncertaintyRule, ...] = (
    UncertaintyRule("haven't decided", _compile_phrase("haven't decided"), False),
    UncertaintyRule("have not decided", _compile_phrase("have not decided"), False),
    UncertaintyRule("still deciding", _compile_phrase("still deciding"), False),
    UncertaintyRule("yet to decide", _compile_phrase("yet to decide"), False),
    UncertaintyRule("undecided", _compile_phrase("undecided"), False),
    UncertaintyRule("pending confirmation", _compile_phrase("pending confirmation"), False),
    UncertaintyRule("to be determined", _compile_phrase("to be determined"), False),
    UncertaintyRule("tbd", _compile_phrase("tbd"), False),
)

CONTEXTUAL_UNCERTAINTY_RULES: tuple[UncertaintyRule, ...] = (
    UncertaintyRule("not sure", _compile_phrase("not sure"), True),
    UncertaintyRule(
        "either/or",
        re.compile(
            r"(?<![A-Za-z0-9_])either\s+.+?\s+or\s+.+?(?![A-Za-z0-9_])",
            re.IGNORECASE,
        ),
        True,
    ),
    UncertaintyRule("could be", _compile_phrase("could be"), True),
    UncertaintyRule("maybe", _compile_phrase("maybe"), True),
    UncertaintyRule("might", _compile_phrase("might"), True),
)

OR_ALTERNATIVE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:[A-Za-z0-9_+.-]+(?:\s+[A-Za-z0-9_+.-]+){0,2})\s+or\s+(?:[A-Za-z0-9_+.-]+(?:\s+[A-Za-z0-9_+.-]+){0,2})(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

NEGATED_EITHER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:do\s+not|don't|does\s+not|doesn't|not)\s+(?:need|want|require)\s+either(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

DECISION_PHRASE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:whether|which|what|how\s+many|when|who)\b",
    re.IGNORECASE,
)

CATEGORY_RULES: tuple[CategoryRule, ...] = (
    CategoryRule(
        category=DecisionCategory.PAYMENT,
        topic_label="Payment method",
        keywords=(
            "payment method",
            "payment",
            "payments",
            "stripe",
            "paypal",
            "razorpay",
            "checkout",
            "billing",
            "subscription",
            "invoice",
            "credit card",
            "upi",
        ),
        related_requirement_categories=(
            RequirementCategory.FEATURE,
            RequirementCategory.CONSTRAINT,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.BUDGET,
        topic_label="Project budget",
        keywords=(
            "budget",
            "cost",
            "price",
            "pricing",
            "quote",
            "estimate",
            "fee",
            "rate",
            "spend",
            "funding",
        ),
        related_requirement_categories=(
            RequirementCategory.BUDGET,
            RequirementCategory.CONSTRAINT,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.TIMELINE,
        topic_label="Project timeline",
        keywords=(
            "deadline",
            "due date",
            "launch",
            "release",
            "timeline",
            "schedule",
            "delivery",
            "timeframe",
            "week",
            "weeks",
            "month",
            "months",
            "date",
        ),
        related_requirement_categories=(RequirementCategory.DATE,),
    ),
    CategoryRule(
        category=DecisionCategory.TECHNOLOGY,
        topic_label="Technical constraints",
        keywords=(
            "react",
            "vue",
            "angular",
            "next.js",
            "nextjs",
            "wordpress",
            "shopify",
            "webflow",
            "streamlit",
            "python",
            "django",
            "flask",
            "node",
            "database",
            "postgres",
            "mysql",
            "mongodb",
            "firebase",
            "aws",
            "hosting",
            "domain",
            "tech stack",
            "stack",
            "framework",
            "cms",
            "api",
            "backend",
            "frontend",
            "platform",
        ),
        related_requirement_categories=(
            RequirementCategory.CONSTRAINT,
            RequirementCategory.FEATURE,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.DESIGN,
        topic_label="Branding and design direction",
        keywords=(
            "design",
            "theme",
            "layout",
            "style",
            "color",
            "colors",
            "palette",
            "font",
            "logo",
            "branding",
            "dark mode",
            "ui",
            "ux",
            "template",
            "mockup",
            "wireframe",
        ),
        related_requirement_categories=(
            RequirementCategory.FEATURE,
            RequirementCategory.CONSTRAINT,
            RequirementCategory.DELIVERABLE,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.CONTENT,
        topic_label="Content ownership",
        keywords=(
            "content",
            "copy",
            "copywriting",
            "text",
            "images",
            "photos",
            "videos",
            "media",
            "assets",
            "articles",
            "translations",
            "language",
        ),
        related_requirement_categories=(
            RequirementCategory.CONTENT,
            RequirementCategory.RESPONSIBILITY,
            RequirementCategory.DELIVERABLE,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.APPROVAL,
        topic_label="Approval process",
        keywords=(
            "approval",
            "approve",
            "sign off",
            "sign-off",
            "review",
            "stakeholder",
            "acceptance",
        ),
        related_requirement_categories=(
            RequirementCategory.RESPONSIBILITY,
            RequirementCategory.ACCEPTANCE_CRITERIA,
        ),
    ),
    CategoryRule(
        category=DecisionCategory.SCOPE,
        topic_label="Project scope",
        keywords=(
            "page count",
            "pages",
            "page",
            "scope",
            "feature",
            "features",
            "section",
            "sections",
            "deliverable",
            "deliverables",
            "blog",
            "contact form",
            "dashboard",
            "login",
            "authentication",
            "auth",
            "search",
            "gallery",
            "booking",
            "module",
            "integration",
        ),
        related_requirement_categories=(
            RequirementCategory.DELIVERABLE,
            RequirementCategory.PAGE,
            RequirementCategory.FEATURE,
        ),
    ),
)


# ---------------------------------------------------------------------------
# Public Helper & Detection Functions
# ---------------------------------------------------------------------------

def get_decision_categories() -> tuple[DecisionCategory, ...]:
    """Return all supported decision categories."""
    return tuple(DecisionCategory)


def _normalize_whitespace(text: str) -> str:
    """Collapse internal whitespace runs into single spaces."""
    return " ".join(text.split())


def _split_segments(original_request: str) -> list[str]:
    """Split the original request into sentence/line segments preserving exact wording."""
    raw_segments = re.split(r"(?<=[.!?])\s+|\r?\n+|;\s*", original_request)
    return [segment.strip() for segment in raw_segments if segment and segment.strip()]


def _segment_has_domain_keyword(normalized_segment: str) -> bool:
    """Return True if the segment mentions any recognized project-domain keyword."""
    return _classify_category(normalized_segment)[0] != DecisionCategory.OTHER


def _classify_category(normalized_segment: str) -> tuple[DecisionCategory, str, tuple[RequirementCategory, ...]]:
    """Classify a segment into a DecisionCategory and short topic label."""
    best_rule: CategoryRule | None = None
    best_score = 0

    for rule in CATEGORY_RULES:
        hits = sum(
            1 for pattern in rule.keyword_patterns if pattern.search(normalized_segment)
        )
        if hits > best_score:
            best_score = hits
            best_rule = rule

    if best_rule is None:
        return DecisionCategory.OTHER, "Open project decision", ()

    return (
        best_rule.category,
        best_rule.topic_label,
        best_rule.related_requirement_categories,
    )


def _match_uncertainty_rule(normalized_segment: str) -> UncertaintyRule | None:
    """Return the first matching uncertainty rule when sufficient context is present."""
    for rule in STRONG_UNCERTAINTY_RULES:
        if rule.pattern.search(normalized_segment):
            return rule

    has_domain = _segment_has_domain_keyword(normalized_segment)
    has_or_alternative = bool(OR_ALTERNATIVE_PATTERN.search(normalized_segment))
    has_decision_phrase = bool(DECISION_PHRASE_PATTERN.search(normalized_segment))

    for rule in CONTEXTUAL_UNCERTAINTY_RULES:
        if not rule.pattern.search(normalized_segment):
            continue

        if rule.label == "either/or":
            if NEGATED_EITHER_PATTERN.search(normalized_segment):
                continue
            return rule

        if rule.label == "not sure":
            if has_domain or has_or_alternative or has_decision_phrase:
                return rule
            continue

        if has_or_alternative or has_domain:
            return rule

    return None


def _find_related_requirement_id(
    normalized_segment: str,
    decision_category: DecisionCategory,
    related_req_categories: tuple[RequirementCategory, ...],
    requirements: Sequence[ExtractedRequirement] | None,
) -> str | None:
    """Find a genuinely related Missing or Unclear requirement ID, if one exists."""
    if not requirements:
        return None

    segment_lower = normalized_segment.lower()
    best_id: str | None = None
    best_score = 0

    for req in requirements:
        if req.status == RequirementStatus.CONFIRMED:
            continue

        score = 0
        if req.evidence is not None:
            quote_norm = _normalize_whitespace(req.evidence.quote).lower()
            if quote_norm and (quote_norm in segment_lower or segment_lower in quote_norm):
                score += 3

        if req.category in related_req_categories:
            score += 1

        req_desc_lower = req.description.lower()
        for rule in CATEGORY_RULES:
            if rule.category != decision_category:
                continue
            for kw_pattern in rule.keyword_patterns:
                if kw_pattern.search(segment_lower) and kw_pattern.search(req_desc_lower):
                    score += 2
                    break

        if score > best_score and score >= 2:
            best_score = score
            best_id = req.id

    return best_id


def _build_decision(
    decision_index: int,
    exact_segment: str,
    category: DecisionCategory,
    topic_label: str,
    related_requirement_id: str | None,
    description_override: str | None = None,
) -> UnsettledDecision:
    """Construct an UnsettledDecision preserving exact original wording."""
    topic = (
        topic_label
        if category == DecisionCategory.OTHER
        else f"{topic_label} ({category.value})"
    )
    description = (
        description_override
        if description_override is not None
        else f'Unresolved {category.value.lower()} choice in request: "{exact_segment}"'
    )
    return UnsettledDecision(
        id=f"DEC-{decision_index}",
        topic=topic,
        description=description,
        related_requirement_id=related_requirement_id,
    )


def _find_missing_req_by_keywords(
    requirements: Sequence[ExtractedRequirement] | None,
    categories: tuple[RequirementCategory, ...],
    keywords: tuple[str, ...] = (),
) -> str | None:
    """Return a non-Confirmed requirement ID matching category/keywords."""
    if not requirements:
        return None
    for req in requirements:
        if req.status == RequirementStatus.CONFIRMED:
            continue
        if req.category in categories:
            if not keywords:
                return req.id
            desc = req.description.casefold()
            if any(kw in desc for kw in keywords):
                return req.id
    return None


def _detect_implicit_unsettled_decisions(
    original_request: str,
    requirements: Sequence[ExtractedRequirement] | None,
    already_covered_categories: set[DecisionCategory],
    start_index: int,
) -> list[UnsettledDecision]:
    """Identify core project decisions omitted by the request without flagging settled ones."""
    text = _normalize_whitespace(original_request).casefold()
    reqs = list(requirements or [])

    confirmed_text = " ".join(
        f"{r.description} {r.evidence.quote if r.evidence else ''}".casefold()
        for r in reqs
        if r.status == RequirementStatus.CONFIRMED
    )

    decisions: list[UnsettledDecision] = []
    idx = start_index

    def has_confirmed_category(cats: tuple[RequirementCategory, ...]) -> bool:
        return any(r.status == RequirementStatus.CONFIRMED and r.category in cats for r in reqs)

    # 1. Timeline decision
    if DecisionCategory.TIMELINE not in already_covered_categories:
        has_confirmed_date = has_confirmed_category((RequirementCategory.DATE,))
        if not has_confirmed_date:
            rel_id = _find_missing_req_by_keywords(reqs, (RequirementCategory.DATE,))
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.TIMELINE,
                    "Project timeline",
                    rel_id,
                    description_override="No concrete target deadline or milestone schedule is settled in the request.",
                )
            )
            idx += 1

    # 2. Budget decision
    if DecisionCategory.BUDGET not in already_covered_categories:
        has_confirmed_budget = has_confirmed_category((RequirementCategory.BUDGET,)) or (
            any(
                r.status == RequirementStatus.CONFIRMED
                and "budget" in r.description.casefold()
                for r in reqs
            )
        )
        if not has_confirmed_budget:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.BUDGET, RequirementCategory.CONSTRAINT),
                ("budget", "cost", "pricing"),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.BUDGET,
                    "Project budget",
                    rel_id,
                    description_override="No budget ceiling, currency, or commercial scope is settled in the request.",
                )
            )
            idx += 1

    # 3. Content ownership decision
    if DecisionCategory.CONTENT not in already_covered_categories:
        content_settled = (
            has_confirmed_category((RequirementCategory.CONTENT,))
            or any(
                r.status == RequirementStatus.CONFIRMED
                and r.category == RequirementCategory.RESPONSIBILITY
                and any(
                    kw in (r.description + " " + (r.evidence.quote if r.evidence else "")).casefold()
                    for kw in ("content", "copy", "photos", "images", "assets", "text", "media")
                )
                for r in reqs
            )
            or bool(
                re.search(
                    r"\b(?:client|we|i|developer|team)\s+(?:will\s+)?(?:provide|supply|write|handle)\s+(?:the\s+)?(?:content|copy|images|photos|assets)\b",
                    text,
                )
            )
        )
        if not content_settled:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.CONTENT, RequirementCategory.RESPONSIBILITY),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.CONTENT,
                    "Content ownership",
                    rel_id,
                    description_override="The request does not settle who will write copy, supply images/assets, or prepare final content.",
                )
            )
            idx += 1

    # 4. Branding and design direction
    if DecisionCategory.DESIGN not in already_covered_categories:
        design_settled = bool(
            re.search(
                r"\b(?:brand\s+guidelines|figma|wireframe|mockup|style\s+guide|existing\s+design|color\s+palette)\b",
                text + " " + confirmed_text,
            )
        )
        if not design_settled:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.CONSTRAINT,),
                ("design", "brand", "style"),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.DESIGN,
                    "Branding and design direction",
                    rel_id,
                    description_override="No concrete brand guidelines, design references, or visual layout specifications are provided.",
                )
            )
            idx += 1

    # 5. Approval process
    if DecisionCategory.APPROVAL not in already_covered_categories:
        approval_settled = bool(
            re.search(
                r"\b(?:sign[- ]?off|approv(?:e|al)|review\s+cycle|stakeholder|acceptance\s+criteria|definition\s+of\s+done)\b",
                text + " " + confirmed_text,
            )
        )
        if not approval_settled:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.ACCEPTANCE_CRITERIA, RequirementCategory.RESPONSIBILITY),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.APPROVAL,
                    "Approval process",
                    rel_id,
                    description_override="The request does not state who reviews deliverables, how revisions work, or what constitutes final sign-off.",
                )
            )
            idx += 1

    # 6. Page count / scope boundaries (only if website/app requested without explicit count or full page list)
    if DecisionCategory.SCOPE not in already_covered_categories:
        mentions_site = bool(re.search(r"\b(?:website|web\s+app|site|portal|app)\b", text))
        explicit_page_count = bool(re.search(r"\b\d+\s+pages?\b", text))
        page_reqs = [
            r
            for r in reqs
            if r.status == RequirementStatus.CONFIRMED
            and r.category in (RequirementCategory.PAGE, RequirementCategory.DELIVERABLE)
            and "page" in r.description.casefold()
        ]
        if mentions_site and not explicit_page_count and len(page_reqs) <= 1:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.PAGE, RequirementCategory.DELIVERABLE, RequirementCategory.FEATURE),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.SCOPE,
                    "Number of pages & scope boundaries",
                    rel_id,
                    description_override="The total page count and full scope of required sections are not explicitly settled.",
                )
            )
            idx += 1

    # 7. Technical constraints (hosting, stack, platform)
    if DecisionCategory.TECHNOLOGY not in already_covered_categories:
        tech_settled = bool(
            re.search(
                r"\b(?:react|next\.js|nextjs|vue|angular|wordpress|shopify|webflow|streamlit|django|flask|python|node|aws|vercel|netlify|hosted\s+on|tech\s+stack|mobile\s+and\s+desktop)\b",
                text + " " + confirmed_text,
            )
        )
        if not tech_settled:
            rel_id = _find_missing_req_by_keywords(
                reqs,
                (RequirementCategory.CONSTRAINT,),
                ("tech", "platform", "hosting", "stack"),
            )
            decisions.append(
                _build_decision(
                    idx,
                    "",
                    DecisionCategory.TECHNOLOGY,
                    "Technical constraints",
                    rel_id,
                    description_override="Preferred technology stack, hosting environment, and integration constraints are not specified.",
                )
            )
            idx += 1

    return decisions


def detect_unsettled_decisions(
    original_request: str,
    requirements: Sequence[ExtractedRequirement] | None = None,
    include_implicit: bool = True,
) -> list[UnsettledDecision]:
    """Detect unresolved project decisions in the original client request.

    Preserves exact original wording inside each explicit decision's description,
    avoids duplicate detections, and links to a Missing or Unclear requirement
    only when a genuine relationship is found.
    """
    if not original_request or not original_request.strip():
        return []

    decisions: list[UnsettledDecision] = []
    seen_segments: set[str] = set()
    covered_categories: set[DecisionCategory] = set()

    for segment in _split_segments(original_request):
        normalized = _normalize_whitespace(segment)
        dedup_key = normalized.lower()
        if dedup_key in seen_segments:
            continue

        matched_rule = _match_uncertainty_rule(normalized)
        if matched_rule is None:
            continue

        category, topic_label, related_req_categories = _classify_category(normalized)
        related_req_id = _find_related_requirement_id(
            normalized,
            category,
            related_req_categories,
            requirements,
        )

        seen_segments.add(dedup_key)
        covered_categories.add(category)
        decisions.append(
            _build_decision(
                decision_index=len(decisions) + 1,
                exact_segment=segment,
                category=category,
                topic_label=topic_label,
                related_requirement_id=related_req_id,
            )
        )

    if include_implicit:
        decisions.extend(
            _detect_implicit_unsettled_decisions(
                original_request=original_request,
                requirements=requirements,
                already_covered_categories=covered_categories,
                start_index=len(decisions) + 1,
            )
        )

    return decisions


def detect_unsettled_decisions_by_category(
    original_request: str,
    requirements: Sequence[ExtractedRequirement] | None = None,
) -> dict[DecisionCategory, list[UnsettledDecision]]:
    """Detect unsettled decisions and group them by DecisionCategory."""
    grouped: dict[DecisionCategory, list[UnsettledDecision]] = {}
    for decision in detect_unsettled_decisions(original_request, requirements=requirements):
        matched_category = DecisionCategory.OTHER
        for category in DecisionCategory:
            if decision.topic.endswith(f"({category.value})"):
                matched_category = category
                break
        grouped.setdefault(matched_category, []).append(decision)
    return grouped

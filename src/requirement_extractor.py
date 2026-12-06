"""Rules-based requirement extraction for BriefReady.

This is a transparent deterministic extractor used both as a standalone
offline mode and as an automatic fallback when the Gemini API is unavailable
or unconfigured. It only confirms requirements supported by verbatim wording
in the original client request.
"""

from __future__ import annotations

import re

from src.schemas import (
    ClarificationQuestion,
    EvidenceReference,
    ExtractedRequirement,
    QuestionPriority,
    RequirementCategory,
    RequirementStatus,
)

_MONTH = (
    "January|February|March|April|May|June|July|August|September|October|"
    "November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec"
)
_NUMBER_WORD = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
)
_NUMBER = rf"(?:\d{{1,3}}|{_NUMBER_WORD})"
_UNIT = r"(?:business\s+)?(?:days?|weeks?|months?)"

_EXPLICIT_TIME_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "date",
        re.compile(
            rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTH})\s+\d{{4}}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            rf"\b(?:{_MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b",
            re.IGNORECASE,
        ),
    ),
    ("date", re.compile(r"\b\d{4}-\d{2}-\d{2}\b")),
    ("date", re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b")),
    (
        "duration",
        re.compile(
            rf"\b(?:within|in|for|after)\s+{_NUMBER}\s+{_UNIT}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            rf"\bby\s+(?:{_MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s*\d{{4}}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            rf"\bby\s+(?:{_MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            r"\bby\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            rf"\b(?:due\s+by|no\s+later\s+than)\s+(?:{_MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s*\d{{4}}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date",
        re.compile(
            rf"\b(?:due\s+by|no\s+later\s+than)\s+\d{{1,2}}[/-]\d{{1,2}}[/-]\d{{4}}\b",
            re.IGNORECASE,
        ),
    ),
)

_VAGUE_TIME_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bas soon as possible\b",
        r"\bread[y]?\s+quickly\b",
        r"\basap\b",
        r"\bquickly\b",
        r"\bsoon\b",
        r"\burgent(?:ly)?\b",
    )
)

_DUTY_VERB = re.compile(
    r"\b(?:provid(?:e|es|ing)|suppl(?:y|ies|ying)|approv(?:e|es|ing)|"
    r"responsible\s+for|handl(?:e|es|ing)|deliver(?:s|ing)?|"
    r"send(?:s|ing)?|shar(?:e|es|ing)|will\s+write|will\s+manage)\b",
    re.IGNORECASE,
)
_DUTY_OBJECT = re.compile(
    r"\b(?:content|assets?|images?|photos?|copy|designs?|deliverables?|"
    r"materials?|logos?|text|videos?|branding|hosting|domain|deployment|"
    r"sign[- ]?off|approvals?)\b",
    re.IGNORECASE,
)

_PRIORITY_RANK = {
    QuestionPriority.HIGH: 0,
    QuestionPriority.MEDIUM: 1,
    QuestionPriority.LOW: 2,
}


def _find_quote(original_request: str, phrase: str) -> str | None:
    """Return the exact original text matching a phrase."""
    match = re.search(re.escape(phrase), original_request, re.IGNORECASE)
    return match.group(0) if match else None


def _spans_overlap(start: int, end: int, occupied: list[tuple[int, int]]) -> bool:
    return any(not (end <= occ_start or start >= occ_end) for occ_start, occ_end in occupied)


def _explicit_time_mentions(original_request: str) -> list[tuple[str, str, int, int]]:
    """Return non-overlapping explicit dates and durations in appearance order."""
    found: list[tuple[int, int, str, str]] = []
    for kind, pattern in _EXPLICIT_TIME_PATTERNS:
        for match in pattern.finditer(original_request):
            found.append((match.start(), match.end(), kind, match.group(0)))

    found.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    occupied: list[tuple[int, int]] = []
    selected: list[tuple[str, str, int, int]] = []
    seen: set[str] = set()

    for start, end, kind, text in found:
        if _spans_overlap(start, end, occupied):
            continue
        key = " ".join(text.split()).casefold()
        if key in seen:
            continue
        occupied.append((start, end))
        seen.add(key)
        selected.append((kind, text, start, end))

    selected.sort(key=lambda item: item[2])
    return selected


def _vague_time_quote(
    original_request: str,
    occupied: list[tuple[int, int]],
) -> str | None:
    """Return the first vague time phrase that does not overlap an explicit date."""
    matches: list[tuple[int, int, str]] = []
    for pattern in _VAGUE_TIME_PATTERNS:
        for match in pattern.finditer(original_request):
            if _spans_overlap(match.start(), match.end(), occupied):
                continue
            matches.append((match.start(), -(match.end() - match.start()), match.group(0)))

    if not matches:
        return None
    matches.sort()
    return matches[0][2]


def _responsibility_quotes(original_request: str) -> list[str]:
    """Return clauses that explicitly assign a content, asset, or approval duty."""
    parts = re.split(r"(?<=[.!?])\s+|\r?\n+", original_request)
    quotes: list[str] = []
    seen: set[str] = set()

    for part in parts:
        candidate = part.strip()
        if not candidate:
            continue
        if not (_DUTY_VERB.search(candidate) and _DUTY_OBJECT.search(candidate)):
            continue
        if candidate not in original_request:
            continue
        key = " ".join(candidate.split()).casefold()
        if key in seen:
            continue
        seen.add(key)
        quotes.append(candidate)

    return quotes


def _make_requirement(
    requirement_id: str,
    category: RequirementCategory,
    description: str,
    status: RequirementStatus,
    quote: str | None = None,
    reason: str | None = None,
) -> ExtractedRequirement:
    """Create a requirement with evidence only when source text exists."""
    evidence = EvidenceReference(quote=quote) if quote else None
    if reason is None:
        if status == RequirementStatus.CONFIRMED:
            reason = "Explicitly stated in the original client request."
        elif status == RequirementStatus.UNCLEAR:
            reason = "Mentioned in the request, but lacks concrete specification."
        else:
            reason = "Not stated in the original client request."

    return ExtractedRequirement(
        id=requirement_id,
        category=category,
        description=description,
        status=status,
        evidence=evidence,
        needs_clarification=status != RequirementStatus.CONFIRMED,
        reason=reason,
        verification_status="verified" if evidence is not None else "not_applicable",
        verification_note=(
            "Verified directly from deterministic extraction."
            if evidence is not None
            else "No quote expected for Missing item."
        ),
    )


def extract_requirements(original_request: str) -> list[ExtractedRequirement]:
    """Extract a conservative, evidence-backed set of requirements using text patterns."""
    if not original_request or not original_request.strip():
        return []

    requirements: list[ExtractedRequirement] = []
    seen_keys: set[tuple[str, str]] = set()
    counter = 1

    def add(
        category: RequirementCategory,
        description: str,
        status: RequirementStatus,
        phrase: str | None = None,
        quote: str | None = None,
        reason: str | None = None,
    ) -> None:
        nonlocal counter
        dedup_key = (category.value, " ".join(description.split()).casefold())
        if dedup_key in seen_keys:
            return
        resolved_quote = quote
        if resolved_quote is None and phrase:
            resolved_quote = _find_quote(original_request, phrase)
        if status == RequirementStatus.CONFIRMED and not resolved_quote:
            return
        seen_keys.add(dedup_key)
        requirements.append(
            _make_requirement(
                f"REQ-{counter:03d}",
                category,
                description,
                status,
                resolved_quote,
                reason=reason,
            )
        )
        counter += 1

    # 1. Explicit pages / sections (kept compatible as DELIVERABLE for named pages)
    page_patterns = [
        (r"\bhomepage\b", "Homepage"),
        (r"\bhome page\b", "Homepage"),
        (r"\blanding page\b", "Landing page"),
        (r"\bcontact page\b", "Contact page"),
        (r"\babout(?: us)? page\b", "About page"),
        (r"\bservices page\b", "Services page"),
        (r"\bproduct page\b", "Product page"),
        (r"\bpricing page\b", "Pricing page"),
        (r"\bfaq page\b", "FAQ page"),
        (r"\bblog page\b", "Blog page"),
        (r"\blogin page\b", "Login page"),
        (r"\bsign[- ]?up page\b", "Sign-up page"),
        (r"\bcheckout page\b", "Checkout page"),
        (r"\bportfolio page\b", "Portfolio page"),
    ]
    found_specific_pages = False
    for pattern, description in page_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            found_specific_pages = True
            add(
                RequirementCategory.DELIVERABLE,
                description,
                RequirementStatus.CONFIRMED,
                quote=match.group(0),
                reason=f"Client explicitly requested a '{match.group(0)}'.",
            )

    # Top-level deliverable artifact if no specific pages were named, or for broader product deliverables
    top_deliverable_patterns = [
        (r"\be-?commerce\s+(?:website|site|store|platform)\b", "E-commerce website"),
        (r"\bmobile\s+app(?:lication)?\b", "Mobile application"),
        (r"\bweb\s+app(?:lication)?\b", "Web application"),
        (r"\bportfolio\s+(?:website|site)\b", "Portfolio website"),
        (r"\bcompany\s+website\b", "Company website"),
        (r"\bbusiness\s+website\b", "Business website"),
        (r"\bwebsite\b", "Website"),
    ]
    for pattern, description in top_deliverable_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            if found_specific_pages and description == "Website":
                # Keep broader website scope as Unclear if only partial pages were named without total count.
                if not re.search(r"\b\d+\s+pages?\b", original_request, re.IGNORECASE):
                    add(
                        RequirementCategory.PAGE,
                        "Full list and total count of website pages are not explicitly bounded.",
                        RequirementStatus.UNCLEAR,
                        quote=match.group(0),
                        reason="A website is requested with some named items, but total page count/navigation scope is not bounded.",
                    )
            else:
                add(
                    RequirementCategory.DELIVERABLE,
                    description,
                    RequirementStatus.CONFIRMED,
                    quote=match.group(0),
                    reason=f"Client explicitly requested '{match.group(0)}'.",
                )
            break

    # 2. Features and functionality
    feature_patterns = [
        (r"\bbooking feature\b", "Booking feature"),
        (r"\bbooking system\b", "Booking system"),
        (r"\bappointment\s+(?:booking|scheduling)\b", "Appointment scheduling"),
        (r"\bsearch feature\b", "Search feature"),
        (r"\bpayment gateway\b", "Payment gateway"),
        (r"\bonline payments?\b", "Online payments"),
        (r"\bshopping cart\b", "Shopping cart"),
        (r"\buser registration\b", "User registration"),
        (r"\buser accounts?\b", "User accounts"),
        (r"\bcontact form\b", "Contact form"),
        (r"\badmin dashboard\b", "Admin dashboard"),
        (r"\banalytics dashboard\b", "Analytics dashboard"),
        (r"\bchatbot\b", "Chatbot"),
        (r"\bemail notifications?\b", "Email notifications"),
        (r"\bnewsletter sign[- ]?up\b", "Newsletter sign-up"),
        (r"\bdark mode\b", "Dark mode"),
        (r"\bmulti-?language\b", "Multi-language support"),
    ]
    for pattern, description in feature_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            add(
                RequirementCategory.FEATURE,
                description,
                RequirementStatus.CONFIRMED,
                quote=match.group(0),
                reason=f"Client explicitly requested '{match.group(0)}'.",
            )

    # 3. Goals & expected outcomes
    _GOAL_PATTERN = re.compile(
        r"\b(?:my|our|the)\s+(?:goal|objective|aim)\s+(?:is|are)\s*[:–-]?\s*([^.!?]+)",
        re.IGNORECASE,
    )
    for match in _GOAL_PATTERN.finditer(original_request):
        goal_text = " ".join(match.group(1).split())
        if goal_text:
            add(
                RequirementCategory.GOAL,
                f"Stated goal: {goal_text}",
                RequirementStatus.CONFIRMED,
                quote=match.group(0),
                reason="Client explicitly stated a business objective or goal.",
            )

    # 4. Dates & deadlines
    explicit_times = _explicit_time_mentions(original_request)
    occupied = [(start, end) for _kind, _text, start, end in explicit_times]
    for kind, quote, _start, _end in explicit_times:
        if kind == "duration":
            description = f"Stated delivery window: {quote}"
        else:
            description = f"Stated deadline: {quote}"
        add(
            RequirementCategory.DATE,
            description,
            RequirementStatus.CONFIRMED,
            quote=quote,
            reason="Client provided a specific calendar date or bounded delivery window.",
        )

    vague_quote = _vague_time_quote(original_request, occupied)
    if vague_quote:
        add(
            RequirementCategory.DATE,
            "A delivery timeline is mentioned but no exact deadline is specified.",
            RequirementStatus.UNCLEAR,
            quote=vague_quote,
            reason=f"Timeline wording '{vague_quote}' is subjective and lacks a calendar date.",
        )
    elif not explicit_times:
        add(
            RequirementCategory.DATE,
            "Project deadline and milestone schedule have not been specified.",
            RequirementStatus.MISSING,
            reason="No target launch date or delivery timeframe appears in the request.",
        )

    # 5. Technical / Design Constraints
    design_patterns = [
        r"haven't decided on the exact design",
        r"have not decided on the exact design",
        r"design is not decided",
        r"design is undecided",
        r"not sure about the design",
    ]
    for pattern in design_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            add(
                RequirementCategory.CONSTRAINT,
                "The exact design has not been decided.",
                RequirementStatus.UNCLEAR,
                quote=match.group(0),
                reason="Client explicitly stated that the design direction is still undecided.",
            )

    tech_constraint_patterns = [
        (r"\b(?:built\s+(?:with|in|using)|using|on)\s+(?:React|Next\.js|WordPress|Shopify|Webflow|Python|Django|Streamlit)\b", "Requested platform or framework"),
        (r"\b(?:mobile[- ]friendly|mobile\s+responsive|responsive\s+on\s+mobile\s+and\s+desktop)\b", "Mobile and desktop compatibility"),
        (r"\b(?:WCAG|accessible|accessibility)\b", "Accessibility compliance"),
    ]
    for pattern, label in tech_constraint_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            add(
                RequirementCategory.CONSTRAINT,
                f"{label}: {match.group(0)}",
                RequirementStatus.CONFIRMED,
                quote=match.group(0),
                reason="Client explicitly specified a platform, compatibility, or compliance constraint.",
            )

    # 6. Budget and commercial constraints
    _budget_amounts: list[str] = []
    _seen_amount_keys: set[str] = set()
    for _part in re.split(r"(?<=[.!?])\s+|\r?\n+", original_request):
        _candidate = _part.strip()
        if not _candidate or not re.search(r"\b(?:budget|cost|price|spend|cap)\b", _candidate, re.IGNORECASE):
            continue
        _amount_match = re.search(
            r"(?:rs\.?|inr|usd|eur|gbp|\$|₹|€|£)\s*[\d,]+(?:\.\d+)?(?:\s*[kKmM])?|"
            r"[\d,]+(?:\.\d+)?\s*(?:k\b|rupees|dollars?|usd|inr|eur)",
            _candidate,
            re.IGNORECASE,
        )
        if not _amount_match:
            continue
        _amount_text = " ".join(_amount_match.group(0).split())
        _key = _amount_text.casefold()
        if _key in _seen_amount_keys:
            continue
        _seen_amount_keys.add(_key)
        _budget_amounts.append(_amount_text)

    for _amount_text in _budget_amounts:
        add(
            RequirementCategory.CONSTRAINT,
            f"Project budget: {_amount_text}",
            RequirementStatus.CONFIRMED,
            quote=_amount_text,
            reason="Client explicitly stated a numerical budget figure.",
        )

    if not _budget_amounts:
        vague_budget = re.search(
            r"\b(?:low\s+budget|tight\s+budget|small\s+budget|affordable|not\s+too\s+expensive|reasonable\s+cost)\b",
            original_request,
            re.IGNORECASE,
        )
        if vague_budget:
            add(
                RequirementCategory.BUDGET,
                "Budget expectation is mentioned qualitatively without a concrete figure or currency.",
                RequirementStatus.UNCLEAR,
                quote=vague_budget.group(0),
                reason=f"'{vague_budget.group(0)}' does not provide an actionable budget ceiling.",
            )
        else:
            add(
                RequirementCategory.CONSTRAINT,
                "Project budget has not been specified.",
                RequirementStatus.MISSING,
                reason="No budget amount, range, or commercial constraint appears in the request.",
            )

    # 7. Responsibilities & Content ownership
    responsibility_quotes = _responsibility_quotes(original_request)
    if responsibility_quotes:
        for quote in responsibility_quotes:
            add(
                RequirementCategory.RESPONSIBILITY,
                f"Responsibility: {quote}",
                RequirementStatus.CONFIRMED,
                quote=quote,
                reason="Client explicitly assigned responsibility for content, assets, or approvals.",
            )
    else:
        add(
            RequirementCategory.RESPONSIBILITY,
            "Project responsibilities have not been specified.",
            RequirementStatus.MISSING,
            reason="The request does not state who supplies copy, images, branding, or final approvals.",
        )

    # 8. Acceptance criteria / Definition of Done
    acc_patterns = [
        r"\b(?:acceptance\s+criteria|definition\s+of\s+done)\s*[:–-]?\s*([^.!?\n]+)",
        r"\b(?:must\s+pass|ready\s+when|considered\s+complete\s+when)\s+([^.!?\n]+)",
    ]
    found_acceptance = False
    for pattern in acc_patterns:
        match = re.search(pattern, original_request, re.IGNORECASE)
        if match:
            found_acceptance = True
            add(
                RequirementCategory.ACCEPTANCE_CRITERIA,
                f"Acceptance criterion: {' '.join(match.group(0).split())}",
                RequirementStatus.CONFIRMED,
                quote=match.group(0),
                reason="Client explicitly specified completion or acceptance criteria.",
            )
    if not found_acceptance:
        add(
            RequirementCategory.ACCEPTANCE_CRITERIA,
            "Acceptance criteria and definition of done have not been specified.",
            RequirementStatus.MISSING,
            reason="No measurable sign-off or completion criteria were stated.",
        )

    return requirements


def _question_spec(requirement: ExtractedRequirement) -> tuple[str, QuestionPriority, str]:
    """Return question text, priority, and rationale for one open requirement."""
    description = requirement.description.casefold()

    if requirement.category == RequirementCategory.DATE:
        return (
            "What is the exact target launch date or milestone schedule for this project?",
            QuestionPriority.HIGH,
            "Impacts scheduling, sprint planning, and feasibility.",
        )
    if requirement.category == RequirementCategory.BUDGET or "budget" in description:
        return (
            "What is the approved project budget (including currency and what it must cover)?",
            QuestionPriority.HIGH,
            "Impacts architectural scope, third-party tools, and commercial feasibility.",
        )
    if requirement.category == RequirementCategory.PAGE or "page" in description:
        return (
            "Exactly which pages or sections must be included in the initial scope?",
            QuestionPriority.HIGH,
            "Defines concrete deliverables and prevents unbudgeted scope expansion.",
        )
    if "design" in description:
        return (
            "What visual design direction, brand guidelines, or reference websites should we follow?",
            QuestionPriority.MEDIUM,
            "Clarifies layout and branding expectations before UI work starts.",
        )
    if requirement.category in (RequirementCategory.RESPONSIBILITY, RequirementCategory.CONTENT):
        return (
            "Who will provide the written copy, images, brand assets, and final approvals?",
            QuestionPriority.MEDIUM,
            "Prevents delivery bottlenecks caused by unclear content ownership.",
        )
    if requirement.category == RequirementCategory.ACCEPTANCE_CRITERIA:
        return (
            "What acceptance criteria or sign-off checks define a completed project?",
            QuestionPriority.LOW,
            "Establishes an objective Definition of Done for final handover.",
        )
    if requirement.category == RequirementCategory.CONSTRAINT:
        return (
            "Can you clarify the technical, hosting, or design constraints that remain open?",
            QuestionPriority.MEDIUM,
            "A constraint was mentioned without enough detail to act on.",
        )
    return (
        f"Can you clarify this {requirement.category.value} requirement: {requirement.description}?",
        QuestionPriority.MEDIUM,
        "This point is unclear or missing from the original request.",
    )


def generate_clarification_questions(
    requirements: list[ExtractedRequirement],
) -> list[ClarificationQuestion]:
    """Generate distinct, priority-sorted questions for unclear and missing requirements."""
    drafted: list[tuple[int, ExtractedRequirement, str, QuestionPriority, str]] = []
    used_text: set[str] = set()

    for index, requirement in enumerate(requirements):
        if requirement.status == RequirementStatus.CONFIRMED:
            continue

        question, priority, rationale = _question_spec(requirement)
        normalized = " ".join(question.split()).casefold()
        if normalized in used_text:
            continue
        used_text.add(normalized)
        drafted.append((index, requirement, question, priority, rationale))

    drafted.sort(key=lambda item: (_PRIORITY_RANK[item[3]], item[0]))

    questions: list[ClarificationQuestion] = []
    for number, (_index, requirement, question, priority, rationale) in enumerate(drafted, start=1):
        questions.append(
            ClarificationQuestion(
                id=f"Q-{number:03d}",
                question=question,
                priority=priority,
                target_requirement_id=requirement.id,
                rationale=rationale,
            )
        )
    return questions

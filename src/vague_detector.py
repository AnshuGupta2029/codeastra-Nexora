"""Deterministic and contextual vague-term detection for BriefReady.

Identifies potentially ambiguous words and open-ended expressions in a client
request across six categories plus contextual heuristics, returning structured
VagueTerm objects with verbatim evidence, clarification needs, and a client-ready
follow-up question.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re

from src.schemas import EvidenceReference, VagueTerm


class VagueTermCategory(str, Enum):
    """Categories of potentially ambiguous client wording."""

    DESIGN_AND_APPEARANCE = "Design and appearance"
    USABILITY = "Usability"
    PERFORMANCE = "Performance"
    TIME = "Time"
    SCOPE = "Scope"
    QUALITY = "Quality"


@dataclass(frozen=True)
class VagueTermRule:
    """Single deterministic or contextual matching rule for a vague expression."""

    canonical_term: str
    category: VagueTermCategory
    pattern: re.Pattern[str]
    reason: str
    what_needs_clarification: str
    suggested_question: str


def _compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Compile a case-insensitive whole-word regex for a phrase.

    Allows flexible spaces or hyphens between multi-word parts while
    preventing matches inside unrelated larger words.
    """
    parts = re.split(r"[-\s]+", phrase.strip())
    joined = r"[-\s]+".join(re.escape(part) for part in parts)
    return re.compile(rf"(?<![A-Za-z0-9_]){joined}(?![A-Za-z0-9_])", re.IGNORECASE)


def _build_rules() -> tuple[VagueTermRule, ...]:
    """Build the catalog of vague-term rules grouped by category."""
    category_definitions: list[
        tuple[VagueTermCategory, str, str, str, tuple[str, ...]]
    ] = [
        (
            VagueTermCategory.DESIGN_AND_APPEARANCE,
            "Visual expectations vary widely by audience and brand.",
            "Preferred visual style, reference websites, color palette, typography, and brand guidelines.",
            "Could you share 2–3 reference sites or brand guidelines showing what visual style you expect for '{term}'?",
            (
                "modern",
                "clean",
                "sleek",
                "minimal",
                "attractive",
                "professional",
                "beautiful",
                "nice",
            ),
        ),
        (
            VagueTermCategory.USABILITY,
            "Usability depends on who is using the product and their technical comfort.",
            "Target user personas, key user flows, device support, and accessibility expectations.",
            "Who are the primary users, and which workflows or accessibility requirements define '{term}' for you?",
            ("user-friendly", "easy to use", "simple", "intuitive", "basic"),
        ),
        (
            VagueTermCategory.PERFORMANCE,
            "Performance targets are open to interpretation without measurable thresholds.",
            "Expected page-load time, concurrent traffic volume, uptime, or scalability targets.",
            "Do you have specific speed, traffic volume, or mobile performance expectations behind '{term}'?",
            ("fast", "high-performance", "responsive", "scalable", "seamless"),
        ),
        (
            VagueTermCategory.TIME,
            "Timeline wording is open-ended and cannot be scheduled into concrete milestones.",
            "Exact target launch date, intermediate review milestones, or hard external event deadlines.",
            "What exact calendar date or target week do you need the project delivered by instead of '{term}'?",
            ("as soon as possible", "ASAP", "soon", "quickly", "urgent", "urgently"),
        ),
        (
            VagueTermCategory.SCOPE,
            "Broad scope phrasing can hide unstated pages, features, or integrations.",
            "Exact list of included pages, features, third-party integrations, and explicit out-of-scope items.",
            "Could you list the exact pages and features meant by '{term}' so nothing important is assumed?",
            (
                "complete",
                "everything",
                "all features",
                "full functionality",
                "standard",
                "flexible",
            ),
        ),
        (
            VagueTermCategory.QUALITY,
            "Quality and commercial expectations vary significantly without measurable criteria.",
            "Concrete acceptance criteria, browser/device testing targets, or budget range.",
            "What specific acceptance criteria or budget range would make the result '{term}' for your team?",
            (
                "high-quality",
                "robust",
                "best",
                "excellent",
                "perfect",
                "good",
                "reasonable",
                "affordable",
                "inexpensive",
            ),
        ),
    ]

    rules: list[VagueTermRule] = []
    for (
        category,
        reason,
        what_needs_clarification,
        suggested_question,
        phrases,
    ) in category_definitions:
        for phrase in phrases:
            rules.append(
                VagueTermRule(
                    canonical_term=phrase,
                    category=category,
                    pattern=_compile_phrase_pattern(phrase),
                    reason=reason,
                    what_needs_clarification=what_needs_clarification,
                    suggested_question=suggested_question,
                )
            )

    # Contextual open-ended expressions (not simple single-word adjectives).
    contextual_rules: tuple[VagueTermRule, ...] = (
        VagueTermRule(
            canonical_term="open-ended list (etc. / and more)",
            category=VagueTermCategory.SCOPE,
            pattern=re.compile(
                r"(?<![A-Za-z0-9_])(?:etc\.?|and\s+more|and\s+so\s+on|and\s+similar)(?![A-Za-z0-9_])",
                re.IGNORECASE,
            ),
            reason="Open-ended list markers leave the full set of required items undefined.",
            what_needs_clarification="Complete enumeration of every item intended beyond the examples listed.",
            suggested_question="Where you wrote '{term}', what specific remaining items need to be included in scope?",
        ),
        VagueTermRule(
            canonical_term="unbounded quantity",
            category=VagueTermCategory.SCOPE,
            pattern=re.compile(
                r"\b(?:a\s+few|several|some|various|multiple|a\s+couple\s+of)\s+"
                r"(?:pages?|sections?|features?|screens?|modules?|revisions?|weeks?|days?|months?)\b",
                re.IGNORECASE,
            ),
            reason="Approximate quantities leave scope size or timeline open to different interpretations.",
            what_needs_clarification="Exact count or bounded range for the referenced pages, features, or timeframe.",
            suggested_question="Could you confirm an exact count or target number instead of '{term}'?",
        ),
        VagueTermRule(
            canonical_term="open comparison (something like)",
            category=VagueTermCategory.DESIGN_AND_APPEARANCE,
            pattern=re.compile(
                r"\b(?:something\s+like|similar\s+to|kind\s+of\s+like)\s+[^.!?\n,;]{2,45}",
                re.IGNORECASE,
            ),
            reason="Comparing loosely to another product does not specify which features or design traits to copy.",
            what_needs_clarification="Which exact capabilities, layout elements, or workflows from the reference are required.",
            suggested_question="Regarding '{term}', which specific features or design elements do you want included?",
        ),
        VagueTermRule(
            canonical_term="approximate cost/budget",
            category=VagueTermCategory.QUALITY,
            pattern=re.compile(
                r"\b(?:not\s+too\s+expensive|low\s+budget|tight\s+budget|small\s+budget|around\s+(?:\$|rs\.?|inr|usd)?\s*\d[\d,]*)\b",
                re.IGNORECASE,
            ),
            reason="Approximate or qualitative budget wording leaves commercial constraints unclear.",
            what_needs_clarification="Approved budget ceiling, currency, and payment structure.",
            suggested_question="Could you confirm a concrete budget range or maximum cap instead of '{term}'?",
        ),
    )
    rules.extend(contextual_rules)

    # Match longer phrases before shorter ones if spans could overlap.
    rules.sort(key=lambda rule: len(rule.canonical_term), reverse=True)
    return tuple(rules)


VAGUE_TERM_RULES: tuple[VagueTermRule, ...] = _build_rules()


def get_vague_term_categories() -> dict[VagueTermCategory, tuple[str, ...]]:
    """Return all supported vague-term categories mapped to their canonical phrases."""
    grouped: dict[VagueTermCategory, list[str]] = {
        category: [] for category in VagueTermCategory
    }
    for rule in VAGUE_TERM_RULES:
        grouped[rule.category].append(rule.canonical_term)
    return {category: tuple(terms) for category, terms in grouped.items()}


def _find_vague_matches(
    original_request: str,
) -> list[tuple[VagueTermRule, int, str, int]]:
    """Find deduplicated, non-overlapping vague-term matches in appearance order.

    Returns tuples of `(rule, first_start_index, first_exact_text, occurrence_count)`.
    """
    if not original_request or not original_request.strip():
        return []

    raw_matches: list[tuple[int, int, VagueTermRule, str]] = []
    for rule in VAGUE_TERM_RULES:
        for match in rule.pattern.finditer(original_request):
            raw_matches.append((match.start(), match.end(), rule, match.group(0)))

    # Order by start position, preferring longer spans when starting at the same index.
    raw_matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    occupied_spans: list[tuple[int, int]] = []
    grouped_by_key: dict[str, tuple[VagueTermRule, int, str, int]] = {}

    for start, end, rule, exact_text in raw_matches:
        overlaps_existing = any(
            not (end <= occ_start or start >= occ_end)
            for occ_start, occ_end in occupied_spans
        )
        if overlaps_existing:
            continue

        occupied_spans.append((start, end))
        dedup_key = f"{rule.canonical_term.lower()}::{exact_text.lower()}" if rule.canonical_term.startswith(("open-ended", "unbounded", "open comparison", "approximate")) else rule.canonical_term.lower()

        if dedup_key not in grouped_by_key:
            grouped_by_key[dedup_key] = (rule, start, exact_text, 1)
        else:
            existing_rule, first_start, first_text, count = grouped_by_key[dedup_key]
            grouped_by_key[dedup_key] = (
                existing_rule,
                first_start,
                first_text,
                count + 1,
            )

    results = list(grouped_by_key.values())
    results.sort(key=lambda item: item[1])
    return results


def _build_vague_term(
    rule: VagueTermRule,
    exact_text: str,
    occurrence_count: int,
) -> VagueTerm:
    """Construct a VagueTerm model preserving the exact matched phrase."""
    source_note = f"Category: {rule.category.value}"
    if occurrence_count > 1:
        source_note = f"{source_note} (appeared {occurrence_count} times)"

    return VagueTerm(
        term=exact_text,
        reason=rule.reason,
        what_needs_clarification=rule.what_needs_clarification,
        suggested_question=rule.suggested_question.format(term=exact_text),
        evidence=EvidenceReference(
            quote=exact_text,
            source_note=source_note,
        ),
    )


def detect_vague_terms(original_request: str) -> list[VagueTerm]:
    """Detect vague or ambiguous terms in the original client request.

    Preserves exact original wording and capitalization, avoids duplicate
    entries for repeated phrases, and returns structured VagueTerm objects
    ordered by first appearance.
    """
    return [
        _build_vague_term(rule, exact_text, count)
        for rule, _start, exact_text, count in _find_vague_matches(original_request)
    ]


def detect_vague_terms_by_category(
    original_request: str,
) -> dict[VagueTermCategory, list[VagueTerm]]:
    """Detect vague terms and group them under their VagueTermCategory."""
    grouped: dict[VagueTermCategory, list[VagueTerm]] = {}
    for rule, _start, exact_text, count in _find_vague_matches(original_request):
        grouped.setdefault(rule.category, []).append(
            _build_vague_term(rule, exact_text, count)
        )
    return grouped

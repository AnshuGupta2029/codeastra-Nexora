"""Visual traceability helpers for highlighting evidence and vague phrases in source text."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class HighlightSpan:
    """Non-overlapping highlight span inside the original client request."""

    start: int
    end: int
    kind: str  # "confirmed" | "unclear" | "vague"
    label: str


def _find_best_span(original_request: str, quote: str) -> tuple[int, int] | None:
    """Locate the first span in `original_request` matching `quote` safely."""
    if not original_request or not quote or not quote.strip():
        return None

    idx = original_request.find(quote)
    if idx != -1:
        return idx, idx + len(quote)

    # Case-insensitive fallback
    idx_ci = original_request.casefold().find(quote.casefold())
    if idx_ci != -1:
        return idx_ci, idx_ci + len(quote)

    # Flexible whitespace regex fallback
    tokens = [re.escape(tok) for tok in quote.split()]
    if tokens:
        pattern = re.compile(r"\s+".join(tokens), re.IGNORECASE)
        match = pattern.search(original_request)
        if match:
            return match.start(), match.end()

    return None


def collect_traceability_spans(
    original_request: str,
    requirements: list[dict[str, Any]],
    vague_terms: list[dict[str, Any]],
) -> list[HighlightSpan]:
    """Collect non-overlapping highlight spans ordered by appearance in original text."""
    candidates: list[HighlightSpan] = []

    # Prioritize explicit vague phrases (short, sharp) and requirement evidence quotes.
    for term in vague_terms:
        ev = term.get("evidence") or {}
        quote = (ev.get("quote") if isinstance(ev, dict) else None) or term.get("term")
        if not quote:
            continue
        span = _find_best_span(original_request, quote)
        if span is not None:
            candidates.append(
                HighlightSpan(
                    start=span[0],
                    end=span[1],
                    kind="vague",
                    label=f"Vague wording: {term.get('term')}",
                )
            )

    for req in requirements:
        status = req.get("status")
        if status not in ("Confirmed", "Unclear"):
            continue
        ev = req.get("evidence") or {}
        quote = ev.get("quote") if isinstance(ev, dict) else None
        if not quote:
            continue
        span = _find_best_span(original_request, quote)
        if span is not None:
            kind = "confirmed" if status == "Confirmed" else "unclear"
            candidates.append(
                HighlightSpan(
                    start=span[0],
                    end=span[1],
                    kind=kind,
                    label=f"{req.get('id')} ({status}): {req.get('description')}",
                )
            )

    # Sort by start offset, preferring shorter specific highlights (e.g. vague phrases)
    # when two spans start together, or earlier spans first.
    priority = {"vague": 0, "confirmed": 1, "unclear": 2}
    candidates.sort(key=lambda s: (s.start, priority.get(s.kind, 3), s.end - s.start))

    selected: list[HighlightSpan] = []
    cursor = 0
    for span in candidates:
        if span.start < cursor:
            continue
        selected.append(span)
        cursor = span.end
    return selected


def build_highlighted_request_html(
    original_request: str,
    requirements: list[dict[str, Any]],
    vague_terms: list[dict[str, Any]],
) -> str:
    """Return HTML markup of `original_request` with verified evidence & vague spans highlighted."""
    if not original_request:
        return ""

    spans = collect_traceability_spans(original_request, requirements, vague_terms)
    if not spans:
        return html.escape(original_request)

    parts: list[str] = []
    pos = 0
    css_map = {
        "confirmed": "br-hl-confirmed",
        "unclear": "br-hl-unclear",
        "vague": "br-hl-vague",
    }
    tag_map = {
        "confirmed": "Confirmed",
        "unclear": "Unclear",
        "vague": "Vague",
    }

    for span in spans:
        if span.start > pos:
            parts.append(html.escape(original_request[pos:span.start]))
        matched_text = html.escape(original_request[span.start:span.end])
        cls = css_map.get(span.kind, "br-hl-confirmed")
        title = html.escape(span.label)
        badge = tag_map.get(span.kind, "")
        parts.append(
            f'<mark class="{cls}" title="{title}">'
            f'{matched_text}'
            f'<span class="br-hl-tag">{badge}</span>'
            f"</mark>"
        )
        pos = span.end

    if pos < len(original_request):
        parts.append(html.escape(original_request[pos:]))

    return "".join(parts)

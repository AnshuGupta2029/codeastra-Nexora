# BriefReady — Round 3 Roadmap

## 1. Continuing the Three Named Improvements
1. **Deterministic Evidence Verification (v2)**:
   - Support multi-span discontinuous evidence citations when a single requirement is supported by two separate sentences in a long email thread.
   - Add fuzzy span alignment offsets so clicking a requirement scrolls directly to and pulses the exact sentence in the side-by-side pane.
2. **Visual Requirement Traceability (v2)**:
   - Interactive bidirectional click-to-highlight linking between each requirement card on the right and its highlighted span on the left.
   - Support comparing original request vs. revised client follow-up replies (thread diffing).
3. **Reliable Hybrid Analysis (v2)**:
   - Expand domain-specific rules-based extraction patterns (e.g., mobile apps, SaaS dashboards, data pipelines, compliance constraints) so fallback parity with Gemini continues to improve.
   - Add automated latency and verification-precision benchmarks across a curated evaluation corpus of anonymized real-world briefs.

## 2. Further Reliability & Quality Work
- End-to-end Playwright browser regression suite covering viewport responsiveness (desktop, tablet, mobile) and clipboard/download interactions.
- Configurable custom vague-term dictionaries per agency or team type.
- Strict schema-level audit logs (anonymized counts only, zero client PII) for monitoring fallback rates in production.

## 3. Product-Completeness & Usability Goals
- Multi-turn **Client Reply Merger**: paste the client's answers to clarification questions and automatically promote newly answered `Unclear`/`Missing` items to verified `Confirmed` status.
- Export to **Markdown (.md)** and styled **DOCX** alongside plain-text and PDF.
- Optional client-ready email templates (concise vs. formal tone) for sending clarification questions.

## 4. Deferred Post-MVP Features (Only After Core Polish)
- Optional local project workspace export/import (`.briefready.json` file owned by the user, keeping zero server-side storage).
- Optional opt-in integrations (Jira, Linear, Trello, Notion) for exporting confirmed deliverables checklists.

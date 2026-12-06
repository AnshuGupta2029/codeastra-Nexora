# BriefReady — System Architecture

## 1. Overview
BriefReady is a session-only Streamlit web application built in Python with Pydantic v2 schema validation and hybrid AI/deterministic requirement extraction. Its core architectural principle is **evidence-linked requirement analysis with no silent assumptions**: AI output is never trusted directly and must pass independent Python verification against the original client request.

## 2. High-Level Data Flow

```text
User pastes client request (ui/create_brief_page.py)
        │
        ▼
Input validation (non-empty, <= 15,000 chars) & mode routing (src/analyzer.py)
        │
        ├──[Gemini API key configured & Auto mode]──► Google Gemini API (src/gemini_client.py)
        │                                             Structured JSON -> GeminiExtractionPayload
        │                                                       │
        │                                       [Timeout / 429 / Invalid JSON / No Key]
        │                                                       │ (Automatic Fallback)
        └──[Rules-Based mode or Fallback]───────────────────────▼
                                                  Rules-Based Extractor (src/requirement_extractor.py)
        │                                                       │
        └───────────────────────┬───────────────────────────────┘
                                ▼
        Deterministic Python Evidence Verification (src/validator.py)
        - Checks exact, whitespace, case, and punctuation-normalized matches
        - Rejects fabricated or unverified quotes
        - Downgrades unsupported Confirmed claims -> Unclear (needs_clarification=True)
                                │
                                ▼
        Deterministic Ambiguity & Decision Augmentation
        - Vague expressions (src/vague_detector.py)
        - Unsettled project decisions (src/decision_detector.py)
                                │
                                ▼
        Brief Assembly & Strict Validation (src/brief_builder.py, src/schemas.py)
        - Populates confirmed sections strictly from verified Confirmed items
        - Marks unresolved fields as "To be confirmed"
                                │
                                ▼
        Interactive Workspace & Export (ui/analysis_view.py, src/traceability.py, src/brief_export.py)
        - Side-by-side highlighted traceability
        - Editable brief, deliverables checklist, and prioritized questions
        - Plain-text copy & PDF export
```

## 3. Module Responsibilities

| Module | Responsibility |
|---|---|
| `app.py` | Streamlit application shell, page routing (`Overview`, `Create Brief`, `Analysis Results`), and layout setup. |
| `src/config.py` | Environment and `st.secrets` configuration (`GEMINI_API_KEY`, `GEMINI_MODEL`), limits, and timeouts without logging secrets. |
| `src/schemas.py` | Pydantic v2 domain models (`ProjectBrief`, `ExtractedRequirement`, `VagueTerm`, `UnsettledDecision`, `DeliverableItem`, `ClarificationQuestion`) and `GeminiExtractionPayload`. |
| `src/gemini_client.py` | Official `google-genai` SDK integration with structured JSON schema, `<CLIENT_REQUEST>` prompt-injection delimiters, bounded retries, and safe error classification. |
| `src/requirement_extractor.py` | Offline deterministic rules-based extractor and priority-ranked question generator. |
| `src/vague_detector.py` | Deterministic and contextual detection of subjective/open-ended wording with clarification prompts. |
| `src/decision_detector.py` | Explicit uncertainty and implicit unresolved-decision detection (avoiding false positives on settled items). |
| `src/validator.py` | Independent Python evidence verification (`verify_evidence_reference`, `verify_and_sanitize_requirements`, `validate_project_brief`). |
| `src/brief_builder.py` | Orchestrates requirement deduplication, deliverable checklist creation, `"To be confirmed"` enforcement, and brief validation. |
| `src/analyzer.py` | Hybrid pipeline coordinating Gemini extraction, fallback, verification, and mode disclosure (`AnalysisOutcome`). |
| `src/traceability.py` | Non-overlapping HTML span highlighting (`Confirmed`, `Unclear`, `Vague`) with XSS escaping. |
| `src/brief_export.py` | Pure formatters for clarification questions, editable brief, deliverables checklist, combined text, and PDF bytes (`fpdf2`). |
| `ui/state.py` | Session-state lifecycle separating immutable analysis results from editable user fields. |
| `ui/styles.py`, `ui/components.py` | Modern Classic editorial design tokens, accessible badges, and navigation masthead. |
| `ui/overview_page.py`, `ui/create_brief_page.py`, `ui/analysis_view.py` | Multi-page workspace UI. |

## 4. Key Technical Decisions
1. **Separate Gemini Extraction Schema from Final Domain Schema**: `GeminiExtractionPayload` accepts raw AI output without raising before Python can inspect and downgrade invalid claims; `ProjectBrief` enforces strict invariants afterwards.
2. **Session-Only Processing**: Avoids databases and authentication per the Round 1 MVP scope while preventing stale data leaks across requests via `seed_brief_edits(..., reset=True)`.
3. **Hybrid Reliability**: Combining Gemini NLP parsing with deterministic Python verification and rules-based fallback guarantees the application works both online with an API key and offline/rate-limited during judging.

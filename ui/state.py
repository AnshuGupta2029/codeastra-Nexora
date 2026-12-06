"""Session-state initialization and analysis actions for BriefReady."""

from __future__ import annotations

import streamlit as st

from src.analyzer import ModePreference, analyze_client_request
from src.config import DEFAULT_GEMINI_MODEL, MAX_REQUEST_LENGTH, get_configured_model
from src.schemas import TO_BE_CONFIRMED, AnalysisMode

PAGE_OVERVIEW = "Overview"
PAGE_CREATE_BRIEF = "Create Brief"
PAGE_ANALYSIS_RESULTS = "Analysis Results"
VALID_PAGES = (PAGE_OVERVIEW, PAGE_CREATE_BRIEF, PAGE_ANALYSIS_RESULTS)

SAMPLE_REQUESTS: dict[str, str] = {
    "Vague Request (Classic Ambiguous)": (
        "Build a modern website for my business. I need a homepage, contact page and "
        "booking feature. It should be ready quickly, but we haven't decided on the "
        "exact design yet."
    ),
    "Detailed Client Email (Explicit Scope & Dates)": (
        "Hi team, we need a 5-page portfolio and consultation website built in React by "
        "December 20, 2026. Required pages: Homepage, About page, Services page, "
        "Portfolio page, and Contact page with a contact form and appointment scheduling. "
        "Our goal is to increase online bookings by 30%. Budget is $4,500. "
        "Our marketing lead will provide all copy, logo, and photos by December 5, 2026. "
        "Acceptance criteria: responsive on mobile and desktop and passes WCAG accessibility checks."
    ),
    "Mixed Chat Message (Open Choices & Budget)": (
        "Hey! Can you build a simple, clean e-commerce website for our boutique? "
        "We need a product page, shopping cart, payment gateway, etc. "
        "Need it ASAP on a low budget, maybe Shopify or custom—not sure yet."
    ),
}

SAMPLE_REQUEST_TEXT = SAMPLE_REQUESTS["Vague Request (Classic Ambiguous)"]

KEY_CURRENT_PAGE = "current_page"
KEY_REQUEST_DRAFT = "request_draft"
KEY_SAVED_DRAFT = "saved_request_draft"
KEY_CAPTURED_REQUEST = "captured_request"
KEY_CAPTURE_FEEDBACK = "capture_feedback"
KEY_ANALYSIS = "analysis_result"
KEY_MODE_PREFERENCE = "analysis_mode_preference"
KEY_SELECTED_MODEL = "selected_gemini_model"
KEY_SAMPLE_CHOICE = "selected_sample_choice"
KEY_SAVED_EDITS = "saved_brief_edits"

EDIT_PREFIX = "brief_edit_"
KEY_EDIT_TITLE = f"{EDIT_PREFIX}project_title"
KEY_EDIT_OVERVIEW = f"{EDIT_PREFIX}overview"
KEY_EDIT_SCOPE = f"{EDIT_PREFIX}scope"
KEY_EDIT_TIMELINE = f"{EDIT_PREFIX}timeline"
KEY_EDIT_BUDGET = f"{EDIT_PREFIX}budget"
KEY_EDIT_RESPONSIBILITIES = f"{EDIT_PREFIX}responsibilities"
KEY_EDIT_CONTENT_ASSETS = f"{EDIT_PREFIX}content_and_assets"
KEY_EDIT_ACCEPTANCE = f"{EDIT_PREFIX}acceptance_criteria"


def deliverable_notes_key(deliverable_id: str) -> str:
    """Session key for one deliverable's editable notes."""
    return f"{EDIT_PREFIX}notes_{deliverable_id}"


def deliverable_done_key(deliverable_id: str) -> str:
    """Session key for one deliverable's completion checkbox."""
    return f"{EDIT_PREFIX}done_{deliverable_id}"


def question_text_key(question_id: str) -> str:
    """Session key for one clarification question's editable text."""
    return f"{EDIT_PREFIX}question_{question_id}"


def init_session_state() -> None:
    """Ensure all required BriefReady session-state keys exist with safe defaults."""
    if KEY_CURRENT_PAGE not in st.session_state or st.session_state[KEY_CURRENT_PAGE] not in VALID_PAGES:
        st.session_state[KEY_CURRENT_PAGE] = PAGE_OVERVIEW

    if KEY_SAVED_DRAFT not in st.session_state:
        st.session_state[KEY_SAVED_DRAFT] = ""

    if KEY_REQUEST_DRAFT not in st.session_state:
        st.session_state[KEY_REQUEST_DRAFT] = st.session_state[KEY_SAVED_DRAFT]

    if KEY_CAPTURED_REQUEST not in st.session_state:
        st.session_state[KEY_CAPTURED_REQUEST] = ""

    if KEY_CAPTURE_FEEDBACK not in st.session_state:
        st.session_state[KEY_CAPTURE_FEEDBACK] = None

    if KEY_ANALYSIS not in st.session_state:
        st.session_state[KEY_ANALYSIS] = None

    if KEY_MODE_PREFERENCE not in st.session_state:
        st.session_state[KEY_MODE_PREFERENCE] = "auto"

    if KEY_SELECTED_MODEL not in st.session_state:
        st.session_state[KEY_SELECTED_MODEL] = get_configured_model() or DEFAULT_GEMINI_MODEL

    if KEY_SAMPLE_CHOICE not in st.session_state:
        st.session_state[KEY_SAMPLE_CHOICE] = list(SAMPLE_REQUESTS.keys())[0]

    if KEY_SAVED_EDITS not in st.session_state:
        st.session_state[KEY_SAVED_EDITS] = {}


def sync_request_draft() -> None:
    """Mirror the text_area widget value into the persistent non-widget shadow key."""
    st.session_state[KEY_SAVED_DRAFT] = st.session_state.get(KEY_REQUEST_DRAFT, "")


def restore_request_draft() -> None:
    """Restore the text_area widget key from the shadow draft when returning to Create Brief."""
    saved_draft = st.session_state.get(KEY_SAVED_DRAFT, "")
    if st.session_state.get(KEY_REQUEST_DRAFT) != saved_draft:
        st.session_state[KEY_REQUEST_DRAFT] = saved_draft


def sync_brief_edits_to_shadow() -> None:
    """Snapshot all active brief/checklist/question widget values into persistent shadow state."""
    shadow: dict[str, object] = dict(st.session_state.get(KEY_SAVED_EDITS) or {})
    for key in list(st.session_state.keys()):
        if str(key).startswith(EDIT_PREFIX):
            shadow[str(key)] = st.session_state[key]
    st.session_state[KEY_SAVED_EDITS] = shadow


def navigate_to(page: str) -> None:
    """Switch the active workspace page safely while preserving edits and drafts."""
    if page in VALID_PAGES:
        sync_brief_edits_to_shadow()
        st.session_state[KEY_CURRENT_PAGE] = page
        if page == PAGE_CREATE_BRIEF:
            restore_request_draft()


def load_sample_request(sample_name: str | None = None) -> None:
    """Populate both the widget draft and shadow state with a chosen sample request."""
    key = sample_name or st.session_state.get(KEY_SAMPLE_CHOICE) or list(SAMPLE_REQUESTS.keys())[0]
    text = SAMPLE_REQUESTS.get(key, SAMPLE_REQUEST_TEXT)
    st.session_state[KEY_SAVED_DRAFT] = text
    st.session_state[KEY_REQUEST_DRAFT] = text
    st.session_state[KEY_CAPTURE_FEEDBACK] = None


def _drop_edit_keys() -> None:
    """Remove editable brief fields and shadow edits so a new analysis starts clean."""
    for key in list(st.session_state.keys()):
        if str(key).startswith(EDIT_PREFIX):
            del st.session_state[key]
    st.session_state[KEY_SAVED_EDITS] = {}


def seed_brief_edits(brief: dict, *, reset: bool) -> None:
    """Initialize or restore editable brief, checklist, and question fields."""
    if reset:
        _drop_edit_keys()

    shadow: dict[str, object] = dict(st.session_state.get(KEY_SAVED_EDITS) or {})

    defaults: dict[str, object] = {
        KEY_EDIT_TITLE: brief.get("project_title") or TO_BE_CONFIRMED,
        KEY_EDIT_OVERVIEW: brief.get("overview") or TO_BE_CONFIRMED,
        KEY_EDIT_SCOPE: brief.get("scope") or TO_BE_CONFIRMED,
        KEY_EDIT_TIMELINE: brief.get("timeline") or TO_BE_CONFIRMED,
        KEY_EDIT_BUDGET: brief.get("budget") or TO_BE_CONFIRMED,
        KEY_EDIT_RESPONSIBILITIES: (
            "\n".join(brief.get("responsibilities") or []) or TO_BE_CONFIRMED
        ),
        KEY_EDIT_CONTENT_ASSETS: (
            "\n".join(brief.get("content_and_assets") or []) or TO_BE_CONFIRMED
        ),
        KEY_EDIT_ACCEPTANCE: (
            "\n".join(brief.get("acceptance_criteria") or []) or TO_BE_CONFIRMED
        ),
    }

    for item in brief.get("deliverables") or []:
        defaults[deliverable_notes_key(item["id"])] = item.get("notes") or TO_BE_CONFIRMED
        defaults[deliverable_done_key(item["id"])] = bool(item.get("completed", False))

    for question in brief.get("clarification_questions") or []:
        defaults[question_text_key(question["id"])] = question.get("question") or ""

    for key, default_val in defaults.items():
        if reset:
            st.session_state[key] = default_val
            shadow[key] = default_val
        elif key not in st.session_state:
            restored = shadow.get(key, default_val)
            st.session_state[key] = restored
            shadow[key] = restored
        else:
            shadow[key] = st.session_state[key]

    st.session_state[KEY_SAVED_EDITS] = shadow


def clear_request_state() -> None:
    """Clear the draft, analysis, edits, and feedback for this browser session."""
    st.session_state[KEY_SAVED_DRAFT] = ""
    st.session_state[KEY_REQUEST_DRAFT] = ""
    st.session_state[KEY_CAPTURED_REQUEST] = ""
    st.session_state[KEY_CAPTURE_FEEDBACK] = None
    st.session_state[KEY_ANALYSIS] = None
    _drop_edit_keys()


def clear_for_another_request() -> None:
    """Clear the workspace and return to Create Brief to paste the next request."""
    clear_request_state()
    st.session_state[KEY_CURRENT_PAGE] = PAGE_CREATE_BRIEF
    st.session_state[KEY_CAPTURE_FEEDBACK] = {
        "type": "info",
        "message": "Session cleared. Paste another client request to analyze.",
    }


def analyze_request(*, navigate_on_success: bool = True) -> None:
    """Run hybrid Gemini / rules-based analysis and store validated brief in session state."""
    raw_text = st.session_state.get(
        KEY_REQUEST_DRAFT,
        st.session_state.get(KEY_SAVED_DRAFT, ""),
    )
    if not isinstance(raw_text, str) or not raw_text.strip():
        st.session_state[KEY_CAPTURE_FEEDBACK] = {
            "type": "error",
            "message": (
                "Please paste a client project request before analyzing. "
                "Empty or whitespace-only input cannot be analyzed."
            ),
        }
        return

    captured = raw_text.strip()
    if len(captured) > MAX_REQUEST_LENGTH:
        st.session_state[KEY_CAPTURE_FEEDBACK] = {
            "type": "error",
            "message": (
                f"Request is {len(captured):,} characters long, which exceeds the "
                f"{MAX_REQUEST_LENGTH:,}-character limit. Please shorten the pasted message."
            ),
        }
        return

    st.session_state[KEY_SAVED_DRAFT] = raw_text
    st.session_state[KEY_CAPTURED_REQUEST] = captured

    pref: ModePreference = st.session_state.get(KEY_MODE_PREFERENCE, "auto")
    if pref not in ("auto", "gemini", "rules_based"):
        pref = "auto"
    selected_model = st.session_state.get(KEY_SELECTED_MODEL) or DEFAULT_GEMINI_MODEL

    outcome = analyze_client_request(
        captured,
        mode_preference=pref,
        model_name=selected_model,
    )
    result = outcome.build_result
    brief_data = result.brief.model_dump(mode="json") if result.brief is not None else None

    st.session_state[KEY_ANALYSIS] = {
        "original_request": captured,
        "is_valid": result.is_valid,
        "mode": outcome.mode.value,
        "model_used": outcome.model_used,
        "fallback_used": outcome.fallback_used,
        "fallback_reason": outcome.fallback_reason,
        "verification_warnings": list(outcome.verification_warnings),
        "errors": list(result.errors),
        "warnings": list(result.warnings),
        "brief": brief_data,
    }

    if brief_data is not None:
        seed_brief_edits(brief_data, reset=True)
    else:
        _drop_edit_keys()

    if brief_data is None:
        detail = " ".join(result.errors) or "The brief could not be built."
        st.session_state[KEY_CAPTURE_FEEDBACK] = {
            "type": "error",
            "message": f"Analysis could not build a brief. {detail}",
        }
        return

    mode_label = (
        f"Gemini AI ({outcome.model_used})"
        if outcome.mode == AnalysisMode.GEMINI
        else ("Rules-based fallback" if outcome.fallback_used else "Rules-based analysis")
    )

    if result.is_valid:
        st.session_state[KEY_CAPTURE_FEEDBACK] = {
            "type": "success",
            "message": (
                f"{mode_label} complete. "
                f"{len(brief_data['requirements'])} requirements, "
                f"{len(brief_data['clarification_questions'])} questions, "
                f"{len(brief_data['deliverables'])} deliverables."
            ),
        }
        if navigate_on_success:
            st.session_state[KEY_CURRENT_PAGE] = PAGE_ANALYSIS_RESULTS
        return

    st.session_state[KEY_CAPTURE_FEEDBACK] = {
        "type": "error",
        "message": (
            f"{mode_label} finished, but the brief did not pass validation. "
            "Review the errors before treating it as ready to send."
        ),
    }
    if navigate_on_success:
        st.session_state[KEY_CURRENT_PAGE] = PAGE_ANALYSIS_RESULTS


# Backward-compatible alias
capture_request_submission = analyze_request

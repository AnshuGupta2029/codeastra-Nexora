"""Tests for Gemini client, error handling, evidence verification, and fallback."""

from types import SimpleNamespace

import pytest

from src.analyzer import analyze_client_request
from src.config import MAX_REQUEST_LENGTH
from src.gemini_client import GeminiClientError, extract_with_gemini
from src.schemas import (
    AnalysisMode,
    GeminiDecisionItem,
    GeminiExtractionPayload,
    GeminiQuestionItem,
    GeminiRequirementItem,
    GeminiVagueTermItem,
    QuestionPriority,
    RequirementCategory,
    RequirementStatus,
)


def _mock_gemini_success(payload: GeminiExtractionPayload):
    def _extractor(client_request: str, **kwargs):
        from src.gemini_client import GeminiExtractionResult

        return GeminiExtractionResult(payload=payload, model_name="gemini-4-hydrogen")

    return _extractor


def test_hybrid_valid_gemini_response_and_downgrade_of_fabricated_quote() -> None:
    source = "Build a homepage and contact page by December 20, 2026."
    payload = GeminiExtractionPayload(
        project_title="Website with Homepage and Contact Page",
        requirements=[
            GeminiRequirementItem(
                id="REQ-1",
                category=RequirementCategory.DELIVERABLE,
                description="Homepage",
                status=RequirementStatus.CONFIRMED,
                evidence_quote="homepage",
                reason="Explicitly requested.",
            ),
            GeminiRequirementItem(
                id="REQ-2",
                category=RequirementCategory.DATE,
                description="Deadline December 20, 2026",
                status=RequirementStatus.CONFIRMED,
                evidence_quote="December 20, 2026",
                reason="Exact calendar date stated.",
            ),
            GeminiRequirementItem(
                id="REQ-3",
                category=RequirementCategory.FEATURE,
                description="Admin analytics dashboard",
                status=RequirementStatus.CONFIRMED,
                evidence_quote="client wants an admin analytics dashboard",  # fabricated!
                reason="Model assumed analytics.",
            ),
            GeminiRequirementItem(
                id="REQ-4",
                category=RequirementCategory.BUDGET,
                description="Project budget missing",
                status=RequirementStatus.MISSING,
                evidence_quote="Budget is $1000",  # forbidden on Missing!
                reason="Not stated.",
            ),
        ],
        vague_terms=[
            GeminiVagueTermItem(
                term="modern",
                evidence_quote="modern design",  # unverified!
                reason="Subjective.",
                what_needs_clarification="Style references.",
                suggested_question="What style references do you like?",
            )
        ],
        unsettled_decisions=[
            GeminiDecisionItem(
                topic="Project budget",
                description="No budget stated.",
                related_requirement_id="REQ-4",
            )
        ],
        clarification_questions=[
            GeminiQuestionItem(
                question="What is your approved budget?",
                priority=QuestionPriority.HIGH,
                target_requirement_id="REQ-4",
                rationale="Affects scope.",
            )
        ],
    )

    outcome = analyze_client_request(
        source,
        mode_preference="gemini",
        gemini_extractor=_mock_gemini_success(payload),
    )

    assert outcome.mode == AnalysisMode.GEMINI
    assert outcome.model_used == "gemini-4-hydrogen"
    assert outcome.fallback_used is False
    assert outcome.is_valid is True
    assert outcome.build_result.brief is not None

    brief = outcome.build_result.brief
    req_map = {r.id: r for r in brief.requirements}
    assert req_map["REQ-1"].status == RequirementStatus.CONFIRMED
    assert req_map["REQ-1"].verification_status == "verified"

    # Fabricated Confirmed claim downgraded to Unclear with quote removed!
    assert req_map["REQ-3"].status == RequirementStatus.UNCLEAR
    assert req_map["REQ-3"].evidence is None
    assert req_map["REQ-3"].verification_status == "downgraded"

    # Missing item quote stripped!
    assert req_map["REQ-4"].status == RequirementStatus.MISSING
    assert req_map["REQ-4"].evidence is None

    # Warnings recorded for judge visibility
    assert len(outcome.verification_warnings) >= 3
    # Downgraded REQ-3 also gets a clarification question automatically
    assert any(q.target_requirement_id == "REQ-3" for q in brief.clarification_questions)


def test_gemini_client_handles_invalid_json_and_triggers_fallback() -> None:
    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(parsed=None, text="{bad json response")

    fake_client = SimpleNamespace(models=FakeModels())

    with pytest.raises(GeminiClientError) as exc_info:
        extract_with_gemini(
            "Build a website",
            api_key="test-key-not-real",
            client_factory=lambda **kw: fake_client,
        )
    assert exc_info.value.category == "invalid_json"

    # Now verify hybrid orchestrator falls back cleanly
    def failing_extractor(*args, **kwargs):
        raise exc_info.value

    outcome = analyze_client_request(
        "Build a modern website quickly.",
        mode_preference="gemini",
        gemini_extractor=failing_extractor,
    )
    assert outcome.mode == AnalysisMode.RULES_BASED
    assert outcome.fallback_used is True
    assert "invalid json" in (outcome.fallback_reason or "").lower()
    assert outcome.is_valid is True
    assert outcome.build_result.brief is not None


def test_gemini_client_retries_rate_limit_and_handles_timeout() -> None:
    attempts = {"count": 0}
    sleep_calls: list[float] = []

    class RateLimitModels:
        def generate_content(self, **kwargs):
            attempts["count"] += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED rate limit exceeded")

    with pytest.raises(GeminiClientError) as exc_info:
        extract_with_gemini(
            "Build a website",
            api_key="dummy-key",
            max_retries=2,
            client_factory=lambda **kw: SimpleNamespace(models=RateLimitModels()),
            sleep_fn=sleep_calls.append,
        )
    assert attempts["count"] == 3
    assert len(sleep_calls) == 2
    assert exc_info.value.category == "rate_limit"
    # Ensure API key is never leaked in user-facing error message
    assert "dummy-key" not in exc_info.value.user_message


def test_missing_api_key_falls_back_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    with pytest.raises(GeminiClientError) as exc_info:
        extract_with_gemini("Build a modern website", api_key="")
    assert exc_info.value.category == "missing_key"

    outcome = analyze_client_request("Build a modern website quickly.", mode_preference="auto")
    assert outcome.mode == AnalysisMode.RULES_BASED
    assert outcome.is_valid is True


def test_empty_and_overlong_requests_rejected() -> None:
    empty_res = analyze_client_request("   \n  ")
    assert empty_res.is_valid is False
    assert empty_res.build_result.brief is None

    long_text = "word " * (MAX_REQUEST_LENGTH // 4)
    long_res = analyze_client_request(long_text)
    assert long_res.is_valid is False
    assert "too long" in long_res.build_result.errors[0].lower()

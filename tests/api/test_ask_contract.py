"""Contract tests for POST /ask and POST /api/v1/ask."""

from __future__ import annotations

import json
from typing import Any

import pytest
from django.test import Client
from rest_framework.test import APIRequestFactory

from sage.application.ports import AskRequest
from sage.domain.answers import AskResult
from sage.domain.errors import ConversationNotFoundError, NotReadyError
from sage.interfaces.api.views import AskView

BRIEF_FIELDS = {
    "answer",
    "status",
    "citations",
    "conflicts",
    "reasoning_summary",
    "model",
    "latency_ms",
}
BRIEF_CITATION_FIELDS = {"doc_id", "passage"}
BRIEF_CONFLICT_FIELDS = {"doc_ids", "resolution"}


class StubAnswerer:
    def __init__(self, result: AskResult | None = None, error: Exception | None = None) -> None:
        self._result = result
        self._error = error
        self.seen: AskRequest | None = None

    def ask(self, request: AskRequest) -> AskResult:
        self.seen = request
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


def _post(answerer: StubAnswerer | None, body: Any, **extra: str) -> Any:
    request = APIRequestFactory().post(
        "/ask", data=json.dumps(body), content_type="application/json", **extra
    )
    view = AskView.as_view(answerer_provider=lambda: answerer)
    return view(request)


def test_brief_fields_keep_their_names_and_types(answered_result: AskResult) -> None:
    response = _post(StubAnswerer(answered_result), {"question": "What is the limit?"})
    assert response.status_code == 200
    body = response.data
    assert set(body) >= BRIEF_FIELDS
    assert isinstance(body["answer"], str)
    assert body["status"] in {"answered", "abstained", "clarify", "refused"}
    assert isinstance(body["latency_ms"], int)
    assert isinstance(body["model"], str)
    assert isinstance(body["reasoning_summary"], str)
    assert set(body["citations"][0]) >= BRIEF_CITATION_FIELDS
    assert set(body["conflicts"][0]) >= BRIEF_CONFLICT_FIELDS
    assert body["citations"][0]["passage"] == "Limit: 100 per minute."


def test_additive_fields_are_present(answered_result: AskResult) -> None:
    body = _post(StubAnswerer(answered_result), {"question": "q"}).data
    assert body["request_id"] == "req-1"
    assert body["reason_code"] == "answered/direct"
    assert body["citations"][0]["passage_id"] == "doc-a.md#p003"
    assert body["conflicts"][0]["status"] == "resolved"
    assert body["conflicts"][0]["basis"] == "changelog"
    assert body["confidence"]["label"] == "high"
    assert body["timings_ms"]["validation"] == 6


def test_abstained_status_is_a_valid_200_with_null_safe_fields(answered_result: AskResult) -> None:
    abstained = AskResult(
        answer="The documentation does not cover this.",
        status=answered_result.status.__class__("abstained"),
        reason_code=answered_result.reason_code.__class__("abstained/out_of_scope"),
        citations=(),
        conflicts=(),
        reasoning_summary="Nothing relevant was found.",
        model="extractive-fallback",
        latency_ms=3,
        request_id="r",
    )
    response = _post(StubAnswerer(abstained), {"question": "weather?"})
    assert response.status_code == 200
    assert response.data["status"] == "abstained"
    assert response.data["citations"] == []
    assert response.data["clarification"] is None
    assert response.data["confidence"] is None
    assert response.data["answer_segments"] is None


def test_answer_segments_map_sentences_to_citation_positions(answered_result: AskResult) -> None:
    from dataclasses import replace

    from sage.domain.answers import AnswerSegment

    segmented = replace(
        answered_result,
        segments=(AnswerSegment(answered_result.answer or "", (0,)),),
    )
    body = _post(StubAnswerer(segmented), {"question": "q"}).data
    assert body["answer_segments"] == [{"text": answered_result.answer, "citation_indices": [0]}]
    assert set(body) >= BRIEF_FIELDS  # the brief's fields are untouched by the addition


def test_request_fields_are_forwarded(answered_result: AskResult) -> None:
    stub = StubAnswerer(answered_result)
    cid = "3f2b8c1e-0000-4000-8000-000000000001"
    body = {
        "question": "  hello  ",
        "conversation_id": cid,
        "options": {"include_trace": True, "profile": "extractive"},
    }
    _post(stub, body, HTTP_X_REQUEST_ID="abc-123")
    assert stub.seen is not None
    assert stub.seen.question == "hello"
    assert stub.seen.conversation_id == cid
    assert stub.seen.include_trace is True
    assert stub.seen.profile == "extractive"
    assert stub.seen.request_id == "abc-123"


def test_request_id_is_echoed_or_generated(answered_result: AskResult) -> None:
    echoed = _post(StubAnswerer(answered_result), {"question": "q"}, HTTP_X_REQUEST_ID="rid_1")
    assert echoed["X-Request-ID"] == "rid_1"
    generated = _post(StubAnswerer(answered_result), {"question": "q"}, HTTP_X_REQUEST_ID="bad id!")
    assert generated["X-Request-ID"] != "bad id!"
    assert len(generated["X-Request-ID"]) == 36


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"question": ""},
        {"question": "   "},
        {"question": "x" * 1001},
        {"question": "ok", "conversation_id": "not-a-uuid"},
        {"question": 5},
    ],
)
def test_invalid_bodies_get_the_error_envelope(body: dict[str, Any]) -> None:
    response = _post(StubAnswerer(), body)
    assert response.status_code == 400
    error = response.data["error"]
    assert set(error) == {"code", "message", "request_id", "details"}
    assert error["code"] == "validation_error"


def test_wrong_content_type_is_415() -> None:
    request = APIRequestFactory().post("/ask", data="question=hi", content_type="text/plain")
    response = AskView.as_view(answerer_provider=lambda: StubAnswerer())(request)
    assert response.status_code == 415
    assert response.data["error"]["code"] == "unsupported_media_type"


def test_oversized_body_is_413() -> None:
    request = APIRequestFactory().post(
        "/ask",
        data=json.dumps({"question": "q"}),
        content_type="application/json",
        CONTENT_LENGTH=str(10**7),
    )
    response = AskView.as_view(answerer_provider=lambda: StubAnswerer())(request)
    assert response.status_code == 413
    assert response.data["error"]["code"] == "payload_too_large"


def test_unknown_conversation_is_404() -> None:
    stub = StubAnswerer(error=ConversationNotFoundError("x"))
    response = _post(stub, {"question": "q"})
    assert response.status_code == 404
    assert response.data["error"]["code"] == "conversation_not_found"


def test_not_ready_error_is_503_with_reasons() -> None:
    stub = StubAnswerer(error=NotReadyError(("snapshot not loaded", "index empty")))
    response = _post(stub, {"question": "q"})
    assert response.status_code == 503
    assert response.data["error"]["details"]["reasons"] == ["snapshot not loaded", "index empty"]


def test_no_pipeline_configured_is_503() -> None:
    response = _post(None, {"question": "q"})
    assert response.status_code == 503
    assert response.data["error"]["code"] == "not_ready"


@pytest.mark.parametrize("path", ["/ask", "/ask/", "/api/v1/ask"])
def test_both_paths_route_to_the_same_handler(path: str) -> None:
    response = Client().post(
        path, data=json.dumps({"question": "hi"}), content_type="application/json"
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "not_ready"


def test_an_unknown_profile_is_a_400_that_lists_the_configured_ones() -> None:
    from sage.domain.errors import UnknownProfileError

    response = _post(
        StubAnswerer(error=UnknownProfileError("nope", ("extractive", "groq"))),
        {"question": "q", "options": {"profile": "nope"}},
    )
    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"
    assert response.data["error"]["details"]["options"]["profile"] == ["extractive", "groq"]


def test_a_trace_that_cannot_be_written_never_costs_the_answer(answered_result: AskResult) -> None:
    class BrokenSink:
        def record(self, request: AskRequest, result: AskResult) -> None:
            raise RuntimeError("disk full")

    request = APIRequestFactory().post(
        "/ask", data=json.dumps({"question": "q"}), content_type="application/json"
    )
    view = AskView.as_view(
        answerer_provider=lambda: StubAnswerer(answered_result), trace_provider=BrokenSink
    )
    assert view(request).status_code == 200

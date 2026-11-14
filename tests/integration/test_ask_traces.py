"""Request traces: what the activity and model-status views aggregate."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from sage.application.ports import AskRequest
from sage.domain.answers import AskResult, StageTimings
from sage.domain.decision import ReasonCode, Status
from sage.infrastructure.persistence import models as m
from sage.infrastructure.persistence.repositories import DjangoAskTraceSink


def _result(model: str = "groq/openai/gpt-oss-120b") -> AskResult:
    return AskResult(
        answer="Forty.", status=Status.ANSWERED, reason_code=ReasonCode.ANSWERED,
        citations=(), conflicts=(), reasoning_summary="", model=model, latency_ms=812,
        request_id="r-1", timings_ms=StageTimings(guard=1, retrieval=40, generation=700),
    )  # fmt: skip


@pytest.mark.django_db
def test_a_trace_records_the_outcome_timings_and_model_without_raw_card_numbers() -> None:
    question = "Why was card 4242 4242 4242 4242 declined?"
    DjangoAskTraceSink().record(AskRequest(question=question, request_id="r-1"), _result())
    trace = m.AskTrace.objects.get(pk="r-1")
    assert "4242 4242" not in trace.redacted_question
    assert trace.decision["status"] == "answered"
    assert trace.stage_timings["total"] == 812
    assert (trace.provider, trace.model) == ("groq", "groq/openai/gpt-oss-120b")


@pytest.mark.django_db
def test_traces_older_than_the_retention_window_are_pruned() -> None:
    sink = DjangoAskTraceSink()
    sink.record(AskRequest(question="old", request_id="old"), _result())
    m.AskTrace.objects.filter(pk="old").update(created_at=timezone.now() - timedelta(days=400))
    sink.record(AskRequest(question="new", request_id="new"), _result("extractive-fallback"))
    assert list(m.AskTrace.objects.values_list("request_id", flat=True)) == ["new"]
    assert m.AskTrace.objects.get(pk="new").provider == ""

"""Shared fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from sage.bootstrap.container import set_container
from sage.domain.answers import AskResult, Citation, Confidence, ConfidenceLabel, StageTimings
from sage.domain.decision import ClarificationRequest, ReasonCode, Status
from sage.domain.evidence import Conflict, ConflictValue
from sage.interfaces.api.middleware import limiter

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(autouse=True)
def reset_container() -> Iterator[None]:
    set_container(None)
    yield
    set_container(None)


@pytest.fixture(autouse=True)
def reset_throttle() -> Iterator[None]:
    """The limiter keeps counts in process memory; no test may inherit another's budget."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def answered_result() -> AskResult:
    """A fully populated result so every serialised field is exercised."""
    return AskResult(
        answer="The limit is 100 per minute.",
        status=Status.ANSWERED,
        reason_code=ReasonCode.ANSWERED,
        citations=(
            Citation(
                doc_id="doc-a.md",
                passage_id="doc-a.md#p003",
                passage="Limit: 100 per minute.",
                title="Limits",
                doc_type="reference_article",
                date=date(2026, 1, 2),
            ),
        ),
        conflicts=(
            Conflict(
                canonical_key="k1",
                doc_ids=("doc-a.md", "doc-b.md"),
                values=(
                    ConflictValue(value_text="100", doc_ids=("doc-a.md",)),
                    ConflictValue(value_text="60", doc_ids=("doc-b.md",)),
                ),
                resolved=True,
                basis="changelog",
                resolution="doc-a.md is newer and matches the changelog.",
            ),
        ),
        reasoning_summary="Two pages disagreed; the changelog settled it.",
        model="fake/model-1",
        latency_ms=12,
        request_id="req-1",
        conversation_id="3f2b8c1e-0000-4000-8000-000000000001",
        clarification=ClarificationRequest(
            question="Which plan?", dimension="plan", options=("a",)
        ),
        confidence=Confidence(
            score=0.9, label=ConfidenceLabel.HIGH, calibrated=False, factors={"x": 1.0}
        ),
        timings_ms=StageTimings(
            guard=1, analysis=2, retrieval=3, decision=4, generation=5, validation=6
        ),
        warnings=("w",),
    )

"""A deterministic stand-in answerer for harness tests. It reads no gold data."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sage.application.ports import AskRequest
from sage.domain.answers import AskResult, StageTimings
from sage.domain.decision import ReasonCode, Status


class AbstainingAnswerer:
    """Abstains from everything and remembers conversations by id."""

    def __init__(self) -> None:
        self.seen: list[AskRequest] = []

    def ask(self, request: AskRequest) -> AskResult:
        self.seen.append(request)
        return AskResult(
            answer="The documentation does not cover this.",
            status=Status.ABSTAINED,
            reason_code=ReasonCode.ABSTAINED_INSUFFICIENT_EVIDENCE,
            citations=(),
            conflicts=(),
            reasoning_summary="No supporting evidence.",
            model="stub/model",
            latency_ms=5,
            request_id=request.request_id,
            conversation_id=request.conversation_id or "conv-1",
            timings_ms=StageTimings(retrieval=2, generation=3),
        )


def factory(config: Mapping[str, Any]) -> AbstainingAnswerer:
    return AbstainingAnswerer()

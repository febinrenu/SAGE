"""Answer drafts, validated answers and the response the API serialises."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from sage.domain.decision import ClarificationRequest, ReasonCode, Status
from sage.domain.evidence import Conflict


class ConfidenceLabel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True, slots=True)
class SentenceDraft:
    """One answer sentence and the passage ids it relies on. Ids must exist in the evidence pack."""

    text: str
    passage_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AnswerDraft:
    answer_text: str
    sentences: tuple[SentenceDraft, ...]
    used_fact_keys: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Citation:
    """A server-resolved citation: `passage` is the verbatim passage text, never model output."""

    doc_id: str
    passage_id: str
    passage: str
    title: str
    doc_type: str
    date: date | None


@dataclass(frozen=True, slots=True)
class Confidence:
    score: float
    label: ConfidenceLabel
    calibrated: bool
    factors: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class StageTimings:
    guard: int = 0
    analysis: int = 0
    retrieval: int = 0
    decision: int = 0
    generation: int = 0
    validation: int = 0


@dataclass(frozen=True, slots=True)
class AnswerSegment:
    """One sentence of an answer and the citations (indices into `AskResult.citations`) it uses."""

    text: str
    citation_indices: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class AskResult:
    """Everything a response needs. The API layer only serialises this."""

    answer: str | None
    status: Status
    reason_code: ReasonCode
    citations: tuple[Citation, ...]
    conflicts: tuple[Conflict, ...]
    reasoning_summary: str
    model: str
    latency_ms: int
    request_id: str
    conversation_id: str | None = None
    clarification: ClarificationRequest | None = None
    confidence: Confidence | None = None
    timings_ms: StageTimings = field(default_factory=StageTimings)
    warnings: tuple[str, ...] = ()
    segments: tuple[AnswerSegment, ...] = ()  # sentence-level citations, answered results only

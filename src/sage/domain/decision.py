"""Decision types. The answer / abstain / clarify / refuse choice is made before any LLM writes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    ANSWERED = "answered"
    ABSTAINED = "abstained"
    CLARIFY = "clarify"
    REFUSED = "refused"


class ReasonCode(StrEnum):
    """Why a decision was taken. Every branch of the policy records exactly one."""

    REFUSED_RESTRICTED_INTENT = "refused/restricted_intent"
    REFUSED_INTERNAL_ONLY_EVIDENCE = "refused/internal_only_evidence"
    ABSTAINED_OUT_OF_SCOPE = "abstained/out_of_scope"
    ABSTAINED_FUTURE = "abstained/future"
    ABSTAINED_UNGROUNDED_ENTITY = "abstained/ungrounded_entity"
    ABSTAINED_UNRESOLVED_CONFLICT = "abstained/unresolved_conflict"
    ABSTAINED_INSUFFICIENT_EVIDENCE = "abstained/insufficient_evidence"
    CLARIFY_UNBOUND_QUALIFIER = "clarify/unbound_qualifier"
    ANSWERED_PREMISE_CORRECTION = "answered/premise_correction"
    ANSWERED = "answered/direct"
    ANSWERED_EXTRACTIVE_FALLBACK = "answered/extractive_fallback"


@dataclass(frozen=True, slots=True)
class ClarificationRequest:
    """Exactly one question, naming the missing dimension and the options seen in the evidence."""

    question: str
    dimension: str
    options: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Decision:
    status: Status
    reason_code: ReasonCode
    detail: str
    clarification: ClarificationRequest | None = None
    fact_keys: tuple[str, ...] = ()

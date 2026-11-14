"""A confidence signal built from interpretable features of how a response was reached.

The score is an uncalibrated, hand-weighted summary; the individual features are exposed as
`factors` so a calibrator can be fitted on development questions and judged on held-out ones.
Whether the signal actually predicts correctness is a measured result, reported with the
evaluation, not something this module claims.
"""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import Plan
from sage.domain.answers import AskResult, Citation, Confidence, ConfidenceLabel
from sage.domain.decision import ReasonCode, Status
from sage.domain.evidence import ResolutionStatus

HIGH, MEDIUM = 0.75, 0.5
STALE_DOCUMENT = 0.5

# How sure a decision is when it was taken by rule rather than from retrieved evidence.
_RULE_CONFIDENCE = {
    ReasonCode.REFUSED_RESTRICTED_INTENT: 0.95,
    ReasonCode.REFUSED_INTERNAL_ONLY_EVIDENCE: 0.8,
    ReasonCode.ABSTAINED_FUTURE: 0.9,
    ReasonCode.ABSTAINED_UNGROUNDED_ENTITY: 0.85,
    ReasonCode.ABSTAINED_OUT_OF_SCOPE: 0.7,
    ReasonCode.ABSTAINED_UNRESOLVED_CONFLICT: 0.85,
    ReasonCode.ABSTAINED_INSUFFICIENT_EVIDENCE: 0.5,
    ReasonCode.CLARIFY_UNBOUND_QUALIFIER: 0.8,
}

_FACT_WEIGHT = {
    ResolutionStatus.RESOLVED_BY_CHANGELOG: 0.30,
    ResolutionStatus.CONSENSUS: 0.22,
    ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT: 0.18,
    ResolutionStatus.REMOVED: 0.28,
    ResolutionStatus.DEPRECATED: 0.20,
    ResolutionStatus.SINGLE_SOURCE: 0.10,
}


def score(
    kb: Knowledge,
    plan: Plan,
    result: AskResult,
    coverage: float,
) -> Confidence:
    """Confidence in the response's status (and, for an answer, in its content)."""
    factors = _factors(kb, plan, result, coverage)
    if result.status is not Status.ANSWERED:
        value = _RULE_CONFIDENCE.get(result.reason_code, 0.5)
        return _wrap(value, factors)

    value = 0.30
    primary = plan.primary
    if primary is not None:
        value += _FACT_WEIGHT.get(primary.state.status, 0.0)
    value += 0.20 * factors["independent_sources"]
    value += 0.20 * coverage
    value += 0.10 * factors["cited_reliability"]
    value -= 0.25 * factors["fell_back"]
    value -= 0.20 * factors["cites_stale_document"]
    return _wrap(value, factors)


def _factors(kb: Knowledge, plan: Plan, result: AskResult, coverage: float) -> dict[str, float]:
    primary = plan.primary
    cited = _cited(kb, result.citations)
    winning_docs = (
        {kb.claims_by_id[c].doc_id for c in primary.state.winning_claim_ids if c in kb.claims_by_id}
        if primary
        else set()
    )
    status = primary.state.status if primary else None
    return {
        "is_answered": float(result.status is Status.ANSWERED),
        "is_abstained": float(result.status is Status.ABSTAINED),
        "is_clarify": float(result.status is Status.CLARIFY),
        "is_refused": float(result.status is Status.REFUSED),
        "fact_changelog": float(status is ResolutionStatus.RESOLVED_BY_CHANGELOG),
        "fact_consensus": float(status is ResolutionStatus.CONSENSUS),
        "fact_recency": float(status is ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT),
        "fact_single_source": float(status is ResolutionStatus.SINGLE_SOURCE),
        "has_fact": float(primary is not None),
        "independent_sources": min(len(winning_docs), 4) / 4,
        "coverage": round(coverage, 3),
        "cited_reliability": round(sum(p for p, _ in cited) / len(cited), 3) if cited else 0.0,
        "cites_stale_document": float(any(s >= STALE_DOCUMENT for _, s in cited)),
        "citations": min(len(result.citations), 4) / 4,
        "fell_back": float(result.reason_code is ReasonCode.ANSWERED_EXTRACTIVE_FALLBACK),
        "conflicts_disclosed": float(bool(result.conflicts)),
    }


def _cited(kb: Knowledge, citations: Sequence[Citation]) -> list[tuple[float, float]]:
    return [
        (kb.passages[c.passage_id].reliability, kb.passages[c.passage_id].staleness)
        for c in citations
        if c.passage_id in kb.passages
    ]


def _wrap(value: float, factors: dict[str, float]) -> Confidence:
    clamped = round(max(0.0, min(1.0, value)), 3)
    label = (
        ConfidenceLabel.HIGH
        if clamped >= HIGH
        else ConfidenceLabel.MEDIUM
        if clamped >= MEDIUM
        else ConfidenceLabel.LOW
    )
    return Confidence(score=clamped, label=label, calibrated=False, factors=factors)

"""Timeline classification, reliability and resolution: the judging logic, as pure functions."""

from __future__ import annotations

from datetime import date

import pytest

from sage.domain.claims import Value
from sage.domain.evidence import ResolutionStatus
from sage.domain.normalize import normalize_value, value_signature
from sage.domain.resolution import (
    ClaimEvidence,
    TimelinePoint,
    TimelineStatus,
    beta_mean,
    beta_posterior,
    current_value,
    judge_claim,
    recency_weight,
    resolve_by_support,
    score_values,
    staleness,
    timeline_inconsistencies,
    value_at,
)

D = date.fromisoformat


def v(text: str) -> Value:
    return normalize_value(text)


def point(day: str, old: str | None, new: str | None, event_id: str = "") -> TimelinePoint:
    return TimelinePoint(D(day), event_id or day, v(old) if old else None, v(new) if new else None)


# Two changes: 500 -> 1000 on 2025-03-01, then 1000 -> 2000 on 2026-01-01.
CHAIN = [point("2025-03-01", "500", "1000"), point("2026-01-01", "1000", "2000")]


def test_value_at_walks_the_timeline() -> None:
    assert value_at(CHAIN, D("2024-01-01")) == v("500")
    assert value_at(CHAIN, D("2025-03-01")) == v("1000")
    assert value_at(CHAIN, D("2025-12-31")) == v("1000")
    assert value_at(CHAIN, D("2026-06-01")) == v("2000")
    assert value_at([], D("2026-06-01")) is None
    assert current_value(CHAIN) == v("2000")


def test_a_consistent_timeline_has_no_issues_and_a_broken_one_is_flagged() -> None:
    assert timeline_inconsistencies(CHAIN) == []
    broken = [point("2025-03-01", "500", "1000"), point("2026-01-01", "900", "2000")]
    (issue,) = timeline_inconsistencies(broken)
    assert "expected old value" in issue


@pytest.mark.parametrize(
    ("value", "when", "expected", "ended_on"),
    [
        # Written before the change that replaced it: right at the time, but outdated.
        (
            "500",
            "2024-06-01",
            (TimelineStatus.ACCURATE_AT_TIME, TimelineStatus.SUPERSEDED),
            "2025-03-01",
        ),
        # Written after the change but still stating the old value: wrong when written.
        ("500", "2025-06-01", (TimelineStatus.STALE_ASSERTION,), "2025-03-01"),
        # The current value.
        ("2000", "2026-06-01", (TimelineStatus.ACCURATE_AT_TIME, TimelineStatus.CONFIRMED), None),
        # An intermediate value, replaced by the later change.
        (
            "1000",
            "2025-06-01",
            (TimelineStatus.ACCURATE_AT_TIME, TimelineStatus.SUPERSEDED),
            "2026-01-01",
        ),
        ("1000", "2026-03-01", (TimelineStatus.STALE_ASSERTION,), "2026-01-01"),
        # A value the timeline never held.
        ("750", "2025-06-01", (TimelineStatus.CONTRADICTED,), None),
    ],
)
def test_claims_are_classified_against_the_timeline(
    value: str, when: str, expected: tuple[TimelineStatus, ...], ended_on: str | None
) -> None:
    judgement = judge_claim(v(value), D(when), CHAIN)
    assert judgement.statuses == expected
    assert judgement.ended_on == (D(ended_on) if ended_on else None)


def test_an_undated_claim_with_an_old_value_is_superseded_not_stale() -> None:
    judgement = judge_claim(v("500"), None, CHAIN)
    assert judgement.statuses == (TimelineStatus.SUPERSEDED,)
    assert judgement.ended_on == D("2025-03-01")
    assert judge_claim(v("2000"), None, CHAIN).statuses == (TimelineStatus.CONFIRMED,)


def test_a_key_without_a_value_timeline_cannot_be_adjudicated() -> None:
    assert judge_claim(v("5"), D("2026-01-01"), []).statuses == (TimelineStatus.UNADJUDICATED,)


def test_values_are_compared_by_meaning_not_formatting() -> None:
    judgement = judge_claim(v("1,000 requests/min"), D("2025-06-01"), CHAIN)
    assert TimelineStatus.ACCURATE_AT_TIME in judgement.statuses


def test_beta_posterior_staleness_and_mean() -> None:
    alpha, beta = beta_posterior(accurate=8, outdated_or_contradicted=2)
    assert (alpha, beta) == (9.0, 3.0)
    assert beta_mean(alpha, beta) == pytest.approx(0.75)
    assert beta_mean(*beta_posterior(0, 0)) == 0.5  # no evidence: the prior alone
    assert staleness(10, 4) == 0.4
    assert staleness(0, 0) == 0.0


def test_recency_weight_halves_every_half_life() -> None:
    assert recency_weight(0, 365) == 1.0
    assert recency_weight(365, 365) == pytest.approx(0.5)
    assert recency_weight(730, 365) == pytest.approx(0.25)
    assert recency_weight(-5, 365) == 1.0


def ev(
    claim_id: str,
    text: str,
    day: str | None,
    *,
    reliability: float = 0.8,
    doc: str | None = None,
    cluster: str | None = None,
) -> ClaimEvidence:
    doc_id = doc or f"doc-{claim_id}"
    return ClaimEvidence(
        claim_id, doc_id, v(text), D(day) if day else None, reliability, cluster or doc_id
    )


def test_near_duplicate_documents_count_as_one_source() -> None:
    twins = [
        ev("a", "8", "2026-01-01", cluster="dup-1", doc="x"),
        ev("b", "8", "2026-01-01", cluster="dup-1", doc="y"),
    ]
    independent = [ev("a", "8", "2026-01-01"), ev("b", "8", "2026-01-01")]
    twin_score = score_values(twins, 365)[0].score
    independent_score = score_values(independent, 365)[0].score
    assert independent_score == pytest.approx(2 * twin_score)


def test_newer_evidence_outweighs_older_evidence() -> None:
    scores = score_values([ev("a", "8", "2026-01-01"), ev("b", "5", "2023-01-01")], 365)
    assert scores[0].signature == value_signature(v("8"))
    assert scores[0].score > scores[1].score


def test_a_single_value_is_consensus_or_single_source() -> None:
    one = resolve_by_support([ev("a", "5", "2026-01-01")], 0.25, 365)
    assert one.status is ResolutionStatus.SINGLE_SOURCE
    two = resolve_by_support([ev("a", "5", "2026-01-01"), ev("b", "5", "2025-01-01")], 0.25, 365)
    assert two.status is ResolutionStatus.CONSENSUS
    assert two.winner == value_signature(v("5"))


def test_a_clear_winner_that_the_newest_source_states_is_resolved() -> None:
    evidence = [
        ev("a", "1.9% + 0.20", "2026-03-01", reliability=0.9),
        ev("b", "1.9% + 0.20", "2026-02-01", reliability=0.9),
        ev("c", "2.2% + 0.25", "2023-01-01", reliability=0.7),
    ]
    result = resolve_by_support(evidence, 0.25, 365)
    assert result.status is ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT
    assert result.winner == value_signature(v("1.9% + 0.20"))
    assert result.margin >= 0.25
    assert "most recent" in result.basis


def test_close_disagreement_between_equally_recent_sources_is_unresolved() -> None:
    evidence = [ev("a", "8 retries", "2025-05-12"), ev("b", "5 retries", "2025-05-19")]
    result = resolve_by_support(evidence, 0.25, 365)
    assert result.status is ResolutionStatus.UNRESOLVED
    assert result.winner is None
    assert len(result.scores) == 2  # both values stay available for disclosure


def test_the_best_supported_value_loses_when_the_newest_source_disagrees() -> None:
    evidence = [
        ev("a", "10", "2025-01-01", reliability=0.95),
        ev("b", "10", "2025-01-02", reliability=0.95),
        ev("c", "10", "2025-01-03", reliability=0.95),
        ev("d", "4", "2025-01-10", reliability=0.2),
    ]
    result = resolve_by_support(evidence, 0.1, 365)
    assert result.status is ResolutionStatus.UNRESOLVED
    assert "most recent dated source disagrees" in result.basis


def test_no_claims_is_unresolved() -> None:
    assert resolve_by_support([], 0.25, 365).status is ResolutionStatus.UNRESOLVED


def test_undated_evidence_is_down_weighted_but_not_ignored() -> None:
    scores = score_values([ev("a", "5", None), ev("b", "5", "2026-01-01")], 365)
    assert len(scores) == 1
    assert scores[0].newest == D("2026-01-01")
    assert scores[0].score == pytest.approx(0.8 * 0.25 + 0.8 * 1.0)

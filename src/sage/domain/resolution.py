"""Judging sources: timeline classification, reliability and fact resolution. Pure functions.

Nothing here knows any document, plan name or value. Authority is computed from how often a
document's claims agree with the changelog-anchored timeline, and conflicts the changelog does not
cover are settled by recency and independent support, or left explicitly unresolved.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from itertools import pairwise

from sage.domain.claims import Value
from sage.domain.evidence import ResolutionStatus
from sage.domain.normalize import value_signature, values_equivalent


class TimelineStatus(StrEnum):
    ACCURATE_AT_TIME = "accurate_at_time"  # matched the value that was valid when it was written
    SUPERSEDED = "superseded"  # states an old value, written before the change (or undated)
    STALE_ASSERTION = "stale_assertion"  # states an old value, written after the change
    CONFIRMED = "confirmed"  # states the current value
    CONTRADICTED = "contradicted"  # matches no value the timeline ever held
    UNADJUDICATED = "unadjudicated"  # the key has no value timeline


@dataclass(frozen=True, slots=True)
class TimelinePoint:
    """One value-changing event on a key's timeline."""

    effective: date
    event_id: str
    old: Value | None
    new: Value | None


@dataclass(frozen=True, slots=True)
class ClaimJudgement:
    statuses: tuple[TimelineStatus, ...]
    ended_by: str | None = None  # event id of the change that made the value outdated
    ended_on: date | None = None


def ordered(points: Sequence[TimelinePoint]) -> list[TimelinePoint]:
    return sorted(points, key=lambda p: (p.effective, p.event_id))


def timeline_inconsistencies(points: Sequence[TimelinePoint]) -> list[str]:
    """Event n's old value should equal event n-1's new value; report where it does not."""
    issues: list[str] = []
    chain = ordered(points)
    for earlier, later in pairwise(chain):
        if (
            earlier.new is not None
            and later.old is not None
            and not values_equivalent(earlier.new, later.old)
        ):
            issues.append(
                f"{later.effective}: expected old value {earlier.new.text!r} "
                f"(set on {earlier.effective}) but the entry says {later.old.text!r}"
            )
    return issues


def value_at(points: Sequence[TimelinePoint], when: date) -> Value | None:
    """The value that was valid on `when`, or None when the timeline does not say."""
    chain = ordered(points)
    if not chain:
        return None
    current = chain[0].old
    for point in chain:
        if point.effective > when:
            break
        if point.new is not None:
            current = point.new
    return current


def current_value(points: Sequence[TimelinePoint]) -> Value | None:
    for point in reversed(ordered(points)):
        if point.new is not None:
            return point.new
    return None


def judge_claim(
    value: Value, asserted_at: date | None, points: Sequence[TimelinePoint]
) -> ClaimJudgement:
    """Classify one claim against its key's timeline (spec section 5.4, step 2)."""
    chain = ordered(points)
    if not chain:
        return ClaimJudgement((TimelineStatus.UNADJUDICATED,))

    latest = current_value(chain)
    statuses: list[TimelineStatus] = []
    if asserted_at is not None:
        valid = value_at(chain, asserted_at)
        if valid is not None and values_equivalent(valid, value):
            statuses.append(TimelineStatus.ACCURATE_AT_TIME)
    if latest is not None and values_equivalent(latest, value):
        statuses.append(TimelineStatus.CONFIRMED)
        return ClaimJudgement(tuple(dict.fromkeys(statuses)))

    ender = _first_change_away_from(value, chain)
    if ender is None:
        return ClaimJudgement((TimelineStatus.CONTRADICTED,))
    if asserted_at is None or asserted_at < ender.effective:
        statuses.append(TimelineStatus.SUPERSEDED)
    else:
        statuses.append(TimelineStatus.STALE_ASSERTION)
    return ClaimJudgement(tuple(dict.fromkeys(statuses)), ender.event_id, ender.effective)


def _first_change_away_from(value: Value, chain: list[TimelinePoint]) -> TimelinePoint | None:
    """The earliest event that replaced `value` with something else."""
    for index, point in enumerate(chain):
        if point.old is not None and values_equivalent(point.old, value):
            return point
        if point.new is not None and values_equivalent(point.new, value):
            later = chain[index + 1 :]
            if later:
                return later[0]
    return None


# ----------------------------------------------------------------------------- reliability


def beta_posterior(accurate: int, outdated_or_contradicted: int) -> tuple[float, float]:
    """alpha = 1 + claims accurate when written; beta = 1 + stale or contradicted claims."""
    return 1.0 + accurate, 1.0 + outdated_or_contradicted


def beta_mean(alpha: float, beta: float) -> float:
    return alpha / (alpha + beta)


def staleness(adjudicated: int, outdated: int) -> float:
    """Share of the adjudicable claims that state a superseded or stale value."""
    return outdated / adjudicated if adjudicated else 0.0


# ----------------------------------------------------------------------------- resolution


@dataclass(frozen=True, slots=True)
class ClaimEvidence:
    claim_id: str
    doc_id: str
    value: Value
    asserted_at: date | None
    reliability: float
    independence_key: str  # near-duplicate cluster id, or the document id


@dataclass(frozen=True, slots=True)
class ValueScore:
    signature: str
    score: float
    claim_ids: tuple[str, ...]
    doc_ids: tuple[str, ...]
    newest: date | None


@dataclass(frozen=True, slots=True)
class Resolution:
    status: ResolutionStatus
    winner: str | None  # signature of the winning value, None when unresolved
    scores: tuple[ValueScore, ...]
    margin: float
    basis: str
    confidence: float


UNDATED_WEIGHT = 0.25


def recency_weight(age_days: int, half_life_days: int) -> float:
    return math.pow(0.5, max(age_days, 0) / half_life_days)


def score_values(evidence: Sequence[ClaimEvidence], half_life_days: int) -> tuple[ValueScore, ...]:
    """Score each distinct value: reliability times recency, counting independent sources once."""
    dated = [e.asserted_at for e in evidence if e.asserted_at is not None]
    newest = max(dated) if dated else None
    best: dict[tuple[str, str], tuple[float, ClaimEvidence]] = {}
    for item in evidence:
        if item.asserted_at is None or newest is None:
            weight = UNDATED_WEIGHT
        else:
            weight = recency_weight((newest - item.asserted_at).days, half_life_days)
        points = item.reliability * weight
        slot = (value_signature(item.value), item.independence_key)
        if slot not in best or points > best[slot][0]:
            best[slot] = (points, item)

    by_value: dict[str, list[tuple[float, ClaimEvidence]]] = {}
    for (signature, _), entry in best.items():
        by_value.setdefault(signature, []).append(entry)
    scores = []
    for signature, entries in by_value.items():
        members = [e for _, e in entries]
        dates = [m.asserted_at for m in members if m.asserted_at is not None]
        scores.append(
            ValueScore(
                signature=signature,
                score=sum(points for points, _ in entries),
                claim_ids=tuple(sorted(m.claim_id for m in members)),
                doc_ids=tuple(sorted({m.doc_id for m in members})),
                newest=max(dates) if dates else None,
            )
        )
    return tuple(sorted(scores, key=lambda s: (-s.score, s.signature)))


def resolve_by_support(
    evidence: Sequence[ClaimEvidence], tau_margin: float, half_life_days: int
) -> Resolution:
    """Settle a key the changelog does not cover (spec section 5.4, step 5)."""
    scores = score_values(evidence, half_life_days)
    if not scores:
        return Resolution(ResolutionStatus.UNRESOLVED, None, (), 0.0, "no claims", 0.0)
    if len(scores) == 1:
        only = scores[0]
        independent = len({e.independence_key for e in evidence})
        status = ResolutionStatus.CONSENSUS if independent >= 2 else ResolutionStatus.SINGLE_SOURCE
        label = f"{independent} independent source(s) agree"
        return Resolution(
            status, only.signature, scores, 1.0, label, min(1.0, 0.5 + 0.1 * independent)
        )

    first, second = scores[0], scores[1]
    margin = (first.score - second.score) / (first.score + second.score)
    dated = [e for e in evidence if e.asserted_at is not None]
    newest_claim = max(dated, key=lambda e: (e.asserted_at, e.claim_id)) if dated else None
    newest_supports_winner = (
        newest_claim is not None and value_signature(newest_claim.value) == first.signature
    )
    if margin >= tau_margin and newest_supports_winner:
        basis = (
            f"the winning value has the stronger independent support (margin {margin:.2f}) and "
            "is stated by the most recent dated source"
        )
        return Resolution(
            ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT,
            first.signature,
            scores,
            margin,
            basis,
            min(1.0, 0.5 + margin / 2),
        )
    reason = (
        "the margin is too small"
        if margin < tau_margin
        else "the most recent dated source disagrees with the better-supported value"
    )
    return Resolution(
        ResolutionStatus.UNRESOLVED,
        None,
        scores,
        margin,
        f"sources disagree and {reason} (margin {margin:.2f})",
        0.0,
    )

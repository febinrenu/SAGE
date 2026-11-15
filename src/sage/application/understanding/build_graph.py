"""BuildEvidenceGraph: judge every claim against the changelog timeline and resolve each key.

This is the source-quality layer's brain (Checkpoint 1, part 3). It uses no document name and no
value: reliability is learned from how often documents agree with the timeline, and a key the
changelog does not cover is settled by recency and independent support or left unresolved.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

from sage.application.ports import EvidenceGraphRepository
from sage.application.understanding.canonicalize import canonical_key, normalise_phrase
from sage.application.understanding.duplicates import titles_overlap, token_overlap_ratio
from sage.application.understanding.graph_types import (
    DocInfo,
    DocUpdate,
    EvidenceGraph,
    GraphInputs,
)
from sage.domain.changes import ChangeEvent, ChangeKind
from sage.domain.claims import Claim, Qualifiers, Value
from sage.domain.documents import DocType
from sage.domain.evidence import (
    Conflict,
    ConflictValue,
    FactState,
    Relation,
    RelationType,
    ResolutionStatus,
)
from sage.domain.normalize import value_signature, values_equivalent
from sage.domain.reliability import ReliabilityScope, ReliabilityStat
from sage.domain.resolution import (
    ClaimEvidence,
    ClaimJudgement,
    TimelinePoint,
    TimelineStatus,
    beta_mean,
    beta_posterior,
    current_value,
    judge_claim,
    resolve_by_support,
    staleness,
    timeline_inconsistencies,
)

_VALUE_KINDS = {ChangeKind.CHANGED, ChangeKind.ADDED_LIMIT}
_REMOVAL_KINDS = {ChangeKind.REMOVED, ChangeKind.REMOVED_FEATURE}
_STATUS_KINDS = _REMOVAL_KINDS | {ChangeKind.DEPRECATED}
ANCHOR_RATIO = 0.25  # word overlap needed when only conditions and a stated value anchor a link
UNSCOPED_ANCHOR_RATIO = 0.4  # the same, for a change that names no conditions
REMOVAL_MATCH_RATIO = 0.5  # share of words a claim subject must have in common with a removed item
PER_ENTITY_MIN_VALUES = 4  # this many single-source values means one entity per page
MIN_ADJUDICATED = 3  # fewer adjudicated claims than this and a score is just the prior
PRIOR_RELIABILITY = 0.5


def _is_forum(claims: list[Claim], docs: dict[str, DocInfo]) -> bool:
    """Different posters in one thread can genuinely contradict each other."""
    return any(docs[c.doc_id].doc_type is DocType.FORUM_THREAD for c in claims if c.doc_id in docs)


def _is_outdated(judgement: ClaimJudgement) -> bool:
    return (
        TimelineStatus.SUPERSEDED in judgement.statuses
        or TimelineStatus.STALE_ASSERTION in judgement.statuses
    )


def _states_event_value(claim: Claim, event: ChangeEvent) -> bool:
    return any(
        v is not None and values_equivalent(claim.value, v)
        for v in (event.old_value, event.new_value)
    )


def _scope_value(claim: Claim, event: ChangeEvent, *, vouched: bool = False) -> Value | None:
    """The side of a change that a claim's condition names, when the change moves a set of scopes.

    "Available, on Pro and above" states a plan list as a condition, while the changelog records
    the same fact as a list moving from "Pro and above" to "Scale and Enterprise". The two are
    comparable when the claim is a positive statement about the same thing and its condition
    belongs to exactly one side of the change; the claim then asserts that side's value. Wording
    must overlap too, unless a claim in the same canonical group already did (`vouched`).
    """
    if claim.value.boolean is not True or event.old_value is None or event.new_value is None:
        return None
    ours = f"{claim.subject} {claim.attribute}"
    names = f"{event.subject} {event.attribute or ''}"
    if not vouched and token_overlap_ratio(ours, names) < ANCHOR_RATIO:
        return None
    old = set(normalise_phrase(event.old_value.text).split())
    new = set(normalise_phrase(event.new_value.text).split())
    for _, condition in claim.qualifiers:
        words = set(normalise_phrase(condition).split())
        if words and (words <= old) != (words <= new):
            return event.old_value if words <= old else event.new_value
    return None


def _scope_matches(scope: Qualifiers, qualifiers: Qualifiers) -> bool:
    """Every condition of the change is among the claim's, compared by words not exact spelling."""
    have = {(normalise_phrase(k), normalise_phrase(v)) for k, v in qualifiers}
    return all((normalise_phrase(k), normalise_phrase(v)) in have for k, v in scope)


def _point(event: ChangeEvent) -> TimelinePoint | None:
    if event.kind not in _VALUE_KINDS or (event.old_value is None and event.new_value is None):
        return None
    return TimelinePoint(event.effective_date, event.event_id, event.old_value, event.new_value)


@dataclass(slots=True)
class _Tally:
    accurate: int = 0
    bad: int = 0
    outdated: int = 0
    adjudicated: int = 0


class BuildEvidenceGraph:
    def __init__(
        self,
        repository: EvidenceGraphRepository | None,
        *,
        tau_margin: float,
        half_life_days: int,
    ) -> None:
        self._repository = repository
        self._tau = tau_margin
        self._half_life = half_life_days

    def run(self) -> EvidenceGraph:
        if self._repository is None:
            raise RuntimeError("this builder was created without a repository")
        graph = self.build(self._repository.load_graph_inputs())
        self._repository.save_graph(graph)
        return graph

    # ------------------------------------------------------------------ pure computation

    def build(self, inputs: GraphInputs) -> EvidenceGraph:
        inputs = separate_off_timeline_claims(inputs)
        events_by_group: dict[str, list[ChangeEvent]] = defaultdict(list)
        for event in inputs.events:
            if event.group_id:
                events_by_group[event.group_id].append(event)

        value_events = [e for e in inputs.events if e.kind in _VALUE_KINDS and e.attribute]
        events_by_id = {e.event_id: e for e in inputs.events}

        group_scope_events: dict[str, set[str]] = defaultdict(set)
        for claim in inputs.claims:
            if claim.group_id:
                group_scope_events[claim.group_id].update(
                    e.event_id for e in value_events if _scope_value(claim, e) is not None
                )

        def scoped(claim: Claim) -> list[ChangeEvent]:
            """Events moving a set of scopes that the claim's own condition belongs to."""
            vouching = group_scope_events.get(claim.group_id or "", set())
            return [
                e
                for e in value_events
                if _scope_value(claim, e, vouched=e.event_id in vouching) is not None
            ]

        def matching(claim: Claim) -> list[ChangeEvent]:
            linked = [
                e
                for e in events_by_group.get(claim.group_id or "", [])
                if _scope_matches(e.scope, claim.qualifiers)
            ]
            if linked:
                return linked
            # A missed canonical grouping must not hide a recorded change. Link by shared
            # subject and attribute words, but only when the claim states a value the event
            # actually moved from or to, so a similar-sounding unrelated event cannot attach.
            by_words = [
                e
                for e in value_events
                if _scope_matches(e.scope, claim.qualifiers)
                and titles_overlap(claim.subject, e.subject)
                and titles_overlap(claim.attribute, e.attribute or "")
                and _states_event_value(claim, e)
            ]
            if by_words:
                return by_words
            # When the wording differs entirely, an event that names specific conditions, states
            # a value the claim also states, and shares some words is still the same fact.
            claim_words = f"{claim.subject} {claim.attribute}"
            by_anchor = [
                e
                for e in value_events
                if e.scope
                and _scope_matches(e.scope, claim.qualifiers)
                and _states_event_value(claim, e)
                and token_overlap_ratio(claim_words, f"{e.subject} {e.attribute}") >= ANCHOR_RATIO
            ]
            if by_anchor:
                return by_anchor
            # A claim just separated from a group it did not belong to gets one more chance to
            # find its own history: a change with no conditions, worded differently ("old key
            # grace period" for "API key old key retention period"), that moved from or to the
            # value the claim states, sharing a large part of all their words. Only separated
            # claims: for the rest, a common value ("2 business days") would link unrelated facts.
            by_meaning = [
                e
                for e in value_events
                if was_separated(claim)
                and not e.scope
                and _states_event_value(claim, e)
                and token_overlap_ratio(claim_words, f"{e.subject} {e.attribute}")
                >= UNSCOPED_ANCHOR_RATIO
            ]
            if by_meaning:
                return by_meaning
            return scoped(claim)

        claim_events = {c.claim_id: matching(c) for c in inputs.claims}
        judgements: dict[str, ClaimJudgement] = {}
        relations: list[Relation] = []
        for claim in inputs.claims:
            events = claim_events[claim.claim_id]
            points = [p for e in events if (p := _point(e))]
            vouching = group_scope_events.get(claim.group_id or "", set())
            asserted = next(
                (
                    v
                    for e in events
                    if (v := _scope_value(claim, e, vouched=e.event_id in vouching))
                ),
                claim.value,
            )
            judgement = judge_claim(asserted, claim.asserted_at, points)
            removal = self._removal_for(claim, inputs.events)
            if removal is not None and judgement.statuses == (TimelineStatus.UNADJUDICATED,):
                judgement = self._removal_judgement(claim, removal)
            judgements[claim.claim_id] = judgement
            relations.extend(self._relations(claim, judgement, points, removal))

        tallies = self._tallies(inputs, judgements)
        reliability = self._reliability(inputs, tallies)
        doc_updates = self._doc_updates(inputs, judgements, reliability)
        score = self._reliability_lookup(inputs, reliability)

        claims_by_key: dict[str, list[Claim]] = defaultdict(list)
        for claim in inputs.claims:
            if claim.canonical_key:
                claims_by_key[claim.canonical_key].append(claim)

        fact_states: list[FactState] = []
        conflicts: list[Conflict] = []
        agree, keyed = 0, 0
        for key, claims in sorted(claims_by_key.items()):
            events = sorted(
                {e.event_id: e for c in claims for e in claim_events[c.claim_id]}.values(),
                key=lambda e: (e.effective_date, e.event_id),
            )
            points = [p for e in events if (p := _point(e))]
            if points:
                state, conflict, agrees = self._with_timeline(
                    key, claims, events, points, judgements
                )
                keyed += 1
                agree += int(agrees)
            else:
                state, conflict = self._by_support(
                    key, claims, inputs.docs, score, judgements, events_by_id
                )
            fact_states.append(state)
            if conflict is not None:
                conflicts.append(conflict)

        have = {s.canonical_key for s in fact_states}
        fact_states.extend(self._from_events_alone(inputs.events, have))

        issues = self._timeline_issues(inputs.events)
        return EvidenceGraph(
            relations=tuple(relations),
            fact_states=tuple(fact_states),
            conflicts=tuple(conflicts),
            reliability=tuple(reliability),
            doc_updates=doc_updates,
            timeline_issues=tuple(issues),
            corroboration=(agree, keyed),
        )

    # ------------------------------------------------------------------ classification

    @staticmethod
    def _removal_for(claim: Claim, events: tuple[ChangeEvent, ...]) -> ChangeEvent | None:
        """A removal event about the claim's subject (matched by shared subject words)."""
        for event in events:
            if event.kind not in _REMOVAL_KINDS:
                continue
            # The removed item is the attribute when there is one ("API" is only its area).
            removed = (event.attribute or event.subject).strip("`'\" ")
            # Containment alone is too weak: a claim about "payments" is not about a removed
            # "limit per payment". Require the two names to share half of their words.
            if token_overlap_ratio(claim.subject, removed) >= REMOVAL_MATCH_RATIO:
                return event
        return None

    @staticmethod
    def _removal_judgement(claim: Claim, removal: ChangeEvent) -> ClaimJudgement:
        before = claim.asserted_at is None or claim.asserted_at < removal.effective_date
        status = TimelineStatus.SUPERSEDED if before else TimelineStatus.STALE_ASSERTION
        return ClaimJudgement((status,), removal.event_id, removal.effective_date)

    @staticmethod
    def _relations(
        claim: Claim,
        judgement: ClaimJudgement,
        points: list[TimelinePoint],
        removal: ChangeEvent | None,
    ) -> list[Relation]:
        found: list[Relation] = []
        for status in judgement.statuses:
            if status is TimelineStatus.SUPERSEDED and judgement.ended_by:
                found.append(
                    _relation(RelationType.SUPERSEDED_BY, claim, judgement.ended_by, judgement)
                )
            elif status is TimelineStatus.STALE_ASSERTION and judgement.ended_by:
                found.append(
                    _relation(RelationType.STALE_ASSERTION, claim, judgement.ended_by, judgement)
                )
            elif status is TimelineStatus.CONFIRMED and points:
                latest = max(points, key=lambda p: (p.effective, p.event_id))
                found.append(
                    _relation(RelationType.CONFIRMED_BY, claim, latest.event_id, judgement)
                )
            elif status is TimelineStatus.CONTRADICTED and points:
                latest = max(points, key=lambda p: (p.effective, p.event_id))
                found.append(_relation(RelationType.CONTRADICTS, claim, latest.event_id, judgement))
        return found

    # ------------------------------------------------------------------ reliability

    @staticmethod
    def _tallies(inputs: GraphInputs, judgements: dict[str, ClaimJudgement]) -> dict[str, _Tally]:
        tallies: dict[str, _Tally] = defaultdict(_Tally)
        for claim in inputs.claims:
            statuses = judgements[claim.claim_id].statuses
            if statuses == (TimelineStatus.UNADJUDICATED,):
                continue
            tally = tallies[claim.doc_id]
            tally.adjudicated += 1
            if TimelineStatus.ACCURATE_AT_TIME in statuses or TimelineStatus.CONFIRMED in statuses:
                tally.accurate += 1
            if (
                TimelineStatus.STALE_ASSERTION in statuses
                or TimelineStatus.CONTRADICTED in statuses
            ):
                tally.bad += 1
            if TimelineStatus.SUPERSEDED in statuses or TimelineStatus.STALE_ASSERTION in statuses:
                tally.outdated += 1
        return tallies

    @staticmethod
    def _reliability(inputs: GraphInputs, tallies: dict[str, _Tally]) -> list[ReliabilityStat]:
        by_type: dict[str, _Tally] = defaultdict(_Tally)
        stats: list[ReliabilityStat] = []
        for doc_id, tally in sorted(tallies.items()):
            doc_type = inputs.docs[doc_id].doc_type.value
            agg = by_type[doc_type]
            agg.accurate += tally.accurate
            agg.bad += tally.bad
            agg.outdated += tally.outdated
            agg.adjudicated += tally.adjudicated
            alpha, beta = beta_posterior(tally.accurate, tally.bad)
            stats.append(
                ReliabilityStat(
                    ReliabilityScope.DOCUMENT,
                    doc_id,
                    alpha,
                    beta,
                    tally.adjudicated,
                    staleness(tally.adjudicated, tally.outdated),
                )
            )
        seen_types = {d.doc_type.value for d in inputs.docs.values()}
        for doc_type in sorted(seen_types):
            agg = by_type[doc_type]
            alpha, beta = beta_posterior(agg.accurate, agg.bad)
            stats.append(
                ReliabilityStat(
                    ReliabilityScope.DOC_TYPE,
                    doc_type,
                    alpha,
                    beta,
                    agg.adjudicated,
                    staleness(agg.adjudicated, agg.outdated),
                )
            )
        return stats

    @staticmethod
    def _reliability_lookup(
        inputs: GraphInputs, stats: list[ReliabilityStat]
    ) -> Callable[[str], float]:
        by_doc = {s.scope_id: s for s in stats if s.scope is ReliabilityScope.DOCUMENT}
        by_type = {s.scope_id: s for s in stats if s.scope is ReliabilityScope.DOC_TYPE}

        def lookup(doc_id: str) -> float:
            doc = by_doc.get(doc_id)
            if doc is not None and doc.adjudicated_n >= MIN_ADJUDICATED:
                return beta_mean(doc.alpha, doc.beta)
            info = inputs.docs.get(doc_id)
            kind = by_type.get(info.doc_type.value) if info else None
            if kind is not None and kind.adjudicated_n >= MIN_ADJUDICATED:
                return beta_mean(kind.alpha, kind.beta)
            return PRIOR_RELIABILITY

        return lookup

    @staticmethod
    def _doc_updates(
        inputs: GraphInputs,
        judgements: dict[str, ClaimJudgement],
        stats: list[ReliabilityStat],
    ) -> dict[str, DocUpdate]:
        by_doc = {s.scope_id: s for s in stats if s.scope is ReliabilityScope.DOCUMENT}
        ended: dict[str, list[date]] = defaultdict(list)
        for claim in inputs.claims:
            judgement = judgements[claim.claim_id]
            if TimelineStatus.SUPERSEDED in judgement.statuses and judgement.ended_on:
                ended[claim.doc_id].append(judgement.ended_on)
        updates: dict[str, DocUpdate] = {}
        for doc_id, info in inputs.docs.items():
            stat = by_doc.get(doc_id)
            # An undated page whose claims match values from before a change cannot be newer
            # than that change: record the earliest such change as an upper bound.
            bound = min(ended[doc_id]) if info.doc_date is None and ended.get(doc_id) else None
            updates[doc_id] = DocUpdate(
                alpha=stat.alpha if stat else 1.0,
                beta=stat.beta if stat else 1.0,
                staleness=stat.staleness if stat else 0.0,
                adjudicated=stat.adjudicated_n if stat else 0,
                inferred_upper_bound=bound,
            )
        return updates

    # ------------------------------------------------------------------ fact states

    def _with_timeline(
        self,
        key: str,
        claims: list[Claim],
        events: list[ChangeEvent],
        points: list[TimelinePoint],
        judgements: dict[str, ClaimJudgement],
    ) -> tuple[FactState, Conflict | None, bool]:
        current = current_value(points)
        latest = max(points, key=lambda p: (p.effective, p.event_id))
        latest_event = next(e for e in events if e.event_id == latest.event_id)

        def has(claim: Claim, status: TimelineStatus) -> bool:
            return status in judgements[claim.claim_id].statuses

        winners = [c for c in claims if has(c, TimelineStatus.CONFIRMED)]
        outdated = [
            c
            for c in claims
            if has(c, TimelineStatus.SUPERSEDED) or has(c, TimelineStatus.STALE_ASSERTION)
        ]
        contradicted = [c for c in claims if has(c, TimelineStatus.CONTRADICTED)]
        previously = (
            f" (previously {latest_event.old_value_text})" if latest_event.old_value_text else ""
        )
        basis = (
            f"The changelog records that {latest_event.attribute or 'this'} changed to "
            f"{latest_event.new_value_text or (current.text if current else 'a new value')} "
            f"on {latest_event.effective_date.isoformat()}{previously}."
        )
        if outdated:
            stale_docs = sorted({c.doc_id for c in outdated})
            basis += f" Pages stating the earlier value are out of date: {', '.join(stale_docs)}."
        state = FactState(
            canonical_key=key,
            subject=claims[0].subject,
            attribute=claims[0].attribute,
            qualifiers=claims[0].qualifiers,
            current_value=current,
            status=ResolutionStatus.RESOLVED_BY_CHANGELOG,
            winning_claim_ids=tuple(c.claim_id for c in winners),
            superseded_claim_ids=tuple(c.claim_id for c in outdated),
            conflicting_claim_ids=tuple(c.claim_id for c in contradicted),
            basis_text=basis,
            confidence=0.95 if winners else 0.85,
        )
        conflict = None
        if outdated or contradicted:
            groups: dict[str, list[Claim]] = defaultdict(list)
            for claim in claims:
                groups[value_signature(claim.value)].append(claim)
            values = [
                ConflictValue(g[0].value_text, tuple(sorted({c.doc_id for c in g})))
                for g in groups.values()
            ]
            current_text = latest_event.new_value_text or (current.text if current else "")
            if current_text and not any(
                v.value_text.lower() == current_text.lower() for v in values
            ):
                values.append(ConflictValue(current_text, (latest_event.doc_id,)))
            conflict = Conflict(
                canonical_key=key,
                doc_ids=tuple(sorted({c.doc_id for c in claims} | {latest_event.doc_id})),
                values=tuple(values),
                resolved=True,
                basis="changelog",
                resolution=basis,
            )
        dated = [c for c in claims if c.asserted_at is not None]
        newest = max(dated, key=lambda c: (c.asserted_at or date.min, c.claim_id), default=None)
        return state, conflict, bool(newest and has(newest, TimelineStatus.CONFIRMED))

    def _by_support(
        self,
        key: str,
        claims: list[Claim],
        docs: dict[str, DocInfo],
        score: Callable[[str], float],
        judgements: dict[str, ClaimJudgement],
        events_by_id: dict[str, ChangeEvent],
    ) -> tuple[FactState, Conflict | None]:
        def independence(claim: Claim) -> str:
            return (docs[claim.doc_id].cluster if claim.doc_id in docs else None) or claim.doc_id

        # A claim the changelog has outdated (for example about something since removed) must not
        # compete on recency: it cannot win, and it is disclosed as out of date.
        outdated = [c for c in claims if _is_outdated(judgements[c.claim_id])]
        outdated_ids = {c.claim_id for c in outdated}
        live = [c for c in claims if c.claim_id not in outdated_ids]
        if outdated and not live:
            return self._removed_state(key, claims, judgements, events_by_id)
        everything, claims = claims, live

        signatures = _by_signature(claims)
        distinct_docs = {c.doc_id for c in claims}
        corroborated = any(len({c.doc_id for c in g}) > 1 for g in signatures.values())
        if (
            len(signatures) >= PER_ENTITY_MIN_VALUES
            and len(distinct_docs) >= PER_ENTITY_MIN_VALUES
            and not corroborated
        ):
            # Many pages, none agreeing with another: each is about a different entity.
            return self._per_entity_state(
                key, claims, "each page is about a different entity"
            ), None
        if (
            len(signatures) > 1
            and all(sig.startswith("text:") for sig in signatures)
            and not _is_forum(claims, docs)
        ):
            # Differently worded prose is not a measurable disagreement. Numbers, money,
            # durations and ranges (even compound fees) stay comparable and are not caught here.
            return (
                self._per_entity_state(
                    key, claims, "they are free-text descriptions, which are not comparable values"
                ),
                None,
            )
        if len(signatures) > 1 and len(distinct_docs) == 1 and not _is_forum(claims, docs):
            # One source stating several values distinguishes cases; sources are not disagreeing.
            return (
                self._per_entity_state(
                    key, claims, "a single document states each value for a different case"
                ),
                None,
            )

        evidence = [
            ClaimEvidence(
                claim_id=c.claim_id,
                doc_id=c.doc_id,
                value=c.value,
                asserted_at=c.asserted_at,
                reliability=score(c.doc_id),
                independence_key=independence(c),
            )
            for c in claims
        ]
        result = resolve_by_support(evidence, self._tau, self._half_life)
        winner_value: Value | None = None
        winners: list[Claim] = []
        others: list[Claim] = []
        for claim in claims:
            if result.winner is not None and value_signature(claim.value) == result.winner:
                winners.append(claim)
            else:
                others.append(claim)
        if winners:
            winner_value = max(winners, key=lambda c: (c.asserted_at or date.min, c.claim_id)).value
        listing = "; ".join(
            f"{group[0].value_text} in {', '.join(sorted({c.doc_id for c in group}))}"
            for group in signatures.values()
        )
        basis = f"{result.basis}. Stated: {listing}."
        if outdated:
            basis += (
                " Pages the changelog has outdated and which were not counted: "
                f"{', '.join(sorted({c.doc_id for c in outdated}))}."
            )
        state = FactState(
            canonical_key=key,
            subject=claims[0].subject,
            attribute=claims[0].attribute,
            qualifiers=claims[0].qualifiers,
            current_value=winner_value,
            status=result.status,
            winning_claim_ids=tuple(c.claim_id for c in winners),
            superseded_claim_ids=tuple(c.claim_id for c in outdated),
            conflicting_claim_ids=tuple(c.claim_id for c in others),
            basis_text=basis,
            confidence=result.confidence,
        )
        conflict = None
        by_value = _by_signature(everything)
        if len(by_value) > 1:
            resolved = result.status is ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT or (
                bool(outdated) and len(signatures) == 1
            )
            how = "changelog" if outdated and len(signatures) == 1 else "recency_and_support"
            conflict = Conflict(
                canonical_key=key,
                doc_ids=tuple(sorted({c.doc_id for c in everything})),
                values=tuple(
                    ConflictValue(g[0].value_text, tuple(sorted({c.doc_id for c in g})))
                    for g in by_value.values()
                ),
                resolved=resolved,
                basis=how if resolved else "unresolved",
                resolution=basis,
            )
        return state, conflict

    @staticmethod
    def _removed_state(
        key: str,
        claims: list[Claim],
        judgements: dict[str, ClaimJudgement],
        events_by_id: dict[str, ChangeEvent],
    ) -> tuple[FactState, Conflict]:
        """Every claim on this key was written about something the changelog later removed."""
        ended = [judgements[c.claim_id] for c in claims if judgements[c.claim_id].ended_by]
        removal = events_by_id.get(ended[0].ended_by or "") if ended else None
        when = f" on {removal.effective_date.isoformat()}" if removal else ""
        docs = ", ".join(sorted({c.doc_id for c in claims}))
        basis = (
            f"The changelog records that this was removed{when}, so what these pages say is out "
            f"of date: {docs}."
        )
        state = FactState(
            canonical_key=key,
            subject=claims[0].subject,
            attribute=claims[0].attribute,
            qualifiers=claims[0].qualifiers,
            current_value=None,
            status=ResolutionStatus.REMOVED,
            winning_claim_ids=(),
            superseded_claim_ids=tuple(c.claim_id for c in claims),
            conflicting_claim_ids=(),
            basis_text=basis,
            confidence=0.9,
        )
        conflict = Conflict(
            canonical_key=key,
            doc_ids=tuple(
                sorted({c.doc_id for c in claims} | ({removal.doc_id} if removal else set()))
            ),
            values=tuple(
                ConflictValue(g[0].value_text, tuple(sorted({c.doc_id for c in g})))
                for g in _by_signature(claims).values()
            ),
            resolved=True,
            basis="changelog",
            resolution=basis,
        )
        return state, conflict

    @staticmethod
    def _per_entity_state(key: str, claims: list[Claim], why: str) -> FactState:
        return FactState(
            canonical_key=key,
            subject=claims[0].subject,
            attribute=claims[0].attribute,
            qualifiers=claims[0].qualifiers,
            current_value=None,
            status=ResolutionStatus.PER_ENTITY,
            winning_claim_ids=(),
            superseded_claim_ids=(),
            conflicting_claim_ids=(),
            basis_text=(
                f"The values differ because {why}. These are separate facts, not a conflict."
            ),
            confidence=0.6,
        )

    @staticmethod
    def _from_events_alone(events: tuple[ChangeEvent, ...], have: set[str]) -> list[FactState]:
        """Keys the changelog covers but no page states (a removal, a deprecation, a new limit)."""
        grouped: dict[str, list[ChangeEvent]] = defaultdict(list)
        for event in events:
            if event.canonical_key and event.canonical_key not in have:
                grouped[event.canonical_key].append(event)
        states: list[FactState] = []
        for key, group in sorted(grouped.items()):
            ordered = sorted(group, key=lambda e: (e.effective_date, e.event_id))
            last = ordered[-1]
            if last.kind in _STATUS_KINDS:
                status = (
                    ResolutionStatus.DEPRECATED
                    if last.kind is ChangeKind.DEPRECATED
                    else ResolutionStatus.REMOVED
                )
                sunset = (
                    f", with sunset on {last.sunset_date.isoformat()}" if last.sunset_date else ""
                )
                basis = (
                    f"The changelog records that {last.subject} was {last.kind.value} "
                    f"on {last.effective_date.isoformat()}{sunset}."
                )
                value = None
            elif last.new_value is not None:
                status = ResolutionStatus.RESOLVED_BY_CHANGELOG
                value = last.new_value
                basis = (
                    f"The changelog records that {last.attribute or last.subject} changed to "
                    f"{last.new_value_text} on {last.effective_date.isoformat()}."
                )
            else:
                continue
            states.append(
                FactState(
                    canonical_key=key,
                    subject=last.subject,
                    attribute=last.attribute or "",
                    qualifiers=last.scope,
                    current_value=value,
                    status=status,
                    winning_claim_ids=(),
                    superseded_claim_ids=(),
                    conflicting_claim_ids=(),
                    basis_text=basis,
                    confidence=0.9,
                )
            )
        return states

    @staticmethod
    def _timeline_issues(events: tuple[ChangeEvent, ...]) -> list[str]:
        by_key: dict[tuple[str, Qualifiers], list[TimelinePoint]] = defaultdict(list)
        for event in events:
            point = _point(event)
            if point and event.group_id:
                by_key[(event.group_id, event.scope)].append(point)
        issues: list[str] = []
        for (group, scope), points in sorted(by_key.items()):
            issues.extend(
                f"{group} {dict(scope)}: {issue}" for issue in timeline_inconsistencies(points)
            )
        return issues


def _by_signature(claims: list[Claim]) -> dict[str, list[Claim]]:
    groups: dict[str, list[Claim]] = defaultdict(list)
    for claim in claims:
        groups[value_signature(claim.value)].append(claim)
    return dict(sorted(groups.items()))


def _relation(
    kind: RelationType, claim: Claim, event_id: str, judgement: ClaimJudgement
) -> Relation:
    ended = f", replaced on {judgement.ended_on.isoformat()}" if judgement.ended_on else ""
    return Relation(
        relation_type=kind,
        src_claim_id=claim.claim_id,
        dst_claim_id=None,
        dst_event_id=event_id,
        basis=f"{kind.value}: claim asserted {claim.asserted_at or 'undated'}{ended}",
        method="timeline",
    )


# --------------------------------------------------------------------------- timeline coherence


def _names_same_thing(a: str, b: str) -> bool:
    """Two subjects name the same thing when one's words contain the other's ("instant payout
    fee" and "instant payouts")."""
    wa, wb = set(normalise_phrase(a).split()), set(normalise_phrase(b).split())
    return bool(wa) and bool(wb) and (wa <= wb or wb <= wa)


SEPARATED = "~"  # marks the group of a claim moved out of a group it did not belong to


def was_separated(claim: Claim) -> bool:
    return SEPARATED in (claim.group_id or "")


def separate_off_timeline_claims(inputs: GraphInputs) -> GraphInputs:
    """Move a claim out of a group whose changelog history it does not belong to.

    Canonical grouping is done once, at ingest, by text similarity a model confirmed; it can join
    two properties that are only worded alike ("API key old key retention" with "API request
    log retention"). The changelog gives an independent check. In a group whose recorded changes
    other claims do follow (they state an old or new value), a claim that states none of those
    values *and* names a different thing from every claim that does is not part of that history:
    it gets a group of its own. Nothing is merged, and a claim naming the same thing is never
    moved, so a real disagreement stays a disagreement. Applying this twice changes nothing.
    """
    events_by_group: dict[str, list[ChangeEvent]] = defaultdict(list)
    for event in inputs.events:
        if event.group_id and event.kind in _VALUE_KINDS:
            events_by_group[event.group_id].append(event)
    claims_by_group: dict[str, list[Claim]] = defaultdict(list)
    for claim in inputs.claims:
        if claim.group_id:
            claims_by_group[claim.group_id].append(claim)

    moved: dict[str, Claim] = {}
    for group, events in events_by_group.items():
        members = claims_by_group.get(group, [])
        anchored = [c for c in members if any(_states_event_value(c, e) for e in events)]
        if not anchored:
            continue
        for claim in members:
            if claim in anchored:
                continue
            if any(_names_same_thing(claim.subject, a.subject) for a in anchored):
                continue
            own_group = f"{group}{SEPARATED}{normalise_phrase(claim.subject).replace(' ', '-')}"
            moved[claim.claim_id] = replace(
                claim,
                group_id=own_group,
                canonical_key=canonical_key(own_group, claim.qualifiers),
            )
    if not moved:
        return inputs
    claims = tuple(moved.get(c.claim_id, c) for c in inputs.claims)
    return replace(inputs, claims=claims)

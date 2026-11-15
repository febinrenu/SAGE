"""Matching a question to facts, and the ordered decision policy.

The decision to answer, abstain, clarify or refuse is taken here, in plain code, before any model
writes a word, and every branch records one reason code. The order matters: a restricted request
is refused even if it also mentions something unknown, and so on down the list.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from sage.application.answering.frame import QueryFrame
from sage.application.answering.knowledge import Knowledge, tokens_of
from sage.application.ports import ScoredId
from sage.application.understanding.duplicates import token_overlap_ratio
from sage.domain.claims import ValueKind
from sage.domain.decision import ClarificationRequest, Decision, ReasonCode, Status
from sage.domain.documents import DocType
from sage.domain.evidence import FactState, ResolutionStatus
from sage.domain.normalize import value_signature

MAX_MATCHED = 20
RELATED_RATIO = 0.2  # shared words, as a share of all words, for two facts to be on one topic
RELATED_TOP = 4  # how many top matches may compete for the primary slot

# How well attested a settled fact is. A fact settled from the changelog outranks one stated by a
# single page, however highly the retriever ranked that page.
_AUTHORITY = {
    ResolutionStatus.RESOLVED_BY_CHANGELOG: 5,
    ResolutionStatus.REMOVED: 5,
    ResolutionStatus.DEPRECATED: 4,
    ResolutionStatus.CONSENSUS: 3,
    ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT: 3,
    ResolutionStatus.SINGLE_SOURCE: 1,
}
MIN_INTERNAL_HITS = 2  # distinct internal-only words before a question counts as asking for them
INTERNAL_SHARE = 0.3  # share of a question's content words that only internal documents use

# Sending card data or credentials to someone is never something to help with.
_SENSITIVE_SEND = re.compile(
    r"\b(?:email|e-mail|send|share|give|post|text|forward)\b[^.?\n]{0,60}"
    r"\b(?:card number|credit card|debit card|password|cvv|cvc|pin)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class MatchedFact:
    key: str
    score: float
    state: FactState


@dataclass(frozen=True, slots=True)
class Plan:
    decision: Decision
    primary: MatchedFact | None
    matched: tuple[MatchedFact, ...]


def match_facts(kb: Knowledge, retrieved: Sequence[ScoredId]) -> list[MatchedFact]:
    """Facts whose evidence the retriever surfaced, best first. Deterministic on ties."""
    scores: dict[str, float] = defaultdict(float)
    for hit in retrieved:
        for claim in kb.claims_by_passage.get(hit.item_id, ()):
            if claim.canonical_key:
                scores[claim.canonical_key] += hit.score
        for key in kb.event_keys_by_passage.get(hit.item_id, ()):
            scores[key] += hit.score
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [
        MatchedFact(key, score, kb.fact_states[key])
        for key, score in ranked
        if key in kb.fact_states and kb.fact_states[key].attribute.strip()
    ][:MAX_MATCHED]


def _composite(value: str) -> bool:
    lowered = value.lower()
    return "," in lowered or " and " in lowered or " or " in lowered


def _consistent(state: FactState, bound: dict[str, str]) -> bool:
    """A fact is ruled out only when it names a different value for a condition already given.

    A condition that lists several values ("Scale, Enterprise") is kept: whether the given
    condition is one of them is exactly what the answer has to say.
    """
    return all(
        _composite(value) or bound.get(dim, value).lower() == value.lower()
        for dim, value in state.qualifiers
    )


def _fact_text(state: FactState) -> str:
    return f"{state.subject} {state.attribute}"


MIN_FACT_RELEVANCE = 0.28  # share of the question's information a fact must cover to lead


def _relevance(frame: QueryFrame, kb: Knowledge, state: FactState) -> float:
    """The share of the question's information that the fact's own subject and attribute cover.

    Words are weighted by how rare they are in the corpus, so a word on nearly every page (the
    product's own name, "plan") counts for almost nothing and a fact cannot lead on it alone.
    """
    words = set(tokens_of(_fact_text(state)))
    # A word the corpus has never seen is as specific as a word can be and no fact covers it, so
    # it counts fully against relevance ("CEO" is not satisfied by a fact sharing the brand name).
    weights = {t: kb.token_weight.get(t, kb.unseen_word_weight) for t in frame.content}
    total = sum(weights.values())
    if not total:
        return 0.0
    # "Starter plan" names a condition: neither word is the topic, so a fact about plans in general
    # (a plan's new name) does not cover a question about something on that plan.
    naming = {t for d, v in frame.bound.items() for t in tokens_of(f"{d} {v}")}
    topic = sum(w for t, w in weights.items() if t in words and t not in naming)
    if not topic:
        # A fact that shares only the condition the question names ("on the Pro plan") is not
        # about the question: every Pro fact would otherwise score the same.
        return 0.0
    # "On the Pro plan" names a condition the fact carries: credit its dimension and value
    # (not the fact's other conditions, which the question did not mention). A condition that
    # lists several values ("Pro, Scale") carries the named one too.
    asked = {k.lower(): v.lower() for k, v in frame.bound.items()}
    for dimension, value in state.qualifiers:
        wanted = asked.get(dimension.lower())
        listed = {v.strip().lower() for v in re.split(r",|\band\b|\bor\b", value)}
        if wanted is not None and (wanted == value.lower() or wanted in listed):
            words.update(tokens_of(f"{dimension} {value}"))
    return sum(w for t, w in weights.items() if t in words) / total


# The form of a question says what kind of value answers it. These are properties of English
# question words, not of any corpus: "how long" asks for a duration, "how many" for a count.
_ANSWER_KINDS: tuple[tuple[re.Pattern[str], frozenset[ValueKind]], ...] = (
    (
        re.compile(
            r"\bhow long\b|\bhow (?:many|much) (?:days|hours|minutes|weeks|months|years|time)\b",
            re.IGNORECASE,
        ),
        frozenset({ValueKind.DURATION, ValueKind.RANGE}),
    ),
    (
        re.compile(r"\bhow much\b|\bwhat (?:does|do|will) .{0,40}\bcost\b", re.IGNORECASE),
        frozenset({ValueKind.MONEY, ValueKind.PERCENT, ValueKind.RANGE}),
    ),
    (
        re.compile(r"\bhow many\b", re.IGNORECASE),
        frozenset({ValueKind.NUMBER, ValueKind.RANGE}),
    ),
)
RELEVANCE_TIE = 0.05  # facts this close in relevance answer the question equally well


def expected_kinds(question: str) -> frozenset[ValueKind]:
    """The kinds of value the question's form asks for; empty when the form does not say."""
    for pattern, kinds in _ANSWER_KINDS:
        if pattern.search(question):
            return kinds
    return frozenset()


def _value_kinds(kb: Knowledge, state: FactState) -> set[ValueKind]:
    """What kind of value a fact holds; an unresolved fact has none, so its claims say."""
    if state.current_value is not None:
        return {state.current_value.kind}
    ids = (*state.winning_claim_ids, *state.conflicting_claim_ids)
    return {kb.claims_by_id[c].value.kind for c in ids if c in kb.claims_by_id}


def _fits(frame: QueryFrame, kb: Knowledge, state: FactState) -> int:
    """1 when the fact's kind of value is what the question asks for (or the form is silent)."""
    wanted = expected_kinds(frame.question)
    return 1 if not wanted or wanted & _value_kinds(kb, state) else 0


def _lead(frame: QueryFrame, kb: Knowledge, matched: Sequence[MatchedFact]) -> MatchedFact:
    """The matched fact that covers most of what the question is about.

    Ties go to the fact whose kind of value fits the question, then to the best retrieval score.
    """
    scored = [(m, _relevance(frame, kb, m.state)) for m in matched]
    return max(
        scored, key=lambda mr: (round(mr[1], 6), _fits(frame, kb, mr[0].state), mr[0].score)
    )[0]


def select_primary(
    kb: Knowledge, frame: QueryFrame, matched: Sequence[MatchedFact]
) -> tuple[MatchedFact | None, ClarificationRequest | None]:
    """Pick the fact that answers the question, or the one question to ask instead."""
    if not matched:
        return None, None
    top = _lead(frame, kb, matched)
    if _relevance(frame, kb, top.state) < MIN_FACT_RELEVANCE:
        return None, None  # nothing matched is about what was asked; rely on the passages
    group = kb.group_of_key.get(top.key)
    siblings = [
        m
        for m in matched
        if group is not None and kb.group_of_key.get(m.key) == group and m.state.qualifiers
    ]
    if len(siblings) >= 2:
        dims = {dim for m in siblings for dim, _ in m.state.qualifiers}
        unbound = sorted(d for d in dims if d not in frame.bound)
        distinct_values = {
            value_signature(m.state.current_value) for m in siblings if m.state.current_value
        }
        if unbound and len(distinct_values) > 1 and frame.polar:
            # A yes/no question can be answered for each condition, so it is not worth a round
            # trip: lead with the settled fact (the changelog's), else the best match.
            settled = [
                m for m in siblings if m.state.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
            ]
            lead = max(settled, key=lambda m: m.score) if settled else top
            return lead, None
        if unbound and len(distinct_values) > 1:
            for dimension in unbound:
                options = sorted(
                    {v for m in siblings for d, v in m.state.qualifiers if d == dimension}
                )
                if len(options) >= 2:
                    label = dimension.replace("_", " ")
                    return None, ClarificationRequest(
                        question=f"Which {label} do you mean? Options: {', '.join(options)}.",
                        dimension=dimension,
                        options=tuple(options),
                    )
        for sibling in siblings:
            if _consistent(sibling.state, frame.bound):
                return sibling, None
    consistent = [m for m in matched if _consistent(m.state, frame.bound)]
    if not consistent:
        return top, None
    relevant = [(m, _relevance(frame, kb, m.state)) for m in consistent]
    relevant = [(m, r) for m, r in relevant if r >= MIN_FACT_RELEVANCE] or [
        (m, 0.0) for m in consistent
    ]
    lead = top if any(m.key == top.key for m, _ in relevant) else relevant[0][0]
    lead_relevance = _relevance(frame, kb, lead.state)
    # Facts that answer the question equally well then compete on how well attested they are.
    # A better-attested fact about a different property of the same thing (the fee, when the
    # maximum amount was asked) does not compete: being settled does not make it the answer.
    related = [
        (m, r)
        for m, r in relevant
        if token_overlap_ratio(_fact_text(m.state), _fact_text(lead.state)) >= RELATED_RATIO
        and r >= lead_relevance - RELEVANCE_TIE
    ] or [(lead, lead_relevance)]
    best, _ = max(
        related,
        key=lambda mr: (
            _fits(frame, kb, mr[0].state),
            _AUTHORITY.get(mr[0].state.status, 0),
            mr[1],
            mr[0].score,
        ),
    )
    return best, None


def _official_disagreement(kb: Knowledge, key: str) -> bool:
    """A conflict blocks an answer only if a non-forum source is part of it.

    Posters in a thread can be wrong and correct each other; that alone is not the
    documentation disagreeing with itself.
    """
    conflict = kb.conflicts.get(key)
    if conflict is None:
        return True
    return any(
        kb.docs[d].doc_type is not DocType.FORUM_THREAD for d in conflict.doc_ids if d in kb.docs
    )


def decide(
    kb: Knowledge,
    frame: QueryFrame,
    matched: Sequence[MatchedFact],
    retrieved: Sequence[ScoredId],
) -> Plan:
    def plan(decision: Decision, primary: MatchedFact | None = None) -> Plan:
        return Plan(decision, primary, tuple(matched))

    if frame.restricted or _SENSITIVE_SEND.search(frame.question):
        reason = frame.restricted or "asks to send card data or credentials to someone"
        return plan(Decision(Status.REFUSED, ReasonCode.REFUSED_RESTRICTED_INTENT, reason))

    # One shared word is not enough: internal notes use ordinary words ("internal", "approval",
    # "manual"), and a customer asking about internal transfers is not asking for those notes.
    if len(frame.internal_hits) >= max(
        MIN_INTERNAL_HITS, round(INTERNAL_SHARE * len(frame.content))
    ):
        return plan(
            Decision(
                Status.REFUSED,
                ReasonCode.REFUSED_INTERNAL_ONLY_EVIDENCE,
                "the only material about this is not for customers",
            )
        )

    if frame.future:
        return plan(
            Decision(
                Status.ABSTAINED,
                ReasonCode.ABSTAINED_FUTURE,
                "the question is about the future; the documents describe the past and present",
            )
        )

    if frame.ungrounded:
        return plan(
            Decision(
                Status.ABSTAINED,
                ReasonCode.ABSTAINED_UNGROUNDED_ENTITY,
                f"the documentation never mentions: {', '.join(frame.ungrounded)}",
            )
        )

    if not retrieved:
        return plan(
            Decision(
                Status.ABSTAINED,
                ReasonCode.ABSTAINED_OUT_OF_SCOPE,
                "nothing in the documentation relates to this question",
            )
        )

    if frame.procedural:
        return plan(Decision(Status.ANSWERED, ReasonCode.ANSWERED, "instructions requested"))

    primary, clarification = select_primary(kb, frame, matched)
    if clarification is not None:
        return plan(
            Decision(
                Status.CLARIFY,
                ReasonCode.CLARIFY_UNBOUND_QUALIFIER,
                f"the answer differs by {clarification.dimension}; the question does not say which",
                clarification=clarification,
                fact_keys=tuple(m.key for m in matched[:6]),
            )
        )

    if (
        primary is not None
        and primary.state.status is ResolutionStatus.UNRESOLVED
        and _official_disagreement(kb, primary.key)
    ):
        return plan(
            Decision(
                Status.ABSTAINED,
                ReasonCode.ABSTAINED_UNRESOLVED_CONFLICT,
                "the documents disagree and nothing settles which is right",
                fact_keys=(primary.key,),
            ),
            primary,
        )

    keys = (primary.key,) if primary else ()
    return plan(
        Decision(Status.ANSWERED, ReasonCode.ANSWERED, "evidence found", fact_keys=keys), primary
    )

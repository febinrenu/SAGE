"""Evidence insights: the judgement behind the answers, shaped for the inspection API.

Everything here reads the same in-memory `Knowledge` that answers questions, so what the
inspection views show (a conflict, why a page is out of date, how reliable a document type is)
is exactly what the answers relied on. Knowledge is built from public documents only.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

from sage.application.answering.examples import TrialFor, suggest
from sage.application.answering.knowledge import Knowledge
from sage.domain.changes import ChangeEvent
from sage.domain.claims import Claim
from sage.domain.evidence import Conflict, FactState, Relation
from sage.domain.reliability import ReliabilityScope, ReliabilityStat

JsonObject = dict[str, Any]


def _iso(value: Any) -> str | None:
    return value.isoformat() if value else None


def _qualifiers(pairs: Any) -> list[list[str]]:
    return [[str(k), str(v)] for k, v in pairs]


def _event(event: ChangeEvent) -> JsonObject:
    return {
        "event_id": event.event_id,
        "effective_date": event.effective_date.isoformat(),
        "kind": event.kind.value,
        "subject": event.subject,
        "attribute": event.attribute,
        "scope": _qualifiers(event.scope),
        "old_value": event.old_value_text,
        "new_value": event.new_value_text,
        "sunset_date": _iso(event.sunset_date),
        "passage_id": event.passage_id,
        "doc_id": event.doc_id,
        "fact_key": event.canonical_key,
    }


def _relation(relation: Relation) -> JsonObject:
    return {
        "type": relation.relation_type.value,
        "from_claim_id": relation.src_claim_id,
        "to_claim_id": relation.dst_claim_id,
        "to_event_id": relation.dst_event_id,
        "basis": relation.basis,
    }


def _claim(claim: Claim, role: str, statuses: list[str]) -> JsonObject:
    return {
        "claim_id": claim.claim_id,
        "passage_id": claim.passage_id,
        "doc_id": claim.doc_id,
        "fact_key": claim.canonical_key,
        "subject": claim.subject,
        "attribute": claim.attribute,
        "qualifiers": _qualifiers(claim.qualifiers),
        "value_text": claim.value_text,
        "asserted_at": _iso(claim.asserted_at),
        "role": role,
        "timeline": statuses,
    }


def _conflict(conflict: Conflict, state: FactState | None) -> JsonObject:
    return {
        "fact_key": conflict.canonical_key,
        "subject": state.subject if state else "",
        "attribute": state.attribute if state else "",
        "qualifiers": _qualifiers(state.qualifiers) if state else [],
        "fact_status": state.status.value if state else "",
        "status": "resolved" if conflict.resolved else "unresolved",
        "basis": conflict.basis,
        "resolution": conflict.resolution,
        "doc_ids": list(conflict.doc_ids),
        "values": [{"value": v.value_text, "doc_ids": list(v.doc_ids)} for v in conflict.values],
    }


def _reliability(stat: ReliabilityStat) -> JsonObject:
    return {
        "scope_id": stat.scope_id,
        "alpha": stat.alpha,
        "beta": stat.beta,
        "mean": stat.mean,
        "adjudicated": stat.adjudicated_n,
        "staleness": stat.staleness,
    }


def _role(state: FactState | None, claim_id: str) -> str:
    if state is None:
        return "unkeyed"
    if claim_id in state.winning_claim_ids:
        return "winning"
    if claim_id in state.superseded_claim_ids:
        return "superseded"
    if claim_id in state.conflicting_claim_ids:
        return "conflicting"
    return "supporting"


class KnowledgeInsights:
    """Implements `EvidenceInsights` over the answering knowledge (loaded lazily, shared)."""

    def __init__(self, knowledge: Callable[[], Knowledge], trial: TrialFor | None = None) -> None:
        self._knowledge = knowledge
        self._trial = trial
        self._examples: list[JsonObject] | None = None

    def examples(self) -> list[JsonObject]:
        """Questions to try, each checked against the decision step (computed once)."""
        if self._trial is None:
            return []
        if self._examples is None:
            kb = self._knowledge()
            self._examples = [
                {"question": e.question, "shows": e.shows, "expect": e.expect}
                for e in suggest(kb, self._trial)
            ]
        return self._examples

    def _relations_by_claim(self, kb: Knowledge) -> dict[str, list[Relation]]:
        found: dict[str, list[Relation]] = defaultdict(list)
        for relation in kb.graph.relations:
            found[relation.src_claim_id].append(relation)
        return found

    def summary(self) -> JsonObject:
        kb = self._knowledge()
        statuses = Counter(state.status.value for state in kb.fact_states.values())
        resolved = sum(1 for c in kb.conflicts.values() if c.resolved)
        agreeing, keyed = kb.graph.corroboration
        return {
            "claims": len(kb.claims),
            "change_events": len(kb.events),
            "aliases": len(kb.aliases.aliases),
            "fact_states": len(kb.fact_states),
            "fact_states_by_status": dict(sorted(statuses.items())),
            "conflicts": {"resolved": resolved, "unresolved": len(kb.conflicts) - resolved},
            "anchor_check": {"agreeing": agreeing, "keys": keyed},
        }

    def conflicts(self, status: str | None = None) -> list[JsonObject]:
        kb = self._knowledge()
        rows = [
            _conflict(conflict, kb.fact_states.get(key))
            for key, conflict in sorted(kb.conflicts.items())
        ]
        if status:
            rows = [row for row in rows if row["status"] == status]
        # Unresolved disagreements first: they are the ones a reader must weigh themselves.
        return sorted(rows, key=lambda row: (row["status"] != "unresolved", row["fact_key"]))

    def fact_trail(self, key: str) -> JsonObject | None:
        """How a fact was settled: the relations between its claims and the changes behind it."""
        kb = self._knowledge()
        state = kb.fact_states.get(key)
        if state is None:
            return None
        claim_ids = {c.claim_id for c in kb.claims_by_key.get(key, ())}
        relations = [_relation(r) for r in kb.graph.relations if r.src_claim_id in claim_ids]
        events = sorted(kb.events_by_key.get(key, ()), key=lambda e: e.effective_date)
        conflict = kb.conflicts.get(key)
        return {
            "relations": relations,
            "events": [_event(e) for e in events],
            "conflict": _conflict(conflict, state) if conflict else None,
            "current_value_text": _current_text(kb, state),
        }

    def changes(self) -> JsonObject:
        kb = self._knowledge()
        events = sorted(kb.events, key=lambda e: (e.effective_date, e.event_id))
        aliases = [
            {
                "alias": a.alias,
                "entity": a.entity,
                "valid_from": a.valid_from.isoformat(),
                "source_event_id": a.source_event_id,
            }
            for a in sorted(kb.aliases.aliases, key=lambda a: (a.valid_from, a.alias))
        ]
        return {"events": [_event(e) for e in events], "aliases": aliases}

    def reliability(self) -> JsonObject:
        kb = self._knowledge()
        by_type = [
            _reliability(s) for s in kb.graph.reliability if s.scope is ReliabilityScope.DOC_TYPE
        ]
        by_document = [
            {**_reliability(s), "title": kb.docs[s.scope_id].title if s.scope_id in kb.docs else ""}
            for s in kb.graph.reliability
            if s.scope is ReliabilityScope.DOCUMENT and s.scope_id in kb.docs
        ]
        agreeing, keyed = kb.graph.corroboration
        return {
            "by_type": sorted(by_type, key=lambda r: -r["mean"]),
            "by_document": sorted(by_document, key=lambda r: (-r["adjudicated"], r["scope_id"])),
            "anchor_check": {
                "agreeing": agreeing,
                "keys": keyed,
                "share": agreeing / keyed if keyed else None,
                "timeline_inconsistencies": len(kb.graph.timeline_issues),
            },
        }

    def document_claims(self, doc_id: str) -> list[JsonObject]:
        kb = self._knowledge()
        relations = self._relations_by_claim(kb)
        claims = sorted(
            (c for c in kb.claims if c.doc_id == doc_id), key=lambda c: (c.passage_id, c.claim_id)
        )
        rows = []
        for claim in claims:
            state = kb.fact_states.get(claim.canonical_key or "")
            statuses = sorted({r.relation_type.value for r in relations.get(claim.claim_id, [])})
            rows.append(_claim(claim, _role(state, claim.claim_id), statuses))
        return rows


def _current_text(kb: Knowledge, state: FactState) -> str | None:
    """The current value as a source wrote it (normalised values are lower-cased)."""
    for claim_id in state.winning_claim_ids:
        claim = kb.claims_by_id.get(claim_id)
        if claim:
            return claim.value_text
    events = sorted(kb.events_by_key.get(state.canonical_key, ()), key=lambda e: e.effective_date)
    latest = next((e.new_value_text for e in reversed(events) if e.new_value_text), None)
    if latest:
        return latest
    return state.current_value.text if state.current_value else None

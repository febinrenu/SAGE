"""The read model the answering pipeline reasons over: public evidence only, held in memory.

Everything here is derived from the stored claim layer with the same pure graph code that built
the source-quality layer, so there is one source of truth. Internal documents and quarantined text
never enter: the loader only ever receives public passages and public claims.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from sage.application.understanding.build_graph import (
    BuildEvidenceGraph,
    separate_off_timeline_claims,
)
from sage.application.understanding.entities import AliasTable, build_alias_table
from sage.application.understanding.graph_types import DocInfo, EvidenceGraph, GraphInputs
from sage.domain.changes import ChangeEvent
from sage.domain.claims import Claim, EnumerationClaim
from sage.domain.documents import DocType
from sage.domain.evidence import Conflict, FactState

_WORD = re.compile(r"[a-z0-9]+")


def stem(word: str) -> str:
    """A light, language-general stem so plurals and simple inflections compare equal."""
    for long, short in (("ability", "able"), ("ibility", "ible")):
        if word.endswith(long) and len(word) > len(long) + 2:
            return word[: -len(long)] + short  # "availability" compares equal to "available"
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


# An API path ("/v1/charges", "v2/refunds"): it names one thing exactly, so it is also kept whole.
# It starts with a slash or a version segment, which plain prose ("and/or", "€49/month") never does.
_IDENTIFIER = re.compile(r"(?:(?<![\w/])/|(?<![\w/])(?=v\d+/))([a-z0-9_]+(?:/[a-z0-9_{}]+)*)")


def identifiers_of(text: str) -> list[str]:
    return [m.group(1) for m in _IDENTIFIER.finditer(text.lower())]


def tokens_of(text: str) -> list[str]:
    """Stemmed words, then any API paths whole (so "/v1/charges" is not just "v1" and "charges")."""
    lowered = text.lower()
    return [stem(w) for w in _WORD.findall(lowered)] + identifiers_of(lowered)


@dataclass(frozen=True, slots=True)
class KnowledgePassage:
    passage_id: str
    doc_id: str
    title: str
    doc_type: DocType
    doc_date: date | None
    text: str  # verbatim, what a citation quotes
    indexable_text: str  # with any quarantined sentence removed
    heading_path: tuple[str, ...]
    reliability: float
    staleness: float


@dataclass(frozen=True, slots=True)
class KnowledgeData:
    """What the repository supplies besides the graph inputs."""

    passages: tuple[KnowledgePassage, ...]
    enumerations: tuple[EnumerationClaim, ...]
    internal_terms: frozenset[str] = frozenset()  # words only internal documents use
    common_words: frozenset[str] = frozenset()  # ordinary English, whatever the corpus says


@dataclass(slots=True)
class Knowledge:
    passages: dict[str, KnowledgePassage]
    claims: tuple[Claim, ...]
    events: tuple[ChangeEvent, ...]
    docs: dict[str, DocInfo]
    graph: EvidenceGraph
    enumerations: tuple[EnumerationClaim, ...]
    aliases: AliasTable
    fact_states: dict[str, FactState] = field(default_factory=dict)
    conflicts: dict[str, Conflict] = field(default_factory=dict)
    claims_by_key: dict[str, list[Claim]] = field(default_factory=dict)
    claims_by_passage: dict[str, list[Claim]] = field(default_factory=dict)
    claims_by_id: dict[str, Claim] = field(default_factory=dict)
    event_keys_by_passage: dict[str, list[str]] = field(default_factory=dict)
    events_by_key: dict[str, list[ChangeEvent]] = field(default_factory=dict)
    events_by_id: dict[str, ChangeEvent] = field(default_factory=dict)
    group_of_key: dict[str, str] = field(default_factory=dict)
    qualifier_values: dict[str, set[str]] = field(default_factory=dict)
    vocabulary: frozenset[str] = frozenset()
    vocabulary_prefixes: frozenset[str] = frozenset()
    token_weight: dict[str, float] = field(default_factory=dict)
    unseen_word_weight: float = 1.0
    internal_terms: frozenset[str] = frozenset()
    common_words: frozenset[str] = frozenset()
    newest_year: int = 0


def build_knowledge(
    inputs: GraphInputs,
    data: KnowledgeData,
    *,
    tau_margin: float,
    half_life_days: int,
) -> Knowledge:
    # The same regrouping the graph applies, so claims are indexed under the keys it uses.
    inputs = separate_off_timeline_claims(inputs)
    graph = BuildEvidenceGraph(None, tau_margin=tau_margin, half_life_days=half_life_days).build(
        inputs
    )
    aliases = build_alias_table(inputs.events)
    kb = Knowledge(
        passages={p.passage_id: p for p in data.passages},
        claims=inputs.claims,
        events=inputs.events,
        docs=inputs.docs,
        graph=graph,
        enumerations=data.enumerations,
        aliases=aliases,
    )
    kb.fact_states = {s.canonical_key: s for s in graph.fact_states}
    kb.conflicts = {c.canonical_key: c for c in graph.conflicts}

    by_key: dict[str, list[Claim]] = defaultdict(list)
    by_passage: dict[str, list[Claim]] = defaultdict(list)
    qualifier_values: dict[str, set[str]] = defaultdict(set)
    for claim in inputs.claims:
        kb.claims_by_id[claim.claim_id] = claim
        by_passage[claim.passage_id].append(claim)
        if claim.canonical_key:
            by_key[claim.canonical_key].append(claim)
            if claim.group_id:
                kb.group_of_key[claim.canonical_key] = claim.group_id
        for dimension, value in claim.qualifiers:
            qualifier_values[dimension].add(aliases.resolve(value))
    events_by_passage: dict[str, list[str]] = defaultdict(list)
    events_by_key: dict[str, list[ChangeEvent]] = defaultdict(list)
    for event in inputs.events:
        if event.canonical_key:
            events_by_passage[event.passage_id].append(event.canonical_key)
            events_by_key[event.canonical_key].append(event)
            if event.group_id:
                kb.group_of_key.setdefault(event.canonical_key, event.group_id)
        for dimension, value in event.scope:
            qualifier_values[dimension].add(aliases.resolve(value))
    # A change can settle a key it is not filed under (a claim linked by what it states rather
    # than by its group), so index each event under the keys of the claims it judged as well.
    event_lookup = {e.event_id: e for e in inputs.events}
    for relation in graph.relations:
        linked = kb.claims_by_id.get(relation.src_claim_id)
        changed = event_lookup.get(relation.dst_event_id or "")
        if linked and linked.canonical_key and changed:
            known = events_by_key[linked.canonical_key]
            if all(e.event_id != changed.event_id for e in known):
                known.append(changed)
    kb.claims_by_key, kb.claims_by_passage = dict(by_key), dict(by_passage)
    kb.events_by_id = {e.event_id: e for e in inputs.events}
    kb.event_keys_by_passage, kb.events_by_key = dict(events_by_passage), dict(events_by_key)
    kb.qualifier_values = dict(qualifier_values)

    vocabulary: set[str] = set()
    for passage in data.passages:
        vocabulary.update(tokens_of(f"{passage.title} {passage.indexable_text}"))
    vocabulary.update(tokens_of(" ".join(a.alias for a in aliases.aliases)))
    vocabulary.update(tokens_of(" ".join(a.entity for a in aliases.aliases)))
    kb.vocabulary = frozenset(vocabulary)
    kb.token_weight = _inverse_document_frequency(data.passages)
    kb.unseen_word_weight = math.log(len(data.passages) + 1)  # the most specific a word can be
    # An abbreviation ("docs") is grounded when it begins a word the corpus does use.
    kb.vocabulary_prefixes = frozenset(w[:n] for w in vocabulary for n in range(3, min(len(w), 9)))
    kb.internal_terms = data.internal_terms - kb.vocabulary
    kb.common_words = data.common_words
    years = [d.doc_date.year for d in inputs.docs.values() if d.doc_date]
    years += [e.effective_date.year for e in inputs.events]
    kb.newest_year = max(years, default=0)
    return kb


def _inverse_document_frequency(passages: tuple[KnowledgePassage, ...]) -> dict[str, float]:
    """How informative each word is: rare words weigh more, words on every page weigh ~nothing."""
    frequency: dict[str, int] = defaultdict(int)
    for passage in passages:
        for token in set(tokens_of(f"{passage.title} {passage.indexable_text}")):
            frequency[token] += 1
    total = max(len(passages), 1)
    return {token: math.log((total + 1) / (count + 1)) for token, count in frequency.items()}


class KnowledgeRepository(Protocol):
    """Supplies the passages, enumerations and internal-only vocabulary for the read model."""

    def load_knowledge_data(self) -> KnowledgeData: ...

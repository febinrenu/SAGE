"""Retrieval-only evaluation: does the evidence pack contain the right documents?

It needs no answering pipeline. For every question that names gold documents it asks the
retriever for the top ``k`` passages and checks which documents they come from. This is the
retrieval ablation the brief asks for (BM25 only, dense only, hybrid) and it is deterministic.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sage.application.ports import Retriever

from .gold import GoldItem


def doc_of(passage_id: str) -> str:
    """Passage ids are ``<doc_id>#p<ordinal>``; the document id is everything before ``#``."""
    return passage_id.rsplit("#", 1)[0]


@dataclass(frozen=True)
class Probe:
    id: str
    split: str
    level: str
    question: str
    recall: bool | None  # a required source was retrieved
    full_recall: float | None  # share of the acceptable sources retrieved
    both_versions: bool | None  # a current and a superseded source were both retrieved
    rank_of_first_gold: int | None
    retrieved_docs: tuple[str, ...]
    latency_ms: float = 0.0
    stable: bool = True  # a second identical call returned exactly the same passages


def probe_item(item: GoldItem, retriever: Retriever, k: int) -> Probe:
    """Retrieve for the question, with earlier conversation turns as context.

    A follow-up such as "Pro." means nothing alone, so the turns are joined the way a
    conversation-aware query analyser would carry them forward.
    """
    query = " ".join([*item.conversation, item.question])
    started = time.perf_counter()
    hits = retriever.retrieve(query, [], k)
    elapsed_ms = (time.perf_counter() - started) * 1000
    passages = [h.item_id for h in hits]
    stable = [h.item_id for h in retriever.retrieve(query, [], k)] == passages
    docs = tuple(dict.fromkeys(doc_of(p) for p in passages))

    required = set(item.required_citation_docs_any)
    acceptable = set(item.acceptable_citation_docs)
    superseded = set(item.superseded_docs)
    recall = bool(required & set(docs)) if required else None
    full = len(acceptable & set(docs)) / len(acceptable) if acceptable else None
    both = bool(acceptable & set(docs)) and bool(superseded & set(docs)) if superseded else None
    first: int | None = None
    for rank, passage_id in enumerate(passages, start=1):
        if doc_of(passage_id) in acceptable:
            first = rank
            break
    return Probe(
        item.id,
        item.split,
        item.level,
        item.question,
        recall,
        full,
        both,
        first,
        docs,
        elapsed_ms,
        stable,
    )


def _rate(flags: Sequence[bool]) -> float | None:
    return sum(flags) / len(flags) if flags else None


def _percentile(values: Sequence[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(1, -(-int(pct * len(ordered)) // 100)) - 1]


def summarise(probes: Sequence[Probe], k: int) -> dict[str, Any]:
    with_recall = [p for p in probes if p.recall is not None]
    with_full = [p.full_recall for p in probes if p.full_recall is not None]
    with_both = [p for p in probes if p.both_versions is not None]
    ranks = [p.rank_of_first_gold for p in with_recall if p.rank_of_first_gold is not None]
    return {
        "k": k,
        "questions": len(probes),
        "questions_with_gold": len(with_recall),
        "recall_at_k": _rate([bool(p.recall) for p in with_recall]),
        "mean_source_coverage": sum(with_full) / len(with_full) if with_full else None,
        "stale_and_current_both_retrieved": _rate([bool(p.both_versions) for p in with_both]),
        "mean_reciprocal_rank": (
            sum(1 / r for r in ranks) / len(with_recall) if with_recall else None
        ),
        "latency_ms": {
            "p50": _percentile([p.latency_ms for p in probes], 50),
            "p95": _percentile([p.latency_ms for p in probes], 95),
        },
        "deterministic": all(p.stable for p in probes),
        "unstable": [p.id for p in probes if not p.stable],
        "misses": [p.id for p in with_recall if not p.recall],
        "missing_a_version": [p.id for p in with_both if not p.both_versions],
    }


def run_probes(items: Sequence[GoldItem], retriever: Retriever, k: int) -> list[Probe]:
    return [probe_item(item, retriever, k) for item in items]

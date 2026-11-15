"""Retrieval and pipeline ablations.

Each ablation is a named configuration handed to an answerer factory. The factory is
supplied by the caller (the composition root builds real pipelines), so the harness stays
independent of how the answerer is assembled.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from sage.application.answering.knowledge import Knowledge, KnowledgeData, build_knowledge
from sage.application.ports import QuestionAnswerer
from sage.application.understanding.graph_types import GraphInputs

ABLATIONS: dict[str, dict[str, Any]] = {
    "hybrid": {"use_lexical": True, "use_dense": True, "rerank": False, "evidence_graph": True},
    "bm25-only": {"use_lexical": True, "use_dense": False, "rerank": False, "evidence_graph": True},
    "dense-only": {
        "use_lexical": False,
        "use_dense": True,
        "rerank": False,
        "evidence_graph": True,
    },
    "hybrid+rerank": {
        "use_lexical": True,
        "use_dense": True,
        "rerank": True,
        "evidence_graph": True,
    },
    "no-evidence-graph": {
        "use_lexical": True,
        "use_dense": True,
        "rerank": False,
        "evidence_graph": False,
    },
}

AnswererFactory = Callable[[Mapping[str, Any]], QuestionAnswerer]


def configuration(name: str) -> dict[str, Any]:
    try:
        return dict(ABLATIONS[name])
    except KeyError as exc:
        known = ", ".join(sorted(ABLATIONS))
        raise ValueError(f"unknown ablation {name!r}; choose one of: {known}") from exc


# Ablations that change only retrieval; they are measured by the `retrieval` command.
RETRIEVAL_ONLY = frozenset({"bm25-only", "dense-only", "hybrid+rerank"})
NEUTRAL_RELIABILITY = 0.5


def without_evidence_graph(kb: Knowledge, *, tau_margin: float, half_life_days: int) -> Knowledge:
    """The same passages and documents with the fact layer taken away.

    No claims, change events, fact states, conflicts, renames or learned reliability, and every
    page counts as current and equally reliable: what a plain search-and-answer system knows.
    Retrieval, the decision rules, the model and the prompts stay exactly as they are.
    """
    passages = tuple(
        replace(p, reliability=NEUTRAL_RELIABILITY, staleness=0.0) for p in kb.passages.values()
    )
    data = KnowledgeData(passages, (), kb.internal_terms, kb.common_words)
    return build_knowledge(
        GraphInputs((), (), kb.docs),
        data,
        tau_margin=tau_margin,
        half_life_days=half_life_days,
    )

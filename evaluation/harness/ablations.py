"""Retrieval and pipeline ablations.

Each ablation is a named configuration handed to an answerer factory. The factory is
supplied by the caller (the composition root builds real pipelines), so the harness stays
independent of how the answerer is assembled.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from sage.application.ports import QuestionAnswerer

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

"""The no-evidence-graph ablation removes the fact layer and nothing else."""

from __future__ import annotations

import pytest

from evaluation.harness.ablations import configuration, without_evidence_graph
from evaluation.harness.cli import main
from tests.unit.answering.kb_factory import standard_kb


def test_the_fact_layer_is_removed_and_the_passages_are_kept() -> None:
    kb = standard_kb()
    assert kb.fact_states
    assert kb.claims
    assert kb.events
    bare = without_evidence_graph(kb, tau_margin=0.25, half_life_days=365)
    assert not bare.fact_states
    assert not bare.conflicts
    assert not bare.claims
    assert not bare.events
    assert not bare.aliases.canonical
    assert set(bare.passages) == set(kb.passages)
    assert {p.text for p in bare.passages.values()} == {p.text for p in kb.passages.values()}
    # No page is known to be stale or less reliable without the timeline that judged it.
    assert {p.staleness for p in bare.passages.values()} == {0.0}
    assert len({p.reliability for p in bare.passages.values()}) == 1
    assert bare.vocabulary == kb.vocabulary


def test_the_ablation_is_named_and_unknown_names_are_rejected() -> None:
    assert configuration("no-evidence-graph")["evidence_graph"] is False
    with pytest.raises(ValueError, match="unknown ablation"):
        configuration("no-such-thing")


def test_a_retrieval_only_ablation_is_refused_by_the_answer_run() -> None:
    with pytest.raises(SystemExit, match="retrieval only"):
        main(["run", "--ablation", "dense-only", "--split", "dev", "--runs", "1"])

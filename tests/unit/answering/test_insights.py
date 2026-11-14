"""Evidence insights: what the inspection views show is what the answers relied on."""

from __future__ import annotations

from sage.application.answering.insights import KnowledgeInsights
from tests.unit.answering.kb_factory import standard_kb
from tests.unit.answering.test_selection import sso_kb


def test_conflicts_list_unresolved_first_with_values_and_documents() -> None:
    kb = sso_kb()
    rows = KnowledgeInsights(lambda: kb).conflicts()
    assert rows
    assert [r["status"] for r in rows] == sorted(
        (r["status"] for r in rows), key=lambda s: s != "unresolved"
    )
    for row in rows:
        assert row["values"]
        assert all(v["doc_ids"] for v in row["values"])
        assert row["basis"]
    resolved = KnowledgeInsights(lambda: kb).conflicts("resolved")
    assert all(r["status"] == "resolved" for r in resolved)


def test_a_fact_trail_shows_the_change_and_the_relations_behind_it() -> None:
    kb = sso_kb()
    insights = KnowledgeInsights(lambda: kb)
    key = next(k for k, s in kb.fact_states.items() if s.status.value == "resolved_by_changelog")
    trail = insights.fact_trail(key)
    assert trail is not None
    assert trail["events"], "a fact settled by the changelog names the change"
    assert {r["type"] for r in trail["relations"]} <= {
        "superseded_by", "stale_assertion", "confirmed_by", "contradicts", "corroborates",
    }  # fmt: skip
    assert insights.fact_trail("no-such-key") is None


def test_the_change_timeline_is_in_date_order() -> None:
    changes = KnowledgeInsights(lambda: standard_kb()).changes()
    dates = [e["effective_date"] for e in changes["events"]]
    assert dates == sorted(dates)
    assert all({"alias", "entity", "valid_from"} <= set(a) for a in changes["aliases"])


def test_reliability_reports_types_documents_and_the_anchor_check() -> None:
    report = KnowledgeInsights(lambda: sso_kb()).reliability()
    assert report["by_type"]
    means = [r["mean"] for r in report["by_type"]]
    assert means == sorted(means, reverse=True)
    anchor = report["anchor_check"]
    assert anchor["keys"] >= anchor["agreeing"] >= 0


def test_document_claims_carry_their_role_in_the_fact_and_timeline_status() -> None:
    kb = sso_kb()
    insights = KnowledgeInsights(lambda: kb)
    doc_id = next(iter(kb.docs))
    claims = insights.document_claims(doc_id)
    assert claims
    assert all(c["doc_id"] == doc_id for c in claims)
    assert {c["role"] for c in claims} <= {
        "winning", "superseded", "conflicting", "supporting", "unkeyed",
    }  # fmt: skip
    assert insights.document_claims("no-such-doc.md") == []


def test_the_summary_counts_match_the_knowledge() -> None:
    kb = sso_kb()
    summary = KnowledgeInsights(lambda: kb).summary()
    assert summary["fact_states"] == len(kb.fact_states)
    assert sum(summary["fact_states_by_status"].values()) == len(kb.fact_states)
    assert summary["conflicts"]["resolved"] + summary["conflicts"]["unresolved"] == len(
        kb.conflicts
    )

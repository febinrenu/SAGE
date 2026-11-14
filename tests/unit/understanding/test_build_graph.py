"""BuildEvidenceGraph.build over in-memory inputs: the judging logic end to end."""

from __future__ import annotations

from datetime import date

from sage.application.understanding.build_graph import BuildEvidenceGraph
from sage.application.understanding.graph_types import DocInfo, EvidenceGraph, GraphInputs
from sage.domain.changes import ChangeEvent, ChangeKind
from sage.domain.claims import Claim, ExtractionMethod, Polarity, Qualifiers
from sage.domain.documents import DocType
from sage.domain.evidence import RelationType, ResolutionStatus
from sage.domain.normalize import normalize_value
from sage.domain.reliability import ReliabilityScope

D = date.fromisoformat
GROUP = "g-fee"


def claim(
    cid: str,
    doc: str,
    text: str,
    day: str | None,
    *,
    group: str = GROUP,
    quals: Qualifiers = (),
    subject: str = "Instant payouts",
    attribute: str = "fee",
) -> Claim:
    return Claim(
        claim_id=cid,
        passage_id=f"{doc}#p001",
        doc_id=doc,
        subject=subject,
        attribute=attribute,
        qualifiers=quals,
        value_text=text,
        value=normalize_value(text),
        polarity=Polarity.AFFIRMED,
        asserted_at=D(day) if day else None,
        extraction_method=ExtractionMethod.LLM,
        extraction_confidence=0.7,
        canonical_key=f"key-{group}-{'-'.join(v for _, v in quals) or 'all'}",
        group_id=group,
    )


def event(
    eid: str,
    day: str,
    old: str | None,
    new: str | None,
    *,
    kind: ChangeKind = ChangeKind.CHANGED,
    group: str = GROUP,
    scope: Qualifiers = (),
    subject: str = "Instant payouts",
    attribute: str | None = "fee",
    doc: str = "log.md",
) -> ChangeEvent:
    return ChangeEvent(
        event_id=eid,
        passage_id=f"{doc}#p{eid}",
        doc_id=doc,
        effective_date=D(day),
        kind=kind,
        subject=subject,
        attribute=attribute,
        scope=scope,
        old_value=normalize_value(old) if old else None,
        new_value=normalize_value(new) if new else None,
        old_value_text=old,
        new_value_text=new,
        canonical_key=f"key-{group}-{'-'.join(v for _, v in scope) or 'all'}",
        group_id=group,
    )


def docs(*specs: tuple[str, DocType, str | None, str | None]) -> dict[str, DocInfo]:
    return {
        doc_id: DocInfo(doc_id, doc_id, kind, D(day) if day else None, cluster)
        for doc_id, kind, day, cluster in specs
    }


def build(
    claims: list[Claim], events: list[ChangeEvent], info: dict[str, DocInfo]
) -> EvidenceGraph:
    inputs = GraphInputs(tuple(claims), tuple(events), info)
    return BuildEvidenceGraph(_Unused(), tau_margin=0.25, half_life_days=365).build(inputs)  # type: ignore[arg-type]


class _Unused:
    """`build` is pure, so the repository is never touched."""


REF, FORUM = DocType.REFERENCE_ARTICLE, DocType.FORUM_THREAD
FEE_EVENT = event("1", "2026-04-15", "1%", "1.5%")


def state(graph: EvidenceGraph, key: str):  # type: ignore[no-untyped-def]
    return next(s for s in graph.fact_states if s.canonical_key == key)


def test_a_changelog_change_settles_the_key_and_flags_outdated_pages() -> None:
    claims = [
        claim("old-page", "blog.md", "1%", "2024-10-14"),  # right when written, since superseded
        claim("late-forum", "forum.txt", "1%", "2026-05-01"),  # written AFTER the change
        claim("current", "fees.md", "1.5%", "2026-04-20"),
    ]
    info = docs(("blog.md", REF, "2024-10-14", None), ("forum.txt", FORUM, "2026-05-01", None),
                ("fees.md", REF, "2026-04-20", None))  # fmt: skip
    graph = build(claims, [FEE_EVENT], info)

    fact = state(graph, "key-g-fee-all")
    assert fact.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert fact.current_value == normalize_value("1.5%")
    assert fact.winning_claim_ids == ("current",)
    assert set(fact.superseded_claim_ids) == {"old-page", "late-forum"}
    assert "blog.md" in fact.basis_text
    assert "changed to 1.5% on 2026-04-15" in fact.basis_text

    kinds = {(r.src_claim_id, r.relation_type) for r in graph.relations}
    assert ("old-page", RelationType.SUPERSEDED_BY) in kinds
    assert ("late-forum", RelationType.STALE_ASSERTION) in kinds
    assert ("current", RelationType.CONFIRMED_BY) in kinds

    (conflict,) = graph.conflicts
    assert conflict.resolved
    assert conflict.basis == "changelog"
    assert {v.value_text for v in conflict.values} == {"1%", "1.5%"}
    assert set(conflict.doc_ids) == {"blog.md", "forum.txt", "fees.md", "log.md"}


def test_reliability_is_learned_from_agreement_with_the_timeline() -> None:
    claims = [claim("a", "good.md", "1.5%", "2026-04-20"), claim("b", "bad.md", "1%", "2026-05-01")]
    info = docs(("good.md", REF, "2026-04-20", None), ("bad.md", REF, "2026-05-01", None))
    graph = build(claims, [FEE_EVENT], info)
    by_id = {(r.scope, r.scope_id): r for r in graph.reliability}
    good = by_id[(ReliabilityScope.DOCUMENT, "good.md")]
    bad = by_id[(ReliabilityScope.DOCUMENT, "bad.md")]
    assert (good.alpha, good.beta) == (2.0, 1.0)
    assert (bad.alpha, bad.beta) == (1.0, 2.0)
    assert bad.staleness == 1.0
    kind = by_id[(ReliabilityScope.DOC_TYPE, "reference_article")]
    assert (kind.alpha, kind.beta, kind.adjudicated_n) == (2.0, 2.0, 2)
    assert graph.doc_updates["bad.md"].staleness == 1.0


def test_an_undated_page_matching_a_pre_change_value_gets_an_upper_bound() -> None:
    claims = [claim("u", "guide.md", "1%", None)]
    graph = build(claims, [FEE_EVENT], docs(("guide.md", REF, None, None)))
    assert graph.doc_updates["guide.md"].inferred_upper_bound == D("2026-04-15")
    assert graph.doc_updates["guide.md"].staleness == 1.0
    assert state(graph, "key-g-fee-all").superseded_claim_ids == ("u",)


def test_a_dated_page_never_gets_an_inferred_bound() -> None:
    claims = [claim("d", "blog.md", "1%", "2025-01-01")]
    graph = build(claims, [FEE_EVENT], docs(("blog.md", REF, "2025-01-01", None)))
    assert graph.doc_updates["blog.md"].inferred_upper_bound is None


def test_an_event_with_conditions_only_judges_claims_that_carry_them() -> None:
    pro = (("plan", "Pro"),)
    scoped = event(
        "5",
        "2025-03-01",
        "500",
        "1,000",
        scope=pro,
        group="g-lim",
        subject="API",
        attribute="limit",
    )
    claims = [
        claim("p", "a.md", "500", "2024-01-01", group="g-lim", quals=pro, subject="API",
              attribute="limit"),
        claim("s", "a.md", "500", "2024-01-01", group="g-lim", quals=(("plan", "Starter"),),
              subject="API", attribute="limit"),
    ]  # fmt: skip
    graph = build(claims, [scoped], docs(("a.md", REF, "2024-01-01", None)))
    pro_state = state(graph, "key-g-lim-Pro")
    starter_state = state(graph, "key-g-lim-Starter")
    assert pro_state.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert starter_state.status is ResolutionStatus.SINGLE_SOURCE  # the Pro event does not apply


def test_an_event_without_conditions_applies_to_every_variant() -> None:
    general = event("6", "2025-06-01", "10", "20", subject="API", attribute="limit")
    claims = [
        claim("x", "a.md", "10", "2025-01-01", group=GROUP, quals=(("plan", "Pro"),)),
    ]
    general = event("6", "2025-06-01", "10", "20", group=GROUP)
    graph = build(claims, [general], docs(("a.md", REF, "2025-01-01", None)))
    assert state(graph, "key-g-fee-Pro").status is ResolutionStatus.RESOLVED_BY_CHANGELOG


def test_a_value_the_timeline_never_held_is_a_contradiction() -> None:
    graph = build(
        [claim("w", "x.md", "7%", "2026-05-01")],
        [FEE_EVENT],
        docs(("x.md", REF, "2026-05-01", None)),
    )
    fact = state(graph, "key-g-fee-all")
    assert fact.conflicting_claim_ids == ("w",)
    assert {r.relation_type for r in graph.relations} == {RelationType.CONTRADICTS}
    assert graph.reliability[0].beta == 2.0


def test_without_a_changelog_independent_agreement_is_consensus() -> None:
    claims = [
        claim("a", "x.md", "5 days", "2026-01-01"),
        claim("b", "y.md", "5 days", "2026-02-01"),
    ]
    info = docs(("x.md", REF, "2026-01-01", None), ("y.md", REF, "2026-02-01", None))
    assert state(build(claims, [], info), "key-g-fee-all").status is ResolutionStatus.CONSENSUS


def test_near_duplicates_do_not_make_a_consensus() -> None:
    claims = [
        claim("a", "x.md", "5 days", "2026-01-01"),
        claim("b", "y.md", "5 days", "2026-02-01"),
    ]
    info = docs(("x.md", REF, "2026-01-01", "dup-1"), ("y.md", REF, "2026-02-01", "dup-1"))
    assert state(build(claims, [], info), "key-g-fee-all").status is ResolutionStatus.SINGLE_SOURCE


def test_two_equally_recent_official_pages_that_disagree_stay_unresolved() -> None:
    claims = [
        claim("a", "x.md", "8 retries", "2025-05-12"),
        claim("b", "y.md", "5 retries", "2025-05-19"),
    ]
    info = docs(("x.md", REF, "2025-05-12", None), ("y.md", REF, "2025-05-19", None))
    graph = build(claims, [], info)
    fact = state(graph, "key-g-fee-all")
    assert fact.status is ResolutionStatus.UNRESOLVED
    assert fact.current_value is None
    assert set(fact.conflicting_claim_ids) == {"a", "b"}
    (conflict,) = graph.conflicts
    assert not conflict.resolved
    assert conflict.basis == "unresolved"
    assert {v.value_text for v in conflict.values} == {"8 retries", "5 retries"}


def test_a_clear_recent_winner_without_a_changelog_is_resolved_by_support() -> None:
    claims = [
        claim("a", "new1.md", "2%", "2026-03-01"),
        claim("b", "new2.md", "2%", "2026-02-15"),
        claim("c", "old.md", "3%", "2023-01-01"),
    ]
    info = docs(("new1.md", REF, "2026-03-01", None), ("new2.md", REF, "2026-02-15", None),
                ("old.md", REF, "2023-01-01", None))  # fmt: skip
    graph = build(claims, [], info)
    fact = state(graph, "key-g-fee-all")
    assert fact.status is ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT
    assert fact.current_value == normalize_value("2%")
    assert graph.conflicts[0].resolved
    assert graph.conflicts[0].basis == "recency_and_support"


def test_a_removal_marks_claims_about_the_removed_item_not_its_whole_area() -> None:
    removal = event(
        "9", "2026-01-15", None, None, kind=ChangeKind.REMOVED, group="g-rm",
        subject="API", attribute="`/v1/charges`",
    )  # fmt: skip
    claims = [
        claim("about", "guide.md", "primary way", "2024-01-01", group="g-x",
              subject="v1 charges endpoint", attribute="usage"),
        claim("other", "limits.md", "100 per minute", "2024-01-01", group="g-y",
              subject="API", attribute="limit"),
    ]  # fmt: skip
    info = docs(("guide.md", REF, "2024-01-01", None), ("limits.md", REF, "2024-01-01", None))
    graph = build(claims, [removal], info)
    superseded = {
        r.src_claim_id for r in graph.relations if r.relation_type is RelationType.SUPERSEDED_BY
    }
    assert superseded == {"about"}
    removed = {
        s.canonical_key: s for s in graph.fact_states if s.status is ResolutionStatus.REMOVED
    }
    assert set(removed) == {"key-g-x-all", "key-g-rm-all"}  # the guide's key, and the event itself
    assert "removed on 2026-01-15" in removed["key-g-rm-all"].basis_text
    assert removed["key-g-x-all"].superseded_claim_ids == ("about",)
    assert state(graph, "key-g-y-all").status is ResolutionStatus.SINGLE_SOURCE  # untouched


def test_deprecation_is_a_status_not_a_supersession() -> None:
    deprecated = event(
        "10", "2025-01-15", None, None, kind=ChangeKind.DEPRECATED, group="g-dp",
        subject="API", attribute="endpoint",
    )  # fmt: skip
    graph = build([claim("c", "g.md", "works", "2024-01-01", group="g-z", subject="API endpoint")],
                  [deprecated], docs(("g.md", REF, "2024-01-01", None)))  # fmt: skip
    assert [s.status for s in graph.fact_states if s.canonical_key == "key-g-dp-all"] == [
        ResolutionStatus.DEPRECATED
    ]
    assert not graph.relations


def test_events_with_no_page_stating_them_still_become_fact_states() -> None:
    graph = build([], [event("11", "2025-09-08", "5 MB", "10 MB")], {})
    (fact,) = graph.fact_states
    assert fact.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert fact.current_value == normalize_value("10 MB")


def test_an_inconsistent_timeline_is_reported_not_silently_fixed() -> None:
    events = [event("1", "2025-01-01", "1", "2"), event("2", "2025-06-01", "9", "10")]
    graph = build([], events, {})
    assert len(graph.timeline_issues) == 1
    assert "expected old value" in graph.timeline_issues[0]


def test_corroboration_counts_keys_where_the_newest_page_agrees_with_the_changelog() -> None:
    claims = [claim("n", "fees.md", "1.5%", "2026-06-01"), claim("o", "old.md", "1%", "2024-01-01")]
    info = docs(("fees.md", REF, "2026-06-01", None), ("old.md", REF, "2024-01-01", None))
    assert build(claims, [FEE_EVENT], info).corroboration == (1, 1)
    stale_newest = [claim("n", "forum.txt", "1%", "2026-06-01")]
    assert build(
        stale_newest, [FEE_EVENT], docs(("forum.txt", FORUM, "2026-06-01", None))
    ).corroboration == (0, 1)


def test_scores_fall_back_from_document_to_type_to_the_prior() -> None:
    # One adjudicated claim is too few for a document-level score, so the prior applies.
    claims = [
        claim("a", "tiny.md", "5%", "2026-01-01", group="g-n"),
        claim("b", "other.md", "6%", "2026-01-02", group="g-n"),
    ]
    info = docs(("tiny.md", REF, "2026-01-01", None), ("other.md", REF, "2026-01-02", None))
    graph = build(claims, [], info)
    assert all(u.adjudicated == 0 for u in graph.doc_updates.values())
    assert state(graph, "key-g-n-all").status is ResolutionStatus.UNRESOLVED


def test_a_page_the_changelog_outdated_cannot_win_on_recency() -> None:
    removal = event(
        "9", "2026-01-15", None, None, kind=ChangeKind.REMOVED, group="g-rm",
        subject="API", attribute="/v1/charges",
    )  # fmt: skip
    claims = [
        claim("old", "guide.md", "primary way", "2024-01-01", group="g-s", subject="v1 charges",
              attribute="status"),
        claim("forum", "forum.txt", "still works fine", "2026-03-01", group="g-s",
              subject="v1 charges", attribute="status"),
    ]  # fmt: skip
    info = docs(("guide.md", REF, "2024-01-01", None), ("forum.txt", FORUM, "2026-03-01", None))
    graph = build(claims, [removal], info)
    fact = state(graph, "key-g-s-all")
    assert fact.status is ResolutionStatus.REMOVED  # the newer forum post does not rescue it
    assert fact.current_value is None
    assert set(fact.superseded_claim_ids) == {"old", "forum"}
    assert "forum.txt" in fact.basis_text
    assert any(r.relation_type is RelationType.STALE_ASSERTION for r in graph.relations)
    conflict = next(c for c in graph.conflicts if c.canonical_key == "key-g-s-all")
    assert conflict.resolved
    assert conflict.basis == "changelog"


def test_one_value_per_page_across_many_pages_is_per_entity_not_a_conflict() -> None:
    claims = [
        claim(f"c{i}", f"page{i}.md", str(400 + i), "2026-01-01", group="g-code") for i in range(5)
    ]
    info = docs(*[(f"page{i}.md", REF, "2026-01-01", None) for i in range(5)])
    graph = build(claims, [], info)
    fact = state(graph, "key-g-code-all")
    assert fact.status is ResolutionStatus.PER_ENTITY
    assert fact.current_value is None
    assert "different entity" in fact.basis_text
    assert graph.conflicts == ()


def test_a_real_three_way_disagreement_is_not_mistaken_for_per_entity() -> None:
    claims = [
        claim(f"c{i}", f"p{i}.md", f"{v} days", "2026-01-01") for i, v in enumerate((3, 5, 7))
    ]
    info = docs(*[(f"p{i}.md", REF, "2026-01-01", None) for i in range(3)])
    assert state(build(claims, [], info), "key-g-fee-all").status is not ResolutionStatus.PER_ENTITY


def test_a_missed_grouping_is_bridged_only_when_the_claim_states_an_event_value() -> None:
    moved = event("1", "2026-04-15", "1%", "1.5%", group="g-events", subject="instant payout",
                  attribute="fee")  # fmt: skip
    linked = claim("fee-page", "fees.md", "1.5%", "2026-05-01", group="g-claims",
                   subject="Instant payouts", attribute="percentage fee")  # fmt: skip
    unrelated_value = claim("other", "x.md", "9%", "2026-05-01", group="g-other",
                            subject="Instant payouts", attribute="percentage fee")  # fmt: skip
    different_subject = claim("diff", "y.md", "1.5%", "2026-05-01", group="g-diff",
                              subject="Card payments", attribute="fee")  # fmt: skip
    info = docs(("fees.md", REF, "2026-05-01", None), ("x.md", REF, "2026-05-01", None),
                ("y.md", REF, "2026-05-01", None))  # fmt: skip
    graph = build([linked, unrelated_value, different_subject], [moved], info)
    assert state(graph, "key-g-claims-all").status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert state(graph, "key-g-other-all").status is ResolutionStatus.SINGLE_SOURCE  # 9% never held
    assert state(graph, "key-g-diff-all").status is ResolutionStatus.SINGLE_SOURCE  # other subject


def test_a_removed_item_does_not_outdate_claims_that_merely_share_a_word() -> None:
    removal = event(
        "9", "2024-03-11", "3 per payment", None, kind=ChangeKind.REMOVED_FEATURE, group="g-rm",
        subject="partial refunds", attribute="limit per payment",
    )  # fmt: skip
    claims = [
        claim("a", "g.md", "a payment is a charge", "2024-01-01", group="g-p", subject="payments",
              attribute="definition"),
        claim("b", "p.md", "10 items", "2024-01-01", group="g-l", subject="limit",
              attribute="maximum items"),
        claim("c", "r.md", "up to 3", "2024-01-01", group="g-r", subject="limit per payment",
              attribute="partial refunds"),
    ]  # fmt: skip
    info = docs(("g.md", REF, "2024-01-01", None), ("p.md", REF, "2024-01-01", None),
                ("r.md", REF, "2024-01-01", None))  # fmt: skip
    graph = build(claims, [removal], info)
    assert state(graph, "key-g-p-all").status is ResolutionStatus.SINGLE_SOURCE
    assert state(graph, "key-g-l-all").status is ResolutionStatus.SINGLE_SOURCE
    assert state(graph, "key-g-r-all").status is ResolutionStatus.REMOVED  # the same item


def test_one_document_stating_several_values_is_not_a_conflict() -> None:
    claims = [
        claim("a", "app.md", "Android 10", "2026-01-01"),
        claim("b", "app.md", "iOS 16", "2026-01-01"),
    ]
    graph = build(claims, [], docs(("app.md", REF, "2026-01-01", None)))
    fact = state(graph, "key-g-fee-all")
    assert fact.status is ResolutionStatus.PER_ENTITY
    assert "single document" in fact.basis_text
    assert graph.conflicts == ()


def test_different_posters_in_one_thread_can_still_conflict() -> None:
    claims = [
        claim("a", "t.txt", "full price", "2025-01-01"),
        claim("b", "t.txt", "net amount", "2025-01-02"),
    ]
    graph = build(claims, [], docs(("t.txt", FORUM, "2025-01-02", None)))
    assert state(graph, "key-g-fee-all").status is not ResolutionStatus.PER_ENTITY
    assert len(graph.conflicts) == 1


def test_pages_with_several_values_each_but_no_agreement_are_per_entity() -> None:
    claims = [
        claim(f"{i}{j}", f"page{i}.md", f"reason {chr(97 + 2 * i + j)}", "2026-01-01")
        for i in range(5)
        for j in range(2)
    ]
    info = docs(*[(f"page{i}.md", REF, "2026-01-01", None) for i in range(5)])
    fact = state(build(claims, [], info), "key-g-fee-all")
    assert fact.status is ResolutionStatus.PER_ENTITY


def test_a_value_two_pages_agree_on_prevents_the_per_entity_reading() -> None:
    claims = [
        claim(f"c{i}", f"p{i}.md", v, "2026-01-01") for i, v in enumerate(("3", "3", "5", "7"))
    ]
    info = docs(*[(f"p{i}.md", REF, "2026-01-01", None) for i in range(4)])
    assert state(build(claims, [], info), "key-g-fee-all").status is not ResolutionStatus.PER_ENTITY


def test_differently_worded_prose_from_different_pages_is_not_a_conflict() -> None:
    claims = [
        claim("a", "e1.md", "the request body is malformed", "2026-01-01"),
        claim("b", "e2.md", "back off and retry later", "2026-01-01"),
    ]
    info = docs(("e1.md", REF, "2026-01-01", None), ("e2.md", REF, "2026-01-01", None))
    graph = build(claims, [], info)
    assert state(graph, "key-g-fee-all").status is ResolutionStatus.PER_ENTITY
    assert graph.conflicts == ()


def test_compound_numeric_values_are_still_compared_not_treated_as_prose() -> None:
    claims = [
        claim("a", "n.md", "1.9% + 0.20 EUR", "2026-03-01"),
        claim("b", "o.md", "2.2% + 0.25 EUR", "2023-01-01"),
    ]
    info = docs(("n.md", REF, "2026-03-01", None), ("o.md", REF, "2023-01-01", None))
    assert state(build(claims, [], info), "key-g-fee-all").status is not ResolutionStatus.PER_ENTITY

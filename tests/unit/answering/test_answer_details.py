"""Smaller answering rules: API paths, quoting passages, yes/no on listed plans, and bounds.

Built on an invented product, so the rules are tested rather than this corpus.
"""

from __future__ import annotations

from dataclasses import replace

from sage.application.answering.compose import build_pack, compose_extractive
from sage.application.answering.frame import analyse
from sage.application.answering.knowledge import Knowledge, tokens_of
from sage.application.ports import ScoredId
from sage.domain.reliability import ReliabilityScope, ReliabilityStat
from tests.unit.answering.kb_factory import FORUM, LOG, REF, passage
from tests.unit.answering.test_extractive_composition import _kind, answer, kb_with
from tests.unit.understanding.test_build_graph import claim, event


def quoted(kb: Knowledge, question: str, hits: list[str]) -> str:
    """The passage-only answer: no fact leads, so retrieved passages are quoted."""
    retrieved = [ScoredId(pid, 1.0 / (i + 1)) for i, pid in enumerate(hits)]
    pack = build_pack(kb, (), None, retrieved, 12)
    frame = analyse(question, kb)
    return " ".join(text for text, _ in compose_extractive(kb, pack, None, frame=frame))


def test_an_api_path_is_one_token_and_prose_slashes_are_not() -> None:
    assert "v1/gizmos" in tokens_of("Can I still call /v1/gizmos?")
    assert "v2/gizmos/{id}" in tokens_of("`GET /v2/gizmos/{id}`")
    assert "v3/things" in tokens_of("use v3/things instead")
    for prose in ("and/or", "€49/month", "24/7", "per seat / month"):
        assert not any("/" in t for t in tokens_of(prose)), prose


def _forum_kb(forum_reliability: float, adjudicated: int) -> Knowledge:
    passages = [
        passage("f.md#p000", "Tax on upgrades", "Tax on upgrades", FORUM),
        passage("f.md#p001", "f.md", "Tax is charged on the full new price.", FORUM),
        passage("t.md#p001", "t.md", "Tax applies to the net prorated amount.", REF),
    ]
    dated = [("f.md", FORUM, "2026-01-01", None), ("t.md", REF, "2026-01-01", None)]
    kb = kb_with([], [], passages, dated)
    alpha = 1 + forum_reliability * adjudicated
    beta = 1 + (1 - forum_reliability) * adjudicated
    stat = ReliabilityStat(ReliabilityScope.DOC_TYPE, FORUM.value, alpha, beta, adjudicated, 0.0)
    kb.graph = replace(kb.graph, reliability=(stat,))
    return kb


def test_a_page_of_a_kind_shown_to_be_unreliable_is_quoted_after_others() -> None:
    hits = ["f.md#p000", "f.md#p001", "t.md#p001"]
    text = quoted(_forum_kb(0.4, 6), "How is tax on upgrades calculated?", hits)
    assert text.startswith("Tax applies to the net prorated amount.")
    assert "Tax on upgrades Tax" not in text  # a passage that only repeats a title says nothing


def test_too_little_evidence_against_a_kind_of_page_changes_nothing() -> None:
    hits = ["f.md#p001", "t.md#p001"]
    text = quoted(_forum_kb(0.0, 2), "How is tax on upgrades calculated?", hits)
    assert text.startswith("Tax is charged on the full new price.")


def test_steps_quoted_from_one_page_keep_the_page_order() -> None:
    passages = [
        passage("s.md#p002", "s.md", "Then choose Archive."),
        passage("s.md#p001", "s.md", "Open the gizmo."),
    ]
    kb = kb_with([], [], passages, [("s.md", REF, "2026-01-01", None)])
    text = quoted(kb, "How do I archive a gizmo?", ["s.md#p002", "s.md#p001"])
    assert text == "Open the gizmo. Then choose Archive."


def _tracker_kb() -> Knowledge:
    claims = [
        claim("t1", "t.md", "available", "2026-01-01", group="g-t",
              quals=(("plan", "Scale, Enterprise"),), subject="Live tracker",
              attribute="availability"),
        claim("p1", "p.md", "5", "2026-01-01", group="g-s", quals=(("plan", "Pro"),),
              subject="seats", attribute="included"),
        claim("p2", "p.md", "50", "2026-01-01", group="g-s", quals=(("plan", "Scale"),),
              subject="seats", attribute="included"),
        claim("p3", "p.md", "500", "2026-01-01", group="g-s", quals=(("plan", "Enterprise"),),
              subject="seats", attribute="included"),
    ]  # fmt: skip
    passages = [
        passage("t.md#p001", "t.md", "The live tracker is available on Scale and Enterprise."),
        passage("p.md#p001", "p.md", "Pro includes 5 seats, Scale 50 and Enterprise 500."),
    ]
    dated = [("t.md", REF, "2026-01-01", None), ("p.md", REF, "2026-01-01", None)]
    return kb_with(claims, [], passages, dated)


def test_available_on_listed_plans_means_no_for_another_plan() -> None:
    kb = _tracker_kb()
    assert answer(kb, "Does the Pro plan include the live tracker?", ["t.md#p001"]).startswith(
        "No."
    )
    assert answer(kb, "Is the live tracker available on Scale?", ["t.md#p001"]).startswith("Yes.")


def test_a_statement_with_a_confirming_tag_is_a_yes_no_question() -> None:
    kb = _tracker_kb()
    assert analyse("My Pro plan includes the live tracker, right?", kb).polar
    assert answer(kb, "My Pro plan includes the live tracker, right?", ["t.md#p001"]).startswith(
        "No."
    )
    assert not analyse("Tell me about the tracker, please.", kb).polar


def test_a_default_comes_with_its_maximum_from_the_same_page() -> None:
    claims = [
        claim("d1", "pg.md", "10", "2026-01-01", group="g-d",
              subject="list calls", attribute="default items per page"),
        claim("m1", "pg.md", "100", "2026-01-01", group="g-m",
              subject="size parameter", attribute="maximum items per page"),
        claim("o1", "other.md", "20", "2026-01-01", group="g-o",
              subject="exports", attribute="maximum rows per file"),
    ]  # fmt: skip
    passages = [
        passage("pg.md#p001", "pg.md", "List calls return 10 items per page by default."),
        passage("pg.md#p002", "pg.md", "Use size to ask for up to 100 items per page."),
        passage("other.md#p001", "other.md", "Exports hold at most 20 rows per file."),
    ]
    dated = [("pg.md", REF, "2026-01-01", None), ("other.md", REF, "2026-01-01", None)]
    kb = kb_with(claims, [], passages, dated)
    hits = ["pg.md#p001", "pg.md#p002", "other.md#p001"]
    text = answer(kb, "How many items do list calls return per page by default?", hits)
    assert "10" in text
    assert "100" in text
    assert "20" not in text  # another quantity, even though it is also a maximum


def test_every_ending_of_an_api_path_is_quoted_even_one_stored_under_another_fact() -> None:
    events = [
        event("d", "2025-01-15", None, None, kind=_kind("DEPRECATED"), group="g-old",
              subject="API endpoint `/v9/gizmos", attribute=None, doc="log.md"),
        event("r", "2026-01-15", None, None, kind=_kind("REMOVED"), group="g-api",
              subject="/v9/gizmos", attribute=None, doc="log.md"),
    ]  # fmt: skip
    claims = [
        claim("c1", "api.md", "live", "2024-06-01", group="g-api",
              subject="/v9/gizmos", attribute="status"),
    ]  # fmt: skip
    passages = [
        passage("api.md#p001", "api.md", "The `/v9/gizmos` endpoint is live."),
        passage("log.md#pr", "log.md", "API: `/v9/gizmos` is removed.", LOG),
        passage("log.md#pd", "log.md", "API: `/v9/gizmos` is deprecated.", LOG),
    ]
    dated = [("log.md", LOG, "2026-01-15", None), ("api.md", REF, "2024-06-01", None)]
    kb = kb_with(claims, events, passages, dated)
    # Only the removal is retrieved; the deprecation is found through the path it names.
    text = answer(kb, "Can I still use the /v9/gizmos endpoint?", ["log.md#pr", "api.md#p001"])
    assert "15 January 2025" in text
    assert "15 January 2026" in text


def test_the_words_naming_a_plan_are_not_the_topic() -> None:
    claims = [
        claim("n1", "names.md", "Starter", "2026-01-01", group="g-n", quals=(("plan", "Starter"),),
              subject="Plan", attribute="new name"),
        claim("b1", "brand.md", "available", "2026-01-01", group="g-b",
              quals=(("plan", "Pro, Scale"),), subject="Branding",
              attribute="availability"),
        claim("s1", "p.md", "2", "2026-01-01", group="g-s", quals=(("plan", "Scale"),),
              subject="seats", attribute="included"),
        claim("s2", "p.md", "1", "2026-01-01", group="g-s", quals=(("plan", "Pro"),),
              subject="seats", attribute="included"),
    ]  # fmt: skip
    passages = [
        passage("names.md#p001", "names.md", "The Starter plan keeps its name."),
        passage("brand.md#p001", "brand.md", "Branding of the billing portal: Pro and Scale."),
        passage("p.md#p001", "p.md", "Scale includes 2 seats and Pro 1."),
    ]
    dated = [(d, REF, "2026-01-01", None) for d in ("names.md", "brand.md", "p.md")]
    kb = kb_with(claims, [], passages, dated)
    text = answer(kb, "Can I brand the billing portal on the Starter plan?",
                  ["names.md#p001", "brand.md#p001"])  # fmt: skip
    assert not text.startswith("Yes.")  # "Starter" is the plan's name, not a yes about branding
    assert "new name" not in text

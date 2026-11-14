"""Choosing the fact that answers the question, and guarding against outdated values."""

from __future__ import annotations

from sage.application.answering.compose import AnswerOut, Pack, SentenceOut, build_pack, validate
from sage.application.answering.frame import analyse
from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import decide, match_facts
from sage.application.ports import ScoredId
from sage.domain.evidence import ResolutionStatus
from tests.unit.answering.kb_factory import COMMON, LOG, REF, make_kb, passage
from tests.unit.understanding.test_build_graph import claim, docs, event

FORUM = "forum.txt"
WORDS = COMMON | {"available", "rate", "limit", "fee", "plan", "api", "enterprise", "scale", "pro"}


def sso_kb() -> Knowledge:
    """A forum claim about SSO on Pro, the change that contradicts it, and a distractor."""
    claims = [
        claim("f", FORUM, "yes", "2026-05-01", group="g-forum", quals=(("plan", "Pro"),),
              subject="SSO", attribute="available"),
        claim("r1", "limits.md", "1,000 per minute", "2026-01-01", group="g-rate",
              quals=(("plan", "Pro"),), subject="API requests", attribute="rate limit"),
        claim("r2", "limits2.md", "1,000 per minute", "2026-01-02", group="g-rate",
              quals=(("plan", "Pro"),), subject="API requests", attribute="rate limit"),
    ]  # fmt: skip
    events = [
        event("s1", "2025-06-01", "Pro and above", "Scale and Enterprise", group="g-sso",
              subject="Security", attribute="SSO available", doc="log.md"),
    ]  # fmt: skip
    passages = [
        passage("forum.txt#p001", FORUM, "SSO is available on the Pro plan, I checked."),
        passage("limits.md#p001", "limits.md", "Pro plan: 1,000 per minute."),
        passage("limits2.md#p001", "limits2.md", "Pro plan limit is 1,000 per minute."),
        passage(
            "log.md#ps1",
            "log.md",
            "Security: SSO is available on the Scale and Enterprise plan only.",
            LOG,
        ),
    ]
    info = docs(
        (FORUM, REF, "2026-05-01", None), ("limits.md", REF, "2026-01-01", None),
        ("limits2.md", REF, "2026-01-02", None), ("log.md", LOG, "2025-06-01", None),
    )  # fmt: skip
    return make_kb(claims, events, passages, info, common=WORDS)


def primary_for(kb: Knowledge, question: str, hits: list[str]):  # type: ignore[no-untyped-def]
    frame = analyse(question, kb)
    retrieved = [ScoredId(pid, 1.0 / (i + 1)) for i, pid in enumerate(hits)]
    return decide(kb, frame, match_facts(kb, retrieved), retrieved)


def test_the_topic_is_what_the_question_asks_about_not_a_word_it_merely_mentions() -> None:
    kb = sso_kb()
    # The retriever ranks the Pro rate-limit passages first because the question says "Pro".
    hits = ["limits.md#p001", "limits2.md#p001", "forum.txt#p001", "log.md#ps1"]
    plan = primary_for(kb, "Is SSO available on the Pro plan?", hits)
    assert plan.primary is not None
    assert plan.primary.state.subject != "API requests"


def test_a_settled_fact_outranks_a_single_page_claim_on_the_same_topic() -> None:
    kb = sso_kb()
    hits = ["forum.txt#p001", "log.md#ps1"]
    plan = primary_for(kb, "Is SSO available on the Pro plan?", hits)
    assert plan.primary is not None
    assert plan.primary.state.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert plan.primary.state.current_value is not None
    assert "scale" in plan.primary.state.current_value.text


def test_a_condition_listing_several_values_is_not_ruled_out_by_the_one_given() -> None:
    kb = make_kb(
        [claim("c", "a.md", "available", "2026-01-01", group="g-x",
               quals=(("plan", "Scale, Enterprise"),), subject="SSO", attribute="availability")],
        [],
        [
            passage("a.md#p001", "a.md", "SSO is available on Scale and Enterprise."),
            passage("b.md#p001", "b.md", "Pro is billed monthly."),
            passage("c.md#p001", "c.md", "Invoices are sent by email."),
            passage("d.md#p001", "d.md", "Webhooks retry on failure."),
        ],
        docs(("a.md", REF, "2026-01-01", None), ("b.md", REF, "2026-01-01", None),
             ("c.md", REF, "2026-01-01", None), ("d.md", REF, "2026-01-01", None)),
        common=WORDS,
    )  # fmt: skip
    plan = primary_for(kb, "Is SSO available on Pro?", ["a.md#p001"])
    assert plan.primary is not None
    assert plan.primary.state.subject == "SSO"


def test_facts_about_a_different_topic_never_lead_just_because_they_rank_higher() -> None:
    kb = sso_kb()
    plan = primary_for(
        kb, "What is the API rate limit on the Pro plan?", ["limits.md#p001", "forum.txt#p001"]
    )
    assert plan.primary is not None
    assert plan.primary.state.subject == "API requests"


def stale_pack(kb: Knowledge) -> Pack:
    plan = primary_for(kb, "Is SSO available on the Pro plan?", ["forum.txt#p001", "log.md#ps1"])
    return build_pack(kb, plan.matched, plan.primary, [ScoredId("log.md#ps1", 1.0)], 12)


def test_an_outdated_value_spelled_out_in_words_is_caught() -> None:
    kb = sso_kb()
    base = stale_pack(kb)
    pack = Pack(base.passages, base.facts, ("three times over seven days",))
    spelled = AnswerOut(
        answerable=True,
        sentences=[SentenceOut(text="It retries three times.", passage_ids=["log.md#ps1"])],
    )
    assert any("out of date" in e for e in validate(spelled, pack, "q"))
    history = AnswerOut(
        answerable=True,
        sentences=[SentenceOut(text="It used to retry three times.", passage_ids=["log.md#ps1"])],
    )
    assert not any("out of date" in e for e in validate(history, pack, "q"))


def test_the_losing_values_of_a_settled_fact_count_as_outdated() -> None:
    claims = [
        claim("a", "new1.md", "2%", "2026-03-01", group="g-f", subject="fee", attribute="rate"),
        claim("b", "new2.md", "2%", "2026-02-15", group="g-f", subject="fee", attribute="rate"),
        claim("c", "old.md", "3%", "2023-01-01", group="g-f", subject="fee", attribute="rate"),
    ]  # fmt: skip
    passages = [
        passage("new1.md#p001", "new1.md", "Fee rate is 2%."),
        passage("new2.md#p001", "new2.md", "The rate is 2%."),
        passage("old.md#p001", "old.md", "Fee rate is 3%."),
    ]
    info = docs(("new1.md", REF, "2026-03-01", None), ("new2.md", REF, "2026-02-15", None),
                ("old.md", REF, "2023-01-01", None))  # fmt: skip
    kb = make_kb(claims, [], passages, info, common=WORDS)
    hits = [ScoredId(p, 1.0) for p in ("new1.md#p001", "new2.md#p001", "old.md#p001")]
    plan = decide(kb, analyse("What is the fee rate?", kb), match_facts(kb, hits), hits)
    pack = build_pack(kb, plan.matched, plan.primary, hits, 12)
    assert plan.primary is not None
    assert plan.primary.state.status is ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT
    assert "3%" in pack.stale_values
    bad = AnswerOut(
        answerable=True,
        sentences=[SentenceOut(text="The fee rate is 3%.", passage_ids=["old.md#p001"])],
    )
    assert any("out of date" in e for e in validate(bad, pack, "q"))


def test_a_fact_sharing_only_a_ubiquitous_word_never_leads() -> None:
    kb = sso_kb()
    # "plan" is on every page, "ceo" on none: the one shared word carries no information.
    plan = primary_for(kb, "Who is the CEO of the plan?", ["limits.md#p001", "forum.txt#p001"])
    assert plan.primary is None


def test_a_condition_the_question_names_counts_towards_a_facts_relevance() -> None:
    from dataclasses import replace

    from sage.application.answering.policy import _relevance

    kb = sso_kb()
    frame = analyse("What is the API rate limit on the Pro plan?", kb)
    pro = next(s for s in kb.fact_states.values() if s.subject == "API requests")
    assert ("plan", "Pro") in pro.qualifiers
    other_plan = replace(pro, qualifiers=(("plan", "Scale"),))
    unconditioned = replace(pro, qualifiers=())
    assert _relevance(frame, kb, pro) > _relevance(frame, kb, other_plan)
    assert _relevance(frame, kb, other_plan) == _relevance(frame, kb, unconditioned)

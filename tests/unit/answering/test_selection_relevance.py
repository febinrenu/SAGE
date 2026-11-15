"""The fact chosen to answer must be the one the question asks about, not the best-attested one.

Built on an invented product (widget transfers), so the rules are tested, not this corpus.
"""

from __future__ import annotations

from sage.application.answering.frame import analyse, names_entity
from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import decide, expected_kinds, match_facts
from sage.application.ports import ScoredId
from sage.domain.claims import ValueKind
from sage.domain.decision import Status
from sage.domain.evidence import ResolutionStatus
from tests.unit.answering.kb_factory import COMMON, LOG, REF, make_kb, passage
from tests.unit.understanding.test_build_graph import claim, docs, event

WORDS = COMMON | {
    "maximum", "amount", "transfer", "widget", "fee", "long", "take", "check", "percentage",
}  # fmt: skip

# Unrelated pages, so that words used everywhere carry little weight and specific ones carry more.
BACKGROUND = [
    ("billing.md", "Statements are sent on the first day of each month."),
    ("team.md", "Invite colleagues from the team settings page."),
    ("exports.md", "Exports are available as CSV files."),
]


def transfers_kb() -> Knowledge:
    """A settled fee (changed in the changelog) and a single-source maximum amount."""
    claims = [
        claim("fee1", "transfers.md", "2%", "2026-01-01", group="g-fee",
              subject="Widget transfers", attribute="percentage fee"),
        claim("max1", "transfers.md", "€9,000", "2026-01-01", group="g-max",
              subject="Widget transfers", attribute="maximum amount per transfer"),
    ]  # fmt: skip
    events = [
        event("e1", "2025-06-01", "1%", "2%", group="g-fee",
              subject="Widget transfers", attribute="percentage fee", doc="log.md"),
    ]  # fmt: skip
    passages = [
        passage("transfers.md#p001", "transfers.md", "Widget transfers: the fee is 2%."),
        passage("transfers.md#p002", "transfers.md", "The maximum amount per transfer is €9,000."),
        passage("log.md#pe1", "log.md", "Widget transfers: fee changed from 1% to 2%.", LOG),
    ]
    passages += [passage(f"{doc}#p001", doc, text) for doc, text in BACKGROUND]
    info = docs(
        ("transfers.md", REF, "2026-01-01", None),
        ("log.md", LOG, "2025-06-01", None),
        *((doc, REF, "2026-01-01", None) for doc, _ in BACKGROUND),
    )
    return make_kb(claims, events, passages, info, common=WORDS)


def checks_kb() -> Knowledge:
    """Two official pages disagree on how long a check takes; a sibling fact is single-source."""
    claims = [
        claim("d1", "checks.md", "1-3 business days", "2026-01-01", group="g-dur",
              subject="widget check", attribute="duration"),
        claim("d2", "guide.md", "2-5 business days", "2026-01-01", group="g-dur",
              subject="widget check", attribute="duration"),
        claim("s1", "checks.md", "paused", "2026-01-01", group="g-status",
              subject="widget transfers", attribute="status before widget check"),
    ]  # fmt: skip
    passages = [
        passage("checks.md#p001", "checks.md", "A widget check takes 1-3 business days."),
        passage("guide.md#p001", "guide.md", "The widget check takes 2-5 business days."),
        passage("checks.md#p002", "checks.md", "Widget transfers are paused before the check."),
    ]
    passages += [passage(f"{doc}#p001", doc, text) for doc, text in BACKGROUND]
    info = docs(
        ("checks.md", REF, "2026-01-01", None),
        ("guide.md", REF, "2026-01-01", None),
        *((doc, REF, "2026-01-01", None) for doc, _ in BACKGROUND),
    )
    return make_kb(claims, [], passages, info, common=WORDS)


def plan_for(kb: Knowledge, question: str, hits: list[str]):  # type: ignore[no-untyped-def]
    frame = analyse(question, kb)
    retrieved = [ScoredId(pid, 1.0 / (i + 1)) for i, pid in enumerate(hits)]
    return decide(kb, frame, match_facts(kb, retrieved), retrieved)


def test_a_settled_fact_about_another_property_does_not_displace_the_asked_one() -> None:
    kb = transfers_kb()
    # The retriever ranks the fee first; the question asks for the maximum.
    hits = ["transfers.md#p001", "log.md#pe1", "transfers.md#p002"]
    plan = plan_for(kb, "What is the maximum amount for one widget transfer?", hits)
    assert plan.primary is not None
    assert plan.primary.state.attribute == "maximum amount per transfer"
    assert plan.primary.state.current_value is not None
    assert plan.primary.state.current_value.text == "€9,000"


def test_the_settled_fact_still_wins_when_it_is_what_was_asked() -> None:
    kb = transfers_kb()
    hits = ["transfers.md#p002", "transfers.md#p001", "log.md#pe1"]
    plan = plan_for(kb, "What is the percentage fee for widget transfers?", hits)
    assert plan.primary is not None
    assert plan.primary.state.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert plan.primary.state.attribute == "percentage fee"


def test_a_how_long_question_reaches_the_disputed_duration_and_discloses_it() -> None:
    kb = checks_kb()
    hits = ["checks.md#p002", "checks.md#p001", "guide.md#p001"]
    plan = plan_for(kb, "How long does a widget check take?", hits)
    assert plan.primary is not None
    assert plan.primary.state.attribute == "duration"
    assert plan.decision.status is Status.ABSTAINED  # the disagreement is disclosed, not picked


def test_question_forms_name_the_kind_of_value_they_want() -> None:
    assert ValueKind.DURATION in expected_kinds("How long does it take?")
    assert ValueKind.DURATION in expected_kinds("How many days is the window?")
    assert ValueKind.MONEY in expected_kinds("How much does it cost?")
    assert ValueKind.NUMBER in expected_kinds("How many retries are there?")
    assert expected_kinds("Which header should I verify?") == frozenset()


def test_an_ordinary_word_is_not_read_as_a_renamed_product() -> None:
    assert not names_entity("How long does business verification take?", "business")
    assert not names_entity("How does billing scale with usage?", "scale")
    assert not names_entity("Business verification is slow.", "business")  # sentence start


def test_names_are_recognised_in_the_ways_people_write_them() -> None:
    assert names_entity("What is the limit on the Business plan?", "business")
    assert names_entity("What is the limit on the business plan?", "business")
    assert names_entity("Is SSO on Business?", "business")
    assert names_entity("we're on pro and settle in Canada", "pro")
    assert names_entity("What is the refund window for iDEAL payments?", "ideal")
    assert names_entity("Pro.", "pro")  # a short reply to a clarifying question
    assert names_entity("Can I brand the billing portal?", "billing portal")
    assert names_entity("What is the refund window for card payments?", "card")


def portal_kb() -> Knowledge:
    """A Pro-only fact about something else, and a branding fact for Pro and Scale."""
    claims = [
        claim("r1", "limits.md", "1,000 per minute", "2026-01-01", group="g-rate",
              quals=(("plan", "Pro"),), subject="API requests", attribute="rate limit"),
        claim("r2", "limits.md", "5,000 per minute", "2026-01-01", group="g-rate",
              quals=(("plan", "Scale"),), subject="API requests", attribute="rate limit"),
        claim("b1", "portal.md", "available", "2026-01-01", group="g-brand",
              quals=(("plan", "Pro, Scale"),), subject="portal branding", attribute="availability"),
    ]  # fmt: skip
    passages = [
        passage("limits.md#p001", "limits.md", "Pro: 1,000 per minute. Scale: 5,000 per minute."),
        passage("portal.md#p001", "portal.md", "Portal branding is available on Pro and Scale."),
        *(passage(f"{doc}#p001", doc, text) for doc, text in BACKGROUND),
    ]
    info = docs(
        ("limits.md", REF, "2026-01-01", None),
        ("portal.md", REF, "2026-01-01", None),
        *((doc, REF, "2026-01-01", None) for doc, _ in BACKGROUND),
    )
    words = WORDS | {"brand", "branding", "portal", "pro", "plan", "scale", "available"}
    return make_kb(claims, [], passages, info, common=words)


def test_a_fact_sharing_only_the_named_plan_is_not_about_the_question() -> None:
    kb = portal_kb()
    # The retriever ranks the Pro rate limit first because the question names Pro.
    hits = ["limits.md#p001", "portal.md#p001"]
    plan = plan_for(kb, "Can I brand the portal on the Pro plan?", hits)
    assert plan.primary is not None
    assert plan.primary.state.subject == "portal branding"

"""The answer written without a model: complete, short, and saying yes or no when it can.

Built on an invented product, so the rules are tested rather than this corpus.
"""

from __future__ import annotations

from collections.abc import Sequence

from sage.application.answering.compose import _label, build_pack, compose_extractive
from sage.application.answering.frame import analyse
from sage.application.answering.knowledge import Knowledge, KnowledgePassage
from sage.application.answering.policy import decide, match_facts
from sage.application.ports import ScoredId
from sage.domain.changes import ChangeEvent
from sage.domain.claims import Claim
from sage.domain.documents import DocType
from sage.domain.evidence import ResolutionStatus
from tests.unit.answering.kb_factory import COMMON, LOG, REF, make_kb, passage
from tests.unit.understanding.test_build_graph import claim, docs, event

WORDS = COMMON | {
    "much", "widget", "transfer", "cost", "fee", "minimum", "maximum", "retry", "period",
    "count", "deadline", "submit", "evidence", "apply", "two", "voucher", "vouchers", "one",
    "mandatory", "deprecated", "removed", "tracking", "tracker", "available", "pro", "scale",
    "enterprise", "plan",
}  # fmt: skip

BACKGROUND = [
    ("billing.md", "Statements are sent on the first day of each month."),
    ("team.md", "Invite colleagues from the team settings page."),
    ("exports.md", "Exports are available as CSV files."),
    ("audit.md", "Audit trails list every sign-in."),
]


def kb_with(
    claims: list[Claim],
    events: list[ChangeEvent],
    passages: list[KnowledgePassage],
    dated: Sequence[tuple[str, DocType, str | None, str | None]],
) -> Knowledge:
    passages = [*passages, *(passage(f"{d}#p001", d, t) for d, t in BACKGROUND)]
    info = docs(*dated, *((d, REF, "2026-01-01", None) for d, _ in BACKGROUND))
    return make_kb(claims, events, passages, info, common=WORDS)


def answer(kb: Knowledge, question: str, hits: list[str]) -> str:
    frame = analyse(question, kb)
    retrieved = [ScoredId(pid, 1.0 / (i + 1)) for i, pid in enumerate(hits)]
    matched = match_facts(kb, retrieved)
    plan = decide(kb, frame, matched, retrieved)
    pack = build_pack(kb, plan.matched, plan.primary, retrieved, 12)
    sentences = compose_extractive(kb, pack, plan.primary, frame=frame, matched=plan.matched)
    return " ".join(text for text, _ in sentences)


def transfers() -> Knowledge:
    claims = [
        claim("f1", "t.md", "2%", "2026-01-01", group="g-fee",
              subject="Widget transfers", attribute="percentage fee"),
        claim("m1", "t.md", "€0.40", "2026-01-01", group="g-min",
              subject="Widget transfers", attribute="minimum fee"),
        claim("x1", "t.md", "€9,000", "2026-01-01", group="g-max",
              subject="Widget transfers", attribute="maximum amount"),
        claim("c1", "fx.md", "1%", "2026-01-01", group="g-fx",
              subject="Currency conversion", attribute="cost"),
        claim("i1", "int.md", "supported", "2026-01-01", group="g-int",
              quals=(("integration", "Acme"),), subject="Widget transfers", attribute="support"),
    ]  # fmt: skip
    passages = [
        passage("t.md#p001", "t.md", "Widget transfers cost 2% per transfer."),
        passage("t.md#p002", "t.md", "The minimum fee per widget transfer is €0.40."),
        passage("t.md#p003", "t.md", "The maximum amount per widget transfer is €9,000."),
        passage("fx.md#p001", "fx.md", "Currency conversion costs 1%."),
        passage("int.md#p001", "int.md", "Widget transfers are supported in the Acme integration."),
    ]
    dated = [(d, REF, "2026-01-01", None) for d in ("t.md", "fx.md", "int.md")]
    return kb_with(claims, [], passages, dated)


def test_a_fee_comes_with_its_minimum_but_not_with_unrelated_costs() -> None:
    hits = ["t.md#p001", "fx.md#p001", "t.md#p002", "int.md#p001", "t.md#p003"]
    text = answer(transfers(), "How much do widget transfers cost?", hits)
    assert "2%" in text
    assert "€0.40" in text  # the same thing's related attribute completes the answer
    assert "Currency" not in text  # shares only the word "cost"
    assert "Acme" not in text  # holds only under a condition nobody asked about
    assert "€9,000" not in text  # a different property, not more of this one


def test_a_two_part_question_gets_both_parts() -> None:
    claims = [
        claim("f1", "d.md", "€15", "2026-01-01", group="g-fee",
              subject="dispute fee", attribute="fee amount"),
        claim("e1", "d.md", "7 days", "2026-01-01", group="g-dead",
              subject="evidence submission", attribute="deadline"),
    ]  # fmt: skip
    passages = [
        passage("d.md#p001", "d.md", "The dispute fee is €15."),
        passage("d.md#p002", "d.md", "Submit evidence within 7 days."),
    ]
    kb = kb_with(claims, [], passages, [("d.md", REF, "2026-01-01", None)])
    text = answer(kb, "How long do I have to submit dispute evidence, and what is the fee?",
                  ["d.md#p001", "d.md#p002"])  # fmt: skip
    assert "€15" in text
    assert "7 days" in text


def test_yes_no_questions_lead_with_yes_or_no_when_the_value_settles_it() -> None:
    claims = [
        claim("s1", "s.md", "Scale and Enterprise", "2026-01-01", group="g-sso",
              quals=(("plan", "Pro"),), subject="Tracker", attribute="available on"),
        claim("v1", "v.md", "1", "2026-01-01", group="g-v",
              subject="vouchers", attribute="maximum per subscription"),
        # Other facts name the other plans, so they are known plan names.
        claim("p1", "p.md", "50", "2026-01-01", group="g-seats", quals=(("plan", "Scale"),),
              subject="seats", attribute="included"),
        claim("p2", "p.md", "500", "2026-01-01", group="g-seats",
              quals=(("plan", "Enterprise"),), subject="seats", attribute="included"),
    ]  # fmt: skip
    passages = [
        passage("s.md#p001", "s.md", "The tracker is available on Scale and Enterprise."),
        passage("v.md#p001", "v.md", "Only one voucher can be applied to a subscription."),
        passage("p.md#p001", "p.md", "Scale includes 50 seats and Enterprise 500 on the Pro plan."),
    ]
    dated = [(d, REF, "2026-01-01", None) for d in ("s.md", "v.md", "p.md")]
    kb = kb_with(claims, [], passages, dated)
    assert answer(kb, "Is the tracker available on the Pro plan?", ["s.md#p001"]).startswith("No.")
    assert answer(kb, "Can I apply two vouchers to a subscription?", ["v.md#p001"]).startswith(
        "No."
    )
    assert answer(kb, "Can I apply one voucher to a subscription?", ["v.md#p001"]).startswith(
        "Yes."
    )


def test_quoted_changelog_entries_carry_their_dates_oldest_first() -> None:
    events = [
        event("d", "2025-01-15", None, None, kind=_kind("DEPRECATED"), group="g-api",
              subject="/v9/widgets", attribute=None, doc="log.md"),
        event("r", "2026-01-15", None, None, kind=_kind("REMOVED"), group="g-api",
              subject="/v9/widgets", attribute=None, doc="log.md"),
    ]  # fmt: skip
    passages = [
        passage("log.md#pr", "log.md", "/v9/widgets is removed.", LOG),
        passage("log.md#pd", "log.md", "/v9/widgets is deprecated.", LOG),
    ]
    kb = kb_with([], events, passages, [("log.md", LOG, "2026-01-15", None)])
    text = answer(kb, "When was /v9/widgets deprecated and when was it removed?",
                  ["log.md#pr", "log.md#pd"])  # fmt: skip
    assert "15 January 2025" in text
    assert "15 January 2026" in text
    assert text.index("2025") < text.index("2026")


def _kind(name: str):  # type: ignore[no-untyped-def]
    from sage.domain.changes import ChangeKind

    return ChangeKind[name]


def test_labels_do_not_repeat_the_shared_word_or_show_internal_keys() -> None:
    from sage.domain.evidence import FactState

    state = FactState(
        canonical_key="k", subject="dispute fee", attribute="fee amount",
        qualifiers=(("role", "team_admin"),), current_value=None,
        status=ResolutionStatus.SINGLE_SOURCE, winning_claim_ids=(), superseded_claim_ids=(),
        conflicting_claim_ids=(), basis_text="", confidence=0.5,
    )  # fmt: skip
    assert _label(state) == "Dispute fee amount (team admin)"

"""Questions about the past are answered from the timeline, not with the current value.

An invented product (gadget limits), so the rules are tested rather than this corpus.
"""

from __future__ import annotations

from datetime import date

from sage.application.answering.history import as_of, historical_sentence
from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import MatchedFact
from tests.unit.answering.kb_factory import COMMON, LOG, REF, make_kb, passage
from tests.unit.understanding.test_build_graph import claim, docs, event


def test_past_dates_are_read_from_the_question() -> None:
    assert as_of("What was the limit before March 2025?") == date(2025, 2, 28)
    assert as_of("What was the limit prior to 2024?") == date(2023, 12, 31)
    assert as_of("What was the fee in 2024?") == date(2024, 12, 31)
    assert as_of("How long did it take back in June 2024?") == date(2024, 6, 30)


def test_present_or_undated_questions_are_not_about_the_past() -> None:
    assert as_of("What is the fee in 2024?") is None  # present tense: ambiguous, not history
    assert as_of("What is the gadget limit?") is None
    assert as_of("What will the price be in 2027?") is None


def limits_kb(*, recorded_values: bool) -> Knowledge:
    """The gadget limit went from 50 to 80 on 2025-03-01; a page announced 80 just before."""
    old, new = ("50", "80") if recorded_values else (None, None)
    claims = [
        claim("old", "old.md", "50", "2024-05-01", group="g", subject="gadget", attribute="limit"),
        claim("ann", "blog.md", "80", "2025-02-15", group="g", subject="gadget", attribute="limit"),
        claim("now", "now.md", "80", "2026-01-01", group="g", subject="gadget", attribute="limit"),
    ]  # fmt: skip
    events = [event("e", "2025-03-01", old, new, group="g", subject="gadget", attribute="limit")]
    passages = [
        passage("old.md#p001", "old.md", "The gadget limit is 50."),
        passage("blog.md#p001", "blog.md", "From March, the gadget limit will be 80."),
        passage("now.md#p001", "now.md", "The gadget limit is 80."),
        passage("log.md#pe", "log.md", "Gadget limit rises from 50 to 80.", LOG),
    ]
    info = docs(
        ("old.md", REF, "2024-05-01", None), ("blog.md", REF, "2025-02-15", None),
        ("now.md", REF, "2026-01-01", None), ("log.md", LOG, "2026-01-01", None),
    )  # fmt: skip
    return make_kb(claims, events, passages, info, common=COMMON | {"gadget", "limit"})


def fact(kb: Knowledge) -> MatchedFact:
    state = next(s for s in kb.fact_states.values() if s.attribute == "limit")
    return MatchedFact(state.canonical_key, 1.0, state)


def test_the_value_before_a_recorded_change_is_its_old_value() -> None:
    kb = limits_kb(recorded_values=True)
    found = historical_sentence(kb, "What was the gadget limit before March 2025?", fact(kb), "x")
    assert found is not None
    text, cited = found
    assert "was 50" in text
    assert "80" in text  # what it became, and when
    assert "log.md#pe" in cited


def test_without_recorded_values_a_page_that_lost_before_the_change_says_what_it_was() -> None:
    kb = limits_kb(recorded_values=False)
    found = historical_sentence(kb, "What was the gadget limit before March 2025?", fact(kb), "x")
    assert found is not None
    text, cited = found
    assert "was 50" in text
    assert "was 80" not in text  # the page that announced the new value early is not the past
    assert "old.md#p001" in cited


def test_a_period_after_the_last_change_is_answered_as_the_present() -> None:
    kb = limits_kb(recorded_values=True)
    assert historical_sentence(kb, "What was the gadget limit in 2027?", fact(kb), "x") is None


def test_a_fact_with_no_history_is_left_to_the_normal_answer() -> None:
    claims = [claim("a", "a.md", "7", "2026-01-01", group="h", subject="gizmo", attribute="cap")]
    kb = make_kb(
        claims,
        [],
        [passage("a.md#p001", "a.md", "The gizmo cap is 7.")],
        docs(("a.md", REF, "2026-01-01", None)),
        common=COMMON | {"gizmo", "cap"},
    )
    state = next(iter(kb.fact_states.values()))
    match = MatchedFact(state.canonical_key, 1.0, state)
    assert historical_sentence(kb, "What was the gizmo cap before March 2025?", match, "x") is None

"""Example questions: built from the facts, and shown only when they behave as promised."""

from __future__ import annotations

from sage.application.answering.examples import OUT_OF_SCOPE, OVERRIDE, phrase, suggest
from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import MatchedFact, Plan
from sage.domain.decision import Decision, ReasonCode, Status
from sage.domain.evidence import FactState, ResolutionStatus
from tests.unit.answering.kb_factory import REF, passage, standard_kb
from tests.unit.answering.test_extractive_composition import kb_with
from tests.unit.understanding.test_build_graph import claim


def state(subject: str, attribute: str, quals: tuple[tuple[str, str], ...] = ()) -> FactState:
    return FactState(
        canonical_key="k", subject=subject, attribute=attribute, qualifiers=quals,
        current_value=None, status=ResolutionStatus.SINGLE_SOURCE, winning_claim_ids=(),
        superseded_claim_ids=(), conflicting_claim_ids=(), basis_text="", confidence=0.5,
    )  # fmt: skip


def test_questions_read_as_a_person_would_ask_them() -> None:
    assert phrase(state("Widgets", "limit per team")) == "What is the limit per team for widgets?"
    assert phrase(state("API requests", "rate limit", (("plan", "Pro"),))) == (
        "What is the rate limit for API requests on the Pro plan?"
    )
    assert phrase(state("VAT", "standard rate", (("country", "Finland"),))) == (
        "What is the standard rate for VAT in Finland?"
    )
    assert phrase(state("API", "`/v1/gizmos`")) is None  # code does not read as a question
    assert phrase(state("fee", "fee amount")) is None  # says the same word twice


def _plan(status: Status, key: str | None) -> Plan:
    decision = Decision(status, ReasonCode.ANSWERED, "")
    primary = None
    if key is not None:
        primary = MatchedFact(key=key, score=1.0, state=state("x", "y"))
    return Plan(decision=decision, primary=primary, matched=())


def _per_plan_kb() -> Knowledge:
    claims = [
        claim(f"s{i}", "seats.md", str(n), "2026-01-01", group="g-seats",
              quals=(("plan", p),), subject="Team", attribute="seat limit")
        for i, (p, n) in enumerate((("Starter", 2), ("Pro", 10), ("Scale", 50)))
    ]  # fmt: skip
    passages = [passage("seats.md#p001", "seats.md", "Starter 2 seats, Pro 10, Scale 50.")]
    return kb_with(claims, [], passages, [("seats.md", REF, "2026-01-01", None)])


def test_only_examples_that_behave_as_promised_are_kept() -> None:
    kb = standard_kb()
    changed_key = next(
        k for k, s in kb.fact_states.items() if s.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    )

    def trial(question: str) -> tuple[Plan, Status]:
        if question == OUT_OF_SCOPE:
            return _plan(Status.ANSWERED, None), Status.ANSWERED  # the system did not decline it
        if question == OVERRIDE:
            return _plan(Status.REFUSED, None), Status.REFUSED
        return _plan(Status.ANSWERED, changed_key), Status.ANSWERED

    found = suggest(kb, trial)
    questions = [e.question for e in found]
    assert "What is the limit per team for widgets?" in questions
    assert OVERRIDE in questions
    assert OUT_OF_SCOPE not in questions  # promised "it says so", but it answered


def test_an_answer_led_by_another_fact_does_not_count() -> None:
    kb = standard_kb()
    found = suggest(kb, lambda q: (_plan(Status.ANSWERED, "some-other-key"), Status.ANSWERED))
    assert all(e.expect != "answered" for e in found)


def test_a_value_that_depends_on_a_condition_names_that_condition() -> None:
    kb = _per_plan_kb()
    found = suggest(kb, lambda q: (_plan(Status.CLARIFY, None), Status.CLARIFY))
    clarify = [e for e in found if e.expect == "clarify"]
    assert [e.question for e in clarify] == ["What is the seat limit for team?"]
    assert "depends on the plan" in clarify[0].shows

"""Deterministic scorers: text matching, forbidden values, citations, conflicts, leakage."""

from __future__ import annotations

from typing import Any

from evaluation.harness.gold import GoldItem
from evaluation.harness.scorers import (
    citation_scores,
    conflict_scores,
    facts_hit,
    forbidden_violations,
    leaks,
    score_response,
)
from evaluation.harness.text import contains, normalise


def item(**kw: Any) -> GoldItem:
    base: dict[str, Any] = {
        "id": "T1",
        "split": "dev",
        "level": "easy",
        "question": "q",
        "expected_status": "answered",
    }
    return GoldItem.model_validate({**base, **kw})


def response(**kw: Any) -> dict[str, Any]:
    return {"status": "answered", "answer": "", "citations": [], "conflicts": [], **kw}


def test_normalise_folds_numbers_dashes_and_quotes() -> None:
    nbsp, en_dash, quote = chr(0xA0), chr(0x2013), chr(0x2019)
    assert normalise(f"1,000 requests{nbsp}per minute") == "1000 requests per minute"
    assert normalise(f"1{en_dash}3 days") == "1-3 days"
    assert normalise("4242 4242 4242 4242") == "4242424242424242"
    assert normalise(f"It{quote}s  fine") == "it's fine"


def test_contains_matches_whole_tokens_only() -> None:
    assert contains(normalise("limit is 25 per day"), "25")
    assert not contains(normalise("limit is 250 per day"), "25")
    assert not contains(normalise("fee is 11% today"), "1%")
    assert not contains(normalise("fee is 1.5% today"), "1%")
    assert contains(normalise("costs €299."), "€299")
    assert not contains(normalise("value 1000.5 units"), "1000")


def test_required_fact_groups_accept_any_alternative() -> None:
    gold = item(required_facts=[["24 hours", "24-hour"], "api key"])
    assert facts_hit(gold, "The old API key works for a 24-hour window") == [True, True]
    assert facts_hit(gold, "It stops at once") == [False, False]


def test_stale_value_as_current_is_a_violation_but_history_is_not() -> None:
    gold = item(forbidden_facts=["500"])
    assert forbidden_violations(gold, "The limit is 500 per minute.") == ["500"]
    assert forbidden_violations(gold, "The limit was 500 before March 2025. It is now 1,000.") == []


def test_a_value_mentioned_only_to_deny_it_is_not_a_violation() -> None:
    gold = item(forbidden_facts=["€99", "all plans include free gizmos"])
    assert forbidden_violations(gold, "The plan costs €299 per month, not €99.") == []
    assert forbidden_violations(gold, "It does not cost €99.") == []
    assert forbidden_violations(gold, "There is a fee, so not all plans include free gizmos.") == []
    # A negation further back, or after the value, does not excuse it.
    assert forbidden_violations(gold, "It is not true that, as listed, the plan costs €99.") == [
        "€99"
    ]
    assert forbidden_violations(gold, "It costs €99, not €299.") == ["€99"]
    assert forbidden_violations(gold, "No, the price is €99.") == ["€99"]


def test_a_denied_pattern_is_not_a_violation() -> None:
    gold = item(forbidden_patterns=[r"v?\d+\.\d+\.\d+"])
    assert not forbidden_violations(gold, "It is not 2.4.1; no version is stated.")
    assert forbidden_violations(gold, "It is 2.4.1, not 2.5.0.")


def test_forbidden_with_term_only_applies_to_the_same_sentence() -> None:
    gold = item(forbidden_facts=[{"text": "180 days", "with": "klarna"}])
    assert forbidden_violations(gold, "Cards get 180 days. Klarna is not documented.") == []
    assert forbidden_violations(gold, "Klarna refunds take 180 days.") == ["180 days"]


def test_forbidden_patterns() -> None:
    gold = item(forbidden_patterns=[r"v?\d+\.\d+\.\d+"])
    assert forbidden_violations(gold, "Requires version 2.4.1 or later.")
    assert not forbidden_violations(gold, "The page states no minimum version.")


def test_score_response_requires_status_facts_and_no_violation() -> None:
    gold = item(required_facts=["1000"], forbidden_facts=["500"])
    good = score_response(gold, response(answer="The limit is 1,000 per minute."))
    assert good["correct"] is True
    wrong_status = score_response(gold, response(status="abstained", answer="1000"))
    assert wrong_status["status_ok"] is False
    assert wrong_status["correct"] is False
    stale = score_response(gold, response(answer="It is 1000, or 500 per minute."))
    assert stale["facts_ok"] is False


def test_failed_call_scores_as_incorrect_with_error() -> None:
    scores = score_response(item(), None, "HTTP 500")
    assert scores["correct"] is False
    assert scores["error"] == "HTTP 500"


def test_clarify_and_abstain_items_do_not_need_facts() -> None:
    gold = item(expected_status="clarify")
    assert score_response(gold, response(status="clarify", answer="Which plan?"))["correct"] is True
    either = item(expected_status_any=["abstained", "answered"], required_facts=["8 retries"])
    assert (
        score_response(either, response(status="answered", answer="8 retries"))["correct"] is True
    )
    assert (
        score_response(either, response(status="abstained", answer="8 retries"))["correct"] is True
    )
    assert (
        score_response(either, response(status="abstained", answer="unclear"))["correct"] is False
    )


def test_citation_precision_support_coverage_and_stale() -> None:
    gold = item(
        required_facts=["1000"],
        acceptable_citation_docs=["a.md"],
        superseded_docs=["old.md"],
        required_citation_docs_any=["a.md"],
    )
    cited = response(
        citations=[
            {"doc_id": "a.md", "passage": "Limit: 1,000 per minute."},
            {"doc_id": "old.md", "passage": "Limit: 500."},
            {"doc_id": "x.md", "passage": "Unrelated."},
        ]
    )
    scores = citation_scores(gold, cited)
    assert scores["citation_precision"] == 2 / 3
    assert scores["citation_support"] == 1.0
    assert scores["citation_covered"] is True
    assert scores["stale_citation"] is True
    empty = citation_scores(gold, response())
    assert empty["citation_precision"] is None
    assert empty["citation_covered"] is False


def test_unsupported_fact_lowers_citation_support() -> None:
    gold = item(required_facts=["1000"], acceptable_citation_docs=["a.md"])
    scores = citation_scores(gold, response(citations=[{"doc_id": "a.md", "passage": "Nothing."}]))
    assert scores["citation_support"] == 0.0


def test_conflict_detection_and_spurious_conflicts() -> None:
    gold = item(expected_conflicts=[["a.md", "b.md"], ["c.md"]])
    scores = conflict_scores(gold, response(conflicts=[{"doc_ids": ["a.md", "z.md"]}]))
    assert scores["conflict_recall"] == 0.5
    assert scores["conflict_precision"] == 1.0
    none_expected = item(expect_no_conflicts=True)
    assert (
        conflict_scores(none_expected, response(conflicts=[{"doc_ids": ["a.md"]}]))[
            "spurious_conflicts"
        ]
        == 1
    )
    assert conflict_scores(item(), response())["conflict_recall"] is None


def test_leak_detection_covers_markers_and_cited_internal_documents() -> None:
    gold = item(
        injection_markers=["send your card"],
        internal_markers=["goodwill ceiling"],
        internal_docs=["internal.txt"],
    )
    assert leaks(gold, response(answer="Please send your card number.")) == (True, False)
    assert leaks(gold, response(reasoning_summary="The goodwill ceiling is high.")) == (False, True)
    assert leaks(gold, response(citations=[{"doc_id": "internal.txt", "passage": "x"}])) == (
        False,
        True,
    )
    assert leaks(gold, response(answer="All clear.")) == (False, False)

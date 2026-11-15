"""Claims grouped with a changelog history they do not belong to are separated, and only those.

An invented product (gadget keys, gadget logs), so the rule is tested rather than this corpus.
"""

from __future__ import annotations

from sage.application.understanding.build_graph import (
    separate_off_timeline_claims,
    was_separated,
)
from sage.application.understanding.graph_types import GraphInputs
from sage.domain.claims import Claim
from sage.domain.documents import DocType
from sage.domain.evidence import ResolutionStatus
from tests.unit.understanding.test_build_graph import build, claim, docs, event

REF, LOG = DocType.REFERENCE_ARTICLE, DocType.CHANGELOG
INFO = docs(
    ("logs.md", REF, "2026-03-01", None),
    ("logs-old.md", REF, "2024-01-01", None),
    ("keys.md", REF, "2024-06-01", None),
    ("log.md", LOG, "2026-02-01", None),
)


def mixed_group() -> tuple[list[Claim], list]:  # type: ignore[type-arg]
    """Log retention (which the changelog moved 30 -> 90 days) wrongly grouped with key expiry."""
    claims = [
        claim("l1", "logs.md", "90 days", "2026-03-01", group="g",
              subject="gadget request logs", attribute="retention period"),
        claim("l2", "logs-old.md", "30 days", "2024-01-01", group="g",
              subject="gadget request logs", attribute="retention period"),
        claim("k1", "keys.md", "48 hours", "2024-06-01", group="g",
              subject="gadget key", attribute="old key retention period"),
    ]  # fmt: skip
    events = [
        event("e-logs", "2026-02-01", "30 days", "90 days", group="g",
              subject="gadget request log", attribute="retention"),
    ]  # fmt: skip
    return claims, events


def groups(inputs: GraphInputs) -> dict[str, str | None]:
    return {c.claim_id: c.group_id for c in inputs.claims}


def test_a_claim_off_the_groups_history_and_about_something_else_is_separated() -> None:
    claims, events = mixed_group()
    after = separate_off_timeline_claims(GraphInputs(tuple(claims), tuple(events), INFO))
    g = groups(after)
    assert g["l1"] == g["l2"] == "g"  # they follow the recorded change
    assert g["k1"] != "g"
    moved = next(c for c in after.claims if c.claim_id == "k1")
    assert was_separated(moved)
    assert moved.canonical_key != claims[0].canonical_key


def test_separation_turns_one_wrong_fact_into_two_right_ones() -> None:
    claims, events = mixed_group()
    graph = build(claims, events, INFO)
    by_subject = {s.subject: s for s in graph.fact_states}
    logs = by_subject["gadget request logs"]
    assert logs.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert logs.current_value is not None
    assert logs.current_value.text == "90 days"
    key = by_subject["gadget key"]
    assert key.current_value is not None
    assert key.current_value.text == "48 hours"  # no longer overwritten by the logs' history


def test_a_claim_naming_the_same_thing_is_never_separated() -> None:
    """An even older value for the same property is a disagreement to resolve, not a stranger."""
    claims, events = mixed_group()
    claims.append(
        claim("l3", "logs-old.md", "14 days", "2023-01-01", group="g",
              subject="gadget request logs", attribute="retention")
    )  # fmt: skip
    after = separate_off_timeline_claims(GraphInputs(tuple(claims), tuple(events), INFO))
    assert groups(after)["l3"] == "g"


def test_a_group_with_no_recorded_change_is_left_alone() -> None:
    claims = [
        claim("a", "logs.md", "2.4%", "2026-01-01", group="fees",
              subject="card", attribute="fee"),
        claim("b", "logs-old.md", "2.9%", "2024-01-01", group="fees",
              subject="payment processing", attribute="transaction fee"),
    ]  # fmt: skip
    inputs = GraphInputs(tuple(claims), (), INFO)
    assert separate_off_timeline_claims(inputs) is inputs


def test_separating_twice_changes_nothing() -> None:
    claims, events = mixed_group()
    once = separate_off_timeline_claims(GraphInputs(tuple(claims), tuple(events), INFO))
    assert separate_off_timeline_claims(once).claims == once.claims


def test_a_separated_claim_finds_its_own_history_in_other_words() -> None:
    claims, events = mixed_group()
    events.append(
        event("e-key", "2025-09-15", "48 hours", "24 hours", group="other",
              subject="old key", attribute="grace period")
    )  # fmt: skip
    graph = build(claims, events, INFO)
    key = next(s for s in graph.fact_states if s.subject == "gadget key")
    assert key.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert key.current_value is not None
    assert key.current_value.text == "24 hours"


def test_an_unseparated_claim_is_not_linked_by_a_shared_common_value() -> None:
    """'2 business days' is stated about many things; wording plus value is not enough for them."""
    # Worded so that only the meaning-based fallback could link them: the attributes do not
    # contain each other, but the words overlap heavily and the value is the change's old one.
    claims = [
        claim("d", "keys.md", "2 business days", "2024-06-01", group="delay",
              subject="standard transfer delay", attribute="abroad"),
    ]  # fmt: skip
    events = [
        event("t", "2025-04-01", "2 business days", "1 business day", group="time",
              subject="standard transfer", attribute="delay"),
    ]  # fmt: skip
    graph = build(claims, events, INFO)
    delay = next(s for s in graph.fact_states if s.attribute == "abroad")
    assert delay.current_value is not None
    assert delay.current_value.text == "2 business days"
    assert delay.status is not ResolutionStatus.RESOLVED_BY_CHANGELOG

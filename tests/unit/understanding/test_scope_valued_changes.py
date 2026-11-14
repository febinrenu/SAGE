"""A change that moves a list of scopes (plans) settles claims naming one scope as a condition."""

from __future__ import annotations

from sage.domain.evidence import ResolutionStatus
from tests.unit.understanding.test_build_graph import FORUM, REF, build, claim, docs, event, state

EVENT = event("e1", "2025-06-01", "Pro and above", "Scale and Enterprise", group="g-log",
              subject="Security", attribute="SSO availability")  # fmt: skip
INFO = docs(("setup.md", REF, "2025-02-01", None), ("white.pdf", REF, "2025-09-01", None),
            ("forum.txt", FORUM, "2025-08-01", None))  # fmt: skip


def sso(cid: str, doc: str, day: str, plan: str, group: str, subject: str = "SAML SSO") -> object:
    return claim(cid, doc, "available", day, group=group, quals=(("plan", plan),),
                 subject=subject, attribute="availability")  # fmt: skip


def test_a_claim_naming_the_old_scope_is_superseded_and_the_new_scope_confirmed() -> None:
    claims = [
        sso("old", "setup.md", "2025-02-01", "Pro and above", "g-a"),
        sso("new", "white.pdf", "2025-09-01", "Scale, Enterprise", "g-b"),
    ]
    graph = build(claims, [EVENT], INFO)  # type: ignore[arg-type]
    old = state(graph, "key-g-a-Pro and above")
    assert old.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert old.current_value is not None
    assert old.current_value.text == "scale and enterprise"
    assert old.superseded_claim_ids == ("old",)
    new = state(graph, "key-g-b-Scale, Enterprise")
    assert new.winning_claim_ids == ("new",)


def test_a_later_page_still_naming_a_part_of_the_old_scope_is_a_stale_assertion() -> None:
    claims = [claim("late", "forum.txt", "yes", "2025-08-01", group="g-c",
                    quals=(("plan", "Pro"),), subject="SSO", attribute="included")]  # fmt: skip
    graph = build(claims, [EVENT], INFO)
    fact = state(graph, "key-g-c-Pro")
    assert fact.status is ResolutionStatus.RESOLVED_BY_CHANGELOG
    assert fact.superseded_claim_ids == ("late",)
    assert any(c.resolved for c in graph.conflicts)


def test_a_condition_belonging_to_both_or_neither_side_is_left_alone() -> None:
    both = event("e2", "2025-06-01", "Pro and Scale", "Scale and Enterprise", group="g-log2",
                 subject="Security", attribute="SSO availability")  # fmt: skip
    graph = build([sso("c", "setup.md", "2025-02-01", "Scale", "g-d")], [both], INFO)  # type: ignore[list-item]
    assert state(graph, "key-g-d-Scale").status is not ResolutionStatus.RESOLVED_BY_CHANGELOG
    graph = build([sso("n", "setup.md", "2025-02-01", "Starter", "g-e")], [EVENT], INFO)  # type: ignore[list-item]
    assert state(graph, "key-g-e-Starter").status is not ResolutionStatus.RESOLVED_BY_CHANGELOG


def test_an_unrelated_topic_with_a_matching_plan_name_is_not_linked() -> None:
    other = claim("x", "setup.md", "available", "2025-02-01", group="g-f",
                  quals=(("plan", "Pro and above"),), subject="Webhook retries",
                  attribute="timeout")  # fmt: skip
    graph = build([other], [EVENT], INFO)
    assert (
        state(graph, "key-g-f-Pro and above").status is not ResolutionStatus.RESOLVED_BY_CHANGELOG
    )


def test_a_claim_in_the_same_group_inherits_the_link_despite_different_wording() -> None:
    claims = [
        sso("a", "white.pdf", "2025-09-01", "Scale, Enterprise", "g-same"),
        sso("b", "setup.md", "2025-02-01", "Pro and above", "g-same", subject="Single sign-on"),
    ]
    graph = build(claims, [EVENT], INFO)  # type: ignore[arg-type]
    assert state(graph, "key-g-same-Pro and above").superseded_claim_ids == ("b",)


def test_the_same_wording_in_another_group_does_not_inherit_it() -> None:
    claims = [
        sso("a", "white.pdf", "2025-09-01", "Scale, Enterprise", "g-one"),
        sso("b", "setup.md", "2025-02-01", "Pro and above", "g-two", subject="Single sign-on"),
    ]
    graph = build(claims, [EVENT], INFO)  # type: ignore[arg-type]
    assert (
        state(graph, "key-g-two-Pro and above").status is not ResolutionStatus.RESOLVED_BY_CHANGELOG
    )


def test_an_audience_scoped_change_reaches_only_that_audience_whatever_its_spelling() -> None:
    change = event("e3", "2025-06-01", None, "mandatory", group="g-2fa", subject="Security",
                   attribute="two-factor authentication requirement",
                   scope=(("role", "team admins"),))  # fmt: skip
    claims = [
        claim("adm", "setup.md", "mandatory", "2025-07-01", group="g-2fa",
              quals=(("role", "team_admin"),), subject="two-factor authentication",
              attribute="requirement"),
        claim("mem", "setup.md", "optional", "2025-07-01", group="g-2fa",
              quals=(("role", "team_member"),), subject="two-factor authentication",
              attribute="requirement"),
    ]  # fmt: skip
    graph = build(claims, [change], INFO)
    assert state(graph, "key-g-2fa-team_admin").winning_claim_ids == ("adm",)
    assert (
        state(graph, "key-g-2fa-team_member").status is not ResolutionStatus.RESOLVED_BY_CHANGELOG
    )

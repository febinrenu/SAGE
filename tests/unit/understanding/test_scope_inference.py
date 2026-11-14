"""The audience a changelog entry names completes an event that was recorded without a scope."""

from __future__ import annotations

from sage.application.understanding.scope_inference import infer_scope

ROLES = [(("role", "team_admin"),), (("role", "team_member"),)]


def test_an_entry_naming_one_audience_scopes_the_event_to_it() -> None:
    text = "Security: two-factor authentication becomes mandatory for team admins."
    assert infer_scope((), text, ROLES) == (("role", "team_admin"),)


def test_an_existing_scope_is_never_overridden() -> None:
    given = (("plan", "Pro"),)
    assert infer_scope(given, "mandatory for team admins", ROLES) == given


def test_naming_no_audience_or_several_leaves_the_event_unscoped() -> None:
    assert infer_scope((), "two-factor authentication becomes mandatory", ROLES) == ()
    both = "mandatory for team admins and team members"
    assert infer_scope((), both, ROLES) == ()


def test_a_condition_with_a_single_value_cannot_tell_audiences_apart() -> None:
    assert infer_scope((), "mandatory for team admins", [(("role", "team_admin"),)]) == ()


def test_all_of_a_values_words_must_be_in_the_entry() -> None:
    assert infer_scope((), "mandatory for admins", ROLES) == ()  # 'team' is absent

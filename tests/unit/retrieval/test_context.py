"""Parent context prefixed to passages for matching."""

from __future__ import annotations

import pytest

from sage.application.retrieval.context import contextual_text


def test_title_and_headings_are_prefixed() -> None:
    assert (
        contextual_text("Payout schedule", ["Standard", "Timing"], "Pro: 2 business days.")
        == "Payout schedule > Standard > Timing. Pro: 2 business days."
    )


def test_a_heading_that_repeats_the_title_is_collapsed() -> None:
    assert contextual_text("Refunds", ["refunds"], "Text.") == "Refunds. Text."
    assert contextual_text("Refunds", ["Refunds", "Partial"], "Text.") == "Refunds > Partial. Text."


def test_empty_context_leaves_the_text_alone() -> None:
    assert contextual_text("", [], "  Just text. ") == "Just text."


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_headings_are_ignored(blank: str) -> None:
    assert contextual_text("Title", [blank], "Body.") == "Title. Body."

"""Recover the audience a changelog entry names when the extractor left the scope empty.

"Two-factor authentication becomes mandatory for team admins" restricts the change to one
audience, but a change recorded with no scope looks as if it applied to everyone and so attaches
to every audience's claims about the property. The entry's own words settle it: when it names
exactly one of the values that the property's claims use for a condition (team admins, among team
admins and team members), the change is scoped to that value. Nothing is invented: the value comes
from the claims and the entry must contain all of its words.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from sage.application.understanding.canonicalize import normalise_phrase
from sage.domain.claims import Qualifiers


def infer_scope(
    scope: Qualifiers, entry_text: str, group_qualifiers: Iterable[Qualifiers]
) -> Qualifiers:
    """The event's scope, completed from the entry text when it was empty and one value is named."""
    if scope:
        return scope
    values: dict[str, set[str]] = defaultdict(set)
    for qualifiers in group_qualifiers:
        for dimension, value in qualifiers:
            values[dimension].add(value)
    entry_words = set(normalise_phrase(entry_text).split())
    named: list[tuple[str, str]] = []
    for dimension, options in sorted(values.items()):
        if len(options) < 2:  # a condition with one value cannot tell audiences apart
            continue
        hits = [
            value
            for value in sorted(options)
            if (words := set(normalise_phrase(value).split())) and words <= entry_words
        ]
        if len(hits) == 1:
            named.append((dimension, hits[0]))
    return tuple(named) if len(named) == 1 else ()

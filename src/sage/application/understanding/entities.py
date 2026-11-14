"""Entity aliases created by renames. A rename is not a contradiction.

A `renamed` change event says the old name now means the new name. Every comparison runs through
this table first, so "branding on the old plan name" and "branding on the new plan name" are the
same statement.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sage.domain.changes import ChangeEvent, ChangeKind, EntityAlias
from sage.domain.errors import SageError


class AliasCycleError(SageError):
    """Renames form a loop (A to B and B back to A), so there is no final name."""


def _clean(name: str) -> str:
    """Collapse whitespace and drop surrounding markup such as backticks or quotes."""
    return " ".join(name.split()).strip("`'\" ")


@dataclass(frozen=True, slots=True)
class AliasTable:
    """Maps a lowercase alias to its final canonical name (renames are followed to the end)."""

    canonical: dict[str, str]
    aliases: tuple[EntityAlias, ...]

    def resolve(self, name: str) -> str:
        cleaned = _clean(name)
        return self.canonical.get(cleaned.lower(), cleaned)

    def terms_for(self, name: str) -> tuple[str, ...]:
        """The name together with every alias that resolves to the same entity."""
        target = self.resolve(name).lower()
        names = {target, name.lower()}
        names.update(alias for alias, final in self.canonical.items() if final.lower() == target)
        return tuple(sorted(names))


def build_alias_table(events: Iterable[ChangeEvent]) -> AliasTable:
    direct: dict[str, tuple[str, date, str]] = {}
    for event in sorted(events, key=lambda e: (e.effective_date, e.event_id)):
        if event.kind is not ChangeKind.RENAMED or not event.new_value_text:
            continue
        # The old name is the stated old value; fall back to the subject when none was given.
        old = _clean(event.old_value_text or event.subject)
        new = _clean(event.new_value_text)
        if old.lower() != new.lower():
            direct[old.lower()] = (new, event.effective_date, event.event_id)

    canonical: dict[str, str] = {}
    for alias in direct:
        seen = [alias]
        current = direct[alias][0]
        while current.lower() in direct:
            if current.lower() in seen:
                raise AliasCycleError(f"rename cycle through {current!r}")
            seen.append(current.lower())
            current = direct[current.lower()][0]
        canonical[alias] = current

    aliases = tuple(
        EntityAlias(alias=alias, entity=canonical[alias], valid_from=when, source_event_id=event_id)
        for alias, (_, when, event_id) in sorted(direct.items())
    )
    return AliasTable(canonical=canonical, aliases=aliases)

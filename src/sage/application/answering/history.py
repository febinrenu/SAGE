"""Questions about the past: "What was X before March 2025?"

The changelog records when each value changed, so the value in force at a past date can be read
off the timeline instead of the current one. This is decided before any model writes, because
a model shown the current value tends to repeat it.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

from sage.application.answering.knowledge import Knowledge
from sage.application.answering.policy import MatchedFact
from sage.domain.changes import ChangeEvent

_MONTHS = {name.lower(): number for number, name in enumerate(calendar.month_name) if name}
_MONTHS |= {name.lower(): number for number, name in enumerate(calendar.month_abbr) if name}

# "before March 2025", "prior to 2024", "until June 2025": the moment just before a date.
_BEFORE = re.compile(
    r"\b(?:before|prior to|until|up to)\s+(?:(?P<month>[a-z]+)\s+)?(?P<year>(?:19|20)\d{2})\b",
    re.IGNORECASE,
)
# "in 2024", "during 2024", "back in March 2024": the state at the end of that period.
_DURING = re.compile(
    r"\b(?:in|during)\s+(?:(?P<month>[a-z]+)\s+)?(?P<year>(?:19|20)\d{2})\b", re.IGNORECASE
)
_PAST = re.compile(r"\b(?:was|were|did|used to|previously|originally|had)\b", re.IGNORECASE)


def as_of(question: str) -> date | None:
    """The past date a question asks about, or None when it does not ask about the past.

    A date alone is not enough ("in 2027" is the future, "in 2026" may be now): the question must
    also be put in the past tense, or say "before".
    """
    before = _BEFORE.search(question)
    if before:
        start = _MONTHS.get((before.group("month") or "").lower(), 1)
        return _day_before(date(int(before.group("year")), start, 1))
    during = _DURING.search(question)
    if during and _PAST.search(question):
        year = int(during.group("year"))
        month = _MONTHS.get((during.group("month") or "").lower())
        if month:
            return date(year, month, calendar.monthrange(year, month)[1])
        return date(year, 12, 31)
    return None


def _day_before(day: date) -> date:
    return date.fromordinal(day.toordinal() - 1)


@dataclass(frozen=True, slots=True)
class PastValue:
    value: str
    set_by: ChangeEvent | None  # the change that set it, when known
    ended_by: ChangeEvent | None  # the change that replaced it, when there was one
    source_passages: tuple[str, ...]  # pages that stated it then, when no change records it


def value_then(kb: Knowledge, match: MatchedFact, when: date) -> PastValue | None:
    """The value in force on ``when``, or None when nothing recorded can say.

    The changelog's recorded old and new values come first. When the fact has dated changes but
    their values were not recorded, the value is the one the latest page dated on or before
    ``when`` stated: such a page was accurate when written, which is exactly what is asked.
    """
    all_events = sorted(
        kb.events_by_key.get(match.key, ()), key=lambda e: (e.effective_date, e.event_id)
    )
    if not all_events:
        return None
    valued = [e for e in all_events if e.old_value_text or e.new_value_text]
    earlier = [e for e in valued if e.effective_date <= when]
    later = [e for e in valued if e.effective_date > when]
    if earlier and earlier[-1].new_value_text:
        return PastValue(earlier[-1].new_value_text, earlier[-1], later[0] if later else None, ())
    if later and later[0].old_value_text:
        return PastValue(later[0].old_value_text, None, later[0], ())
    return _stated_then(kb, match, when, all_events)


def _stated_then(
    kb: Knowledge, match: MatchedFact, when: date, events: list[ChangeEvent]
) -> PastValue | None:
    # Only a change recorded after the date makes the past differ from the present. Without one,
    # there is nothing to read from older pages that the current value does not already say.
    ended_by = next((e for e in events if e.effective_date > when), None)
    if ended_by is None:
        return None
    # The value then is what the pages that lost to the current value stated before the change.
    # Recency alone would pick a page that pre-announced the new value, which is exactly wrong.
    state = match.state
    losers = [
        kb.claims_by_id[c]
        for c in (*state.superseded_claim_ids, *state.conflicting_claim_ids)
        if c in kb.claims_by_id
    ]
    before = [c for c in losers if c.asserted_at is not None and c.asserted_at <= when]
    if not before:
        return None
    latest = max(before, key=lambda c: (c.asserted_at or when, c.claim_id))
    return PastValue(latest.value_text, None, ended_by, (latest.passage_id,))


def historical_sentence(
    kb: Knowledge, question: str, match: MatchedFact, label: str
) -> tuple[str, tuple[str, ...]] | None:
    """A cited sentence giving the past value, or None when the record cannot answer."""
    when = as_of(question)
    if when is None or when > _latest_recorded(kb):
        return None  # not the past, or a period the documents have not reached yet ("in 2026")
    past = value_then(kb, match, when)
    if past is None:
        return None
    parts = [f"On {_long(when)}, {label} was {past.value}."]
    ended = past.ended_by
    if ended is not None and ended.new_value_text:
        parts.append(f"It changed to {ended.new_value_text} on {_long(ended.effective_date)}.")
    elif ended is not None:
        now = match.state.current_value
        parts.append(
            f"The changelog records a change on {_long(ended.effective_date)}"
            + (f"; it is now {now.text}." if now is not None else ".")
        )
    elif past.set_by is not None:
        parts.append(f"That value was set on {_long(past.set_by.effective_date)}.")
    events = [e for e in (past.set_by, past.ended_by) if e is not None]
    cited = tuple(
        dict.fromkeys(
            pid
            for pid in (*past.source_passages, *(e.passage_id for e in events))
            if pid in kb.passages
        )
    )
    if not cited:
        return None
    return " ".join(parts), cited


def _latest_recorded(kb: Knowledge) -> date:
    """The most recent date the documents speak for: their newest page or change."""
    dates = [e.effective_date for e in kb.events_by_id.values()]
    dates += [d.doc_date for d in kb.docs.values() if d.doc_date is not None]
    return max(dates, default=date.min)


def _long(day: date) -> str:
    return f"{day.day} {day:%B %Y}"

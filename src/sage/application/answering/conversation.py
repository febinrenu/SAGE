"""Follow-ups: carrying what a conversation has already established into the next question.

A conversation remembers the question it last answered (with any follow-up folded in), the
conditions the customer has named, and the options of a pending clarifying question. A reply that
answers the clarification, or a short follow-up, is read together with that earlier question, and
conditions named now override conditions named before. A question on a new topic starts fresh.
State is keyed by conversation id, so one conversation can never see another's.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

from sage.application.answering.frame import QueryFrame

# A turn that picks up the previous one rather than starting a topic of its own.
_CONTINUATION = re.compile(
    r"^\W*(?:and|also|then|but|so|what about|how about|what if)\b", re.IGNORECASE
)
SHORT_FOLLOW_UP_WORDS = 2  # a question with this few content words cannot stand on its own


@dataclass(frozen=True, slots=True)
class ConversationState:
    effective_question: str
    bound: Mapping[str, str] = field(default_factory=dict)
    pending_dimension: str | None = None
    pending_options: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TurnRecord:
    question: str  # what was analysed: a follow-up is read together with the earlier question
    status: str
    reason_code: str
    answer: str | None
    asked: str = ""  # what the customer actually typed (sanitised and redacted)
    payload: Mapping[str, Any] = field(default_factory=dict)  # the full response, for replay


class ConversationStore(Protocol):
    def get(self, conversation_id: str) -> ConversationState | None: ...

    def save(self, conversation_id: str, state: ConversationState, turn: TurnRecord) -> None: ...


class MemoryConversationStore:
    """Process-local store, used for tests and when no database store is configured."""

    def __init__(self) -> None:
        self._states: dict[str, ConversationState] = {}
        self.turns: dict[str, list[TurnRecord]] = {}
        self._lock = threading.Lock()

    def get(self, conversation_id: str) -> ConversationState | None:
        with self._lock:
            return self._states.get(conversation_id)

    def save(self, conversation_id: str, state: ConversationState, turn: TurnRecord) -> None:
        with self._lock:
            self._states[conversation_id] = state
            self.turns.setdefault(conversation_id, []).append(turn)


@dataclass(frozen=True, slots=True)
class Resolved:
    """What to actually analyse and which conditions already hold."""

    effective_question: str
    carried: Mapping[str, str]
    follow_up: bool


def resolve_turn(state: ConversationState | None, question: str, alone: QueryFrame) -> Resolved:
    """Decide whether this turn continues the previous one. `alone` is the question on its own."""
    if state is None:
        return Resolved(question, {}, False)
    answers_clarification = bool(
        state.pending_dimension
        and (
            state.pending_dimension in alone.bound
            or any(option.lower() in question.lower() for option in state.pending_options)
        )
    )
    short = len(alone.content) <= SHORT_FOLLOW_UP_WORDS and not alone.procedural
    if answers_clarification or short or _CONTINUATION.search(question):
        earlier = _replace_overridden(state.effective_question, state.bound, alone.bound)
        return Resolved(f"{earlier} {question}", dict(state.bound), True)
    return Resolved(question, {}, False)


def _replace_overridden(text: str, before: Mapping[str, str], now: Mapping[str, str]) -> str:
    """Where this turn names a different value for a condition, swap the old mention for it."""
    for dimension, new_value in now.items():
        old_value = before.get(dimension)
        if old_value and old_value.lower() != new_value.lower():
            text = re.sub(rf"\b{re.escape(old_value)}\b", new_value, text, flags=re.IGNORECASE)
    return text


def merge_bound(carried: Mapping[str, str], now: Mapping[str, str]) -> dict[str, str]:
    """Conditions named in this turn override those carried from earlier turns."""
    return {**carried, **now}

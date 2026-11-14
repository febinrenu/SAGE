"""The database-backed conversation store."""

from __future__ import annotations

import uuid

import pytest

from sage.application.answering.conversation import ConversationState, TurnRecord
from sage.infrastructure.persistence import models as m
from sage.infrastructure.persistence.repositories import DjangoConversationStore


@pytest.mark.django_db
def test_state_and_turns_round_trip() -> None:
    store = DjangoConversationStore()
    cid = str(uuid.uuid4())
    assert store.get(cid) is None
    state = ConversationState(
        "How long do payouts take?", {"plan": "Scale"}, "region", ("EU", "US")
    )
    store.save(
        cid, state, TurnRecord("How long do payouts take?", "clarify", "clarify/x", "Which?")
    )
    loaded = store.get(cid)
    assert loaded is not None
    assert loaded.effective_question == "How long do payouts take?"
    assert dict(loaded.bound) == {"plan": "Scale"}
    assert (loaded.pending_dimension, loaded.pending_options) == ("region", ("EU", "US"))
    turns = list(m.Turn.objects.filter(conversation_id=cid).order_by("ordinal"))
    assert [(t.ordinal, t.status) for t in turns] == [(1, "clarify")]


@pytest.mark.django_db
def test_a_second_turn_updates_the_state_and_appends_a_record() -> None:
    store = DjangoConversationStore()
    cid = str(uuid.uuid4())
    store.save(
        cid, ConversationState("q1", {}, "plan", ("Pro",)), TurnRecord("q1", "clarify", "c", "?")
    )
    store.save(
        cid, ConversationState("q1 Pro", {"plan": "Pro"}), TurnRecord("Pro", "answered", "a", "2%")
    )
    loaded = store.get(cid)
    assert loaded is not None
    assert loaded.pending_dimension is None
    assert dict(loaded.bound) == {"plan": "Pro"}
    assert list(
        m.Turn.objects.filter(conversation_id=cid)
        .order_by("ordinal")
        .values_list("ordinal", flat=True)
    ) == [1, 2]


@pytest.mark.django_db
def test_conversations_are_isolated_and_bad_ids_are_unknown() -> None:
    store = DjangoConversationStore()
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    store.save(a, ConversationState("qa", {"plan": "Pro"}), TurnRecord("qa", "answered", "a", "x"))
    assert store.get(b) is None
    assert store.get("not-a-uuid") is None
    store.save("not-a-uuid", ConversationState("q", {}), TurnRecord("q", "answered", "a", "x"))
    assert m.Conversation.objects.count() == 1

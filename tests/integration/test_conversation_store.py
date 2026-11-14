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


@pytest.mark.django_db
def test_a_turn_keeps_the_typed_question_and_the_full_response_for_replay() -> None:
    from sage.infrastructure.persistence.read_models import OrmReadModels

    store = DjangoConversationStore()
    cid = str(uuid.uuid4())
    payload = {"status": "answered", "answer": "Forty.", "citations": [{"doc_id": "a"}]}
    store.save(
        cid,
        ConversationState("What is the limit? Pro.", {"plan": "Pro"}),
        TurnRecord("What is the limit? Pro.", "answered", "answered/direct", "Forty.",
                   asked="Pro.", payload=payload),
    )  # fmt: skip
    detail = OrmReadModels().get_conversation(cid)
    assert detail is not None
    assert detail["bound_qualifiers"] == {"plan": "Pro"}
    (turn,) = detail["turns"]
    assert turn["question"] == "Pro."
    assert turn["response"]["citations"] == [{"doc_id": "a"}]


@pytest.mark.django_db
def test_an_older_turn_without_a_payload_still_records_its_outcome() -> None:
    store = DjangoConversationStore()
    cid = str(uuid.uuid4())
    store.save(cid, ConversationState("q"), TurnRecord("q", "abstained", "abstained/x", "No."))
    (turn,) = m.Turn.objects.filter(conversation_id=cid)
    assert turn.response == {"reason_code": "abstained/x", "answer": "No."}
    assert turn.question_redacted == "q"

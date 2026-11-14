"""Request and response contract for POST /ask.

Every field of the assessment brief is kept with its original name and type. Additions are
marked "additive": they never rename or remove a brief field (see ADR-010).
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from sage.application.answering.payload import ask_result_to_payload

__all__ = [
    "AnswerSegmentSerializer",
    "AskOptionsSerializer",
    "AskRequestSerializer",
    "AskResponseSerializer",
    "CitationSerializer",
    "ClarificationSerializer",
    "ConfidenceSerializer",
    "ConflictSerializer",
    "ConflictValueSerializer",
    "ErrorBodySerializer",
    "ErrorEnvelopeSerializer",
    "StrictCharField",
    "TimingsSerializer",
    "ask_result_to_payload",
]


class StrictCharField(serializers.CharField):
    """Accepts only real strings, so a number or boolean is rejected instead of coerced."""

    def to_internal_value(self, data: Any) -> str:
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class AskOptionsSerializer(serializers.Serializer[Any]):
    include_trace = serializers.BooleanField(required=False, default=False)
    profile = serializers.CharField(required=False, allow_null=True, max_length=64)


class AskRequestSerializer(serializers.Serializer[Any]):
    question = StrictCharField(min_length=1, max_length=1000, trim_whitespace=True)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)
    options = AskOptionsSerializer(required=False)


class CitationSerializer(serializers.Serializer[Any]):
    doc_id = serializers.CharField()
    passage = serializers.CharField(help_text="Verbatim passage text, resolved by the server.")
    passage_id = serializers.CharField(help_text="Additive.")
    title = serializers.CharField(help_text="Additive.")
    doc_type = serializers.CharField(help_text="Additive.")
    date = serializers.DateField(allow_null=True, help_text="Additive.")


class ConflictValueSerializer(serializers.Serializer[Any]):
    value = serializers.CharField()
    doc_ids = serializers.ListField(child=serializers.CharField())


class ConflictSerializer(serializers.Serializer[Any]):
    doc_ids = serializers.ListField(child=serializers.CharField())
    resolution = serializers.CharField()
    fact_key = serializers.CharField(help_text="Additive.")
    values = ConflictValueSerializer(many=True, help_text="Additive.")
    status = serializers.ChoiceField(choices=["resolved", "unresolved"], help_text="Additive.")
    basis = serializers.CharField(
        help_text="Additive: changelog, recency_and_support or unresolved."
    )


class ClarificationSerializer(serializers.Serializer[Any]):
    question = serializers.CharField()
    dimension = serializers.CharField()
    options = serializers.ListField(child=serializers.CharField())


class ConfidenceSerializer(serializers.Serializer[Any]):
    score = serializers.FloatField()
    # `label` is the contract field name; it deliberately shadows the base Field attribute.
    label = serializers.ChoiceField(choices=["high", "medium", "low"])  # type: ignore[assignment]
    calibrated = serializers.BooleanField()
    factors = serializers.DictField(child=serializers.FloatField())


class TimingsSerializer(serializers.Serializer[Any]):
    guard = serializers.IntegerField()
    analysis = serializers.IntegerField()
    retrieval = serializers.IntegerField()
    decision = serializers.IntegerField()
    generation = serializers.IntegerField()
    validation = serializers.IntegerField()


class AnswerSegmentSerializer(serializers.Serializer[Any]):
    text = serializers.CharField()
    citation_indices = serializers.ListField(
        child=serializers.IntegerField(min_value=0),
        help_text="Indices into `citations` that this sentence relies on.",
    )


class AskResponseSerializer(serializers.Serializer[Any]):
    answer = serializers.CharField(allow_null=True)
    status = serializers.ChoiceField(choices=["answered", "abstained", "clarify", "refused"])
    citations = CitationSerializer(many=True)
    conflicts = ConflictSerializer(many=True)
    reasoning_summary = serializers.CharField()
    model = serializers.CharField()
    latency_ms = serializers.IntegerField()
    request_id = serializers.CharField(help_text="Additive.")
    conversation_id = serializers.UUIDField(allow_null=True, help_text="Additive.")
    reason_code = serializers.CharField(
        help_text="Additive, for example abstained/ungrounded_entity."
    )
    clarification = ClarificationSerializer(allow_null=True, help_text="Additive.")
    confidence = ConfidenceSerializer(allow_null=True, help_text="Additive.")
    timings_ms = TimingsSerializer(help_text="Additive.")
    warnings = serializers.ListField(child=serializers.CharField(), help_text="Additive.")
    answer_segments = AnswerSegmentSerializer(
        many=True,
        allow_null=True,
        help_text="Additive: the answer sentence by sentence with the citations each uses; "
        "null unless the status is answered.",
    )


class ErrorBodySerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    message = serializers.CharField()
    request_id = serializers.CharField()
    details = serializers.JSONField()


class ErrorEnvelopeSerializer(serializers.Serializer[Any]):
    error = ErrorBodySerializer()

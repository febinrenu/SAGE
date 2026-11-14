"""Request and response contract for POST /ask.

Every field of the assessment brief is kept with its original name and type. Additions are
marked "additive": they never rename or remove a brief field (see ADR-010).
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from sage.domain.answers import AskResult
from sage.domain.evidence import Conflict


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


class ErrorBodySerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    message = serializers.CharField()
    request_id = serializers.CharField()
    details = serializers.JSONField()


class ErrorEnvelopeSerializer(serializers.Serializer[Any]):
    error = ErrorBodySerializer()


def _conflict_payload(conflict: Conflict) -> dict[str, Any]:
    return {
        "doc_ids": list(conflict.doc_ids),
        "resolution": conflict.resolution,
        "fact_key": conflict.canonical_key,
        "values": [{"value": v.value_text, "doc_ids": list(v.doc_ids)} for v in conflict.values],
        "status": "resolved" if conflict.resolved else "unresolved",
        "basis": conflict.basis,
    }


def ask_result_to_payload(result: AskResult) -> dict[str, Any]:
    """Map the domain result to the JSON body. Pure, so contract tests need no HTTP."""
    clarification = result.clarification
    confidence = result.confidence
    timings = result.timings_ms
    payload: dict[str, Any] = {
        "answer": result.answer,
        "status": result.status.value,
        "citations": [
            {
                "doc_id": c.doc_id,
                "passage": c.passage,
                "passage_id": c.passage_id,
                "title": c.title,
                "doc_type": c.doc_type,
                "date": c.date.isoformat() if c.date else None,
            }
            for c in result.citations
        ],
        "conflicts": [_conflict_payload(c) for c in result.conflicts],
        "reasoning_summary": result.reasoning_summary,
        "model": result.model,
        "latency_ms": result.latency_ms,
        "request_id": result.request_id,
        "conversation_id": result.conversation_id,
        "reason_code": result.reason_code.value,
        "clarification": (
            None
            if clarification is None
            else {
                "question": clarification.question,
                "dimension": clarification.dimension,
                "options": list(clarification.options),
            }
        ),
        "confidence": (
            None
            if confidence is None
            else {
                "score": confidence.score,
                "label": confidence.label.value,
                "calibrated": confidence.calibrated,
                "factors": dict(confidence.factors),
            }
        ),
        "timings_ms": {
            "guard": timings.guard,
            "analysis": timings.analysis,
            "retrieval": timings.retrieval,
            "decision": timings.decision,
            "generation": timings.generation,
            "validation": timings.validation,
        },
        "warnings": list(result.warnings),
    }
    return payload

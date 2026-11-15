"""Response shapes of the read-only inspection routes, for the OpenAPI schema.

The views return plain dictionaries built by the read models; these serializers describe them so
`/api/schema` documents real types (and a typed client can be generated from it). A contract test
validates live responses against this schema.
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

S = serializers.Serializer


def _qualifiers() -> serializers.ListField:
    return serializers.ListField(
        child=serializers.ListField(child=serializers.CharField(), min_length=2, max_length=2),
        help_text="Condition pairs such as [['plan', 'Pro']].",
    )


def _strings() -> serializers.ListField:
    return serializers.ListField(child=serializers.CharField())


# ------------------------------------------------------------------------------ platform


class HealthSerializer(S[Any]):
    status = serializers.CharField()


class ReadySerializer(S[Any]):
    status = serializers.CharField()
    checks = serializers.DictField(child=serializers.CharField())


# ------------------------------------------------------------------------------ documents


class ReliabilityPairSerializer(S[Any]):
    alpha = serializers.FloatField()
    beta = serializers.FloatField()


class DocumentSummarySerializer(S[Any]):
    doc_id = serializers.CharField()
    title = serializers.CharField()
    format = serializers.CharField()
    doc_type = serializers.CharField()
    doc_type_confidence = serializers.FloatField()
    stated_date = serializers.DateField(allow_null=True)
    date_source = serializers.CharField()
    is_dated = serializers.BooleanField()
    inferred_date_upper_bound = serializers.DateField(allow_null=True)
    topic = serializers.CharField(allow_blank=True)
    duplicate_cluster_id = serializers.CharField(allow_null=True)
    reliability = ReliabilityPairSerializer()
    staleness = serializers.FloatField()


class DocumentListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = DocumentSummarySerializer(many=True)


class PassageSerializer(S[Any]):
    passage_id = serializers.CharField()
    ordinal = serializers.IntegerField()
    kind = serializers.CharField()
    heading_path = _strings()
    text = serializers.CharField(allow_blank=True, help_text="Quarantined text already removed.")
    author = serializers.CharField(allow_null=True, allow_blank=True)
    date = serializers.DateField(allow_null=True)


class QuarantineMarkerSerializer(S[Any]):
    passage_id = serializers.CharField(allow_null=True)
    location = serializers.CharField()
    detector = serializers.CharField()
    score = serializers.FloatField()
    reason = serializers.CharField()
    text = serializers.CharField(help_text="Always '[redacted]'.")


class DocumentClaimSerializer(S[Any]):
    claim_id = serializers.CharField()
    passage_id = serializers.CharField()
    doc_id = serializers.CharField()
    fact_key = serializers.CharField(allow_null=True)
    subject = serializers.CharField()
    attribute = serializers.CharField()
    qualifiers = _qualifiers()
    value_text = serializers.CharField()
    asserted_at = serializers.DateField(allow_null=True)
    role = serializers.ChoiceField(
        choices=["winning", "superseded", "conflicting", "supporting", "unkeyed"]
    )
    timeline = _strings()


class DocumentDetailSerializer(DocumentSummarySerializer):
    doc_type_rationale = serializers.CharField(allow_blank=True)
    date_confidence = serializers.FloatField()
    passages = PassageSerializer(many=True)
    quarantined_spans = QuarantineMarkerSerializer(many=True)
    claims = DocumentClaimSerializer(many=True)


# ------------------------------------------------------------------------------ evidence


class FactSummarySerializer(S[Any]):
    fact_key = serializers.CharField()
    subject = serializers.CharField()
    attribute = serializers.CharField()
    qualifiers = serializers.JSONField()
    current_value = serializers.JSONField(allow_null=True)
    status = serializers.CharField()
    basis = serializers.CharField(allow_blank=True)
    confidence = serializers.FloatField()


class FactListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = FactSummarySerializer(many=True)


class FactClaimSerializer(S[Any]):
    claim_id = serializers.CharField()
    passage_id = serializers.CharField()
    doc_id = serializers.CharField()
    value_text = serializers.CharField()
    asserted_at = serializers.DateField(allow_null=True)


class RelationSerializer(S[Any]):
    type = serializers.CharField()
    from_claim_id = serializers.CharField()
    to_claim_id = serializers.CharField(allow_null=True)
    to_event_id = serializers.CharField(allow_null=True)
    basis = serializers.CharField(allow_blank=True)


class ChangeEventSerializer(S[Any]):
    event_id = serializers.CharField()
    effective_date = serializers.DateField()
    kind = serializers.CharField()
    subject = serializers.CharField()
    attribute = serializers.CharField(allow_null=True)
    scope = _qualifiers()
    old_value = serializers.CharField(allow_null=True)
    new_value = serializers.CharField(allow_null=True)
    sunset_date = serializers.DateField(allow_null=True)
    passage_id = serializers.CharField()
    doc_id = serializers.CharField()
    fact_key = serializers.CharField(allow_null=True)


class ConflictValueRowSerializer(S[Any]):
    value = serializers.CharField()
    doc_ids = _strings()


class ConflictRowSerializer(S[Any]):
    fact_key = serializers.CharField()
    subject = serializers.CharField(allow_blank=True)
    attribute = serializers.CharField(allow_blank=True)
    qualifiers = _qualifiers()
    fact_status = serializers.CharField(allow_blank=True)
    status = serializers.ChoiceField(choices=["resolved", "unresolved"])
    basis = serializers.CharField()
    resolution = serializers.CharField(allow_blank=True)
    doc_ids = _strings()
    values = ConflictValueRowSerializer(many=True)


class ConflictListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = ConflictRowSerializer(many=True)


class FactDetailSerializer(FactSummarySerializer):
    winning_claims = FactClaimSerializer(many=True)
    superseded_claims = FactClaimSerializer(many=True)
    conflicting_claims = FactClaimSerializer(many=True)
    relations = RelationSerializer(many=True)
    events = ChangeEventSerializer(many=True)
    conflict = ConflictRowSerializer(allow_null=True)
    current_value_text = serializers.CharField(allow_null=True)


class AliasSerializer(S[Any]):
    alias = serializers.CharField()
    entity = serializers.CharField()
    valid_from = serializers.DateField()
    source_event_id = serializers.CharField()


class UnparsedEntrySerializer(S[Any]):
    passage_id = serializers.CharField()
    doc_id = serializers.CharField()
    entry_date = serializers.DateField(allow_null=True)
    reason = serializers.CharField()
    text = serializers.CharField()


class ChangesSerializer(S[Any]):
    events = ChangeEventSerializer(many=True)
    aliases = AliasSerializer(many=True)
    unparsed = UnparsedEntrySerializer(many=True)


class ReliabilityRowSerializer(S[Any]):
    scope_id = serializers.CharField()
    alpha = serializers.FloatField()
    beta = serializers.FloatField()
    mean = serializers.FloatField()
    adjudicated = serializers.IntegerField()
    staleness = serializers.FloatField()


class DocumentReliabilitySerializer(ReliabilityRowSerializer):
    title = serializers.CharField(allow_blank=True)


class AnchorCheckSerializer(S[Any]):
    agreeing = serializers.IntegerField()
    keys = serializers.IntegerField()
    share = serializers.FloatField(allow_null=True)
    timeline_inconsistencies = serializers.IntegerField()


class ReliabilitySerializer(S[Any]):
    by_type = ReliabilityRowSerializer(many=True)
    by_document = DocumentReliabilitySerializer(many=True)
    anchor_check = AnchorCheckSerializer()


# ------------------------------------------------------------------------------ overview


class ExampleSerializer(S[Any]):
    question = serializers.CharField()
    shows = serializers.CharField(help_text="The behaviour the question demonstrates.")
    expect = serializers.ChoiceField(
        choices=["answered", "abstained", "clarify", "refused"],
        help_text="The outcome it got when checked with no model.",
    )


class ExampleListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = ExampleSerializer(many=True)


class TopicSerializer(S[Any]):
    # `label` is the field name; it deliberately shadows the base Field attribute.
    label = serializers.CharField()  # type: ignore[assignment]
    documents = serializers.IntegerField()


class IngestionRunSerializer(S[Any]):
    started_at = serializers.DateTimeField(allow_null=True)
    finished_at = serializers.DateTimeField(allow_null=True)
    counts = serializers.JSONField()
    warnings = serializers.IntegerField()


class CorpusOverviewSerializer(S[Any]):
    documents = serializers.IntegerField()
    documents_by_type = serializers.DictField(child=serializers.IntegerField())
    dated = serializers.IntegerField()
    undated = serializers.IntegerField()
    passages = serializers.IntegerField()
    quarantined_spans = serializers.IntegerField()
    restricted_documents_excluded = serializers.IntegerField()
    topics = TopicSerializer(many=True)
    last_ingestion = IngestionRunSerializer(allow_null=True)


class ConflictCountSerializer(S[Any]):
    resolved = serializers.IntegerField()
    unresolved = serializers.IntegerField()


class AnchorCountSerializer(S[Any]):
    agreeing = serializers.IntegerField()
    keys = serializers.IntegerField()


class EvidenceOverviewSerializer(S[Any]):
    claims = serializers.IntegerField()
    change_events = serializers.IntegerField()
    aliases = serializers.IntegerField()
    fact_states = serializers.IntegerField()
    fact_states_by_status = serializers.DictField(child=serializers.IntegerField())
    conflicts = ConflictCountSerializer()
    anchor_check = AnchorCountSerializer()


class OverviewSerializer(S[Any]):
    corpus = CorpusOverviewSerializer()
    evidence = EvidenceOverviewSerializer(
        allow_null=True, help_text="Null while the knowledge base is not loaded."
    )
    build = serializers.CharField(allow_blank=True)


class UndatedDocumentSerializer(S[Any]):
    doc_id = serializers.CharField()
    title = serializers.CharField()
    doc_type = serializers.CharField()
    inferred_date_upper_bound = serializers.DateField(allow_null=True)


class ClusterDocumentSerializer(S[Any]):
    doc_id = serializers.CharField()
    title = serializers.CharField()
    stated_date = serializers.DateField(allow_null=True)


class DuplicateClusterSerializer(S[Any]):
    cluster_id = serializers.CharField()
    documents = ClusterDocumentSerializer(many=True)


class UncertainTypeSerializer(S[Any]):
    doc_id = serializers.CharField()
    title = serializers.CharField()
    doc_type = serializers.CharField()
    confidence = serializers.FloatField()
    rationale = serializers.CharField(allow_blank=True)


class QuarantineLogSerializer(S[Any]):
    doc_id = serializers.CharField()
    title = serializers.CharField()
    passage_id = serializers.CharField(allow_null=True)
    location = serializers.CharField()
    detector = serializers.CharField()
    reason = serializers.CharField()
    score = serializers.FloatField()


class SourceQualitySerializer(S[Any]):
    undated = UndatedDocumentSerializer(many=True)
    date_sources = serializers.DictField(child=serializers.IntegerField())
    duplicate_clusters = DuplicateClusterSerializer(many=True)
    uncertain_types = UncertainTypeSerializer(many=True)
    quarantine = QuarantineLogSerializer(many=True)
    restricted_documents_excluded = serializers.IntegerField()
    overrides = serializers.ListField(
        child=serializers.JSONField(),
        help_text="Manual corrections from data/overrides.yaml; empty when none were made.",
    )


class DayActivitySerializer(S[Any]):
    date = serializers.DateField()
    by_status = serializers.DictField(child=serializers.IntegerField())


class LatencySerializer(S[Any]):
    p50 = serializers.IntegerField(allow_null=True)
    p95 = serializers.IntegerField(allow_null=True)


class ActivitySerializer(S[Any]):
    days = serializers.IntegerField()
    questions = serializers.IntegerField()
    per_day = DayActivitySerializer(many=True)
    latency_ms = LatencySerializer()
    models = serializers.DictField(child=serializers.IntegerField())
    fallback_rate = serializers.FloatField(allow_null=True)


# ------------------------------------------------------------------------------ models


class ChainMemberSerializer(S[Any]):
    provider = serializers.CharField()
    kind = serializers.CharField()
    model = serializers.CharField()
    capabilities = serializers.JSONField()
    requires_api_key = serializers.BooleanField()


class ModelProfileSerializer(S[Any]):
    profile = serializers.CharField()
    providers = ChainMemberSerializer(many=True)


class ModelListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = ModelProfileSerializer(many=True)


class ProviderStatusSerializer(S[Any]):
    provider = serializers.CharField()
    model = serializers.CharField()
    needs_key = serializers.BooleanField()
    key_configured = serializers.BooleanField(help_text="True or false only; never the key.")
    keys_configured = serializers.IntegerField()
    optional = serializers.BooleanField()


class ActiveProfilesSerializer(S[Any]):
    answer = serializers.CharField(allow_null=True)
    ingest = serializers.CharField(allow_null=True)


class ModelOutcomeSerializer(S[Any]):
    model = serializers.CharField()
    requests = serializers.IntegerField()
    by_status = serializers.DictField(child=serializers.IntegerField())
    latency_p50_ms = serializers.IntegerField(allow_null=True)


class RecentOutcomesSerializer(S[Any]):
    window = serializers.IntegerField()
    models = ModelOutcomeSerializer(many=True)


class ModelStatusSerializer(S[Any]):
    providers = ProviderStatusSerializer(many=True)
    active_profiles = ActiveProfilesSerializer()
    per_request_selection = serializers.BooleanField()
    recent = RecentOutcomesSerializer()


# ------------------------------------------------------------------------------ evaluation


class EvaluationRunSerializer(S[Any]):
    run_id = serializers.CharField()
    summary = serializers.JSONField()
    ablation = serializers.CharField(
        allow_null=True,
        help_text="The part of the system the run switched off, or null for the full system.",
    )


class EvaluationListSerializer(S[Any]):
    count = serializers.IntegerField()
    results = EvaluationRunSerializer(many=True)


class EvaluationDetailSerializer(EvaluationRunSerializer):
    config = serializers.JSONField(required=False)


class EvaluationResponsesSerializer(S[Any]):
    run_id = serializers.CharField()
    count = serializers.IntegerField()
    page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    results = serializers.ListField(
        child=serializers.JSONField(),
        help_text="Rows as the harness wrote them (guarded gold expectations removed).",
    )


class EvaluationReportSerializer(S[Any]):
    run_id = serializers.CharField()
    markdown = serializers.CharField(allow_blank=True)


class EvaluationCalibrationSerializer(S[Any]):
    run_id = serializers.CharField()
    calibration = serializers.JSONField(allow_null=True)


class EvaluationRetrievalSerializer(S[Any]):
    run_id = serializers.CharField()
    retrieval = serializers.JSONField(allow_null=True)


# ------------------------------------------------------------------------------ conversations


class TurnSerializer(S[Any]):
    ordinal = serializers.IntegerField()
    question = serializers.CharField()
    status = serializers.CharField()
    response = serializers.JSONField(help_text="The full /ask response of the turn.")
    created_at = serializers.DateTimeField()


class ConversationSerializer(S[Any]):
    conversation_id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    bound_qualifiers = serializers.DictField(child=serializers.CharField())
    pending_clarification = serializers.JSONField(allow_null=True)
    turns = TurnSerializer(many=True)

"""ORM models for the evidence store. Device A is the only author of migrations."""

from __future__ import annotations

import uuid

from django.db import models


class IngestionRun(models.Model):
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    corpus_hash = models.CharField(max_length=64)
    counts = models.JSONField(default=dict)
    warnings = models.JSONField(default=list)
    code_version = models.CharField(max_length=64, blank=True, default="")


class Document(models.Model):
    doc_id = models.CharField(max_length=255, primary_key=True)
    title = models.CharField(max_length=500)
    format = models.CharField(max_length=16)
    content_hash = models.CharField(max_length=64)
    raw_text = models.TextField()
    canonical_text = models.TextField()
    doc_type = models.CharField(max_length=32, default="other")
    doc_type_conf = models.FloatField(default=0.0)
    doc_type_features = models.JSONField(default=dict)
    doc_type_rationale = models.TextField(blank=True, default="")
    stated_date = models.DateField(null=True, blank=True)
    date_source = models.CharField(max_length=32, default="none")
    date_conf = models.FloatField(default=0.0)
    is_dated = models.BooleanField(default=False)
    inferred_date_upper_bound = models.DateField(null=True, blank=True)
    audience = models.CharField(max_length=16, default="public")
    sensitivity_evidence = models.JSONField(default=dict)
    topic_label = models.CharField(max_length=200, blank=True, default="")
    duplicate_cluster_id = models.CharField(max_length=64, null=True, blank=True)
    reliability_alpha = models.FloatField(default=1.0)
    reliability_beta = models.FloatField(default=1.0)
    staleness = models.FloatField(default=0.0)
    is_empty = models.BooleanField(default=False)
    metadata = models.JSONField(default=dict)
    hidden_spans = models.JSONField(default=list)
    parse_warnings = models.JSONField(default=list)
    ingestion_run = models.ForeignKey(
        IngestionRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )

    class Meta:
        indexes = [
            models.Index(fields=["doc_type"]),
            models.Index(fields=["audience"]),
            models.Index(fields=["stated_date"]),
        ]


class Passage(models.Model):
    passage_id = models.CharField(max_length=300, primary_key=True)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="passages")
    ordinal = models.PositiveIntegerField()
    kind = models.CharField(max_length=24)
    heading_path = models.JSONField(default=list)
    text = models.TextField()
    indexable_text = models.TextField()
    char_start = models.PositiveIntegerField()
    char_end = models.PositiveIntegerField()
    author = models.CharField(max_length=100, null=True, blank=True)
    posted_at = models.DateField(null=True, blank=True)
    entry_date = models.DateField(null=True, blank=True)
    content_hash = models.CharField(max_length=64)
    token_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["document", "ordinal"], name="uq_passage_order")
        ]


class PassageEmbedding(models.Model):
    passage = models.OneToOneField(
        Passage, primary_key=True, on_delete=models.CASCADE, related_name="embedding"
    )
    model_id = models.CharField(max_length=100)
    dim = models.PositiveIntegerField()
    vector = models.BinaryField()
    content_hash = models.CharField(max_length=64)


class QuarantinedSpan(models.Model):
    """Injected or unsafe text. Preserved for audit, never indexed, never shown to the model."""

    passage = models.ForeignKey(
        Passage, null=True, blank=True, on_delete=models.CASCADE, related_name="quarantined_spans"
    )
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="quarantined_spans"
    )
    span_text = models.TextField()
    location = models.CharField(max_length=24)
    detector = models.CharField(max_length=64)
    score = models.FloatField()
    reason = models.TextField()


class Entity(models.Model):
    canonical_name = models.CharField(max_length=200)
    kind = models.CharField(max_length=48)
    description = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["kind", "canonical_name"], name="uq_entity_kind_name")
        ]


class EntityAlias(models.Model):
    alias = models.CharField(max_length=200)
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="aliases")
    valid_from = models.DateField()
    source_event = models.ForeignKey(
        "ChangeEvent", null=True, blank=True, on_delete=models.SET_NULL, related_name="aliases"
    )

    class Meta:
        indexes = [models.Index(fields=["alias"])]


class Claim(models.Model):
    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="claims")
    subject_entity = models.ForeignKey(
        Entity, null=True, blank=True, on_delete=models.SET_NULL, related_name="claims"
    )
    subject_text = models.CharField(max_length=300)
    attribute_key = models.CharField(max_length=200)
    qualifiers = models.JSONField(default=list)
    canonical_key = models.CharField(max_length=64, null=True, blank=True)
    group_id = models.CharField(max_length=32, null=True, blank=True)
    value_text = models.TextField()
    value_norm = models.JSONField(default=dict)
    value_kind = models.CharField(max_length=16)
    polarity = models.CharField(max_length=16, default="affirmed")
    asserted_at = models.DateField(null=True, blank=True)
    extraction_method = models.CharField(max_length=24)
    extraction_conf = models.FloatField(default=0.0)
    verified = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["canonical_key"])]


class EnumerationClaim(models.Model):
    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="enumerations")
    entity_kind = models.CharField(max_length=48)
    members = models.JSONField(default=list)
    closed = models.BooleanField(default=True)


class ChangeEvent(models.Model):
    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="events")
    effective_date = models.DateField()
    kind = models.CharField(max_length=24)
    subject_entity = models.ForeignKey(
        Entity, null=True, blank=True, on_delete=models.SET_NULL, related_name="events"
    )
    subject_text = models.CharField(max_length=300)
    attribute_key = models.CharField(max_length=200, null=True, blank=True)
    canonical_key = models.CharField(max_length=64, null=True, blank=True)
    group_id = models.CharField(max_length=32, null=True, blank=True)
    scope = models.JSONField(default=list)
    old_value_norm = models.JSONField(null=True, blank=True)
    new_value_norm = models.JSONField(null=True, blank=True)
    old_value_text = models.TextField(null=True, blank=True)
    new_value_text = models.TextField(null=True, blank=True)
    sunset_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["canonical_key", "effective_date"])]


class UnparsedEntry(models.Model):
    """A changelog entry that yielded no event. Kept so no entry is silently lost."""

    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="unparsed_entries")
    entry_date = models.DateField(null=True, blank=True)
    reason = models.TextField()


class Relation(models.Model):
    relation_type = models.CharField(max_length=24)
    src_claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="relations_out")
    dst_claim = models.ForeignKey(
        Claim, null=True, blank=True, on_delete=models.CASCADE, related_name="relations_in"
    )
    dst_event = models.ForeignKey(
        ChangeEvent, null=True, blank=True, on_delete=models.CASCADE, related_name="relations"
    )
    basis = models.JSONField(default=dict)
    method = models.CharField(max_length=48)

    class Meta:
        indexes = [models.Index(fields=["relation_type", "src_claim"])]


class FactState(models.Model):
    """One row per canonical key: the source-quality layer's query surface."""

    canonical_key = models.CharField(max_length=64, primary_key=True)
    subject_entity = models.ForeignKey(
        Entity, null=True, blank=True, on_delete=models.SET_NULL, related_name="fact_states"
    )
    subject_text = models.CharField(max_length=300)
    attribute_key = models.CharField(max_length=200)
    qualifiers = models.JSONField(default=list)
    current_value_norm = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=40)
    winning_claims = models.JSONField(default=list)
    superseded_claims = models.JSONField(default=list)
    conflicting_claims = models.JSONField(default=list)
    basis_text = models.TextField()
    confidence = models.FloatField(default=0.0)
    computed_at = models.DateTimeField()


class ReliabilityStat(models.Model):
    scope = models.CharField(max_length=16)
    scope_id = models.CharField(max_length=255)
    alpha = models.FloatField()
    beta = models.FloatField()
    adjudicated_n = models.PositiveIntegerField(default=0)
    staleness = models.FloatField(default=0.0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scope", "scope_id"], name="uq_reliability_scope")
        ]


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    pending_clarification = models.JSONField(null=True, blank=True)
    bound_qualifiers = models.JSONField(default=dict)
    last_question = models.TextField(blank=True, default="")


class Turn(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="turns")
    ordinal = models.PositiveIntegerField()
    question_redacted = models.TextField()
    response = models.JSONField(default=dict)
    status = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["conversation", "ordinal"], name="uq_turn_order")
        ]


class AskTrace(models.Model):
    """Per-request trace with redacted question text. Retention is capped by configuration."""

    request_id = models.CharField(max_length=64, primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)
    question_hash = models.CharField(max_length=64)
    redacted_question = models.TextField()
    stage_timings = models.JSONField(default=dict)
    decision = models.JSONField(default=dict)
    provider = models.CharField(max_length=64, blank=True, default="")
    model = models.CharField(max_length=128, blank=True, default="")
    tokens = models.JSONField(default=dict)
    validator = models.JSONField(default=dict)

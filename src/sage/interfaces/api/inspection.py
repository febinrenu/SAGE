"""Read-only endpoints: health, readiness and the source-quality inspection routes.

Data sources are injected (see config/urls.py) so this layer never imports the
composition root or any adapter. Every response shape is described by a serializer in
`inspection_serializers`, so the OpenAPI schema documents real types.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.utils import DatabaseError
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sage.application.read_models import EvidenceInsights, PlatformCatalog, ReadModels
from sage.domain.errors import NotReadyError
from sage.interfaces.api import inspection_serializers as schema
from sage.interfaces.api.errors import REQUEST_ID_HEADER, error_response, resolve_request_id
from sage.interfaces.api.serializers import ErrorEnvelopeSerializer

ReadyReasons = Callable[[], tuple[str, ...]]
ERROR = ErrorEnvelopeSerializer
MAX_ACTIVITY_DAYS = 30


def _request_id(request: Request) -> str:
    return resolve_request_id(request.headers.get(REQUEST_ID_HEADER))


def _not_found(request: Request, what: str) -> Response:
    return error_response(
        status=status.HTTP_404_NOT_FOUND,
        code="not_found",
        message=f"No such {what}.",
        request_id=_request_id(request),
    )


def _unavailable(request: Request, reason: str) -> Response:
    return error_response(
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
        code="not_ready",
        message="The knowledge base is not ready.",
        request_id=_request_id(request),
        details={"reasons": [reason]},
    )


def _invalid(request: Request, message: str) -> Response:
    return error_response(
        status=status.HTTP_400_BAD_REQUEST,
        code="validation_error",
        message=message,
        request_id=_request_id(request),
    )


def _flag(request: Request, name: str) -> bool | str | None:
    """Parse an optional true/false query parameter. Returns 'invalid' for anything else."""
    raw = request.query_params.get(name)
    if raw is None:
        return None
    lowered = raw.lower()
    if lowered in {"true", "1"}:
        return True
    if lowered in {"false", "0"}:
        return False
    return "invalid"


def _integer(request: Request, name: str, default: int, low: int, high: int) -> int | None:
    """Parse a bounded integer query parameter; None when it is present but not valid."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    if not raw.isdigit():
        return None
    value = int(raw)
    return value if low <= value <= high else None


class HealthView(APIView):
    @extend_schema(responses={200: schema.HealthSerializer}, summary="Liveness")
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class ReadyView(APIView):
    ready_reasons: ReadyReasons | None = None

    @extend_schema(responses={200: schema.ReadySerializer, 503: ERROR}, summary="Readiness")
    def get(self, request: Request) -> Response:
        checks: dict[str, str] = {}
        reasons: list[str] = []

        try:
            connection.ensure_connection()
            executor = MigrationExecutor(connection)
            pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
            checks["database"] = "unapplied migrations" if pending else "ok"
            if pending:
                reasons.append("database has unapplied migrations")
        except DatabaseError:
            checks["database"] = "unavailable"
            reasons.append("database unavailable")

        provider = self.ready_reasons
        pipeline = provider() if provider is not None else ("readiness probe not configured",)
        checks["pipeline"] = "ok" if not pipeline else "not ready"
        reasons.extend(pipeline)

        if reasons:
            return error_response(
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="not_ready",
                message="The service is not ready.",
                request_id=_request_id(request),
                details={"reasons": reasons, "checks": checks},
            )
        return Response({"status": "ready", "checks": checks})


class _SourcesView(APIView):
    """Base for views that read the source-quality layer, the evidence and the catalog."""

    reader_provider: Callable[[], ReadModels | None] | None = None
    insights_provider: Callable[[], EvidenceInsights | None] | None = None
    catalog_provider: Callable[[], PlatformCatalog | None] | None = None

    def reader(self) -> ReadModels | None:
        return self.reader_provider() if self.reader_provider is not None else None

    def insights(self) -> EvidenceInsights | None:
        return self.insights_provider() if self.insights_provider is not None else None

    def catalog(self) -> PlatformCatalog | None:
        return self.catalog_provider() if self.catalog_provider is not None else None


_ReaderView = _SourcesView
_CatalogView = _SourcesView


def _evidence(insights: EvidenceInsights | None, call: Callable[[EvidenceInsights], Any]) -> Any:
    """Read from the evidence, or None when it is not configured or not loaded yet."""
    if insights is None:
        return None
    try:
        return call(insights)
    except NotReadyError:
        return None


class DocumentListView(_SourcesView):
    @extend_schema(
        parameters=[
            OpenApiParameter("type", str, description="Document type label."),
            OpenApiParameter("dated", bool, description="Only dated (true) or undated (false)."),
            OpenApiParameter("stale", bool, description="Only stale (true) or non-stale (false)."),
            OpenApiParameter("q", str, description="Substring of title or doc id."),
        ],
        responses={200: schema.DocumentListSerializer, 400: ERROR},
        summary="Source-quality layer: every public document",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        dated, stale = _flag(request, "dated"), _flag(request, "stale")
        if "invalid" in (dated, stale):
            return _invalid(request, "dated and stale must be true or false.")
        results = reader.list_documents(
            doc_type=request.query_params.get("type") or None,
            dated=dated if isinstance(dated, bool) else None,
            stale=stale if isinstance(stale, bool) else None,
            q=request.query_params.get("q") or None,
        )
        return Response({"count": len(results), "results": results})


class DocumentDetailView(_SourcesView):
    @extend_schema(
        responses={200: schema.DocumentDetailSerializer, 404: ERROR},
        summary="A public document: passages, quarantine markers and the claims it states",
    )
    def get(self, request: Request, doc_id: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        document = reader.get_document(doc_id)
        if document is None:
            return _not_found(request, "document")
        claims = _evidence(self.insights(), lambda i: i.document_claims(doc_id))
        return Response({**document, "claims": claims or []})


class FactListView(_SourcesView):
    @extend_schema(
        parameters=[OpenApiParameter("key", str), OpenApiParameter("status", str)],
        responses={200: schema.FactListSerializer},
        summary="Fact states",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        results = reader.list_facts(
            key=request.query_params.get("key") or None,
            status=request.query_params.get("status") or None,
        )
        return Response({"count": len(results), "results": results})


class FactDetailView(_SourcesView):
    @extend_schema(
        responses={200: schema.FactDetailSerializer, 404: ERROR},
        summary="A fact: its claims by role, the relations between them and the changes behind it",
    )
    def get(self, request: Request, key: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        fact = reader.get_fact(key)
        if fact is None:
            return _not_found(request, "fact")
        trail = _evidence(self.insights(), lambda i: i.fact_trail(key)) or {}
        return Response(
            {
                **fact,
                "relations": trail.get("relations", []),
                "events": trail.get("events", []),
                "conflict": trail.get("conflict"),
                "current_value_text": trail.get("current_value_text"),
            }
        )


class ConflictListView(_SourcesView):
    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=["resolved", "unresolved"])],
        responses={200: schema.ConflictListSerializer, 400: ERROR},
        summary="Detected conflicts and how each was resolved (unresolved first)",
    )
    def get(self, request: Request) -> Response:
        wanted = request.query_params.get("status")
        if wanted not in (None, "", "resolved", "unresolved"):
            return _invalid(request, "status must be resolved or unresolved.")
        insights = self.insights()
        if insights is not None:
            try:
                rows = insights.conflicts(wanted or None)
            except NotReadyError as exc:
                return _unavailable(request, "; ".join(exc.reasons) or "knowledge not loaded")
            return Response({"count": len(rows), "results": rows})
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        results = reader.list_conflicts(status=wanted or None)
        return Response({"count": len(results), "results": results})


class ExampleListView(_SourcesView):
    @extend_schema(
        responses={200: schema.ExampleListSerializer, 503: ERROR},
        summary="Questions to try, built from the knowledge base and checked before they are shown",
    )
    def get(self, request: Request) -> Response:
        insights = self.insights()
        if insights is None:
            return _unavailable(request, "evidence insights not configured")
        try:
            rows = insights.examples()
        except NotReadyError as exc:
            return _unavailable(request, "; ".join(exc.reasons) or "knowledge not loaded")
        return Response({"count": len(rows), "results": rows})


class ConversationDetailView(_SourcesView):
    @extend_schema(responses={200: schema.ConversationSerializer, 404: ERROR})
    def get(self, request: Request, conversation_id: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        conversation = reader.get_conversation(conversation_id)
        if conversation is None:
            return _not_found(request, "conversation")
        return Response(conversation)


class OverviewView(_SourcesView):
    @extend_schema(
        responses={200: schema.OverviewSerializer},
        summary="Knowledge-base statistics and the state of the evidence",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        return Response(
            {
                "corpus": reader.corpus_overview(),
                "evidence": _evidence(self.insights(), lambda i: i.summary()),
                "build": str(getattr(settings, "SAGE_BUILD_SHA", "") or ""),
            }
        )


class SourceQualityView(_SourcesView):
    @extend_schema(
        responses={200: schema.SourceQualitySerializer},
        summary="Judgement calls of the source-quality layer and any manual corrections",
    )
    def get(self, request: Request) -> Response:
        reader, catalog = self.reader(), self.catalog()
        if reader is None:
            return _unavailable(request, "read models not configured")
        overrides = catalog.overrides() if catalog is not None else []
        return Response({**reader.source_quality(), "overrides": overrides})


class ReliabilityView(_SourcesView):
    @extend_schema(
        responses={200: schema.ReliabilitySerializer, 503: ERROR},
        summary="Learned reliability by document type and document, and the changelog check",
    )
    def get(self, request: Request) -> Response:
        insights = self.insights()
        if insights is None:
            return _unavailable(request, "evidence insights not configured")
        try:
            return Response(insights.reliability())
        except NotReadyError as exc:
            return _unavailable(request, "; ".join(exc.reasons) or "knowledge not loaded")


class ChangesView(_SourcesView):
    @extend_schema(
        responses={200: schema.ChangesSerializer, 503: ERROR},
        summary="The changelog as a timeline: changes, renames and entries that yielded none",
    )
    def get(self, request: Request) -> Response:
        insights, reader = self.insights(), self.reader()
        if insights is None or reader is None:
            return _unavailable(request, "evidence insights not configured")
        try:
            changes = insights.changes()
        except NotReadyError as exc:
            return _unavailable(request, "; ".join(exc.reasons) or "knowledge not loaded")
        return Response({**changes, "unparsed": reader.unparsed_entries()})


class ActivityView(_SourcesView):
    @extend_schema(
        parameters=[OpenApiParameter("days", int, description="1 to 30, default 7.")],
        responses={200: schema.ActivitySerializer, 400: ERROR},
        summary="Aggregate usage: questions per day by outcome, latency and models",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        days = _integer(request, "days", 7, 1, MAX_ACTIVITY_DAYS)
        if days is None:
            return _invalid(request, f"days must be a whole number from 1 to {MAX_ACTIVITY_DAYS}.")
        return Response(reader.activity(days))


class ModelListView(_SourcesView):
    @extend_schema(
        responses={200: schema.ModelListSerializer}, summary="Configured provider profiles"
    )
    def get(self, request: Request) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        profiles: list[Any] = list(catalog.list_models())
        return Response({"count": len(profiles), "results": profiles})


class ModelStatusView(_SourcesView):
    @extend_schema(
        responses={200: schema.ModelStatusSerializer},
        summary="Which providers have a key, the active profiles and recent outcomes",
    )
    def get(self, request: Request) -> Response:
        catalog, reader = self.catalog(), self.reader()
        if catalog is None or reader is None:
            return _unavailable(request, "platform catalog not configured")
        selection = bool(getattr(settings, "SAGE_ALLOW_PROFILE_OVERRIDE", False))
        return Response(
            {
                **catalog.model_status(per_request_selection=selection),
                "recent": reader.model_outcomes(),
            }
        )


class EvaluationListView(_SourcesView):
    @extend_schema(
        responses={200: schema.EvaluationListSerializer}, summary="Committed evaluation runs"
    )
    def get(self, request: Request) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        runs = catalog.list_evaluations()
        return Response({"count": len(runs), "results": runs})


class EvaluationDetailView(_SourcesView):
    @extend_schema(responses={200: schema.EvaluationDetailSerializer, 404: ERROR})
    def get(self, request: Request, run_id: str) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        run = catalog.get_evaluation(run_id)
        if run is None:
            return _not_found(request, "evaluation run")
        return Response(run)


class EvaluationResponsesView(_SourcesView):
    @extend_schema(
        parameters=[
            OpenApiParameter("item_id", str),
            OpenApiParameter("status", str),
            OpenApiParameter("level", str),
            OpenApiParameter("split", str),
            OpenApiParameter("failed", bool),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int, description="1 to 200, default 50."),
        ],
        responses={200: schema.EvaluationResponsesSerializer, 400: ERROR, 404: ERROR},
        summary="Question-level rows of a run: every question and every repeat",
    )
    def get(self, request: Request, run_id: str) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        failed = _flag(request, "failed")
        page = _integer(request, "page", 1, 1, 100_000)
        page_size = _integer(request, "page_size", 50, 1, 200)
        if failed == "invalid" or page is None or page_size is None:
            return _invalid(request, "failed must be true or false; page and page_size numbers.")
        rows = catalog.evaluation_responses(
            run_id,
            item_id=request.query_params.get("item_id") or None,
            status=request.query_params.get("status") or None,
            level=request.query_params.get("level") or None,
            split=request.query_params.get("split") or None,
            failed=failed if isinstance(failed, bool) else None,
            page=page,
            page_size=page_size,
        )
        if rows is None:
            return _not_found(request, "evaluation run")
        return Response(rows)


class EvaluationReportView(_SourcesView):
    @extend_schema(
        responses={200: schema.EvaluationReportSerializer, 404: ERROR},
        summary="A run's written report (Markdown)",
    )
    def get(self, request: Request, run_id: str) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        report = catalog.evaluation_report(run_id)
        if report is None:
            return _not_found(request, "evaluation run")
        return Response(report)


class EvaluationCalibrationView(_SourcesView):
    @extend_schema(
        responses={200: schema.EvaluationCalibrationSerializer, 404: ERROR},
        summary="How well the confidence signal predicts correctness in a run",
    )
    def get(self, request: Request, run_id: str) -> Response:
        return self._extra(request, run_id, "calibration")

    def _extra(self, request: Request, run_id: str, name: str) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        extra = catalog.evaluation_extra(run_id, name)
        if extra is None:
            return _not_found(request, "evaluation run")
        return Response(extra)


class EvaluationRetrievalView(EvaluationCalibrationView):
    @extend_schema(
        responses={200: schema.EvaluationRetrievalSerializer, 404: ERROR},
        summary="Retrieval recall of a run, by ablation",
    )
    def get(self, request: Request, run_id: str) -> Response:
        return self._extra(request, run_id, "retrieval")

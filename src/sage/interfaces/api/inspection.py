"""Read-only endpoints: health, readiness and the source-quality inspection routes.

Data sources are injected (see config/urls.py) so this layer never imports the
composition root or any adapter.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.utils import DatabaseError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sage.application.read_models import PlatformCatalog, ReadModels
from sage.interfaces.api.errors import REQUEST_ID_HEADER, error_response, resolve_request_id

ReadyReasons = Callable[[], tuple[str, ...]]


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


class HealthView(APIView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT}, summary="Liveness")
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class ReadyView(APIView):
    ready_reasons: ReadyReasons | None = None

    @extend_schema(
        responses={200: OpenApiTypes.OBJECT, 503: OpenApiTypes.OBJECT}, summary="Readiness"
    )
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


class _ReaderView(APIView):
    reader_provider: Callable[[], ReadModels | None] | None = None

    def reader(self) -> ReadModels | None:
        return self.reader_provider() if self.reader_provider is not None else None


class DocumentListView(_ReaderView):
    @extend_schema(
        parameters=[
            OpenApiParameter("type", str, description="Document type label."),
            OpenApiParameter("dated", bool, description="Only dated (true) or undated (false)."),
            OpenApiParameter("stale", bool, description="Only stale (true) or non-stale (false)."),
            OpenApiParameter("q", str, description="Substring of title or doc id."),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Source-quality layer: every public document",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        dated, stale = _flag(request, "dated"), _flag(request, "stale")
        if "invalid" in (dated, stale):
            return error_response(
                status=status.HTTP_400_BAD_REQUEST,
                code="validation_error",
                message="dated and stale must be true or false.",
                request_id=_request_id(request),
            )
        results = reader.list_documents(
            doc_type=request.query_params.get("type") or None,
            dated=dated if isinstance(dated, bool) else None,
            stale=stale if isinstance(stale, bool) else None,
            q=request.query_params.get("q") or None,
        )
        return Response({"count": len(results), "results": results})


class DocumentDetailView(_ReaderView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT})
    def get(self, request: Request, doc_id: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        document = reader.get_document(doc_id)
        if document is None:
            return _not_found(request, "document")
        return Response(document)


class FactListView(_ReaderView):
    @extend_schema(
        parameters=[OpenApiParameter("key", str), OpenApiParameter("status", str)],
        responses={200: OpenApiTypes.OBJECT},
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


class FactDetailView(_ReaderView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT})
    def get(self, request: Request, key: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        fact = reader.get_fact(key)
        if fact is None:
            return _not_found(request, "fact")
        return Response(fact)


class ConflictListView(_ReaderView):
    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=["resolved", "unresolved"])],
        responses={200: OpenApiTypes.OBJECT},
        summary="Detected conflicts and how each was resolved",
    )
    def get(self, request: Request) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        wanted = request.query_params.get("status")
        if wanted not in (None, "", "resolved", "unresolved"):
            return error_response(
                status=status.HTTP_400_BAD_REQUEST,
                code="validation_error",
                message="status must be resolved or unresolved.",
                request_id=_request_id(request),
            )
        results = reader.list_conflicts(status=wanted or None)
        return Response({"count": len(results), "results": results})


class ConversationDetailView(_ReaderView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT})
    def get(self, request: Request, conversation_id: str) -> Response:
        reader = self.reader()
        if reader is None:
            return _unavailable(request, "read models not configured")
        conversation = reader.get_conversation(conversation_id)
        if conversation is None:
            return _not_found(request, "conversation")
        return Response(conversation)


class _CatalogView(APIView):
    catalog_provider: Callable[[], PlatformCatalog | None] | None = None

    def catalog(self) -> PlatformCatalog | None:
        return self.catalog_provider() if self.catalog_provider is not None else None


class ModelListView(_CatalogView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT}, summary="Configured provider profiles")
    def get(self, request: Request) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        profiles: list[Any] = list(catalog.list_models())
        return Response({"count": len(profiles), "results": profiles})


class EvaluationListView(_CatalogView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT}, summary="Committed evaluation runs")
    def get(self, request: Request) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        runs = catalog.list_evaluations()
        return Response({"count": len(runs), "results": runs})


class EvaluationDetailView(_CatalogView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT})
    def get(self, request: Request, run_id: str) -> Response:
        catalog = self.catalog()
        if catalog is None:
            return _unavailable(request, "platform catalog not configured")
        run = catalog.get_evaluation(run_id)
        if run is None:
            return _not_found(request, "evaluation run")
        return Response(run)

"""URL patterns for the API. Collaborators are wired in by the project URLconf."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.urls import URLPattern, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from sage.application.ports import AskTraceSink, QuestionAnswerer
from sage.application.read_models import EvidenceInsights, PlatformCatalog, ReadModels
from sage.interfaces.api import inspection
from sage.interfaces.api.views import AskView


def build_urlpatterns(
    answerer_provider: Callable[[], QuestionAnswerer | None],
    reader_provider: Callable[[], ReadModels | None] | None = None,
    catalog_provider: Callable[[], PlatformCatalog | None] | None = None,
    ready_reasons: Callable[[], tuple[str, ...]] | None = None,
    trace_provider: Callable[[], AskTraceSink | None] | None = None,
    insights_provider: Callable[[], EvidenceInsights | None] | None = None,
) -> list[URLPattern]:
    ask = AskView.as_view(answerer_provider=answerer_provider, trace_provider=trace_provider)
    sources = {
        "reader_provider": reader_provider,
        "catalog_provider": catalog_provider,
        "insights_provider": insights_provider,
    }

    def view(cls: type[inspection._SourcesView]) -> Callable[..., Any]:
        return cls.as_view(**sources)

    runs = "api/v1/evaluations/<str:run_id>"
    return [
        # The literal /ask path is required by the brief; /api/v1/ask is the versioned alias.
        re_path(r"^ask/?$", ask, name="ask"),
        re_path(r"^api/v1/ask/?$", ask, name="ask-v1"),
        path("api/v1/health", inspection.HealthView.as_view(), name="health"),
        path(
            "api/v1/ready", inspection.ReadyView.as_view(ready_reasons=ready_reasons), name="ready"
        ),
        path("api/v1/overview", view(inspection.OverviewView), name="overview"),
        path("api/v1/source-quality", view(inspection.SourceQualityView), name="source-quality"),
        path("api/v1/documents", view(inspection.DocumentListView), name="documents"),
        path(
            "api/v1/documents/<str:doc_id>",
            view(inspection.DocumentDetailView),
            name="document-detail",
        ),
        path("api/v1/facts", view(inspection.FactListView), name="facts"),
        path("api/v1/facts/<str:key>", view(inspection.FactDetailView), name="fact-detail"),
        path("api/v1/conflicts", view(inspection.ConflictListView), name="conflicts"),
        path("api/v1/changes", view(inspection.ChangesView), name="changes"),
        path("api/v1/examples", view(inspection.ExampleListView), name="examples"),
        path("api/v1/reliability", view(inspection.ReliabilityView), name="reliability"),
        path("api/v1/activity", view(inspection.ActivityView), name="activity"),
        path(
            "api/v1/conversations/<str:conversation_id>",
            view(inspection.ConversationDetailView),
            name="conversation-detail",
        ),
        path("api/v1/models", view(inspection.ModelListView), name="models"),
        path("api/v1/models/status", view(inspection.ModelStatusView), name="model-status"),
        path("api/v1/evaluations", view(inspection.EvaluationListView), name="evaluations"),
        path(runs, view(inspection.EvaluationDetailView), name="evaluation-detail"),
        path(
            f"{runs}/responses",
            view(inspection.EvaluationResponsesView),
            name="evaluation-responses",
        ),
        path(f"{runs}/report", view(inspection.EvaluationReportView), name="evaluation-report"),
        path(
            f"{runs}/calibration",
            view(inspection.EvaluationCalibrationView),
            name="evaluation-calibration",
        ),
        path(
            f"{runs}/retrieval",
            view(inspection.EvaluationRetrievalView),
            name="evaluation-retrieval",
        ),
        re_path(r"^api/schema/?$", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]

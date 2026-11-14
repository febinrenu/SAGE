"""URL patterns for the API. Collaborators are wired in by the project URLconf."""

from __future__ import annotations

from collections.abc import Callable

from django.urls import URLPattern, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from sage.application.ports import AskTraceSink, QuestionAnswerer
from sage.application.read_models import PlatformCatalog, ReadModels
from sage.interfaces.api import inspection
from sage.interfaces.api.views import AskView


def build_urlpatterns(
    answerer_provider: Callable[[], QuestionAnswerer | None],
    reader_provider: Callable[[], ReadModels | None] | None = None,
    catalog_provider: Callable[[], PlatformCatalog | None] | None = None,
    ready_reasons: Callable[[], tuple[str, ...]] | None = None,
    trace_provider: Callable[[], AskTraceSink | None] | None = None,
) -> list[URLPattern]:
    ask = AskView.as_view(answerer_provider=answerer_provider, trace_provider=trace_provider)
    reader = {"reader_provider": reader_provider}
    catalog = {"catalog_provider": catalog_provider}
    return [
        # The literal /ask path is required by the brief; /api/v1/ask is the versioned alias.
        re_path(r"^ask/?$", ask, name="ask"),
        re_path(r"^api/v1/ask/?$", ask, name="ask-v1"),
        path("api/v1/health", inspection.HealthView.as_view(), name="health"),
        path(
            "api/v1/ready", inspection.ReadyView.as_view(ready_reasons=ready_reasons), name="ready"
        ),
        path("api/v1/documents", inspection.DocumentListView.as_view(**reader), name="documents"),
        path(
            "api/v1/documents/<str:doc_id>",
            inspection.DocumentDetailView.as_view(**reader),
            name="document-detail",
        ),
        path("api/v1/facts", inspection.FactListView.as_view(**reader), name="facts"),
        path(
            "api/v1/facts/<str:key>",
            inspection.FactDetailView.as_view(**reader),
            name="fact-detail",
        ),
        path("api/v1/conflicts", inspection.ConflictListView.as_view(**reader), name="conflicts"),
        path(
            "api/v1/conversations/<str:conversation_id>",
            inspection.ConversationDetailView.as_view(**reader),
            name="conversation-detail",
        ),
        path("api/v1/models", inspection.ModelListView.as_view(**catalog), name="models"),
        path(
            "api/v1/evaluations",
            inspection.EvaluationListView.as_view(**catalog),
            name="evaluations",
        ),
        path(
            "api/v1/evaluations/<str:run_id>",
            inspection.EvaluationDetailView.as_view(**catalog),
            name="evaluation-detail",
        ),
        re_path(r"^api/schema/?$", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]

"""URL patterns for the API. The answering use case is wired in by the project URLconf."""

from __future__ import annotations

from collections.abc import Callable

from django.urls import URLPattern, re_path
from drf_spectacular.views import SpectacularAPIView

from sage.application.ports import QuestionAnswerer
from sage.interfaces.api.views import AskView


def build_urlpatterns(
    answerer_provider: Callable[[], QuestionAnswerer | None],
) -> list[URLPattern]:
    ask = AskView.as_view(answerer_provider=answerer_provider)
    return [
        # The literal /ask path is required by the brief; /api/v1/ask is the versioned alias.
        re_path(r"^ask/?$", ask, name="ask"),
        re_path(r"^api/v1/ask/?$", ask, name="ask-v1"),
        re_path(r"^api/schema/?$", SpectacularAPIView.as_view(), name="schema"),
    ]

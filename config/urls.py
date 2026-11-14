"""Project URLconf. Wires the API to the composition root."""

from __future__ import annotations

from django.conf import settings

from sage.application.ports import QuestionAnswerer
from sage.bootstrap.container import build_container, get_container, set_container
from sage.interfaces.api.urls import build_urlpatterns


def _answerer() -> QuestionAnswerer | None:
    container = get_container()
    if container is None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        set_container(container)
    return container.answerer


urlpatterns = build_urlpatterns(_answerer)

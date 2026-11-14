"""Project URLconf. Wires the API to the composition root."""

from __future__ import annotations

from django.conf import settings

from sage.application.ports import AskTraceSink, QuestionAnswerer
from sage.application.read_models import EvidenceInsights, PlatformCatalog, ReadModels
from sage.bootstrap.container import Container, build_container, get_container, set_container
from sage.interfaces.api.urls import build_urlpatterns

handler404 = "sage.interfaces.api.errors.not_found_handler"
handler500 = "sage.interfaces.api.errors.server_error_handler"


def _container() -> Container:
    container = get_container()
    if container is None:
        container = build_container(settings.SAGE_CONFIG_PATH)
        set_container(container)
    return container


def _answerer() -> QuestionAnswerer | None:
    return _container().answerer


def _reader() -> ReadModels | None:
    return _container().reader


def _catalog() -> PlatformCatalog | None:
    return _container().catalog


def _traces() -> AskTraceSink | None:
    return _container().traces


def _insights() -> EvidenceInsights | None:
    return _container().insights


def _ready_reasons() -> tuple[str, ...]:
    container = _container()
    reasons = list(container.readiness.reasons_not_ready()) if container.readiness else []
    if container.answerer is None:
        reasons.append("answering pipeline not configured")
    return tuple(reasons)


urlpatterns = build_urlpatterns(_answerer, _reader, _catalog, _ready_reasons, _traces, _insights)

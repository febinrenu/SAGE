"""Adapts an LLMProvider to the application's StructuredGenerator port."""

from __future__ import annotations

import threading

from pydantic import BaseModel

from sage.application.ports import LLMProvider, LLMRequest, LLMResponse

from .extractive import EXTRACTIVE_MODEL
from .schemas import generate_structured


def describe(response: LLMResponse) -> str:
    """``provider/model`` of the response that actually came back, without doubled prefixes."""
    if response.model == EXTRACTIVE_MODEL or response.model.startswith(f"{response.provider}/"):
        return response.model
    return f"{response.provider}/{response.model}"


class ProviderStructuredGenerator:
    """Validates model output against a pydantic schema, with one repair attempt.

    ``model_id`` names the model that answered the most recent call on this thread. When the
    provider is a fallback chain that is whichever member succeeded, not the first one, so a
    response never claims a model that did not write it. Before any call it names the
    configured provider.
    """

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider
        self._last = threading.local()

    @property
    def model_id(self) -> str:
        used: str | None = getattr(self._last, "model_id", None)
        return used or f"{self._provider.name}/{self._provider.model}"

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        parsed, response = generate_structured(self._provider, request, model_cls)
        self._last.model_id = describe(response)
        return parsed

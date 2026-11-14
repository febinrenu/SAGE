"""Adapts an LLMProvider to the application's StructuredGenerator port."""

from __future__ import annotations

from pydantic import BaseModel

from sage.application.ports import LLMProvider, LLMRequest

from .schemas import generate_structured


class ProviderStructuredGenerator:
    """Validates model output against a pydantic schema, with one repair attempt."""

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    @property
    def model_id(self) -> str:
        return f"{self._provider.name}/{self._provider.model}"

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        parsed, _ = generate_structured(self._provider, request, model_cls)
        return parsed

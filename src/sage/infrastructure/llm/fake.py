"""Scripted provider for tests: replays queued responses or raises queued errors."""

from __future__ import annotations

from collections import deque

from .base import (
    Capabilities,
    LLMRequest,
    LLMResponse,
    ProviderError,
    ProviderUnavailable,
    make_response,
)


class FakeProvider:
    def __init__(
        self,
        script: list[str | ProviderError] | None = None,
        *,
        name: str = "fake",
        model: str = "fake-model",
        capabilities: Capabilities | None = None,
    ) -> None:
        self._name = name
        self._model = model
        self._capabilities = capabilities or Capabilities(
            json_schema=True, seed=True, max_context=8192
        )
        self._script: deque[str | ProviderError] = deque(script or [])
        self.requests: list[LLMRequest] = []

    @property
    def name(self) -> str:
        return self._name

    @property
    def model(self) -> str:
        return self._model

    @property
    def capabilities(self) -> Capabilities:
        return self._capabilities

    def push(self, item: str | ProviderError) -> None:
        self._script.append(item)

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if not self._script:
            raise ProviderUnavailable("fake provider script exhausted")
        item = self._script.popleft()
        if isinstance(item, ProviderError):
            raise item
        return make_response(item, provider=self._name, model=self._model)

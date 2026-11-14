"""Scripted provider for tests: replays queued responses or raises queued errors."""

from __future__ import annotations

from collections import deque

from .base import Capabilities, LLMRequest, LLMResponse, ProviderError, ProviderUnavailable


class FakeProvider:
    def __init__(
        self,
        script: list[str | ProviderError] | None = None,
        *,
        name: str = "fake",
        model: str = "fake-model",
        capabilities: Capabilities | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self.capabilities = capabilities or Capabilities(json_schema=True, seed=True)
        self._script: deque[str | ProviderError] = deque(script or [])
        self.requests: list[LLMRequest] = []

    def push(self, item: str | ProviderError) -> None:
        self._script.append(item)

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if not self._script:
            raise ProviderUnavailable("fake provider script exhausted")
        item = self._script.popleft()
        if isinstance(item, ProviderError):
            raise item
        return LLMResponse(text=item, provider=self.name, model=self.model)

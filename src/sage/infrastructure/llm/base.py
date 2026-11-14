"""Provider-agnostic LLM contract: request/response types, protocol and errors."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class Capabilities:
    json_schema: bool = False
    seed: bool = False
    max_context: int = 4096


@dataclass(frozen=True, slots=True)
class LLMRequest:
    messages: tuple[Message, ...]
    json_schema: Mapping[str, Any] | None = None
    temperature: float = 0.0
    max_tokens: int = 1024
    seed: int | None = 0
    timeout_s: float = 30.0


@dataclass(frozen=True, slots=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    parsed: Any = None
    usage: Usage = field(default_factory=Usage)
    latency_ms: int = 0
    finish_reason: str = "stop"
    attempts: int = 1
    fell_back_from: tuple[str, ...] = ()


class ProviderError(Exception):
    """Base class: providers raise only subclasses of this."""


class ProviderTimeout(ProviderError):
    pass


class ProviderRateLimited(ProviderError):
    def __init__(self, message: str = "rate limited", retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class ProviderUnavailable(ProviderError):
    pass


class ProviderBadResponse(ProviderError):
    pass


class ProviderAuthError(ProviderError):
    """Never retried; surfaced as a readiness failure."""


@runtime_checkable
class LLMProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def capabilities(self) -> Capabilities: ...

    def generate(self, request: LLMRequest) -> LLMResponse: ...

"""LLM contract for the infrastructure adapters.

The types and errors are defined once, in ``sage.application.ports`` and
``sage.domain.errors``. This module re-exports them for the adapters and adds
two helpers that keep response construction and token accounting in one place.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sage.application.ports import (
    Capabilities,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    Message,
    Usage,
)
from sage.domain.errors import (
    ProviderAuthError,
    ProviderBadResponse,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

__all__ = [
    "Capabilities",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "Message",
    "ProviderAuthError",
    "ProviderBadResponse",
    "ProviderError",
    "ProviderRateLimited",
    "ProviderTimeout",
    "ProviderUnavailable",
    "Usage",
    "make_response",
    "total_tokens",
]


def total_tokens(usage: Usage) -> int:
    return usage.prompt_tokens + usage.completion_tokens


def make_response(
    text: str,
    *,
    provider: str,
    model: str,
    parsed: Mapping[str, Any] | None = None,
    usage: Usage | None = None,
    latency_ms: int = 0,
    finish_reason: str = "stop",
    attempts: int = 1,
    fell_back_from: str | None = None,
) -> LLMResponse:
    return LLMResponse(
        text=text,
        parsed=parsed,
        usage=usage or Usage(),
        latency_ms=latency_ms,
        finish_reason=finish_reason,
        provider=provider,
        model=model,
        attempts=attempts,
        fell_back_from=fell_back_from,
    )

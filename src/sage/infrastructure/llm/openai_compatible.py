"""Chat-completions client for any OpenAI-compatible endpoint.

Covers hosted APIs (Gemini's compatibility endpoint, Groq, OpenRouter) and local
servers (Ollama ``/v1``, LM Studio). The API key is held privately and is never
included in logs, reprs or error messages.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from .base import (
    Capabilities,
    LLMRequest,
    LLMResponse,
    ProviderAuthError,
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    Usage,
    make_response,
)


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
        capabilities: Capabilities | None = None,
        extra_headers: dict[str, str] | None = None,
        client: httpx.Client | None = None,
        timeout_s: float | None = None,
        max_output_tokens: int | None = None,
    ) -> None:
        self.name = name
        self._timeout_s = timeout_s
        self._max_output_tokens = max_output_tokens
        self.model = model
        self.capabilities = capabilities or Capabilities(
            json_schema=False, seed=False, max_context=4096
        )
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Content-Type": "application/json", **(extra_headers or {})}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        self._client = client or httpx.Client()

    def __repr__(self) -> str:
        return f"OpenAICompatibleProvider(name={self.name!r}, model={self.model!r})"

    def generate(self, request: LLMRequest) -> LLMResponse:
        payload = self._payload(request)
        start = time.monotonic()
        try:
            http = self._client.post(
                self._url, json=payload, headers=self._headers, timeout=self._timeout(request)
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(f"{self.name} timed out") from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(f"{self.name} unreachable: {type(exc).__name__}") from exc
        self._raise_for_status(http)
        return self._parse(http, request, int((time.monotonic() - start) * 1000))

    def _timeout(self, request: LLMRequest) -> float:
        """A slow provider (a small local model) can ask for longer than the caller's default,
        but a caller that asks for more than the provider setting still gets it."""
        return max(request.timeout_s, self._timeout_s or 0.0)

    def _cap(self, requested: int) -> int:
        """Clamp generation length for providers where long outputs are the slow part."""
        if self._max_output_tokens is None:
            return requested
        return min(requested, self._max_output_tokens)

    def _payload(self, request: LLMRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": self._cap(request.max_tokens),
        }
        if request.seed is not None and self.capabilities.seed:
            payload["seed"] = request.seed
        if request.json_schema is not None and self.capabilities.json_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": dict(request.json_schema)},
            }
        return payload

    def _raise_for_status(self, http: httpx.Response) -> None:
        code = http.status_code
        if code < 400:
            return
        if code in (401, 403):
            raise ProviderAuthError(f"{self.name} rejected credentials (HTTP {code})")
        if code == 429:
            raise ProviderRateLimited(f"{self.name} rate limited", _retry_after(http))
        if code == 408:
            raise ProviderTimeout(f"{self.name} request timeout (HTTP 408)")
        if code >= 500:
            raise ProviderUnavailable(f"{self.name} server error (HTTP {code})")
        raise ProviderBadResponse(f"{self.name} rejected the request (HTTP {code})")

    def _parse(self, http: httpx.Response, request: LLMRequest, latency_ms: int) -> LLMResponse:
        try:
            body = http.json()
            choice = body["choices"][0]
            text = choice["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderBadResponse(f"{self.name} returned a malformed response") from exc
        usage = body.get("usage") or {}
        return make_response(
            text,
            provider=self.name,
            model=str(body.get("model") or self.model),
            usage=Usage(
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
            ),
            latency_ms=latency_ms,
            finish_reason=str(choice.get("finish_reason") or "stop"),
        )


def _retry_after(http: httpx.Response) -> float | None:
    raw = http.headers.get("retry-after")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None

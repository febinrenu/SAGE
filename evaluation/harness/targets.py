"""Where questions are sent: straight into the use case, or over HTTP to a running server."""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from sage.application.ports import AskRequest, QuestionAnswerer
from sage.interfaces.api.serializers import ask_result_to_payload


class TargetError(Exception):
    """The call failed (not a wrong answer: no usable response came back)."""


@dataclass(frozen=True)
class Reply:
    payload: dict[str, Any]
    client_latency_ms: int


class Target(Protocol):
    name: str

    def ask(self, question: str, conversation_id: str | None) -> Reply: ...


class InProcessTarget:
    """Calls the ``QuestionAnswerer`` directly. Fast and needs no server."""

    name = "in-process"

    def __init__(self, answerer: QuestionAnswerer) -> None:
        self._answerer = answerer

    def ask(self, question: str, conversation_id: str | None) -> Reply:
        request = AskRequest(
            question=question,
            request_id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            include_trace=False,
        )
        start = time.perf_counter()
        try:
            result = self._answerer.ask(request)
        except Exception as exc:
            raise TargetError(f"{type(exc).__name__}: {exc}") from exc
        elapsed = int((time.perf_counter() - start) * 1000)
        return Reply(dict(ask_result_to_payload(result)), elapsed)


class HttpTarget:
    """POSTs to ``/ask`` on a running server, backing off on 429 and 503."""

    def __init__(
        self,
        base_url: str,
        *,
        api_key: str | None = None,
        timeout_s: float = 120.0,
        max_retries: int = 5,
        sleep: Callable[[float], None] = time.sleep,
        client: httpx.Client | None = None,
    ) -> None:
        self.name = f"http:{base_url}"
        self._url = base_url.rstrip("/") + "/ask"
        self._headers = {"Content-Type": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        self._timeout = timeout_s
        self._max_retries = max_retries
        self._sleep = sleep
        self._client = client or httpx.Client()

    @classmethod
    def from_env(cls, base_url: str, key_env: str | None) -> HttpTarget:
        return cls(base_url, api_key=os.environ.get(key_env) if key_env else None)

    def ask(self, question: str, conversation_id: str | None) -> Reply:
        body: dict[str, Any] = {"question": question}
        if conversation_id:
            body["conversation_id"] = conversation_id
        start = time.perf_counter()
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.post(
                    self._url, json=body, headers=self._headers, timeout=self._timeout
                )
            except httpx.HTTPError as exc:
                raise TargetError(f"{type(exc).__name__}: {exc}") from exc
            if response.status_code in (429, 503) and attempt < self._max_retries:
                self._sleep(_retry_delay(response, attempt))
                continue
            if response.status_code != 200:
                raise TargetError(f"HTTP {response.status_code}: {response.text[:200]}")
            elapsed = int((time.perf_counter() - start) * 1000)
            return Reply(response.json(), elapsed)
        raise TargetError("retries exhausted")  # pragma: no cover - loop always returns or raises


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    raw = response.headers.get("retry-after")
    try:
        return max(0.0, float(raw)) if raw is not None else min(2.0**attempt, 30.0)
    except ValueError:
        return min(2.0**attempt, 30.0)

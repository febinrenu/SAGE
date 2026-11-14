"""Composable resilience wrappers around any ``LLMProvider``."""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import replace

from .base import (
    Capabilities,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderAuthError,
    ProviderBadResponse,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    total_tokens,
)

log = logging.getLogger("sage.llm")

Sleep = Callable[[float], None]
Clock = Callable[[], float]


class _Wrapper:
    """Delegates identity attributes to the wrapped provider."""

    def __init__(self, inner: LLMProvider) -> None:
        self.inner = inner

    @property
    def name(self) -> str:
        return self.inner.name

    @property
    def model(self) -> str:
        return self.inner.model

    @property
    def capabilities(self) -> Capabilities:
        return self.inner.capabilities


class Retrying(_Wrapper):
    """Retry on 429, 5xx-style unavailability and timeouts only."""

    def __init__(
        self,
        inner: LLMProvider,
        *,
        max_attempts: int = 3,
        base_delay_s: float = 0.5,
        max_delay_s: float = 20.0,
        sleep: Sleep = time.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        super().__init__(inner)
        self.max_attempts = max_attempts
        self.base_delay_s = base_delay_s
        self.max_delay_s = max_delay_s
        self._sleep = sleep
        self._jitter = jitter

    def generate(self, request: LLMRequest) -> LLMResponse:
        attempt = 0
        while True:
            attempt += 1
            try:
                response = self.inner.generate(request)
                return replace(response, attempts=response.attempts + attempt - 1)
            except (ProviderAuthError, ProviderBadResponse):
                raise
            except (ProviderRateLimited, ProviderTimeout, ProviderUnavailable) as exc:
                if attempt >= self.max_attempts or self._will_not_clear_in_time(exc):
                    raise
                delay = self._delay(exc, attempt)
                log.warning(
                    "llm retry %d/%d in %.2fs: %s",
                    attempt,
                    self.max_attempts,
                    delay,
                    type(exc).__name__,
                )
                self._sleep(delay)

    def _will_not_clear_in_time(self, exc: ProviderError) -> bool:
        """A limit that resets in minutes (a daily quota) cannot be waited out by a short retry.

        Sleeping and trying again only delays the caller, so fail at once and let the next
        key or the fallback chain take over.
        """
        return (
            isinstance(exc, ProviderRateLimited)
            and exc.retry_after is not None
            and exc.retry_after > self.max_delay_s
        )

    def _delay(self, exc: ProviderError, attempt: int) -> float:
        if isinstance(exc, ProviderRateLimited) and exc.retry_after is not None:
            return min(exc.retry_after, self.max_delay_s)
        backoff = min(self.base_delay_s * 2.0 ** (attempt - 1), self.max_delay_s)
        return float(backoff * (0.5 + self._jitter() / 2))


class RateLimited(_Wrapper):
    """Token bucket limiting requests per minute and tokens per minute."""

    def __init__(
        self,
        inner: LLMProvider,
        *,
        rpm: int,
        tpm: int | None = None,
        sleep: Sleep = time.sleep,
        clock: Clock = time.monotonic,
    ) -> None:
        super().__init__(inner)
        self._rpm = rpm
        self._tpm = tpm
        self._sleep = sleep
        self._clock = clock
        self._req_tokens = float(rpm)
        self._tok_tokens = float(tpm) if tpm else 0.0
        self._last = clock()

    def _refill(self) -> None:
        now = self._clock()
        elapsed = max(0.0, now - self._last)
        self._last = now
        self._req_tokens = min(self._rpm, self._req_tokens + elapsed * self._rpm / 60)
        if self._tpm:
            self._tok_tokens = min(self._tpm, self._tok_tokens + elapsed * self._tpm / 60)

    def _wait_for(self, cost_tokens: int) -> None:
        while True:
            self._refill()
            need_req = max(0.0, 1 - self._req_tokens) * 60 / self._rpm
            need_tok = 0.0
            if self._tpm:
                cost = min(cost_tokens, self._tpm)
                need_tok = max(0.0, cost - self._tok_tokens) * 60 / self._tpm
            wait = max(need_req, need_tok)
            if wait <= 0:
                return
            self._sleep(wait)

    def generate(self, request: LLMRequest) -> LLMResponse:
        estimate = sum(len(m.content) for m in request.messages) // 4 + request.max_tokens
        self._wait_for(estimate)
        self._req_tokens -= 1
        if self._tpm:
            self._tok_tokens -= min(estimate, self._tpm)
        response = self.inner.generate(request)
        if self._tpm:
            actual = total_tokens(response.usage)
            if actual:
                self._tok_tokens += min(estimate, self._tpm) - actual
        return response


class CircuitBreaker(_Wrapper):
    """Opens after consecutive failures; half-opens after a cool-down."""

    def __init__(
        self,
        inner: LLMProvider,
        *,
        failure_threshold: int = 3,
        reset_after_s: float = 30.0,
        clock: Clock = time.monotonic,
    ) -> None:
        super().__init__(inner)
        self.failure_threshold = failure_threshold
        self.reset_after_s = reset_after_s
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        return self._opened_at is not None and self._clock() - self._opened_at < self.reset_after_s

    def generate(self, request: LLMRequest) -> LLMResponse:
        if self.is_open:
            raise ProviderUnavailable(f"circuit open for {self.inner.name}")
        try:
            response = self.inner.generate(request)
        except (ProviderAuthError, ProviderBadResponse):
            raise
        except ProviderError:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._opened_at = self._clock()
            raise
        self._failures = 0
        self._opened_at = None
        return response


class FallbackChain:
    """Tries providers in order; records which ones failed."""

    def __init__(self, providers: Sequence[LLMProvider]) -> None:
        if not providers:
            raise ValueError("FallbackChain needs at least one provider")
        self.providers = tuple(providers)

    @property
    def name(self) -> str:
        return self.providers[0].name

    @property
    def model(self) -> str:
        return self.providers[0].model

    @property
    def capabilities(self) -> Capabilities:
        return self.providers[0].capabilities

    def generate(self, request: LLMRequest) -> LLMResponse:
        failed: list[str] = []
        last_error: ProviderError | None = None
        for provider in self.providers:
            try:
                response = provider.generate(request)
            except ProviderError as exc:
                log.warning("llm provider %s failed: %s", provider.name, type(exc).__name__)
                failed.append(f"{provider.name}/{provider.model}")
                last_error = exc
                continue
            return replace(response, fell_back_from=",".join(failed) or None)
        if last_error is None:  # unreachable: providers is non-empty
            raise ProviderUnavailable("no providers configured")
        raise last_error


class Instrumented(_Wrapper):
    """Measures wall-clock latency and logs a structured line per call."""

    def __init__(self, inner: LLMProvider, *, clock: Clock = time.monotonic) -> None:
        super().__init__(inner)
        self._clock = clock

    def generate(self, request: LLMRequest) -> LLMResponse:
        start = self._clock()
        try:
            response = self.inner.generate(request)
        except ProviderError as exc:
            log.error("llm call failed provider=%s error=%s", self.inner.name, type(exc).__name__)
            raise
        latency_ms = int((self._clock() - start) * 1000)
        log.info(
            "llm call provider=%s model=%s latency_ms=%d tokens=%d attempts=%d fell_back_from=%s",
            response.provider,
            response.model,
            latency_ms,
            total_tokens(response.usage),
            response.attempts,
            response.fell_back_from or "-",
        )
        return replace(response, latency_ms=latency_ms)


class KeyRotation:
    """Spreads calls round-robin over equivalent providers, one per API key.

    A key that is rate limited or rejected is skipped for that call and the next one is
    tried, so several free-tier keys behave as one provider with a larger allowance. The
    error is raised only when every key has failed.
    """

    def __init__(self, providers: Sequence[LLMProvider]) -> None:
        if not providers:
            raise ValueError("KeyRotation needs at least one provider")
        self.providers = tuple(providers)
        self._next = 0
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return self.providers[0].name

    @property
    def model(self) -> str:
        return self.providers[0].model

    @property
    def capabilities(self) -> Capabilities:
        return self.providers[0].capabilities

    def generate(self, request: LLMRequest) -> LLMResponse:
        with self._lock:
            start = self._next
            self._next = (start + 1) % len(self.providers)
        last_error: ProviderError | None = None
        for offset in range(len(self.providers)):
            index = (start + offset) % len(self.providers)
            try:
                return self.providers[index].generate(request)
            except (ProviderRateLimited, ProviderAuthError) as exc:
                log.warning(
                    "llm key %d of %d skipped: %s",
                    index + 1,
                    len(self.providers),
                    type(exc).__name__,
                )
                last_error = exc
        if last_error is None:  # unreachable: providers is non-empty
            raise ProviderUnavailable("no providers configured")
        raise last_error

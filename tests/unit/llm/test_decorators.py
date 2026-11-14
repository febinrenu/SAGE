from __future__ import annotations

import pytest

from sage.infrastructure.llm.base import (
    LLMRequest,
    LLMResponse,
    Message,
    ProviderAuthError,
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    Usage,
    make_response,
)
from sage.infrastructure.llm.decorators import (
    CircuitBreaker,
    FallbackChain,
    Instrumented,
    KeyRotation,
    RateLimited,
    Retrying,
)
from sage.infrastructure.llm.extractive import EXTRACTIVE_MODEL, ExtractiveProvider
from sage.infrastructure.llm.fake import FakeProvider

REQ = LLMRequest(stage="test", messages=(Message("user", "hi"),))


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_retry_honours_retry_after_on_429() -> None:
    clock = Clock()
    fake = FakeProvider([ProviderRateLimited("slow down", retry_after=7.0), "ok"])
    out = Retrying(fake, sleep=clock.sleep).generate(REQ)
    assert out.text == "ok"
    assert out.attempts == 2
    assert clock.sleeps == [7.0]


def test_retry_backs_off_with_jitter_on_unavailable() -> None:
    clock = Clock()
    fake = FakeProvider([ProviderUnavailable(), ProviderTimeout(), "ok"])
    retrying = Retrying(fake, base_delay_s=1.0, sleep=clock.sleep, jitter=lambda: 1.0)
    assert retrying.generate(REQ).attempts == 3
    assert clock.sleeps == [1.0, 2.0]


def test_retry_gives_up_after_max_attempts() -> None:
    fake = FakeProvider([ProviderUnavailable()] * 3)
    with pytest.raises(ProviderUnavailable):
        Retrying(fake, max_attempts=3, sleep=lambda _: None).generate(REQ)
    assert len(fake.requests) == 3


@pytest.mark.parametrize("error", [ProviderAuthError("no"), ProviderBadResponse("bad")])
def test_retry_never_retries_auth_or_bad_request(error: Exception) -> None:
    fake = FakeProvider([error, "ok"])  # type: ignore[list-item]
    with pytest.raises(type(error)):
        Retrying(fake, sleep=lambda _: None).generate(REQ)
    assert len(fake.requests) == 1


def test_circuit_opens_then_half_opens() -> None:
    clock = Clock()
    fake = FakeProvider([ProviderTimeout(), ProviderTimeout(), "ok"])
    breaker = CircuitBreaker(fake, failure_threshold=2, reset_after_s=30, clock=clock)
    for _ in range(2):
        with pytest.raises(ProviderTimeout):
            breaker.generate(REQ)
    assert breaker.is_open
    with pytest.raises(ProviderUnavailable, match="circuit open"):
        breaker.generate(REQ)
    assert len(fake.requests) == 2  # open circuit does not reach the provider
    clock.now = 31
    assert breaker.generate(REQ).text == "ok"
    assert not breaker.is_open


def test_circuit_ignores_auth_and_bad_response() -> None:
    fake = FakeProvider([ProviderAuthError("x")] * 5)
    breaker = CircuitBreaker(fake, failure_threshold=2)
    for _ in range(5):
        with pytest.raises(ProviderAuthError):
            breaker.generate(REQ)
    assert not breaker.is_open


def test_fallback_order_ends_at_extractive_and_records_failures() -> None:
    primary = FakeProvider([ProviderUnavailable()], name="p1", model="m1")
    secondary = FakeProvider([ProviderTimeout()], name="p2", model="m2")
    chain = FallbackChain([primary, secondary, ExtractiveProvider()])
    out = chain.generate(REQ)
    assert out.model == EXTRACTIVE_MODEL
    assert out.fell_back_from == "p1/m1,p2/m2"


def test_fallback_raises_last_error_when_all_fail() -> None:
    chain = FallbackChain(
        [FakeProvider([ProviderTimeout()]), FakeProvider([ProviderUnavailable()])]
    )
    with pytest.raises(ProviderUnavailable):
        chain.generate(REQ)


def test_rate_limiter_spaces_requests() -> None:
    clock = Clock()
    fake = FakeProvider(["a", "b", "c"])
    limited = RateLimited(fake, rpm=2, sleep=clock.sleep, clock=clock)
    for _ in range(3):
        limited.generate(REQ)
    assert clock.sleeps  # third call had to wait for a token
    assert clock.now == pytest.approx(30.0)


def test_rate_limiter_enforces_token_budget() -> None:
    clock = Clock()

    class Heavy(FakeProvider):
        def generate(self, request: LLMRequest) -> LLMResponse:
            r = super().generate(request)
            return make_response(r.text, provider=r.provider, model=r.model, usage=Usage(500, 500))

    limited = RateLimited(Heavy(["a", "b"]), rpm=1000, tpm=1200, sleep=clock.sleep, clock=clock)
    limited.generate(LLMRequest(stage="test", messages=(Message("user", "x"),), max_tokens=1000))
    limited.generate(LLMRequest(stage="test", messages=(Message("user", "x"),), max_tokens=1000))
    assert clock.now > 0


def test_instrumented_sets_latency_and_logs(caplog: pytest.LogCaptureFixture) -> None:
    clock = Clock()

    class Slow(FakeProvider):
        def generate(self, request: LLMRequest) -> LLMResponse:
            clock.now += 0.25
            return super().generate(request)

    with caplog.at_level("INFO", logger="sage.llm"):
        out = Instrumented(Slow(["ok"]), clock=clock).generate(REQ)
    assert out.latency_ms == 250
    assert "latency_ms=250" in caplog.text


def test_same_call_works_with_fake_and_extractive() -> None:
    for provider in (FakeProvider(["x"]), ExtractiveProvider()):
        assert provider.generate(REQ).provider


def test_key_rotation_spreads_calls_round_robin() -> None:
    keys = [
        FakeProvider(["a", "d"], name="k1"),
        FakeProvider(["b"], name="k2"),
        FakeProvider(["c"], name="k3"),
    ]
    rotation = KeyRotation(keys)
    assert [rotation.generate(REQ).text for _ in range(4)] == ["a", "b", "c", "d"]


def test_key_rotation_skips_limited_and_rejected_keys() -> None:
    limited = FakeProvider([ProviderRateLimited("slow")], name="k1")
    revoked = FakeProvider([ProviderAuthError("revoked")], name="k2")
    healthy = FakeProvider(["ok"], name="k3")
    assert KeyRotation([limited, revoked, healthy]).generate(REQ).text == "ok"


def test_key_rotation_raises_when_every_key_fails_and_ignores_other_errors() -> None:
    all_limited = KeyRotation(
        [FakeProvider([ProviderRateLimited("a")]), FakeProvider([ProviderRateLimited("b")])]
    )
    with pytest.raises(ProviderRateLimited):
        all_limited.generate(REQ)
    broken = FakeProvider([ProviderUnavailable("down")])
    spare = FakeProvider(["never used"])
    with pytest.raises(ProviderUnavailable):
        KeyRotation([broken, spare]).generate(REQ)
    assert spare.requests == []  # a server error is not a key problem: do not hammer other keys


def test_key_rotation_requires_providers() -> None:
    with pytest.raises(ValueError, match="at least one"):
        KeyRotation([])


def test_a_limit_that_resets_in_minutes_fails_at_once_instead_of_waiting() -> None:
    clock = Clock()
    fake = FakeProvider([ProviderRateLimited("daily quota", retry_after=600.0), "never reached"])
    with pytest.raises(ProviderRateLimited):
        Retrying(fake, max_delay_s=20.0, sleep=clock.sleep).generate(REQ)
    assert len(fake.requests) == 1
    assert clock.sleeps == []


def test_a_short_limit_is_still_waited_out_and_retried() -> None:
    clock = Clock()
    fake = FakeProvider([ProviderRateLimited("per minute", retry_after=5.0), "ok"])
    assert Retrying(fake, max_delay_s=20.0, sleep=clock.sleep).generate(REQ).text == "ok"
    assert clock.sleeps == [5.0]


def test_an_exhausted_key_hands_over_to_the_next_without_delay() -> None:
    clock = Clock()
    exhausted = Retrying(
        FakeProvider([ProviderRateLimited("daily", retry_after=900.0)], name="k1"),
        sleep=clock.sleep,
    )
    healthy = FakeProvider(["ok"], name="k2")
    assert KeyRotation([exhausted, healthy]).generate(REQ).text == "ok"
    assert clock.sleeps == []

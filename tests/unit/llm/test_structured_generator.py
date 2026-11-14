"""The structured generator names the model that actually answered."""

from __future__ import annotations

import threading

from pydantic import BaseModel

from sage.application.ports import Usage
from sage.infrastructure.llm.base import LLMRequest, LLMResponse, Message, ProviderRateLimited
from sage.infrastructure.llm.decorators import FallbackChain
from sage.infrastructure.llm.fake import FakeProvider
from sage.infrastructure.llm.structured_generator import ProviderStructuredGenerator, describe

REQ = LLMRequest(stage="test", messages=(Message("user", "q"),))


class Out(BaseModel):
    value: int


def provider(name: str, model: str, *script: object) -> FakeProvider:
    return FakeProvider(list(script), name=name, model=model)  # type: ignore[arg-type]


def test_a_single_provider_is_named_as_before() -> None:
    generator = ProviderStructuredGenerator(provider("groq", "openai/gpt-oss-120b", '{"value": 1}'))
    assert generator.model_id == "groq/openai/gpt-oss-120b"  # before any call: the configured one
    assert generator.generate(REQ, Out).value == 1
    assert generator.model_id == "groq/openai/gpt-oss-120b"


def test_after_a_fallback_the_model_that_answered_is_named_not_the_first_in_the_chain() -> None:
    primary = provider("groq", "openai/gpt-oss-120b", ProviderRateLimited("quota"))
    backup = provider("nvidia", "nvidia/nemotron-3-ultra-550b-a55b", '{"value": 2}')
    generator = ProviderStructuredGenerator(FallbackChain([primary, backup]))
    assert generator.model_id == "groq/openai/gpt-oss-120b"
    assert generator.generate(REQ, Out).value == 2
    assert generator.model_id == "nvidia/nemotron-3-ultra-550b-a55b"


def test_the_label_follows_the_next_call_when_the_primary_recovers() -> None:
    primary = provider("groq", "m", ProviderRateLimited("quota"), '{"value": 1}')
    backup = provider("nvidia", "nvidia/n", '{"value": 1}')
    generator = ProviderStructuredGenerator(FallbackChain([primary, backup]))
    generator.generate(REQ, Out)
    assert generator.model_id == "nvidia/n"
    generator.generate(REQ, Out)
    assert generator.model_id == "groq/m"


def test_describe_avoids_doubled_prefixes_and_keeps_the_extractive_name() -> None:
    def response(provider_name: str, model: str) -> LLMResponse:
        return LLMResponse(
            text="",
            parsed=None,
            usage=Usage(),
            latency_ms=0,
            finish_reason="stop",
            provider=provider_name,
            model=model,
        )

    assert describe(response("nvidia", "nvidia/nemotron")) == "nvidia/nemotron"
    assert describe(response("groq", "openai/gpt-oss-120b")) == "groq/openai/gpt-oss-120b"
    assert describe(response("extractive", "extractive-fallback")) == "extractive-fallback"


def test_each_thread_sees_its_own_model_label() -> None:
    primary = provider("groq", "m", ProviderRateLimited("quota"))
    backup = provider("nvidia", "nvidia/n", '{"value": 1}')
    generator = ProviderStructuredGenerator(FallbackChain([primary, backup]))
    seen: list[str] = []

    generator.generate(REQ, Out)  # this thread was answered by the backup
    worker = threading.Thread(target=lambda: seen.append(generator.model_id))
    worker.start()
    worker.join()
    assert generator.model_id == "nvidia/n"
    assert seen == ["groq/m"]  # another thread has made no call, so it sees the configured name

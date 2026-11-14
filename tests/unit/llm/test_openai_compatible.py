from __future__ import annotations

import json
import logging

import httpx
import pytest
from pydantic import BaseModel

from sage.infrastructure.llm.base import (
    Capabilities,
    LLMRequest,
    Message,
    ProviderAuthError,
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    total_tokens,
)
from sage.infrastructure.llm.openai_compatible import OpenAICompatibleProvider
from sage.infrastructure.llm.schemas import extract_json, generate_structured

SECRET = "sk-super-secret-value"  # pragma: allowlist secret
REQ = LLMRequest(stage="test", messages=(Message("user", "hello"),), json_schema={"type": "object"})


def make(handler: httpx.MockTransport | None = None, **kw: object) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        name="p",
        base_url="https://api.example.test/v1/",
        model="m",
        api_key=SECRET,
        client=httpx.Client(transport=handler),
        **kw,  # type: ignore[arg-type]
    )


def ok_body(content: str = "hi") -> dict[str, object]:
    return {
        "model": "m-actual",
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2},
    }


def test_success_maps_response_and_request_shape() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=ok_body())

    provider = make(
        httpx.MockTransport(handler),
        capabilities=Capabilities(json_schema=True, seed=True, max_context=4096),
    )
    out = provider.generate(REQ)
    assert (out.text, out.model, total_tokens(out.usage)) == ("hi", "m-actual", 5)
    assert seen["url"] == "https://api.example.test/v1/chat/completions"
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["temperature"] == 0.0
    assert body["seed"] == 0
    assert body["response_format"]["type"] == "json_schema"


def test_schema_and_seed_omitted_when_unsupported() -> None:
    bodies: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=ok_body())

    make(httpx.MockTransport(handler)).generate(REQ)
    assert "response_format" not in bodies[0]
    assert "seed" not in bodies[0]


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, ProviderAuthError),
        (403, ProviderAuthError),
        (429, ProviderRateLimited),
        (408, ProviderTimeout),
        (500, ProviderUnavailable),
        (503, ProviderUnavailable),
        (400, ProviderBadResponse),
        (404, ProviderBadResponse),
    ],
)
def test_status_mapping(status: int, error: type[Exception]) -> None:
    provider = make(httpx.MockTransport(lambda r: httpx.Response(status)))
    with pytest.raises(error):
        provider.generate(REQ)


def test_retry_after_header_is_parsed() -> None:
    provider = make(
        httpx.MockTransport(lambda r: httpx.Response(429, headers={"retry-after": "12"}))
    )
    with pytest.raises(ProviderRateLimited) as info:
        provider.generate(REQ)
    assert info.value.retry_after == 12.0


def test_transport_errors_map() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(ProviderTimeout):
        make(httpx.MockTransport(timeout)).generate(REQ)
    with pytest.raises(ProviderUnavailable):
        make(httpx.MockTransport(refused)).generate(REQ)


@pytest.mark.parametrize("payload", [{}, {"choices": []}, {"choices": [{"message": {}}]}])
def test_malformed_body_is_bad_response(payload: dict[str, object]) -> None:
    provider = make(httpx.MockTransport(lambda r: httpx.Response(200, json=payload)))
    with pytest.raises(ProviderBadResponse):
        provider.generate(REQ)


def test_key_never_appears_in_repr_errors_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    provider = make(httpx.MockTransport(lambda r: httpx.Response(401, text=SECRET)))
    with caplog.at_level(logging.DEBUG), pytest.raises(ProviderAuthError) as info:
        provider.generate(REQ)
    assert SECRET not in repr(provider)
    assert SECRET not in str(info.value)
    assert SECRET not in caplog.text


class Answer(BaseModel):
    value: int


def test_extract_json_tolerates_fences_and_prose() -> None:
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! {"a": 1} hope that helps') == {"a": 1}
    with pytest.raises(ProviderBadResponse):
        extract_json("no json here")


def test_structured_repairs_once_then_succeeds() -> None:
    replies = iter(["not json", '{"value": 7}'])
    provider = make(httpx.MockTransport(lambda r: httpx.Response(200, json=ok_body(next(replies)))))
    parsed, _ = generate_structured(
        provider, LLMRequest(stage="test", messages=(Message("user", "q"),)), Answer
    )
    assert parsed.value == 7


def test_structured_fails_after_failed_repair() -> None:
    provider = make(
        httpx.MockTransport(lambda r: httpx.Response(200, json=ok_body('{"value": "x"}')))
    )
    with pytest.raises(ProviderBadResponse, match="after repair"):
        generate_structured(
            provider, LLMRequest(stage="test", messages=(Message("user", "q"),)), Answer
        )


def test_structured_without_native_schema_injects_instruction() -> None:
    bodies: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=ok_body('{"value": 1}'))

    generate_structured(
        make(httpx.MockTransport(handler)),
        LLMRequest(stage="test", messages=(Message("user", "q"),)),
        Answer,
    )
    first = bodies[0]["messages"][0]  # type: ignore[index]
    assert first["role"] == "system"
    assert "JSON Schema" in first["content"]


def _recorded(**kw: object) -> tuple[OpenAICompatibleProvider, list[dict[str, object]]]:
    calls: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        calls[-1]["_timeout"] = request.extensions["timeout"]["read"]
        return httpx.Response(200, json=ok_body())

    return make(httpx.MockTransport(handler), **kw), calls


def test_a_provider_timeout_extends_the_callers_default() -> None:
    provider, calls = _recorded(timeout_s=180)
    provider.generate(LLMRequest(stage="t", messages=(Message("user", "q"),), timeout_s=30))
    assert calls[0]["_timeout"] == 180


def test_a_caller_that_asks_for_longer_still_gets_it() -> None:
    provider, calls = _recorded(timeout_s=60)
    provider.generate(LLMRequest(stage="t", messages=(Message("user", "q"),), timeout_s=300))
    assert calls[0]["_timeout"] == 300


def test_without_a_provider_timeout_the_request_value_is_used() -> None:
    provider, calls = _recorded()
    provider.generate(LLMRequest(stage="t", messages=(Message("user", "q"),), timeout_s=45))
    assert calls[0]["_timeout"] == 45


def test_output_length_is_capped_but_never_raised() -> None:
    provider, calls = _recorded(max_output_tokens=350)
    for asked in (900, 100):
        provider.generate(LLMRequest(stage="t", messages=(Message("user", "q"),), max_tokens=asked))
    assert [c["max_tokens"] for c in calls] == [350, 100]


def test_the_shipped_local_profile_gives_the_small_model_time_and_a_short_output() -> None:
    from sage.infrastructure.llm.registry import load_config

    spec = load_config()["providers"]["ollama"]
    assert spec["timeout_s"] >= 120
    assert spec["max_output_tokens"] <= 500

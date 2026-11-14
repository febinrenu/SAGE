"""Tolerant JSON extraction and Pydantic validation for structured output."""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from .base import LLMProvider, LLMRequest, LLMResponse, Message, ProviderBadResponse

M = TypeVar("M", bound=BaseModel)

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def extract_json(text: str) -> Any:
    """Parse JSON from model text, tolerating code fences and surrounding prose."""
    candidate = text.strip()
    fenced = _FENCE.match(candidate)
    if fenced:
        candidate = fenced.group(1)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    start = min((i for i in (candidate.find("{"), candidate.find("[")) if i >= 0), default=-1)
    if start < 0:
        raise ProviderBadResponse("no JSON found in model output")
    decoder = json.JSONDecoder()
    try:
        value, _ = decoder.raw_decode(candidate[start:])
    except json.JSONDecodeError as exc:
        raise ProviderBadResponse(f"invalid JSON in model output: {exc.msg}") from exc
    return value


def schema_instruction(schema: dict[str, Any]) -> str:
    return (
        "Respond with a single JSON object and nothing else. "
        "It must validate against this JSON Schema:\n" + json.dumps(schema, sort_keys=True)
    )


def generate_structured(
    provider: LLMProvider,
    request: LLMRequest,
    model_cls: type[M],
    *,
    repair: bool = True,
) -> tuple[M, LLMResponse]:
    """Call the provider, validate against ``model_cls``, repair once on failure."""
    schema = model_cls.model_json_schema()
    request = _with_schema(provider, request, schema)
    response = provider.generate(request)
    try:
        return _validate(response, model_cls), response
    except (ProviderBadResponse, ValidationError) as first:
        if not repair:
            raise ProviderBadResponse(f"structured output invalid: {first}") from first
        repair_request = LLMRequest(
            messages=(
                *request.messages,
                Message("assistant", response.text),
                Message(
                    "user",
                    "That output was invalid: "
                    + str(first)[:500]
                    + "\nReturn only corrected JSON that satisfies the schema.",
                ),
            ),
            json_schema=request.json_schema,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            seed=request.seed,
            timeout_s=request.timeout_s,
        )
        retry = provider.generate(repair_request)
        try:
            return _validate(retry, model_cls), retry
        except (ProviderBadResponse, ValidationError) as second:
            raise ProviderBadResponse(
                f"structured output invalid after repair: {second}"
            ) from second


def _with_schema(provider: LLMProvider, request: LLMRequest, schema: dict[str, Any]) -> LLMRequest:
    if provider.capabilities.json_schema:
        return LLMRequest(
            messages=request.messages,
            json_schema=schema,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            seed=request.seed,
            timeout_s=request.timeout_s,
        )
    note = Message("system", schema_instruction(schema))
    return LLMRequest(
        messages=(note, *request.messages),
        json_schema=None,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        seed=request.seed,
        timeout_s=request.timeout_s,
    )


def _validate(response: LLMResponse, model_cls: type[M]) -> M:
    data = response.parsed if response.parsed is not None else extract_json(response.text)
    return model_cls.model_validate(data)

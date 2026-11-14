"""Builds provider chains from ``config/providers.yaml`` profiles."""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from .base import Capabilities, LLMProvider
from .decorators import (
    CircuitBreaker,
    FallbackChain,
    Instrumented,
    KeyRotation,
    RateLimited,
    Retrying,
)
from .extractive import ExtractiveProvider
from .openai_compatible import OpenAICompatibleProvider

DEFAULT_CONFIG = Path(__file__).resolve().parents[4] / "config" / "providers.yaml"


log = logging.getLogger("sage.llm")

_CAPS_DEFAULT = {"json_schema": False, "seed": False, "max_context": 4096}


class ConfigError(ValueError):
    pass


def load_config(path: Path | None = None) -> dict[str, Any]:
    with (path or DEFAULT_CONFIG).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict) or "providers" not in data or "profiles" not in data:
        raise ConfigError("providers config needs 'providers' and 'profiles'")
    return data


def selected_profile(role: str | None = None, env: Mapping[str, str] | None = None) -> str | None:
    env = os.environ if env is None else env
    names = {"ingest": "SAGE_INGEST_LLM_PROFILE", "answer": "SAGE_ANSWER_LLM_PROFILE"}
    if role in names and env.get(names[role]):
        return env[names[role]]
    return env.get("SAGE_LLM_PROFILE") or None


def build_profile(
    profile: str | None = None,
    *,
    config: dict[str, Any] | None = None,
    env: Mapping[str, str] | None = None,
) -> LLMProvider:
    config = config or load_config()
    env = os.environ if env is None else env
    profile = profile or config.get("default_profile", "extractive")
    members = config["profiles"].get(profile)
    if not members:
        raise ConfigError(f"unknown or empty profile {profile!r}")
    defs = config["providers"]
    providers: list[LLMProvider] = []
    skipped: list[str] = []
    for name in members:
        try:
            providers.append(_build_provider(name, defs, env))
        except ConfigError:
            # An optional provider without a key is left out; anything else is a real error.
            if not defs.get(name, {}).get("optional"):
                raise
            skipped.append(name)
            log.info("optional provider %s skipped: no key configured", name)
    if skipped and all(isinstance(p, ExtractiveProvider) for p in providers):
        raise ConfigError(
            f"profile {profile!r} has no usable language model: "
            f"no key configured for {', '.join(skipped)}"
        )
    chain: LLMProvider = providers[0] if len(providers) == 1 else FallbackChain(providers)
    return Instrumented(chain)


def _build_provider(name: str, defs: Mapping[str, Any], env: Mapping[str, str]) -> LLMProvider:
    try:
        spec = defs[name]
    except KeyError as exc:
        raise ConfigError(f"profile references unknown provider {name!r}") from exc
    kind = spec.get("kind")
    if kind == "extractive":
        return ExtractiveProvider()
    if kind != "openai_compatible":
        raise ConfigError(f"provider {name!r} has unsupported kind {kind!r}")
    keys = _api_keys(name, spec, env)
    capabilities = Capabilities(**{**_CAPS_DEFAULT, **spec.get("capabilities", {})})

    def one(api_key: str | None) -> LLMProvider:
        provider: LLMProvider = OpenAICompatibleProvider(
            name=name,
            base_url=spec["base_url"],
            model=spec["model"],
            api_key=api_key,
            capabilities=capabilities,
            timeout_s=spec.get("timeout_s"),
            max_output_tokens=spec.get("max_output_tokens"),
        )
        # Each key gets its own rate-limit bucket, since limits are per key.
        return RateLimited(provider, **spec["rate_limit"]) if "rate_limit" in spec else provider

    provider = one(keys[0]) if len(keys) == 1 else KeyRotation([one(k) for k in keys])
    if "retry" in spec:
        provider = Retrying(provider, **spec["retry"])
    if "breaker" in spec:
        provider = CircuitBreaker(provider, **spec["breaker"])
    return provider


def _api_keys(name: str, spec: Mapping[str, Any], env: Mapping[str, str]) -> list[str | None]:
    """Keys to use: every configured variable that is set. No variable named means no key."""
    names: list[str] = list(spec.get("api_key_envs") or [])
    if spec.get("api_key_env"):
        names.append(spec["api_key_env"])
    if not names:
        return [None]
    keys = [env[n] for n in names if env.get(n)]
    if not keys:
        raise ConfigError(f"provider {name!r} needs at least one of: {', '.join(names)}")
    return list(dict.fromkeys(keys))

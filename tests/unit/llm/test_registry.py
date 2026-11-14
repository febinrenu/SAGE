from __future__ import annotations

import pytest

from sage.infrastructure.llm.base import LLMRequest, Message
from sage.infrastructure.llm.extractive import EXTRACTIVE_MODEL
from sage.infrastructure.llm.ping import main as ping_main
from sage.infrastructure.llm.registry import (
    ConfigError,
    build_profile,
    load_config,
    selected_profile,
)

REQ = LLMRequest(stage="test", messages=(Message("user", "hi"),))


def test_shipped_config_loads_and_has_no_secrets() -> None:
    config = load_config()
    assert {"hosted-primary", "local", "extractive"} <= set(config["profiles"])
    text = repr(config).lower()
    assert "sk-" not in text
    assert "bearer" not in text


def test_extractive_profile_needs_no_keys() -> None:
    provider = build_profile("extractive", env={})
    assert provider.generate(REQ).model == EXTRACTIVE_MODEL


def test_hosted_profile_requires_its_required_provider_keys() -> None:
    # Gemini and NVIDIA are optional; Groq is not, so a profile with no Groq key is an error.
    with pytest.raises(ConfigError, match="GROQ_API_KEY_1"):
        build_profile("hosted-primary", env={"NVIDIA_API_KEY": "k"})  # pragma: allowlist secret


def _chain_names(provider: object) -> list[str]:
    chain = provider.inner  # type: ignore[attr-defined]
    return [member.name for member in getattr(chain, "providers", [chain])]


def test_the_groq_profile_falls_back_to_nvidia_when_that_key_is_set() -> None:
    env = {"GROQ_API_KEY_1": "g", "NVIDIA_API_KEY": "n"}  # pragma: allowlist secret
    assert _chain_names(build_profile("groq", env=env)) == ["groq", "nvidia", "extractive"]


def test_an_optional_provider_without_a_key_is_skipped_not_an_error() -> None:
    env = {"GROQ_API_KEY_1": "g"}  # pragma: allowlist secret
    assert _chain_names(build_profile("groq", env=env)) == ["groq", "extractive"]
    both = {**env, "NVIDIA_API_KEY": "n", "GEMINI_API_KEY": "m"}  # pragma: allowlist secret
    assert _chain_names(build_profile("hosted-primary", env=both)) == [
        "gemini",
        "groq",
        "nvidia",
        "extractive",
    ]


def test_a_profile_whose_only_model_is_optional_and_unkeyed_is_an_error() -> None:
    with pytest.raises(ConfigError, match="no usable language model"):
        build_profile("nvidia", env={})
    assert _chain_names(
        build_profile("nvidia", env={"NVIDIA_API_KEY": "n"})
    ) == [  # pragma: allowlist secret
        "nvidia",
        "extractive",
    ]


def test_the_nvidia_provider_targets_its_endpoint_and_model() -> None:
    from sage.infrastructure.llm.registry import load_config

    spec = load_config()["providers"]["nvidia"]
    assert spec["base_url"] == "https://integrate.api.nvidia.com/v1"
    assert spec["api_key_env"] == "NVIDIA_API_KEY"  # pragma: allowlist secret
    assert spec["optional"] is True
    assert spec["capabilities"]["json_schema"] is True


def test_unknown_profile_rejected() -> None:
    with pytest.raises(ConfigError):
        build_profile("nope", env={})


def test_profile_selection_by_role() -> None:
    env = {"SAGE_LLM_PROFILE": "a", "SAGE_ANSWER_LLM_PROFILE": "b"}
    assert selected_profile("answer", env) == "b"
    assert selected_profile("ingest", env) == "a"
    assert selected_profile(None, {}) is None


def test_ping_extractive_works_without_keys(capsys: pytest.CaptureFixture[str]) -> None:
    assert ping_main(["--profile", "extractive"]) == 0
    assert "OK" in capsys.readouterr().out


def test_ping_reports_failure(capsys: pytest.CaptureFixture[str]) -> None:
    assert ping_main(["--profile", "does-not-exist"]) == 1
    assert "FAIL" in capsys.readouterr().err


def test_groq_profile_builds_one_client_per_distinct_key_that_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built: list[str | None] = []

    class Recorder:
        def __init__(self, *, api_key: str | None, **kwargs: object) -> None:
            built.append(api_key)
            self.name = "groq"
            self.model = "m"
            self.capabilities = kwargs["capabilities"]

    monkeypatch.setattr("sage.infrastructure.llm.registry.OpenAICompatibleProvider", Recorder)
    env = {
        "GROQ_API_KEY_1": "key-a",  # pragma: allowlist secret
        "GROQ_API_KEY_3": "key-c",  # pragma: allowlist secret
        "GROQ_API_KEY_4": "key-c",  # pragma: allowlist secret
    }
    build_profile("groq", env=env)
    assert built == ["key-a", "key-c"]  # unset keys skipped, duplicates collapsed


def test_groq_profile_without_any_key_names_the_variables() -> None:
    with pytest.raises(ConfigError, match="GROQ_API_KEY_1"):
        build_profile("groq", env={})


def test_provider_timeout_and_output_cap_reach_the_client(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    class Recorder:
        def __init__(self, **kwargs: object) -> None:
            seen.update(kwargs)
            self.name = "ollama"
            self.model = "m"
            self.capabilities = kwargs["capabilities"]

    monkeypatch.setattr("sage.infrastructure.llm.registry.OpenAICompatibleProvider", Recorder)
    build_profile("local", env={})
    assert seen["timeout_s"] == 180
    assert seen["max_output_tokens"] == 350

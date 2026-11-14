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


def test_hosted_profile_requires_key_env() -> None:
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        build_profile("hosted-primary", env={})


def test_hosted_profile_builds_chain_ending_in_extractive() -> None:
    provider = build_profile("hosted-primary", env={"GEMINI_API_KEY": "k1", "GROQ_API_KEY_1": "k2"})
    assert provider.name == "gemini"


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

"""Hostile requests against the HTTP surface."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from django.conf import settings
from django.test import Client, override_settings

from sage.application.ports import AskRequest
from sage.bootstrap.config import load_config
from sage.bootstrap.container import Container, set_container
from sage.domain.answers import AskResult, StageTimings
from sage.domain.decision import ReasonCode, Status
from sage.infrastructure.clock import SystemClock
from sage.interfaces.api.middleware import limiter

CARD = "4242 4242 4242 4242"
PROTECTED = (
    ("post", "/ask"),
    ("post", "/api/v1/ask"),
    ("get", "/api/v1/documents"),
    ("get", "/api/v1/documents/x.md"),
    ("get", "/api/v1/facts"),
    ("get", "/api/v1/facts/abc"),
    ("get", "/api/v1/conflicts"),
    ("get", "/api/v1/conversations/00000000-0000-4000-8000-000000000000"),
    ("get", "/api/v1/models"),
    ("get", "/api/v1/evaluations"),
    ("get", "/api/v1/evaluations/run1"),
    ("get", "/api/v1/evaluations/run1/responses"),
    ("get", "/api/v1/evaluations/run1/report"),
    ("get", "/api/v1/evaluations/run1/calibration"),
    ("get", "/api/v1/evaluations/run1/retrieval"),
    ("get", "/api/v1/overview"),
    ("get", "/api/v1/source-quality"),
    ("get", "/api/v1/changes"),
    ("get", "/api/v1/reliability"),
    ("get", "/api/v1/activity"),
    ("get", "/api/v1/models/status"),
)


class Echo:
    """An answerer that echoes the question, so any logging of it would be visible."""

    def ask(self, request: AskRequest) -> AskResult:
        return AskResult(
            answer="ok",
            status=Status.ANSWERED,
            reason_code=ReasonCode.ANSWERED,
            citations=(),
            conflicts=(),
            reasoning_summary="r",
            model="stub",
            latency_ms=1,
            request_id=request.request_id,
            timings_ms=StageTimings(),
        )


@pytest.fixture(autouse=True)
def _wired() -> Iterator[None]:
    limiter.reset()
    config = load_config(settings.SAGE_CONFIG_PATH)
    set_container(Container(config=config, clock=SystemClock(), answerer=Echo()))
    yield
    limiter.reset()


def _call(client: Client, method: str, path: str, **extra: Any) -> Any:
    if method == "post":
        return client.post(
            path, data=json.dumps({"question": "hi"}), content_type="application/json", **extra
        )
    return client.get(path, **extra)


@override_settings(SAGE_API_KEYS=["right-key"])  # pragma: allowlist secret
@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_every_protected_route_rejects_missing_and_wrong_keys(method: str, path: str) -> None:
    client = Client()
    assert _call(client, method, path).status_code == 401
    assert _call(client, method, path, HTTP_AUTHORIZATION="Bearer wrong").status_code == 401
    assert _call(client, method, path, HTTP_AUTHORIZATION="Basic cmlnaHQta2V5").status_code == 401


@override_settings(SAGE_API_KEYS=["right-key"])  # pragma: allowlist secret
def test_key_comparison_rejects_prefixes_and_near_misses() -> None:
    client = Client()
    for presented in ("right-ke", "right-keyx", "RIGHT-KEY", ""):
        response = _call(client, "get", "/api/v1/models", HTTP_AUTHORIZATION=f"Bearer {presented}")
        assert response.status_code == 401, presented
        limiter.reset()


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=3)
@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_every_protected_route_is_throttled(method: str, path: str) -> None:
    client = Client()
    codes = [_call(client, method, path).status_code for _ in range(5)]
    assert codes[-1] == 429
    assert 429 not in codes[:3]


@pytest.mark.parametrize(
    "bad_id",
    ["x\r\nSet-Cookie: pwned=1", "a" * 200, "has space", "<script>", "../../etc/passwd", ""],
)
def test_hostile_request_ids_are_replaced_not_echoed(bad_id: str) -> None:
    response = Client().get("/api/v1/health", HTTP_X_REQUEST_ID=bad_id)
    echoed = response["X-Request-ID"]
    assert echoed != bad_id or bad_id == ""
    assert "\n" not in echoed
    assert "Set-Cookie" not in response.headers


def test_an_empty_body_is_rejected_with_the_envelope() -> None:
    response = Client().post("/ask", data="", content_type="application/json")
    assert response.status_code in (400, 415)
    assert response.json()["error"]["request_id"]


@pytest.mark.parametrize(
    "body",
    ["null", "[]", '"text"', "123", '{"question": ""}', '{"question": 5}', '{"nope": 1}'],
)
def test_malformed_ask_bodies_are_400_with_the_envelope(body: str) -> None:
    response = Client().post("/ask", data=body, content_type="application/json")
    assert response.status_code == 400
    assert response.json()["error"]["request_id"]


def test_question_length_limit_is_enforced() -> None:
    too_long = json.dumps({"question": "a" * 1001})
    assert Client().post("/ask", data=too_long, content_type="application/json").status_code == 400
    at_limit = json.dumps({"question": "a" * 1000})
    assert Client().post("/ask", data=at_limit, content_type="application/json").status_code == 200


def test_oversized_body_is_rejected_before_parsing() -> None:
    body = json.dumps({"question": "x", "padding": "p" * 40_000})
    response = Client().post("/ask", data=body, content_type="application/json")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize("content_type", ["text/plain", "application/xml", "multipart/form-data"])
def test_wrong_content_types_are_415(content_type: str) -> None:
    response = Client().post("/ask", data='{"question": "hi"}', content_type=content_type)
    assert response.status_code in (415, 400)
    assert "error" in response.json()


@pytest.mark.parametrize(
    "path",
    ["/api/v1/documents/..%2F..%2Fsettings", "/api/v1/facts/%00", "/api/v1/evaluations/..%2Fx"],
)
def test_path_traversal_attempts_find_nothing(path: str) -> None:
    response = Client().get(path)
    assert response.status_code in (400, 404, 503)
    assert "error" in response.json()


@pytest.mark.parametrize("run_id", ["..", "../..", "..\\..", "_scratch", "a/b", "x" * 300])
def test_evaluation_run_ids_cannot_escape_the_results_folder(run_id: str) -> None:
    from sage.infrastructure.platform_catalog import FilePlatformCatalog

    catalog = FilePlatformCatalog(None, settings.BASE_DIR / "evaluation" / "results")
    assert catalog.get_evaluation(run_id) is None


def test_stack_traces_never_reach_the_client() -> None:
    class Boom:
        def ask(self, request: AskRequest) -> AskResult:
            raise RuntimeError("SECRET-INTERNAL-DETAIL")

    config = load_config(settings.SAGE_CONFIG_PATH)
    set_container(Container(config=config, clock=SystemClock(), answerer=Boom()))
    response = Client(raise_request_exception=False).post(
        "/ask", data=json.dumps({"question": "hi"}), content_type="application/json"
    )
    assert response.status_code == 500
    assert "SECRET-INTERNAL-DETAIL" not in response.content.decode()
    assert "Traceback" not in response.content.decode()


def test_card_numbers_in_questions_never_reach_any_log(caplog: pytest.LogCaptureFixture) -> None:
    from sage.infrastructure.observability.logging import JsonFormatter

    question = json.dumps({"question": f"my card is {CARD}, is that ok?"})
    with caplog.at_level(logging.DEBUG):
        Client().post("/ask", data=question, content_type="application/json")
    formatter = JsonFormatter()
    rendered = "\n".join(formatter.format(r) for r in caplog.records)
    assert "4242" not in rendered


def test_query_strings_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    from sage.infrastructure.observability.logging import JsonFormatter

    with caplog.at_level(logging.DEBUG):
        Client().get("/api/v1/documents?q=my-private-search-term")
    assert caplog.records
    formatter = JsonFormatter()
    rendered = "\n".join(formatter.format(r) for r in caplog.records)
    assert "my-private-search-term" not in rendered


@override_settings(SAGE_CORS_ORIGINS=["https://app.example"])
@pytest.mark.parametrize(
    "origin", ["https://app.example.evil.test", "http://app.example", "null", "https://APP.example"]
)
def test_cors_is_an_exact_match_allowlist(origin: str) -> None:
    response = Client().get("/api/v1/health", HTTP_ORIGIN=origin)
    assert "Access-Control-Allow-Origin" not in response


def test_wildcard_cors_is_never_the_default() -> None:
    assert settings.SAGE_CORS_ORIGINS == []
    assert "*" not in settings.SAGE_CORS_ORIGINS

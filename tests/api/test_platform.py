"""Cross-cutting API behaviour: ids, errors, auth, throttling, CORS, readiness, inspection."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from django.conf import settings
from django.test import Client, override_settings

from sage.application.ports import AskRequest
from sage.bootstrap.config import load_config
from sage.bootstrap.container import Container, set_container
from sage.domain.answers import AskResult
from sage.infrastructure.clock import SystemClock
from sage.interfaces.api.middleware import limiter

BAD_ID = "bad id with spaces!"


class _Readiness:
    def __init__(self, reasons: tuple[str, ...] = ()) -> None:
        self._reasons = reasons

    def reasons_not_ready(self) -> tuple[str, ...]:
        return self._reasons


class _Boom:
    def ask(self, request: AskRequest) -> AskResult:
        raise RuntimeError("secret internal detail")


class _Reader:
    def list_documents(self, **kw: Any) -> list[dict[str, Any]]:
        self.kw = kw
        return [{"doc_id": "a.md"}]

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        return {"doc_id": doc_id} if doc_id == "a.md" else None

    def list_facts(self, **kw: Any) -> list[dict[str, Any]]:
        return []

    def get_fact(self, key: str) -> dict[str, Any] | None:
        return None

    def list_conflicts(self, **kw: Any) -> list[dict[str, Any]]:
        return [{"fact_key": "k", "status": kw.get("status")}]

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        return None


def _container(**kw: Any) -> Container:
    return Container(config=load_config(settings.SAGE_CONFIG_PATH), clock=SystemClock(), **kw)


@pytest.fixture(autouse=True)
def _fresh_limiter() -> Iterator[None]:
    limiter.reset()
    yield
    limiter.reset()


def _ask(client: Client, **extra: Any) -> Any:
    return client.post(
        "/ask", data=json.dumps({"question": "hi"}), content_type="application/json", **extra
    )


def test_request_id_is_generated_echoed_and_sanitised() -> None:
    client = Client()
    assert client.get("/api/v1/health")["X-Request-ID"]
    assert client.get("/api/v1/health", HTTP_X_REQUEST_ID="abc-123")["X-Request-ID"] == "abc-123"
    assert client.get("/api/v1/health", HTTP_X_REQUEST_ID=BAD_ID)["X-Request-ID"] != BAD_ID


def test_unknown_route_uses_the_error_envelope() -> None:
    response = Client().get("/nope", HTTP_X_REQUEST_ID="req-9")
    body = response.json()["error"]
    assert response.status_code == 404
    assert body["code"] == "not_found"
    assert body["request_id"] == "req-9"


def test_wrong_method_is_405_with_allow_header() -> None:
    response = Client().get("/ask")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert "POST" in response["Allow"]


def test_invalid_json_is_a_400_envelope() -> None:
    response = Client().post("/ask", data="{not json", content_type="application/json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_json"


def test_unhandled_error_is_a_generic_500_without_details() -> None:
    set_container(_container(answerer=_Boom()))
    response = Client(raise_request_exception=False).post(
        "/ask", data=json.dumps({"question": "x"}), content_type="application/json"
    )
    assert response.status_code == 500
    text = response.content.decode()
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret internal detail" not in text
    assert "Traceback" not in text


@override_settings(SAGE_API_KEYS=["good-key"])
def test_bearer_key_required_when_configured() -> None:
    client = Client()
    missing = _ask(client)
    assert missing.status_code == 401
    assert missing["WWW-Authenticate"] == "Bearer"
    assert _ask(client, HTTP_AUTHORIZATION="Bearer wrong").status_code == 401
    assert _ask(client, HTTP_AUTHORIZATION="Bearer good-key").status_code != 401
    assert client.get("/api/v1/health").status_code == 200  # liveness stays open
    assert client.get("/api/v1/documents").status_code == 401


@override_settings(SAGE_API_KEYS=[])
def test_auth_is_off_without_configured_keys() -> None:
    assert _ask(Client()).status_code != 401


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=2)
def test_throttle_returns_429_with_retry_after() -> None:
    client = Client()
    assert [_ask(client).status_code != 429 for _ in range(2)] == [True, True]
    blocked = _ask(client)
    assert blocked.status_code == 429
    assert int(blocked["Retry-After"]) >= 1
    assert blocked.json()["error"]["code"] == "rate_limited"


@override_settings(SAGE_API_KEYS=["k"], SAGE_THROTTLE_ANON_PER_MIN=1, SAGE_THROTTLE_KEY_PER_MIN=5)
def test_bad_keys_are_throttled_and_valid_keys_have_their_own_budget() -> None:
    client = Client()
    assert _ask(client, HTTP_AUTHORIZATION="Bearer nope").status_code == 401
    assert _ask(client, HTTP_AUTHORIZATION="Bearer nope").status_code == 429
    assert _ask(client, HTTP_AUTHORIZATION="Bearer k").status_code != 429


@override_settings(SAGE_THROTTLE_ANON_PER_MIN=1)
def test_health_is_never_throttled() -> None:
    client = Client()
    assert all(client.get("/api/v1/health").status_code == 200 for _ in range(5))


@override_settings(SAGE_CORS_ORIGINS=["https://app.example"])
def test_cors_allows_only_listed_origins() -> None:
    client = Client()
    ok = client.get("/api/v1/health", HTTP_ORIGIN="https://app.example")
    assert ok["Access-Control-Allow-Origin"] == "https://app.example"
    assert "Access-Control-Allow-Origin" not in client.get(
        "/api/v1/health", HTTP_ORIGIN="https://evil.example"
    )
    preflight = client.options(
        "/ask",
        HTTP_ORIGIN="https://app.example",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )
    assert preflight.status_code == 204
    assert "Authorization" in preflight["Access-Control-Allow-Headers"]


def test_no_cors_headers_by_default() -> None:
    assert "Access-Control-Allow-Origin" not in Client().get(
        "/api/v1/health", HTTP_ORIGIN="https://app.example"
    )


@pytest.mark.django_db
def test_ready_reports_pipeline_reasons_with_503() -> None:
    set_container(_container())
    response = Client().get("/api/v1/ready")
    assert response.status_code == 503
    details = response.json()["error"]["details"]
    assert "answering pipeline not configured" in details["reasons"]
    assert details["checks"]["database"] == "ok"


@pytest.mark.django_db
def test_ready_is_200_when_everything_is_ready() -> None:
    set_container(_container(readiness=_Readiness(), answerer=_Boom()))
    response = Client().get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok", "pipeline": "ok"}}


@pytest.mark.django_db
def test_ready_needs_both_the_probe_and_the_answering_pipeline() -> None:
    set_container(_container(readiness=_Readiness()))
    reasons = Client().get("/api/v1/ready").json()["error"]["details"]["reasons"]
    assert reasons == ["answering pipeline not configured"]


@pytest.mark.django_db
def test_ready_surfaces_probe_failures() -> None:
    set_container(_container(readiness=_Readiness(("indexes not built",))))
    response = Client().get("/api/v1/ready")
    assert response.status_code == 503
    assert "indexes not built" in response.json()["error"]["details"]["reasons"]


def test_inspection_endpoints_delegate_to_the_reader() -> None:
    reader = _Reader()
    set_container(_container(reader=reader))
    client = Client()
    assert client.get("/api/v1/documents?type=changelog&dated=true").json() == {
        "count": 1,
        "results": [{"doc_id": "a.md"}],
    }
    assert reader.kw["doc_type"] == "changelog"
    assert reader.kw["dated"] is True
    assert client.get("/api/v1/documents/a.md").status_code == 200
    assert client.get("/api/v1/documents/missing.md").status_code == 404
    assert client.get("/api/v1/facts/unknown").status_code == 404
    assert (
        client.get("/api/v1/conversations/00000000-0000-4000-8000-000000000000").status_code == 404
    )
    assert (
        client.get("/api/v1/conflicts?status=unresolved").json()["results"][0]["status"]
        == "unresolved"
    )


def test_inspection_rejects_bad_filters() -> None:
    set_container(_container(reader=_Reader()))
    client = Client()
    assert client.get("/api/v1/documents?dated=maybe").status_code == 400
    assert client.get("/api/v1/conflicts?status=odd").status_code == 400


def test_inspection_is_503_when_no_reader_is_wired() -> None:
    set_container(_container())
    assert Client().get("/api/v1/documents").status_code == 503


def test_models_endpoint_lists_profiles_and_never_exposes_keys() -> None:
    from sage.infrastructure.platform_catalog import FilePlatformCatalog

    set_container(
        _container(catalog=FilePlatformCatalog(None, settings.BASE_DIR / "evaluation" / "results"))
    )
    response = Client().get("/api/v1/models")
    assert response.status_code == 200
    profiles = {p["profile"]: p for p in response.json()["results"]}
    assert {"extractive", "groq", "local"} <= set(profiles)
    text = response.content.decode()
    assert "API_KEY" not in text
    assert "gsk_" not in text


def test_openapi_documents_the_platform_routes_and_swagger_ui_loads() -> None:
    client = Client()
    paths = client.get("/api/schema", {"format": "json"}).json()["paths"]
    for expected in ("/api/v1/health", "/api/v1/ready", "/api/v1/documents", "/api/v1/conflicts"):
        assert expected in paths
    assert client.get("/api/docs").status_code == 200

"""The OpenAPI schema must generate and describe the contract."""

from __future__ import annotations

from django.test import Client

BRIEF_FIELDS = {
    "answer",
    "status",
    "citations",
    "conflicts",
    "reasoning_summary",
    "model",
    "latency_ms",
}


def test_openapi_schema_generates_and_lists_both_ask_paths() -> None:
    response = Client().get("/api/schema", {"format": "json"})
    assert response.status_code == 200
    schema = response.json()
    assert "/ask" in schema["paths"] or "/ask/" in schema["paths"]
    assert any(path.startswith("/api/v1/ask") for path in schema["paths"])


def test_response_schema_contains_every_brief_field() -> None:
    schema = Client().get("/api/schema", {"format": "json"}).json()
    props = schema["components"]["schemas"]["AskResponse"]["properties"]
    assert set(props) >= BRIEF_FIELDS
    status_ref = props["status"]["$ref"].rsplit("/", 1)[-1]
    status_enum = schema["components"]["schemas"][status_ref]["enum"]
    assert status_enum == ["answered", "abstained", "clarify", "refused"]

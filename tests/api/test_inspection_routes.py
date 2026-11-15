"""The read-only routes behind the product frontend: delegation, validation and degraded states."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from django.conf import settings
from django.test import Client, override_settings

from sage.bootstrap.config import load_config
from sage.bootstrap.container import Container, set_container
from sage.domain.errors import NotReadyError
from sage.infrastructure.clock import SystemClock
from sage.interfaces.api.middleware import limiter


class Reader:
    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        return {"doc_id": doc_id, "passages": []} if doc_id == "a.md" else None

    def get_fact(self, key: str) -> dict[str, Any] | None:
        return {"fact_key": key, "winning_claims": []} if key == "k1" else None

    def list_conflicts(self, **kw: Any) -> list[dict[str, Any]]:
        return [{"fact_key": "from-reader"}]

    def corpus_overview(self) -> dict[str, Any]:
        return {"documents": 3}

    def source_quality(self) -> dict[str, Any]:
        return {"undated": [], "quarantine": []}

    def unparsed_entries(self) -> list[dict[str, Any]]:
        return [{"passage_id": "log.md#p9"}]

    def activity(self, days: int) -> dict[str, Any]:
        return {"days": days, "questions": 0}

    def model_outcomes(self, limit: int = 500) -> dict[str, Any]:
        return {"window": 0, "models": []}


class Insights:
    def __init__(self, ready: bool = True) -> None:
        self.ready = ready

    def _check(self) -> None:
        if not self.ready:
            raise NotReadyError(("no evidence loaded",))

    def summary(self) -> dict[str, Any]:
        self._check()
        return {"fact_states": 2}

    def conflicts(self, status: str | None = None) -> list[dict[str, Any]]:
        self._check()
        return [{"fact_key": "k1", "status": status or "unresolved"}]

    def fact_trail(self, key: str) -> dict[str, Any] | None:
        self._check()
        return {"relations": [{"type": "superseded_by"}], "events": [], "conflict": None}

    def changes(self) -> dict[str, Any]:
        self._check()
        return {"events": [], "aliases": []}

    def reliability(self) -> dict[str, Any]:
        self._check()
        return {"by_type": [], "by_document": [], "anchor_check": {}}

    def document_claims(self, doc_id: str) -> list[dict[str, Any]]:
        self._check()
        return [{"claim_id": "1", "doc_id": doc_id}]

    def examples(self) -> list[dict[str, Any]]:
        self._check()
        return [{"question": "What is the gizmo limit?", "shows": "a lookup", "expect": "answered"}]


class Catalog:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def overrides(self) -> list[dict[str, Any]]:
        return []

    def model_status(self, *, per_request_selection: bool) -> dict[str, Any]:
        return {"providers": [], "per_request_selection": per_request_selection}

    def evaluation_responses(self, run_id: str, **kw: Any) -> dict[str, Any] | None:
        self.calls.append(kw)
        return {"run_id": run_id, "count": 0, "results": []} if run_id == "r1" else None

    def evaluation_report(self, run_id: str) -> dict[str, Any] | None:
        return {"run_id": run_id, "markdown": "# Report"} if run_id == "r1" else None

    def evaluation_extra(self, run_id: str, name: str) -> dict[str, Any] | None:
        return {"run_id": run_id, name: None} if run_id == "r1" else None


@pytest.fixture(autouse=True)
def _fresh_limiter() -> Iterator[None]:
    limiter.reset()
    yield
    limiter.reset()
    set_container(None)


def _use(*, ready: bool = True, insights: bool = True) -> Catalog:
    catalog = Catalog()
    set_container(
        Container(
            config=load_config(settings.SAGE_CONFIG_PATH),
            clock=SystemClock(),
            reader=Reader(),  # type: ignore[arg-type]
            catalog=catalog,  # type: ignore[arg-type]
            insights=Insights(ready) if insights else None,
        )
    )
    return catalog


def test_overview_combines_the_corpus_and_the_evidence() -> None:
    _use()
    body = Client().get("/api/v1/overview").json()
    assert body["corpus"] == {"documents": 3}
    assert body["evidence"] == {"fact_states": 2}
    assert "build" in body


def test_overview_still_answers_before_the_evidence_is_loaded() -> None:
    _use(ready=False)
    body = Client().get("/api/v1/overview").json()
    assert body["evidence"] is None
    assert body["corpus"]["documents"] == 3


def test_source_quality_reports_manual_corrections_even_when_there_are_none() -> None:
    _use()
    body = Client().get("/api/v1/source-quality").json()
    assert body["overrides"] == []


def test_conflicts_come_from_the_evidence_and_fall_back_to_the_reader() -> None:
    _use()
    assert Client().get("/api/v1/conflicts").json()["results"][0]["fact_key"] == "k1"
    _use(insights=False)
    assert Client().get("/api/v1/conflicts").json()["results"][0]["fact_key"] == "from-reader"
    assert Client().get("/api/v1/conflicts", {"status": "maybe"}).status_code == 400


def test_examples_are_listed_with_what_each_shows() -> None:
    _use()
    body = Client().get("/api/v1/examples").json()
    assert body["count"] == 1
    assert body["results"][0]["expect"] == "answered"
    _use(insights=False)
    assert Client().get("/api/v1/examples").status_code == 503


def test_fact_and_document_detail_are_enriched_with_relations_and_claims() -> None:
    _use()
    fact = Client().get("/api/v1/facts/k1").json()
    assert fact["relations"] == [{"type": "superseded_by"}]
    assert fact["events"] == []
    document = Client().get("/api/v1/documents/a.md").json()
    assert document["claims"][0]["doc_id"] == "a.md"
    _use(ready=False)
    assert Client().get("/api/v1/documents/a.md").json()["claims"] == []


@pytest.mark.parametrize("route", ["/api/v1/changes", "/api/v1/reliability", "/api/v1/examples"])
def test_evidence_routes_are_503_with_reasons_until_the_knowledge_is_loaded(route: str) -> None:
    _use(ready=False)
    response = Client().get(route)
    assert response.status_code == 503
    assert response.json()["error"]["details"]["reasons"]
    _use()
    assert Client().get(route).status_code == 200


def test_the_change_timeline_includes_entries_that_yielded_no_event() -> None:
    _use()
    assert Client().get("/api/v1/changes").json()["unparsed"] == [{"passage_id": "log.md#p9"}]


@pytest.mark.parametrize(("days", "code"), [("7", 200), ("30", 200), ("0", 400), ("x", 400)])
def test_activity_accepts_one_to_thirty_days(days: str, code: int) -> None:
    _use()
    assert Client().get("/api/v1/activity", {"days": days}).status_code == code


@override_settings(SAGE_ALLOW_PROFILE_OVERRIDE=True)
def test_model_status_reports_whether_a_request_may_choose_its_profile() -> None:
    _use()
    body = Client().get("/api/v1/models/status").json()
    assert body["per_request_selection"] is True
    assert body["recent"] == {"window": 0, "models": []}


def test_evaluation_rows_are_filtered_paginated_and_validated() -> None:
    catalog = _use()
    client = Client()
    ok = client.get(
        "/api/v1/evaluations/r1/responses", {"failed": "true", "page": "2", "page_size": "10"}
    )
    assert ok.status_code == 200
    assert catalog.calls[-1]["failed"] is True
    assert (catalog.calls[-1]["page"], catalog.calls[-1]["page_size"]) == (2, 10)
    assert client.get("/api/v1/evaluations/r1/responses", {"page_size": "500"}).status_code == 400
    assert client.get("/api/v1/evaluations/r1/responses", {"failed": "x"}).status_code == 400
    assert client.get("/api/v1/evaluations/nope/responses").status_code == 404


@pytest.mark.parametrize("part", ["report", "calibration", "retrieval"])
def test_run_analyses_are_served_or_404(part: str) -> None:
    _use()
    assert Client().get(f"/api/v1/evaluations/r1/{part}").status_code == 200
    assert Client().get(f"/api/v1/evaluations/nope/{part}").status_code == 404


def test_every_route_documents_a_typed_response() -> None:
    schema = Client().get("/api/schema", {"format": "json"}).json()
    untyped = []
    for route, operations in schema["paths"].items():
        for method, operation in operations.items():
            ok = operation.get("responses", {}).get("200", {})
            content = ok.get("content", {}).get("application/json", {}).get("schema", {})
            if content and "$ref" not in content and content.get("type") == "object":
                untyped.append(f"{method.upper()} {route}")
    assert not untyped, untyped

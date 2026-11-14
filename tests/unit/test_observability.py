"""Redaction and structured logging: secrets and card numbers never reach a log line."""

from __future__ import annotations

import json
import logging

import pytest
from django.test import Client

from sage.application.context import current_request_id, reset_request_id, set_request_id
from sage.infrastructure.observability.logging import JsonFormatter, logging_config
from sage.infrastructure.observability.redaction import redact_text, redact_value

SECRET = "gsk_" + "a1B2c3D4e5F6g7H8i9J0k1L2"  # pragma: allowlist secret


@pytest.mark.parametrize(
    "text",
    [
        "card 4242 4242 4242 4242 please",
        "card 4242-4242-4242-4242 please",
        "card 4242424242424242 please",
        "amex 3782 822463 10005 end",
    ],
)
def test_card_numbers_are_removed(text: str) -> None:
    redacted = redact_text(text)
    assert "[card]" in redacted
    assert "4242" not in redacted
    assert "3782" not in redacted


def test_short_numbers_and_ordinary_text_survive() -> None:
    text = "limit 1000 per minute, 25.5% VAT, version 2.4.1, 90 days, 10 MB"
    assert redact_text(text) == text


def test_emails_keys_and_bearer_tokens_are_removed() -> None:
    text = f"mail refunds@paperkite-support.example key {SECRET} Authorization: Bearer abcdef123456"
    redacted = redact_text(text)
    assert "@" not in redacted
    assert SECRET not in redacted
    assert "abcdef123456" not in redacted  # pragma: allowlist secret
    assert redacted.count("[secret]") == 2
    assert "[email]" in redacted


def test_nested_values_and_secret_field_names_are_masked() -> None:
    value = {
        "question": "my card is 4242 4242 4242 4242",
        "api_key": "not-even-key-shaped",  # pragma: allowlist secret
        "items": ["a@b.example", {"Authorization": "x"}],
        "count": 3,
    }
    out = redact_value(value)
    assert "4242" not in json.dumps(out)
    assert out["api_key"] == "[secret]"
    assert out["items"][0] == "[email]"
    assert out["items"][1]["Authorization"] == "[secret]"
    assert out["count"] == 3


def _format(message: str, **extra: object) -> dict[str, object]:
    record = logging.LogRecord("sage.test", logging.INFO, __file__, 1, message, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    return json.loads(JsonFormatter().format(record))  # type: ignore[no-any-return]


def test_json_lines_carry_request_id_and_redact_message_and_extras() -> None:
    token = set_request_id("req-42")
    try:
        line = _format("card 4242 4242 4242 4242 sent", note="reach me at me@x.example", status=200)
    finally:
        reset_request_id(token)
    assert line["request_id"] == "req-42"
    assert line["message"] == "card [card] sent"
    assert line["note"] == "reach me at [email]"
    assert line["status"] == 200
    assert line["level"] == "INFO"


def test_exceptions_are_redacted_too() -> None:
    try:
        raise RuntimeError(f"upstream said {SECRET}")
    except RuntimeError:
        import sys

        record = logging.LogRecord(
            "sage.test", logging.ERROR, __file__, 1, "failed", None, sys.exc_info()
        )
    rendered = JsonFormatter().format(record)
    assert SECRET not in rendered
    assert "RuntimeError" in rendered


def test_no_request_id_outside_a_request() -> None:
    assert current_request_id() is None
    assert "request_id" not in _format("hello")


def test_logging_config_uses_the_json_formatter() -> None:
    config = logging_config("WARNING")
    assert config["loggers"]["sage"]["level"] == "WARNING"
    assert config["formatters"]["json"]["()"].endswith("JsonFormatter")


def test_access_log_has_request_id_and_never_the_query_string(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="sage.access"):
        Client().get("/api/v1/health?secret=4242424242424242", HTTP_X_REQUEST_ID="abc-1")
    (record,) = [r for r in caplog.records if r.name == "sage.access"]
    assert record.path == "/api/v1/health"  # type: ignore[attr-defined]
    assert record.status == 200  # type: ignore[attr-defined]
    assert "4242" not in json.dumps(record.__dict__, default=str)
    assert current_request_id() is None  # context is reset after the request


def test_a_failing_log_handler_never_breaks_a_request() -> None:
    class Exploding(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            raise RuntimeError("disk full")

        def handleError(self, record: logging.LogRecord) -> None:
            pass  # the stdlib default prints to stderr; it must never raise into the request

    logger = logging.getLogger("sage.access")
    handler = Exploding()
    logger.addHandler(handler)
    try:
        assert Client().get("/api/v1/health").status_code == 200
    finally:
        logger.removeHandler(handler)


def test_arbitrary_objects_in_log_extras_are_shown_by_type_only() -> None:
    class Request:
        def __repr__(self) -> str:
            return "<Request GET /x?card=4242424242424242 Authorization: Bearer abc>"

    line = _format("framework error", request=Request(), attempts=2)
    assert line["request"] == "<Request>"
    assert line["attempts"] == 2


def test_framework_loggers_use_the_redacting_formatter() -> None:
    loggers = logging_config()["loggers"]
    assert loggers["django.request"]["handlers"] == ["console"]

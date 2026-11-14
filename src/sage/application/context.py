"""Per-request context shared by the web layer and the logging adapter.

It lives in the application layer so that interfaces can set it and infrastructure can
read it without importing each other.
"""

from __future__ import annotations

from contextvars import ContextVar, Token

_request_id: ContextVar[str | None] = ContextVar("sage_request_id", default=None)


def set_request_id(request_id: str | None) -> Token[str | None]:
    return _request_id.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    _request_id.reset(token)


def current_request_id() -> str | None:
    return _request_id.get()

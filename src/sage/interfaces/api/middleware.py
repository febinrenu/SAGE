"""Cross-cutting HTTP concerns: request ids, CORS, bearer-key auth and throttling.

All of it runs as middleware so every route behaves the same and every rejection uses
the error envelope. Settings are read per request so they can be overridden in tests.
"""

from __future__ import annotations

import hashlib
import hmac
import math
from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse

from sage.interfaces.api.errors import (
    REQUEST_ID_HEADER,
    envelope_json,
    resolve_request_id,
)
from sage.interfaces.api.throttle import SlidingWindowLimiter

GetResponse = Callable[[HttpRequest], HttpResponse]

_META_REQUEST_ID = "HTTP_X_REQUEST_ID"
_OPEN_PATHS = frozenset({"/api/v1/health", "/api/v1/ready"})

limiter = SlidingWindowLimiter()


class RequestIdMiddleware:
    """Echoes a well-formed caller id, or generates one, and exposes it to every layer."""

    def __init__(self, get_response: GetResponse) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request_id = resolve_request_id(request.META.get(_META_REQUEST_ID))
        request.META[_META_REQUEST_ID] = request_id
        response = self.get_response(request)
        response[REQUEST_ID_HEADER] = request_id
        return response


class CorsMiddleware:
    """Allow-list CORS. With no configured origins no CORS header is ever sent."""

    allowed_headers = "Authorization, Content-Type, X-Request-ID"
    allowed_methods = "GET, POST, OPTIONS"

    def __init__(self, get_response: GetResponse) -> None:
        self.get_response = get_response

    def _allowed(self, origin: str | None) -> bool:
        if not origin:
            return False
        origins = list(getattr(settings, "SAGE_CORS_ORIGINS", []))
        return "*" in origins or origin in origins

    def __call__(self, request: HttpRequest) -> HttpResponse:
        origin = request.headers.get("Origin")
        allowed = self._allowed(origin)
        preflight = (
            request.method == "OPTIONS" and "Access-Control-Request-Method" in request.headers
        )
        if allowed and preflight:
            response = HttpResponse(status=204)
            response["Access-Control-Allow-Methods"] = self.allowed_methods
            response["Access-Control-Allow-Headers"] = self.allowed_headers
            response["Access-Control-Max-Age"] = "600"
        else:
            response = self.get_response(request)
        if allowed and origin:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Expose-Headers"] = "X-Request-ID, Retry-After"
            response["Vary"] = "Origin"
        return response


class ApiGuardMiddleware:
    """Bearer-key authentication and rate limiting for the API routes.

    Authentication is off when no keys are configured (local runs). Throttling runs
    first and keys on the caller's identity, so repeated bad keys from one address are
    rate limited rather than free to guess.
    """

    def __init__(self, get_response: GetResponse) -> None:
        self.get_response = get_response

    @staticmethod
    def _protected(path: str) -> bool:
        normalised = path.rstrip("/") or "/"
        if normalised in _OPEN_PATHS:
            return False
        return normalised == "/ask" or normalised.startswith("/api/v1/")

    @staticmethod
    def _valid_key(presented: str | None) -> str | None:
        if not presented:
            return None
        keys: list[str] = list(getattr(settings, "SAGE_API_KEYS", []))
        for configured in keys:
            if hmac.compare_digest(presented.encode(), configured.encode()):
                return configured
        return None

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.method == "OPTIONS" or not self._protected(request.path):
            return self.get_response(request)

        request_id = request.META.get(_META_REQUEST_ID) or resolve_request_id(None)
        header = request.headers.get("Authorization", "")
        presented = header[7:].strip() if header.lower().startswith("bearer ") else None
        key = self._valid_key(presented)

        if key is not None:
            identity = "key:" + hashlib.sha256(key.encode()).hexdigest()[:16]
            limit = int(getattr(settings, "SAGE_THROTTLE_KEY_PER_MIN", 300))
        else:
            identity = "ip:" + request.META.get("REMOTE_ADDR", "unknown")
            limit = int(getattr(settings, "SAGE_THROTTLE_ANON_PER_MIN", 60))

        wait = limiter.check(identity, limit)
        if wait is not None:
            return envelope_json(
                status=429,
                code="rate_limited",
                message="Too many requests. Slow down and retry.",
                request_id=request_id,
                headers={"Retry-After": str(max(1, math.ceil(wait)))},
            )

        if getattr(settings, "SAGE_API_KEYS", []) and key is None:
            return envelope_json(
                status=401,
                code="unauthorized",
                message="A valid bearer API key is required.",
                request_id=request_id,
                headers={"WWW-Authenticate": "Bearer"},
            )
        return self.get_response(request)

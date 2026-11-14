"""Error envelope for every non-200 response: {"error": {code, message, request_id, details}}."""

from __future__ import annotations

import logging
import math
import re
import uuid
from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response

REQUEST_ID_HEADER = "X-Request-ID"
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def resolve_request_id(supplied: str | None) -> str:
    """Echo a well-formed caller-supplied id, otherwise generate one."""
    if supplied and _SAFE_REQUEST_ID.match(supplied):
        return supplied
    return str(uuid.uuid4())


def error_response(
    *,
    status: int,
    code: str,
    message: str,
    request_id: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> Response:
    response = Response(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
                "details": details if details is not None else {},
            }
        },
        status=status,
    )
    response[REQUEST_ID_HEADER] = request_id
    for name, value in (headers or {}).items():
        response[name] = value
    return response


# --------------------------------------------------------------------------- shared handlers

log = logging.getLogger("sage.api")


def envelope_json(
    *,
    status: int,
    code: str,
    message: str,
    request_id: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JsonResponse:
    """The same envelope as `error_response`, for code that runs outside DRF (middleware)."""
    response = JsonResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
                "details": details if details is not None else {},
            }
        },
        status=status,
    )
    response[REQUEST_ID_HEADER] = request_id
    for name, value in (headers or {}).items():
        response[name] = value
    return response


def request_id_for(request: HttpRequest) -> str:
    return resolve_request_id(request.headers.get(REQUEST_ID_HEADER))


_EXCEPTION_CODES: dict[type[Exception], tuple[int, str]] = {
    exceptions.NotAuthenticated: (401, "unauthorized"),
    exceptions.AuthenticationFailed: (401, "unauthorized"),
    exceptions.PermissionDenied: (403, "forbidden"),
    exceptions.NotFound: (404, "not_found"),
    exceptions.MethodNotAllowed: (405, "method_not_allowed"),
    exceptions.ParseError: (400, "invalid_json"),
    exceptions.UnsupportedMediaType: (415, "unsupported_media_type"),
    exceptions.Throttled: (429, "rate_limited"),
    exceptions.ValidationError: (400, "validation_error"),
}


def drf_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Render DRF's own exceptions in the envelope. Anything else becomes a plain 500."""
    if not isinstance(exc, (exceptions.APIException, Http404, PermissionDenied)):
        return None
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()
    status_code, code = _EXCEPTION_CODES.get(
        type(exc),
        (exc.status_code, str(exc.default_code)),
    )
    headers: dict[str, str] = {}
    wait = getattr(exc, "wait", None)
    if isinstance(exc, exceptions.Throttled) and wait is not None:
        headers["Retry-After"] = str(max(1, math.ceil(wait)))
    if isinstance(exc, exceptions.MethodNotAllowed):
        view = context.get("view")
        allowed = getattr(view, "allowed_methods", None)
        if allowed:
            headers["Allow"] = ", ".join(sorted(allowed))
    if isinstance(exc, exceptions.ValidationError):
        message, details = "The request is invalid.", exc.detail
    elif isinstance(exc, exceptions.ParseError):
        message, details = "The request body is not valid JSON.", {}
    else:
        message, details = str(exc.detail), {}
    request = context.get("request")
    return error_response(
        status=status_code,
        code=code,
        message=message,
        request_id=resolve_request_id(
            request.headers.get(REQUEST_ID_HEADER) if request is not None else None
        ),
        details=details,
        headers=headers,
    )


def not_found_handler(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return envelope_json(
        status=404,
        code="not_found",
        message="No such resource.",
        request_id=request_id_for(request),
    )


def server_error_handler(request: HttpRequest) -> JsonResponse:
    """Generic 500: no stack trace and no exception text. Details go to the log by request id."""
    request_id = request_id_for(request)
    log.error("unhandled error request_id=%s path=%s", request_id, request.path, exc_info=True)
    return envelope_json(
        status=500,
        code="internal_error",
        message="Something went wrong. Quote the request id when reporting this.",
        request_id=request_id,
    )

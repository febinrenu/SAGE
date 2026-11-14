"""Error envelope for every non-200 response: {"error": {code, message, request_id, details}}."""

from __future__ import annotations

import re
import uuid
from typing import Any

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

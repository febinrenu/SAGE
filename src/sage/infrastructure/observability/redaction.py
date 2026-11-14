"""Scrub secrets and personal data from anything that is about to be logged.

Rules favour privacy over precision: every run of 13 to 19 digits (with optional spaces or
dashes) is treated as a possible card number and removed, whether or not it passes a Luhn
check. A few over-redacted identifiers in a log are cheaper than one leaked card number.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

CARD = re.compile(r"(?<![\w-])(?:\d[ -]?){13,19}(?![\w-])")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{8,}")
KEY_LIKE = re.compile(r"\b(?:gsk|sk|pk|rk|AIza)[-_][A-Za-z0-9_-]{16,}")
SECRET_FIELD = re.compile(r"(?i)(authorization|api[-_]?key|secret|password|token)")

CARD_MASK = "[card]"
EMAIL_MASK = "[email]"
KEY_MASK = "[secret]"


def redact_text(text: str) -> str:
    text = BEARER.sub(rf"\1 {KEY_MASK}", text)
    text = KEY_LIKE.sub(KEY_MASK, text)
    text = EMAIL.sub(EMAIL_MASK, text)
    return CARD.sub(CARD_MASK, text)


def redact_value(value: Any, *, field: str | None = None) -> Any:
    """Redact strings anywhere inside nested mappings, lists and tuples.

    Values stored under a secret-looking field name (``api_key``, ``authorization`` ...)
    are masked outright.
    """
    if field is not None and SECRET_FIELD.search(field):
        return KEY_MASK
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, Mapping):
        return {str(k): redact_value(v, field=str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        return [redact_value(v) for v in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    # Anything else (a request, a socket, a model instance) has a repr that can carry a query
    # string, headers or bodies. Show only its type.
    return f"<{type(value).__name__}>"

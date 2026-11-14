"""Pure date parsing. Strict by design: anything that is not a real calendar date is None."""

from __future__ import annotations

import re
from datetime import date

ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

MONTHS = {
    name: number
    for number, name in enumerate(
        (
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ),
        start=1,
    )
}

TEXT_DATE = re.compile(
    r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b",
    re.IGNORECASE,
)


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_iso_date(value: str) -> date | None:
    """Parse exactly YYYY-MM-DD (surrounding whitespace allowed)."""
    match = ISO_DATE.fullmatch(value.strip())
    if match is None:
        return None
    return _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))


def parse_text_date(day: str, month_name: str, year: str) -> date | None:
    month = MONTHS.get(month_name.lower())
    if month is None:
        return None
    return _safe_date(int(year), month, int(day))

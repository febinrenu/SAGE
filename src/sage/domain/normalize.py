"""Value normalisation: typed values from free text, and equivalence between values.

Two statements describe the same value when their normalised forms match, whatever the
formatting: "1,000 requests per minute" and "1000 requests/min" are the same number, and
"24 hours" equals "1 day". These are properties of numbers and units in general.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from sage.domain.claims import Value, ValueKind

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_CURRENCY = r"[€$£]"
_NUMBER_RE = re.compile(_NUMBER)
_PERCENT_RE = re.compile(rf"({_NUMBER})\s*%")
_MONEY_RE = re.compile(rf"({_CURRENCY})\s?({_NUMBER})|({_NUMBER})\s?(€|\$|£|EUR|USD|GBP)\b")
_DASHES = "-" + chr(0x2013) + chr(0x2014)  # hyphen, en dash, em dash
_RANGE_RE = re.compile(rf"({_NUMBER})\s*(?:[{_DASHES}]|to)\s*({_NUMBER})")
_DURATION_UNITS = r"business days?|days?|hours?|minutes?|mins?|seconds?|secs?|weeks?|months?|years?"
_DURATION_RE = re.compile(rf"({_NUMBER})\s*({_DURATION_UNITS})\b", re.IGNORECASE)
_TRUE = {"yes", "true", "supported", "available", "included", "enabled", "mandatory", "required"}
_FALSE = {"no", "false", "unsupported", "unavailable", "not available", "not included", "optional"}

# Everything is converted to hours so that "24 hours" and "1 day" compare equal. A business day
# is a different unit from a calendar day and is kept apart.
_HOURS = {
    "second": 1 / 3600,
    "minute": 1 / 60,
    "hour": 1,
    "day": 24,
    "week": 168,
    "month": 720,
    "year": 8760,
}
_CURRENCY_CODES = {"€": "EUR", "$": "USD", "£": "GBP", "EUR": "EUR", "USD": "USD", "GBP": "GBP"}


def _dec(text: str) -> Decimal:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:  # pragma: no cover - the regexes only pass numeric text
        return Decimal(0)


def _unit_stem(word: str) -> str:
    word = word.lower().rstrip(".")
    for suffix, stem in (
        ("mins", "minute"),
        ("min", "minute"),
        ("secs", "second"),
        ("sec", "second"),
    ):
        if word == suffix:
            return stem
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def _clean_unit(text: str) -> str:
    words = re.findall(r"[a-z]+", text.lower())
    drop = {"per", "a", "an", "of", "the", "up", "to", "at", "most", "least", "about"}
    return " ".join(_unit_stem(w) for w in words if w not in drop)


def normalize_value(text: str) -> Value:
    """Parse a value string into a typed `Value`. Never raises; unknown shapes become TEXT."""
    raw = " ".join(text.split())
    lowered = raw.lower().strip(" .")

    if _ISO_DATE.fullmatch(lowered):  # a calendar date is not a numeric range
        return Value(ValueKind.TEXT, lowered)

    if lowered in _TRUE:
        return Value(ValueKind.BOOLEAN, lowered, boolean=True)
    if lowered in _FALSE:
        return Value(ValueKind.BOOLEAN, lowered, boolean=False)

    percents = _PERCENT_RE.findall(raw)
    money = _MONEY_RE.findall(raw)
    all_numbers = _NUMBER_RE.findall(raw)

    # A compound value (for example "1.9% + 0.20 EUR") is compared by all of its numbers.
    if len(percents) + len(money) > 1 or (percents and money):
        return Value(ValueKind.TEXT, lowered)
    if percents:
        return Value(ValueKind.PERCENT, lowered, number=_dec(percents[0]), unit="percent")
    if money:
        symbol, amount, amount2, code = money[0]
        figure = amount or amount2
        currency = _CURRENCY_CODES.get(symbol or code)
        return Value(ValueKind.MONEY, lowered, number=_dec(figure), currency=currency)

    duration = _DURATION_RE.search(raw)
    range_match = _RANGE_RE.search(raw)
    if range_match:
        low, high = _dec(range_match.group(1)), _dec(range_match.group(2))
        unit = duration.group(2) if duration else raw[range_match.end() :]
        return Value(
            ValueKind.RANGE,
            lowered,
            low=min(low, high),
            high=max(low, high),
            unit=_clean_unit(unit),
        )
    if duration and len(all_numbers) == 1:
        amount = _dec(duration.group(1))
        stem = _unit_stem(duration.group(2).lower().replace("business day", "business_day"))
        if stem.startswith("business"):
            return Value(ValueKind.DURATION, lowered, number=amount, unit="business_day")
        hours = amount * Decimal(str(_HOURS.get(stem, 1)))
        return Value(ValueKind.DURATION, lowered, number=hours.normalize(), unit="hour")
    if len(all_numbers) == 1:
        number = all_numbers[0]
        rest = raw.replace(number, " ", 1)
        return Value(ValueKind.NUMBER, lowered, number=_dec(number), unit=_clean_unit(rest))
    return Value(ValueKind.TEXT, lowered)


def _numbers_of(value: Value) -> tuple[Decimal, ...]:
    return tuple(sorted(_dec(n) for n in _NUMBER_RE.findall(value.text)))


def values_equivalent(a: Value, b: Value) -> bool:
    """True when two values state the same thing, ignoring formatting and unit spelling."""
    if a.kind is ValueKind.BOOLEAN or b.kind is ValueKind.BOOLEAN:
        return a.kind is b.kind and a.boolean == b.boolean
    if a.kind is ValueKind.RANGE and b.kind is ValueKind.RANGE:
        return (a.low, a.high) == (b.low, b.high)
    if a.kind in {ValueKind.MONEY, ValueKind.PERCENT, ValueKind.DURATION} and a.kind is b.kind:
        return a.number == b.number and a.currency == b.currency and a.unit == b.unit
    if a.kind in {ValueKind.NUMBER, ValueKind.DURATION} and b.kind in {
        ValueKind.NUMBER,
        ValueKind.DURATION,
    }:
        return a.number == b.number
    numbers_a, numbers_b = _numbers_of(a), _numbers_of(b)
    if numbers_a or numbers_b:
        return numbers_a == numbers_b
    return a.text == b.text


def _fmt(number: Decimal | None) -> str:
    """Canonical text for a number: 1.50 and 1.5 and 1.500 all render as 1.5."""
    return "" if number is None else format(number.normalize(), "f")


def value_signature(value: Value) -> str:
    """A stable string such that equivalent values share a signature (used for grouping)."""
    if value.kind is ValueKind.BOOLEAN:
        return f"bool:{value.boolean}"
    if value.kind is ValueKind.RANGE:
        return f"range:{_fmt(value.low)}-{_fmt(value.high)}"
    if value.kind in {ValueKind.MONEY, ValueKind.PERCENT}:
        return f"{value.kind.value}:{_fmt(value.number)}:{value.currency or ''}:{value.unit or ''}"
    if value.kind in {ValueKind.NUMBER, ValueKind.DURATION}:
        return f"num:{_fmt(value.number)}"
    numbers = _numbers_of(value)
    return "nums:" + ",".join(_fmt(n) for n in numbers) if numbers else f"text:{value.text}"


def value_to_dict(value: Value) -> dict[str, object]:
    """JSON-safe form of a value. Numbers are strings so no precision is lost."""
    return {
        "kind": value.kind.value,
        "text": value.text,
        "number": None if value.number is None else str(value.number),
        "low": None if value.low is None else str(value.low),
        "high": None if value.high is None else str(value.high),
        "unit": value.unit,
        "currency": value.currency,
        "boolean": value.boolean,
    }


def value_from_dict(data: dict[str, object]) -> Value:
    def number(key: str) -> Decimal | None:
        raw = data.get(key)
        return None if raw is None else Decimal(str(raw))

    unit, currency, boolean = data.get("unit"), data.get("currency"), data.get("boolean")
    return Value(
        kind=ValueKind(str(data["kind"])),
        text=str(data["text"]),
        number=number("number"),
        low=number("low"),
        high=number("high"),
        unit=None if unit is None else str(unit),
        currency=None if currency is None else str(currency),
        boolean=None if boolean is None else bool(boolean),
    )

"""Value normalisation and equivalence."""

from __future__ import annotations

from decimal import Decimal

import pytest

from sage.domain.claims import ValueKind
from sage.domain.normalize import normalize_value, value_signature, values_equivalent


@pytest.mark.parametrize(
    ("text", "kind", "number"),
    [
        ("1.5%", ValueKind.PERCENT, Decimal("1.5")),
        ("€15", ValueKind.MONEY, Decimal("15")),
        ("€25,000", ValueKind.MONEY, Decimal("25000")),
        ("0.50 EUR", ValueKind.MONEY, Decimal("0.50")),
        ("1,000 requests per minute", ValueKind.NUMBER, Decimal("1000")),
        ("30 days", ValueKind.DURATION, Decimal("720")),
        ("24 hours", ValueKind.DURATION, Decimal("24")),
        ("10 MB", ValueKind.NUMBER, Decimal("10")),
    ],
)
def test_single_quantities_are_typed(text: str, kind: ValueKind, number: Decimal) -> None:
    value = normalize_value(text)
    assert value.kind is kind
    assert value.number == number


def test_currency_is_recorded() -> None:
    assert normalize_value("€299").currency == "EUR"
    assert normalize_value("49 USD").currency == "USD"


def test_ranges_are_ordered() -> None:
    value = normalize_value("2–5 business days")
    assert (value.kind, value.low, value.high) == (ValueKind.RANGE, Decimal(2), Decimal(5))
    assert normalize_value("5 to 2 days").low == Decimal(2)


def test_business_days_are_not_calendar_days() -> None:
    business = normalize_value("2 business days")
    calendar = normalize_value("2 days")
    assert business.unit == "business_day"
    assert not values_equivalent(business, calendar)


def test_booleans() -> None:
    assert normalize_value("Yes").boolean is True
    assert normalize_value("not available").boolean is False
    assert normalize_value("optional").boolean is False


def test_compound_and_free_text_values_fall_back_to_text() -> None:
    assert normalize_value("1.9% + €0.20").kind is ValueKind.TEXT
    assert normalize_value("agreed in the contract").kind is ValueKind.TEXT


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("1,000 requests per minute", "1000 requests/min"),
        ("24 hours", "1 day"),
        ("1.5%", "1.50 %"),
        ("€15", "15 EUR"),
        ("2–5 business days", "2 to 5 business days"),
        ("1.9% + €0.20", "€0.20 + 1.9%"),
        ("Yes", "supported"),
    ],
)
def test_equivalent_values_match_whatever_the_formatting(a: str, b: str) -> None:
    assert values_equivalent(normalize_value(a), normalize_value(b))
    assert value_signature(normalize_value(a)) == value_signature(normalize_value(b))


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("500 requests per minute", "1,000 requests per minute"),
        ("1%", "1.5%"),
        ("€15", "$15"),
        ("1–3 days", "2–5 days"),
        ("10 days", "7 days"),
        ("Yes", "No"),
        ("1.9% + €0.20", "2.2% + €0.25"),
    ],
)
def test_different_values_do_not_match(a: str, b: str) -> None:
    assert not values_equivalent(normalize_value(a), normalize_value(b))
    assert value_signature(normalize_value(a)) != value_signature(normalize_value(b))


def test_normalisation_never_raises_on_odd_input() -> None:
    for text in ("", "   ", "%%%", "€", "1,2,3", "n/a", "x" * 5000):
        assert normalize_value(text).text == " ".join(text.split()).lower().strip(" .")


def test_an_iso_date_is_text_not_a_numeric_range() -> None:
    value = normalize_value("2025-05-19")
    assert value.kind is ValueKind.TEXT
    assert value.low is None
    assert not values_equivalent(value, normalize_value("2025-05-20"))

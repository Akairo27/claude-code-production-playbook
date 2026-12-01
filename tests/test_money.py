import pytest

from ledger.money import (
    InvalidAmountError,
    NegativeAmountError,
    add_percentage,
    format_amount,
    parse_amount,
    percentage_of,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("12", 1200),
        ("12.5", 1250),
        ("12.50", 1250),
        ("0.1", 10),
        ("0.07", 7),
        (" 3.40 ", 340),
    ],
)
def test_parse_amount_is_exact(text: str, expected: int) -> None:
    assert parse_amount(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "1.234", "-5", "1,000", ".5", "5.", "١٢"])
def test_parse_amount_rejects_invalid_text(text: str) -> None:
    with pytest.raises(InvalidAmountError):
        parse_amount(text)


@pytest.mark.parametrize(
    ("minor_units", "expected"),
    [(0, "0.00"), (7, "0.07"), (1250, "12.50"), (100_000, "1000.00")],
)
def test_format_amount(minor_units: int, expected: str) -> None:
    assert format_amount(minor_units) == expected


def test_format_and_parse_round_trip() -> None:
    for minor_units in range(0, 10_000, 37):
        assert parse_amount(format_amount(minor_units)) == minor_units


def test_format_amount_rejects_negative() -> None:
    with pytest.raises(NegativeAmountError):
        format_amount(-1)


@pytest.mark.parametrize(
    ("minor_units", "rate", "expected"),
    [
        (10_000, 1500, 1500),  # 15% of 100.00
        (1, 5000, 1),  # exactly half a unit rounds up, unlike round()
        (3, 5000, 2),  # 1.5 -> 2
        (1, 4999, 0),  # just under half rounds down
        (0, 1500, 0),
        (12_345, 0, 0),
    ],
)
def test_percentage_of_rounds_half_up(minor_units: int, rate: int, expected: int) -> None:
    assert percentage_of(minor_units, rate) == expected


def test_add_percentage() -> None:
    assert add_percentage(10_000, 1500) == 11_500


@pytest.mark.parametrize(("minor_units", "rate"), [(-1, 1500), (100, -1)])
def test_percentage_rejects_negative_inputs(minor_units: int, rate: int) -> None:
    with pytest.raises(NegativeAmountError):
        percentage_of(minor_units, rate)

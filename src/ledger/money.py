"""Integer money helpers: every amount is an ``int`` in the smallest unit.

Rule 5 in CLAUDE.md, made concrete. ``1250`` means 12.50 in a two-decimal
currency. Floats never enter: parsing goes from text straight to integers,
and percentage maths uses basis points with integer division, so rounding is
explicit and identical on every machine.
"""

from __future__ import annotations

import re

MINOR_UNITS_PER_MAJOR = 100
BASIS_POINTS_PER_WHOLE = 10_000

# ASCII only: without the flag, \d also matches Arabic-Indic and other Unicode
# digits, which int() would then silently accept. Normalising those belongs at
# the input boundary, explicitly, not as a side effect of parsing.
_AMOUNT_PATTERN = re.compile(r"(?P<major>\d+)(?:\.(?P<minor>\d{1,2}))?", re.ASCII)


class InvalidAmountError(ValueError):
    """Raised when text is not a non-negative amount with at most 2 decimals."""


class NegativeAmountError(ValueError):
    """Raised when a money operation receives a negative input."""


def parse_amount(text: str) -> int:
    """Convert a decimal string such as ``"12.5"`` to minor units (``1250``).

    Parsing never passes through ``float``: ``"0.1"`` is exactly ``10``.

    Raises:
        InvalidAmountError: if the text is not ``digits[.d[d]]``.
    """
    match = _AMOUNT_PATTERN.fullmatch(text.strip())
    if match is None:
        raise InvalidAmountError(f"not a valid amount: {text!r}")
    major = int(match["major"])
    minor_text = (match["minor"] or "").ljust(2, "0")
    return major * MINOR_UNITS_PER_MAJOR + int(minor_text)


def format_amount(minor_units: int) -> str:
    """Render minor units as a two-decimal string: ``1250`` -> ``"12.50"``.

    Raises:
        NegativeAmountError: if ``minor_units`` is negative.
    """
    _require_non_negative(minor_units)
    major, minor = divmod(minor_units, MINOR_UNITS_PER_MAJOR)
    return f"{major}.{minor:02d}"


def percentage_of(minor_units: int, rate_basis_points: int) -> int:
    """Return ``rate`` of an amount, rounded half-up to the nearest minor unit.

    ``rate_basis_points`` is in hundredths of a percent: 15% is ``1500``.
    Half-up is chosen explicitly because tax authorities commonly require it;
    Python's ``round`` is banker's rounding and would differ on exact halves.

    Raises:
        NegativeAmountError: if either input is negative.
    """
    _require_non_negative(minor_units)
    _require_non_negative(rate_basis_points)
    numerator = minor_units * rate_basis_points
    return (numerator + BASIS_POINTS_PER_WHOLE // 2) // BASIS_POINTS_PER_WHOLE


def add_percentage(minor_units: int, rate_basis_points: int) -> int:
    """Return the amount plus ``rate`` of it, e.g. a price including tax.

    Raises:
        NegativeAmountError: if either input is negative.
    """
    return minor_units + percentage_of(minor_units, rate_basis_points)


def _require_non_negative(value: int) -> None:
    if value < 0:
        raise NegativeAmountError(f"negative value not allowed: {value}")

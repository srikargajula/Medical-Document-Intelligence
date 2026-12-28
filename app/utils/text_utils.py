"""Text cleaning, date normalization, and numeric parsing helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

# Supported explicit date formats (ordered from most unambiguous to locale-dependent)
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y.%m.%d",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
    "%m/%d/%Y",
    "%m-%d-%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
)

_WHITESPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_CURRENCY_CLEAN_RE = re.compile(r"[$,\s]")
_NUMBER_PREFIX_RE = re.compile(r"^\s*([<>≤≥]?\s*-?\d+(?:,\d{3})*(?:\.\d+)?)")


def normalize_text(text: str) -> str:
    """Normalize line endings and excessive whitespace while preserving line breaks."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    normalized = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", normalized).strip()


def clean_field_value(value: str | None) -> str | None:
    """Clean a single extracted field value; return None if effectively empty."""
    if value is None:
        return None
    cleaned = _WHITESPACE_RE.sub(" ", value).strip().strip("|").strip()
    if not cleaned or cleaned.lower() in {"n/a", "na", "none", "null", "unknown", "-", "--", "tbd"}:
        return None
    return cleaned


def parse_date_string(value: str | None) -> tuple[str | None, bool, str | None]:
    """Attempt to normalize a date string to ISO ``YYYY-MM-DD``.

    Returns ``(normalized_or_raw, is_valid, error_message)``.
    """
    cleaned = clean_field_value(value)
    if cleaned is None:
        return None, False, None

    # Strip trailing time component if present (e.g., "2026-10-15 10:30 AM")
    candidate = re.split(r"\s+(?:\d{1,2}:\d{2}|at\s+)", cleaned, maxsplit=1)[0].strip()
    # Normalize ordinal suffixes like "15th" -> "15"
    candidate = re.sub(r"\b(\d{1,2})(st|nd|rd|th)\b", r"\1", candidate, flags=re.IGNORECASE)

    # Check unambiguous ISO-like date first
    iso_match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", candidate)
    if iso_match:
        year, month, day = map(int, iso_match.groups())
        try:
            parsed = date(year, month, day)
            return parsed.isoformat(), True, None
        except ValueError as exc:
            return cleaned, False, f"Invalid calendar date '{cleaned}': {exc}"

    # Check numeric slash/dash dates carefully so impossible months/days fail clearly
    slash_match = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", candidate)
    if slash_match:
        first, second, year = map(int, slash_match.groups())
        # Prefer MM/DD/YYYY when valid, fallback to DD/MM/YYYY when first > 12
        attempts = [(year, first, second)]
        if first > 12 and second <= 12:
            attempts = [(year, second, first)]
        elif first <= 12 and second <= 12:
            attempts = [(year, first, second), (year, second, first)]
        for y, m, d in attempts:
            try:
                return date(y, m, d).isoformat(), True, None
            except ValueError:
                continue
        return cleaned, False, f"Invalid calendar date '{cleaned}'."

    for fmt in _DATE_FORMATS:
        try:
            parsed_dt = datetime.strptime(candidate, fmt).date()
            return parsed_dt.isoformat(), True, None
        except ValueError:
            continue

    return cleaned, False, f"Unrecognized date format '{cleaned}'."


def parse_numeric_value(value: Any) -> tuple[float | None, bool, str | None]:
    """Parse a numeric value (supports currency signs and thousands commas).

    Returns ``(float_or_none, is_valid, error_message)``.
    """
    if value is None:
        return None, False, None
    if isinstance(value, bool):
        return None, False, f"Boolean value '{value}' is not a valid number."
    if isinstance(value, (int, float)):
        return float(value), True, None

    cleaned = clean_field_value(str(value))
    if cleaned is None:
        return None, False, None

    # Strip currency symbols, commas, and spaces for direct float conversion
    direct = _CURRENCY_CLEAN_RE.sub("", cleaned)
    try:
        return float(direct), True, None
    except ValueError:
        pass

    # If a pure number is embedded before units (e.g., "13.5 g/dL"), extract leading number
    match = _NUMBER_PREFIX_RE.match(cleaned)
    if match:
        token = match.group(1)
        token_clean = re.sub(r"[<>≤≥,\s]", "", token)
        try:
            return float(token_clean), True, None
        except ValueError:
            pass

    return None, False, f"Value '{cleaned}' is not a valid numeric value."


def normalize_phone(value: str | None) -> str | None:
    """Lightly normalize phone number spacing while keeping original readable format."""
    cleaned = clean_field_value(value)
    if not cleaned:
        return None
    # Remove leading label artifacts
    cleaned = re.sub(r"^(tel|phone|ph|cell)[:.\s-]+", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned or None

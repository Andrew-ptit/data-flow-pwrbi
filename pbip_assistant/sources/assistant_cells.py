"""Shared cell primitives for the derived understand-data views (feature 007, T702).

Pure module: no I/O, no AI, no network. It never mutates its inputs and never
takes part in any hash. The recognition rules are those of the 006 data-profile
contract §2–§3; `assistant_data_profile`, `assistant_data_rules` and
`assistant_cleaning_receipt` import them from here instead of keeping copies.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re


MAX_TEXT_CHARS = 80

NUMBER_RE = re.compile(r"^[+-]?\d+(\.\d+)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$")
DATE_TEXT_RE = re.compile(r"^\d{1,2}[/.-]\d{1,2}[/.-]\d{4}([ T]\d{1,2}:\d{2}(:\d{2})?)?$")
_DATE_TEXT_PARTS = re.compile(
    r"^(\d{1,2})([/.-])(\d{1,2})\2(\d{4})(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$")
DATE_SEPARATORS = ("/", "-", ".")


def date_text_parts(value: str) -> tuple[str, int, int] | None:
    """`(separator, first, second)` for one non-ISO date text cell (009A NQ-T02).

    The two separators must be the same and the last part must be a four-digit
    year; an optional clock may follow. ISO cells never pass through this.
    """
    match = _DATE_TEXT_PARTS.fullmatch(value)
    if match is None:
        return None
    return match.group(2), int(match.group(1)), int(match.group(3))


def _date_order(day_first: int, month_first: int) -> str:
    if day_first and month_first:
        return "conflict"
    if day_first:
        return "DMY"
    if month_first:
        return "MDY"
    return "unknown"


def date_evidence(values, iso_kinds=("date", "datetime")) -> dict:
    """Counts-only date evidence over measured cells (009A NQ-FR01, NQ-R01).

    `iso_kinds` selects which recognized kinds count as ISO proof: both for a
    text column, only the column kind for `DQ_MIXED_TYPE`.
    """
    iso = 0
    counts = {separator: {"dayFirst": 0, "monthFirst": 0, "ambiguous": 0}
              for separator in DATE_SEPARATORS}
    for value in values:
        if not isinstance(value, str) or not value:
            continue
        if cell_kind(value) in iso_kinds:
            iso += 1
            continue
        parts = date_text_parts(value)
        if parts is None:
            continue
        separator, first, second = parts
        if not 0 < first <= 31 or not 0 < second <= 31:
            continue
        if first > 12 and second <= 12:
            counts[separator]["dayFirst"] += 1
        elif first <= 12 and second > 12:
            counts[separator]["monthFirst"] += 1
        elif first <= 12 and second <= 12:
            counts[separator]["ambiguous"] += 1
    shapes = [{"separator": separator, **counts[separator],
               "order": _date_order(counts[separator]["dayFirst"], counts[separator]["monthFirst"])}
              for separator in DATE_SEPARATORS
              if any(counts[separator].values())]
    return {"iso": iso, "shapes": shapes}


CURRENCY_PREFIXES = "₦$€£¥₫"
CURRENCY_SUFFIXES = ("VND", "₫", "đ")
_COMMA_GROUPS = re.compile(r"\d{1,3}(?:,\d{3})+")
_DOT_GROUPS = re.compile(r"\d{1,3}(?:\.\d{3})+")


def _number_text_core(value: str) -> tuple[str, int] | None:
    """`(digits with separators, sign)` after one closed currency marker (009A NQ-FR04)."""
    if not isinstance(value, str):
        return None
    text, sign = value.strip(), 1
    if text[:1] in ("+", "-"):
        sign = -1 if text[0] == "-" else 1
        text = text[1:]
    prefix = next((mark for mark in CURRENCY_PREFIXES if text.startswith(mark)), None)
    if prefix is not None:
        text = text[len(prefix):]
        if text[:1] in ("+", "-"):
            sign = -1 if text[0] == "-" else 1
            text = text[1:]
    suffix = next((mark for mark in CURRENCY_SUFFIXES if text.endswith(mark)), None)
    if suffix is not None:
        text = text[:-len(suffix)]
        if text.endswith(" "):
            text = text[:-1]
        if text[-1:] in ("+", "-"):
            sign = -1 if text[-1] == "-" else 1
            text = text[:-1]
    if not text or text[0] not in "0123456789" or text[-1] not in "0123456789":
        return None
    if any(character not in "0123456789,." for character in text):
        return None
    return text, sign


def number_text_kind(value: str) -> str | None:
    """`proofA` / `proofB` / `ambiguous` / `neutral` for one number-as-text cell."""
    parsed = _number_text_core(value)
    if parsed is None:
        return None
    core, _ = parsed
    dots, commas = core.count("."), core.count(",")
    if dots and commas:
        if core.rfind(".") > core.rfind(","):
            return "proofA" if _COMMA_GROUPS.fullmatch(core[:core.rfind(".")]) else None
        return "proofB" if _DOT_GROUPS.fullmatch(core[:core.rfind(",")]) else None
    if commas >= 2:
        return "proofA" if _COMMA_GROUPS.fullmatch(core) else None
    if dots >= 2:
        return "proofB" if _DOT_GROUPS.fullmatch(core) else None
    if dots == 1 or commas == 1:
        separator = "." if dots else ","
        before, _, after = core.partition(separator)
        if len(after) != 3:
            return "proofA" if separator == "." else "proofB"
        return "ambiguous" if 1 <= len(before) <= 3 else None
    return "neutral"


def number_evidence(values) -> dict:
    """Counts-only style evidence for `DQ_NUMBER_AS_TEXT` (009A NQ-FR03)."""
    counts = {"proofA": 0, "proofB": 0, "ambiguous": 0, "neutral": 0}
    for value in values:
        kind = number_text_kind(value)
        if kind is not None:
            counts[kind] += 1
    if counts["proofA"] and counts["proofB"]:
        style = "conflict"
    elif counts["proofA"]:
        style = "A"
    elif counts["proofB"]:
        style = "B"
    else:
        style = "unknown"
    return {**counts, "style": style}


def number_from_text(value: str, style: str) -> Decimal | None:
    """Convert one matched cell with the column's proven style (009A NQ-D05)."""
    if style not in ("A", "B"):
        return None
    kind = number_text_kind(value)
    if kind is None or (style == "A" and kind == "proofB") or (style == "B" and kind == "proofA"):
        return None
    core, sign = _number_text_core(value)
    normalized = core.replace(",", "") if style == "A" else core.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(normalized)
    except InvalidOperation:
        return None
    return amount if sign > 0 else -amount


def cell_kind(value: str) -> str:
    """`number` / `date` / `datetime` / `text` for one trimmed cell (006 contract §2)."""
    if not value:
        return "empty"
    if NUMBER_RE.fullmatch(value):
        return "number"
    if DATE_RE.fullmatch(value):
        try:
            date.fromisoformat(value)
        except ValueError:
            return "text"
        return "date"
    if DATETIME_RE.fullmatch(value):
        try:
            datetime.fromisoformat(value.replace(" ", "T", 1))
        except ValueError:
            return "text"
        return "datetime"
    return "text"


def is_code_name(name: str) -> bool:
    """Column names that end in `id`, `code` or `no` after cleanup (006 contract §3)."""
    normalized = "".join(character for character in name.lower() if character.isalnum())
    return normalized.endswith(("id", "code", "no"))


def example(index: int, value: str | None) -> dict:
    return {"row": index + 1, "value": value[:MAX_TEXT_CHARS] if isinstance(value, str) else None}

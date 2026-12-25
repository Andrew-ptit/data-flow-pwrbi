"""Deterministic repair candidates over raw, zero-based Excel body rows."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import date, datetime
from math import isfinite
import re

from .assistant_cells import (
    DATE_RE, DATETIME_RE, cell_kind, date_evidence, number_evidence, number_from_text,
    number_text_kind)


Cell = str | int | float | bool | None

_DATE_PATTERNS = {
    "yyyy-MM-dd": r"(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})",
    "dd/MM/yyyy": r"(?P<day>[0-9]{1,2})/(?P<month>[0-9]{1,2})/(?P<year>[0-9]{4})",
    "MM/dd/yyyy": r"(?P<month>[0-9]{1,2})/(?P<day>[0-9]{1,2})/(?P<year>[0-9]{4})",
    "dd-MM-yyyy": r"(?P<day>[0-9]{1,2})-(?P<month>[0-9]{1,2})-(?P<year>[0-9]{4})",
    "MM-dd-yyyy": r"(?P<month>[0-9]{1,2})-(?P<day>[0-9]{1,2})-(?P<year>[0-9]{4})",
}
_TIME_PATTERNS = {
    "": ("", ""),
    "HH:mm": (r"(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2})", " hh:mm"),
    "HH:mm:ss": (r"(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})", " hh:mm:ss"),
}
_DATE_FORMATS = {
    base + separator + clock: (re.compile(day_pattern + separator + time_pattern), "yyyy-mm-dd" + number_format)
    for base, day_pattern in _DATE_PATTERNS.items()
    for clock, (time_pattern, number_format) in _TIME_PATTERNS.items()
    for separator in (("",) if not clock else (" ", "T") if base == "yyyy-MM-dd" else (" ",))
}
SUPPORTED_DATE_FORMATS = tuple(_DATE_FORMATS)
_REVERSE_ORDER = {"dd/MM/yyyy": "MM/dd/yyyy", "MM/dd/yyyy": "dd/MM/yyyy",
                  "dd-MM-yyyy": "MM-dd-yyyy", "MM-dd-yyyy": "dd-MM-yyyy"}

_EPOCHS = {"1900": date(1899, 12, 31), "1904": date(1904, 1, 1)}
_FIRST_SERIAL = {"1900": 1, "1904": 0}
_SERIAL_LIMIT = {"1900": 2958466, "1904": 2957004}
_FORMAT_DECORATION = re.compile(
    r'"[^"]*"|[\\_*].|\[(?:\$[^\]]*|Black|Blue|Cyan|Green|Magenta|Red|White|Yellow|Color[0-9]+)\]',
    re.IGNORECASE,
)
_CALENDAR_FORMAT_TOKENS = re.compile(r"[ymdhs0.,/ :+()\-]+")
_CALENDAR_TOKEN_RUNS = re.compile(r"y+|m+|d+|h+|s+")
_CALENDAR_TOKEN_LIMITS = {"y": 4, "m": 5, "d": 4, "h": 2, "s": 2}
_SLASH_SUFFIXES = ("", " HH:mm", " HH:mm:ss")


_DISPLAY_BASE = {"yyyy-MM-dd": "yyyy-mm-dd", "dd/MM/yyyy": "dd/mm/yyyy", "MM/dd/yyyy": "mm/dd/yyyy",
                 "dd-MM-yyyy": "dd-mm-yyyy", "MM-dd-yyyy": "mm-dd-yyyy"}


def _display_format(date_format: str) -> str:
    """The Excel number format that shows the user's chosen target format."""
    clock = date_format[10:].strip().lstrip("T").replace("HH", "hh")
    return _DISPLAY_BASE[date_format[:10]] + ((" " + clock) if clock else "")


_EFFECTIVE_PATTERNS: dict[str, re.Pattern[str]] = {}


def _effective_pattern(date_format: str) -> re.Pattern[str]:
    """Date-only formats also accept a trailing clock, which is dropped on write."""
    cached = _EFFECTIVE_PATTERNS.get(date_format)
    if cached is not None:
        return cached
    pattern = _DATE_FORMATS[date_format][0]
    if date_format[10:]:
        _EFFECTIVE_PATTERNS[date_format] = pattern
        return pattern
    separator = r"[ T]" if date_format[:10] == "yyyy-MM-dd" else " "
    compiled = re.compile(pattern.pattern + r"(?:" + separator
                          + r"(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2})(?::(?P<second>[0-9]{2}))?)?")
    _EFFECTIVE_PATTERNS[date_format] = compiled
    return compiled


def _parse(value: str, pattern: re.Pattern[str], date_system: str) -> datetime | None:
    match = pattern.fullmatch(value)
    if match is None:
        return None
    try:
        parsed = datetime(**{name: int(part) for name, part in match.groupdict().items()
                             if part is not None})
    except ValueError:
        return None
    return parsed if _in_date_system(parsed, date_system) else None


def _serial(value: datetime, date_system: str) -> int | float:
    days = (value.date() - _EPOCHS[date_system]).days
    if date_system == "1900" and value.date() >= date(1900, 3, 1):
        days += 1  # Excel reserves serial 60 for its fictitious 1900 leap day.
    seconds = value.hour * 3600 + value.minute * 60 + value.second
    return days + seconds / 86400 if seconds else days


def _in_date_system(value: datetime, date_system: str) -> bool:
    """A date the workbook can hold: at or after the epoch and below the serial limit."""
    return (value.date() >= date(int(date_system), 1, 1)
            and _serial(value, date_system) < _SERIAL_LIMIT[date_system])


def _native_date(value: Cell, number_format: str | None, date_system: str) -> bool:
    if (type(value) not in (int, float) or not _FIRST_SERIAL[date_system] <= value < _SERIAL_LIMIT[date_system]
            or (date_system == "1900" and 60 <= value < 61) or not isinstance(number_format, str)
            or len(number_format) > 512):
        return False
    # Match Excel's ordinary sign/zero sections and ignore display-only literals.
    normalized = _FORMAT_DECORATION.sub("", number_format.lower())
    sections = normalized.split(";")
    if len(sections) > 4 or any(marker in normalized for marker in '"[]'):
        return False
    section = sections[2] if value == 0 and len(sections) >= 3 else sections[0]
    tokens = section.replace("am/pm", "").replace("a/p", "")
    if any(len(run) > _CALENDAR_TOKEN_LIMITS[run[0]] for run in _CALENDAR_TOKEN_RUNS.findall(tokens)):
        return False
    return bool(_CALENDAR_FORMAT_TOKENS.fullmatch(tokens) and (
        "y" in tokens or "d" in tokens or ("m" in tokens and "h" not in tokens and "s" not in tokens)
    ))


def _has_reversed_order(value: str, base: str, reverse_base: str, date_system: str) -> bool:
    for suffix in _SLASH_SUFFIXES:
        reverse_pattern = _effective_pattern(reverse_base + suffix)
        if _parse(value, reverse_pattern, date_system) is not None:
            return _parse(value, _effective_pattern(base + suffix), date_system) is None
    return False


def normalize_datetime(
    values: Sequence[Cell], *, date_format: str, date_system: str,
    number_formats: Sequence[str | None] | None = None,
) -> dict:
    """Classify each cell and compute the exact writes for a confirmed date format."""
    if date_format not in _DATE_FORMATS or date_system not in _EPOCHS:
        raise ValueError("A supported date format and Excel date system are required")
    if number_formats is not None and len(number_formats) != len(values):
        raise ValueError("Native number formats must align with the source rows")
    pattern, excel_format = _effective_pattern(date_format), _display_format(date_format)
    base, suffix = date_format[:10], date_format[10:]
    reverse_base = _REVERSE_ORDER.get(base)
    reverse = _effective_pattern(reverse_base + suffix) if reverse_base else None
    parsed_rows = {}
    mixed_order = False
    for row, value in enumerate(values):
        if isinstance(value, str) and value:
            parsed = _parse(value, pattern, date_system)
            reversed_date = _parse(value, reverse, date_system) if reverse else None
            if not suffix:
                parsed = parsed.replace(hour=0, minute=0, second=0) if parsed else parsed
                reversed_date = (reversed_date.replace(hour=0, minute=0, second=0)
                                 if reversed_date else reversed_date)
            parsed_rows[row] = (parsed, reversed_date)
            if (not mixed_order and parsed is None and reverse_base is not None
                    and _has_reversed_order(value, base, reverse_base, date_system)):
                mixed_order = True

    changes, unresolved, unchanged, blanks = [], [], [], []
    for row, value in enumerate(values):
        if value is None or value == "":
            blanks.append(row)
            continue
        if number_formats is not None and _native_date(value, number_formats[row], date_system):
            unchanged.append(row)
            continue
        parsed, reversed_date = parsed_rows.get(row, (None, None))
        if parsed is None or (mixed_order and reversed_date is not None and reversed_date != parsed):
            unresolved.append(row)
        else:
            changes.append({"row": row, "value": _serial(parsed, date_system), "numberFormat": excel_format})
    return {"changes": changes, "unresolvedRows": unresolved, "unchangedRows": unchanged, "blankRows": blanks}


_AUTO_DATE = re.compile(
    r"^(\d{1,2})([/.-])(\d{1,2})\2(\d{4})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?$")


def auto_evidence(values: Sequence[Cell]) -> dict | None:
    """The measured evidence `auto` needs, or `None` (009A NQ-FR06)."""
    evidence = date_evidence(values)
    styles = (1 if evidence["iso"] else 0) + len(evidence["shapes"])
    if styles < 2 or any(shape["order"] not in ("DMY", "MDY") for shape in evidence["shapes"]):
        return None
    return evidence


def normalize_auto(
    values: Sequence[Cell], *, date_system: str,
    number_formats: Sequence[str | None] | None = None,
) -> dict:
    """Read each cell by its own proven separator order; ISO by ISO, clock dropped."""
    if date_system not in _EPOCHS:
        raise ValueError("A supported Excel date system is required")
    if number_formats is not None and len(number_formats) != len(values):
        raise ValueError("Native number formats must align with the source rows")
    evidence = auto_evidence(values)
    orders = {} if evidence is None else {shape["separator"]: shape["order"]
                                         for shape in evidence["shapes"]}
    changes, unresolved, unchanged, blanks = [], [], [], []
    for row, value in enumerate(values):
        if value is None or value == "":
            blanks.append(row)
            continue
        if number_formats is not None and _native_date(value, number_formats[row], date_system):
            unchanged.append(row)
            continue
        parsed = None
        if isinstance(value, str):
            if DATE_RE.fullmatch(value):
                try:
                    parsed = datetime.fromisoformat(value)
                except ValueError:
                    parsed = None
            elif DATETIME_RE.fullmatch(value):
                try:
                    parsed = datetime.fromisoformat(value.replace(" ", "T", 1))
                except ValueError:
                    parsed = None
            else:
                match = _AUTO_DATE.fullmatch(value)
                order = orders.get(match.group(2)) if match else None
                if match is not None and order in ("DMY", "MDY"):
                    first, second, year = (int(match.group(1)), int(match.group(3)),
                                           int(match.group(4)))
                    day, month = (first, second) if order == "DMY" else (second, first)
                    try:
                        parsed = datetime(year, month, day)
                    except ValueError:
                        parsed = None
            if parsed is not None and not _in_date_system(parsed, date_system):
                parsed = None
        if parsed is None:
            unresolved.append(row)
        else:
            changes.append({"row": row,
                            "value": _serial(datetime(parsed.year, parsed.month, parsed.day),
                                             date_system),
                            "numberFormat": "dd/mm/yyyy"})
    return {"changes": changes, "unresolvedRows": unresolved,
            "unchangedRows": unchanged, "blankRows": blanks}


def normalize_number(
    values: Sequence[Cell], *, style: str, kind: str,
    number_formats: Sequence[str | None] | None = None,
) -> dict:
    """Write numbers for the flagged text cells of a proven number style (009A NQ-FR07)."""
    if style not in ("A", "B"):
        raise ValueError("A proven number style is required")
    if kind not in ("number", "text"):
        raise ValueError("A number or text column kind is required")
    if number_formats is not None and len(number_formats) != len(values):
        raise ValueError("Native number formats must align with the source rows")
    changes, unresolved, unchanged, blanks = [], [], [], []
    for row, value in enumerate(values):
        if value is None or value == "":
            blanks.append(row)
            continue
        if type(value) in (int, float):
            unchanged.append(row)
            continue
        if not isinstance(value, str) or type(value) is bool:
            unresolved.append(row)
            continue
        if not value.strip():
            blanks.append(row)
            continue
        if kind == "number" and cell_kind(value) == "number":
            unchanged.append(row)
            continue
        if number_text_kind(value) is None:
            unresolved.append(row)
            continue
        amount = number_from_text(value, style)
        if amount is None:
            unresolved.append(row)
            continue
        changes.append({"row": row,
                        "value": int(amount) if amount == amount.to_integral_value() else float(amount),
                        "numberFormat": "General"})
    return {"changes": changes, "unresolvedRows": unresolved,
            "unchangedRows": unchanged, "blankRows": blanks}


def number_style(values: Sequence[Cell]) -> str:
    """The style a `DQ_NUMBER_AS_TEXT` action can rely on, recomputed at the machine."""
    return number_evidence([value for value in values if isinstance(value, str)])["style"]


def normalize_variants(values: Sequence[Cell], *,
                       number_formats: Sequence[str | None] | None = None) -> dict:
    """Rewrite case/whitespace variants to the most frequent spelling (009A NQ-FR08)."""
    if number_formats is not None and len(number_formats) != len(values):
        raise ValueError("Native number formats must align with the source rows")
    groups = {}
    for row, value in enumerate(values):
        if isinstance(value, str) and value.strip():
            groups.setdefault(" ".join(value.split()).casefold(), []).append((row, value))
    standards = {}
    for key, members in groups.items():
        if len({value for _, value in members}) < 2:
            continue
        forms = Counter(value for _, value in members)
        most_common = min(forms.items(), key=lambda item: (-item[1], item[0]))[0]
        standards[key] = " ".join(most_common.split())
    changes, unresolved, unchanged, blanks = [], [], [], []
    for row, value in enumerate(values):
        if value is None or value == "":
            blanks.append(row)
            continue
        if not isinstance(value, str) or type(value) is bool:
            unchanged.append(row)
            continue
        if not value.strip():
            blanks.append(row)
            continue
        standard = standards.get(" ".join(value.split()).casefold())
        if standard is not None and value != standard:
            changes.append({"row": row, "value": standard, "numberFormat": None})
        else:
            unchanged.append(row)
    return {"changes": changes, "unresolvedRows": unresolved,
            "unchangedRows": unchanged, "blankRows": blanks}


def normalize_date_assumed(
    values: Sequence[Cell], *, order: str, date_system: str,
    number_formats: Sequence[str | None] | None = None,
) -> dict:
    """Read non-ISO dates with the user's order where the cell is ambiguous (PG-FR09)."""
    if order not in ("DMY", "MDY") or date_system not in _EPOCHS:
        raise ValueError("A proven user order and Excel date system are required")
    if number_formats is not None and len(number_formats) != len(values):
        raise ValueError("Native number formats must align with the source rows")
    evidence = date_evidence(values)
    proven = {shape["separator"]: shape["order"] for shape in evidence["shapes"]
              if shape["order"] in ("DMY", "MDY")}
    changes, unresolved, unchanged, blanks = [], [], [], []
    display = "dd/mm/yyyy" if order == "DMY" else "mm/dd/yyyy"
    for row, value in enumerate(values):
        if value is None or value == "":
            blanks.append(row)
            continue
        if number_formats is not None and _native_date(value, number_formats[row], date_system):
            unchanged.append(row)
            continue
        parsed = None
        if isinstance(value, str):
            if DATE_RE.fullmatch(value) or DATETIME_RE.fullmatch(value):
                try:
                    parsed = datetime.fromisoformat(value.replace(" ", "T", 1))
                except ValueError:
                    parsed = None
            else:
                match = _AUTO_DATE.fullmatch(value)
                if match is not None:
                    first, second, year = (int(match.group(1)), int(match.group(3)),
                                           int(match.group(4)))
                    if 0 < first <= 31 and 0 < second <= 31:
                        if first > 12 and second <= 12:
                            day, month = first, second
                        elif first <= 12 and second > 12:
                            day, month = second, first
                        else:
                            chosen = proven.get(match.group(2), order)
                            day, month = ((first, second) if chosen == "DMY"
                                          else (second, first))
                        try:
                            parsed = datetime(year, month, day)
                        except ValueError:
                            parsed = None
        if parsed is None or not _in_date_system(parsed, date_system):
            unresolved.append(row)
        else:
            changes.append({"row": row,
                            "value": _serial(datetime(parsed.year, parsed.month, parsed.day),
                                             date_system),
                            "numberFormat": display})
    return {"changes": changes, "unresolvedRows": unresolved,
            "unchangedRows": unchanged, "blankRows": blanks}


def normalize_number_assumed(
    values: Sequence[Cell], *, style: str,
    number_formats: Sequence[str | None] | None = None,
) -> dict:
    """Convert number-as-text with the user's separator where the column is unproven."""
    return normalize_number(values, style=style, kind="text", number_formats=number_formats)


def date_format_candidates(
    values: Sequence[Cell], *, date_system: str, number_formats: Sequence[str | None] | None = None,
) -> list[dict]:
    """Count the cells each supported format would rewrite, in catalog order."""
    candidates = []
    for date_format in SUPPORTED_DATE_FORMATS:
        result = normalize_datetime(values, date_format=date_format, date_system=date_system,
                                    number_formats=number_formats)
        candidates.append({"format": date_format, "matches": len(result["changes"])})
    if auto_evidence(values) is not None:
        result = normalize_auto(values, date_system=date_system, number_formats=number_formats)
        candidates.append({"format": "auto", "matches": len(result["changes"])})
    return candidates


def _typed_cell(value: Cell) -> tuple[type, Cell]:
    kind = type(value)
    if kind is float and not isfinite(value):
        raise ValueError("The table contains a non-finite number")
    if value is not None and kind not in (str, int, float, bool):
        raise ValueError("The table contains an unsupported cell type")
    # Python's int and float both represent Excel numbers. Booleans and text keep their own type.
    return (int if kind is float else kind, value)


def duplicate_rows(
    rows: Sequence[Sequence[Cell]], key_columns: Sequence[int], *,
    number_formats: Sequence[Sequence[str]] | None = None,
) -> dict:
    """Propose deletion only for groups with identical typed cells and supplied formats."""
    if (not key_columns or any(type(column) is not int or column < 0 for column in key_columns)
            or len(set(key_columns)) != len(key_columns)):
        raise ValueError("Distinct zero-based key columns are required")
    width = len(rows[0]) if rows else None
    if width is not None and max(key_columns) >= width:
        raise ValueError("A key column is outside the table")
    if number_formats is not None and (len(number_formats) != len(rows) or any(
        not isinstance(row, Sequence) or isinstance(row, str) or len(row) != width
        or any(not isinstance(fmt, str) for fmt in row) for row in number_formats
    )):
        raise ValueError("Native number formats must align with the source table")

    groups, missing = {}, []
    for index, row in enumerate(rows):
        if len(row) != width:
            raise ValueError("Every row must contain the same number of cells")
        record = tuple(_typed_cell(value) for value in row)
        key = tuple(record[column] for column in key_columns)
        if any(value is None or (kind is str and not value.strip()) for kind, value in key):
            missing.append(index)
            continue
        groups.setdefault(key, []).append(index)

    deletes, duplicates, conflicts = [], [], []
    def signature(index):
        record = tuple(_typed_cell(value) for value in rows[index])
        formats = tuple(number_formats[index]) if number_formats is not None else None
        return record, formats
    for group in groups.values():
        if len(group) < 2:
            continue
        clusters = {}
        for index in group:
            clusters.setdefault(signature(index), []).append(index)
        for members in clusters.values():
            if len(members) > 1:
                duplicates.append({"keepRow": members[0], "removeRows": members[1:]})
                deletes.extend(members[1:])
        if len(clusters) > 1:
            conflicts.append({"rows": sorted(members[0] for members in clusters.values())})
    return {"deleteRows": sorted(deletes), "duplicateGroups": duplicates,
            "conflictGroups": conflicts, "missingKeyRows": missing}

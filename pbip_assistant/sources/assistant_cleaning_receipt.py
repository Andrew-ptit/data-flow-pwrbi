"""Deterministic cleaning receipt for the data-quality feature (DQ09).

Pure module: no I/O, no AI, no network. It never mutates its inputs and never
takes part in any existing hash, plan, Spec or Record. `before`/`after` are
`{"header", "rows"}` tables of string cells and `removed` is a list of
`{"reason", "count"}` entries; the returned receipt reconciles rows in/out and
numeric control totals (task T606). It is an engine function only and is not
wired into any user-visible surface yet.
"""

from __future__ import annotations

from decimal import Decimal

from .assistant_cells import NUMBER_RE


def _cell(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""


def _is_numeric_column(rows: list[list[str]], index: int) -> bool:
    """Every non-empty cell is a number per contract §2."""
    return all(not value or NUMBER_RE.fullmatch(value)
               for value in (_cell(row, index) for row in rows))


def _total(rows: list[list[str]], index: int) -> Decimal:
    total = Decimal(0)
    for row in rows:
        value = _cell(row, index)
        if value:
            total += Decimal(value)
    return total


def _decimal_text(value: Decimal) -> str:
    """Fixed-point text, never exponent notation (T606)."""
    return format(value, "f")


def build_cleaning_receipt(before: dict, after: dict, removed: list[dict]) -> dict:
    """Reconcile `before` → `after` rows and numeric control totals (DQ09)."""
    before_header = before["header"]
    after_header = after["header"]
    before_rows = before["rows"]
    after_rows = after["rows"]
    normalized_removed = [{"reason": item["reason"], "count": item["count"]} for item in removed]
    rows_in = len(before_rows)
    rows_out = len(after_rows)
    removed_total = sum(item["count"] for item in normalized_removed)
    control_totals = []
    for index, name in enumerate(before_header):
        if name not in after_header:
            continue
        after_index = after_header.index(name)
        if not (_is_numeric_column(before_rows, index) and _is_numeric_column(after_rows, after_index)):
            continue
        before_total = _total(before_rows, index)
        after_total = _total(after_rows, after_index)
        control_totals.append({
            "column": name,
            "before": _decimal_text(before_total),
            "after": _decimal_text(after_total),
            "delta": _decimal_text(after_total - before_total),
        })
    return {
        "rowsIn": rows_in,
        "rowsOut": rows_out,
        "removed": normalized_removed,
        "removedTotal": removed_total,
        "balanced": rows_in == rows_out + removed_total,
        "controlTotals": control_totals,
    }

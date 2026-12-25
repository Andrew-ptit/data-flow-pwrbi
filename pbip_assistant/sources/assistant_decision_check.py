"""Decision-based control totals for one branch (feature 011, BD-T06).

Pure: no I/O, no AI, no mutation. The row set is rebuilt from the measured rows
and the decisions alone; the plan's own filters never decide it. The result
total comes from `assistant_reconcile_v2._branch_total`, so the two totals are
independent. Money uses `Decimal` only.
"""

from __future__ import annotations

from decimal import Decimal

from .assistant_cells import NUMBER_RE
from .assistant_reconcile_v2 import _branch_total, _Unavailable


DEFAULT_TOLERANCE = Decimal("0.01")
_ROW_DROPPING = ("card_missing_link", "card_negative", "card_zero", "card_blank_number")
_NA_LABEL = "N/A"


def _value(cell: str) -> Decimal | None:
    text = cell.strip()
    return Decimal(text) if NUMBER_RE.fullmatch(text) else None


def _sum(table: dict, column: str, rows: set[int]) -> Decimal:
    index = table["header"].index(column)
    total = Decimal(0)
    for position in rows:
        value = _value(table["rows"][position][index])
        if value is not None:
            total += value
    return total


def _row_set(table: dict, cards: list[dict]) -> set[int]:
    rows = table["rows"]
    index_of = {name: position for position, name in enumerate(table["header"])}
    keep = set(range(len(rows)))
    for card in cards:
        if card["tableId"] != table["id"]:
            continue
        choice, kind = card.get("choice"), card["kind"]
        if kind == "card_negative" and choice == "exclude":
            for column in card["columns"]:
                index = index_of[column]
                keep = {position for position in keep
                        if (_value(rows[position][index]) or Decimal(0)) >= 0}
        elif kind in ("card_missing_link", "card_blank_number") and choice == "drop":
            index = index_of.get(card["column"])
            if index is not None:
                keep = {position for position in keep if rows[position][index].strip()}
        elif kind == "card_zero" and choice == "exclude":
            index = index_of.get(card["column"])
            if index is not None:
                keep = {position for position in keep
                        if _value(rows[position][index]) != 0}
    return keep


def _check(card: dict, verdict: str, reason: str | None,
           expected: Decimal | None, actual: Decimal | None) -> dict:
    return {"key": card.get("key"), "kind": card["kind"], "verdict": verdict,
            "reason": reason,
            "expected": None if expected is None else str(expected),
            "actual": None if actual is None else str(actual)}


def _all(cards: list[dict], verdict: str, reason: str) -> dict:
    return {"verdict": verdict,
            "checks": [_check(card, verdict, reason, None, None) for card in cards]}


def _tolerance(control: dict) -> Decimal:
    try:
        value = Decimal(str(control.get("tolerance") or DEFAULT_TOLERANCE))
    except ArithmeticError:
        return DEFAULT_TOLERANCE
    return value if value >= 0 else DEFAULT_TOLERANCE


def _result_total(branch: dict) -> tuple[str, Decimal] | None:
    try:
        return _branch_total(branch)
    except (_Unavailable, ValueError, StopIteration, KeyError):
        return None


def _na_check(card: dict, branch: dict, table: dict, rows: set[int], column: str,
              total_name: str, tolerance: Decimal) -> dict:
    result = branch["result"]
    position = next((index for index, item in enumerate(result["columns"])
                     if item["name"] == card["column"]), None)
    if position is None:
        return _check(card, "unverifiable", "key_column_absent", None, None)
    column_index = table["header"].index(card["column"])
    missing = {row for row in rows if not table["rows"][row][column_index].strip()}
    expected = _sum(table, column, missing)
    total_position = next((index for index, item in enumerate(result["columns"])
                           if item["name"] == total_name), None)
    if total_position is None:
        return _check(card, "unverifiable", "key_column_absent", expected, None)
    actual = Decimal(0)
    found = False
    for row in result["rows"]:
        if row[position] == _NA_LABEL:
            found = True
            value = _value(str(row[total_position] if row[total_position] is not None else ""))
            if value is not None:
                actual += value
    if not found or abs(expected - actual) > tolerance:
        return _check(card, "mismatch", "na_group_differs", expected, actual)
    return _check(card, "match", None, expected, actual)


def _split_check(card: dict, branch: dict, table: dict, rows: set[int], column: str,
                 tolerance: Decimal) -> dict:
    result = branch["result"]
    totals = []
    for index, item in enumerate(result["columns"]):
        if item["type"] not in ("number", "integer"):
            continue
        totals.append(sum((_value(str(row[index] if row[index] is not None else "")) or Decimal(0)
                           for row in result["rows"]), Decimal(0)))
    values = [_value(table["rows"][row][table["header"].index(column)]) or Decimal(0)
              for row in rows]
    expected = [sum((value for value in values if value >= 0), Decimal(0)),
                sum((value for value in values if value < 0), Decimal(0))]
    remaining = list(totals)
    matched = []
    for target in expected:
        found = next((total for total in remaining if abs(total - target) <= tolerance), None)
        if found is None:
            return _check(card, "mismatch", "split_totals_differ", target, None)
        remaining.remove(found)
        matched.append(found)
    return _check(card, "match", None, expected[0], matched[0])


def freeze_blocker(check: dict | None, acknowledged: bool) -> tuple[str, str] | None:
    """→ (error code, path) when the decision check blocks freezing.

    A mismatch has no bypass at all; an unverifiable verdict needs the explicit
    acknowledgement, never a silent pass.
    """
    verdict = (check or {}).get("verdict")
    if verdict == "mismatch":
        return "AF_DECISION_MISMATCH", "decisionCheck"
    if verdict == "unverifiable" and acknowledged is not True:
        return "AF_MISSING_DATA", "acknowledgeUnverifiedDecisions"
    return None


def decision_check(branch: dict, cards: list[dict], tables: list[dict]) -> dict:
    """→ {"verdict": match|mismatch|unverifiable|none, "checks": [...]}."""
    decided = [card for card in cards if card.get("choice")]
    if not decided:
        return {"verdict": "none", "checks": []}
    plan = branch.get("plan") or {}
    control = branch.get("controlTotal") or {}
    source_column = control.get("sourceColumn")
    sources = [source for source in plan.get("sources") or []
               if any(item.get("name") == source_column for item in source.get("columns") or [])]
    if not source_column or len(sources) != 1:
        return _all(decided, "unverifiable", "no_control_column")
    table = next((item for item in tables
                  if item["name"] == sources[0].get("sheetName")), None)
    if table is None:
        return _all(decided, "unverifiable", "no_control_column")
    if (table.get("measuredOn") or {}).get("mode") not in (None, "full"):
        return _all(decided, "unverifiable", "measured_on_head")
    tolerance = _tolerance(control)
    rows = _row_set(table, decided)
    expected = _sum(table, source_column, rows)
    total = _result_total(branch)
    checks = []

    def shared_check(card):
        if total is None:
            return _check(card, "unverifiable", "no_result_total", expected, None)
        actual = total[1]
        verdict = "match" if abs(expected - actual) <= tolerance else "mismatch"
        return _check(card, verdict, None if verdict == "match" else "total_differs",
                      expected, actual)

    for card in decided:
        kind, choice = card["kind"], card.get("choice")
        if card["tableId"] != table["id"]:
            checks.append(_check(card, "unverifiable", "no_control_column", None, None))
            continue
        if kind == "card_blank_number" and choice in ("ignore", "zero"):
            # Both options keep the same total, so the total is still checked;
            # `same_total` only records that the two options cannot be told apart.
            checks.append(shared_check(card))
            checks.append(_check(card, "unverifiable", "same_total", expected,
                                 total[1] if total else None))
            continue
        if kind == "card_formula" and choice == "reject":
            checks.append(_check(card, "unverifiable", "formula_rejected", None, None))
            continue
        checks.append(shared_check(card))
        if kind == "card_missing_link" and choice == "na":
            if total is None:
                checks.append(_check(card, "unverifiable", "no_result_total", expected, None))
            else:
                checks.append(_na_check(card, branch, table, rows, source_column, total[0],
                                        tolerance))
        elif kind == "card_negative" and choice == "split":
            checks.append(_split_check(card, branch, table, rows, source_column, tolerance))
    verdict = "match"
    if any(check["verdict"] == "mismatch" for check in checks):
        verdict = "mismatch"
    elif any(check["verdict"] == "unverifiable" and check["reason"] != "same_total"
             for check in checks):
        verdict = "unverifiable"
    return {"verdict": verdict, "checks": checks}

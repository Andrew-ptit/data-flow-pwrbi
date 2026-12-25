"""Derived, deterministic `fixUsage` for public Assistant branch cards (feature 007, T724).

Pure module: no I/O, no AI, no network. It reads a normalized plan and the
`requiredFixes` of a scoped planning request and returns one item per fix
(`specs/007-understand-data-redesign/contracts/data-model.md` §4). It never
mutates its inputs and never changes `planHash`, `planningHash`, the frozen
Spec, the Record or the Codex request. `fixUsage` is information only: no
blocker, no route and no error code.

Malformed fix input degrades to no item instead of raising; such input can only
come from a caller that bypassed the scope engine.
"""

from __future__ import annotations

from .assistant_join_usage import _resolved_columns


FIX_KINDS = ("to_date", "trim_lower", "drop_blank_key")


def _strings(value) -> list[str]:
    """Every string value under one step parameter object, recursively."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [item for child in value.values() for item in _strings(child)]
    if isinstance(value, list):
        return [item for child in value for item in _strings(child)]
    return []


def _column_index(plan: dict) -> dict:
    """(table name, column name) → columnId when it names exactly one source column."""
    found: dict[tuple[str, str], list[str]] = {}
    for column_id, (source, column) in _resolved_columns(plan).items():
        table, name = source.get("sheetName"), column.get("name")
        if isinstance(table, str) and isinstance(name, str):
            found.setdefault((table, name), []).append(column_id)
    return {key: entries[0] for key, entries in found.items() if len(entries) == 1}


def _applied(step: dict, fix_kind: str, column_id: str, culture: str | None = None) -> bool:
    operation = step.get("operation") if isinstance(step, dict) else None
    if not isinstance(operation, dict):
        return False
    kind, parameters = operation.get("type"), operation.get("parameters")
    if fix_kind == "to_date":
        conversions = parameters.get("conversions") if isinstance(parameters, dict) else None
        return (kind == "table.changeTypes" and isinstance(conversions, list)
                and any(isinstance(item, dict) and item.get("columnId") == column_id
                        and item.get("targetType") == "date"
                        and item.get("culture") == culture for item in conversions))
    strings = _strings(parameters)
    if fix_kind == "trim_lower":
        return (kind == "table.addColumn" and column_id in strings
                and "text.trim" in strings and "text.lower" in strings)
    if fix_kind == "drop_blank_key":
        return kind == "table.filterRows" and column_id in strings
    return False


def plan_fix_usage(plan: dict, required_fixes: list[dict]) -> list[dict]:
    """Normalized plan + `requiredFixes` → `fixUsage` items per contract §4. Pure."""
    if not isinstance(plan, dict) or not isinstance(required_fixes, list):
        return []
    index = _column_index(plan)
    steps = plan.get("steps")
    steps = [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []
    result = []
    for fix in required_fixes:
        if not isinstance(fix, dict):
            continue
        table, column, fix_kind = fix.get("table"), fix.get("column"), fix.get("fixKind")
        if (not isinstance(table, str) or not table or not isinstance(column, str) or not column
                or fix_kind not in FIX_KINDS):
            continue
        count = fix.get("count") if fix_kind == "drop_blank_key" else None
        culture = fix.get("culture") if fix_kind == "to_date" else None
        column_id = index.get((table, column))
        if column_id is None:
            verdict = "unresolved"
        elif any(_applied(step, fix_kind, column_id, culture) for step in steps):
            verdict = "applied"
        else:
            verdict = "missing"
        result.append({"table": table, "column": column, "fixKind": fix_kind,
                       "verdict": verdict,
                       "count": count if isinstance(count, int) and not isinstance(count, bool) else None})
    return result

"""Pure check that a plan never retypes a column the user kept (feature 010)."""

from __future__ import annotations

from .assistant_join_usage import _resolved_columns


def kept_column_violations(plan: dict, kept: set[tuple[str, str]]) -> list[dict]:
    """→ `[{"table", "column"}]` for each kept source column retyped by the plan."""
    if not isinstance(plan, dict) or not kept:
        return []
    resolved = _resolved_columns(plan)
    violations, seen = [], set()
    for step in plan.get("steps") or []:
        operation = step.get("operation") if isinstance(step, dict) else None
        if not isinstance(operation, dict) or operation.get("type") != "table.changeTypes":
            continue
        parameters = operation.get("parameters")
        conversions = parameters.get("conversions") if isinstance(parameters, dict) else None
        for conversion in conversions if isinstance(conversions, list) else []:
            if (not isinstance(conversion, dict)
                    or conversion.get("targetType") in ("text", "any")):
                continue
            source = resolved.get(conversion.get("columnId"))
            if source is None:
                continue
            table, column = source[0].get("sheetName"), source[1].get("name")
            if (table, column) in kept and (table, column) not in seen:
                seen.add((table, column))
                violations.append({"table": table, "column": column})
    return violations

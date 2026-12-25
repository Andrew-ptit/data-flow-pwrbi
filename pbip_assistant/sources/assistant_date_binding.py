"""Pure date-conversion binding check for a drafted plan (feature 009A, NQ-FR11).

The AI may not choose the day/month order. A `table.changeTypes` conversion to
a date type on a source column that carries `dateEvidence` is valid when the
evidence has no shapes, or proves exactly one `/` order and the conversion uses
the matching culture. No I/O, no AI, no mutation.
"""

from __future__ import annotations

from .assistant_join_usage import _resolved_columns


DATE_TARGETS = ("date", "datetime", "datetimezone")
CULTURES = {"DMY": "en-GB", "MDY": "en-US"}


def _evidence_by_column(data_model: dict) -> dict[tuple[str, str], dict]:
    found = {}
    warnings = data_model.get("warnings")
    if not isinstance(warnings, list):
        return found
    for warning in warnings:
        if not isinstance(warning, dict) or not isinstance(warning.get("dateEvidence"), dict):
            continue
        table, column = warning.get("tableName"), warning.get("column")
        if isinstance(table, str) and isinstance(column, str):
            found.setdefault((table, column), warning["dateEvidence"])
    return found


def _violation_reason(evidence: dict, culture) -> str | None:
    shapes = evidence.get("shapes") or []
    if not shapes:
        return None
    if len(shapes) > 1:
        return "multiple_shapes"
    shape = shapes[0]
    order = shape.get("order")
    if shape.get("separator") != "/" or order not in CULTURES:
        return "order_unproven"
    if culture != CULTURES[order]:
        return "culture_mismatch"
    return None


def date_conversion_violations(plan: dict, data_model: dict) -> list[dict]:
    """→ `[{"table", "column", "reason"}]` in step order, one per column."""
    if not isinstance(plan, dict) or not isinstance(data_model, dict):
        return []
    evidence = _evidence_by_column(data_model)
    if not evidence:
        return []
    resolved = _resolved_columns(plan)
    violations, seen = [], set()
    steps = plan.get("steps")
    for step in steps if isinstance(steps, list) else []:
        operation = step.get("operation") if isinstance(step, dict) else None
        if not isinstance(operation, dict) or operation.get("type") != "table.changeTypes":
            continue
        parameters = operation.get("parameters")
        conversions = parameters.get("conversions") if isinstance(parameters, dict) else None
        if not isinstance(conversions, list):
            continue
        for conversion in conversions:
            if (not isinstance(conversion, dict)
                    or conversion.get("targetType") not in DATE_TARGETS):
                continue
            source = resolved.get(conversion.get("columnId"))
            if source is None:
                continue
            table, column = source[0].get("sheetName"), source[1].get("name")
            column_evidence = evidence.get((table, column))
            if column_evidence is None:
                continue
            reason = _violation_reason(column_evidence, conversion.get("culture"))
            if reason is not None and (table, column) not in seen:
                seen.add((table, column))
                violations.append({"table": table, "column": column, "reason": reason})
    return violations

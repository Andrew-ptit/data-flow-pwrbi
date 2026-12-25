"""Derived, deterministic `planUsage` for public Assistant branch cards (006A2).

Pure module: no I/O, no AI, no network. It reads a normalized plan and the
derived `dataProfile` 1.1 and returns the contract a2 §4 projection. It never
mutates its inputs and never changes `planHash`, `planningHash`, the frozen
Spec, the Record or the Codex request. `planUsage` is information only: no
blocker, no route, no error code and no confirmation control.
"""

from __future__ import annotations


SCHEMA_VERSION = "1.0"


def _strings(value) -> list[str]:
    """Every string value under one step parameter object, recursively."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [item for child in value.values() for item in _strings(child)]
    if isinstance(value, list):
        return [item for child in value for item in _strings(child)]
    return []


def _used_column_ids(plan: dict) -> set[str]:
    used: set[str] = set()
    steps = plan.get("steps") if isinstance(plan, dict) else None
    if not isinstance(steps, list):
        return used
    for step in steps:
        if not isinstance(step, dict):
            continue
        operation = step.get("operation")
        parameters = operation.get("parameters") if isinstance(operation, dict) else None
        used.update(_strings(parameters))
    return used


def _used_columns_by_table(plan: dict) -> dict[str, set[str]]:
    """table name → names of its source columns whose `columnId` is used."""
    used_ids = _used_column_ids(plan)
    result: dict[str, set[str]] = {}
    sources = plan.get("sources") if isinstance(plan, dict) else None
    if not isinstance(sources, list):
        return result
    for source in sources:
        if not isinstance(source, dict):
            continue
        sheet_name, columns = source.get("sheetName"), source.get("columns")
        if not isinstance(sheet_name, str) or not isinstance(columns, list):
            continue
        names = result.setdefault(sheet_name, set())
        for column in columns:
            if not isinstance(column, dict):
                continue
            column_id, name = column.get("columnId"), column.get("name")
            if isinstance(column_id, str) and isinstance(name, str) and column_id in used_ids:
                names.add(name)
    return result


def _usage_finding(finding: dict) -> dict:
    return {"findingId": finding.get("id"), "code": finding.get("code"),
            "severity": finding.get("severity"), "tableName": finding.get("tableName"),
            "column": finding.get("column"), "sentence": finding.get("sentence")}


def build_plan_usage(plan: dict, data_profile: dict | None) -> dict | None:
    """Normalized plan + `dataProfile` 1.1 → `planUsage` 1.0 (contract a2 §4). Pure."""
    if not isinstance(data_profile, dict):
        return None
    used_by_table = _used_columns_by_table(plan)
    findings = data_profile.get("findings")
    selected: list[dict] = []
    if isinstance(findings, list):
        for finding in findings:
            if not isinstance(finding, dict):
                continue
            table_name = finding.get("tableName")
            used_names = used_by_table.get(table_name, set()) if isinstance(table_name, str) else set()
            if not used_names:
                continue
            columns = finding.get("columns")
            if isinstance(columns, list) and (
                    not columns or any(isinstance(column, str) and column in used_names
                                       for column in columns)):
                selected.append(_usage_finding(finding))
    return {"schemaVersion": SCHEMA_VERSION, "findings": selected,
            "counts": {"used": len(selected)}}

"""Derived, deterministic `dataProfile` for the understand-data-step (feature 006).

Pure module: no I/O, no AI, no network. It never mutates its inputs, never
takes part in `understandHash`, `snapshotHash` or any planning hash, and never
sends anything to Codex. The contract is
`specs/006-data-quality-profile/contracts/data-profile.md` §1–§5 plus the 1.1
additions in `contracts/data-profile-a2.md` §1–§3.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from .assistant_cells import (
    DATE_TEXT_RE, MAX_TEXT_CHARS, NUMBER_RE, cell_kind, date_evidence, example, is_code_name,
    number_evidence, number_text_kind)
from .assistant_data_rules import DEFAULT_RULE_BUDGET, RuleBudget, find_rule_findings
from .assistant_ingest import canonical_hash


SCHEMA_VERSION = "1.1"
DEFAULT_CELL_BUDGET = 400000
MAX_TOP_VALUES = 5
MAX_TOP_DISTINCT = 50
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def _rate(count: int, total: int) -> float | int:
    """Ratio rounded to three decimals with ROUND_HALF_UP; 0 without rows."""
    if total <= 0:
        return 0
    return float((Decimal(count) / Decimal(total)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def _sentence(code: str, table_name: str, column: str | None, count: int, total: int) -> str:
    if code == "DQ_DUPLICATE_KEY":
        return f"{table_name}.{column}: {count} dòng có mã trùng"
    if code == "DQ_BLANK_ROW":
        return f"{table_name}: {count} dòng trống hoàn toàn"
    if code == "DQ_DUPLICATE_ROW":
        return f"{table_name}: {count} dòng trùng hoàn toàn với dòng khác"
    if code == "DQ_CASE_WHITESPACE_VARIANT":
        return f"{table_name}.{column}: {count} dòng viết khác cách (chữ hoa/thường hoặc khoảng trắng)"
    if code == "DQ_MIXED_TYPE":
        return f"{table_name}.{column}: {count} ô không cùng kiểu với phần còn lại của cột"
    if code == "DQ_MISSING_VALUE":
        percentage = (Decimal(count) * 100 / Decimal(total)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{table_name}.{column}: {count} ô trống ({percentage}%)"
    if code == "DQ_DATE_AS_TEXT":
        return f"{table_name}.{column}: {count} ô ngày giờ đang ở dạng chữ"
    if code == "DQ_NEGATIVE_NUMBER":
        return f"{table_name}.{column}: {count} số âm"
    if code == "DQ_NUMBER_AS_TEXT":
        return f"{table_name}.{column}: {count} ô là số đang ở dạng chữ"
    raise ValueError("unknown finding code: " + code)


def _finding(code: str, severity: str, table: dict, column: str | None, count: int, total: int,
             examples: list[dict], columns: list[str] | None = None,
             date_evidence_value: dict | None = None,
             number_evidence_value: dict | None = None) -> dict:
    if columns is None:
        columns = [] if column is None else [column]
    return {
        "id": "dq_" + canonical_hash([code, table["id"], column])[7:31],
        "code": code, "severity": severity, "tableId": table["id"], "tableName": table["name"],
        "column": column, "columns": list(columns), "count": count, "total": total,
        "sentence": _sentence(code, table["name"], column, count, total),
        "examples": examples, "dateEvidence": date_evidence_value,
        "numberEvidence": number_evidence_value,
    }


def _profile_column(name: str, cells: list[str]) -> dict:
    stripped = [cell.strip() for cell in cells]
    filled_values = [value for value in stripped if value]
    filled = len(filled_values)
    by_kind = {"number": [], "date": [], "datetime": [], "text": []}
    for value in filled_values:
        by_kind[cell_kind(value)].append(value)
    kind = "empty"
    if filled:
        kind = next((candidate for candidate in ("number", "date", "datetime")
                     if len(by_kind[candidate]) * 10 >= filled * 9), "text")
    invalid = 0 if kind in ("text", "empty") else filled - len(by_kind[kind])
    frequencies = Counter(filled_values)
    top = []
    if len(frequencies) <= MAX_TOP_DISTINCT:
        top = [{"value": value[:MAX_TEXT_CHARS], "count": count}
               for value, count in sorted(frequencies.items(),
                                          key=lambda item: (-item[1], item[0]))[:MAX_TOP_VALUES]]
    parsed = []
    if kind == "number":
        parsed = [(Decimal(value), value) for value in by_kind["number"]]
    elif kind == "date":
        parsed = [(date.fromisoformat(value), value) for value in by_kind["date"]]
    elif kind == "datetime":
        parsed = [(datetime.fromisoformat(value.replace(" ", "T", 1)), value)
                  for value in by_kind["datetime"]]
    return {
        "name": name, "filled": filled, "empty": len(cells) - filled,
        "emptyRate": _rate(len(cells) - filled, len(cells)), "kind": kind,
        "invalid": invalid, "distinct": len(frequencies),
        "unique": filled > 0 and len(frequencies) == filled,
        "min": min(parsed, key=lambda item: item[0])[1] if parsed else None,
        "max": max(parsed, key=lambda item: item[0])[1] if parsed else None,
        "top": top,
    }


def _row_findings(table: dict, rows: list[list[str]], blank_indexes: list[int]) -> list[dict]:
    findings = []
    if blank_indexes:
        findings.append(_finding("DQ_BLANK_ROW", "medium", table, None, len(blank_indexes), len(rows),
                                 [example(index, "") for index in blank_indexes[:3]]))
    seen = set()
    duplicate_indexes = []
    for index, row in enumerate(rows):
        key = tuple(cell.strip() for cell in row)
        if not any(key):
            continue
        if key in seen:
            duplicate_indexes.append(index)
        else:
            seen.add(key)
    if duplicate_indexes:
        findings.append(_finding("DQ_DUPLICATE_ROW", "medium", table, None, len(duplicate_indexes), len(rows),
                                 [example(index, None) for index in duplicate_indexes[:3]]))
    return findings


def _column_findings(table: dict, name: str, raw_cells: list[str], profile: dict,
                     blank_indexes: list[int]) -> list[dict]:
    findings = []
    stripped = [cell.strip() for cell in raw_cells]
    filled = profile["filled"]
    kind = profile["kind"]
    measured = len(raw_cells)

    if is_code_name(name) and filled >= 2 and profile["distinct"] < filled \
            and profile["distinct"] * 10 >= filled * 9:
        frequencies = Counter(value for value in stripped if value)
        duplicate_indexes = [index for index, value in enumerate(stripped)
                             if value and frequencies[value] >= 2]
        by_value = defaultdict(list)
        for index in duplicate_indexes:
            by_value[stripped[index]].append(index)
        example_indexes = []
        for indexes in by_value.values():
            example_indexes.extend(indexes[:3 - len(example_indexes)])
            if len(example_indexes) == 3:
                break
        findings.append(_finding("DQ_DUPLICATE_KEY", "high", table, name, len(duplicate_indexes), filled,
                                 [example(index, raw_cells[index]) for index in example_indexes]))

    if kind == "text" and profile["distinct"] <= MAX_TOP_DISTINCT:
        groups = defaultdict(list)
        for index, raw in enumerate(raw_cells):
            if stripped[index]:
                groups[" ".join(raw.split()).casefold()].append((index, raw))
        variant_indexes = []
        for members in groups.values():
            forms = Counter(raw for _, raw in members)
            if len(forms) < 2:
                continue
            most_common = min(forms.items(), key=lambda item: (-item[1], item[0]))[0]
            variant_indexes.extend(index for index, raw in members if raw != most_common)
        if variant_indexes:
            variant_indexes.sort()
            findings.append(_finding("DQ_CASE_WHITESPACE_VARIANT", "medium", table, name,
                                     len(variant_indexes), filled,
                                     [example(index, raw_cells[index]) for index in variant_indexes[:3]]))

    if kind in ("number", "date", "datetime") and profile["invalid"] > 0:
        invalid_indexes = [index for index, value in enumerate(stripped)
                           if value and cell_kind(value) != kind]
        number_matches = ([index for index in invalid_indexes if number_text_kind(stripped[index])]
                          if kind == "number" else [])
        if number_matches:
            findings.append(_finding(
                "DQ_NUMBER_AS_TEXT", "medium", table, name, len(number_matches), filled,
                [example(index, raw_cells[index]) for index in number_matches[:3]],
                number_evidence_value=number_evidence([stripped[index] for index in invalid_indexes])))
        if len(number_matches) < len(invalid_indexes):
            evidence = (date_evidence([value for value in stripped if value], iso_kinds=(kind,))
                        if kind in ("date", "datetime") else None)
            findings.append(_finding("DQ_MIXED_TYPE", "medium", table, name, len(invalid_indexes), filled,
                                     [example(index, raw_cells[index]) for index in invalid_indexes[:3]],
                                     date_evidence_value=evidence))

    empty_indexes = [index for index, value in enumerate(stripped) if not value]
    blank_set = set(blank_indexes)
    non_blank_empty = [index for index in empty_indexes if index not in blank_set]
    if 0 < len(empty_indexes) < measured and non_blank_empty:
        findings.append(_finding("DQ_MISSING_VALUE", "medium" if is_code_name(name) else "low",
                                 table, name, len(non_blank_empty), measured - len(blank_indexes),
                                 [example(index, "") for index in non_blank_empty[:3]]))

    if kind == "text" and filled:
        filled_values = [value for value in stripped if value]
        iso_indexes = [index for index, value in enumerate(stripped)
                       if value and cell_kind(value) in ("date", "datetime")]
        date_text_indexes = [index for index, value in enumerate(stripped)
                             if value and DATE_TEXT_RE.fullmatch(value)]
        if (len(iso_indexes) + len(date_text_indexes)) * 10 >= filled * 9 and date_text_indexes:
            findings.append(_finding("DQ_DATE_AS_TEXT", "low", table, name, len(date_text_indexes), filled,
                                     [example(index, raw_cells[index]) for index in date_text_indexes[:3]],
                                     date_evidence_value=date_evidence(filled_values)))

    if kind == "text" and filled:
        number_matches = [index for index, value in enumerate(stripped)
                          if value and number_text_kind(value)]
        if (len(number_matches) * 10 >= filled * 9
                and any(not NUMBER_RE.fullmatch(value) for value in stripped if value)):
            findings.append(_finding(
                "DQ_NUMBER_AS_TEXT", "medium", table, name, len(number_matches), filled,
                [example(index, raw_cells[index]) for index in number_matches[:3]],
                number_evidence_value=number_evidence([value for value in stripped if value])))

    if kind == "number":
        numeric_indexes = [index for index, value in enumerate(stripped)
                           if value and NUMBER_RE.fullmatch(value)]
        negative_indexes = [index for index in numeric_indexes if Decimal(stripped[index]) < 0]
        if negative_indexes and len(negative_indexes) * 2 < len(numeric_indexes):
            findings.append(_finding("DQ_NEGATIVE_NUMBER", "low", table, name, len(negative_indexes),
                                     len(numeric_indexes),
                                     [example(index, raw_cells[index]) for index in negative_indexes[:3]]))
    return findings


def _finding_sort_key(finding: dict) -> tuple:
    column = finding["column"]
    return (SEVERITY_ORDER[finding["severity"]], -finding["count"], finding["tableId"],
            0 if column is None else 1, column or "", finding["code"])


def _measured_tables(tables: list[dict], cell_budget: int,
                     scope_override: str | None) -> tuple[str, list[tuple[dict, int]]]:
    ordered = sorted(tables, key=lambda table: table["id"])
    if scope_override == "sample":
        return "sample", [(table, len(table["rows"])) for table in ordered]
    total_columns = sum(len(table["header"]) for table in ordered)
    total_cells = sum(len(table["rows"]) * len(table["header"]) for table in ordered)
    if total_cells <= cell_budget:
        return "full", [(table, len(table["rows"])) for table in ordered]
    head_rows = max(1, cell_budget // total_columns) if total_columns else 1
    return "head", [(table, min(len(table["rows"]), head_rows)) for table in ordered]


def data_profile_hash(profile: dict) -> str:
    """Canonical hash of every field except `profileHash` itself (contract §1)."""
    return canonical_hash({key: value for key, value in profile.items() if key != "profileHash"})


def build_data_profile(tables: list[dict], *, snapshot_hash: str, cell_budget: int = DEFAULT_CELL_BUDGET,
                       scope_override: str | None = None,
                       rule_budget: int = DEFAULT_RULE_BUDGET) -> dict:
    """Build the derived `dataProfile` from bound tables (contract §1–§5, a2 §1–§3)."""
    if scope_override not in (None, "sample"):
        raise ValueError("scope_override must be None or 'sample'")
    scope, measured = _measured_tables(list(tables), cell_budget, scope_override)
    budget = RuleBudget(rule_budget)
    table_profiles = []
    findings = []
    for table, limit in measured:
        rows = table["rows"][:limit]
        blank_indexes = [index for index, row in enumerate(rows)
                         if not any(cell.strip() for cell in row)]
        columns = []
        for column_index, name in enumerate(table["header"]):
            raw_cells = [row[column_index] for row in rows]
            profile = _profile_column(name, raw_cells)
            columns.append(profile)
            column_findings = _column_findings(table, name, raw_cells, profile, blank_indexes)
            if name in ((table.get("qualityNative") or {}).get("dateColumns") or []):
                invalid = [index for index, value in enumerate(raw_cells)
                           if value.strip() and cell_kind(value.strip()) not in ("date", "datetime")]
                if invalid and not any(item["code"] == "DQ_MIXED_TYPE" for item in column_findings):
                    column_findings.append(_finding("DQ_MIXED_TYPE", "medium", table, name,
                        len(invalid), profile["filled"], [example(index, raw_cells[index]) for index in invalid[:3]]))
            findings.extend(column_findings)
        findings.extend(_row_findings(table, rows, blank_indexes))
        rule_findings, _ = find_rule_findings(
            {"id": table["id"], "name": table["name"], "header": table["header"], "rows": rows},
            columns, budget=budget)
        findings.extend(rule_findings)
        table_profiles.append({
            "tableId": table["id"], "name": table["name"],
            "rowCount": len(table["rows"]), "measuredRows": len(rows), "columns": columns,
        })
    findings.sort(key=_finding_sort_key)
    for finding in findings:
        finding.setdefault("dateEvidence", None)
        finding.setdefault("numberEvidence", None)
    counts = {"findings": len(findings), "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        counts[finding["severity"]] += 1
    profile = {
        "schemaVersion": SCHEMA_VERSION, "snapshotHash": snapshot_hash, "scope": scope,
        "cellBudget": cell_budget, "tables": table_profiles, "findings": findings, "counts": counts,
        "rules": {"truncated": budget.truncated},
    }
    profile["profileHash"] = data_profile_hash(profile)
    return profile

"""Derived, deterministic quality payload for AI interpretation (feature 006).

Pure module: no I/O, no AI, no network. It never mutates its inputs. The
contract is `specs/006-data-quality-profile/contracts/data-profile-b.md` §3.
"""

from __future__ import annotations

import json

from pbip_assistant.core.errors import InputError


SCHEMA_VERSION = "1.0"
DEFAULT_MAX_ROWS_PER_TABLE = 100
DEFAULT_HEAD_ROWS = 30
DEFAULT_MAX_CELL_CHARS = 256
DEFAULT_MAX_COLUMNS = 200
DEFAULT_MAX_BYTES = 524288


def _select_rows(table: dict, findings: list[dict], head_rows: int, quota: int) -> list[int]:
    """Head rows first, then finding example rows, trimmed from the end by `quota`."""
    rows = table["rows"]
    selected = list(range(1, min(head_rows, len(rows), quota) + 1))
    seen = set(selected)
    for finding in findings:
        if finding["tableId"] != table["id"]:
            continue
        for example in finding["examples"]:
            if len(selected) >= quota:
                break
            number = example["row"]
            if number not in seen and 1 <= number <= len(rows):
                selected.append(number)
                seen.add(number)
    selected.sort()
    return selected


def _payload(tables: list[dict], data_profile: dict, *, quota: int, max_rows_per_table: int,
             head_rows: int, max_cell_chars: int, max_columns: int, max_bytes: int) -> dict:
    by_id = {table["id"]: table for table in tables}
    findings = data_profile["findings"]
    payload_tables = []
    for table_profile in data_profile["tables"]:
        source = by_id[table_profile["tableId"]]
        rows = source["rows"]
        selected = _select_rows(source, findings, head_rows, quota)
        payload_tables.append({
            "name": source["name"],
            "rowCount": table_profile["rowCount"],
            "sentRows": len(selected),
            "header": list(source["header"][:max_columns]),
            "columns": list(table_profile["columns"][:max_columns]),
            "rows": [
                {"row": number,
                 "cells": [cell[:max_cell_chars] for cell in rows[number - 1][:max_columns]]}
                for number in selected
            ],
        })
    return {
        "schemaVersion": SCHEMA_VERSION,
        "scope": data_profile["scope"],
        "limits": {
            "maxRowsPerTable": max_rows_per_table,
            "headRows": head_rows,
            "maxCellChars": max_cell_chars,
            "maxColumns": max_columns,
            "maxBytes": max_bytes,
        },
        "truncatedByBudget": False,
        "tables": payload_tables,
        "findings": [
            {
                "id": finding["id"], "code": finding["code"], "severity": finding["severity"],
                "tableName": finding["tableName"], "column": finding["column"],
                "count": finding["count"], "total": finding["total"], "sentence": finding["sentence"],
            }
            for finding in findings
        ],
    }


def _payload_size(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def build_quality_payload(tables: list[dict], data_profile: dict, *, max_rows_per_table: int = 100,
                          head_rows: int = 30, max_cell_chars: int = 256, max_columns: int = 200,
                          max_bytes: int = 524288) -> dict:
    """Build the bounded AI quality payload (contract b §3)."""
    payload = _payload(tables, data_profile, quota=max_rows_per_table,
                       max_rows_per_table=max_rows_per_table, head_rows=head_rows,
                       max_cell_chars=max_cell_chars, max_columns=max_columns, max_bytes=max_bytes)
    if _payload_size(payload) <= max_bytes:
        return payload
    for quota in range(max_rows_per_table - 1, 0, -1):
        payload = _payload(tables, data_profile, quota=quota, max_rows_per_table=max_rows_per_table,
                           head_rows=head_rows, max_cell_chars=max_cell_chars,
                           max_columns=max_columns, max_bytes=max_bytes)
        if _payload_size(payload) <= max_bytes:
            payload["truncatedByBudget"] = True
            return payload
    raise InputError("REQUEST_LIMIT", "qualityPayload", "Gói gửi vượt giới hạn dung lượng.")

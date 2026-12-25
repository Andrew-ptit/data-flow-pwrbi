"""On-disk rule library and need ledger for step 6 (feature 013, T112).

Two JSON files inside the configured library directory:

- ``rules-library.json`` — ``{"rules": [{kind, column, params}]}`` where
  ``column`` is the normalised (``spelling_key``) name the rule applies to
  and ``params`` is the approved parameter set verbatim (it may contain
  cell values; the file stays on the machine and is never sent anywhere).
- ``needs-ledger.json`` — ``{"needs": [{time, table, column, code,
  rows}]}``, one line-like entry per finding the catalogue cannot
  express.  Ledger entries never hold cell values.

Writes go through a temporary sibling file and ``os.replace``; a corrupt
file reads as empty and is not rewritten until the next real write.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from pbip_assistant.sources.stream.notices import spelling_key


LIBRARY_FILE = "rules-library.json"
NEEDS_FILE = "needs-ledger.json"


def _load(path: Path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return deepcopy(default)
    return data if isinstance(data, type(default)) else deepcopy(default)


def _store(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1),
                   encoding="utf-8")
    os.replace(tmp, path)


def _rule_column(rule: dict) -> str:
    """Normalised column name a library entry is keyed by."""
    params = rule.get("params") or {}
    column = params.get("column") or (params.get("keys") or [""])[0]
    return spelling_key(column) if isinstance(column, str) else ""


def load_library(directory) -> dict:
    data = _load(Path(directory) / LIBRARY_FILE, {"rules": []})
    rules = data.get("rules")
    return {"rules": rules if isinstance(rules, list) else []}


def append_rule(directory, rule: dict) -> None:
    """Persist an approved rule; the entry keeps only kind/column/params.

    A re-approval for the same (kind, column) replaces the older entry —
    the library keeps the latest approved parameter set per column.
    """
    data = load_library(directory)
    column = _rule_column(rule)
    data["rules"] = [entry for entry in data["rules"]
                     if not (entry.get("kind") == rule["kind"]
                             and entry.get("column") == column)]
    data["rules"].append({"kind": rule["kind"], "column": column,
                          "params": deepcopy(rule.get("params") or {})})
    _store(Path(directory) / LIBRARY_FILE, data)


def load_needs(directory) -> list:
    data = _load(Path(directory) / NEEDS_FILE, {"needs": []})
    needs = data.get("needs")
    return needs if isinstance(needs, list) else []


def append_need(directory, *, table: str, column: str, code: str,
                rows: int) -> None:
    """One ledger line for a finding the catalogue cannot express."""
    needs = load_needs(directory)
    needs.append({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "table": table, "column": column, "code": code, "rows": rows})
    _store(Path(directory) / NEEDS_FILE, {"needs": needs})


def matching_replace_rules(directory, scan_columns: dict,
                           counts_getter) -> list:
    """Library replace_values entries matching a scan's columns.

    ``scan_columns`` is ``{table_name: [column names]}``; ``counts_getter``
    maps ``(table_name, column)`` to the retained value counts (or None).
    Only map keys still present in the column are proposed again.
    """
    proposals = []
    for entry in load_library(directory).get("rules", []):
        if entry.get("kind") != "replace_values":
            continue
        target = entry.get("column")
        for table, columns in scan_columns.items():
            for column in columns:
                if spelling_key(column) != target:
                    continue
                counts = counts_getter(table, column)
                mapping = {key: value for key, value in
                           ((entry.get("params") or {}).get("map") or {}).items()
                           if counts and key in counts}
                if mapping:
                    proposals.append({"table": table, "column": column,
                                      "map": mapping})
    return proposals

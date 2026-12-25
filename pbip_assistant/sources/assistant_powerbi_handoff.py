"""Derived, session-scoped `powerBiHandoff` (feature 007, T726).

Pure module: no I/O, no AI, no network. It reads the planned problem scopes,
the measured `dataModel`, the session join answers and the chosen branch, and
returns the closed handoff of `specs/007-understand-data-redesign/contracts/
data-model.md` §8. It never mutates its inputs and never takes part in
`understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`, `planHash`,
`planningHash`, the frozen Spec, the Record or any Codex request.

`joins` maps a `JoinLookup.key` to `{"answer": Answer, "measured": {...} | None}`;
a manual answer carries the measurement taken when it was accepted, because the
scope's stored answer keeps only the two column names.
"""

from __future__ import annotations

from copy import deepcopy

from .assistant_fix_usage import FIX_KINDS


SCHEMA_VERSION = "1.1"
_CARD_TYPES = ("missing_link", "negative", "zero", "formula", "blank_number")
_EVENT_KINDS = ("event", "snapshot")
_DATE_KINDS = ("date", "datetime")
_ORIGIN_RANK = {"auto": 0, "confirmed": 1, "manual": 2}


def _tables_by_id(data_model: dict) -> dict[str, dict]:
    return {table["tableId"]: table for table in data_model.get("tables", [])
            if isinstance(table, dict) and isinstance(table.get("tableId"), str)}


def _table_name(by_id: dict[str, dict], table_id: object) -> str | None:
    table = by_id.get(table_id)
    name = table.get("name") if isinstance(table, dict) else None
    return name if isinstance(name, str) and name else None


def _base_table(uses: list, by_id: dict[str, dict]) -> dict | None:
    """The statement's base table: event/snapshot with most used columns (§6)."""
    counts: dict[str, int] = {}
    for use in uses:
        table_id = use.get("tableId") if isinstance(use, dict) else None
        if isinstance(table_id, str):
            counts[table_id] = counts.get(table_id, 0) + 1
    if not counts:
        return None
    event_tables = [table_id for table_id in counts
                    if by_id.get(table_id, {}).get("kind") in _EVENT_KINDS]
    candidates = event_tables or list(counts)
    chosen = min(candidates, key=lambda table_id: (
        -counts[table_id], -by_id.get(table_id, {}).get("rowCount", 0), table_id))
    return by_id.get(chosen)


def _date_role(uses: list, by_id: dict[str, dict]) -> str:
    """The single date/datetime column in `uses`; empty for none or several."""
    found: list[str] = []
    for use in uses:
        if not isinstance(use, dict):
            continue
        table = by_id.get(use.get("tableId"))
        if not isinstance(table, dict):
            continue
        column = next((entry for entry in table.get("columns", [])
                       if isinstance(entry, dict) and entry.get("name") == use.get("column")), None)
        if isinstance(column, dict) and column.get("kind") in _DATE_KINDS:
            found.append(column["name"])
    distinct = list(dict.fromkeys(found))
    return distinct[0] if len(distinct) == 1 else ""


def _components(uses: list) -> list[str]:
    return [f"{use['table']}.{use['column']}" for use in uses
            if isinstance(use, dict) and isinstance(use.get("table"), str) and use["table"]
            and isinstance(use.get("column"), str) and use["column"]]


def _kpi(scope: dict, by_id: dict[str, dict], chosen_branch: dict) -> dict | None:
    metric, prompt = scope.get("metric"), scope.get("prompt")
    uses, scope_hash = scope.get("uses"), scope.get("scopeHash")
    if (not isinstance(metric, str) or not isinstance(prompt, str)
            or not isinstance(uses, list) or not isinstance(scope_hash, str)):
        return None
    base = _base_table(uses, by_id)
    grain = base.get("grain", {}).get("text", "") if isinstance(base, dict) else ""
    branch = chosen_branch.get(scope_hash)
    return {
        "name": metric,
        "formula": prompt,
        "grain": grain if isinstance(grain, str) else "",
        "date_role": _date_role(uses, by_id),
        "unit": "",
        "components": _components(uses),
        "confirmed_by": "user" if isinstance(branch, str) and branch else None,
        "scopeHash": scope_hash,
    }


def _column_pairs(hop: dict) -> list[tuple[str, str]]:
    """One entry per key column; a composite key keeps its own hop rate."""
    from_columns = hop.get("fromColumns")
    to_columns = hop.get("toColumns")
    if not isinstance(from_columns, list) or not isinstance(to_columns, list):
        return []
    if not from_columns or len(from_columns) != len(to_columns):
        return []
    return [(from_column, to_column) for from_column, to_column in zip(from_columns, to_columns)
            if isinstance(from_column, str) and from_column
            and isinstance(to_column, str) and to_column]


def _remember(found: dict, entry: dict) -> None:
    """Dedupe by the four names; the strongest evidence keeps the entry."""
    identity = (entry["fromTable"], entry["fromColumn"], entry["toTable"], entry["toColumn"])
    current = found.get(identity)
    if current is None or _ORIGIN_RANK[entry["origin"]] > _ORIGIN_RANK[current["origin"]]:
        found[identity] = entry


def _path_entries(lookup: dict, answer: dict, relationships: dict,
                  by_id: dict[str, dict], found: dict) -> None:
    path = next((entry for entry in lookup.get("paths", [])
                 if isinstance(entry, dict) and entry.get("pathId") == answer.get("pathId")), None)
    if path is None:
        return
    hops = []
    for hop_id in path.get("hops", []):
        hop = relationships.get(hop_id)
        if not isinstance(hop, dict) or hop.get("matchRate") is None:
            return
        from_table = _table_name(by_id, hop.get("fromTable"))
        to_table = _table_name(by_id, hop.get("toTable"))
        rate = hop.get("matchRate")
        pairs = _column_pairs(hop)
        if (from_table is None or to_table is None or not pairs
                or not isinstance(rate, (int, float)) or isinstance(rate, bool)):
            return
        hops.append((from_table, to_table, float(rate), pairs))
    origin = "auto" if answer.get("by") == "auto" else "confirmed"
    for from_table, to_table, rate, pairs in hops:
        for from_column, to_column in pairs:
            _remember(found, {"fromTable": from_table, "fromColumn": from_column,
                              "toTable": to_table, "toColumn": to_column,
                              "matchRate": rate, "origin": origin})


def _manual_entry(lookup: dict, answer: dict, joins: dict,
                  by_id: dict[str, dict], found: dict) -> None:
    entry = joins.get(lookup.get("key"))
    measured = entry.get("measured") if isinstance(entry, dict) else None
    rate = measured.get("matchRate") if isinstance(measured, dict) else None
    from_table = _table_name(by_id, lookup.get("fromTable"))
    to_table = _table_name(by_id, lookup.get("toTable"))
    from_column, to_column = answer.get("fromColumn"), answer.get("toColumn")
    if (from_table is None or to_table is None or not isinstance(rate, (int, float))
            or isinstance(rate, bool) or not isinstance(from_column, str) or not from_column
            or not isinstance(to_column, str) or not to_column):
        return
    _remember(found, {"fromTable": from_table, "fromColumn": from_column,
                      "toTable": to_table, "toColumn": to_column,
                      "matchRate": float(rate), "origin": "manual"})


def _relationships(scopes: list[dict], data_model: dict, joins: dict,
                   by_id: dict[str, dict]) -> list[dict]:
    relationships = {relationship["id"]: relationship
                     for relationship in data_model.get("relationships", [])
                     if isinstance(relationship, dict) and isinstance(relationship.get("id"), str)}
    found: dict[tuple[str, str, str, str], dict] = {}
    for scope in scopes:
        for lookup in scope.get("joins", []):
            if not isinstance(lookup, dict):
                continue
            answer = lookup.get("answer")
            if not isinstance(answer, dict):
                continue
            if answer.get("kind") == "path":
                _path_entries(lookup, answer, relationships, by_id, found)
            elif answer.get("kind") == "manual":
                _manual_entry(lookup, answer, joins, by_id, found)
    return [found[key] for key in sorted(found)]


def _type_fixes(scopes: list[dict], data_model: dict) -> list[dict]:
    used = {(use.get("tableId"), use.get("column")) for scope in scopes
            for use in scope.get("uses", []) if isinstance(use, dict)}
    result, seen = [], set()
    for warning in data_model.get("warnings", []):
        if not isinstance(warning, dict):
            continue
        fix_kind, column = warning.get("fixKind"), warning.get("column")
        if fix_kind not in FIX_KINDS or not isinstance(column, str) or not column:
            continue
        columns = warning.get("columns")
        columns = columns if isinstance(columns, list) and columns else [column]
        if not any((warning.get("tableId"), name) in used for name in columns):
            continue
        table = warning.get("tableName")
        culture = warning.get("culture") if fix_kind == "to_date" else None
        identity = (table, column, fix_kind, culture)
        if not isinstance(table, str) or not table or identity in seen:
            continue
        seen.add(identity)
        result.append({"table": table, "column": column, "fixKind": fix_kind, "culture": culture})
    return result


def _decisions(value) -> list[dict]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 40:
        raise ValueError("powerBiHandoff decisions are invalid")
    result = []
    for item in value:
        if (not isinstance(item, dict) or set(item) != {"type", "table", "column", "choice"}
                or item["type"] not in _CARD_TYPES
                or not all(isinstance(item[key], str) and item[key] and len(item[key]) <= 128
                           for key in ("type", "table", "choice"))
                or (item["column"] is not None and (not isinstance(item["column"], str)
                                                    or not item["column"] or len(item["column"]) > 128))):
            raise ValueError("powerBiHandoff decisions are invalid")
        result.append(deepcopy(item))
    return result


def _measure(scope_hash, decisions, controls) -> dict | None:
    control = (controls or {}).get(scope_hash)
    if not isinstance(control, dict):
        return None
    table, column = control.get("table"), control.get("column")
    if (not isinstance(table, str) or not table or len(table) > 512
            or not isinstance(column, str) or not column or len(column) > 512):
        return None
    return {"table": table, "column": column, "aggregation": "sum",
            "conditions": [{"type": item["type"], "column": item["column"],
                            "choice": item["choice"]}
                           for item in decisions if item["table"] == table]}


def build_powerbi_handoff(snapshot_hash, data_model, scopes, joins, chosen_branch,
                          decisions=None, controls=None) -> dict | None:
    """→ the closed `powerBiHandoff` of contract §8, or `None` when no plan exists.

    `scopes` holds the problem scopes that already have a plan in this session;
    `chosen_branch` maps a scope hash to its frozen branch id. Nothing here is
    persisted or sent to Codex, and no cell value can enter the result.
    """
    if not isinstance(snapshot_hash, str) or not snapshot_hash:
        return None
    if not isinstance(data_model, dict) or not isinstance(scopes, list) or not scopes:
        return None
    by_id = _tables_by_id(data_model)
    decided = _decisions(decisions)
    chosen = chosen_branch if isinstance(chosen_branch, dict) else {}
    join_answers = joins if isinstance(joins, dict) else {}
    kpis, seen, planned = [], set(), []
    for scope in scopes:
        if not isinstance(scope, dict):
            continue
        scope_hash = scope.get("scopeHash")
        if not isinstance(scope_hash, str) or not scope_hash or scope_hash in seen:
            continue
        kpi = _kpi(scope, by_id, chosen)
        if kpi is None:
            continue
        seen.add(scope_hash)
        kpi["measure"] = _measure(scope_hash, decided, controls)
        kpis.append(kpi)
        planned.append(scope)
    if not kpis:
        return None
    return {
        "schemaVersion": SCHEMA_VERSION,
        "snapshotHash": snapshot_hash,
        "relationships": _relationships(planned, data_model, join_answers, by_id),
        "kpis": kpis,
        "typeFixes": _type_fixes(planned, data_model),
        "decisions": decided,
    }

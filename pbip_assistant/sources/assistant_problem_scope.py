"""Derived, deterministic problem-scope engine (feature 007, T721).

Pure module: no I/O, no AI, no network. It never mutates its inputs and never
takes part in `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`
or any planning hash. Rules: spec 007 §6.4 and the closed contract
`specs/007-understand-data-redesign/contracts/data-model.md` §5–§6.

`answers` maps a `JoinLookup.key` to `{"answer": Answer, "scopeHash": str | None}`.
A saved path answer is reused while its path is still offered; a saved choice
carries the `scopeHash` of the problem statement it was made for, because the
same table pair can mean something else in another statement.
"""

from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
import json

from pbip_assistant.errors import InputError

from .assistant_data_model import HIGH_MATCH_RATE, MAX_DATA_MODEL_COLUMNS
from .assistant_ingest import canonical_hash


MAX_PATH_HOPS = 3
MAX_SCOPE_USES = 40
MAX_SCOPE_BYTES = 64 * 1024
MAX_SCOPE_METRIC_CHARS = 120
MAX_SCOPE_COLUMNS = MAX_DATA_MODEL_COLUMNS
MAX_CARD_HINTS = 20
_CARD_HINT_TYPES = ("missing_link", "negative", "zero", "formula", "blank_number")
_TABLE_WIDE_HINTS = ("negative", "formula")
_KIND_ROLES = {"event": "fact", "snapshot": "fact", "lookup": "dim", "bridge": "bridge"}
_ANSWER_KINDS = ("path", "none", "manual")


def _payload_size(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _columns(table: dict, pending: set, number_columns: set) -> list[dict]:
    result = []
    for column in table["columns"][:MAX_SCOPE_COLUMNS]:
        identity = (table["tableId"], column["name"])
        kind = (column.get("suggestedKind")
                or ("number" if identity in number_columns else column["kind"]))
        result.append({"name": column["name"], "kind": kind,
                       "pendingFix": identity in pending})
    return result


def scope_payload(prompt: str, data_model: dict) -> dict:
    """Build the closed allowlist sent to the first AI call (contract §5).

    Only structure travels: names, kinds, row counts, grain and measured
    relationships. No cell value, sample row or path can enter this object.
    """
    names = {table["tableId"]: table["name"] for table in data_model["tables"]}
    pending = {(warning["tableId"], column)
               for warning in data_model.get("warnings", []) if warning["level"] == 1
               for column in warning["columns"]}
    number_columns = {(warning["tableId"], column)
                      for warning in data_model.get("warnings", [])
                      if warning["code"] == "DQ_NUMBER_AS_TEXT"
                      for column in warning["columns"]}
    tables = [{"name": table["name"], "kind": table["kind"], "rowCount": table["rowCount"],
               "grain": list(table["grain"]["keys"]),
               "columns": _columns(table, pending, number_columns)}
              for table in data_model["tables"]]
    relationships = []
    for relationship in data_model["relationships"]:
        from_name = names.get(relationship["fromTable"])
        to_name = names.get(relationship["toTable"])
        if from_name is None or to_name is None:
            continue
        relationships.append({
            "from": f"{from_name}.{' + '.join(relationship['fromColumns'])}",
            "to": f"{to_name}.{' + '.join(relationship['toColumns'])}",
            "confidence": relationship["confidence"],
        })
    payload = {"prompt": prompt, "tables": tables, "relationships": relationships}
    if _payload_size(payload) > MAX_SCOPE_BYTES:
        raise InputError("REQUEST_LIMIT", "problemScope", "Gói gửi vượt giới hạn dung lượng.")
    return payload


def _path(hops: list[dict]) -> dict:
    identifiers = [hop["id"] for hop in hops]
    rate = Decimal(1)
    for hop in hops:
        if hop["status"] == "unmeasured" or hop["matchRate"] is None:
            rate = Decimal(0)
            break
        rate *= Decimal(str(hop["matchRate"]))
    return {
        "pathId": "jp_" + canonical_hash(identifiers)[7:19],
        "hops": identifiers,
        "via": [hop["toTable"] for hop in hops[:-1]],
        "confidence": "medium" if any(hop["confidence"] == "medium" for hop in hops) else "high",
        "matchRate": float(rate.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)),
    }


def _paths(data_model: dict, source: str, target: str, used_tables: set[str]) -> list[dict]:
    """Shortest source→target paths, at most `MAX_PATH_HOPS` hops (spec §6.4)."""
    adjacency: dict[str, list[dict]] = defaultdict(list)
    for relationship in data_model["relationships"]:
        adjacency[relationship["fromTable"]].append(relationship)
    found: list[list[dict]] = []

    def walk(table: str, visited: set[str], hops: list[dict]) -> None:
        if len(hops) >= MAX_PATH_HOPS:
            return
        for relationship in adjacency[table]:
            next_table = relationship["toTable"]
            if next_table in visited:
                continue
            extended = hops + [relationship]
            if next_table == target:
                found.append(extended)
            else:
                walk(next_table, visited | {next_table}, extended)

    walk(source, {source}, [])
    if not found:
        return []
    shortest = min(len(hops) for hops in found)
    paths = [hops for hops in found if len(hops) == shortest]
    preferred = [hops for hops in paths if all(hop["toTable"] in used_tables for hop in hops[:-1])]
    if preferred:
        paths = preferred
    return sorted((_path(hops) for hops in paths),
                  key=lambda path: (-path["matchRate"], path["pathId"]))


def _state(paths: list[dict]) -> str:
    if not paths:
        return "manual"
    if len(paths) > 1:
        return "choose"
    path = paths[0]
    if path["confidence"] == "high" and Decimal(str(path["matchRate"])) >= HIGH_MATCH_RATE:
        return "info"
    return "ask"


def _lookup_key(from_table: str, to_table: str) -> str:
    return "jl_" + canonical_hash([from_table, to_table])[7:19]


def _has_column(table: dict | None, column: object) -> bool:
    return (table is not None and isinstance(column, str)
            and any(entry["name"] == column for entry in table["columns"]))


def _answer_is_valid(lookup: dict, answer: dict, by_id: dict[str, dict]) -> bool:
    kind = answer.get("kind")
    if kind == "none":
        return True
    if kind == "path":
        return any(path["pathId"] == answer.get("pathId") for path in lookup["paths"])
    if kind == "manual":
        return (_has_column(by_id.get(lookup["fromTable"]), answer.get("fromColumn"))
                and _has_column(by_id.get(lookup["toTable"]), answer.get("toColumn")))
    return False


def _prune(lookups: list[dict]) -> list[dict]:
    """Drop lookups whose target is an intermediate table of another unique path."""
    intermediate: set[str] = set()
    for lookup in lookups:
        if lookup["state"] in ("info", "ask") and len(lookup["paths"]) == 1:
            intermediate.update(lookup["paths"][0]["via"])
    return [lookup for lookup in lookups if lookup["toTable"] not in intermediate]


def _extra_warnings(data_model: dict, used_tables: set[str]) -> list[dict]:
    return [{"code": "DW_SNAPSHOT_SUM", "level": 1, "tableId": table["tableId"],
             "tableName": table["name"],
             "message": f"{table['name']} có thể là số chụp theo ngày; cộng dồn qua các ngày sẽ sai."}
            for table in data_model["tables"]
            if table["tableId"] in used_tables
            and (table["kind"] == "snapshot" or table["grain"]["confidence"] == "unknown")]


def _scope_warnings(data_model: dict, uses: list[dict]) -> list[str]:
    pairs = {(use["tableId"], use["column"]) for use in uses}
    return [warning["id"] for warning in data_model["warnings"]
            if warning["level"] in (1, 2)
            and any((warning["tableId"], column) in pairs for column in warning["columns"])]


def _card_hints(response: dict, uses: list[dict], by_name: dict) -> list[dict]:
    """Filter the AI card hints against the measured scope (BD-T04)."""
    requested = response.get("cardHints")
    if requested is None:
        return []
    if not isinstance(requested, list) or len(requested) > MAX_CARD_HINTS:
        raise InputError("INVALID_REQUEST", "cardHints", "Danh sách gợi ý thẻ không hợp lệ.")
    used_tables = {use["tableId"] for use in uses}
    used_pairs = {(use["tableId"], use["column"]) for use in uses}
    hints: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for item in requested:
        if not isinstance(item, dict) or set(item) != {"type", "table", "column"}:
            raise InputError("INVALID_REQUEST", "cardHints", "Mục gợi ý thẻ không hợp lệ.")
        kind, column = item["type"], item["column"]
        if not isinstance(kind, str) or not isinstance(item["table"], str):
            raise InputError("INVALID_REQUEST", "cardHints", "Mục gợi ý thẻ không hợp lệ.")
        if column is not None and not isinstance(column, str):
            raise InputError("INVALID_REQUEST", "cardHints", "Mục gợi ý thẻ không hợp lệ.")
        table = by_name.get(item["table"])
        if table is None or kind not in _CARD_HINT_TYPES:
            continue
        if kind in _TABLE_WIDE_HINTS:
            if table["tableId"] not in used_tables:
                continue
            if column is not None and not _has_column(table, column):
                continue
        elif not isinstance(column, str) or (table["tableId"], column) not in used_pairs:
            continue
        identity = (kind, table["tableId"], column or "")
        if identity in seen:
            continue
        seen.add(identity)
        hints.append({"type": kind, "table": table["name"], "column": column})
    return hints


def build_problem_scope(prompt: str, response: dict, data_model: dict,
                        answers: dict, origin: str = "ai") -> dict | None:
    """→ the `problemScope` of contract §5, or `None` when nothing survived."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise InputError("INVALID_REQUEST", "prompt", "Đề bài không được để trống.")
    if data_model is None:
        raise InputError("INVALID_REQUEST", "dataModel", "Chưa có số đo cấu trúc để xác định phạm vi.")
    metric = response.get("metric") if isinstance(response, dict) else None
    if not isinstance(metric, str) or not metric or len(metric) > MAX_SCOPE_METRIC_CHARS:
        raise InputError("INVALID_REQUEST", "metric", "Tên chỉ số không hợp lệ.")
    requested = response.get("uses")
    if not isinstance(requested, list):
        raise InputError("INVALID_REQUEST", "uses", "Danh sách bảng và cột không hợp lệ.")
    if len(requested) > MAX_SCOPE_USES:
        raise InputError("REQUEST_LIMIT", "uses", "Gói phạm vi vượt quá 40 mục.")
    by_name = {table["name"]: table for table in data_model["tables"]}
    by_id = {table["tableId"]: table for table in data_model["tables"]}
    uses: list[dict] = []
    seen: set[tuple[str, str]] = set()
    dropped = 0
    for item in requested:
        if not isinstance(item, dict):
            raise InputError("INVALID_REQUEST", "uses", "Mục bảng và cột không hợp lệ.")
        table = by_name.get(item.get("table"))
        column = item.get("column")
        if not _has_column(table, column):
            dropped += 1
            continue
        identity = (table["tableId"], column)
        if identity in seen:
            continue
        seen.add(identity)
        uses.append({"tableId": table["tableId"], "table": table["name"], "column": column})
    if not uses:
        return None
    counts: dict[str, int] = defaultdict(int)
    for use in uses:
        counts[use["tableId"]] += 1
    event_tables = [table_id for table_id in counts if by_id[table_id]["kind"] in ("event", "snapshot")]
    base = min(event_tables or list(counts),
               key=lambda table_id: (-counts[table_id], -by_id[table_id]["rowCount"], table_id))
    used_tables = set(counts)
    lookups = [{"key": _lookup_key(base, target), "fromTable": base, "toTable": target,
                "state": "manual", "paths": [], "answer": None}
               for target in sorted(used_tables - {base})]
    for lookup in lookups:
        lookup["paths"] = _paths(data_model, base, lookup["toTable"], used_tables)
        lookup["state"] = _state(lookup["paths"])
        if lookup["state"] == "info":
            lookup["answer"] = {"kind": "path", "pathId": lookup["paths"][0]["pathId"],
                                "by": "auto"}
    lookups = _prune(lookups)
    scope_hash = canonical_hash({"prompt": prompt, "metric": metric, "uses": uses,
                                 "snapshotHash": data_model["snapshotHash"],
                                 "dataModelHash": data_model["dataModelHash"]})
    for lookup in lookups:
        entry = (answers or {}).get(lookup["key"])
        if not isinstance(entry, dict):
            continue
        answer = entry.get("answer")
        if not isinstance(answer, dict) or not _answer_is_valid(lookup, answer, by_id):
            continue
        if entry.get("scopeHash") is not None and entry["scopeHash"] != scope_hash:
            continue
        lookup["state"] = "info"
        lookup["answer"] = dict(answer)
    return {
        "prompt": prompt,
        "metric": metric,
        "uses": uses,
        "dropped": dropped,
        "joins": lookups,
        "warnings": _scope_warnings(data_model, uses),
        "extraWarnings": _extra_warnings(data_model, used_tables),
        "cardHints": _card_hints(response, uses, by_name),
        "origin": origin,
        "scopeHash": scope_hash,
    }


def apply_answer(scope: dict, data_model: dict, key: str, answer: dict,
                 measured: dict | None) -> dict:
    """→ a new scope with the user's answer stored on one `JoinLookup` (contract §6)."""
    result = deepcopy(scope)
    lookup = next((entry for entry in result["joins"] if entry["key"] == key), None)
    if lookup is None:
        raise InputError("INVALID_REQUEST", "key", "Không tìm thấy cặp bảng cần nối trong phạm vi này.")
    if not isinstance(answer, dict) or answer.get("kind") not in _ANSWER_KINDS:
        raise InputError("INVALID_REQUEST", "answer", "Câu trả lời quan hệ không hợp lệ.")
    by_id = {table["tableId"]: table for table in data_model["tables"]}
    kind = answer["kind"]
    if kind == "path":
        path_id = answer.get("pathId")
        if not any(path["pathId"] == path_id for path in lookup["paths"]):
            raise InputError("INVALID_REQUEST", "answer.pathId",
                             "Đường nối không thuộc lựa chọn hiện tại.")
        lookup["state"] = "info"
        lookup["answer"] = {"kind": "path", "pathId": path_id, "by": "user"}
        return result
    if kind == "none":
        lookup["state"] = "info"
        lookup["answer"] = {"kind": "none"}
        return result
    from_column = answer.get("fromColumn")
    to_column = answer.get("toColumn")
    if (not _has_column(by_id.get(lookup["fromTable"]), from_column)
            or not _has_column(by_id.get(lookup["toTable"]), to_column)):
        raise InputError("INVALID_REQUEST", "answer", "Cột chọn tay không thuộc hai bảng của cặp nối.")
    if measured is None:
        reason = "unmeasured"
    elif not measured.get("targetUnique"):
        reason = "target_not_unique"
    elif not measured.get("matched"):
        reason = "no_overlap"
    else:
        reason = None
    if reason is not None:
        raise InputError("AF_RELATIONSHIP_REJECTED", key, reason)
    lookup["state"] = "info"
    lookup["answer"] = {"kind": "manual", "fromColumn": from_column, "toColumn": to_column}
    return result


def confirmed_joins(scope: dict) -> dict:
    """→ every confirmed hop plus the pairs the user declined (contract §6).

    A path hop is `{"from": <fromTable>, "to": <toTable>, "by": "auto"|"user"}`;
    a manual hop names its columns as `{"from": "<tableId>.<column>", ...}`.
    """
    joins: list[dict] = []
    declined: list[list[str]] = []
    for lookup in scope["joins"]:
        answer = lookup.get("answer")
        if not isinstance(answer, dict):
            continue
        kind = answer.get("kind")
        if kind == "none":
            declined.append([lookup["fromTable"], lookup["toTable"]])
        elif kind == "manual":
            joins.append({"from": f"{lookup['fromTable']}.{answer['fromColumn']}",
                          "to": f"{lookup['toTable']}.{answer['toColumn']}", "by": "manual"})
        elif kind == "path":
            path = next((entry for entry in lookup["paths"]
                         if entry["pathId"] == answer.get("pathId")), None)
            if path is None:
                continue
            tables = [lookup["fromTable"]] + list(path["via"]) + [lookup["toTable"]]
            joins.extend({"from": tables[index], "to": tables[index + 1],
                          "by": answer.get("by", "user")}
                         for index in range(len(path["hops"])))
    return {"joins": joins, "none": declined}


def required_fixes(scope: dict, data_model: dict) -> list[dict]:
    """→ the automatic fixes of the scope warnings, in `dataModel.warnings` order."""
    warnings = {warning["id"]: warning for warning in data_model["warnings"]}
    fixes = []
    for warning_id in scope["warnings"]:
        warning = warnings.get(warning_id)
        if warning is None or warning["fixKind"] == "none":
            continue
        fix = {"table": warning["tableName"], "column": warning["column"],
               "fixKind": warning["fixKind"]}
        if warning["fixKind"] == "to_date":
            fix["culture"] = warning.get("culture")
        fixes.append(fix)
    return fixes


def _split_reference(reference: str) -> tuple[str, str]:
    table, _, column = reference.partition(".")
    return table, column


def planner_understand(data_model: dict, understand: dict, joins: dict) -> dict:
    """→ the planner's `understand` block for a scoped session (contract §6)."""
    relationships = [{
        "id": relationship["id"],
        "fromTable": relationship["fromTable"], "toTable": relationship["toTable"],
        "fromColumns": list(relationship["fromColumns"]),
        "toColumns": list(relationship["toColumns"]),
        "cardinality": "N:1",
        "status": "auto" if relationship["confidence"] == "high" else "needs_confirm",
        "fanOutRisk": "none",
    } for relationship in data_model["relationships"] if relationship["status"] == "measured"]
    table_ids = {table["tableId"] for table in data_model["tables"]}
    for join in joins.get("joins", []):
        if join.get("by") != "manual":
            continue
        from_table, from_column = _split_reference(join["from"])
        to_table, to_column = _split_reference(join["to"])
        if from_table not in table_ids or to_table not in table_ids:
            continue
        relationships.append({
            "id": "dr_" + canonical_hash(
                [from_table, to_table, [from_column], [to_column]])[7:19],
            "fromTable": from_table, "toTable": to_table,
            "fromColumns": [from_column], "toColumns": [to_column],
            "cardinality": "N:1", "status": "confirmed", "fanOutRisk": "none",
        })
    roles = [{"tableId": table["tableId"], "structural": _KIND_ROLES[table["kind"]],
              "confidence": 1.0 if table["measuredOn"]["mode"] == "full" else 0.5,
              "status": "auto"}
             for table in data_model["tables"] if table["kind"] in _KIND_ROLES]
    return {"roles": roles, "relationships": relationships,
            "assumptions": deepcopy(understand.get("assumptions", [])),
            "warnings": deepcopy(understand.get("warnings", []))}

"""Build the derived `dataModel` from streaming counters (feature 012, T015).

Mirrors `assistant_data_model.build_data_model` on the counters gathered by
`profile.TableAccumulator`: grain, relationships, warnings, table kinds and the
column descriptions.  No measured row is retained.

Grain keeps the legacy budget arithmetic and, when the budget does not cut,
verifies two- and three-column combinations by re-reading the source once per
level into a temp sqlite table of composite 64-bit hashes.  Relationships are
measured on every row with the full target key set: a column past the 50,000
distinct-value switch contributes its sqlite hash counts, so a wide key is
neither dropped nor counted as a miss.

Remaining bound (documented in acceptance.md): a relationship whose source side
needs more than one column is not measured from per-column counters.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import combinations
from math import comb
import os
import sqlite3
import tempfile

from pbip_assistant.sources.assistant_data_model import (
    HIGH_MATCH_RATE, KEY_EVALUATION_BUDGET, MAX_DATA_MODEL_COLUMNS, MAX_KEY_COLUMNS,
    MIN_MATCH_RATE, MISSING_LEVEL2_RATE,
    _DATETIME_TEXT_FIX, _DATE_UNPROVEN_FIX, _FIXES, _LEVELS, _MISSING_CODE_FIX,
    _grain, _identifier_name, _new_warning, _rate, _source_columns, _summary,
    data_model_hash,
)
from pbip_assistant.sources.assistant_cells import NUMBER_RE
from pbip_assistant.sources.assistant_ingest import canonical_hash
from pbip_assistant.sources.stream.profile import compact, hash64, sqlite_int


GRAIN_BATCH = 20_000
GRAIN_CHECK_ROWS = 5_000


def _find_grain(accumulator, columns: list[dict], budget: int) -> dict:
    if not accumulator.rows:
        return _grain([], "unknown", "empty")
    measured = (columns[0]["filled"] + columns[0]["empty"]) if columns else accumulator.rows
    confidence = "high" if measured == accumulator.rows else "low"
    candidates = [(index, profile) for index, profile in enumerate(columns)
                  if profile["empty"] == 0 and profile["distinct"] > 1]
    singles = [(index, profile) for index, profile in candidates if profile["unique"]]
    if singles:
        _, chosen = min(singles, key=lambda item: not _identifier_name(item[1]["name"]))
        return _grain([chosen["name"]], confidence, "found")
    cumulative = 0
    cut = False
    checked: list[int] = []
    for level in range(1, min(MAX_KEY_COLUMNS, len(candidates)) + 1):
        cost = comb(len(candidates), level) * measured * level
        if cumulative + cost > budget:
            cut = True
            break
        cumulative += cost
        checked.append(level)
    found = _composite_grain(accumulator, [profile["name"] for _, profile in candidates],
                             [level for level in checked if level > 1], measured)
    if found:
        return _grain(found, confidence, "found")
    return _grain([], "unknown", "budget" if cut else "no_key_within_3")


def _composite_grain(accumulator, names: list[str], levels: list[int], measured: int) -> list[str]:
    reopen = getattr(accumulator, "reopen", None)
    if not levels or reopen is None or measured <= 0:
        return []
    indexes = [accumulator.header.index(name) for name in names]
    for level in levels:
        found = _unique_combination(accumulator, indexes, level, measured, reopen)
        if found:
            return found
    return []


def _unique_combination(accumulator, indexes: list[int], level: int, measured: int,
                        reopen) -> list[str]:
    """First header-order combination whose values are unique, in bounded memory."""
    combos = list(combinations(indexes, level))
    handle, path = tempfile.mkstemp(prefix="f012-grain-", suffix=".sqlite")
    os.close(handle)
    connection = None
    try:
        connection = sqlite3.connect(path)
        connection.execute("PRAGMA journal_mode=OFF")
        connection.execute("PRAGMA synchronous=OFF")
        connection.execute("PRAGMA cache_size=-8192")
        connection.execute("CREATE TABLE seen (combo INTEGER, key INTEGER, "
                           "PRIMARY KEY (combo, key)) WITHOUT ROWID")
        cursor = connection.cursor()
        alive = list(range(len(combos)))
        pending: list[tuple[int, int]] = []
        rows = 0
        for values in reopen():
            rows += 1
            for combo in alive:
                pending.append((combo, sqlite_int(hash64(
                    compact([values[index] for index in combos[combo]])))))
            checkpoint = rows % GRAIN_CHECK_ROWS == 0
            # The distinct count must include every key through the current row.
            if checkpoint or len(pending) >= GRAIN_BATCH:
                cursor.executemany("INSERT OR IGNORE INTO seen(combo,key) VALUES(?,?)", pending)
                pending = []
            if checkpoint:
                alive = [combo for combo in alive if _seen(cursor, combo) == rows]
                if not alive:
                    return None
        if pending:
            cursor.executemany("INSERT OR IGNORE INTO seen(combo,key) VALUES(?,?)", pending)
        if rows != measured:
            return None
        for combo in range(len(combos)):
            if _seen(cursor, combo) == rows:
                return [accumulator.header[index] for index in combos[combo]]
        return None
    finally:
        if connection is not None:
            connection.close()
        try:
            os.unlink(path)
        except OSError:
            pass


def _seen(cursor, combo: int) -> int:
    return int(cursor.execute(
        "SELECT COUNT(*) FROM seen WHERE combo = ?", (combo,)).fetchone()[0])


def _target_keys(accumulator, keys: list[str]):
    indexes = [accumulator.header.index(key) for key in keys]
    if len(keys) != 1:
        return indexes, None, False
    column = accumulator.columns[indexes[0]]
    unique = (accumulator.rows > 0 and column.filled == accumulator.rows
              and column.distinct == column.filled)
    return indexes, column.value_index(), unique


def _count_matches(accumulator, from_columns: list[str], target) -> int:
    if len(from_columns) != 1 or target is None:
        return 0
    column = accumulator.columns[accumulator.header.index(from_columns[0])]
    return target.split(column.iter_counts())[0]


def _relationship(from_table, from_columns, to_table, to_columns, confidence,
                  matched, match_rate, total, status) -> dict:
    return {
        "id": "dr_" + canonical_hash(
            [from_table.table_id, to_table.table_id, list(from_columns), list(to_columns)])[7:19],
        "fromTable": from_table.table_id, "fromColumns": list(from_columns),
        "toTable": to_table.table_id, "toColumns": list(to_columns),
        "confidence": confidence, "matchRate": match_rate, "matched": matched,
        "total": total, "status": status,
    }


def _relationships(ordered, profiles: dict[str, dict], grains: dict[str, dict]) -> list[dict]:
    targets = {table.table_id: _target_keys(table, grains[table.table_id]["keys"])
               for table in ordered if grains[table.table_id]["keys"]}
    candidates = []
    for from_table in ordered:
        for to_table in ordered:
            keys = grains[to_table.table_id]["keys"]
            if from_table.table_id == to_table.table_id or not keys:
                continue
            for from_columns in _source_columns({"header": from_table.header}, keys):
                candidates.append((from_table, from_columns, to_table, keys))
    candidates.sort(key=lambda item: (item[0].table_id, item[2].table_id, item[1], item[3]))
    relationships = []
    for from_table, from_columns, to_table, to_columns in candidates:
        measured_rows = profiles[from_table.table_id]["measuredRows"]
        _, target, _ = targets[to_table.table_id]
        matched = _count_matches(from_table, from_columns, target)
        total = measured_rows
        rate = Decimal(matched) / Decimal(total) if total else Decimal(0)
        if rate < MIN_MATCH_RATE:
            continue
        relationships.append(_relationship(
            from_table, from_columns, to_table, to_columns,
            "high" if rate >= HIGH_MATCH_RATE else "medium",
            matched, _rate(matched, total), total, "measured"))
    return relationships


def _date_text_fix(finding: dict, accumulator, column_name: str) -> tuple[str, str, str | None]:
    shapes = (finding.get("dateEvidence") or {}).get("shapes") or []
    culture = None
    if len(shapes) == 1 and shapes[0].get("separator") == "/":
        culture = {"DMY": "en-GB", "MDY": "en-US"}.get(shapes[0].get("order"))
    column = accumulator.columns[accumulator.header.index(column_name)]
    if column.date_text_time:
        return _DATETIME_TEXT_FIX[0], _DATETIME_TEXT_FIX[1], None
    if culture is None:
        return _DATE_UNPROVEN_FIX[0], _DATE_UNPROVEN_FIX[1], None
    shape = shapes[0]
    if shape["order"] == "DMY":
        direction, proof = "ngày trước, tháng sau", shape["dayFirst"]
    else:
        direction, proof = "tháng trước, ngày sau", shape["monthFirst"]
    return (f"Máy tự chuyển sang ngày trên bản sao lúc tính (đọc {direction} theo "
            f"{proof} ô đã chứng minh). Dữ liệu gốc không đổi.", "to_date", culture)


def _finding_style(finding: dict, accumulator) -> tuple[int, str, str, str | None]:
    code = finding["code"]
    if code == "DQ_DUPLICATE_ROW":
        return 2, *_FIXES[code], None
    if code == "DQ_MISSING_VALUE":
        if _is_code_name(finding["column"]):
            return 1, *_MISSING_CODE_FIX, None
        level = 2 if (finding["total"] and Decimal(finding["count"]) / Decimal(finding["total"])
                      > MISSING_LEVEL2_RATE) else 3
        return level, *_FIXES[code], None
    if code == "DQ_DATE_AS_TEXT":
        return 1, *_date_text_fix(finding, accumulator, finding["column"])
    if code == "DQ_NUMBER_AS_TEXT":
        style = (finding.get("numberEvidence") or {}).get("style")
        if style in ("A", "B"):
            return 1, 'Bấm "Đổi sang số" để ghi giá trị số vào đúng các ô này.', "none", None
        return 1, "Máy chưa đủ căn cứ để biết dấu nào là dấu thập phân. Hãy sửa tại nguồn.", "none", None
    return _LEVELS[code], *_FIXES[code], None


def _is_code_name(name: str) -> bool:
    normalized = "".join(character for character in name.lower() if character.isalnum())
    return normalized.endswith(("id", "code", "no"))


def _warnings(ordered, accumulators: dict[str, object], data_profile: dict) -> list[dict]:
    profiles = {entry["tableId"]: entry for entry in data_profile["tables"]}
    warnings = []
    for finding in data_profile["findings"]:
        accumulator = accumulators[finding["tableId"]]
        level, fix, fix_kind, culture = _finding_style(finding, accumulator)
        warnings.append({
            "id": "dw_" + canonical_hash(
                [finding["code"], finding["tableId"], finding["column"]])[7:31],
            "code": finding["code"], "level": level,
            "tableId": finding["tableId"], "tableName": finding["tableName"],
            "column": finding["column"], "columns": list(finding["columns"]),
            "count": finding["count"], "total": finding["total"],
            "message": finding["sentence"], "fix": fix, "fixKind": fix_kind,
            "culture": culture, "dateEvidence": finding.get("dateEvidence"),
            "sourceFindingId": finding["id"],
        })
    for accumulator in ordered:
        warnings.extend(_derived_warnings(accumulator, profiles[accumulator.table_id],
                                          data_profile["findings"]))
    warnings.sort(key=lambda warning: (warning["level"], -warning["count"], warning["tableId"],
                                       warning["column"] or "", warning["code"]))
    return warnings


def _outlier_count_histogram(values: dict[Decimal, int]) -> int:
    ordered = sorted(values)
    total = sum(values.values())
    if total < 4:
        return 0

    def kth(position: int) -> Decimal:
        seen = 0
        for value in ordered:
            seen += values[value]
            if position < seen:
                return value
        return ordered[-1]

    def range_median(start: int, end: int) -> Decimal:
        length = end - start
        middle = start + length // 2
        if length % 2:
            return kth(middle)
        return (kth(middle - 1) + kth(middle)) / 2

    middle = range_median(0, total)
    lower = range_median(0, total // 2)
    upper = range_median((total + 1) // 2, total)
    if upper == lower:
        return 0
    limit = 10 * (upper - lower)
    return sum(count for value, count in values.items() if abs(value - middle) > limit)


def _derived_warnings(accumulator, table_profile: dict, findings: list[dict]) -> list[dict]:
    warnings = []
    measured = table_profile["measuredRows"]
    for index, column in enumerate(table_profile["columns"]):
        if column["distinct"] == 1 and measured >= 2:
            warnings.append(_new_warning(
                "DQ_CONSTANT_COLUMN", accumulator.meta(), column["name"], column["filled"], measured,
                f"{accumulator.name}.{column['name']} là cột hằng số, không dùng phân tích được"))
        if column["kind"] != "number":
            continue
        source = accumulator.columns[index]
        if source.values is None:
            continue
        histogram: dict[Decimal, int] = {}
        for value, count in source.values.items():
            if not NUMBER_RE.fullmatch(value):
                continue
            parsed = Decimal(value)
            histogram[parsed] = histogram.get(parsed, 0) + count
        outliers = _outlier_count_histogram(histogram)
        if outliers:
            warnings.append(_new_warning(
                "DQ_OUTLIER", accumulator.meta(), column["name"], outliers, sum(histogram.values()),
                f"{accumulator.name}.{column['name']}: {outliers} giá trị bất thường"))
    for finding in findings:
        if (finding["code"] != "DQ_RULE_PRODUCT" or finding["tableId"] != accumulator.table_id
                or len(finding["columns"]) != 4):
            continue
        count, total = accumulator.discount_counts(finding["columns"])
        if count:
            warnings.append(_new_warning(
                "DQ_DISCOUNT_OVER_TOTAL", accumulator.meta(), finding["columns"][3], count, total,
                f"{accumulator.name}.{finding['columns'][3]}: {count} dòng có giảm giá lớn hơn "
                f"giá trị trước giảm"))
    return warnings


def _table_kind(accumulator, table_profile: dict, grain: dict, relationships: list[dict],
                warnings: list[dict], row_counts: dict[str, int]) -> str:
    if not accumulator.rows or grain["confidence"] == "unknown":
        return "unknown"
    keys = grain["keys"]
    source_columns = {column for relationship in relationships
                      if relationship["fromTable"] == accumulator.table_id
                      for column in relationship["fromColumns"]}
    if (len(keys) >= 2 and all(key in source_columns for key in keys)
            and not any(column["kind"] == "number" and column["name"] not in keys
                        for column in table_profile["columns"])):
        return "bridge"
    if any(relationship["toTable"] == accumulator.table_id
           and row_counts[relationship["fromTable"]] > row_counts[accumulator.table_id]
           for relationship in relationships):
        return "lookup"
    has_date = (any(column["kind"] in ("date", "datetime") for column in table_profile["columns"])
                or any(warning["code"] == "DQ_DATE_AS_TEXT" and warning["tableId"] == accumulator.table_id
                       for warning in warnings))
    if has_date and any(column["kind"] == "number" and column["name"] not in keys
                        for column in table_profile["columns"]):
        return "event"
    return "unknown"


def _suggested_kind(accumulator, profile: dict, column_warnings: list[dict]) -> str | None:
    codes = {warning["code"] for warning in column_warnings}
    if "DQ_DATE_AS_TEXT" in codes:
        column = accumulator.columns[accumulator.header.index(profile["name"])]
        return "datetime" if column.date_text_time else "date"
    if "DQ_MIXED_TYPE" in codes and profile["kind"] in ("number", "date", "datetime"):
        return profile["kind"]
    return None


def _describe_columns(accumulator, table_profile: dict, grain: dict, warnings: list[dict]) -> list[dict]:
    key_names = set(grain["keys"])
    columns = []
    for profile in table_profile["columns"][:MAX_DATA_MODEL_COLUMNS]:
        name = profile["name"]
        column_warnings = [warning for warning in warnings
                           if warning["tableId"] == accumulator.table_id
                           and name in warning.get("columns", [])]
        flags = []
        if name in key_names:
            flags.append("key")
        elif profile["unique"] and profile["empty"] == 0 and profile["distinct"] > 1:
            flags.append("candidateKey")
        if any(warning["code"] == "DQ_CONSTANT_COLUMN" for warning in column_warnings):
            flags.append("constant")
        columns.append({
            "name": name,
            "kind": profile["kind"],
            "suggestedKind": _suggested_kind(accumulator, profile, column_warnings),
            "summary": _summary(profile),
            "flags": flags,
            "warningIds": [warning["id"] for warning in column_warnings],
        })
    return columns


def build_data_model(accumulators: list, data_profile: dict, *, snapshot_hash: str,
                     key_budget: int = KEY_EVALUATION_BUDGET) -> dict:
    ordered = sorted(accumulators, key=lambda table: table.table_id)
    by_id = {table.table_id: table for table in ordered}
    profiles = {entry["tableId"]: entry for entry in data_profile["tables"]}
    row_counts = {table.table_id: table.rows for table in ordered}
    grains = {table.table_id: _find_grain(table, profiles[table.table_id]["columns"], key_budget)
              for table in ordered}
    relationships = _relationships(ordered, profiles, grains)
    warnings = _warnings(ordered, by_id, data_profile)
    table_entries = []
    for table in ordered:
        table_profile = profiles[table.table_id]
        grain = grains[table.table_id]
        table_entries.append({
            "tableId": table.table_id, "name": table.name,
            "rowCount": table.rows, "columnCount": len(table.header),
            "kind": _table_kind(table, table_profile, grain, relationships, warnings, row_counts),
            "grain": grain,
            "measuredOn": {"mode": "full", "rows": table_profile["measuredRows"]},
            "columns": _describe_columns(table, table_profile, grain, warnings),
        })
    counts = {"tables": len(table_entries), "rows": sum(entry["rowCount"] for entry in table_entries),
              "event": 0, "snapshot": 0, "lookup": 0, "bridge": 0, "unknown": 0,
              "level1": 0, "level2": 0, "level3": 0}
    for entry in table_entries:
        counts[entry["kind"]] += 1
    for warning in warnings:
        counts[f"level{warning['level']}"] += 1
    data_model = {"schemaVersion": "1.0", "snapshotHash": snapshot_hash, "tables": table_entries,
                  "relationships": relationships, "warnings": warnings, "counts": counts}
    data_model["dataModelHash"] = data_model_hash(data_model)
    return data_model

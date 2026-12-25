"""Derived, deterministic `dataModel` engine (feature 007, T703–T704).

Pure module: no I/O, no AI, no network. It never mutates its inputs and never
takes part in `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`
or any planning hash. Rules: spec 007 §6.1–§6.3 and the closed contract
`specs/007-understand-data-redesign/contracts/data-model.md` §1–§4.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations, product
from math import comb
from statistics import median
import re

from .assistant_cells import DATE_TEXT_RE, NUMBER_RE, is_code_name
from .assistant_ingest import canonical_hash
from .assistant_model_view import grain_kind


KEY_EVALUATION_BUDGET = 5_000_000
MAX_KEY_COLUMNS = 3
MAX_DATA_MODEL_COLUMNS = 200
RELATIONSHIP_EVALUATION_BUDGET = 5_000_000
HIGH_MATCH_RATE = Decimal("0.95")
MIN_MATCH_RATE = Decimal("0.5")
MISSING_LEVEL2_RATE = Decimal("0.2")
OUTLIER_IQR_FACTOR = 10

_IDENTIFIER_SUFFIXES = ("id", "key", "code", "no")
_TIME_PART_RE = re.compile(r"[ T]\d{1,2}:\d{2}")
_MISSING_CODE_FIX = (
    "Dòng trống mã được loại khỏi phép tính trên bản sao; số dòng bị loại được ghi trên thẻ kế hoạch.",
    "drop_blank_key")
_DATE_UNPROVEN_FIX = (
    "Cột có nhiều cách viết ngày hoặc chưa rõ thứ tự. Hãy sửa ở cảnh báo này trước khi dùng cột.",
    "none")
_DATETIME_TEXT_FIX = (
    "Máy chưa tự chuyển được ngày giờ dạng chữ. Hãy chuyển cột sang ngày giờ ở bước Nguồn trước khi dùng cột này.",
    "none")
_FIXES = {
    "DQ_MIXED_TYPE": ("Kiểm tra các ô không cùng kiểu với phần còn lại của cột.", "none"),
    "DQ_DUPLICATE_KEY": ("Xác định dòng đúng trước khi nối; máy sẽ cảnh báo khi phép nối nhân dòng.", "none"),
    "DQ_MISSING_VALUE": ("Chỉ để biết.", "none"),
    "DQ_CASE_WHITESPACE_VARIANT": (
        "Máy cắt khoảng trắng và đổi về chữ thường trên bản sao lúc tính.", "trim_lower"),
    "DQ_RULE_PRODUCT": ("Kiểm tra công thức hoặc cột phụ phí.", "none"),
    "DQ_RULE_DATE_ORDER": ("Kiểm tra thứ tự hai cột ngày.", "none"),
    "DQ_NEGATIVE_NUMBER": ("Xem là trả hàng hay lỗi nhập.", "none"),
    "DQ_DUPLICATE_ROW": ("Kiểm tra có phải nhập trùng không.", "none"),
    "DQ_BLANK_ROW": ("Dòng trống hoàn toàn được bỏ qua khi tính.", "none"),
    "DQ_DISCOUNT_OVER_TOTAL": ("Kiểm tra đơn vị hoặc nhập liệu sai.", "none"),
    "DQ_CONSTANT_COLUMN": ("Có thể bỏ qua cột này.", "none"),
    "DQ_OUTLIER": ("Chỉ để biết.", "none"),
}
_LEVELS = {
    **{code: 1 for code in ("DQ_DATE_AS_TEXT", "DQ_MIXED_TYPE", "DQ_DUPLICATE_KEY",
                            "DQ_NUMBER_AS_TEXT")},
    **{code: 2 for code in ("DQ_CASE_WHITESPACE_VARIANT", "DQ_RULE_PRODUCT", "DQ_RULE_DATE_ORDER",
                            "DQ_NEGATIVE_NUMBER", "DQ_DUPLICATE_ROW", "DQ_BLANK_ROW",
                            "DQ_DISCOUNT_OVER_TOTAL")},
    **{code: 3 for code in ("DQ_CONSTANT_COLUMN", "DQ_OUTLIER")},
}


def _grain(keys: list[str], confidence: str, reason: str) -> dict:
    text = "" if not keys else "Mỗi dòng ứng với một " + " + ".join(keys)
    return {"keys": list(keys), "text": text, "confidence": confidence, "reason": reason}


def _identifier_name(name: str) -> bool:
    normalized = "".join(character for character in name.lower() if character.isalnum())
    return normalized.endswith(_IDENTIFIER_SUFFIXES)


def _measured_rows(table: dict, column_profiles: list[dict]) -> int:
    if not column_profiles:
        return len(table["rows"])
    return column_profiles[0]["filled"] + column_profiles[0]["empty"]


def _unique_combination(columns: tuple[tuple[str, list[str]], ...], total: int) -> bool:
    seen: set[tuple[str, ...]] = set()
    for values in zip(*(values for _, values in columns), strict=True):
        if values in seen:
            return False
        seen.add(values)
    return len(seen) == total


def find_grain(table: dict, column_profiles: list[dict], *,
               key_budget: int = KEY_EVALUATION_BUDGET) -> dict:
    """→ grain per spec §6.1; a table over its own budget is `unknown`/`budget`."""
    rows = table["rows"]
    if not rows:
        return _grain([], "unknown", "empty")
    measured_rows = _measured_rows(table, column_profiles)
    confidence = "high" if measured_rows == len(rows) else "low"
    candidates = [(index, profile) for index, profile in enumerate(column_profiles)
                  if profile["empty"] == 0 and profile["distinct"] > 1]
    singles = [(index, profile) for index, profile in candidates if profile["unique"]]
    if singles:
        _, chosen = min(singles, key=lambda item: not _identifier_name(item[1]["name"]))
        return _grain([chosen["name"]], confidence, "found")
    measured = rows[:measured_rows]
    vertical = [(profile["name"], [row[index].strip() for row in measured])
                for index, profile in candidates]
    cumulative = 0
    cut = False
    for level in range(1, min(MAX_KEY_COLUMNS, len(vertical)) + 1):
        cost = comb(len(vertical), level) * measured_rows * level
        if cumulative + cost > key_budget:
            cut = True
            break
        cumulative += cost
        if level == 1:
            continue
        for combination in combinations(vertical, level):
            if _unique_combination(combination, measured_rows):
                return _grain([name for name, _ in combination], confidence, "found")
    return _grain([], "unknown", "budget" if cut else "no_key_within_3")


def check_grain(table: dict, columns: list[str]) -> dict:
    """→ {"unique", "duplicates", "blanks"} over every measured row of the table."""
    indexes = [table["header"].index(column) for column in columns]
    seen: set[tuple[str, ...]] = set()
    duplicates = 0
    blanks = 0
    for row in table["rows"]:
        values = tuple(row[index].strip() for index in indexes)
        if any(not value for value in values):
            blanks += 1
        if values in seen:
            duplicates += 1
        else:
            seen.add(values)
    return {"unique": bool(table["rows"]) and duplicates == 0 and blanks == 0,
            "duplicates": duplicates, "blanks": blanks}


def _summary(profile: dict) -> str:
    if profile["kind"] == "text":
        return "1 giá trị" if profile["distinct"] == 1 else f"{profile['distinct']} giá trị khác nhau"
    if profile["kind"] == "empty":
        return "trống"
    return f"{profile['min']} – {profile['max']}"


def _suggested_kind(profile: dict, column_warnings: list[dict], table: dict,
                    index: int, measured_rows: int) -> str | None:
    codes = {warning["code"] for warning in column_warnings}
    if "DQ_DATE_AS_TEXT" in codes:
        values = (row[index].strip() for row in table["rows"][:measured_rows])
        return "datetime" if any(value and DATE_TEXT_RE.fullmatch(value)
                                 and _TIME_PART_RE.search(value) for value in values) else "date"
    if "DQ_MIXED_TYPE" in codes and profile["kind"] in ("number", "date", "datetime"):
        return profile["kind"]
    return None


def describe_columns(table: dict, table_profile: dict, grain: dict,
                     warnings: list[dict]) -> list[dict]:
    """→ at most `MAX_DATA_MODEL_COLUMNS` contract §1 columns, in header order."""
    key_names = set(grain["keys"])
    measured_rows = table_profile.get("measuredRows", len(table["rows"]))
    columns = []
    for index, profile in enumerate(table_profile["columns"][:MAX_DATA_MODEL_COLUMNS]):
        name = profile["name"]
        column_warnings = [warning for warning in warnings
                           if warning["tableId"] == table["id"]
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
            "suggestedKind": _suggested_kind(profile, column_warnings, table, index, measured_rows),
            "summary": _summary(profile),
            "flags": flags,
            "warningIds": [warning["id"] for warning in column_warnings],
        })
    return columns


def _rate(count: int, total: int) -> float:
    """Ratio rounded to three decimals with ROUND_HALF_UP; 0 without rows (contract §2)."""
    if total <= 0:
        return 0.0
    return float((Decimal(count) / Decimal(total)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def _normalised(name: str) -> str:
    return "".join(character for character in name.lower() if character.isalnum())


def _target_keys(table: dict, keys: list[str]) -> tuple[list[int], set[tuple[str, ...]], bool]:
    """Indexes, value set and uniqueness of one target key, built once per target table.

    The key set always covers every row of the target, also when the profile
    measured only its head: a head-only set would miss keys that head rows of
    another table refer to and understate the match rate.
    """
    indexes = [table["header"].index(key) for key in keys]
    values = [tuple(row[index].strip() for index in indexes) for row in table["rows"]]
    filled = [entry for entry in values if all(entry)]
    unique = bool(values) and len(filled) == len(values) and len(set(filled)) == len(filled)
    return indexes, set(filled), unique


def _count_matches(rows: list[list[str]], indexes: list[int], target: set[tuple[str, ...]]) -> tuple[int, int]:
    matched = 0
    for row in rows:
        values = tuple(row[index].strip() for index in indexes)
        if all(values) and values in target:
            matched += 1
    return matched, len(rows)


def measure_pair(from_table: dict, from_column: str, to_table: dict, to_column: str) -> dict:
    """Measure one manual column pair over every row (contract §6)."""
    _, target, target_unique = _target_keys(to_table, [to_column])
    matched, total = _count_matches(from_table["rows"], [from_table["header"].index(from_column)], target)
    if not target_unique:
        reason = "target_not_unique"
    elif matched == 0:
        reason = "no_overlap"
    else:
        reason = None
    return {"matched": matched, "total": total, "matchRate": _rate(matched, total),
            "targetUnique": target_unique, "reason": reason}


def _source_columns(table: dict, keys: list[str]) -> list[list[str]]:
    """Every source column combination whose normalised names match the target key."""
    by_name: dict[str, list[str]] = defaultdict(list)
    for name in table["header"]:
        by_name[_normalised(name)].append(name)
    choices = [by_name.get(_normalised(key), []) for key in keys]
    if any(not choice for choice in choices):
        return []
    return [list(columns) for columns in product(*choices)]


def _relationship(from_table: dict, from_columns: list[str], to_table: dict, to_columns: list[str],
                  confidence: str, matched: int | None, match_rate: float | None,
                  total: int, status: str) -> dict:
    return {
        "id": "dr_" + canonical_hash(
            [from_table["id"], to_table["id"], list(from_columns), list(to_columns)])[7:19],
        "fromTable": from_table["id"], "fromColumns": list(from_columns),
        "toTable": to_table["id"], "toColumns": list(to_columns),
        "confidence": confidence, "matchRate": match_rate, "matched": matched,
        "total": total, "status": status,
    }


def _relationships(tables: list[dict], profiles: dict[str, dict], grains: dict[str, dict],
                   budget: int) -> list[dict]:
    targets = {table["id"]: _target_keys(table, grains[table["id"]]["keys"])
               for table in tables if grains[table["id"]]["keys"]}
    candidates = []
    for from_table in tables:
        for to_table in tables:
            keys = grains[to_table["id"]]["keys"]
            if from_table["id"] == to_table["id"] or not keys:
                continue
            for from_columns in _source_columns(from_table, keys):
                candidates.append((from_table, from_columns, to_table, keys))
    candidates.sort(key=lambda item: (item[0]["id"], item[2]["id"], item[1], item[3]))
    relationships = []
    spent = 0
    exhausted = False
    for from_table, from_columns, to_table, to_columns in candidates:
        measured_rows = profiles[from_table["id"]]["measuredRows"]
        cost = measured_rows * len(from_columns)
        if exhausted or spent + cost > budget:
            exhausted = True
            relationships.append(_relationship(from_table, from_columns, to_table, to_columns,
                                               "medium", None, None, measured_rows, "unmeasured"))
            continue
        spent += cost
        _, target, _ = targets[to_table["id"]]
        indexes = [from_table["header"].index(column) for column in from_columns]
        matched, total = _count_matches(from_table["rows"][:measured_rows], indexes, target)
        rate = Decimal(matched) / Decimal(total) if total else Decimal(0)
        if rate < MIN_MATCH_RATE:
            continue
        relationships.append(_relationship(
            from_table, from_columns, to_table, to_columns,
            "high" if rate >= HIGH_MATCH_RATE else "medium",
            matched, _rate(matched, total), total, "measured"))
    return relationships


def _date_text_fix(finding: dict, table: dict, table_profile: dict) -> tuple[str, str, str | None]:
    """Evidence-based date fix: only one proven `/` order without a clock is automatic."""
    shapes = (finding.get("dateEvidence") or {}).get("shapes") or []
    culture = None
    if len(shapes) == 1 and shapes[0].get("separator") == "/":
        culture = {"DMY": "en-GB", "MDY": "en-US"}.get(shapes[0].get("order"))
    index = table["header"].index(finding["column"])
    for row in table["rows"][:table_profile["measuredRows"]]:
        value = row[index].strip()
        if value and DATE_TEXT_RE.fullmatch(value) and _TIME_PART_RE.search(value):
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


def _finding_style(finding: dict, table: dict, table_profile: dict) -> tuple[int, str, str, str | None]:
    code = finding["code"]
    if code == "DQ_DUPLICATE_ROW" and (table.get("qualityNative") or {}).get("exactTable"):
        return 1, *_FIXES[code], None
    if code == "DQ_MISSING_VALUE":
        if is_code_name(finding["column"]):
            return 1, *_MISSING_CODE_FIX, None
        level = 2 if (finding["total"] and Decimal(finding["count"]) / Decimal(finding["total"])
                      > MISSING_LEVEL2_RATE) else 3
        return level, *_FIXES[code], None
    if code == "DQ_DATE_AS_TEXT":
        return 1, *_date_text_fix(finding, table, table_profile)
    if code == "DQ_NUMBER_AS_TEXT":
        style = (finding.get("numberEvidence") or {}).get("style")
        if style in ("A", "B"):
            return 1, 'Bấm "Đổi sang số" để ghi giá trị số vào đúng các ô này.', "none", None
        return 1, "Máy chưa đủ căn cứ để biết dấu nào là dấu thập phân. Hãy sửa tại nguồn.", "none", None
    return _LEVELS[code], *_FIXES[code], None


def _outlier_count(values: list[Decimal]) -> int:
    if len(values) < 4:
        return 0
    ordered = sorted(values)
    middle = median(ordered)
    lower = median(ordered[:len(ordered) // 2])
    upper = median(ordered[(len(ordered) + 1) // 2:])
    if upper == lower:
        # No spread between the quartiles: the rule has no scale, so it stays silent
        # instead of flagging every value that differs from the median.
        return 0
    limit = OUTLIER_IQR_FACTOR * (upper - lower)
    return sum(1 for value in values if abs(value - middle) > limit)


def _new_warning(code: str, table: dict, column: str, count: int, total: int, message: str) -> dict:
    fix, fix_kind = _FIXES[code]
    return {"id": "dw_" + canonical_hash([code, table["id"], column])[7:31],
            "code": code, "level": _LEVELS[code], "tableId": table["id"],
            "tableName": table["name"], "column": column, "columns": [column],
            "count": count, "total": total, "message": message,
            "fix": fix, "fixKind": fix_kind, "culture": None, "dateEvidence": None,
            "sourceFindingId": None}


def _derived_warnings(table: dict, table_profile: dict, findings: list[dict]) -> list[dict]:
    warnings = []
    measured = table_profile["measuredRows"]
    rows = table["rows"][:measured]
    for index, column in enumerate(table_profile["columns"]):
        if column["distinct"] == 1 and measured >= 2:
            warnings.append(_new_warning(
                "DQ_CONSTANT_COLUMN", table, column["name"], column["filled"], measured,
                f"{table['name']}.{column['name']} là cột hằng số, không dùng phân tích được"))
        if column["kind"] != "number":
            continue
        values = [Decimal(row[index].strip()) for row in rows if NUMBER_RE.fullmatch(row[index].strip())]
        outliers = _outlier_count(values)
        if outliers:
            warnings.append(_new_warning(
                "DQ_OUTLIER", table, column["name"], outliers, len(values),
                f"{table['name']}.{column['name']}: {outliers} giá trị bất thường"))
    for finding in findings:
        if (finding["code"] != "DQ_RULE_PRODUCT" or finding["tableId"] != table["id"]
                or len(finding["columns"]) != 4):
            continue
        _, first, second, discount = finding["columns"]
        indexes = [table["header"].index(name) for name in (first, second, discount)]
        count = total = 0
        for row in rows:
            values = [Decimal(row[index].strip()) if NUMBER_RE.fullmatch(row[index].strip()) else None
                      for index in indexes]
            if any(value is None for value in values):
                continue
            total += 1
            if values[2] > values[0] * values[1]:
                count += 1
        if count:
            warnings.append(_new_warning(
                "DQ_DISCOUNT_OVER_TOTAL", table, discount, count, total,
                f"{table['name']}.{discount}: {count} dòng có giảm giá lớn hơn giá trị trước giảm"))
    return warnings


def _warnings(tables: list[dict], data_profile: dict) -> list[dict]:
    by_id = {table["id"]: table for table in tables}
    profiles = {entry["tableId"]: entry for entry in data_profile["tables"]}
    warnings = []
    for finding in data_profile["findings"]:
        level, fix, fix_kind, culture = _finding_style(finding, by_id[finding["tableId"]],
                                                       profiles[finding["tableId"]])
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
    for table in tables:
        warnings.extend(_derived_warnings(table, profiles[table["id"]], data_profile["findings"]))
    warnings.sort(key=lambda warning: (warning["level"], -warning["count"], warning["tableId"],
                                       warning["column"] or "", warning["code"]))
    return warnings


def _table_kind(table: dict, table_profile: dict, grain: dict, relationships: list[dict],
                warnings: list[dict], row_counts: dict[str, int]) -> str:
    """Table kind per spec §6.2, first matching rule wins."""
    if not table["rows"] or grain["confidence"] == "unknown":
        return "unknown"
    keys = grain["keys"]
    # Only a composite key can be a snapshot; a single key never needs the date scan.
    if len(keys) >= 2 and grain_kind(table, [{"columns": keys, "unique": True, "nullCount": 0}])[0] == "snapshot":
        return "snapshot"
    source_columns = {column for relationship in relationships
                      if relationship["fromTable"] == table["id"]
                      for column in relationship["fromColumns"]}
    if (len(keys) >= 2 and all(key in source_columns for key in keys)
            and not any(column["kind"] == "number" and column["name"] not in keys
                        for column in table_profile["columns"])):
        return "bridge"
    if any(relationship["toTable"] == table["id"]
           and row_counts[relationship["fromTable"]] > row_counts[table["id"]]
           for relationship in relationships):
        return "lookup"
    has_date = (any(column["kind"] in ("date", "datetime") for column in table_profile["columns"])
                or any(warning["code"] == "DQ_DATE_AS_TEXT" and warning["tableId"] == table["id"]
                       for warning in warnings))
    if has_date and any(column["kind"] == "number" and column["name"] not in keys
                        for column in table_profile["columns"]):
        return "event"
    return "unknown"


def data_model_hash(data_model: dict) -> str:
    """Canonical hash of every field except `dataModelHash` itself (contract §1)."""
    return canonical_hash({key: value for key, value in data_model.items() if key != "dataModelHash"})


def build_data_model(tables: list[dict], data_profile: dict, *, snapshot_hash: str,
                     user_grains: dict[str, list[str]] | None = None,
                     key_budget: int = KEY_EVALUATION_BUDGET,
                     relationship_budget: int = RELATIONSHIP_EVALUATION_BUDGET) -> dict:
    """Build the derived `dataModel` from bound tables and their `dataProfile`.

    `user_grains` maps a `tableId` to the columns the user confirmed.
    """
    if data_profile.get("scope") == "sample":
        raise ValueError("dataModel requires full or head measurements")
    ordered = sorted(tables, key=lambda table: table["id"])
    profiles = {entry["tableId"]: entry for entry in data_profile["tables"]}
    row_counts = {table["id"]: len(table["rows"]) for table in ordered}
    grains = {}
    for table in ordered:
        columns = (user_grains or {}).get(table["id"])
        if columns:
            grains[table["id"]] = _grain(list(columns), "user", "user_confirmed")
        else:
            grains[table["id"]] = find_grain(table, profiles[table["id"]]["columns"],
                                             key_budget=key_budget)
    relationships = _relationships(ordered, profiles, grains, relationship_budget)
    warnings = _warnings(ordered, data_profile)
    table_entries = []
    for table in ordered:
        table_profile = profiles[table["id"]]
        grain = grains[table["id"]]
        table_entries.append({
            "tableId": table["id"], "name": table["name"],
            "rowCount": len(table["rows"]), "columnCount": len(table["header"]),
            "kind": _table_kind(table, table_profile, grain, relationships, warnings, row_counts),
            "grain": grain,
            "measuredOn": {"mode": data_profile["scope"], "rows": table_profile["measuredRows"]},
            "columns": describe_columns(table, table_profile, grain, warnings),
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

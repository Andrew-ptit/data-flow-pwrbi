"""Deterministic sample plan from streaming counters (feature 012, T016).

Implements the contract's sample rules exactly: normalised customer key, SHA-256
`u`, JSON weight, a 2 MiB write budget, the "full" 25% threshold, the fixed
threshold ladder and one shared threshold for every sampled table.  Rows are
never retained.

Each column caches `(u, level)` for up to 50,000 distinct values and stores the
per-threshold weights in a difference array, so a row costs one SHA-256 per new
distinct value instead of one per cell.
"""

from __future__ import annotations

from bisect import bisect_right
import csv
import hashlib
import re

from pbip_assistant.sources.stream.profile import (
    header_weight, normalise_key, row_weight,
)


BUDGET_BYTES = 2 * 1024 * 1024
FULL_LIMIT_BYTES = BUDGET_BYTES // 4
SHIFT = 1 << 64
LEVELS = ((1, 1), (1, 2), (1, 5), (1, 10), (1, 20), (1, 50), (1, 100),
          (1, 200), (1, 500), (1, 1000), (1, 2000), (1, 5000), (1, 10000))
MAX_KEYS_EXACT = 50_000
_BOUNDARIES = sorted(-(-numerator * SHIFT // denominator) for numerator, denominator in LEVELS)
_LEVEL_COUNT = len(LEVELS)

MARKER_PROPERTY = "LocalDataCopilotSample"
SAMPLE_PREFIX = "M\u1eabu \u00b7 "
EXAMPLES_SHEET = "M\u1eabu \u00b7 v\u00ed d\u1ee5 l\u1ed7i"
EXAMPLES_HEADER = ["table", "finding", "row", "cells"]
TRANSFER_LIMIT_BYTES = 8 * 1024 * 1024
# research B7: the real transfer package is about 3.3x the measured JSON weight.
TRANSFER_OVERHEAD = 33 / 10

_SAMPLE_CONTENT_HASHES: set[str] = set()
_CSV_BAD_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def register_sample_content(value: str) -> None:
    """Keep a written sample's contentHash for the life of this process."""
    if isinstance(value, str) and value:
        _SAMPLE_CONTENT_HASHES.add(value)


def sample_content_hashes() -> frozenset:
    return frozenset(_SAMPLE_CONTENT_HASHES)


def threshold_index(label: object) -> int | None:
    for index in range(_LEVEL_COUNT):
        if level_label(index) == label:
            return index
    return None


def threshold_boundary(level: int) -> int:
    """Keep boundary for `LEVELS[level]` (`_BOUNDARIES` is sorted ascending)."""
    numerator, denominator = LEVELS[level]
    return -(-numerator * SHIFT // denominator)


def marker_for(sample_id: str, table_id: str) -> dict:
    return {"property": MARKER_PROPERTY, "value": f"v1:{sample_id}:{table_id}"}


def sheet_name(mode: str, table: str) -> str:
    if mode != "sample":
        return table
    return (SAMPLE_PREFIX + table)[:31] or "M\u1eabu"


def _vi_number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def label_for(rows: int, total: int, by: str | None, column: str | None,
              threshold: str) -> str:
    base = (f"M\u1eabu: {_vi_number(rows)} trong "
            f"{_vi_number(total)} d\u00f2ng \u00b7 ")
    alone = (" \u00b7 m\u1eabu ri\u00eang c\u1ee7a b\u1ea3ng n\u00e0y, "
             "kh\u00f4ng n\u1ed1i \u0111\u01b0\u1ee3c v\u1edbi b\u1ea3ng kh\u00e1c")
    if by == "ownKey":
        return base + f"l\u1ea5y theo {column}, {threshold}" + alone
    if by == "rowNumber":
        return base + f"l\u1ea5y \u0111\u1ec1u theo th\u1ee9 t\u1ef1 d\u00f2ng, {threshold}" + alone
    return base + f"l\u1ea5y theo {column}, {threshold}"


def csv_filename(table: str, used: set[str]) -> str:
    base = _CSV_BAD_CHARS.sub("_", table).strip(" .")[:100] or "mau"
    name, suffix = base, 0
    while f"{name}.csv".casefold() in used:
        suffix += 1
        name = f"{base}-{suffix}"
    used.add(f"{name}.csv".casefold())
    return f"{name}.csv"


def write_csv(path, header: list[str], rows: list[list[str]]) -> int:
    """Write one UTF-8 (BOM) CSV and return its byte size."""
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path.stat().st_size


def example_ordinals(findings: list[dict], names_by_id: dict[str, str],
                     sampled_ids: set[str]) -> dict[tuple[str, str], list[int]]:
    """Up to three 1-based source row ordinals per sampled table/finding kind."""
    wanted: dict[tuple[str, str], set[int]] = {}
    for finding in findings or []:
        table_id, code = finding.get("tableId"), finding.get("code")
        name = names_by_id.get(table_id)
        if table_id not in sampled_ids or name is None or not isinstance(code, str):
            continue
        for sample in finding.get("examples") or []:
            row = sample.get("row") if isinstance(sample, dict) else None
            if type(row) is int and row >= 1:
                wanted.setdefault((name, code), set()).add(row)
    return {key: sorted(rows)[:3] for key, rows in wanted.items()}


def estimate_transfer(csv_bytes: int) -> int:
    return int(csv_bytes * TRANSFER_OVERHEAD + 0.999999)


def key_value(value: str) -> int:
    digest = hashlib.sha256(normalise_key(value).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def ordinal_key(index: int) -> int:
    """`u(i)` for the row-number sampling track: sha256 of the decimal index."""
    digest = hashlib.sha256(str(index).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _level_of(u_value: int) -> int:
    """Number of thresholds strictly above `u_value` (levels the row enters)."""
    return _LEVEL_COUNT - bisect_right(_BOUNDARIES, u_value)


def level_label(level: int) -> str:
    numerator, denominator = LEVELS[level]
    return "1" if denominator == 1 else f"{numerator}/{denominator}"


class SampleAccumulator:
    """Per-table, per-column sample weight and count for every threshold."""

    def __init__(self, table_id: str, name: str, header: list[str]) -> None:
        self.table_id = table_id
        self.name = name
        self.header = list(header)
        self.rows = 0
        self.weight = header_weight(header)
        self.weight_diff = [[0] * (_LEVEL_COUNT + 1) for _ in header]
        self.count_diff = [[0] * (_LEVEL_COUNT + 1) for _ in header]
        self.cache: list[dict[str, tuple[int, int]] | None] = [{} for _ in header]
        self.ord_weight_diff = [0] * (_LEVEL_COUNT + 1)
        self.ord_count_diff = [0] * (_LEVEL_COUNT + 1)
        self.first_row_weight = 0

    def add_row(self, row: list[str], weight: int | None = None) -> None:
        if weight is None:
            weight = row_weight(row)
        self.weight += weight
        self.rows += 1
        if self.rows == 1:
            self.first_row_weight = weight
        ord_level = _level_of(ordinal_key(self.rows))
        self.ord_weight_diff[0] += weight
        self.ord_count_diff[0] += 1
        if ord_level < _LEVEL_COUNT:
            self.ord_weight_diff[ord_level] -= weight
            self.ord_count_diff[ord_level] -= 1
        for index, value in enumerate(row):
            if not value:
                continue
            cache = self.cache[index]
            if cache is not None:
                entry = cache.get(value)
                if entry is None:
                    u_value = key_value(value)
                    entry = (u_value, _level_of(u_value))
                    if len(cache) < MAX_KEYS_EXACT:
                        cache[value] = entry
                    else:
                        self.cache[index] = None
            else:
                u_value = key_value(value)
                entry = (u_value, _level_of(u_value))
            level = entry[1]
            weights = self.weight_diff[index]
            counts = self.count_diff[index]
            weights[0] += weight
            counts[0] += 1
            if level < _LEVEL_COUNT:
                weights[level] -= weight
                counts[level] -= 1

    def _prefix(self, values: list[int], level: int) -> int:
        return sum(values[:level + 1])

    def sample_weight(self, index: int, level: int) -> int:
        return self._prefix(self.weight_diff[index], level)

    def sample_rows(self, index: int, level: int) -> int:
        return self._prefix(self.count_diff[index], level)

    def ordinal_weight(self, level: int) -> int:
        return self._prefix(self.ord_weight_diff, level)

    def ordinal_rows(self, level: int) -> int:
        return self._prefix(self.ord_count_diff, level)

    def keys_total(self, index: int) -> int | None:
        cache = self.cache[index]
        return None if cache is None else len(cache)

    def keys_kept(self, index: int, level: int) -> int | None:
        cache = self.cache[index]
        if cache is None:
            return None
        return sum(1 for _, entry_level in cache.values() if entry_level > level)


def column_index(header: list[str], name: str) -> int | None:
    target = "".join(character for character in name.casefold() if character.isalnum())
    for index, column in enumerate(header):
        if "".join(character for character in column.casefold() if character.isalnum()) == target:
            return index
    return None


def choose_key(model: dict, sampled: list[SampleAccumulator]) -> str | None:
    lookups = sorted((table for table in model["tables"] if table["kind"] == "lookup"),
                     key=lambda table: (-table["rowCount"], table["tableId"]))
    for lookup in lookups:
        for key in lookup["grain"]["keys"]:
            if all(column_index(table.header, key) is not None for table in sampled):
                return key
    return None


def build_sample_plan(accumulators: list[SampleAccumulator], model: dict,
                      key: str | None = None) -> dict:
    ordered = sorted(accumulators, key=lambda table: table.table_id)
    sampled = [table for table in ordered if table.weight > FULL_LIMIT_BYTES]
    full = [table for table in ordered if table.weight <= FULL_LIMIT_BYTES]
    key = key if key is not None else (choose_key(model, sampled) if sampled else None)
    key_indexes = ({table.table_id: column_index(table.header, key) for table in sampled}
                   if key is not None else {})
    own: dict[str, tuple[str | None, int | None]] = {}
    if key is None and sampled:
        grains = {table["tableId"]: (table.get("grain") or {}).get("keys") or []
                  for table in model.get("tables", [])}
        for table in sampled:
            keys = grains.get(table.table_id, [])
            index = column_index(table.header, keys[0]) if len(keys) == 1 else None
            own[table.table_id] = ((keys[0], index) if index is not None
                                   else (None, None))
    def _sampled_weight(table, candidate: int) -> int:
        if key is not None:
            index = key_indexes.get(table.table_id)
            return table.sample_weight(index, candidate) if index is not None else 0
        index = own[table.table_id][1]
        if index is not None:
            rows = table.sample_rows(index, candidate)
            weight = table.sample_weight(index, candidate)
        else:
            rows = table.ordinal_rows(candidate)
            weight = table.ordinal_weight(candidate)
        if rows == 0:
            weight += table.first_row_weight
        return weight

    level = 0
    if sampled and (key is not None or own):
        full_weight = sum(table.weight for table in full)
        level = len(LEVELS) - 1
        for candidate in range(len(LEVELS)):
            total = full_weight + sum(
                _sampled_weight(table, candidate) for table in sampled)
            if total <= BUDGET_BYTES:
                level = candidate
                break
    entries = []
    for table in ordered:
        if table.weight <= FULL_LIMIT_BYTES:
            entries.append({"table": table.name, "mode": "full", "rows": table.rows,
                            "totalRows": table.rows, "by": None, "column": None})
            continue
        if key is not None:
            index = key_indexes.get(table.table_id)
            entries.append({"table": table.name, "mode": "sample",
                            "rows": table.sample_rows(index, level) if index is not None else 0,
                            "totalRows": table.rows,
                            "keysKept": (table.keys_kept(index, level) or 0)
                            if index is not None else 0,
                            "keysTotal": (table.keys_total(index) or 0)
                            if index is not None else 0,
                            "by": "sharedKey", "column": key})
            continue
        column, index = own[table.table_id]
        if index is not None:
            rows = table.sample_rows(index, level)
            kept, total_keys = (table.keys_kept(index, level) or 0,
                                table.keys_total(index) or 0)
        else:
            rows, kept, total_keys = table.ordinal_rows(level), 0, 0
        if rows == 0:
            rows = 1
        entries.append({"table": table.name, "mode": "sample", "rows": rows,
                        "totalRows": table.rows, "keysKept": kept,
                        "keysTotal": total_keys,
                        "by": "ownKey" if index is not None else "rowNumber",
                        "column": column})
        continue
    return {
        "budgetBytes": BUDGET_BYTES, "key": key,
        "threshold": level_label(level), "lowered": 0, "tables": entries,
    }

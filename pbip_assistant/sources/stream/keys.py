"""Step 4b: ``key_normalise`` rules (feature 017, LD-FR76 - LD-FR81).

A key rule is bound to a key column NAME, not to one table: it applies to
every table holding that column in a measured single-column relationship,
on both the "one" and the "many" side (LD-FR77).  Previews run over the
pass-A retained value counts; a column whose counts spilled past the exact
bound is re-read (key column only, one stamped pass per table) into a
bounded ``ValueStore``.  Duplicate rows created on the "one" side are
measured by one light read of each such table (plan R3) and become a
step-3 duplicate entry with ``origin: "keyRule"`` (LD-D67).

Every function here runs inside one operation (a coordinator job): the
structures it opens are created, used and closed on that thread and share
one ``Budget``.  Nothing here touches HTTP or the session.
"""
from __future__ import annotations

from pbip_assistant.errors import InputError
from pbip_assistant.sources.stream.keystats import (
    Budget, FirstRows, TargetSet, ValueStore, rule_preview_counts)
from pbip_assistant.sources.stream.normalise import apply_key, rate_text
from pbip_assistant.sources.stream.profile import compact, hash64, normalise_key
from pbip_assistant.sources.stream.reader import iter_rows
from pbip_assistant.sources.stream.scan import CHECKPOINT_ROWS, _reading_text, _stamp


def key_relations(result: dict, column: str) -> list:
    """Measured single-column relationships on ``column`` as
    ``(from_name, to_name, relation)``, in dataModel order."""
    names = {table["tableId"]: table["name"] for table in result["dataModel"]["tables"]}
    return [(names[rel["fromTable"]], names[rel["toTable"]], rel)
            for rel in result["dataModel"]["relationships"]
            if rel["status"] == "measured" and rel["fromColumns"] == [column]]


def applies_to(relations: list) -> list:
    return sorted({name for from_name, to_name, _rel in relations
                   for name in (from_name, to_name)})


class KeySource:
    """Where one operation reads key columns from: retained pass-A counts
    first, else one stamped read per table.  ``open(tables, column)``
    returns ``{table: ValueStore}``; ``close()`` releases every store."""

    def __init__(self, root, stamps: dict, selection: dict, retained: dict,
                 table_ids: dict, context=None, budget: Budget | None = None) -> None:
        self.root, self.stamps, self.selection = root, stamps, selection
        self.retained, self.table_ids, self.context = retained, table_ids, context
        self.budget = budget or Budget()
        self.opened: list = []
        self.cache: dict = {}
        self.reads = 0

    def prefetch(self, needs: dict) -> None:
        """Read every spilled ``{table: {columns}}`` with one pass per table."""
        for table in sorted(needs):
            columns = sorted(column for column in needs[table]
                             if (table, column) not in self.cache
                             and (self.retained.get(self.table_ids.get(table)) or {})
                             .get(column) is None)
            if not columns:
                continue
            stores = [(column, ValueStore(self.budget)) for column in columns]
            for column, store in stores:
                self.opened.append(store)
                self.cache[(table, column)] = store
            self.reads += 1
            indexes = None
            for header, values in table_rows(self.root, self.stamps, self.selection,
                                             table, self.context):
                if indexes is None:
                    indexes = [(header.index(column), store) for column, store in stores]
                for index, store in indexes:
                    value = values[index]
                    if value:
                        store.add(value)

    def open(self, tables, column: str) -> dict:
        stores = {}
        for table in sorted(set(tables)):
            counts = (self.retained.get(self.table_ids.get(table)) or {}).get(column)
            if counts is not None:
                stores[table] = ValueStore.from_counts(counts, self.budget)
                continue
            if (table, column) not in self.cache:
                self.prefetch({table: {column}})
            stores[table] = self.cache[(table, column)]
        return stores

    def close(self) -> None:
        for store in self.opened:
            store.close()
        self.opened = []
        self.cache = {}


def preview(relations: list, ops: list, stores: dict) -> dict:
    """The contract ``preview`` of one key rule (exact, bounded)."""
    pairs = [(from_name, to_name) for from_name, to_name, _rel in relations]
    counted = rule_preview_counts(stores, pairs, ops)
    total = sum(rel["total"] for _f, _t, rel in relations)
    return {"matchRateBefore": rate_text(counted["before"], total),
            "matchRateAfter": rate_text(counted["after"], total),
            "oneSide": [{"table": table, "distinctBefore": values[0],
                         "distinctAfter": values[1], "duplicateValues": values[2],
                         "duplicateRows": values[3]}
                        for table, values in counted["oneSide"].items()],
            "powerBiDuplicates": [table for table, values in counted["oneSide"].items()
                                  if values[4]],
            "examples": counted["examples"]}


def propose_ops(relations: list, stores: dict) -> list | None:
    """Operations that raise the match count, added greedily in the fixed
    order; ``leadingZeros`` is never pre-filled (LD-D61).  None when no
    operation helps.  The case direction follows the "one"-side majority."""
    upper = lower = 0
    for to_name in {to_name for _f, to_name, _r in relations}:
        for value, _rows in stores[to_name].items():
            if value != value.lower() and value == value.upper():
                upper += 1
            elif value != value.upper() and value == value.lower():
                lower += 1
    case = "upper" if upper >= lower else "lower"
    pairs = [(from_name, to_name) for from_name, to_name, _rel in relations]
    ops: list = []
    best = rule_preview_counts(stores, pairs, ops)["before"]
    for candidate in ("collapse", case):
        trial = [op for op in ("collapse", "upper", "lower") if op in ops + [candidate]]
        score = rule_preview_counts(stores, pairs, trial)["after"]
        if score > best:
            ops, best = trial, score
    return ops or None


def duplicate_counts(root, stamps: dict, selection: dict, table: str,
                     column: str, ops: list, context=None,
                     budget: Budget | None = None) -> dict:
    """``identicalRows`` / ``differentRows`` on the normalised key.

    A row is identical when, with every cell trimmed and the key normalised,
    it equals the first row carrying the same normalised key; rows with an
    empty key are not duplicates.  Pass B/C reproduce this through
    ``duplicate_hashes`` (same hash scheme as the 012/013 de-duplication).
    """
    identical = different = 0
    with FirstRows(budget or Budget()) as first:
        index = None
        for header, values in table_rows(root, stamps, selection, table, context):
            if index is None:
                index = header.index(column)
            hashes = duplicate_hashes(values, index, ops)
            if hashes is None:
                continue
            seen = first.seen(*hashes)
            if seen is True:
                identical += 1
            elif seen is False:
                different += 1
    return {"identicalRows": identical, "differentRows": different}


def decision_id(entry):
    """Bind a decision to the table, discovery source and key columns."""
    import json
    return json.dumps([entry["tableId"], entry.get("origin", "scan"), entry["columns"]],
                      ensure_ascii=False, separators=(",", ":"))


def duplicate_hashes(values: list, key_index: int, ops):
    """(near-key hash, row hash) of one trimmed row for the duplicate
    decision.  ``ops`` None: the pass-A near key; otherwise the key-rule
    key (None for an empty key, which is never a duplicate)."""
    if ops is None:
        return hash64(normalise_key(values[key_index])), hash64(compact(values))
    key = apply_key(values[key_index], ops)
    if not key:
        return None
    row = list(values)
    row[key_index] = key
    return hash64(key), hash64(compact(row))


def build_targets(source: KeySource, tables, column: str, ops: list) -> TargetSet:
    """Normalised "one"-side values of ``column`` for the pass-B re-measure."""
    targets = TargetSet(source.budget)
    try:
        for store in source.open(tables, column).values():
            for value, _rows in store.items():
                targets.add(apply_key(value, ops))
        targets.finish()
    except BaseException:
        targets.close()
        raise
    return targets


def _changed(table: str, when: str):
    error = InputError("LD_SOURCE_CHANGED", table, f"Source changed {when} the key read")
    error.file_name = table
    raise error


def table_rows(root, stamps: dict, selection: dict, table: str, context=None):
    """(header, trimmed values) for each data row of ``table``; stamped
    before and after, cancellable at every checkpoint."""
    file = next((item for item in selection["files"] if item["tableName"] == table), None)
    record = stamps.get(file["fileId"]) if file else None
    if record is None:
        raise InputError("LD_JOB_UNKNOWN", "large", "The table is not part of the scan")
    path = root / record["relative"]
    if _stamp(path) != record["stamp"]:
        _changed(table, "before")
    stream = iter_rows(path, file["reading"])
    try:
        header = _reading_text(next(stream), 0)
        width = len(header)
        for number, row in enumerate(stream, 1):
            if context is not None and number % CHECKPOINT_ROWS == 0:
                context.check_cancelled()
            yield header, [cell.strip() for cell in _reading_text(row, width)]
    finally:
        stream.close()
    if _stamp(path) != record["stamp"]:
        _changed(table, "during")

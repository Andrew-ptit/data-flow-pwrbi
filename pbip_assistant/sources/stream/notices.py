"""Step-3 notices: numeric warnings, unmatched keys and spelling variants.

`notices` is measured during the same pass-A row loop (`NumericTracker` keeps a
bounded pattern count per table) and completed from the per-column value
counters once the pass is over.  No cell value is retained beyond the existing
`ColumnAccumulator.values` store and nothing is written to the result outside
the `notices` block.
"""
from __future__ import annotations

from decimal import Decimal
import unicodedata

from pbip_assistant.sources.assistant_cells import NUMBER_RE
from pbip_assistant.sources.stream.keystats import Budget, ValueStore, key_match_counts
from pbip_assistant.sources.stream.profile import ColumnAccumulator, TableAccumulator


def spelling_key(value: str) -> str:
    """Normalised form of one cell: strip Vietnamese diacritics (NFD, drop the
    combining marks), map `đ`/`Đ` to `d`, casefold, collapse whitespace."""
    text = unicodedata.normalize("NFD", value)
    text = "".join(character for character in text
                   if unicodedata.category(character) != "Mn")
    text = text.replace("đ", "d").replace("Đ", "d")
    return " ".join(text.casefold().split())


class NumericTracker:
    """Per-table row-pattern counter for the `numeric` notices.

    The final column kinds are only known after the whole file was read, so the
    tracker records, for every row, the mask of columns whose cell is a number
    equal to 0 and the mask of columns whose cell is a number different from 0.
    The number of distinct patterns stays small; rows without a zero cell are
    not stored at all.
    """

    __slots__ = ("patterns",)

    def __init__(self) -> None:
        self.patterns: dict[tuple[int, int], int] = {}

    def add_row(self, row: list[str]) -> None:
        zero = nonzero = 0
        for index, cell in enumerate(row):
            cell = cell.strip() if isinstance(cell, str) else cell
            if not cell or not NUMBER_RE.fullmatch(cell):
                continue
            if Decimal(cell):
                nonzero |= 1 << index
            else:
                zero |= 1 << index
        self.add_masks(zero, nonzero)

    def add_masks(self, zero: int, nonzero: int) -> None:
        """Same counter from masks already computed by TableAccumulator.add_row."""
        if zero:
            key = (zero, nonzero)
            self.patterns[key] = self.patterns.get(key, 0) + 1

    def zero_rows(self, numeric: list[int]) -> dict[int, int]:
        """Rows where a numeric cell is 0 while another numeric cell is not."""
        mask = 0
        for index in numeric:
            mask |= 1 << index
        counts = {index: 0 for index in numeric}
        for (zero, nonzero), count in self.patterns.items():
            if not nonzero & mask:
                continue
            for index in numeric:
                if zero >> index & 1:
                    counts[index] += count
        return counts


def _key_columns(data_model: dict) -> dict[str, set[str]]:
    keys = {table["tableId"]: set(table["grain"]["keys"])
            for table in data_model["tables"]}
    for relation in data_model["relationships"]:
        if relation["status"] != "measured":
            continue
        keys.setdefault(relation["fromTable"], set()).update(relation["fromColumns"])
        keys.setdefault(relation["toTable"], set()).update(relation["toColumns"])
    return keys


def _spelling_variants(column: ColumnAccumulator) -> tuple[int, int]:
    """(groups, rows) of spelling groups with at least two raw spellings."""
    groups: dict[str, dict[str, int]] = {}
    for value, count in column.values.items():
        forms = groups.setdefault(spelling_key(value), {})
        forms[value] = forms.get(value, 0) + count
    varied = [forms for forms in groups.values() if len(forms) > 1]
    return (len(varied),
            sum(sum(forms.values()) - max(forms.values()) for forms in varied))


def _key_match_all(relations: list, by_id: dict) -> dict:
    """``{relation id: (unmatched, matchIfDefault, matchIfLeadingZeros)}``
    for every measured single-column relationship (LD-FR73, plan R2).

    Retained exact counts are used as they are; a column whose counts
    spilled past the exact bound is re-read from its stamped source, all
    such columns of one table in a single pass (``TableAccumulator.reopen``).
    Comparisons are on exact strings; memory is bounded by one ``Budget``.
    """
    budget = Budget()
    stores: dict = {}
    reread: dict = {}
    for relation in relations:
        for table_id, column in ((relation["fromTable"], relation["fromColumns"][0]),
                                 (relation["toTable"], relation["toColumns"][0])):
            accumulator = by_id[table_id]
            values = accumulator.columns[accumulator.header.index(column)].values
            if values is not None:
                stores[(table_id, column)] = ValueStore.from_counts(values, budget)
            else:
                reread.setdefault(table_id, set()).add(column)
    try:
        for table_id, columns in sorted(reread.items()):
            accumulator = by_id[table_id]
            targets = [(accumulator.header.index(column), ValueStore(budget))
                       for column in sorted(columns)]
            for column, (_index, store) in zip(sorted(columns), targets):
                stores[(table_id, column)] = store
            for values in accumulator.reopen():
                for index, store in targets:
                    value = values[index].strip()
                    if value:
                        store.add(value)
        return {relation["id"]: key_match_counts(
                    stores[(relation["fromTable"], relation["fromColumns"][0])],
                    stores[(relation["toTable"], relation["toColumns"][0])])
                for relation in relations}
    finally:
        for store in stores.values():
            store.close()


def build_notices(accumulators: list[TableAccumulator],
                  trackers: list[NumericTracker],
                  data_profile: dict, data_model: dict) -> dict:
    kinds = {table["tableId"]: {column["name"]: column["kind"]
                                for column in table["columns"]}
             for table in data_profile["tables"]}
    keys = _key_columns(data_model)
    numeric_entries = []
    spelling_entries = []
    clean_entries = []
    for accumulator, tracker in zip(accumulators, trackers, strict=True):
        table_keys = keys.get(accumulator.table_id, set())
        table_kinds = kinds[accumulator.table_id]
        numeric = [index for index, name in enumerate(accumulator.header)
                   if table_kinds.get(name) == "number" and name not in table_keys]
        zeros = tracker.zero_rows(numeric)
        for index in numeric:
            column = accumulator.columns[index]
            negative = column.negative_count
            if negative or zeros[index]:
                numeric_entries.append({
                    "tableId": accumulator.table_id, "table": accumulator.name,
                    "column": accumulator.header[index],
                    "negativeRows": negative, "zeroRows": zeros[index]})
        for index, name in enumerate(accumulator.header):
            column = accumulator.columns[index]
            if table_kinds.get(name) != "text" or name in table_keys:
                continue
            if column.clean_cells:
                clean_entries.append({
                    "table": accumulator.name, "column": name,
                    "cells": column.clean_cells,
                    "byKind": dict(zip(("innerSpace", "specialSpace", "control"),
                                       column.clean_kinds))})
            if column.values is None:
                continue
            groups, rows = _spelling_variants(column)
            if groups:
                spelling_entries.append({
                    "tableId": accumulator.table_id, "table": accumulator.name,
                    "column": name, "groups": groups, "rows": rows})
    table_id_of = {accumulator.name: accumulator.table_id for accumulator in accumulators}
    column_order = {accumulator.table_id: {name: index
                                           for index, name in enumerate(accumulator.header)}
                    for accumulator in accumulators}
    numeric_entries.sort(key=lambda entry: (
        entry["table"], column_order[entry["tableId"]][entry["column"]]))
    spelling_entries.sort(key=lambda entry: (
        entry["table"], column_order[entry["tableId"]][entry["column"]]))
    by_id = {accumulator.table_id: accumulator for accumulator in accumulators}
    clean_entries.sort(key=lambda entry: (
        entry["table"], column_order[table_id_of[entry["table"]]][entry["column"]]))
    unmatched = []
    would_match = []
    single = [relation for relation in data_model["relationships"]
              if relation["status"] == "measured" and len(relation["fromColumns"]) == 1]
    measured = _key_match_all(single, by_id)
    for relation in data_model["relationships"]:
        if relation["status"] != "measured" or len(relation["fromColumns"]) != 1:
            continue
        source = by_id[relation["fromTable"]]
        target = by_id[relation["toTable"]]
        target_column = target.columns[target.header.index(relation["toColumns"][0])]
        index = target_column.value_index()
        from_column = source.columns[source.header.index(relation["fromColumns"][0])]
        if index is None:
            count = from_column.filled
        else:
            matched, total = index.split(from_column.iter_counts())
            count = total - matched
        counted = measured[relation["id"]]
        if counted[1] or counted[2]:
            would_match.append({
                "fromTable": source.name, "fromColumn": relation["fromColumns"][0],
                "toTable": target.name, "unmatchedRows": counted[0],
                "matchIfDefault": counted[1], "matchIfLeadingZeros": counted[2]})
        if count:
            unmatched.append({
                "fromTable": source.name, "fromColumn": relation["fromColumns"][0],
                "toTable": target.name, "toColumn": relation["toColumns"][0],
                "rows": count})
    unmatched.sort(key=lambda entry: (entry["fromTable"], entry["fromColumn"],
                                      entry["toTable"]))
    would_match.sort(key=lambda entry: (entry["fromTable"], entry["fromColumn"],
                                         entry["toTable"]))
    trims = sorted(({"table": accumulator.name, "cells": accumulator.trimmed}
                    for accumulator in accumulators if accumulator.trimmed),
                   key=lambda entry: entry["table"])
    return {"numeric": numeric_entries, "unmatchedKeys": unmatched,
            "spellingVariants": spelling_entries,
            "keyMatchIfNormalised": would_match, "textClean": clean_entries,
            "autoTrim": trims}

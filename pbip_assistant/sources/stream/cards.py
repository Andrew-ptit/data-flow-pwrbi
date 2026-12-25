"""Pass-B key cards: re-read tables with foreign keys, apply the duplicate-row
decision and measure missing-key evidence (feature 013, T107).

The pass re-reads only tables that own a measured single-column foreign key.
Row de-duplication reproduces pass A exactly: a row is "identical" when its
row hash equals the row hash of the FIRST row carrying the same near-key value
(see `ColumnAccumulator._update_key` / `_finalize_keys`).  Bounded memory comes
from a bounded first-key map and a temporary SQLite table for overflow.
Card text is built by pure functions so the check harness can match it
character for character.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import hashlib
import os
import sqlite3
import tempfile
import time

from pbip_assistant.errors import InputError
from pbip_assistant.sources.assistant_cells import NUMBER_RE
from pbip_assistant.sources.stream.keys import KeySource, build_targets, decision_id, duplicate_hashes
from pbip_assistant.sources.stream.keystats import Budget
from pbip_assistant.sources.stream.normalise import apply_key, rate_text, trim_row
from pbip_assistant.sources.stream.notices import _key_columns
from pbip_assistant.sources.stream.profile import (
    MAX_EXACT_VALUES, compact, hash64, normalise_key, sqlite_int)
from pbip_assistant.sources.stream.reader import iter_rows
from pbip_assistant.sources.stream.scan import (
    CHECKPOINT_ROWS, _entry_names, _peak_memory_bytes, _reading_text, _stamp,
    table_id,
)


def _numeric_cell(value: str) -> Decimal | None:
    if isinstance(value, str) and NUMBER_RE.fullmatch(value):
        return Decimal(value)
    return None


def _decimal_text(value: Decimal) -> str:
    return "0" if value == 0 else format(value.normalize(), "f")


class _FirstKeyRows:
    """Keep the first hash per key. The RAM and overflow key sets never overlap."""

    def __init__(self) -> None:
        self._first: dict[int, int] = {}
        self.db = None
        self.path = None

    def _open_overflow(self) -> None:
        handle, self.path = tempfile.mkstemp(prefix="f013-cards-", suffix=".sqlite")
        os.close(handle)
        self.db = sqlite3.connect(self.path)
        self.db.execute("PRAGMA journal_mode=OFF")
        self.db.execute("PRAGMA synchronous=OFF")
        self.db.execute("CREATE TABLE firsts (key_hash INTEGER PRIMARY KEY, row_hash INTEGER)")
        self.cursor = self.db.cursor()

    def identical(self, key: int, row_hash: int) -> bool:
        """Compare to the first row, including across checkpoints and spills."""
        first = self._first.get(key)
        if first is not None:
            return first == row_hash
        if len(self._first) < MAX_EXACT_VALUES:
            self._first[key] = row_hash
            return False
        if self.db is None:
            self._open_overflow()
        signed_key, signed_row = sqlite_int(key), sqlite_int(row_hash)
        self.cursor.execute("INSERT OR IGNORE INTO firsts VALUES (?,?)",
                            (signed_key, signed_row))
        if self.cursor.rowcount:
            return False
        stored = self.cursor.execute("SELECT row_hash FROM firsts WHERE key_hash = ?",
                                     (signed_key,)).fetchone()
        return stored[0] == signed_row

    def close(self) -> None:
        self._first.clear()
        if self.db is not None:
            try:
                self.db.close()
            except sqlite3.Error:
                pass
        if self.path is not None:
            try:
                os.unlink(self.path)
            except OSError:
                pass


def _fmt_int(number: int) -> str:
    return f"{number:,}".replace(",", ".")


def _fmt_dec(value: Decimal) -> str:
    sign = "-" if value < 0 else ""
    integer, _, fraction = format(abs(value), "f").partition(".")
    fraction = fraction.rstrip("0")
    grouped = _fmt_int(int(integer or "0"))
    return sign + grouped + ("," + fraction if fraction else "")


def _fmt_pct(ratio: Decimal) -> str:
    return _fmt_dec((ratio * 100).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def card_text(evidence: dict, to_table: str) -> dict:
    """Pure function: (recommended, because, reasonText, options) for LD-D27/D28."""
    rows, table_rows = evidence["rows"], evidence["tableRows"]
    sums = {entry["column"]: Decimal(entry["sum"]) for entry in evidence["sums"]}
    table_sums = {entry["column"]: Decimal(entry["tableSum"]) for entry in evidence["sums"]}
    carrying = [entry["column"] for entry in evidence["sums"] if sums[entry["column"]]]
    rows_counted = table_rows - rows
    if carrying:
        chosen = carrying[0]
        for name in carrying:
            if abs(sums[name]) > abs(sums[chosen]):
                chosen = name
        recommended, because = "na", "carries_value"
        sum_text = _fmt_dec(abs(sums[chosen]))
        if table_sums[chosen]:
            share = _fmt_pct(abs(sums[chosen]) / abs(table_sums[chosen]))
            reason = (f"{_fmt_int(rows)} dòng này mang {sum_text} ở cột {chosen}, "
                      f"bằng {share}% tổng của cột. Bỏ đi thì tổng hụt đúng số đó.")
            drop_text = f"Tổng cột {chosen} hụt {sum_text} ({share}%) so với file gốc."
        else:
            reason = (f"{_fmt_int(rows)} dòng này mang {sum_text} ở cột {chosen}. "
                      "Bỏ đi thì tổng hụt đúng số đó.")
            drop_text = f"Tổng cột {chosen} hụt {sum_text} so với file gốc."
    elif rows * 1000 < table_rows:
        recommended, because = "drop", "no_value_few_rows"
        reason = (f"{_fmt_int(rows)} dòng này có mọi cột số cộng lại bằng 0 và chiếm "
                  f"{_fmt_pct(Decimal(rows) / Decimal(table_rows))}% số dòng của bảng. "
                  "Bỏ đi thì không tổng nào đổi.")
        drop_text = f"Không tổng nào đổi; bảng còn {_fmt_int(rows_counted)} dòng."
    else:
        recommended, because = "na", "many_rows"
        reason = (f"{_fmt_int(rows)} dòng này chiếm "
                  f"{_fmt_pct(Decimal(rows) / Decimal(table_rows))}% số dòng của bảng. "
                  "Giữ lại thì số dòng không hụt và phần chưa rõ hiện thành một nhóm có tên.")
        drop_text = f"Không tổng nào đổi; bảng còn {_fmt_int(rows_counted)} dòng."
    options = [
        {"choice": "na", "rowsCounted": table_rows,
         "text": (f"Tổng không đổi. {_fmt_int(rows)} dòng này hiện thành nhóm \"Không rõ\" "
                  f"khi nối sang {to_table}.")},
        {"choice": "drop", "rowsCounted": rows_counted, "text": drop_text},
        {"choice": "keep", "rowsCounted": table_rows,
         "text": (f"Tổng không đổi, nhưng khi nối sang {to_table} các dòng này rơi vào "
                  "một nhóm trống không tên.")},
    ]
    return {"recommended": recommended, "recommendedBecause": because,
            "reasonText": reason, "options": options}


class DuplicateFilters:
    """Evaluate each approved projection on the original row. Drop the union once."""
    def __init__(self, entries, tid, decisions, header, rules):
        self.filters = []
        for entry in entries:
            if entry["tableId"] != tid:
                continue
            choice = decisions.get(decision_id(entry), decisions.get(tid, {}))
            if choice.get("choice") != "drop_identical":
                continue
            col = entry["columns"][0]
            ops = rules[col]["ops"] if entry.get("origin") == "keyRule" else None
            self.filters.append([header.index(col), ops, _FirstKeyRows(), entry["identicalRows"]])

    def drop(self, values):
        drop = False
        for item in self.filters:
            idx, ops, store, _ = item
            hashes = duplicate_hashes(values, idx, ops)
            if hashes is not None and store.identical(*hashes):
                item[3] -= 1
                drop = True
        return drop

    def close(self):
        for _, _, store, _ in self.filters:
            store.close()

    def verify(self):
        if any(item[3] for item in self.filters):
            raise RuntimeError("Identical row count diverged from preview")


def pass_b(selection: dict, root, stamps: dict, result: dict,
           decisions: dict, context, scan_id: str, key_rules: dict | None = None) -> dict:
    """Re-read foreign-key tables and build the missing-key card set.

    ``key_rules`` (feature 017): ``{column: {"ops", "tables", "retained",
    "tableIds"}}`` for the approved key rules; the normalised "one"-side
    values are gathered here, in the job, into bounded ``TargetSet`` s.
    Every row is trimmed first (LD-D89); key rules apply to the foreign-key
    cells before blanks are counted and are re-measured as
    ``matchRateNormalised`` over every row read.
    """
    started = time.perf_counter()
    key_rules = dict(key_rules or {})
    budget = Budget()
    opened = []
    try:
        for column, spec in list(key_rules.items()):
            source = KeySource(root, stamps, selection, spec["retained"],
                               spec["tableIds"], context, budget)
            try:
                targets = build_targets(source, spec["tables"], column, spec["ops"])
            finally:
                source.close()
            opened.append(targets)
            key_rules[column] = {"ops": spec["ops"], "targets": targets}
        return _pass_b(selection, root, stamps, result, decisions, context,
                       scan_id, key_rules, started)
    finally:
        for targets in opened:
            targets.close()


def _pass_b(selection, root, stamps, result, decisions, context, scan_id,
            key_rules, started):
    model, profile = result["dataModel"], result["dataProfile"]
    kinds = {table["tableId"]: {column["name"]: column["kind"]
                                for column in table["columns"]}
             for table in profile["tables"]}
    keys = _key_columns(model)
    names = {table["tableId"]: table["name"] for table in model["tables"]}
    row_counts = {table["tableId"]: table["rowCount"] for table in model["tables"]}
    foreign: dict[str, list[tuple[str, str, str]]] = {}
    for relation in model["relationships"]:
        if relation["status"] != "measured" or len(relation["fromColumns"]) != 1:
            continue
        foreign.setdefault(relation["fromTable"], []).append(
            (relation["fromColumns"][0], names[relation["toTable"]],
             relation["toColumns"][0]))
    files = [file for file in selection["files"]
             if table_id(file["tableName"]) in foreign]
    bytes_total = sum(file["bytes"] for file in files)
    rows_total = bytes_before = 0
    display = _entry_names(selection["files"], stamps)
    cards = []
    normalised: dict[tuple[str, str], tuple[int, int]] = {}
    for file_index, file in enumerate(files, 1):
        name = display[file["fileId"]]
        record = stamps.get(file["fileId"])
        if record is None or _stamp(root / record["relative"]) != record["stamp"]:
            raise InputError("LD_SOURCE_CHANGED", name, "Source changed before re-read")
        path = root / record["relative"]
        tid = table_id(file["tableName"])
        table_keys = keys.get(tid, set())
        try:
            stream = iter_rows(path, file["reading"])
            firsts = None
            try:
                header = _reading_text(next(stream), 0)
                width = len(header)
                numeric = [index for index, column in enumerate(header)
                           if kinds[tid].get(column) == "number" and column not in table_keys]
                fk = [(header.index(column), to_table, to_column)
                      for column, to_table, to_column in foreign[tid]]
                firsts = DuplicateFilters(result["duplicateKeys"], tid, decisions, header, key_rules)
                ruled = [(index, key_rules[header[index]]) for index, _, _ in fk
                         if header[index] in key_rules]
                ruled_hits = {index: 0 for index, _ in ruled}
                rows_read = 0
                totals = {index: Decimal(0) for index in numeric}
                missing = {index: 0 for index, _, _ in fk}
                miss_sums = {index: {i: Decimal(0) for i in numeric} for index, _, _ in fk}
                unmatched = dict.fromkeys(missing, 0)
                survivors = 0
                for row in stream:
                    values, _trimmed = trim_row(_reading_text(row, width))
                    rows_read += 1
                    drop = firsts.drop(values)
                    for index, rule in ruled:
                        values[index] = apply_key(values[index], rule["ops"])
                        if values[index] in rule["targets"]:
                            ruled_hits[index] += 1
                    if drop:
                        rows_total += 1
                        if rows_total % CHECKPOINT_ROWS == 0:
                            context.check_cancelled()
                        continue
                    for index, rule in ruled:
                        if values[index] and values[index] not in rule["targets"]:
                            unmatched[index] += 1
                    survivors += 1
                    stripped = values
                    numbers = {index: _numeric_cell(stripped[index]) for index in numeric}
                    for index, value in numbers.items():
                        if value is not None:
                            totals[index] += value
                    for index, _, _ in fk:
                        if not stripped[index]:
                            missing[index] += 1
                            for column, value in numbers.items():
                                if value is not None:
                                    miss_sums[index][column] += value
                    rows_total += 1
                    if rows_total % CHECKPOINT_ROWS == 0:
                        context.update(currentFile=name, fileIndex=file_index,
                                       fileCount=len(files), rowsRead=rows_total,
                                       bytesRead=bytes_before + stream.bytes_read,
                                       bytesTotal=bytes_total)
                        context.check_cancelled()
            finally:
                stream.close()
                if firsts is not None:
                    firsts.close()
        except InputError as exc:
            exc.file_name = name
            raise
        for index, _rule in ruled:
            normalised[(file["tableName"], header[index])] = (ruled_hits[index], rows_read)
        bytes_before += stream.bytes_read
        if _stamp(path) != record["stamp"]:
            raise InputError("LD_SOURCE_CHANGED", name, "Source changed while it was read")
        firsts.verify()
        for index, to_table, to_column in fk:
            if not missing[index]:
                continue
            sums = [{"column": header[i],
                     "sum": _decimal_text(miss_sums[index][i]),
                     "tableSum": _decimal_text(totals[i])}
                    for i in numeric]
            evidence = {"rows": missing[index], "tableRows": survivors,
                        "rowShare": str(Decimal(missing[index]) / Decimal(survivors)),
                        "sums": sums}
            if header[index] in key_rules:
                evidence["unmatchedRows"] = unmatched[index]
            card = {"cardId": "card_" + hashlib.sha256(
                        f"{scan_id}|{tid}|{header[index]}".encode("utf-8")).hexdigest()[:16],
                    "kind": "missing_key", "tableId": tid,
                    "table": file["tableName"], "column": header[index],
                    "toTable": to_table, "toColumn": to_column,
                    "evidence": evidence, "decision": None,
                    **card_text(evidence, to_table)}
            cards.append((file["tableName"], index, card))
        context.update(currentFile=name, fileIndex=file_index, fileCount=len(files),
                       rowsRead=rows_total, bytesRead=bytes_before, bytesTotal=bytes_total)
        context.check_cancelled()
    cards.sort(key=lambda entry: (entry[0], entry[1]))
    relationships = []
    for relation in model["relationships"]:
        if relation["status"] != "measured" or len(relation["fromColumns"]) != 1:
            continue
        item = {"fromTable": names[relation["fromTable"]],
                "fromColumn": relation["fromColumns"][0],
                "toTable": names[relation["toTable"]],
                "matchRateRaw": rate_text(relation["matched"], relation["total"])}
        hit = normalised.get((item["fromTable"], item["fromColumn"]))
        if hit is not None:
            item["matchRateNormalised"] = rate_text(*hit)
        relationships.append(item)
    return {"cards": [entry[2] for entry in cards], "relationships": relationships,
            "passB": {"elapsedSeconds": round(max(time.perf_counter() - started, 1e-6), 6),
                      "peakMemoryBytes": _peak_memory_bytes()}}

"""Streaming column counters and the derived `dataProfile` (feature 012, T013).

One forward pass per source keeps only counters, bounded example indexes, a
200-row head for the existing rule probes and 64-bit hashes.  It never keeps the
measured rows and never reads a source twice.

The output follows the 006 contract (`assistant_data_profile`) field for field.
Value dictionaries stay exact until 50,000 distinct values; beyond that a temp
sqlite table keeps only a 64-bit hash and its row count for each value, as
research B4 requires, so a wide key column can still be counted exactly for a
relationship without keeping its values in memory.  Findings reuse the existing
006/006A2 helpers so sentences, ids, severities and ordering stay identical.

Bounded behaviours (documented in acceptance.md, not contract changes):
- `DQ_DUPLICATE_ROW` comes from the near-key dictionary, which is exact for
  every fixture table; a table without any near-key column reports no exact
  duplicate rows.
- rule probes select candidates from the first 200 rows and accumulate the
  full-file counts for those candidates.  A column whose final kind differs
  from its head kind is not probed.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
import re
import sqlite3
import tempfile

from pbip_assistant.sources.assistant_cells import (
    CURRENCY_PREFIXES, DATE_TEXT_RE, MAX_TEXT_CHARS, cell_kind,
    date_text_parts, example, number_text_kind,
)
from pbip_assistant.sources.assistant_data_profile import (
    DEFAULT_CELL_BUDGET, MAX_TOP_DISTINCT, MAX_TOP_VALUES, SCHEMA_VERSION,
    _finding, _finding_sort_key, _rate, data_profile_hash,
)
from pbip_assistant.sources.assistant_data_rules import (
    HEAD_ROWS, MAX_RULE_COLUMNS, MIN_HEAD_ROWS,
    _at_least_ninety_five, _date_value, _finding as _rule_finding,
    _product_candidates, _product_holds, _product_values,
)
from pbip_assistant.sources.stream.normalise import text_clean_kinds, trim_row


MAX_EXACT_VALUES = 50_000
KEY_BATCH = 10_000
# Cells analysed per table that may be remembered for repeated values.
ANALYSIS_ENTRIES_PER_TABLE = 16_384
# Placeholders per `IN (...)` lookup, below SQLite's 999 floor for old builds.
CODE_LOOKUP_BATCH = 900
# Value hashes per `IN (...)` probe of a spilled relationship target (same floor).
LOOKUP_KEYS = 900
KIND_ORDER = ("number", "date", "datetime")
DATE_SEPARATORS = ("/", "-", ".")
_TIME_PART = re.compile(r"[ T]\d{1,2}:\d{2}")


def hash64(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def normalise_key(value: str) -> str:
    return " ".join(value.split()).casefold()


def sqlite_int(value: int) -> int:
    """Store an unsigned 64-bit hash in SQLite's signed INTEGER domain."""
    return value - (1 << 64) if value >= (1 << 63) else value


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def row_weight(row: list[str]) -> int:
    return 1 + len(compact(row).encode("utf-8"))


def header_weight(header: list[str]) -> int:
    return 2 + len(compact(header).encode("utf-8"))


def _order(day_first: int, month_first: int) -> str:
    if day_first and month_first:
        return "conflict"
    if day_first:
        return "DMY"
    if month_first:
        return "MDY"
    return "unknown"


def _dec(text: str) -> Decimal | None:
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def _number_text(value: str) -> str | None:
    """Skip values whose first character cannot begin a number-as-text cell."""
    first = value[:1]
    if first.isalpha() and first not in CURRENCY_PREFIXES:
        return None
    return number_text_kind(value)


def _analyse(value: str) -> tuple:
    """Everything add_cell derives from one filled (stripped) value alone.

    (kind, number_text kind, date-text shape parts or False, has a clock part,
    parsed value for min/max or None).  Pure, so a repeated value may reuse it.
    """
    kind = cell_kind(value)
    number_kind = _number_text(value)
    # A NUMBER_RE value has no two date separators, so it never matches DATE_TEXT_RE.
    if kind != "number" and DATE_TEXT_RE.fullmatch(value):
        parts = date_text_parts(value)
        date_text = parts if parts is not None else ()
        clock = _TIME_PART.search(value) is not None
    else:
        date_text, clock = False, False
    parsed = None
    if kind == "number":
        parsed = _dec(value)
    elif kind == "date":
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            parsed = None
    elif kind == "datetime":
        try:
            parsed = datetime.fromisoformat(value.replace(" ", "T", 1))
        except ValueError:
            parsed = None
    return kind, number_kind, date_text, clock, parsed


class ColumnAccumulator:
    """One column's streaming counters and bounded example indexes."""

    __slots__ = (
        "name", "measured", "filled", "empty", "kind_counts", "values",
        "values_db", "values_cursor", "values_path", "values_pending",
        "values_count", "values_finalized",
        "kind_min", "kind_max", "shape_counts", "date_text_time",
        "number_kinds", "first_cell_kind", "first_empty", "first_date_text",
        "first_number_text", "first_number_text_by_kind", "first_negative",
        "code_counts", "code_first", "code_column", "code_db", "code_cursor", "code_path",
        "code_pending", "code_seq", "variant_raw", "variant_raw_group", "variant_raw_first",
        "key_rows", "key_dropped", "key_identical", "key_conflicting",
        "key_examples", "key_duplicates", "key_db", "key_cursor", "key_path",
        "key_count", "use_key_table", "key_pending", "keys_finalized",
        "date_text_count", "number_text_count", "negative_count",
        "has_non_number_text", "clean_cells", "clean_kinds", "analysis", "analysis_room",
    )

    def __init__(self, name: str) -> None:
        self.name = name
        self.measured = self.filled = self.empty = 0
        self.kind_counts = {"number": 0, "date": 0, "datetime": 0, "text": 0}
        self.values: dict[str, int] | None = {}
        self.values_db: sqlite3.Connection | None = None
        self.values_cursor: sqlite3.Cursor | None = None
        self.values_path: str | None = None
        self.values_pending: list[tuple[int, int]] = []
        self.values_count: int | None = None
        self.values_finalized = False
        self.kind_min: dict[str, tuple] = {}
        self.kind_max: dict[str, tuple] = {}
        self.shape_counts = {separator: {"dayFirst": 0, "monthFirst": 0, "ambiguous": 0}
                             for separator in DATE_SEPARATORS}
        self.date_text_time = False
        self.number_kinds = {kind: {"proofA": 0, "proofB": 0, "ambiguous": 0, "neutral": 0}
                             for kind in ("number", "date", "datetime", "text")}
        self.first_cell_kind = {kind: [] for kind in ("number", "date", "datetime", "text")}
        self.first_empty: list[tuple[int, str]] = []
        self.first_date_text: list[tuple[int, str]] = []
        self.first_number_text: list[tuple[int, str]] = []
        self.first_number_text_by_kind = {kind: [] for kind in ("number", "date", "datetime", "text")}
        self.first_negative: list[tuple[int, str]] = []
        self.code_column = self._code_name()
        self.code_counts: dict[str, int] | None = ({} if self.code_column else None)
        self.code_first: dict[str, list[tuple[int, str]]] = {}
        # Past MAX_EXACT_VALUES codes the exact counters move to a temp sqlite
        # table keyed by the exact value (never its hash), first-seen order and
        # the first three (row, raw) examples; only one batch stays in memory.
        self.code_db: sqlite3.Connection | None = None
        self.code_cursor: sqlite3.Cursor | None = None
        self.code_path: str | None = None
        self.code_pending: dict[str, list] = {}
        self.code_seq = 0
        self.variant_raw: dict[str, int] | None = {}
        self.variant_raw_group: dict[str, str] = {}
        self.variant_raw_first: dict[str, list[int]] = {}
        self.key_rows: dict[int, tuple[int, int]] | None = {}
        self.key_dropped = False
        self.key_identical = 0
        self.key_conflicting = 0
        self.key_examples: list[int] = []
        self.key_duplicates = 0
        self.key_db: sqlite3.Connection | None = None
        self.key_cursor: sqlite3.Cursor | None = None
        self.key_path: str | None = None
        self.key_count: int | None = None
        self.use_key_table = False
        self.key_pending: list[tuple[int, int, int]] = []
        self.keys_finalized = False
        self.date_text_count = self.number_text_count = self.negative_count = 0
        self.has_non_number_text = False
        self.clean_cells = 0
        self.clean_kinds = [0, 0, 0]
        # Bounded per-pass reuse of _analyse for repeated values (no copy of the
        # value: the key is the same string object the counters already hold).
        self.analysis: dict[str, tuple] | None = {}
        self.analysis_room = ANALYSIS_ENTRIES_PER_TABLE

    def _code_name(self) -> bool:
        normalized = "".join(character for character in self.name.lower() if character.isalnum())
        return normalized.endswith(("id", "code", "no"))

    def _add_value(self, value: str) -> None:
        if self.values_db is not None:
            self.values_finalized = False
            self.values_pending.append((sqlite_int(hash64(value)), 1))
            if len(self.values_pending) >= KEY_BATCH:
                self._flush_values()
            return
        assert self.values is not None
        if value in self.values:
            self.values[value] += 1
            return
        self.values[value] = 1
        if len(self.values) > MAX_EXACT_VALUES:
            self.variant_raw = None
            self.variant_raw_group = {}
            self.variant_raw_first = {}
            self._switch_values_table()

    def _flush_values(self) -> None:
        if not self.values_pending or self.values_cursor is None:
            return
        pending = self.values_pending
        self.values_pending = []
        self.values_cursor.executemany(
            "INSERT INTO counts(hash,n) VALUES(?,?) "
            "ON CONFLICT(hash) DO UPDATE SET n = n + excluded.n", pending)

    def _switch_values_table(self) -> None:
        handle, path = tempfile.mkstemp(prefix="f012-values-", suffix=".sqlite")
        os.close(handle)
        self.values_path = path
        connection = None
        try:
            connection = sqlite3.connect(path)
            connection.execute("PRAGMA journal_mode=OFF")
            connection.execute("PRAGMA synchronous=OFF")
            connection.execute("PRAGMA cache_size=-8192")
            connection.execute("CREATE TABLE counts (hash INTEGER PRIMARY KEY, n INTEGER)")
            cursor = connection.cursor()
            cursor.executemany("INSERT INTO counts(hash,n) VALUES(?,?)",
                               ((sqlite_int(hash64(value)), count)
                                for value, count in self.values.items()))
        except Exception:
            if connection is not None:
                connection.close()
            try:
                os.unlink(path)
            except OSError:
                pass
            self.values_path = None
            raise
        self.values_db, self.values_cursor = connection, cursor
        self.values = None

    def _finalize_values(self) -> None:
        if self.values_db is None or self.values_finalized:
            return
        self._flush_values()
        self.values_count = int(self.values_cursor.execute(
            "SELECT COUNT(*) FROM counts").fetchone()[0])
        self.values_finalized = True

    def iter_counts(self):
        """(signed 64-bit value hash, row count) for every filled value."""
        if self.values is not None:
            for value, count in self.values.items():
                yield sqlite_int(hash64(value)), count
        elif self.values_db is not None:
            self._flush_values()
            yield from self.values_cursor.execute("SELECT hash, n FROM counts")

    def value_index(self) -> "ValueIndex | None":
        """Exact membership of this column's values, bounded by its own storage."""
        if self.values is not None:
            return ValueIndex(self, {sqlite_int(hash64(value)) for value in self.values})
        if self.values_db is not None:
            self._flush_values()
            return ValueIndex(self, None)
        return None

    def add_cell(self, raw_value: str, value: str, index: int, *, blank: bool,
                 row_hash: int) -> Decimal | None:
        """Count one cell; returns its Decimal when the cell is a number."""
        self.measured += 1
        kind = "empty"
        parsed = None
        if not value:
            self.empty += 1
            if not blank and len(self.first_empty) < 3:
                self.first_empty.append((index, ""))
        else:
            cache = self.analysis
            info = cache.get(value) if cache is not None else None
            if info is None:
                info = _analyse(value)
                if cache is not None and len(cache) < self.analysis_room:
                    cache[value] = info
            kind, number_kind, date_text, clock, parsed = info
            self.filled += 1
            self.kind_counts[kind] += 1
            self._add_value(value)
            if len(self.first_cell_kind[kind]) < 3:
                self.first_cell_kind[kind].append((index, raw_value))
            if number_kind is not None:
                self.number_kinds[kind][number_kind] += 1
                self.number_text_count += 1
                if len(self.first_number_text) < 3:
                    self.first_number_text.append((index, raw_value))
                if len(self.first_number_text_by_kind[kind]) < 3:
                    self.first_number_text_by_kind[kind].append((index, raw_value))
            # cell_kind is "number" exactly when NUMBER_RE matches the value.
            if kind != "number":
                self.has_non_number_text = True
            kinds = text_clean_kinds(value)
            if kinds is not None:
                self.clean_cells += 1
                for position, flag in enumerate(kinds):
                    self.clean_kinds[position] += flag
            if parsed is not None:
                self._track_parsed(kind, parsed, value)
            if date_text is not False:
                self.date_text_count += 1
                if len(self.first_date_text) < 3:
                    self.first_date_text.append((index, raw_value))
                if date_text:
                    separator, first, second = date_text
                    if 0 < first <= 31 and 0 < second <= 31:
                        if first > 12 and second <= 12:
                            self.shape_counts[separator]["dayFirst"] += 1
                        elif first <= 12 and second > 12:
                            self.shape_counts[separator]["monthFirst"] += 1
                        elif first <= 12 and second <= 12:
                            self.shape_counts[separator]["ambiguous"] += 1
                if clock:
                    self.date_text_time = True
            if kind == "number" and parsed < 0:
                self.negative_count += 1
                if len(self.first_negative) < 3:
                    self.first_negative.append((index, raw_value))
            if self.variant_raw is not None:
                self.variant_raw[raw_value] = self.variant_raw.get(raw_value, 0) + 1
                if raw_value not in self.variant_raw_group:
                    self.variant_raw_group[raw_value] = normalise_key(raw_value)
                firsts = self.variant_raw_first.setdefault(raw_value, [])
                if len(firsts) < 3:
                    firsts.append(index)
                if self.values is not None and len(self.values) > MAX_TOP_DISTINCT:
                    self.variant_raw = None
                    self.variant_raw_group = {}
                    self.variant_raw_first = {}
            if self.code_counts is not None:
                self.code_counts[value] = self.code_counts.get(value, 0) + 1
                firsts = self.code_first.setdefault(value, [])
                if len(firsts) < 3:
                    firsts.append((index, raw_value))
                if len(self.code_counts) > MAX_EXACT_VALUES:
                    self._switch_code_table()
            elif self.code_db is not None:
                entry = self.code_pending.get(value)
                if entry is None:
                    self.code_seq += 1
                    self.code_pending[value] = [1, self.code_seq, [(index, raw_value)]]
                    if len(self.code_pending) >= KEY_BATCH:
                        self._flush_codes()
                else:
                    entry[0] += 1
                    if len(entry[2]) < 3:
                        entry[2].append((index, raw_value))
        self._update_key(value, index, row_hash)
        return parsed if kind == "number" else None

    def _switch_code_table(self) -> None:
        handle, path = tempfile.mkstemp(prefix="f012-codes-", suffix=".sqlite")
        os.close(handle)
        self.code_path = path
        connection = None
        try:
            connection = sqlite3.connect(path)
            connection.execute("PRAGMA journal_mode=OFF")
            connection.execute("PRAGMA synchronous=OFF")
            connection.execute("PRAGMA cache_size=-8192")
            connection.execute("CREATE TABLE codes (value TEXT PRIMARY KEY, n INTEGER, "
                               "seq INTEGER, ex TEXT)")
            cursor = connection.cursor()
            cursor.executemany(
                "INSERT INTO codes(value,n,seq,ex) VALUES(?,?,?,?)",
                ((value, count, seq, json.dumps(self.code_first[value], ensure_ascii=False))
                 for seq, (value, count) in enumerate(self.code_counts.items())))
        except Exception:
            if connection is not None:
                connection.close()
            try:
                os.unlink(path)
            except OSError:
                pass
            self.code_path = None
            raise
        self.code_db, self.code_cursor = connection, cursor
        self.code_seq = len(self.code_counts)
        self.code_counts = None
        self.code_first = {}

    def _flush_codes(self) -> None:
        if not self.code_pending or self.code_cursor is None:
            return
        pending = self.code_pending
        self.code_pending = {}
        values = list(pending)
        stored: dict[str, tuple[int, str]] = {}
        for start in range(0, len(values), CODE_LOOKUP_BATCH):
            chunk = values[start:start + CODE_LOOKUP_BATCH]
            stored.update((value, (count, examples)) for value, count, examples in self.code_cursor.execute(
                "SELECT value, n, ex FROM codes WHERE value IN (%s)" % ",".join("?" * len(chunk)),
                chunk).fetchall())
        inserts, updates = [], []
        for value, (count, seq, examples) in pending.items():
            previous = stored.get(value)
            if previous is None:
                inserts.append((value, count, seq, json.dumps(examples, ensure_ascii=False)))
                continue
            kept = json.loads(previous[1])
            if len(kept) < 3:
                kept += [list(item) for item in examples[:3 - len(kept)]]
                updates.append((count, json.dumps(kept, ensure_ascii=False), value))
            else:
                updates.append((count, previous[1], value))
        if inserts:
            self.code_cursor.executemany("INSERT INTO codes(value,n,seq,ex) VALUES(?,?,?,?)", inserts)
        if updates:
            self.code_cursor.executemany("UPDATE codes SET n = n + ?, ex = ? WHERE value = ?", updates)

    def _code_duplicates(self) -> tuple[int, list[tuple[int, str]]]:
        """(rows carrying a repeated code, first examples in first-seen code order)."""
        indexes: list[tuple[int, str]] = []
        if self.code_counts is not None:
            duplicate_count = sum(count for count in self.code_counts.values() if count >= 2)
            if duplicate_count:
                for value, count in self.code_counts.items():
                    if count < 2:
                        continue
                    indexes.extend(self.code_first.get(value, []))
                    if len(indexes) >= 3:
                        break
            return duplicate_count, indexes
        if self.code_cursor is None:
            return 0, indexes
        self._flush_codes()
        duplicate_count = int(self.code_cursor.execute(
            "SELECT COALESCE(SUM(n), 0) FROM codes WHERE n >= 2").fetchone()[0])
        if duplicate_count:
            for (examples,) in self.code_cursor.execute(
                    "SELECT ex FROM codes WHERE n >= 2 ORDER BY seq").fetchall():
                indexes.extend((index, raw) for index, raw in json.loads(examples))
                if len(indexes) >= 3:
                    break
        return duplicate_count, indexes

    def _update_key(self, value: str, index: int, row_hash: int) -> None:
        if self.key_db is not None:
            if not value:
                self.key_dropped = True
                return
            self.key_pending.append(
                (sqlite_int(hash64(normalise_key(value))), sqlite_int(row_hash), index + 1))
            if len(self.key_pending) >= KEY_BATCH:
                self._flush_keys()
            return
        if self.key_rows is None or self.key_dropped:
            return
        if not value:
            self.key_rows = None
            self.key_dropped = True
            return
        key = hash64(normalise_key(value))
        previous = self.key_rows.get(key)
        if previous is None:
            self.key_rows[key] = (row_hash, index + 1)
        else:
            self.key_duplicates += 1
            if previous[0] == row_hash:
                self.key_identical += 1
            else:
                self.key_conflicting += 1
            if len(self.key_examples) < 3:
                self.key_examples.append(index + 1)
            if self.measured >= 10_000 and self.key_duplicates * 100 > self.measured:
                self.key_rows = None
                self.key_dropped = True
                return
        if self.measured >= 10_000 and len(self.key_rows) > MAX_TOP_DISTINCT:
            self._switch_key_table()

    def _flush_keys(self) -> None:
        if not self.key_pending or self.key_cursor is None:
            return
        pending = self.key_pending
        self.key_pending = []
        self.key_cursor.executemany(
            "INSERT INTO keys(key_hash,row_hash,row_number) VALUES(?,?,?)", pending)

    def _switch_key_table(self) -> None:
        handle, path = tempfile.mkstemp(prefix="f012-key-", suffix=".sqlite")
        os.close(handle)
        self.key_path = path
        connection = None
        try:
            connection = sqlite3.connect(path)
            connection.execute("PRAGMA journal_mode=OFF")
            connection.execute("PRAGMA synchronous=OFF")
            connection.execute("PRAGMA cache_size=-8192")
            connection.execute(
                "CREATE TABLE keys (key_hash INTEGER, row_hash INTEGER, row_number INTEGER)")
            cursor = connection.cursor()
            cursor.executemany(
                "INSERT INTO keys(key_hash,row_hash,row_number) VALUES(?,?,?)",
                ((sqlite_int(key), sqlite_int(row), number)
                 for key, (row, number) in self.key_rows.items()))
        except Exception:
            if connection is not None:
                connection.close()
            try:
                os.unlink(path)
            except OSError:
                pass
            self.key_path = None
            raise
        self.key_db, self.key_cursor = connection, cursor
        self.use_key_table = True
        self.key_rows = None

    def _finalize_keys(self) -> None:
        if self.key_db is None or self.keys_finalized:
            return
        self._flush_keys()
        self.key_cursor.execute("CREATE INDEX IF NOT EXISTS keys_key ON keys(key_hash)")
        self.key_count = int(self.key_cursor.execute(
            "SELECT COUNT(DISTINCT key_hash) FROM keys").fetchone()[0])
        self.key_identical = self.key_conflicting = self.key_duplicates = 0
        self.key_examples = []
        if (self.kind() == "text" and self.empty == 0 and not self.key_dropped
                and self.key_count < self.measured
                and self.key_count * 100 >= self.measured * 99):
            rows = self.key_cursor.execute(
                "SELECT k.row_hash, f.row_hash, k.row_number "
                "FROM keys k "
                "JOIN (SELECT key_hash, MIN(row_number) AS first FROM keys "
                "      GROUP BY key_hash HAVING COUNT(*) > 1) g ON k.key_hash = g.key_hash "
                "JOIN keys f ON f.key_hash = g.key_hash AND f.row_number = g.first "
                "WHERE k.row_number != g.first ORDER BY k.row_number")
            for row_hash, first_hash, row_number in rows:
                if row_hash == first_hash:
                    self.key_identical += 1
                else:
                    self.key_conflicting += 1
                if len(self.key_examples) < 3:
                    self.key_examples.append(row_number)
            self.key_duplicates = self.key_identical + self.key_conflicting
        self.keys_finalized = True

    def close(self) -> None:
        if self.key_db is not None:
            self._flush_keys()
            try:
                self.key_db.commit()
            except sqlite3.Error:
                pass
            try:
                self.key_db.close()
            except sqlite3.Error:
                pass
            self.key_db = self.key_cursor = None
        if self.key_path:
            try:
                os.unlink(self.key_path)
            except OSError:
                pass
            self.key_path = None
        if self.values_db is not None:
            try:
                self._flush_values()
                self.values_db.commit()
            except sqlite3.Error:
                pass
            try:
                self.values_db.close()
            except sqlite3.Error:
                pass
            self.values_db = self.values_cursor = None
        if self.values_path:
            try:
                os.unlink(self.values_path)
            except OSError:
                pass
            self.values_path = None
        if self.code_db is not None:
            self.code_pending = {}
            try:
                self.code_db.close()
            except sqlite3.Error:
                pass
            self.code_db = self.code_cursor = None
        if self.code_path:
            try:
                os.unlink(self.code_path)
            except OSError:
                pass
            self.code_path = None

    def _track_parsed(self, kind: str, parsed, value: str) -> None:
        current = self.kind_min.get(kind)
        if current is None or parsed < current[0]:
            self.kind_min[kind] = (parsed, value)
        current = self.kind_max.get(kind)
        if current is None or parsed > current[0]:
            self.kind_max[kind] = (parsed, value)

    @property
    def distinct(self) -> int:
        # key_db tracks near duplicates, values preserves case.
        if self.values is not None:
            return len(self.values)
        if self.values_db is not None:
            self._finalize_values()
            return self.values_count
        return 0

    def kind(self) -> str:
        if not self.filled:
            return "empty"
        return next((candidate for candidate in KIND_ORDER
                     if self.kind_counts[candidate] * 10 >= self.filled * 9), "text")

    def profile(self) -> dict:
        self._finalize_keys()
        kind = self.kind()
        frequencies = self.values
        top = []
        if frequencies is not None and len(frequencies) <= MAX_TOP_DISTINCT:
            top = [{"value": value[:MAX_TEXT_CHARS], "count": count}
                   for value, count in sorted(frequencies.items(),
                                              key=lambda item: (-item[1], item[0]))[:MAX_TOP_VALUES]]
        parsed = kind in KIND_ORDER
        return {
            "name": self.name, "filled": self.filled, "empty": self.empty,
            "emptyRate": _rate(self.empty, self.measured), "kind": kind,
            "invalid": 0 if not parsed else self.filled - self.kind_counts[kind],
            "distinct": self.distinct,
            "unique": self.filled > 0 and self.distinct == self.filled,
            "min": self.kind_min[kind][1] if parsed and kind in self.kind_min else None,
            "max": self.kind_max[kind][1] if parsed and kind in self.kind_max else None,
            "top": top,
        }

    def date_evidence(self, iso_kinds: tuple[str, ...]) -> dict:
        iso = sum(self.kind_counts[kind] for kind in iso_kinds if kind in ("date", "datetime"))
        shapes = [{"separator": separator, **self.shape_counts[separator],
                   "order": _order(self.shape_counts[separator]["dayFirst"],
                                   self.shape_counts[separator]["monthFirst"])}
                  for separator in DATE_SEPARATORS if any(self.shape_counts[separator].values())]
        return {"iso": iso, "shapes": shapes}

    def number_evidence(self, cell_kinds: tuple[str, ...]) -> dict:
        counts = {"proofA": 0, "proofB": 0, "ambiguous": 0, "neutral": 0}
        for kind in cell_kinds:
            for key, count in self.number_kinds[kind].items():
                counts[key] += count
        if counts["proofA"] and counts["proofB"]:
            style = "conflict"
        elif counts["proofA"]:
            style = "A"
        elif counts["proofB"]:
            style = "B"
        else:
            style = "unknown"
        return {**counts, "style": style}

    def _invalid_examples(self, kind: str) -> list[tuple[int, str]]:
        entries = []
        for cell_kind_name in ("number", "date", "datetime", "text"):
            if cell_kind_name == kind:
                continue
            entries.extend(self.first_cell_kind[cell_kind_name])
        entries.sort()
        return entries[:3]

    def _number_text_invalid(self) -> int:
        return sum(sum(self.number_kinds[kind].values())
                   for kind in ("date", "datetime", "text"))

    def _number_text_invalid_examples(self) -> list[tuple[int, str]]:
        entries = []
        for kind in ("date", "datetime", "text"):
            entries.extend(self.first_number_text_by_kind[kind])
        entries.sort()
        return entries[:3]

    def findings(self, table: dict, profile: dict, blank_count: int, measured: int) -> list[dict]:
        found = []
        kind = profile["kind"]

        if self.code_column and self.filled >= 2 and profile["distinct"] < self.filled \
                and profile["distinct"] * 10 >= self.filled * 9:
            duplicate_count, indexes = self._code_duplicates()
            if duplicate_count:
                indexes.sort()
                found.append(_finding("DQ_DUPLICATE_KEY", "high", table, self.name,
                                      duplicate_count, self.filled,
                                      [example(index, raw) for index, raw in indexes[:3]]))

        if kind == "text" and profile["distinct"] <= MAX_TOP_DISTINCT and self.variant_raw:
            groups: dict[str, dict[str, int]] = {}
            for raw, count in self.variant_raw.items():
                groups.setdefault(self.variant_raw_group[raw], {})[raw] = count
            variant_total = 0
            variant_entries: list[tuple[int, str]] = []
            for forms in groups.values():
                if len(forms) < 2:
                    continue
                most_common = min(forms.items(), key=lambda item: (-item[1], item[0]))[0]
                for form, count in forms.items():
                    if form == most_common:
                        continue
                    variant_total += count
                    for index in self.variant_raw_first.get(form, []):
                        variant_entries.append((index, form))
            if variant_total:
                variant_entries.sort()
                found.append(_finding("DQ_CASE_WHITESPACE_VARIANT", "medium", table, self.name,
                                      variant_total, self.filled,
                                      [example(index, raw) for index, raw in variant_entries[:3]]))

        if kind in KIND_ORDER and profile["invalid"] > 0:
            invalid = self._invalid_examples(kind)
            if kind == "number":
                number_matches = self._number_text_invalid()
                if number_matches:
                    found.append(_finding(
                        "DQ_NUMBER_AS_TEXT", "medium", table, self.name, number_matches, self.filled,
                        [example(index, raw) for index, raw in self._number_text_invalid_examples()],
                        number_evidence_value=self.number_evidence(("date", "datetime", "text"))))
                if number_matches < profile["invalid"]:
                    found.append(_finding("DQ_MIXED_TYPE", "medium", table, self.name,
                                          profile["invalid"], self.filled,
                                          [example(index, raw) for index, raw in invalid],
                                          date_evidence_value=None))
            else:
                found.append(_finding("DQ_MIXED_TYPE", "medium", table, self.name,
                                      profile["invalid"], self.filled,
                                      [example(index, raw) for index, raw in invalid],
                                      date_evidence_value=self.date_evidence((kind,))))

        non_blank_empty = self.empty - blank_count
        if 0 < self.empty < measured and non_blank_empty:
            found.append(_finding("DQ_MISSING_VALUE", "medium" if self._code_name() else "low",
                                  table, self.name, non_blank_empty, measured - blank_count,
                                  [example(index, "") for index, _ in self.first_empty[:3]]))

        if kind == "text" and self.filled:
            if (self.kind_counts["date"] + self.kind_counts["datetime"] + self.date_text_count) * 10 \
                    >= self.filled * 9 and self.date_text_count:
                found.append(_finding("DQ_DATE_AS_TEXT", "low", table, self.name,
                                      self.date_text_count, self.filled,
                                      [example(index, raw) for index, raw in self.first_date_text[:3]],
                                      date_evidence_value=self.date_evidence(("date", "datetime"))))

        if kind == "text" and self.filled:
            if self.number_text_count * 10 >= self.filled * 9 and self.has_non_number_text:
                found.append(_finding(
                    "DQ_NUMBER_AS_TEXT", "medium", table, self.name, self.number_text_count, self.filled,
                    [example(index, raw) for index, raw in self.first_number_text[:3]],
                    number_evidence_value=self.number_evidence(("number", "date", "datetime", "text"))))

        if kind == "number":
            numeric = self.kind_counts["number"]
            if self.negative_count and self.negative_count * 2 < numeric:
                found.append(_finding("DQ_NEGATIVE_NUMBER", "low", table, self.name,
                                      self.negative_count, numeric,
                                      [example(index, raw) for index, raw in self.first_negative[:3]]))
        return found

    def near_key(self, profile: dict) -> bool:
        return (not self.key_dropped and profile["kind"] == "text" and profile["empty"] == 0
                and self.measured > 0
                and profile["distinct"] * 100 >= self.measured * 99
                and profile["distinct"] < self.measured)


class ValueIndex:
    """Exact membership of one column's values: a bounded set or its sqlite table."""

    __slots__ = ("_values", "_cursor")

    def __init__(self, column: ColumnAccumulator, values: set[int] | None) -> None:
        self._values = values
        self._cursor = None if values is not None else column.values_cursor

    def contains(self, key: int) -> bool:
        if self._values is not None:
            return key in self._values
        return self._cursor.execute(
            "SELECT 1 FROM counts WHERE hash = ?", (key,)).fetchone() is not None

    def split(self, counts) -> tuple[int, int]:
        """(rows whose value is in this index, all rows) over (value hash, rows) pairs.

        Same sums as `contains` per pair; the sqlite table is probed with one
        `IN (...)` lookup per LOOKUP_KEYS pairs instead of one query per pair.
        """
        matched = total = 0
        if self._values is not None:
            values = self._values
            for key, count in counts:
                total += count
                if key in values:
                    matched += count
            return matched, total
        limit = LOOKUP_KEYS
        db = self._cursor.connection
        if hasattr(db, "getlimit"):
            limit = min(limit, db.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER))
        batch: list[tuple[int, int]] = []
        for pair in counts:
            batch.append(pair)
            if len(batch) >= limit:
                found, rows = self._split_batch(batch)
                matched, total, batch = matched + found, total + rows, []
        if batch:
            found, rows = self._split_batch(batch)
            matched, total = matched + found, total + rows
        return matched, total

    def _split_batch(self, batch: list[tuple[int, int]]) -> tuple[int, int]:
        present = {key for (key,) in self._cursor.execute(
            "SELECT hash FROM counts WHERE hash IN (%s)" % ",".join("?" * len(batch)),
            [key for key, _ in batch]).fetchall()}
        return (sum(count for key, count in batch if key in present),
                sum(count for _, count in batch))


class _Probe:
    __slots__ = ("kind", "indexes", "names", "total", "correct", "violations",
                 "discount_count", "discount_total")

    def __init__(self, kind: str, indexes: list[int], names: list[str]) -> None:
        self.kind = kind
        self.indexes = indexes
        self.names = names
        self.total = self.correct = self.discount_count = self.discount_total = 0
        self.violations: list[tuple[int, str]] = []


class TableAccumulator:
    """One table's streaming state, bounded head and rule probes."""

    def __init__(self, table_id: str, name: str, header: list[str]) -> None:
        self.table_id = table_id
        self.name = name
        self.header = list(header)
        self.columns = [ColumnAccumulator(column) for column in header]
        room = max(64, ANALYSIS_ENTRIES_PER_TABLE // max(1, len(header)))
        for column in self.columns:
            column.analysis_room = room
        self.rows = 0
        self.weight = header_weight(header)
        self.blank_count = 0
        self.first_blank: list[int] = []
        self.head: list[list[str]] = []
        self.probes: list[_Probe] | None = None
        self.probes_ready = False
        self._kinds: list[str] = []
        self.reopen = None
        self.trimmed = 0

    def meta(self) -> dict:
        return {"id": self.table_id, "name": self.name}

    def add_row(self, row: list[str], *, compact_row: str | None = None,
                weight: int | None = None) -> tuple[int, int]:
        """Count one row; returns the (zero, non-zero) number-cell bit masks."""
        stripped, trimmed = trim_row(row)
        self.trimmed += trimmed
        blank = not any(stripped)
        if compact_row is None:
            compact_row = compact(stripped)
        row_hash = hash64(compact_row)
        index = self.rows
        zero = nonzero = 0
        for position, (column, raw, value) in enumerate(zip(self.columns, row, stripped, strict=True)):
            parsed = column.add_cell(raw, value, index, blank=blank, row_hash=row_hash)
            if parsed is not None:
                if parsed:
                    nonzero |= 1 << position
                else:
                    zero |= 1 << position
        if blank:
            self.blank_count += 1
            if len(self.first_blank) < 3:
                self.first_blank.append(index)
        self.rows += 1
        self.weight += weight if weight is not None else row_weight(stripped)
        if len(self.head) < HEAD_ROWS:
            self.head.append(stripped)
            if len(self.head) == HEAD_ROWS:
                # _build_probes applies the probes to every buffered head row.
                self._build_probes()
        elif self.probes is not None:
            self._apply_probes(stripped, index)
        return zero, nonzero

    def release_analysis(self) -> None:
        """Drop the per-value analysis memo once the table's rows are read."""
        for column in self.columns:
            column.analysis = None

    def _head_kinds(self) -> list[str]:
        kinds = []
        for column_index in range(len(self.header)):
            counts = {"number": 0, "date": 0, "datetime": 0, "text": 0}
            filled = 0
            for row in self.head:
                value = row[column_index]
                if not value:
                    continue
                filled += 1
                counts[cell_kind(value)] += 1
            if not filled:
                kinds.append("empty")
            else:
                kinds.append(next((candidate for candidate in KIND_ORDER
                                   if counts[candidate] * 10 >= filled * 9), "text"))
        return kinds

    def _build_probes(self) -> None:
        kinds = self._head_kinds()
        self._kinds = kinds
        probes: list[_Probe] = []
        date_columns = [(index, self.header[index], kinds[index])
                        for index in range(len(self.header))
                        if kinds[index] in ("date", "datetime")][:MAX_RULE_COLUMNS]
        for position, (left_index, left_name, left_kind) in enumerate(date_columns):
            for right_index, right_name, right_kind in date_columns[position + 1:]:
                if right_kind != left_kind:
                    continue
                equal = sufficient = 0
                for row in self.head:
                    left = _date_value(row[left_index], left_kind)
                    right = _date_value(row[right_index], right_kind)
                    if left is None or right is None:
                        continue
                    sufficient += 1
                    if left == right:
                        equal += 1
                if sufficient == 0 or _at_least_ninety_five(equal, sufficient):
                    continue
                for first_index, second_index, first_name, second_name in (
                        (left_index, right_index, left_name, right_name),
                        (right_index, left_index, right_name, left_name)):
                    head_correct = head_sufficient = 0
                    for row in self.head:
                        first = _date_value(row[first_index], left_kind)
                        second = _date_value(row[second_index], right_kind)
                        if first is None or second is None:
                            continue
                        head_sufficient += 1
                        if first <= second:
                            head_correct += 1
                    if head_sufficient >= MIN_HEAD_ROWS and _at_least_ninety_five(head_correct,
                                                                                 head_sufficient):
                        probes.append(_Probe("date", [first_index, second_index],
                                             [first_name, second_name]))
        number_columns = [(index, self.header[index]) for index in range(len(self.header))
                          if kinds[index] == "number"][:MAX_RULE_COLUMNS]
        for result_index, result_name in reversed(number_columns):
            for first, second, third in _product_candidates(number_columns, result_index):
                indexes = [result_index, first[0], second[0]] + ([third[0]] if third else [])
                head_correct = head_sufficient = 0
                head_values = set()
                for row in self.head:
                    values = _product_values(row, indexes)
                    if values is None:
                        continue
                    head_sufficient += 1
                    head_values.add(values[0])
                    if _product_holds(values):
                        head_correct += 1
                if len(head_values) < 3:
                    continue
                if head_sufficient < MIN_HEAD_ROWS or not _at_least_ninety_five(head_correct,
                                                                                head_sufficient):
                    continue
                names = [result_name, first[1], second[1]] + ([third[1]] if third else [])
                probes.append(_Probe("product", indexes, names))
        self.probes = probes
        self.probes_ready = True
        for index, row in enumerate(self.head):
            self._apply_probes(row, index)

    def _apply_probes(self, row: list[str], index: int) -> None:
        for probe in self.probes or ():
            if probe.kind == "date":
                first = _date_value(row[probe.indexes[0]], self._kinds[probe.indexes[0]])
                second = _date_value(row[probe.indexes[1]], self._kinds[probe.indexes[1]])
                if first is None or second is None:
                    continue
                probe.total += 1
                if first <= second:
                    probe.correct += 1
                elif len(probe.violations) < 3:
                    probe.violations.append((index, row[probe.indexes[0]]))
            else:
                values = _product_values(row, probe.indexes)
                if values is None:
                    continue
                probe.total += 1
                if _product_holds(values):
                    probe.correct += 1
                elif len(probe.violations) < 3:
                    probe.violations.append((index, row[probe.indexes[0]]))
                if len(probe.indexes) == 4:
                    probe.discount_total += 1
                    if values[2] > values[0] * values[1]:
                        probe.discount_count += 1

    def rule_findings(self, profiles: list[dict]) -> list[dict]:
        if not self.probes_ready:
            self._build_probes()
        found: list[dict] = []
        used_sets: set[frozenset[int]] = set()
        date_columns = [(index, column["name"], column["kind"])
                        for index, column in enumerate(profiles)
                        if column["kind"] in ("date", "datetime")][:MAX_RULE_COLUMNS]
        by_indexes = {tuple(probe.indexes): probe for probe in (self.probes or ())}
        for position, (left_index, left_name, left_kind) in enumerate(date_columns):
            for right_index, right_name, right_kind in date_columns[position + 1:]:
                if right_kind != left_kind:
                    continue
                equal = sufficient = 0
                for row in self.head:
                    left = _date_value(row[left_index], left_kind)
                    right = _date_value(row[right_index], right_kind)
                    if left is None or right is None:
                        continue
                    sufficient += 1
                    if left == right:
                        equal += 1
                if sufficient == 0 or _at_least_ninety_five(equal, sufficient):
                    continue
                for first_index, second_index, first_name, second_name in (
                        (left_index, right_index, left_name, right_name),
                        (right_index, left_index, right_name, left_name)):
                    head_correct = head_sufficient = 0
                    for row in self.head:
                        first = _date_value(row[first_index], left_kind)
                        second = _date_value(row[second_index], right_kind)
                        if first is None or second is None:
                            continue
                        head_sufficient += 1
                        if first <= second:
                            head_correct += 1
                    if head_sufficient < MIN_HEAD_ROWS or not _at_least_ninety_five(head_correct,
                                                                                     head_sufficient):
                        continue
                    probe = by_indexes.get((first_index, second_index))
                    if probe is None:
                        break
                    if _at_least_ninety_five(probe.correct, probe.total) and probe.violations:
                        used = frozenset((first_index, second_index))
                        if used not in used_sets:
                            used_sets.add(used)
                            found.append(_rule_finding(
                                "DQ_RULE_DATE_ORDER", self.meta(), f"{first_name} \u2264 {second_name}",
                                [first_name, second_name], probe.total - probe.correct, probe.total,
                                f"{self.name}: {probe.total - probe.correct} dòng có {first_name} sau {second_name}",
                                [example(index, value) for index, value in probe.violations]))
                    break
        number_columns = [(index, column["name"]) for index, column in enumerate(profiles)
                          if column["kind"] == "number"][:MAX_RULE_COLUMNS]
        for result_index, result_name in reversed(number_columns):
            for first, second, third in _product_candidates(number_columns, result_index):
                indexes = [result_index, first[0], second[0]] + ([third[0]] if third else [])
                head_correct = head_sufficient = 0
                head_values = set()
                for row in self.head:
                    values = _product_values(row, indexes)
                    if values is None:
                        continue
                    head_sufficient += 1
                    head_values.add(values[0])
                    if _product_holds(values):
                        head_correct += 1
                if len(head_values) < 3:
                    continue
                if head_sufficient < MIN_HEAD_ROWS or not _at_least_ninety_five(head_correct,
                                                                                head_sufficient):
                    continue
                probe = by_indexes.get(tuple(indexes))
                if probe is None:
                    break
                if _at_least_ninety_five(probe.correct, probe.total) and probe.violations:
                    used = frozenset(indexes)
                    if used not in used_sets:
                        used_sets.add(used)
                        names = [result_name, first[1], second[1]] + ([third[1]] if third else [])
                        expression = f"{result_name} = {first[1]} \u00d7 {second[1]}"
                        sentence = (f"{self.name}: {probe.total - probe.correct} dòng có {result_name} khác "
                                    f"{first[1]} \u00d7 {second[1]}")
                        if third is not None:
                            expression += f" \u2212 {third[1]}"
                            sentence += f" \u2212 {third[1]}"
                        found.append(_rule_finding(
                            "DQ_RULE_PRODUCT", self.meta(), expression, names,
                            probe.total - probe.correct, probe.total, sentence,
                            [example(index, value) for index, value in probe.violations]))
                break
        return found

    def near_key_column(self) -> ColumnAccumulator | None:
        for column, profile in zip(self.columns, self.column_profiles(), strict=True):
            if column.near_key(profile):
                return column
        return None

    def column_profiles(self) -> list[dict]:
        return [column.profile() for column in self.columns]

    def close(self) -> None:
        for column in self.columns:
            column.close()

    def discount_counts(self, columns: list[str]) -> tuple[int, int]:
        for probe in self.probes or ():
            if probe.kind == "product" and probe.names == list(columns):
                return probe.discount_count, probe.discount_total
        return 0, 0

    def findings(self) -> list[dict]:
        profiles = self.column_profiles()
        found: list[dict] = []
        for column, profile in zip(self.columns, profiles, strict=True):
            found.extend(column.findings(self.meta(), profile, self.blank_count, self.rows))
        if self.blank_count:
            found.append(_finding("DQ_BLANK_ROW", "medium", self.meta(), None, self.blank_count, self.rows,
                                  [example(index, "") for index in self.first_blank[:3]]))
        near_key = self.near_key_column()
        if near_key is not None and near_key.key_identical:
            found.append(_finding("DQ_DUPLICATE_ROW", "medium", self.meta(), None,
                                  near_key.key_identical, self.rows,
                                  [example(index - 1, None) for index in near_key.key_examples[:3]]))
        found.extend(self.rule_findings(profiles))
        return found


def build_data_profile(accumulators: list[TableAccumulator], *, snapshot_hash: str,
                       cell_budget: int = DEFAULT_CELL_BUDGET) -> dict:
    ordered = sorted(accumulators, key=lambda table: table.table_id)
    table_profiles = []
    findings: list[dict] = []
    for accumulator in ordered:
        profiles = accumulator.column_profiles()
        table_profiles.append({
            "tableId": accumulator.table_id, "name": accumulator.name,
            "rowCount": accumulator.rows, "measuredRows": accumulator.rows,
            "columns": profiles,
        })
        findings.extend(accumulator.findings())
    findings.sort(key=_finding_sort_key)
    for finding in findings:
        finding.setdefault("dateEvidence", None)
        finding.setdefault("numberEvidence", None)
    counts = {"findings": len(findings), "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        counts[finding["severity"]] += 1
    profile = {
        "schemaVersion": SCHEMA_VERSION, "snapshotHash": snapshot_hash, "scope": "full",
        "cellBudget": cell_budget, "tables": table_profiles, "findings": findings, "counts": counts,
        "rules": {"truncated": False},
    }
    profile["profileHash"] = data_profile_hash(profile)
    return profile


def duplicate_keys(accumulators: list[TableAccumulator]) -> list[dict]:
    entries = []
    for accumulator in sorted(accumulators, key=lambda table: table.table_id):
        for column, profile in zip(accumulator.columns, accumulator.column_profiles(), strict=True):
            if not column.near_key(profile):
                continue
            entries.append({
                "tableId": accumulator.table_id, "table": accumulator.name,
                "columns": [column.name],
                "identicalRows": column.key_identical,
                "conflictingRows": column.key_conflicting,
                "exampleRows": list(column.key_examples[:3]),
            })
    return entries

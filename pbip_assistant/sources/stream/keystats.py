"""Bounded structures and exact normalised key statistics (feature 017).

Every structure here keeps entries in RAM while a shared per-operation
``Budget`` allows it (and at most ``MAX_EXACT`` per structure, the pass-A
bound), then spills to its own temporary SQLite file.  A structure owns its
file and its connection; both are created, used and closed by the thread
that runs the operation (never shared across threads), and ``close()``
deletes the file.  Statistics that are new in 017 compare the actual
strings (``TEXT`` keys), never 64-bit hashes; duplicate-row identity keeps
the hash scheme of the 012/013 de-duplication so pass C reproduces it.
"""
from __future__ import annotations

import os
import sqlite3
import tempfile

from pbip_assistant.sources.stream.normalise import (
    apply_key, match_key, strip_leading_zeros)

MAX_EXACT = 50_000
BATCH = 10_000
DEFAULT_BUDGET = 200_000
TEMP_PREFIX = "f017-"


class Budget:
    """Total RAM entries one operation may hold across all its structures."""

    def __init__(self, limit: int = DEFAULT_BUDGET) -> None:
        self.left = limit

    def take(self) -> bool:
        if self.left > 0:
            self.left -= 1
            return True
        return False

    def give(self, count: int) -> None:
        self.left += count


def _open_temp(kind: str):
    handle, path = tempfile.mkstemp(prefix=f"{TEMP_PREFIX}{kind}-", suffix=".sqlite")
    os.close(handle)
    try:
        connection = sqlite3.connect(path)
        connection.execute("PRAGMA journal_mode=OFF")
        connection.execute("PRAGMA synchronous=OFF")
        connection.execute("PRAGMA cache_size=-8192")
    except BaseException:
        _remove(path)
        raise
    return path, connection


def _remove(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


class _Spilled:
    path: str | None = None
    connection: sqlite3.Connection | None = None

    def close(self) -> None:
        if self.connection is not None:
            try:
                self.connection.close()
            except sqlite3.Error:
                pass
            self.connection = None
        if self.path is not None:
            _remove(self.path)
            self.path = None

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class ValueStore(_Spilled):
    """Exact ``value -> rows`` counts; ``items()`` in ascending value order."""

    def __init__(self, budget: Budget, limit: int = MAX_EXACT) -> None:
        self.budget, self.limit = budget, limit
        self.counts: dict | None = {}
        self.pending: dict = {}

    @classmethod
    def from_counts(cls, counts: dict, budget: Budget) -> "ValueStore":
        """Read-only view over retained pass-A counts (already in RAM)."""
        store = cls(budget)
        store.counts = counts
        return store

    def add(self, value: str, rows: int = 1) -> None:
        if self.counts is not None:
            if value in self.counts:
                self.counts[value] += rows
                return
            if len(self.counts) < self.limit and self.budget.take():
                self.counts[value] = rows
                return
            self._spill()
        self.pending[value] = self.pending.get(value, 0) + rows
        if len(self.pending) >= BATCH:
            self._flush()

    def _spill(self) -> None:
        self.path, self.connection = _open_temp("values")
        self.connection.execute("CREATE TABLE v (value TEXT PRIMARY KEY, n INTEGER)")
        self.connection.executemany("INSERT INTO v VALUES (?, ?)", self.counts.items())
        self.budget.give(len(self.counts))
        self.counts = None

    def _flush(self) -> None:
        if self.pending and self.connection is not None:
            self.connection.executemany(
                "INSERT INTO v VALUES (?, ?) ON CONFLICT(value) DO UPDATE SET n = n + excluded.n",
                self.pending.items())
            self.pending = {}

    @property
    def spilled(self) -> bool:
        return self.counts is None

    def items(self):
        if self.counts is not None:
            yield from sorted(self.counts.items())
            return
        self._flush()
        yield from self.connection.execute("SELECT value, n FROM v ORDER BY value")

    def get(self, value: str) -> int:
        if self.counts is not None:
            return self.counts.get(value, 0)
        self._flush()
        row = self.connection.execute("SELECT n FROM v WHERE value = ?", (value,)).fetchone()
        return row[0] if row else 0

    def __len__(self) -> int:
        if self.counts is not None:
            return len(self.counts)
        self._flush()
        return self.connection.execute("SELECT COUNT(*) FROM v").fetchone()[0]


class TargetSet(_Spilled):
    """Exact membership of normalised key strings; ``finish()`` before use."""

    def __init__(self, budget: Budget, limit: int = MAX_EXACT) -> None:
        self.budget, self.limit = budget, limit
        self.values: set | None = set()
        self.pending: set = set()

    def add(self, value: str) -> None:
        if self.values is not None:
            if value in self.values:
                return
            if len(self.values) < self.limit and self.budget.take():
                self.values.add(value)
                return
            self.path, self.connection = _open_temp("targets")
            self.connection.execute("CREATE TABLE t (value TEXT PRIMARY KEY)")
            self.connection.executemany("INSERT INTO t VALUES (?)",
                                        ((item,) for item in self.values))
            self.budget.give(len(self.values))
            self.values = None
        self.pending.add(value)
        if len(self.pending) >= BATCH:
            self.finish()

    def finish(self) -> None:
        if self.pending and self.connection is not None:
            self.connection.executemany("INSERT OR IGNORE INTO t VALUES (?)",
                                        ((item,) for item in self.pending))
            self.pending = set()

    def __contains__(self, value: str) -> bool:
        if self.values is not None:
            return value in self.values
        return self.connection.execute(
            "SELECT 1 FROM t WHERE value = ?", (value,)).fetchone() is not None


class FirstRows(_Spilled):
    """near-key hash -> row hash of the first row carrying it.

    ``seen`` answers None for a first row (and stores it), True for a later
    row identical to the first, False for a later row with other content.
    Each lookup sees every earlier insert, so batch boundaries do not exist.
    """

    def __init__(self, budget: Budget, limit: int = MAX_EXACT) -> None:
        self.budget, self.limit = budget, limit
        self.first: dict | None = {}

    def seen(self, near: int, row: int):
        if self.first is not None:
            stored = self.first.get(near)
            if stored is not None:
                return stored == row
            if len(self.first) < self.limit and self.budget.take():
                self.first[near] = row
                return None
            self.path, self.connection = _open_temp("first")
            self.connection.execute(
                "CREATE TABLE f (near INTEGER PRIMARY KEY, row INTEGER)")
            self.connection.executemany("INSERT INTO f VALUES (?, ?)",
                                        ((_signed(k), _signed(v)) for k, v in self.first.items()))
            self.budget.give(len(self.first))
            self.first = None
        found = self.connection.execute(
            "SELECT row FROM f WHERE near = ?", (_signed(near),)).fetchone()
        if found is not None:
            return found[0] == _signed(row)
        self.connection.execute("INSERT INTO f VALUES (?, ?)", (_signed(near), _signed(row)))
        return None


def _signed(value: int) -> int:
    return value - (1 << 64) if value >= (1 << 63) else value


# --- exact statistics over two value stores ---------------------------------


class KeyStats(_Spilled):
    """A scratch database for one operation: value stores are loaded as
    tables ``s<i>(value TEXT PK, n INTEGER, k TEXT)`` and compared with SQL."""

    def __init__(self) -> None:
        self.path, self.connection = _open_temp("stats")
        self.tables: dict = {}

    def load(self, name, store: ValueStore) -> str:
        if name in self.tables:
            return self.tables[name]
        table = f"s{len(self.tables)}"
        self.connection.execute(
            f"CREATE TABLE {table} (value TEXT PRIMARY KEY, n INTEGER, k TEXT, z TEXT)")
        batch = []
        for value, rows in store.items():
            batch.append((value, rows))
            if len(batch) >= BATCH:
                self.connection.executemany(f"INSERT INTO {table}(value, n) VALUES (?, ?)", batch)
                batch = []
        if batch:
            self.connection.executemany(f"INSERT INTO {table}(value, n) VALUES (?, ?)", batch)
        self.tables[name] = table
        return table

    def normalise(self, table: str, function) -> None:
        """``k = function(value)`` for every row, then index ``k``."""
        self.connection.create_function("s017_key", 1, function, deterministic=True)
        self.connection.execute(f"DROP INDEX IF EXISTS {table}_k")
        self.connection.execute(f"UPDATE {table} SET k = s017_key(value)")
        self.connection.execute(f"CREATE INDEX {table}_k ON {table}(k)")

    def scalar(self, sql: str, *args) -> int:
        value = self.connection.execute(sql, args).fetchone()[0]
        return int(value or 0)


def key_match_counts(source: ValueStore, target: ValueStore) -> tuple[int, int, int]:
    """(unmatched, matchIfDefault, matchIfLeadingZeros) rows (LD-FR73).

    ``unmatched``: rows whose trimmed value is not a target value;
    ``default``: of those, rows equal under collapse + casefold;
    ``zeros``: of those, rows equal once leading zeros are also dropped.
    Exact string comparison; counts are row-weighted.
    """
    if not source.spilled and not target.spilled:
        targets = target.counts
        default = {match_key(value) for value in targets}
        zeros = {strip_leading_zeros(key) for key in default}
        unmatched = by_default = by_zeros = 0
        for value, rows in source.counts.items():
            if value in targets:
                continue
            unmatched += rows
            key = match_key(value)
            by_default += rows if key in default else 0
            by_zeros += rows if strip_leading_zeros(key) in zeros else 0
        return unmatched, by_default, by_zeros
    with KeyStats() as stats:
        f, t = stats.load("f", source), stats.load("t", target)
        stats.connection.create_function("s017_zero", 1, strip_leading_zeros,
                                         deterministic=True)
        for table in (f, t):
            stats.normalise(table, match_key)
        for table in (f, t):
            stats.connection.execute(f"UPDATE {table} SET z = s017_zero(k)")
        stats.connection.execute(f"CREATE INDEX {t}_z ON {t}(z)")
        missing = f"NOT EXISTS (SELECT 1 FROM {t} WHERE {t}.value = {f}.value)"
        unmatched = stats.scalar(f"SELECT SUM(n) FROM {f} WHERE {missing}")
        by_default = stats.scalar(
            f"SELECT SUM(n) FROM {f} WHERE {missing} "
            f"AND EXISTS (SELECT 1 FROM {t} WHERE {t}.k = {f}.k)")
        by_zeros = stats.scalar(
            f"SELECT SUM(n) FROM {f} WHERE {missing} "
            f"AND EXISTS (SELECT 1 FROM {t} WHERE {t}.z = {f}.z)")
        return unmatched, by_default, by_zeros


def rule_preview_counts(stores: dict, relations: list, ops: list) -> dict:
    """Exact preview numbers of one key rule over ``stores[table]``.

    Returns ``{"before", "after", "oneSide": {table: (distinct_before,
    distinct_after, duplicate_values, duplicate_rows)}, "examples": [...]}``.
    """
    with KeyStats() as stats:
        names = {table: stats.load(table, store) for table, store in stores.items()}
        for table in names.values():
            stats.normalise(table, lambda value: apply_key(value, ops))
        before = after = 0
        for from_name, to_name in relations:
            f, t = names[from_name], names[to_name]
            before += stats.scalar(
                f"SELECT SUM(n) FROM {f} WHERE EXISTS "
                f"(SELECT 1 FROM {t} WHERE {t}.value = {f}.value)")
            after += stats.scalar(
                f"SELECT SUM(n) FROM {f} WHERE EXISTS "
                f"(SELECT 1 FROM {t} WHERE {t}.k = {f}.k)")
        stats.connection.create_function("pbi_key", 1, lambda v: v.casefold().rstrip())
        one_side = {}
        for _from_name, to_name in relations:
            if to_name in one_side:
                continue
            t = names[to_name]
            distinct = stats.scalar(f"SELECT COUNT(*) FROM {t}")
            after_distinct = stats.scalar(f"SELECT COUNT(DISTINCT k) FROM {t}")
            values, rows = stats.connection.execute(
                f"SELECT COUNT(*), SUM(r) FROM (SELECT COUNT(*) AS c, SUM(n) AS r "
                f"FROM {t} GROUP BY k HAVING c > 1)").fetchone()
            collision = stats.scalar(
                f"SELECT EXISTS(SELECT 1 FROM {t} GROUP BY pbi_key(k) HAVING SUM(n)>1)")
            one_side[to_name] = (distinct, after_distinct, int(values or 0), int(rows or 0),
                                 bool(collision))
        examples = []
        for table in sorted(names):
            for value, key in stats.connection.execute(
                    f"SELECT value, k FROM {names[table]} WHERE k != value ORDER BY value"):
                pair = {"from": value, "to": key}
                if pair not in examples:
                    examples.append(pair)
                if len(examples) == 3:
                    break
            if len(examples) == 3:
                break
        return {"before": before, "after": after, "oneSide": one_side, "examples": examples}

"""Read and verify the clean folder for the model build (step 9, jobs 1-2).

Everything here is read-only against the clean folder: the marker,
``schema.json``, ``doi_chieu.json`` and ``mo_hinh.json`` must parse and be
consistent, every file the mirror names must hash to its recorded SHA-256,
and each relationship's "one" side column must hold unique non-empty
values.  Violations raise ``LiveError`` with ``LD_PBI_CLEAN_INVALID`` or
``LD_PBI_KEY_NOT_UNIQUE`` (naming table and column).  Date-typed columns
are streamed once to bound the calendar year range; uniqueness is checked
through a temporary SQLite table so memory stays bounded.  Standard
library only; nothing is written into the clean folder.
"""
import csv
import hashlib
import json
import re
import sqlite3
import tempfile
import unicodedata
from pathlib import Path

from .mcp_client import LiveError

MARKER_NAME = ".local-data-copilot-clean"
_DATE_RE = re.compile(r"^(\d{4})-\d{2}-\d{2}$|^\d{2}/\d{2}/(\d{4})$")


def _invalid(what: str) -> LiveError:
    return LiveError("LD_PBI_CLEAN_INVALID", what)


def _key_error(table: str, column: str) -> LiveError:
    err = LiveError("LD_PBI_KEY_NOT_UNIQUE", f"{table}.{column}")
    err.table = table
    err.column = column
    return err


def _no_control(name, what: str) -> None:
    if not isinstance(name, str) or any(
            unicodedata.category(ch)[0] == "C" for ch in name):
        raise _invalid(f"bad {what} name")


def _load_json(path: Path, what: str) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise _invalid(what)
    if not isinstance(doc, dict):
        raise _invalid(what)
    return doc


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
    except OSError:
        raise _invalid(path.name)
    return digest.hexdigest()


def _check_columns(columns, what: str) -> None:
    if not isinstance(columns, list):
        raise _invalid(what)
    for column in columns:
        if not isinstance(column, dict):
            raise _invalid(what)
        _no_control(column.get("name"), "column")
        if column.get("type") not in ("text", "number", "date"):
            raise _invalid(f"{what}: unknown column type")


class CleanFolder:
    """A verified clean folder: documents plus the streamed facts."""

    def __init__(self, path: Path, clean_id: str, rules_hash: str,
                 model: dict, mirror: dict, schema: dict,
                 years: tuple) -> None:
        self.path = path
        self.clean_id = clean_id
        self.rules_hash = rules_hash
        self.model = model
        self.mirror = mirror
        self.schema = schema
        self.year_min, self.year_max = years
        self.mirror_tables = {t["table"]: t
                              for t in mirror.get("tables") or []}

    def rows_expected(self, table: str) -> int:
        entry = self.mirror_tables.get(table) or {}
        return (entry.get("rowsOut") or 0) + (entry.get("rowsAdded") or 0)

    def control_totals(self, table: str) -> list:
        return list((self.mirror_tables.get(table) or {})
                    .get("controlTotals") or [])


def load_folder(clean_dir) -> CleanFolder:
    """Step-9 job 1: verify marker, documents, files and hashes."""
    path = Path(clean_dir)
    marker = _load_json(path / MARKER_NAME, "marker")
    if not isinstance(marker.get("cleanId"), str):
        raise _invalid("marker.cleanId")
    model = _load_json(path / "mo_hinh.json", "mo_hinh.json")
    if model.get("schemaVersion") != 1 \
            or model.get("cleanId") != marker["cleanId"]:
        raise _invalid("mo_hinh.json.cleanId")
    mirror = _load_json(path / "doi_chieu.json", "doi_chieu.json")
    if not isinstance(mirror.get("files"), dict):
        raise _invalid("doi_chieu.json.files")
    schema = _load_json(path / "schema.json", "schema.json")
    if not isinstance(schema.get("files"), dict):
        raise _invalid("schema.json.files")
    tables = model.get("tables")
    relationships = model.get("relationships")
    if not isinstance(tables, list) or not isinstance(relationships, list) \
            or not isinstance(model.get("problems"), list):
        raise _invalid("mo_hinh.json shape")
    for table in tables:
        if not isinstance(table, dict) or not isinstance(table.get("rows"), int):
            raise _invalid("mo_hinh.json.tables")
        _no_control(table.get("table"), "table")
        _no_control(table.get("file"), "file")
        if not (path / table["file"]).is_file():
            raise _invalid(f"missing {table['file']}")
        if table["file"] not in mirror["files"]:
            raise _invalid(f"mirror {table['file']}")
        _check_columns(table.get("columns"), table.get("table"))
        for key in table.get("keys") or []:
            _no_control(key, "key")
    for rel in relationships:
        if not isinstance(rel, dict):
            raise _invalid("mo_hinh.json.relationships")
        for key in ("fromTable", "fromColumn", "toTable", "toColumn"):
            _no_control(rel.get(key), "relationship")
    reserved = {str(name).casefold() for name in mirror["files"]}
    for field, prefix in (("lookupFiles", "bang_tra_"), ("unhandledFiles", "chua_xu_ly_")):
        auxiliary = mirror.get(field, {})
        if not isinstance(auxiliary, dict):
            raise _invalid(field)
        for name, meta in auxiliary.items():
            _no_control(name, field)
            if (not name.startswith(prefix) or not name.endswith(".csv")
                    or any(c in name for c in ("/", "\\", ":")) or name.casefold() in reserved
                    or not isinstance(meta, dict) or type(meta.get("rows")) is not int
                    or meta["rows"] < 0 or (path/name).is_symlink() or not (path/name).is_file()
                    or _hash_file(path/name) != meta.get("sha256")):
                raise _invalid(field)
            reserved.add(name.casefold())
    for name, expected in mirror["files"].items():
        _no_control(name, "file")
        if not isinstance(expected, str) \
                or _hash_file(path / name) != expected:
            raise _invalid(f"hash {name}")
    return CleanFolder(path, marker["cleanId"], mirror.get("rulesHash"),
                       model, mirror, schema, _scan_years(path, tables))


def _iter_column(folder: Path, table: dict, column_name: str):
    """Yield the stripped cell values of one column of one clean file."""
    index = next((i for i, c in enumerate(table["columns"])
                  if c["name"] == column_name), None)
    if index is None:
        raise _invalid(f"{table['table']}.{column_name}")
    with (folder / table["file"]).open(
            encoding="utf-8-sig", newline="") as stream:
        next(stream, None)
        for row in csv.reader(stream):
            if index < len(row):
                yield row[index].strip()


def _scan_years(path: Path, tables: list) -> tuple:
    """(min, max) year over every date-typed column; blanks/others skip."""
    year_min = year_max = None
    for table in tables:
        for column in table["columns"]:
            if column["type"] != "date":
                continue
            for value in _iter_column(path, table, column["name"]):
                match = _DATE_RE.match(value)
                if match:
                    year = int(match.group(1) or match.group(2))
                    year_min = year if year_min is None \
                        else min(year_min, year)
                    year_max = year if year_max is None \
                        else max(year_max, year)
    return year_min, year_max


def check_keys(folder: CleanFolder) -> None:
    """Step-9 job 2: the "one" side of each relationship is unique+non-empty.

    A temporary SQLite table bounds memory; it is deleted on every path.
    """
    with tempfile.TemporaryDirectory(prefix="ldc-keys-") as tmp:
        db = sqlite3.connect(str(Path(tmp) / "keys.sqlite"))
        try:
            db.execute("CREATE TABLE kv (v TEXT PRIMARY KEY)")
            for rel in folder.model["relationships"]:
                table = next((t for t in folder.model["tables"]
                              if t["table"] == rel["toTable"]), None)
                if table is None:
                    raise _invalid(f"relationship to {rel['toTable']}")
                db.execute("DELETE FROM kv")
                for value in _iter_column(folder.path, table,
                                          rel["toColumn"]):
                    value = value.casefold().rstrip()
                    if not value:
                        raise _key_error(rel["toTable"], rel["toColumn"])
                    try:
                        db.execute("INSERT INTO kv VALUES (?)", (value,))
                    except sqlite3.IntegrityError:
                        raise _key_error(rel["toTable"], rel["toColumn"])
        finally:
            db.close()

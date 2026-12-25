"""Pass C: apply decisions and approved rules in one streaming read per
table, then (in ``write`` mode) place the clean files into the session's
remembered destination folder (feature 013, T121).

Safety contract (LD-R08): this module only ever writes inside the
destination's private ``.ldc-tmp-<cleanId>`` subdirectory and moves files
out of it on success.  A cancel, error or source change at any point
removes that subdirectory; files of a previous successful run stay
byte-identical.  Nothing else on disk is touched.
"""
from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import json
from collections import Counter
import os
from pathlib import Path
import shutil
import time

from pbip_assistant.errors import InputError
from pbip_assistant.sources.assistant_cells import NUMBER_RE
from pbip_assistant.sources.stream.cards import DuplicateFilters, _decimal_text
from pbip_assistant.sources.stream.normalise import apply_key, trim_row
from pbip_assistant.sources.stream.notices import _key_columns
from pbip_assistant.sources.stream.reader import iter_rows
from pbip_assistant.sources.stream import rules as rule_mod
from pbip_assistant.sources.stream.scan import (
    CHECKPOINT_ROWS, _entry_names, _peak_memory_bytes, _reading_text, _stamp,
    table_id)


MARKER_NAME = ".local-data-copilot-clean"
TMP_PREFIX = ".ldc-tmp-"
UNKNOWN_KEY = "Không rõ"
MAX_SHAPES_TRACKED = 1_000
MAX_SHAPES_REPORTED = 5

_TOOL_FILES = {"schema.json", "doi_chieu.json", "mo_hinh.json", MARKER_NAME}


def _shape(value: str) -> str:
    """Character shape of a cell: digits -> N, letters -> a, rest kept."""
    return "".join("N" if char.isdigit() else ("a" if char.isalpha() else char)
                   for char in value)


def _resolved(path: Path) -> str:
    return os.path.normcase(str(path.resolve()))


def check_destination(dest, source_root) -> Path:
    """Validate the session's clean destination; returns it resolved.

    ``LD_DEST_INVALID``: missing, reached through a reparse point, or
    related to the scan's source directory.  ``LD_DEST_NOT_EMPTY``:
    anything present without a valid tool marker, or foreign items next
    to a marker.  Only ``*_sach.csv``, ``schema.json``, ``doi_chieu.json``
    and the marker itself may sit next to a marker.
    """
    path = Path(dest)
    source = _resolved(Path(source_root))
    resolved = Path(_resolved(path))
    if not path.is_dir() or resolved != Path(os.path.normcase(os.path.abspath(str(path)))):
        raise InputError("LD_DEST_INVALID", "large", "Bad clean destination")
    if resolved == Path(source) or Path(source) in resolved.parents \
            or resolved in Path(source).parents:
        raise InputError("LD_DEST_INVALID", "large", "Destination overlaps the source")
    entries = sorted(path.iterdir())
    if not entries:
        return resolved
    marker = path / MARKER_NAME
    try:
        meta = json.loads(marker.read_text(encoding="utf-8"))
        valid = isinstance(meta, dict) and isinstance(meta.get("cleanId"), str)
    except (OSError, ValueError):
        valid = False
    if not valid:
        raise InputError("LD_DEST_NOT_EMPTY", "large", "Destination is not empty")
    previous = _old_sidecars(path)
    for item in entries:
        if item.is_symlink() or not item.is_file():
            raise InputError("LD_DEST_NOT_EMPTY","large","Unexpected destination entry")
        if item.name in previous and _hash_file(item)[1] == previous[item.name]:
            continue
        if item.name in _TOOL_FILES \
                or (item.is_file() and item.name.endswith("_sach.csv")):
            continue
        raise InputError("LD_DEST_NOT_EMPTY", "large",
                         "Destination holds files not written by this tool")
    return resolved


def _hash_file(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _load_lookup(path: Path, reading, keys: list, columns: list) -> dict:
    """Whole lookup table as {(key tuple): [column values]}; bounded."""
    stream = iter_rows(path, reading)
    table: dict = {}
    try:
        first = next(stream, None)
        header = [_cell.strip() for _cell in
                  (_reading_text(first, 0) if first else [])]
        k_idx = [header.index(key) for key in keys]
        c_idx = [header.index(column) for column in columns]
        rows = 0
        for row in stream:
            values = _reading_text(row, len(header))
            key = tuple(values[index].strip() for index in k_idx)
            if key not in table:
                table[key] = [values[index].strip() for index in c_idx]
            rows += 1
            if rows > rule_mod.LOOKUP_MAX_ROWS:
                raise InputError("LD_LOOKUP_TOO_LARGE", "large",
                                 "The lookup table exceeds 100000 rows")
    finally:
        stream.close()
    return table


def _side_name(prefix, stem):
    import re
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", stem).strip(" .")
    if not stem or len(stem) > 220:
        raise InputError("LD_RULE_INVALID", "large", "Invalid export name")
    return prefix + stem + ".csv"


class _Unhandled:
    """Lazily open one staged exception file per output table."""
    def __init__(self, directory, table, header, keys):
        self.directory = directory
        self.name = _side_name("chua_xu_ly_", table) if directory else None
        self.keys = keys
        self.indexes = [header.index(k) for k in keys] if directory else []
        self.handle = None
        self.rows = 0

    def add(self, number, original, rule, column, raw):
        if self.directory is None:
            return
        if self.handle is None:
            self.handle = (self.directory/self.name).open("x", encoding="utf-8-sig", newline="")
            self.writer = csv.writer(self.handle, lineterminator="\n")
            self.writer.writerow(["Dong_goc", *self.keys, "Quy_tac", "Cot", "Gia_tri_goc"])
        self.writer.writerow([number, *(original[i] for i in self.indexes), rule, column, raw])
        self.rows += 1

    def close(self):
        if self.handle is not None:
            self.handle.close()


def _write_lookups(directory, rules, occupied):
    groups = {}
    for r in rules:
        if "lookupCounts" in r:
            groups.setdefault(r.get("groupId") or r["ruleId"], []).append(r)
    labels = {"ai": "AI", "local": "May", "user": "Nguoi_dung"}
    for members in groups.values():
        rule = members[0]
        column = rule["lookupColumn"]
        name = _side_name("bang_tra_", column)
        if name.casefold() in occupied:
            name = _side_name("bang_tra_", column + "_" + rule["table"])
        if name.casefold() in occupied:
            raise InputError("LD_RULE_INVALID", "large", "Conflicting lookup file names")
        occupied.add(name.casefold())
        counts = Counter()
        for member in members:
            counts.update(member["lookupCounts"])
        with (directory/name).open("x", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["Gia_tri_goc", "Nhom", "So_dong", "Nguon"])
            for value in sorted(counts, key=lambda v: (-counts[v], v)):
                writer.writerow([value, rule["params"]["lookup"].get(value,""), counts[value],
                                 labels.get(rule["lookupSources"].get(value), "")])
        yield name, len(counts)


def _old_sidecars(path):
    try:
        mirror = json.loads((path/"doi_chieu.json").read_text(encoding="utf-8"))
        return {name:meta["sha256"] for field,prefix in (("lookupFiles","bang_tra_"),
                                                         ("unhandledFiles","chua_xu_ly_"))
                for name,meta in mirror.get(field,{}).items()
                if name.startswith(prefix) and name.endswith(".csv") and Path(name).name == name
                and ":" not in name and not (path/name).is_symlink()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _publish(stage, destination, names, context):
    """Move marker last. Restore the previous export on a failed publish."""
    if len(set(n.casefold() for n in names)) != len(names):
        raise InputError("LD_DEST_INVALID", "large", "Conflicting output names")
    previous = _old_sidecars(destination)
    backup = stage/"previous"
    backup.mkdir()
    moved, placed = [], []
    context.check_cancelled()
    try:
        for name in dict.fromkeys([MARKER_NAME, *names, *previous]):
            old = destination/name
            if old.exists():
                if name in previous and _hash_file(old)[1] != previous[name]:
                    raise InputError("LD_DEST_NOT_EMPTY","large","An output file was edited")
                os.replace(old, backup/name)
                moved.append(name)
        for name in names:
            context.check_cancelled()
            os.replace(stage/name, destination/name)
            placed.append(name)
    except BaseException:
        for name in reversed(placed):
            os.replace(destination/name,stage/name)
        for name in reversed(moved):
            os.replace(backup/name,destination/name)
        raise


class _RuleStats:
    """Per-rule counters: changed, unhandled and the shape ledger."""

    __slots__ = ("changed", "unhandled", "shapes", "units")

    def __init__(self) -> None:
        self.units = Counter()
        self.changed = 0
        self.unhandled = 0
        self.shapes: dict[str, int] = {}

    def add_unhandled(self, cell: str) -> None:
        self.unhandled += 1
        shape = _shape(cell)
        if shape in self.shapes or len(self.shapes) < MAX_SHAPES_TRACKED:
            self.shapes[shape] = self.shapes.get(shape, 0) + 1

    def top_shapes(self) -> list:
        ranked = sorted(self.shapes.items(), key=lambda item: (-item[1], item[0]))
        return [{"shape": shape, "rows": rows}
                for shape, rows in ranked[:MAX_SHAPES_REPORTED]]


def _model_document(result, card_choices, schemas, files_out, problems,
                    clean_id, rules_hash) -> dict:
    """The ``mo_hinh.json`` model description of a finished write.

    Table kind/keys come from the scan's ``dataModel``; columns and rows
    mirror ``schema.json`` and the written files.  Relationships keep only
    measured single-column joins whose columns both survive in the clean
    files; ``cardChoice`` is the session's decision for that foreign key
    (``null`` when the column never raised a card).  Problems lose their
    ``joins``/``dropped`` bookkeeping fields.
    """
    model = result.get("dataModel") or {}
    by_name = {t["name"]: t for t in model.get("tables") or []}
    by_id = {t["tableId"]: t for t in model.get("tables") or []}
    clean_cols = {name: {c["name"] for c in cols}
                  for name, cols in schemas.items()}
    tables = []
    for entry in files_out:
        name = entry["name"]
        if not name.endswith("_sach.csv"):
            continue
        tname = name[:-len("_sach.csv")]
        src = by_name.get(tname) or {}
        tables.append({"table": tname, "file": name,
                       "kind": src.get("kind"),
                       "keys": list((src.get("grain") or {}).get("keys")
                                    or []),
                       "rows": entry["rows"],
                       "columns": schemas.get(name) or []})
    relationships = []
    for rel in model.get("relationships") or []:
        if rel.get("status") != "measured" \
                or len(rel.get("fromColumns") or []) != 1:
            continue
        from_t = by_id.get(rel["fromTable"]) or {}
        to_t = by_id.get(rel["toTable"]) or {}
        if rel["fromColumns"][0] not in clean_cols.get(
                f'{from_t.get("name")}_sach.csv', set()) \
                or rel["toColumns"][0] not in clean_cols.get(
                    f'{to_t.get("name")}_sach.csv', set()):
            continue
        choice = next((c["choice"]
                       for c in card_choices.get(rel["fromTable"], [])
                       if c["column"] == rel["fromColumns"][0]), None)
        relationships.append({"fromTable": from_t.get("name"),
                              "fromColumn": rel["fromColumns"][0],
                              "toTable": to_t.get("name"),
                              "toColumn": rel["toColumns"][0],
                              "cardChoice": choice})
    probs = [{"problemId": p.get("problemId"), "prompt": p.get("prompt"),
              "metric": p.get("metric"), "uses": p.get("uses") or []}
             for p in problems or []]
    return {"schemaVersion": 1, "cleanId": clean_id, "rulesHash": rules_hash,
            "tables": tables, "relationships": relationships,
            "problems": probs}


def _lookup_signature(params):
    # Each table name resolves to one fixed file/sheet in this scan.
    return params["from"], tuple(params["keys"]), tuple(params["columns"])


def _rule_plan(header, local_rules, rule_stats, lookups):
    """Resolve positions on the first surviving row, preserving header.index semantics."""
    plan = []
    for rule in local_rules:
        params = rule.get("params") or {}
        kind = rule["kind"]
        if kind == "lookup_column":
            position = tuple(header.index(key) for key in params["keys"])
            lookup = lookups[id(rule)]
        else:
            position = header.index(params["column"])
            lookup = None
        plan.append((kind, position, params, rule_stats[rule["ruleId"]], lookup, rule["name"]))
    return plan


def pass_c(selection: dict, root: Path, stamps: dict, result: dict,
           duplicate_decisions: dict, card_choices: dict, rules: list,
           used_columns, destination, mode: str, clean_id: str,
           rules_hash: str, context, problems: list = None,
           key_rules: dict | None = None, *, write_unhandled=False) -> dict:
    """Stream every table once and apply the five contract steps.

    ``card_choices``: {tableId: [{"column","toTable","toColumn","choice"}]}.
    ``used_columns``: the stored usedColumns list, or None when no problem
    scoping ran (then every column is kept).  ``destination``: resolved
    Path for ``write`` mode, None for ``check``.  ``problems``: the stored
    step-7 problems (``mo_hinh.json`` strips ``joins``/``dropped``).
    ``key_rules``: ``{column: {"ops", "tables"}}`` of the approved step-4b
    key rules (``tables`` is the rule's ``appliesTo``).

    Order per table (LD-D66): trim every cell (LD-D89, counted into
    ``autoTrim``) -> duplicate decision -> key rules -> card decisions ->
    rules in ``order`` -> ``N/A`` fill -> column selection.
    """
    key_rules = key_rules or {}
    started = time.perf_counter()
    model, profile = result["dataModel"], result["dataProfile"]
    kinds = {table["tableId"]: {column["name"]: column["kind"]
                                for column in table["columns"]}
             for table in profile["tables"]}
    names = {table["tableId"]: table["name"] for table in model["tables"]}
    keys = _key_columns(model)
    used = {entry["table"]: set(entry.get("columns") or [])
            for entry in used_columns or []} if used_columns is not None else None
    table_rules: dict[str, list] = {}
    for rule in sorted(rules, key=lambda r: (r["kind"] != "text_clean", r.get("order") or 0)):
        table_rules.setdefault(rule.get("table"), []).append(rule)
    # Only hold a map between tables when a later rule needs the same projection.
    # This cache belongs to one check OR one write, never to the session.
    remaining = {}
    shared = {}
    shared_rows = 0
    for rule in rules:
        if rule["kind"] == "lookup_column" and rule["params"].get("lookup") is None:
            signature = _lookup_signature(rule["params"])
            remaining[signature] = remaining.get(signature, 0) + 1
    na_targets: dict[str, str] = {}
    for entries in card_choices.values():
        for card in entries:
            if card["choice"] == "na":
                na_targets[card["toTable"]] = card["toColumn"]

    def out_type(tid, table_rules_local, column):
        for rule in table_rules_local:
            params = rule.get("params") or {}
            if rule["kind"] == "number_normalise" and params["column"] == column:
                return "number"
            if rule["kind"] == "date_normalise" \
                    and params.get("column") == column:
                return "date" if params.get("target") == "date" else "text"
        kind = kinds.get(tid, {}).get(column)
        return kind if kind in ("number", "date") else "text"

    files = sorted(selection["files"], key=lambda item: item["tableName"])
    bytes_total = sum(file["bytes"] for file in files)
    tmp_dir = Path(destination) / f"{TMP_PREFIX}{clean_id}" \
        if destination is not None and mode == "write" else None
    if tmp_dir is not None:
        tmp_dir.mkdir()
    tables_out: list = []
    published = False
    files_out: list = []
    exceptions = {}
    schemas: dict = {}
    rule_stats = {rule["ruleId"]: _RuleStats() for rule in rules}
    auto_trim: dict[str, int] = {}
    rows_total = bytes_before = 0
    display = _entry_names(files, stamps)
    try:
        for file_index, file in enumerate(files, 1):
            name = display[file["fileId"]]
            record = stamps.get(file["fileId"])
            if record is None \
                    or _stamp(root / record["relative"]) != record["stamp"]:
                raise InputError("LD_SOURCE_CHANGED", name,
                                 "Source changed before pass C")
            path = root / record["relative"]
            tid = table_id(file["tableName"])
            table = file["tableName"]
            local_rules = table_rules.get(table, [])
            created = [column for rule in local_rules
                       if rule["kind"] == "lookup_column"
                       for column in (rule["params"] or {}).get("columns") or []]
            units = {r["params"]["column"]: r["params"]["column"] + "_don_vi"
                     for r in local_rules if r["kind"] == "number_normalise" and
                     r["params"].get("unitColumn")}
            created.extend(units.values())
            modified = {(rule["params"] or {}).get("column")
                        for rule in local_rules
                        if rule["kind"] != "lookup_column"}
            keyset = keys.get(tid, set())
            # Embedded grouping maps are private to their rule.
            lookups = {}
            for rule in local_rules:
                if rule["kind"] != "lookup_column":
                    continue
                params = rule["params"]
                if params.get("lookup") is not None:
                    lookups[id(rule)] = {
                        (key if isinstance(key, tuple) else (key,)):
                        (val if isinstance(val, list) else [val])
                        for key, val in params["lookup"].items()}
                else:
                    from_file = next((item for item in selection["files"]
                                      if item["tableName"] == params["from"]),
                                     None)
                    from_record = stamps.get(from_file["fileId"]) \
                        if from_file else None
                    if from_file is None or from_record is None:
                        raise InputError("LD_JOB_UNKNOWN", "large",
                                         "The lookup table is not part of the scan")
                    signature = _lookup_signature(params)
                    source = root / from_record["relative"]
                    lookup = shared.pop(signature, None)
                    if lookup is not None:
                        shared_rows -= len(lookup)
                    if lookup is None or _stamp(source) != from_record["stamp"]:
                        lookup = _load_lookup(source, from_file["reading"],
                                              params["keys"], params["columns"])
                    remaining[signature] -= 1
                    if remaining[signature]:
                        # Keep the total number of rows retained across tables bounded.
                        if shared_rows + len(lookup) > rule_mod.LOOKUP_MAX_ROWS:
                            shared.clear()
                            shared_rows = 0
                        shared[signature] = lookup
                        shared_rows += len(lookup)
                    lookups[id(rule)] = lookup
                    del lookup
            try:
                stream = iter_rows(path, file["reading"])
                firsts = None
                missed_file = None
                writer = None
                handle = None
                file_name = f"{table}_sach.csv"
                try:
                    header = _reading_text(next(stream), 0)
                    width = len(header)
                    if used is None:
                        selected = header + [c for c in created if c not in header]
                    else:
                        used_set = used.get(table, set())
                        selected = [c for c in header if c in keyset
                                    or c in used_set or c in modified]
                        selected += [c for c in created if c not in selected]
                    if len({c.casefold() for c in header+created}) != len(header)+len(created):
                        raise InputError("LD_RULE_INVALID",name,"Output column collision")
                    for col, unit in units.items():
                        selected.remove(unit)
                        selected.insert(selected.index(col)+1,unit)
                    grain = next((t.get("grain",{}).get("keys",[]) for t in model["tables"]
                                  if t["tableId"]==tid),[])
                    missed_file = _Unhandled(tmp_dir if write_unhandled else None,table,header,grain)
                    full_header = header + [c for c in created if c not in header]
                    sel_idx = [full_header.index(c) for c in selected]
                    types = {c: out_type(tid, local_rules, c) for c in selected}
                    schemas[file_name] = [{"name": c, "type": types[c]}
                                          for c in selected]
                    numeric = [full_header.index(c) for c in selected
                               if types.get(c) == "number"]
                    fill_idx = [full_header.index(c) for c in selected
                                if c in (used.get(table, set()) if used else set())
                                and c not in keyset and c not in units.values() and types.get(c) == "text"]
                    fk = []
                    for card in card_choices.get(tid, []):
                        fk.append((header.index(card["column"]), card["choice"]))
                    firsts = DuplicateFilters(result["duplicateKeys"], tid, duplicate_decisions,
                                               header, key_rules)
                    keyed = [(index, key_rules[column]["ops"])
                             for index, column in enumerate(header)
                             if table in (key_rules.get(column) or {}).get("tables", ())]
                    if tmp_dir is not None:
                        handle = (tmp_dir / file_name).open(
                            "w", encoding="utf-8-sig", newline="")
                        writer = csv.writer(handle, lineterminator="\n")
                        writer.writerow(selected)
                    totals = {index: Decimal(0) for index in numeric}
                    plan = None
                    rows_in = rows_out = trimmed = 0
                    for row in stream:
                        rows_in += 1
                        original = _reading_text(row, width)
                        values, cut = trim_row(original)
                        trimmed += cut
                        if firsts.drop(values):
                            rows_total += 1
                            if rows_total % CHECKPOINT_ROWS == 0:
                                context.check_cancelled()
                            continue
                        for index, ops in keyed:
                            values[index] = apply_key(values[index], ops)
                        skip = False
                        for index, card_choice in fk:
                            if values[index].strip():
                                continue
                            if card_choice == "drop":
                                skip = True
                                break
                            if card_choice == "na":
                                values[index] = UNKNOWN_KEY
                        if skip:
                            continue
                        extra = []
                        if plan is None:
                            plan = _rule_plan(header, local_rules, rule_stats, lookups)
                        unit_values = {}
                        for kind, position, params, stats, lookup, rule_name in plan:
                            if kind == "lookup_column":
                                key = tuple(values[i].strip() for i in position)
                                found, missed = rule_mod.apply_lookup(
                                    key, lookup, len(params["columns"]))
                                extra += found
                                if missed:
                                    stats.add_unhandled(" ".join(key))
                                    missed_file.add(rows_in, original, rule_name, ", ".join(params["keys"]),
                                                    " ".join(original[i] for i in position))
                                else:
                                    stats.changed += 1
                                continue
                            if kind == "number_normalise":
                                new, changed, unhandled, unit = rule_mod.apply_number(values[position],params)
                                if unit:
                                    stats.units[unit] += 1
                                if params.get("unitColumn"):
                                    unit_values[params["column"]] = unit
                            elif kind == "text_clean":
                                new = rule_mod.clean_text(values[position])
                                changed, unhandled = new != values[position], False
                            elif kind == "date_normalise":
                                new, changed, unhandled, _empty = rule_mod.apply_date(
                                    values[position], params)
                            else:
                                new, changed, unhandled = rule_mod.apply_replace(
                                    values[position], params)
                            values[position] = new
                            if unhandled:
                                stats.add_unhandled(new)
                                missed_file.add(rows_in,original,rule_name,header[position],original[position])
                            elif changed:
                                stats.changed += 1
                        values += extra
                        values.extend(unit_values[c] for c in units)
                        for index in fill_idx:
                            if not values[index].strip():
                                values[index] = "N/A"
                        out_row = [values[index] for index in sel_idx]
                        for index, column in zip(sel_idx, selected):
                            if index in totals:
                                text = values[index].strip()
                                if NUMBER_RE.fullmatch(text):
                                    totals[index] += Decimal(text)
                        if writer is not None:
                            writer.writerow(out_row)
                        rows_out += 1
                        rows_total += 1
                        if rows_total % CHECKPOINT_ROWS == 0:
                            context.update(
                                currentFile=name, fileIndex=file_index,
                                fileCount=len(files), rowsRead=rows_total,
                                bytesRead=bytes_before + stream.bytes_read,
                                bytesTotal=bytes_total)
                    rows_added = 0
                    if table in na_targets:
                        target_col = na_targets[table]
                        filler = [UNKNOWN_KEY if c == target_col
                                  or types.get(c) == "text" else ""
                                  for c in selected]
                        if writer is not None:
                            writer.writerow(filler)
                        rows_added = 1
                finally:
                    stream.close()
                    if missed_file is not None:
                        missed_file.close()
                        if missed_file.rows:
                            exceptions[missed_file.name] = missed_file.rows
                    if handle is not None:
                        handle.close()
                    if firsts is not None:
                        firsts.close()
            except InputError as exc:
                exc.file_name = name
                raise
            bytes_before += stream.bytes_read
            auto_trim[table] = trimmed
            if _stamp(path) != record["stamp"]:
                raise InputError("LD_SOURCE_CHANGED", name,
                                 "Source changed while pass C read it")
            firsts.verify()
            for r in local_rules:
                if r["kind"] == "number_normalise" and rule_stats[r["ruleId"]].unhandled:
                    col = r["params"]["column"]
                    schemas[file_name][selected.index(col)]["type"] = "text"
                    numeric = [i for i in numeric if full_header[i] != col]
            entry = {"table": table, "rowsIn": rows_in,
                     "rowsOut": rows_out, "rowsAdded": rows_added,
                     "columns": selected,
                     "controlTotals": [
                         {"column": selected[sel_idx.index(index)],
                          "sum": _decimal_text(totals[index])}
                         for index in numeric]}
            tables_out.append(entry)
            if tmp_dir is not None:
                size, sha = _hash_file(tmp_dir / file_name)
                files_out.append({"name": file_name,
                                  "rows": rows_out + rows_added,
                                  "bytes": size, "sha256": sha})
            context.update(currentFile=name, fileIndex=file_index,
                           fileCount=len(files), rowsRead=rows_total,
                           bytesRead=bytes_before, bytesTotal=bytes_total)
            context.check_cancelled()
        rules_out = [{"ruleId": rule["ruleId"], "name": rule["name"],
                      "rowsChanged": rule_stats[rule["ruleId"]].changed,
                      "rowsUnhandled": rule_stats[rule["ruleId"]].unhandled,
                      "unhandledShapes":
                          rule_stats[rule["ruleId"]].top_shapes()}
                     for rule in rules]
        for r, item in zip(rules, rules_out):
            if r["kind"] == "number_normalise":
                item.update(rule_mod.unit_summary(rule_stats[r["ruleId"]].units))
                if item["rowsUnhandled"]:
                    item.update(typeKept="text",reason="unhandled")
        result_out = {"cleanId": clean_id, "mode": mode,
                      "rulesHash": rules_hash,
                      "rules": rules_out, "tables": tables_out,
                      "autoTrim": auto_trim,
                      "passC": {"elapsedSeconds": round(
                          max(time.perf_counter() - started, 1e-6), 6),
                          "peakMemoryBytes": _peak_memory_bytes()}}
        if tmp_dir is None:
            return result_out
        # Everything is staged: move files out, marker last.
        (tmp_dir / "schema.json").write_text(
            json.dumps({"files": schemas}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        model_doc = _model_document(result, card_choices, schemas,
                                    files_out, problems, clean_id,
                                    rules_hash)
        (tmp_dir / "mo_hinh.json").write_text(
            json.dumps(model_doc, ensure_ascii=False, indent=1),
            encoding="utf-8")
        msize, msha = _hash_file(tmp_dir / "mo_hinh.json")
        files_out.append({"name": "mo_hinh.json",
                          "bytes": msize, "sha256": msha})
        mirror = {"rulesHash": rules_hash,
                  "rules": rules_out, "tables": tables_out,
                  "autoTrim": auto_trim,
                  "files": {entry["name"]: entry["sha256"]
                            for entry in files_out}}
        occupied = {n.casefold() for n in [*mirror["files"], *exceptions]}
        lookups = dict(_write_lookups(tmp_dir,rules,occupied))
        for role, entries in (("lookup",lookups),("unhandled",exceptions)):
            for name,count in entries.items():
                sha = _hash_file(tmp_dir/name)[1]
                mirror.setdefault(role+"Files",{})[name] = {"rows":count,"sha256":sha}
                files_out.append({"role":role,"name":name,"rows":count})
        (tmp_dir / "doi_chieu.json").write_text(
            json.dumps(mirror, ensure_ascii=False, indent=1), encoding="utf-8")
        (tmp_dir / MARKER_NAME).write_text(
            json.dumps({"cleanId": clean_id}, ensure_ascii=False),
            encoding="utf-8")
        order = [entry["name"] for entry in files_out] + [
            "schema.json", "doi_chieu.json", MARKER_NAME]
        _publish(tmp_dir, Path(destination), order, context)
        published = True
        result_out["files"] = files_out
        return result_out
    finally:
        if tmp_dir is not None and tmp_dir.exists():
            # Keep backups for recovery if the filesystem rejected a rollback.
            backup = tmp_dir / "previous"
            if not published and backup.exists() and any(backup.iterdir()):
                raise InputError("LD_DEST_INVALID", "large", "Previous export needs recovery")
            shutil.rmtree(tmp_dir)

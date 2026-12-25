"""Run one A-read over a selected source set (feature 012, T017).

The measurement pass reads every file once, feeds the profile, model and sample
counters, publishes progress and checks cancellation every 5,000 rows.  After
the pass each file is stamped again and hashed once to build `sourceSetHash` and
to detect a source that changed while it was being read.
"""

from __future__ import annotations

from array import array
import csv
import ctypes
import hashlib
import secrets
import time

from pbip_assistant.errors import InputError
from pbip_assistant.sources.assistant_ingest import _cell_text, canonical_hash
from pbip_assistant.sources.stream.model import build_data_model
from pbip_assistant.sources.stream.notices import NumericTracker, build_notices
from pbip_assistant.sources.stream.profile import (
    TableAccumulator, build_data_profile, compact, duplicate_keys,
)
from pbip_assistant.sources.stream.reader import WorkbookCache, iter_rows
from pbip_assistant.sources.stream.sample import (
    EXAMPLES_HEADER, EXAMPLES_SHEET, LEVELS, TRANSFER_LIMIT_BYTES,
    SampleAccumulator, build_sample_plan, csv_filename, estimate_transfer,
    example_ordinals, key_value, label_for, level_label, marker_for, ordinal_key,
    sheet_name, threshold_boundary, threshold_index, write_csv, column_index,
)


CHECKPOINT_ROWS = 5_000


def table_id(name: str) -> str:
    return "tbl_" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]


def _file_hash(path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _peak_memory_bytes() -> int:
    try:
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        psapi = ctypes.WinDLL("psapi")
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters),
                                      counters.cb):
            return int(counters.PeakWorkingSetSize)
    except (AttributeError, OSError, ValueError):
        pass
    try:
        import resource
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    except (ImportError, OSError, ValueError):
        return 1


def _reading_text(row, width: int) -> list[str]:
    values = [_cell_text(cell) for cell in row]
    if len(values) < width:
        values.extend([""] * (width - len(values)))
    return values


def _reopen_rows(path, reading, width: int, name: str, record: dict):
    """One extra bounded pass over the same file, for a composite grain check."""

    def rows():
        stream = iter_rows(path, reading)
        try:
            next(stream)
            for row in stream:
                yield _reading_text(row, width)
        finally:
            stream.close()
        if _stamp(path) != record["stamp"]:
            raise InputError("LD_SOURCE_CHANGED", name, "Source changed while it was read")

    return rows


def _entry_names(files, stamps: dict) -> dict:
    """Display name per entry: ``name`` alone, or ``name · sheet`` when the
    physical file produced more than one entry."""
    counts: dict[str, int] = {}
    for file in files:
        record = stamps.get(file["fileId"])
        key = record["relative"] if record else file["fileId"]
        counts[key] = counts.get(key, 0) + 1
    out = {}
    for file in files:
        record = stamps.get(file["fileId"])
        key = record["relative"] if record else file["fileId"]
        out[file["fileId"]] = (
            f'{file["name"]} · {file["sheet"]}'
            if counts[key] > 1 and file.get("sheet") else file["name"])
    return out


def scan(selection: dict, root, stamps: dict, context, scan_id: str | None = None,
         sample_key: str | None = None) -> dict:
    files = selection["files"]
    total_bytes = sum(file["bytes"] for file in files)
    names = _entry_names(files, stamps)
    accumulators: list[TableAccumulator] = []
    trackers: list[NumericTracker] = []
    samples: list[SampleAccumulator] = []
    hashes: dict[str, str] = {}
    hash_by_path: dict = {}
    rows_total = bytes_before = 0
    started = time.perf_counter()
    current = None
    workbook = WorkbookCache()
    try:
        for file_index, file in enumerate(files, 1):
            name = names[file["fileId"]]
            record = stamps.get(file["fileId"])
            if record is None:
                raise InputError("LD_SOURCE_CHANGED", name, "Source changed after selection")
            path = root / record["relative"]
            workbook.keep_only(path)
            try:
                stream = iter_rows(path, file["reading"], workbook=workbook)
                try:
                    header = _reading_text(next(stream), 0)
                    if not header:
                        raise InputError("LD_SOURCE_UNREADABLE", name, "Source has no header row")
                    accumulator = TableAccumulator(table_id(file["tableName"]), file["tableName"], header)
                    accumulator.reopen = _reopen_rows(path, file["reading"], len(header), name, record)
                    current = accumulator
                    tracker = NumericTracker()
                    sample = SampleAccumulator(accumulator.table_id, accumulator.name, header)
                    # CSV data rows are already lists of str of the header width.
                    text_rows = path.suffix.lower() == ".csv"
                    for row in stream:
                        values = row if text_rows else _reading_text(row, len(header))
                        compact_row = compact(values)
                        weight = 1 + len(compact_row.encode("utf-8"))
                        zero, nonzero = accumulator.add_row(values, compact_row=compact_row, weight=weight)
                        tracker.add_masks(zero, nonzero)
                        sample.add_row(values, weight=weight)
                        rows_total += 1
                        if rows_total % CHECKPOINT_ROWS == 0:
                            context.update(currentFile=name, fileIndex=file_index, fileCount=len(files),
                                           rowsRead=rows_total,
                                           bytesRead=bytes_before + stream.bytes_read,
                                           bytesTotal=total_bytes)
                            context.check_cancelled()
                    accumulator.release_analysis()
                finally:
                    stream.close()
            except InputError as exc:
                exc.file_name = name
                raise
            bytes_before += stream.bytes_read
            if _stamp(path) != record["stamp"]:
                raise InputError("LD_SOURCE_CHANGED", name, "Source changed while it was read")
            if path not in hash_by_path:
                hash_by_path[path] = _file_hash(path)
            hashes[file["fileId"]] = hash_by_path[path]
            if _stamp(path) != record["stamp"]:
                raise InputError("LD_SOURCE_CHANGED", name, "Source changed while it was read")
            accumulators.append(accumulator)
            trackers.append(tracker)
            current = None
            samples.append(sample)
        workbook.clear()
        context.update(currentFile=names[files[-1]["fileId"]] if files else None, fileIndex=len(files),
                       fileCount=len(files), rowsRead=rows_total, bytesRead=bytes_before,
                       bytesTotal=total_bytes)
        elapsed = max(time.perf_counter() - started, 1e-6)
        source_set = sorted(({"tableName": file["tableName"], "reading": file["reading"],
                              "sha256": hashes[file["fileId"]]} for file in files),
                            key=lambda entry: entry["tableName"])
        source_set_hash = canonical_hash(source_set)
        profile = build_data_profile(accumulators, snapshot_hash=source_set_hash)
        model = build_data_model(accumulators, profile, snapshot_hash=source_set_hash)
        plan = build_sample_plan(samples, model, key=sample_key)
        value_counts = {accumulator.table_id: {
            column.name: dict(column.values)
            for column in accumulator.columns
            if column.values is not None}
            for accumulator in accumulators}
        return {
            "scanId": scan_id or ("scan_" + secrets.token_hex(16)),
            "sourceSetHash": source_set_hash,
            "dataProfile": profile,
            "dataModel": model,
            "notices": build_notices(accumulators, trackers, profile, model),
            "duplicateKeys": duplicate_keys(accumulators),
            "samplePlan": plan,
            "passA": {"elapsedSeconds": round(elapsed, 6),
                      "peakMemoryBytes": _peak_memory_bytes()},
            "_valueCounts": value_counts,
        }
    finally:
        workbook.clear()
        if current is not None:
            current.close()
        for accumulator in accumulators:
            accumulator.close()


def write_sample(root, selection: dict, stamps: dict, plan: dict,
                 findings: list[dict], target_dir, sample_id: str) -> dict:
    """One bounded re-read per selected file writing the sample CSVs.

    A sampled table keeps exactly the rows whose normalised key hashes below
    the plan threshold; a full table keeps every row.  While the estimated
    real transfer package exceeds the 8 MiB preparation ceiling the threshold
    is lowered one rung and the sampled sheets are written again.
    """
    files = {file["tableName"]: file for file in selection["files"]}
    names = _entry_names(list(files.values()), stamps)
    names_by_id = {table_id(name): name for name in files}
    sampled_ids = {table_id(entry["table"]) for entry in plan["tables"]
                   if entry.get("mode") == "sample"}
    needed: dict[str, dict[int, list[str]]] = {}
    for (name, code), ordinals in example_ordinals(findings, names_by_id, sampled_ids).items():
        for ordinal in ordinals:
            needed.setdefault(name, {}).setdefault(ordinal, []).append(code)
    key = plan.get("key")
    level = threshold_index(plan.get("threshold"))
    if level is None:
        level = 0
    lowered = 0
    # Lowering the threshold only drops rows: a row kept at a lower rung was
    # kept at every higher one.  After the first pass each table remembers the
    # keep-hash `u` of every row it wrote (array, 8 bytes per row), its first
    # row and its example rows; a lower rung re-reads that table's own sample
    # CSV (verified against its content hash) instead of the source.  Anything
    # that cannot be proven falls back to reading the source again.
    remembered: dict[str, dict] = {}
    workbook = WorkbookCache()
    try:
        while True:
            boundary = threshold_boundary(level)
            sheets, items, example_rows, used = [], [], [], set()
            csv_bytes = 0
            cells = 0
            fits_rows = True
            for entry in plan["tables"]:
                name, mode = entry["table"], entry["mode"]
                by = entry.get("by") or ("sharedKey" if mode == "sample" else None)
                column = entry.get("column") or (key if by == "sharedKey" else None)
                file = files[name]
                record = stamps[file["fileId"]]
                source_name = names[file["fileId"]]
                filename = csv_filename(name, used)
                memory = remembered.get(name)
                table = (_lowered_table(memory, target_dir / filename, mode, by, boundary)
                         if memory is not None else None)
                if table is None:
                    workbook.keep_only(root / record["relative"])
                    table = _read_sample_table(root / record["relative"], file["reading"], source_name,
                                               mode, by, column, boundary, needed.get(name, {}),
                                               name, workbook)
                if _stamp(root / record["relative"]) != record["stamp"]:
                    raise InputError("LD_SOURCE_CHANGED", source_name,
                                     "Source changed while it was read")
                header, width = table["header"], table["width"]
                example_rows.extend(table["examples"])
                if table.get("unchanged"):
                    # A full table: the identical file written at the previous rung stays.
                    count, content_hash = table["rows"], table["hash"]
                    written, digest = table["bytes"], table["sha256"]
                else:
                    kept = table["kept"]
                    count = len(kept)
                    content_hash = canonical_hash({"header": header, "rows": kept})
                    written = write_csv(target_dir / filename, header, kept)
                    digest = _file_hash(target_dir / filename) if mode == "full" else None
                    del kept
                # Include the CSV header and the note above each sampled Table.
                height = count + 1 + int(mode == "sample")
                fits_rows &= height <= 100_000
                cells += height * width
                csv_bytes += written
                remembered[name] = {"header": header, "width": width, "keys": table["keys"],
                                    "fallback": table["fallback"], "first": table["first"],
                                    "examples": table["examples"], "hash": content_hash,
                                    "rows": count, "bytes": written, "sha256": digest,
                                    "full": mode == "full"}
                items.append({"relativePath": target_dir.name, "fileName": filename})
                sheets.append({
                    "table": name, "sheetName": sheet_name(mode, name), "mode": mode,
                    "rows": count, "totalRows": entry["totalRows"],
                    "marker": marker_for(sample_id, table_id(name)) if mode == "sample" else None,
                    "label": (label_for(count, entry["totalRows"], by, column,
                                       level_label(level))
                              if mode == "sample" else None),
                    "contentHash": content_hash,
                })
            if example_rows:
                cells += (len(example_rows) + 1) * len(EXAMPLES_HEADER)
                filename = csv_filename("examples", used)
                csv_bytes += write_csv(target_dir / filename, EXAMPLES_HEADER, example_rows)
                items.append({"relativePath": target_dir.name, "fileName": filename})
            if (fits_rows and cells <= 400_000
                    and estimate_transfer(csv_bytes) <= TRANSFER_LIMIT_BYTES):
                break
            if not sampled_ids or level >= len(LEVELS) - 1:
                raise InputError("REQUEST_LIMIT", "sample", "Sample exceeds the supported Excel transfer limits")
            level += 1
            lowered += 1
    finally:
        workbook.clear()
    return {
        "sheets": sheets,
        "examples": {"sheetName": EXAMPLES_SHEET, "rows": len(example_rows),
                     "marker": marker_for(sample_id, "examples")},
        "importItems": items,
        "lowered": lowered,
        "examplesHash": (canonical_hash({"header": EXAMPLES_HEADER, "rows": example_rows})
                         if example_rows else None),
    }


def _read_sample_table(path, reading, source_name: str, mode: str, by, column, boundary: int,
                       wanted: dict, name: str, workbook) -> dict:
    """One source read of a table for write_sample (the reference path)."""
    keys = array("Q")
    examples: list[list[str]] = []
    try:
        stream = iter_rows(path, reading, workbook=workbook)
        try:
            header = _reading_text(next(stream), 0)
            width = len(header)
            key_index = (column_index(header, column)
                         if mode == "sample" and column else None)
            kept: list[list[str]] = []
            first_row: list[str] | None = None
            ordinal = 0
            for row in stream:
                values = _reading_text(row, width)
                ordinal += 1
                if first_row is None:
                    first_row = values
                for code in wanted.get(ordinal, ()):
                    examples.append([name, code, str(ordinal), compact(values)])
                if mode == "full":
                    kept.append(values)
                elif by == "rowNumber":
                    u_value = ordinal_key(ordinal)
                    if u_value < boundary:
                        kept.append(values)
                        keys.append(u_value)
                elif key_index is not None and values[key_index]:
                    u_value = key_value(values[key_index])
                    if u_value < boundary:
                        kept.append(values)
                        keys.append(u_value)
            fallback = (mode == "sample" and by != "sharedKey"
                        and not kept and first_row is not None)
            if fallback:
                kept = [first_row]
        finally:
            stream.close()
    except InputError as exc:
        exc.file_name = source_name
        raise
    return {"header": header, "width": width, "kept": kept, "keys": keys, "fallback": fallback,
            "first": first_row if mode == "sample" and by != "sharedKey" else None,
            "examples": examples}


def _lowered_table(memory: dict, previous_csv, mode: str, by, boundary: int) -> dict | None:
    """The table at a lower rung from its own previous sample CSV, or None.

    Returns None (read the source again) unless the file read back is exactly
    the previous rung's content: same header, one remembered key per row and
    the same canonical content hash.
    """
    if memory["full"]:
        if mode != "full":
            return None
        try:
            if (previous_csv.stat().st_size != memory["bytes"]
                    or _file_hash(previous_csv) != memory["sha256"]):
                return None
        except OSError:
            return None
        return {"header": memory["header"], "width": memory["width"], "keys": memory["keys"],
                "fallback": False, "first": None, "examples": memory["examples"],
                "unchanged": True, "bytes": memory["bytes"], "sha256": memory["sha256"],
                "rows": memory["rows"], "hash": memory["hash"]}
    try:
        with previous_csv.open("r", encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream, strict=True))
    except (OSError, UnicodeError, csv.Error):
        return None
    if not rows or rows[0] != memory["header"]:
        return None
    previous = rows[1:]
    if canonical_hash({"header": memory["header"], "rows": previous}) != memory["hash"]:
        return None
    if memory["fallback"]:
        candidates: list = []
    elif len(previous) == len(memory["keys"]):
        candidates = previous
    else:
        return None
    kept, keys = [], array("Q")
    for values, u_value in zip(candidates, memory["keys"]):
        if u_value < boundary:
            kept.append(values)
            keys.append(u_value)
    fallback = mode == "sample" and by != "sharedKey" and not kept and memory["first"] is not None
    if fallback:
        kept = [memory["first"]]
    return {"header": memory["header"], "width": memory["width"], "kept": kept, "keys": keys,
            "fallback": fallback, "first": memory["first"], "examples": memory["examples"]}


def _stamp(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_dev, stat.st_ino

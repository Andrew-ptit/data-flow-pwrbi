"""Cumulative F012 HTTP checks for the large-source workflow."""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

# Direct script invocation must find the checkout without installing it.
sys.dont_write_bytecode = True
# QA review of a development candidate may point at another tree (019 S3 harness).
sys.path.insert(0, os.environ.get("FLOW_CHECK_TREE") or str(Path(__file__).resolve().parents[1]))

# Check names include Vietnamese sheet names ("Mẫu · …"); never let a
# non-UTF-8 console turn a passing run into a UnicodeEncodeError.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError, ValueError):
    pass

from make_f012 import generate, file_hash, SOURCE_NAMES
from make_f013 import generate as generate_f013, SOURCE_NAMES as F013_SOURCE_NAMES
from pbip_assistant.coordinator.server import create_server
from pbip_assistant.coordinator.runtime import TempWorkspaceManager
from pbip_assistant.sources.assistant_data_model import build_data_model, find_grain
from pbip_assistant.sources.assistant_data_profile import build_data_profile
from pbip_assistant.sources.assistant_cells import cell_kind, date_text_parts


class Report:
    def __init__(self) -> None:
        self.passed = self.failed = self.not_run = 0
        self.failed_names: list[str] = []

    def equal(self, name: str, expected: object, actual: object) -> bool:
        # Callers pass only safe scalars/counts/hashes, never response bodies,
        # tokens, paths or source cell values.
        matched = expected == actual
        if matched:
            self.passed += 1
        else:
            self.failed += 1
            self.failed_names.append(name)
        print(f"{'PASS' if matched else 'FAIL'} {name} expected={expected} actual={actual}")
        return matched

    def field(self, name: str, matched: bool) -> bool:
        # Field comparisons never print the compared values.
        if matched:
            self.passed += 1
        else:
            self.failed += 1
            self.failed_names.append(name)
        print(f"{'PASS' if matched else 'FAIL'} {name}")
        return matched

    def skip(self, name: str, reason: str) -> None:
        self.not_run += 1
        print(f"NOT RUN {name} reason={reason}")


class LocalHTTP:
    """Connect directly to this process's loopback server; no proxy use."""

    def __init__(self, port: int, timeout: int = 10) -> None:
        self.port = port
        self.timeout = timeout
        self.token = ""

    def call(self, path: str, body: dict | None = None) -> tuple[int, dict]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        headers = {"Connection": "close"}
        if self.token:
            headers["X-Local-Token"] = self.token
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode("utf-8")
        try:
            connection.request("GET" if body is None else "POST", path, payload, headers)
            response = connection.getresponse()
            decoded = json.loads(response.read())
            if not isinstance(decoded, dict):
                raise ValueError("JSON object required")
            return response.status, decoded
        finally:
            connection.close()


class DisabledRunner:
    """Fail closed if a future check accidentally reaches Excel or Codex."""

    def __call__(self, *args, **kwargs):
        raise RuntimeError("external execution is forbidden in this harness")

    run = propose = draft = plan = __call__


class FixedGroupingResponder:
    """Deterministic grouping-AI stand-in; counts every invocation.

    The fixed answer groups every value but the last into two alternating
    groups, adds one value that is not in the request (it must be dropped)
    and forgets the last real value (it must come back `unassigned`).
    """

    def __init__(self) -> None:
        self.calls = 0
        self.requests: list = []

    def __call__(self, request: object) -> dict:
        self.calls += 1
        self.requests.append(request)
        values = [entry.get("value") for entry in request.get("values", [])] \
            if isinstance(request, dict) else []
        groups: dict[str, list] = {"Nhom A": [], "Nhom B": []}
        for index, value in enumerate(values[:-1]):
            groups["Nhom A" if index % 2 == 0 else "Nhom B"].append(value)
        return {"groups": [
            {"name": name, "values": members} for name, members in groups.items()
            if members] + [{"name": "Nhom la", "values": ["Gia_tri_la_013"]}]}


class FixedProblemResponder:
    """Deterministic problem-scope stand-in; records every package it sees.

    Responses are fixed per call order: call 1 spans ban_hang + khach_hang,
    call 2 names a column that does not exist (it must land in `dropped`),
    call 3 uses the rule-generated column `Nhom_kenh`. Later calls reuse the
    last fixed shape. No response ever names `Ghi_chu`.
    """

    RESPONSES = (
        {"metric": "Doanh thu theo khach",
         "uses": [{"table": "ban_hang", "column": "Doanh_thu"},
                  {"table": "ban_hang", "column": "Ma_khach"},
                  {"table": "khach_hang", "column": "Ten_khach"}]},
        {"metric": "So giao dich",
         "uses": [{"table": "ban_hang", "column": "Ma_giao_dich"},
                  {"table": "khach_hang", "column": "khong_ton_tai"}]},
        {"metric": "Doanh thu theo nhom",
         "uses": [{"table": "ban_hang", "column": "Nhom_kenh"},
                  {"table": "ban_hang", "column": "Doanh_thu"}]},
    )

    def __init__(self) -> None:
        self.calls = 0
        self.requests: list = []

    def __call__(self, request: object) -> dict:
        self.calls += 1
        self.requests.append(request)
        index = min(self.calls, len(self.RESPONSES)) - 1
        return deepcopy(self.RESPONSES[index])


class FixedMeasureResponder:
    """Scripted per-problem measure replies for the step-10 runner.

    ``responses`` maps a problem prompt to a list of scripted replies;
    the n-th call carrying a prompt returns the n-th scripted reply for
    it (mirroring ``_FileResponder`` semantics).  Every request payload
    is recorded in ``requests`` for package assertions.
    """

    def __init__(self, responses: dict | None = None) -> None:
        self.responses = dict(responses or {})
        self.calls = 0
        self.requests: list = []

    def __call__(self, request: dict) -> dict:
        self.calls += 1
        self.requests.append(deepcopy(request))
        prompt = (request or {}).get("prompt")
        replies = self.responses.get(prompt) or []
        index = sum(1 for earlier in self.requests[:-1]
                    if (earlier or {}).get("prompt") == prompt)
        if index >= len(replies):
            raise RuntimeError("no scripted measure reply")
        return deepcopy(replies[index])


STUB_LEVELS = {
}


def check_level_stub(report, client, level: int) -> None:
    path, owner = STUB_LEVELS[level]
    status, _ = client.call(path, {"scanId": "scan_stub"})
    report.equal(f"K{level}.{path.removeprefix('/api/large/')}", 200, status)
    report.skip(f"K{level}.behavior", f"behavioral checks land with {owner}")


def check_selection(report, client, sources, expected):
    def select(names):
        return client.call("/api/large/select", {"items": [{"relativePath": n} for n in names]})

    names = list(expected["files"])
    status, selection = select(names)
    report.equal("K1.select.available", 200, status)
    files = selection.get("files", [])
    report.equal("K1.files", True, sorted(f.get("name", "") for f in files) == sorted(names))
    report.equal("K1.questions.empty", True, selection.get("questions") == [])
    report.equal("K1.ready", True, selection.get("ready") is True)
    by_name = {f.get("name"): f for f in files}
    for name in names:
        if name.endswith(".csv"):
            oracle = expected["files"][name]["reading"]
            reading = by_name.get(name, {}).get("reading", {})
            for field in ("encoding", "delimiter"):
                report.equal(f"K1.{name}.{field}", True, reading.get(field) == oracle[field])

    ambiguous = "ambiguous.csv"
    (sources / ambiguous).write_bytes(b"a,b;c\n1,2;3\n")
    status, pending = select([*names, ambiguous])
    questions = pending.get("questions", [])
    q = questions[0] if len(questions) == 1 else {}
    report.equal("K1.ambiguous", True, status == 200 and pending.get("ready") is False
                 and q.get("kind") == "delimiter" and set(q.get("candidates", [])) == {",", ";"}
                 and any(f.get("fileId") == q.get("fileId") and f.get("name") == ambiguous
                         for f in pending.get("files", [])))
    status, resolved = client.call("/api/large/reading", {
        "selectionId": pending.get("selectionId"), "answers": [{"questionId": q.get("questionId"), "value": ";"}]})
    report.equal("K1.answer", True, status == 200 and resolved.get("ready") is True
                 and resolved.get("selectionId") == pending.get("selectionId") and resolved.get("questions") == []
                 and any(f.get("name") == ambiguous and f.get("reading", {}).get("delimiter") == ";"
                         for f in resolved.get("files", [])))
    for relative, code in [("../outside.csv", "LD_SOURCE_OUTSIDE"), ("unsupported.txt", "LD_SOURCE_UNSUPPORTED")]:
        (sources / relative).write_bytes(b"a,b\n1,2\n")
        status, result = select([*names, relative])
        report.equal(f"K1.{code}", True, status >= 400 and result.get("error", {}).get("code") == code)

    # A1 compatibility: the F012-S workbook keeps every old field and gains
    # only `sheet`; CSV entries never carry sheet fields.
    xlsx = by_name.get("san_pham.xlsx", {})
    report.equal("K1.compat.sheet", "San_pham", xlsx.get("sheet"))
    report.equal("K1.compat.sheets", ["San_pham"], xlsx.get("sheets"))
    report.equal("K1.compat.reading", {"sheet": "San_pham"}, xlsx.get("reading"))
    report.equal("K1.compat.tableName", "san_pham", xlsx.get("tableName"))
    report.field("K1.compat.fileId", isinstance(xlsx.get("fileId"), str)
                 and xlsx.get("fileId", "").startswith("f_"))
    report.field("K1.compat.csv_no_sheet", all(
        "sheet" not in f and "sheets" not in f
        for f in files if f.get("name", "").endswith(".csv")))
    check_multi_sheet_select(report, client, sources)


def check_multi_sheet_select(report, client, sources):
    """K1.sheet.*: each populated sheet becomes its own `files` entry."""
    directory = sources / "k015a"
    book = [
        ("Don_hang", [["Ma_don", "Ngay"]]
         + [[f"D{i:03d}", "2024-01-01"] for i in range(1, 5)]),
        ("Khach_hang", [["Ma_kh", "Ten"], ["K01", "An"], ["K02", "Binh"]]),
        ("Ghi_chu", [["Noi_dung"], ["chu thich"]]),
    ]
    populated = [name for name, _rows in book]
    _write_xlsx_multi(directory / "so_lieu.xlsx", [*book, ("Trong", [])])
    relative = "k015a/so_lieu.xlsx"

    def pick(extra=None):
        item = {"relativePath": relative}
        if extra is not None:
            item["sheets"] = extra
        return _select_items(client, [item])

    status, selection = pick()
    files = selection.get("files") or []
    report.equal("K1.sheet.select", 200, status)
    report.equal("K1.sheet.entries", len(populated), len(files))
    report.equal("K1.sheet.order", populated,
                 [f.get("tableName") for f in files])
    report.equal("K1.sheet.sheet_field", populated,
                 [f.get("sheet") for f in files])
    report.field("K1.sheet.fileIds",
                 len({f.get("fileId") for f in files}) == len(files) == len(populated)
                 and all(isinstance(f.get("fileId"), str)
                         and f["fileId"].startswith("f_") for f in files))
    report.field("K1.sheet.sheets_field",
                 all(f.get("sheets") == populated for f in files))
    report.field("K1.sheet.reading",
                 all(f.get("reading") == {"sheet": f.get("sheet")} for f in files))
    report.field("K1.sheet.meta", all(
        f.get("name") == "so_lieu.xlsx" and f.get("kind") == "xlsx"
        and f.get("bytes") == (directory / "so_lieu.xlsx").stat().st_size
        for f in files))
    report.equal("K1.sheet.questions", [], selection.get("questions"))
    report.equal("K1.sheet.ready", True, selection.get("ready") is True)

    status, subset = pick(["Khach_hang", "Don_hang"])
    files2 = subset.get("files") or []
    report.equal("K1.sheet.subset2.status", 200, status)
    report.equal("K1.sheet.subset2.order", ["Don_hang", "Khach_hang"],
                 [f.get("tableName") for f in files2])
    report.field("K1.sheet.subset2.sheets",
                 bool(files2)
                 and all(f.get("sheets") == populated for f in files2))

    status, single = pick(["Don_hang"])
    files1 = single.get("files") or []
    entry = files1[0] if files1 else {}
    report.equal("K1.sheet.subset1.status", 200, status)
    report.equal("K1.sheet.subset1.entries", 1, len(files1))
    report.equal("K1.sheet.subset1.tableName", "so_lieu", entry.get("tableName"))
    report.equal("K1.sheet.subset1.sheet", "Don_hang", entry.get("sheet"))
    report.equal("K1.sheet.subset1.sheets", populated, entry.get("sheets"))

    for tag, rel, extra in (
            ("unknown", relative, ["Khong_co"]),
            ("empty", relative, []),
            ("dupe", relative, ["Don_hang", "Don_hang"]),
            ("nonstring", relative, [7]),
            ("emptysheet", relative, ["Trong"]),
            ("csv", "ban_hang.csv", ["x"])):
        status, denied = pick(extra) if rel == relative else _select_items(
            client, [{"relativePath": rel, "sheets": extra}])
        report.equal(f"K1.sheet.invalid.{tag}", "INVALID_REQUEST",
                     status >= 400 and (denied.get("error") or {}).get("code"))

    # Two workbooks sharing a sheet name: the later entry must be asked.
    _write_xlsx_multi(directory / "khac.xlsx", [
        ("Don_hang", [["Ma", "Ghi"], ["X1", "y"]]),
        ("Phu_luc", [["A"], ["b"]]),
    ])
    status, pair = _select_items(client, [
        {"relativePath": relative}, {"relativePath": "k015a/khac.xlsx"}])
    questions = [q for q in (pair.get("questions") or [])
                 if q.get("kind") == "tableName"]
    question = questions[0] if questions else {}
    asked = next((f for f in (pair.get("files") or [])
                  if f.get("fileId") == question.get("fileId")), {})
    report.equal("K1.sheet.collision.status", 200, status)
    report.equal("K1.sheet.collision.questions", 1, len(questions))
    report.equal("K1.sheet.collision.entry", "khac.xlsx", asked.get("name"))
    report.equal("K1.sheet.collision.tableName", "Don_hang",
                 asked.get("tableName"))
    status, resolved = client.call("/api/large/reading", {
        "selectionId": pair.get("selectionId"),
        "answers": [{"questionId": question.get("questionId"),
                     "value": "Danh_muc_moi"}]})
    report.equal("K1.sheet.collision.ready", True,
                 status == 200 and resolved.get("ready") is True
                 and any(f.get("tableName") == "Danh_muc_moi"
                         for f in resolved.get("files") or []))


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
SAMPLE_BUDGET = 2 * 1024 * 1024
SAMPLE_FULL_LIMIT = SAMPLE_BUDGET // 4
SAMPLE_LEVELS = ((1, 1), (1, 2), (1, 5), (1, 10), (1, 20), (1, 50), (1, 100),
                 (1, 200), (1, 500), (1, 1000), (1, 2000), (1, 5000), (1, 10000))
SHIFT = 1 << 64


def _canonical_hash(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                         allow_nan=False)
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _tid(name: str) -> str:
    return "tbl_" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]


def _read_table(path: Path) -> tuple[list[str], list[list[str]]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            return next(reader), list(reader)
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in root.findall(f"{{{MAIN}}}sheetData/{{{MAIN}}}row"):
        values = []
        for cell in row.findall(f"{{{MAIN}}}c"):
            text = cell.find(f"{{{MAIN}}}is/{{{MAIN}}}t")
            values.append(text.text or "" if text is not None else "")
        rows.append(values)
    return rows[0], rows[1:]


def _compare_fields(report, prefix: str, expected, actual) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            report.field(prefix + ".keys", False)
        for key in sorted(set(expected) & set(actual)):
            _compare_fields(report, f"{prefix}.{key}", expected[key], actual[key])
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            report.field(prefix + ".length", False)
        for index, (left, right) in enumerate(zip(expected, actual)):
            _compare_fields(report, f"{prefix}[{index}]", left, right)
    else:
        report.field(prefix, expected == actual)


def _collect_diff(expected, actual, path: str, ignore: set[str], found: list[str]) -> None:
    if path in ignore:
        return
    if type(expected) is not type(actual) and not (
            isinstance(expected, (int, float)) and isinstance(actual, (int, float))):
        found.append(path)
        return
    if isinstance(expected, dict):
        if set(expected) != set(actual):
            found.append(path + ".keys")
        for key in sorted(set(expected) & set(actual)):
            _collect_diff(expected[key], actual[key], f"{path}.{key}", ignore, found)
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            found.append(path + ".length")
        for index, (left, right) in enumerate(zip(expected, actual)):
            _collect_diff(left, right, f"{path}[{index}]", ignore, found)
    elif expected != actual:
        found.append(path)


def _start_scan(client, names: list[str]):
    status, selection = client.call(
        "/api/large/select", {"items": [{"relativePath": name} for name in names]})
    if status != 200 or selection.get("ready") is not True:
        return None, selection
    status, started = client.call("/api/large/scan/start", {"selectionId": selection["selectionId"]})
    if status != 200 or not isinstance(started.get("jobId"), str):
        return None, started
    return started["jobId"], selection


def _wait_scan(client, job_id: str, *, poll: float = 0.5):
    durations: list[float] = []
    rows: list[int] = []
    states: list[str] = []
    body = {}
    while True:
        started = time.perf_counter()
        status, body = client.call("/api/large/scan/status", {"jobId": job_id})
        durations.append(time.perf_counter() - started)
        rows.append(body.get("rowsRead", 0))
        states.append(body.get("state"))
        if body.get("state") in {"done", "failed", "cancelled"}:
            break
        time.sleep(poll)
    status, result = client.call("/api/large/scan/result", {"jobId": job_id})
    return body, (result if status == 200 else None), durations, rows, states, result


def _forbidden_values(sources: Path) -> set[str]:
    values: set[str] = set()
    header, rows = _read_table(sources / "ban_hang.csv")
    index = header.index("Kenh_ban")
    values.update(row[index] for row in rows if row[index])
    header, rows = _read_table(sources / "khach_hang.csv")
    index = header.index("Ten_khach")
    values.update(row[index] for row in rows if row[index])
    return values


def _value_free(report, name: str, text: str, forbidden: set[str]) -> None:
    leaked = sum(1 for value in forbidden if value and value in text)
    report.equal(name, 0, leaked)


def _normalised(value: str) -> str:
    return "".join(character for character in value.casefold() if character.isalnum())


def _sample_key(row: list[str]) -> int:
    normalised = " ".join(row.split()).casefold()
    digest = hashlib.sha256(normalised.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _sample_levels(path: Path, header: list[str], key: str):
    index = next(i for i, column in enumerate(header) if _normalised(column) == _normalised(key))
    _, rows = _read_table(path)
    levels = [[0, 0] for _ in SAMPLE_LEVELS]
    key_values: dict[str, int] = {}
    for row in rows:
        value = row[index]
        if not value:
            continue
        u_value = _sample_key(value)
        key_values[value] = u_value
        weight = 1 + len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        for level, (numerator, denominator) in enumerate(SAMPLE_LEVELS):
            if u_value * denominator < numerator * SHIFT:
                levels[level][0] += weight
                levels[level][1] += 1
    return levels, key_values


def _rownum_key(index: int) -> int:
    digest = hashlib.sha256(str(index).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _vi_num(value) -> str:
    if not isinstance(value, int):
        return str(value)
    return f"{value:,}".replace(",", ".")


def _json_row_weight(row: list[str]) -> int:
    return 1 + len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _mode_levels(rows: list[list[str]], key_index):
    """Per-threshold [weight, row count] for ownKey (key_index) or rowNumber (None)."""
    levels = [[0, 0] for _ in SAMPLE_LEVELS]
    keys: dict[str, int] = {}
    for ordinal, row in enumerate(rows, 1):
        if key_index is None:
            u_value = _rownum_key(ordinal)
        else:
            value = row[key_index]
            if not value:
                continue
            u_value = _sample_key(value)
            keys[value] = u_value
        weight = _json_row_weight(row)
        for level, (numerator, denominator) in enumerate(SAMPLE_LEVELS):
            if u_value * denominator < numerator * SHIFT:
                levels[level][0] += weight
                levels[level][1] += 1
    return levels, keys


def _shared_level(sampled_levels: list, full_weight: int,
                  first_row_weights: list | None = None) -> int:
    """Largest 012 threshold index whose combined weight fits the budget.

    `first_row_weights[i]` is added for table i at every candidate where it
    keeps zero data rows, because the plan forces the first data row in
    (contract Bước 2 · Kế hoạch mẫu).
    """
    level = len(SAMPLE_LEVELS) - 1
    for candidate in range(len(SAMPLE_LEVELS)):
        total = full_weight
        for index, levels in enumerate(sampled_levels):
            weight, rows = levels[candidate]
            if rows == 0 and first_row_weights:
                weight += first_row_weights[index]
            total += weight
        if total <= SAMPLE_BUDGET:
            level = candidate
            break
    return level


def _level_text(level: int) -> str:
    numerator, denominator = SAMPLE_LEVELS[level]
    return "1" if denominator == 1 else f"{numerator}/{denominator}"


def _expected_sample_plan(sources: Path, expected: dict, headers: dict[str, list[str]]) -> dict:
    names = list(expected["files"])
    stems = {name: Path(name).stem for name in names}
    info = {name: expected["tables"][stems[name]] for name in names}
    modes = {name: ("full" if info[name]["weightBytes"] <= SAMPLE_FULL_LIMIT else "sample")
             for name in names}
    sampled = [name for name in names if modes[name] == "sample"]
    grain = {}
    for name in names:
        grain[name] = next((column for column in headers[name]
                            if info[name]["distinct"].get(column, 0) == info[name]["rows"]
                            and info[name]["blank"].get(column, 0) == 0
                            and info[name]["distinct"].get(column, 0) > 1), None)
    candidates = []
    for name in names:
        key = grain[name]
        if key is None:
            continue
        if all(any(_normalised(column) == _normalised(key) for column in headers[other])
               for other in sampled):
            candidates.append((info[name]["rows"], name, key))
    key = max(candidates)[2] if candidates else None
    full_weight = sum(info[name]["weightBytes"] for name in names if modes[name] == "full")
    level = len(SAMPLE_LEVELS) - 1
    levels_by_name = {}
    keys_by_name = {}
    if sampled and key is not None:
        for name in sampled:
            levels_by_name[name], keys_by_name[name] = _sample_levels(
                sources / name, headers[name], key)
        for candidate in range(len(SAMPLE_LEVELS)):
            total = full_weight + sum(levels_by_name[name][candidate][0] for name in sampled)
            if total <= SAMPLE_BUDGET:
                level = candidate
                break
    numerator, denominator = SAMPLE_LEVELS[level]
    entries = {}
    for name in names:
        if modes[name] == "full":
            entries[stems[name]] = {"mode": "full", "rows": info[name]["rows"],
                                    "totalRows": info[name]["rows"],
                                    "by": None, "column": None}
            continue
        kept = sum(1 for u_value in keys_by_name.get(name, {}).values()
                   if u_value * denominator < numerator * SHIFT)
        entries[stems[name]] = {
            "mode": "sample",
            "rows": levels_by_name[name][level][1] if name in levels_by_name else 0,
            "totalRows": info[name]["rows"],
            "keysKept": kept,
            "keysTotal": len(keys_by_name.get(name, {})),
            "by": "sharedKey", "column": key,
        }
    return {"budgetBytes": SAMPLE_BUDGET, "key": key,
            "threshold": "1" if denominator == 1 else f"{numerator}/{denominator}",
            "lowered": 0, "tables": entries}


def _write_rows(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _col_letter(index: int) -> str:
    out = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(ord("A") + rem) + out
    return out


def _write_xlsx_multi(path: Path, sheets: list[tuple[str, list[list[str]]]]) -> None:
    """Minimal multi-sheet workbook: inline strings; empty rows keep no cells.

    A sheet with no populated cell is invisible to `detect_reading` (the
    K1 "empty sheet" case); a sheet whose first `<row>` carries no cells is
    populated yet unreadable as a table (the K2 "note" case).
    """
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006/relationships"
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = {
        "[Content_Types].xml": (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + "".join(
                '<Override PartName="/xl/worksheets/sheet%d.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                % i for i in range(1, len(sheets) + 1)) + "</Types>"),
        "_rels/.rels": (
            f'<Relationships xmlns="{package}">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"),
        "xl/workbook.xml": (
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            + "".join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
                      for i, (name, _rows) in enumerate(sheets, 1))
            + "</sheets></workbook>"),
        "xl/_rels/workbook.xml.rels": (
            f'<Relationships xmlns="{package}">'
            + "".join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" '
                      f'Target="worksheets/sheet{i}.xml"/>'
                      for i in range(1, len(sheets) + 1)) + "</Relationships>"),
    }
    for index, (_name, rows) in enumerate(sheets, 1):
        body = [f'<worksheet xmlns="{main}"><sheetData>']
        for number, row in enumerate(rows, 1):
            body.append(f'<row r="{number}">')
            for col, value in enumerate(row):
                body.append(
                    f'<c r="{_col_letter(col)}{number}" t="inlineStr">'
                    f'<is><t xml:space="preserve">{escape(str(value))}</t></is></c>')
            body.append("</row>")
        body.append("</sheetData></worksheet>")
        parts[f"xl/worksheets/sheet{index}.xml"] = "".join(body)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for member, text in parts.items():
            archive.writestr(member, text)


def _select_items(client, items: list[dict]):
    return client.call("/api/large/select", {"items": items})


def _poll_scan(client, job_id: str, poll: float = 0.1):
    """(final status, every status body) — tracks bytesRead vs bytesTotal."""
    bodies = []
    while True:
        _, body = client.call("/api/large/scan/status", {"jobId": job_id})
        bodies.append(body)
        if body.get("state") in {"done", "failed", "cancelled"}:
            return body, bodies
        time.sleep(poll)


WIDE_CODES = 60_000
WIDE_TRANSACTIONS = 70_000
WIDE_UNMATCHED = 500
COMPOSITE_ORDERS = 100
COMPOSITE_LINES = 3


def _wide_key_fixture(sources: Path) -> dict:
    """A 60,000-code catalogue and a 70,000-row transaction table.

    Both key columns exceed the 50,000 distinct-value switch, and the number of
    rows that reference a missing code is fixed by construction.
    """
    catalogue = [[f"MH{code:06d}", f"Hàng {code:06d}"] for code in range(1, WIDE_CODES + 1)]
    codes = {row[0] for row in catalogue}
    transactions = []
    for number in range(1, WIDE_TRANSACTIONS + 1):
        if number <= WIDE_TRANSACTIONS - WIDE_UNMATCHED:
            reference = f"MH{(number - 1) % WIDE_CODES + 1:06d}"
        else:
            reference = f"XH{number:06d}"
        transactions.append([f"GD{number:08d}", reference, str(number % 20 + 1)])
    _write_rows(sources / "k2g" / "danh_muc.csv", ["Ma_hang", "Ten_hang"], catalogue)
    _write_rows(sources / "k2g" / "giao_dich.csv", ["Ma_dong", "Ma_hang", "So_luong"], transactions)
    matched = sum(1 for row in transactions if row[1] in codes)
    return {"matched": matched, "total": len(transactions)}


def _composite_fixture(sources: Path) -> tuple[list[str], list[list[str]]]:
    """A small table whose only key is the two-column pair `Ma_don` + `Dong`."""
    header = ["Ma_don", "Dong", "Ma_khach", "So_luong"]
    rows = []
    for order in range(COMPOSITE_ORDERS):
        for line in range(COMPOSITE_LINES):
            index = order * COMPOSITE_LINES + line
            rows.append([f"DH{order:04d}", str(line + 1), f"KH{index % 7:03d}",
                         str(index % 5 + 1)])
    _write_rows(sources / "k2h" / "chi_tiet.csv", header, rows)
    return header, rows


def _three_decimals(matched: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return float((Decimal(matched) / Decimal(total)).quantize(Decimal("0.001"),
                                                              rounding=ROUND_HALF_UP))


def check_wide_keys(report, client, sources: Path) -> None:
    """K2(g): a relationship is measured on every row past the 50,000-value switch."""
    oracle = _wide_key_fixture(sources)
    job_id, _ = _start_scan(client, ["k2g/danh_muc.csv", "k2g/giao_dich.csv"])
    report.equal("K2.g.started", True, job_id is not None)
    if job_id is None:
        return
    final, result, _, _, _, error = _wait_scan(client, job_id)
    report.equal("K2.g.state", "done", final.get("state"))
    if result is None:
        report.equal("K2.g.error.code", "reported", (error.get("error") or {}).get("code"))
        return
    relationships = result["dataModel"]["relationships"]
    found = next((item for item in relationships
                  if item.get("fromColumns") == ["Ma_hang"]
                  and item.get("toColumns") == ["Ma_hang"]), {})
    report.equal("K2.g.rel.present", True, bool(found))
    report.equal("K2.g.rel.status", "measured", found.get("status"))
    report.equal("K2.g.rel.matched", oracle["matched"], found.get("matched"))
    report.equal("K2.g.rel.total", oracle["total"], found.get("total"))
    report.equal("K2.g.rel.matchRate", _three_decimals(oracle["matched"], oracle["total"]),
                 found.get("matchRate"))


def check_composite_grain(report, client, sources: Path) -> None:
    """K2(h): a two-column grain equals `find_grain` on the same rows."""
    header, rows = _composite_fixture(sources)
    path = sources / "k2h" / "chi_tiet.csv"
    reading = {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1}
    snapshot = _canonical_hash([{"tableName": "chi_tiet", "reading": reading,
                                 "sha256": file_hash(path)}])
    legacy_tables = [{"id": _tid("chi_tiet"), "name": "chi_tiet", "header": header, "rows": rows}]
    legacy_profile = build_data_profile(legacy_tables, snapshot_hash=snapshot)
    legacy = find_grain(legacy_tables[0], legacy_profile["tables"][0]["columns"])
    job_id, _ = _start_scan(client, ["k2h/chi_tiet.csv"])
    report.equal("K2.h.started", True, job_id is not None)
    if job_id is None:
        return
    final, result, _, _, _, error = _wait_scan(client, job_id)
    report.equal("K2.h.state", "done", final.get("state"))
    if result is None:
        report.equal("K2.h.error.code", "reported", (error.get("error") or {}).get("code"))
        return
    entry = next((table for table in result["dataModel"]["tables"]
                  if table.get("name") == "chi_tiet"), {})
    grain = entry.get("grain") or {}
    report.equal("K2.h.grain.keys", legacy["keys"], grain.get("keys"))
    report.equal("K2.h.grain.confidence", legacy["confidence"], grain.get("confidence"))
    report.equal("K2.h.grain.reason", legacy["reason"], grain.get("reason"))


def check_scan(report, client, sources: Path, expected: dict) -> None:
    names = list(expected["files"])
    headers = {name: _read_table(sources / name)[0] for name in names}

    # K2(a): field-for-field equality with the existing measurement on 20k rows.
    slice_dir = sources / "k2a"
    slice_dir.mkdir()
    header, rows = _read_table(sources / "ban_hang.csv")
    with (slice_dir / "ban_hang.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows[:20000])
    slice_path = slice_dir / "ban_hang.csv"
    job_id, _ = _start_scan(client, ["k2a/ban_hang.csv"])
    report.equal("K2.a.started", True, job_id is not None)
    if job_id is not None:
        _, slice_result, _, _, _, _ = _wait_scan(client, job_id)
        report.equal("K2.a.result", True, slice_result is not None)
        if slice_result is not None:
            reading = {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1}
            snapshot = _canonical_hash([{"tableName": "ban_hang", "reading": reading,
                                         "sha256": file_hash(slice_path)}])
            report.equal("K2.a.sourceSetHash", snapshot, slice_result.get("sourceSetHash"))
            legacy_tables = [{"id": _tid("ban_hang"), "name": "ban_hang",
                              "header": header, "rows": rows[:20000]}]
            legacy_profile = build_data_profile(legacy_tables, snapshot_hash=snapshot)
            legacy_model = build_data_model(legacy_tables, legacy_profile, snapshot_hash=snapshot)
            report.equal("K2.a.scope", "full", slice_result["dataProfile"].get("scope"))
            _compare_fields(report, "K2.a.dataProfile", legacy_profile,
                            slice_result.get("dataProfile"))
            _compare_fields(report, "K2.a.dataModel", legacy_model,
                            slice_result.get("dataModel"))

    # K2(b): full fixture measurements.
    job_id, _ = _start_scan(client, names)
    report.equal("K2.b.started", True, job_id is not None)
    if job_id is None:
        return
    final_status, result, b_durations, b_rows, b_states, error = _wait_scan(client, job_id)
    report.equal("K2.b.state", "done", final_status.get("state"))
    report.equal("K2.b.result", True, result is not None)
    if result is None:
        report.equal("K2.b.error.code", "reported", (error.get("error") or {}).get("code"))
        return
    profile = result["dataProfile"]
    model = result["dataModel"]
    ban_hang = next((table for table in profile["tables"] if table["name"] == "ban_hang"), {})
    columns = {column["name"]: column for column in ban_hang.get("columns", [])}
    report.equal("K2.b.ban_hang.rows", expected["tables"]["ban_hang"]["rows"],
                 ban_hang.get("rowCount"))
    report.equal("K2.b.Ma_giao_dich.distinct",
                 expected["tables"]["ban_hang"]["distinct"]["Ma_giao_dich"],
                 columns.get("Ma_giao_dich", {}).get("distinct"))
    report.equal("K2.b.Ma_khach.empty", expected["tables"]["ban_hang"]["blank"]["Ma_khach"],
                 columns.get("Ma_khach", {}).get("empty"))
    report.equal("K2.b.Kenh_ban.distinct",
                 expected["tables"]["ban_hang"]["distinct"]["Kenh_ban"],
                 columns.get("Kenh_ban", {}).get("distinct"))
    duplicate = next((entry for entry in result["duplicateKeys"]
                      if entry.get("table") == "ban_hang"), {})
    report.equal("K2.b.duplicate.columns", ["Ma_giao_dich"], duplicate.get("columns"))
    report.equal("K2.b.duplicate.identical",
                 expected["tables"]["ban_hang"]["duplicateKeys"]["identicalRows"],
                 duplicate.get("identicalRows"))
    report.equal("K2.b.duplicate.conflicting",
                 expected["tables"]["ban_hang"]["duplicateKeys"]["conflictingRows"],
                 duplicate.get("conflictingRows"))
    formats = expected["tables"]["ban_hang"]["dateFormats"]
    mixed = next((finding for finding in profile["findings"]
                  if finding["code"] == "DQ_MIXED_TYPE" and finding["tableName"] == "ban_hang"
                  and finding["column"] == "Ngay"), {})
    evidence = mixed.get("dateEvidence") or {}
    shape = next((item for item in evidence.get("shapes", [])
                  if item.get("separator") == "-"), {})
    report.equal("K2.b.Ngay.us_dates", formats.get("MM-DD-YYYY"), mixed.get("count"))
    report.equal("K2.b.Ngay.iso_dates", formats.get("YYYY-MM-DD"), evidence.get("iso"))
    report.equal("K2.b.Ngay.month_first", formats.get("MM-DD-YYYY"), shape.get("monthFirst"))
    relationships = model["relationships"]

    def relation(from_columns, to_columns):
        return next((item for item in relationships
                     if item["fromColumns"] == from_columns
                     and item["toColumns"] == to_columns), {})

    for key in ("Ma_khach", "SKU"):
        found = relation([key], [key])
        report.equal(f"K2.b.rel.{key}.matched", expected["relationships"][key]["matched"],
                     found.get("matched"))
        report.equal(f"K2.b.rel.{key}.total", expected["relationships"][key]["total"],
                     found.get("total"))
    source_set = sorted(({"tableName": Path(name).stem,
                          "reading": expected["files"][name]["reading"],
                          "sha256": expected["files"][name]["sha256"]} for name in names),
                        key=lambda entry: entry["tableName"])
    report.equal("K2.b.sourceSetHash", _canonical_hash(source_set), result.get("sourceSetHash"))
    forbidden = _forbidden_values(sources)
    _value_free(report, "K2.b.status.value_free",
                json.dumps(final_status, ensure_ascii=False), forbidden)

    # K2(c): the sample plan recomputed independently from the contract rules.
    expected_plan = _expected_sample_plan(sources, expected, headers)
    plan = result["samplePlan"]
    report.equal("K2.c.budgetBytes", expected_plan["budgetBytes"], plan.get("budgetBytes"))
    report.equal("K2.c.key", expected_plan["key"], plan.get("key"))
    report.equal("K2.c.threshold", expected_plan["threshold"], plan.get("threshold"))
    report.equal("K2.c.lowered", expected_plan["lowered"], plan.get("lowered"))
    actual_tables = {entry.get("table"): entry for entry in plan.get("tables", [])}
    for table, entry in expected_plan["tables"].items():
        found = actual_tables.get(table, {})
        for field in ("mode", "rows", "totalRows", "keysKept", "keysTotal",
                      "by", "column"):
            if field in entry:
                # The plan must emit by/column explicitly (null for full
                # tables); a missing key is not the same as a null value.
                actual = found[field] if field in found else "__ABSENT__"
                report.equal(f"K2.c.{table}.{field}", entry[field], actual)

    # K2(d): a second run differs only by scanId and its own measurements.
    job_id, _ = _start_scan(client, names)
    report.equal("K2.d.started", True, job_id is not None)
    if job_id is not None:
        _, second, _, _, _, _ = _wait_scan(client, job_id)
        report.equal("K2.d.result", True, second is not None)
        if second is not None:
            report.equal("K2.d.scanId_different", True, result["scanId"] != second["scanId"])
            for label, value in (("first", result), ("second", second)):
                measurements = value.get("passA") or {}
                elapsed = measurements.get("elapsedSeconds")
                peak = measurements.get("peakMemoryBytes")
                report.equal(f"K2.d.{label}.elapsed_positive", True,
                             isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool)
                             and math.isfinite(elapsed) and elapsed > 0)
                report.equal(f"K2.d.{label}.peak_positive", True,
                             type(peak) is int and peak > 0)
            differences: list[str] = []
            _collect_diff(result, second, "result",
                          {"result.scanId", "result.passA.elapsedSeconds",
                           "result.passA.peakMemoryBytes"}, differences)
            if differences:
                for path in differences:
                    report.field(f"K2.d.varying.{path}", False)
            else:
                report.field("K2.d.other_fields_equal", True)

    # K2(e): cancel after 10,000 rows, deny the partial result, restart.
    job_id, _ = _start_scan(client, names)
    report.equal("K2.e.started", True, job_id is not None)
    if job_id is not None:
        cancelled = False
        e_durations: list[float] = []
        e_rows: list[int] = []
        while True:
            started = time.perf_counter()
            status, body = client.call("/api/large/scan/status", {"jobId": job_id})
            e_durations.append(time.perf_counter() - started)
            e_rows.append(body.get("rowsRead", 0))
            if body.get("state") == "running" and body.get("rowsRead", 0) > 10000:
                status, cancel = client.call("/api/large/scan/cancel", {"jobId": job_id})
                report.equal("K2.e.cancel.state", "cancelled", cancel.get("state"))
                cancelled = True
                break
            if body.get("state") in {"done", "failed", "cancelled"}:
                break
            time.sleep(0.1)
        report.equal("K2.e.cancelled_after_10000", True, cancelled)
        if cancelled:
            status, denied = client.call("/api/large/scan/result", {"jobId": job_id})
            report.equal("K2.e.result.code", "LD_JOB_NOT_DONE",
                         (denied.get("error") or {}).get("code"))
            _value_free(report, "K2.e.error.value_free",
                        json.dumps(denied, ensure_ascii=False), forbidden)
            restarted = None
            for _ in range(50):
                restarted, _ = _start_scan(client, names)
                if restarted is not None:
                    break
                time.sleep(0.1)
            report.equal("K2.e.restart.started", True, restarted is not None)
            if restarted is not None:
                restarted_status, restarted_result, _, _, _, _ = _wait_scan(client, restarted)
                report.equal("K2.e.restart.state", "done", restarted_status.get("state"))
                report.equal("K2.e.restart.result", True, restarted_result is not None)

    # K2(f): status latency and monotonic progress during the reads above.
    report.equal("K2.f.status.under_1s", True, bool(b_durations) and max(b_durations) < 1.0)
    report.equal("K2.f.status.rows_read_non_decreasing", True,
                 all(later >= earlier for earlier, later in zip(b_rows, b_rows[1:])))
    report.equal("K2.f.status.running_observed", True, "running" in b_states)

    # K2(g) and K2(h): wide keys and composite grain on their own fixtures.
    check_wide_keys(report, client, sources)
    check_composite_grain(report, client, sources)
    check_multi_sheet_scan(report, client, sources)
    check_sample_modes(report, client, sources)


def check_multi_sheet_scan(report, client, sources):
    """K2.sheet.*: pass A over a multi-sheet workbook incl. a broken sheet."""
    book = [
        ("S_mot", [["Ma", "Ten", "Khu_vuc"]]
         + [[f"M{i:03d}", f"ten {i}", "A"] for i in range(1, 121)]),
        ("S_hai", [["So", "Mo_ta"]]
         + [[f"S{i:03d}", f"mo ta {i}"] for i in range(1, 81)]),
        ("S_ba", [["Cot_1"]] + [[f"C{i:03d}"] for i in range(1, 41)]),
    ]
    path = sources / "k015b" / "bo_ba.xlsx"
    # `Trong` has no cell (not populated); `Ghi_chu` has one cell at row 3
    # but an empty first row, so it cannot be read as a table.
    _write_xlsx_multi(path, [*book, ("Trong", []),
                           ("Ghi_chu", [[], [], ["chi la ghi chu"]])])
    digest = file_hash(path)
    good = [name for name, _rows in book]
    relative = "k015b/bo_ba.xlsx"

    def scan_items(items):
        status, selection = _select_items(client, items)
        if status != 200:
            return selection, {}, [], {}
        status, started = client.call("/api/large/scan/start",
                                      {"selectionId": selection.get("selectionId")})
        job_id = started.get("jobId") if status == 200 else None
        if not job_id:
            return selection, {}, [], started
        final, bodies = _poll_scan(client, job_id)
        status, result = client.call("/api/large/scan/result", {"jobId": job_id})
        return selection, final, bodies, result

    # Pass A over the three populated data sheets.
    _, final, bodies, result = scan_items(
        [{"relativePath": relative, "sheets": good}])
    report.equal("K2.sheet.scan.state", "done", final.get("state"))
    report.equal("K2.sheet.scan.fileCount", len(good), final.get("fileCount"))
    with_total = [b for b in bodies if b.get("bytesTotal") is not None]
    report.field("K2.sheet.scan.bytes_progress", bool(with_total) and all(
        (b.get("bytesRead") or 0) <= b["bytesTotal"] for b in with_total))
    tables = {t.get("name"): t for t in (result.get("dataProfile") or {})
              .get("tables") or []} if isinstance(result, dict) else {}
    report.equal("K2.sheet.tables", sorted(good), sorted(tables))
    for name, rows in book:
        table = tables.get(name, {})
        report.equal(f"K2.sheet.{name}.rows", len(rows) - 1,
                     table.get("rowCount"))
        report.equal(f"K2.sheet.{name}.columns", rows[0],
                     [c.get("name") for c in table.get("columns") or []])

    # Every populated sheet (incl. the broken note sheet) is read without
    # `sheets`: pass A stops and names file and sheet.
    selection, final, _bodies, _result = scan_items([{"relativePath": relative}])
    report.equal("K2.sheet.all.entries", 4,
                 len(selection.get("files") or []))
    report.equal("K2.sheet.note.state", "failed", final.get("state"))
    error = final.get("error") or {}
    report.equal("K2.sheet.note.code", "LD_SOURCE_UNREADABLE", error.get("code"))
    report.equal("K2.sheet.note.file", "bo_ba.xlsx · Ghi_chu",
                 error.get("fileName"))

    # Selecting only the good sheets reads fine again.
    _, final, _bodies, _result = scan_items(
        [{"relativePath": relative, "sheets": good}])
    report.equal("K2.sheet.reselect.state", "done", final.get("state"))
    report.equal("K2.sheet.source_intact", digest, file_hash(path))


def _grow_rows(make_row, target: int):
    """Rows from make_row(1-based index) until their JSON weight passes target."""
    rows, weight, index = [], 0, 0
    while weight <= target:
        index += 1
        row = make_row(index)
        if row is None:
            continue
        rows.append(row)
        weight += _json_row_weight(row)
    return rows


def _sample_mode_fixtures(sources: Path):
    """Self-made CSV sets for the non-shared-key sampling checks (K2/K4)."""
    pad = "x" * 96
    # "one keyed table": one CSV above the full limit with a unique code column.
    header_a = ["Ma_don", "Mo_ta", "Khu_vuc", "Ghi_chu"]
    rows_a = _grow_rows(
        lambda i: [f"MD{i:06d}", f"don hang {i}", f"KV{i % 7}", pad],
        SAMPLE_FULL_LIMIT + 65536)
    _write_rows(sources / "k015c" / "don_hang.csv", header_a, rows_a)

    # "no key": one CSV above the full limit, every column repeats.
    header_b = ["Loai", "Khu", "So", "Mo"]
    rows_b = _grow_rows(
        lambda i: [f"L{i % 5}", f"K{i % 13}", str(i % 97), pad],
        SAMPLE_FULL_LIMIT + 65536)
    _write_rows(sources / "k015c" / "nhat_ky.csv", header_b, rows_b)

    # "two skewed tables": every own key of bang_a sits at u >= 1/2, so at the
    # shared level below 1/2 the table keeps zero rows and the floor rule
    # keeps its first data row.
    half = SHIFT // 2
    rows_ca = _grow_rows(
        lambda i: [key, pad]
        if _sample_key(key := f"KA{i:06d}") >= half else None,
        SAMPLE_FULL_LIMIT * 2 + 131072)
    rows_cb = _grow_rows(
        lambda i: [f"KB{i:06d}", pad],
        SAMPLE_FULL_LIMIT * 2 + 131072)
    _write_rows(sources / "k015d" / "bang_a.csv", ["Ma", "Du_lieu"], rows_ca)
    _write_rows(sources / "k015d" / "bang_b.csv", ["Ma_b", "Du_lieu"], rows_cb)

    # "one keyed table, heavy" / "no key, heavy": total weight above the
    # 2 MiB budget, so the shared level must be fractional (A15-1).
    header_a2 = ["Ma_don", "Mo_ta", "Khu_vuc", "Ghi_chu"]
    rows_a2 = _grow_rows(
        lambda i: [f"MX{i:06d}", f"don hang nang {i}", f"KV{i % 7}", pad],
        SAMPLE_BUDGET + 65536)
    _write_rows(sources / "k015e" / "don_hang_nang.csv", header_a2, rows_a2)
    header_b2 = ["Loai", "Khu", "So", "Mo"]
    rows_b2 = _grow_rows(
        lambda i: [f"L{i % 5}", f"K{i % 13}", str(i % 97), pad],
        SAMPLE_BUDGET + 65536)
    _write_rows(sources / "k015e" / "nhat_ky_nang.csv", header_b2, rows_b2)

    # "first row decides" (A15-2): every own key of bang_c sits at u >= 1/2,
    # so the table keeps zero rows at 1/2 and below, and its first data row
    # (~1.2 MiB spread over 129 cells under the 10,000-char cell cap)
    # is heavy enough that counting it drops the shared level one rung.
    keys_c2, index = [], 0
    while len(keys_c2) < 60:
        index += 1
        key = f"KC{index:06d}"
        if _sample_key(key) >= half:
            keys_c2.append(key)
    header_c2 = ["Ma_c"] + [f"F{j:02d}" for j in range(1, 130)]
    rows_c2 = [[keys_c2[0]] + ["y" * 9_500] * 129]
    rows_c2 += [[key, pad] + [""] * 128 for key in keys_c2[1:]]
    _write_rows(sources / "k015f" / "bang_c.csv", header_c2, rows_c2)
    rows_d2 = _grow_rows(
        lambda i: [f"KD{i:06d}", pad],
        SAMPLE_BUDGET + SAMPLE_FULL_LIMIT + 65536)
    _write_rows(sources / "k015f" / "bang_d.csv", ["Ma_d", "Du_lieu"], rows_d2)
    return rows_a, rows_b, rows_ca, rows_cb, rows_a2, rows_b2, rows_c2, rows_d2


def check_sample_modes(report, client, sources):
    """K2.sample.*: ownKey / rowNumber plans when no shared key exists."""
    (rows_a, rows_b, rows_ca, rows_cb,
     rows_a2, rows_b2, rows_c2, rows_d2) = _sample_mode_fixtures(sources)

    def scan_items(items):
        status, selection = _select_items(client, items)
        if status != 200:
            return selection, {}, []
        status, started = client.call("/api/large/scan/start",
                                      {"selectionId": selection.get("selectionId")})
        job_id = started.get("jobId") if status == 200 else None
        if not job_id:
            return selection, {}, []
        final, bodies = _poll_scan(client, job_id)
        status, result = client.call("/api/large/scan/result", {"jobId": job_id})
        return selection, final, bodies, result

    def plan_entry(result, table):
        plan = (result or {}).get("samplePlan") or {}
        entries = {entry.get("table"): entry for entry in plan.get("tables") or []}
        return plan, entries.get(table) or {}

    # Set "one keyed table" -> by "ownKey".
    levels_a, keys_a = _mode_levels(rows_a, 0)
    level_a = _shared_level([levels_a], 0, [_json_row_weight(rows_a[0])])
    numerator, denominator = SAMPLE_LEVELS[level_a]
    kept_a = sum(1 for u_value in keys_a.values()
                 if u_value * denominator < numerator * SHIFT)
    _, final_a, _bodies, result_a = scan_items(
        [{"relativePath": "k015c/don_hang.csv"}])
    report.equal("K2.sample.ownkey.state", "done", final_a.get("state"))
    plan_a, entry_a = plan_entry(result_a, "don_hang")
    report.equal("K2.sample.ownkey.key", None, plan_a.get("key"))
    report.equal("K2.sample.ownkey.by", "ownKey", entry_a.get("by"))
    report.equal("K2.sample.ownkey.column", "Ma_don", entry_a.get("column"))
    report.equal("K2.sample.ownkey.threshold", _level_text(level_a),
                 plan_a.get("threshold"))
    report.equal("K2.sample.ownkey.rows", levels_a[level_a][1], entry_a.get("rows"))
    report.field("K2.sample.ownkey.rows_positive", bool(entry_a.get("rows")))
    report.equal("K2.sample.ownkey.totalRows", len(rows_a), entry_a.get("totalRows"))
    report.equal("K2.sample.ownkey.keysKept", kept_a, entry_a.get("keysKept"))
    report.equal("K2.sample.ownkey.keysTotal", len(keys_a), entry_a.get("keysTotal"))
    report.field("K2.sample.ownkey.weight_budget",
                 levels_a[level_a][0] <= (plan_a.get("budgetBytes") or -1))

    # Resampling the keyed set by its own key: whole-file measurements stay
    # identical (LD-R18) and the plan switches to a shared key.
    status, started = client.call("/api/large/sample/resample",
                                  {"scanId": (result_a or {}).get("scanId"),
                                   "key": "Ma_don"})
    report.equal("K2.sample.resample.status", 200, status)
    job_id = started.get("jobId") if status == 200 else None
    report.equal("K2.sample.resample.started", True, isinstance(job_id, str))
    if isinstance(job_id, str):
        final_r, _bodies = _poll_scan(client, job_id)
        report.equal("K2.sample.resample.state", "done", final_r.get("state"))
        status, result_r = client.call("/api/large/scan/result", {"jobId": job_id})
        result_r = result_r if status == 200 else {}
        report.equal("K2.sample.resample.profile",
                     (result_a or {}).get("dataProfile"),
                     (result_r or {}).get("dataProfile"))
        report.equal("K2.sample.resample.model",
                     (result_a or {}).get("dataModel"),
                     (result_r or {}).get("dataModel"))
        report.equal("K2.sample.resample.duplicates",
                     (result_a or {}).get("duplicateKeys"),
                     (result_r or {}).get("duplicateKeys"))
        plan_r, entry_r = plan_entry(result_r, "don_hang")
        report.equal("K2.sample.resample.key", "Ma_don", plan_r.get("key"))
        report.equal("K2.sample.resample.by", "sharedKey", entry_r.get("by"))
        report.equal("K2.sample.resample.column", "Ma_don", entry_r.get("column"))

    # Set "no key" -> by "rowNumber".
    levels_b, _keys_b = _mode_levels(rows_b, None)
    level_b = _shared_level([levels_b], 0, [_json_row_weight(rows_b[0])])
    _, final_b, _bodies, result_b = scan_items(
        [{"relativePath": "k015c/nhat_ky.csv"}])
    report.equal("K2.sample.rownum.state", "done", final_b.get("state"))
    plan_b, entry_b = plan_entry(result_b, "nhat_ky")
    report.equal("K2.sample.rownum.key", None, plan_b.get("key"))
    report.equal("K2.sample.rownum.by", "rowNumber", entry_b.get("by"))
    report.equal("K2.sample.rownum.column", None, entry_b.get("column"))
    report.equal("K2.sample.rownum.threshold", _level_text(level_b),
                 plan_b.get("threshold"))
    report.equal("K2.sample.rownum.rows", levels_b[level_b][1], entry_b.get("rows"))
    report.field("K2.sample.rownum.rows_positive", bool(entry_b.get("rows")))
    report.equal("K2.sample.rownum.keysKept", 0, entry_b.get("keysKept"))
    report.equal("K2.sample.rownum.keysTotal", 0, entry_b.get("keysTotal"))

    # Set "two skewed tables": the shared level below 1/2 empties bang_a.
    levels_ca, _keys_ca = _mode_levels(rows_ca, 0)
    levels_cb, keys_cb = _mode_levels(rows_cb, 0)
    level_c = _shared_level([levels_ca, levels_cb], 0,
                           [_json_row_weight(rows_ca[0]),
                            _json_row_weight(rows_cb[0])])
    numerator, denominator = SAMPLE_LEVELS[level_c]
    kept_cb = sum(1 for u_value in keys_cb.values()
                  if u_value * denominator < numerator * SHIFT)
    _, final_c, _bodies, result_c = scan_items(
        [{"relativePath": "k015d/bang_a.csv"},
         {"relativePath": "k015d/bang_b.csv"}])
    report.equal("K2.sample.skew.state", "done", final_c.get("state"))
    plan_c, entry_ca = plan_entry(result_c, "bang_a")
    _plan_c2, entry_cb = plan_entry(result_c, "bang_b")
    report.equal("K2.sample.skew.level", _level_text(level_c), plan_c.get("threshold"))
    report.equal("K2.sample.skew.a.level_rows", 0, levels_ca[level_c][1])
    report.equal("K2.sample.skew.a.by", "ownKey", entry_ca.get("by"))
    report.equal("K2.sample.skew.a.column", "Ma", entry_ca.get("column"))
    report.equal("K2.sample.skew.a.rows", 1, entry_ca.get("rows"))
    report.equal("K2.sample.skew.a.keysKept", 0, entry_ca.get("keysKept"))
    report.equal("K2.sample.skew.b.by", "ownKey", entry_cb.get("by"))
    report.equal("K2.sample.skew.b.column", "Ma_b", entry_cb.get("column"))
    report.equal("K2.sample.skew.b.rows", levels_cb[level_c][1], entry_cb.get("rows"))
    report.equal("K2.sample.skew.b.keysKept", kept_cb, entry_cb.get("keysKept"))
    # A15-2: at the chosen level bang_a keeps zero rows, so its forced first
    # row must still fit the reported budget.
    budget_c = plan_c.get("budgetBytes")
    report.field("K2.sample.skew.budget_forced",
                 isinstance(budget_c, int)
                 and levels_ca[level_c][0] + levels_cb[level_c][0]
                 + _json_row_weight(rows_ca[0]) <= budget_c)

    # A15-1: sets whose total weight passes the 2 MiB budget must pick a
    # fractional shared level, and the next larger rung must overflow.
    levels_a2, keys_a2 = _mode_levels(rows_a2, 0)
    level_a2 = _shared_level([levels_a2], 0, [_json_row_weight(rows_a2[0])])
    numerator, denominator = SAMPLE_LEVELS[level_a2]
    kept_a2 = sum(1 for u_value in keys_a2.values()
                  if u_value * denominator < numerator * SHIFT)
    _, final_a2, _bodies, result_a2 = scan_items(
        [{"relativePath": "k015e/don_hang_nang.csv"}])
    report.equal("K2.sample.ownkey2.state", "done", final_a2.get("state"))
    plan_a2, entry_a2 = plan_entry(result_a2, "don_hang_nang")
    report.equal("K2.sample.ownkey2.key", None, plan_a2.get("key"))
    report.equal("K2.sample.ownkey2.by", "ownKey", entry_a2.get("by"))
    report.equal("K2.sample.ownkey2.column", "Ma_don", entry_a2.get("column"))
    report.field("K2.sample.ownkey2.fractional",
                 plan_a2.get("threshold") not in (None, "1"))
    report.equal("K2.sample.ownkey2.threshold", _level_text(level_a2),
                 plan_a2.get("threshold"))
    report.equal("K2.sample.ownkey2.rows", levels_a2[level_a2][1],
                 entry_a2.get("rows"))
    report.field("K2.sample.ownkey2.rows_less",
                 bool(entry_a2.get("rows"))
                 and entry_a2.get("rows") < len(rows_a2))
    report.equal("K2.sample.ownkey2.totalRows", len(rows_a2),
                 entry_a2.get("totalRows"))
    report.equal("K2.sample.ownkey2.keysKept", kept_a2,
                 entry_a2.get("keysKept"))
    report.equal("K2.sample.ownkey2.keysTotal", len(keys_a2),
                 entry_a2.get("keysTotal"))
    budget_a2 = plan_a2.get("budgetBytes")
    report.field("K2.sample.ownkey2.weight_budget",
                 isinstance(budget_a2, int)
                 and levels_a2[level_a2][0] <= budget_a2)
    report.field("K2.sample.ownkey2.level_max",
                 level_a2 > 0
                 and levels_a2[level_a2 - 1][0] > SAMPLE_BUDGET)

    levels_b2, _keys_b2 = _mode_levels(rows_b2, None)
    level_b2 = _shared_level([levels_b2], 0, [_json_row_weight(rows_b2[0])])
    _, final_b2, _bodies, result_b2 = scan_items(
        [{"relativePath": "k015e/nhat_ky_nang.csv"}])
    report.equal("K2.sample.rownum2.state", "done", final_b2.get("state"))
    plan_b2, entry_b2 = plan_entry(result_b2, "nhat_ky_nang")
    report.equal("K2.sample.rownum2.key", None, plan_b2.get("key"))
    report.equal("K2.sample.rownum2.by", "rowNumber", entry_b2.get("by"))
    report.equal("K2.sample.rownum2.column", None, entry_b2.get("column"))
    report.field("K2.sample.rownum2.fractional",
                 plan_b2.get("threshold") not in (None, "1"))
    report.equal("K2.sample.rownum2.threshold", _level_text(level_b2),
                 plan_b2.get("threshold"))
    report.equal("K2.sample.rownum2.rows", levels_b2[level_b2][1],
                 entry_b2.get("rows"))
    report.field("K2.sample.rownum2.rows_less",
                 bool(entry_b2.get("rows"))
                 and entry_b2.get("rows") < len(rows_b2))
    report.equal("K2.sample.rownum2.totalRows", len(rows_b2),
                 entry_b2.get("totalRows"))
    report.equal("K2.sample.rownum2.keysKept", 0, entry_b2.get("keysKept"))
    report.equal("K2.sample.rownum2.keysTotal", 0, entry_b2.get("keysTotal"))
    budget_b2 = plan_b2.get("budgetBytes")
    report.field("K2.sample.rownum2.weight_budget",
                 isinstance(budget_b2, int)
                 and levels_b2[level_b2][0] <= budget_b2)
    report.field("K2.sample.rownum2.level_max",
                 level_b2 > 0
                 and levels_b2[level_b2 - 1][0] > SAMPLE_BUDGET)

    # A15-2: the forced first row counts in the shared-level budget, so this
    # set picks one rung lower than a plan that ignores it would.
    levels_c2, _keys_c2 = _mode_levels(rows_c2, 0)
    levels_d2, keys_d2 = _mode_levels(rows_d2, 0)
    first_c2 = _json_row_weight(rows_c2[0])
    first_d2 = _json_row_weight(rows_d2[0])
    level_without = _shared_level([levels_c2, levels_d2], 0)
    level_with = _shared_level([levels_c2, levels_d2], 0,
                               [first_c2, first_d2])
    report.field("K2.sample.skew2.differs", level_with != level_without)
    _, final_e, _bodies, result_e = scan_items(
        [{"relativePath": "k015f/bang_c.csv"},
         {"relativePath": "k015f/bang_d.csv"}])
    report.equal("K2.sample.skew2.state", "done", final_e.get("state"))
    plan_e, entry_ec = plan_entry(result_e, "bang_c")
    _plan_e2, entry_ed = plan_entry(result_e, "bang_d")
    report.equal("K2.sample.skew2.level", _level_text(level_with),
                 plan_e.get("threshold"))
    boundary_e = _threshold_boundary(plan_e.get("threshold"))
    level_e = (SAMPLE_LEVELS.index(next(
        pair for pair in SAMPLE_LEVELS
        if -(-pair[0] * SHIFT // pair[1]) == boundary_e))
        if boundary_e is not None else 0)
    total_at_plan = (levels_c2[level_e][0] + levels_d2[level_e][0]
                     + (first_c2 if levels_c2[level_e][1] == 0 else 0)
                     + (first_d2 if levels_d2[level_e][1] == 0 else 0))
    budget_e = plan_e.get("budgetBytes")
    report.field("K2.sample.skew2.budget",
                 isinstance(budget_e, int) and total_at_plan <= budget_e)
    report.field("K2.sample.skew2.budget_over",
                 level_with > 0 and levels_c2[level_with - 1][0]
                 + levels_d2[level_with - 1][0]
                 + (first_c2 if levels_c2[level_with - 1][1] == 0 else 0)
                 + (first_d2 if levels_d2[level_with - 1][1] == 0 else 0)
                 > SAMPLE_BUDGET)
    report.equal("K2.sample.skew2.c.by", "ownKey", entry_ec.get("by"))
    report.equal("K2.sample.skew2.c.column", "Ma_c", entry_ec.get("column"))
    report.equal("K2.sample.skew2.c.rows", 1, entry_ec.get("rows"))
    report.equal("K2.sample.skew2.c.keysKept", 0, entry_ec.get("keysKept"))
    numerator, denominator = SAMPLE_LEVELS[level_with]
    kept_d2 = sum(1 for u_value in keys_d2.values()
                  if u_value * denominator < numerator * SHIFT)
    report.equal("K2.sample.skew2.d.by", "ownKey", entry_ed.get("by"))
    report.equal("K2.sample.skew2.d.column", "Ma_d", entry_ed.get("column"))
    report.equal("K2.sample.skew2.d.rows", levels_d2[level_with][1],
                 entry_ed.get("rows"))
    report.equal("K2.sample.skew2.d.keysKept", kept_d2,
                 entry_ed.get("keysKept"))


def check_duplicate_decision(report, client, sources: Path, expected: dict) -> None:
    """K3: the key-duplicate decision changes only the reported row count."""
    job_id, _ = _start_scan(client, list(expected["files"]))
    report.equal("K3.started", True, job_id is not None)
    if job_id is None:
        return
    final, result, _, _, _, error = _wait_scan(client, job_id)
    report.equal("K3.state", "done", final.get("state"))
    if result is None:
        report.equal("K3.error.code", "reported", (error.get("error") or {}).get("code"))
        return
    table = next((entry for entry in result["dataModel"]["tables"]
                  if entry.get("name") == "ban_hang"), {})
    duplicate = next((entry for entry in result["duplicateKeys"]
                      if entry.get("table") == "ban_hang"), {})
    rows = expected["tables"]["ban_hang"]["rows"]
    identical = expected["tables"]["ban_hang"]["duplicateKeys"]["identicalRows"]
    conflicting = expected["tables"]["ban_hang"]["duplicateKeys"]["conflictingRows"]
    report.equal("K3.before.rows", rows, table.get("rowCount"))
    report.equal("K3.before.identical", identical, duplicate.get("identicalRows"))
    report.equal("K3.before.conflicting", conflicting, duplicate.get("conflictingRows"))
    decision = {"scanId": result.get("scanId"), "tableId": table.get("tableId"),
                "choice": "drop_identical"}
    status, dropped = client.call("/api/large/duplicate-decision", decision)
    report.equal("K3.drop_identical.status", 200, status)
    report.equal("K3.drop_identical.rowsAfter", rows - identical, dropped.get("rowsAfter"))
    report.equal("K3.drop_identical.only_counts", True, set(dropped) == {"rowsAfter"})
    status, again = client.call("/api/large/scan/result", {"jobId": job_id})
    report.equal("K3.after.result_unchanged", True, status == 200 and again == result)
    status, kept = client.call("/api/large/duplicate-decision", {**decision, "choice": "keep_all"})
    report.equal("K3.keep_all.rowsAfter", rows, kept.get("rowsAfter"))
    status, refused = client.call("/api/large/duplicate-decision", {**decision, "choice": "drop_all"})
    report.equal("K3.invalid_choice", True, status >= 400
                 and (refused.get("error") or {}).get("code") == "INVALID_REQUEST")
    _value_free(report, "K3.invalid_choice.value_free",
                json.dumps(refused, ensure_ascii=False), _forbidden_values(sources))
    status, unknown = client.call("/api/large/duplicate-decision",
                                  {**decision, "scanId": "scan_unknown"})
    report.equal("K3.unknown_scan", "LD_JOB_UNKNOWN", (unknown.get("error") or {}).get("code"))


SAMPLE_PREFIX = "Mẫu · "
EXAMPLES_SHEET = "Mẫu · ví dụ lỗi"


def _threshold_boundary(label: object) -> int | None:
    for numerator, denominator in SAMPLE_LEVELS:
        text = "1" if denominator == 1 else f"{numerator}/{denominator}"
        if text == label:
            return -(-numerator * SHIFT // denominator)
    return None


def _expected_examples(result: dict, plan_tables: dict) -> list[tuple[str, str, int]]:
    """Up to three source row ordinals per sampled table and finding code."""
    stems = {entry.get("table") for entry in plan_tables.values() if entry.get("mode") == "sample"}
    wanted: dict[tuple[str, str], set[int]] = {}
    for finding in result.get("dataProfile", {}).get("findings", []):
        table = next((name for name in stems if _tid(name) == finding.get("tableId")), None)
        code = finding.get("code")
        if table is None or not isinstance(code, str):
            continue
        for sample in finding.get("examples") or []:
            row = sample.get("row") if isinstance(sample, dict) else None
            if type(row) is int and row >= 1:
                wanted.setdefault((table, code), set()).add(row)
    return sorted((table, code, row)
                  for (table, code), rows in wanted.items() for row in sorted(rows)[:3])


def _workbook_request(header: list[str], rows: list[list[str]], marker: object = None) -> dict:
    payload = {"header": header, "rows": rows, "totalRows": len(rows), "sampleOrdinals": [0]}
    if marker is not None:
        payload["sampleMarker"] = marker
    return {"kind": "workbook", "mode": "compute", "payload": payload}


def check_sample_write(report, client, sources: Path, expected: dict, manager, server) -> None:
    """K4: the sample write, sheet blocking and temporary-directory cleanup."""
    names = list(expected["files"])
    stems = {name: Path(name).stem for name in names}
    source_data = {stems[name]: _read_table(sources / name) for name in names}
    forbidden = _forbidden_values(sources)
    job_id, _ = _start_scan(client, names)
    report.equal("K4.started", True, job_id is not None)
    if job_id is None:
        return
    final, result, _, _, _, error = _wait_scan(client, job_id)
    report.equal("K4.state", "done", final.get("state"))
    if result is None:
        report.equal("K4.error.code", "reported", (error.get("error") or {}).get("code"))
        return
    pass_a = result.get("passA") or {}
    print(f"MEASURE passA.elapsedSeconds={pass_a.get('elapsedSeconds')} "
          f"passA.peakMemoryBytes={pass_a.get('peakMemoryBytes')}")
    plan = result.get("samplePlan") or {}
    key = plan.get("key")
    label = plan.get("threshold")
    boundary = _threshold_boundary(label)
    plan_tables = {entry.get("table"): entry for entry in plan.get("tables", [])}
    report.skip("K4.excel.sheet_label", "label row above the Table needs a live Excel host")
    report.skip("K4.excel.custom_property", "LocalDataCopilotSample property needs a live Excel host")
    report.skip("K4.excel.table_created", "Excel Table creation needs a live Excel host")
    before = {p.name for p in manager.root.iterdir()} if manager.root.is_dir() else set()
    # prepare takes ~9 s at small scale: a 10 s client margin is too thin.
    prep_client = LocalHTTP(server.server_address[1],
                            timeout=max(60, client.timeout))
    prep_client.token = client.token
    started = time.perf_counter()
    status, prepared = prep_client.call("/api/large/sample/prepare", {"scanId": result.get("scanId")})
    print(f"MEASURE prepare.elapsedSeconds={time.perf_counter()-started:.3f}")
    report.equal("K4.prepare.status", 200, status)
    _value_free(report, "K4.prepare.value_free", json.dumps(prepared, ensure_ascii=False), forbidden)
    packed = json.dumps(prepared)
    report.equal("K4.prepare.path_free", True,
                 str(manager.root) not in packed and str(sources) not in packed)
    if status != 200:
        return
    sample_id = prepared.get("sampleId")
    sheets = prepared.get("sheets") if isinstance(prepared.get("sheets"), list) else []
    examples = prepared.get("examples") if isinstance(prepared.get("examples"), dict) else {}
    items = prepared.get("importItems") if isinstance(prepared.get("importItems"), list) else []
    report.equal("K4.prepare.sampleId", True,
                 isinstance(sample_id, str) and sample_id.startswith("smp_"))
    report.equal("K4.prepare.sheets", len(plan_tables), len(sheets))
    report.equal("K4.examples.sheetName", EXAMPLES_SHEET, examples.get("sheetName"))
    report.equal("K4.examples.marker", {"property": "LocalDataCopilotSample",
                                        "value": f"v1:{sample_id}:examples"}, examples.get("marker"))
    report.equal("K4.importItems.items", len(sheets) + (1 if examples.get("rows") else 0), len(items))
    report.equal("K4.importItems.shape", True, all(
        isinstance(item, dict) and set(item) == {"relativePath", "fileName"}
        and all(isinstance(value, str) for value in item.values()) for item in items))
    after = {p.name for p in manager.root.iterdir()} if manager.root.is_dir() else set()
    new_dirs = sorted(name for name in after - before if (manager.root / name).is_dir())
    report.equal("K4.workspace.created", 1, len(new_dirs))
    workspace = manager.root / new_dirs[0] if len(new_dirs) == 1 else None

    def read_item(index):
        item = items[index] if index < len(items) and isinstance(items[index], dict) else {}
        if set(item) != {"relativePath", "fileName"}:
            return None, ([], [])
        target = manager.root / item["relativePath"] / item["fileName"]
        return target, _read_table(target) if target.is_file() else ([], [])

    total_weight = 0
    kept_rows: dict[str, set[tuple[str, ...]]] = {}
    kept_keys: dict[str, set[str]] = {}
    csv_rows: dict[str, list[list[str]]] = {}
    for index, sheet in enumerate(sheets):
        table = sheet.get("table")
        entry = plan_tables.get(table, {})
        mode = entry.get("mode")
        _, (header, rows) = read_item(index)
        csv_rows[table] = rows
        source_header, source_rows = source_data.get(table, ([], []))
        report.equal(f"K4.{table}.header", source_header, header)
        if mode == "sample":
            key_index = next((i for i, column in enumerate(source_header)
                              if _normalised(column) == _normalised(key)), None)
            expected_rows = sorted(
                tuple(row) for row in source_rows
                if key_index is not None and row[key_index] and _sample_key(row[key_index]) < boundary)
            kept_rows[table] = set(expected_rows)
            kept_keys[table] = {row[key_index] for row in source_rows
                                if key_index is not None and row[key_index]
                                and _sample_key(row[key_index]) < boundary}
            report.equal(f"K4.{table}.rows", True, sorted(map(tuple, rows)) == expected_rows)
            report.equal(f"K4.{table}.sheetName", SAMPLE_PREFIX + str(table), sheet.get("sheetName"))
            report.equal(f"K4.{table}.marker", {"property": "LocalDataCopilotSample",
                                                "value": f"v1:{sample_id}:{_tid(str(table))}"},
                         sheet.get("marker"))
            sheet_label = sheet.get("label")
            report.equal(f"K4.{table}.label", True,
                         isinstance(sheet_label, str) and str(key) in sheet_label
                         and str(label) in sheet_label)
        else:
            report.equal(f"K4.{table}.rows", True, sorted(map(tuple, rows)) == sorted(map(tuple, source_rows)))
            report.equal(f"K4.{table}.sheetName", table, sheet.get("sheetName"))
            report.equal(f"K4.{table}.marker", None, sheet.get("marker"))
            report.equal(f"K4.{table}.label", None, sheet.get("label"))
        report.equal(f"K4.{table}.mode", mode, sheet.get("mode"))
        report.equal(f"K4.{table}.rows_count", entry.get("rows"), sheet.get("rows"))
        report.equal(f"K4.{table}.totalRows", entry.get("totalRows"), sheet.get("totalRows"))
        report.equal(f"K4.{table}.contentHash",
                     _canonical_hash({"header": header, "rows": rows}), sheet.get("contentHash"))
        total_weight += 2 + len(json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        total_weight += sum(1 + len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
                            for row in rows)
    report.equal("K4.weight.budget", True, total_weight <= SAMPLE_BUDGET)
    if "ban_hang" in kept_keys and "khach_hang" in kept_keys:
        report.equal("K4.keys.covered", True, kept_keys["ban_hang"] <= kept_keys["khach_hang"])
    if "san_pham" in plan_tables and plan_tables["san_pham"].get("mode") == "full":
        report.equal("K4.san_pham.rows", expected["tables"]["san_pham"]["rows"],
                     len(csv_rows.get("san_pham", [])))

    expected_examples = _expected_examples(result, plan_tables)
    example_path, (example_header, example_rows) = read_item(len(sheets)) if items else (None, ([], []))
    report.equal("K4.examples.file", True,
                 bool(expected_examples) == (example_path is not None and example_path.is_file()))
    report.equal("K4.examples.rows", len(expected_examples), examples.get("rows"))
    parsed_examples = []
    for row in example_rows:
        try:
            parsed_examples.append((row[0], row[1], int(row[2]), json.loads(row[3])))
        except (IndexError, TypeError, ValueError):
            parsed_examples.append((None, None, None, None))
    matched = 0
    for table, code, ordinal in expected_examples:
        source_header, source_rows = source_data.get(table, ([], []))
        cells = source_rows[ordinal - 1] if 1 <= ordinal <= len(source_rows) else None
        matched += sum(1 for name, found_code, found_ordinal, found_cells in parsed_examples
                       if name == table and found_code == code and found_ordinal == ordinal
                       and found_cells == cells)
    report.equal("K4.examples.content", len(expected_examples), matched)
    leaked = sum(1 for name, _, _, cells in parsed_examples
                 if name in kept_rows and isinstance(cells, list) and tuple(cells) not in kept_rows[name]
                 and tuple(cells) in {tuple(row) for row in csv_rows.get(name, [])})
    report.equal("K4.examples.not_in_sample", 0, leaked)

    status, _ = client.call("/api/assistant/session", {"sourceMode": "workbook"})
    report.equal("K4.session.workbook", 200, status)
    sampled = next((sheet.get("table") for sheet in sheets if sheet.get("mode") == "sample"), None)
    if sampled is not None:
        header_t = source_data[sampled][0]
        rows_t = csv_rows[sampled]
        request = _workbook_request(header_t, rows_t)
        status, response = client.call("/api/assistant/ingest", {
            "requests": [_workbook_request(header_t, rows_t, marker="v1:" + str(sample_id))]})
        report.equal("K4.ingest.marked", "AF_SAMPLE_SOURCE",
                     (response.get("error") or {}).get("code"))
        report.equal("K4.ingest.marked.status", 409, status)
        status, response = client.call("/api/assistant/ingest", {"requests": [request]})
        report.equal("K4.ingest.hash", "AF_SAMPLE_SOURCE",
                     (response.get("error") or {}).get("code"))
        report.equal("K4.ingest.hash.status", 409, status)
        _value_free(report, "K4.ingest.value_free", json.dumps(response, ensure_ascii=False), forbidden)
    else:
        report.equal("K4.ingest.marked", "AF_SAMPLE_SOURCE", "no sampled sheet")
        report.equal("K4.ingest.hash", "AF_SAMPLE_SOURCE", "no sampled sheet")
    if "san_pham" in csv_rows:
        header_f, rows_f = source_data["san_pham"]
        status, response = client.call("/api/assistant/ingest",
                                       {"requests": [_workbook_request(header_f, rows_f)]})
        report.equal("K4.ingest.full_table", True,
                     status == 200 and response.get("errors") == [])

    # K4 server-side sample import (Quyết định D): the server runs the
    # existing inventory → review-import → packages route inside its marked
    # temporary workspace; no absolute path or workspace name may leave the
    # response.
    status, attached = client.call("/api/preparation/attach", {
        "schemaVersion": 1, "action": "attach",
        "claim": {"marker": None,
                  "semanticFingerprint": _canonical_hash({"check": "k4-sample-import"}),
                  "targetConfirmed": True, "expectedClaimVersion": 0,
                  "workbookName": "f012-flow-check", "locationHash": None}})
    report.equal("K4.import.attach", 200, status)
    preparation_id = attached.get("preparationId") if status == 200 else None
    claim_version = attached.get("claimVersion") if status == 200 else None

    def call_import(sample_key=None, existing_names=()):
        return client.call("/api/large/sample/import", {
            "sampleId": sample_key if sample_key is not None else sample_id,
            "preparationId": preparation_id,
            "expectedClaimVersion": claim_version,
            "existingNames": list(existing_names), "dateSystem": "1900"})

    final_sheets = sheets
    final_examples = examples
    if preparation_id is not None:
        started = time.perf_counter()
        status, imported = call_import()
        print(f"MEASURE import.elapsedSeconds={time.perf_counter()-started:.3f} "
              f"import.bytes={len(json.dumps(imported, ensure_ascii=False).encode('utf-8'))}")
        report.equal("K4.import.status", 200, status)
        transfer = imported.get("transfer") if isinstance(imported.get("transfer"), dict) else {}
        packages = transfer.get("packages") if isinstance(transfer.get("packages"), list) else []
        expected_targets = [(sheet.get("sheetName"), sheet.get("rows")) for sheet in sheets]
        if examples.get("rows"):
            expected_targets.append((examples.get("sheetName"), examples.get("rows")))
        report.equal("K4.import.packages", len(expected_targets), len(packages))
        for index, package in enumerate(packages):
            members = package.get("sheets") if isinstance(package.get("sheets"), list) else []
            target_name, target_rows = expected_targets[index] if index < len(expected_targets) else (None, None)
            report.equal(f"K4.import.package{index}.sheets", 1, len(members))
            if members:
                values = members[0].get("values") if isinstance(members[0].get("values"), list) else []
                report.equal(f"K4.import.package{index}.name", target_name, members[0].get("targetName"))
                report.equal(f"K4.import.package{index}.rows", target_rows, len(values) - 1)
        packed = json.dumps(imported, ensure_ascii=False)
        report.equal("K4.import.path_free", True,
                     str(manager.root) not in packed
                     and (workspace is None or workspace.name not in packed))
        response_sheets = imported.get("sheets") if isinstance(imported.get("sheets"), list) else []
        report.equal("K4.import.sheets", len(sheets), len(response_sheets))

        status, collided = call_import(existing_names=[SAMPLE_PREFIX + "ban_hang"])
        report.equal("K4.import.collision.status", 200, status)
        collided_names = {entry.get("table"): entry.get("sheetName")
                          for entry in (collided.get("sheets")
                                        if isinstance(collided.get("sheets"), list) else [])}
        report.equal("K4.import.collision.renamed", True,
                     "ban_hang" in collided_names
                     and collided_names["ban_hang"] != SAMPLE_PREFIX + "ban_hang")
        if collided.get("sheets"):
            final_sheets = collided["sheets"]
        if collided.get("examples"):
            final_examples = collided["examples"]

        status, missing = call_import(sample_key="smp_" + "0" * 32)
        report.equal("K4.import.unknown", "LD_JOB_UNKNOWN",
                     (missing.get("error") or {}).get("code"))

    confirm_sheets = [{"table": sheet.get("table"), "sheetName": sheet.get("sheetName"),
                       "rowsWritten": sheet.get("rows")} for sheet in final_sheets]
    if final_examples.get("rows"):
        confirm_sheets.append({"table": "examples", "sheetName": final_examples.get("sheetName"),
                               "rowsWritten": final_examples.get("rows")})
    status, confirmed = client.call("/api/large/sample/confirm",
                                    {"sampleId": sample_id, "sheets": confirm_sheets})
    report.equal("K4.confirm.status", 200, status)
    report.equal("K4.confirm.state", "written", confirmed.get("state"))
    status, retry = client.call("/api/large/sample/confirm",
                                {"sampleId": sample_id, "sheets": confirm_sheets})
    report.equal("K4.confirm.retry", (200, "written"), (status, retry.get("state")))
    status, changed = client.call("/api/large/sample/confirm",
                                  {"sampleId": sample_id, "sheets": confirm_sheets[:-1]})
    report.equal("K4.confirm.changed", "INVALID_REQUEST", (changed.get("error") or {}).get("code"))
    report.equal("K4.workspace.removed", True,
                 workspace is not None and not workspace.exists())
    if preparation_id is not None:
        status, again = call_import()
        report.equal("K4.import.after_confirm", "LD_JOB_UNKNOWN",
                     (again.get("error") or {}).get("code"))

    # T029 (L5): closing the session clears the session's large-flow state,
    # including a still-prepared sample's marked temporary directory.
    before_reprepare = {p.name for p in manager.root.iterdir()} if manager.root.is_dir() else set()
    status, _ = prep_client.call("/api/large/sample/prepare", {"scanId": result.get("scanId")})
    report.equal("K4.reprepare.status", 200, status)
    after_reprepare = {p.name for p in manager.root.iterdir()} if manager.root.is_dir() else set()
    opened = sorted(name for name in after_reprepare - before_reprepare
                    if (manager.root / name).is_dir())
    stale_workspace = manager.root / opened[0] if len(opened) == 1 else None
    report.equal("K4.reprepare.workspace", 1, len(opened))
    check_sample_modes_write(report, client, sources, manager, prep_client)
    check_narrow_sample(report, prep_client, sources)
    status, _ = client.call("/api/session/close", {})
    report.equal("K4.session.close", 200, status)
    report.equal("K4.close.workspace_removed", True,
                 stale_workspace is not None and not stale_workspace.exists())
    app = server.app
    leftover = sum(len(getattr(app, name) or {}) for name in
                   ("_large_scans", "_large_duplicate_decisions",
                    "_large_scan_inputs", "_large_samples"))
    leftover += 1 if getattr(app, "_large_selection", None) is not None else 0
    report.equal("K4.close.state", 0, leftover)


def check_narrow_sample(report, client, sources):
    """The CSV fits the byte budget but not a preparation worksheet."""
    path = sources / "narrow.csv"
    path.write_bytes(b"qty,price\r\n" + b"1,2\r\n" * 110_000)
    job, _ = _start_scan(client, [path.name])
    if not report.equal("K4.narrow.started", True, bool(job)):
        return
    _, scan, *_ = _wait_scan(client, job)
    if not report.equal("K4.narrow.scan", True, bool(scan)):
        return
    status, prepared = client.call("/api/large/sample/prepare", {"scanId": scan["scanId"]})
    if not report.equal("K4.narrow.prepare", 200, status):
        return
    sheet = prepared["sheets"][0]
    expected = sum(_rownum_key(i) < 2**63 for i in range(1, 110_001))
    report.equal("K4.narrow.source_rows", 110_000, sheet["totalRows"])
    report.equal("K4.narrow.sample_rows", expected, sheet["rows"])
    report.equal("K4.narrow.source_unchanged", True,
                 path.read_bytes() == b"qty,price\r\n" + b"1,2\r\n" * 110_000)


def check_sample_modes_write(report, client, sources, manager, prep_client):
    """K4.sample.*: sample CSVs, labels and markers for ownKey / rowNumber."""
    if not (sources / "k015e" / "don_hang_nang.csv").is_file():
        _sample_mode_fixtures(sources)
    own_header, own_rows = _read_table(sources / "k015c" / "don_hang.csv")
    log_header, log_rows = _read_table(sources / "k015c" / "nhat_ky.csv")
    own2_header, own2_rows = _read_table(sources / "k015e" / "don_hang_nang.csv")
    log2_header, log2_rows = _read_table(sources / "k015e" / "nhat_ky_nang.csv")
    cases = [
        ("ownkey", "k015c/don_hang.csv", "don_hang", own_header, own_rows, "Ma_don"),
        ("rownum", "k015c/nhat_ky.csv", "nhat_ky", log_header, log_rows, None),
        ("ownkey2", "k015e/don_hang_nang.csv", "don_hang_nang",
         own2_header, own2_rows, "Ma_don"),
        ("rownum2", "k015e/nhat_ky_nang.csv", "nhat_ky_nang",
         log2_header, log2_rows, None),
    ]
    for tag, relative, table, header, source_rows, key_column in cases:
        job_id, _ = _start_scan(client, [relative])
        if not isinstance(job_id, str):
            report.equal(f"K4.sample.{tag}.started", True, False)
            continue
        final, result, _dur, _rows, _states, _err = _wait_scan(client, job_id)
        report.equal(f"K4.sample.{tag}.state", "done", final.get("state"))
        if not isinstance(result, dict):
            continue
        plan = result.get("samplePlan") or {}
        entry = next((item for item in plan.get("tables") or []
                      if item.get("table") == table), {})
        boundary = _threshold_boundary(plan.get("threshold"))
        status, prepared = prep_client.call("/api/large/sample/prepare",
                                            {"scanId": result.get("scanId")})
        report.equal(f"K4.sample.{tag}.prepare", 200, status)
        if status != 200:
            continue
        sample_id = prepared.get("sampleId")
        sheets = prepared.get("sheets") if isinstance(prepared.get("sheets"), list) else []
        items = prepared.get("importItems") if isinstance(prepared.get("importItems"), list) else []
        sheet = sheets[0] if sheets else {}
        item = items[0] if items else {}
        target = manager.root / item.get("relativePath", "") / item.get("fileName", "")
        csv_header, csv_rows = _read_table(target) if target.is_file() else ([], [])
        report.equal(f"K4.sample.{tag}.header", header, csv_header)
        if boundary is None:
            expected_rows = None
        elif key_column is None:
            expected_rows = [row for ordinal, row in enumerate(source_rows, 1)
                             if _rownum_key(ordinal) < boundary]
        else:
            key_index = header.index(key_column)
            expected_rows = [row for row in source_rows
                             if row[key_index] and _sample_key(row[key_index]) < boundary]
        report.equal(f"K4.sample.{tag}.rows_order", expected_rows, csv_rows)
        report.field(f"K4.sample.{tag}.rows_positive", bool(sheet.get("rows")))
        total = entry.get("totalRows")
        kept = entry.get("rows")
        threshold = plan.get("threshold")
        if key_column is None:
            label = (f"Mẫu: {_vi_num(kept)} trong {_vi_num(total)} dòng · "
                     f"lấy đều theo thứ tự dòng, {threshold} · mẫu riêng "
                     f"của bảng này, không nối được với bảng khác")
        else:
            label = (f"Mẫu: {_vi_num(kept)} trong {_vi_num(total)} dòng · "
                     f"lấy theo {key_column}, {threshold} · mẫu riêng "
                     f"của bảng này, không nối được với bảng khác")
        report.equal(f"K4.sample.{tag}.label", label, sheet.get("label"))
        report.equal(f"K4.sample.{tag}.marker",
                     {"property": "LocalDataCopilotSample",
                      "value": f"v1:{sample_id}:{_tid(table)}"},
                     sheet.get("marker"))
        report.equal(f"K4.sample.{tag}.sheet_rows", kept, sheet.get("rows"))
        confirm = [{"table": sheet.get("table"), "sheetName": sheet.get("sheetName"),
                    "rowsWritten": sheet.get("rows")} for sheet in sheets]
        examples = prepared.get("examples") or {}
        if examples.get("rows"):
            confirm.append({"table": "examples", "sheetName": examples.get("sheetName"),
                            "rowsWritten": examples.get("rows")})
        client.call("/api/large/sample/confirm",
                    {"sampleId": sample_id, "sheets": confirm})


# --- K5: notices block and pass-B key cards (feature 013, LD-D27/LD-D28) -------

_NUMBER_CELL = re.compile(r"[+-]?\d+(\.\d+)?\Z")
MAX_SPELLING_VALUES = 50_000


def _hash64(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def _row_fingerprint(row: list[str]) -> int:
    return _hash64(json.dumps(row, ensure_ascii=False, separators=(",", ":")))


def _spelling_key(value: str) -> str:
    text = unicodedata.normalize("NFD", value)
    text = "".join(character for character in text
                   if unicodedata.category(character) != "Mn")
    text = text.replace("đ", "d").replace("Đ", "d")
    return " ".join(text.casefold().split())


def _key_columns(result: dict) -> dict[str, set[str]]:
    keys = {table["tableId"]: set(table["grain"]["keys"])
            for table in result["dataModel"]["tables"]}
    for relation in result["dataModel"]["relationships"]:
        if relation["status"] != "measured":
            continue
        keys.setdefault(relation["fromTable"], set()).update(relation["fromColumns"])
        keys.setdefault(relation["toTable"], set()).update(relation["toColumns"])
    return keys


def _stripped_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    header, rows = _read_table(path)
    width = len(header)
    cleaned = []
    for row in rows:
        row = [cell.strip() if isinstance(cell, str) else cell for cell in row]
        cleaned.append((row + [""] * width)[:width])
    return header, cleaned


def _numeric_cell(value: str) -> Decimal | None:
    if isinstance(value, str) and _NUMBER_CELL.fullmatch(value):
        return Decimal(value)
    return None


def _expected_notices(root: Path, names: list[str], result: dict) -> dict:
    files = {Path(name).stem: name for name in names}
    keys = _key_columns(result)
    by_id = {table["tableId"]: table for table in result["dataModel"]["tables"]}
    numeric = []
    spellings = []
    column_order: dict[str, dict[str, int]] = {}
    for table in result["dataProfile"]["tables"]:
        header, rows = _stripped_rows(root / files[table["name"]])
        column_order[table["name"]] = {name: index for index, name in enumerate(header)}
        kinds = {column["name"]: column["kind"] for column in table["columns"]}
        distinct = {column["name"]: column["distinct"] for column in table["columns"]}
        key_cols = keys.get(table["tableId"], set())
        numeric_idx = [index for index, name in enumerate(header)
                       if kinds.get(name) == "number" and name not in key_cols]
        negative = {index: 0 for index in numeric_idx}
        zero = {index: 0 for index in numeric_idx}
        for row in rows:
            nonzero = {index for index in numeric_idx
                       if (_numeric_cell(row[index]) or Decimal(0)) != 0}
            for index in numeric_idx:
                value = _numeric_cell(row[index])
                if value is None:
                    continue
                if value < 0:
                    negative[index] += 1
                if value == 0 and nonzero:
                    zero[index] += 1
        for index in numeric_idx:
            if negative[index] or zero[index]:
                numeric.append({"tableId": table["tableId"], "table": table["name"],
                                "column": header[index],
                                "negativeRows": negative[index], "zeroRows": zero[index]})
        for index, name in enumerate(header):
            if (kinds.get(name) != "text" or name in key_cols
                    or distinct.get(name, 0) > MAX_SPELLING_VALUES):
                continue
            groups: dict[str, dict[str, int]] = {}
            for row in rows:
                value = row[index]
                if not value:
                    continue
                forms = groups.setdefault(_spelling_key(value), {})
                forms[value] = forms.get(value, 0) + 1
            varied = [forms for forms in groups.values() if len(forms) > 1]
            if varied:
                extra = sum(sum(forms.values()) - max(forms.values()) for forms in varied)
                spellings.append({"tableId": table["tableId"], "table": table["name"],
                                  "column": name, "groups": len(varied), "rows": extra})
    numeric.sort(key=lambda entry: (entry["table"], column_order[entry["table"]][entry["column"]]))
    spellings.sort(key=lambda entry: (entry["table"], column_order[entry["table"]][entry["column"]]))
    unmatched = []
    for relation in result["dataModel"]["relationships"]:
        if relation["status"] != "measured" or len(relation["fromColumns"]) != 1:
            continue
        from_name = by_id[relation["fromTable"]]["name"]
        to_name = by_id[relation["toTable"]]["name"]
        from_header, from_rows = _stripped_rows(root / files[from_name])
        to_header, to_rows = _stripped_rows(root / files[to_name])
        targets = {row[to_header.index(relation["toColumns"][0])] for row in to_rows}
        index = from_header.index(relation["fromColumns"][0])
        count = sum(1 for row in from_rows if row[index] and row[index] not in targets)
        if count:
            unmatched.append({"fromTable": from_name,
                              "fromColumn": relation["fromColumns"][0],
                              "toTable": to_name, "toColumn": relation["toColumns"][0],
                              "rows": count})
    unmatched.sort(key=lambda entry: (entry["fromTable"], entry["fromColumn"], entry["toTable"]))
    return {"numeric": numeric, "unmatchedKeys": unmatched, "spellingVariants": spellings}


def _cell_shape(value: str) -> str:
    """Character shape of a cell: digits -> N, letters -> a, rest kept."""
    return "".join("N" if char.isdigit() else ("a" if char.isalpha() else char)
                   for char in value)


def _dec_text(value: Decimal) -> str:
    return "0" if value == 0 else format(value.normalize(), "f")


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


def _evidence(root: Path, files: dict[str, str], result: dict, decision: str,
              table_name: str, column: str) -> dict:
    table = next(entry for entry in result["dataModel"]["tables"]
                 if entry["name"] == table_name)
    profile = next(entry for entry in result["dataProfile"]["tables"]
                   if entry["name"] == table_name)
    header, rows = _stripped_rows(root / files[table_name])
    kinds = {entry["name"]: entry["kind"] for entry in profile["columns"]}
    key_cols = _key_columns(result).get(table["tableId"], set())
    numeric_idx = [index for index, name in enumerate(header)
                   if kinds.get(name) == "number" and name not in key_cols]
    survivors = rows
    duplicate = next((entry for entry in result["duplicateKeys"]
                      if entry["tableId"] == table["tableId"]), None)
    if decision == "drop_identical" and duplicate:
        key_index = header.index(duplicate["columns"][0])
        first_hash: dict[str, int] = {}
        kept = []
        for row in rows:
            key = " ".join(row[key_index].split()).casefold()
            fingerprint = _row_fingerprint(row)
            if key in first_hash:
                if first_hash[key] == fingerprint:
                    continue
            else:
                first_hash[key] = fingerprint
            kept.append(row)
        survivors = kept
    index = header.index(column)
    missing = [row for row in survivors if not row[index]]
    sums = []
    for i in numeric_idx:
        missing_sum = sum((value for row in missing
                           if (value := _numeric_cell(row[i])) is not None), Decimal(0))
        total_sum = sum((value for row in survivors
                         if (value := _numeric_cell(row[i])) is not None), Decimal(0))
        sums.append({"column": header[i], "sum": _dec_text(missing_sum),
                     "tableSum": _dec_text(total_sum)})
    return {"rows": len(missing), "tableRows": len(survivors),
            "rowShare": str(Decimal(len(missing)) / Decimal(len(survivors))),
            "sums": sums}


def _expected_card(root: Path, files: dict[str, str], result: dict, decision: str,
                   table_name: str, column: str, to_table: str, to_column: str) -> dict:
    evidence = _evidence(root, files, result, decision, table_name, column)
    rows, table_rows = evidence["rows"], evidence["tableRows"]
    sums = {entry["column"]: Decimal(entry["sum"]) for entry in evidence["sums"]}
    table_sums = {entry["column"]: Decimal(entry["tableSum"]) for entry in evidence["sums"]}
    carrying = [entry["column"] for entry in evidence["sums"] if Decimal(entry["sum"]) != 0]
    rows_counted = table_rows - rows
    if carrying:
        chosen = carrying[0]
        for name in carrying:
            if abs(sums[name]) > abs(sums[chosen]):
                chosen = name
        recommended, because = "na", "carries_value"
        sum_text = _fmt_dec(abs(sums[chosen]))
        share = (", bằng " + _fmt_pct(abs(sums[chosen]) / abs(table_sums[chosen]))
                 + "% tổng của cột") if table_sums[chosen] else ""
        reason = (f"{_fmt_int(rows)} dòng này mang {sum_text} ở cột {chosen}{share}. "
                  "Bỏ đi thì tổng hụt đúng số đó.")
        drop_text = (f"Tổng cột {chosen} hụt {sum_text}"
                     + (f" ({_fmt_pct(abs(sums[chosen]) / abs(table_sums[chosen]))}%)"
                        if table_sums[chosen] else "")
                     + " so với file gốc.")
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
    return {"kind": "missing_key", "table": table_name, "column": column,
            "toTable": to_table, "toColumn": to_column, "evidence": evidence,
            "options": options, "recommended": recommended,
            "recommendedBecause": because, "reasonText": reason, "decision": None}


_CARD_FIELDS = ("kind", "table", "column", "toTable", "toColumn", "evidence", "options",
                "recommended", "recommendedBecause", "reasonText", "decision")


def _scan_picked_dir(client, server, directory: Path, names: list[str]):
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(directory))
    job_id, response = None, {}
    for _attempt in range(50):
        job_id, response = _start_scan(client, names)
        if job_id is not None or (response.get("error") or {}).get("code") != "LD_SCAN_BUSY":
            break
        # A cancelled pass B still holds its lease while tearing down; retry.
        time.sleep(0.1)
    if job_id is None:
        return None
    _, result, _, _, _, _ = _wait_scan(client, job_id)
    return result


def _cards_start(client, scan_id: str):
    for _attempt in range(50):
        status, body = client.call("/api/large/cards/start", {"scanId": scan_id})
        if (body.get("error") or {}).get("code") != "LD_SCAN_BUSY":
            return status, body
        time.sleep(0.1)
    return status, body


def _wait_job(client, job_id: str, poll: float = 0.05):
    durations: list[float] = []
    while True:
        started = time.perf_counter()
        status, body = client.call("/api/large/scan/status", {"jobId": job_id})
        durations.append(time.perf_counter() - started)
        if status != 200 or body.get("state") in {"done", "failed", "cancelled"}:
            return body, durations
        time.sleep(poll)


def _don_phu_copy(directory: Path, source: Path, edits: dict[int, dict[str, str]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in F013_SOURCE_NAMES:
        shutil.copy2(source / name, directory / name)
    path = directory / "don_phu.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    header, data = rows[0], rows[1:]
    for index, changes in edits.items():
        for column, value in changes.items():
            data[index][header.index(column)] = value
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows([header, *data])


def _check_card(report, prefix: str, expected_card: dict, card: dict) -> None:
    report.equal(f"{prefix}.cardId", True,
                 isinstance(card.get("cardId"), str) and card["cardId"].startswith("card_"))
    report.equal(f"{prefix}.tableId", _tid(expected_card["table"]), card.get("tableId"))
    for field in _CARD_FIELDS:
        _compare_fields(report, f"{prefix}.{field}", expected_card[field], card.get(field))


def check_level5(report, client, server, sources, expected, sources13, expected13, root) -> None:
    forbidden = _forbidden_values(sources)
    header, rows = _read_table(sources13 / "kho.csv")
    index = header.index("Khu_vuc")
    forbidden13 = {row[index] for row in rows if row[index]}
    header, rows = _read_table(sources13 / "don_phu.csv")
    index = header.index("Ma_kho")
    forbidden13.update(row[index] for row in rows if row[index])

    names = list(expected["files"])
    result12 = _scan_picked_dir(client, server, sources, names)
    report.equal("K5.scan12.result", True, result12 is not None)
    if result12 is None:
        return
    # K2(d)'s whole-result diff already covers notices once present.
    report.field("K5.k2d.covers_notices", True)
    _compare_fields(report, "K5.notices12",
                    _expected_notices(sources, names, result12), result12.get("notices"))

    scan12 = result12.get("scanId")
    status, refused = _cards_start(client, scan12)
    report.equal("K5.cards.pending.status", True, status >= 400)
    report.equal("K5.cards.pending.code", "LD_DUPLICATE_PENDING",
                 (refused.get("error") or {}).get("code"))
    _value_free(report, "K5.cards.pending.value_free",
                json.dumps(refused, ensure_ascii=False), forbidden)
    table12 = next((entry for entry in result12["dataModel"]["tables"]
                    if entry["name"] == "ban_hang"), {})
    status, _ = client.call("/api/large/duplicate-decision", {
        "scanId": scan12, "tableId": table12.get("tableId"), "choice": "drop_identical"})
    report.equal("K5.decision12.status", 200, status)
    status, started = _cards_start(client, scan12)
    report.equal("K5.cards.start.status", 200, status)
    job = started.get("jobId")
    report.equal("K5.cards.start.jobId", True, isinstance(job, str) and bool(job))
    files12 = {Path(name).stem: name for name in names}
    expected_card = _expected_card(sources, files12, result12, "drop_identical",
                                   "ban_hang", "Ma_khach", "khach_hang", "Ma_khach")
    card_id = None
    denied = {}
    if job:
        final, durations = _wait_job(client, job)
        report.equal("K5.passB.state", "done", final.get("state"))
        report.equal("K5.passB.status_lt_1s", True, all(duration < 1 for duration in durations))
        _value_free(report, "K5.passB.status.value_free",
                    json.dumps(final, ensure_ascii=False), forbidden)
        status, cards_body = client.call("/api/large/cards/result", {"jobId": job})
        report.equal("K5.cards.result.status", 200, status)
        cards = cards_body.get("cards") or []
        report.equal("K5.cards12.count", 1, len(cards))
        card = cards[0] if cards else {}
        card_id = card.get("cardId")
        _check_card(report, "K5.card12", expected_card, card)
        pass_b = cards_body.get("passB") or {}
        print(f"MEASURE passB.f012.elapsedSeconds={pass_b.get('elapsedSeconds')} "
              f"passB.f012.peakMemoryBytes={pass_b.get('peakMemoryBytes')}")
        report.equal("K5.passB.timing", True,
                     isinstance(pass_b.get("elapsedSeconds"), (int, float))
                     and pass_b.get("elapsedSeconds") is not None
                     and type(pass_b.get("peakMemoryBytes")) is int
                     and pass_b["peakMemoryBytes"] > 0)
    if card_id:
        status, denied = client.call("/api/large/cards/decide", {
            "scanId": scan12, "cardId": card_id, "choice": "banana"})
        report.equal("K5.decide.invalid", True,
                     status >= 400 and (denied.get("error") or {}).get("code") == "INVALID_REQUEST")
        _value_free(report, "K5.decide.invalid.value_free",
                    json.dumps(denied, ensure_ascii=False), forbidden)
        status, decided = client.call("/api/large/cards/decide", {
            "scanId": scan12, "cardId": card_id, "choice": "na"})
        report.equal("K5.decide.na", "na", decided.get("decision"))
        status, decided = client.call("/api/large/cards/decide", {
            "scanId": scan12, "cardId": card_id, "choice": "drop"})
        report.equal("K5.decide.drop_overrides", "drop", decided.get("decision"))
        cancelled = False
        for _attempt in range(4):
            status, started = _cards_start(client, scan12)
            job = started.get("jobId")
            if not job:
                break
            time.sleep(0.05)
            status, state = client.call("/api/large/scan/status", {"jobId": job})
            if state.get("state") in {"done", "failed", "cancelled"}:
                continue
            status, answer = client.call("/api/large/scan/cancel", {"jobId": job})
            cancelled = answer.get("state") == "cancelled"
            break
        report.equal("K5.passB.cancelled", True, cancelled)
        if cancelled:
            status, denied = client.call("/api/large/cards/result", {"jobId": job})
            report.equal("K5.cards.result_not_done", "LD_JOB_NOT_DONE",
                         (denied.get("error") or {}).get("code"))
        else:
            report.field("K5.cards.result_not_done", False)

    names13 = list(F013_SOURCE_NAMES)
    result13 = _scan_picked_dir(client, server, sources13, names13)
    report.equal("K5.scan13.result", True, result13 is not None)
    if result13 is None:
        return
    _compare_fields(report, "K5.notices13",
                    _expected_notices(sources13, names13, result13), result13.get("notices"))
    notices13 = result13.get("notices") or {}
    numeric13 = {entry["column"]: entry for entry in notices13.get("numeric", [])
                 if entry.get("table") == "don_phu"}
    report.equal("K5.notices13.so_luong.negative", 25,
                 numeric13.get("So_luong", {}).get("negativeRows"))
    report.equal("K5.notices13.thanh_tien.negative", 25,
                 numeric13.get("Thanh_tien", {}).get("negativeRows"))
    report.equal("K5.notices13.thanh_tien.zero", 10,
                 numeric13.get("Thanh_tien", {}).get("zeroRows"))
    report.equal("K5.notices13.ma_kho.rows", 7, next(
        (entry["rows"] for entry in notices13.get("unmatchedKeys", [])
         if entry.get("fromColumn") == "Ma_kho"), None))
    report.equal("K5.notices13.khu_vuc", [1, 5], next(
        ([entry["groups"], entry["rows"]] for entry in notices13.get("spellingVariants", [])
         if entry.get("column") == "Khu_vuc"), None))

    files13 = {Path(name).stem: name for name in names13}
    variants = [
        ("base", None, {}, "drop", "no_value_few_rows"),
        ("v1", root / "f013-v1", {0: {"Thanh_tien": "123.45"}}, "na", "carries_value"),
        ("v2", root / "f013-v2",
         {3: {"Ma_kho": "", "So_luong": "0", "Thanh_tien": "0"},
          4: {"Ma_kho": "", "So_luong": "0", "Thanh_tien": "0"},
          5: {"Ma_kho": "", "So_luong": "0", "Thanh_tien": "0"}}, "na", "many_rows"),
    ]
    for label, directory, edits, recommended, because in variants:
        if directory is None:
            directory, result_v = sources13, result13
        else:
            _don_phu_copy(directory, sources13, edits)
            result_v = _scan_picked_dir(client, server, directory, names13)
        report.equal(f"K5.scan13.{label}.result", True, result_v is not None)
        if result_v is None:
            continue
        status, started = _cards_start(client, result_v.get("scanId"))
        report.equal(f"K5.cards13.{label}.start", 200, status)
        job = started.get("jobId")
        if not job:
            continue
        final, _ = _wait_job(client, job)
        report.equal(f"K5.cards13.{label}.state", "done", final.get("state"))
        status, cards_body = client.call("/api/large/cards/result", {"jobId": job})
        report.equal(f"K5.cards13.{label}.result_status", 200, status)
        pass_b = cards_body.get("passB") or {}
        print(f"MEASURE passB.f013.{label}.elapsedSeconds={pass_b.get('elapsedSeconds')} "
              f"passB.f013.{label}.peakMemoryBytes={pass_b.get('peakMemoryBytes')}")
        cards = cards_body.get("cards") or []
        report.equal(f"K5.cards13.{label}.count", 1, len(cards))
        expected_card = _expected_card(directory, files13, result_v, "keep_all",
                                       "don_phu", "Ma_kho", "kho", "Ma_kho")
        report.equal(f"K5.card13.{label}.recommendation",
                     [recommended, because],
                     [expected_card["recommended"], expected_card["recommendedBecause"]])
        _check_card(report, f"K5.card13.{label}", expected_card, cards[0] if cards else {})
    _value_free(report, "K5.errors.value_free",
                json.dumps({"pending": refused, "denied": denied}, ensure_ascii=False),
                forbidden | forbidden13)


# --- K6: rules, lookup rules, AI grouping, library (feature 013, step 6) -----

_DATE_SEPS = ("/", "-", ".")


def _scan_dir(client, server, directory: Path, names: list[str]):
    """(scan result, status-call durations, result-call latency, job id)."""
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(directory))
    job_id, response = None, {}
    for _attempt in range(50):
        job_id, response = _start_scan(client, names)
        if job_id is not None or (response.get("error") or {}).get("code") != "LD_SCAN_BUSY":
            break
        # A cancelled worker keeps its lease during teardown; retry briefly.
        time.sleep(0.1)
    if job_id is None:
        return None, [], None, None
    final, durations = _wait_job(client, job_id)
    started = time.perf_counter()
    client.call("/api/large/scan/status", {"jobId": job_id})
    durations.append(time.perf_counter() - started)
    started = time.perf_counter()
    status, result = client.call("/api/large/scan/result", {"jobId": job_id})
    latency = time.perf_counter() - started
    return (result if status == 200 else None), durations, latency, job_id


def _column_counts(path: Path, column: str) -> dict:
    header, rows = _read_table(path)
    index = header.index(column)
    counts: dict[str, int] = {}
    for row in rows:
        if index >= len(row):
            continue
        value = row[index]
        value = value.strip() if isinstance(value, str) else value
        if value:
            counts[value] = counts.get(value, 0) + 1
    return counts


def _replace_map_expected(path: Path, column: str):
    """(proposed map, value counts) per the contract's normalisation rule."""
    counts = _column_counts(path, column)
    groups: dict[str, dict[str, int]] = {}
    for value, rows in counts.items():
        groups.setdefault(_spelling_key(value), {})[value] = rows
    mapping: dict[str, str] = {}
    for forms in groups.values():
        if len(forms) < 2:
            continue
        majority = min(forms.items(), key=lambda item: (-item[1], item[0]))[0]
        for value in forms:
            if value != majority:
                mapping[value] = majority
    return mapping, counts


def _date_rule_expected(path: Path, column: str) -> dict:
    """Expected {shapes, order, needs} for a date_normalise proposal."""
    header, rows = _read_table(path)
    index = header.index(column)
    iso = 0
    counts = {sep: {"dayFirst": 0, "monthFirst": 0, "ambiguous": 0} for sep in _DATE_SEPS}
    for row in rows:
        if index >= len(row):
            continue
        value = row[index].strip() if isinstance(row[index], str) else ""
        if not value:
            continue
        if cell_kind(value) in ("date", "datetime"):
            iso += 1
            continue
        parts = date_text_parts(value)
        if parts is None:
            continue
        sep, first, second = parts
        if not 0 < first <= 31 or not 0 < second <= 31:
            continue
        if first > 12 and second <= 12:
            counts[sep]["dayFirst"] += 1
        elif first <= 12 and second > 12:
            counts[sep]["monthFirst"] += 1
        else:
            counts[sep]["ambiguous"] += 1
    shapes = [{"shape": "YYYY-MM-DD", "rows": iso}] if iso else []
    needs_order = False
    proven: list[tuple[str, int]] = []
    for sep in _DATE_SEPS:
        bucket = counts[sep]
        n = bucket["dayFirst"] + bucket["monthFirst"] + bucket["ambiguous"]
        if not n:
            continue
        if bucket["dayFirst"] and bucket["monthFirst"]:
            order = None
        elif bucket["dayFirst"]:
            order = "dmy"
        elif bucket["monthFirst"]:
            order = "mdy"
        else:
            order = None
        name = ("DD" if order == "dmy" else "MM" if order == "mdy" else "NN") + sep + \
               ("MM" if order == "dmy" else "DD" if order == "mdy" else "NN") + sep + "YYYY"
        entry = {"shape": name, "rows": n}
        if order:
            entry["order"] = order
            entry["proven"] = True
            proven.append((order, n))
        else:
            entry["proven"] = False
            needs_order = True
        shapes.append(entry)
    needs = ["order"] if needs_order else []
    order_param = max(proven, key=lambda item: item[1])[0] \
        if proven and not needs_order else None
    needs.append("target")
    return {"shapes": shapes, "order": order_param, "needs": needs}


def _apply_date_oracle(value: str, params: dict):
    """(new value, changed, unhandled) mirroring the contract's cell semantics."""
    if cell_kind(value) == "date":
        try:
            from datetime import date as _date
            parsed = _date.fromisoformat(value)
        except ValueError:
            return value, False, True
    else:
        parts = date_text_parts(value)
        if parts is None:
            return value, False, True
        sep, first, second = parts
        order = params.get("order")
        if order == "mdy":
            month, day = first, second
        elif order == "dmy":
            day, month = first, second
        elif first > 12:
            day, month = first, second
        elif second > 12:
            day, month = second, first
        else:
            return value, False, True
        try:
            year = int(value.split(sep)[2][:4])
            from datetime import date as _date
            parsed = _date(year, month, day)
        except (ValueError, IndexError):
            return value, False, True
    target = params.get("target")
    if target == "text_dmy":
        text = f"{parsed.day:02d}/{parsed.month:02d}/{parsed.year:04d}"
    else:
        text = parsed.isoformat()
    return text, text != value, False


def _rows_changed_expected(path: Path, column: str, kind: str, params: dict) -> int:
    counts = _column_counts(path, column)
    changed = 0
    for value, rows in counts.items():
        if kind == "date_normalise":
            _, flag, _ = _apply_date_oracle(value, params)
        else:
            flag = value in params.get("map", {})
        if flag:
            changed += rows
    return changed


def _find_finding(result: dict, code: str, table: str, column: str) -> dict | None:
    return next((f for f in result["dataProfile"]["findings"]
                 if f.get("code") == code and f.get("tableName") == table
                 and f.get("column") == column), None)


def _decide_all_cards(report, client, scan_id: str, prefix: str):
    """Run pass B and decide every card; returns the card list."""
    status, started = _cards_start(client, scan_id)
    report.equal(f"{prefix}.cards_start", 200, status)
    job = started.get("jobId")
    if not isinstance(job, str) or not job:
        return None
    final, _ = _wait_job(client, job)
    report.equal(f"{prefix}.passB_state", "done", final.get("state"))
    status, body = client.call("/api/large/cards/result", {"jobId": job})
    report.equal(f"{prefix}.cards_result", 200, status)
    cards = body.get("cards") or []
    for card in cards:
        status, decided = client.call("/api/large/cards/decide", {
            "scanId": scan_id, "cardId": card["cardId"], "choice": "na"})
        if status != 200 or decided.get("decision") != "na":
            report.field(f"{prefix}.card_decide", False)
            return None
    return cards


def check_level6(report, client, server, sources, expected, sources13, expected13,
                 root, responder, library_dir) -> None:
    names = list(expected["files"])
    result, status_durations, result_latency, _ = _scan_dir(
        client, server, sources, names)
    report.equal("K6.scan.result", True, result is not None)
    if status_durations:
        report.equal("K6.scan.status_lt_1s", True, all(d < 1 for d in status_durations))
        print(f"MEASURE scan.status.avg_seconds={sum(status_durations)/len(status_durations):.4f} "
              f"scan.status.max_seconds={max(status_durations):.4f} "
              f"scan.result.elapsed_seconds={result_latency:.4f}")
    if result is None:
        return
    scan_id = result["scanId"]

    # Every step-6 command is rejected while pass B has not run/decided.
    status, denied = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ngay", "kind": "date_normalise"})
    report.equal("K6.rules.pending.propose.code", "LD_CARDS_PENDING",
                 (denied.get("error") or {}).get("code"))
    status, denied = client.call("/api/large/rules/list", {"scanId": scan_id})
    report.equal("K6.rules.pending.list.code", "LD_CARDS_PENDING",
                 (denied.get("error") or {}).get("code"))

    table12 = next((t for t in result["dataModel"]["tables"] if t["name"] == "ban_hang"), {})
    status, _ = client.call("/api/large/duplicate-decision", {
        "scanId": scan_id, "tableId": table12.get("tableId"), "choice": "drop_identical"})
    report.equal("K6.decision.status", 200, status)
    status, started = _cards_start(client, scan_id)
    job = started.get("jobId")
    report.equal("K6.cards.start", 200, status)
    if job:
        final, _ = _wait_job(client, job)
        report.equal("K6.passB.state", "done", final.get("state"))
        status, denied = client.call("/api/large/rules/propose", {
            "scanId": scan_id, "table": "ban_hang", "column": "Ngay",
            "kind": "date_normalise"})
        report.equal("K6.rules.pending.undecided.code", "LD_CARDS_PENDING",
                     (denied.get("error") or {}).get("code"))
        status, body = client.call("/api/large/cards/result", {"jobId": job})
        cards = body.get("cards") or []
        for card in cards:
            client.call("/api/large/cards/decide", {
                "scanId": scan_id, "cardId": card["cardId"], "choice": "na"})

    # rules/list on a fresh scan: no rules, deterministic hash.
    status, listed = client.call("/api/large/rules/list", {"scanId": scan_id})
    report.equal("K6.rules.list.status", 200, status)
    report.equal("K6.rules.list.empty", True, listed.get("rules") == [])
    report.equal("K6.rules.list.hash", True,
                 isinstance(listed.get("rulesHash"), str)
                 and listed["rulesHash"].startswith("sha256:"))

    # -- date rule on ban_hang.Ngay (column form, DQ_MIXED_TYPE with evidence).
    expected_date = _date_rule_expected(sources / "ban_hang.csv", "Ngay")
    status, rule_date = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ngay",
        "kind": "date_normalise"})
    report.equal("K6.rule.date.status", 200, status)
    report.equal("K6.rule.date.kind", "date_normalise", rule_date.get("kind"))
    report.equal("K6.rule.date.state", "proposed", rule_date.get("state"))
    _compare_fields(report, "K6.rule.date.shapes", expected_date["shapes"],
                    (rule_date.get("evidence") or {}).get("shapes"))
    report.equal("K6.rule.date.order", expected_date["order"],
                 (rule_date.get("params") or {}).get("order"))
    report.equal("K6.rule.date.needs", expected_date["needs"], rule_date.get("needs"))
    rule_date_id = rule_date.get("ruleId")
    if rule_date_id:
        status, denied = client.call("/api/large/rules/approve", {"ruleId": rule_date_id})
        report.equal("K6.rule.date.approve_incomplete", "LD_RULE_INCOMPLETE",
                     (denied.get("error") or {}).get("code"))
        status, edited = client.call("/api/large/rules/edit", {
            "ruleId": rule_date_id, "params": {"target": "date"}})
        report.equal("K6.rule.date.edit", 200, status)
        report.equal("K6.rule.date.needs_after", [],
                     (edited.get("needs") or []))
        expected_changed = _rows_changed_expected(
            sources / "ban_hang.csv", "Ngay", "date_normalise",
            {"order": "mdy", "target": "date"})
        preview = edited.get("preview") or {}
        report.equal("K6.rule.date.preview", expected_changed,
                     preview.get("rowsChanged"))
        examples = preview.get("examples") or []
        report.field("K6.rule.date.examples",
                     len(examples) <= 3 and all(
                         set(e) == {"before", "after"} and isinstance(e["before"], str)
                         and isinstance(e["after"], str) for e in examples))
        status, approved = client.call("/api/large/rules/approve", {"ruleId": rule_date_id})
        report.equal("K6.rule.date.approved", "approved", approved.get("state"))

    # -- replace_values on khach_hang.Vung (column form, notices cross-check).
    notices = result.get("notices") or {}
    vung_notice = next((e for e in notices.get("spellingVariants", [])
                        if e.get("table") == "khach_hang" and e.get("column") == "Vung"), None)
    expected_map, vung_counts = _replace_map_expected(sources / "khach_hang.csv", "Vung")
    # Self-computed spelling-variant numbers for the notice cross-check.
    groups_by_key: dict[str, dict[str, int]] = {}
    for value, rows_n in vung_counts.items():
        groups_by_key.setdefault(_spelling_key(value), {})[value] = rows_n
    varied = [forms for forms in groups_by_key.values() if len(forms) > 1]
    expected_notice = [len(varied),
                       sum(sum(f.values()) - max(f.values()) for f in varied)]
    report.equal("K6.notices.vung", expected_notice,
                 [vung_notice.get("groups"), vung_notice.get("rows")] if vung_notice else None)
    status, rule_vung = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "khach_hang", "column": "Vung",
        "kind": "replace_values"})
    report.equal("K6.rule.vung.status", 200, status)
    report.field("K6.rule.vung.map", (rule_vung.get("params") or {}).get("map") == expected_map)
    report.field("K6.rule.vung.map_no_hn", "HN" not in expected_map)
    rule_vung_id = rule_vung.get("ruleId")
    if rule_vung_id:
        extended_map = dict(expected_map)
        extended_map["HN"] = "Hà Nội"
        status, edited = client.call("/api/large/rules/edit", {
            "ruleId": rule_vung_id, "params": {"map": extended_map}})
        report.equal("K6.rule.vung.edit", 200, status)
        expected_changed = _rows_changed_expected(
            sources / "khach_hang.csv", "Vung", "replace_values", {"map": extended_map})
        report.equal("K6.rule.vung.preview", expected_changed,
                     (edited.get("preview") or {}).get("rowsChanged"))
        bad_map = dict(expected_map)
        bad_map["Gia_tri_khong_co_013"] = "x"
        status, denied = client.call("/api/large/rules/edit", {
            "ruleId": rule_vung_id, "params": {"map": bad_map}})
        report.equal("K6.rule.vung.invalid_key", "LD_RULE_INVALID",
                     (denied.get("error") or {}).get("code"))
        status, approved = client.call("/api/large/rules/approve", {"ruleId": rule_vung_id})
        report.equal("K6.rule.vung.approved", "approved", approved.get("state"))

    report.equal("K6.responder.calls.rules", 0, responder.calls)

    # -- reorder / hash change / edit-on-approved / remove.
    status, listed = client.call("/api/large/rules/list", {"scanId": scan_id})
    rules_now = listed.get("rules") or []
    ids = [r.get("ruleId") for r in rules_now]
    hash_a = listed.get("rulesHash")
    report.equal("K6.rules.count", True, len(rules_now) >= 2 and None not in ids)
    if len(ids) >= 2:
        status, reordered = client.call("/api/large/rules/reorder", {
            "scanId": scan_id, "ruleIds": list(reversed(ids))})
        new_ids = [r.get("ruleId") for r in reordered.get("rules") or []]
        report.equal("K6.rules.reorder.order", list(reversed(ids)), new_ids)
        report.equal("K6.rules.reorder.hash_changed", True,
                     reordered.get("rulesHash") != hash_a)
        status, denied = client.call("/api/large/rules/reorder", {
            "scanId": scan_id, "ruleIds": ids[:-1]})
        report.equal("K6.rules.reorder.invalid", True,
                     status >= 400 and (denied.get("error") or {}).get("code") is not None)
    if rule_date_id:
        status, edited = client.call("/api/large/rules/edit", {
            "ruleId": rule_date_id, "params": {"target": "text_dmy"}})
        report.equal("K6.rule.edit.approved_to_proposed", "proposed",
                     edited.get("state"))
        client.call("/api/large/rules/approve", {"ruleId": rule_date_id})
    status, spare = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ghi_chu",
        "kind": "replace_values"})
    spare_id = spare.get("ruleId")
    report.equal("K6.rule.spare.status", 200, status)
    if spare_id:
        status, removed = client.call("/api/large/rules/remove", {"ruleId": spare_id})
        report.equal("K6.rules.remove", True, removed.get("removed") is True)
        status, listed = client.call("/api/large/rules/list", {"scanId": scan_id})
        report.field("K6.rules.remove.absent",
                     spare_id not in [r.get("ruleId") for r in listed.get("rules") or []])

    # -- grouping on ban_hang.Kenh_ban.
    kenh_counts = _column_counts(sources / "ban_hang.csv", "Kenh_ban")
    expected_values = [{"value": v, "rows": n} for v, n in
                       sorted(kenh_counts.items(), key=lambda item: (-item[1], item[0]))]
    status, package = client.call("/api/large/grouping/disclosure", {
        "scanId": scan_id, "table": "ban_hang", "column": "Kenh_ban"})
    report.equal("K6.grouping.disclosure.status", 200, status)
    report.equal("K6.grouping.disclosure.keys", ["column", "distinct", "values"],
                 sorted(package))
    report.equal("K6.grouping.disclosure.distinct", 30, package.get("distinct"))
    report.field("K6.grouping.disclosure.values",
                 package.get("values") == expected_values)
    status, denied = client.call("/api/large/grouping/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Kenh_ban"})
    report.equal("K6.grouping.propose.ack", True,
                 status >= 400 and (denied.get("error") or {}).get("code") is not None)
    status, proposal = client.call("/api/large/grouping/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Kenh_ban",
        "acknowledged": True})
    report.equal("K6.grouping.propose.status", 200, status)
    report.equal("K6.responder.calls.grouping", 1, responder.calls)
    report.field("K6.grouping.request_package",
                 responder.requests and responder.requests[-1] == package)
    rows_resp = proposal.get("rows") or []
    report.field("K6.grouping.rows.cover",
                 sorted(r.get("value") for r in rows_resp) == sorted(kenh_counts))
    report.field("K6.grouping.rows.foreign_dropped",
                 "Gia_tri_la_013" not in {r.get("value") for r in rows_resp})
    unassigned = [r for r in rows_resp if r.get("state") == "unassigned"]
    report.equal("K6.grouping.rows.unassigned", 1, len(unassigned))
    report.equal("K6.grouping.group_column", "Nhom_kenh", proposal.get("groupColumn"))
    lookup_id = proposal.get("lookupId")
    if lookup_id:
        status, denied = client.call("/api/large/grouping/approve", {
            "lookupId": lookup_id, "groupColumn": "Nhom_kenh"})
        report.equal("K6.grouping.approve.pending", "LD_GROUPING_PENDING",
                     (denied.get("error") or {}).get("code"))
        review_rows = [{"value": r["value"],
                        "group": r.get("group") or "Nhom phu",
                        "state": "approved"} for r in rows_resp]
        status, reviewed = client.call("/api/large/grouping/review", {
            "lookupId": lookup_id, "rows": review_rows})
        report.equal("K6.grouping.review.status", 200, status)
        status, approved = client.call("/api/large/grouping/approve", {
            "lookupId": lookup_id, "groupColumn": "Nhom_kenh"})
        report.equal("K6.grouping.approve.status", 200, status)
        status, listed = client.call("/api/large/rules/list", {"scanId": scan_id})
        lookup_rule = next((r for r in listed.get("rules") or []
                            if r.get("kind") == "lookup_column"
                            and r.get("origin") == "lookup"), None)
        report.field("K6.grouping.rule.lookup_column",
                     lookup_rule is not None and lookup_rule.get("state") == "approved")

    status, denied = client.call("/api/large/grouping/disclosure", {
        "scanId": scan_id, "table": "khach_hang", "column": "Ten_khach"})
    report.equal("K6.grouping.too_many.disclosure", "LD_GROUPING_TOO_MANY",
                 (denied.get("error") or {}).get("code"))
    status, denied = client.call("/api/large/grouping/propose", {
        "scanId": scan_id, "table": "khach_hang", "column": "Ten_khach",
        "acknowledged": True})
    report.equal("K6.grouping.too_many.propose", "LD_GROUPING_TOO_MANY",
                 (denied.get("error") or {}).get("code"))
    report.equal("K6.responder.calls.too_many", 1, responder.calls)

    # -- F013-X phase: date finding form, lookup rules, unsupported finding.
    names13 = list(F013_SOURCE_NAMES)
    result13, _, _, _ = _scan_dir(client, server, sources13, names13)
    report.equal("K6.scan13.result", True, result13 is not None)
    if result13 is not None:
        scan13 = result13["scanId"]
        cards13 = _decide_all_cards(report, client, scan13, "K6.f013")
        report.equal("K6.f013.cards_decided", True, cards13 is not None)
        date_finding = _find_finding(result13, "DQ_DATE_AS_TEXT", "don_phu", "Ngay_giao")
        report.equal("K6.f013.date_finding", True, date_finding is not None)
        if date_finding:
            status, rule13 = client.call("/api/large/rules/propose", {
                "scanId": scan13, "findingId": date_finding["id"]})
            report.equal("K6.rule13.date.status", 200, status)
            report.equal("K6.rule13.date.needs", ["order", "target"],
                         sorted(rule13.get("needs") or []))
            report.equal("K6.rule13.date.order", None,
                         (rule13.get("params") or {}).get("order"))
            rule13_id = rule13.get("ruleId")
            if rule13_id:
                client.call("/api/large/rules/edit", {
                    "ruleId": rule13_id, "params": {"target": "date"}})
                status, denied = client.call("/api/large/rules/approve",
                                             {"ruleId": rule13_id})
                report.equal("K6.rule13.date.incomplete", "LD_RULE_INCOMPLETE",
                             (denied.get("error") or {}).get("code"))
                client.call("/api/large/rules/edit", {
                    "ruleId": rule13_id, "params": {"order": "dmy"}})
                status, approved = client.call("/api/large/rules/approve",
                                               {"ruleId": rule13_id})
                report.equal("K6.rule13.date.approved", "approved",
                             approved.get("state"))

        status, lookup_rule = client.call("/api/large/rules/lookup", {
            "scanId": scan13, "table": "don_phu", "keys": ["SKU", "Thang"],
            "from": "gia_von", "columns": ["Gia_von"]})
        report.equal("K6.lookup.status", 200, status)
        report.equal("K6.lookup.kind", "lookup_column", lookup_rule.get("kind"))
        report.equal("K6.lookup.origin", "manual", lookup_rule.get("origin"))
        status, denied = client.call("/api/large/rules/lookup", {
            "scanId": scan13, "table": "don_phu", "keys": ["SKU", "Thang"],
            "from": "gia_von_trung", "columns": ["Gia_von"]})
        report.equal("K6.lookup.not_unique", "LD_LOOKUP_NOT_UNIQUE",
                     (denied.get("error") or {}).get("code"))

        neg_finding = _find_finding(result13, "DQ_NEGATIVE_NUMBER", "don_phu", "So_luong")
        report.equal("K6.f013.neg_finding", True, neg_finding is not None)
        if neg_finding:
            status, unsupported = client.call("/api/large/rules/propose", {
                "scanId": scan13, "findingId": neg_finding["id"]})
            report.equal("K6.unsupported.state", "unsupported",
                         unsupported.get("state"))
            need = unsupported.get("need") or {}
            report.equal("K6.unsupported.need",
                         [neg_finding["code"], neg_finding["count"]],
                         [need.get("code"), need.get("rows")])

        report.equal("K6.responder.calls.f013", 1, responder.calls)

    # -- library: approve wrote entries; a rescan of a copy seeds a library rule.
    library_path = Path(library_dir).resolve()
    app_dir = Path(getattr(server.app, "large_library_dir", library_dir)).resolve()
    report.field("K6.library.dir_is_temp",
                 app_dir == library_path and library_path.is_relative_to(root))
    needs_file = library_path / "needs-ledger.json"
    rules_file = library_path / "rules-library.json"
    report.field("K6.library.files", needs_file.is_file() and rules_file.is_file())
    if needs_file.is_file():
        ledger_text = needs_file.read_text(encoding="utf-8")
        try:
            ledger = json.loads(ledger_text)
        except json.JSONDecodeError:
            ledger = {}
        report.field("K6.library.needs_one",
                     len((ledger or {}).get("needs") or []) == 1)
        report.field("K6.library.needs.keys",
                     all(set(entry) == {"time", "table", "column", "code", "rows"}
                         for entry in (ledger or {}).get("needs") or []))
        forbidden13 = set()
        header, rows = _read_table(sources13 / "kho.csv")
        index = header.index("Khu_vuc")
        forbidden13.update(row[index] for row in rows if row[index])
        header, rows = _read_table(sources13 / "don_phu.csv")
        for column in ("SKU", "Ngay_giao"):
            index = header.index(column)
            forbidden13.update(row[index] for row in rows if row[index])
        # Whole-cell substring scan needs length >= 5: shorter fixture values
        # (e.g. the region code "MB") collide with ordinary JSON keywords
        # like "NUMBER" in a code constant — entry keys are pinned above.
        _value_free(report, "K6.library.needs.value_free", ledger_text,
                    {value for value in forbidden13 if len(value) >= 5})
    if rules_file.is_file():
        try:
            library = json.loads(rules_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            library = {}
        approved_map = dict(expected_map)
        approved_map["HN"] = "Hà Nội"
        matched = [e for e in (library or {}).get("rules") or []
                   if e.get("kind") == "replace_values"
                   and e.get("column") == _spelling_key("Vung")]
        report.field("K6.library.vung_entry",
                     len(matched) == 1
                     and (matched[0].get("params") or {}).get("map") == approved_map)

    copy_dir = root / "f012-copy"
    copy_dir.mkdir(exist_ok=True)
    for name in names:
        shutil.copy2(sources / name, copy_dir / name)
    result_copy, _, _, _ = _scan_dir(client, server, copy_dir, names)
    report.equal("K6.copy.scan", True, result_copy is not None)
    if result_copy is not None:
        scan_copy = result_copy["scanId"]
        table_copy = next((t for t in result_copy["dataModel"]["tables"]
                           if t["name"] == "ban_hang"), {})
        client.call("/api/large/duplicate-decision", {
            "scanId": scan_copy, "tableId": table_copy.get("tableId"),
            "choice": "drop_identical"})
        _decide_all_cards(report, client, scan_copy, "K6.copy")
        status, listed = client.call("/api/large/rules/list", {"scanId": scan_copy})
        library_rules = [r for r in listed.get("rules") or []
                         if r.get("origin") == "library"]
        report.equal("K6.library.seeded", 1, len(library_rules))
        if library_rules:
            rule = library_rules[0]
            report.equal("K6.library.rule.state", "proposed", rule.get("state"))
            approved_map = dict(expected_map)
            approved_map["HN"] = "Hà Nội"
            report.field("K6.library.rule.map",
                         (rule.get("params") or {}).get("map") == approved_map)


def _json_strings(node: object) -> list[str]:
    """Every string in a JSON-shaped tree (keys and values)."""
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        found = []
        for key, value in node.items():
            found.extend(_json_strings(key))
            found.extend(_json_strings(value))
        return found
    if isinstance(node, list):
        found = []
        for value in node:
            found.extend(_json_strings(value))
        return found
    return []


def check_level7(report, client, server, sources, expected, sources13, expected13,
                 root, grouping_responder, responder, library_dir) -> None:
    server.app.assistant_problem_runner = responder
    names = list(expected["files"])

    # A separate scan exercises the undecided-cards gate; its pass B is
    # superseded by the main scan's pass B started afterwards.
    pending_result, _, _, _ = _scan_dir(client, server, sources, names)
    report.equal("K7.pending.scan", True, pending_result is not None)
    if pending_result is not None:
        pending_scan = pending_result["scanId"]
        table_p = next((t for t in pending_result["dataModel"]["tables"]
                        if t["name"] == "ban_hang"), {})
        client.call("/api/large/duplicate-decision", {
            "scanId": pending_scan, "tableId": table_p.get("tableId"),
            "choice": "drop_identical"})
        _status, started = _cards_start(client, pending_scan)
        job_p = started.get("jobId")
        if job_p:
            _wait_job(client, job_p)
        status, denied = client.call("/api/large/problems", {
            "scanId": pending_scan, "problems": ["bao cao tong quat"]})
        report.equal("K7.problems.cards_pending", "LD_CARDS_PENDING",
                     (denied.get("error") or {}).get("code"))
        report.equal("K7.responder.calls.cards_pending", 0, responder.calls)

    result, _, _, job_id = _scan_dir(client, server, sources, names)
    report.equal("K7.scan.result", True, result is not None)
    if result is None:
        return
    scan_id = result["scanId"]
    model_before = deepcopy(result["dataModel"])
    table12 = next((t for t in result["dataModel"]["tables"]
                    if t["name"] == "ban_hang"), {})
    client.call("/api/large/duplicate-decision", {
        "scanId": scan_id, "tableId": table12.get("tableId"),
        "choice": "drop_identical"})
    cards = _decide_all_cards(report, client, scan_id, "K7")
    report.equal("K7.cards_decided", True, cards is not None)

    # A still-proposed rule must gate problems before the AI is reached.
    status, rule_date = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ngay",
        "kind": "date_normalise"})
    report.equal("K7.rule.date.status", 200, status)
    rule_date_id = rule_date.get("ruleId")
    status, denied = client.call("/api/large/problems", {
        "scanId": scan_id, "problems": ["bao cao tong quat"]})
    report.equal("K7.problems.rules_pending", "LD_RULES_PENDING",
                 (denied.get("error") or {}).get("code"))
    report.equal("K7.responder.calls.rules_pending", 0, responder.calls)
    if rule_date_id:
        client.call("/api/large/rules/edit", {
            "ruleId": rule_date_id, "params": {"target": "date"}})
        client.call("/api/large/rules/approve", {"ruleId": rule_date_id})
    status, rule_vung = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "khach_hang", "column": "Vung",
        "kind": "replace_values"})
    if rule_vung.get("ruleId"):
        client.call("/api/large/rules/approve", {"ruleId": rule_vung["ruleId"]})

    # Approve a Kenh_ban grouping so the Nhom_kenh rule-generated column exists.
    status, proposal = client.call("/api/large/grouping/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Kenh_ban",
        "acknowledged": True})
    report.equal("K7.grouping.propose", 200, status)
    lookup_id = proposal.get("lookupId")
    if lookup_id:
        review_rows = [{"value": row["value"],
                        "group": row.get("group") or "Nhom phu",
                        "state": "approved"} for row in proposal.get("rows") or []]
        client.call("/api/large/grouping/review", {
            "lookupId": lookup_id, "rows": review_rows})
        status, approved = client.call("/api/large/grouping/approve", {
            "lookupId": lookup_id, "groupColumn": "Nhom_kenh"})
        report.equal("K7.grouping.approved", "approved", approved.get("state"))

    # The closed structure package: no cell value, no path, generated column in.
    prompts = ["bao cao doanh thu theo khach",
               "dem so dong giao dich",
               "doanh thu theo nhom kenh"]
    status, body = client.call("/api/large/problems", {
        "scanId": scan_id, "problems": prompts})
    report.equal("K7.problems.status", 200, status)
    report.equal("K7.responder.calls", 3, responder.calls)
    problems = body.get("problems") or []
    report.equal("K7.problems.count", 3, len(problems))
    report.field("K7.problems.shape",
                 all(set(item) == {"problemId", "prompt", "metric", "uses",
                                   "joins", "dropped"} for item in problems))
    report.field("K7.problems.ids",
                 len({item.get("problemId") for item in problems}) == len(problems)
                 and all(str(item.get("problemId") or "").startswith("pb_")
                         for item in problems))
    report.field("K7.problems.prompts",
                 [item.get("prompt") for item in problems] == prompts)

    forbidden: set[str] = set()
    for column in ("Ten_khach", "Vung"):
        forbidden.update(_column_counts(sources / "khach_hang.csv", column))
    forbidden.update(_column_counts(sources / "ban_hang.csv", "Ma_giao_dich"))
    # Short values match whole JSON elements: substring scanning a value like
    # "HN" would false-positive inside ordinary words of the package.
    long_values = {value for value in forbidden if len(value) >= 5}
    short_values = forbidden - long_values
    for index, package in enumerate(responder.requests):
        text = json.dumps(package, ensure_ascii=False)
        report.field(f"K7.package.{index}.keys",
                     set(package) == {"prompt", "tables", "relationships"})
        _value_free(report, f"K7.package.{index}.value_free", text, long_values)
        if short_values:
            report.field(f"K7.package.{index}.short_free",
                         short_values.isdisjoint(set(_json_strings(package))))
        report.field(f"K7.package.{index}.no_path", str(sources) not in text)
        report.field(f"K7.package.{index}.rule_column",
                     any(column.get("name") == "Nhom_kenh"
                         for table in package.get("tables", [])
                         for column in table.get("columns", [])))

    # Filtered scope: the missing column is dropped, never used; generated
    # column survives; joins carry the measured relationship.
    if len(problems) >= 2:
        uses2 = {(item.get("table"), item.get("column"))
                 for item in problems[1].get("uses") or []}
        dropped2 = problems[1].get("dropped") or []
        report.field("K7.problems.dropped",
                     any(item.get("table") == "khach_hang"
                         and item.get("column") == "khong_ton_tai"
                         for item in dropped2))
        report.field("K7.problems.dropped_not_used",
                     ("khach_hang", "khong_ton_tai") not in uses2)
    if problems:
        report.field("K7.problems.joins",
                     all(isinstance(item.get("joins"), list) for item in problems)
                     and len(problems[0].get("joins") or []) >= 1)
    used_pairs = {(item.get("table"), item.get("column"))
                  for item in problems for item in (item.get("uses") or [])}
    expected_used = []
    for table in model_before["tables"]:
        columns = [column["name"] for column in table["columns"]
                   if (table["name"], column["name"]) in used_pairs]
        if table["name"] == "ban_hang" and ("ban_hang", "Nhom_kenh") in used_pairs:
            columns.append("Nhom_kenh")  # rule-generated columns append at the end
        if columns:
            expected_used.append({"table": table["name"], "columns": columns})
    report.field("K7.usedColumns", body.get("usedColumns") == expected_used)
    report.field("K7.usedColumns.no_ghi_chu",
                 all("Ghi_chu" not in entry.get("columns", [])
                     for entry in body.get("usedColumns") or []))

    # Malformed requests are rejected before the responder is called.
    denied = {}
    for label, bad in (("eleven", [f"cau so {index}" for index in range(11)]),
                       ("empty_list", []),
                       ("blank", ["   "]),
                       ("too_long", ["x" * 501]),
                       ("not_list", "mot cau")):
        status, denied = client.call("/api/large/problems", {
            "scanId": scan_id, "problems": bad})
        report.equal(f"K7.problems.invalid.{label}", "INVALID_REQUEST",
                     (denied.get("error") or {}).get("code"))
    report.equal("K7.responder.calls.invalid", 3, responder.calls)
    _value_free(report, "K7.problems.error_free",
                json.dumps(denied, ensure_ascii=False), long_values)

    # Re-calling problems replaces the stored list.
    status, again = client.call("/api/large/problems", {
        "scanId": scan_id, "problems": ["cau thu nhat", "cau thu hai"]})
    report.equal("K7.problems.recall.status", 200, status)
    again_problems = again.get("problems") or []
    report.equal("K7.problems.recall.count", 2, len(again_problems))
    report.equal("K7.responder.calls.recall", 5, responder.calls)
    report.field("K7.problems.recall.replaced",
                 {item.get("problemId") for item in problems}.isdisjoint(
                     item.get("problemId") for item in again_problems))

    # The scan result keeps the original dataModel — generated columns never
    # leak back into it.
    status, fetched = client.call("/api/large/scan/result", {"jobId": job_id})
    report.equal("K7.scan.result_again", 200, status)
    report.field("K7.dataModel.unchanged",
                 fetched.get("dataModel") == model_before)
    report.field("K7.dataModel.no_generated",
                 all(column.get("name") != "Nhom_kenh"
                     for table in (fetched.get("dataModel") or {}).get("tables", [])
                     for column in table.get("columns", [])))

    # A rule change voids the stored problem list for that scan.
    status, spare = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ngay",
        "kind": "date_normalise"})
    report.field("K7.problems.voided",
                 scan_id not in getattr(server.app, "_large_problems", {}))
    if spare.get("ruleId"):
        client.call("/api/large/rules/remove", {"ruleId": spare["ruleId"]})


# --- K8 oracle: re-implements the contract's five steps on the fixtures -----


def _out_type(table_rules, kinds, column):
    """Output schema type for one column: date rule target, else profile kind."""
    for rule in table_rules:
        params = rule.get("params") or {}
        if rule["kind"] == "date_normalise" and params.get("column") == column:
            return "date" if params.get("target") == "date" else "text"
    kind = kinds.get(column)
    return kind if kind in ("number", "date") else "text"


def _oracle_clean(files, result, duplicate_choice, card_choices, rules, used):
    """Apply the five contract steps to fixture rows; `used` None = all cols.

    files: {table_name: Path}; card_choices: {tableId: [(column, to_table,
    to_column, choice)]}; rules: approved rule dicts; used: {table: set} or
    None.  Returns ({table: {"columns", "rows", "added"}},
    {ruleId: {"changed", "unhandled"}}).
    """
    model = result["dataModel"]
    tid_of = {t["name"]: t["tableId"] for t in model["tables"]}
    keys = _key_columns(result)
    kinds = {t["tableId"]: {c["name"]: c["kind"] for c in t["columns"]}
             for t in result["dataProfile"]["tables"]}
    dups = {e["tableId"]: e for e in result["duplicateKeys"]}
    na_targets: dict[str, str] = {}
    for entries in card_choices.values():
        for _col, to_table, to_col, choice in entries:
            if choice == "na":
                na_targets[to_table] = to_col
    out = {}
    rule_stats: dict[str, dict] = {}
    for table in sorted(files):
        path = files[table]
        header, raw_rows = _read_table(path)
        width = len(header)
        tid = tid_of[table]
        keyset = keys.get(tid, set())
        table_rules = sorted((r for r in rules if r.get("table") == table),
                             key=lambda r: r.get("order") or 0)
        created = [c for r in table_rules if r["kind"] == "lookup_column"
                   for c in (r["params"] or {}).get("columns") or []]
        modified = {(r["params"] or {}).get("column")
                    for r in table_rules if r["kind"] != "lookup_column"}
        used_set = set((used or {}).get(table) or ())
        if used is None:
            selected = header + [c for c in created if c not in header]
        else:
            selected = [c for c in header
                        if c in keyset or c in used_set or c in modified]
            selected += [c for c in created if c not in selected]
        types = {c: _out_type(table_rules, kinds.get(tid, {}), c)
                 for c in selected + created}
        lookups = {}
        for rule in table_rules:
            if rule["kind"] != "lookup_column":
                continue
            params = rule["params"]
            if params.get("lookup") is not None:
                lookups[id(rule)] = {
                    (key if isinstance(key, tuple) else (key,)):
                    (val if isinstance(val, list) else [val])
                    for key, val in params["lookup"].items()}
                continue
            from_path = files[params["from"]]
            l_header, l_rows = _read_table(from_path)
            k_idx = [l_header.index(k) for k in params["keys"]]
            c_idx = [l_header.index(c) for c in params["columns"]]
            lookups[id(rule)] = {
                tuple((row[i] if i < len(row) else "") for i in k_idx):
                [(row[i] if i < len(row) else "") for i in c_idx]
                for row in l_rows}
        full_header = header + [c for c in created if c not in header]
        fk = [(header.index(col), choice) for col, _t, _tc, choice
              in card_choices.get(tid, [])]
        duplicate = dups.get(tid)
        dedup = duplicate if duplicate_choice == "drop_identical" and duplicate \
            else None
        key_index = header.index(duplicate["columns"][0]) if dedup else None
        firsts: dict[int, int] = {}
        used_indexes = [full_header.index(c) for c in selected
                        if c in used_set and c not in keyset
                        and types.get(c) == "text"]
        orows = []
        for row in raw_rows:
            row = (row + [""] * width)[:width]
            if dedup:
                near = _hash64(" ".join(row[key_index].strip().split()).casefold())
                mark = _row_fingerprint(row)
                if near in firsts:
                    if firsts[near] == mark:
                        continue
                else:
                    firsts[near] = mark
            skip = False
            for index, choice in fk:
                if row[index].strip():
                    continue
                if choice == "drop":
                    skip = True
                    break
                if choice == "na":
                    row[index] = "Không rõ"
            if skip:
                continue
            extra = []
            for rule in table_rules:
                params = rule.get("params") or {}
                st = rule_stats.setdefault(
                    rule["ruleId"], {"changed": 0, "unhandled": 0})
                if rule["kind"] == "date_normalise":
                    index = header.index(params["column"])
                    cell = row[index].strip()
                    if not cell:
                        continue
                    new, _changed, _unhandled = _apply_date_oracle(cell, params)
                    row[index] = new
                    if _unhandled:
                        st["unhandled"] += 1
                    elif _changed:
                        st["changed"] += 1
                elif rule["kind"] == "replace_values":
                    index = header.index(params["column"])
                    mapping = params.get("map") or {}
                    if row[index].strip() in mapping:
                        new = mapping[row[index].strip()]
                        if new != row[index].strip():
                            st["changed"] += 1
                        row[index] = new
                else:
                    indexes = [header.index(k) for k in params["keys"]]
                    key = tuple(row[i].strip() for i in indexes)
                    found = lookups[id(rule)].get(key)
                    if found is None:
                        st["unhandled"] += 1
                    else:
                        st["changed"] += 1
                    extra += list(found) if found else [""] * len(params["columns"])
            row += extra
            for index in used_indexes:
                if not row[index].strip():
                    row[index] = "N/A"
            orows.append([row[full_header.index(c)] for c in selected])
        added = 0
        if table in na_targets:
            added = 1
            filler = []
            for column in selected:
                if column == na_targets[table] or types.get(column) == "text":
                    filler.append("Không rõ")
                else:
                    filler.append("")
            orows.append(filler)
        out[table] = {"columns": selected, "rows": orows, "added": added}
    return out, rule_stats


def _oracle_totals(entry) -> list:
    """controlTotals for one oracle table: Decimal sums per numeric column."""
    sums: dict[str, Decimal] = {}
    order = []
    for index, column in enumerate(entry["columns"]):
        total = Decimal(0)
        seen = False
        for row in entry["rows"]:
            value = _numeric_cell(row[index].strip())
            if value is not None:
                total += value
                seen = True
        if seen:
            sums[column] = total
            order.append(column)
    return [{"column": c, "sum": _dec_text(sums[c])} for c in order]


def _dest_expect(server, sid, path, code):
    """Error code remember_clean_destination raises, or None on success."""
    from pbip_assistant.coordinator.endpoints.large_clean import (
        remember_clean_destination)
    from pbip_assistant.errors import InputError
    try:
        remember_clean_destination(server.app, sid, str(path))
        return None
    except InputError as exc:
        return exc.code


def _k8_card_choices(result, cards, decided):
    """{tableId: [(column, toTable, toColumn, choice)]} from a decided set."""
    out: dict[str, list] = {}
    for card in cards:
        out.setdefault(card["tableId"], []).append(
            (card["column"], card["toTable"], card["toColumn"],
             decided.get(card["cardId"])))
    return out


def check_level8(report, client, server, sources, expected, sources13, expected13,
                 root, grouping_responder, responder) -> None:
    from pbip_assistant.coordinator.endpoints.large_clean import (
        remember_clean_destination)  # noqa: F401  (see _dest_expect)
    server.app.assistant_problem_runner = responder
    session = server.app.runtime.sessions.authenticate(client.token, touch=False)
    sid = session.session_id
    names = list(expected["files"])
    files12 = {Path(name).stem: sources / name for name in names}

    def source_intact(label):
        report.field(label,
                     server.app.preparation._picked_folders.get(sid)
                     == str(sources))

    # -- gates: cards pending, rules pending, destination checks --------------
    pending, _, _, _ = _scan_dir(client, server, sources, names)
    report.equal("K8.pending.scan", True, pending is not None)
    if pending is not None:
        tid = next((t["tableId"] for t in pending["dataModel"]["tables"]
                    if t["name"] == "ban_hang"), None)
        client.call("/api/large/duplicate-decision", {
            "scanId": pending["scanId"], "tableId": tid,
            "choice": "drop_identical"})
        _s, started = _cards_start(client, pending["scanId"])
        if started.get("jobId"):
            _wait_job(client, started["jobId"])
        status, denied = client.call("/api/large/clean/start", {
            "scanId": pending["scanId"], "mode": "check"})
        report.equal("K8.clean.cards_pending", "LD_CARDS_PENDING",
                     (denied.get("error") or {}).get("code"))

    result, _, _, scan_job = _scan_dir(client, server, sources, names)
    report.equal("K8.scan.result", True, result is not None)
    if result is None:
        return
    scan_id = result["scanId"]
    tid12 = next((t["tableId"] for t in result["dataModel"]["tables"]
                  if t["name"] == "ban_hang"), None)
    client.call("/api/large/duplicate-decision", {
        "scanId": scan_id, "tableId": tid12, "choice": "drop_identical"})
    cards = _decide_all_cards(report, client, scan_id, "K8")
    report.equal("K8.cards_decided", True, cards is not None)

    status, rule_date = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Ngay",
        "kind": "date_normalise"})
    rule_date_id = rule_date.get("ruleId")
    status, denied = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "check"})
    report.equal("K8.clean.rules_pending", "LD_RULES_PENDING",
                 (denied.get("error") or {}).get("code"))
    if rule_date_id:
        client.call("/api/large/rules/edit", {
            "ruleId": rule_date_id, "params": {"target": "date"}})
        client.call("/api/large/rules/approve", {"ruleId": rule_date_id})
    status, rule_vung = client.call("/api/large/rules/propose", {
        "scanId": scan_id, "table": "khach_hang", "column": "Vung",
        "kind": "replace_values"})
    if rule_vung.get("ruleId"):
        vung_map = dict((rule_vung.get("params") or {}).get("map") or {})
        vung_map["HN"] = "Hà Nội"
        client.call("/api/large/rules/edit", {
            "ruleId": rule_vung["ruleId"], "params": {"map": vung_map}})
        client.call("/api/large/rules/approve", {"ruleId": rule_vung["ruleId"]})
    status, proposal = client.call("/api/large/grouping/propose", {
        "scanId": scan_id, "table": "ban_hang", "column": "Kenh_ban",
        "acknowledged": True})
    if proposal.get("lookupId"):
        client.call("/api/large/grouping/review", {
            "lookupId": proposal["lookupId"],
            "rows": [{"value": r["value"], "group": r.get("group") or "Nhom phu",
                      "state": "approved"}
                     for r in proposal.get("rows") or []]})
        client.call("/api/large/grouping/approve", {
            "lookupId": proposal["lookupId"], "groupColumn": "Nhom_kenh"})
    status, problems = client.call("/api/large/problems", {
        "scanId": scan_id,
        "problems": ["doanh thu theo khach", "so giao dich",
                     "doanh thu theo nhom kenh"]})
    report.equal("K8.problems.status", 200, status)

    status, denied = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "write"})
    report.equal("K8.clean.no_dest", "LD_DEST_INVALID",
                 (denied.get("error") or {}).get("code"))

    # Destination rejections; the harness destination always lives under root.
    bad_foreign = root / "k8-foreign"
    bad_foreign.mkdir()
    (bad_foreign / "stray.txt").write_text("x", encoding="utf-8")
    bad_marked = root / "k8-marked"
    bad_marked.mkdir()
    (bad_marked / ".local-data-copilot-clean").write_text(
        json.dumps({"cleanId": "cln_seed"}), encoding="utf-8")
    (bad_marked / "stray.txt").write_text("x", encoding="utf-8")
    cases = (("same", sources, "LD_DEST_INVALID"),
             ("child", sources / "sub", "LD_DEST_INVALID"),
             ("parent", sources.parent, "LD_DEST_INVALID"),
             ("foreign", bad_foreign, "LD_DEST_NOT_EMPTY"),
             ("marked_foreign", bad_marked, "LD_DEST_NOT_EMPTY"))
    (sources / "sub").mkdir(exist_ok=True)
    try:
        for label, path, code in cases:
            report.equal(f"K8.dest.{label}", code,
                         _dest_expect(server, sid, path, code))
            source_intact(f"K8.dest.{label}.source")
    finally:
        (sources / "sub").rmdir()
    dest = root / "k8-dest"
    dest.mkdir()
    report.field("K8.dest.under_tmp", dest.is_relative_to(root))
    report.equal("K8.dest.ok", None, _dest_expect(server, sid, dest, None))
    source_intact("K8.dest.source_unchanged")

    # -- oracle + check mode --------------------------------------------------
    status, listed = client.call("/api/large/rules/list", {"scanId": scan_id})
    rules = [r for r in listed.get("rules") or [] if r.get("state") == "approved"]
    status, cards_body = client.call("/api/large/cards/result", {
        "jobId": getattr(server.app, "_large_cards", {}).get(scan_id, {}).get("jobId")})
    decided = {card["cardId"]: card["decision"]
               for card in cards_body.get("cards") or []}
    card_choices = _k8_card_choices(result, cards_body.get("cards") or [], decided)
    used = {entry["table"]: set(entry["columns"])
            for entry in (problems.get("usedColumns") or [])}
    oracle, oracle_stats = _oracle_clean(
        files12, result, "drop_identical", card_choices, rules, used)

    status, started = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "check"})
    report.equal("K8.clean.check.start", 200, status)
    job_check = started.get("jobId")
    if job_check:
        final, _ = _wait_job(client, job_check)
        report.equal("K8.clean.check.state", "done", final.get("state"))
        status, check_result = client.call("/api/large/clean/result",
                                           {"jobId": job_check})
        report.equal("K8.clean.check.result", 200, status)
        report.field("K8.clean.check.no_files", not any(dest.iterdir()))
        tables = {e["table"]: e for e in check_result.get("tables") or []}
        by_id = {r["ruleId"]: r for r in check_result.get("rules") or []}
        ban_hang = tables.get("ban_hang") or {}
        report.equal("K8.check.rowsOut", len(oracle["ban_hang"]["rows"]),
                     ban_hang.get("rowsOut"))
        report.equal("K8.check.rowsAdded", oracle["khach_hang"]["added"],
                     (tables.get("khach_hang") or {}).get("rowsAdded"))
        date_rule = next((r for r in rules if r["kind"] == "date_normalise"), {})
        vung_rule = next((r for r in rules
                          if r.get("table") == "khach_hang"
                          and r["kind"] == "replace_values"), {})
        date_stats = oracle_stats.get(date_rule.get("ruleId"), {})
        vung_stats = oracle_stats.get(vung_rule.get("ruleId"), {})
        report.equal("K8.check.date.changed", date_stats.get("changed"),
                     (by_id.get(date_rule.get("ruleId")) or {}).get("rowsChanged"))
        report.equal("K8.check.date.unhandled", date_stats.get("unhandled"),
                     (by_id.get(date_rule.get("ruleId")) or {}).get("rowsUnhandled"))
        report.equal("K8.check.vung.changed", vung_stats.get("changed"),
                     (by_id.get(vung_rule.get("ruleId")) or {}).get("rowsChanged"))
        report.field("K8.check.totals",
                     ban_hang.get("controlTotals")
                     == _oracle_totals(oracle["ban_hang"]))
        report.field("K8.check.passC",
                     isinstance((check_result.get("passC") or {}).get("elapsedSeconds"),
                                (int, float))
                     and isinstance((check_result.get("passC") or {}).get("peakMemoryBytes"), int))
        print(f"MEASURE passC.elapsedSeconds={(check_result.get('passC') or {}).get('elapsedSeconds')} "
              f"passC.peakMemoryBytes={(check_result.get('passC') or {}).get('peakMemoryBytes')}")
        _value_free(report, "K8.check.no_path",
                    json.dumps(check_result, ensure_ascii=False),
                    {str(dest), str(sources)})

    # -- write mode: files read back and verified ------------------------------
    write1 = write2 = {}
    second_hashes: dict = {}
    status, started = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "write"})
    report.equal("K8.clean.write.start", 200, status)
    job_w1 = started.get("jobId")
    if job_w1:
        final, _ = _wait_job(client, job_w1)
        report.equal("K8.clean.write.state", "done", final.get("state"))
        status, write1 = client.call("/api/large/clean/result",
                                     {"jobId": job_w1})
        report.equal("K8.clean.write.result", 200, status)
    expected_names = {f"{t}_sach.csv" for t in files12}
    expected_names |= {"schema.json", "doi_chieu.json", "mo_hinh.json",
                       ".local-data-copilot-clean"}
    report.field("K8.write.files_exact",
                 {p.name for p in dest.iterdir()} == expected_names)
    print(f"MEASURE clean.totalBytes={sum(p.stat().st_size for p in dest.iterdir() if p.is_file())}")

    def read_clean(table):
        path = dest / f"{table}_sach.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
        return rows[0], rows[1:]

    iso_re = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    for table, entry in oracle.items():
        if not (dest / f"{table}_sach.csv").is_file():
            continue
        got_header, got_rows = read_clean(table)
        report.field(f"K8.write.{table}.rows",
                     got_header == entry["columns"] and got_rows == entry["rows"])
    first_hashes = {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
    if (dest / "ban_hang_sach.csv").is_file() \
            and (dest / "khach_hang_sach.csv").is_file():
        header_b, rows_b = read_clean("ban_hang")
        idx = {c: i for i, c in enumerate(header_b)}
        report.equal("K8.write.ngay_iso", 0,
                     sum(1 for r in rows_b if not iso_re.match(r[idx["Ngay"]])))
        header_k, rows_k = read_clean("khach_hang")
        idx_k = {c: i for i, c in enumerate(header_k)}
        report.equal("K8.write.vung_left", 0,
                     sum(1 for r in rows_k
                         if r[idx_k["Vung"]] in ("HN", "ha noi")))
        na_idx = oracle["ban_hang"]["columns"].index("Ma_khach")
        expected_na = sum(1 for r in oracle["ban_hang"]["rows"]
                          if r[na_idx] == "Không rõ")
        report.equal("K8.write.na_rows", expected_na,
                     sum(1 for r in rows_b
                         if r[idx["Ma_khach"]] == "Không rõ"))
        report.field("K8.write.nhom_kenh",
                     "Nhom_kenh" in idx
                     and all(r[idx["Nhom_kenh"]] for r in rows_b))
        report.field("K8.write.no_ghi_chu", "Ghi_chu" not in header_b)
    try:
        schema = json.loads((dest / "schema.json").read_text(encoding="utf-8"))
        mapping = schema.get("files", {}).get("ban_hang_sach.csv") or []
        ngay = next((c for c in mapping if c.get("name") == "Ngay"), {})
        report.equal("K8.write.schema.ngay", "date", ngay.get("type"))
    except (OSError, json.JSONDecodeError):
        report.field("K8.write.schema.ngay", False)
    try:
        mirror = json.loads((dest / "doi_chieu.json").read_text(encoding="utf-8"))
        report.field("K8.write.mirror.rulesHash",
                     mirror.get("rulesHash") == write1.get("rulesHash"))
        report.field("K8.write.mirror.tables",
                     mirror.get("tables") == write1.get("tables"))
        report.field("K8.write.mirror.rules",
                     mirror.get("rules") == write1.get("rules"))
        report.field("K8.write.mirror.hashes",
                     all(first_hashes.get(name) == sha
                         for name, sha in (mirror.get("files") or {}).items()))
    except (OSError, json.JSONDecodeError, AttributeError):
        report.field("K8.write.mirror", False)
    _value_free(report, "K8.write.no_path",
                json.dumps(write1, ensure_ascii=False),
                {str(dest), str(sources)})

    # -- mo_hinh.json (contract 014 "Bước 8 (bổ sung)") -----------------------
    model_path = dest / "mo_hinh.json"
    report.field("K8.model.exists", model_path.is_file())
    try:
        model_doc = json.loads(model_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        model_doc = None
    report.field("K8.model.valid_json", isinstance(model_doc, dict))
    if isinstance(model_doc, dict):
        marker = json.loads((dest / ".local-data-copilot-clean")
                            .read_text(encoding="utf-8"))
        report.equal("K8.model.schemaVersion", 1,
                     model_doc.get("schemaVersion"))
        report.equal("K8.model.cleanId", marker.get("cleanId"),
                     model_doc.get("cleanId"))
        report.equal("K8.model.rulesHash", write1.get("rulesHash"),
                     model_doc.get("rulesHash"))
        report.field("K8.model.top_keys",
                     set(model_doc) == {"schemaVersion", "cleanId",
                                        "rulesHash", "tables",
                                        "relationships", "problems"})
        by_name = {t["name"]: t for t in result["dataModel"]["tables"]}
        by_id = {t["tableId"]: t for t in result["dataModel"]["tables"]}
        try:
            schema_files = (json.loads((dest / "schema.json")
                                       .read_text(encoding="utf-8"))
                            .get("files") or {})
        except (OSError, json.JSONDecodeError):
            schema_files = {}
        exp_tables = []
        for table in files12:
            entry = by_name.get(table) or {}
            file_name = f"{table}_sach.csv"
            _header, clean_rows = read_clean(table)
            exp_tables.append({
                "table": table, "file": file_name,
                "kind": entry.get("kind"),
                "keys": list((entry.get("grain") or {}).get("keys") or []),
                "rows": len(clean_rows),
                "columns": schema_files.get(file_name)})
        report.field("K8.model.tables",
                     model_doc.get("tables") == exp_tables)
        clean_headers = {}
        for table in files12:
            clean_headers[table] = set(read_clean(table)[0])
        decided_choice = {}
        for card in (cards_body.get("cards") or []):
            decided_choice[(card.get("tableId"), card.get("column"))] = \
                decided.get(card.get("cardId"))
        exp_rels = []
        for rel in result["dataModel"]["relationships"]:
            if rel["status"] != "measured" or len(rel["fromColumns"]) != 1:
                continue
            from_name = by_id[rel["fromTable"]]["name"]
            to_name = by_id[rel["toTable"]]["name"]
            if rel["fromColumns"][0] not in clean_headers.get(from_name, set()) \
                    or rel["toColumns"][0] not in clean_headers.get(to_name,
                                                                    set()):
                continue
            choice = decided_choice.get(
                (rel["fromTable"], rel["fromColumns"][0]))
            exp_rels.append({"fromTable": from_name,
                             "fromColumn": rel["fromColumns"][0],
                             "toTable": to_name,
                             "toColumn": rel["toColumns"][0],
                             "cardChoice": choice})
        report.field("K8.model.relationships",
                     model_doc.get("relationships") == exp_rels)
        exp_problems = [{"problemId": p.get("problemId"),
                         "prompt": p.get("prompt"),
                         "metric": p.get("metric"),
                         "uses": p.get("uses")}
                        for p in (problems.get("problems") or [])]
        report.field("K8.model.problems",
                     model_doc.get("problems") == exp_problems)
        report.field("K8.model.element_keys",
                     all(set(t) == {"table", "file", "kind", "keys", "rows",
                                    "columns"} for t in
                         model_doc.get("tables") or [])
                     and all(set(c) == {"name", "type"} for t in
                             model_doc.get("tables") or [] for c in
                             t.get("columns") or [])
                     and all(set(r) == {"fromTable", "fromColumn", "toTable",
                                        "toColumn", "cardChoice"} for r in
                             model_doc.get("relationships") or [])
                     and all(set(p) == {"problemId", "prompt", "metric",
                                        "uses"} for p in
                             model_doc.get("problems") or [])
                     and all(set(u) == {"table", "column"} for p in
                             model_doc.get("problems") or [] for u in
                             p.get("uses") or []))
        report.field("K8.model.no_joins_dropped",
                     all("joins" not in p and "dropped" not in p for p in
                         model_doc.get("problems") or []))
        model_text = model_path.read_text(encoding="utf-8")
        _value_free(report, "K8.model.no_path", model_text,
                    {str(dest), str(sources)})
        forbidden: set[str] = set()
        for column in ("Ten_khach", "Vung"):
            forbidden.update(
                _column_counts(sources / "khach_hang.csv", column))
        forbidden.update(
            _column_counts(sources / "ban_hang.csv", "Ma_giao_dich"))
        long_values = {value for value in forbidden if len(value) >= 5}
        short_values = forbidden - long_values
        _value_free(report, "K8.model.no_values", model_text, long_values)
        if short_values:
            report.field("K8.model.no_values_short",
                         short_values.isdisjoint(
                             set(_json_strings(model_doc))))
        try:
            mirror_files = (json.loads((dest / "doi_chieu.json")
                                       .read_text(encoding="utf-8"))
                            .get("files") or {})
        except (OSError, json.JSONDecodeError):
            mirror_files = {}
        report.field("K8.model.mirror_hash",
                     mirror_files.get("mo_hinh.json")
                     == file_hash(model_path))

    # Second write into the marked destination: same files byte-for-byte.
    status, started = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "write"})
    job_w2 = started.get("jobId")
    report.equal("K8.rewrite.start", 200, status)
    if job_w2:
        _wait_job(client, job_w2)
        status, write2 = client.call("/api/large/clean/result",
                                     {"jobId": job_w2})
        report.equal("K8.rewrite.result", 200, status)
        second_hashes = {p.name: file_hash(p) for p in dest.iterdir()
                         if p.is_file()}
        diff = {name for name in first_hashes
                if name not in (".local-data-copilot-clean", "mo_hinh.json",
                                "doi_chieu.json")
                and first_hashes[name] != second_hashes.get(name)}
        report.field("K8.rewrite.identical", not diff)
        report.field("K8.rewrite.cleanId_differs",
                     write2.get("cleanId") != write1.get("cleanId"))
        try:
            model_doc2 = json.loads((dest / "mo_hinh.json")
                                    .read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            model_doc2 = None
        strip = lambda doc: {k: v for k, v in (doc or {}).items()
                             if k != "cleanId"}  # noqa: E731
        report.field("K8.model.rewrite_same",
                     isinstance(model_doc, dict)
                     and isinstance(model_doc2, dict)
                     and strip(model_doc) == strip(model_doc2))

    # Cancel mid-pass: no new files, no leftover temp subdir, old bytes intact.
    status, started = client.call("/api/large/clean/start", {
        "scanId": scan_id, "mode": "write"})
    job_w3 = started.get("jobId")
    report.equal("K8.cancel.start", 200, status)
    if job_w3:
        deadline = time.perf_counter() + 60
        cancelled = False
        while time.perf_counter() < deadline:
            _s, status_body = client.call("/api/large/scan/status",
                                          {"jobId": job_w3})
            if status_body.get("state") not in ("queued", "running"):
                break
            if (status_body.get("rowsRead") or 0) > 10000:
                _s, cancel_body = client.call("/api/large/scan/cancel",
                                              {"jobId": job_w3})
                cancelled = cancel_body.get("state") == "cancelled"
                break
        _wait_job(client, job_w3)
        _s, status_body = client.call("/api/large/scan/status",
                                      {"jobId": job_w3})
        report.equal("K8.cancel.state", "cancelled", status_body.get("state"))
        report.field("K8.cancel.was_running", cancelled)
        # scan/cancel flips the state before the worker finishes tearing down
        # its temp subdir; wait briefly for the cleanup to settle.
        deadline = time.perf_counter() + 10
        leftover = []
        while time.perf_counter() < deadline:
            leftover = [p.name for p in dest.iterdir()
                        if p.name.startswith(".ldc-tmp-")]
            if not leftover:
                break
            time.sleep(0.1)
        report.field("K8.cancel.no_tmp", not leftover)
        now_hashes = {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
        report.field("K8.cancel.old_files_intact",
                     now_hashes == second_hashes)

    # A card decision change voids the stored pass-C result.
    if cards and job_w2:
        client.call("/api/large/cards/decide", {
            "scanId": scan_id, "cardId": cards[0]["cardId"], "choice": "drop"})
        status, stale = client.call("/api/large/clean/result",
                                    {"jobId": job_w2})
        report.equal("K8.clean.stale", "LD_CLEAN_STALE",
                     (stale.get("error") or {}).get("code"))
        client.call("/api/large/cards/decide", {
            "scanId": scan_id, "cardId": cards[0]["cardId"], "choice": "na"})

    # 015: a two-sheet workbook walks steps 1-8 with no rules.  It runs after
    # the last F012-S write but before the F013 copy's writes so the copy's
    # write-mode pass C stays the last one that _pbi_write_scan (K9/K10)
    # picks up; its destination pick is overwritten by the F013 section's
    # own pick, and no source_intact assertion runs after this point.
    check_multi_sheet_flow(report, client, server, sources, root)

    # -- F013-X: lookup unhandled, drop card, empty-date handling --------------
    names13 = list(F013_SOURCE_NAMES)
    files13 = {Path(name).stem: sources13 / name for name in names13}
    result13, _, _, _ = _scan_dir(client, server, sources13, names13)
    report.equal("K8.scan13.result", True, result13 is not None)
    if result13 is not None:
        scan13 = result13["scanId"]
        status, started = _cards_start(client, scan13)
        job13 = started.get("jobId")
        if job13:
            _wait_job(client, job13)
            _s, body13 = client.call("/api/large/cards/result",
                                     {"jobId": job13})
            for card in body13.get("cards") or []:
                client.call("/api/large/cards/decide", {
                    "scanId": scan13, "cardId": card["cardId"],
                    "choice": "drop"})
        finding = _find_finding(result13, "DQ_DATE_AS_TEXT", "don_phu",
                                "Ngay_giao")
        rule13_id = None
        if finding:
            _s, rule13 = client.call("/api/large/rules/propose", {
                "scanId": scan13, "findingId": finding["id"]})
            rule13_id = rule13.get("ruleId")
        if rule13_id:
            client.call("/api/large/rules/edit", {
                "ruleId": rule13_id, "params": {"target": "date"}})
            client.call("/api/large/rules/edit", {
                "ruleId": rule13_id, "params": {"order": "dmy"}})
            client.call("/api/large/rules/approve", {"ruleId": rule13_id})
        _s, lookup13 = client.call("/api/large/rules/lookup", {
            "scanId": scan13, "table": "don_phu", "keys": ["SKU", "Thang"],
            "from": "gia_von", "columns": ["Gia_von"]})
        if lookup13.get("ruleId"):
            client.call("/api/large/rules/approve",
                        {"ruleId": lookup13["ruleId"]})
        dest13 = root / "k8-dest13"
        dest13.mkdir()
        _dest_expect(server, sid, dest13, None)
        status, started = client.call("/api/large/clean/start", {
            "scanId": scan13, "mode": "check"})
        job_c13 = started.get("jobId")
        report.equal("K8.f013.check.start", 200, status)
        if job_c13:
            _wait_job(client, job_c13)
            _s, res13 = client.call("/api/large/clean/result",
                                    {"jobId": job_c13})
            tables13 = {e["table"]: e for e in res13.get("tables") or []}
            report.equal("K8.f013.rowsOut", 4997,
                         (tables13.get("don_phu") or {}).get("rowsOut"))
            by_rule = {r["ruleId"]: r for r in res13.get("rules") or []}
            date13 = by_rule.get(rule13_id) or {}
            report.equal("K8.f013.date.unhandled", 4,
                         date13.get("rowsUnhandled"))
            expected_shapes = [
                {"shape": shape, "rows": 1} for shape in sorted(
                    _cell_shape(value) for value in
                    ("chua ro", "khong ro", "tam hoan", "sap co"))]
            report.equal("K8.f013.date.shapes", expected_shapes,
                         date13.get("unhandledShapes"))
            lookup13r = by_rule.get(lookup13.get("ruleId")) or {}
            report.equal("K8.f013.lookup.unhandled", 6,
                         lookup13r.get("rowsUnhandled"))

        # An old-version destination (marker + tool files, no mo_hinh.json)
        # is still accepted for a new write; scan13 stated no problems so
        # the model file's `problems` must be []. Must run while scan13's
        # scan job is still registered — a later scan evicts it.
        dest_old = root / "k8-dest-legacy"
        dest_old.mkdir()
        (dest_old / ".local-data-copilot-clean").write_text(
            json.dumps({"cleanId": "cln_old"}), encoding="utf-8")
        (dest_old / "schema.json").write_text("{}", encoding="utf-8")
        (dest_old / "doi_chieu.json").write_text("{}", encoding="utf-8")
        (dest_old / "don_phu_sach.csv").write_text("x", encoding="utf-8")
        _dest_expect(server, sid, dest_old, None)
        status, started = client.call("/api/large/clean/start",
                                      {"scanId": scan13, "mode": "write"})
        report.equal("K8.model.legacy_dest.start", 200, status)
        jold = started.get("jobId")
        if jold:
            _wait_job(client, jold)
            status, res_old = client.call("/api/large/clean/result",
                                          {"jobId": jold})
            report.equal("K8.model.legacy_dest.result", 200, status)
            try:
                doc_old = json.loads((dest_old / "mo_hinh.json")
                                     .read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                doc_old = None
            report.field("K8.model.problems_empty",
                         isinstance(doc_old, dict)
                         and doc_old.get("problems") == [])
        _dest_expect(server, sid, dest, None)

    # F013-X copy with blanked cells: empty date cells stay uncounted, the
    # usedColumns step writes N/A for text and keeps numeric empties.
    copy13 = root / "f013x-copy"
    copy13.mkdir()
    for name in names13:
        shutil.copy2(sources13 / name, copy13 / name)
    edit_rows = {100: {"Ngay_giao": ""}, 101: {"Ngay_giao": ""},
                 102: {"Thang": ""}, 103: {"Thang": ""},
                 104: {"So_luong": ""}, 105: {"So_luong": ""},
                 106: {"Ngay_giao": "2024-03-05T10:20:30"}}
    _don_phu_copy(copy13, sources13, edit_rows)
    class DonPhuResponder:
        calls = 0
        def __call__(self, request):
            self.calls += 1
            return {"metric": "t",
                    "uses": [{"table": "don_phu", "column": "Thang"},
                             {"table": "don_phu", "column": "So_luong"}]}
    responder13 = DonPhuResponder()
    server.app.assistant_problem_runner = responder13
    files13c = {Path(name).stem: copy13 / name for name in names13}
    result_c, _, _, _ = _scan_dir(client, server, copy13, names13)
    report.equal("K8.copy13.scan", True, result_c is not None)
    if result_c is not None:
        sc = result_c["scanId"]
        _s, started = _cards_start(client, sc)
        jc = started.get("jobId")
        if jc:
            _wait_job(client, jc)
            _s, bc = client.call("/api/large/cards/result", {"jobId": jc})
            for card in bc.get("cards") or []:
                client.call("/api/large/cards/decide", {
                    "scanId": sc, "cardId": card["cardId"], "choice": "drop"})
        finding_c = _find_finding(result_c, "DQ_DATE_AS_TEXT", "don_phu",
                                  "Ngay_giao")
        rid = None
        if finding_c:
            _s, rc = client.call("/api/large/rules/propose", {
                "scanId": sc, "findingId": finding_c["id"]})
            rid = rc.get("ruleId")
        if rid:
            client.call("/api/large/rules/edit",
                        {"ruleId": rid, "params": {"target": "date"}})
            client.call("/api/large/rules/edit",
                        {"ruleId": rid, "params": {"order": "dmy"}})
            client.call("/api/large/rules/approve", {"ruleId": rid})
        _s, lk = client.call("/api/large/rules/lookup", {
            "scanId": sc, "table": "don_phu", "keys": ["SKU", "Thang"],
            "from": "gia_von", "columns": ["Gia_von"]})
        if lk.get("ruleId"):
            client.call("/api/large/rules/approve", {"ruleId": lk["ruleId"]})
        client.call("/api/large/problems", {
            "scanId": sc, "problems": ["thang va so luong"]})
        dest_c = root / "k8-dest-copy"
        dest_c.mkdir()
        _dest_expect(server, sid, dest_c, None)
        _s, started = client.call("/api/large/clean/start", {
            "scanId": sc, "mode": "write"})
        jcw = started.get("jobId")
        if jcw:
            _wait_job(client, jcw)
            _s, res_c = client.call("/api/large/clean/result", {"jobId": jcw})
            by_rule = {r["ruleId"]: r for r in res_c.get("rules") or []}
            date_c = by_rule.get(rid) or {}
            report.equal("K8.copy13.date.unhandled", 4,
                         date_c.get("rowsUnhandled"))
            if (dest_c / "don_phu_sach.csv").is_file():
                with (dest_c / "don_phu_sach.csv").open(
                        encoding="utf-8-sig", newline="") as stream:
                    got = list(csv.reader(stream))
                header_c, rows_c = got[0], got[1:]
                ic = {c: i for i, c in enumerate(header_c)}
                if "Thang" in ic:
                    report.equal("K8.copy13.na_text", 2,
                                 sum(1 for r in rows_c
                                     if r[ic["Thang"]] == "N/A"))
                if "So_luong" in ic:
                    report.equal("K8.copy13.num_blank", 2,
                                 sum(1 for r in rows_c
                                     if not r[ic["So_luong"]].strip()))
                if "Ngay_giao" in ic:
                    report.equal("K8.copy13.date_blank", 2,
                                 sum(1 for r in rows_c
                                     if not r[ic["Ngay_giao"]].strip()))
                    report.field("K8.copy13.datetime",
                                 any(r[ic["Ngay_giao"]] == "2024-03-05"
                                     for r in rows_c))
    server.app.assistant_problem_runner = responder

    # No leftover temp artifacts anywhere the pass touched.
    stray = [p.name for base in (root, sources, sources13)
             for p in base.iterdir()
             if p.name.startswith(".ldc-tmp-") or p.name.startswith("f013-")
             and p.suffix == ".sqlite"]
    report.field("K8.no_leftovers", not stray)


def check_multi_sheet_flow(report, client, server, sources, root) -> None:
    """K8.sheet.*: catalogue + facts as two sheets of one workbook."""
    sid = server.app.runtime.sessions.authenticate(
        client.token, touch=False).session_id
    book = [
        ("Danh_muc", [["Ma_danh_muc", "Ten_danh_muc", "Khu_vuc"]]
         + [[f"DM{i:02d}", f"danh muc {i}", "A"] for i in range(1, 21)]),
        ("Giao_dich", [["Ma_giao_dich", "Ma_danh_muc", "So_tien"]]
         + [[f"GD{i:04d}", f"DM{(i - 1) % 20 + 1:02d}", str(i * 1000)]
            for i in range(1, 61)]),
    ]
    src_dir = root / "k8sheet-src"
    src_dir.mkdir(exist_ok=True)
    path = src_dir / "kho.xlsx"
    _write_xlsx_multi(path, book)
    digest = file_hash(path)

    result, _, _, _job = _scan_dir(client, server, src_dir, ["kho.xlsx"])
    report.equal("K8.sheet.scan", True, result is not None)
    if result is None:
        return
    scan_id = result["scanId"]
    report.equal("K8.sheet.tables", ["Danh_muc", "Giao_dich"],
                 sorted(t.get("name") for t in result["dataModel"]["tables"]))
    rel = next((r for r in result["dataModel"]["relationships"]
                if r.get("fromColumns") == ["Ma_danh_muc"]
                and r.get("toColumns") == ["Ma_danh_muc"]), {})
    report.equal("K8.sheet.rel.status", "measured", rel.get("status"))
    report.equal("K8.sheet.rel.matched", 60, rel.get("matched"))
    report.equal("K8.sheet.rel.total", 60, rel.get("total"))

    for entry in result.get("duplicateKeys") or []:
        client.call("/api/large/duplicate-decision", {
            "scanId": scan_id, "tableId": entry["tableId"],
            "choice": "drop_identical"})
    status, started = _cards_start(client, scan_id)
    job = started.get("jobId") if status == 200 else None
    report.equal("K8.sheet.cards", True, bool(job))
    if job:
        final, _ = _wait_job(client, job)
        report.equal("K8.sheet.cards.state", "done", final.get("state"))
        status, cards_body = client.call("/api/large/cards/result",
                                         {"jobId": job})
        for card in cards_body.get("cards") or []:
            client.call("/api/large/cards/decide", {
                "scanId": scan_id, "cardId": card["cardId"], "choice": "na"})

    dest = root / "k8sheet-dest"
    dest.mkdir()
    report.equal("K8.sheet.dest", None, _dest_expect(server, sid, dest, None))
    status, started = client.call("/api/large/clean/start",
                                  {"scanId": scan_id, "mode": "write"})
    job = started.get("jobId") if status == 200 else None
    report.equal("K8.sheet.clean.start", True, bool(job))
    if job:
        final, _ = _wait_job(client, job)
        report.equal("K8.sheet.clean.state", "done", final.get("state"))
        status, _written = client.call("/api/large/clean/result",
                                       {"jobId": job})
        report.equal("K8.sheet.clean.result", 200, status)

    expected_files = {"Danh_muc_sach.csv", "Giao_dich_sach.csv", "schema.json",
                      "doi_chieu.json", "mo_hinh.json",
                      ".local-data-copilot-clean"}
    report.field("K8.sheet.files",
                 {p.name for p in dest.iterdir()} == expected_files)
    for name, rows in book:
        clean_path = dest / f"{name}_sach.csv"
        _header, out_rows = _read_table(clean_path) \
            if clean_path.is_file() else ([], [])
        report.equal(f"K8.sheet.{name}.rows", rows[1:], out_rows)
    doc = {}
    if (dest / "mo_hinh.json").is_file():
        doc = json.loads((dest / "mo_hinh.json").read_text(encoding="utf-8"))
    schema = {}
    if (dest / "schema.json").is_file():
        schema = json.loads((dest / "schema.json").read_text(encoding="utf-8"))
    mirror = {}
    if (dest / "doi_chieu.json").is_file():
        mirror = json.loads((dest / "doi_chieu.json").read_text(
            encoding="utf-8"))
    report.field("K8.sheet.mohinh.tables",
                 {"Danh_muc", "Giao_dich"}
                 <= {t.get("table") for t in doc.get("tables") or []})
    report.field("K8.sheet.mohinh.relationship",
                 any(r.get("fromTable") == "Giao_dich"
                     and r.get("toTable") == "Danh_muc"
                     for r in doc.get("relationships") or []))
    report.field("K8.sheet.schema.tables",
                 {"Danh_muc_sach.csv", "Giao_dich_sach.csv"}
                 <= set(schema.get("files") or {}))
    report.field("K8.sheet.doichieu.files",
                 {"Danh_muc_sach.csv", "Giao_dich_sach.csv"}
                 <= set((mirror.get("files") or {}).keys()))
    report.equal("K8.sheet.source_intact", digest, file_hash(path))


# -- K9: model build core over the CLI and the scripted MCP (feature 014) ----

_FAKE_MCP = Path(__file__).parent / "fake_pbi_mcp.py"
_REPO_ROOT = Path(__file__).resolve().parent.parent

_K9_M_TYPES = {"text": "type text", "number": "type number",
               "date": "type date"}
_K9_DATE_RE = re.compile(r"^(\d{4})-\d{2}-\d{2}$|^\d{2}/\d{2}/(\d{4})$")
_K9_WRITE_TOOLS = {
    "fake_upsert_parameter", "fake_upsert_table",
    "fake_upsert_calculated_table", "fake_mark_date_table",
    "fake_upsert_relationship", "fake_set_annotation", "fake_refresh",
    "fake_run_dax", "fake_upsert_measure"}


def _k9_quoted(text: str) -> str:
    """M/DAX string literal: double the inner quotes."""
    return '"' + text.replace('"', '""') + '"'


def _k9_dax_table(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def _k9_dax_column(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


_K9_CALENDAR_COLS = [("Date", "date"), ("Year", "number"),
                     ("Quarter", "text"), ("Month", "number"),
                     ("MonthName", "text"), ("Day", "number")]


def _k9_m_query(file_name: str, columns: list) -> str:
    """The fixed per-table M query of the step-9 contract."""
    typed = ", ".join(
        "{" + _k9_quoted(c["name"]) + ", " + _K9_M_TYPES[c["type"]] + "}"
        for c in columns)
    return (
        "let\n"
        "  Source = Csv.Document(File.Contents(CleanDataFolder & "
        + _k9_quoted("\\" + file_name)
        + "), [Delimiter=\",\", Columns=" + str(len(columns))
        + ", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),\n"
        "  Promoted = Table.PromoteHeaders(Source, "
        "[PromoteAllScalars=true]),\n"
        "  Typed = Table.TransformColumnTypes(Promoted, {" + typed
        + "}, \"en-US\")\n"
        "in\n"
        "  Typed")


def _k9_calendar_dax(year_from: int, year_to: int) -> str:
    return ("ADDCOLUMNS(CALENDAR(DATE(" + str(year_from) + ",1,1), DATE("
            + str(year_to) + ",12,31)), \"Year\", YEAR([Date]), "
            "\"Quarter\", \"Q\" & ROUNDUP(MONTH([Date])/3,0), \"Month\", "
            "MONTH([Date]), \"MonthName\", FORMAT([Date],\"MMMM\"), "
            "\"Day\", DAY([Date]))")


def _k9_reconcile_query(table: str, totals_cols: list) -> str:
    parts = ['"rows"', "COUNTROWS(" + _k9_dax_table(table) + ")"]
    for col in totals_cols:
        parts += [_k9_quoted(col),
                  "SUM(" + _k9_dax_table(table) + _k9_dax_column(col) + ")"]
    return "EVALUATE ROW(" + ", ".join(parts) + ")"


def _k9_years(model: dict, clean_dir: Path) -> tuple:
    """(min, max) year over every date-typed column, streaming the files."""
    years = []
    for table in model["tables"]:
        date_idx = [i for i, c in enumerate(table["columns"])
                    if c["type"] == "date"]
        if not date_idx:
            continue
        with (clean_dir / table["file"]).open(
                encoding="utf-8-sig", newline="") as stream:
            next(stream, None)
            for row in csv.reader(stream):
                for index in date_idx:
                    if index < len(row):
                        match = _K9_DATE_RE.match(row[index].strip())
                        if match:
                            years.append(int(match.group(1)
                                             or match.group(2)))
    return (min(years), max(years)) if years else (None, None)


def _k9_cli(root: Path, case: str, clean_dir: Path, scenario: dict,
            extra: tuple = (), mcp_timeout: float | None = None) -> tuple:
    """Run the live CLI build in a subprocess on the fake MCP server.

    Returns (proc, tool_calls, result_json, log_closed): renaming the MCP
    log proves the fake server released it, i.e. the child exited.
    """
    case_dir = root / f"k9-{case}"
    case_dir.mkdir(exist_ok=True)
    scen_path = case_dir / "scenario.json"
    scen_path.write_text(json.dumps(scenario, ensure_ascii=False),
                         encoding="utf-8")
    log_path = case_dir / "mcp.log"
    if log_path.exists():
        log_path.unlink()
    done_path = case_dir / "mcp.log.done"
    if done_path.exists():
        done_path.unlink()
    json_path = case_dir / "out.json"
    if json_path.exists():
        json_path.unlink()
    argv = [sys.executable, "-B", "-m", "pbip_assistant.powerbi.live",
            "build", "--clean", str(clean_dir), "--mapping", "fake",
            "--json", str(json_path)]
    if mcp_timeout is not None:
        argv += ["--timeout", str(mcp_timeout)]
    argv += list(extra)
    argv += ["--mcp", sys.executable, "-B", str(_FAKE_MCP.resolve()),
             "--log", str(log_path), "--scenario", str(scen_path)]
    env = dict(os.environ)
    env.pop("LDC_PBI_MCP_COMMAND", None)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              encoding="utf-8", timeout=600,
                              cwd=str(_REPO_ROOT), env=env)
    except subprocess.TimeoutExpired as exc:
        class _Proc:
            returncode = -9
            stdout = ""
            stderr = ""
        proc = _Proc()
        proc.stdout = f"HARNESS_TIMEOUT {type(exc).__name__}"
    calls = []
    if log_path.is_file():
        calls = [json.loads(line) for line in
                 log_path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
    log_closed = True
    if log_path.is_file():
        try:
            log_path.rename(done_path)
        except OSError:
            log_closed = False
    result = None
    if json_path.is_file():
        try:
            result = json.loads(json_path.read_text(encoding="utf-8"))
        except ValueError:
            result = None
    return proc, calls, result, log_closed


def _k9_folder_key_measure(dest: Path) -> None:
    """Contract: at --scale large, time the step-9 folder and key checks.

    The check process must not import ``powerbi.live``; a child process
    runs the two checks on the written F012-L folder and reports seconds.
    """
    code = (
        "import json,sys,time\n"
        "from pbip_assistant.powerbi.live.clean_input import load_folder, check_keys\n"
        "t0=time.perf_counter()\n"
        "f=load_folder(sys.argv[1])\n"
        "t1=time.perf_counter()\n"
        "check_keys(f)\n"
        "print(json.dumps({'folder':t1-t0,'keys':time.perf_counter()-t1}))\n"
    )
    try:
        proc = subprocess.run([sys.executable, "-B", "-c", code, str(dest)],
                              capture_output=True, text=True, encoding="utf-8",
                              timeout=900, cwd=str(_REPO_ROOT))
    except subprocess.TimeoutExpired:
        print("MEASURE k9.folderCheck.failed timeout")
        return
    last = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    try:
        data = json.loads(last)
    except ValueError:
        data = None
    if proc.returncode == 0 and isinstance(data, dict):
        print(f"MEASURE k9.folderCheck.elapsedSeconds={data['folder']:.3f}")
        print(f"MEASURE k9.keyCheck.elapsedSeconds={data['keys']:.3f}")
    else:
        print(f"MEASURE k9.folderCheck.failed rc={proc.returncode}")


def _k9_copy(root: Path, case: str, dest: Path) -> Path:
    target = root / f"k9src-{case}"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(dest, target)
    return target


def _k9_dax_results(model: dict, mirror: dict) -> dict:
    """Scripted run_dax answers: the expected values from doi_chieu.json."""
    mirror_tables = {t["table"]: t for t in mirror["tables"]}
    results = {}
    for entry in sorted(model["tables"], key=lambda t: t["table"]):
        mt = mirror_tables[entry["table"]]
        totals = mt.get("controlTotals") or []
        query = _k9_reconcile_query(entry["table"],
                                    [c["column"] for c in totals])
        results[query] = {
            "columns": ["rows"] + [c["column"] for c in totals],
            "rows": [[mt["rowsOut"] + mt["rowsAdded"]]
                     + [c["sum"] for c in totals]]}
    return results


def _k9_expected_calls(names: list, rels: list, calendar: bool) -> list:
    calls = ["fake_list_instances", "fake_connect", "fake_read_model",
             "fake_upsert_parameter"]
    calls += ["fake_upsert_table"] * len(names)
    if calendar:
        calls += ["fake_upsert_calculated_table", "fake_mark_date_table"]
    calls += ["fake_upsert_relationship"] * len(rels)
    calls += ["fake_set_annotation", "fake_set_annotation", "fake_refresh"]
    calls += ["fake_run_dax"] * len(names)
    return calls


def _pbi_mcp_calls(mcp_log: Path) -> list:
    """Tools/call entries in the fake-MCP log of the current scenario."""
    if not mcp_log.is_file():
        return []
    return [entry for entry in
            (json.loads(line) for line in
             mcp_log.read_text(encoding="utf-8").splitlines()
             if line.strip())
            if entry.get("method") == "tools/call"]


def _pbi_write_scan(app, token: str, sid: str):
    """(scanId, cleanId, destination) of the session's clean write — the
    same view ``clean_write_state`` exposes: the most recent completed
    pass C per scan must be a write, otherwise the scan has none."""
    found = {}
    order = 0
    for job_id, entry in getattr(app, "_large_cleans", {}).items():
        if entry["sid"] != sid:
            continue
        try:
            result = app.large_jobs.result(token, job_id)
        except Exception:
            continue
        order += 1
        found[entry["scanId"]] = (order, result)  # last job wins
    writes = {scan: pair for scan, pair in found.items()
              if pair[1].get("mode") == "write"}
    if not writes:
        return None
    scan_id = max(writes, key=lambda s: writes[s][0])
    return scan_id, writes[scan_id][1].get("cleanId"), getattr(
        app, "_large_destinations", {}).get(sid)


def _pbi_calendar_expect(model: dict):
    """(needed, calendar relationships) the checker expects for mo_hinh.

    The calendar relationships only exist when a Calendar table is
    created — i.e. when some problem uses a date-typed column (the same
    gate ``calendar_links``/``build_model`` apply)."""
    table_dates = {t["table"]: [c["name"] for c in t["columns"]
                                if c.get("type") == "date"]
                   for t in model["tables"]}
    all_dates = {name for cols in table_dates.values() for name in cols}
    used = {u["column"]
            for p in model.get("problems") or []
            for u in p.get("uses") or []
            if u.get("column") in all_dates}
    rels = [{"fromTable": name, "fromColumn": table_dates[name][0],
             "toTable": "Calendar", "toColumn": "Date",
             "crossFilter": "single"}
            for name, dates in sorted(table_dates.items())
            if len(dates) == 1] if used else []
    return bool(used), rels


def _pbi_expected_calls(model: dict) -> list:
    """The tool sequence a `build` job must send for this mo_hinh."""
    needed, cal_rels = _pbi_calendar_expect(model)
    names = sorted(t["table"] for t in model["tables"])
    rels = sorted(cal_rels + [dict(r) for r in model["relationships"]],
                  key=lambda r: (r["fromTable"], r["fromColumn"]))
    return _k9_expected_calls(names, rels, needed)


def _pbi_built_model(model: dict, mirror: dict, dest: Path,
                     clean_id: str) -> dict:
    """The fake-MCP preseed matching a finished `build` on this folder."""
    needed, cal_rels = _pbi_calendar_expect(model)
    tables = [{"name": t["table"], "calculated": False, "marked": False,
               "mExpression": _k9_m_query(t["file"], t["columns"]),
               "columns": t["columns"]}
              for t in model["tables"]]
    rels = [dict(r) for r in model["relationships"]]
    if needed:
        year0, year1 = _k9_years(model, dest)
        tables.append({"name": "Calendar", "calculated": True,
                       "marked": True, "dateColumn": "Date",
                       "daxExpression": _k9_calendar_dax(year0, year1),
                       "columns": [{"name": c, "type": t}
                                   for c, t in _K9_CALENDAR_COLS]})
        rels += cal_rels
    return {"tables": tables,
            "relationships": sorted(rels, key=lambda r: (r["fromTable"],
                                                       r["fromColumn"])),
            "parameters": {"CleanDataFolder": str(dest)},
            "annotations": {"LocalDataCopilot.cleanId": clean_id,
                            "LocalDataCopilot.rulesHash":
                            mirror["rulesHash"]}}


def _pbi_http_case(mcp: dict, root: Path, prefix: str, name: str,
                   scenario: dict, gone: list,
                   wait_child: bool = False) -> None:
    """Swap the scripted scenario; renaming the old log proves the last
    fake-MCP child has exited (it keeps the log open while alive)."""
    done = root / f"{prefix}-{name}.done"
    ok = True
    if mcp["log"].is_file():
        ok = False
        for _ in range(60 if wait_child else 1):
            try:
                mcp["log"].rename(done)
                ok = True
                break
            except OSError:
                if not wait_child:
                    break
                time.sleep(0.1)
    gone.append(ok)
    mcp["scenario"].write_text(json.dumps(scenario, ensure_ascii=False),
                               encoding="utf-8")


def check_level9(report, client, server, sources, expected, root, mcp,
                 measure_responder=None, scale="small") -> None:
    dest = root / "k8-dest"
    paths = {name: dest / name for name in
             ("mo_hinh.json", "doi_chieu.json", ".local-data-copilot-clean",
              "schema.json")}
    if not all(p.is_file() for p in paths.values()):
        report.skip("K9.core", "clean destination of K8 is missing")
        return
    model = json.loads(paths["mo_hinh.json"].read_text(encoding="utf-8"))
    mirror = json.loads(paths["doi_chieu.json"].read_text(encoding="utf-8"))
    clean_id = json.loads(paths[".local-data-copilot-clean"]
                          .read_text(encoding="utf-8"))["cleanId"]
    rules_hash = mirror["rulesHash"]
    table_names = sorted(t["table"] for t in model["tables"])
    model_rels = sorted(model["relationships"],
                        key=lambda r: (r["fromTable"], r["fromColumn"]))
    mirror_tables = {t["table"]: t for t in mirror["tables"]}
    dest_hash = {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
    src_hash = {p.name: file_hash(p) for p in sources.iterdir() if p.is_file()}
    dax_results = _k9_dax_results(model, mirror)
    queries_of = {t: _k9_reconcile_query(
        t, [c["column"] for c in
            (mirror_tables[t].get("controlTotals") or [])])
        for t in table_names}
    gone = []

    def run(case, clean_dir, scenario, extra=(), mcp_timeout=None):
        proc, calls, res, closed = _k9_cli(
            root, case, clean_dir, scenario, extra, mcp_timeout)
        gone.append(closed)
        out = (proc.stdout or "") + (proc.stderr or "")
        return proc, calls, res, out

    # -- Lượt đạt ------------------------------------------------------------
    proc, calls, res, out = run("ok", dest, {"daxResults": dax_results})
    report.equal("K9.core.ok.exit", 0, proc.returncode)
    got_calls = [c.get("tool") for c in calls
                 if c.get("method") == "tools/call"]
    report.equal("K9.core.ok.calls",
                 _k9_expected_calls(table_names, model_rels, False),
                 got_calls)
    param = next((c.get("params") for c in calls
                  if c.get("tool") == "fake_upsert_parameter"), {})
    report.equal("K9.core.ok.param",
                 {"name": "CleanDataFolder", "value": str(dest)}, param)
    mexpr_ok = True
    rels_ok = True
    dax_ok = True
    ann = []
    for c in calls:
        tool, params = c.get("tool"), c.get("params") or {}
        if tool == "fake_upsert_table":
            entry = next((t for t in model["tables"]
                          if t["table"] == params.get("name")), None)
            mexpr_ok &= entry is not None and params.get("mExpression") \
                == _k9_m_query(entry["file"], entry["columns"])
        elif tool == "fake_upsert_relationship":
            want = {"fromTable": params.get("fromTable"),
                    "fromColumn": params.get("fromColumn"),
                    "toTable": params.get("toTable"),
                    "toColumn": params.get("toColumn")}
            rels_ok &= want in [{"fromTable": r["fromTable"],
                                 "fromColumn": r["fromColumn"],
                                 "toTable": r["toTable"],
                                 "toColumn": r["toColumn"]}
                                for r in model_rels]
        elif tool == "fake_set_annotation":
            ann.append((params.get("key"), params.get("value")))
        elif tool == "fake_run_dax":
            dax_ok &= any(params.get("query") == q
                          for q in queries_of.values())
    report.field("K9.core.ok.mexpr", mexpr_ok)
    report.field("K9.core.ok.rels", rels_ok)
    report.equal("K9.core.ok.annotations",
                 [("LocalDataCopilot.cleanId", clean_id),
                  ("LocalDataCopilot.rulesHash", rules_hash)], ann)
    refresh = next((c.get("params") for c in calls
                    if c.get("tool") == "fake_refresh"), {})
    report.equal("K9.core.ok.refresh_tables", table_names,
                 sorted(refresh.get("tables") or []))
    report.field("K9.core.ok.dax", dax_ok)
    report.field("K9.core.ok.json", isinstance(res, dict) and set(res)
                 == {"buildId", "cleanId", "instanceTitle", "steps",
                     "calendar", "reconcile", "notes"})
    if isinstance(res, dict):
        report.field("K9.core.ok.cleanId", res.get("cleanId") == clean_id)
        report.field("K9.core.ok.instanceTitle",
                     res.get("instanceTitle") == "Sample.pbix")
        report.field("K9.core.ok.steps",
                     isinstance(res.get("steps"), list)
                     and len(res["steps"]) > 0
                     and all(s.get("state") == "ok"
                             for s in res["steps"]))
        cal = res.get("calendar") or {}
        report.field("K9.core.ok.no_calendar",
                     cal.get("created") is False
                     and not any(c.get("tool") == "fake_upsert_calculated_table"
                                 for c in calls))
        rec = res.get("reconcile") or {}
        rec_ok = rec.get("allMatch") is True
        for t in table_names:
            entry = next((e for e in rec.get("tables") or []
                          if e.get("table") == t), None)
            mt = mirror_tables[t]
            rec_ok &= entry is not None \
                and (entry.get("rows") or {}) == {
                    "expected": mt["rowsOut"] + mt["rowsAdded"],
                    "observed": mt["rowsOut"] + mt["rowsAdded"],
                    "match": True} \
                and all(x.get("match") is True
                        for x in entry.get("totals") or [])
        report.field("K9.core.ok.reconcile", rec_ok)
        blob = (proc.stdout or "") + json.dumps(res, ensure_ascii=False)
        _value_free(report, "K9.core.ok.no_path", blob,
                    {str(dest), str(sources)})
        samples = set()
        try:
            with (dest / "khach_hang_sach.csv").open(
                    encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream)
                header = next(reader)
                col = header.index("Ten_khach")
                for row in reader:
                    if len(row) > col and len(row[col]) >= 5:
                        samples.add(row[col])
                    if len(samples) >= 3:
                        break
        except (OSError, ValueError):
            pass
        _value_free(report, "K9.core.ok.no_values", blob, samples)

    # -- Thư mục hỏng ---------------------------------------------------------
    for case in ("one_byte", "no_model", "no_marker"):
        cdir = _k9_copy(root, case, dest)
        if case == "one_byte":
            data = bytearray((cdir / "ban_hang_sach.csv").read_bytes())
            data[len(data) // 2] ^= 0xFF
            (cdir / "ban_hang_sach.csv").write_bytes(bytes(data))
        elif case == "no_model":
            (cdir / "mo_hinh.json").unlink()
        else:
            (cdir / ".local-data-copilot-clean").unlink()
        proc, calls, res, out = run(case, cdir, {})
        report.equal(f"K9.core.dir.{case}.exit", 2, proc.returncode)
        report.equal(f"K9.core.dir.{case}.code", True,
                     "LD_PBI_CLEAN_INVALID" in out)
        report.field(f"K9.core.dir.{case}.no_calls",
                     not any(c.get("method") == "tools/call" for c in calls))
    # doi_chieu.json.files missing one table file's entry.
    cdir = _k9_copy(root, "mirror_missing", dest)
    mm = json.loads((cdir / "doi_chieu.json").read_text(encoding="utf-8"))
    mm["files"].pop("ban_hang_sach.csv", None)
    (cdir / "doi_chieu.json").write_text(
        json.dumps(mm, ensure_ascii=False, indent=1), encoding="utf-8")
    proc, calls, res, out = run("mirror_missing", cdir, {})
    report.equal("K9.core.dir.mirror_missing.exit", 2, proc.returncode)
    report.equal("K9.core.dir.mirror_missing.code", True,
                 "LD_PBI_CLEAN_INVALID" in out)
    report.field("K9.core.dir.mirror_missing.no_calls",
                 not any(c.get("method") == "tools/call" for c in calls))

    # -- Khoá lặp -------------------------------------------------------------
    cdir = _k9_copy(root, "dup", dest)
    kfile = cdir / "khach_hang_sach.csv"
    with kfile.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    header, ki = rows[0], rows[0].index("Ma_khach")
    rows[2][ki] = rows[1][ki]
    with kfile.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    dup_mirror = json.loads((cdir / "doi_chieu.json")
                            .read_text(encoding="utf-8"))
    dup_mirror["files"]["khach_hang_sach.csv"] = file_hash(kfile)
    (cdir / "doi_chieu.json").write_text(
        json.dumps(dup_mirror, ensure_ascii=False, indent=1),
        encoding="utf-8")
    proc, calls, res, out = run("dup", cdir, {})
    report.equal("K9.core.key.dup.exit", 2, proc.returncode)
    report.equal("K9.core.key.dup.code", True,
                 "LD_PBI_KEY_NOT_UNIQUE" in out)
    report.field("K9.core.key.dup.names",
                 "khach_hang" in out and "Ma_khach" in out)
    report.field("K9.core.key.dup.no_calls",
                 not any(c.get("method") == "tools/call" for c in calls))

    # -- Đối chiếu lệch ---------------------------------------------------------
    bad_rows = deepcopy(dax_results)
    rq = queries_of["ban_hang"]
    bad_rows[rq]["rows"] = [
        [bad_rows[rq]["rows"][0][0] + 1] + bad_rows[rq]["rows"][0][1:]]
    proc, calls, res, out = run("mis_rows", dest,
                                {"daxResults": bad_rows})
    report.equal("K9.core.mis.rows.exit", 1, proc.returncode)
    report.equal("K9.core.mis.rows.code", True,
                 "LD_PBI_RECONCILE_MISMATCH" in out)
    report.field("K9.core.mis.rows.names",
                 isinstance(res, dict)
                 and (res.get("error") or {}).get("table") == "ban_hang"
                 and (res.get("error") or {}).get("column") == "rows"
                 and (res.get("reconcile") or {}).get("allMatch") is False)
    bad_tot = deepcopy(dax_results)
    tname, tcol = next((t["table"], c["column"])
                       for t in mirror["tables"]
                       for c in t.get("controlTotals") or [])
    tq = queries_of[tname]
    ti = bad_tot[tq]["columns"].index(tcol)
    bad_tot[tq]["rows"] = [[v if i != ti else "0"
                            for i, v in enumerate(bad_tot[tq]["rows"][0])]]
    proc, calls, res, out = run("mis_tot", dest,
                                {"daxResults": bad_tot})
    report.equal("K9.core.mis.total.exit", 1, proc.returncode)
    report.equal("K9.core.mis.total.code", True,
                 "LD_PBI_RECONCILE_MISMATCH" in out)
    report.field("K9.core.mis.total.names",
                 isinstance(res, dict)
                 and (res.get("error") or {}).get("table") == tname
                 and (res.get("error") or {}).get("column") == tcol)
    # Counts arrive as a real number / a decimal string: still a match.
    float_rows = deepcopy(dax_results)
    float_rows[queries_of["ban_hang"]]["rows"][0][0] = \
        float(float_rows[queries_of["ban_hang"]]["rows"][0][0])
    other = next(t for t in table_names if t != "ban_hang")
    float_rows[queries_of[other]]["rows"][0][0] = \
        str(float_rows[queries_of[other]]["rows"][0][0]) + ".0"
    proc, calls, res, out = run("dax_float", dest,
                                {"daxResults": float_rows})
    report.equal("K9.core.dax_float.exit", 0, proc.returncode)

    # -- Mô hình / công cụ / cửa sổ ---------------------------------------------
    proc, calls, res, out = run(
        "foreign", dest,
        {"daxResults": dax_results,
         "preexistingTables": [{"name": "Bang_la", "columns": [
             {"name": "a", "type": "text"}]}]})
    report.equal("K9.core.model.foreign.exit", 2, proc.returncode)
    report.equal("K9.core.model.foreign.code", True,
                 "LD_PBI_MODEL_NOT_EMPTY" in out)
    report.field("K9.core.model.foreign.no_writes",
                 not any(c.get("tool") in _K9_WRITE_TOOLS for c in calls))
    proc, calls, res, out = run(
        "omit", dest, {"omitTools": ["upsert_table"]})
    report.equal("K9.core.tool.omit.exit", 2, proc.returncode)
    report.equal("K9.core.tool.omit.code", True,
                 "LD_PBI_TOOL_MISMATCH" in out)
    report.field("K9.core.tool.omit.names", "upsert_table" in out)
    proc, calls, res, out = run("noinst", dest, {"instances": []})
    report.equal("K9.core.inst.none.exit", 2, proc.returncode)
    report.equal("K9.core.inst.none.code", True,
                 "LD_PBI_NOT_RUNNING" in out)
    two = {"instances": [{"instanceId": "pbi_a", "title": "A.pbix"},
                         {"instanceId": "pbi_b", "title": "B.pbix"}],
           "daxResults": dax_results}
    proc, calls, res, out = run("twoinst", dest, two)
    report.equal("K9.core.inst.two.exit", 2, proc.returncode)
    report.equal("K9.core.inst.two.code", True,
                 "LD_PBI_INSTANCE_UNKNOWN" in out)
    report.field("K9.core.inst.two.count", "2" in out)
    proc, calls, res, out = run("badinst", dest, two,
                                extra=("--instance", "zzz"))
    report.equal("K9.core.inst.bad.exit", 2, proc.returncode)
    report.equal("K9.core.inst.bad.code", True,
                 "LD_PBI_INSTANCE_UNKNOWN" in out)
    proc, calls, res, out = run("pickinst", dest, two,
                                extra=("--instance", "pbi_b"))
    report.equal("K9.core.inst.pick.exit", 0, proc.returncode)
    report.field("K9.core.inst.pick.title",
                 isinstance(res, dict)
                 and res.get("instanceTitle") == "B.pbix")

    # -- Bảng lịch ---------------------------------------------------------------
    y0, y1 = _k9_years(model, dest)
    cdir = _k9_copy(root, "cal", dest)
    cal_model = json.loads((cdir / "mo_hinh.json")
                           .read_text(encoding="utf-8"))
    cal_model["problems"] = [{
        "problemId": "pb_cal", "prompt": "doanh thu theo thang",
        "metric": "m", "uses": [{"table": "ban_hang",
                                 "column": "Ngay"}]}]
    (cdir / "mo_hinh.json").write_text(
        json.dumps(cal_model, ensure_ascii=False, indent=1), encoding="utf-8")
    cal_mirror = json.loads((cdir / "doi_chieu.json")
                            .read_text(encoding="utf-8"))
    cal_mirror["files"]["mo_hinh.json"] = file_hash(cdir / "mo_hinh.json")
    (cdir / "doi_chieu.json").write_text(
        json.dumps(cal_mirror, ensure_ascii=False, indent=1),
        encoding="utf-8")
    proc, calls, res, out = run("cal", cdir, {"daxResults": dax_results})
    report.equal("K9.core.cal.exit", 0, proc.returncode)
    cal_rels = model_rels + [{"fromTable": "ban_hang", "fromColumn": "Ngay",
                              "toTable": "Calendar", "toColumn": "Date"}]
    report.equal("K9.core.cal.calls",
                 _k9_expected_calls(table_names, cal_rels, True),
                 [c.get("tool") for c in calls
                  if c.get("method") == "tools/call"])
    calc = next((c.get("params") for c in calls
                 if c.get("tool") == "fake_upsert_calculated_table"), {})
    report.equal("K9.core.cal.dax",
                 _k9_calendar_dax(y0, y1), calc.get("daxExpression"))
    mark = next((c.get("params") for c in calls
                 if c.get("tool") == "fake_mark_date_table"), {})
    report.equal("K9.core.cal.mark",
                 {"table": "Calendar", "column": "Date"}, mark)
    cal_rel_params = next((c.get("params") for c in calls
                           if c.get("tool") == "fake_upsert_relationship"
                           and (c.get("params") or {}).get("toTable")
                           == "Calendar"), {})
    report.equal("K9.core.cal.rel",
                 {"fromTable": "ban_hang", "fromColumn": "Ngay",
                  "toTable": "Calendar", "toColumn": "Date"},
                 cal_rel_params)
    if isinstance(res, dict):
        cal = res.get("calendar") or {}
        report.field("K9.core.cal.range",
                     cal.get("created") is True
                     and cal.get("from") == f"{y0}-01-01"
                     and cal.get("to") == f"{y1}-12-31"
                     and cal.get("linked") == ["ban_hang.Ngay"])

    # Hai cột date trong một bảng: không tự nối, có ghi chú.
    cdir = _k9_copy(root, "cal2", dest)
    cal2_model = json.loads((cdir / "mo_hinh.json")
                            .read_text(encoding="utf-8"))
    cal2_model["problems"] = cal_model["problems"]
    for t in cal2_model["tables"]:
        if t["table"] == "ban_hang":
            other = next(c for c in t["columns"] if c["type"] != "date")
            other["type"] = "date"
    (cdir / "mo_hinh.json").write_text(
        json.dumps(cal2_model, ensure_ascii=False, indent=1), encoding="utf-8")
    cal2_mirror = json.loads((cdir / "doi_chieu.json")
                             .read_text(encoding="utf-8"))
    cal2_mirror["files"]["mo_hinh.json"] = file_hash(cdir / "mo_hinh.json")
    (cdir / "doi_chieu.json").write_text(
        json.dumps(cal2_mirror, ensure_ascii=False, indent=1),
        encoding="utf-8")
    proc, calls, res, out = run("cal2", cdir, {"daxResults": dax_results})
    report.equal("K9.core.cal2.exit", 0, proc.returncode)
    if isinstance(res, dict):
        cal = res.get("calendar") or {}
        report.field("K9.core.cal2.no_link",
                     cal.get("created") is True
                     and cal.get("linked") == [])
        report.field("K9.core.cal2.note",
                     any("ban_hang" in str(n) for n in res.get("notes") or []))

    # -- Chạy lại trên mô hình đã dựng --------------------------------------------
    pre_tables = []
    for t in model["tables"]:
        pre_tables.append({
            "name": t["table"], "calculated": False, "marked": False,
            "mExpression": _k9_m_query(t["file"], t["columns"]),
            "columns": t["columns"]})
    proc, calls, res, out = run(
        "rerun", dest,
        {"daxResults": dax_results,
         "model": {"tables": pre_tables,
                   "relationships": model_rels,
                   "parameters": {"CleanDataFolder": str(dest)},
                   "annotations": {"LocalDataCopilot.cleanId": clean_id,
                                   "LocalDataCopilot.rulesHash":
                                       rules_hash}}})
    report.equal("K9.core.rerun.exit", 0, proc.returncode)
    report.field("K9.core.rerun.no_writes",
                 [c.get("tool") for c in calls
                  if c.get("method") == "tools/call"]
                 == ["fake_list_instances", "fake_connect",
                     "fake_read_model", "fake_refresh",
                     "fake_run_dax", "fake_run_dax", "fake_run_dax"])
    if isinstance(res, dict):
        states = {s.get("step"): s.get("state")
                  for s in res.get("steps") or []}
        report.field("K9.core.rerun.steps",
                     states and all(
                         s.get("state") == "skip" for s in res["steps"]
                         if s.get("step") not in ("refresh", "reconcile"))
                     and all(s.get("state") == "ok" for s in res["steps"]
                             if s.get("step") in ("refresh", "reconcile")))

    # -- Lỗi hạ tầng --------------------------------------------------------------
    proc, calls, res, out = run("hang", dest,
                                {"daxResults": dax_results,
                                 "hangOn": "fake_run_dax"},
                                mcp_timeout=2)
    report.equal("K9.core.hang.exit", 1, proc.returncode)
    report.equal("K9.core.hang.code", True,
                 "LD_PBI_MCP_TIMEOUT" in out)
    proc, calls, res, out = run("rfail", dest,
                                {"daxResults": dax_results,
                                 "refreshError": True})
    report.equal("K9.core.rfail.exit", 1, proc.returncode)
    report.equal("K9.core.rfail.code", True,
                 "LD_PBI_REFRESH_FAILED" in out)
    report.field("K9.core.rfail.no_dax",
                 not any(c.get("tool") == "fake_run_dax" for c in calls))

    # -- Toàn cục -------------------------------------------------------------------
    report.field("K9.core.proc.gone", all(gone))
    report.field("K9.core.files.intact",
                 {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
                 == dest_hash
                 and {p.name: file_hash(p)
                      for p in sources.iterdir() if p.is_file()} == src_hash)

    if mcp is not None:
        check_level9_http(report, client, server, root, mcp,
                          measure_responder)
    if scale == "large" and dest.is_dir():
        _k9_folder_key_measure(dest)


def check_level9_http(report, client, server, root, mcp,
                      measure_responder) -> None:
    """The step-9 commands over HTTP against the scripted MCP (T218)."""
    token = client.token
    sid = server.app.runtime.sessions.authenticate(
        token, touch=False).session_id
    gone = []

    def case(name, scenario, wait_child=False):
        _pbi_http_case(mcp, root, "f014-k9", name, scenario, gone,
                       wait_child)

    def calls():
        return _pbi_mcp_calls(mcp["log"])

    def job_state(job_id):
        _s, st = client.call("/api/large/scan/status", {"jobId": job_id})
        return st.get("state")

    state0 = _pbi_write_scan(server.app, token, sid)
    if state0 is None or state0[2] is None:
        report.skip("K9.http", "no write-mode pass C to build on")
        return
    scan_id, clean_id, dest = state0
    dest_path = Path(dest)
    err_bodies = []

    def err(res):
        err_bodies.append(res.get("error"))
        return res

    def docs():
        doc = json.loads((dest_path / "mo_hinh.json")
                         .read_text(encoding="utf-8"))
        mirror = json.loads((dest_path / "doi_chieu.json")
                            .read_text(encoding="utf-8"))
        return doc, mirror

    # -- instances -----------------------------------------------------------------
    case("inst1", {"instances": [{"instanceId": "inst_1",
                                  "title": "Cua so mot"}]})
    status, res = client.call("/api/large/pbi/instances", {})
    report.equal("K9.http.instances.one", 200, status)
    report.field("K9.http.instances.one_list",
                 res.get("instances") == [{"instanceId": "inst_1",
                                           "title": "Cua so mot"}])
    case("inst2", {"instances": [{"instanceId": "inst_1", "title": "A"},
                                 {"instanceId": "inst_2", "title": "B"}]})
    status, res = client.call("/api/large/pbi/instances", {})
    report.equal("K9.http.instances.two", 200, status)
    report.field("K9.http.instances.two_list",
                 [i.get("instanceId")
                  for i in res.get("instances") or []]
                 == ["inst_1", "inst_2"])

    # -- gates trước khi dựng ----------------------------------------------------------
    status, res = client.call("/api/large/pbi/build/start",
                              {"scanId": scan_id})
    report.equal("K9.http.build.shape", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "INVALID_REQUEST")
    status, res = client.call("/api/large/pbi/build/start",
                              {"scanId": "scan_none",
                               "instanceId": "inst_1"})
    report.equal("K9.http.build.no_clean", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_CLEAN_REQUIRED")
    status, started = client.call("/api/large/clean/start",
                                  {"scanId": scan_id, "mode": "check"})
    report.equal("K9.http.check.start", 200, status)
    job_check = started.get("jobId")
    if job_check:
        _wait_job(client, job_check)
        status, res = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
        report.equal("K9.http.build.check_only", True,
                     status == 400
                     and (err(res).get("error") or {}).get("code")
                     == "LD_PBI_CLEAN_REQUIRED")
    status, started = client.call("/api/large/clean/start",
                                  {"scanId": scan_id, "mode": "write"})
    report.equal("K9.http.rewrite.start", 200, status)
    job_w = started.get("jobId")
    if job_w:
        _wait_job(client, job_w)
        _s, res_w = client.call("/api/large/clean/result",
                                {"jobId": job_w})
        clean_id = res_w.get("cleanId") or clean_id
    _s, rlist = client.call("/api/large/rules/list", {"scanId": scan_id})
    approved = [r["ruleId"] for r in rlist.get("rules") or []
                if r.get("state") == "approved"]
    stale_ok = False
    if approved:
        _s, _ = client.call("/api/large/rules/edit",
                            {"ruleId": approved[0], "params": {}})
        status, res = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
        stale_ok = (status == 400
                    and (err(res).get("error") or {}).get("code")
                    == "LD_CLEAN_STALE")
        _s, _ = client.call("/api/large/rules/approve",
                            {"ruleId": approved[0]})
    report.equal("K9.http.build.stale", True, stale_ok)
    # The edit/approve cycle dropped the stored problems: re-scope and
    # re-write so the following builds run on a current clean folder.
    _s, _ = client.call("/api/large/problems", {
        "scanId": scan_id, "problems": ["thang va so luong"]})
    status, started = client.call("/api/large/clean/start",
                                  {"scanId": scan_id, "mode": "write"})
    job_w = started.get("jobId")
    if job_w:
        _wait_job(client, job_w)
        _s, res_w = client.call("/api/large/clean/result",
                                {"jobId": job_w})
        clean_id = res_w.get("cleanId") or clean_id
    doc, mirror = docs()
    dax_http = _k9_dax_results(doc, mirror)

    # measures/propose needs a recorded allMatch build of this cleanId.
    responder_before = getattr(measure_responder, "calls", 0)
    status, res = client.call("/api/large/pbi/measures/propose",
                              {"scanId": scan_id})
    report.equal("K9.http.propose.no_build", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_BUILD_REQUIRED")
    report.equal("K9.http.propose.no_build.responder",
                 responder_before,
                 getattr(measure_responder, "calls", 0))

    # -- instanceId lạ ------------------------------------------------------------------
    case("badinst", {"instances": [{"instanceId": "inst_1",
                                    "title": "A"}],
                     "daxResults": dax_http})
    status, started = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_x"})
    job_bad = started.get("jobId")
    report.equal("K9.http.badinst.start", 200, status)
    if job_bad:
        _wait_job(client, job_bad)
        status, res = client.call("/api/large/pbi/build/result",
                                  {"jobId": job_bad})
        report.equal("K9.http.badinst.result", 200, status)
        report.equal("K9.http.badinst.code", "LD_PBI_INSTANCE_UNKNOWN",
                     (err(res).get("error") or {}).get("code"))

    # -- lượt đạt -----------------------------------------------------------------------
    case("happy", {"instances": [{"instanceId": "inst_1", "title": "A"}],
                   "daxResults": dax_http})
    status, started = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
    job_build = started.get("jobId")
    report.equal("K9.http.build.start", 200, status)
    if job_build:
        _wait_job(client, job_build)
        status, res = client.call("/api/large/pbi/build/result",
                                  {"jobId": job_build})
        report.equal("K9.http.build.result", 200, status)
        report.field("K9.http.build.cleanId",
                     res.get("cleanId") == clean_id)
        report.field("K9.http.build.instance",
                     res.get("instanceId") == "inst_1"
                     and res.get("instanceTitle") == "A")
        step_states = [(s.get("step"), s.get("state"))
                       for s in res.get("steps") or []]
        report.field("K9.http.steps.ok",
                     bool(step_states)
                     and all(state == "ok" for _, state in step_states))
        report.field("K9.http.reconcile",
                     (res.get("reconcile") or {}).get("allMatch")
                     is True)
        report.equal("K9.http.calls", _pbi_expected_calls(doc),
                     [c.get("tool") for c in calls()])
        param = next((c.get("params") for c in calls()
                      if c.get("tool") == "fake_upsert_parameter"), {})
        report.equal("K9.http.calls.folder", str(dest_path),
                     (param or {}).get("value"))
        m_calls = [c for c in calls()
                   if c.get("tool") == "fake_upsert_table"]
        by_table = sorted(doc["tables"], key=lambda t: t["table"])
        report.field("K9.http.calls.m",
                     len(m_calls) == len(by_table) and all(
                         (c.get("params") or {}).get("mExpression")
                         == _k9_m_query(t["file"], t["columns"])
                         for c, t in zip(m_calls, by_table)))
        report.field("K9.http.no_path",
                     str(dest_path) not in
                     json.dumps(res, ensure_ascii=False))

    # -- lệch đối chiếu -----------------------------------------------------------------
    wrong = deepcopy(dax_http)
    first_q = sorted(wrong)[0]
    wrong[first_q] = {"columns": wrong[first_q].get("columns") or ["rows"],
                      "rows": [[-999] + (r[1:] if len(r) > 1 else [])
                               for r in wrong[first_q].get("rows") or []]}
    case("mismatch", {"instances": [{"instanceId": "inst_1",
                                     "title": "A"}],
                      "daxResults": wrong})
    status, started = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
    job_mm = started.get("jobId")
    if job_mm:
        _wait_job(client, job_mm)
        status, res = client.call("/api/large/pbi/build/result",
                                  {"jobId": job_mm})
        report.equal("K9.http.mismatch.result", 200, status)
        report.equal("K9.http.mismatch.code",
                     "LD_PBI_RECONCILE_MISMATCH",
                     (err(res).get("error") or {}).get("code"))
        report.field("K9.http.mismatch.table",
                     bool((res.get("error") or {}).get("table")))

    # -- huỷ trong lúc Refresh ----------------------------------------------------------
    case("cancel", {"instances": [{"instanceId": "inst_1",
                                   "title": "A"}],
                    "daxResults": dax_http, "hangOn": "fake_refresh"})
    status, started = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
    job_cx = started.get("jobId")
    report.equal("K9.http.cancel.start", 200, status)
    if job_cx:
        for _ in range(80):
            if job_state(job_cx) == "running":
                break
            time.sleep(0.25)
        live_scan = False
        for saved in getattr(server.app, "_large_scans", {}).values():
            if saved[0] != sid:
                continue
            _s, _r = client.call("/api/large/scan/result",
                                 {"jobId": saved[1]})
            live_scan = live_scan or _s == 200
        report.equal("K9.http.busy.scan_result", True, live_scan)
        if job_w:
            _s, _r = client.call("/api/large/clean/result",
                                 {"jobId": job_w})
            report.equal("K9.http.busy.clean_result", 200, _s)
        _s, cancelled = client.call("/api/large/scan/cancel",
                                    {"jobId": job_cx})
        report.equal("K9.http.cancel.ack", "cancelled",
                     cancelled.get("state"))
        status, res = client.call("/api/large/pbi/build/result",
                                  {"jobId": job_cx})
        report.equal("K9.http.cancel.result", 200, status)
        report.equal("K9.http.cancel.state", "cancelled",
                     res.get("state"))
        report.field("K9.http.cancel.note",
                     res.get("cancelled") is True
                     and isinstance(res.get("note"), str)
                     and bool(res["note"]))
    # Renaming the log proves the hung fake child exited after the cancel.
    # The cancelled job's worker still holds its session lease while the
    # watcher kills the child; a new same-kind start would see LD_SCAN_BUSY
    # and session/close would defer cleanup.  Wait for it to settle.
    _cx_job = None
    for _j in getattr(server.app.large_jobs, "_jobs", {}).get(sid, {}).values():
        if _j.job_id == job_cx:
            _cx_job = _j
    if _cx_job is not None:
        _cx_job.finished.wait(timeout=15)
    case("rebuild", {"instances": [{"instanceId": "inst_1",
                                    "title": "A"}],
                     "daxResults": dax_http}, wait_child=True)
    status, started = client.call("/api/large/pbi/build/start",
                                  {"scanId": scan_id,
                                   "instanceId": "inst_1"})
    job_re = started.get("jobId")
    if not job_re:
        report.field("K9.http.rebuild", False)
    else:
        _wait_job(client, job_re)
        status, res = client.call("/api/large/pbi/build/result",
                                  {"jobId": job_re})
        report.field("K9.http.rebuild",
                     status == 200
                     and (res.get("reconcile") or {}).get("allMatch")
                     is True)

    # -- D14-2: lệnh đồng bộ instances bị chặn thời gian --------------------------------------
    # pbi/instances runs synchronously inside the HTTP request, so the MCP
    # call must be bounded short (a hanging fake must surface
    # LD_PBI_MCP_TIMEOUT well under 45s); the checker client outlives it.
    case("inst-hang", {"hangOn": "fake_list_instances"})
    long_client = LocalHTTP(server.server_address[1], timeout=60)
    long_client.token = token
    started_at = time.perf_counter()
    try:
        status, res = long_client.call("/api/large/pbi/instances", {})
        hang_code = (res.get("error") or {}).get("code")
    except Exception:
        status, hang_code = 0, None
    elapsed = time.perf_counter() - started_at
    report.equal("K9.http.instances.timeout",
                 (400, "LD_PBI_MCP_TIMEOUT", True),
                 (status, hang_code, elapsed < 45))
    # Renaming the log proves the hung fake child was reaped.
    case("inst-hang-gone", {"instances": []}, wait_child=True)

    # -- toàn cục ---------------------------------------------------------------------------
    report.field("K9.http.proc.gone", all(gone))
    err_text = json.dumps(err_bodies, ensure_ascii=False)
    report.field("K9.http.errors.free",
                 err_bodies and str(dest_path) not in err_text
                 and str(root) not in err_text)


# -- K10: measure proposals over the CLI, scripted MCP and a file responder --


def _k10_cli(root: Path, case: str, clean_dir: Path, scenario: dict,
             responder: dict, extra: tuple = (),
             mcp_timeout: float | None = None) -> tuple:
    """Run ``measures`` in a subprocess like :func:`_k9_cli`, plus the two
    hidden responder parameters.  Returns (proc, tool_calls, result_json,
    responder_payloads, log_closed)."""
    case_dir = root / f"k10-{case}"
    case_dir.mkdir(exist_ok=True)
    scen_path = case_dir / "scenario.json"
    scen_path.write_text(json.dumps(scenario, ensure_ascii=False),
                         encoding="utf-8")
    resp_path = case_dir / "responder.json"
    resp_path.write_text(json.dumps(responder, ensure_ascii=False),
                         encoding="utf-8")
    rlog_path = case_dir / "responder.log"
    if rlog_path.exists():
        rlog_path.unlink()
    log_path = case_dir / "mcp.log"
    if log_path.exists():
        log_path.unlink()
    done_path = case_dir / "mcp.log.done"
    if done_path.exists():
        done_path.unlink()
    json_path = case_dir / "out.json"
    if json_path.exists():
        json_path.unlink()
    argv = [sys.executable, "-B", "-m", "pbip_assistant.powerbi.live",
            "measures", "--clean", str(clean_dir), "--mapping", "fake",
            "--json", str(json_path),
            "--responder-file", str(resp_path),
            "--responder-log", str(rlog_path)]
    if mcp_timeout is not None:
        argv += ["--timeout", str(mcp_timeout)]
    argv += list(extra)
    argv += ["--mcp", sys.executable, "-B", str(_FAKE_MCP.resolve()),
             "--log", str(log_path), "--scenario", str(scen_path)]
    env = dict(os.environ)
    env.pop("LDC_PBI_MCP_COMMAND", None)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              encoding="utf-8", timeout=600,
                              cwd=str(_REPO_ROOT), env=env)
    except subprocess.TimeoutExpired as exc:
        class _Proc:
            returncode = -9
            stdout = ""
            stderr = ""
        proc = _Proc()
        proc.stdout = f"HARNESS_TIMEOUT {type(exc).__name__}"
    calls = []
    if log_path.is_file():
        calls = [json.loads(line) for line in
                 log_path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
    log_closed = True
    if log_path.is_file():
        try:
            log_path.rename(done_path)
        except OSError:
            log_closed = False
    result = None
    if json_path.is_file():
        try:
            result = json.loads(json_path.read_text(encoding="utf-8"))
        except ValueError:
            result = None
    rlog = []
    if rlog_path.is_file():
        rlog = [json.loads(line) for line in
                rlog_path.read_text(encoding="utf-8").splitlines()
                if line.strip()]
    return proc, calls, result, rlog, log_closed


def _k10_test_queries(table: str, name: str, expression: str,
                      group_by=None) -> list:
    """The run-test queries of the step-10 contract, rebuilt independently."""
    queries = ["DEFINE MEASURE " + _k9_dax_table(table)
               + _k9_dax_column(name) + " = " + expression
               + " EVALUATE ROW(\"value\", " + _k9_dax_column(name) + ")"]
    if group_by:
        queries.append(
            "EVALUATE TOPN(20, SUMMARIZECOLUMNS("
            + _k9_dax_table(group_by["table"])
            + _k9_dax_column(group_by["column"])
            + ", \"value\", " + _k9_dax_column(name) + "))")
    return queries


def _k10_mid(problem_id: str, name: str, expression: str) -> str:
    return "ms_" + hashlib.sha256(
        json.dumps([problem_id, name, expression],
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _k10_dir(root: Path, case: str, dest: Path, problems: list) -> Path:
    """Copy the clean folder and rewrite ``problems`` in mo_hinh.json."""
    cdir = _k9_copy(root, "m-" + case, dest)
    doc_path = cdir / "mo_hinh.json"
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc["problems"] = problems
    doc_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    mirror_path = cdir / "doi_chieu.json"
    mirror = json.loads(mirror_path.read_text(encoding="utf-8"))
    mirror["files"]["mo_hinh.json"] = file_hash(doc_path)
    mirror_path.write_text(json.dumps(mirror, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    return cdir


def _k10_leaves(node: object) -> list:
    """Every scalar leaf of a JSON value (for the no-numbers check)."""
    if isinstance(node, dict):
        return [leaf for key in node for leaf in _k10_leaves(node[key])]
    if isinstance(node, list):
        return [leaf for item in node for leaf in _k10_leaves(item)]
    return [node]


def check_level10(report, client, server, sources, expected, root, mcp,
                  measure_responder=None) -> None:
    dest = root / "k8-dest"
    paths = {name: dest / name for name in
             ("mo_hinh.json", "doi_chieu.json", ".local-data-copilot-clean",
              "schema.json")}
    if not all(p.is_file() for p in paths.values()):
        report.skip("K10.core", "clean destination of K8 is missing")
        return
    model = json.loads(paths["mo_hinh.json"].read_text(encoding="utf-8"))
    mirror = json.loads(paths["doi_chieu.json"].read_text(encoding="utf-8"))
    clean_id = json.loads(paths[".local-data-copilot-clean"]
                          .read_text(encoding="utf-8"))["cleanId"]
    rules_hash = mirror["rulesHash"]
    mirror_tables = {t["table"]: t for t in mirror["tables"]}
    dest_hash = {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
    src_hash = {p.name: file_hash(p) for p in sources.iterdir() if p.is_file()}
    dax_results = _k9_dax_results(model, mirror)
    model_rels = sorted(model["relationships"],
                        key=lambda r: (r["fromTable"], r["fromColumn"]))
    bcols = {c["name"]: c["type"]
             for t in model["tables"] if t["table"] == "ban_hang"
             for c in t["columns"]}
    num_col = next(n for n, t in bcols.items() if t == "number")
    text_col = next(n for n, t in bcols.items() if t == "text")
    gone = []

    pre_tables = [{"name": t["table"], "calculated": False, "marked": False,
                   "mExpression": _k9_m_query(t["file"], t["columns"]),
                   "columns": t["columns"]}
                  for t in model["tables"]]

    def built(stamp=None, measures=None, dax=None):
        m = {"tables": pre_tables, "relationships": model_rels,
             "parameters": {"CleanDataFolder": str(dest)},
             "annotations": {"LocalDataCopilot.cleanId": stamp or clean_id,
                             "LocalDataCopilot.rulesHash": rules_hash}}
        if measures:
            m["measures"] = list(measures)
        return {"model": m, "daxResults": dict(dax or dax_results)}

    def run(case, clean_dir, scenario, responses=None, extra=(),
            mcp_timeout=None):
        proc, calls, res, rlog, closed = _k10_cli(
            root, case, clean_dir, scenario,
            {"responses": responses or {}}, extra, mcp_timeout)
        gone.append(closed)
        out = (proc.stdout or "") + (proc.stderr or "")
        return proc, calls, res, rlog, out

    def measures_of(res):
        return {m.get("name"): m
                for m in (res or {}).get("measures") or []}

    def dax_calls(calls):
        return [(c.get("params") or {}).get("query") for c in calls
                if c.get("tool") == "fake_run_dax"]

    recon_queries = [_k9_reconcile_query(
        t, [c["column"] for c in
            (mirror_tables[t].get("controlTotals") or [])])
        for t in sorted(mirror_tables)]

    # -- Từ chối trước AI -------------------------------------------------------
    proc, calls, res, rlog, out = run("nobuild", dest, {})
    report.equal("K10.core.nobuild.exit", 2, proc.returncode)
    report.equal("K10.core.nobuild.code", True,
                 "LD_PBI_BUILD_REQUIRED" in out)
    report.field("K10.core.nobuild.responder", rlog == [])
    proc, calls, res, rlog, out = run(
        "badstamp", dest, built(stamp="cln_khac"))
    report.equal("K10.core.badstamp.exit", 2, proc.returncode)
    report.equal("K10.core.badstamp.code", True,
                 "LD_PBI_BUILD_REQUIRED" in out)
    report.field("K10.core.badstamp.responder", rlog == [])
    bad = deepcopy(dax_results)
    bad[recon_queries[0]]["rows"] = [[-1] + bad[recon_queries[0]]["rows"][0][1:]]
    proc, calls, res, rlog, out = run(
        "badrecon", dest, built(dax=bad))
    report.equal("K10.core.badrecon.exit", 2, proc.returncode)
    report.equal("K10.core.badrecon.code", True,
                 "LD_PBI_BUILD_REQUIRED" in out)
    report.field("K10.core.badrecon.responder", rlog == [])
    cdir = _k10_dir(root, "noprobs", dest, [])
    proc, calls, res, rlog, out = run("noprobs", cdir, built())
    report.equal("K10.core.noprobs.exit", 2, proc.returncode)
    report.equal("K10.core.noprobs.code", True,
                 "LD_PBI_NO_PROBLEMS" in out)
    report.field("K10.core.noprobs.no_calls",
                 not any(c.get("method") == "tools/call" for c in calls))

    # -- Ba bài toán, ba đề xuất đúng -------------------------------------------
    pbs = [{"problemId": "pb_m1", "prompt": "tong doanh thu",
            "metric": "Tong doanh thu",
            "uses": [{"table": "ban_hang", "column": num_col}]},
           {"problemId": "pb_m2", "prompt": "so dong ban hang",
            "metric": "So dong",
            "uses": [{"table": "ban_hang", "column": text_col}]},
           {"problemId": "pb_m3", "prompt": "doanh thu theo kenh",
            "metric": "Theo kenh",
            "uses": [{"table": "ban_hang", "column": num_col},
                     {"table": "ban_hang", "column": text_col}]}]
    props = [
        {"name": "Tong doanh thu", "table": "ban_hang",
         "expression": f"SUM(ban_hang[{num_col}])", "groupBy": None},
        {"name": "So giao dich", "table": "ban_hang",
         "expression": "COUNTROWS(ban_hang)", "groupBy": None},
        {"name": "Doanh thu theo kenh", "table": "ban_hang",
         "expression": f"SUM(ban_hang[{num_col}])",
         "groupBy": {"table": "ban_hang", "column": text_col}}]
    responses = {pbs[i]["prompt"]: [props[i]] for i in range(3)}
    ok_dax = dict(dax_results)
    for i, prop in enumerate(props):
        for j, query in enumerate(_k10_test_queries(
                prop["table"], prop["name"], prop["expression"],
                prop["groupBy"])):
            ok_dax[query] = {"columns": ["value"] if j == 0 else
                             [prop["groupBy"]["column"], "value"],
                             "rows": [[1234.5 + i]] if j == 0 else
                             [["K10MARK_A", 1], ["K10MARK_B", 2]]}
    cdir = _k10_dir(root, "ok", dest, pbs)
    proc, calls, res, rlog, out = run("ok", cdir, built(dax=ok_dax), responses)
    report.equal("K10.core.ok.exit", 0, proc.returncode)
    report.equal("K10.core.ok.responder_calls", 3, len(rlog))
    payload_ok = len(rlog) == 3
    model_tables = sorted(model["tables"], key=lambda t: t["table"])
    for index, package in enumerate(rlog):
        payload_ok &= set(package) == {"prompt", "metric", "tables",
                                       "relationships", "calendar", "uses"}
        payload_ok &= package.get("prompt") == pbs[index]["prompt"]
        payload_ok &= package.get("metric") == pbs[index]["metric"]
        payload_ok &= package.get("uses") == pbs[index]["uses"]
        payload_ok &= package.get("calendar") is None
        tables = package.get("tables") or []
        payload_ok &= [t.get("name") for t in tables] == \
            [t["table"] for t in model_tables]
        payload_ok &= all(
            set(t) == {"name", "kind", "keys", "columns"}
            and all(set(c) == {"name", "type"} for c in t["columns"])
            for t in tables)
        rels = package.get("relationships") or []
        payload_ok &= rels == sorted(
            [{"from": f"{r['fromTable']}.{r['fromColumn']}",
              "to": f"{r['toTable']}.{r['toColumn']}"} for r in model_rels],
            key=lambda r: (r["from"], r["to"]))
        payload_ok &= all(isinstance(leaf, (str, bool, type(None)))
                          for leaf in _k10_leaves(package))
    report.field("K10.core.ok.payload", payload_ok)
    blob = json.dumps(rlog, ensure_ascii=False)
    forbidden: set = set()
    for column in ("Ten_khach", "Vung"):
        forbidden.update(_column_counts(sources / "khach_hang.csv", column))
    forbidden.update(_column_counts(sources / "ban_hang.csv", "Ma_giao_dich"))
    long_values = {v for v in forbidden if len(v) >= 5}
    short_values = forbidden - long_values
    _value_free(report, "K10.core.ok.value_free", blob, long_values)
    report.field("K10.core.ok.short_free",
                 short_values.isdisjoint(
                     {s for p in rlog for s in _json_strings(p)}))
    report.field("K10.core.ok.no_path",
                 str(dest) not in blob and str(sources) not in blob
                 and "Sample.pbix" not in blob)
    mirror_numbers = {str(v) for t in mirror["tables"]
                      for v in [t.get("rowsOut"), t.get("rowsAdded")]
                      + [c.get("sum")
                         for c in t.get("controlTotals") or []]
                      if isinstance(v, (int, float)) and v}
    _value_free(report, "K10.core.ok.no_counts", blob,
                {v for v in mirror_numbers if len(v) >= 5})
    ms = measures_of(res)
    report.field("K10.core.ok.states",
                 isinstance(res, dict) and set(res) == {"measures"}
                 and [m.get("state")
                      for m in res["measures"]] == ["tested"] * 3
                 and {m["name"] for m in res["measures"]}
                 == {p["name"] for p in props})
    if ms:
        report.field("K10.core.ok.test",
                     all(set(m) == {"measureId", "problemId", "name",
                                    "table", "expression", "state", "reason",
                                    "test", "repaired"}
                         and m["reason"] is None and m["repaired"] is False
                         and set(m["test"] or {}) == {"valueType", "value",
                                                     "isBlank", "groupRows"}
                         for m in res["measures"]))
        test1 = (ms.get("Tong doanh thu") or {}).get("test") or {}
        test3 = (ms.get("Doanh thu theo kenh") or {}).get("test") or {}
        report.field("K10.core.ok.test_values",
                     test1.get("valueType") == "number"
                     and test1.get("value") == "1234.5"
                     and test1.get("isBlank") is False
                     and test1.get("groupRows") is None
                     and test3.get("groupRows") == 2)
        report.field("K10.core.ok.ids",
                     all(m["measureId"] == _k10_mid(
                         pbs[i]["problemId"], props[i]["name"],
                         props[i]["expression"])
                         for i, m in enumerate(res["measures"])))
    want_queries = recon_queries + [
        q for p in props for q in _k10_test_queries(
            p["table"], p["name"], p["expression"], p["groupBy"])]
    report.equal("K10.core.ok.test_queries", want_queries,
                 dax_calls(calls))
    report.field("K10.core.ok.no_upsert",
                 not any(c.get("tool") in ("fake_upsert_measure",
                                           "fake_set_annotation")
                         for c in calls))
    blob_out = (proc.stdout or "") + json.dumps(res or {},
                                              ensure_ascii=False)
    _value_free(report, "K10.core.ok.no_group_values", blob_out,
                {"K10MARK_A", "K10MARK_B"})

    # -- Sửa một lần --------------------------------------------------------------
    pbr = [{"problemId": "pb_r1", "prompt": "chi so can sua",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]}]
    prop_bad = {"name": "Chi so loi", "table": "ban_hang",
                "expression": "NOT_A_DAX_FUNCTION(", "groupBy": None}
    prop_fix = {"name": "Chi so loi", "table": "ban_hang",
                "expression": f"SUM(ban_hang[{num_col}])", "groupBy": None}
    rep_dax = dict(dax_results)
    rep_dax[_k10_test_queries("ban_hang", "Chi so loi",
                              prop_fix["expression"])[0]] = {
        "columns": ["value"], "rows": [[77.0]]}
    scenario = built()
    scenario["daxResults"] = rep_dax
    scenario["daxErrors"] = {_k10_test_queries(
        "ban_hang", "Chi so loi", "NOT_A_DAX_FUNCTION(")[0]:
        {"kind": "syntax", "message": "K10MARK_ERR_RAW"}}
    cdir = _k10_dir(root, "repair", dest, pbr)
    proc, calls, res, rlog, out = run(
        "repair", cdir, scenario,
        {"chi so can sua": [prop_bad, prop_fix]})
    report.equal("K10.core.repair.exit", 0, proc.returncode)
    report.equal("K10.core.repair.calls", 2, len(rlog))
    if len(rlog) == 2:
        second = rlog[1]
        report.field("K10.core.repair.previous",
                     second.get("previous")
                     == {"expression": "NOT_A_DAX_FUNCTION(",
                         "errorKind": "syntax"}
                     and set(second) == {"prompt", "metric", "tables",
                                         "relationships", "calendar",
                                         "uses", "previous"})
    blob = json.dumps(rlog, ensure_ascii=False) + (proc.stdout or "") \
        + json.dumps(res or {}, ensure_ascii=False)
    report.field("K10.core.repair.no_raw",
                 "K10MARK_ERR_RAW" not in blob)
    ms = measures_of(res)
    report.field("K10.core.repair.state",
                 ms.get("Chi so loi", {}).get("state") == "tested"
                 and ms["Chi so loi"].get("repaired") is True)
    # Lần hai vẫn lỗi: error, không gọi lần ba.
    prop_fix2 = {"name": "Chi so loi", "table": "ban_hang",
                 "expression": "ALSO_BAD(", "groupBy": None}
    scenario2 = built()
    scenario2["daxErrors"] = {
        _k10_test_queries("ban_hang", "Chi so loi", "NOT_A_DAX_FUNCTION(")[0]:
            {"kind": "syntax", "message": "K10MARK_ERR_RAW"},
        _k10_test_queries("ban_hang", "Chi so loi", "ALSO_BAD(")[0]:
            {"kind": "syntax", "message": "K10MARK_ERR_RAW2"}}
    cdir = _k10_dir(root, "repair2", dest, pbr)
    proc, calls, res, rlog, out = run(
        "repair2", cdir, scenario2,
        {"chi so can sua": [prop_bad, prop_fix2]})
    report.equal("K10.core.repair2.exit", 1, proc.returncode)
    report.equal("K10.core.repair2.calls", 2, len(rlog))
    ms = measures_of(res)
    report.field("K10.core.repair2.state",
                 ms.get("Chi so loi", {}).get("state") == "error"
                 and ms["Chi so loi"].get("reason") == "syntax")

    # -- Tham chiếu hỏng / tham chiếu trong chuỗi ----------------------------------
    pbu = [{"problemId": "pb_u1", "prompt": "cot khong co",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]},
           {"problemId": "pb_u2", "prompt": "tham chieu trong chuoi",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]}]
    prop_u = {"name": "Cot la", "table": "ban_hang",
              "expression": "SUM(ban_hang[khong_ton_tai])", "groupBy": None}
    prop_s = {"name": "Trong chuoi", "table": "ban_hang",
              "expression": f"COUNTROWS(FILTER(ban_hang, "
                            f"ban_hang[{text_col}] = "
                            f"\"ban_hang[khong_ton_tai]\"))",
              "groupBy": None}
    u_dax = dict(dax_results)
    u_dax[_k10_test_queries("ban_hang", "Trong chuoi",
                            prop_s["expression"])[0]] = {
        "columns": ["value"], "rows": [[5]]}
    scenario = built()
    scenario["daxResults"] = u_dax
    cdir = _k10_dir(root, "unk", dest, pbu)
    proc, calls, res, rlog, out = run(
        "unk", cdir, scenario,
        {"cot khong co": [prop_u], "tham chieu trong chuoi": [prop_s]})
    report.equal("K10.core.unk.exit", 1, proc.returncode)
    report.equal("K10.core.unk.calls", 2, len(rlog))
    ms = measures_of(res)
    report.field("K10.core.unk.state",
                 ms.get("Cot la", {}).get("state") == "rejected"
                 and ms["Cot la"].get("reason") == "unknown_object"
                 and ms.get("Trong chuoi", {}).get("state") == "tested")
    report.field("K10.core.unk.no_test",
                 [q for q in dax_calls(calls) if "Cot la" in (q or "")]
                 == [])

    # -- Từ khoá cấm ---------------------------------------------------------------
    pbf = [{"problemId": f"pb_f{i}", "prompt": f"cam thu {i}",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]}
           for i in range(6)]
    prop_f = [
        {"name": "Cam evaluate", "table": "ban_hang",
         "expression": "EVALUATE SUM(ban_hang[" + num_col + "])",
         "groupBy": None},
        {"name": "Cam define", "table": "ban_hang",
         "expression": "DEFINE VAR x = 1", "groupBy": None},
        {"name": "Cam ext", "table": "ban_hang",
         "expression": "EXTERNALMEASURE(x)", "groupBy": None},
        {"name": "Cam slash", "table": "ban_hang",
         "expression": "SUM(ban_hang[" + num_col + "]) // ghi chu",
         "groupBy": None},
        {"name": "Cam star", "table": "ban_hang",
         "expression": "/* ghi chu */ 1", "groupBy": None},
        {"name": "Cam dash", "table": "ban_hang",
         "expression": "1 -- ghi chu", "groupBy": None}]
    prop_fok = {"name": "Evaluate trong chuoi", "table": "ban_hang",
                "expression": f"IF(ban_hang[{text_col}] = "
                              f"\"EVALUATE -- /*\", 1, 0)",
                "groupBy": None}
    pbf.append({"problemId": "pb_fok", "prompt": "tu khoa trong chuoi",
                "metric": "m", "uses": [{"table": "ban_hang",
                                         "column": text_col}]})
    f_dax = dict(dax_results)
    f_dax[_k10_test_queries("ban_hang", "Evaluate trong chuoi",
                            prop_fok["expression"])[0]] = {
        "columns": ["value"], "rows": [[2]]}
    scenario = built()
    scenario["daxResults"] = f_dax
    cdir = _k10_dir(root, "forbid", dest, pbf)
    proc, calls, res, rlog, out = run(
        "forbid", cdir, scenario,
        {**{p["prompt"]: [prop_f[i]] for i, p in enumerate(pbf[:6])},
         "tu khoa trong chuoi": [prop_fok]})
    report.equal("K10.core.forbid.exit", 1, proc.returncode)
    ms = measures_of(res)
    report.field("K10.core.forbid.states",
                 all(ms.get(p["name"], {}).get("state") == "rejected"
                     and ms[p["name"]].get("reason") == "forbidden"
                     for p in prop_f)
                 and ms.get("Evaluate trong chuoi", {}).get("state")
                 == "tested")
    report.field("K10.core.forbid.no_test",
                 dax_calls(calls) == recon_queries + [_k10_test_queries(
                     "ban_hang", "Evaluate trong chuoi",
                     prop_fok["expression"])[0]])

    # -- Hình dạng phản hồi ---------------------------------------------------------
    pbshape = [{"problemId": f"pb_s{i}", "prompt": f"hinh dang {i}",
                "metric": "m", "uses": [{"table": "ban_hang",
                                         "column": num_col}]}
               for i in range(6)]
    prop_shape = [
        {"name": "Ten[co", "table": "ban_hang",
         "expression": "1", "groupBy": None},
        {"name": "x" * 101, "table": "ban_hang",
         "expression": "1", "groupBy": None},
        {"name": "Bieu thuc dai", "table": "ban_hang",
         "expression": "1" + "0" * 4000, "groupBy": None},
        {"name": "Bang la", "table": "Bang_la",
         "expression": "1", "groupBy": None},
        {"name": "Nhom la", "table": "ban_hang", "expression": "1",
         "groupBy": {"table": "ban_hang", "column": "khong_ton_tai"}},
        {"name": "Khoa thua", "table": "ban_hang",
         "expression": "1", "groupBy": None, "extra": 1}]
    cdir = _k10_dir(root, "shape", dest, pbshape)
    proc, calls, res, rlog, out = run(
        "shape", cdir, built(),
        {p["prompt"]: [prop_shape[i]]
         for i, p in enumerate(pbshape)})
    report.equal("K10.core.shape.exit", 1, proc.returncode)
    report.field("K10.core.shape.states",
                 isinstance(res, dict)
                 and all(m.get("state") == "rejected"
                         for m in res["measures"])
                 and len(res["measures"]) == 6)
    report.field("K10.core.shape.no_test",
                 dax_calls(calls) == recon_queries)

    # -- Trùng tên -------------------------------------------------------------------
    pbd = [{"problemId": "pb_d1", "prompt": "ten trung a",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]},
           {"problemId": "pb_d2", "prompt": "ten trung b",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]}]
    dup_a = {"name": "Trung ten", "table": "ban_hang",
             "expression": "1", "groupBy": None}
    dup_b = {"name": "Trung ten", "table": "ban_hang",
             "expression": "2", "groupBy": None}
    same_b = {"name": "Trung ten", "table": "ban_hang",
              "expression": "1", "groupBy": None}
    d_dax = dict(dax_results)
    for p in (dup_a, dup_b, same_b):
        d_dax[_k10_test_queries("ban_hang", "Trung ten",
                                p["expression"])[0]] = {
            "columns": ["value"], "rows": [[9]]}
    scenario = built()
    scenario["daxResults"] = d_dax
    cdir = _k10_dir(root, "dupname", dest, pbd)
    proc, calls, res, rlog, out = run(
        "dupname", cdir, scenario,
        {"ten trung a": [dup_a], "ten trung b": [dup_b]})
    report.equal("K10.core.dup.exit", 1, proc.returncode)
    ms = measures_of(res)
    report.field("K10.core.dup.states",
                 ms.get("Trung ten", {}).get("state") == "conflict"
                 and ms["Trung ten"].get("reason")
                 == "LD_MEASURE_CONFLICT")
    report.field("K10.core.dup.count",
                 isinstance(res, dict) and len(res["measures"]) == 2)
    proc, calls, res, rlog, out = run(
        "samename", cdir, scenario,
        {"ten trung a": [dup_a], "ten trung b": [same_b]})
    report.equal("K10.core.dup.merge_exit", 0, proc.returncode)
    report.field("K10.core.dup.merge",
                 isinstance(res, dict) and len(res["measures"]) == 1
                 and res["measures"][0]["state"] == "tested")

    # -- Duyệt -------------------------------------------------------------------------
    pba = [{"problemId": "pb_a1", "prompt": "tao mot",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]},
           {"problemId": "pb_a2", "prompt": "tao hai",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]},
           {"problemId": "pb_a3", "prompt": "tao ba",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": num_col}]}]
    prop_a = {"name": "Chi so mot", "table": "ban_hang",
              "expression": f"SUM(ban_hang[{num_col}])", "groupBy": None}
    prop_b = {"name": "Chi so hai", "table": "ban_hang",
              "expression": "COUNTROWS(ban_hang)", "groupBy": None}
    prop_err = {"name": "Chi so loi", "table": "ban_hang",
                "expression": "SUM(ban_hang[khong_ton_tai])",
                "groupBy": None}
    a_dax = dict(dax_results)
    for p in (prop_a, prop_b):
        a_dax[_k10_test_queries("ban_hang", p["name"],
                                p["expression"])[0]] = {
            "columns": ["value"], "rows": [[42]]}
    scenario = built()
    scenario["daxResults"] = a_dax
    cdir = _k10_dir(root, "approve", dest, pba)
    ap_responses = {"tao mot": [prop_a], "tao hai": [prop_b],
                    "tao ba": [prop_err]}
    proc, calls, res, rlog, out = run(
        "approveall", cdir, scenario, ap_responses,
        extra=("--approve", "all"))
    report.equal("K10.core.approve.all_exit", 1, proc.returncode)
    upserts = [(c.get("params") or {}).get("name") for c in calls
               if c.get("tool") == "fake_upsert_measure"]
    report.equal("K10.core.approve.all_upserts",
                 ["Chi so mot", "Chi so hai"], upserts)
    ms = measures_of(res)
    report.field("K10.core.approve.all_states",
                 ms.get("Chi so mot", {}).get("state") == "created"
                 and ms.get("Chi so hai", {}).get("state") == "created"
                 and ms.get("Chi so loi", {}).get("state") == "rejected")
    ann = next((c.get("params") for c in calls
                if c.get("tool") == "fake_set_annotation"
                and (c.get("params") or {}).get("key")
                == "LocalDataCopilot.measures"), {})
    report.equal("K10.core.approve.all_stamp",
                 json.dumps(sorted(["Chi so mot", "Chi so hai"]),
                            ensure_ascii=False), ann.get("value"))
    report.field("K10.core.approve.all_reread",
                 [c.get("tool") for c in calls
                  if c.get("method") == "tools/call"].count("fake_read_model")
                 == 2)
    proc, calls, res, rlog, out = run(
        "approvename", cdir, scenario, ap_responses,
        extra=("--approve", "Chi so loi"))
    report.equal("K10.core.approve.name_exit", 1, proc.returncode)
    report.equal("K10.core.approve.name_code", True,
                 "LD_PBI_MEASURE_NOT_READY" in out)
    report.field("K10.core.approve.name_no_upsert",
                 not any(c.get("tool") == "fake_upsert_measure"
                         for c in calls))
    proc, calls, res, rlog, out = run(
        "approveone", cdir, scenario, ap_responses,
        extra=("--approve", "CHI SO HAI"))
    report.equal("K10.core.approve.one_exit", 1, proc.returncode)
    report.equal("K10.core.approve.one_upserts", ["Chi so hai"],
                 [(c.get("params") or {}).get("name") for c in calls
                  if c.get("tool") == "fake_upsert_measure"])

    # -- Chỉ số có sẵn trong mô hình --------------------------------------------------
    foreign = [{"name": "Chi so mot", "table": "ban_hang",
                "expression": "0"}]
    scenario = built(measures=foreign)
    scenario["daxResults"] = a_dax
    cdir = _k10_dir(root, "foreign", dest, pba)
    proc, calls, res, rlog, out = run(
        "foreign", cdir, scenario, ap_responses,
        extra=("--approve", "all"))
    report.equal("K10.core.foreign.exit", 1, proc.returncode)
    report.equal("K10.core.foreign.code", True,
                 "LD_MEASURE_CONFLICT" in out)
    report.field("K10.core.foreign.no_upsert",
                 [(c.get("params") or {}).get("name") for c in calls
                  if c.get("tool") == "fake_upsert_measure"]
                 == ["Chi so hai"])
    tool_made = [{"name": "Chi so mot", "table": "ban_hang",
                  "expression": "0"}]
    scenario = built(measures=tool_made,
                     stamp=clean_id)
    scenario["model"]["annotations"]["LocalDataCopilot.measures"] = \
        json.dumps(["Chi so mot"], ensure_ascii=False)
    scenario["daxResults"] = a_dax
    proc, calls, res, rlog, out = run(
        "toolmade", cdir, scenario, ap_responses,
        extra=("--approve", "all"))
    report.equal("K10.core.toolmade.exit", 1, proc.returncode)
    report.equal("K10.core.toolmade.upserts",
                 ["Chi so mot", "Chi so hai"],
                 [(c.get("params") or {}).get("name") for c in calls
                  if c.get("tool") == "fake_upsert_measure"])
    ann = next((c.get("params") for c in calls
                if c.get("tool") == "fake_set_annotation"
                and (c.get("params") or {}).get("key")
                == "LocalDataCopilot.measures"), {})
    report.equal("K10.core.toolmade.stamp",
                 json.dumps(sorted(["Chi so mot", "Chi so hai"]),
                            ensure_ascii=False), ann.get("value"))

    # -- Gói có bảng lịch -----------------------------------------------------------------
    pbc = [{"problemId": "pb_c1", "prompt": "doanh thu theo ngay",
            "metric": "m", "uses": [{"table": "ban_hang",
                                     "column": "Ngay"}]}]
    prop_c = {"name": "Theo ngay", "table": "ban_hang",
              "expression": f"SUM(ban_hang[{num_col}])", "groupBy": None}
    c_dax = dict(dax_results)
    c_dax[_k10_test_queries("ban_hang", "Theo ngay",
                            prop_c["expression"])[0]] = {
        "columns": ["value"], "rows": [[3.5]]}
    scenario = built()
    scenario["daxResults"] = c_dax
    scenario["model"]["tables"].append({
        # The Calendar table the step-9 build would already have created;
        # the package only advertises it when `read_model` shows it.
        "name": "Calendar", "calculated": True, "marked": True,
        "dateColumn": "Date",
        "daxExpression": _k9_calendar_dax(2026, 2026),
        "columns": [{"name": "Date", "type": "date"},
                    {"name": "Year", "type": "number"},
                    {"name": "Quarter", "type": "text"},
                    {"name": "Month", "type": "number"},
                    {"name": "MonthName", "type": "text"},
                    {"name": "Day", "type": "number"}]})
    cdir = _k10_dir(root, "calpkg", dest, pbc)
    proc, calls, res, rlog, out = run(
        "calpkg", cdir, scenario, {"doanh thu theo ngay": [prop_c]})
    report.equal("K10.core.calpkg.exit", 0, proc.returncode)
    cal_ok = len(rlog) == 1
    if cal_ok:
        package = rlog[0]
        cal_ok &= package.get("calendar") == {
            "table": "Calendar", "dateColumn": "Date",
            "linked": ["ban_hang.Ngay"]}
        cal_ok &= any(t.get("name") == "Calendar"
                      and t.get("kind") == "calendar"
                      and t.get("keys") == ["Date"]
                      for t in package.get("tables") or [])
    report.field("K10.core.calpkg.calendar", cal_ok)

    # -- C14-1: calendar.linked của gói AI khớp build trên cùng thư mục -----------
    # Craft: san_pham gets one more date column so two tables each own
    # exactly one `date` column; the problem only uses ban_hang.Ngay.
    cdir_cal = _k9_copy(root, "callink-src", dest)
    cal_doc_path = cdir_cal / "mo_hinh.json"
    cal_doc = json.loads(cal_doc_path.read_text(encoding="utf-8"))
    sp_table = next(t for t in cal_doc["tables"]
                    if t["table"] == "san_pham")
    sp_table["columns"].append({"name": "Ngay_nhap", "type": "date"})
    sp_path = cdir_cal / sp_table["file"]
    with sp_path.open(encoding="utf-8-sig", newline="") as stream:
        sp_rows = list(csv.reader(stream))
    sp_rows[0].append("Ngay_nhap")
    for row in sp_rows[1:]:
        row.append("2024-06-30")
    with sp_path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(sp_rows)
    cal_doc_path.write_text(json.dumps(cal_doc, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    cal_mirror_path = cdir_cal / "doi_chieu.json"
    cal_mirror = json.loads(cal_mirror_path.read_text(encoding="utf-8"))
    for name in ("mo_hinh.json", sp_table["file"]):
        cal_mirror["files"][name] = file_hash(cdir_cal / name)
    cal_mirror_path.write_text(json.dumps(cal_mirror, ensure_ascii=False,
                                          indent=1), encoding="utf-8")
    pb_cal = [{"problemId": "pb_cal", "prompt": "doanh thu theo ngay ban",
               "metric": "m", "uses": [{"table": "ban_hang",
                                        "column": "Ngay"}]}]
    prop_cal = {"name": "Theo ngay", "table": "ban_hang",
                "expression": f"SUM(ban_hang[{num_col}])", "groupBy": None}
    cdir_cal2 = _k10_dir(root, "callink", cdir_cal, pb_cal)
    build_scen = {"instances": [{"instanceId": "inst_1",
                                 "title": "Sample.pbix"}],
                  "daxResults": dict(dax_results)}
    proc_b, calls_b, res_b, closed_b = _k9_cli(
        root, "callink-build", cdir_cal2, build_scen)
    gone.append(closed_b)
    linked = ((res_b or {}).get("calendar") or {}).get("linked")
    want_linked = [f"{t['table']}.{one[0]}"
                   for t in cal_doc["tables"]
                   for one in [[c["name"] for c in t["columns"]
                                if c["type"] == "date"]]
                   if len(one) == 1]
    report.field("K10.core.callink.build_ok",
                 proc_b.returncode == 0 and linked == want_linked)
    cal_dax = dict(dax_results)
    cal_dax[_k10_test_queries("ban_hang", "Theo ngay",
                              prop_cal["expression"])[0]] = {
        "columns": ["value"], "rows": [[3.5]]}
    scen_cal = built()
    scen_cal["daxResults"] = cal_dax
    scen_cal["model"]["tables"].append({
        "name": "Calendar", "calculated": True, "marked": True,
        "dateColumn": "Date",
        "daxExpression": _k9_calendar_dax(2024, 2026),
        "columns": [{"name": "Date", "type": "date"},
                    {"name": "Year", "type": "number"},
                    {"name": "Quarter", "type": "text"},
                    {"name": "Month", "type": "number"},
                    {"name": "MonthName", "type": "text"},
                    {"name": "Day", "type": "number"}]})
    scen_cal["model"]["parameters"]["CleanDataFolder"] = str(cdir_cal2)
    proc, calls, res, rlog, out = run(
        "callink", cdir_cal2, scen_cal,
        {"doanh thu theo ngay ban": [prop_cal]})
    report.equal("K10.core.callink.exit", 0, proc.returncode)
    cal2_ok = len(rlog) == 1 and isinstance(linked, list) \
        and len(linked) == 2
    if cal2_ok:
        package = rlog[0]
        # The exact list the build above reported for this same folder.
        cal2_ok &= package.get("calendar") == {
            "table": "Calendar", "dateColumn": "Date", "linked": linked}
    report.field("K10.core.callink.calendar", cal2_ok)

    # -- C14-2: lỗi MCP giữa chừng giữ phần kết quả đã xử lý ---------------------
    hang_query = _k10_test_queries(props[1]["table"], props[1]["name"],
                                   props[1]["expression"])[0]
    scen_hang = built(dax=ok_dax)
    scen_hang["hangOnQueries"] = [hang_query]
    proc, calls, res, rlog, out = run(
        "hangmid", root / "k9src-m-ok", scen_hang, responses,
        mcp_timeout=2)
    report.equal("K10.core.hangmid.exit", 1, proc.returncode)
    report.equal("K10.core.hangmid.responder", 3, len(rlog))
    got_states = [(m.get("state"), m.get("reason"))
                  for m in (res or {}).get("measures") or []]
    report.equal("K10.core.hangmid.states",
                 [("tested", None), ("error", "LD_PBI_MCP_TIMEOUT"),
                  ("error", "LD_PBI_MCP_TIMEOUT")], got_states)
    report.field("K10.core.hangmid.error",
                 isinstance(res, dict)
                 and (res.get("error") or {}).get("code")
                 == "LD_PBI_MCP_TIMEOUT")

    # -- C14-3: lỗi upsert giữa chừng vẫn ghi dấu chỉ số đã tạo -------------------
    scen_pc = built()
    scen_pc["daxResults"] = a_dax
    scen_pc["failOnCall"] = {"fake_upsert_measure": 2}
    proc, calls, res, rlog, out = run(
        "partcreate", root / "k9src-m-approve", scen_pc, ap_responses,
        extra=("--approve", "all"))
    report.equal("K10.core.partcreate.exit", 1, proc.returncode)
    report.equal("K10.core.partcreate.upserts",
                 ["Chi so mot", "Chi so hai"],
                 [(c.get("params") or {}).get("name") for c in calls
                  if c.get("tool") == "fake_upsert_measure"])
    ms = measures_of(res)
    report.field("K10.core.partcreate.states",
                 ms.get("Chi so mot", {}).get("state") == "created"
                 and ms.get("Chi so hai", {}).get("state") == "error"
                 and ms.get("Chi so loi", {}).get("state") == "rejected")
    ann = next((c.get("params") for c in calls
                if c.get("tool") == "fake_set_annotation"
                and (c.get("params") or {}).get("key")
                == "LocalDataCopilot.measures"), {}) or {}
    report.equal("K10.core.partcreate.stamp",
                 json.dumps(["Chi so mot"], ensure_ascii=False),
                 ann.get("value"))
    report.field("K10.core.partcreate.error",
                 isinstance(res, dict)
                 and (res.get("error") or {}).get("code")
                 == "LD_PBI_MCP_ERROR")

    # -- Toàn cục -------------------------------------------------------------------
    report.field("K10.core.proc.gone", all(gone))
    report.field("K10.core.files.intact",
                 {p.name: file_hash(p) for p in dest.iterdir() if p.is_file()}
                 == dest_hash
                 and {p.name: file_hash(p)
                      for p in sources.iterdir() if p.is_file()} == src_hash)

    if mcp is not None:
        check_level10_http(report, client, server, root, mcp,
                           measure_responder)
    check_level10_capability(report)


def check_level10_http(report, client, server, root, mcp,
                       measure_responder) -> None:
    """The step-10 commands over HTTP against the scripted MCP (T218)."""
    token = client.token
    sid = server.app.runtime.sessions.authenticate(
        token, touch=False).session_id
    gone = []

    def case(name, scenario, wait_child=False):
        _pbi_http_case(mcp, root, "f014-k10", name, scenario, gone,
                       wait_child)

    def calls():
        return _pbi_mcp_calls(mcp["log"])

    state0 = _pbi_write_scan(server.app, token, sid)
    if state0 is None or state0[2] is None:
        report.skip("K10.http", "no write-mode pass C to build on")
        return
    scan_id, clean_id, dest = state0
    dest_path = Path(dest)
    err_bodies = []

    def err(res):
        err_bodies.append(res.get("error"))
        return res

    def docs():
        doc = json.loads((dest_path / "mo_hinh.json")
                         .read_text(encoding="utf-8"))
        mirror = json.loads((dest_path / "doi_chieu.json")
                            .read_text(encoding="utf-8"))
        return doc, mirror

    doc, mirror = docs()
    dax_http = _k9_dax_results(doc, mirror)

    # -- propose sau một lần dựng lệch đối chiếu ------------------------------------------
    wrong = deepcopy(dax_http)
    first_q = sorted(wrong)[0]
    wrong[first_q] = {"columns": wrong[first_q].get("columns") or ["rows"],
                      "rows": [[-999] + (r[1:] if len(r) > 1 else [])
                               for r in wrong[first_q].get("rows") or []]}
    case("mismatch", {"instances": [{"instanceId": "inst_1",
                                     "title": "A"}],
                      "daxResults": wrong})
    _s, started = client.call("/api/large/pbi/build/start",
                              {"scanId": scan_id,
                               "instanceId": "inst_1"})
    job_mm = started.get("jobId")
    if job_mm:
        _wait_job(client, job_mm)
        _s, _r = client.call("/api/large/pbi/build/result",
                             {"jobId": job_mm})
    responder_before = getattr(measure_responder, "calls", 0)
    status, res = client.call("/api/large/pbi/measures/propose",
                              {"scanId": scan_id})
    report.equal("K10.http.propose.mismatch_build", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_BUILD_REQUIRED")
    report.equal("K10.http.propose.mismatch_build.responder",
                 responder_before,
                 getattr(measure_responder, "calls", 0))

    # -- bài toán mới (dùng cột ngày → bảng lịch trong gói) ---------------------------------
    tables_http = sorted(t["table"] for t in doc["tables"])
    t0 = tables_http[0]
    # The last write pass C may be the F013 copy, whose event table can
    # lack number/text columns — fall back to any real column so `uses`
    # and the scripted expressions stay valid.
    t0_cols = [c["name"] for t in doc["tables"] if t["table"] == t0
               for c in t["columns"]]
    any_col = t0_cols[0] if t0_cols else "c"
    num_col = next((c["name"] for t in doc["tables"]
                    if t["table"] == t0
                    for c in t["columns"] if c["type"] == "number"), None) \
        or any_col
    text_col = next((c["name"] for t in doc["tables"]
                     if t["table"] == t0
                     for c in t["columns"] if c["type"] == "text"), None) \
        or any_col
    date_pair = next(((t["table"], c["name"]) for t in doc["tables"]
                      for c in t["columns"] if c["type"] == "date"), None)
    other_pair = next(((t["table"], c["name"]) for t in doc["tables"]
                       if t["table"] != t0
                       for c in t["columns"]), None)
    prompts = ["tong so lieu", "dem dong", "theo nhom", "max so lieu",
               "trung binh", "chi so loi"]
    uses_map = {
        prompts[0]: [{"table": t0, "column": num_col}],
        prompts[1]: [{"table": t0, "column": num_col}],
        prompts[2]: [{"table": t0, "column": num_col}] + (
            [{"table": other_pair[0], "column": other_pair[1]}]
            if other_pair else []),
        prompts[3]: [{"table": t0, "column": num_col}],
        prompts[4]: [{"table": t0, "column": num_col}],
        prompts[5]: ([{"table": date_pair[0], "column": date_pair[1]}]
                     if date_pair
                     else [{"table": t0, "column": text_col}]),
    }

    class HttpProblemResponder:
        calls = 0

        def __call__(self, request):
            self.calls += 1
            return {"metric": "m",
                    "uses": uses_map.get((request or {}).get("prompt"))
                    or []}

    prev_runner = server.app.assistant_problem_runner
    server.app.assistant_problem_runner = HttpProblemResponder()
    _s, _ = client.call("/api/large/problems",
                        {"scanId": scan_id, "problems": prompts})
    server.app.assistant_problem_runner = prev_runner
    _s, started = client.call("/api/large/clean/start",
                              {"scanId": scan_id, "mode": "write"})
    job_w3 = started.get("jobId")
    if job_w3:
        _wait_job(client, job_w3)
        _s, res_w = client.call("/api/large/clean/result",
                                {"jobId": job_w3})
        clean_id = res_w.get("cleanId") or clean_id
    doc, mirror = docs()
    dax_http = _k9_dax_results(doc, mirror)
    needed_http, _rels = _pbi_calendar_expect(doc)
    expect_linked = [f"{t['table']}.{ds[0]}" for t in doc["tables"]
                     for ds in [[c["name"] for c in t["columns"]
                                 if c["type"] == "date"]]
                     if len(ds) == 1]

    # cleanId của lần dựng đã lệch thư mục vừa ghi lại.
    status, res = client.call("/api/large/pbi/measures/propose",
                              {"scanId": scan_id})
    report.equal("K10.http.propose.stale_clean", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_BUILD_REQUIRED")

    # -- dựng lượt đạt trên thư mục mới ----------------------------------------------------
    case("build", {"instances": [{"instanceId": "inst_1", "title": "A"}],
                   "daxResults": dax_http})
    _s, started = client.call("/api/large/pbi/build/start",
                              {"scanId": scan_id,
                               "instanceId": "inst_1"})
    job_b = started.get("jobId")
    if job_b:
        _wait_job(client, job_b)
        _s, res_b = client.call("/api/large/pbi/build/result",
                                {"jobId": job_b})
        report.field("K10.http.build.ok",
                     _s == 200 and (res_b.get("reconcile") or {})
                     .get("allMatch") is True)
        cal = res_b.get("calendar") or {}
        report.field("K10.http.build.calendar",
                     cal.get("created") is needed_http
                     and (not needed_http
                          or cal.get("linked") == expect_linked))

    # -- propose qua HTTP -------------------------------------------------------------------
    props = [
        {"name": "Tong so", "table": t0,
         "expression": f"SUM({t0}[{num_col}])", "groupBy": None},
        {"name": "Dem dong", "table": t0,
         "expression": f"COUNTROWS({t0})", "groupBy": None},
        {"name": "Theo nhom", "table": t0,
         "expression": f"COUNTROWS({t0})",
         "groupBy": {"table": t0, "column": text_col}},
        {"name": "Lon nhat", "table": t0,
         "expression": f"MAX({t0}[{num_col}])", "groupBy": None},
        {"name": "Trung binh", "table": t0,
         "expression": f"AVERAGE({t0}[{num_col}])", "groupBy": None},
        {"name": "Chi so loi", "table": t0,
         "expression": "NOT_A_DAX((", "groupBy": None},
    ]
    if measure_responder is not None:
        measure_responder.responses = {
            prompts[i]: [props[i]] for i in range(6)}
    prop_dax = dict(dax_http)
    for i, p in enumerate(props[:5]):
        for j, q in enumerate(_k10_test_queries(
                p["table"], p["name"], p["expression"],
                p.get("groupBy"))):
            prop_dax[q] = {"columns": ["value"] if j == 0 else
                           [p["groupBy"]["column"], "value"],
                           "rows": [[3.5 + i]] if j == 0 else
                           [["K10H_A", 1], ["K10H_B", 2]]}
    for q in _k10_test_queries(props[3]["table"], props[3]["name"],
                               props[3]["expression"]):
        prop_dax[q] = {"columns": ["value"], "rows": [[0]]}
    scen_prop = {"instances": [{"instanceId": "inst_1", "title": "A"}],
                 "model": _pbi_built_model(doc, mirror, dest_path,
                                          clean_id),
                 "daxResults": prop_dax,
                 "daxErrors": {q: {"kind": "other", "message": "x"}
                               for q in _k10_test_queries(
                                   props[5]["table"], props[5]["name"],
                                   props[5]["expression"])}}
    case("propose", scen_prop)
    responder_before = getattr(measure_responder, "calls", 0)
    status, started = client.call("/api/large/pbi/measures/propose",
                                  {"scanId": scan_id})
    job_prop = started.get("jobId")
    report.equal("K10.http.propose.start", 200, status)
    got_measures = []
    if job_prop:
        _wait_job(client, job_prop)
        status, res = client.call("/api/large/pbi/measures/result",
                                  {"jobId": job_prop})
        report.equal("K10.http.propose.result", 200, status)
        got_measures = res.get("measures") or []
        report.field("K10.http.propose.count", len(got_measures) == 6)
        report.equal("K10.http.propose.states",
                     ["tested"] * 5 + ["error"],
                     [m.get("state") for m in got_measures])
        report.equal("K10.http.propose.responder_calls",
                     responder_before + 6,
                     getattr(measure_responder, "calls", 0))
        reqs = getattr(measure_responder, "requests", [])[-6:]
        report.field("K10.http.propose.payload",
                     len(reqs) == 6 and all(
                         set(r or {}) == {"prompt", "metric", "tables",
                                          "relationships", "calendar",
                                          "uses"}
                         and r.get("uses")
                         for r in reqs))
        if needed_http:
            report.field("K10.http.propose.calendar",
                         all((r.get("calendar") or {}).get("linked")
                             == expect_linked for r in reqs))
    ready_ids = [m.get("measureId") for m in got_measures
                 if m.get("state") == "tested"]
    error_ids = [m.get("measureId") for m in got_measures
                 if m.get("state") == "error"]

    # -- create: từ chối trước MCP ---------------------------------------------------------
    calls_n = len(calls())
    status, res = client.call("/api/large/pbi/measures/create",
                              {"scanId": scan_id,
                               "measureIds": error_ids or ["ms_x"]})
    report.equal("K10.http.create.error_state", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_MEASURE_NOT_READY")
    status, res = client.call("/api/large/pbi/measures/create",
                              {"scanId": scan_id,
                               "measureIds": ["ms_bogus"]})
    report.equal("K10.http.create.unknown", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_MEASURE_NOT_READY")
    report.equal("K10.http.create.no_calls", calls_n, len(calls()))
    report.field("K10.http.create.no_upsert_before",
                 not any(c.get("tool") == "fake_upsert_measure"
                         for c in calls()))

    # -- create: hai chỉ số đã tested -----------------------------------------------------
    case("create", scen_prop)
    status, res = client.call("/api/large/pbi/measures/create",
                              {"scanId": scan_id,
                               "measureIds": ready_ids[:2]})
    report.equal("K10.http.create.status", 200, status)
    made = res.get("measures") or []
    report.field("K10.http.create.states",
                 [m.get("state") for m in made]
                 == ["created"] * len(ready_ids[:2])
                 if made else False)
    upserts = [(c.get("params") or {}).get("name") for c in calls()
               if c.get("tool") == "fake_upsert_measure"]
    report.equal("K10.http.create.upserts",
                 [p["name"] for p in props[:2]], upserts)

    # -- D14-3: tạo dở — chỉ số đầu tạo được, chỉ số sau lỗi --------------------------------
    # Six proposals give five tested ids: ready_ids[:2] went to the clean
    # create above, ready_ids[2:4] drive this partial case, ready_ids[4]
    # feeds the hang case. failOnCall makes the second upsert_measure of
    # this child fail while the first lands.
    partial = dict(scen_prop)
    partial["failOnCall"] = {"fake_upsert_measure": 2}
    case("create-partial", partial, wait_child=True)
    status, res = client.call("/api/large/pbi/measures/create",
                              {"scanId": scan_id,
                               "measureIds": ready_ids[2:4]})
    report.equal("K10.http.create.partial.status", 200, status)
    made2 = res.get("measures") or []
    report.field("K10.http.create.partial.states",
                 [m.get("state") for m in made2] == ["created", "error"])
    # The created measure is no longer `tested` in the session record.
    status, res = client.call("/api/large/pbi/measures/create",
                              {"scanId": scan_id,
                               "measureIds": ready_ids[2:3]})
    report.equal("K10.http.create.partial.not_ready", True,
                 status == 400
                 and (err(res).get("error") or {}).get("code")
                 == "LD_PBI_MEASURE_NOT_READY")
    # measures/result of the session reflects the new per-item states
    # (the contract's state set already includes "created").
    _s, res_r2 = client.call("/api/large/pbi/measures/result",
                             {"jobId": job_prop})
    by_id2 = {m.get("measureId"): m.get("state")
              for m in (res_r2.get("measures") or [])}
    report.field("K10.http.create.partial.result_states",
                 [by_id2.get(mid) for mid in ready_ids[2:4]]
                 == ["created", "error"])

    # -- D14-2: lệnh đồng bộ create bị chặn thời gian -------------------------------------
    hang = dict(scen_prop)
    hang["hangOn"] = "fake_upsert_measure"
    case("create-hang", hang, wait_child=True)
    long_client = LocalHTTP(server.server_address[1], timeout=60)
    long_client.token = token
    started_at = time.perf_counter()
    try:
        status, res = long_client.call(
            "/api/large/pbi/measures/create",
            {"scanId": scan_id, "measureIds": ready_ids[4:5]})
        hang_code = (res.get("error") or {}).get("code")
    except Exception:
        status, hang_code = 0, None
    elapsed = time.perf_counter() - started_at
    report.equal("K10.http.create.timeout",
                 (400, "LD_PBI_MCP_TIMEOUT", True),
                 (status, hang_code, elapsed < 45))
    # Renaming the log proves the last hung fake child was reaped.
    case("create-hang-gone", scen_prop, wait_child=True)

    # -- ghi lại file sạch → cổng build đóng ----------------------------------------------
    _s, started = client.call("/api/large/clean/start",
                              {"scanId": scan_id, "mode": "write"})
    job_w4 = started.get("jobId")
    if job_w4:
        _wait_job(client, job_w4)
        status, res = client.call("/api/large/pbi/measures/propose",
                                  {"scanId": scan_id})
        report.equal("K10.http.rewrite.propose", True,
                     status == 400
                     and (err(res).get("error") or {}).get("code")
                     == "LD_PBI_BUILD_REQUIRED")
        status, res = client.call("/api/large/pbi/measures/create",
                                  {"scanId": scan_id,
                                   "measureIds": ready_ids[:1]})
        report.equal("K10.http.rewrite.create", True,
                     status == 400
                     and (err(res).get("error") or {}).get("code")
                     == "LD_PBI_BUILD_REQUIRED")

    # -- vòng đời phiên + cách ly ------------------------------------------------------------
    # Bootstrap opens a NEW session only when the current one is retired —
    # and doing so tombstones the old session's jobs — so the lifecycle
    # checks run last: close the live session, then a fresh one cannot
    # read the tombstoned jobs.
    store = getattr(server.app, "_large_pbi", None)
    if store is not None:
        store["_http_sentinel"] = {"sid": sid}
    _s, _closed = client.call("/api/session/close", {})
    report.equal("K10.http.close.status", 200, _s)
    # Session close defers invalidation while a job pin is held; the
    # records are dropped once the last pin releases.
    for _ in range(100):
        if "_http_sentinel" not in \
                (getattr(server.app, "_large_pbi", None) or {}):
            break
        time.sleep(0.1)
    report.field("K10.http.close.cleanup",
                 not any(e.get("sid") == sid for e in
                         (getattr(server.app, "_large_pbi", None) or {})
                         .values()))
    if job_prop:
        client2 = LocalHTTP(server.server_address[1], timeout=10)
        _s, boot2 = client2.call("/api/bootstrap")
        client2.token = boot2.get("token") or ""
        _s2, res2 = client2.call("/api/large/pbi/measures/result",
                                 {"jobId": job_prop})
        report.equal("K10.http.session.result", True,
                     _s2 == 400
                     and (res2.get("error") or {}).get("code")
                     == "LD_JOB_UNKNOWN")
        client2.call("/api/session/close", {})

    # -- toàn cục ----------------------------------------------------------------------------
    report.field("K10.http.proc.gone", all(gone))
    err_text = json.dumps(err_bodies, ensure_ascii=False)
    report.field("K10.http.errors.free",
                 err_bodies and str(dest_path) not in err_text
                 and str(root) not in err_text)


def check_level10_capability(report: Report) -> None:
    """T224/E1: ``largePowerBiV1`` is true only when an MCP command AND a
    verified mapping file both exist; ``largeDataV1`` is unchanged."""
    saved_env = os.environ.pop("LDC_PBI_MCP_COMMAND", None)
    try:
        fake_cmd = [sys.executable, str(_FAKE_MCP),
                    "--scenario", "{}", "--log", os.devnull]
        variants = [
            # (name, create_server kwargs, env cmd, expected)
            ("injected.fake",
             {"large_pbi_mcp_command": fake_cmd,
              "large_pbi_mapping": "fake"}, None, True),
            ("none", {}, None, False),
            ("cmd.microsoft",
             {"large_pbi_mcp_command": fake_cmd,
              "large_pbi_mapping": "microsoft"}, None, False),
            ("env.fake", {"large_pbi_mapping": "fake"},
             json.dumps(fake_cmd), True),
        ]
        for name, kwargs, env_cmd, expected in variants:
            if env_cmd is None:
                os.environ.pop("LDC_PBI_MCP_COMMAND", None)
            else:
                os.environ["LDC_PBI_MCP_COMMAND"] = env_cmd
            srv = None
            try:
                srv = create_server(
                    port=0,
                    runner=DisabledRunner(), codex_runner=DisabledRunner(),
                    pq_runner=DisabledRunner(),
                    pq_codex_runner=DisabledRunner(),
                    pq_typed_runner=DisabledRunner(),
                    problem_chain_planner=DisabledRunner(),
                    assistant_plan_runner=DisabledRunner(),
                    assistant_quality_runner=DisabledRunner(),
                    **kwargs)
                thread = threading.Thread(
                    target=srv.serve_forever, daemon=True,
                    name="f014-cap-" + name)
                thread.start()
                cli = LocalHTTP(srv.server_address[1], timeout=10)
                status, boot = cli.call("/api/bootstrap")
                caps = boot.get("capabilities") or {}
                report.equal(f"K10.cap.{name}.status", 200, status)
                # A missing key fails too: None never equals the expected.
                report.equal(f"K10.cap.{name}.largePowerBiV1",
                             expected, caps.get("largePowerBiV1"))
                report.equal(f"K10.cap.{name}.largeDataV1",
                             True, caps.get("largeDataV1"))
            finally:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
    finally:
        os.environ.pop("LDC_PBI_MCP_COMMAND", None)
        if saved_env is not None:
            os.environ["LDC_PBI_MCP_COMMAND"] = saved_env


def check_large_ui(report: Report, client: LocalHTTP, bootstrap: dict,
                   expect_powerbi: bool = False) -> None:
    """T126: the large-data flow is published (capability + static asset)."""
    capabilities = bootstrap.get("capabilities") or {}
    report.equal("T126.capability.largeDataV1", True,
                 capabilities.get("largeDataV1") is True)
    report.equal("K1.cap.largeDataV1", True,
                 capabilities.get("largeDataV1") is True)
    report.equal("K1.cap.folderImportV1", False,
                 capabilities.get("folderImportV1"))
    report.equal("K1.cap.largePowerBiV1", expect_powerbi,
                 capabilities.get("largePowerBiV1"))
    connection = http.client.HTTPConnection("127.0.0.1", client.port,
                                            timeout=client.timeout)
    try:
        headers = {"Connection": "close"}
        if client.token:
            headers["X-Local-Token"] = client.token
        connection.request("GET", "/assets/large_flow.js", None, headers)
        response = connection.getresponse()
        response.read()
        content_type = response.getheader("Content-Type") or ""
        report.equal("T126.asset.large_flow_js", (200, True),
                     (response.status, "javascript" in content_type))
    finally:
        connection.close()


# --- 019 T1907: CSV reader behaviour over HTTP (S3 QA; oracle from tools/perf_019.py formulas) ---

CSV019_ROWS = 20_000
CSV019_CANCEL_ROWS = 200_000


def check_csv019(report, client, server, root: Path, spill: Path) -> None:
    import perf_019
    sources = root / "csv019"
    sources.mkdir()
    rows = list(perf_019.csv_ok_rows(CSV019_ROWS))
    (sources / "csv_ok.csv").write_bytes(perf_019._csv_bytes(rows))
    big = list(perf_019.csv_ok_rows(CSV019_CANCEL_ROWS))
    (sources / "csv_big.csv").write_bytes(perf_019._csv_bytes(big))
    del big
    # Detection decodes the first 1 MiB, so the invalid byte must sit past it to reach the
    # streaming reader: record err_record is the first record starting after 1.25 MiB.
    body = bytearray(b"Ma,Ten,Gia\r\n")
    record = 1
    while len(body) < 1_310_720:
        record += 1
        body += f"{record},Ten {record},{record % 97}\r\n".encode()
    err_record = record + 1
    body += f"{err_record},B".encode() + b"\xff" + b"nh,20\r\n" + b"".join(
        f"{err_record + n},Sau,{n}\r\n".encode() for n in range(1, 20))
    (sources / "csv_err.csv").write_bytes(bytes(body))
    (sources / "csv_err_small.csv").write_bytes(b"Ma,Ten,Gia\r\n1,An,10\r\n2,B\xffnh,20\r\n")
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(sources))
    size = (sources / "csv_ok.csv").stat().st_size

    # CSV-OK: monotonic progress ending at the exact file size; rows by formula.
    job_id, _ = _start_scan(client, ["csv_ok.csv"])
    report.equal("T1907.ok.started", True, job_id is not None)
    final, bodies = _poll_scan(client, job_id, poll=0.02)
    report.equal("T1907.ok.state", "done", final.get("state"))
    read = [body.get("bytesRead", 0) for body in bodies]
    report.equal("T1907.ok.bytes_monotonic", True, all(a <= b for a, b in zip(read, read[1:])))
    report.equal("T1907.ok.bytes_final", size, final.get("bytesRead"))
    report.equal("T1907.ok.bytes_total", size, final.get("bytesTotal"))
    report.equal("T1907.ok.rows_final", CSV019_ROWS, final.get("rowsRead"))
    status, first = client.call("/api/large/scan/result", {"jobId": job_id})
    tables = (first.get("dataProfile") or {}).get("tables") or [{}]
    report.equal("T1907.ok.rowCount", CSV019_ROWS, tables[0].get("rowCount"))

    # Same source again: identical result apart from scanId and measurements.
    job_two, _ = _start_scan(client, ["csv_ok.csv"])
    _poll_scan(client, job_two, poll=0.02)
    status, second = client.call("/api/large/scan/result", {"jobId": job_two})
    differences: list[str] = []
    _collect_diff(first, second, "result", {"result.scanId", "result.passA.elapsedSeconds",
                                            "result.passA.peakMemoryBytes"}, differences)
    report.equal("T1907.ok.rerun_identical", 0, len(differences))

    # CSV-ERR inside the detection prefix: refused at selection, nothing starts. Contract
    # 012 step 1 lists only LD_SOURCE_UNREADABLE for an unreadable source at /select.
    status, refused = _select_items(client, [{"relativePath": "csv_err_small.csv"}])
    report.equal("T1907.err.detect.code", "LD_SOURCE_UNREADABLE", (refused.get("error") or {}).get("code"))
    # CSV-ERR past the prefix: the streaming reader reports the exact logical record.
    job_err, _ = _start_scan(client, ["csv_err.csv"])
    report.equal("T1907.err.started", True, job_err is not None)
    if job_err is not None:
        final, _ = _poll_scan(client, job_err, poll=0.02)
        error = final.get("error") or {}
        report.equal("T1907.err.state", "failed", final.get("state"))
        report.equal("T1907.err.code", "LD_DECODE_FAILED", error.get("code"))
        report.equal("T1907.err.row", err_record, error.get("rowNumber"))
        report.equal("T1907.err.file", "csv_err.csv", error.get("fileName"))

    # Cancel after the first checkpoint: cancelled, handles closed, no spill file left.
    before = {p.name for p in spill.iterdir()}
    job_cancel, _ = _start_scan(client, ["csv_big.csv"])
    if not report.equal("T1907.cancel.started", True, job_cancel is not None):
        return
    seen = 0
    for _ in range(6000):
        _, body = client.call("/api/large/scan/status", {"jobId": job_cancel})
        seen = body.get("rowsRead", 0)
        if seen >= 5000 or body.get("state") != "running":
            break
        time.sleep(0.01)
    client.call("/api/large/scan/cancel", {"jobId": job_cancel})
    final, _ = _poll_scan(client, job_cancel, poll=0.02)
    report.equal("T1907.cancel.after_checkpoint", True, seen >= 5000)
    report.equal("T1907.cancel.state", "cancelled", final.get("state"))
    deadline = time.time() + 30
    renamed = False
    while time.time() < deadline and not renamed:
        try:
            (sources / "csv_big.csv").rename(sources / "csv_big_moved.csv")
            renamed = True
        except OSError:
            time.sleep(0.1)
    report.equal("T1907.cancel.handle_closed", True, renamed)
    leaked = sorted(p for p in {p.name for p in spill.iterdir()} - before if p.startswith("f012-"))
    report.equal("T1907.cancel.spill_removed", 0, len(leaked))


# --- 019 QA groups (S3): T1911 RECOVERY, T1916 XLSX/SAMPLE, T1920 REL (written before 019E) ---
# Fixtures are synthetic; expectations come from the generators' formulas or the contracts.
# In-process hooks (wrappers around module attributes) only order events or inject faults.

def _qa_scan(client, names, poll=0.02):
    job, selection = _start_scan(client, names)
    if job is None:
        return None, selection, None
    final, _ = _poll_scan(client, job, poll=poll)
    status, result = client.call("/api/large/scan/result", {"jobId": job})
    return final, (result if status == 200 else None), job


def _spill_left(spill: Path) -> list:
    return sorted(p.name.split("-")[0] + "-" + p.name.split("-")[1]
                  for p in spill.iterdir() if p.name.startswith("f012-"))


def _qa_recovery(report, client, server, root: Path, spill: Path) -> None:
    import perf_019
    from pbip_assistant.sources.stream import scan as scan_mod
    src = root / "rec"
    src.mkdir()
    (src / "big.csv").write_bytes(perf_019._csv_bytes(list(perf_019.csv_ok_rows(200_000))))
    codes = [["InvoiceNo", "ProductCode", "So"]] + [[f"INV{i:08d}", f"P{i:08d}", str(i % 9)] for i in range(120_000)]
    (src / "codes.csv").write_bytes(perf_019._csv_bytes(codes))
    data, _ = perf_019._xlsx_bytes([("Mot", [["A", "B"]] + [[f"x{i}", str(i)] for i in range(3000)]),
                                    ("Hai", [["C", "D"]] + [[f"y{i}", str(i)] for i in range(3000)])])
    (src / "two.xlsx").write_bytes(data)
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(src))
    # Reference result for the rerun checks.
    final, reference, _ = _qa_scan(client, ["codes.csv"])
    report.equal("R.reference.done", "done", (final or {}).get("state"))
    # R1 source changed while the CSV is read -> LD_SOURCE_CHANGED; restore -> done.
    original = (src / "big.csv").read_bytes()
    job, _ = _start_scan(client, ["big.csv"])
    for _ in range(6000):
        _, body = client.call("/api/large/scan/status", {"jobId": job})
        if body.get("rowsRead", 0) >= 5000 or body.get("state") != "running":
            break
        time.sleep(0.01)
    with (src / "big.csv").open("ab") as stream:
        stream.write(b"999999,SKU1,1.45,2026-12-01,X,normal\r\n")
    final, _ = _poll_scan(client, job, poll=0.02)
    report.equal("R1.source_changed.state", "failed", final.get("state"))
    report.equal("R1.source_changed.code", "LD_SOURCE_CHANGED", (final.get("error") or {}).get("code"))
    (src / "big.csv").write_bytes(original)
    report.equal("R1.spill_clean", [], _spill_left(spill))
    # R2 workbook changes when the scan moves to its second sheet.
    original_iter = scan_mod.iter_rows
    calls = []

    def touching(path, reading, *args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            stat = Path(path).stat()
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
        return original_iter(path, reading, *args, **kwargs)
    scan_mod.iter_rows = touching
    try:
        final, _, _ = _qa_scan(client, ["two.xlsx"])
    finally:
        scan_mod.iter_rows = original_iter
    report.equal("R2.sheet_switch.code", "LD_SOURCE_CHANGED", ((final or {}).get("error") or {}).get("code"))
    # R3 I/O error on the second table -> failed with a source code, nothing left behind.
    calls.clear()

    def failing(path, reading, *args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise OSError(5, "injected I/O error")
        return original_iter(path, reading, *args, **kwargs)
    scan_mod.iter_rows = failing
    try:
        final, _, _ = _qa_scan(client, ["codes.csv", "big.csv"])
    finally:
        scan_mod.iter_rows = original_iter
    report.equal("R3.io_error.state", "failed", (final or {}).get("state"))
    report.equal("R3.io_error.code", "LD_SOURCE_UNREADABLE", ((final or {}).get("error") or {}).get("code"))
    report.equal("R3.spill_clean", [], _spill_left(spill))
    # R4 no temp space when counters spill -> failed, no partial file; restored -> identical result.
    original_mkstemp = tempfile.mkstemp

    def full(*args, **kwargs):
        if str(kwargs.get("prefix", args[1] if len(args) > 1 else "")).startswith("f012-"):
            raise OSError(28, "No space left on device (injected)")
        return original_mkstemp(*args, **kwargs)
    tempfile.mkstemp = full
    try:
        final, _, _ = _qa_scan(client, ["codes.csv"])
    finally:
        tempfile.mkstemp = original_mkstemp
    report.equal("R4.no_space.state", "failed", (final or {}).get("state"))
    report.equal("R4.no_space.code", "LD_SOURCE_UNREADABLE", ((final or {}).get("error") or {}).get("code"))
    report.equal("R4.spill_clean", [], _spill_left(spill))
    final, again, _ = _qa_scan(client, ["codes.csv"])
    diffs: list[str] = []
    _collect_diff(reference, again, "result", {"result.scanId", "result.passA.elapsedSeconds",
                                               "result.passA.peakMemoryBytes"}, diffs)
    report.equal("R4.rerun_identical", 0, len(diffs))
    # R5 session closed during a scan -> the job ends, temp is removed; a new session reruns identically.
    job, _ = _start_scan(client, ["codes.csv"])
    for _ in range(6000):
        _, body = client.call("/api/large/scan/status", {"jobId": job})
        if body.get("rowsRead", 0) >= 60_000 or body.get("state") != "running":
            break
        time.sleep(0.01)
    status, _ = client.call("/api/session/close", {})
    report.equal("R5.close.status", 200, status)
    for _ in range(3000):
        if not _spill_left(spill):
            break
        time.sleep(0.01)
    report.equal("R5.spill_clean", [], _spill_left(spill))
    status, boot = client.call("/api/bootstrap")
    client.token = boot.get("token")
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(src))
    final, again, _ = _qa_scan(client, ["codes.csv"])
    diffs = []
    _collect_diff(reference, again, "result", {"result.scanId", "result.passA.elapsedSeconds",
                                               "result.passA.peakMemoryBytes"}, diffs)
    report.equal("R5.new_session_rerun_identical", 0, len(diffs))
    report.skip("R6.confirm_lost_resend", "covered by K4.confirm.retry/changed in --through 4")


def _qa_xlsx(report, client, server, root: Path, spill: Path) -> None:
    import perf_019
    from datetime import date, timedelta
    src = root / "xlsx"
    for folder, d1904, prefix in (("a", False, "A"), ("b", True, "B")):
        (src / folder).mkdir(parents=True)
        big = [["SKU", "Ten", "Ngay", "Gia"]] + [[f"{prefix}{i:06d}", f"Ten {i % 300}", ("d", 46000 + i % 40),
                                                 ("n", 1000 + i)] for i in range(1, 3001)]
        small = [["Ma", "Ten"]] + [[f"{prefix}K{i}", f"Nhom {i % 9}"] for i in range(1, 201)]
        data, _ = perf_019._xlsx_bytes([(f"{prefix}_SP", big), ("Trong", None), (f"{prefix}_Npp", small)],
                                       date1904=d1904)
        (src / folder / "danh_muc.xlsx").write_bytes(data)
    bad, _ = perf_019._xlsx_bytes([("Cong_thuc", [["A", "B"], ["1", ("f", "A2*2")]])])
    (src / "cong_thuc.xlsx").write_bytes(bad)
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(src))
    # X1 untick one sheet: only the chosen sheet becomes a table; empty sheet never listed.
    status, sel = _select_items(client, [{"relativePath": "a/danh_muc.xlsx", "sheets": ["A_SP"]}])
    report.equal("X1.untick.tables", ["a/danh_muc.xlsx"], [f.get("name") and "a/danh_muc.xlsx" for f in sel.get("files", [])])
    report.equal("X1.untick.sheet", ["A_SP"], [f.get("sheet") for f in sel.get("files", [])])
    # X2 two workbooks with the same basename in two folders, both multi-sheet.
    items = [{"relativePath": "a/danh_muc.xlsx"}, {"relativePath": "b/danh_muc.xlsx"}]
    status, sel = _select_items(client, items)
    report.equal("X2.same_basename.ready", True, sel.get("ready"))
    report.equal("X2.same_basename.tables", sorted(["A_SP", "A_Npp", "B_SP", "B_Npp"]),
                 sorted(f.get("tableName") for f in sel.get("files", [])))
    status, started = client.call("/api/large/scan/start", {"selectionId": sel.get("selectionId")})
    final, _ = _poll_scan(client, started.get("jobId"), poll=0.02)
    status, result = client.call("/api/large/scan/result", {"jobId": started.get("jobId")})
    tables = {t["name"]: t for t in (result.get("dataProfile") or {}).get("tables", [])}
    report.equal("X2.rows", {"A_SP": 3000, "A_Npp": 200, "B_SP": 3000, "B_Npp": 200},
                 {k: v.get("rowCount") for k, v in tables.items()})
    # X3 1900 vs 1904 date systems: same serials, dates 1462 days apart (independent conversion).
    for name, d1904 in (("A_SP", False), ("B_SP", True)):
        column = next((c for c in tables.get(name, {}).get("columns", []) if c["name"] == "Ngay"), {})
        epoch = date(1904, 1, 1) if d1904 else date(1899, 12, 30)
        expected = {(epoch + timedelta(days=46000)).isoformat(), (epoch + timedelta(days=46039)).isoformat()}
        found = {str(v) for k, v in column.items() if k in {"min", "max"} and v is not None}
        report.equal(f"X3.{name}.kind", "date", column.get("kind"))
        if found:
            report.equal(f"X3.{name}.min_max", expected, found)
        else:
            report.skip(f"X3.{name}.min_max", "profile exposes no min/max for this column")
    # X4 formula without cached value stays an error case (row 2).
    final, _, _ = _qa_scan(client, ["cong_thuc.xlsx"])
    error = (final or {}).get("error") or {}
    report.equal("X4.formula_without_cache", ("failed", "LD_SOURCE_UNREADABLE", 2),
                 ((final or {}).get("state"), error.get("code"), error.get("rowNumber")))
    report.equal("X.spill_clean", [], _spill_left(spill))


def _qa_sample(report, client, server, root: Path, spill: Path, manager) -> None:
    import perf_019
    from pbip_assistant.sources.stream import scan as scan_mod
    low = root / "lower"
    low.mkdir()
    for n in range(3):
        _write_rows(low / f"full_{n}.csv", [f"c{i}" for i in range(20)],
                    [[str((r + i) % 2) for i in range(20)] for r in range(6_000)])
    lon = [[str(i)] + [str((i + j) % 2) for j in range(9)] for i in range(1, 60_001)]
    _write_rows(low / "lon.csv", ["Ma"] + [f"v{j}" for j in range(9)], lon)
    lim = root / "limit"
    lim.mkdir()
    for n in range(4):
        _write_rows(lim / f"full_{n}.csv", [f"c{i}" for i in range(10)], [["1"] * 10 for _ in range(12_000)])
    names = [f"full_{n}.csv" for n in range(3)] + ["lon.csv"]

    def prepare(folder, names):
        session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
        server.app.preparation.remember_picked_folder(session, str(folder))
        final, result, _ = _qa_scan(client, names)
        prep = LocalHTTP(server.server_address[1], timeout=300)
        prep.token = client.token
        status, body = prep.call("/api/large/sample/prepare", {"scanId": (result or {}).get("scanId")})
        return result, status, body

    def sampled(body):
        return next((s for s in body.get("sheets", []) if s.get("mode") == "sample"), {})

    # S1 lowering at least twice; kept rows equal the independent ownKey oracle at that rung.
    result, status, body = prepare(low, names)
    plan = {e["table"]: e for e in (result or {}).get("samplePlan", {}).get("tables", [])}
    entry = plan.get("lon", {})
    report.equal("S1.prepare.status", 200, status)
    lowered = ((result or {}).get("samplePlan") or {}).get("lowered")
    _, after = None, None
    sheet = sampled(body)
    levels, _ = _mode_levels(lon, 0 if entry.get("by") == "ownKey" else None)
    start_level = next((i for i, (n, d) in enumerate(SAMPLE_LEVELS)
                        if (str(n) if d == 1 else f"{n}/{d}") == (result or {}).get("samplePlan", {}).get("threshold")), None)
    report.equal("S1.mode_by", ("sample", entry.get("by")), (sheet.get("mode"), sheet.get("by", entry.get("by"))))
    candidates = {levels[i][1] for i in range(len(levels))}
    report.equal("S1.rows_match_an_oracle_rung", True, sheet.get("rows") in candidates)
    rung = next((i for i in range(len(levels)) if levels[i][1] == sheet.get("rows")), None)
    report.equal("S1.lowered_at_least_two", True,
                 rung is not None and start_level is not None and rung - start_level >= 2)
    def comparable(b):
        b = json.loads(json.dumps(b, default=str))
        for item in b.get("importItems", []):
            item["relativePath"] = "<workspace>"  # random workspace name, one-to-one
        return json.dumps({k: v for k, v in b.items() if k != "sampleId"}, sort_keys=True).replace(
            str(b.get("sampleId", "~")), "<id>")
    baseline_body = comparable(body)
    # S2 the previous rung's CSV is corrupted on disk -> output still identical (fallback or rewrite).
    original_write = scan_mod.write_csv
    written = []

    def corrupting(path, header, rows):
        size = original_write(path, header, rows)
        written.append(Path(path).name)
        if written.count(Path(path).name) == 1 and Path(path).name.startswith("lon"):
            with open(path, "ab") as stream:
                stream.write(b"tampered\n")
        return size
    scan_mod.write_csv = corrupting
    try:
        _, status, body2 = prepare(low, names)
    finally:
        scan_mod.write_csv = original_write
    report.field("S2.tampered_previous_rung_same_answer", baseline_body == comparable(body2))
    # S3 source changes between rungs -> LD_SOURCE_CHANGED, nothing kept.
    calls = []

    def touching(path, header, rows):
        size = original_write(path, header, rows)
        calls.append(1)
        if len(calls) == 4:  # after the first rung of four tables
            stat = (low / "lon.csv").stat()
            os.utime(low / "lon.csv", ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
        return size
    scan_mod.write_csv = touching
    try:
        _, status, body3 = prepare(low, names)
    finally:
        scan_mod.write_csv = original_write
    report.equal("S3.source_changed_between_rungs", "LD_SOURCE_CHANGED", (body3.get("error") or {}).get("code"))
    # S4 no rung fits -> REQUEST_LIMIT.
    _, status, body4 = prepare(lim, [f"full_{n}.csv" for n in range(4)])
    report.equal("S4.request_limit", "REQUEST_LIMIT", (body4.get("error") or {}).get("code"))
    report.equal("S.spill_clean", [], _spill_left(spill))


def _qa_rel(report, client, server, root: Path, spill: Path) -> None:
    import perf_019
    fx, manifest = perf_019.ensure_fixture("REL", 12)
    for folder in ("rel_lo_lo", "rel_lo_hi", "rel_hi_lo", "rel_hi_hi"):
        expected = manifest["expected"][folder]
        session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
        server.app.preparation.remember_picked_folder(session, str(fx / folder))
        final, result, _ = _qa_scan(client, ["fact.csv", "dim.csv"])
        model = (result or {}).get("dataModel") or {}
        ids = {t.get("name"): t.get("tableId") for t in model.get("tables", [])}
        rel = next((r for r in model.get("relationships", [])
                    if r.get("fromTable") == ids.get("fact") and r.get("toTable") == ids.get("dim")
                    and r.get("fromColumns") == ["Ma"]), {})
        # Contract 012: a relationship is listed only when matched/total >= 0.5 (MIN_MATCH_RATE).
        if expected["matchedRows"] * 2 >= expected["totalRows"]:
            report.equal(f"REL.{folder}.matched", expected["matchedRows"], rel.get("matched"))
            report.equal(f"REL.{folder}.total", expected["totalRows"], rel.get("total"))
        else:
            report.equal(f"REL.{folder}.below_min_rate_not_listed", {}, rel)
        report.equal(f"REL.{folder}.spill_clean", [], _spill_left(spill))
    # Composite grain (contract K2.h): equal to the 006 `find_grain` on the same rows, over a
    # 12,000-row table (above the 10,000-row key-table switch) whose only key is a column pair.
    comp = root / "composite"
    comp.mkdir()
    header = ["Ma_don", "Dong", "Ma_khach", "So_luong"]
    rows = [[f"DH{i // 4:05d}", str(i % 4 + 1), f"KH{i % 7:03d}", str(i % 5 + 1)] for i in range(12_000)]
    _write_rows(comp / "chi_tiet.csv", header, rows)
    legacy_tables = [{"id": _tid("chi_tiet"), "name": "chi_tiet", "header": header, "rows": rows}]
    legacy_profile = build_data_profile(legacy_tables, snapshot_hash="0" * 64)
    legacy = find_grain(legacy_tables[0], legacy_profile["tables"][0]["columns"])
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(comp))
    final, result, _ = _qa_scan(client, ["chi_tiet.csv"])
    table = next((t for t in ((result or {}).get("dataModel") or {}).get("tables", [])), {})
    grain = table.get("grain") or {}
    report.equal("REL.composite.oracle_is_pair", ["Dong", "Ma_don"], sorted(legacy["keys"]))
    report.equal("REL.composite.grain", (legacy["keys"], legacy["reason"]), (grain.get("keys"), grain.get("reason")))
    report.skip("REL.budget_branch", "needs a fixture whose 3-column combination cost exceeds the budget; written in 019E")


def _qa_budget(report, client, server, root: Path, spill: Path) -> None:
    """REL budget branch: 12 non-unique candidate columns, 20,000 rows. Contract cost per level
    is C(12, k) * rows * k: 240,000 + 2,640,000 fit 5,000,000; level 3 (13,200,000) is cut."""
    from math import comb
    src = root / "budget"
    src.mkdir()
    rows = [[f"v{(i % 10_000) % (7 + c)}_{c}" for c in range(12)] for i in range(20_000)]
    _write_rows(src / "rong.csv", [f"Cot{c}" for c in range(12)], rows)
    cost = [comb(12, k) * 20_000 * k for k in (1, 2, 3)]
    report.equal("BUDGET.oracle_cut_at_level3", True, cost[0] + cost[1] <= 5_000_000 < sum(cost))
    session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
    server.app.preparation.remember_picked_folder(session, str(src))
    final, result, _ = _qa_scan(client, ["rong.csv"])
    table = next((t for t in ((result or {}).get("dataModel") or {}).get("tables", [])), {})
    grain = table.get("grain") or {}
    report.equal("BUDGET.grain", ([], "budget"), (grain.get("keys"), grain.get("reason")))
    report.equal("BUDGET.spill_clean", [], _spill_left(spill))


def _qa_clean(report, client, server, root: Path, spill: Path) -> None:
    """CLEAN pass C without rules: keep_all on duplicate keys; row counts from the generator;
    check mode writes nothing; source change between check and write is detected."""
    import perf_019
    from pbip_assistant.coordinator.endpoints.large_clean import remember_clean_destination
    fx, manifest = perf_019.ensure_fixture("CLEAN", 12)
    for n in (100_000, 100_001):
        work = root / f"clean_{n}"
        shutil.copytree(fx / f"clean_{n}", work)  # owned copy: the write case touches it
        before = {p.name: file_hash(p) for p in work.iterdir()}
        session = server.app.runtime.sessions.authenticate(client.token, touch=False).session_id
        server.app.preparation.remember_picked_folder(session, str(work))
        final, result, _ = _qa_scan(client, ["ban_hang.csv", "tra_cuu.csv"])
        report.equal(f"CLEAN.{n}.scan", "done", (final or {}).get("state"))
        scan_id = (result or {}).get("scanId")
        for entry in (result or {}).get("duplicateKeys") or []:
            client.call("/api/large/duplicate-decision", {"scanId": scan_id, "tableId": entry["tableId"],
                                                          "choice": "keep_all"})
        cards = _decide_all_cards(report, client, scan_id, f"CLEAN.{n}")
        report.equal(f"CLEAN.{n}.cards_decided", True, cards is not None)
        dest = root / f"dest_{n}"
        dest.mkdir()
        remember_clean_destination(server.app, session, str(dest))
        status, started = client.call("/api/large/clean/start", {"scanId": scan_id, "mode": "check"})
        report.equal(f"CLEAN.{n}.check.start", 200, status)
        final, _ = _wait_job(client, started.get("jobId"))
        status, checked = client.call("/api/large/clean/result", {"jobId": started.get("jobId")})
        tables = {e["table"]: e for e in checked.get("tables") or []}
        report.equal(f"CLEAN.{n}.check.rowsOut", n, (tables.get("ban_hang") or {}).get("rowsOut"))
        report.field(f"CLEAN.{n}.check.no_files", not any(p for p in dest.iterdir() if not p.name.startswith(".")))
        if n == 100_001:
            stat = (work / "ban_hang.csv").stat()
            os.utime(work / "ban_hang.csv", ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
            status, started = client.call("/api/large/clean/start", {"scanId": scan_id, "mode": "write"})
            code = (started.get("error") or {}).get("code")
            if started.get("jobId"):
                final, _ = _wait_job(client, started["jobId"])
                code = (final.get("error") or {}).get("code") or final.get("state")
            report.equal(f"CLEAN.{n}.source_changed_between_check_and_write", "LD_SOURCE_CHANGED", code)
            continue
        status, started = client.call("/api/large/clean/start", {"scanId": scan_id, "mode": "write"})
        final, _ = _wait_job(client, started.get("jobId"))
        report.equal(f"CLEAN.{n}.write.state", "done", final.get("state"))
        out = next((p for p in dest.rglob("ban_hang*.csv")), None)
        rows = sum(1 for _ in csv.reader(out.open(encoding="utf-8-sig", newline=""))) - 1 if out else None
        report.equal(f"CLEAN.{n}.write.rows", n, rows)
        report.equal(f"CLEAN.{n}.sources_unchanged", before, {p.name: file_hash(p) for p in work.iterdir()})
    report.skip("CLEAN.multi_rule_shared_lookup", "rule-ordering/lookup-sharing cases need approved rule sets; written with 019E T1923")
    report.equal("CLEAN.spill_clean", [], _spill_left(spill))


def _qa_firstkey(report, mutant: bool = False) -> None:
    """T1922 module layer (no HTTP route exposes it): cards._FirstKeyRows keeps the FIRST row per
    key and answers in arrival order, across 10,000/20,000 batch boundaries. Independent oracle: dict."""
    from pbip_assistant.sources.stream import cards
    seq = []
    for i in range(30_000):
        key = i % 9_999 if i % 3 else i          # repeats land across 10k/20k boundaries
        row = (key * 7 + (1 if i >= 20_000 and i % 5 == 0 else 0)) & ((1 << 64) - 1)
        seq.append((key, row))
    first, expected = {}, []
    for key, row in seq:
        if key in first:
            expected.append(first[key] == row)
        else:
            first[key] = row
            expected.append(False)
    store = cards._FirstKeyRows()
    try:
        got = [store.identical(k, r) for k, r in seq]
    finally:
        store.close()
    if mutant:
        got[25_000] = not got[25_000]
    report.equal("T1922.firstkey.answers_in_order", sum(expected), sum(got))
    report.field("T1922.firstkey.exact_sequence", got == expected)
    report.equal("T1922.firstkey.conflicts_after_20000", True,
                 any(not g for g, (k, r) in zip(got[20_000:], seq[20_000:]) if k in first and first[k] != r))


def run_qa019(groups: list[str]) -> int:
    start = time.perf_counter()
    report = Report()
    temporary = tempfile.TemporaryDirectory(prefix="f019-qa-")
    root = Path(temporary.name).resolve()
    spill = root / "spill"
    spill.mkdir()
    previous_tempdir = tempfile.tempdir
    server = thread = None
    try:
        tempfile.tempdir = str(spill)
        manager = TempWorkspaceManager(root=root / "runtime", system_temp_root=root)
        disabled = DisabledRunner()
        server = create_server(
            port=0, temp_workspaces=manager, preparation_write_enabled=False,
            runner=disabled, codex_runner=disabled, pq_runner=disabled,
            pq_codex_runner=disabled, pq_typed_runner=disabled,
            problem_chain_planner=disabled, assistant_plan_runner=disabled,
            assistant_quality_runner=disabled)
        thread = threading.Thread(target=server.serve_forever, daemon=True, name="f019-qa-http")
        thread.start()
        client = LocalHTTP(server.server_address[1], timeout=120)
        status, bootstrap = client.call("/api/bootstrap")
        client.token = bootstrap.get("token")
        report.equal("QA.bootstrap", 200, status)
        for group in groups:
            try:
                if group == "recovery":
                    _qa_recovery(report, client, server, root, spill)
                elif group == "xlsx":
                    _qa_xlsx(report, client, server, root, spill)
                elif group == "sample":
                    _qa_sample(report, client, server, root, spill, manager)
                elif group == "rel":
                    _qa_rel(report, client, server, root, spill)
                elif group == "clean":
                    _qa_clean(report, client, server, root, spill)
                elif group == "firstkey":
                    _qa_firstkey(report)
                elif group == "budget":
                    _qa_budget(report, client, server, root, spill)
            except Exception as exc:
                report.equal(f"{group}.completed", "no exception", type(exc).__name__)
    finally:
        tempfile.tempdir = previous_tempdir
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=10)
        try:
            temporary.cleanup()
        except OSError as exc:
            report.equal("temporary.cleanup", "removed", type(exc).__name__)
    print(f"qa019 groups={','.join(groups)} pass={report.passed} fail={report.failed} "
          f"not_run={report.not_run} failed={report.failed_names} elapsed={time.perf_counter() - start:.3f}s")
    return 1 if report.failed else (2 if report.not_run else 0)


def run_csv019() -> int:
    start = time.perf_counter()
    report = Report()
    temporary = tempfile.TemporaryDirectory(prefix="f019-csv-")
    root = Path(temporary.name).resolve()
    spill = root / "spill"
    spill.mkdir()
    previous_tempdir = tempfile.tempdir
    server = thread = None
    try:
        # Product spill files go to tempfile's directory; point it at a directory
        # this check owns so leaks are attributable.
        tempfile.tempdir = str(spill)
        manager = TempWorkspaceManager(root=root / "runtime", system_temp_root=root)
        disabled = DisabledRunner()
        server = create_server(
            port=0, temp_workspaces=manager, preparation_write_enabled=False,
            runner=disabled, codex_runner=disabled, pq_runner=disabled,
            pq_codex_runner=disabled, pq_typed_runner=disabled,
            problem_chain_planner=disabled, assistant_plan_runner=disabled,
            assistant_quality_runner=disabled)
        thread = threading.Thread(target=server.serve_forever, daemon=True, name="f019-http")
        thread.start()
        client = LocalHTTP(server.server_address[1], timeout=60)
        status, bootstrap = client.call("/api/bootstrap")
        client.token = bootstrap.get("token")
        report.equal("T1907.bootstrap", 200, status)
        import pbip_assistant
        expected_tree = Path(os.environ.get("FLOW_CHECK_TREE") or Path(__file__).resolve().parents[1]).resolve()
        report.equal("T1907.tree_verified", True,
                     Path(pbip_assistant.__file__).resolve().is_relative_to(expected_tree))
        check_csv019(report, client, server, root, spill)
    except Exception as exc:
        report.equal("harness.completed", "no exception", type(exc).__name__)
    finally:
        tempfile.tempdir = previous_tempdir
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=10)
        try:
            temporary.cleanup()
        except OSError as exc:
            report.equal("temporary.cleanup", "removed", type(exc).__name__)
    print(f"csv019 pass={report.passed} fail={report.failed} not_run={report.not_run} "
          f"elapsed={time.perf_counter() - start:.3f}s")
    return 1 if report.failed else (2 if report.not_run else 0)


def run(through: int, scale: str) -> int:
    start = time.perf_counter()
    report = Report()
    temporary = tempfile.TemporaryDirectory(prefix="f012-flow-")
    root = Path(temporary.name).resolve()
    sources = root / "sources"
    sources13 = root / "f013"
    server = thread = manager = None
    expected = expected13 = None
    try:
        generate(sources, scale)
        expected = json.loads((sources / "expected.json").read_text(encoding="utf-8"))
        report.equal("fixture.assertions", 4, sum(value is True for value in expected["assertions"].values()))
        if through >= 5:
            # The F013-X pack lives in its own directory, separate from F012.
            expected13 = generate_f013(sources13)
            report.equal("f013.fixture.assertions", len(expected13["assertions"]),
                         sum(value is True for value in expected13["assertions"].values()))
        manager = TempWorkspaceManager(root=root / "runtime", system_temp_root=root)
        disabled = DisabledRunner()
        # The fixed grouping responder and the temp rules library are
        # create_server parameters; they exist only when levels 5-8 run.
        grouping_responder = FixedGroupingResponder() if through >= 5 else None
        problem_responder = FixedProblemResponder() if through >= 7 else None
        library_dir = root / "f013-library" if through >= 5 else None
        if library_dir is not None:
            library_dir.mkdir()
        server_args: dict = {}
        if grouping_responder is not None:
            server_args["large_grouping_runner"] = grouping_responder
        # T204/T218: levels 9-10 run against the scripted MCP server and a
        # fixed measure responder, injected as the app attributes the pbi
        # endpoints read (create_server parameters land with T221).
        mcp_scenario = mcp_log = mcp_command = measure_responder = None
        mcp = None
        if through >= 9:
            mcp_scenario = root / "f014-mcp-scenario.json"
            mcp_log = root / "f014-mcp.log"
            mcp_scenario.write_text("{}", encoding="utf-8")
            mcp_command = [sys.executable, "-B",
                           str((Path(__file__).parent /
                                "fake_pbi_mcp.py").resolve()),
                           "--log", str(mcp_log),
                           "--scenario", str(mcp_scenario)]
            measure_responder = FixedMeasureResponder()
            mcp = {"scenario": mcp_scenario, "log": mcp_log}
        if library_dir is not None:
            server_args["large_library_dir"] = library_dir
        server = create_server(
            port=0, temp_workspaces=manager, preparation_write_enabled=False,
            runner=disabled, codex_runner=disabled, pq_runner=disabled,
            pq_codex_runner=disabled, pq_typed_runner=disabled,
            problem_chain_planner=disabled, assistant_plan_runner=disabled,
            assistant_quality_runner=disabled,
            **server_args,
        )
        if mcp_command is not None:
            server.app.large_pbi_mcp_command = mcp_command
            server.app.large_pbi_mapping = "fake"
            server.app.large_measure_runner = measure_responder
        thread = threading.Thread(target=server.serve_forever, daemon=True, name="f012-http")
        thread.start()
        # Large-scale prepare/import stay inside one HTTP call for minutes.
        client = LocalHTTP(server.server_address[1], timeout=3600 if scale == "large" else 10)
        status, bootstrap = client.call("/api/bootstrap")
        report.equal("bootstrap.status", 200, status)
        token = bootstrap.get("token")
        if not report.equal("bootstrap.token_present", True, isinstance(token, str) and bool(token)):
            raise ValueError("bootstrap token missing")
        client.token = token
        check_large_ui(report, client, bootstrap, expect_powerbi=through >= 9)
        # Model the folder picker using the existing session-bound authority.
        session = server.app.runtime.sessions.authenticate(token, touch=False)
        server.app.preparation.remember_picked_folder(session.session_id, str(sources))
        check_selection(report, client, sources, expected)
        if through >= 2:
            if report.failed:
                report.skip("K2", "K1 failed; cumulative check is blocked")
            else:
                check_scan(report, client, sources, expected)
        if through >= 3:
            if report.failed:
                report.skip("K3", "K1-K2 failed; cumulative check is blocked")
            else:
                check_duplicate_decision(report, client, sources, expected)
        if through >= 4:
            if report.failed:
                report.skip("K4", "K1-K3 failed; cumulative check is blocked")
            else:
                check_sample_write(report, client, sources, expected, manager, server)
        if through >= 5 and not report.failed:
            # K4 closes the first session; the later levels need a live one.
            status, bootstrap = client.call("/api/bootstrap")
            if report.equal("bootstrap.reopened.status", 200, status):
                token = bootstrap.get("token")
                if report.equal("bootstrap.reopened.token", True,
                                isinstance(token, str) and bool(token)):
                    client.token = token
        for level in range(5, through + 1):
            if level in STUB_LEVELS:
                # Stub levels always run: their first-command 404 is the
                # checkpoint of this stage, not a regression to gate on.
                check_level_stub(report, client, level)
            elif report.failed:
                report.skip(f"K{level}", f"K1-K{level - 1} failed; cumulative check is blocked")
            elif level == 5:
                check_level5(report, client, server, sources, expected,
                             sources13, expected13, root)
            elif level == 6:
                check_level6(report, client, server, sources, expected,
                             sources13, expected13, root, grouping_responder,
                             library_dir)
            elif level == 7:
                check_level7(report, client, server, sources, expected,
                             sources13, expected13, root, grouping_responder,
                             problem_responder, library_dir)
            elif level == 8:
                check_level8(report, client, server, sources, expected,
                             sources13, expected13, root, grouping_responder,
                             problem_responder)
            elif level == 9:
                check_level9(report, client, server, sources, expected,
                             root, mcp, measure_responder, scale)
            elif level == 10:
                check_level10(report, client, server, sources, expected,
                              root, mcp, measure_responder)
            else:
                check_level_stub(report, client, level)
    except Exception as exc:
        # Exception messages can contain source paths or values. Report only
        # the exception type and a failure, and always perform finalization.
        report.equal("harness.completed", "no exception", type(exc).__name__)
    finally:
        # Quiesce the server before the final hash check to prevent late writes.
        if server is not None:
            try:
                if thread is not None and thread.is_alive():
                    server.shutdown()
                    thread.join(timeout=10)
                    report.equal("coordinator.stopped", False, thread.is_alive())
                server.server_close()
            except Exception as exc:
                report.equal("coordinator.cleanup", "closed", type(exc).__name__)
        if manager is not None:
            try:
                manager.close()
            except Exception as exc:
                report.equal("runtime.cleanup", "closed", type(exc).__name__)
        if expected is not None:
            for name in SOURCE_NAMES:
                try:
                    actual = file_hash(sources / name)
                    report.equal(f"source.unchanged.{name}", expected["files"][name]["sha256"], actual)
                except Exception as exc:
                    report.equal(f"source.unchanged.{name}", "readable", type(exc).__name__)
        else:
            report.skip("source.hashes", "fixture generation did not finish")
        if expected13 is not None:
            for name in F013_SOURCE_NAMES:
                try:
                    actual = file_hash(sources13 / name)
                    report.equal(f"f013.source.unchanged.{name}",
                                 expected13["files"][name]["sha256"], actual)
                except Exception as exc:
                    report.equal(f"f013.source.unchanged.{name}", "readable", type(exc).__name__)
        try:
            # TemporaryDirectory owns this exact freshly allocated root only.
            temporary.cleanup()
            report.equal("temporary.removed", False, root.exists())
        except Exception as exc:
            report.equal("temporary.cleanup", "removed", type(exc).__name__)
    if scale == "large":
        print("NOTE peakMemoryBytes above measure this harness process only; "
              "the product's per-pass figures are in .artifacts/handover/VERDICT-013E-r1.md "
              "(pass A ~130 MB, pass B ~44 MB, pass C ~45 MB).")
    print(f"through={through} pass={report.passed} fail={report.failed} not_run={report.not_run} elapsed={time.perf_counter()-start:.3f}s")
    return 1 if report.failed else (2 if report.not_run else 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, choices=range(1, 11))
    parser.add_argument("--scale", choices=("small", "large"), default="small")
    parser.add_argument("--csv019", action="store_true",
                        help="019 T1907 CSV reader checks over HTTP only")
    parser.add_argument("--qa019", help="019 QA groups: recovery,xlsx,sample,rel,clean")
    args = parser.parse_args()
    if args.csv019:
        return run_csv019()
    if args.qa019:
        return run_qa019([g.strip() for g in args.qa019.split(",") if g.strip()])
    if args.through is None:
        parser.error("--through is required")
    return run(args.through, args.scale)


if __name__ == "__main__":
    sys.exit(main())

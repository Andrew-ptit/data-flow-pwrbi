"""019 development benchmark and reconciliation harness (standard library only).

Not part of the product runtime. It measures one variant per fresh worker
process, keeps only aggregate numbers and fingerprints, and never logs cell
values, SQL text, tokens or private paths. Expected values come from the
generators' own formulas, never from product code.

  py -B tools/perf_019.py --self-test
  py -B tools/perf_019.py --fingerprint
  py -B tools/perf_019.py --settings <settings.json> --case CSV-OK --variant baseline
  py -B tools/perf_019.py --compare
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

REPO = Path(__file__).resolve().parents[1]
FEATURE = "019-large-data-input-performance"
SETTINGS_DEFAULT = REPO / "specs" / FEATURE / "settings.json"
EXCHANGE = REPO / ".artifacts" / "parallel-017-019"
BASELINE_TREE = EXCHANGE / "baseline"
FIXTURES = EXCHANGE / "fixtures"
RECORDS = EXCHANGE / "runs" / "perf019.jsonl"
HARNESS_FILES = ("tools/perf_019.py", "tools/flow_check.py", "tools/make_f012.py", "tools/make_f013.py")
KNOWN_CASES = ("CSV-OK", "CSV-ERR", "F012-S", "F012-L", "MEM", "XLSX", "SAMPLE", "REL",
               "CLEAN", "RECOVERY", "MIX", "LIVE")
ORDERS = {"baseline,candidate", "candidate,baseline"}
SAMPLE_PERIOD_S = 0.05
SAMPLE_ID = "smp_perf019"
SCAN_ID = "scan_perf019"
# Contract limits (specs 012/019), written here independently of product code.
LIMIT_CELL_CHARS = 10_000
LIMIT_COLUMNS = 512


class SettingsError(ValueError):
    pass


# ----------------------------------------------------------------- settings

_POS_INT = "posint"
_NONNEG_INT = "nonnegint"
_NUMBER = "number"
_SCHEMA = {
    "feature": str, "schemaVersion": int, "scope": str, "seed": _NONNEG_INT,
    "protocol": {"warmupsPerVariant": _NONNEG_INT, "measuredPairs": _POS_INT, "order": [str],
                 "parallelRuns": _POS_INT, "freshWorkerPerRun": bool, "statistic": str,
                 "includeFixtureGeneration": bool},
    "targets": {"maxScanPrepareRatio": _NUMBER, "minCsvReaderSpeedup": _NUMBER,
                "maxPeakWorkingSetRatio": _NUMBER, "allowedSemanticDiffs": _NONNEG_INT},
    "experiments": {"csvBlockBytes": [_POS_INT], "batchRows": [_POS_INT],
                    "batchPayloadBytes": _POS_INT, "lookupKeys": [_POS_INT],
                    "distinctBoundaries": [_POS_INT], "checkpointRows": _POS_INT},
    "cases": [str],
    "privacy": {"syntheticOnly": bool, "logRawValues": bool, "logPrivatePaths": bool,
                "retainRawCache": bool},
}


def _check_type(path: str, value, spec) -> None:
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            raise SettingsError(f"{path}: expected object")
        if set(value) != set(spec):
            raise SettingsError(f"{path}: fields {sorted(set(value) ^ set(spec))} unexpected or missing")
        for key, sub in spec.items():
            _check_type(f"{path}.{key}", value[key], sub)
    elif isinstance(spec, list):
        if not isinstance(value, list) or not value:
            raise SettingsError(f"{path}: expected non-empty list")
        for index, item in enumerate(value):
            _check_type(f"{path}[{index}]", item, spec[0])
    elif spec in (_POS_INT, _NONNEG_INT):
        if type(value) is not int or value < (1 if spec == _POS_INT else 0):
            raise SettingsError(f"{path}: expected {'positive' if spec == _POS_INT else 'non-negative'} integer")
    elif spec == _NUMBER:
        if type(value) not in (int, float) or value <= 0:
            raise SettingsError(f"{path}: expected positive number")
    elif type(value) is not spec:
        raise SettingsError(f"{path}: expected {spec.__name__}")


def validate_settings(data):
    _check_type("settings", data, _SCHEMA)
    protocol, privacy = data["protocol"], data["privacy"]
    rules = [
        (data["feature"] == FEATURE, "feature"),
        (data["schemaVersion"] == 1, "schemaVersion"),
        (data["scope"] == "development-benchmark-only", "scope"),
        (protocol["statistic"] == "median", "statistic"),
        (protocol["parallelRuns"] == 1, "parallelRuns"),
        (protocol["freshWorkerPerRun"] is True, "freshWorkerPerRun"),
        (protocol["includeFixtureGeneration"] is False, "includeFixtureGeneration"),
        (len(protocol["order"]) == protocol["measuredPairs"], "order/measuredPairs"),
        (all(o in ORDERS for o in protocol["order"]), "order"),
        (privacy["syntheticOnly"] is True, "privacy.syntheticOnly"),
        (not privacy["logRawValues"] and not privacy["logPrivatePaths"]
         and not privacy["retainRawCache"], "privacy forbidden mode"),
        (len(set(data["cases"])) == len(data["cases"])
         and all(c in KNOWN_CASES for c in data["cases"]), "cases"),
    ]
    for ok, name in rules:
        if not ok:
            raise SettingsError(f"settings: invalid {name}")
    return data


def load_settings(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SettingsError(f"cannot read settings: {type(exc).__name__}") from exc
    return validate_settings(data)


# ----------------------------------------------------------------- statistics

def median(values):
    values = list(values)
    if not values or any(v is None for v in values):
        return None
    return statistics.median(values)


def ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def ns_to_ms(value):
    return None if value is None else value / 1_000_000


REQUIRED_METRICS = {"CSV-OK": ("readerMs", "totalMs", "peakWorkerBytes")}
DEFAULT_REQUIRED = ("totalMs", "peakWorkerBytes")


def pair_runs(records, settings, case):
    protocol = settings["protocol"]
    measured = [r for r in records if r.get("case") == case and r.get("pair") != "warmup"]
    reasons, pairs = [], []
    required = REQUIRED_METRICS.get(case, DEFAULT_REQUIRED)
    for index, order in enumerate(protocol["order"], 1):
        expected = order.split(",")
        runs = [r for r in measured if r.get("pair") == index]
        by_variant = {}
        for run in runs:
            if run["variant"] in by_variant:
                reasons.append(f"pair {index}: duplicate {run['variant']}")
            by_variant[run["variant"]] = run
        if set(by_variant) != {"baseline", "candidate"}:
            reasons.append(f"pair {index}: missing run")
            continue
        for slot, variant in enumerate(expected):
            if by_variant[variant].get("slot") != slot:
                reasons.append(f"pair {index}: order differs from settings")
        for variant, run in by_variant.items():
            if run.get("status") != "ok":
                reasons.append(f"pair {index}: {variant} status {run.get('status')}")
            for metric in required:
                if (run.get("metrics") or {}).get(metric) is None:
                    reasons.append(f"pair {index}: {variant} missing {metric}")
        pairs.append(by_variant)
    for field in ("fixtureFingerprint", "harnessFingerprint", "settingsFingerprint"):
        if len({r.get(field) for r in measured}) > 1:
            reasons.append(f"{field} differs between runs")
    for variant in ("baseline", "candidate"):
        if len({r.get("runtimeFingerprint") for r in measured if r["variant"] == variant}) > 1:
            reasons.append(f"{variant} runtimeFingerprint drifted")
    medians, ratios = {}, {}
    for metric in ("totalMs", "scanMs", "prepareMs", "readerMs", "peakWorkerBytes"):
        medians[metric] = {v: median([(p[v].get("metrics") or {}).get(metric) for p in pairs])
                           if pairs else None for v in ("baseline", "candidate")}
        if metric == "readerMs":  # speedup = baseline / candidate
            ratios[metric] = ratio(medians[metric]["baseline"], medians[metric]["candidate"])
        else:
            ratios[metric] = ratio(medians[metric]["candidate"], medians[metric]["baseline"])
    semantic = sum(1 for p in pairs if reconcile(p["baseline"].get("digest") or {},
                                                 p["candidate"].get("digest") or {}))
    return {"case": case, "pairs": pairs,
            "concludable": not reasons and len(pairs) == len(protocol["order"]),
            "reasons": reasons, "medians": medians, "ratios": ratios, "semanticDiffs": semantic}


# ----------------------------------------------------------------- reconcile

def _flatten(value, prefix, out):
    if isinstance(value, dict) and value:
        for key, sub in value.items():
            _flatten(sub, f"{prefix}.{key}" if prefix else str(key), out)
    else:
        out[prefix] = value
    return out


_MISSING = object()


def reconcile(baseline, candidate):
    left, right = _flatten(baseline, "", {}), _flatten(candidate, "", {})
    return sorted(k for k in set(left) | set(right) if left.get(k, _MISSING) != right.get(k, _MISSING))


# ----------------------------------------------------------------- privacy

_WIN_PATH = re.compile(r"[A-Za-z]:(\\\\|\\|/)")
_POSIX_HOME = re.compile(r"/(Users|home)/")


def privacy_leaks(text, forbidden):
    leaks = [f"value:{len(v)}chars" for v in forbidden if v and v in text]
    if _WIN_PATH.search(text) or _POSIX_HOME.search(text):
        leaks.append("absolute-path")
    for private in (str(Path.home()), str(REPO)):
        if private in text or json.dumps(private)[1:-1] in text:
            leaks.append("private-path")
    return sorted(set(leaks))


# ----------------------------------------------------------------- fingerprints

def file_sha(path) -> str:
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_fingerprint(root):
    """sha256 over sorted 'pbip_assistant/<rel>\\0<sha>\\n' lines, bytecode excluded."""
    root = Path(root)
    lines = []
    for path in sorted((root / "pbip_assistant").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            lines.append(f"{path.relative_to(root).as_posix()}\0{file_sha(path)}\n")
    return hashlib.sha256("".join(lines).encode()).hexdigest(), len(lines)


def harness_fingerprint() -> str:
    digest = hashlib.sha256()
    for name in HARNESS_FILES:
        digest.update(f"{name}\0{file_sha(REPO / name)}\n".encode())
    return digest.hexdigest()


def _files_fingerprint(files: dict) -> str:
    return hashlib.sha256("".join(f"{k}\0{v['sha256']}\n" for k, v in sorted(files.items())).encode()).hexdigest()


# ----------------------------------------------------------------- generators (T1905)

def _rows_sha(rows) -> str:
    digest = hashlib.sha256()
    for row in rows:
        digest.update(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def _csv_bytes(rows, *, encoding="utf-8-sig", delimiter=",", terminator="\r\n", final=True) -> bytes:
    buffer = io.StringIO(newline="")
    csv.writer(buffer, delimiter=delimiter, lineterminator=terminator).writerows(rows)
    text = buffer.getvalue()
    if not final:
        text = text[:-len(terminator)]
    return text.encode(encoding)


class _Fixture:
    def __init__(self, case: str, out: Path, seed: int, scale):
        if out.exists() and any(out.iterdir()):
            raise FileExistsError("fixture directory is not empty")
        out.mkdir(parents=True, exist_ok=True)
        self.out, self.files, self.expected = out, {}, {}
        self.manifest = {"case": case, "seed": seed, "scale": scale, "generator": "perf_019/1"}

    def add(self, rel: str, data: bytes | None = None, *, rows=None, expected=None, reading=None):
        path = self.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if data is not None:
            with path.open("xb") as stream:
                stream.write(data)
        self.files[rel] = {"sha256": file_sha(path), "bytes": path.stat().st_size}
        if rows is not None:
            self.files[rel]["rows"] = rows
        if reading is not None:
            self.files[rel]["reading"] = reading
        if expected is not None:
            self.expected[rel] = expected

    def finish(self) -> dict:
        self.manifest.update(files=self.files, expected=self.expected,
                             fixtureFingerprint=_files_fingerprint(self.files))
        with (self.out / "manifest.json").open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(self.manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
        return self.manifest


def csv_ok_rows(n: int, city="Hồ Chí Minh"):
    yield ["Ma", "SKU", "Gia", "Ngay", "Thanh_pho", "Ghi_chu"]
    for i in range(1, n + 1):
        yield [str(i), f"SKU{i % 300}", f"{i % 501}.45", "2026-12-01", city,
               "a,b\nhello" if i % 7 == 0 else "normal"]


def _boundary_rows(piece, start: int, encoding: str):
    """Rows whose encoded bytes put ``piece`` (or the CR of a CRLF) at byte ``start``.
    Padding uses many short rows so no cell approaches the cell-size limit."""
    unit = 2 if encoding == "utf-16" else 1
    rows = [["A", "B"]]
    current = len(_csv_bytes(rows, encoding=encoding)) // unit
    target = start // unit
    filler = ["P" * 90, "1"]
    while target - current > 200:
        rows.append(list(filler))
        current += 94
    k = target - current - (2 if piece is None else 4)
    rows.append(["P" * k, "1"])
    rows.append(["after", "2"] if piece is None else [piece + "x", "2"])
    rows += [[f"t{i}", "Đà Nẵng"] for i in range(1, 400)]
    data = _csv_bytes(rows, encoding=encoding)
    marker = ("\r" if piece is None else piece).encode("utf-16-le" if unit == 2 else "utf-8")
    if data[start:start + len(marker)] != marker:
        raise AssertionError("boundary placement failed")
    return rows, data


def _gen_csv_ok(fx, seed, scale) -> None:
    n = scale or 200_000
    rows = list(csv_ok_rows(n))
    fx.add("csv_ok.csv", _csv_bytes(rows), rows=n,
           expected={"contentSha256": _rows_sha(rows), "dataRows": n, "width": 6},
           reading={"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
    small = 3000
    for enc in ("utf-8", "utf-16", "utf-16-le", "utf-16-be", "cp1252", "iso8859-1"):
        variant = list(csv_ok_rows(small, "Hồ Chí Minh" if enc.startswith("utf") else "Café"))
        fx.add(f"variants/enc_{enc}.csv", _csv_bytes(variant, encoding=enc), rows=small,
               expected={"contentSha256": _rows_sha(variant)},
               reading={"encoding": enc, "delimiter": ",", "headerRow": 1})
    variant = list(csv_ok_rows(small))
    for label, kwargs in (("delim_semicolon", {"delimiter": ";"}), ("delim_tab", {"delimiter": "\t"}),
                          ("delim_pipe", {"delimiter": "|"}), ("eol_lf", {"terminator": "\n"}),
                          ("eol_cr", {"terminator": "\r"}), ("no_final_newline", {"final": False})):
        fx.add(f"variants/{label}.csv", _csv_bytes(variant, **kwargs), rows=small,
               expected={"contentSha256": _rows_sha(variant)},
               reading={"encoding": "utf-8-sig", "delimiter": kwargs.get("delimiter", ","), "headerRow": 1})
    header_rows = [['Mã "khách"', "Tên, đầy đủ", " Vùng "], *[[f"KH{i}", f"Tên {i}", "HN"] for i in range(1, 200)]]
    fx.add("variants/header_quoted.csv", _csv_bytes(header_rows), rows=199,
           expected={"contentSha256": _rows_sha(header_rows)},
           reading={"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
    for block in (8192, 65536, 262144):
        for label, piece, start in (("utf8_m2", "ồ", block - 2), ("utf8_m1", "ồ", block - 1),
                                    ("utf8_0", "ồ", block), ("crlf", None, block - 1)):
            rows, data = _boundary_rows(piece, start, "utf-8-sig")
            fx.add(f"variants/boundary_{block}_{label}.csv", data, rows=len(rows) - 1,
                   expected={"contentSha256": _rows_sha(rows), "boundary": block},
                   reading={"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
        rows, data = _boundary_rows("😀", block - 2, "utf-16")
        fx.add(f"variants/boundary_{block}_utf16_pair.csv", data, rows=len(rows) - 1,
               expected={"contentSha256": _rows_sha(rows), "boundary": block},
               reading={"encoding": "utf-16", "delimiter": ",", "headerRow": 1})


def _gen_csv_err(fx, seed, scale) -> None:
    def put(name, data, code, row, note):
        fx.add(name, data, expected={"code": code, "row": row, "note": note},
               reading={"encoding": "utf-8", "delimiter": ",", "headerRow": 1})

    head = b"Ma,Ten,Gia\r\n"
    put("ff_row3.csv", head + b"1,An,10\r\n2,B\xffnh,20\r\n3,Chi,30\r\n", "LD_DECODE_FAILED", 3,
        "spec US1: invalid byte on logical row 3")
    for block in (8192, 65536, 262144):
        for offset in (block - 1, block):
            body, row = bytearray(head), 1
            while len(body) < offset - 40:
                row += 1
                body += f"{row},Ten{row},{row}\r\n".encode()
            row += 1
            lead = f"{row},".encode()
            body += lead + b"x" * (offset - len(body) - len(lead)) + b"\xff,1\r\n"
            if body.find(b"\xff") != offset:
                raise AssertionError("ff placement failed")
            body += b"".join(f"{row + j},Sau,{j}\r\n".encode() for j in range(1, 50))
            put(f"ff_at_{offset}.csv", bytes(body), "LD_DECODE_FAILED", row,
                f"invalid byte at offset {offset - block:+d} from block {block}")
    put("eof_truncated.csv", head + b"1,An,10\r\n2,Ch\xe1\xbb", "LD_DECODE_FAILED", 3,
        "incomplete UTF-8 sequence at EOF in record 3")
    put("ff_after_multiline.csv", head + b'1,"An\nHai",10\r\n2,B\xffnh,20\r\n', "LD_DECODE_FAILED", 3,
        "record 2 spans two physical lines; invalid byte in logical record 3")
    put("structure_before_decode.csv", head + b"1,An,10\r\n2,Binh\r\n3,Chi,30\r\n4,D\xffung,40\r\n",
        "LD_SOURCE_UNREADABLE", 3, "width error on record 3 precedes invalid byte on record 5")
    put("width.csv", head + b"1,An,10\r\n2,Binh,20\r\n3,Chi,30,x\r\n", "LD_SOURCE_UNREADABLE", 4,
        "record 4 wider than header")
    put("long_physical_line.csv", head + b"1,An,10\r\n" + b"x" * ((LIMIT_CELL_CHARS + 3) * LIMIT_COLUMNS + 1)
        + b"\r\n", "LD_SOURCE_LIMIT", 3, "physical line above the line ceiling")
    put("cell_10000.csv", head + b"1,An,10\r\n2," + b"y" * LIMIT_CELL_CHARS + b",20\r\n", None, None,
        "cell at the limit is accepted")
    put("cell_10001.csv", head + b"1,An,10\r\n2," + b"y" * (LIMIT_CELL_CHARS + 1) + b",20\r\n",
        "LD_SOURCE_LIMIT", 3, "cell above the limit")
    wide = ",".join(f"c{i}" for i in range(LIMIT_COLUMNS)).encode() + b"\r\n"
    put("cols_512.csv", wide + b",".join([b"1"] * LIMIT_COLUMNS) + b"\r\n", None, None, "512 columns accepted")
    wider = ",".join(f"c{i}" for i in range(LIMIT_COLUMNS + 1)).encode() + b"\r\n"
    put("cols_513.csv", wider + b",".join([b"1"] * (LIMIT_COLUMNS + 1)) + b"\r\n", "LD_SOURCE_LIMIT", 1,
        "513 columns in the header")
    put("quote_error.csv", head + b'1,An,10\r\n2,"Bi"nh,20\r\n', "LD_SOURCE_UNREADABLE", None,
        "strict quoting error; row number compared to baseline")


def _gen_f012(fx, seed, scale) -> None:
    sys.path.insert(0, str(REPO / "tools"))
    from make_f012 import generate, SOURCE_NAMES
    expected = generate(fx.out, scale, seed)
    for name in SOURCE_NAMES:
        fx.add(name, rows=expected["tables"][Path(name).stem]["rows"])
    fx.add("expected.json")
    fx.expected["make_f012"] = {"tables": {k: v["rows"] for k, v in expected["tables"].items()},
                                "relationships": expected["relationships"]}


def _write_csv_file(fx, rel, rows, expected=None):
    fx.add(rel, _csv_bytes(rows), rows=len(rows) - 1, expected=expected)


def _distinct_stats(rows) -> dict:
    header = rows[0]
    columns = list(zip(*rows[1:]))
    return {name: {"distinct": len({v for v in col if v}), "blank": sum(1 for v in col if not v)}
            for name, col in zip(header, columns)}


def _gen_mem(fx, seed, scale) -> None:
    boundaries = scale or (49_999, 50_000, 50_001, 100_000, 300_000)
    for distinct in boundaries:
        rows = [["OrderID", "ProductCode", "InvoiceNo", "Kenh", "Ghi_chu"]]
        for i in range(1, distinct + 1):
            note = ("n" * 2000) if i % 1000 == 0 else ("" if i % 3 == 0 else f"g{i % 9}")
            rows.append([f"{i:07d}", f"P{(i * 7 + seed) % (distinct // 2 + 1):06d}", f"INV{i:08d}",
                         f"Kênh {i % 5}", note])
            if i % 10_000 == 0:
                rows.append(["", "", "", "", ""])
        rows.append(list(rows[1]))
        late = list(rows[2])
        late[4] = "khac"
        rows.append(late)
        _write_csv_file(fx, f"mem_{distinct}.csv", rows,
                        {"rows": len(rows) - 1, "columns": _distinct_stats(rows),
                         "lateDuplicates": {"identical": 1, "conflicting": 1}})
    wide = [[f"C{c:03d}" for c in range(200)]]
    wide += [[f"{r}-{c}" if c % 5 else f"{r:06d}" for c in range(200)] for r in range(1, 20_001)]
    _write_csv_file(fx, "mem_wide.csv", wide, {"rows": 20_000, "width": 200})


def _col(index: int) -> str:
    out = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def _xlsx_bytes(sheets, *, date1904=False, shared=True, styles_pad=0):
    """sheets: list of (name, rows|None). Cells: str, ('n', number), ('d', date serial),
    ('f', formula without cached value)."""
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    strings, index, parts = [], {}, {}
    for number, (name, rows) in enumerate(sheets, 1):
        out = [f'<worksheet xmlns="{main}"><sheetData>']
        for r, row in enumerate(rows or [], 1):
            out.append(f'<row r="{r}">')
            for c, cell in enumerate(row):
                ref = _col(c) + str(r)
                if isinstance(cell, tuple) and cell[0] == "n":
                    out.append(f'<c r="{ref}"><v>{cell[1]}</v></c>')
                elif isinstance(cell, tuple) and cell[0] == "d":
                    out.append(f'<c r="{ref}" s="1"><v>{cell[1]}</v></c>')
                elif isinstance(cell, tuple) and cell[0] == "f":
                    out.append(f'<c r="{ref}"><f>{escape(cell[1])}</f></c>')
                elif shared and (r + c) % 2 == 0:
                    if cell not in index:
                        index[cell] = len(strings)
                        strings.append(cell)
                    out.append(f'<c r="{ref}" t="s"><v>{index[cell]}</v></c>')
                else:
                    out.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(cell)}</t></is></c>')
            out.append("</row>")
        out.append("</sheetData></worksheet>")
        parts[f"xl/worksheets/sheet{number}.xml"] = "".join(out)
    count = len(sheets)
    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for n in range(1, count + 1))
    parts["[Content_Types].xml"] = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        + overrides + "</Types>")
    parts["_rels/.rels"] = (f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" '
                            f'Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    sheet_xml = "".join(f'<sheet name="{escape(name)}" sheetId="{n}" r:id="rId{n}"/>'
                        for n, (name, _) in enumerate(sheets, 1))
    pr = '<workbookPr date1904="1"/>' if date1904 else ""
    parts["xl/workbook.xml"] = f'<workbook xmlns="{main}" xmlns:r="{rel}">{pr}<sheets>{sheet_xml}</sheets></workbook>'
    rels = "".join(f'<Relationship Id="rId{n}" Type="{rel}/worksheet" Target="worksheets/sheet{n}.xml"/>'
                   for n in range(1, count + 1))
    rels += (f'<Relationship Id="rId{count + 1}" Type="{rel}/styles" Target="styles.xml"/>'
             f'<Relationship Id="rId{count + 2}" Type="{rel}/sharedStrings" Target="sharedStrings.xml"/>')
    parts["xl/_rels/workbook.xml.rels"] = f'<Relationships xmlns="{pkg}">{rels}</Relationships>'
    pad = f"<!--{' ' * styles_pad}-->" if styles_pad else ""
    parts["xl/styles.xml"] = (f'<styleSheet xmlns="{main}"><cellXfs count="2"><xf numFmtId="0"/>'
                              f'<xf numFmtId="14" applyNumberFormat="1"/></cellXfs>{pad}</styleSheet>')
    sst = "".join(f'<si><t xml:space="preserve">{escape(s)}</t></si>' for s in strings)
    parts["xl/sharedStrings.xml"] = f'<sst xmlns="{main}" count="{len(strings)}" uniqueCount="{len(strings)}">{sst}</sst>'
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name in sorted(parts):
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0x20
            archive.writestr(info, parts[name].encode("utf-8"))
    return buffer.getvalue(), {"sharedStrings": len(strings)}


def _serial_date(serial: int, date1904: bool) -> str:
    from datetime import date, timedelta
    return ((date(1904, 1, 1) if date1904 else date(1899, 12, 30)) + timedelta(days=serial)).isoformat()


def _gen_xlsx(fx, seed, scale) -> None:
    n = scale or 3000
    for folder, date1904, offset in (("a", False, 0), ("b", True, 1)):
        san_pham = [["SKU", "Ten", "Ngay", "Gia", "Cong_thuc"]]
        san_pham += [[f"SKU{i + offset:05d}", f"Sản phẩm {i % 50}", ("d", 46000 + i % 30),
                      ("n", 1000 + i), ("f", f"D{i + 1}*2")] for i in range(1, n + 1)]
        npp = [["Ma_NPP", "Ten"]] + [[f"NPP{i:03d}", f"Nhà phân phối {i % 7}"] for i in range(1, 201)]
        khu = [["Khu_vuc", "Ten"]] + [[f"KV{i:02d}", f"Vùng {i}"] for i in range(1, 64)]
        data, info = _xlsx_bytes([("San_pham", san_pham), ("Trong", None), ("Nha_phan_phoi", npp),
                                  ("Khu_vuc", khu)], date1904=date1904)
        fx.add(f"{folder}/danh_muc.xlsx", data, expected={
            "populated": ["San_pham", "Nha_phan_phoi", "Khu_vuc"], "empty": ["Trong"],
            "rows": {"San_pham": n, "Nha_phan_phoi": 200, "Khu_vuc": 63},
            "date1904": date1904, "firstDate": _serial_date(46001, date1904),
            "sharedStrings": info["sharedStrings"], "formulaWithoutCache": "Cong_thuc"})
    data, _ = _xlsx_bytes([("Data", [["A"], ["1"]])], styles_pad=16 * 1024 * 1024 + 1)
    fx.add("c/xml_over_limit.xlsx", data, expected={
        "codeOneOf": ["LD_SOURCE_LIMIT", "LD_SOURCE_UNREADABLE"],
        "note": "styles.xml expands above the 16 MiB metadata bound"})


def _gen_sample(fx, seed, scale) -> None:
    n = scale or 150_000
    big = [["Ma", "Khach", "Ghi_chu", "So"]]
    big += [[f"M{i:07d}", f"KH{(i * 31 + seed) % 40_000:05d}", "z" * (40 + i % 60), str(i % 97)]
            for i in range(1, n + 1)]
    _write_csv_file(fx, "lower/ban_hang.csv", big,
                    {"rows": n, "note": "forces lowering; level expectations from the flow_check oracle in T1916"})
    dim = [["Khach", "Vung"]] + [[f"KH{i:05d}", f"V{i % 9}"] for i in range(40_000)]
    _write_csv_file(fx, "lower/khach_hang.csv", dim, {"rows": 40_000})
    for t in range(4):
        rows = [[f"c{c}" for c in range(10)]] + [["1"] * 10 for _ in range(12_000)]
        _write_csv_file(fx, f"unfit/full_{t}.csv", rows,
                        {"rows": 12_000, "cells": 12_001 * 10,
                         "note": "4 full tables, 480,040 cells > 400,000: REQUEST_LIMIT expected"})


def _gen_rel(fx, seed, scale) -> None:
    low, high = 20_000, 60_000
    for src_label, src_distinct in (("lo", low), ("hi", high)):
        for dst_label, dst_distinct in (("lo", low), ("hi", high)):
            folder = f"rel_{src_label}_{dst_label}"
            # Two columns: CSV delimiter detection needs at least two fields.
            dim = [["Ma", "Ten"]] + [[f"K{i:06d}", f"T{i % 7}"] for i in range(dst_distinct)]
            fact, matched, keys = [["Ma_GD", "Ma"]], 0, set()
            for i in range(src_distinct * 2 + 7):
                key = f"K{(i * 3 + seed) % src_distinct:06d}" if i % 50 else ("" if i % 100 == 0 else f"X{i:06d}")
                fact.append([f"G{i:07d}", key])
                if key.startswith("K") and int(key[1:]) < dst_distinct:
                    matched += 1
                if key:
                    keys.add(key)
            _write_csv_file(fx, f"{folder}/fact.csv", fact)
            _write_csv_file(fx, f"{folder}/dim.csv", dim)
            fx.expected[folder] = {"matchedRows": matched, "totalRows": len(fact) - 1,
                                   "sourceDistinct": len(keys), "targetDistinct": dst_distinct}
    comp = [["A", "B", "C", "V"]] + [[f"a{i % 300}", f"b{i % 7}", f"c{i % 11}", str(i)] for i in range(30_000)]
    _write_csv_file(fx, "composite/comp.csv", comp, {
        "rows": 30_000, "distinctAB": len({(r[0], r[1]) for r in comp[1:]}),
        "distinctABC": len({(r[0], r[1], r[2]) for r in comp[1:]})})


def _gen_clean(fx, seed, scale) -> None:
    for n in (100_000, 100_001):
        rows = [["Ma", "Ma_KH", "SKU", "Ngay", "So_tien"]]
        rows += [[f"D{i % (n - 5):07d}", f" kh{i % 900:04d} " if i % 13 == 0 else f"KH{i % 900:04d}",
                  f"SKU{i % 40:03d}", "15/01/2026" if i % 4 else "2026-01-15", f"{(i % 1000) * 1.5:.2f}"]
                 for i in range(n)]
        _write_csv_file(fx, f"clean_{n}/ban_hang.csv", rows,
                        {"rows": n, "duplicateKeyRows": n - len({r[0] for r in rows[1:]})})
        lookup = [["SKU", "Ma_KH", "Nhom"]] + [[f"SKU{s:03d}", f"KH{k:04d}", f"N{(s + k) % 5}"]
                                               for s in range(40) for k in range(0, 900, 90)]
        _write_csv_file(fx, f"clean_{n}/tra_cuu.csv", lookup, {"rows": len(lookup) - 1})


def _gen_recovery(fx, seed, scale) -> None:
    n = scale or 300_000
    rows = [["Ma", "Gia", "Ghi_chu"]] + [[f"R{i:07d}", str(i % 1000), f"g{i % 13}"] for i in range(n)]
    _write_csv_file(fx, "rec/long.csv", rows, {"rows": n, "checkpoints": n // 5000})
    data, _ = _xlsx_bytes([("Mot", [["A"]] + [[f"x{i}"] for i in range(5000)]),
                           ("Hai", [["B"]] + [[f"y{i}"] for i in range(5000)])])
    fx.add("rec/two_sheets.xlsx", data, expected={"rows": {"Mot": 5000, "Hai": 5000}})


MIX_ROWS = {"ban_hang": 2_000_000, "tra_hang": 500_000, "khach_hang": 300_000, "San_pham": 80_000,
            "Nha_phan_phoi": 2_000, "Khu_vuc": 63, "kenh_ban": 5}


def _gen_mix(fx, seed, scale) -> None:
    divisor = scale or 1  # self-test only; 1 = contract size
    rows = {t: (n // divisor if n > 2_000 else n) for t, n in MIX_ROWS.items()}

    def csv_stream(rel, header, make, count):
        with (fx.out / rel).open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\r\n")
            writer.writerow(header)
            for i in range(1, count + 1):
                writer.writerow(make(i))
        fx.add(rel, rows=count)

    c, s = rows["khach_hang"], rows["San_pham"]
    csv_stream("ban_hang.csv", ["Ma_GD", "Ma_KH", "SKU", "Kenh", "So_luong", "Don_gia"],
               lambda i: [f"GD{i:08d}", f"KH{(i * 7 + seed) % c:06d}", f"SP{(i + seed) % s:05d}",
                          f"K{i % 5}", str(i % 9 + 1), f"{(i % 500) * 1000}"], rows["ban_hang"])
    csv_stream("tra_hang.csv", ["Ma_tra", "Ma_GD", "SKU", "So_luong"],
               lambda i: [f"TR{i:07d}", f"GD{i * 4:08d}", f"SP{(i * 4 + seed) % s:05d}", "1"], rows["tra_hang"])
    csv_stream("khach_hang.csv", ["Ma_KH", "Ten", "Khu_vuc"],
               lambda i: [f"KH{i - 1:06d}", f"Khách {i}", f"KV{i % 63:02d}"], c)
    csv_stream("kenh_ban.csv", ["Kenh", "Ten"], lambda i: [f"K{i - 1}", f"Kênh {i}"], rows["kenh_ban"])
    sp = [["SKU", "Ten", "Ma_NPP"]] + [[f"SP{i:05d}", f"Sản phẩm {i}", f"NPP{i % 2000:04d}"] for i in range(s)]
    npp = [["Ma_NPP", "Ten", "Khu_vuc"]] + [[f"NPP{i:04d}", f"NPP {i}", f"KV{i % 63:02d}"]
                                            for i in range(rows["Nha_phan_phoi"])]
    kv = [["Khu_vuc", "Ten"]] + [[f"KV{i:02d}", f"Khu {i}"] for i in range(rows["Khu_vuc"])]
    data, _ = _xlsx_bytes([("San_pham", sp), ("Nha_phan_phoi", npp), ("Khu_vuc", kv)], shared=False)
    fx.add("danh_muc.xlsx", data, rows=s + rows["Nha_phan_phoi"] + rows["Khu_vuc"])
    fx.expected["MIX"] = {"tables": list(MIX_ROWS), "rows": rows, "totalRows": sum(rows.values())}


# ----------------------------------------------------------------- T1907 extended CSV cases
# Independent oracle: rows are written from Python lists and hashed from those lists;
# error expectations come from the contract (logical record of the first error, a
# structural error before a decode error wins, limits of spec 012). Where the contract
# does not fix a row number, "row" is None and the isolated baseline is the reference.

LINE_LIMIT = (LIMIT_CELL_CHARS + 3) * LIMIT_COLUMNS
BLOCKS = (8192, 65536, 262144)


def _ok_rows(n=200, cell="Hồ Chí Minh"):
    rows = [["Ma", "Ten", "Gia"]]
    rows += [[str(i), f"{cell} {i}", f"{i % 97}.5"] for i in range(1, n + 1)]
    return rows


def _place(piece_bytes: bytes, start: int, prefix: bytes, encode, suffix_rows):
    """Bytes with ``piece_bytes`` starting exactly at ``start``; padding uses short rows."""
    body = bytearray(prefix)
    row = 0
    while start - len(body) > 200:
        row += 1
        body += encode(f"p{row:06d},{'P' * 80},1\r\n")
    lead = encode("q,")
    unit = len(encode("Q"))
    pad = (start - len(body) - len(lead)) // unit
    body += lead + encode("Q" * pad) if pad >= 0 else b""
    if len(body) != start:
        raise AssertionError("placement failed")
    body += piece_bytes
    body += b"".join(encode(f"{r}\r\n") for r in suffix_rows)
    return bytes(body)


def _gen_csv_ok_x(fx, seed, scale) -> None:
    def add(name, rows, data, reading):
        fx.add(name, data, rows=max(len(rows) - 1, 0), reading=reading,
               expected={"contentSha256": _rows_sha(rows), "rowsYielded": len(rows)})

    for enc in ("utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252", "iso8859-1"):
        rows = _ok_rows(200, "Hồ Chí Minh" if enc.startswith("utf") else "Café")
        for term_name, term in (("crlf", "\r\n"), ("lf", "\n"), ("cr", "\r")):
            for final in (True, False):
                add(f"enc/{enc}_{term_name}_{'final' if final else 'nofinal'}.csv", rows,
                    _csv_bytes(rows, encoding=enc, terminator=term, final=final),
                    {"encoding": enc, "delimiter": ",", "headerRow": 1})
    for block in BLOCKS:
        for char in ("ã", "ồ", "😀"):
            for delta in (-3, -2, -1, 0, 1):
                start = block + delta
                prefix = b"\xef\xbb\xbfA,B,C\r\n"
                tail = [f"t{i},Đà Nẵng,{i}" for i in range(1, 300)]
                data = _place(char.encode("utf-8") + "x,2\r\n".encode(), start, prefix,
                              lambda s: s.encode("utf-8"), tail)
                rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
                if data[start:start + len(char.encode())] != char.encode():
                    raise AssertionError("char placement")
                add(f"boundary/b{block}_{len(char.encode())}byte_{delta:+d}.csv", rows, data,
                    {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
        # CR of a CRLF at B-1 / LF at B, a "\r\r\n" sequence crossing B, a lone CR at EOF.
        prefix = b"A,B,C\r\n"
        for label, piece in (("crlf_split", b"x,1\r\n"),):
            data = _place(piece, block - len(piece) + 2, prefix,
                          lambda s: s.encode("utf-8"), ["y,2,3"])
            rows = list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))
            add(f"boundary/b{block}_{label}.csv", rows, data, {"encoding": "utf-8", "delimiter": ",", "headerRow": 1})
        data = _place("😀x,2\r\n".encode("utf-16-le"), block - 2, "A,B,C\r\n".encode("utf-16-le"),
                      lambda s: s.encode("utf-16-le"), ["y,3,4"])
        rows = list(csv.reader(io.StringIO(data.decode("utf-16-le"), newline="")))
        add(f"boundary/b{block}_utf16le_surrogate.csv", rows, data,
            {"encoding": "utf-16-le", "delimiter": ",", "headerRow": 1})
    add("edge/empty.csv", [], b"", {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
    add("edge/bom_only.csv", [], b"\xef\xbb\xbf", {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
    add("edge/bom_header_nofinal.csv", [["A", "B"]], b"\xef\xbb\xbfA,B",
        {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1})
    add("edge/lone_cr_eof.csv", [["A", "B"], ["1", "2"]], b"A,B\r\n1,2\r",
        {"encoding": "utf-8", "delimiter": ",", "headerRow": 1})
    quoted = [["Ma", "Ghi_chu", "Gia"]]
    quoted += [[str(i), "x" * (i % 97) + "\r\n" + "y" * (i % 13) + "\r" + "z,\"q\"" + "\n" + "w" * (i % 7),
                "" if i % 11 == 0 else str(i)] for i in range(1, 9001)]
    add("quoted/multiline_cells.csv", quoted, _csv_bytes(quoted, encoding="utf-8"),
        {"encoding": "utf-8", "delimiter": ",", "headerRow": 1})
    breaks = [["Ma", "Ghi_chu"]] + [[str(i), f"a{c}b"] for i, c in
                                    enumerate(("\x0b", "\x0c", "\x1c", "\x85", "\u2028", "\u2029"), 1)]
    add("quoted/unicode_breaks_unquoted.csv", breaks, _csv_bytes(breaks, encoding="utf-8"),
        {"encoding": "utf-8", "delimiter": ",", "headerRow": 1})
    junk = [["ghi chu dau file"], ["A", "B"], ["1", "2"], ["3", "4"]]
    fx.add("header/header_row2.csv", _csv_bytes(junk, encoding="utf-8"), rows=2,
           reading={"encoding": "utf-8", "delimiter": ",", "headerRow": 2},
           expected={"contentSha256": _rows_sha(junk[1:]), "rowsYielded": 3,
                     "note": "rows before headerRow are not yielded"})


def _gen_csv_err_x(fx, seed, scale) -> None:
    def put(name, data, code, row, before, note, enc="utf-8"):
        fx.add(name, data, reading={"encoding": enc, "delimiter": ",", "headerRow": 1},
               expected={"code": code, "row": row, "rowsBefore": before, "note": note})

    head = b"Ma,Ten,Gia\r\n"
    put("E1_ff_row3.csv", head + b"1,An,10\r\n2,B\xffnh,20\r\n3,Chi,30\r\n", "LD_DECODE_FAILED", 3, 2,
        "invalid byte on record 3, all in one block")
    for block in BLOCKS:
        for delta in (-1, 0, 1):
            tail = [f"{n},Sau,{n}" for n in range(1, 40)]
            data = _place(b"\xff,1\r\n", block + delta, head, lambda s: s.encode("utf-8"), tail)
            record = data[:block + delta].count(b"\r\n") + 1
            put(f"E2_ff_b{block}_{delta:+d}.csv", data, "LD_DECODE_FAILED", record, record - 1,
                "0xFF around a block boundary")
        data = _place(b"\xe1\xbb\xff,1\r\n", block - 2, head, lambda s: s.encode("utf-8"), ["9,9,9"])
        record = data[:block].count(b"\r\n") + 1
        put(f"E2_split_seq_b{block}.csv", data, "LD_DECODE_FAILED", record, record - 1,
            "E1 BB | FF: a broken sequence across the block boundary")
    put("E3_eof_truncated.csv", head + b"1,An,10\r\n2,Ch\xe1\xbb", "LD_DECODE_FAILED", 3, 2,
        "incomplete UTF-8 at EOF")
    put("E3_utf16le_odd_tail.csv", "A,B\r\n1,2\r\n".encode("utf-16-le") + b"3", "LD_DECODE_FAILED", 3, 2,
        "odd trailing byte in UTF-16-LE", enc="utf-16-le")
    put("E4_multiline_third_line.csv", head + b"1,An,10\r\n2,\"a\nb\nc\xffd\",30\r\n", "LD_DECODE_FAILED", 3, 2,
        "invalid byte on the third physical line of record 3")
    put("E5_width_then_ff.csv", b"Ma,Ten,Gia\r\n1,An\r\n2,B\xffnh,20\r\n", "LD_SOURCE_UNREADABLE", 2, 1,
        "width error on record 2 precedes an invalid byte on record 3 in the same block")
    put("E6_strict_then_ff.csv", b"Ma,Ten,Gia\r\n1,\"b\"c,10\r\n2,B\xffnh,20\r\n", "LD_SOURCE_UNREADABLE", None, 1,
        "strict quoting error on record 2; row number compared with the baseline")
    put("E8_line_at_limit_lf.csv", head + b"a" * LINE_LIMIT + b"\n", "LD_SOURCE_UNREADABLE", None, 1,
        "physical line exactly at the limit passes the splitter; the csv field limit then rejects it")
    put("E9_limit_crlf.csv", head + b"a" * LINE_LIMIT + b"\r\n", "LD_SOURCE_LIMIT", 2, 1, "limit + CRLF")
    put("E9_limit_cr_next.csv", head + b"a" * LINE_LIMIT + b"\rb,c,d\r\n", "LD_SOURCE_LIMIT", 2, 1,
        "limit + lone CR")
    put("E9_over_lf.csv", head + b"a" * (LINE_LIMIT + 1) + b"\n", "LD_SOURCE_LIMIT", 2, 1, "limit+1 + LF")
    put("E9_over_eof.csv", head + b"a" * (LINE_LIMIT + 1), "LD_SOURCE_LIMIT", 2, 1, "limit+1 at EOF")
    put("E10_ff_before_overflow.csv", head + b"a" * 100 + b"\xff" + b"a" * LINE_LIMIT + b"\n",
        "LD_DECODE_FAILED", 2, 1, "invalid byte before the line overflows")
    put("E10_ff_after_overflow.csv", head + b"a" * (LINE_LIMIT + 10) + b"\xff\n",
        "LD_SOURCE_LIMIT", 2, 1, "line overflows before the invalid byte")
    put("E11_cp1252_undefined.csv", b"Ma,Ten\r\n1,An\r\n2,B\x81nh\r\n", "LD_DECODE_FAILED", 3, 2,
        "0x81 is undefined in cp1252", enc="cp1252")
    put("E11_utf16le_lone_surrogate.csv", "Ma,Ten\r\n1,An\r\n2,".encode("utf-16-le") + b"\x00\xd8" + "x\r\n".encode("utf-16-le"),
        "LD_DECODE_FAILED", 3, 2, "lone high surrogate on record 3", enc="utf-16-le")
    put("E12_blank_line.csv", b"Ma,Ten\r\n1,An\r\n\r\n2,Binh\r\n", "LD_SOURCE_UNREADABLE", 3, 2,
        "blank record 3 has width 0")


def naive_first_error(path: Path, encoding: str, delimiter: str = ","):
    """A deliberately naive reader (TextIOWrapper over the whole stream). Used only to
    prove the oracle discriminates: it decodes ahead and reports the wrong record."""
    rows = 0
    try:
        with open(path, "r", encoding=encoding, newline="") as stream:
            for _ in csv.reader(stream, delimiter=delimiter, strict=True):
                rows += 1
    except UnicodeDecodeError:
        return {"code": "LD_DECODE_FAILED", "row": rows + 1, "rowsBefore": rows}
    except csv.Error:
        return {"code": "LD_SOURCE_UNREADABLE", "row": rows, "rowsBefore": rows}
    return {"code": None, "row": None, "rowsBefore": rows}


# ----------------------------------------------------------------- 017 fixtures (S3 independent oracle)
# Oracle operations are written from the 017 contract, never from the candidate:
#   trim      = str.strip()  (the pass-A trim the contract refers to; baseline profile.py uses it)
#   default   = " ".join(v.split()).lower()  (collapse whitespace, case-insensitive; fixtures keep
#               lower() == casefold() so the two readings of "không phân biệt hoa/thường" agree)
#   zeros     = all-digit value -> str(int(value)) ("000" -> "0"), else unchanged (LD-D61)
#   textClean kinds on the trimmed value: innerSpace = two or more consecutive whitespace
#   characters; specialSpace = whitespace other than U+0020; control = Unicode Cc that is
#   not whitespace. Cf (zero-width) is not counted (S1 choice, owner decision pending).

import unicodedata as _ud


def _k_default(value: str) -> str:
    return " ".join(value.split()).lower()


def _k_zeros(value: str) -> str:
    return str(int(value)) if value.isdigit() else value


def key_match_oracle(many_values, one_values) -> dict:
    one_trim = {v.strip() for v in one_values}
    one_default = {_k_default(v) for v in one_trim}
    one_zeros = {_k_zeros(v) for v in one_default}
    unmatched = default = zeros = 0
    for raw in many_values:
        value = raw.strip()
        if not value or value in one_trim:
            continue
        unmatched += 1
        normal = _k_default(value)
        default += normal in one_default
        zeros += _k_zeros(normal) in one_zeros
    return {"unmatchedRows": unmatched, "matchIfDefault": default, "matchIfLeadingZeros": zeros}


def text_clean_oracle(values) -> dict:
    kinds = {"innerSpace": 0, "specialSpace": 0, "control": 0}
    cells = 0
    for raw in values:
        value = raw.strip()
        hit = False
        if re.search(r"\s\s", value):
            kinds["innerSpace"] += 1
            hit = True
        if any(c.isspace() and c != " " for c in value):
            kinds["specialSpace"] += 1
            hit = True
        if any(_ud.category(c) == "Cc" and not c.isspace() for c in value):
            kinds["control"] += 1
            hit = True
        cells += hit
    return {"cells": cells, "byKind": kinds}


def auto_trim_oracle(rows) -> int:
    return sum(1 for row in rows[1:] for cell in row if cell != cell.strip())


def _gen_f017_k(fx, seed, scale) -> None:
    n_customers = scale or 1000
    one = [["Ma_khach", "Ten_khach", "Vung"]]
    one += [[f"KH{i:06d}", f"Khách {i}", f"V{i % 5}"] for i in range(1, n_customers + 1)]
    one += [["KH001", "Khách hoa", "V1"], ["kh001", "Khách thường", "V2"],    # two customers differing by case
            ["123", "Khách số", "V3"], ["0", "Khách không", "V4"]]
    many = [["Ma_giao_dich", "Ma_khach", "So_tien"]]
    kinds = []
    for i in range(1, 6001):
        c = (i * 7 + seed) % n_customers + 1
        r = i % 20
        if r == 0:
            key, kind = f"KH{c:06d} ", "trailingSpace"
        elif r == 1:
            key, kind = f"kh{c:06d}", "case"
        elif r == 2:
            key, kind = f" KH{c:06d}", "leadingSpace"
        elif r == 3:
            key, kind = f"KH{c:06d}".replace("KH", "KH  ", 1), "innerSpace"
        elif r == 4:
            key, kind = "000123", "leadingZeros"
        elif r == 5:
            key, kind = "", "blank"
        elif r == 6:
            key, kind = f"XX{i:05d}", "missing"
        elif r == 7:
            key, kind = "000", "allZeros"
        elif r == 8:
            key, kind = "KH001", "caseTwin"
        else:
            key, kind = f"KH{c:06d}", "exact"
        many.append([f"GD{i:07d}", key, f"{(i % 50) * 1000}"])
        kinds.append(kind)
    _write_csv_file(fx, "F017-K/khach_hang.csv", one, {"rows": len(one) - 1})
    _write_csv_file(fx, "F017-K/ban_hang.csv", many, {"rows": len(many) - 1})
    fx.expected["F017-K"] = {
        "keyMatchIfNormalised": {"ban_hang.Ma_khach->khach_hang": key_match_oracle(
            [r[1] for r in many[1:]], [r[0] for r in one[1:]])},
        "autoTrim": {"ban_hang": auto_trim_oracle(many), "khach_hang": auto_trim_oracle(one)},
        "oneSideCaseCollisions": 1,
        "rowKinds": {k: kinds.count(k) for k in sorted(set(kinds))},
        "note": "K8.trim: no clean cell may keep leading/trailing whitespace; source unchanged"}


def _gen_f017_t(fx, seed, scale) -> None:
    pieces = ["Hà  Nội", "Hà\u00a0Nội", "Hà\tNội", "Hà\x07Nội", "Hà\u200bNội", " Hà Nội ", "Hà Nội",
              "Đà   Nẵng\u00a0", "TP.HCM", "x\x1by"]
    tables = {}
    for t, name in enumerate(("khach_hang", "cua_hang", "nha_cung_cap")):
        rows = [["Ma", "Ten", "Vung"]]
        rows += [[f"{name[:2].upper()}{i:05d}", f"Tên  {i}" if i % 9 == 0 else f"Tên {i}",
                  pieces[(i + t) % len(pieces)]] for i in range(1, 2001)]
        tables[name] = rows
        _write_csv_file(fx, f"F017-T/{name}.csv", rows, {"rows": 2000})
    numeric = [["Vung", "Doanh_so"]] + [[str(i % 7), str(i * 10)] for i in range(1, 501)]
    _write_csv_file(fx, "F017-T/so_lieu.csv", numeric, {"rows": 500, "note": "Vung is numeric here"})
    fx.expected["F017-T"] = {
        "textClean": {f"{name}.{col}": text_clean_oracle([r[i] for r in rows[1:]])
                      for name, rows in tables.items() for i, col in enumerate(rows[0]) if col != "Ma"},
        "autoTrim": {name: auto_trim_oracle(rows) for name, rows in tables.items()},
        "vungDistinctRaw": len({r[2] for rows in tables.values() for r in rows[1:]}),
        "note": "Cf U+200B is not counted (owner decision pending); ESC is Cc"}


def _gen_f017_n(fx, seed, scale) -> None:
    formats = ["1.234,5", "1,234.5", "1.000 đ", "$2.500,5", "5 kg", "USD 20", "10 m2", "12%", "KH001", "USD20"]
    rows = [["Ma", "Gia_vn", "Gia_us", "Hon_hop"]]
    rows += [[f"N{i:05d}", f"{i}.{i % 1000:03d},{i % 10}", f"{i},{i % 1000:03d}.{i % 10}",
              formats[i % len(formats)]] for i in range(1, 3001)]
    _write_csv_file(fx, "F017-N/gia.csv", rows, {"rows": 3000})
    semi = [["Ma", "So"]] + [[f"S{i}", f"{i},5"] for i in range(1, 501)]
    fx.add("F017-N/gia_semicolon.csv", _csv_bytes(semi, delimiter=";"), rows=500,
           reading={"encoding": "utf-8-sig", "delimiter": ";", "headerRow": 1})
    fx.expected["F017-N"] = {"formatCounts": {f: sum(1 for r in rows[1:] if r[3] == f) for f in formats},
                             "note": "017D numeric expectations are written when LD-FR123 is decided"}


def _gen_f017_hc(fx, seed, scale) -> None:
    for distinct in (49_999, 50_000, 50_001, 100_000):
        one = [["Ma_khach", "Ten"]] + [[f"KH{i:07d}", f"K{i}"] for i in range(distinct)]
        many = [["Ma_gd", "Ma_khach"]]
        for i in range(distinct * 2):
            c = (i * 13 + seed) % distinct
            key = (f"kh{c:07d}" if i % 10 == 1 else f"KH{c:07d} " if i % 10 == 2
                   else f"MISS{i}" if i % 10 == 3 else f"KH{c:07d}")
            many.append([f"G{i:08d}", key])
        _write_csv_file(fx, f"F017-HC/hc_{distinct}/khach_hang.csv", one, {"rows": distinct})
        _write_csv_file(fx, f"F017-HC/hc_{distinct}/ban_hang.csv", many, {"rows": distinct * 2})
        fx.expected[f"hc_{distinct}"] = {
            "keyMatchIfNormalised": key_match_oracle([r[1] for r in many[1:]], [r[0] for r in one[1:]]),
            "distinctOneSide": distinct,
            "note": "relationship must be listed (LD-FR73 'mỗi quan hệ') even when a column spills past 50,000"}
    fx.expected["scenarios"] = {
        "concurrent": "keys/approve while cards/start or scan runs in the same session -> LD_SCAN_BUSY, no state change",
        "failureInjection": "source of the second one-side table changes between scan and keys/approve -> LD_SOURCE_CHANGED; key state, duplicates and decisions byte-identical to before",
        "atomicRollback": "keys/edit racing keys/approve on the same rule -> exactly one commits; version increments once; no partial duplicates",
        "cancel": "close the session during a keys job -> job cancelled, temp files removed",
        "k5Compat": "without key rules cards/result equals 013 except new fields; old K5 notice key sets unchanged until the 017 contract is accepted"}


GENERATORS_017 = {"F017-K": _gen_f017_k, "F017-T": _gen_f017_t, "F017-N": _gen_f017_n, "F017-HC": _gen_f017_hc}


def _gen_mem_x(fx, seed, scale) -> None:
    n = scale or 120_000
    long_rows = [["ProductCode", "Kenh"]] + [[f"P{i:09d}-" + "L" * 190, f"K{i % 5}"] for i in range(n)]
    long_rows += [list(long_rows[1]), list(long_rows[2])]           # late duplicates
    _write_csv_file(fx, "long_codes.csv", long_rows, {"rows": len(long_rows) - 1, "distinctCodes": n})
    names = [f"Ma{i}_code" for i in range(8)] + ["Ghi_chu"]
    many = [names] + [[f"C{c}-{(r * (c + 3) + seed) % 60_000:06d}" for c in range(8)] + [f"g{r % 7}"]
                      for r in range(60_000)]
    _write_csv_file(fx, "many_codes.csv", many, {"rows": 60_000, "codeColumns": 8})
    for distinct in (49_999, 50_001):
        rows = [["InvoiceNo", "So"]] + [[f"INV{i:08d}", str(i % 9)] for i in range(distinct)]
        rows += [list(rows[1]), list(rows[5])]
        _write_csv_file(fx, f"near_{distinct}.csv", rows, {"rows": len(rows) - 1, "distinctCodes": distinct})


def _gen_xlsx_valid(fx, seed, scale) -> None:
    """XLSX-V: valid workbooks (no formulas): two folders, same basename, distinct sheet names,
    shared strings, 1900 and 1904 date systems, one empty sheet each."""
    n = scale or 30_000
    for folder, date1904, prefix in (("a", False, "A"), ("b", True, "B")):
        big = [["SKU", "Ten", "Ngay", "Gia"]] + [[f"{prefix}{i:06d}", f"Ten {i % 300}", ("d", 46000 + i % 40),
                                                 ("n", 1000 + i)] for i in range(1, n + 1)]
        small = [["Ma", "Ten"]] + [[f"{prefix}K{i}", f"Nhom {i % 9}"] for i in range(1, 2001)]
        data, info = _xlsx_bytes([(f"{prefix}_SP", big), ("Trong", None), (f"{prefix}_Npp", small)],
                                 date1904=date1904)
        fx.add(f"{folder}/danh_muc.xlsx", data, expected={
            "rows": {f"{prefix}_SP": n, f"{prefix}_Npp": 2000}, "empty": ["Trong"],
            "dateMin": _serial_date(46000, date1904), "dateMax": _serial_date(46039, date1904),
            "sharedStrings": info["sharedStrings"]})


GENERATORS = {"CSV-OK": _gen_csv_ok, "CSV-ERR": _gen_csv_err, "F012-S": _gen_f012, "F012-L": _gen_f012,
              "MEM": _gen_mem, "XLSX": _gen_xlsx, "SAMPLE": _gen_sample, "REL": _gen_rel,
              "CLEAN": _gen_clean, "RECOVERY": _gen_recovery, "MIX": _gen_mix,
              "CSV-OK-X": _gen_csv_ok_x, "CSV-ERR-X": _gen_csv_err_x, "MEM-X": _gen_mem_x, "XLSX-V": _gen_xlsx_valid, **GENERATORS_017}

# Items handed to the product selection step for a measured scan run.
SCAN_ITEMS = {"CSV-OK": [{"relativePath": "csv_ok.csv"}],
              "MEM": [{"relativePath": "mem_300000.csv"}, {"relativePath": "mem_wide.csv"}],
              "MEM-X": [{"relativePath": n} for n in ("long_codes.csv", "many_codes.csv", "near_49999.csv",
                                                      "near_50001.csv")],
              "XLSX": [{"relativePath": "a/danh_muc.xlsx"}],
              "XLSX-V": [{"relativePath": "a/danh_muc.xlsx"}, {"relativePath": "b/danh_muc.xlsx"}],
              "SAMPLE": [{"relativePath": "lower/ban_hang.csv"}, {"relativePath": "lower/khach_hang.csv"}],
              "MIX": [{"relativePath": n} for n in ("ban_hang.csv", "tra_hang.csv", "khach_hang.csv",
                                                    "kenh_ban.csv", "danh_muc.xlsx")],
              "F012-S": [{"relativePath": n} for n in ("ban_hang.csv", "khach_hang.csv", "san_pham.xlsx")],
              "F012-L": [{"relativePath": n} for n in ("ban_hang.csv", "khach_hang.csv", "san_pham.xlsx")]}


def generate_case(case, out, seed=12, scale=None):
    if case not in GENERATORS:
        raise ValueError(f"no generator for {case}")
    out = Path(out)
    fx = _Fixture(case, out, seed, scale)
    if case in ("F012-S", "F012-L"):
        scale = "small" if case == "F012-S" else "large"
        fx.manifest["scale"] = scale
    GENERATORS[case](fx, seed, scale)
    return fx.finish()


def verify_fixture(out: Path) -> dict:
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for rel, meta in manifest["files"].items():
        if file_sha(out / rel) != meta["sha256"]:
            raise RuntimeError(f"fixture file changed: {rel}")
    if _files_fingerprint(manifest["files"]) != manifest["fixtureFingerprint"]:
        raise RuntimeError("fixture fingerprint mismatch")
    return manifest


def audit_fixture(out: Path, manifest: dict) -> dict:
    """Independent count check: stdlib csv / zip parsing only, never product code."""
    import re as _re
    checked, mismatches = 0, []
    for rel, meta in sorted(manifest["files"].items()):
        if "rows" not in meta:
            continue
        path = out / rel
        if rel.endswith(".csv"):
            encoding = (meta.get("reading") or {}).get("encoding", "utf-8-sig")
            delimiter = (meta.get("reading") or {}).get("delimiter", ",")
            with path.open(encoding=encoding, newline="") as stream:
                header_row = (meta.get("reading") or {}).get("headerRow", 1)
                count = max(sum(1 for _ in csv.reader(stream, delimiter=delimiter)) - header_row, 0)
        else:
            with ZipFile(path) as archive:
                count = 0
                for name in archive.namelist():
                    if name.startswith("xl/worksheets/sheet"):
                        rows = len(_re.findall(rb"<row ", archive.read(name)))
                        count += max(rows - 1, 0)
        checked += 1
        if count != meta["rows"]:
            mismatches.append(rel)
    return {"filesCounted": checked, "countMismatches": mismatches}


def ensure_fixture(case: str, seed: int):
    out = FIXTURES / f"{case}-s{seed}"
    if (out / "manifest.json").exists():
        return out, verify_fixture(out)
    if out.exists() and any(out.iterdir()):
        raise RuntimeError(f"incomplete fixture directory for {case}; needs explicit cleanup")
    return out, generate_case(case, out, seed)


# ----------------------------------------------------------------- process measurement

class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def _memory(handle=None):
    """(working set, peak working set) of a process handle (None = this process)."""
    try:
        kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong]
        counters = _PMC()
        counters.cb = ctypes.sizeof(_PMC)
        target = handle if handle is not None else kernel.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(target, ctypes.byref(counters), counters.cb):
            return int(counters.WorkingSetSize), int(counters.PeakWorkingSetSize)
    except (AttributeError, OSError):
        pass
    return None


def _open_process(pid: int):
    try:
        kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        return kernel.OpenProcess(0x1000 | 0x0400 | 0x00100000, False, pid) or None
    except (AttributeError, OSError):
        return None


def _close_handle(handle) -> None:
    if handle:
        kernel = ctypes.WinDLL("kernel32")
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle(handle)


def _dir_bytes(path) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def run_worker(job, timeout=None):
    """Run one job in a fresh python.exe (not the py launcher, so the PID is the worker)."""
    with tempfile.TemporaryDirectory(prefix="perf019_w_") as tmp:
        tmp = Path(tmp)
        worker_temp = tmp / "temp"
        worker_temp.mkdir()
        job_file, result_file = tmp / "job.json", tmp / "result.json"
        job_file.write_text(json.dumps(dict(job, resultFile=str(result_file))), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update(TMP=str(worker_temp), TEMP=str(worker_temp), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONIOENCODING="utf-8")
        started = time.perf_counter_ns()
        process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(job_file)],
                                   env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        handle = _open_process(process.pid)
        temp_peak, ws_sampled, stop = [0], [0], threading.Event()

        def sample():
            while not stop.is_set():
                temp_peak[0] = max(temp_peak[0], _dir_bytes(worker_temp))
                if handle and (mem := _memory(handle)):
                    ws_sampled[0] = max(ws_sampled[0], mem[0])
                stop.wait(SAMPLE_PERIOD_S)

        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        try:
            _, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            _, stderr = process.communicate()
        stop.set()
        sampler.join()
        wall_ns = time.perf_counter_ns() - started
        lifetime = _memory(handle) if handle else None
        _close_handle(handle)
        try:
            result = json.loads(result_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            result = {"status": "error", "error": {"code": "WORKER_NO_RESULT", "row": None, "phase": "worker"},
                      "metrics": {}}
        metrics = result.setdefault("metrics", {})
        metrics.update(peakWorkerLifetimeBytes=lifetime[1] if lifetime else None,
                       workingSetSampledMaxBytes=ws_sampled[0] or None, tempPeakBytes=temp_peak[0],
                       samplePeriodMs=SAMPLE_PERIOD_S * 1000, workerWallMs=ns_to_ms(wall_ns))
        result["pidMatches"] = result.pop("pid", None) == process.pid
        result["tempLeftBytes"] = _dir_bytes(worker_temp)
        result["exitCode"] = process.returncode
        result["stderrLines"] = len(stderr.splitlines())  # counted, never stored
        if process.returncode != 0:
            result["status"] = "error"
        return result


# ----------------------------------------------------------------- worker side

class _Context:
    def __init__(self):
        self.updates = 0

    def update(self, **progress):
        self.updates += 1

    def check_cancelled(self):
        return None

    @property
    def cancelled(self):
        return False


def _canon_sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _scan_digest(result: dict) -> dict:
    # scanId is a fixed harness id; passA holds timing only.
    return {key: _canon_sha(value) for key, value in result.items() if key not in ("scanId", "passA")}


def _prepare_digest(written: dict, target: Path) -> dict:
    meta = json.loads(json.dumps(written, default=str))
    for item in meta.get("importItems", []):
        item["relativePath"] = "<target>"  # random workspace name, mapped one-to-one
    files = {p.name: file_sha(p) for p in sorted(target.iterdir()) if p.is_file()}
    return {"meta": _canon_sha(meta), "lowered": meta.get("lowered"), "files": files}


class _Diagnostics:
    """Separate diagnostic pass only: count source opens per phase and SQL statements.
    SQL text and parameters are never stored."""

    def __init__(self, root: Path, phase: list):
        import sqlite3
        self.opens, self.sql, self.connects = {}, {}, {}
        prefix = str(root)

        def hook(event, args):
            if event == "open" and args and isinstance(args[0], (str, os.PathLike)):
                path = os.fspath(args[0])
                if isinstance(path, str) and path.startswith(prefix):
                    key = (phase[0], Path(path).name)
                    self.opens[key] = self.opens.get(key, 0) + 1
        sys.addaudithook(hook)
        original = sqlite3.connect

        def connect(*args, **kwargs):
            connection = original(*args, **kwargs)
            self.connects[phase[0]] = self.connects.get(phase[0], 0) + 1

            def trace(_statement):
                self.sql[phase[0]] = self.sql.get(phase[0], 0) + 1
            connection.set_trace_callback(trace)
            return connection
        sqlite3.connect = connect

    def summary(self) -> dict:
        opens = {}
        for (phase, name), count in self.opens.items():
            opens.setdefault(phase, {})[name] = count  # generator-owned synthetic names
        return {"opens": opens, "sqlStatements": self.sql, "sqliteConnections": self.connects}


def _worker(job_path: str) -> int:
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    tree = Path(job["tree"]).resolve()
    sys.path.insert(0, str(tree))
    out = {"pid": os.getpid(), "status": "ok", "mode": job["mode"], "error": None, "metrics": {}, "nulls": {}}
    metrics, phase = out["metrics"], ["import"]
    try:
        t0 = time.perf_counter_ns()
        import pbip_assistant
        from pbip_assistant.sources.stream import reader as reader_mod
        from pbip_assistant.sources.stream import scan as scan_mod
        metrics["importMs"] = ns_to_ms(time.perf_counter_ns() - t0)
        out["treeVerified"] = all(Path(m.__file__).resolve().is_relative_to(tree)
                                  for m in (pbip_assistant, reader_mod, scan_mod))
        root = Path(job["fixtureDir"]).resolve()
        if job.get("csvBlockBytes"):
            out["blockApplied"] = hasattr(reader_mod, "CSV_BLOCK_BYTES")
            if out["blockApplied"]:
                reader_mod.CSV_BLOCK_BYTES = job["csvBlockBytes"]
        if job["mode"] in ("reader", "verify"):
            path = root / job["file"]
            reading = job.get("reading")
            phase[0] = "detect"
            if reading is None:
                reading = reader_mod.detect_reading(path)
                reading.pop("candidates", None)
            phase[0] = "reader"
            rows = cells = 0
            digest = hashlib.sha256() if job["mode"] == "verify" else None
            cpu0, t0 = time.process_time_ns(), time.perf_counter_ns()
            stream = reader_mod.iter_rows(path, reading)
            try:
                for row in stream:
                    rows += 1
                    cells += len(row)
                    if digest is not None:
                        digest.update(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
            finally:
                stream.close()
                metrics.update(rows=rows, cells=cells, bytesRead=stream.bytes_read)
            elapsed, cpu = time.perf_counter_ns() - t0, time.process_time_ns() - cpu0
            if job["mode"] == "reader":
                mem = _memory()
                metrics.update(readerMs=ns_to_ms(elapsed), cpuMs=ns_to_ms(cpu),
                               peakWorkerBytes=mem[1] if mem else None)
            else:
                out["contentSha256"] = digest.hexdigest()
            return 0
        from pbip_assistant.coordinator.endpoints import large as large_mod
        diag = _Diagnostics(root, phase) if job.get("diagnose") else None
        phase[0] = "detect"
        t0 = time.perf_counter_ns()
        selection, stamps = large_mod.selection(root, {"items": job["items"]})
        metrics["detectMs"] = ns_to_ms(time.perf_counter_ns() - t0)
        if not selection.get("ready"):
            raise RuntimeError("selection needs answers")
        if job.get("injectModelDelayMs"):
            original, delay = scan_mod.build_data_model, job["injectModelDelayMs"] / 1000

            def delayed(*args, **kwargs):
                time.sleep(delay)
                return original(*args, **kwargs)
            scan_mod.build_data_model = delayed
        context = _Context()
        phase[0] = "scan"
        cpu0, t0 = time.process_time_ns(), time.perf_counter_ns()
        result = scan_mod.scan(selection, root, stamps, context, scan_id=SCAN_ID)
        scan_end = time.perf_counter_ns()
        scan_ns = scan_end - t0
        scan_cpu = time.process_time_ns() - cpu0
        if job.get("injectTransferDelayMs"):
            t1 = time.perf_counter_ns()
            time.sleep(job["injectTransferDelayMs"] / 1000)
            metrics["simulatedTransferMs"] = ns_to_ms(time.perf_counter_ns() - t1)
        target = Path(tempfile.mkdtemp(prefix="perf019_sample_"))
        try:
            phase[0] = "prepare"
            cpu0, t0 = time.process_time_ns(), time.perf_counter_ns()
            written = scan_mod.write_sample(root, selection, stamps, result["samplePlan"],
                                            result["dataProfile"]["findings"], target, SAMPLE_ID)
            prepare_ns = time.perf_counter_ns() - t0
            metrics["gapScanToPrepareMs"] = ns_to_ms(t0 - scan_end)
            prepare_cpu = time.process_time_ns() - cpu0
            mem = _memory()
            tables = result.get("dataProfile", {}).get("tables")
            metrics.update(scanMs=ns_to_ms(scan_ns), prepareMs=ns_to_ms(prepare_ns),
                           totalMs=ns_to_ms(scan_ns + prepare_ns),
                           cpuMs=ns_to_ms(scan_cpu + prepare_cpu),
                           passAMs=result["passA"]["elapsedSeconds"] * 1000,
                           peakWorkerBytes=mem[1] if mem else None,
                           sampleBytes=_dir_bytes(target), lowered=written["lowered"],
                           progressUpdates=context.updates,
                           rows=sum(t.get("rowCount", 0) for t in tables) if isinstance(tables, list) else None)
            phase[0] = "digest"
            out["digest"] = {"scan": _scan_digest(result), "prepare": _prepare_digest(written, target)}
        finally:
            shutil.rmtree(target, ignore_errors=True)
        if diag:
            out["diagnostics"] = diag.summary()
        return 0
    except Exception as exc:  # recorded as data: code, row and phase only, no message text
        out["status"] = "error"
        out["error"] = {"code": getattr(exc, "code", type(exc).__name__),
                        "row": getattr(exc, "row_number", None), "phase": phase[0]}
        return 0
    finally:
        out["nulls"].update({k: "not measured in this mode" for k in
                             ("scanMs", "prepareMs", "totalMs", "readerMs") if k not in metrics})
        Path(job["resultFile"]).write_text(json.dumps(out), encoding="utf-8")



# --------------------------------------------------------------------------
# Self-tests (T1903/T1904/T1905). Written before the implementation.
# --------------------------------------------------------------------------

def _settings_fixture() -> dict:
    return json.loads((REPO / "specs" / FEATURE / "settings.json").read_text(encoding="utf-8"))


def _expect_error(fn, *args) -> bool:
    try:
        fn(*args)
    except SettingsError:
        return True
    return False


def selftest_settings(check) -> None:
    good = _settings_fixture()
    check("settings.valid", validate_settings(good) is good)
    import copy
    for label, mutate in [
        ("unknownTop", lambda d: d.update(extra=1)),
        ("unknownNested", lambda d: d["protocol"].update(extra=1)),
        ("missing", lambda d: d["targets"].pop("minCsvReaderSpeedup")),
        ("wrongType", lambda d: d["protocol"].update(measuredPairs="3")),
        ("boolAsInt", lambda d: d["protocol"].update(measuredPairs=True)),
        ("negativeSize", lambda d: d["experiments"].update(batchPayloadBytes=-1)),
        ("negativeList", lambda d: d["experiments"]["csvBlockBytes"].append(-8192)),
        ("version", lambda d: d.update(schemaVersion=2)),
        ("feature", lambda d: d.update(feature="015-single-folder-flow")),
        ("orderBad", lambda d: d["protocol"]["order"].__setitem__(0, "baseline,baseline")),
        ("pairsMismatch", lambda d: d["protocol"].update(measuredPairs=4)),
        ("parallel", lambda d: d["protocol"].update(parallelRuns=2)),
        ("logRaw", lambda d: d["privacy"].update(logRawValues=True)),
        ("logPaths", lambda d: d["privacy"].update(logPrivatePaths=True)),
        ("rawCache", lambda d: d["privacy"].update(retainRawCache=True)),
        ("unknownCase", lambda d: d["cases"].append("BOGUS")),
        ("fixtureInClock", lambda d: d["protocol"].update(includeFixtureGeneration=True)),
    ]:
        data = copy.deepcopy(good)
        mutate(data)
        check(f"settings.reject.{label}", _expect_error(validate_settings, data))


def selftest_stats(check) -> None:
    check("median.odd", median([3, 1, 2]) == 2)
    check("median.even", median([4, 1, 3, 2]) == 2.5)
    check("median.slowKept", median([10, 11, 900]) == 11)
    check("median.empty", median([]) is None)
    check("median.null", median([1, None, 3]) is None)
    check("ratio.basic", ratio(50, 100) == 0.5)
    check("ratio.zero", ratio(1, 0) is None)
    check("ratio.null", ratio(None, 3) is None)
    check("units.ns", ns_to_ms(1_500_000) == 1.5)
    check("units.null", ns_to_ms(None) is None)


def _record(case, variant, pair, slot, *, fixture="f1", harness="h1", settings_fp="s1",
            runtime=None, total=100.0, reader=10.0, peak=1000, status="ok", digest=None):
    return {"case": case, "variant": variant, "pair": pair, "slot": slot, "status": status,
            "fixtureFingerprint": fixture, "harnessFingerprint": harness,
            "settingsFingerprint": settings_fp,
            "runtimeFingerprint": runtime or ("rb" if variant == "baseline" else "rc"),
            "metrics": {"totalMs": total, "readerMs": reader, "peakWorkerBytes": peak},
            "digest": digest or {"a": "1"}}


def _full_pairs(case, overrides=None):
    overrides = overrides or {}
    order = _settings_fixture()["protocol"]["order"]
    out = [_record(case, "baseline", "warmup", 0), _record(case, "candidate", "warmup", 0)]
    for index, pair in enumerate(order, 1):
        for slot, variant in enumerate(pair.split(",")):
            out.append(_record(case, variant, index, slot, **overrides.get((index, variant), {})))
    return out


def selftest_pairing(check) -> None:
    settings = _settings_fixture()
    ok = pair_runs(_full_pairs("F012-L"), settings, "F012-L")
    check("pairs.complete", ok["concludable"] and len(ok["pairs"]) == 3)
    check("pairs.warmupExcluded", all(p["baseline"]["pair"] != "warmup" for p in ok["pairs"]))
    missing = [r for r in _full_pairs("F012-L") if not (r["pair"] == 2 and r["variant"] == "candidate")]
    check("pairs.missingRun", not pair_runs(missing, settings, "F012-L")["concludable"])
    bad_fp = _full_pairs("F012-L", {(3, "candidate"): {"fixture": "f2"}})
    check("pairs.fixtureFingerprint", not pair_runs(bad_fp, settings, "F012-L")["concludable"])
    bad_h = _full_pairs("F012-L", {(1, "baseline"): {"harness": "h2"}})
    check("pairs.harnessFingerprint", not pair_runs(bad_h, settings, "F012-L")["concludable"])
    bad_rt = _full_pairs("F012-L", {(2, "baseline"): {"runtime": "rb2"}})
    check("pairs.runtimeDrift", not pair_runs(bad_rt, settings, "F012-L")["concludable"])
    failed = _full_pairs("F012-L", {(1, "candidate"): {"status": "error"}})
    check("pairs.failedRun", not pair_runs(failed, settings, "F012-L")["concludable"])
    null_metric = _full_pairs("F012-L", {(1, "candidate"): {"total": None}})
    check("pairs.nullMetric", not pair_runs(null_metric, settings, "F012-L")["concludable"])
    swapped = _full_pairs("F012-L")
    for r in swapped:
        if r["pair"] == 2:
            r["slot"] = 1 - r["slot"]
    check("pairs.orderViolation", not pair_runs(swapped, settings, "F012-L")["concludable"])
    halved = _full_pairs("F012-L", {(i, "candidate"): {"total": 40.0} for i in (1, 2, 3)})
    check("pairs.sc1Ratio", pair_runs(halved, settings, "F012-L")["ratios"]["totalMs"] == 0.4)
    diff = _full_pairs("F012-L", {(2, "candidate"): {"digest": {"a": "2"}}})
    result = pair_runs(diff, settings, "F012-L")
    check("pairs.semanticDiffCounted", result["semanticDiffs"] == 1)


def selftest_reconcile(check) -> None:
    base = {"scan": {"profile": "p", "model": "m"}, "files": {"a.csv": "x"}, "error": None}
    check("reconcile.same", reconcile(base, json.loads(json.dumps(base))) == [])
    changed = json.loads(json.dumps(base))
    changed["files"]["a.csv"] = "y"
    check("reconcile.fileDiff", reconcile(base, changed) == ["files.a.csv"])
    missing = json.loads(json.dumps(base))
    del missing["scan"]["model"]
    check("reconcile.missingKey", reconcile(base, missing) == ["scan.model"])
    err = json.loads(json.dumps(base))
    err["error"] = {"code": "LD_DECODE_FAILED", "row": 4}
    check("reconcile.errorDiff", "error" in reconcile(base, err) or "error.code" in reconcile(base, err))


def selftest_privacy(check) -> None:
    check("privacy.clean", privacy_leaks('{"rows": 3}', {"Hồ Chí Minh"}) == [])
    check("privacy.value", privacy_leaks('{"x": "Hồ Chí Minh"}', {"Hồ Chí Minh"}) != [])
    check("privacy.winPath", privacy_leaks('{"p": "C:\\\\Users\\\\someone\\\\x"}', set()) != [])
    check("privacy.home", privacy_leaks(json.dumps({"p": str(Path.home())}), set()) != [])
    check("privacy.repo", privacy_leaks(json.dumps({"p": str(REPO)}), set()) != [])


def selftest_fingerprint(check) -> None:
    import hashlib
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "pbip_assistant"
        (root / "sub" / "__pycache__").mkdir(parents=True)
        (root / "a.py").write_bytes(b"A")
        (root / "sub" / "b.py").write_bytes(b"B")
        (root / "sub" / "__pycache__" / "b.cpython-313.pyc").write_bytes(b"junk")
        lines = "".join(f"{rel}\0{hashlib.sha256(data).hexdigest()}\n" for rel, data in
                        [("pbip_assistant/a.py", b"A"), ("pbip_assistant/sub/b.py", b"B")])
        independent = hashlib.sha256(lines.encode()).hexdigest()
        first = tree_fingerprint(Path(tmp))
        check("fingerprint.independent", first == (independent, 2))
        (root / "sub" / "__pycache__" / "c.pyc").write_bytes(b"more")
        check("fingerprint.ignoresCache", tree_fingerprint(Path(tmp)) == first)
        (root / "a.py").write_bytes(b"A2")
        check("fingerprint.detectsChange", tree_fingerprint(Path(tmp))[0] != first[0])


def _formula_rows(n):
    yield ["Ma", "SKU", "Gia", "Ngay", "Thanh_pho", "Ghi_chu"]
    for i in range(1, n + 1):
        yield [str(i), f"SKU{i % 300}", f"{i % 501}.45", "2026-12-01", "Hồ Chí Minh",
               "a,b\nhello" if i % 7 == 0 else "normal"]


def selftest_generators(check, tmp: Path) -> dict:
    import csv
    import hashlib
    first = generate_case("CSV-OK", tmp / "a", scale=700)
    second = generate_case("CSV-OK", tmp / "b", scale=700)
    check("gen.deterministic", first["fixtureFingerprint"] == second["fixtureFingerprint"])
    main = first["files"]["csv_ok.csv"]
    raw = (tmp / "a" / "csv_ok.csv").read_bytes()
    check("gen.sha", hashlib.sha256(raw).hexdigest() == main["sha256"])
    check("gen.bom", raw.startswith(b"\xef\xbb\xbf"))
    check("gen.crlf", raw.count(b"\r\n") == 701 and b"a,b\nhello" in raw)
    parsed = list(csv.reader(raw.decode("utf-8-sig").splitlines(keepends=True)))
    check("gen.formula", parsed == list(_formula_rows(700)))
    check("gen.rows", main["rows"] == 700)
    try:
        generate_case("CSV-OK", tmp / "a", scale=701)
        check("gen.noOverwrite", False)
    except FileExistsError:
        check("gen.noOverwrite", True)
    err = generate_case("CSV-ERR", tmp / "err")
    check("gen.err.ff3", {k: err["expected"]["ff_row3.csv"][k] for k in ("code", "row")}
          == {"code": "LD_DECODE_FAILED", "row": 3})
    ff3 = (tmp / "err" / "ff_row3.csv").read_bytes().split(b"\n")
    check("gen.err.ff3.position", b"\xff" in ff3[2] and b"\xff" not in ff3[0] + ff3[1])
    return first


def selftest_worker(check, tmp: Path, fixture: dict) -> None:
    import os
    base_job = {"mode": "scan", "tree": str(REPO), "fixtureDir": str(tmp / "a"),
                "items": [{"relativePath": "csv_ok.csv"}]}
    plain = run_worker(dict(base_job))
    check("worker.ok", plain["status"] == "ok", plain.get("error"))
    check("worker.pid", plain["pidMatches"] is True)
    check("worker.treeVerified", plain["treeVerified"] is True)
    m = plain["metrics"]
    check("worker.metrics", all(isinstance(m[k], float) and m[k] > 0 for k in ("scanMs", "prepareMs")))
    check("worker.total", abs(m["totalMs"] - (m["scanMs"] + m["prepareMs"])) < 0.01)
    check("worker.peak", m["peakWorkerBytes"] > 0 and m["peakWorkerLifetimeBytes"] >= m["peakWorkerBytes"])
    check("worker.rows", m["rows"] == 700)
    check("worker.tempCleaned", plain["tempLeftBytes"] == 0)
    again = run_worker(dict(base_job))
    check("worker.repeatable", reconcile(plain["digest"], again["digest"]) == [])
    delayed = run_worker(dict(base_job, injectModelDelayMs=1500))
    dm = delayed["metrics"]
    # Differential within each run: the share of scanMs after passA grows by the injected
    # model delay, so passA.elapsedSeconds excludes it and scanMs includes it.
    post_plain, post_delayed = m["scanMs"] - m["passAMs"], dm["scanMs"] - dm["passAMs"]
    check("worker.postPassAInScan", post_delayed - post_plain >= 1200, (post_plain, post_delayed))
    sim = run_worker(dict(base_job, injectTransferDelayMs=1500))
    sm = sim["metrics"]
    # The simulated transfer lies in the gap between the scan and prepare windows,
    # and totalMs is exactly the sum of those two windows.
    check("worker.simulatedSeparate", sm["simulatedTransferMs"] >= 1490
          and sm["gapScanToPrepareMs"] >= sm["simulatedTransferMs"]
          and m["gapScanToPrepareMs"] < 1000
          and abs(sm["totalMs"] - (sm["scanMs"] + sm["prepareMs"])) < 0.01,
          (m["gapScanToPrepareMs"], sm["gapScanToPrepareMs"]))
    # One deliberate data change: a single cell differs, reconciliation must see it.
    changed = tmp / "changed"
    changed.mkdir()
    data = (tmp / "a" / "csv_ok.csv").read_bytes().replace(b"\r\n5,SKU5,", b"\r\n5,SKU6,", 1)
    (changed / "csv_ok.csv").write_bytes(data)
    other = run_worker(dict(base_job, fixtureDir=str(changed)))
    diffs = reconcile(plain["digest"], other["digest"])
    check("worker.detectsDataChange", other["status"] == "ok" and len(diffs) > 0, diffs)
    reader = run_worker({"mode": "verify", "tree": str(REPO), "fixtureDir": str(tmp / "a"),
                         "file": "csv_ok.csv"})
    check("worker.verifyOracle", reader["contentSha256"] == fixture["expected"]["csv_ok.csv"]["contentSha256"])
    timed = run_worker({"mode": "reader", "tree": str(REPO), "fixtureDir": str(tmp / "a"),
                        "file": "csv_ok.csv"})
    check("worker.readerMs", timed["metrics"]["readerMs"] > 0 and timed["metrics"]["rows"] == 701)
    text = json.dumps([plain, delayed, other, reader, timed], ensure_ascii=False)
    check("worker.noContentLogged", privacy_leaks(text, {"Hồ Chí Minh", "hello", "SKU5"}) == [])
    check("worker.noPathLogged", str(tmp) not in text and os.sep + "Users" + os.sep not in text)


def self_test() -> int:
    import tempfile
    failures: list[str] = []
    count = 0

    def check(name, condition, detail=None):
        nonlocal count
        count += 1
        if not condition:
            failures.append(name if detail is None else f"{name}: {detail}")
        print(("ok   " if condition else "FAIL ") + name + ("" if condition or detail is None else f" {detail}"), flush=True)

    for test in (selftest_settings, selftest_stats, selftest_pairing, selftest_reconcile,
                 selftest_privacy, selftest_fingerprint):
        try:
            test(check)
        except Exception as exc:  # report and continue with the next group
            check(f"{test.__name__}.raised", False, type(exc).__name__)
    with tempfile.TemporaryDirectory(prefix="perf019_selftest_") as tmp:
        try:
            fixture = selftest_generators(check, Path(tmp))
            selftest_worker(check, Path(tmp), fixture)
        except Exception as exc:
            check("selftest_generators_worker.raised", False, type(exc).__name__)
    print(f"self-test: {count - len(failures)} passed, {len(failures)} failed")
    return 1 if failures else 0


# ----------------------------------------------------------------- CLI

def _tree(variant: str, baseline_tree, candidate_tree=None) -> Path:
    if variant == "candidate":
        return Path(candidate_tree) if candidate_tree else REPO
    tree = Path(baseline_tree) if baseline_tree else BASELINE_TREE
    if not (tree / "pbip_assistant").is_dir():
        raise SystemExit("baseline tree missing; S3 must snapshot it first")
    return tree


def _forbidden(manifest_case: str) -> set[str]:
    return {"Hồ Chí Minh", "hello", "Đà Nẵng", "Sản phẩm", "Khách", "Ghi chú"}


def _append_record(record: dict, path: Path) -> None:
    text = json.dumps(record, ensure_ascii=False, sort_keys=True)
    leaks = privacy_leaks(text, _forbidden(record["case"]))
    if leaks:
        raise SystemExit(f"record refused, privacy leak: {leaks}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(text + "\n")


def run_measured(args) -> int:
    settings = load_settings(args.settings)
    if args.case not in SCAN_ITEMS:
        print(f"{args.case}: measured run NOT RUN (case harness arrives with its 019 stage)")
        return 2
    tree = _tree(args.variant, args.baseline_tree, args.candidate_tree)
    runtime_fp, runtime_files = tree_fingerprint(tree)
    fixture_dir, manifest = ensure_fixture(args.case, settings["seed"])
    record = {"case": args.case, "variant": args.variant, "pair": "warmup" if args.warmup else args.pair,
              "label": args.label,
              "slot": args.slot, "runtimeFingerprint": runtime_fp, "runtimeFiles": runtime_files,
              "harnessFingerprint": harness_fingerprint(), "settingsFingerprint": file_sha(args.settings),
              "fixtureFingerprint": manifest["fixtureFingerprint"], "python": sys.version.split()[0],
              "sqlite": __import__("sqlite3").sqlite_version,
              "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "diagnose": bool(args.diagnose)}
    metrics, nulls = {}, {}
    status, error = "ok", None
    if args.case == "CSV-OK":
        rel = "csv_ok.csv"
        reader = run_worker({"mode": "reader", "tree": str(tree), "fixtureDir": str(fixture_dir),
                             "file": rel, "reading": manifest["files"][rel]["reading"],
                             "csvBlockBytes": args.block})
        record["blockBytes"] = args.block
        record["blockApplied"] = reader.get("blockApplied")
        metrics.update(readerMs=reader["metrics"].get("readerMs"), readerCpuMs=reader["metrics"].get("cpuMs"),
                       readerRows=reader["metrics"].get("rows"),
                       peakReaderWorkerBytes=reader["metrics"].get("peakWorkerBytes"))
        if reader["status"] != "ok" or not reader["pidMatches"]:
            status, error = "error", reader.get("error") or {"code": "PID_MISMATCH"}
    else:
        nulls["readerMs"] = "reader is measured on CSV-OK only"
    scan_run = run_worker({"mode": "scan", "tree": str(tree), "fixtureDir": str(fixture_dir),
                           "items": SCAN_ITEMS[args.case], "diagnose": bool(args.diagnose),
                           "csvBlockBytes": args.block})
    for key in ("scanMs", "prepareMs", "totalMs", "detectMs", "importMs", "passAMs", "cpuMs",
                "peakWorkerBytes", "peakWorkerLifetimeBytes", "workingSetSampledMaxBytes", "tempPeakBytes",
                "samplePeriodMs", "sampleBytes", "lowered", "progressUpdates", "rows", "workerWallMs"):
        metrics[key] = scan_run["metrics"].get(key)
    if scan_run["status"] != "ok" or not scan_run["pidMatches"] or not scan_run.get("treeVerified"):
        status = "error"
        error = error or scan_run.get("error") or {"code": "PID_OR_TREE_MISMATCH"}
    if scan_run["tempLeftBytes"]:
        status, error = "error", error or {"code": "TEMP_LEFT", "bytes": scan_run["tempLeftBytes"]}
    if args.diagnose:
        nulls.update({k: "diagnostic pass: timing not comparable" for k in ("scanMs", "prepareMs", "totalMs")})
        record["diagnostics"] = scan_run.get("diagnostics")
    nulls.update({"excelWriteMs": "simulation only, no live Excel in this run",
                  "httpMs": "in-process worker, HTTP not exercised"})
    nulls.update({k: v for k, v in scan_run.get("nulls", {}).items()
                  if metrics.get(k) is None and k not in nulls})
    record.update(status=status, error=error, metrics=metrics, nulls=nulls, digest=scan_run.get("digest"))
    _append_record(record, Path(args.record))
    shown = {k: metrics.get(k) for k in ("scanMs", "prepareMs", "totalMs", "readerMs", "peakWorkerBytes",
                                          "tempPeakBytes", "rows", "lowered")}
    print(json.dumps({"case": args.case, "variant": args.variant, "pair": record["pair"], "status": status,
                      "error": error, "runtime": runtime_fp[:16], "fixture": manifest["fixtureFingerprint"][:16],
                      **shown, "diagnostics": record.get("diagnostics")}, ensure_ascii=False))
    return 0 if status == "ok" else 1


def run_verify(args) -> int:
    """Reader-level conformance of CSV-OK/CSV-ERR fixtures against the independent oracle."""
    settings = load_settings(args.settings)
    tree = _tree(args.variant, args.baseline_tree, args.candidate_tree)
    fixture_dir, manifest = ensure_fixture(args.case, settings["seed"])
    results, failed = [], 0
    for rel, expected in sorted(manifest["expected"].items()):
        reading = manifest["files"][rel].get("reading")
        if args.case.startswith("CSV-OK"):
            run = run_worker({"mode": "verify", "tree": str(tree), "fixtureDir": str(fixture_dir),
                              "file": rel, "reading": reading, "csvBlockBytes": args.block})
            ok = (run["status"] == "ok" and run.get("contentSha256") == expected["contentSha256"]
                  and (expected.get("rowsYielded") is None or run["metrics"].get("rows") == expected["rowsYielded"]))
            observed = {"rows": run["metrics"].get("rows"), "error": run.get("error")}
        else:
            run = run_worker({"mode": "reader", "tree": str(tree), "fixtureDir": str(fixture_dir),
                              "file": rel, "reading": reading, "csvBlockBytes": args.block})
            got = run.get("error") or {}
            observed = {"code": got.get("code"), "row": got.get("row"), "rowsBefore": run["metrics"].get("rows")}
            if expected["code"] is None:
                ok = run["status"] == "ok"
            else:
                ok = (observed["code"] == expected["code"]
                      and (expected["row"] is None or observed["row"] == expected["row"])
                      and (expected.get("rowsBefore") is None or observed["rowsBefore"] == expected["rowsBefore"]))
            if args.naive:
                observed["naive"] = naive_first_error(fixture_dir / rel, reading["encoding"], reading["delimiter"])
        failed += not ok
        observed["blockApplied"] = run.get("blockApplied")
        results.append({"file": rel, "pass": ok, "expected": {k: v for k, v in expected.items() if k != "contentSha256"},
                        "observed": observed})
        print(("PASS " if ok else "FAIL ") + rel + " " + json.dumps(observed))
    out = {"case": args.case, "variant": args.variant, "runtimeFingerprint": tree_fingerprint(tree)[0],
           "fixtureFingerprint": manifest["fixtureFingerprint"], "harnessFingerprint": harness_fingerprint(),
           "results": results, "failed": failed}
    out["blockBytes"] = args.block
    out["tree"] = "baseline" if args.variant == "baseline" else ("candidate-dev" if args.candidate_tree else "root")
    suffix = f"-{args.label}" if args.label else ""
    target = EXCHANGE / "runs" / f"verify-{args.case}-{args.variant}{suffix}.json"
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if privacy_leaks(text, _forbidden(args.case)):
        raise SystemExit("verification output refused: privacy leak")
    target.write_text(text, encoding="utf-8")
    print(f"{args.case} {args.variant}: {len(results) - failed} pass, {failed} fail")
    return 1 if failed else 0


def flow_probe(through: int, scale: str) -> int:
    """Run tools/flow_check.py unchanged in this process and record, without any data
    values: client latency per route, JobRegistry status/result time (lock wait included)
    and GIL stalls seen by a 20 ms sampler, attributed to the job worker's code location."""
    import collections
    sys.path.insert(0, str(REPO / "tools"))
    import flow_check
    from pbip_assistant.coordinator import jobs as jobs_mod
    calls, failures, registry, stalls = collections.defaultdict(list), [], collections.defaultdict(list), []
    original_call = flow_check.LocalHTTP.call

    def timed_call(self, path, body=None):
        t0 = time.perf_counter()
        try:
            return original_call(self, path, body)
        except Exception as exc:
            failures.append({"route": path, "seconds": round(time.perf_counter() - t0, 3),
                             "error": type(exc).__name__, "clientTimeout": self.timeout,
                             "at": time.strftime("%H:%M:%S")})
            raise
        finally:
            calls[path].append(time.perf_counter() - t0)
    flow_check.LocalHTTP.call = timed_call
    for name in ("status", "result"):
        original = getattr(jobs_mod.JobRegistry, name)

        def wrapped(self, *args, _original=original, _name=name, **kwargs):
            t0 = time.perf_counter()
            try:
                return _original(self, *args, **kwargs)
            finally:
                registry[_name].append(time.perf_counter() - t0)
        setattr(jobs_mod.JobRegistry, name, wrapped)
    stop = threading.Event()

    def sampler():
        period = 0.02
        while not stop.is_set():
            t0 = time.perf_counter()
            time.sleep(period)
            late = time.perf_counter() - t0 - period
            if late > 0.25:
                where = []
                for thread in threading.enumerate():
                    if thread.name == "large-source-job":
                        frame = sys._current_frames().get(thread.ident)
                        while frame is not None and len(where) < 4:
                            where.append(f"{Path(frame.f_code.co_filename).name}:{frame.f_code.co_name}:{frame.f_lineno}")
                            frame = frame.f_back
                stalls.append({"seconds": round(late, 3), "at": time.strftime("%H:%M:%S"), "worker": where})
    thread = threading.Thread(target=sampler, name="perf019-stall-sampler", daemon=True)
    thread.start()
    started = time.strftime("%Y%m%dT%H%M%S")
    try:
        code = flow_check.run(through, scale)
    finally:
        stop.set()
        thread.join()

    def summary(values):
        values = sorted(values)
        return {"n": len(values), "max": round(values[-1], 3),
                "p50": round(values[len(values) // 2], 3), "p95": round(values[int(len(values) * 0.95)], 3)}
    out = {"through": through, "scale": scale, "exit": code, "runtimeFingerprint": tree_fingerprint(REPO)[0],
           "harnessFingerprint": harness_fingerprint(), "clientFailures": failures,
           "routes": {route: summary(v) for route, v in sorted(calls.items())},
           "registry": {name: summary(v) for name, v in registry.items() if v},
           "stallsOver250ms": len(stalls), "worstStalls": sorted(stalls, key=lambda s: -s["seconds"])[:25]}
    target = EXCHANGE / "runs" / f"flowprobe-{through}-{scale}-{started}.json"
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if privacy_leaks(text, set()):
        raise SystemExit("probe output refused: privacy leak")
    target.write_text(text, encoding="utf-8")
    print(f"probe written: runs/{target.name}")
    return code


def run_compare(args) -> int:
    settings = load_settings(args.settings)
    path = Path(args.record)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] \
        if path.exists() else []
    for case in sorted({r["case"] for r in records}):
        result = pair_runs([r for r in records if not r.get("diagnose")], settings, case)
        print(json.dumps({"case": case, "concludable": result["concludable"], "reasons": result["reasons"],
                          "medians": result["medians"], "ratios": result["ratios"],
                          "semanticDiffs": result["semanticDiffs"]}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--fingerprint", action="store_true", help="print runtime/harness/settings fingerprints")
    parser.add_argument("--generate", metavar="CASE", help="generate or re-verify one fixture")
    parser.add_argument("--verify", action="store_true", help="reader conformance for CSV-OK/CSV-ERR")
    parser.add_argument("--compare", action="store_true", help="pair records and compute medians/ratios")
    parser.add_argument("--settings", default=str(SETTINGS_DEFAULT))
    parser.add_argument("--case")
    parser.add_argument("--variant", choices=("baseline", "candidate"))
    parser.add_argument("--pair", type=int, default=0, help="measured pair index (0 = trial)")
    parser.add_argument("--slot", type=int, default=0)
    parser.add_argument("--warmup", action="store_true")
    parser.add_argument("--diagnose", action="store_true", help="separate counting pass; timings not comparable")
    parser.add_argument("--record", default=str(RECORDS))
    parser.add_argument("--baseline-tree")
    parser.add_argument("--candidate-tree", help="review a development candidate tree (never official)")
    parser.add_argument("--block", type=int, help="set reader.CSV_BLOCK_BYTES in the worker when the tree has it")
    parser.add_argument("--naive", action="store_true", help="also report the naive TextIOWrapper reader")
    parser.add_argument("--label", help="suffix for the verification output file")
    parser.add_argument("--flow-probe", nargs=2, metavar=("THROUGH", "SCALE"),
                        help="run flow_check unchanged with latency/GIL-stall probes")
    args = parser.parse_args(argv)
    if args.flow_probe:
        return flow_probe(int(args.flow_probe[0]), args.flow_probe[1])
    if args.worker:
        return _worker(args.worker)
    if args.self_test:
        return self_test()
    if args.fingerprint:
        settings = Path(args.settings)
        base = BASELINE_TREE if (BASELINE_TREE / "pbip_assistant").is_dir() else None
        print(json.dumps({"runtimeCandidate": tree_fingerprint(REPO),
                          "runtimeBaseline": tree_fingerprint(base) if base else None,
                          "harness": harness_fingerprint(), "settings": file_sha(settings)}))
        return 0
    if args.generate:
        out, manifest = ensure_fixture(args.generate, load_settings(args.settings)["seed"])
        audit = audit_fixture(out, manifest)
        print(json.dumps({"case": args.generate, "fixtureFingerprint": manifest["fixtureFingerprint"],
                          "files": len(manifest["files"]), **audit,
                          "bytes": sum(f["bytes"] for f in manifest["files"].values())}))
        return 1 if audit["countMismatches"] else 0
    if args.compare:
        return run_compare(args)
    if args.case and args.variant:
        return run_verify(args) if args.verify else run_measured(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())

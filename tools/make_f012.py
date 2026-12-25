"""Independent, deterministic F012 fixtures; standard library only.

All cells are strings for the contract's JSON weight. CSV is UTF-8 with
BOM, comma-delimited, LF terminated; XLSX uses inline strings and fixed ZIP
metadata. Existing output files are never overwritten.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_STORED

DEFAULT_SEED = 12
HEADERS = {
    "ban_hang": "Ma_giao_dich Ma_don Ngay Ma_khach SKU Kenh_ban So_luong Don_gia Doanh_thu Ghi_chu".split(),
    "khach_hang": "Ma_khach Ten_khach Vung Chi_nhanh Dia_chi Dien_thoai".split(),
    "san_pham": "SKU Ten_san_pham Danh_muc Don_gia".split(),
}
SOURCE_NAMES = ("ban_hang.csv", "khach_hang.csv", "san_pham.xlsx")
FULL_LIMIT = 512 * 1024


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Measurements:
    """Measure the generated rows, independently of all product code."""

    def __init__(self, header: list[str]) -> None:
        self.header = header
        self.rows = 0
        self.values: list[set[str]] = [set() for _ in header]
        self.blank = Counter()
        self.weight = 2 + len(compact(header).encode("utf-8"))
        self.totals = {key: Decimal(0) for key in ("Doanh_thu", "So_luong") if key in header}

    def add(self, row: list[str]) -> None:
        if len(row) != len(self.header):
            raise AssertionError("fixture row width mismatch")
        self.rows += 1
        self.weight += 1 + len(compact(row).encode("utf-8"))
        for key, value, values in zip(self.header, row, self.values):
            if value:
                values.add(value)
            else:
                self.blank[key] += 1
            if key in self.totals:
                self.totals[key] += Decimal(value)

    def result(self) -> dict:
        return {
            "header": self.header, "rows": self.rows, "weightBytes": self.weight,
            "distinct": dict(zip(self.header, map(len, self.values))),
            "blank": {key: self.blank[key] for key in self.header},
            "totals": {key: format(value, "f") for key, value in self.totals.items()},
        }


def write_xlsx(path: Path, rows: list[list[str]]) -> None:
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006/relationships"
    sheet = [f'<worksheet xmlns="{main}"><sheetData>']
    for number, row in enumerate(rows, 1):
        sheet.append(f'<row r="{number}">')
        for col, value in enumerate(row):
            ref = f"{chr(65 + col)}{number}"
            sheet.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(value)}</t></is></c>')
        sheet.append('</row>')
    sheet.append('</sheetData></worksheet>')
    parts = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{package}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="San_pham" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{package}"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": "".join(sheet),
    }
    with ZipFile(path, "x", compression=ZIP_STORED) as archive:
        for name, content in parts.items():
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.create_system = 0
            info.external_attr = 0x20
            archive.writestr(info, content.encode("utf-8"))


def generate(out: Path, scale: str = "small", seed: int = DEFAULT_SEED) -> dict:
    if scale not in {"small", "large"}:
        raise ValueError("scale must be small or large")
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in (*SOURCE_NAMES, "expected.json")):
        raise FileExistsError("fixture output already exists; use an empty directory")
    sales, customers, products = (80000, 30000, 40) if scale == "small" else (2000000, 40000, 800)
    factor = sales // 80000
    same, changed, blanks = 36 * factor, 12 * factor, 120 * factor
    duplicates = same + changed
    us_dates = sales // 10
    stats = {name: Measurements(header) for name, header in HEADERS.items()}
    regions = ("Hà Nội", "HN", "ha noi", "Đà Nẵng", "TP.HCM")
    boundaries = [customers * n // 30000 for n in (9000, 10200, 11000, 19000, 30000)]
    region_counts: Counter = Counter()
    with (out / "khach_hang.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADERS["khach_hang"])
        for i in range(1, customers + 1):
            region = next(label for label, end in zip(regions, boundaries) if i <= end)
            row = [f"KH{i:06d}", f"Khách {i:06d}", region, f"CN{i % 20:02d}", f"Địa chỉ {i % 1000:04d}", f"09{i:08d}"]
            writer.writerow(row)
            stats["khach_hang"].add(row)
            region_counts[region] += 1
    product_rows = [[f"SKU{i:04d}", f"Sản phẩm {i:04d}", f"DM{i % 8}", f"{10000 + i * 100}.00"] for i in range(1, products + 1)]
    for row in product_rows:
        stats["san_pham"].add(row)
    write_xlsx(out / "san_pham.xlsx", [HEADERS["san_pham"], *product_rows])

    originals: list[list[str]] = []
    date_counts: Counter = Counter()
    duplicate_counts: Counter = Counter()
    customer_matches = sku_matches = 0
    customer_keys = stats["khach_hang"].values[0]
    sku_keys = stats["san_pham"].values[0]
    with (out / "ban_hang.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADERS["ban_hang"])
        for i in range(1, sales + 1):
            if i <= sales - duplicates:
                product = (i + seed) % products + 1
                quantity = (i + seed) % 20 + 1
                price = Decimal(10000 + product * 100).quantize(Decimal("0.00"))
                blank = us_dates + duplicates < i <= us_dates + duplicates + blanks
                row = [f"GD{i:08d}", f"DH{(i - 1) // 5:08d}", "01-15-2026" if i <= us_dates else "2026-01-15",
                       "" if blank else f"KH{(i + seed) % customers + 1:06d}", f"SKU{product:04d}",
                       f"Kênh {i % 30:02d}", str(quantity), format(price, "f"), format(price * quantity, "f"),
                       "" if i % 3 == 0 else f"Ghi chú {i % 10}"]
                if us_dates < i <= us_dates + duplicates:
                    originals.append(row.copy())
            else:
                j = i - (sales - duplicates) - 1
                original = originals[j]
                row = original.copy()
                if j >= same:
                    row[8] = format(Decimal(row[8]) + Decimal("1.00"), "f")
                duplicate_counts["identicalRows" if row == original else "conflictingRows"] += 1
                if not row[3] or row[2] != "2026-01-15":
                    raise AssertionError("invalid duplicate fixture placement")
            writer.writerow(row)
            stats["ban_hang"].add(row)
            date_counts["YYYY-MM-DD" if row[2][4] == "-" else "MM-DD-YYYY"] += 1
            customer_matches += row[3] in customer_keys
            sku_matches += row[4] in sku_keys

    tables = {key: value.result() for key, value in stats.items()}
    near_keys = [f"{table}.{column}" for table, measure in stats.items()
                 for column, values in zip(measure.header, measure.values)
                 if not measure.blank[column] and measure.rows * 99 <= len(values) * 100 < measure.rows * 100]
    checks = {
        "sales_and_customers_above_full_limit": all(tables[t]["weightBytes"] > FULL_LIMIT for t in ("ban_hang", "khach_hang")),
        "products_below_full_limit": tables["san_pham"]["weightBytes"] <= FULL_LIMIT,
        "all_sales_sku_match": sku_matches == sales,
        "only_transaction_near_key": near_keys == ["ban_hang.Ma_giao_dich"],
    }
    required = (tables["ban_hang"]["distinct"]["Ma_giao_dich"] == sales - duplicates
                and duplicate_counts == {"identicalRows": same, "conflictingRows": changed}
                and tables["ban_hang"]["blank"]["Ma_khach"] == blanks
                and customer_matches == sales - blanks
                and date_counts == {"YYYY-MM-DD": sales - us_dates, "MM-DD-YYYY": us_dates}
                and tables["ban_hang"]["distinct"]["Kenh_ban"] == 30)
    if scale == "small":
        required = required and list(region_counts.values()) == [9000, 1200, 800, 8000, 11000]
    if not required or not all(checks.values()):
        raise AssertionError("fixture contract assertion failed")
    tables["ban_hang"].update(duplicateKeys=dict(duplicate_counts), dateFormats=dict(date_counts))
    tables["khach_hang"]["regions"] = dict(region_counts)
    expected = {
        "schemaVersion": 1, "scale": scale, "seed": seed,
        "fullLimitBytes": FULL_LIMIT, "assertions": checks, "tables": tables,
        "relationships": {"Ma_khach": {"matched": customer_matches, "total": sales}, "SKU": {"matched": sku_matches, "total": sales}},
        "files": {name: {"sha256": file_hash(out / name), "bytes": (out / name).stat().st_size,
                         "reading": {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1} if name.endswith(".csv") else {"sheet": "San_pham"}}
                  for name in SOURCE_NAMES},
    }
    with (out / "expected.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(expected, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return expected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=("small", "large"), default="small")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    try:
        expected = generate(args.out, args.scale, args.seed)
    except (OSError, ValueError, AssertionError) as exc:
        print(f"FAIL fixture generation ({type(exc).__name__}); no paths or cell values logged")
        return 1
    for name in expected["assertions"]:
        print(f"PASS {name}")
    for name, details in expected["files"].items():
        print(f"PASS {name} sha256={details['sha256']}")
    print(f"fixture={args.scale} seed={args.seed} pass=7 fail=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())

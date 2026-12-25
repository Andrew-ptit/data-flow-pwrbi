"""Deterministic F013-X fixture for the feature-013 clean-rule checks.

The pack feeds the missing-key, negative/zero amount, ambiguous date,
unmatched product-month and spelling-variant rules: don_phu.csv (5,000
rows), kho.csv (20), gia_von.csv (240) and gia_von_trung.csv (241) plus
expected.json. CSV is UTF-8 with BOM, comma-delimited, LF terminated.
Existing output files are never overwritten.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import unicodedata

DEFAULT_SEED = 13
DON_PHU_ROWS = 5000
KHO_ROWS = 20
SOURCE_NAMES = ("don_phu.csv", "kho.csv", "gia_von.csv", "gia_von_trung.csv")
DON_PHU_HEADER = "Ma_dong SKU Thang Ma_kho Ngay_giao So_luong Thanh_tien".split()
KHO_HEADER = "Ma_kho Ten_kho Khu_vuc".split()
GIA_VON_HEADER = "SKU Thang Gia_von".split()

# 1-based data-row bands in don_phu.csv; every band is disjoint so the
# contract numbers cannot bleed into each other.
MISSING_KEY_ROWS = range(1, 4)      # Ma_kho blank, So_luong = Thanh_tien = 0
UNMATCHED_KEY_ROWS = range(4, 11)   # Ma_kho not in kho.csv
NEGATIVE_ROWS = range(11, 36)       # So_luong and Thanh_tien negative
ZERO_AMOUNT_ROWS = range(36, 46)    # Thanh_tien = 0 while So_luong != 0
NON_DATE_ROWS = range(46, 50)       # Ngay_giao is free text, not a date
MISSING_PAIR_ROWS = range(50, 56)   # (SKU, Thang) absent from gia_von.csv
NON_DATE_VALUES = ("chua ro", "khong ro", "tam hoan", "sap co")

KHU_VUC_PLAN = (["Miền Bắc"] * 12 + ["mien bac"] * 3 + ["MIỀN BẮC"] * 2
                + ["MB", "Miền Nam", "Miền Trung"])


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _fold(text: str) -> str:
    prepared = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", prepared)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.casefold().split())


def _is_date(value: str, fmt: str) -> bool:
    try:
        datetime.strptime(value, fmt)
        return True
    except ValueError:
        return False


def _don_phu_rows(seed, skus, thangs, kho_codes):
    rows = []
    for i in range(1, DON_PHU_ROWS + 1):
        sku = skus[(i + seed) % len(skus)]
        thang = thangs[(i * 7 + seed) % len(thangs)]
        ma_kho = kho_codes[(i + seed) % len(kho_codes)]
        ngay = f"{i % 12 + 1:02d}/{(i * 5 + seed) % 12 + 1:02d}/2026"
        so_luong = Decimal((i + seed) % 40 + 1)
        thanh_tien = Decimal(15000 + (i % 300) * 113 + seed) / 100
        if i in MISSING_KEY_ROWS:
            ma_kho, so_luong, thanh_tien = "", Decimal(0), Decimal(0)
        elif i in UNMATCHED_KEY_ROWS:
            ma_kho = f"XK{i:02d}"
        elif i in NEGATIVE_ROWS:
            so_luong, thanh_tien = -so_luong, -thanh_tien
        elif i in ZERO_AMOUNT_ROWS:
            thanh_tien = Decimal(0)
        elif i in NON_DATE_ROWS:
            ngay = NON_DATE_VALUES[i - NON_DATE_ROWS.start]
        elif i in MISSING_PAIR_ROWS:
            sku = f"SKU{9000 + i:04d}"
        rows.append([f"DP{i:06d}", sku, thang, ma_kho, ngay,
                     format(so_luong, "f"), format(thanh_tien, "f")])
    return rows


def _write_csv(path: Path, header, rows) -> None:
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(out: Path, seed: int = DEFAULT_SEED) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in (*SOURCE_NAMES, "expected.json")):
        raise FileExistsError("fixture output already exists; use an empty directory")

    skus = [f"SKU{n:04d}" for n in range(1, 21)]
    thangs = [f"2026-{m:02d}" for m in range(1, 13)]
    gia_von_rows = [[sku, thang,
                     format(Decimal(10000 + s * 100 + (m % 3) * 25 + seed), "f")]
                    for s, sku in enumerate(skus) for m, thang in enumerate(thangs)]
    trung_rows = [row[:] for row in gia_von_rows]
    duplicate = list(trung_rows[0])
    duplicate[2] = format(Decimal(duplicate[2]) + Decimal("500.00"), "f")
    trung_rows.append(duplicate)

    kho_rows = [[f"KHO{i:02d}", f"Kho {i:02d}", KHU_VUC_PLAN[i - 1]]
                for i in range(1, KHO_ROWS + 1)]
    kho_codes = [row[0] for row in kho_rows]

    don_phu_rows = _don_phu_rows(seed, skus, thangs, kho_codes)

    _write_csv(out / "don_phu.csv", DON_PHU_HEADER, don_phu_rows)
    _write_csv(out / "kho.csv", KHO_HEADER, kho_rows)
    _write_csv(out / "gia_von.csv", GIA_VON_HEADER, gia_von_rows)
    _write_csv(out / "gia_von_trung.csv", GIA_VON_HEADER, trung_rows)

    kho_set = set(kho_codes)
    gia_von_pairs = {(row[0], row[1]) for row in gia_von_rows}
    amounts = [(Decimal(row[5]), Decimal(row[6])) for row in don_phu_rows]
    missing_rows = [row for row in don_phu_rows if not row[3]]
    negative_qty = [i for i, (qty, _) in enumerate(amounts) if qty < 0]
    negative_total = [i for i, (_, total) in enumerate(amounts) if total < 0]
    valid_dates = [row[4] for row in don_phu_rows if _is_date(row[4], "%d/%m/%Y")]
    pair_groups = {}
    for row in trung_rows:
        pair_groups.setdefault((row[0], row[1]), []).append(row[2])
    duplicated = [values for values in pair_groups.values() if len(values) > 1]
    khu_vuc_counts = {}
    for row in kho_rows:
        khu_vuc_counts[row[2]] = khu_vuc_counts.get(row[2], 0) + 1
    bac_group = {spelling: count for spelling, count in khu_vuc_counts.items()
                 if _fold(spelling) == _fold("Miền Bắc")}

    checks = {
        "ma_dong_unique": len({row[0] for row in don_phu_rows}) == DON_PHU_ROWS,
        "missing_ma_kho_rows": len(missing_rows) == 3
            and all(Decimal(row[5]) == 0 and Decimal(row[6]) == 0 for row in missing_rows),
        "missing_ma_kho_share": Decimal(len(missing_rows)) / DON_PHU_ROWS < Decimal("0.001"),
        "unmatched_ma_kho_rows": sum(1 for row in don_phu_rows
                                     if row[3] and row[3] not in kho_set) == 7,
        "negative_rows": len(negative_qty) == 25 and negative_qty == negative_total,
        "zero_so_luong_rows": sum(1 for qty, total in amounts
                                  if qty == 0 and total != 0) == 0,
        "zero_thanh_tien_rows": sum(1 for qty, total in amounts
                                    if total == 0 and qty != 0) == 10,
        "non_date_ngay_giao": sum(1 for row in don_phu_rows
                                  if not _is_date(row[4], "%d/%m/%Y")
                                  and not _is_date(row[4], "%m/%d/%Y")) == 4,
        "ngay_giao_both_orders": all(_is_date(value, "%m/%d/%Y") for value in valid_dates),
        "unmatched_sku_thang_rows": sum(1 for row in don_phu_rows
                                        if (row[1], row[2]) not in gia_von_pairs) == 6,
        "gia_von_pairs_unique": len(gia_von_pairs) == len(gia_von_rows) == 240,
        "gia_von_no_unique_column": all(
            len({row[i] for row in gia_von_rows}) < len(gia_von_rows) for i in range(3)),
        "gia_von_trung_one_duplicate": len(duplicated) == 1
            and len(set(duplicated[0])) == 2,
        "khu_vuc_variants": len(bac_group) == 3
            and _fold("MB") not in {_fold(s) for s in bac_group}
            and khu_vuc_counts["Miền Bắc"] == max(bac_group.values()),
    }
    if not all(checks.values()):
        raise AssertionError("F013-X fixture broke its own contract")

    don_phu_totals = {
        "So_luong": format(sum(qty for qty, _ in amounts), "f"),
        "Thanh_tien": format(sum(total for _, total in amounts), "f"),
    }
    expected = {
        "schemaVersion": 1,
        "seed": seed,
        "assertions": checks,
        "tables": {
            "don_phu": {
                "header": DON_PHU_HEADER,
                "rows": DON_PHU_ROWS,
                "totals": don_phu_totals,
                "missingKey": {"rows": len(missing_rows),
                               "totals": {"So_luong": "0", "Thanh_tien": "0"}},
                "unmatchedKeys": sum(1 for row in don_phu_rows
                                     if row[3] and row[3] not in kho_set),
                "negativeRows": {"So_luong": len(negative_qty),
                                 "Thanh_tien": len(negative_total)},
                "zeroRows": {"So_luong": sum(1 for qty, total in amounts
                                             if qty == 0 and total != 0),
                             "Thanh_tien": sum(1 for qty, total in amounts
                                               if total == 0 and qty != 0)},
                "nonDateCells": {"Ngay_giao": DON_PHU_ROWS - len(valid_dates)},
                "unmatchedPairs": sum(1 for row in don_phu_rows
                                      if (row[1], row[2]) not in gia_von_pairs),
            },
            "kho": {"header": KHO_HEADER, "rows": KHO_ROWS, "khuVuc": khu_vuc_counts},
            "gia_von": {"header": GIA_VON_HEADER, "rows": len(gia_von_rows),
                        "totals": {"Gia_von": format(
                            sum(Decimal(row[2]) for row in gia_von_rows), "f")}},
            "gia_von_trung": {"header": GIA_VON_HEADER, "rows": len(trung_rows),
                              "totals": {"Gia_von": format(
                                  sum(Decimal(row[2]) for row in trung_rows), "f")},
                              "duplicatePairs": len(duplicated)},
        },
        "files": {name: {"sha256": file_hash(out / name),
                         "bytes": (out / name).stat().st_size,
                         "reading": {"encoding": "utf-8-sig", "delimiter": ",",
                                     "headerRow": 1}}
                  for name in SOURCE_NAMES},
    }
    (out / "expected.json").write_text(
        json.dumps(expected, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    return expected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    try:
        expected = generate(args.out, args.seed)
    except (OSError, ValueError, AssertionError) as exc:
        print(f"FAIL fixture generation ({type(exc).__name__}); no paths or cell values logged")
        return 1
    for name in expected["assertions"]:
        print(f"PASS {name}")
    for name, details in expected["files"].items():
        print(f"PASS {name} sha256={details['sha256']}")
    print(f"fixture=f013-x seed={args.seed} "
          f"pass={len(expected['assertions']) + len(expected['files'])} fail=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())

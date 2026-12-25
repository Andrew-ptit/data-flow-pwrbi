# Tasks — feature 007 (thiết kế lại bước Hiểu dữ liệu, chuyển câu hỏi quan hệ sang bước Đề bài)

Input: [spec.md](spec.md), [plan.md](plan.md), [contracts/data-model.md](contracts/data-model.md). Evidence: [acceptance.md](acceptance.md).
Mỗi task: test đỏ trước, đúng một commit mang ID task (`git add` từng đường dẫn), một dòng evidence. Quy tắc chung của người điều phối: `.artifacts/delegation/COMMON.txt` (không commit); file này thắng khi nói cụ thể hơn.

## Quy ước chung

- Đọc `AGENTS.md` trước. Chỉ sửa file trong mục **Files** của task và trong vùng file của làn mình ([plan.md](plan.md) §5).
- Không sửa: `assistant_keys.py`, `assistant_roles.py`, `assistant_understand.py`, `assistant_model_view.py`; hàm `_questions`; `_HASH_BASIS`; schema `modelView`/`dataProfile`; golden `tests/fixtures/assistant/tp-*`, `variants/`, `model_view/`, `data_profile/`; module `powerbi/`; Typed, Problem Chain, Advanced, backend preparation.
- Mọi thứ mới là dẫn xuất ([plan.md](plan.md) §1). Phiên không có `problemScope` phải cho request planner, `requestHash`, `planningHash` bằng trước feature.
- Giá trị kỳ vọng lấy từ oracle viết tay trong file này hoặc fixture `*_expected.json`; test không import module đang test để tính kỳ vọng. Được dùng `canonical_hash` của `assistant_ingest` để tính id.
- Chuỗi giao diện đúng nguyên văn spec §9, contract §3, §4, §5, §6, §7; dùng `textContent`. Chuỗi giao diện viết `khóa`, văn xuôi viết `khoá`; không sửa chuỗi cho khớp văn xuôi. Không log tên sheet/cột, giá trị ô.
- **Dọn trong task**: bước cuối của mọi task là mục **Dọn**. Không còn import, hàm, hằng số, id HTML, lớp CSS, nhãn hay ca test chỉ phục vụ hành vi đã bị thay. Script tạm chỉ nằm trong `.artifacts/` và được xoá trước khi commit. `git status --short` sau commit chỉ còn các mục quen thuộc của chủ repo.

## Điều kiện dừng (mọi task)

1. `understandHash`, `snapshotHash`, id câu hỏi, `modelViewHash`, `profileHash` hoặc golden hiện có đổi.
2. Request planner hoặc `planningHash` của phiên không có `problemScope` đổi.
3. Một test hiện có fail vì lý do không thuộc task; hoặc phải gỡ/nới một ca không nằm trong danh sách gỡ của [plan.md](plan.md) §2.3.
4. Cần sửa file ngoài mục Files, cần đổi contract, cần mở rộng catalog Typed.
5. Không chắc thao tác có gửi dữ liệu ra ngoài hoặc ghi vào workbook người dùng.
6. Thao tác Git có thể làm mất thay đổi chưa commit.

Khi dừng: không commit phần dở, ghi `.artifacts/delegation/<TASK>.BLOCKED.md` (việc đang làm, lệnh và output nguyên văn, điều đã thử, câu hỏi cụ thể).

## Phụ thuộc và làn

```text
Giai đoạn 0   T700 (Điều phối)
Giai đoạn A   T701 ─ T702 ─ T703 ─ T704 ─ T705 (E) ─ T706 (cổng)
Giai đoạn B   T710 ─ T711 ─ T712 (U) ─ T713 (Q) ─ T714 (cổng)
Giai đoạn C   T720 (D) ─ T721 ─ T722 ─ T723 ─ T724 (E) ─ T725 (U) ─ T726 (E) ─ T727 (Q) ─ T728 (cổng)
Giai đoạn D   T730 (E+U) ─ T731 (D) ─ T732 (Điều phối) ─ T733 (cổng)

Song song được (mỗi làn một git worktree):  T710 ∥ T702–T705 · T711 ∥ T703–T705 · T725 ∥ T722–T724
```

## Fixture và oracle viết tay

### `ud-supply` (dựng trong `tests/support/data_model_fixtures.py`, mọi ô là chuỗi)

`i` là số thứ tự dòng tính từ 1.

| Bảng | Header | Luật sinh dòng |
|---|---|---|
| `don_hang` (5.200) | `order_id, product_id, customer_id, kho_id, ship_to_loc_id, order_datetime, qty, amount, order_status` | `SO-{i:05d}`; `P-{(i-1)%500+1:03d}`; `C-{(i-1)%1200+1:04d}`; `K-{(i-1)%4+1}`; `L-{(i-1)%50+1:02d}`, rỗng khi `i%50 == 0`; `{(i-1)%28+1:02d}/{((i-1)//28)%12+1:02d}/2026 {i%24:02d}:{i%60:02d}`; `5 + i%116`; `10000 + i` (duy nhất nên mang cờ `candidateKey`; `order_id` vẫn thắng vì có đuôi `id`); `Completed` |
| `san_pham` (500) | `product_id, product_name, category` | `P-{n:03d}`; `Sản phẩm {n}`; `Nhóm {(n-1)%12+1}` |
| `khach_hang` (1.200) | `customer_id, customer_name, location_id` | `C-{n:04d}`; `Khách {n}`; `L-{(n-1)%50+1:02d}` |
| `kho` (4) | `kho_id, ten_kho, location_id` | `K-{n}`; `Kho {n}`; `L-{n:02d}` |
| `dia_diem` (50) | `location_id, region` | `L-{n:02d}`; `REGIONS[(n-1)%7]` với `REGIONS[0] = "Miền Bắc"`; riêng `n = 8` là `"miền bắc"`, `n = 15` là `"Miền Bắc "` (có dấu cách cuối) |
| `ton_kho` (5.200 = 13 ngày × 4 kho × 100 mã) | `c01 … c11, so_luong_ton, ngay, kho_id, product_id` | Duyệt ngày, rồi kho, rồi mã; `r` là số thứ tự dòng từ 0. `c{k} = "v{r % (k+2)}"`; `so_luong_ton = (r % 40) * 10`; `ngay = 2026-09-{d:02d}` (`d` 1..13); `kho_id = K-{1..4}`; mã thứ `m` (1..100) là `P-{m:03d}` khi `m ≤ 91`, ngược lại `X-{m-91:03d}` |

Tổng ô: 46.800 + 1.500 + 3.600 + 12 + 100 + 78.000 = 130.012 ≤ 400.000 nên `dataProfile.scope = "full"`.

### Đáp án `dataModel` của `ud-supply` (ngân sách mặc định)

| Bảng | `grain.keys` | `confidence` / `reason` | `kind` |
|---|---|---|---|
| `don_hang` | `["order_id"]` | `high` / `found` | `event` (cột `order_datetime` có `DQ_DATE_AS_TEXT`; `qty`, `amount` là số ngoài khoá) |
| `san_pham` | `["product_id"]` | `high` / `found` | `lookup` |
| `khach_hang` | `["customer_id"]` | `high` / `found` | `lookup` |
| `kho` | `["kho_id"]` (đứng trước `location_id`, cả hai cùng duy nhất và có đuôi `id`) | `high` / `found` | `lookup` |
| `dia_diem` | `["location_id"]` | `high` / `found` | `lookup` |
| `ton_kho` | `[]` | `unknown` / `budget` (15 cột ứng viên: 78.000 + 1.092.000 = 1.170.000 được thử; thêm 7.098.000 thì vượt 5.000.000) | `unknown` |

`grain.text` của `don_hang`: `Mỗi dòng ứng với một order_id`. Mọi bảng `measuredOn = {"mode": "full", "rows": rowCount}`.

Quan hệ (đúng 7, theo thứ tự `tableId` của bảng nguồn rồi bảng đích; fixture gán `tbl_000000000001` … `tbl_000000000006` theo thứ tự `don_hang`, `san_pham`, `khach_hang`, `kho`, `dia_diem`, `ton_kho`):

| Từ | Tới | `matched / total` | `matchRate` | `confidence` |
|---|---|---|---|---|
| `don_hang.product_id` | `san_pham.product_id` | 5.200 / 5.200 | 1.0 | `high` |
| `don_hang.customer_id` | `khach_hang.customer_id` | 5.200 / 5.200 | 1.0 | `high` |
| `don_hang.kho_id` | `kho.kho_id` | 5.200 / 5.200 | 1.0 | `high` |
| `khach_hang.location_id` | `dia_diem.location_id` | 1.200 / 1.200 | 1.0 | `high` |
| `kho.location_id` | `dia_diem.location_id` | 4 / 4 | 1.0 | `high` |
| `ton_kho.product_id` | `san_pham.product_id` | 4.732 / 5.200 | 0.91 | `medium` |
| `ton_kho.kho_id` | `kho.kho_id` | 5.200 / 5.200 | 1.0 | `high` |

Không có: `don_hang.ship_to_loc_id → dia_diem` (khác tên), `don_hang.product_id ↔ ton_kho.product_id` (đích không phải khoá), mọi quan hệ tới `kho.location_id` (không phải khoá đã chọn).

Cảnh báo (đúng 4, theo thứ tự):

| # | Mức | Mã | Bảng.cột | `count / total` | `fixKind` |
|---|---|---|---|---|---|
| 1 | 1 | `DQ_DATE_AS_TEXT` | `don_hang.order_datetime` | 5.200 / 5.200 | `none` (mọi ô có giờ) |
| 2 | 1 | `DQ_MISSING_VALUE` | `don_hang.ship_to_loc_id` | 104 / 5.200 | `drop_blank_key` |
| 3 | 2 | `DQ_CASE_WHITESPACE_VARIANT` | `dia_diem.region` | 2 / 50 | `trim_lower` |
| 4 | 3 | `DQ_CONSTANT_COLUMN` | `don_hang.order_status` | 5.200 / 5.200 | `none` |

`counts = {"tables": 6, "rows": 12154, "event": 1, "snapshot": 0, "lookup": 4, "bridge": 0, "unknown": 1, "level1": 2, "level2": 1, "level3": 1}`.

Sau `POST grain` cho `ton_kho` với `["ngay", "kho_id", "product_id"]`: `confidence = "user"`, `reason = "user_confirmed"`, `text = "Mỗi dòng ứng với một ngay + kho_id + product_id"`, `kind = "snapshot"`; `counts.snapshot = 1`, `counts.unknown = 0`. Với `["ngay", "kho_id"]`: từ chối, `duplicates = 5148` (5.200 − 52 tổ hợp), `blanks = 0`.

### Đáp án phạm vi bài toán trên `ud-supply` (chưa sửa grain `ton_kho`)

| Đề bài | `uses` do Codex giả trả | Bảng gốc | `joins` | Cảnh báo |
|---|---|---|---|---|
| Doanh thu theo sản phẩm | `don_hang.amount`, `don_hang.product_id`, `san_pham.product_name` | `don_hang` | `don_hang → san_pham`: `info`, 1 đường 1 chặng, 1.0 | — |
| Doanh thu theo tháng | `don_hang.amount`, `don_hang.order_datetime` | `don_hang` | `[]` | #1 |
| Doanh thu theo khu vực khách hàng | `don_hang.amount`, `don_hang.customer_id`, `khach_hang.location_id`, `dia_diem.region` | `don_hang` | `don_hang → dia_diem`: `info`, 1 đường 2 chặng qua `khach_hang` (đường qua `kho` bị loại vì `kho` không thuộc `uses`), 1.0. Không có mục riêng cho `khach_hang` | #3 |
| Doanh thu theo khu vực | `don_hang.amount`, `dia_diem.region` | `don_hang` | `don_hang → dia_diem`: `choose`, 2 đường (qua `khach_hang`, qua `kho`) | #3 |
| Doanh thu theo khu vực giao hàng | `don_hang.amount`, `don_hang.ship_to_loc_id`, `dia_diem.region` | `don_hang` | `don_hang → dia_diem`: `choose`, 2 đường. Trả lời `manual` `ship_to_loc_id` ↔ `location_id`: nhận, `matchRate 0.98` (5.096 / 5.200) | #2, #3 |
| Tồn kho theo sản phẩm | `ton_kho.so_luong_ton`, `ton_kho.product_id`, `san_pham.product_name` | `ton_kho` (không có bảng `event`/`snapshot` trong `uses`) | `ton_kho → san_pham`: `ask`, 0.91, 468 dòng không tìm thấy mã | `DW_SNAPSHOT_SUM` của `ton_kho` |
| (kiểm không có đường) | `san_pham.category`, `dia_diem.region` | `san_pham` | `san_pham → dia_diem`: `manual`, `paths = []` | #3 |

Đo cặp tay bị từ chối: `don_hang.order_id` ↔ `dia_diem.location_id` → `no_overlap`; `don_hang.kho_id` ↔ `khach_hang.location_id` → `target_not_unique`.

### Bảng nhỏ cho unit test

- **K1** `orders`: header `order_id, customer_id, note`; dòng `O1,C1,a` · `O2,C1,b` · `O3,C2,a` · `O4,C2,b` → khoá `["order_id"]`, `high`.
- **K2** ưu tiên tên: header `ref, line_no`; dòng `R1,1` · `R2,2` · `R3,3` → khoá `["line_no"]`; `ref` mang cờ `candidateKey`.
- **K3** khoá ghép: header `day, store, qty`; dòng `2026-01-01,S1,5` · `2026-01-01,S2,5` · `2026-01-02,S1,5` · `2026-01-02,S2,7` → khoá `["day", "store"]`, `text = "Mỗi dòng ứng với một day + store"`.
- **K4** ngân sách: header `a, b, c`; dòng `1,1,1` · `1,1,2` · `1,2,1` · `2,1,1`. Chi phí luỹ kế: 12, 36, 48. `key_budget = 48` → khoá `["a","b","c"]`; `key_budget = 47` → `unknown` / `budget`.
- **K5** không có khoá: K4 thêm dòng `1,1,1` lần hai, ngân sách mặc định → `unknown` / `no_key_within_3`. Bảng 0 dòng → `unknown` / `empty`.
- **R1** quan hệ: `fact` header `id, cust_id` dòng `1,C1` · `2,C1` · `3,C2` · `4,C9` · `5,(rỗng)`; `dim` header `Cust-ID, name` dòng `C1,A` · `C2,B` · `C3,C` → `matched 3`, `total 5`, `matchRate 0.6`, `medium`. Đổi dòng 3 thành `C8` → 2/5 = 0.4 → không có trong danh sách.
- **R2** lệch định dạng: `fact.code` gồm `001, 002`; `dim.code` gồm `1, 2` → không có quan hệ; `measure_pair` trả `no_overlap`.
- **B1** bảng nối: `link` header `student_id, course_id` (khoá ghép, mỗi cột trỏ tới khoá của `students`, `courses`, không có cột số) → `bridge`.
- **F1** bước sửa: bảng `t` header `id, day_text, grp` với `day_text` toàn dạng `05/03/2026` → cảnh báo `DQ_DATE_AS_TEXT` có `fixKind = to_date`.

---

## Giai đoạn 0 — Nền

### T700 — Baseline, test ghim, phép đo D12 (Điều phối; không viết code sản phẩm)

**Files**: `specs/007-understand-data-redesign/*` (chỉ sửa nội dung `acceptance.md`).

1. Ghi HEAD, nhánh, `git status --short`. Tạo nhánh `feature/007-understand-data-redesign` từ `d8b8f00` bằng `git switch -c`. Commit thư mục spec (add từng file), message `T700: add feature 007 documents`.
2. Baseline: `py tools/run_checks.py fast --quiet`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py -m tests.live.flow_tester --run-id t700`. Ghi `understandHash`, `snapshotHash`, id câu hỏi, `modelViewHash`, `profileHash` của TP-FIN, TP-SALES, TP-UNKNOWN, `rel-evidence`, `dq-dirty`, `dq-clean`, `dq-rules`.
3. Liệt kê test ghim (`file::tên test` và dòng): (a) tập khoá đóng của phản hồi `understand`/`state`; (b) nội dung request gửi planner hoặc `_safe_understand`; (c) cây file `tests/fixtures/assistant/`; (d) danh sách schema; (e) số phần tử/id trong `assistant-understand-section`; (f) thứ tự và route asset; (g) kỳ vọng `joinUsage` theo `modelView`; (h) điểm vá của `quality_advice.py`. Đây là danh sách duy nhất các test hiện có được phép sửa ở các task sau.
4. Flow tester: với từng ca C2, C3, C4, C5, D2, F1–F8, H3, H4, H6, H7, I2, J1–J5 ghi nó kiểm gì ở bước 2 và xếp vào "gỡ", "viết lại" hay "giữ". Sai khác so với D14 thì báo chủ repo trước T713.
5. **Phép đo 1 (D12)**: chạy bộ đo hiện tại trên bộ dữ liệu 8 bảng của chủ repo qua coordinator test server. Chỉ ghi: số bảng, số dòng và số cột mỗi bảng (không ghi tên), giới hạn nào ném `AF_UNDERSTAND_LIMIT` và ở bảng thứ mấy, `dataProfile.scope` sau khi lùi về mẫu, và vì sao DQ06 giữ hay không giữ hồ sơ toàn bộ. Không in tên sheet, tên cột, giá trị.
6. **Thời gian lần gọi AI thứ nhất**: `Not run` — chủ repo tự đo sau bằng Codex thật (D12). Không gọi Codex thật trong feature này.
7. Xác nhận bằng đọc code và ghi file:dòng: cách `assistant_join_usage.py` đọc loại bước và tham số; hình dạng `conversions` của `table.changeTypes` và nơi culture đi vào bộ tính local lẫn bộ sinh M; ba bản phân loại lỗi Codex có cùng danh sách dấu hiệu hay không; `ud-supply` có làm bộ đo cũ ném `AF_UNDERSTAND_LIMIT` ở chế độ `compute` và đo được ở `discover` hay không (script tạm).
8. Commit `acceptance.md`, message `T700: baseline, pinned tests and measurements`.

---

## Giai đoạn A — Đo đúng (server)

### T701 — Schema, fixture và test hợp đồng (Làn E)

**Files**: `pbip_assistant/schemas/assistant_data_model.schema.json`, `assistant_problem_scope.schema.json`, `assistant_powerbi_handoff.schema.json`, `assistant_fix_usage.schema.json` (mới); `tests/support/data_model_fixtures.py` (mới); `tests/fixtures/assistant/data_model/ud_supply_expected.json`, `ud_supply_after_grain_expected.json` (mới); `tests/contracts/test_data_model_contract.py` (mới); test ghim (c), (d) của T700; `tests/required_cases.json`.

**Produces**: `ud_supply_tables() -> list[dict]` (danh sách `{"id","name","header","rows"}` với `id` cố định như bảng oracle), `ud_supply_snapshot_hash() -> str`. Test HTTP nạp qua ingest thật nên `tableId` và các id băm khác fixture; các test đó so theo tên bảng/cột, không so id.

Test (đỏ trước vì thiếu schema và fixture):
- `test_01_every_new_schema_is_closed`: mọi object có `additionalProperties: false` và `required` bằng `properties`.
- `test_02_ud_supply_expected_matches_the_schema_and_the_hand_oracle`: 6 bảng, 7 quan hệ, 4 cảnh báo, `counts` đúng bảng oracle; thứ tự đúng contract §1.
- `test_03_after_grain_fixture_changes_only_ton_kho_and_counts`.
- `test_04_fixture_generator_follows_the_written_rules`: `don_hang` có 104 ô `ship_to_loc_id` rỗng; `ton_kho` có 100 mã, 91 mã bắt đầu bằng `P-`; `dia_diem.region` có đúng hai biến thể ở dòng 8 và 15; tổng ô 130.012.

**Dọn**: không có file tạm ngoài `.artifacts/`. Commit `T701: closed data-model schemas, ud-supply fixture and contract tests`.

### T702 — Gom phần nhận dạng ô dùng chung (Làn E; giữ nguyên hành vi)

**Files**: `pbip_assistant/sources/assistant_cells.py` (mới); `assistant_data_profile.py`, `assistant_data_rules.py`, `assistant_cleaning_receipt.py` (chỉ thay định nghĩa trùng bằng import); `tests/unit/test_assistant_cells.py` (mới); `tests/required_cases.json`.

**Produces**: `NUMBER_RE`, `DATE_RE`, `DATETIME_RE`, `DATE_TEXT_RE`, `MAX_TEXT_CHARS = 80`, `cell_kind(value: str) -> str`, `is_code_name(name: str) -> bool`, `example(index: int, value: str | None) -> dict`.

Test:
- `test_01_cell_kind_matches_the_006_contract`: `"12.5"` → `number`; `"2025-02-30"` → `text`; `"2025-01-01 08:15"` → `datetime`; `""` → `empty`.
- `test_02_code_names`: `item_id`, `Event No`, `PostCode` đúng; `note`, `c01` sai.
- `test_03_example_cuts_at_80_characters_and_keeps_none`.
- Chặn hồi quy: `tests.unit.test_assistant_data_profile`, `test_assistant_data_rules`, `test_assistant_cleaning_receipt`, `tests.contracts.test_data_profile_contract` xanh không sửa; `profileHash` của ba fixture `dq-*` bằng baseline T700.

**Dọn**: `rg -n "_NUMBER_RE = |_DATE_RE = |_DATETIME_RE = |def _cell_kind|def _is_code_name|def _example" pbip_assistant/sources` không còn kết quả. Commit `T702: shared cell primitives`.

### T703 — Engine `dataModel`, phần 1: khoá, grain, cột (Làn E)

**Files**: `pbip_assistant/sources/assistant_data_model.py` (mới); `tests/unit/test_assistant_data_model.py` (mới); `tests/required_cases.json`.

**Produces**:
```python
KEY_EVALUATION_BUDGET = 5_000_000
MAX_KEY_COLUMNS = 3
MAX_DATA_MODEL_COLUMNS = 200
def find_grain(table: dict, column_profiles: list[dict], *, key_budget: int = KEY_EVALUATION_BUDGET) -> dict
def check_grain(table: dict, columns: list[str]) -> dict   # {"unique": bool, "duplicates": int, "blanks": int}
def describe_columns(table: dict, table_profile: dict, grain: dict, warnings: list[dict]) -> list[dict]
```
Cột ứng viên lấy từ hồ sơ (`empty == 0` và `distinct > 1`); khoá đơn lấy từ `unique`, không quét lại. Mức ghép dựng cột theo chiều dọc một lần cho mỗi bảng và dừng ở giá trị trùng đầu tiên.

Test (dùng K1–K5 và `ud-supply`):
- `test_01_single_key_comes_from_the_profile`; `test_02_identifier_names_win_then_earliest_column`; `test_03_composite_key_of_two_columns`; `test_04_level_cost_is_precomputed` (K4 với 48 và 47); `test_05_no_key_within_three_and_empty_table` (K5).
- `test_06_ud_supply_grains`: năm bảng `high`, `ton_kho` `unknown`/`budget`.
- `test_07_one_table_over_budget_does_not_change_the_others`: bỏ `ton_kho` khỏi đầu vào, grain của năm bảng còn lại không đổi.
- `test_08_check_grain_counts_duplicates_and_blanks`: `ton_kho` với ba cột khoá → `unique`; với `["ngay","kho_id"]` → `duplicates 5148`.
- `test_09_column_summary_and_flags`: `qty` → `5 – 120`; `order_status` → `1 giá trị` và cờ `constant`; `order_id` cờ `key`.
- `test_10_more_than_200_columns_are_cut` ([plan.md](plan.md) §7 điểm 5).

**Dọn**: không hàm nào không được test gọi tới. Commit `T703: grain and column description engine`.

### T704 — Engine `dataModel`, phần 2: quan hệ, loại bảng, cảnh báo (Làn E)

**Files**: `assistant_data_model.py`, `tests/unit/test_assistant_data_model.py`, `tests/required_cases.json`.

**Produces**:
```python
RELATIONSHIP_EVALUATION_BUDGET = 5_000_000
HIGH_MATCH_RATE = Decimal("0.95"); MIN_MATCH_RATE = Decimal("0.5")
MISSING_LEVEL2_RATE = Decimal("0.2"); OUTLIER_IQR_FACTOR = 10
def measure_pair(from_table: dict, from_column: str, to_table: dict, to_column: str) -> dict
    # {"matched", "total", "matchRate", "targetUnique", "reason": None | "target_not_unique" | "no_overlap"}
def build_data_model(tables: list[dict], data_profile: dict, *, snapshot_hash: str,
                     user_grains: dict[str, list[str]] | None = None,
                     key_budget: int = KEY_EVALUATION_BUDGET,
                     relationship_budget: int = RELATIONSHIP_EVALUATION_BUDGET) -> dict
def data_model_hash(data_model: dict) -> str
```
`build_data_model` ném `ValueError` khi `data_profile["scope"] == "sample"`. Giá trị so khớp sau khi cắt khoảng trắng hai đầu, phân biệt hoa/thường. Tập khoá đích dựng một lần cho mỗi bảng đích và dùng lại cho mọi cột nguồn.

Test:
- `test_11_relationship_rate_and_confidence` (R1: 0.6 `medium`; biến thể 0.4 không có mặt); `test_12_only_the_chosen_key_is_a_target`; `test_13_two_source_columns_with_the_same_normalised_name` ([plan.md](plan.md) §7 điểm 2); `test_14_number_format_mismatch_gives_no_relationship` (R2).
- `test_15_relationship_budget_marks_the_rest_unmeasured`: `relationship_budget` nhỏ → cặp vượt có `status = "unmeasured"`, `matchRate = None`, `confidence = "medium"`; không ném lỗi.
- `test_16_table_kinds` (`ud-supply` và B1); `test_17_user_grain_turns_ton_kho_into_a_snapshot`.
- `test_18_warning_levels_and_fix_kinds`: bốn cảnh báo `ud-supply` đúng thứ tự; F1 cho `to_date`; cột không phải mã trống trên 20% → mức 2, đúng 20% → mức 3.
- `test_19_three_new_codes`: `DQ_CONSTANT_COLUMN` cần `measuredRows ≥ 2`; `DQ_DISCOUNT_OVER_TOTAL` chỉ khi có phát hiện `DQ_RULE_PRODUCT` bốn cột (bảng viết trong test: 20 dòng `qty, price, discount, total`, 19 dòng đúng `total = qty × price − discount`, trong đó 2 dòng có `discount > qty × price` → `count 2`, `total 20`; bảng không có phát hiện quy tắc thì không sinh mã này); `DQ_OUTLIER` tại biên `k = 10`.
- `test_20_ud_supply_matches_the_expected_fixture`: mọi trường trừ `dataModelHash`; `test_21_two_runs_and_shuffled_table_order_give_the_same_hash`; `test_22_output_is_valid_against_the_closed_schema`; `test_23_sample_scope_is_refused`.

**Dọn**: hằng số ngưỡng chỉ khai báo một nơi. Commit `T704: relationships, table kinds and warning levels`.

### T705 — Store và API: `dataModel` trong phản hồi, giữ số đo toàn bộ, sửa grain (Làn E)

**Files**: `pbip_assistant/sources/assistant_session.py`; `pbip_assistant/coordinator/endpoints/assistant_scope.py` (mới), `assistant.py` (thêm mixin và mã lỗi `AF_GRAIN_NOT_UNIQUE` → 409); `pbip_assistant/coordinator/server.py` (một dòng route `/api/assistant/grain`); `tests/integration/test_assistant_data_model_api.py` (mới); test ghim (a) của T700; `tests/required_cases.json`.

Thay đổi trong store: thêm `_data_model`, `_user_grains`; `understand()` dựng `dataModel` ngay sau `dataProfile` và trước `build_understand`; `_keep_pending_profile`/`_resolve_data_profile` được tổng quát thành một cặp giữ cả hai khung nhìn (đổi tên thành `_keep_pending_measurements`/`_resolve_measurements`, không để lại bản cũ); `state()` thêm `dataModel`; `reset`, nạp nguồn mới xoá `dataModel` và `_user_grains`. `grain(table_id, columns) -> dict` chỉ nhận ở stage `understood`/`planning`/`branched`, huỷ kế hoạch đang có.

Test:
- `test_01_understand_and_state_carry_the_data_model`; `test_02_existing_hashes_are_unchanged` (so với baseline T700 trong cùng lần chạy).
- `test_03_key_limit_keeps_the_full_data_model_for_the_sample_reload`: `ud-supply` nạp `compute` → 409 `AF_UNDERSTAND_LIMIT`; nạp `discover` → `modelView.measuredOn == "sample"`, `dataProfile.scope == "full"`, `dataModel` bằng fixture đáp án.
- `test_04_a_changed_source_discards_the_held_measurements`; `test_04b_binding_the_session_again_discards_the_held_measurements` (ghi lại hành vi hiện có của `reset()`; phần task pane tránh gọi lại nằm ở T710).
- `test_05_grain_route_accepts_a_unique_combination` (đáp án sau grain); `test_06_grain_route_rejects_with_counts` (409, `duplicates 5148`, `dataModel` không đổi); `test_07_grain_is_cleared_by_a_new_source`; `test_08_grain_requires_token_and_valid_stage`.
- `test_09_only_sample_measurements_give_a_null_data_model`.

Kiểm chứng: file test mới; `tests.integration.test_assistant_data_profile_api`, `test_assistant_model_view_api`; `py tools/run_checks.py fast --quiet`.
**Dọn**: `rg -n "_keep_pending_profile|_resolve_data_profile" pbip_assistant tests` không còn kết quả. Commit `T705: data model on understand/state, retained measurements and grain route`.

### T706 — Cổng giai đoạn A (Điều phối)

Chạy lại: năm file test của giai đoạn; `py tools/run_checks.py fast --quiet`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py -m tests.live.flow_tester --run-id t706` (kỳ vọng bằng baseline T700). So bảy bộ hash với baseline. Quét tồn đọng: hai lệnh `rg` ở T702, T705. Ghi `acceptance.md`; commit `T706: phase A gate`.

---

## Giai đoạn B — Bước 1 và bước 2 (task pane)

### T710 — Hỏi quyền sau khi quét (Làn U)

**Files**: `pbip_assistant/excel_addin/assistant_entry.js`, `taskpane.html` (khối `assistant-access-prompt` trong phần Nguồn), `taskpane.js` (truyền `grantAccess`, `denyAccess`; lần lùi về mẫu gọi `preparationBusinessHandoff(review, "discover", {rebind: false})`), `taskpane_flow.js` (`preparationBusinessHandoff(review, mode = "compute", {rebind = true} = {})`: chỉ gọi `POST /api/assistant/session` khi `rebind`), `taskpane.css`; `tests/taskpane/taskpane_assistant_entry.js`, `taskpane_assistant_flow.js`; `tests/required_cases.json` nếu thêm ca Python.

Hành vi: sau khi `measure()` thành công, `assistant_entry` giữ nguyên bước `source`, hiện hộp hỏi (contract §7), khoá ba tab bước, `Tiếp tục` và các nút chọn nguồn. `Cho phép` gọi `flowSetValueAccess(true)` rồi sang bước `understand`; `Không cho phép` sang thẳng. Cờ đã hỏi gắn với `snapshotHash`; `dirty()` xoá cờ.

Test (thêm vào script hiện có):
- `access prompt appears after a successful measure and blocks the steps`.
- `allow grants once and opens the understand step`; `deny opens the understand step without any request`.
- `a double click sends one grant request` ([plan.md](plan.md) §7 điểm 4).
- `a new source asks again`; `a failed measure shows no prompt`.
- `the prompt texts are exact`.
- Trong `taskpane_assistant_flow.js`: `the sample fallback re-ingests without binding the session again` (đúng một request `session` cho cả hai lần nạp; lần đầu trả `AF_UNDERSTAND_LIMIT`), và `a normal handoff still binds the session`. Đây là nguyên nhân đo được ở T700 khiến số đo toàn bộ bị mất trên task pane.

**Dọn**: không còn nhánh nào chuyển sang `understand` trước khi có câu trả lời. Commit `T710: value-access prompt after the scan`.

### T711 — Viết lại view bước 2: tóm tắt, thẻ bảng, cột, sửa grain (Làn U)

**Files**: `pbip_assistant/excel_addin/assistant_understand.js` (viết lại), `taskpane.html` (phần `assistant-understand-section`), `taskpane.css`, `taskpane.js` (đối số `mount`), `taskpane_flow.js` (`state.flow.dataModel`; `flowUnderstand` nhận `dataModel`; `flowInvalidateSourceAuthority` xoá; hàm gọi `POST grain`); `tests/taskpane/taskpane_assistant_understand.js` (viết lại), `taskpane_assistant_flow.js`; test ghim (e) của T700.

**Interface**: `mount({document, getState, onContinue, fixGrain, askAdvice, revokeAccess, grantAccess})`; `getState()` trả `{dataModel, dataProfile, valueAccess, qualityAdvice, message}`. Không còn `setAnswer`, `diagram`, `office`.

Id trong phần bước 2 (danh sách đóng): `assistant-understand-title`, `-message`, `-summary`, `-scope`, `-access-state`, `-alerts`, `-cards`, `-status`, `-back`, `-retry`, `-continue`, và bảy id AI hiện có của 006B. Mọi id khác trong [plan.md](plan.md) §2.3 bị gỡ.

Test (dùng `ud_supply_expected.json`):
- Tóm tắt: `summary line counts tables, rows and kinds`; `scope line is exact for full and head`; `alerts line and chips list only level 1 and 2`; `no warning shows the clean sentence with the row count`; `a null data model shows the sample sentence and hides the cards`.
- Thẻ: `card shows name, kind label, size, grain sentence and the highest badge`; `cards with level 1 come first, then unknown grain, then level 2`; `clicking a card toggles aria-expanded`.
- Cột: `column row shows kind, suggested kind, summary and flags`; `clicking a badge shows message and fix`; `level 3 appears only inside the card`; `a chip opens the card and focuses the column`; `the detail view shows the six 006 headers`.
- Grain: `unknown grain shows the sentence and the fix control`; `fix calls fixGrain with the chosen columns`; `a rejected combination shows the exact refusal sentence`.
- AI: `ask without access shows the question again`; `ask with access calls askAdvice once`; `revoke clears the AI content`; `finding advice appears under the matching column warning` (theo `sourceFindingId`).
- Không còn: `no relationship answer button, diagram button, expand button or candidate count exists`; `continue is enabled with level 1 warnings`.
- Chung: `names containing HTML render as text`; `keyboard reaches every card, chip and badge`; `no fixed width above 360px and buttons are at least 32px`.

**Dọn**: `assistant_understand.js` không còn `require`/tham chiếu `assistant_model_diagram`, `displayDialogAsync`, `setAnswer`; `taskpane.html` và `taskpane.css` không còn id/lớp của [plan.md](plan.md) §2.3 dòng 2–3. Commit `T711: card-based understand step`.

### T712 — Gỡ sơ đồ và hộp thoại (Làn U)

**Files** — xoá: `pbip_assistant/excel_addin/assistant_model_diagram.js`, `model_dialog.html`, `model_dialog.js`; `tests/taskpane/taskpane_model_diagram.js`, `taskpane_model_dialog.js`. Sửa: `taskpane.html` (thẻ script), `taskpane.js` (điều kiện `ReqwiseAssistantModelDiagram`), `taskpane.css`, `coordinator/server.py` (bốn route tĩnh: `/model_dialog.html` và ba asset), `tests/taskpane/test_taskpane_js.py` (bỏ hai ca), `tests/taskpane/taskpane_assistant_journey.js` (bỏ phần sơ đồ/hộp thoại), `tests/integration/test_excel_addin_server.py`, test ghim (f), `tests/required_cases.json`.

Ca thay thế (UD41), viết trước khi xoá:
- `tests.integration.test_excel_addin_server…test_removed_diagram_assets_return_404_and_expose_no_token`: bốn đường dẫn cũ (`/model_dialog.html` và ba asset) trả 404, thân phản hồi không chứa token. Thay cho `test_model_dialog_assets_are_served_without_token_and_never_expose_it`.
- Trong `taskpane_assistant_understand.js` (đã có từ T711): `no relationship answer button, diagram button, expand button…` thay cho hai ca `test_model_diagram_layout_and_render`, `test_model_dialog_expand_protocol_and_stale`.
- `tests.contracts.test_taskpane_asset_routes` xanh sau khi gỡ.

**Dọn**: `rg -n "assistant_model_diagram|model_dialog|displayDialogAsync|ReqwiseAssistantModelDiagram|wire-|understand-diagram|model-dialog" pbip_assistant tests/taskpane tests/integration tests/contracts tests/required_cases.json` không còn kết quả. Commit `T712: remove the relationship diagram and the expand dialog`.

### T713 — Flow tester và hành trình cho bước 1–2 (Làn Q)

**Files**: `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js`, `tests/taskpane/taskpane_assistant_journey.js`.

- Gỡ: C4, C5, F1–F8, H4; `runDialog`, quan sát `diagram`, `expandHidden` trong driver.
- Viết lại theo view mới: C2 (tóm tắt và thẻ bảng), I2 (cảnh báo trên cột thay khối chất lượng), J2–J4 (AI trên thanh hành động), C1 (có bước hỏi quyền).
- C3, H3 và phần liên quan của D2, H6, H7 kiểm việc trả lời quan hệ ở bước 2: tạm chuyển thành kiểm "bước 2 không có nút trả lời"; phần trả lời được viết lại ở T727.
- Thêm ca `FT-C8-ud-supply`: `ton_kho` chưa rõ grain, năm bảng kia đo toàn bộ, đi tiếp bằng một thao tác.

Kiểm chứng: `py -m tests.live.flow_tester --run-id t713`: không có FAIL mới so với baseline T700; danh sách ca gỡ và ca thay ghi vào `acceptance.md`.
**Dọn**: `rg -n "dialog|Dialog|diagram|wire" tests/live/flow_tester.py tests/live/flow_tester_driver.js` chỉ còn kết quả không liên quan (hộp thoại chọn thư mục). Commit `T713: flow tester and journey for the new steps 1–2`.

### T714 — Cổng giai đoạn B (Điều phối)

Như T706, thêm: lệnh quét của T711, T712, T713; đối chiếu số ca trong `tests/required_cases.json` với discovery (`py tools/run_checks.py all --list`); bảng "ca gỡ → ca thay thế" trong `acceptance.md`. Live Excel: `Pass`/`Blocked`/`Not run` kèm lý do. Commit `T714: phase B gate`.

---

## Giai đoạn C — Bước 3 (Đề bài)

### T720 — Sửa `AGENTS.md` và owner docs trước khi code (Làn D)

**Files**: `AGENTS.md` (thêm đúng nguyên văn spec §12 ngay sau gạch đầu dòng "Data-quality interpretation…"), `docs/current/EXCEL_MCP_SPEC.md`, `docs/current/ASSISTANT_FLOW_SPEC.md` (mục gửi dữ liệu). Không code. Commit `T720: disclosure rule for problem scoping`.

### T721 — Engine phạm vi bài toán (Làn E)

**Files**: `pbip_assistant/sources/assistant_problem_scope.py` (mới); `tests/unit/test_assistant_problem_scope.py` (mới); `tests/fixtures/assistant/data_model/problem_scope_*_expected.json` (mới, bảy tệp theo bảng oracle); test ghim (c); `tests/required_cases.json`.

**Produces**:
```python
MAX_PATH_HOPS = 3; MAX_SCOPE_USES = 40; MAX_SCOPE_BYTES = 64 * 1024
def scope_payload(prompt: str, data_model: dict) -> dict                     # contract §5; ném InputError REQUEST_LIMIT
def build_problem_scope(prompt: str, response: dict, data_model: dict, answers: dict) -> dict | None
def apply_answer(scope: dict, data_model: dict, key: str, answer: dict, measured: dict | None) -> dict
def confirmed_joins(scope: dict) -> dict        # {"joins": [{"from","to","by"}], "none": [[fromTable, toTable]]}
def required_fixes(scope: dict, data_model: dict) -> list[dict]
def planner_understand(data_model: dict, understand: dict, joins: dict) -> dict   # contract §6, bảng quy đổi
```

Test:
- `test_01_payload_has_structure_only`: gói của `ud-supply` không chứa chuỗi nào là giá trị ô (`SO-00001`, `Miền Bắc`, `Completed`); có đủ tên bảng, cột, kiểu, grain, 7 quan hệ.
- `test_02_payload_over_64_kib_is_refused`.
- `test_03_unknown_tables_and_columns_are_dropped_and_counted`; `test_04_empty_uses_gives_no_scope`.
- `test_05` đến `test_11`: bảy dòng của bảng oracle phạm vi, mỗi dòng một ca.
- `test_12_a_saved_answer_is_reused_for_the_same_key`; `test_13_a_choice_is_bound_to_its_scope_hash`.
- `test_14_manual_answer_is_accepted_or_refused_with_a_reason` (0.98; `no_overlap`; `target_not_unique`).
- `test_15_single_table_scope_has_no_joins` ([plan.md](plan.md) §7 điểm 5).
- `test_16_confirmed_joins_and_required_fixes`: đề bài "khu vực giao hàng" sau câu trả lời tay → một chặng `manual`; `requiredFixes` gồm `drop_blank_key` của `ship_to_loc_id` và `trim_lower` của `region`; không có mục nào cho `order_datetime`.
- `test_17_planner_understand_uses_the_data_model`: 7 quan hệ `N:1`; `status` `auto`/`needs_confirm` theo mức; `roles` theo bảng quy đổi; `assumptions`, `warnings` chép từ `understand`.
- `test_18_output_is_valid_against_the_closed_schema`.

**Dọn**. Commit `T721: problem-scope engine and join lookup`.

### T722 — Adapter Codex và phần dùng chung (Làn E)

**Files**: `pbip_assistant/adapters/codex/execution.py` (thêm `assert_closed_schema(schema: dict) -> None`, `classify_codex_failure(stderr: str, *, schema_detail: str, failed_detail: str) -> tuple[str, str]`), `problem_scope.py` (mới, `CodexProblemScopeRunner`), `quality_advice.py` (dùng hai hàm chung, giữ nguyên điểm vá); `pbip_assistant/schemas/codex_problem_scope_response.schema.json` (mới); `tests/unit/test_codex_problem_scope.py` (mới); `tests/unit/test_codex_quality_advice.py` chỉ sửa nếu nằm trong danh sách ghim (h); `tests/required_cases.json`.

Nếu T700 thấy ba bản phân loại lỗi khác nhau về danh sách dấu hiệu: chỉ adapter mới dùng hàm chung, không đụng `quality_advice.py`, ghi lại trong evidence.

Test: `test_01_schema_preflight_rejects_an_open_schema`; `test_02_prompt_contains_only_the_scope_payload`; `test_03_failure_codes` (auth, rate limit, schema, timeout, khác); `test_04_response_over_the_limits_is_refused` (hơn 40 mục, `metric` hơn 120 ký tự); `test_05_stderr_is_never_returned`. `tests.unit.test_codex_quality_advice` xanh.

**Dọn**: `rg -n "def walk" pbip_assistant/adapters/codex/quality_advice.py pbip_assistant/adapters/codex/problem_scope.py` không còn kết quả. Commit `T722: Codex problem-scope adapter and shared preflight`.

### T723 — Store và route: phạm vi, đo cặp, trả lời (Làn E)

**Files**: `assistant_session.py`; `coordinator/endpoints/assistant_scope.py`, `assistant.py` (mã `AF_RELATIONSHIP_REJECTED` → 409); `coordinator/server.py` (ba dòng route; `problem-scope` vào danh sách route dùng slot `codex`); `tests/integration/test_assistant_problem_scope_api.py` (mới); test ghim (a); `tests/required_cases.json`.

Store: `_problem_scope`, `_join_answers`; `problem_scope(prompt, runner)`, `relationship_measure(...)`, `relationship_answer(key, answer)`; `state()` thêm `problemScope`. Mọi route chỉ nhận ở stage `understood`/`planning`/`branched`; trả lời làm `_planning = None`, `_branch_results = {}`, stage về `understood`. Nguồn mới, `reset`, grain mới: xoá phạm vi và câu trả lời.

Test:
- `test_01_scope_route_sends_structure_only` (runner giả ghi lại gói; giá trị đánh dấu trong ô không xuất hiện); `test_02_scope_requires_a_data_model_and_stage`; `test_03_codex_failure_keeps_the_session_without_a_scope` (lỗi `CODEX_*` trả mã HTTP hiện có; `state.problemScope` vẫn `null`, stage không đổi); `test_03b_empty_uses_returns_200_with_a_null_scope`.
- `test_04_busy_codex_slot_is_reported` (`COORDINATOR_BUSY`).
- `test_05_answer_path_none_and_manual`; `test_06_manual_refusals_carry_the_reason`; `test_07_number_format_mismatch_is_refused_as_no_overlap` ([plan.md](plan.md) §7 điểm 1).
- `test_08_an_answer_cancels_the_current_plan`.
- `test_09_a_new_source_clears_scope_and_answers_and_old_keys_are_refused` ([plan.md](plan.md) §7 điểm 3).
- `test_10_existing_hashes_are_unchanged`.

**Dọn**. Commit `T723: problem-scope, relationship-measure and relationship-answer routes`.

### T724 — Planner theo phạm vi, `requestHash`, `joinUsage`, `fixUsage` (Làn E)

**Files**: `adapters/codex/assistant_plan.py` (`draft_branch_plans(..., scope_context: dict | None = None)`; `_request` dùng `planner_understand` và thêm `confirmedJoins`, `requiredFixes` khi có ngữ cảnh; `requestHash` theo contract §6); `sources/assistant_join_usage.py` (`plan_join_usage_scoped(plan: dict, data_model: dict, joins: dict) -> list[dict]`, dùng lại bốn hàm trợ giúp hiện có); `sources/assistant_fix_usage.py` (mới, `plan_fix_usage(plan: dict, required_fixes: list[dict]) -> list[dict]`); `assistant_session.py` (`plan_draft` truyền ngữ cảnh; `_public_planning` thêm `fixUsage`, chọn `joinUsage` theo phiên); `tests/unit/test_assistant_plan_draft.py`, `test_assistant_join_usage.py` (thêm ca), `test_assistant_fix_usage.py` (mới); test ghim (b), (g); `tests/required_cases.json`.

Luật `fixUsage` (truy cột bằng `_resolved_columns`; tìm chuỗi trong tham số bước theo cách `assistant_plan_usage._strings`):

| `fixKind` | `applied` khi kế hoạch có |
|---|---|
| `to_date` | bước `table.changeTypes` có conversion của đúng `columnId` với `targetType = "date"` |
| `trim_lower` | bước `table.addColumn` mà tham số chứa `columnId` và cả hai hàm `text.trim`, `text.lower` |
| `drop_blank_key` | bước `table.filterRows` mà tham số chứa `columnId`; mục kèm `count` của cảnh báo |

Không truy được cột trong `plan.sources` → `unresolved`; còn lại → `missing`.

Giá trị các trường hiện có của mục `joinUsage` ở phiên có phạm vi (giữ schema đóng `assistant_join_usage`; schema không nhận thì dừng): `tier = "reference"`, `tierReason = null`, `wireState = "safe"`, `questionId = null`, `relationshipId` là id `dr_…` hoặc `null` với chặng chọn tay, `answer = "Xác nhận"` khi người dùng xác nhận hoặc chọn tay, `"Không nối"` khi `none`, `null` khi `by: auto`. Bảng của kế hoạch được tra theo `dataModel.tables[].name`.

Luật `joinUsage` ở phiên có phạm vi: phép nối trùng một chặng trong `confirmedJoins` → `confirmed`; nối hai bảng thuộc danh sách `none` → `rejected`; trùng một quan hệ của `dataModel` nhưng không thuộc `confirmedJoins` → `unconfirmed`; không trùng quan hệ nào → `unmeasured`; không truy được cột → `unresolved`. Không sinh `weak`.

Test:
- `test_request_without_scope_is_byte_identical` và `test_request_hash_without_scope_is_unchanged` (so trực tiếp với hàm trước khi thêm tham số, cùng lần chạy).
- `test_scoped_request_carries_joins_fixes_and_the_data_model_relationships`; `test_scoped_request_hash_changes_with_the_answer`.
- `test_scoped_request_adds_no_cell_value` (so tập chuỗi của hai request).
- `joinUsage`: năm verdict, mỗi verdict một ca; `test_join_through_an_intermediate_table_is_confirmed_hop_by_hop`.
- `fixUsage`: `applied` cho ba loại, `missing`, `unresolved`; `test_plan_hashes_do_not_change_with_fix_usage`; `test_datetime_text_column_never_appears`.
- Hợp lệ schema `assistant_fix_usage`.

**Dọn**. Commit `T724: scoped planner request, join usage and fix usage`.

### T725 — View bước 3 (Làn U)

**Files**: `pbip_assistant/excel_addin/assistant_problem_scope.js` (mới), `taskpane.html` (thẻ script; trong phần Đề bài: `flow-scope-disclosure`, `flow-scope-button`, `flow-scope`), `taskpane_flow.js`, `taskpane.js`, `taskpane.css`, `coordinator/server.py` (một route asset); `tests/taskpane/taskpane_assistant_problem_scope.js` (mới), `tests/taskpane/test_taskpane_js.py` (một ca mới), `taskpane_assistant_flow.js`; test ghim (f); `tests/required_cases.json`.

**Interface**: `mount({document, getState, analyse, answer, measure, onChange})`; `getState()` trả `{problemScope, dataModel, busy, prompt}`. Module chỉ dựng DOM; mọi request đi qua hàm được truyền vào.

Thay đổi `taskpane_flow.js`: `state.flow.problemScope`, `powerBiHandoff`; ba hàm gọi route mới; `updateFlowButtons` khoá `Lập kế hoạch` theo UD32; `renderFlowQuestions` ẩn câu hỏi quan hệ khi có `problemScope`, hiện lại khi không có (UD25); thẻ nhánh thêm khối `fixUsage` với nhãn `Cần xem lại bước sửa định dạng`; nhãn `joinUsage` đổi sang lời của bước 3. Gỡ `flowRelationshipSummary`.

Test (dùng bảy fixture `problem_scope_*_expected.json`):
- `disclosure sentence is exact and visible before the button`; `analyse sends one request on a double click`.
- `info shows the sentence, the evidence line and Sửa`; `a two-hop path names the intermediate table`.
- `ask shows the question with three options and blocks planning until answered`.
- `choose lists every path plus Chọn cột khác and Không cần nối`; `planning is blocked until a path is chosen`.
- `manual lists the columns of both tables and shows the refusal reason`.
- `only warnings of used columns appear, level 1 first, above the plan button`.
- `single-table scope says no join is needed`.
- `a null scope shows the fallback sentence and the legacy relationship questions`.
- `changing an answer after a plan clears the branch cards`.
- `a late response of an older request does not overwrite the newer choice` ([plan.md](plan.md) §7 điểm 4).
- `fix usage block and its attention label`; `join usage labels mention step 3`.
- `names containing HTML render as text`; `keyboard and 360px`.

**Dọn**: `rg -n "flowRelationshipSummary|bước 2\. Hiểu dữ liệu|Sửa ở bước 2" pbip_assistant/excel_addin tests/taskpane` không còn kết quả. Commit `T725: problem-scope view and relationship questions in step 3`.

### T726 — `powerBiHandoff` (Làn E)

**Files**: `pbip_assistant/sources/assistant_powerbi_handoff.py` (mới, `build_powerbi_handoff(snapshot_hash, data_model, scopes, joins, chosen_branch) -> dict | None`), `assistant_session.py` (`state()` thêm `powerBiHandoff`; giữ danh sách phạm vi đã có kế hoạch trong phiên), `tests/unit/test_assistant_powerbi_handoff.py` (mới), `tests/integration/test_assistant_problem_scope_api.py`, `tests/required_cases.json`.

Test: `test_01_no_plan_gives_no_handoff`; `test_02_relationships_are_deduplicated_and_carry_their_origin` (`auto`, `confirmed`, `manual`); `test_03_kpi_fields_use_the_kpi_definition_names` (so với tên trường của `powerbi.planning.KpiDefinition`; `unit` rỗng; `date_role` rỗng khi không có hoặc có hơn một cột ngày); `test_04_confirmed_by_is_set_only_after_a_branch_is_frozen`; `test_05_type_fixes_cover_only_used_columns`; `test_06_handoff_is_absent_from_spec_record_and_codex_requests`; `test_07_schema_valid_and_no_cell_values`.

**Dọn**. Commit `T726: session-scoped Power BI handoff`.

### T727 — Hành trình trọn vẹn và nhóm K của flow tester (Làn Q)

**Files**: `tests/integration/test_assistant_scope_journey.py` (mới), `tests/taskpane/taskpane_assistant_journey.js`, `tests/live/flow_tester.py`, `flow_tester_driver.js`, `tests/required_cases.json`.

- HTTP: `test_01_success_path_to_record` (Nguồn → Hiểu → phạm vi → trả lời → kế hoạch → A/B → chốt → duyệt → ghi → Record; nguồn giữ fingerprint; `powerBiHandoff` đúng oracle); `test_02_changing_an_answer_after_the_plan`; `test_03_source_change_during_step_3`; `test_04_scope_failure_falls_back_to_the_legacy_path_and_still_reaches_record`.
- Task pane: thêm chặng hỏi quyền, thẻ bảng, phạm vi, trả lời, thẻ kế hoạch; cùng ba đường khôi phục.
- Flow tester nhóm K trên `ud-supply`: K1 gói chỉ có cấu trúc; K2–K7 sáu đề bài cho sáu trạng thái; K8 không hỏi lại; K9 đổi câu trả lời huỷ kế hoạch; K10 AI lần 1 lỗi; K11 tới Record với hash kế hoạch ổn định giữa hai lần chạy. Viết lại phần trả lời quan hệ của C3, H3, D2, H6, H7 theo bước 3.

Kiểm chứng: ba bộ test; `py -m tests.live.flow_tester --run-id t727`.
**Dọn**: driver không còn hàm quan sát nào của bước 2 cũ. Commit `T727: scope journeys and flow tester group K`.

### T728 — Cổng giai đoạn C (Điều phối)

Như T714, thêm: UC06, UC07, UC09, UC14, UC15; lệnh quét của T722, T725; xác nhận `AGENTS.md` đã sửa trước commit T721 (`git log --oneline -- AGENTS.md`). Live Codex cho lần gọi thứ nhất: `Pass`/`Not run`. Commit `T728: phase C gate`.

---

## Giai đoạn D — Dọn dẹp và chốt

### T730 — Quét tồn đọng code (Làn E + U; chỉ xoá, không thêm hành vi)

**Files**: mọi file feature đã chạm.

1. Chạy lại toàn bộ lệnh `rg` của T702, T705, T711, T712, T713, T722, T725.
2. Tìm tên không còn nơi gọi trong các file đã chạm: với mỗi `def`/`function`/hằng số được thêm hay sửa trong feature, `rg -n "\b<tên>\b" pbip_assistant tests` phải có ít nhất một nơi dùng ngoài nơi khai báo.
3. CSS: mỗi lớp trong vùng `understand-*`, `flow-scope*` của `taskpane.css` phải xuất hiện trong `taskpane.html` hoặc một file JS.
4. `tests/support/`: hàm dựng `modelView` chỉ phục vụ ca đã gỡ thì gỡ theo.
5. `py tools/run_checks.py fast --quiet` và task-pane gate xanh; số ca không đổi so với T728.

Commit `T730: remove leftovers` (chỉ khi có thay đổi; không có thì ghi "không còn tồn đọng" vào `acceptance.md`).

### T731 — Đồng bộ tài liệu và xoá tài liệu điều phối đã xong (Làn D)

**Files**: `docs/current/CURRENT_STATUS.md`, `ASSISTANT_FLOW_SPEC.md`, `TASKPANE_UI.md`, `ARCHITECTURE.md`, `ASSISTANT_WL2.md`, `README.md`; ghi chú supersession trong `specs/004…/spec.md`, `specs/005…/spec.md`, `specs/006…/spec.md`; các file ở [plan.md](plan.md) §2.4 nhóm (a) (chủ repo đã duyệt xoá cả nhóm ngày 2026-11-24, D16).

1. Owner docs mô tả đúng bước 1–3 mới; mục đã bị thay ghi ngày và trỏ tới feature 007.
2. Với từng dòng của nhóm (a): làm "việc làm kèm" trước (chép bảng quyết định của `HANDOFF.md` vào `spec.md` của 004, 005; sửa liên kết), rồi `git rm` từng file.
3. `rg -n "<tên file đã xoá>" docs specs AGENTS.md README.md` không còn liên kết gãy.
4. `tests.contracts.test_assistant_traceability`, `test_architecture_compatibility` xanh.

Commit `T731: owner documents and finished coordination files`.

### T732 — Rác cục bộ (Điều phối; chủ repo đã duyệt 2026-11-24)

Không commit. Theo [plan.md](plan.md) §2.4 nhóm (b), (c): xoá `nul`; ba mockup cũ; trong `.artifacts/` chỉ xoá log, `flow-test-*`, script debug và bản ghi giao việc của feature đã đóng; hai worktree gỡ bằng `git worktree remove` sau khi chủ repo xác nhận nhánh của chúng không còn cần; giữ `spec-kit-venv`. Ghi danh sách đã xoá vào `acceptance.md`.

### T733 — Hồi quy cuối và nghiệm thu (Điều phối)

1. `py tools/run_checks.py fast`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py -m tests.live.flow_tester --run-id t733`; `py tools/run_checks.py all --list` so với registry.
2. `py tools/run_checks.py runtime` và `py -m unittest discover -s tests -v`: chạy nếu Excel của chủ repo cho phép; không thì `Not run` kèm lý do.
3. Live Excel trên `ud-supply` bằng harness tổng hợp: quét, hỏi quyền, bước 2, bước 3 tới Record; ghi thời gian quét (UC12). Thiếu Excel/Codex: `Blocked`.
4. Bảng UC01–UC15 trong `acceptance.md` với lệnh, output, revision; bảng "ca gỡ → ca thay thế"; danh sách file đã xoá.
5. Cập nhật `docs/current/CURRENT_STATUS.md`. Không đổi version/manifest.

Commit `T733: regression, acceptance matrix and status`.

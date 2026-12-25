# Tasks — feature 006 (hồ sơ chất lượng dữ liệu)

Input: [spec.md](spec.md), [plan.md](plan.md), [contracts/data-profile.md](contracts/data-profile.md). Evidence: [acceptance.md](acceptance.md).
Mỗi task: test đỏ trước, một commit mang ID task (`git add` từng đường dẫn), một dòng evidence. Quy tắc chung của người điều phối: `.artifacts/delegation/COMMON.txt` (không commit).

## Quy ước chung

- Đọc `AGENTS.md` trước. Chỉ sửa file trong mục **Files** của task.
- Không sửa: `pbip_assistant/sources/assistant_keys.py`, `assistant_roles.py`, `assistant_understand.py`, `assistant_model_view.py`; hàm `_questions`; `_HASH_BASIS`; golden `tests/fixtures/assistant/tp-*`, `variants/`, `model_view/`; Domain Pack, Brief/Spec/Record, Typed, Problem Chain, Advanced, backend preparation, bước Nguồn.
- `dataProfile` là dẫn xuất: không vào hash nào hiện có, không vào `_planning`, Spec, Record, không gửi Codex (trước 006B).
- Không file JS/HTML mới, không dependency mới, không đổi manifest/version. File Python mới chỉ ở nơi task ghi.
- Giá trị kỳ vọng lấy từ oracle viết tay trong task hoặc fixture `*_expected.json`; test không import module đang test để tính kỳ vọng.
- Không log tên sheet/cột, giá trị ô. Chuỗi UI đúng nguyên văn contract §4, §5, dùng `textContent`.

## Điều kiện dừng (mọi task)

1. `understandHash`, `snapshotHash`, id câu hỏi hoặc golden hiện có đổi.
2. Một test hiện có fail vì lý do không thuộc task; hoặc test ghim tập khoá đóng của phản hồi `understand`/`state` không nằm trong danh sách T600.
3. Cần sửa file ngoài mục Files, cần file JS/HTML mới, cần đổi contract.
4. Không chắc thao tác có gửi dữ liệu ra ngoài hoặc ghi vào workbook người dùng.
5. Thao tác Git có thể làm mất thay đổi chưa commit.

## Phụ thuộc

```text
006A : T600 ─ T601 ─ T602 ─ T603 ─ T604 ─ T605 ─ T606 ─ T607 ─ T608
006A2: T610 ─ T611 ─ T612 ─ T613 ─ T614
006B : T620 ─ T621 ─ T622 ─ T623 ─ T624 ─ T625 ─ T626
```

## Fixture viết tay dùng chung (oracle)

Bảng đầu vào là danh sách `{"id", "name", "header", "rows"}`; mọi ô là chuỗi. `␠` dưới đây là một dấu cách thật.

**`dq-dirty`** — `snapshotHash` dùng trong test: `"sha256:" + "0"*64`.

Bảng 1: `id = "tbl_aaaaaaaaaaaa"`, `name = "items"`, header `["item_id","item_name","group","price","created"]`, 12 dòng:

| # | item_id | item_name | group | price | created |
|---|---|---|---|---|---|
| 1 | IT-01 | Alpha | Tools | 10.5 | 2025-01-01 |
| 2 | IT-02 | Beta | Tools | 20 | 2025-01-02 |
| 3 | IT-03 | Gamma | tools | 30 | 2025-01-03 |
| 4 | IT-04 | Delta | Tools␠ | 40 | 2025-01-04 |
| 5 | IT-05 | Epsilon | Parts | -5 | 2025-01-05 |
| 6 | IT-06 | Zeta | Parts | 60 | 2025-01-06 |
| 7 | IT-07 | Eta | Parts | abc | 2025-01-07 |
| 8 | IT-08 | Theta | Parts | 80 | 2025-01-08 |
| 9 | IT-09 | Iota | Parts | 90 | 2025-01-09 |
| 10 | IT-02 | Beta2 | Parts | 100 | 2025-01-10 |
| 11 | (rỗng) | (rỗng) | (rỗng) | (rỗng) | (rỗng) |
| 12 | IT-12 | Mu | (rỗng) | 120 | 2025-01-12 |

Bảng 2: `id = "tbl_bbbbbbbbbbbb"`, `name = "events"`, header `["event_no","when","note"]`, 6 dòng:
`E1, 03/01/2025 08:15, ok` · `E2, 04/01/2025 09:00, ok` · `E3, 05/01/2025 10:30, ok` · `E4, 06/01/2025 11:45, ok` · `E4, 06/01/2025 11:45, ok` · `E6, 07/01/2025 12:00, ok`

Kết quả kỳ vọng (`scope = "full"`):

- `counts = {"findings": 8, "high": 1, "medium": 4, "low": 3}`.
- `findings` đúng thứ tự:

| # | code | bảng.cột | count | total | sentence |
|---|---|---|---|---|---|
| 1 | DQ_DUPLICATE_KEY | items.item_id | 2 | 11 | `items.item_id: 2 dòng có mã trùng` |
| 2 | DQ_CASE_WHITESPACE_VARIANT | items.group | 2 | 10 | `items.group: 2 dòng viết khác cách (chữ hoa/thường hoặc khoảng trắng)` |
| 3 | DQ_BLANK_ROW | items | 1 | 12 | `items: 1 dòng trống hoàn toàn` |
| 4 | DQ_MIXED_TYPE | items.price | 1 | 11 | `items.price: 1 ô không cùng kiểu với phần còn lại của cột` |
| 5 | DQ_DUPLICATE_ROW | events | 1 | 6 | `events: 1 dòng trùng hoàn toàn với dòng khác` |
| 6 | DQ_DATE_AS_TEXT | events.when | 6 | 6 | `events.when: 6 ô ngày giờ đang ở dạng chữ` |
| 7 | DQ_MISSING_VALUE | items.group | 1 | 11 | `items.group: 1 ô trống (9.1%)` |
| 8 | DQ_NEGATIVE_NUMBER | items.price | 1 | 10 | `items.price: 1 số âm` |

- `examples`: #1 `[{"row":2,"value":"IT-02"},{"row":10,"value":"IT-02"}]`; #2 `[{"row":3,"value":"tools"},{"row":4,"value":"Tools "}]`; #3 `[{"row":11,"value":""}]`; #4 `[{"row":7,"value":"abc"}]`; #5 `[{"row":5,"value":null}]`; #6 ba dòng đầu (`row` 1, 2, 3 với giá trị ô `when`); #7 `[{"row":12,"value":""}]`; #8 `[{"row":5,"value":"-5"}]`.
- Hồ sơ cột `items`: `item_id` kind `text`, filled 11, empty 1, emptyRate 0.083, distinct 10, unique false; `group` kind `text`, filled 10, empty 2, emptyRate 0.167, distinct 3, `top = [{"value":"Parts","count":6},{"value":"Tools","count":3},{"value":"tools","count":1}]`; `price` kind `number`, filled 11, invalid 1, distinct 11, min `"-5"`, max `"120"`, `top` có 5 mục đều `count = 1` với `value` lần lượt `"-5"`, `"10.5"`, `"100"`, `"120"`, `"20"` (hoà thì tăng dần theo thứ tự chuỗi); `created` kind `date`, filled 11, invalid 0, min `"2025-01-01"`, max `"2025-01-12"`.
- Hồ sơ cột `events`: `event_no` kind `text`, filled 6, distinct 5, unique false (không sinh DQ_DUPLICATE_KEY vì 5/6 < 0.9); `when` kind `text`, distinct 5; `note` kind `text`, distinct 1, `top = [{"value":"ok","count":6}]`.
- Với `cell_budget = 20`: tổng ô 78 > 20, `N = max(1, 20 // 8) = 2`; `scope = "head"`; `measuredRows` = 2 cho cả hai bảng; `counts = {"findings": 1, "high": 0, "medium": 0, "low": 1}`; phát hiện duy nhất là `DQ_DATE_AS_TEXT` của `events.when` với `count = 2`, `total = 2` (hai dòng đầu của `events` đều khớp mẫu ngày giờ dạng chữ; hai dòng đầu của `items` không sinh phát hiện). (Đính chính 2026-11-24: bản trước ghi 0 là sai so với contract §3.)

**`dq-clean`**: một bảng `id = "tbl_cccccccccccc"`, `name = "clean"`, header `["ref","label","amount","day"]`, 5 dòng `R1,One,1,2025-02-01` · `R2,Two,2,2025-02-02` · `R3,Three,3,2025-02-03` · `R4,Four,4,2025-02-04` · `R5,Five,5,2025-02-05`. Kỳ vọng: `counts.findings = 0`, `findings = []`, `scope = "full"`.

---

## T600 — Đối chiếu nền, baseline, test ghim (không viết code sản phẩm)

**Files**: `specs/006-data-quality-profile/*` (chỉ `git add`; chỉ sửa nội dung `acceptance.md`).

1. Ghi HEAD, nhánh, `git status --short`. Tạo nhánh `feature/006-data-quality-profile` từ đỉnh `feature/005-relationship-evidence` bằng `git switch -c`. Commit thư mục `specs/006-data-quality-profile/` (add từng file), message `T600: add feature 006 documents`.
2. Liệt kê mọi test ghim: (a) tập khoá đóng của phản hồi `POST /api/assistant/understand` và `GET/POST …/state`; (b) allowlist `_safe_understand` hoặc tương đương; (c) cây file `tests/fixtures/assistant/` (ví dụ `test_01_exact_file_tree`); (d) danh sách schema trong `pbip_assistant/schemas` hoặc `core.resources`; (e) số phần tử/id trong `assistant-understand-section` của `taskpane.html`. Ghi `file::tên test` và dòng ghim. Đây là danh sách duy nhất được phép sửa ở T601–T604.
3. Xác nhận bằng đọc code: nơi `understand()` dựng `modelView` (`sources/assistant_session.py`), nơi `state()` trả `modelView`, nơi task pane nhận `modelView` vào `state.flow` (`excel_addin/taskpane_flow.js`), nơi bước Hiểu được vẽ (`excel_addin/assistant_understand.js`). Ghi file:dòng.
4. Baseline: `py tools/run_checks.py fast --quiet`, `py -m unittest tests.taskpane.test_taskpane_js -v`. Ghi `understandHash`, `snapshotHash`, id câu hỏi của TP-FIN, TP-SALES, TP-UNKNOWN.
5. Commit `acceptance.md`, message `T600: baseline and pinned tests`.

**Done**: acceptance có nhánh, danh sách test ghim, bốn vị trí code, baseline, hash. Không file sản phẩm nào đổi.

## T601 — Schema đóng, fixture viết tay, test hợp đồng

**Files**: `pbip_assistant/schemas/assistant_data_profile.schema.json` (mới); `pbip_assistant/core/resources.py` (chỉ khi cần đăng ký schema); `tests/fixtures/assistant/data_profile/dq_dirty_input.json`, `dq_dirty_expected.json`, `dq_clean_input.json`, `dq_clean_expected.json` (mới); `tests/contracts/test_data_profile_contract.py` (mới); `tests/required_cases.json` (chỉ thêm ID ca mới); test ghim loại (c)/(d) đã liệt kê ở T600 (chỉ thêm mục mới); `acceptance.md`.

- Schema theo contract §1–§3, `additionalProperties: false` ở mọi object, enum đóng cho `scope`, `kind`, `severity`, `code`.
- Fixture input/expected đúng mục "Fixture viết tay dùng chung". `dq_dirty_expected.json` là `dataProfile` đầy đủ trừ `profileHash` (test T602 so mọi trường trừ `profileHash`).
- Test: expected của hai fixture hợp lệ theo schema (dùng `tests/support/json_schema_oracle.py`); một bản sao thêm khoá lạ, sai enum `code`, thiếu `sentence` đều bị từ chối; `counts` khớp số phần tử `findings` theo `severity`.

**Kiểm chứng**: `py -m unittest tests.contracts.test_data_profile_contract -v`; `py tools/run_checks.py fast --quiet`.

## T602 — Engine `build_data_profile`

**Files**: `pbip_assistant/sources/assistant_data_profile.py` (mới); `tests/unit/test_assistant_data_profile.py` (mới); `tests/required_cases.json`; `acceptance.md`.

- `build_data_profile(tables, *, snapshot_hash, cell_budget=400000, scope_override=None) -> dict`: thuần, không I/O, stdlib. `tables` là `[{"id","name","header","rows"}]`. `scope_override="sample"` buộc `scope = "sample"` (đo trên các dòng được đưa vào).
- `data_profile_hash(profile) -> str`.
- Test (kỳ vọng từ fixture T601 và bảng oracle ở trên, không tính lại bằng module): `dq-dirty` khớp expected ở mọi trường trừ `profileHash`; `dq-clean` 0 phát hiện; chạy hai lần cùng `profileHash`; đổi thứ tự bảng đầu vào không đổi kết quả; `cell_budget=20` cho `scope="head"`, `measuredRows` 2/2, đúng 1 phát hiện như oracle ở trên; bảng 0 dòng không lỗi (mọi cột `kind="empty"`, 0 phát hiện); `scope_override="sample"`; kết quả hợp lệ theo schema.

**Kiểm chứng**: `py -m unittest tests.unit.test_assistant_data_profile -v`; `py tools/run_checks.py fast --quiet`.

## T603 — Store và phản hồi: `dataProfile` đi cùng `modelView`

**Files**: `pbip_assistant/sources/assistant_session.py` (không sửa `_questions`); `pbip_assistant/coordinator/endpoints/assistant.py` (chỉ khi có allowlist phản hồi); `tests/integration/test_assistant_data_profile_api.py` (mới); test ghim loại (a)/(b) của T600 (chỉ thêm khoá `dataProfile`); `tests/required_cases.json`; `acceptance.md`.

- `understand()` thành công: tính `dataProfile` trên các bảng đã bind (id của snapshot), `scope_override="sample"` khi nguồn nạp ở chế độ mẫu; lưu cùng lúc với `modelView` (không có trạng thái nửa vời); phản hồi `understand` và `state` có `dataProfile`. Mất hiệu lực cùng lúc với `modelView`.
- Test: TP-SALES qua HTTP có `dataProfile` hợp lệ schema, `snapshotHash` trùng; `understandHash`/`snapshotHash`/id câu hỏi của TP-FIN, TP-SALES, TP-UNKNOWN bằng baseline T600; nạp nguồn mới làm `state.dataProfile` thành `null`; `planHash`/`planningHash` của một kế hoạch dựng bằng planner giả không đổi so với khi không có `dataProfile` (so hai lần chạy trước/sau trong cùng test bằng cách vá hàm dựng hồ sơ trả hồ sơ khác).

**Kiểm chứng**: `py -m unittest tests.integration.test_assistant_data_profile_api -v`; `py tools/run_checks.py fast --quiet`.

## T604 — UI bước Hiểu: khối "Chất lượng dữ liệu"

**Files**: `pbip_assistant/excel_addin/taskpane.html` (thêm phần tử trong `assistant-understand-section`: `assistant-understand-quality-title`, `assistant-understand-quality-scope`, `assistant-understand-quality-count`, `assistant-understand-quality-list`, `assistant-understand-quality-columns`); `pbip_assistant/excel_addin/assistant_understand.js`; `pbip_assistant/excel_addin/taskpane_flow.js` (chỉ để mang `dataProfile` vào/ra `state.flow` cùng chỗ với `modelView`); `pbip_assistant/excel_addin/taskpane.js` (chỉ `getState` truyền `dataProfile`); `pbip_assistant/excel_addin/taskpane.css`; `tests/taskpane/taskpane_assistant_understand.js`; test ghim loại (e) của T600; `acceptance.md`.

- Vẽ đúng chuỗi contract §5; mỗi phát hiện một dòng `sentence`; bấm một dòng (hoặc Enter/Space) hiện bảng hồ sơ cột của bảng đó với sáu tiêu đề cột và nhãn kiểu tiếng Việt. Không có `dataProfile`: cả khối ẩn. UI không sắp xếp lại, không tính lại số.
- Test với expected của `dq-dirty` và `dq-clean`: số dòng và nội dung từng dòng đúng thứ tự; câu phạm vi cho `full`/`head`/`sample`; câu "Chưa thấy vấn đề nào…" chỉ khi `scope="full"` và 0 phát hiện; bảng hồ sơ cột của `items` có 5 dòng với nhãn kiểu `chữ, chữ, chữ, số, ngày`; thiếu `dataProfile` thì khối ẩn; không dùng `innerHTML`.

**Kiểm chứng**: `node tests/taskpane/taskpane_assistant_understand.js`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py tools/run_checks.py fast --quiet`.

## T605 — Giữ hồ sơ toàn bộ khi tìm khoá vượt giới hạn (DQ06, contract §6)

**Files**: `pbip_assistant/sources/assistant_session.py`; `tests/integration/test_assistant_data_profile_api.py`; `acceptance.md`.

- Test: fixture tổng hợp sinh trong test có một bảng đủ lớn để tìm khoá ném giới hạn (hoặc vá hằng giới hạn trong test bằng `unittest.mock.patch` trên `assistant_keys.MAX_KEY_ROW_EVALUATIONS`, không sửa file đó) và một bảng mang đúng dữ liệu `items` của `dq-dirty`. Lần `understand` ở `compute` trả `AF_UNDERSTAND_LIMIT`; nạp lại ở chế độ mẫu rồi `understand`: `modelView.measuredOn = "sample"`, `dataProfile.scope = "full"`, phát hiện của `items` có đúng `count`/`total` như oracle toàn bộ. Đổi một tiêu đề cột trước khi nạp mẫu: bản giữ bị bỏ, `scope = "sample"`. Nạp `compute` mới: bản giữ bị bỏ.

**Kiểm chứng**: `py -m unittest tests.integration.test_assistant_data_profile_api -v`; `py tools/run_checks.py fast --quiet`.

## T606 — Biên bản đối soát sau làm sạch (engine, DQ09)

**Files**: `pbip_assistant/sources/assistant_cleaning_receipt.py` (mới); `tests/unit/test_assistant_cleaning_receipt.py` (mới); `tests/required_cases.json`; `acceptance.md`.

- `build_cleaning_receipt(before, after, removed) -> dict`: `before`/`after` là `{"header","rows"}` (ô chuỗi); `removed` là `[{"reason": str, "count": int}]`. Trả `{"rowsIn","rowsOut","removed":[…],"removedTotal","balanced","controlTotals":[{"column","before","after","delta"}]}`. `controlTotals` chỉ gồm cột có mặt ở cả hai và mọi ô khác rỗng của cột đó ở cả hai phía là số (regex contract §2); tổng tính bằng `Decimal`, trả chuỗi không ký hiệu mũ. `balanced = (rowsIn == rowsOut + removedTotal)`.
- Oracle: `before` = bảng `items` của `dq-dirty` bỏ cột `price` thay bằng `qty` với 12 giá trị `1..12` (dòng 11 có `qty = "11"` và các cột khác rỗng); `after` = bỏ dòng 10 và 11; `removed = [{"reason":"mã trùng","count":1},{"reason":"dòng trống","count":1}]` → `rowsIn 12`, `rowsOut 10`, `removedTotal 2`, `balanced true`, `controlTotals = [{"column":"qty","before":"78","after":"57","delta":"-21"}]`. Với `removed` thiếu một mục: `balanced false`. Cột có ô không phải số ở một phía không xuất hiện trong `controlTotals`.

**Kiểm chứng**: `py -m unittest tests.unit.test_assistant_cleaning_receipt -v`; `py tools/run_checks.py fast --quiet`.
Ghi chú trạng thái: sau T606 biên bản mới là hàm engine, chưa nối vào thẻ kế hoạch; không được ghi là tính năng người dùng thấy.

## T607 — Hành trình trọn vẹn

**Files**: `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js` (thêm nhóm `I`); `tests/taskpane/taskpane_assistant_journey.js`; `tests/integration/test_assistant_data_profile_journey.py` (mới); `tests/required_cases.json`; `acceptance.md`.

- Nhóm `I` của flow tester: I1 `dataProfile` có mặt và hợp lệ schema sau bước Hiểu (tp-sales, tp-fin); I2 khối Chất lượng dữ liệu hiện đúng số dòng bằng `counts.findings`; I3 đi tiếp Đề bài → Record vẫn đạt (dùng lại đường của ca E1) và `planHash` không phụ thuộc `dataProfile`; I4 đổi nguồn làm khối biến mất; I5 fixture `dq-dirty` nhập qua thư mục CSV tổng hợp cho đúng mã phát hiện của oracle (không so `tableId`).
- Test HTTP: đường thành công tới Record và đường khôi phục (đo lỗi → Đo lại) đều có `dataProfile` nhất quán.

**Kiểm chứng**: `py -m unittest tests.integration.test_assistant_data_profile_journey -v`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py -m tests.live.flow_tester` (nhóm A–I, `fail` không tăng so với baseline T600).

## T608 — Hồi quy, ma trận, trạng thái

**Files**: `specs/006-data-quality-profile/acceptance.md`; `docs/current/CURRENT_STATUS.md`; `docs/current/ASSISTANT_FLOW_SPEC.md`, `docs/current/TASKPANE_UI.md` (mỗi file một đoạn ngắn mô tả khối mới); `tests/required_cases.json` (chỉ để khớp discovery).

Chạy trên commit cuối: `py tools/run_checks.py fast`, `py -m unittest tests.taskpane.test_taskpane_js -v`, `py -m tests.live.flow_tester`. `runtime`/discovery/live Excel: chạy nếu môi trường cho phép, không thì `Not run`/`Blocked` kèm lý do. Điền ma trận DQ01–DQ09, DC01–DC06, DC08.

---

## 006A2 (chi tiết oracle được người điều phối bổ sung vào contract §8 ở T610 trước khi giao)

- **T610** Contract + schema 1.1: `planUsage`, `DQ_RULE_DATE_ORDER`, `DQ_RULE_PRODUCT`; fixture viết tay `dq-rules`.
- **T611** Engine xếp hạng (đã có ở T602) + `planUsage` chiếu lúc trả phản hồi kế hoạch; test so hash kế hoạch không đổi.
- **T612** Engine quy tắc chéo cột (dò 200 dòng đầu, kiểm toàn bộ, ngưỡng 95%, giới hạn lượt đánh giá).
- **T613** UI: nhãn "kế hoạch này dùng cột có phát hiện" trên thẻ kế hoạch; câu của hai mã mới.
- **T614** Hành trình + hồi quy.

## 006B (bắt đầu sau khi 006A2 đạt)

- **T620** Sửa `AGENTS.md` đúng nguyên văn contract §7; ghi quyết định có ngày vào `docs/current/EXCEL_MCP_SPEC.md`, `ASSISTANT_FLOW_SPEC.md`, `TASKPANE_UI.md`, bản thiết kế 2026-11-21 (mục Q02/Q03 bị thay); bổ sung contract §8 phần gói gửi và schema phản hồi.
- **T621** Quyền đọc giá trị theo phiên trong store (mặc định không; thu hồi; phiên mới không thừa hưởng); test fixture có giá trị đánh dấu chứng minh không gửi khi chưa cấp quyền.
- **T622** Engine chọn dòng và dựng gói (thuần): 30 dòng đầu + dòng ví dụ của phát hiện, ≤ 100 dòng/bảng, ≤ 200 cột, ô cắt 256, tổng ≤ 512 KiB, giảm đều khi vượt.
- **T623** Adapter Codex + schema phản hồi đóng + kiểm tham chiếu `findingId`/tên cột; lỗi/timeout/sai schema → chỉ còn nội dung local.
- **T624** UI: hỏi quyền, số dòng đã gửi, nhãn `AI · chưa kiểm chứng`, nút thu hồi.
- **T625** Hành trình (cấp quyền, từ chối, thu hồi giữa chừng, Codex lỗi).
- **T626** Hồi quy; live Codex opt-in (`PQPC_LIVE_CODEX=1`) nếu có; cập nhật trạng thái.

## Definition of Done

006A xong khi T600–T608 đạt và DC01–DC06 có evidence. Toàn feature xong khi thêm T610–T626 và DC07. Không tuyên bố hoàn tất khi còn `Not run`/`Blocked`; live Excel luôn được ghi riêng.

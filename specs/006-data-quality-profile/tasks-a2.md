# Tasks 006A2 — quy tắc chéo cột và `planUsage` (thay phần phác thảo T610–T614 trong tasks.md)

Áp dụng nguyên "Quy ước chung" và "Điều kiện dừng" của [tasks.md](tasks.md). Contract: [contracts/data-profile-a2.md](contracts/data-profile-a2.md) (bổ sung cho `data-profile.md`; khi hai file khác nhau về `schemaVersion`, danh mục mã và trường `columns`/`rules` thì file a2 thắng).

Phụ thuộc: `T610 ─ T611 ─ T612 ─ T613 ─ T614`.

## Oracle viết tay `dq-rules`

Một bảng: `id = "tbl_dddddddddddd"`, `name = "orders"`, header `["order_no","qty","price","discount","total","ordered","shipped"]`, 20 dòng. Với `i = 1..20`:

- `order_no = "O" + i`
- `qty = (i mod 5) + 1`; `price = (i mod 7) + 2`; `discount = i mod 3`
- `total = qty × price − discount`, riêng `i = 13` thì `total = qty × price − discount + 100` (tức `131`)
- `ordered = 2025-03-{i hai chữ số}`; `shipped = ordered + (i mod 3) ngày`, riêng `i = 17` thì `shipped = ordered − 2 ngày` (tức `2025-03-15`)

Năm dòng đầu `(qty, price, discount, total)`: `(2,3,1,5)`, `(3,4,2,10)`, `(4,5,0,20)`, `(5,6,1,29)`, `(1,7,2,5)`. Dòng 13: `(4,8,1,131)`, `ordered 2025-03-13`, `shipped 2025-03-14`. Dòng 17: `(3,5,2,13)`, `ordered 2025-03-17`, `shipped 2025-03-15`.

Kết quả kỳ vọng (`scope = "full"`, `schemaVersion = "1.1"`): `counts = {"findings": 2, "high": 0, "medium": 2, "low": 0}`; `rules = {"truncated": false}`; `findings` đúng thứ tự:

| # | code | column | columns | count | total | sentence | examples |
|---|---|---|---|---|---|---|---|
| 1 | `DQ_RULE_DATE_ORDER` | `ordered ≤ shipped` | `["ordered","shipped"]` | 1 | 20 | `orders: 1 dòng có ordered sau shipped` | `[{"row":17,"value":"2025-03-17"}]` |
| 2 | `DQ_RULE_PRODUCT` | `total = qty × price − discount` | `["total","qty","price","discount"]` | 1 | 20 | `orders: 1 dòng có total khác qty × price − discount` | `[{"row":13,"value":"131"}]` |

Không có phát hiện nào khác cho bảng này (đặc biệt: KHÔNG có `discount = qty × price − total`, vì cùng bộ bốn cột đã được báo).

Với `dq-dirty` và `dq-clean`: không sinh phát hiện quy tắc; expected chỉ thêm `schemaVersion "1.1"`, `rules {"truncated": false}`, và `columns` cho từng phát hiện (`[]` cho phát hiện mức bảng, `[column]` cho phát hiện một cột).

Oracle `planUsage` (T612): với danh sách phát hiện của `dq-rules` và một kế hoạch mà tập cột nguồn được dùng là `{"qty","total"}` của bảng `orders`: `planUsage.findings` gồm đúng phát hiện #2 (vì `columns` của nó giao với tập dùng), `counts = {"used": 1}`. Tập dùng `{"order_no"}`: `findings = []`, `counts = {"used": 0}`. Kế hoạch không dùng bảng `orders`: `[]`. Với `dq-dirty` và tập dùng `{"group"}` của `items`: đúng ba phát hiện theo thứ tự `DQ_CASE_WHITESPACE_VARIANT`, `DQ_BLANK_ROW`, `DQ_MISSING_VALUE` (phát hiện mức bảng được tính khi bảng đó có ít nhất một cột được dùng), `counts = {"used": 3}`.

---

## T610 — Contract 1.1, schema, fixture

**Files**: `specs/006-data-quality-profile/tasks-a2.md`, `specs/006-data-quality-profile/contracts/data-profile-a2.md` (chỉ `git add`, hai file đang untracked); `pbip_assistant/schemas/assistant_data_profile.schema.json`; `pbip_assistant/schemas/assistant_plan_usage.schema.json` (mới); `pbip_assistant/core/resources.py` (chỉ khi cần đăng ký); `tests/fixtures/assistant/data_profile/dq_dirty_expected.json`, `dq_clean_expected.json` (chỉ thêm `schemaVersion` mới, `rules`, `columns`); `dq_rules_input.json`, `dq_rules_expected.json`, `plan_usage_valid.json` (mới); `tests/contracts/test_data_profile_contract.py`; test ghim cây file fixture/danh sách schema (chỉ thêm mục); `tests/required_cases.json`; `acceptance.md`.

- Schema 1.1 theo contract a2 §1–§3: `schemaVersion` const `"1.1"`; enum `code` thêm hai mã; `Finding.columns` bắt buộc (mảng chuỗi); `rules` bắt buộc `{truncated: boolean}`; mọi object đóng.
- Schema `planUsage` theo contract a2 §4.
- Test: ba expected hợp lệ schema 1.1; bản 1.0 cũ (thiếu `columns`/`rules`) bị từ chối; `plan_usage_valid.json` hợp lệ; thêm khoá lạ bị từ chối.
- Sau task này các test engine/API/UI của 006A sẽ đỏ vì engine còn trả 1.0: được phép, T611 làm xanh. Ghi rõ danh sách test đỏ và lý do trong progress và acceptance. Không sửa các test đó ở T610.

**Kiểm chứng**: `py -m unittest tests.contracts.test_data_profile_contract -v`.

## T611 — Engine quy tắc chéo cột và trường `columns`

**Files**: `pbip_assistant/sources/assistant_data_rules.py` (mới); `pbip_assistant/sources/assistant_data_profile.py`; `tests/unit/test_assistant_data_rules.py` (mới); `tests/unit/test_assistant_data_profile.py`; `tests/integration/test_assistant_data_profile_api.py` và `tests/taskpane/taskpane_assistant_understand.js` (chỉ để theo `schemaVersion "1.1"` và trường mới nếu chúng ghim); `tests/required_cases.json`; `acceptance.md`.

- `find_rule_findings(table, columns_profile, *, budget) -> (findings, truncated)` theo contract a2 §2; `build_data_profile` gọi nó cho từng bảng, gộp, sắp xếp theo thứ tự hiện có, trả `schemaVersion "1.1"`, `rules`, `columns`.
- Test (kỳ vọng từ fixture T610 và oracle ở trên): `dq-rules` khớp expected mọi trường trừ `profileHash`; `dq-dirty`, `dq-clean` khớp expected 1.1; bảng 4 dòng đủ dữ liệu (ít hơn 5) không sinh quy tắc; cột ngày bằng nhau ở ≥ 95% dòng không sinh `DQ_RULE_DATE_ORDER`; quy tắc đúng 100% (không vi phạm) không sinh phát hiện; `budget = 10` cho `rules.truncated = true` và không lỗi; chạy hai lần cùng `profileHash`.

**Kiểm chứng**: `py -m unittest tests.unit.test_assistant_data_rules tests.unit.test_assistant_data_profile tests.contracts.test_data_profile_contract tests.integration.test_assistant_data_profile_api -v`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py tools/run_checks.py fast --quiet` phải `failed=0 errors=0`.

## T612 — `planUsage` trên thẻ kế hoạch (DQ11)

**Files**: `pbip_assistant/sources/assistant_plan_usage.py` (mới); `pbip_assistant/sources/assistant_session.py` (chỉ nơi chiếu thẻ nhánh công khai, cùng chỗ `joinUsage` của feature 005 được gắn; không sửa `_questions`); `tests/unit/test_assistant_plan_usage.py` (mới); `tests/integration/test_assistant_data_profile_api.py`; test ghim tập khoá đóng của thẻ nhánh (chỉ thêm khoá `planUsage`); `tests/required_cases.json`; `acceptance.md`.

- Đọc `pbip_assistant/sources/assistant_join_usage.py` và cách nó được gắn: `planUsage` làm đúng cùng khuôn (tính lúc chiếu phản hồi; không lưu vào `_planning`, Spec, Record; không gửi Codex; không ảnh hưởng `planHash`/`planningHash`).
- Cột nguồn "được dùng": `columnId` của cột trong `plan.sources` xuất hiện ở tham số của ít nhất một bước của kế hoạch (duyệt đệ quy mọi giá trị chuỗi trong tham số các bước; so khớp đúng `columnId`). Không truy được `columnId` thì cột đó coi là không dùng; không đoán theo tên.
- `build_plan_usage(plan, data_profile) -> dict` theo contract a2 §4; không có `dataProfile` thì thẻ nhánh có `planUsage: null`.
- Test: oracle `planUsage` ở trên (dựng kế hoạch tối thiểu bằng helper/fixture mà test `joinUsage` đang dùng); `planHash`/`planningHash` bằng nhau trước và sau khi có `planUsage`; `planUsage` không xuất hiện trong Spec/Record.

**Kiểm chứng**: `py -m unittest tests.unit.test_assistant_plan_usage tests.integration.test_assistant_data_profile_api -v`; `py tools/run_checks.py fast --quiet`.

## T613 — UI: câu của hai mã mới và dòng `planUsage` trên thẻ kế hoạch

**Files**: `pbip_assistant/excel_addin/taskpane_flow.js` (nơi vẽ thẻ nhánh, cạnh phần `joinUsage`); `pbip_assistant/excel_addin/taskpane.css`; `tests/taskpane/taskpane_assistant_flow.js`; `tests/taskpane/taskpane_assistant_understand.js`; `acceptance.md`.

- Bước Hiểu: không cần đổi code nếu `sentence` đã do server dựng; thêm test vẽ expected của `dq-rules` (2 dòng đúng nguyên văn).
- Thẻ kế hoạch: khi `planUsage.counts.used > 0` hiện đúng một dòng `Kế hoạch này dùng {n} cột/bảng có phát hiện chất lượng dữ liệu` và bên dưới liệt kê `sentence` của từng phát hiện theo thứ tự server trả; `used = 0` hoặc `planUsage` là `null`: không hiện gì. Chỉ là thông tin: không khoá nút, không thêm ô xác nhận.
- Test theo `plan_usage_valid.json` và các trường hợp `null`, `used = 0`; không dùng `innerHTML`.

**Kiểm chứng**: `node tests/taskpane/taskpane_assistant_flow.js`; `node tests/taskpane/taskpane_assistant_understand.js`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py tools/run_checks.py fast --quiet`.

## T614 — Hành trình và hồi quy 006A2

**Files**: `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js` (thêm ca `I6`: thẻ kế hoạch có `planUsage` nhất quán với `dataProfile`; `I7`: fixture `dq-rules` nhập qua thư mục CSV tổng hợp cho đúng hai mã quy tắc); `tests/integration/test_assistant_data_profile_journey.py`; `tests/required_cases.json`; `specs/006-data-quality-profile/acceptance.md`; `docs/current/CURRENT_STATUS.md`.

Chạy trên commit cuối: `py tools/run_checks.py fast --quiet`, `py -m unittest tests.taskpane.test_taskpane_js -v`, `py -m tests.live.flow_tester`. Điền ma trận DQ10–DQ12. `runtime`/discovery/live Excel: `Not run`/`Blocked` kèm lý do.

# Tasks 006B — AI diễn giải phát hiện (thay phần phác thảo T620–T626 trong tasks.md)

Áp dụng "Quy ước chung" và "Điều kiện dừng" của [tasks.md](tasks.md), với hai ngoại lệ có chủ đích của 006B: được thêm đúng hai route và một mã lỗi nêu ở [contracts/data-profile-b.md](contracts/data-profile-b.md) §2; được gọi Codex qua adapter mới theo đúng contract. Căn cứ: quyết định D4–D6, D9 của [spec.md](spec.md).

Phụ thuộc: `T620 ─ T621 ─ T622 ─ T623 ─ T624 ─ T625`.

## Oracle viết tay cho gói gửi (T622)

Bảng `big`: `id = "tbl_eeeeeeeeeeee"`, header `["k_id","v"]`, 150 dòng; dòng `i` (1..150) là `["K" + i, "x"]`, riêng dòng 140 là `["K1","x"]`, riêng dòng 150 có `v` là chuỗi 300 ký tự `"y"`.

- `dataProfile` của bảng này có `DQ_DUPLICATE_KEY` trên `k_id` (`count 2`, `examples` dòng 1 và 140) và `DQ_DUPLICATE_ROW` (`count 1`, ví dụ dòng 140).
- Gói gửi mặc định: `sentRows = 31`; các `row` xuất ra là `1..30` rồi `140`; `truncatedByBudget = false`; không có dòng 150.
- Với `max_rows_per_table = 30`: `sentRows = 30`, các dòng `1..30`.
- Với `head_rows = 2`, `max_rows_per_table = 100`: các dòng `1, 2, 140`.
- Thêm một phát hiện giả có ví dụ ở dòng 150 (hoặc gọi hàm chọn dòng trực tiếp với danh sách ví dụ `[150]`): ô `v` của dòng 150 trong gói có đúng 256 ký tự.
- Với `max_bytes` nhỏ (ví dụ 2000): kết quả có `truncatedByBudget = true`, kích thước ≤ `max_bytes`, dòng 140 bị bỏ trước các dòng đầu. Với `max_bytes = 50`: ném `InputError` mã `REQUEST_LIMIT`.
- Với `dq-dirty`: `items` gửi 12 dòng, `events` gửi 6 dòng; ô `group` của dòng 4 vẫn là `"Tools "` (có dấu cách cuối).
- Chuỗi JSON của gói không chứa: `"tbl_"`, `"sha256:"`, `":\\"`, `"/"` + tên thư mục nào, `"token"`.

---

## T620 — Hợp đồng và tài liệu (không code sản phẩm)

**Files**: `AGENTS.md` (chỉ thêm đúng một gạch đầu dòng theo contract b §6); `docs/current/EXCEL_MCP_SPEC.md`, `docs/current/ASSISTANT_FLOW_SPEC.md`, `docs/current/TASKPANE_UI.md` (mỗi file một đoạn ngắn có ngày 2026-11-24 ghi quyết định D4–D6, D9 và trỏ tới contract b); `docs/superpowers/specs/2026-11-21-understand-and-suggest-design.md` (chỉ thêm một dòng ghi chú có ngày dưới mục 5.4: mức "Giá trị" ở Q02/Q03 được thay bằng contract b của feature 006); `specs/006-data-quality-profile/tasks-b.md`, `contracts/data-profile-b.md` (chỉ `git add`); `pbip_assistant/schemas/assistant_quality_payload.schema.json`, `pbip_assistant/schemas/codex_quality_advice_response.schema.json` (mới, đóng, theo contract b §3–§4); `pbip_assistant/core/resources.py` (chỉ khi cần); `tests/fixtures/assistant/data_profile/quality_payload_valid.json`, `quality_advice_response_valid.json` (mới, viết tay); `tests/contracts/test_data_profile_contract.py`; test ghim cây fixture/danh sách schema (chỉ thêm mục); `tests/required_cases.json`; `acceptance.md`.

- Test: hai fixture hợp lệ schema; thêm khoá lạ, quá độ dài, quá 20 mục bị từ chối; `AGENTS.md` chứa đúng nguyên văn đoạn contract `data-profile.md` §7 (so chuỗi) và năm schema alias phẳng hiện có không đổi byte (các test parity hiện có vẫn xanh).

**Kiểm chứng**: `py -m unittest tests.contracts.test_data_profile_contract -v`; `py tools/run_checks.py fast --quiet`.

## T621 — Quyền đọc giá trị trong store và route

**Files**: `pbip_assistant/sources/assistant_session.py` (không sửa `_questions`); `pbip_assistant/coordinator/endpoints/assistant.py`; `pbip_assistant/coordinator/server.py` (chỉ để đăng ký hai route mới vào các bảng route/slot hiện có, cùng cách các route `/api/assistant/*` khác được đăng ký; không đổi guard, CSP, xác thực); test ghim danh sách route (chỉ thêm hai route); `pbip_assistant/errors.py` (chỉ khi cần đăng ký mã `AF_VALUE_ACCESS_REQUIRED`); `tests/integration/test_assistant_value_access_api.py` (mới); test ghim tập khoá đóng của `state` (chỉ thêm `valueAccess`, `qualityAdvice`); `tests/required_cases.json`; `acceptance.md`.

- Theo contract b §1–§2. Route `quality-advice` ở task này trả `409 AF_VALUE_ACCESS_REQUIRED` khi chưa có quyền và, khi đã có quyền, gọi một hàm adapter được tiêm (mặc định ném lỗi "chưa cấu hình"); T623 nối adapter thật.
- Test: mặc định `"none"`; cấp quyền trước khi có `dataProfile` → `409 AF_STAGE_INVALID`; cấp rồi nạp nguồn mới → `"none"`; thu hồi xoá `qualityAdvice`; phiên mới không thừa hưởng; khi `"none"`, gọi `quality-advice` trả `409` và adapter giả ghi nhận 0 lời gọi (fixture có giá trị đánh dấu `MARK-7F3A` trong ô để chứng minh không có gì rời store).

**Kiểm chứng**: `py -m unittest tests.integration.test_assistant_value_access_api -v`; `py tools/run_checks.py fast --quiet`.

## T622 — Engine dựng gói gửi (thuần)

**Files**: `pbip_assistant/sources/assistant_quality_payload.py` (mới); `tests/unit/test_assistant_quality_payload.py` (mới); `tests/required_cases.json`; `acceptance.md`.

- `build_quality_payload(tables, data_profile, *, max_rows_per_table=100, head_rows=30, max_cell_chars=256, max_columns=200, max_bytes=524288) -> dict` theo contract b §3; `tables` là `[{"id","name","header","rows"}]` (cùng dạng đầu vào của `build_data_profile`); ghép bảng theo `tableId`.
- Test: toàn bộ oracle ở trên; kết quả hợp lệ schema `assistant_quality_payload`; cùng đầu vào cho cùng chuỗi JSON.

**Kiểm chứng**: `py -m unittest tests.unit.test_assistant_quality_payload -v`; `py tools/run_checks.py fast --quiet`.

## T623 — Adapter Codex và kiểm phản hồi

**Files**: `pbip_assistant/adapters/codex/quality_advice.py` (mới; làm theo đúng khuôn của adapter lập kế hoạch Trợ lý hiện có trong `pbip_assistant/adapters/codex/`: cách gọi runner, schema structured output, preflight schema, ánh xạ lỗi, không log prompt/stderr); `pbip_assistant/sources/assistant_session.py`; `pbip_assistant/coordinator/endpoints/assistant.py` và nơi lắp ráp coordinator tiêm adapter (cùng chỗ adapter lập kế hoạch được tiêm, kể cả `pbip_assistant/coordinator/server.py`/`runtime.py` nếu đó là nơi tiêm); `tests/unit/test_codex_quality_advice.py` (mới); `tests/integration/test_assistant_value_access_api.py`; `tests/required_cases.json`; `acceptance.md`.

- Prompt gửi Codex gồm: một đoạn hướng dẫn cố định bằng tiếng Việt (vai trò: giải thích phát hiện chất lượng dữ liệu cho người dùng nghiệp vụ; chỉ tham chiếu `findingId` có trong gói; không bịa số liệu; không đề nghị tự sửa dữ liệu) và JSON gói gửi của T622. Không gì khác.
- Sau schema: loại mục theo contract b §4, đếm `dropped`; dựng `qualityAdvice` kèm `sent`.
- Test với Codex giả (dùng các fake đang có trong `tests/support/`): phản hồi hợp lệ → `qualityAdvice` đúng; mục có `findingId` lạ bị loại và `dropped = 1`; trùng `findingId` giữ mục đầu; sai schema → mã lỗi như route Codex khác và `qualityAdvice` vẫn `null`; timeout/unavailable/rate limit ánh xạ đúng mã HTTP; prompt mà Codex giả nhận được không chứa đường dẫn, `tbl_`, token, và chứa `MARK-7F3A` chỉ khi dòng đó thuộc các dòng được chọn; slot Codex bận trả `429`; `planHash`/`planningHash`/Spec/Record không đổi khi có `qualityAdvice`.

**Kiểm chứng**: `py -m unittest tests.unit.test_codex_quality_advice tests.integration.test_assistant_value_access_api -v`; `py tools/run_checks.py fast --quiet`.

## T624 — UI

**Files**: `pbip_assistant/excel_addin/taskpane.html` (thêm trong khối Chất lượng dữ liệu: `assistant-quality-access-question`, `assistant-quality-access-disclosure`, `assistant-quality-grant`, `assistant-quality-revoke`, `assistant-quality-ask`, `assistant-quality-sent`, `assistant-quality-advice`); `pbip_assistant/excel_addin/assistant_understand.js`; `pbip_assistant/excel_addin/taskpane_flow.js`; `pbip_assistant/excel_addin/taskpane.js`; `pbip_assistant/excel_addin/taskpane.css`; `tests/taskpane/taskpane_assistant_understand.js`; `tests/taskpane/taskpane_assistant_flow.js`; test ghim phần tử của `assistant-understand-section`; `acceptance.md`.

- Chuỗi đúng contract b §5. Chưa có quyền: hiện câu hỏi, thông báo gửi gì, nút cấp quyền; không có nút gọi AI. Có quyền: hiện nút gọi AI và nút thu hồi. Có `qualityAdvice`: hiện dòng "Đã gửi…", nhãn `AI · chưa kiểm chứng`, `summary`, và dưới mỗi phát hiện tương ứng là `explanation`, `suggestion`, `question`. Lỗi: câu "Chưa có giải thích từ AI." và không chặn `Tiếp tục: Đề bài`. Không có `dataProfile` hoặc 0 phát hiện: ẩn toàn bộ phần AI. `textContent`, bàn phím, 360px.
- Test: từng trạng thái trên; bấm cấp quyền gọi đúng một request `value-access` với `{"granted": true}`; bấm đúp nút gọi AI chỉ tạo một request; thu hồi xoá nội dung AI khỏi DOM.

**Kiểm chứng**: `node tests/taskpane/taskpane_assistant_understand.js`; `node tests/taskpane/taskpane_assistant_flow.js`; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py tools/run_checks.py fast --quiet`.

## T625 — Hành trình, hồi quy, trạng thái

**Files**: `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js` (nhóm `J`: J1 chưa cấp quyền thì không có request `quality-advice` nào tới Codex giả; J2 cấp quyền → nhờ AI → nội dung hiện đúng nhãn; J3 thu hồi giữa chừng; J4 Codex lỗi không chặn sang Đề bài; J5 đi tiếp tới Record và hash kế hoạch không phụ thuộc lời khuyên AI); `tests/integration/test_assistant_data_profile_journey.py`; `tests/required_cases.json`; `specs/006-data-quality-profile/acceptance.md`; `docs/current/CURRENT_STATUS.md`.

Chạy trên commit cuối: `py tools/run_checks.py fast --quiet`, `py -m unittest tests.taskpane.test_taskpane_js -v`, `py -m tests.live.flow_tester`. Điền ma trận DQ13–DQ17, DC07, DC08. Live Codex (`PQPC_LIVE_CODEX=1`): KHÔNG chạy, ghi `Not run — cần chủ repo bật opt-in`. `runtime`/discovery/live Excel: `Not run`/`Blocked` kèm lý do.

# Plan — feature 005 (quan hệ có căn cứ khoá và xác nhận theo mục đích)

Input: [spec.md](spec.md), [contracts/relationship-evidence.md](contracts/relationship-evidence.md). Task: [tasks.md](tasks.md).

## 0. Giả định về nền (T500 phải xác nhận lại)

| # | Giả định | Nơi đã đọc ngày 2026-11-23 |
|---|---|---|
| A1 | Nhánh `feature/004-understand-data-step` tại `4a36b1e`; working tree chỉ có `tools/excel_addin/manifest.xml` sửa và các mục untracked | `git status --short` |
| A2 | `understand.relationships` là toàn bộ `key_report["relationships"]`, có cả overlap 0 và hai chiều | `sources/assistant_keys.py`, `sources/assistant_understand.py` |
| A3 | `build_model_view` chép quan hệ theo đúng thứ tự, tính `wireState`, `counts` | `sources/assistant_model_view.py` dòng 221–254 |
| A4 | `fanOutRisk = "high"` kéo theo cột đích không duy nhất | `assistant_keys._relationships` dòng 238–245 |
| A5 | Thẻ nhánh công khai được dựng ở bốn chỗ trong `sources/assistant_session.py` (quanh dòng 270, 457, 523, 584) | grep `maxFanOut` |
| A6 | Bước nối là `operation.type = "table.mergeTables"`, tham số `keyPairs[].{leftColumnId, rightColumnId}`, `joinKind` | `powerquery/typed/validation.py` dòng 452–473 |
| A7 | `columnId` cột nguồn sinh từ `{sourceId, ordinal, name}`; đổi tên/đổi kiểu giữ `columnId`; cột mới (tính thêm, gộp, bung) có `columnId` sinh từ `stepId` | `validation.py` dòng 52, 85–88, 333–337, 354–356 |
| A8 | `plan.sources[]` có `sheetName` bằng tên bảng của snapshot và `columns[].{columnId, name}` | `adapters/codex/assistant_plan.py` dòng 57–72, 311 |
| A9 | Câu trả lời dùng để lập kế hoạch nằm ở `planning["draftInputs"]["answers"]` | `assistant_plan.py` dòng 327 |
| A10 | `tests/live/flow_tester.py` chạy coordinator thật + script task-pane thật với DOM/Office giả, nhóm A–G, có ca `E1` "Đề bài → Record" | `tests/live/flow_tester.py` |

Giả định nào sai → điều kiện dừng §1 của tasks.

## 1. Kiến trúc thay đổi

```text
understand (không đổi) ──► build_model_view ──► modelView 1.1 (tier, căn cứ, counts)
                                                     │
plan (không đổi) ──► plan_join_usage(plan, modelView, questions, answers) ──► branches[].joinUsage
                                                     │
task pane: assistant_understand.js (nhóm, căn cứ, nhãn) ─ assistant_model_diagram.js (includeCandidates)
           model_dialog.js (nhóm, công tắc) ─ taskpane_flow.js (ẩn câu hỏi quan hệ, khối joinUsage)
```

- Mọi dữ liệu mới là dẫn xuất, tính ở server, UI chỉ trình bày. UI không tự phân loại `tier`, không tự tính `verdict`.
- Không file JS/HTML mới → không đổi thứ tự nạp script hay bảng asset.
- Một module Python mới: `pbip_assistant/sources/assistant_join_usage.py` (thuần). Một schema mới: `pbip_assistant/schemas/assistant_join_usage.schema.json`.

## 2. Thứ tự và lý do

1. Contract/schema trước (T501) để engine và UI cùng bám một hình dạng.
2. Engine `tier` (T502) trước `joinUsage` (T503) vì `joinUsage` chép `tier`.
3. UI bước Hiểu (T504) rồi sơ đồ/hộp thoại (T505) — chung `taskpane.css`, cùng một agent.
4. UI Đề bài/kế hoạch (T506) sau T503.
5. Hành trình trọn vẹn (T507) chỉ viết sau khi mọi lát đã xanh; hồi quy toàn bộ (T508); live (T509).

## 3. Rủi ro và cách chặn

| Rủi ro | Chặn |
|---|---|
| Vô tình đổi `understand`/câu hỏi → vỡ golden WL2–WL7 | Không sửa bốn module engine WL2 và `_questions`; RC01 so trước/sau trong test |
| `counts.needsConfirm` đổi nghĩa làm vỡ test 004 | T502 liệt kê từng test bị ảnh hưởng, sửa giá trị kỳ vọng bằng oracle viết tay, ghi vào acceptance |
| Thêm `joinUsage` làm vỡ test ghim tập khoá thẻ nhánh | T500 liệt kê; T503 cập nhật đúng các test đó, không nới assert khác |
| `joinUsage` lọt vào Spec/Record/hash | Tính lúc chiếu phản hồi, không lưu vào `_planning`; test RC05 |
| Fixture `rel-evidence` không sinh đủ loại quan hệ | T500 chạy thử và chỉnh fixture, không chỉnh engine |
| Hộp thoại nhận `modelView` 1.0 cũ từ task pane chưa nạp lại | Hộp thoại kiểm `schemaVersion`, chuyển trạng thái hết hiệu lực |
| "Test xanh nhưng luồng vỡ" (đã xảy ra ở T404 của 004) | T507–T509 bắt buộc; Definition of Done yêu cầu flow tester toàn bộ `fail=0` |

## 4. Bảng ánh xạ trách nhiệm → file (đường dẫn tại ngày viết)

| Trách nhiệm | File |
|---|---|
| Schema `modelView` 1.1 | `pbip_assistant/schemas/assistant_model_view.schema.json` |
| Schema `joinUsage` | `pbip_assistant/schemas/assistant_join_usage.schema.json` (mới) |
| Luật `tier`, `counts` | `pbip_assistant/sources/assistant_model_view.py` |
| `plan_join_usage` | `pbip_assistant/sources/assistant_join_usage.py` (mới) |
| Chiếu `joinUsage` vào thẻ nhánh | `pbip_assistant/sources/assistant_session.py` |
| UI bước Hiểu | `pbip_assistant/excel_addin/assistant_understand.js`, `taskpane.html`, `taskpane.css` |
| Sơ đồ | `pbip_assistant/excel_addin/assistant_model_diagram.js` |
| Hộp thoại | `pbip_assistant/excel_addin/model_dialog.js`, `model_dialog.html` |
| Đề bài và thẻ kế hoạch | `pbip_assistant/excel_addin/taskpane_flow.js` |
| Oracle và fixture tổng hợp | `tests/support/model_view_oracle.py`, `tests/support/relationship_fixtures.py` (mới) |
| Fixture `modelView` viết tay | `tests/fixtures/assistant/model_view/*.json` |
| Unit/contract/integration | `tests/unit/test_assistant_model_view.py`, `tests/unit/test_assistant_join_usage.py` (mới), `tests/contracts/test_assistant_model_view_contract.py`, `tests/integration/test_assistant_model_view_api.py`, `tests/integration/test_assistant_relationship_journey.py` (mới) |
| Test task pane | `tests/taskpane/taskpane_assistant_understand.js`, `taskpane_model_diagram.js`, `taskpane_model_dialog.js`, `taskpane_assistant_flow.js`, `taskpane_assistant_journey.js` |
| Flow tester | `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js` |
| Đăng ký case | `tests/required_cases.json`, `tests/taskpane/test_taskpane_js.py` |
| Owner docs | `docs/current/ASSISTANT_WL2.md`, `TASKPANE_UI.md`, `ASSISTANT_FLOW_SPEC.md`, `CURRENT_STATUS.md`; ghi chú supersession trong `specs/004-understand-data-step/contracts/model-view.md` |

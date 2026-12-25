# Bàn giao 010 · PG-T01 → PG-T09

**Cập nhật** 2026-12-06 · **Người nhận** DeepSeek · **Người kiểm** Devin · **Nghiệp vụ** [spec.md](spec.md) · **Kế hoạch** [plan.md](plan.md) · **Bằng chứng** [acceptance.md](acceptance.md)

Khi tài liệu này và spec khác nhau, **spec thắng**. Chỗ chưa rõ: dừng, ghi câu hỏi vào §12, không tự chọn.

## 0. Trước khi viết code

1. Đọc `AGENTS.md`; `spec.md` và `plan.md` của 010; `specs/009-tier1-date-number-accuracy/spec.md` và `HANDOFF.md`; `specs/008-ai-quality-resolution/spec.md`; `specs/007-understand-data-redesign/spec.md` (UD24–UD33) và `contracts/data-model.md` (§4–§6, §9); `specs/005-relationship-evidence/spec.md` (R03, R14).
2. **Điều kiện bắt đầu:** dòng "Đợt 2" trong bảng "Kiểm soát" của `specs/009-tier1-date-number-accuracy/acceptance.md` ghi **Chấp nhận**. Chưa có thì dừng. `git status --short` không còn file đã theo dõi nào bị sửa.
3. Tạo nhánh `feature/010-plan-gate-decisions` từ đầu nhánh `feature/009a-tier1-date-number`.
4. Ranh giới không được vượt:
   - Không sửa `pbip_assistant/powerquery/**`. Không sửa `_questions` trong `assistant_session.py` và không sửa `assistant_model_view.py`: `modelViewHash` phải giữ nguyên.
   - Không đổi `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`, `dataModelHash`. Không thêm trường vào `dataProfile` hay `dataModel`.
   - Không có lần gọi Codex mới. Không thêm route nào vào `CODEX_JOB_PATHS`.
   - Không nới chốt chặn nào của 008 và 009A. Không tự Save, không xóa hàng, không ghi ngoài cột của cảnh báo.
   - Sổ quyết định, ghi chú, lựa chọn bảng/cột: chỉ trong bộ nhớ phiên. Không ghi đĩa, Custom XML hay log. Ghi chú không được có mặt trong bất kỳ yêu cầu gửi Codex nào.
   - Không nới hai khóa mới để ca kiểm cũ chạy được. Hành trình cũ lập kế hoạch không có phạm vi phải được thêm bước phạm vi.
   - Không dùng dữ liệu thật hay thư mục `meridian_fmcg/`. Không thêm thư viện ngoài. Không đổi phiên bản.
   - Không dùng `git add .`; chỉ add file của task. Không push, không rebase.
5. Mỗi task: ca đỏ → xác nhận đỏ đúng lý do → sửa nhỏ nhất → xanh → hành trình bị ảnh hưởng (thành công + phục hồi) → thêm ca Python mới vào `tests/required_cases.json` → một commit `PG-Txx: <việc>` → một dòng nhật ký trong `acceptance.md`.

## 1. Code hiện tại và chỗ phải đổi

| # | Hiện tại | Phải đổi |
| --- | --- | --- |
| 1 | `assistant_session.py::plan_draft` chỉ kiểm giai đoạn và `understand`. `taskpane_flow.js::updateFlowButtons` coi `scopeReady` là đúng khi `problemScope` là `null` | PG-FR02, PG-FR08 |
| 2 | `assistant_problem_scope.py::scope_payload` gửi `column["kind"]` | PG-FR05 |
| 3 | `assistant_problem_scope.js::render`: không có phạm vi thì chỉ hiện câu `FALLBACK`; `taskpane_flow.js::renderFlowQuestions` hiện lại câu hỏi `relationship` khi không có phạm vi | PG-FR06, PG-FR07, PG-FR08 |
| 4 | `assistant_session.py::_required_fixes` đưa mọi `drop_blank_key` của phạm vi vào kế hoạch | PG-FR11 |
| 5 | Cảnh báo mức 1 trong phạm vi chỉ được hiển thị (`warningItems`) | PG-FR01, khung câu hỏi |
| 6 | Cột ngày `conflict`/`unknown` và cột số `unknown`/`conflict` không có đường sửa | PG-FR09, PG-FR10 |

## 2. PG-T01 · Fixture `F010`

Dựng từ `tests/support/tier1_date_number_fixture.py` (không sửa file đó; tạo `tests/support/plan_gate_fixture.py` nhập lại và mở rộng):

- Bảng `sales`: đủ 9 cột của `F009A`, thêm cột thứ mười `rep_id`: dòng 1–190 lặp `R01`, `R02`, `R03`, `R04`, `R05`; dòng 191–200 trống.
- Bảng `reps`, 5 dòng: `rep_id` (`R01`…`R05`), `rep_name` (`Rep 1`…`Rep 5`).

Kỳ vọng độc lập (hằng số trong ca kiểm, không tính bằng code sản phẩm):

| Điều | Giá trị |
| --- | --- |
| Tổng `revenue` sau khi đổi sang số, 200 dòng | 26199.50 |
| Tổng `revenue`, 190 dòng có `rep_id` | 19000 |
| Tổng `revenue`, 10 dòng thiếu `rep_id` | 7199.50 |
| `ship_date` quy về ngày trước | 200 ô ghi, mọi ô là 2024-01-25, hiển thị `dd/mm/yyyy` |
| `due_date` quy về tháng trước | 10 ô ghi, mọi ô là 2024-03-05, hiển thị `mm/dd/yyyy` |
| `qty_amb` dấu phẩy ngăn nghìn | 200 ô ghi, tổng 250000 |
| `qty_amb` dấu phẩy là thập phân | 200 ô ghi, tổng 250 |
| Lỗi mức 1 của `sales` | `order_date`, `ship_date`, `due_date`, `paid_date`, `revenue`, `amount_vn`, `qty_amb`, `rep_id` |

Cũng trong task này: tìm mọi ca trong `tests/` gọi `plan-draft` (hoặc `plan_draft`) trên phiên có `dataModel` mà không có phạm vi, và liệt kê vào bảng "Hành trình hiện có phải thêm bước phạm vi" của `acceptance.md`. Chưa sửa gì ở bước này.

## 3. PG-T02 · Sổ quyết định

**Module thuần `assistant_decision_ledger.py`** (không I/O, không AI, không sửa đầu vào).

**Mục cần quyết** là một trong hai loại:

- Cảnh báo mức 1 của `dataModel.warnings` có `id` nằm trong `problemScope.warnings`.
- Cảnh báo phạm vi `problemScope.extraWarnings` có mã `DW_SNAPSHOT_SUM`.

**Khóa và chữ ký:**

```python
def decision_key(item: dict) -> str:        # "dk_" + canonical_hash([code, tableId, column or ""])[7:19]
def decision_signature(item: dict, finding: dict | None) -> str:
    # canonical_hash([code, tableId, column, count, total, dateEvidence, numberEvidence])
    # count/total/dateEvidence lấy từ cảnh báo; numberEvidence lấy từ phát hiện nguồn
    # (dataProfile.findings theo sourceFindingId). Cảnh báo phạm vi: count = total = None.
```

**Danh mục lựa chọn (đóng).** `kind` suy từ mã và bằng chứng:

| `kind` | Điều kiện | `choices` lưu vào sổ | Hành động ghi (không lưu vào sổ) |
| --- | --- | --- | --- |
| `date_proven` | `DQ_DATE_AS_TEXT` hoặc `DQ_MIXED_TYPE` có `dateEvidence`, có ít nhất một cách viết ngoài ISO và mọi `order` là `DMY`/`MDY` | `keep`, `other` | Sửa ngay (008/009A) |
| `date_unproven` | Như trên nhưng có `order` là `conflict` hoặc `unknown` | `keep`, `other` | Quy về ngày trước / tháng trước (PG-T07) |
| `number_proven` | `DQ_NUMBER_AS_TEXT`, `style` là `A`/`B` | `keep`, `other` | Đổi sang số (009A) |
| `number_unproven` | `DQ_NUMBER_AS_TEXT`, `style` là `unknown`/`conflict` | `keep`, `other` | Dấu phẩy ngăn nghìn / là thập phân (PG-T07) |
| `mixed_other` | `DQ_MIXED_TYPE` không thuộc các dòng trên | `keep`, `other` | — |
| `duplicate` | `DQ_DUPLICATE_KEY`, `DQ_DUPLICATE_ROW` mức 1 | `keep`, `other` | Xử lý dòng trùng (008) |
| `missing_key` | `DQ_MISSING_VALUE` mức 1 | `drop_rows`, `keep_rows`, `other` | — |
| `snapshot` | `DW_SNAPSHOT_SUM` | `snapshot_yes`, `snapshot_no`, `other` | — |

Bảng có `measuredOn.mode` khác `full`: `writable` là `false` (không hiện hành động ghi), `choices` không đổi (PG-D09).

```python
def scope_decisions(scope: dict, data_model: dict, data_profile: dict, ledger: dict) -> list[dict]:
    """→ [{key, signature, kind, code, tableId, tableName, column, count, total,
           choices, writable, choice | None}] theo thứ tự: mức, tableId, column, code."""
def missing_decisions(items: list[dict]) -> list[dict]      # các mục có choice là None
```

**Phiên (`assistant_session.py`):**

- `self._decisions: dict[str, dict]` = `{key: {"signature", "choice", "note"}}`. Khởi tạo và xóa trong `reset()`; xóa trong `ingest()` khi nạp nguồn mới (cùng chỗ đặt `_value_access = "none"`).
- Sau mỗi lần `understand()` thành công và sau mỗi lần đo lại: bỏ mục có chữ ký không còn khớp với cảnh báo hiện tại hoặc cảnh báo không còn. Mục còn khớp được giữ (PG-D08).
- `decision(key, choice, note)`: giai đoạn `understood`/`planning`/`branched`, phải có `problemScope` và `dataModel`; `key` phải thuộc `scope_decisions` hiện tại; `choice` thuộc `choices` của mục, hoặc `None` để xóa; `note` chỉ nhận khi `choice == "other"`, là chuỗi, cắt khoảng trắng, tối đa 300 ký tự, ngược lại phải là `None`. Lưu xong: hủy kế hoạch (`_planning = None`, `_branch_results = {}`, `_delta = None`, giai đoạn `understood`) nếu giá trị thay đổi. Trả `state()`.
- `state()` thêm `"decisions"`: kết quả `scope_decisions` (rỗng khi chưa có phạm vi), mỗi mục kèm `note`. Ghi chú chỉ xuất hiện ở đây.
- Mã lỗi: `INVALID_REQUEST` (sai hình dạng, sai lựa chọn), `AF_STAGE_INVALID`.

**Route** `POST /api/assistant/decision`, body đúng bằng `{"key", "choice", "note"}`, xử lý trong `coordinator/endpoints/assistant_scope.py`, đăng ký trong `POST_ENDPOINTS` của `coordinator/server.py` theo đúng cách của `relationship-answer` (không phải job Codex, không phải job Excel). Cập nhật ca `tests.contracts.test_coordinator_dispatch` và `tests.integration.test_assistant_flow_api...test_all_routes_registered_with_central_authorization_and_slots`.

**Ca kiểm tối thiểu:** từng dòng của bảng danh mục trên `F010`; đề bài dùng `revenue`, `region` → đúng một mục (`revenue`, `number_proven`); khóa lạ, lựa chọn lạ, ghi chú 301 ký tự, ghi chú kèm lựa chọn khác `other` → `INVALID_REQUEST`; PG-AC11 (đo lại không đổi: giữ; đổi số ô: bỏ; phiên mới và nguồn mới: xóa hết); ghi chú không có trong `draftInputs`, không có trong payload gửi runner giả của `plan_draft`.

## 4. PG-T03 · Khóa trước khi lập kế hoạch và sửa bỏ dòng

Trong `plan_draft`, sau kiểm giai đoạn và trước khi gọi `draft_branch_plans`, **chỉ khi `self._data_model is not None`**:

1. `self._problem_scope is None` → `InputError("AF_SCOPE_REQUIRED", "problemScope", "Phân tích đề bài hoặc tự chọn bảng và cột trước khi lập kế hoạch.")` (thuộc PG-T06; đặt chỗ ở đây).
2. Có mục thiếu quyết định → `InputError("AF_DECISION_REQUIRED", "decisions", "Còn {n} lỗi cần quyết trước khi lập kế hoạch.")`. Danh sách mục thiếu lấy từ `state()["decisions"]`; không đưa vào thông báo lỗi.

Hai mã mới trả HTTP 409 (thêm vào `_ASSISTANT_STATUS` cùng nhóm với `AF_STAGE_INVALID`; kiểm bảng hiện có trước khi thêm).

`_required_fixes()`: bỏ mục `drop_blank_key` trừ khi sổ có `choice == "drop_rows"` cho đúng cảnh báo đó. `to_date` và `trim_lower` không đổi. `draftInputs.requiredFixes` phản ánh kết quả đã lọc.

**Ca kiểm tối thiểu:** PG-AC01, PG-AC02, PG-AC05 với bộ chạy kế hoạch giả của `tests/support`: `keep_rows` → kế hoạch giả không lọc, kết quả 200 dòng, tổng 26199.50; `drop_rows` → `requiredFixes` có `drop_blank_key`, kế hoạch giả lọc, 190 dòng, tổng 19000; chưa chọn → 409 `AF_DECISION_REQUIRED`. Đổi quyết định khi giai đoạn là `planning` → giai đoạn về `understood`, `branches` rỗng.

## 5. PG-T04 · Cột để nguyên không được đổi kiểu

Module thuần `assistant_decision_binding.py`:

```python
def kept_column_violations(plan: dict, kept: set[tuple[str, str]]) -> list[dict]:
    """→ [{"table", "column"}] cho mỗi cột nguồn thuộc `kept` bị đổi kiểu trong plan."""
```

- `kept` = `(tableName, column)` của mọi mục sổ có `choice` thuộc `keep`/`other` và `kind` thuộc `date_proven`, `date_unproven`, `number_proven`, `number_unproven`, `mixed_other`.
- Duyệt bước `table.changeTypes`; đưa `columnId` về cột nguồn bằng `assistant_join_usage._resolved_columns` như `assistant_date_binding`. Vi phạm khi `targetType` khác `text` và khác `any`.
- Gọi trong `plan_draft` cho cả hai nhánh, ngay sau phép kiểm của 009A. Có vi phạm: `InputError("AF_PLAN_INVALID", "keptColumn", "Kế hoạch đổi kiểu {bảng}.{cột} trong khi cột này đang được để nguyên.")`; không lưu kế hoạch.
- Thẻ nhánh công khai thêm `keptColumns`: danh sách `{table, column}` thuộc `kept` mà kế hoạch có tham chiếu (dẫn xuất, không lưu, không vào hash; cùng cách với `fixUsage`).

**Ca kiểm tối thiểu:** PG-AC06; kế hoạch chỉ đọc cột để nguyên như chữ: được nhận và `keptColumns` có cột đó; vi phạm ở nhánh B cũng chặn.

## 6. PG-T05 · Kiểu dự kiến trong gói gửi AI

`scope_payload`: mỗi cột thành `{"name", "kind", "pendingFix"}`.

- `kind` = `suggestedKind` nếu khác `null`; ngược lại, nếu cột có cảnh báo `DQ_NUMBER_AS_TEXT` thì `"number"`; ngược lại `kind` hiện tại.
- `pendingFix` = `true` khi cột có ít nhất một cảnh báo mức 1, ngược lại `false`.
- Không thêm khóa nào khác. Giới hạn 64 KiB và danh mục cho phép của gói không đổi. Cập nhật hợp đồng 007 §5 và ca kiểm danh mục cho phép.

**Ca kiểm tối thiểu:** PG-AC09; `revenue` (kiểu số, có ô dạng chữ) → `number`, `true`; `amount_vn` (kiểu chữ) → `number`, `true`; không khóa lạ; không giá trị ô.

## 7. PG-T06 · Phạm vi do người dùng chọn và lý do thất bại

**Phiên:** `problem_scope_manual(prompt, uses)`:

- Điều kiện giai đoạn và `dataModel` như `problem_scope`. `prompt` không rỗng. `uses` là danh sách 1–40 mục `{"table", "column"}`; ít hơn 1 hoặc nhiều hơn 40 → `REQUEST_LIMIT`; mục sai hình dạng → `INVALID_REQUEST`; bảng hoặc cột không tồn tại → `INVALID_REQUEST` (khác với phản hồi của AI: lựa chọn của người dùng không bị lọc im lặng).
- Dựng bằng `build_problem_scope(prompt, {"metric": prompt.strip()[:120], "uses": uses}, self._data_model, self._join_answers)`. Không gọi runner nào.
- Lưu phạm vi, hủy kế hoạch như `problem_scope`. Trả `state()`.

`problemScope` thêm đúng một trường `origin`: `"ai"` hoặc `"manual"`. `scopeHash` giữ nguyên công thức (không gồm `origin`). Cập nhật `assistant_problem_scope.schema.json`, hợp đồng 007 §5 và các fixture phạm vi bị ghim (chỉ thêm trường).

**Route** `POST /api/assistant/problem-scope/manual`, body đúng bằng `{"prompt", "uses"}`, đăng ký như `relationship-answer`; **không** thêm vào `CODEX_JOB_PATHS`.

**Lý do thất bại (PG-FR06).** Server không đổi cách báo lỗi của lần gọi AI. Giao diện suy ra lý do:

| Kết quả của `POST /api/assistant/problem-scope` | Lý do | Câu hiển thị |
| --- | --- | --- |
| Lỗi `CODEX_UNAVAILABLE` | `codex_unavailable` | `Chưa dùng được AI trên máy này.` |
| Lỗi `CODEX_TIMEOUT` | `timeout` | `AI không trả lời kịp.` |
| Lỗi `CODEX_*` khác | `codex_failed` | `AI gặp lỗi hoặc đang bận.` |
| Lỗi `CODEX_RESPONSE_INVALID`, hoặc `INVALID_REQUEST` ở `metric`/`uses` | `invalid_response` | `AI trả lời không đúng khuôn.` |
| HTTP 200 nhưng `problemScope` là `null` | `no_match` | `AI không chỉ ra được bảng và cột nào có trong dữ liệu.` |
| Lỗi `REQUEST_LIMIT` | `too_large` | `Cấu trúc dữ liệu quá lớn để gửi.` |

Sau câu lý do luôn có: nút **Thử lại** (gọi lại đúng lần phân tích) và khối **Tự chọn bảng và cột**.

**Ca kiểm tối thiểu:** PG-AC08 (0 lần gọi runner; ba cột; một câu hỏi nối `sales` → `reps` có tên bảng và tên cột; chỉ `rep_id` và `revenue` cần quyết; 41 cột và 0 cột bị từ chối; cột không tồn tại bị từ chối); `plan_draft` không có phạm vi trên phiên có `dataModel` → 409 `AF_SCOPE_REQUIRED`; phiên chỉ có số đo mẫu (`dataModel` là `null`) vẫn lập kế hoạch được như cũ.

## 8. PG-T07 · Hai action ghi theo lựa chọn của người dùng

Cả hai đi qua `quality_repair_start` với cùng các phép kiểm của `normalize-number` (009A): phiên workbook, `profileHash`, cảnh báo còn hiệu lực, bảng đo toàn bộ, `_validate_target`. **Không** kiểm `valueAccess`, **không** gọi runner. `begin`/`complete`/`recover`/`status` dùng nguyên `QualityRepairAttempt`.

| | `normalize-date-assumed` | `normalize-number-assumed` |
| --- | --- | --- |
| Khóa body thêm | `order` ∈ `DMY`, `MDY` | `style` ∈ `A`, `B` |
| Mã cảnh báo | `DQ_DATE_AS_TEXT`; `DQ_MIXED_TYPE` trên cột ngày | `DQ_NUMBER_AS_TEXT` |
| Chỉ nhận khi | Bằng chứng tính lại từ `before["values"]` có ít nhất một cách viết với `order` là `conflict` hoặc `unknown`; ngược lại `needs_verification`, `reasonCode: "order_already_proven"` | `style` tính lại là `unknown` hoặc `conflict`; ngược lại `needs_verification`, `reasonCode: "style_already_proven"` |
| Cách đọc từng ô chữ | ISO: theo ISO. Ngược lại tách `(dấu, đầu, giữa)`: đầu > 12 và giữa ≤ 12 → ngày trước; đầu ≤ 12 và giữa > 12 → tháng trước; cả hai ≤ 12 → theo `order` đã chứng minh của **dấu phân cách đó** nếu là `DMY`/`MDY`, ngược lại theo `order` người dùng chọn; còn lại → không đọc được | Ô `proofA` chỉ đổi khi `style` là `A`; ô `proofB` chỉ đổi khi `style` là `B`; ô `ambiguous` và `neutral` đổi theo `style`; ô khác → không đọc được |
| Giới hạn | Cùng `_in_date_system` và bỏ phần giờ như `auto` | Cùng `number_from_text` |
| Định dạng hiển thị | `dd/mm/yyyy` khi `DMY`, `mm/dd/yyyy` khi `MDY` | `General` |
| Ô không đọc được | Vào `unresolvedRows`, giữ nguyên | Vào `unresolvedRows`, giữ nguyên |

Excel: hai action đi cùng nhánh ghi theo ô đã dùng cho `normalize`/`normalize-number` trong `applyQualityRepair`. Không thêm đường ghi mới.

**Sửa `AGENTS.md`.** Trong mục "Product boundaries", tìm câu của 009A bắt đầu bằng `Feature 009A adds two deterministic in-place corrections`. Chèn **ngay sau** câu đó đúng một câu sau, không sửa chữ nào khác:

> Feature 010 lets the user state the day/month order or the thousands/decimal separator for one column whose measured evidence is conflicting or unknown; the same deterministic in-place correction then applies the stated rule under the same guards, with no Codex call and no value-access grant.

Chép nguyên văn vào hợp đồng 007 dưới mục "Nguyên văn sửa AGENTS.md cho 010".

**Ca kiểm tối thiểu** (unit, HTTP, mô phỏng Office.js): PG-AC03, PG-AC04; `order_date` (đã chứng minh) với `normalize-date-assumed` → `order_already_proven`, 0 ghi; cột `/` chứng minh `DMY` cùng cột `-` chưa rõ, người dùng chọn `MDY` → ô `/` mơ hồ vẫn đọc ngày trước, ô `-` mơ hồ đọc tháng trước; cột `conflict` kiểu số (`1,250.50` cùng `1.250,50`) chọn `A` → ô `proofB` vào `unresolvedRows`; 0 lần gọi Codex; chạy được khi `valueAccess` là `none`; ba ca phục hồi của NQ-AC09 cho từng action.

## 9. PG-T08 · Giao diện

**Bước Đề bài (`assistant_problem_scope.js`, `taskpane_flow.js`):**

| Chỗ | Hành vi và chữ hiển thị |
| --- | --- |
| Khung câu hỏi | Mỗi mục của `state.decisions` là một khung: dòng thông điệp của cảnh báo; nếu `valueAccess` là `granted` và `qualityAdvice.items` có mục cùng `sourceFindingId` thì thêm dòng `AI · chưa kiểm chứng: {suggestion hoặc explanation}`; các nút chọn một theo `choices`; không nút nào chọn sẵn |
| Nhãn lựa chọn | `keep`: `Để nguyên` · `other`: `Khác` kèm ô ghi chú (tối đa 300 ký tự) · `drop_rows`: `Bỏ các dòng này khỏi phép tính` · `keep_rows`: `Giữ lại` · `snapshot_yes`: `Đúng, không cộng dồn qua các ngày` · `snapshot_no`: `Không, là sự kiện` |
| Nút ghi | Khi `writable` là `true` và `kind` có hành động ghi: nút `Mở cảnh báo để sửa` chuyển sang bước Hiểu dữ liệu và mở đúng thẻ bảng, đúng cảnh báo |
| Dòng khóa | Còn mục thiếu: `Còn {n} lỗi cần quyết trước khi lập kế hoạch.`; nút lập kế hoạch khóa |
| Không có phạm vi | Câu lý do theo §7, nút `Thử lại`, khối `Tự chọn bảng và cột`: danh sách bảng (ô tích), dưới mỗi bảng đã tích là danh sách cột (ô tích), dòng đếm `Đã chọn {n}/40 cột`, nút `Dùng lựa chọn này` (khóa khi 0 hoặc hơn 40). Nút lập kế hoạch khóa với dòng `Cần xác định bảng và cột của bài toán trước.` |
| Câu hỏi cũ | `renderFlowQuestions` không bao giờ hiện câu hỏi `topic === "relationship"`. Năm loại còn lại không đổi |
| Tên hiển thị | Không chuỗi nào bắt đầu bằng `tbl_` xuất hiện ở bước Đề bài; luôn dùng tên bảng |

`updateFlowButtons`: khi `flow.dataModel` khác `null`, `scopeReady` đòi hỏi có `problemScope`, mọi câu hỏi nối ở trạng thái `info`, và không mục nào của `decisions` thiếu lựa chọn. Khi `flow.dataModel` là `null`: giữ điều kiện cũ. `flowAccept` nhận thêm `decisions`.

**Bước Hiểu dữ liệu (`assistant_understand.js`):** tại cảnh báo có `kind` là `date_unproven` hoặc `number_unproven` và bảng đo toàn bộ:

| Loại | Điều khiển | Nút |
| --- | --- | --- |
| Ngày chưa rõ/mâu thuẫn | Hai lựa chọn `Ngày trước (25/01/2024)` và `Tháng trước (01/25/2024)`, mỗi lựa chọn kèm số ô sẽ đọc theo nó | `Quy về mẫu này` |
| Số chưa rõ/mâu thuẫn | Hai lựa chọn `Dấu phẩy ngăn nghìn (1,250 = 1250)` và `Dấu phẩy là thập phân (1,250 = 1,25)` | `Đổi sang số` |

Hai nút không hỏi quyền đọc mẫu, không hiện nhãn AI. Biên nhận dùng nguyên khuôn 008.

**Ca kiểm:** `tests/taskpane/taskpane_assistant_problem_scope.js`, `taskpane_assistant_journey.js`, `taskpane_assistant_understand.js` cho từng dòng của hai bảng; PG-AC07 cho đủ sáu lý do; PG-AC10; PG-AC12. Cả 12 script task-pane vẫn nằm trong cổng.

## 10. PG-T09 · Hợp đồng, tài liệu, cổng

- Hợp đồng 007: §5 (gói gửi, `origin`), §6 (`requiredFixes` sau lọc), §9 (hai mã lỗi mới), mục nguyên văn `AGENTS.md`. Spec 007: ghi chú có ngày tại UD25 và UD33 trỏ về 010. `ASSISTANT_FLOW_SPEC.md`, `CURRENT_STATUS.md` (gồm giới hạn phiên đo trên mẫu).
- Lệnh kiểm nhanh:
  ```
  py -m unittest tests.unit.test_assistant_decision_ledger tests.unit.test_assistant_decision_binding tests.unit.test_assistant_problem_scope tests.unit.test_assistant_quality_repair -v
  py -m unittest tests.contracts.test_data_model_contract tests.contracts.test_coordinator_dispatch -v
  py -m unittest tests.integration.test_assistant_problem_scope_api tests.integration.test_assistant_scope_journey tests.integration.test_assistant_quality_repair_api tests.integration.test_assistant_flow_api -v
  node tests/taskpane/taskpane_assistant_problem_scope.js
  node tests/taskpane/taskpane_assistant_journey.js
  node tests/taskpane/taskpane_assistant_understand.js
  py -m unittest tests.taskpane.test_taskpane_js -v
  ```
- Cổng cuối: `py tools/run_checks.py fast`, `py tools/run_checks.py runtime`, `py -m unittest discover -s tests -v`. Lỗi môi trường đã biết (`TimeoutError` ở `tests.integration.test_assistant_data_model_api`, `PARITY_FIXTURE_TIMEOUT`): chạy riêng thêm một lần, ghi cả hai kết quả, không sửa timeout. Excel thật: harness tổng hợp trong `tests/live`; không qua thì `Blocked` kèm lỗi chính xác.

## 11. Cách kiểm soát

Sau mỗi task người kiểm: xem `git show --stat` (chỉ file của task); tìm dấu hiệu nới chốt chặn hoặc nới hai khóa mới; chạy lại lệnh kiểm; tính lại kỳ vọng `F010` bằng script riêng; kiểm `tests/required_cases.json` (không xóa ca); so `modelViewHash`, `profileHash`, `dataModelHash` của fixture chuẩn trước và sau; tìm ghi chú trong mọi payload gửi runner; ghi kết luận vào `acceptance.md`.

## 12. Câu hỏi mở (người nhận ghi thêm ở đây)

| # | Câu hỏi | Trả lời |
| --- | --- | --- |

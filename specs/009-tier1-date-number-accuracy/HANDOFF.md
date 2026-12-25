# Bàn giao 009A · NQ-T01 → NQ-T10

**Cập nhật** 2026-12-06 · **Người nhận** DeepSeek · **Người kiểm** Devin · **Nghiệp vụ** [spec.md](spec.md) · **Kế hoạch** [plan.md](plan.md) · **Bằng chứng** [acceptance.md](acceptance.md)

Khi tài liệu này và spec khác nhau, **spec thắng**. Gặp chỗ chưa rõ: dừng, ghi câu hỏi vào §11, không tự chọn.

## 0. Trước khi viết code

1. Đọc `AGENTS.md`, `spec.md`, `plan.md` của 009, `specs/008-ai-quality-resolution/spec.md` và hai hợp đồng `specs/006-data-quality-profile/contracts/data-profile.md`, `specs/007-understand-data-redesign/contracts/data-model.md`.
2. **Điều kiện bắt đầu:** `git status --short` không còn file đã sửa của 008. Ngày viết tài liệu này working tree còn 34 file chưa commit; người dùng sẽ tự commit. Nếu vẫn còn, dừng và báo. Không revert, stash hay format lại file nào.
3. **NQ-D01 chưa được duyệt.** Không làm NQ-T07, NQ-T08 và không sửa `AGENTS.md` cho tới khi `acceptance.md` ghi `Đã duyệt`.
4. Ranh giới không được vượt:
   - Không sửa `pbip_assistant/powerquery/**` và danh mục 15 phép / 10 biểu thức.
   - Không nới guard, TTL, giới hạn, permit, kiểm nguồn trước ghi hay đọc lại của 008 để ca chạy được.
   - Không tự Save, không xóa hàng, không ghi ngoài cột của cảnh báo.
   - Hai hành động mới không gọi Codex và không gửi dữ liệu ra ngoài máy.
   - Không log giá trị ô. Không dùng workbook thật hay bộ Meridian làm fixture; không chép dữ liệu ngoài vào repo.
   - Không thêm thư viện ngoài.
5. Mỗi task: viết ca đỏ → chạy thấy đỏ → sửa nhỏ nhất → xanh → chạy hành trình bị ảnh hưởng (thành công + phục hồi). Ca Python mới thêm vào `tests/required_cases.json` theo thứ tự hiện có. Không xóa ca cũ; ca bị ghim thì sửa và ghi vào bảng "Ca cũ đã sửa" của acceptance.
6. Mỗi task một commit riêng, tiêu đề `NQ-Txx: <việc>`. Sau mỗi task ghi nhật ký vào `acceptance.md`.

## 1. Code hiện tại và chỗ phải đổi

| # | Hiện tại | Phải đổi |
| --- | --- | --- |
| 1 | `assistant_data_profile.py::_column_findings` chỉ sinh `DQ_DATE_AS_TEXT` khi cột kiểu chữ có ≥ 90% ô khớp `DATE_TEXT_RE`; không ghi thứ tự. Cột 90% ISO + 10% cách viết khác thành `DQ_MIXED_TYPE` không có bằng chứng. Cột dưới 90% ISO lẫn cách viết khác: không cảnh báo | NQ-FR01, NQ-FR02 |
| 2 | `assistant_cells.py::NUMBER_RE` = `^[+-]?\d+(\.\d+)?$`; `₦1,250.00` là chữ | NQ-FR03, NQ-FR04 |
| 3 | `assistant_data_model.py::_DATE_TEXT_FIX` ghi cố định "đọc ngày trước, tháng sau"; `requiredFixes` chỉ có `{table, column, fixKind}`; culture do Codex điền; `executor._convert` đọc `%m/%d/%Y` khi `en-US`, còn lại `%d/%m/%Y` | NQ-FR10, NQ-FR11 |
| 4 | `assistant_fix_usage.py::_applied` coi `to_date` là `applied` chỉ cần `targetType == "date"` | Thêm điều kiện culture khớp |
| 5 | `assistant_quality_repair.py::_DATE_PATTERNS` chỉ có `yyyy-MM-dd`, `dd/MM/yyyy`, `MM/dd/yyyy`, mỗi phần đúng hai chữ số | NQ-FR05, NQ-FR06 |
| 6 | `assistant_quality_repair_session.py::quality_repair_start` chỉ nhận `normalize` và `propose-delete` | Thêm `normalize-number`, `normalize-variants` (sau NQ-D01) |
| 7 | `_FIXES["DQ_CASE_WHITESPACE_VARIANT"]` = `trim_lower` lúc tính | Giữ nguyên làm đường dự phòng; thêm sửa tại chỗ về cách viết phổ biến |

## 2. NQ-T01 · Fixture `F009A`

Một bảng `sales`, Excel Table `tbl_sales` tại `A1`, 200 dòng dữ liệu, 9 cột. **Mọi ô là chữ** (định dạng `@`), trừ `txn_id`. Sinh bằng code trong `tests/support` (không commit file nhị phân nếu các fixture hiện có cũng sinh bằng code; theo đúng cách của `tests/unit/test_assistant_quality_repair.py` và `tests/integration/test_assistant_quality_repair_api.py`). Thứ tự dòng đúng như bảng.

| Cột | Dòng | Giá trị |
| --- | --- | --- |
| `txn_id` | 1–200 | `T0001` … `T0200` |
| `order_date` | 1–180 | ISO hợp lệ trong năm 2024, ví dụ `2024-01-01` tăng dần |
| | 181 | `27/09/2024` |
| | 182–187 | `13/01/2024` … `18/01/2024` |
| | 188–192 | `03/05/2024`, `04/06/2024`, `05/07/2024`, `06/08/2024`, `07/09/2024` |
| | 193 | `09-27-2024` |
| | 194–197 | `09-21-2024` … `09-24-2024` |
| | 198–200 | `04-06-2024`, `05-07-2024`, `06-08-2024` |
| `ship_date` | 1–100 | `25/01/2024` |
| | 101–200 | `01/25/2024` |
| `due_date` | 1–10 | `03/05/2024` |
| | 11–200 | trống |
| `paid_date` | 1–150 | `25/03/2024` |
| | 151–199 | `05/03/2024` |
| | 200 | `5/3/2024` |
| `revenue` | 1–190 | `100` |
| | 191–198 | `₦1,250.00` |
| | 199 | `₦-2,500.50` |
| | 200 | `-₦300` |
| `amount_vn` | 1–120 | `1.250.000,50` |
| | 121–200 | `2.500` |
| `qty_amb` | 1–200 | `1,250` |
| `region` | 1–150 | `Lagos` |
| | 151–160 | `LAGOS` |
| | 161–166 | `lagos` |
| | 167–170 | `Lagos ` (một dấu cách cuối) |
| | 171–195 | `North` |
| | 196–200 | `north ` (một dấu cách cuối) |

**Kỳ vọng độc lập** (viết thành hằng số trong ca kiểm, không tính lại bằng code sản phẩm):

| Cột | Kỳ vọng |
| --- | --- |
| `order_date` | kiểu `date`; ISO 180; `/`: dayFirst 7, monthFirst 0, ambiguous 5, `DMY`; `-`: dayFirst 0, monthFirst 5, ambiguous 3, `MDY`. `auto`: 200 ô ghi, 0 cần xác minh. Dòng 181 và 193 cùng là 2024-09-27; dòng 188 là 2024-05-03; dòng 198 là 2024-04-06 |
| `ship_date` | `/`: 100, 100, 0, `conflict` |
| `due_date` | `/`: 0, 0, 10, `unknown` |
| `paid_date` | `/`: 150, 0, 50, `DMY`; dòng 200 đọc là 2024-03-05 |
| `revenue` | `DQ_NUMBER_AS_TEXT` 10 ô; proofA 9, proofB 0, neutral 1, kiểu `A`; sau sửa tổng cột 26199.50; dòng 199 = −2500.5; dòng 200 = −300 |
| `amount_vn` | 200 ô; proofB 120, ambiguous 80, kiểu `B`; sau sửa tổng 150200060; dòng 121 = 2500 |
| `qty_amb` | 200 ô; ambiguous 200, kiểu `unknown`; không có sửa |
| `region` | 25 ô biến thể; chuẩn là `Lagos` và `North`; sau sửa cột có đúng 2 giá trị khác nhau |

## 3. NQ-T02 · Bằng chứng thứ tự ngày

**Hàm thuần mới trong `assistant_cells.py`:** tách một ô ngày dạng chữ thành `(separator, first, second)`; chỉ nhận khi hai dấu phân cách giống nhau và thuộc `/ - .`, phần cuối là năm bốn chữ số, có thể kèm giờ như `DATE_TEXT_RE` hiện có. Ô ISO không đi qua hàm này.

**Phân loại từng ô theo dấu phân cách:**

| Điều kiện | Tính vào |
| --- | --- |
| `first > 12` và `second ≤ 12` | `dayFirst` |
| `first ≤ 12` và `second > 12` | `monthFirst` |
| cả hai ≤ 12 | `ambiguous` |
| cả hai > 12, hoặc phần nào bằng 0, hoặc > 31 | không tính vào bằng chứng (vẫn là ô sai kiểu) |

**`order` của mỗi dấu phân cách:** `DMY` nếu `dayFirst > 0` và `monthFirst == 0`; `MDY` nếu ngược lại; `conflict` nếu cả hai > 0; `unknown` nếu cả hai bằng 0.

**Hình dạng trên phát hiện** (thêm vào `Finding` của hồ sơ và sao sang `Warning` của mô hình dữ liệu; `null` với mã khác):

```json
"dateEvidence": {
  "iso": 180,
  "shapes": [
    {"separator": "/", "dayFirst": 7, "monthFirst": 0, "ambiguous": 5, "order": "DMY"},
    {"separator": "-", "dayFirst": 0, "monthFirst": 5, "ambiguous": 3, "order": "MDY"}
  ]
}
```

`shapes` chỉ gồm dấu phân cách có ít nhất một ô, xếp theo thứ tự `/`, `-`, `.`. Chỉ có số đếm, không có giá trị ô.

**Điều kiện sinh phát hiện:**

- `DQ_MIXED_TYPE` trên cột kiểu `date`/`datetime`: gắn `dateEvidence` (số đếm lấy từ các ô sai kiểu; `iso` là số ô đúng kiểu).
- `DQ_DATE_AS_TEXT` (mở rộng, NQ-FR02): cột kiểu `text`, (ô ISO ngày hoặc ngày giờ + ô khớp hàm tách ở trên) × 10 ≥ ô có giá trị × 9, và có ít nhất một ô không phải ISO. `count` là số ô ngày dạng chữ không phải ISO. Điều kiện cũ là trường hợp riêng của điều kiện này; ca cũ phải giữ nguyên kết quả.

**Ca kiểm tối thiểu** (`tests/unit/test_assistant_data_profile.py`, `tests/contracts/test_data_profile_contract.py`, `tests/contracts/test_data_model_contract.py`): bốn cột ngày của `F009A` đúng bảng kỳ vọng; cột toàn ISO và cột không phải ngày có `dateEvidence` là `null`; cột 70% ISO + 30% gạch chéo: không còn im lặng nếu tổng ≥ 90%; schema đóng từ chối trường lạ trong `dateEvidence`.

## 4. NQ-T03 · Số đang ở dạng chữ

**Mẫu nhận (hàm thuần trong `assistant_cells.py`), áp cho ô đã cắt khoảng trắng:**

1. Bóc một ký hiệu tiền tệ: tiền tố thuộc `₦ $ € £ ¥ ₫` hoặc hậu tố thuộc `₫`, `đ`, `VND` (có thể cách một dấu cách). Bóc một dấu `+`/`-` đứng trước hoặc ngay sau tiền tố.
2. Phần còn lại chỉ gồm chữ số, `,` và `.`; bắt đầu và kết thúc bằng chữ số.
3. Phân loại phần còn lại:

| Phần còn lại | Loại | Ví dụ |
| --- | --- | --- |
| Có cả `,` và `.`; dấu cuối cùng là `.`; phần trước đó là nhóm nghìn hợp lệ theo `,` | `proofA` | `1,250.00` |
| Có cả hai; dấu cuối cùng là `,`; nhóm nghìn hợp lệ theo `.` | `proofB` | `1.250.000,50` |
| Chỉ có `,`, xuất hiện ≥ 2 lần, nhóm nghìn hợp lệ | `proofA` | `1,250,000` |
| Chỉ có `.`, xuất hiện ≥ 2 lần, nhóm nghìn hợp lệ | `proofB` | `1.250.000` |
| Một dấu duy nhất, sau nó **không phải** đúng 3 chữ số | `.` → `proofA`; `,` → `proofB` | `12.5`, `12,5` |
| Một dấu duy nhất, sau nó đúng 3 chữ số và trước nó 1–3 chữ số | `ambiguous` | `1,250`, `2.500` |
| Không có dấu nào | `neutral` | `300` |
| Khác (nhóm nghìn sai) | không khớp mẫu | `1,25,0` |

Nhóm nghìn hợp lệ: 1–3 chữ số rồi các nhóm đúng 3 chữ số.

**`style`:** `A` nếu `proofA > 0` và `proofB == 0`; `B` nếu ngược lại; `conflict` nếu cả hai > 0; `unknown` nếu cả hai bằng 0.

**Điều kiện sinh `DQ_NUMBER_AS_TEXT`:**

- Cột kiểu `number` có ô sai kiểu khớp mẫu: chỉ xét các ô sai kiểu. `count` = số ô đó. Các ô sai kiểu không khớp mẫu vẫn thuộc `DQ_MIXED_TYPE` như cũ; nếu **mọi** ô sai kiểu đều khớp mẫu thì không sinh `DQ_MIXED_TYPE` cho cột đó nữa.
- Cột kiểu `text` mà ô khớp mẫu × 10 ≥ ô có giá trị × 9 và có ít nhất một ô không phải số thuần: xét mọi ô có giá trị (kể cả ô khớp `NUMBER_RE`). `count` = số ô khớp mẫu.

```json
"numberEvidence": {"proofA": 9, "proofB": 0, "ambiguous": 0, "neutral": 1, "style": "A"}
```

**Trong mô hình dữ liệu:** mức 1. `fixKind` là `none` (không có sửa lúc tính trong đợt này). Lời sửa: kiểu đã chứng minh → `Bấm "Đổi sang số" để ghi giá trị số vào đúng các ô này.`; `unknown`/`conflict` → `Máy chưa đủ căn cứ để biết dấu nào là dấu thập phân. Hãy sửa tại nguồn.` Câu hiển thị: `{bảng}.{cột}: {n} ô là số đang ở dạng chữ`.

**Hàm đổi (dùng lại ở NQ-T07):** nhận ô và `style`, trả `Decimal`. Kiểu `A`: bỏ `,`. Kiểu `B`: bỏ `.`, đổi `,` thành `.`. Ô `ambiguous` và `neutral` đổi theo kiểu đã chứng minh của cột. Dùng `Decimal`, không dùng `float` khi tính.

**Ca kiểm tối thiểu:** ba cột số của `F009A`; từng dòng của bảng phân loại; `₦-2,500.50` và `-₦300`; cột `conflict` (`1,250.50` cùng `1.250,50`); `1,25,0` không khớp; danh mục mã phát hiện đóng trong hợp đồng 006 §3 có thêm đúng một mã.

## 5. NQ-T04, NQ-T05 · Thứ tự ngày khi tính trên bản sao

**T04.**

- `assistant_data_model.py`: với `DQ_DATE_AS_TEXT`, chỉ đặt `fixKind = "to_date"` khi `dateEvidence.shapes` có đúng một phần tử, `separator` là `/`, `order` là `DMY` hoặc `MDY`, và cột không có phần giờ (điều kiện giờ hiện có giữ nguyên). Lời sửa: `Máy tự chuyển sang ngày trên bản sao lúc tính (đọc {ngày trước, tháng sau | tháng trước, ngày sau} theo {n} ô đã chứng minh). Dữ liệu gốc không đổi.` Mọi trường hợp khác: `fixKind = "none"`, lời sửa `Cột có nhiều cách viết ngày hoặc chưa rõ thứ tự. Hãy sửa ở cảnh báo này trước khi dùng cột.`
- `Warning` có thêm `culture`: `"en-GB"` (DMY), `"en-US"` (MDY), `null` với mọi cảnh báo khác.
- `assistant_problem_scope.py::required_fixes`, `assistant_session.py::_planner_fixes`, `draftInputs.requiredFixes`, `assistant_powerbi_handoff.py::_type_fixes`: mục `to_date` mang thêm `culture`. Mục `fixKind` khác không có khóa này.
- Chỉ dẫn gửi Codex trong `adapters/codex/assistant_plan.py`: thêm một câu rằng phép đổi sang ngày của cột trong `requiredFixes` phải dùng đúng `culture` đã cho. Tìm đoạn chỉ dẫn hiện có về `requiredFixes` và sửa tại đó; không đổi schema phản hồi.
- `assistant_fix_usage.py::_applied`: `to_date` là `applied` khi có `table.changeTypes` với `columnId` đúng, `targetType == "date"` **và** `culture` bằng culture của mục sửa. Khác culture: `missing`.

**T05.** Module thuần mới `pbip_assistant/sources/assistant_date_binding.py`:

```python
def date_conversion_violations(plan: dict, data_model: dict) -> list[dict]:
    """→ [{"table", "column", "reason"}]; reason ∈ {"culture_mismatch", "order_unproven", "multiple_shapes"}."""
```

- Duyệt mọi bước `table.changeTypes`, mọi `conversion` có `targetType` là `date`, `datetime` hoặc `datetimezone`. Dùng `assistant_join_usage._resolved_columns(plan)` (như `assistant_fix_usage`) để đưa `columnId` về `(tên bảng, tên cột)` nguồn. Cột không truy về được cột nguồn: bỏ qua.
- Tìm cảnh báo của cột đó có `dateEvidence` khác `null`. Không có dateEvidence, hoặc shapes rỗng: hợp lệ.
- Có: hợp lệ **chỉ khi** `shapes` có đúng một phần tử với `separator == "/"`, `order ∈ {DMY, MDY}` và `conversion.culture` bằng culture tương ứng. `iso > 0` không làm mất hợp lệ (bộ chạy thử ISO trước). Ngược lại ghi vi phạm theo thứ tự ưu tiên `multiple_shapes` → `order_unproven` → `culture_mismatch`.
- Gọi trong `AssistantSessionStore.plan_draft` ngay sau `draft_branch_plans`, cho **cả hai** nhánh, khi `self._data_model` khác `None`. Có vi phạm: `InputError("AF_PLAN_INVALID", "dateConversion", "Kế hoạch đổi {bảng}.{cột} sang ngày khi thứ tự ngày/tháng chưa được chứng minh hoặc không khớp. Hãy sửa cột ở bước Hiểu dữ liệu.")`; không lưu kế hoạch, giai đoạn không đổi.
- Đường phục hồi kế hoạch trong `ingest` (đoạn `prior_planning`): chạy cùng phép kiểm sau `self.understand()`; có vi phạm thì không phục hồi kế hoạch (giai đoạn dừng ở `understood`).

**Ca kiểm tối thiểu** (`tests/unit/test_assistant_fix_usage.py`, ca mới `tests/unit/test_assistant_date_binding.py`, `tests/integration/test_assistant_scope_journey.py`): đúng NQ-AC08 với bộ chạy kế hoạch giả đã có trong `tests/support`; kế hoạch không đổi kiểu ngày: không vi phạm; cột ISO thuần: không vi phạm; vi phạm ở nhánh B cũng chặn.

## 6. NQ-T06 · Bộ sửa ngày

File `assistant_quality_repair.py` và `assistant_quality_repair_session.py`. Đường Codex, quyền đọc mẫu, attempt và permit của hành động `normalize` **giữ nguyên**.

1. **Một chữ số:** phần ngày và tháng của các mẫu gạch chéo và gạch ngang nhận 1–2 chữ số. Mẫu ISO giữ đúng hai chữ số. Tên định dạng công khai không đổi.
2. **Gạch ngang:** thêm `dd-MM-yyyy` và `MM-dd-yyyy` cùng biến thể ` HH:mm`, ` HH:mm:ss`, đối xứng với mẫu gạch chéo (kể cả logic phát hiện lẫn thứ tự `_REVERSE_SLASH`, áp riêng cho từng dấu phân cách). `SUPPORTED_DATE_FORMATS` giữ thứ tự cũ, mẫu mới nối vào cuối.
3. **`auto`:**
   - `quality_repair_date_formats` trả thêm một ứng viên `{"format": "auto", "matches": n}` ở **cuối** danh sách, chỉ khi bằng chứng tính lại tại máy từ các ô của cột thỏa: có ít nhất hai cách viết (ISO tính là một cách viết) và mọi phần tử `shapes` có `order` là `DMY` hoặc `MDY`.
   - `quality_repair_start` với `dateFormat == "auto"`: tính lại bằng chứng từ `before["values"]` (không tin client). Không thỏa điều kiện trên: trả `needs_verification` với `reasonCode` mới `order_unproven`, 0 ghi, 0 lần gọi Codex. Thỏa: mỗi ô chữ được đọc bằng mẫu ISO nếu là ISO, ngược lại bằng mẫu ứng với dấu phân cách và `order` của nó; ô không đọc được vào `unresolvedRows`. Phần giờ bị bỏ như mẫu chỉ có ngày (AQ-D12). Định dạng hiển thị `dd/mm/yyyy`.
   - Danh mục `reasonCode` đóng của AQ-FR16 thêm đúng một mã `order_unproven`; cập nhật spec 008 mục AQ-FR16 bằng một dòng ghi chú trỏ về 009.
   - Chuỗi mô tả gửi Codex cho `auto`: `auto (mỗi ô đọc theo dấu phân cách của nó; thứ tự đã chứng minh tại máy)`.
4. Mặc định của ô chọn (AQ-D11) không đổi.

**Ca kiểm tối thiểu** (`tests/unit/test_assistant_quality_repair.py`, `tests/integration/test_assistant_quality_repair_api.py`): NQ-AC03, NQ-AC04; `ship_date` và `due_date` không có ứng viên `auto` và `start` với `auto` trả `order_unproven`; cột một cách viết không có `auto`; mọi ca cũ của 008 giữ nguyên kết quả.

## 7. NQ-T07, NQ-T08 · Hai hành động ghi mới (chỉ sau NQ-D01)

**Hợp đồng `start`:** `action ∈ {"normalize-number", "normalize-variants"}`; khóa của body đúng bằng `{"action", "tableId", "warningId", "profileHash", "before", "businessRows"}` (không có `dateFormat`, `keyColumns`). Kiểm như `normalize`: phiên workbook, `profileHash` khớp, cảnh báo còn hiệu lực, bảng đo toàn bộ, `_validate_target`. **Không** kiểm `valueAccess`, **không** gọi `runner`.

| | `normalize-number` | `normalize-variants` |
| --- | --- | --- |
| Mã cảnh báo | `DQ_NUMBER_AS_TEXT` | `DQ_CASE_WHITESPACE_VARIANT` |
| Điều kiện | `style` tính lại từ `before["values"]` là `A` hoặc `B`; ngược lại `needs_verification`, `reasonCode: "style_unproven"` | Nhóm tính lại từ `before["values"]` theo đúng phép gộp của phát hiện (`" ".join(raw.split()).casefold()`) |
| Ô được ghi | Ô chữ khớp mẫu của NQ-T03 | Ô chữ có giá trị khác cách viết chuẩn của nhóm |
| Giá trị ghi | Số (`int` nếu nguyên, ngược lại `float` từ `Decimal`); `numberFormat: "General"` | Cách viết chuẩn: lấy dạng xuất hiện nhiều nhất của nhóm (hòa thì chuỗi nhỏ hơn), rồi `" ".join(dạng.split())`; `numberFormat` giữ nguyên |
| Ô giữ nguyên | Công thức, ô lỗi, ô đã là số, ô trống, ô chữ không khớp mẫu (tính vào `unresolved`) | Công thức, ô lỗi, ô không phải chữ, ô trống |
| `plan.action` | `"normalize-number"` | `"normalize-variants"` |

`plan.changes` cùng hình dạng với `normalize`: `[{"row", "value", "numberFormat"}]` (với `normalize-variants`, `numberFormat` là `null` nghĩa là không đổi). Báo cáo: `changed`, `unresolved`, `unresolvedRows`, `unchanged`, `blank`, `worksheetRowOffset`, `status ∈ {verified, partial_expected, needs_verification}`. `begin`/`complete`/`recover`/`status` dùng nguyên `QualityRepairAttempt`.

**Excel (`preparation_runtime.js::applyQualityRepair`):** hai action mới đi cùng nhánh ghi theo ô của `normalize` (kiểm nguồn trước ghi, ghi đúng ô trong `plan.changes`, đọc lại). `numberFormat` là `null` thì không đặt định dạng. Không thêm đường ghi mới.

**Điều phối:** `coordinator/endpoints/assistant.py::_quality_repair` không tạo `runner` Codex cho hai action này. Không thêm route.

**`AGENTS.md`:** thay câu của feature 008 trong mục Product boundaries. Nguyên văn thay thế ghi trong hợp đồng 007 (mục mới "Nguyên văn sửa `AGENTS.md` cho 009A"), theo tiền lệ của hợp đồng 006 §7; người kiểm duyệt nguyên văn trước khi áp vào `AGENTS.md`.

**Ca kiểm tối thiểu:** NQ-AC05, NQ-AC06, NQ-AC07, NQ-AC09 ở tầng unit, HTTP và mô phỏng Office.js; bộ đếm lần gọi Codex bằng 0; không có `valueAccess` vẫn chạy; body thừa khóa bị từ chối `INVALID_REQUEST`; cảnh báo mã khác bị từ chối.

## 8. NQ-T09 · Giao diện (`assistant_understand.js`, `taskpane_flow.js`)

| Chỗ | Chữ hiển thị |
| --- | --- |
| Dòng bằng chứng dưới cảnh báo ngày, mỗi dấu phân cách một dòng | `Dấu "/": 7 ô có phần đầu lớn hơn 12, 0 ô có phần giữa lớn hơn 12 → ngày trước, tháng sau. 5 ô còn lại đọc theo quy tắc này.` |
| `conflict` | `Dấu "/": có cả ô ngày trước (100) và ô tháng trước (100). Máy không tự chọn.` |
| `unknown` | `Dấu "/": không ô nào đủ để biết ngày trước hay tháng trước. Hãy chọn định dạng đúng.` |
| Lựa chọn trong ô chọn định dạng | `Theo từng cách viết ({n} ô)` |
| `order_unproven` | `Cần xác minh · Chưa đủ căn cứ về thứ tự ngày/tháng` |
| Nút cho `DQ_NUMBER_AS_TEXT` khi kiểu đã chứng minh | `Đổi sang số` |
| Dòng bằng chứng số | `{proof} ô cho thấy dấu "{.|,}" là dấu thập phân.` |
| Nút cho `DQ_CASE_WHITESPACE_VARIANT` | `Sửa về cách viết phổ biến` |
| Biên nhận | Dùng nguyên khuôn 008: `Đang ghi` → `Đang kiểm tra lại` → `Đã xử lý {n} ô` hoặc `Đã sửa {n} ô · {m} ô cần xác minh` |

Hai nút mới không hỏi quyền đọc mẫu và không hiện nhãn AI. Số trong câu định dạng theo cách hiện có của file (dấu chấm ngăn nghìn). `taskpane_flow.js::flowQualityRepair` gửi đúng bộ khóa của từng action.

**Ca kiểm:** `tests/taskpane/taskpane_assistant_understand.js`, `tests/taskpane/taskpane_assistant_journey.js` cho từng dòng của bảng trên, hành trình thành công và ba ca phục hồi của NQ-AC09. Cả 12 script task-pane vẫn nằm trong cổng tự động.

## 9. NQ-T10 · Hợp đồng, tài liệu, cổng

- Cập nhật: hợp đồng 006 (§1 hình dạng, §3 danh mục, §4 câu hiển thị), hợp đồng 007 (§4 `Warning`, §6 `requiredFixes`, §8 `typeFixes`), ba schema JSON liên quan trong `pbip_assistant/schemas/` và bản alias phẳng nếu có (giữ byte bằng nhau, giữ ca parity), `docs/current/ASSISTANT_FLOW_SPEC.md`, `docs/current/CURRENT_STATUS.md`.
- Lệnh kiểm nhanh dùng xuyên suốt:
  ```
  py -m unittest tests.unit.test_assistant_cells tests.unit.test_assistant_data_profile tests.unit.test_assistant_data_model -v
  py -m unittest tests.unit.test_assistant_fix_usage tests.unit.test_assistant_date_binding tests.unit.test_assistant_quality_repair tests.unit.test_assistant_quality_repair_attempt -v
  py -m unittest tests.contracts.test_data_profile_contract tests.contracts.test_data_model_contract -v
  py -m unittest tests.integration.test_assistant_data_profile_api tests.integration.test_assistant_quality_repair_api tests.integration.test_assistant_scope_journey -v
  node tests/taskpane/taskpane_assistant_understand.js
  node tests/taskpane/taskpane_assistant_journey.js
  py -m unittest tests.taskpane.test_taskpane_js -v
  ```
- Cổng cuối: `py tools/run_checks.py fast`, `py tools/run_checks.py runtime`, `py -m unittest discover -s tests -v`. Excel thật: dùng harness tổng hợp trong `tests/live`; không qua được thì ghi `Blocked` kèm lỗi chính xác.
- Không đổi phiên bản ứng dụng, npm, HTTP hay manifest.

## 10. Cách kiểm soát

Sau mỗi task, người kiểm làm đủ các bước sau trước khi cho đi tiếp. Task không qua thì sửa trong chính task đó.

1. `git show --stat` của commit: chỉ chứa file thuộc task theo plan §1; không có file ngoài danh sách, không có thay đổi định dạng hàng loạt.
2. Tìm trong diff các dấu hiệu nới chốt chặn: thay đổi hằng số giới hạn, bỏ lời gọi `_validate_target`, `_guard_quality_repair_refresh`, kiểm `profileHash`, permit, hoặc thêm `skip` vào ca kiểm.
3. Chạy lại độc lập các lệnh kiểm của task và so số ca với nhật ký.
4. Tính lại kỳ vọng của `F009A` bằng script riêng, không dùng code sản phẩm, và so với hằng số trong ca kiểm.
5. Kiểm `tests/required_cases.json`: ca mới có mặt, không ca nào bị xóa.
6. Ghi kết luận vào bảng "Kiểm soát" của `acceptance.md`.

## 11. Câu hỏi mở (người nhận ghi thêm ở đây)

| # | Câu hỏi | Trả lời |
| --- | --- | --- |

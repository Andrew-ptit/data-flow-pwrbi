# Contract bổ sung: `dataProfile` 1.1 và `planUsage` 1.0 (006A2)

Bổ sung cho [data-profile.md](data-profile.md). Mục 1–7 của file đó giữ nguyên, trừ các điểm nêu ở đây.

## 1. Thay đổi hình dạng

- `schemaVersion` là `"1.1"`.
- Thêm trường bắt buộc mức gốc `rules: {"truncated": boolean}`.
- Mỗi `Finding` thêm trường bắt buộc `columns: string[]`: `[]` cho phát hiện mức bảng (`column = null`), `[column]` cho phát hiện một cột, danh sách các cột tham gia cho phát hiện quy tắc.
- `id` của phát hiện vẫn là `"dq_" + canonical_hash([code, tableId, column])[7:31]`, với `column` là chuỗi biểu thức đối với phát hiện quy tắc.
- Mỗi `Finding` thêm trường bắt buộc `dateEvidence` (009A, NQ-T02): `null` với mọi mã trừ `DQ_MIXED_TYPE` trên cột `date`/`datetime` và `DQ_DATE_AS_TEXT`; với hai trường hợp đó là `{iso, shapes[]}` — chỉ số đếm, không có giá trị ô.
- Mỗi `Finding` thêm trường bắt buộc `numberEvidence` (009A, NQ-T03): `null` với mọi mã trừ `DQ_NUMBER_AS_TEXT`; với mã đó là `{proofA, proofB, ambiguous, neutral, style}` — chỉ số đếm, không có giá trị ô.

## 2. Quy tắc chéo cột (trong cùng một bảng)

Dùng `kind` của `ColumnProfile`. Cột ngày: `kind` là `date` hoặc `datetime`. Cột số: `kind = number`. Mỗi bảng chỉ xét tối đa 8 cột ngày đầu tiên và 8 cột số đầu tiên theo thứ tự cột. "Dòng đủ dữ liệu" của một quy tắc: mọi ô tham gia đều thuộc đúng kiểu. "Phần đầu": tối đa 200 dòng đo đầu tiên.

Một quy tắc ứng viên được giữ khi: phần đầu có ít nhất 5 dòng đủ dữ liệu và tỷ lệ đúng trên phần đầu ≥ 0.95. Sau đó kiểm trên toàn bộ dòng đo: sinh phát hiện khi tỷ lệ đúng trên toàn bộ ≥ 0.95 và có ít nhất một dòng vi phạm.

### `DQ_RULE_DATE_ORDER` (`severity = medium`)

- Với mỗi cặp cột ngày `X`, `Y` (`X` đứng trước `Y` theo thứ tự cột), cùng `kind`: nếu số dòng `X = Y` chiếm ≥ 0.95 dòng đủ dữ liệu của phần đầu thì bỏ qua cặp. Thử `X ≤ Y`; nếu không được giữ thì thử `Y ≤ X`.
- Phát hiện cho `P ≤ Q`: `column = "{P} ≤ {Q}"`, `columns = [P, Q]`, `count` = số dòng đủ dữ liệu có `P > Q`, `total` = số dòng đủ dữ liệu, `examples` = tối đa 3 dòng vi phạm với `value` là ô của `P`.
- `sentence`: `{table}: {count} dòng có {P} sau {Q}`.

### `DQ_RULE_PRODUCT` (`severity = medium`)

- Số so bằng `Decimal`; "bằng" nghĩa là chênh lệch tuyệt đối ≤ 0.01.
- Duyệt cột kết quả `C` theo thứ tự cột NGƯỢC (cột phải nhất trước). Với mỗi `C`: thử các cặp `A`, `B` (`A` đứng trước `B` theo thứ tự cột, khác `C`) theo thứ tự cột cho quy tắc ba cột `C = A × B`; nếu không có quy tắc ba cột nào được giữ thì thử thêm `D` (khác `A`, `B`, `C`, theo thứ tự cột) cho quy tắc bốn cột `C = A × B − D`. Mỗi `C` có tối đa một quy tắc (quy tắc đầu tiên được giữ).
- Bỏ qua ứng viên khi `C` có ít hơn 3 giá trị khác nhau trong các dòng đủ dữ liệu của phần đầu.
- Một tập cột (không kể thứ tự) đã sinh phát hiện thì không sinh phát hiện thứ hai.
- Phát hiện: `column = "{C} = {A} × {B}"` hoặc `"{C} = {A} × {B} − {D}"`; `columns = [C, A, B]` hoặc `[C, A, B, D]`; `count` = số dòng đủ dữ liệu vi phạm; `total` = số dòng đủ dữ liệu; `examples` = tối đa 3 dòng vi phạm với `value` là ô của `C`.
- `sentence`: `{table}: {count} dòng có {C} khác {A} × {B}` hoặc `{table}: {count} dòng có {C} khác {A} × {B} − {D}`.

### Ngân sách

Mỗi lần đánh giá một dòng cho một ứng viên tính một lượt. Ngân sách mặc định 2.000.000 lượt cho toàn bộ `dataProfile` (bảng theo thứ tự `tableId`; trong bảng: quy tắc ngày trước, quy tắc tích sau). Hết ngân sách: dừng dò, giữ các phát hiện đã có, `rules.truncated = true`. Không ném lỗi.

## 3. Danh mục mã (đóng, 1.1)

Tám mã của 1.0 cộng `DQ_RULE_DATE_ORDER`, `DQ_RULE_PRODUCT`, `DQ_NUMBER_AS_TEXT` (009A). Thứ tự `findings` không đổi: `severity`, `count` giảm dần, `tableId`, `column` (`null` trước, còn lại theo thứ tự chuỗi), `code`.

## 4. `planUsage` 1.0 (gắn trên mỗi thẻ kế hoạch công khai; dẫn xuất)

```json
{"schemaVersion": "1.0",
 "findings": [{"findingId": "dq_…", "code": "…", "severity": "…", "tableName": "…", "column": "… | null", "sentence": "…"}],
 "counts": {"used": 0}}
```

- Một phát hiện thuộc `findings` khi: (a) `columns` của nó có ít nhất một cột là cột nguồn được kế hoạch dùng trong bảng đó; hoặc (b) `columns = []` và bảng của nó có ít nhất một cột nguồn được kế hoạch dùng.
- Thứ tự giữ nguyên thứ tự trong `dataProfile.findings`. `counts.used = len(findings)`.
- Không có `dataProfile`: `planUsage = null`.
- Chỉ là thông tin: không blocker, không route, không mã lỗi, không ô xác nhận; không lưu vào `_planning`, Spec, Record; không gửi Codex; không tham gia hash nào.

## 5. Câu trên thẻ kế hoạch

| Trường hợp | Nguyên văn |
|---|---|
| `counts.used > 0` | `Kế hoạch này dùng {n} cột/bảng có phát hiện chất lượng dữ liệu` |
| `counts.used = 0` hoặc `planUsage = null` | (không hiện gì) |

## 6. Bổ sung 009A — bằng chứng thứ tự ngày (NQ-T02)

`dateEvidence` của một phát hiện:

```json
{"iso": 180,
 "shapes": [{"separator": "/", "dayFirst": 7, "monthFirst": 0, "ambiguous": 5, "order": "DMY"}]}
```

- `iso`: số ô đã đo có kiểu `date`/`datetime` hợp lệ (với `DQ_MIXED_TYPE` chỉ đếm đúng `kind` của cột).
- `shapes`: chỉ các dấu phân cách `/`, `-`, `.` có ít nhất một ô, theo đúng thứ tự đó. Một ô vào `shapes` khi tách được `(separator, first, second)` với hai dấu giống nhau, phần cuối là năm bốn chữ số, có thể kèm giờ; `first`/`second` phải trong 1–31.
  - `first > 12` và `second ≤ 12` → `dayFirst`.
  - `first ≤ 12` và `second > 12` → `monthFirst`.
  - cả hai ≤ 12 → `ambiguous`.
  - còn lại (cả hai > 12, có số 0, hoặc > 31) → không vào bằng chứng.
- `order`: `DMY` khi `dayFirst > 0` và `monthFirst = 0`; `MDY` khi ngược lại; `conflict` khi cả hai > 0; `unknown` khi cả hai bằng 0.
- Điều kiện `DQ_DATE_AS_TEXT` (mở rộng): cột `text`, `(ô ISO + ô khớp mẫu ngày dạng chữ) × 10 ≥ filled × 9`, và có ít nhất một ô không phải ISO. `count` là số ô ngày dạng chữ không phải ISO. Điều kiện 1.1 là trường hợp riêng (`iso = 0`).
- `DQ_MIXED_TYPE` trên cột `date`/`datetime` mang `dateEvidence` của toàn bộ ô có giá trị; mã khác `null`.
- Chỉ số đếm; không có giá trị ô, không tham gia `understandHash`/`snapshotHash`/`modelViewHash`; `profileHash` đổi theo trường mới là có chủ đích (NQ-R05).

## 7. Bổ sung 009A — số đang ở dạng chữ (NQ-T03)

`DQ_NUMBER_AS_TEXT` (`severity = medium` trong hồ sơ; mức 1 trong mô hình dữ liệu):

- **Mẫu nhận** (ô đã cắt khoảng trắng): bóc tối đa một ký hiệu tiền tệ — tiền tố `₦ $ € £ ¥ ₫` hoặc hậu tố `₫`, `đ`, `VND` (hậu tố có thể cách một dấu cách); dấu `+`/`-` đứng trước hoặc ngay sau ký hiệu. Phần còn lại chỉ gồm chữ số, `,`, `.`, bắt đầu và kết thúc bằng chữ số.
- **Phân loại**: xem bảng ở `HANDOFF.md` §4. Nhóm nghìn hợp lệ là `\d{1,3}` rồi các nhóm đúng 3 chữ số. Một dấu duy nhất mà sau nó không đúng 3 chữ số: `.` → `proofA`, `,` → `proofB`. Một dấu duy nhất, sau nó đúng 3 chữ số và trước nó 1–3 chữ số: `ambiguous`. Không dấu: `neutral`. Nhóm nghìn sai: không khớp mẫu.
- `numberEvidence = {proofA, proofB, ambiguous, neutral, style}`; `style`: `A` khi `proofA > 0` và `proofB = 0`, `B` khi ngược lại, `conflict` khi cả hai > 0, `unknown` khi cả hai bằng 0.
- **Điều kiện sinh**:
  - Cột `number` có ô sai kiểu khớp mẫu: `count` = số ô đó; chỉ xét ô sai kiểu. Ô sai kiểu không khớp mẫu vẫn thuộc `DQ_MIXED_TYPE`; nếu mọi ô sai kiểu đều khớp mẫu thì cột đó không sinh `DQ_MIXED_TYPE`.
  - Cột `text` có ô khớp mẫu × 10 ≥ `filled` × 9 và có ít nhất một ô không phải số thuần (`NUMBER_RE`): xét mọi ô có giá trị; `count` = số ô khớp mẫu.
- **Câu hiển thị**: `{table}.{column}: {count} ô là số đang ở dạng chữ`.
- Không có sửa lúc tính trong đợt 009A (`fixKind = none`); mô hình dữ liệu đặt mức 1 và lời sửa theo `style`.

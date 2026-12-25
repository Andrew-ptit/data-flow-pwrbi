# Contract: `dataProfile` 1.0 (feature 006)

Mọi giá trị do server tính. UI chỉ trình bày. Chuỗi tiếng Việt dưới đây là nguyên văn.

## 1. Hình dạng

```json
{
  "schemaVersion": "1.0",
  "snapshotHash": "sha256:…",
  "scope": "full | head | sample",
  "cellBudget": 400000,
  "tables": [
    {"tableId": "tbl_…", "name": "…", "rowCount": 0, "measuredRows": 0, "columns": [ColumnProfile]}
  ],
  "findings": [Finding],
  "counts": {"findings": 0, "high": 0, "medium": 0, "low": 0},
  "profileHash": "sha256:…"
}
```

Schema đóng (`additionalProperties: false`) tại `pbip_assistant/schemas/assistant_data_profile.schema.json`, nạp qua `core.resources`.
`profileHash = canonical_hash` của mọi trường trừ chính nó. `tables` theo thứ tự `tableId`; `columns` theo thứ tự cột gốc.

## 2. `ColumnProfile`

| Trường | Định nghĩa |
|---|---|
| `name` | Tên cột gốc |
| `filled` | Số ô khác rỗng sau khi cắt khoảng trắng hai đầu |
| `empty` | `measuredRows − filled` |
| `emptyRate` | `empty / measuredRows`, làm tròn 3 chữ số (ROUND_HALF_UP); 0 khi không có dòng |
| `kind` | Kiểu chiếm đa số trong các ô `filled`: `number`, `date`, `datetime`, `text`; `empty` khi `filled = 0`. Một kiểu không phải `text` chỉ được chọn khi chiếm ít nhất 90% ô `filled`; nếu không thì `text` |
| `invalid` | Số ô `filled` không thuộc `kind` (luôn 0 khi `kind` là `text` hoặc `empty`) |
| `distinct` | Số giá trị khác nhau (đã cắt khoảng trắng, phân biệt hoa/thường) |
| `unique` | `true` khi `filled > 0` và `distinct = filled` |
| `min`, `max` | Chuỗi; với `number` so theo Decimal, với `date`/`datetime` so theo thời gian; `null` cho `text`/`empty` |
| `top` | Tối đa 5 `{value, count}` giảm dần theo `count` rồi tăng dần theo `value`; chỉ có khi `distinct ≤ 50`, ngược lại `[]`. `value` cắt ở 80 ký tự |

Nhận dạng ô (trên chuỗi đã cắt khoảng trắng):
- `number`: khớp `^[+-]?\d+(\.\d+)?$`.
- `date`: khớp `^\d{4}-\d{2}-\d{2}$` và là ngày hợp lệ.
- `datetime`: khớp `^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$` và hợp lệ.
- còn lại: `text`.

## 3. Danh mục phát hiện (đóng)

| `code` | `severity` | Điều kiện | `count` | `total` | `column` |
|---|---|---|---|---|---|
| `DQ_DUPLICATE_KEY` | `high` | Cột có tên là mã (tên sau khi bỏ ký tự không phải chữ/số và đổi thường kết thúc bằng `id`, `code` hoặc `no`), `filled ≥ 2`, `distinct < filled`, và `distinct / filled ≥ 0.9` | Số dòng có giá trị xuất hiện từ 2 lần trở lên | `filled` | tên cột |
| `DQ_BLANK_ROW` | `medium` | Có dòng mà mọi ô đều rỗng | Số dòng như vậy | `measuredRows` | `null` |
| `DQ_DUPLICATE_ROW` | `medium` | Có dòng không rỗng trùng hoàn toàn với một dòng đứng trước | Số dòng lặp (không tính lần đầu) | `measuredRows` | `null` |
| `DQ_CASE_WHITESPACE_VARIANT` | `medium` | Cột `text`, `distinct ≤ 50`, có ít nhất một nhóm giá trị bằng nhau sau `casefold` và gộp khoảng trắng nhưng khác nhau về chuỗi gốc (chuỗi gốc ở đây là giá trị ô CHƯA cắt khoảng trắng) | Số dòng không mang dạng phổ biến nhất của nhóm mình (hoà thì dạng nhỏ nhất theo thứ tự chuỗi là dạng phổ biến) | `filled` | tên cột |
| `DQ_MIXED_TYPE` | `medium` | `kind` là `number`/`date`/`datetime` và `invalid > 0` | `invalid` | `filled` | tên cột |
| `DQ_MISSING_VALUE` | `medium` nếu cột là mã (định nghĩa như trên), ngược lại `low` | `0 < empty < measuredRows`, sau khi đã trừ các dòng `DQ_BLANK_ROW` khỏi `empty` và phần còn lại vẫn > 0 | Số ô rỗng không thuộc dòng trống hoàn toàn | `measuredRows − số dòng trống hoàn toàn` | tên cột |
| `DQ_DATE_AS_TEXT` | `low` | `kind = text` và `(số ô ISO ngày/ngày giờ + số ô khớp ^\d{1,2}[/.-]\d{1,2}[/.-]\d{4}([ T]\d{1,2}:\d{2}(:\d{2})?)?$) × 10 ≥ filled × 9`, đồng thời có ít nhất một ô không phải ISO (009A NQ-FR02) | Số ô ngày dạng chữ không phải ISO | `filled` | tên cột |
| `DQ_NUMBER_AS_TEXT` (009A) | `medium` | `kind = number` và có ô sai kiểu khớp mẫu số dạng chữ: xét các ô sai kiểu. Hoặc `kind = text`, số ô khớp mẫu × 10 ≥ filled × 9 và có ít nhất một ô không phải số thuần: xét mọi ô có giá trị. Mẫu số dạng chữ: bóc một ký hiệu tiền tệ đóng `₦ $ € £ ¥ ₫` (tiền tố) hoặc `₫ đ VND` (hậu tố), một dấu `+`/`-` trước hoặc sau ký hiệu, phần còn lại chỉ gồm chữ số `,` `.` và bắt đầu/kết thúc bằng chữ số; nhóm nghìn phải hợp lệ | `kind = number`: số ô sai kiểu khớp mẫu. `kind = text`: số ô khớp mẫu | `filled` | tên cột |
| `DQ_NEGATIVE_NUMBER` | `low` | `kind = number`, có ô âm và số ô âm ít hơn 50% số ô là số | Số ô âm | số ô là số | tên cột |

`numberEvidence` (009A) đếm `proofA` (`,` ngăn nghìn + `.` thập phân), `proofB` (`.` ngăn nghìn + `,` thập phân), `ambiguous` (một dấu, đúng 3 chữ số sau nó) và `neutral` (không dấu). `style = A` khi chỉ có `proofA`, `B` khi chỉ có `proofB`, `conflict` khi cả hai, `unknown` khi không có proof nào. Mọi số đếm tính tại máy trên ô đã đo; không lấy từ AI.

`Finding`:

```json
{"id": "dq_<24 hex>", "code": "…", "severity": "high|medium|low", "tableId": "tbl_…", "tableName": "…",
 "column": "… | null", "count": 0, "total": 0, "sentence": "…",
 "examples": [{"row": 1, "value": "…"}],
 "dateEvidence": {"iso": 0, "shapes": [DateShape]} | null,
 "numberEvidence": {"proofA": 0, "proofB": 0, "ambiguous": 0, "neutral": 0,
                    "style": "A | B | conflict | unknown"} | null}
```

`DateShape` (009A) = `{separator: "/" | "-" | ".", dayFirst, monthFirst, ambiguous, order: "DMY" | "MDY" | "conflict" | "unknown"}`. `dateEvidence` chỉ có trên `DQ_DATE_AS_TEXT` và `DQ_MIXED_TYPE` của cột `date`/`datetime`; `numberEvidence` chỉ có trên `DQ_NUMBER_AS_TEXT`; mọi phát hiện khác mang `null`. `shapes` có thể rỗng khi cột ngày ISO chỉ lẫn ô rác không phải ngày; khi đó không có thứ tự nào để chứng minh.

- `id = "dq_" + canonical_hash([code, tableId, column])[7:31]`.
- `examples`: tối đa 3, theo thứ tự dòng tăng dần; `row` là số thứ tự dòng dữ liệu tính từ 1; `value` là giá trị ô gốc cắt ở 80 ký tự, `""` cho dòng trống, `null` cho phát hiện mức bảng không gắn giá trị. Riêng `DQ_DUPLICATE_KEY`: lấy theo từng giá trị trùng (theo thứ tự lần xuất hiện đầu), mỗi giá trị lấy các dòng của nó tăng dần, tới khi đủ 3; giữ thứ tự chọn (đính chính 2026-11-24).
- Thứ tự `findings`: `severity` (high, medium, low), rồi `count` giảm dần, rồi `tableId`, rồi `column` (`null` trước), rồi `code`.

## 4. Câu hiển thị (`sentence`), server dựng

| `code` | Nguyên văn (`{}` là giá trị thay vào; `{pct}` = `count/total` × 100 làm tròn 1 chữ số, dấu chấm thập phân) |
|---|---|
| `DQ_DUPLICATE_KEY` | `{table}.{column}: {count} dòng có mã trùng` |
| `DQ_BLANK_ROW` | `{table}: {count} dòng trống hoàn toàn` |
| `DQ_DUPLICATE_ROW` | `{table}: {count} dòng trùng hoàn toàn với dòng khác` |
| `DQ_CASE_WHITESPACE_VARIANT` | `{table}.{column}: {count} dòng viết khác cách (chữ hoa/thường hoặc khoảng trắng)` |
| `DQ_MIXED_TYPE` | `{table}.{column}: {count} ô không cùng kiểu với phần còn lại của cột` |
| `DQ_MISSING_VALUE` | `{table}.{column}: {count} ô trống ({pct}%)` |
| `DQ_DATE_AS_TEXT` | `{table}.{column}: {count} ô ngày giờ đang ở dạng chữ` |
| `DQ_NEGATIVE_NUMBER` | `{table}.{column}: {count} số âm` |
| `DQ_NUMBER_AS_TEXT` (009A) | `{table}.{column}: {count} ô là số đang ở dạng chữ` |

## 5. Phạm vi đo và câu trên giao diện

- Tổng số ô = tổng `rowCount × số cột` của mọi bảng. Không vượt 400.000: `scope = "full"`, `measuredRows = rowCount`.
- Vượt: `N = max(1, 400000 // tổng số cột của mọi bảng)`; mỗi bảng đo `min(rowCount, N)` dòng đầu; `scope = "head"`.
- Nguồn nạp ở chế độ mẫu và không có hồ sơ toàn bộ được giữ (DQ06): `scope = "sample"`, `measuredRows` = số dòng mẫu.

| Trường hợp | Nguyên văn |
|---|---|
| Tiêu đề khối | `Chất lượng dữ liệu` |
| `scope = full` | `Đo trên toàn bộ dòng.` |
| `scope = head` | `Đo trên {N} dòng đầu mỗi bảng. Chưa thể kết luận phần còn lại không có lỗi.` |
| `scope = sample` | `Đo trên mẫu. Chưa thể kết luận dữ liệu không có lỗi.` |
| Không có phát hiện, `scope = full` | `Chưa thấy vấn đề nào theo các phép kiểm hiện có.` |
| Có phát hiện | `{n} phát hiện cần xem` |
| Tiêu đề bảng hồ sơ cột | `Cột`, `Kiểu`, `Trống`, `Khác nhau`, `Nhỏ nhất`, `Lớn nhất` |
| Nhãn kiểu | `number` → `số`, `date` → `ngày`, `datetime` → `ngày giờ`, `text` → `chữ`, `empty` → `trống` |

## 6. Giữ hồ sơ toàn bộ khi tìm khoá vượt giới hạn (DQ06)

- Trong `understand()`, hồ sơ được tính TRƯỚC tìm khoá. Nếu tìm khoá ném giới hạn (`AF_UNDERSTAND_LIMIT`) và hồ sơ có `scope` là `full` hoặc `head`, phiên giữ một bản `pendingProfile` kèm chữ ký `[(name, header, rowCount)]` của mọi bảng theo thứ tự tên.
- Ở lần `understand()` thành công kế tiếp, nếu nguồn hiện tại nạp ở chế độ mẫu và chữ ký (tính bằng `rowCount` tổng mà snapshot ghi) trùng, `dataProfile` trả ra là bản đã giữ, với `snapshotHash` của snapshot hiện tại và `profileHash` tính lại. Không trùng: bỏ bản giữ, tính hồ sơ trên mẫu.
- Mọi lần nạp nguồn mới ở chế độ `compute`, đổi workbook, phiên mới: bỏ bản giữ.

## 7. Nguyên văn sửa `AGENTS.md` (chỉ áp dụng ở 006B)

Thêm một gạch đầu dòng ngay sau dòng "Excel Analyze may send only the submitted prompt…" trong mục Product boundaries:

> Data-quality interpretation may send, only after the user grants value access for the current session and workbook, the measured column profile plus at most 100 engine-selected rows per sheet (leading rows and rows flagged by local findings), cells truncated to 256 characters, within the existing 512 KiB request ceiling. Show what is sent and the actual row count; the grant is not persisted, is revocable and is not inherited by a new session. Never send the whole workbook, local paths or file binaries. Counts and findings are computed locally; AI output is advice only and never applies a change.

## 8. Phần 006A2 và 006B

Hình dạng `planUsage`, quy tắc chéo cột (`DQ_RULE_DATE_ORDER`, `DQ_RULE_PRODUCT`) và gói/phản hồi AI được bổ sung vào file này ở task mở đầu của từng đợt (T610, T620) trước khi có code; mọi bổ sung giữ nguyên các mục 1–7.

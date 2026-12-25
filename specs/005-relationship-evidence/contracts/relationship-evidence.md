# Contract — căn cứ quan hệ và `joinUsage` (feature 005)

Mọi object đóng: key lạ là lỗi. Mọi mảng có thứ tự tất định như ghi dưới đây. Contract này bổ sung [004 contracts/model-view.md](../../004-understand-data-step/contracts/model-view.md); điều gì không nhắc ở đây thì giữ nguyên theo 004.

## 1. Vị trí

- `modelView` vẫn là khoá cấp trên của phản hồi `POST /api/assistant/understand` và `POST /api/assistant/state`. `schemaVersion` đổi từ `"1.0"` sang `"1.1"`.
- `joinUsage` là khoá mới của **mỗi thẻ nhánh** (`branches[]`) trong mọi phản hồi công khai đang trả thẻ nhánh. Không phải khoá cấp trên.
- Không route mới. Không đổi request. Không mã lỗi mới.
- Không trường nào ở đây tham gia `understandHash`, `planHash`, `planningHash`, `requestHash`, `specFingerprint`, Record, hay request gửi Codex.

## 2. `modelView.relationships[]` (1.1)

Giữ mọi trường 1.0, thêm sáu trường:

```json
{"id": "rel_…", "fromTable": "tbl_…", "fromColumns": ["customer_id"],
 "toTable": "tbl_…", "toColumns": ["customer_id"],
 "cardinality": "N:1", "status": "needs_confirm", "fanOutRisk": "none",
 "overlap": 0.925, "orphan": 3, "rowsBefore": null, "rowsAfter": null,
 "wireState": "orphan", "questionId": "q_…",
 "tier": "reference", "tierReason": null, "mirrorOf": "rel_…",
 "targetUnique": true, "nameMatch": 1.0, "typeMatch": 1.0}
```

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `tier` | `"reference"` \| `"candidate"` | Spec §6 |
| `tierReason` | `null` \| `"no_overlap"` \| `"target_not_unique"` \| `"mirror"` | `null` khi và chỉ khi `tier = "reference"` |
| `mirrorOf` | chuỗi `id` \| `null` | Spec §6.2. Có thể khác `null` cả khi `tier = "reference"` (quan hệ gốc trỏ tới chiều ngược của nó) |
| `targetUnique` | boolean | `cardinality ∈ {"N:1", "1:1"}` |
| `nameMatch` | số 0..1 | `understand.relationships[].evidence.name`; thiếu → `0` |
| `typeMatch` | số 0..1 | `understand.relationships[].evidence.type`; thiếu → `0` |

Tập quan hệ và thứ tự: đúng như `understand.relationships` (không thêm, bớt, sắp lại).

## 3. `modelView.counts` (1.1)

```json
{"tables": 6, "fact": 1, "dim": 2, "lookup": 1, "bridge": 0, "unclassified": 2,
 "relationships": 9, "referenceRelationships": 3, "candidateRelationships": 6,
 "needsConfirm": 2, "warnings": 0}
```

| Trường | Quy tắc |
|---|---|
| `referenceRelationships` | Số quan hệ `tier = "reference"` |
| `candidateRelationships` | Số quan hệ `tier = "candidate"`; `reference + candidate = relationships` |
| `needsConfirm` | Số câu hỏi `topic ∈ {"role", "grain"}` **cộng** số câu hỏi `topic = "relationship"` có `evidence[].ref` là `id` của một quan hệ `reference`. (Thay định nghĩa 004.) |

## 4. Lời hiển thị ở bước Hiểu (task pane và hộp thoại)

Dòng tiêu đề của mỗi quan hệ:

```text
<tên bảng from>.<cột from nối bằng " + "> → <tên bảng to>.<cột to nối bằng " + ">
```

Dòng căn cứ, các phần nối bằng `" · "`, theo đúng thứ tự, bỏ phần không áp dụng:

| Phần | Điều kiện | Văn bản |
|---|---|---|
| Khoá | `targetUnique` | `cột đích là khoá duy nhất của <tên bảng to>` |
| Khoá | không `targetUnique` | `cột đích không duy nhất ở <tên bảng to>` |
| Khớp | luôn | `khớp <P>% dòng của <tên bảng from>` |
| Lệch | `orphan > 0` | `<orphan> dòng không khớp` |
| Nhân dòng | `rowsBefore` và `rowsAfter` khác `null` | `nối sẽ nhân dòng: <rowsBefore> → <rowsAfter>` |
| Tên | `nameMatch = 1` | `tên cột trùng` |
| Tên | `nameMatch < 1` | `tên cột gần giống` |
| Kiểu | `typeMatch < 1` | `kiểu dữ liệu khác nhau` |
| Mẫu | `modelView.measuredOn = "sample"` | `đo trên mẫu` |

`<P>` = `Math.round(overlap * 1000) / 10`, in bằng dấu phẩy thập phân, không số 0 thừa (ví dụ `92,5`, `100`, `0`).

Nhãn lý do của ứng viên yếu, hiện ngay sau dòng tiêu đề:

| `tierReason` | Nhãn |
|---|---|
| `no_overlap` | `Ứng viên yếu: không có giá trị nào khớp` |
| `target_not_unique` | `Ứng viên yếu: cột đích không duy nhất nên không phải khoá` |
| `mirror` | `Ứng viên yếu: chiều ngược của một quan hệ theo khoá` |

Tiêu đề nhóm: `Quan hệ theo khoá (<n>)`; `Ứng viên yếu (<m>)`. Nhóm chính rỗng: `Chưa tìm thấy quan hệ theo khoá.` Nhóm ứng viên rỗng: không render `<details>`.

Tổng quan: thay cụm `<k> quan hệ` của 004 bằng `<n> quan hệ theo khoá · <m> ứng viên yếu`.

## 5. Câu hỏi quan hệ ở bước Hiểu

Câu hỏi của engine (`id`, `question`, `options`) không đổi. Bước Hiểu và hộp thoại hiển thị:

| Thành phần | Văn bản |
|---|---|
| Câu dẫn của khối Quan hệ | `Quan hệ được suy ra từ dữ liệu: hai bảng có cột trùng tên và cột bên đích là khoá duy nhất. Đây chưa phải quyết định nối cho bài toán nào; kế hoạch ở bước sau sẽ cho biết nó dùng quan hệ nào.` |
| Lời hỏi thay cho `question` | `Quan hệ này có đúng về cấu trúc không?` |
| Nhãn khi chưa trả lời | `cần xác nhận` (như 004) |

| Chuỗi `options` gốc (lưu vào `flow.answers`) | Nhãn nút | Nhãn "Đã trả lời" |
|---|---|---|
| `Xác nhận` | `Đúng` | `Đã trả lời: Đúng` |
| `Không nối` | `Sai, không được nối` | `Đã trả lời: Sai, không được nối` |
| `Cần làm rõ` | `Chưa chắc` | `Đã trả lời: Chưa chắc` |
| chuỗi khác | nguyên chuỗi | `Đã trả lời: <chuỗi>` |

Bảng nhãn chỉ áp dụng cho câu hỏi `topic = "relationship"`. Câu hỏi `role`, `grain`, `warning` hiển thị như 004.

Bước Đề bài, khi `flow.modelView` khác `null`: không render câu hỏi `topic = "relationship"`; render một dòng `Quan hệ: đã trả lời <x> / <y> mục cần xác nhận. Sửa ở bước 2. Hiểu dữ liệu.` với `y` = số câu hỏi quan hệ gắn quan hệ `reference`, `x` = số trong đó đã có câu trả lời khác rỗng. `y = 0` → không render dòng này.

## 6. `joinUsage` — hình dạng

Mảng, mỗi phần tử ứng với một bước `table.mergeTables` của kế hoạch, theo thứ tự bước trong `plan.steps`. Kế hoạch không có phép nối → `[]`.

```json
{"stepId": "stp_…", "joinKind": "leftOuter", "resolved": true,
 "leftTable": "orders", "rightTable": "customers",
 "pairs": [{"left": "customer_id", "right": "customer_id"}],
 "relationshipId": "rel_…", "direction": "forward",
 "tier": "reference", "tierReason": null, "wireState": "orphan",
 "questionId": "q_…", "answer": "Xác nhận", "verdict": "confirmed"}
```

| Trường | Quy tắc |
|---|---|
| `stepId` | `stepId` của bước nối |
| `joinKind` | `operation.parameters.joinKind` |
| `resolved` | `true` khi mọi cột khoá hai bên truy được về cột nguồn và mỗi bên thuộc đúng một nguồn (§7.1) |
| `leftTable`, `rightTable` | `modelView.tables[].name` của nguồn tương ứng; `null` khi không `resolved` |
| `pairs` | Tên cột **tại nguồn** theo thứ tự `keyPairs`; `[]` khi không `resolved` |
| `relationshipId`, `direction` | Quan hệ khớp (§7.2) và `"forward"` (trái = from) hoặc `"reverse"` (trái = to); `null` khi không khớp |
| `tier`, `tierReason`, `wireState`, `questionId` | Chép từ quan hệ khớp; `null` khi không khớp |
| `answer` | Chuỗi trả lời của `questionId` trong `answers` đã dùng để lập kế hoạch; `null` khi không có |
| `verdict` | §7.3 |

Không có giá trị ô, đường dẫn, `sourceId`, `columnId` trong `joinUsage`.

## 7. `joinUsage` — luật

### 7.1 Truy về nguồn

- Nguồn của kế hoạch: `plan.sources[]`, mỗi nguồn có `sheetName` và `columns[].{columnId, name}`.
- Một `columnId` (từ `keyPairs[].leftColumnId` / `rightColumnId`) truy được khi nó bằng `columnId` của đúng một cột trong đúng một nguồn. Tên cột tại nguồn là `name` của cột đó trong `plan.sources`, không phải tên sau khi đổi tên.
- Bên trái `resolved` khi mọi `leftColumnId` truy được và cùng một nguồn; tương tự bên phải.
- Bảng: `modelView.tables[]` có `name` bằng `sheetName` của nguồn. Không tìm thấy → không `resolved`.
- Không suy luận qua tên cột, không đoán nguồn từ `inputs`.

### 7.2 Khớp quan hệ

Với mục đã `resolved`, đặt `J` = tập cặp `(pairs[i].left, pairs[i].right)`.

- Khớp `forward` với quan hệ `r` khi `r.fromTable`/`r.toTable` là `tableId` của `leftTable`/`rightTable` và `P(r) = J`.
- Khớp `reverse` khi `r.fromTable`/`r.toTable` là `tableId` của `rightTable`/`leftTable` và `P(r) = {(b, a) : (a, b) ∈ J}`.
- Nhiều quan hệ khớp: ưu tiên `tier = "reference"`, rồi `forward`, rồi `id` nhỏ nhất theo thứ tự chuỗi.

### 7.3 `verdict` (xét theo thứ tự, dừng ở luật đầu tiên khớp)

| Thứ tự | Điều kiện | `verdict` |
|---|---|---|
| 1 | không `resolved` | `unresolved` |
| 2 | không khớp quan hệ nào | `unmeasured` |
| 3 | `answer = "Không nối"` | `rejected` |
| 4 | `answer = "Xác nhận"` | `confirmed` |
| 5 | `tier = "candidate"` | `weak` |
| 6 | `questionId = null` (quan hệ `reference`, `status = "auto"`) | `confirmed` |
| 7 | còn lại (`reference`, có câu hỏi, chưa trả lời hoặc `Cần làm rõ`) | `unconfirmed` |

## 8. Hiển thị `joinUsage` trên thẻ nhánh

Tiêu đề khối: `Quan hệ kế hoạch này dùng`. Mảng rỗng: `Kế hoạch này không nối bảng.`

Mỗi mục một dòng:

```text
<leftTable> nối <rightTable> theo <left1> = <right1>[, <left2> = <right2>…] · <nhãn verdict>
```

Mục `unresolved`: `Một phép nối theo cột trung gian · <nhãn verdict>`.

| `verdict` | Nhãn |
|---|---|
| `confirmed` (do `answer`) | `bạn đã xác nhận ở bước Hiểu dữ liệu` |
| `confirmed` (không có câu hỏi) | `quan hệ theo khoá, không cần xác nhận` |
| `unconfirmed` | `chưa xác nhận — xem lại ở bước 2. Hiểu dữ liệu` |
| `rejected` | `bạn đã chọn Sai, không được nối cho quan hệ này` |
| `weak` | nhãn lý do ở §4 theo `tierReason` |
| `unmeasured` | `không nằm trong quan hệ đã đo` |
| `unresolved` | `không truy được về cột nguồn` |

Thẻ nhánh có ít nhất một `verdict ∈ {unconfirmed, rejected, weak, unmeasured, unresolved}` hiện nhãn `Cần xem lại phép nối`. Nhãn này là lời khuyên: không khoá nút, không đổi `selectable`, không thay cổng đối soát hiện có.

## 9. Hộp thoại

Giao thức 004 §7 không đổi. `model.modelView` mang schema 1.1. Hộp thoại không nhận `joinUsage`. Hộp thoại từ chối `modelView` có `schemaVersion` khác `"1.1"` bằng trạng thái hết hiệu lực hiện có.

## 10. Nội dung nhạy cảm

- Như 004 §4. Thêm: `joinUsage` chỉ chứa tên bảng, tên cột, mã định danh và mã trạng thái.
- Không log `joinUsage`, tên bảng, tên cột.
- Contract test phải chứng minh chuỗi sentinel đặt trong ô dữ liệu của fixture không xuất hiện trong `modelView` 1.1 và `joinUsage` đã serialize, và `joinUsage` không xuất hiện trong payload planner, Spec, Record.

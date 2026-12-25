# Contract: `dataModel` 1.0, tra quan hệ ở bước Đề bài và `powerBiHandoff` 1.0 (feature 007)

Mọi giá trị do server tính; UI chỉ trình bày. Chuỗi tiếng Việt dưới đây là nguyên văn. Mọi object đóng (`additionalProperties: false`, `required` = `properties`). Schema nạp qua `core.resources`:
`assistant_data_model.schema.json`, `assistant_problem_scope.schema.json`, `assistant_fix_usage.schema.json`, `assistant_powerbi_handoff.schema.json`, `codex_problem_scope_response.schema.json`.

Chính tả: chuỗi giao diện viết `khóa` (như chuỗi hiện có của sản phẩm); văn xuôi viết `khoá`.

Không phần nào trong contract này tham gia `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`, `planHash`, `planningHash`, Spec hay Record.

## 1. `dataModel`

Đi kèm phản hồi `POST /api/assistant/understand` và `POST /api/assistant/state`, cùng chỗ với `modelView`/`dataProfile`; bị xoá cùng lúc với chúng.

```json
{
  "schemaVersion": "1.0",
  "snapshotHash": "sha256:…",
  "tables": [Table],
  "relationships": [Relationship],
  "warnings": [Warning],
  "counts": {"tables": 0, "rows": 0, "event": 0, "snapshot": 0, "lookup": 0, "bridge": 0, "unknown": 0,
             "level1": 0, "level2": 0, "level3": 0},
  "dataModelHash": "sha256:…"
}
```

`dataModelHash = canonical_hash` của mọi trường trừ chính nó. `tables` theo thứ tự `tableId`; `relationships` theo `(fromTable, toTable, fromColumns, toColumns)`; `warnings` theo `(level, count giảm dần, tableId, column, code)`.

### `Table`

```json
{
  "tableId": "tbl_…", "name": "…", "rowCount": 0, "columnCount": 0,
  "kind": "event | snapshot | lookup | bridge | unknown",
  "grain": {"keys": ["…"], "text": "…", "confidence": "high | low | user | unknown",
            "reason": "found | no_key_within_3 | budget | empty | user_confirmed"},
  "measuredOn": {"mode": "full | head", "rows": 0},
  "columns": [Column]
}
```

- `grain.text`: `Mỗi dòng ứng với một {k1} + {k2}`; `""` khi `confidence = "unknown"`.
- `measuredOn` lấy từ `dataProfile` của cùng bảng (`scope = full` → `full`; `head` → `head`). `dataModel` không được dựng trên `scope = sample`; khi chỉ có số đo mẫu thì `dataModel` là `null` và bước 2 hiện câu ở §7.

### `Column`

```json
{"name": "…", "kind": "number | date | datetime | text | empty", "suggestedKind": "datetime | date | number | null",
 "summary": "…", "flags": ["key", "candidateKey", "constant"], "warningIds": ["dw_…"]}
```

- `kind` chép từ `dataProfile`. `suggestedKind` khác `null` chỉ khi cột có `DQ_DATE_AS_TEXT` hoặc `DQ_MIXED_TYPE`.
- `summary` theo `kind`: `number` → `{min} – {max}`; `date`/`datetime` → `{min} – {max}`; `text` → `{distinct} giá trị khác nhau` (`1 giá trị` khi `distinct = 1`); `empty` → `trống`.
- `flags`: `key` cho cột thuộc `grain.keys`; `candidateKey` cho cột duy nhất không rỗng khác; `constant` khi có `DQ_CONSTANT_COLUMN`.

## 2. `Relationship` (chỉ quan hệ đạt mức `medium` trở lên)

```json
{"id": "dr_<12 hex>", "fromTable": "tbl_…", "fromColumns": ["…"], "toTable": "tbl_…", "toColumns": ["…"],
 "confidence": "high | medium", "matchRate": 0.0, "matched": 0, "total": 0, "status": "measured | unmeasured"}
```

- `id = "dr_" + canonical_hash([fromTable, toTable, fromColumns, toColumns])[7:19]`.
- `matchRate = matched / total`, làm tròn 3 chữ số (ROUND_HALF_UP); `total` là số dòng nguồn đã đo.
- `status = "unmeasured"` khi cặp vượt ngân sách đo: `matchRate`, `matched` là `null`, `confidence = "medium"`; ở bước 3 cặp này luôn ở trạng thái `ask`.
- Không có trường `confirmedByUser` ở đây; câu trả lời của người dùng nằm ở §6.

## 3. Sửa grain

`POST /api/assistant/grain` — body `{"tableId": "tbl_…", "columns": ["…"]}` (1–3 cột).

| Kết quả | Phản hồi |
|---|---|
| Tổ hợp duy nhất, không ô rỗng trên toàn bộ dòng đã đo | `dataModel` mới với `grain.confidence = "user"`, `reason = "user_confirmed"`, `kind` tính lại theo spec §6.2 |
| Không duy nhất hoặc có ô rỗng | `409 AF_GRAIN_NOT_UNIQUE` kèm `{"duplicates": n, "blanks": m}`; `dataModel` không đổi |

Câu hiển thị khi từ chối: `Tổ hợp này chưa duy nhất: {n} dòng trùng, {m} dòng trống. Chọn tổ hợp khác.`

## 4. `Warning`

```json
{"id": "dw_<24 hex>", "code": "DQ_…", "level": 1, "tableId": "tbl_…", "tableName": "…", "column": "… | null",
 "columns": ["…"], "count": 0, "total": 0, "message": "…", "fix": "…", "fixKind": "…",
 "culture": "en-GB | en-US | null", "dateEvidence": {"iso": 0, "shapes": [DateShape]} | null,
 "sourceFindingId": "dq_… | null"}
```

`DateShape` = `{separator: "/" | "-" | ".", dayFirst, monthFirst, ambiguous, order: "DMY" | "MDY" | "conflict" | "unknown"}` (009A). `culture` và `dateEvidence` là `null` với mọi cảnh báo khác; `dateEvidence` chép nguyên từ phát hiện gốc. `culture` chỉ khác `null` khi `fixKind` là `to_date`. `numberEvidence` của 009A không sao sang `Warning`; UI tra phát hiện gốc qua `sourceFindingId` trong `dataProfile`.

- Mã của 006: `message` = `sentence` của phát hiện gốc, `sourceFindingId` = id gốc. Ba mã mới: `sourceFindingId = null`. `DQ_NUMBER_AS_TEXT` (009A) cũng mang `sourceFindingId` gốc.
- `level` theo spec UD19. `DQ_MISSING_VALUE`: mức 1 khi cột là mã (định nghĩa của 006), mức 2 khi `count/total > 0.2`, còn lại mức 3.

| `code` | `message` (mã mới) | `fix` | `fixKind` |
|---|---|---|---|
| `DQ_DATE_AS_TEXT`, mọi ô khớp chỉ có ngày, đúng một dấu `/` đã chứng minh `DMY`/`MDY` | (006) | `Máy tự chuyển sang ngày trên bản sao lúc tính (đọc {ngày trước, tháng sau | tháng trước, ngày sau} theo {n} ô đã chứng minh). Dữ liệu gốc không đổi.` | `to_date`, `culture` `en-GB`/`en-US` |
| `DQ_DATE_AS_TEXT`, cột có nhiều cách viết hoặc thứ tự `conflict`/`unknown` | (006) | `Cột có nhiều cách viết ngày hoặc chưa rõ thứ tự. Hãy sửa ở cảnh báo này trước khi dùng cột.` | `none`, `culture = null` |
| `DQ_DATE_AS_TEXT`, có ô mang giờ | (006) | `Máy chưa tự chuyển được ngày giờ dạng chữ. Hãy chuyển cột sang ngày giờ ở bước Nguồn trước khi dùng cột này.` | `none` |
| `DQ_MIXED_TYPE` | (006) | `Kiểm tra các ô không cùng kiểu với phần còn lại của cột.` | `none` |
| `DQ_DUPLICATE_KEY` | (006) | `Xác định dòng đúng trước khi nối; máy sẽ cảnh báo khi phép nối nhân dòng.` | `none` |
| `DQ_MISSING_VALUE` (cột mã) | (006) | `Dòng trống mã được loại khỏi phép tính trên bản sao; số dòng bị loại được ghi trên thẻ kế hoạch.` | `drop_blank_key` |
| `DQ_MISSING_VALUE` (khác) | (006) | `Chỉ để biết.` | `none` |
| `DQ_CASE_WHITESPACE_VARIANT` | (006) | `Máy cắt khoảng trắng và đổi về chữ thường trên bản sao lúc tính.` | `trim_lower` |
| `DQ_NUMBER_AS_TEXT`, `numberEvidence.style` là `A` hoặc `B` (009A) | `{table}.{column}: {count} ô là số đang ở dạng chữ` | `Bấm "Đổi sang số" để ghi giá trị số vào đúng các ô này.` | `none`, `culture = null` |
| `DQ_NUMBER_AS_TEXT`, `style` là `unknown` hoặc `conflict` (009A) | `{table}.{column}: {count} ô là số đang ở dạng chữ` | `Máy chưa đủ căn cứ để biết dấu nào là dấu thập phân. Hãy sửa tại nguồn.` | `none`, `culture = null` |
| `DQ_RULE_PRODUCT` | (006) | `Kiểm tra công thức hoặc cột phụ phí.` | `none` |
| `DQ_RULE_DATE_ORDER` | (006) | `Kiểm tra thứ tự hai cột ngày.` | `none` |
| `DQ_NEGATIVE_NUMBER` | (006) | `Xem là trả hàng hay lỗi nhập.` | `none` |
| `DQ_DUPLICATE_ROW` | (006) | `Kiểm tra có phải nhập trùng không.` | `none` |
| `DQ_BLANK_ROW` | (006) | `Dòng trống hoàn toàn được bỏ qua khi tính.` | `none` |
| `DQ_DISCOUNT_OVER_TOTAL` (nguồn: một phát hiện `DQ_RULE_PRODUCT` của 006 có bốn cột `[C, A, B, D]`; `column` = `D`; đếm dòng đủ dữ liệu có `D > A × B`; `total` = số dòng đủ dữ liệu) | `{table}.{column}: {count} dòng có giảm giá lớn hơn giá trị trước giảm` | `Kiểm tra đơn vị hoặc nhập liệu sai.` | `none` |
| `DQ_CONSTANT_COLUMN` | `{table}.{column} là cột hằng số, không dùng phân tích được` | `Có thể bỏ qua cột này.` | `none` |
| `DQ_OUTLIER` | `{table}.{column}: {count} giá trị bất thường` | `Chỉ để biết.` | `none` |

Chủ repo chốt 2026-11-24: chỉ ba `fixKind` tự động là `to_date`, `trim_lower`, `drop_blank_key`; chuyển ngày giờ dạng chữ không tự động. Ba bước này ứng với phép đã có trong catalog Typed (`table.changeTypes` có culture, `text.trim` + `text.lower`, `table.filterRows`); không mở rộng catalog.

Cách thực hiện: request lập kế hoạch của phiên có `problemScope` mang thêm `requiredFixes` (danh sách `{table, column, fixKind}`; mục `to_date` mang thêm `culture` `en-GB`/`en-US`, mục khác không có khóa này, 009A). Mỗi thẻ nhánh có thêm khối dẫn xuất `fixUsage`: với từng mục `requiredFixes`, `verdict = applied` khi kế hoạch có bước tương ứng trên đúng cột nguồn (luật nhận dạng từng loại ở tasks.md T724; `to_date` còn phải khớp đúng `culture`), `missing` khi không có, `unresolved` khi không truy được cột. Có mục `missing`/`unresolved` → thẻ mang nhãn `Cần xem lại bước sửa định dạng`; không khoá nút nào. `drop_blank_key` `applied` kèm số dòng bị loại. `fixUsage` không tham gia `planHash`/`planningHash`/Spec/Record, cùng quy ước với `joinUsage`. Mục `drop_blank_key` chỉ được đưa vào `requiredFixes` khi sổ quyết định có lựa chọn `drop_rows` cho đúng cảnh báo đó (010).

`fixKind` khác `none` cũng là nguồn của `powerBiHandoff.typeFixes` (§8).

## 5. Xác định phạm vi bài toán (lần gọi AI thứ nhất)

`POST /api/assistant/problem-scope` — body `{"prompt": "…"}`. Yêu cầu stage `understood`, `planning` hoặc `branched`, `dataModel` khác `null`, slot Codex rảnh (fail-fast như hiện có). Gọi lại khi đã có kế hoạch thì kế hoạch bị huỷ.

Gói gửi Codex (allowlist đóng):

```json
{"prompt": "…",
 "tables": [{"name": "…", "kind": "…", "rowCount": 0, "grain": ["…"],
             "columns": [{"name": "…", "kind": "…", "pendingFix": false}]}],
 "relationships": [{"from": "bảng.cột", "to": "bảng.cột", "confidence": "high | medium"}]}
```

`kind` là `suggestedKind` nếu khác `null`; ngược lại `number` khi cột có `DQ_NUMBER_AS_TEXT`; ngược lại kiểu hiện tại. `pendingFix = true` khi cột có ít nhất một cảnh báo mức 1 (009A/010). Tối đa 200 cột mỗi bảng; tổng không quá 64 KiB, vượt thì trả `REQUEST_LIMIT`, không cắt âm thầm.

Phản hồi Codex (schema đóng): `{"metric": "≤ 120 ký tự", "uses": [{"table": "…", "column": "…"}], "cardHints": [{"type": "…", "table": "…", "column": "… | null"}] | null}`, tối đa 40 `uses` và 20 `cardHints` (011). `cardHints` là trường tùy chọn-null trong schema Codex (schema đóng vẫn bắt buộc mọi khóa); `type ∈ {missing_link, negative, zero, formula, blank_number}`. Gợi ý trỏ tới bảng/cột không tồn tại, loại lạ, cột ngoài `uses` (với `negative`/`formula`: bảng ngoài `uses`) hoặc trùng bị bỏ; gợi ý chỉ nới điều kiện tạo thẻ, không tạo thẻ khi không có bằng chứng đo được.

Phản hồi của route:

```json
{"problemScope": {"prompt": "…", "metric": "…", "uses": [{"tableId": "tbl_…", "table": "…", "column": "…"}],
                  "dropped": 0, "joins": [JoinLookup], "warnings": ["dw_…"],
                  "extraWarnings": [{"code": "DW_SNAPSHOT_SUM", "level": 1, "tableId": "tbl_…", "tableName": "…", "message": "…"}],
                  "origin": "ai | manual", "cardHints": [{"type": "…", "table": "…", "column": "… | null"}],
                  "scopeHash": "sha256:…"}}
```

- Mục có bảng/cột không tồn tại bị loại và đếm vào `dropped`; trùng giữ mục đầu.
- `uses` rỗng sau khi lọc: route trả 200 với `problemScope: null`. Codex vắng/lỗi/timeout/sai schema: route trả lỗi HTTP với mã `CODEX_*` hiện có (handler trung tâm xử lý), phiên không đổi và `problemScope` vẫn là `null`. Cả hai trường hợp UI hiện `Chưa xác định được bảng và cột của bài toán.` và mở thẳng nút `Lập kế hoạch`. Riêng `COORDINATOR_BUSY` không phải thất bại: UI hiện thông báo bận hiện có và người dùng bấm lại.
- `warnings`: id các cảnh báo mức 1–2 có `columns` giao với `uses`, theo thứ tự `dataModel.warnings`.
- `extraWarnings`: một mục `DW_SNAPSHOT_SUM` (mức 1) cho mỗi bảng `snapshot` hoặc bảng grain `unknown` mà `uses` chạm tới, theo thứ tự `tableId`; `message`: `{table} có thể là số chụp theo ngày; cộng dồn qua các ngày sẽ sai.` UI hiện `extraWarnings` trước `warnings`.
- `problemScope` gắn `snapshotHash` và `dataModelHash`; một trong hai đổi thì bị xoá.
- `cardHints` là danh sách đã lọc (có thể rỗng); phạm vi do người dùng chọn có `cardHints: []`. `scopeHash` không gồm `cardHints`.

## 6. `JoinLookup` và câu trả lời

Bảng gốc là bảng `event`/`snapshot` có nhiều cột trong `uses` nhất; không có bảng loại đó trong `uses` thì lấy bảng có nhiều cột trong `uses` nhất (hoà: nhiều dòng hơn, rồi `tableId` nhỏ hơn). Mỗi bảng khác trong `uses`, theo thứ tự `tableId`, sinh một `JoinLookup` từ bảng gốc tới nó. Sau khi tính xong, bỏ các `JoinLookup` có đích là bảng trung gian của đường duy nhất thuộc một `JoinLookup` khác ở trạng thái `info`/`ask`.

```json
{"key": "jl_<12 hex>", "fromTable": "tbl_…", "toTable": "tbl_…",
 "state": "info | ask | choose | manual",
 "paths": [{"pathId": "jp_<12 hex>", "hops": ["dr_…"], "via": ["tbl_…"], "confidence": "high | medium", "matchRate": 0.0}],
 "answer": Answer}
```

- `key = "jl_" + canonical_hash([fromTable, toTable])[7:19]`; `pathId` băm danh sách `hops`.
- `paths` theo spec §6.4: chỉ các đường ngắn nhất, tối đa 3 chặng, ưu tiên đường có mọi bảng trung gian thuộc `uses`, sắp theo `matchRate` giảm dần rồi `pathId`. `manual` → `paths = []`. Mọi trạng thái đều nhận câu trả lời `manual` và `none`.

`POST /api/assistant/relationship-answer` — body `{"key": "jl_…", "answer": Answer}`:

```json
{"kind": "path", "pathId": "jp_…"}
{"kind": "none"}
{"kind": "manual", "fromColumn": "…", "toColumn": "…"}
```

- `info` có `answer` mặc định `{"kind": "path", "pathId": <đường duy nhất>, "by": "auto"}`; câu trả lời của người dùng mang `"by": "user"`.
- `manual`: server đo cặp cột trên toàn bộ dòng (logic của `POST /api/assistant/relationship-measure`, cùng body trừ `key`, dùng để xem trước). Từ chối với `409 AF_RELATIONSHIP_REJECTED` và `reason ∈ {target_not_unique, no_overlap, unmeasured}`:
  - `target_not_unique`: `{bảng}.{cột} không phải khóa duy nhất, nối sẽ nhân dòng.`
  - `no_overlap`: `Khớp 0%, không có giá trị chung.`
  - `unmeasured`: `Chưa đo được cặp cột này trong giới hạn tính toán.`
- Câu trả lời lưu trong phiên theo `(snapshotHash, key, pathId hoặc "manual"/"none")`. Đề bài sau có `JoinLookup` cùng `key` và đường đã trả lời vẫn hợp lệ → `state = "info"` với câu trả lời đã lưu, không hỏi lại. Với `choose`, lựa chọn đường được lưu theo `(key, scopeHash)`: cùng cặp bảng ở đề bài khác vẫn được hỏi lại vì nghĩa có thể khác.
- Đổi câu trả lời khi đã có kế hoạch: server huỷ kế hoạch và kết quả nhánh, đưa stage về `understood`; task pane gọi `flowInvalidatePlans` như khi đổi một câu trả lời hiện có.

Dòng căn cứ:

| Trạng thái | Nguyên văn |
|---|---|
| `info`, một chặng | `Tin cậy cao · khớp {pct}% trên toàn bộ dòng · phía đích là khóa duy nhất.` |
| `info`, nhiều chặng | `Tin cậy cao · khớp {pct}% trên toàn bộ dòng (tính cho cả chuỗi) · mỗi chặng đều đi về phía khóa duy nhất nên không nhân dòng.` |
| `ask` | `Tin cậy {cao\|trung bình} · khớp {pct}% trên toàn bộ dòng ({n} dòng không tìm thấy mã) · phía đích là khóa duy nhất.` |
| đã trả lời | `Bạn đã trả lời trong phiên này — không hỏi lại.` |
| `measuredOn.mode = head` | thay `trên toàn bộ dòng` bằng `ước lượng trên {n} dòng đầu` |

`{pct}` = `matchRate × 100`, tối đa 1 chữ số thập phân, bỏ `.0`.

Request lập kế hoạch hiện có nhận thêm khối ngữ cảnh `confirmedJoins` (danh sách chặng `from`/`to` của mọi `JoinLookup` có `answer.kind ≠ "none"` và danh sách cặp bảng `none`). Từ 011, request còn mang `businessDecisions`: `[{"type", "table", "column", "choice"}]` cho mọi thẻ đã quyết của phạm vi (không ghi chú, không số); `choice` là id phương án, với `other` là id phương án không đổi dữ liệu tương ứng. `draftInputs` ghi `businessDecisions`; `requestHash` của phiên có phạm vi gồm cả `businessDecisions`. Câu trả lời dạng chữ của câu hỏi cũ không còn được gửi: `plan_draft` từ chối `answers` khác rỗng với `INVALID_REQUEST` khi phiên có `dataModel`; phiên chỉ có số đo mẫu giữ hành vi cũ. Chủ repo chốt 2026-11-24: với phiên có `problemScope`, `requestHash = canonical_hash({goal, answers, confirmedJoins, requiredFixes})`, nên đổi câu trả lời quan hệ hoặc chọn đường khác làm kế hoạch tự mất hiệu lực theo cơ chế hiện có. Phiên không có `problemScope` giữ công thức `requestHash` và request cũ byte-đối-byte.

Chủ repo chốt 2026-11-24 (D15): với phiên có `problemScope`, khối `understand` trong request gửi planner được dựng từ `dataModel`, giữ đúng allowlist trường hiện có của `_safe_understand`:

| Trường gửi | Nguồn ở phiên có `problemScope` |
|---|---|
| `relationships[].id`, `fromTable`, `toTable`, `fromColumns`, `toColumns` | `dataModel.relationships` (`status = measured`), cộng các chặng `manual` trong `confirmedJoins` |
| `relationships[].cardinality` | luôn `"N:1"` (đích là khoá duy nhất theo spec §6.3) |
| `relationships[].status` | `"auto"` khi `confidence = high`, `"needs_confirm"` khi `medium` |
| `relationships[].fanOutRisk` | `"none"` |
| `roles[].tableId`, `structural`, `confidence`, `status` | `dataModel.tables`: `event`/`snapshot` → `fact`, `lookup` → `dim`, `bridge` → `bridge`, `unknown` → bỏ qua |
| `assumptions`, `warnings` | như hiện tại, từ `understand` |

Không thêm trường mới ngoài allowlist và ngoài `confirmedJoins`/`requiredFixes`. Ở các phiên này `joinUsage` tính `verdict` trên `confirmedJoins` (đã xác nhận, `none`) và `dataModel.relationships` thay cho câu trả lời `flow.answers` của câu hỏi quan hệ cũ; tập `verdict` và hình dạng `joinUsage` không đổi (giá trị từng trường ở phiên có phạm vi: tasks.md T724).

## 7. Quyền đọc giá trị và câu trên giao diện

Hộp hỏi quyền dùng `valueAccess` của 006B, không thêm trạng thái server. Task pane giữ cờ `accessAsked` theo `snapshotHash`; cờ chưa đặt thì bước 2 và 3 bị khoá.

| Trường hợp | Nguyên văn |
|---|---|
| Câu hỏi | `Đã đọc xong {n} bảng. Cho phép AI đọc một phần giá trị dữ liệu không?` |
| Mô tả | `Nếu cho phép, khi bạn bấm "Nhờ AI giải thích" ở bước sau, máy sẽ gửi: hồ sơ cột, danh sách phát hiện, tối đa 100 dòng mỗi sheet do máy chọn (dòng đầu và dòng có vấn đề), mỗi ô tối đa 256 ký tự.` |
| Ghi chú | `Không gửi cả workbook, đường dẫn hay file. Quyền chỉ có hiệu lực trong phiên này và thu hồi được bất cứ lúc nào. Nếu không cho phép, mọi số đo và cảnh báo vẫn được tính trên máy như bình thường.` |
| Nút | `Cho phép` · `Không cho phép` |
| `dataModel = null` (chỉ có số đo mẫu) | `Chưa đo được trên toàn bộ dữ liệu. Chưa thể kết luận dữ liệu không có lỗi.` |

## 8. `powerBiHandoff`

Có trong `state` khi phiên có ít nhất một kế hoạch được tạo từ một `problemScope`. Tính lúc chiếu ra phản hồi; không lưu vào `_planning`.

```json
{
  "schemaVersion": "1.1",
  "snapshotHash": "sha256:…",
  "relationships": [{"fromTable": "…", "fromColumn": "…", "toTable": "…", "toColumn": "…",
                     "matchRate": 0.0, "origin": "auto | confirmed | manual"}],
  "kpis": [{"name": "…", "formula": "…", "grain": "…", "date_role": "…", "unit": "", "components": ["bảng.cột"],
            "confirmed_by": "user | null", "scopeHash": "sha256:…",
            "measure": {"table": "…", "column": "…", "aggregation": "sum",
                        "conditions": [{"type": "…", "column": "… | null", "choice": "…"}]} | null}],
  "typeFixes": [{"table": "…", "column": "…", "fixKind": "to_date | trim_lower | drop_blank_key",
                 "culture": "en-GB | en-US | null"}],
  "decisions": [{"type": "…", "table": "…", "column": "… | null", "choice": "…"}]
}
```

- `relationships`: mọi chặng của mọi câu trả lời `path`/`manual`, khử trùng; `origin = "auto"` cho `by: auto`, `"confirmed"` cho `path` do người dùng trả lời, `"manual"` cho cặp cột chọn tay.
- `kpis`: một mục cho mỗi `problemScope` đã có kế hoạch. `name` = `metric`; `formula` = đề bài nguyên văn; `grain` = `grain.text` của bảng gốc; `date_role` = tên cột `date`/`datetime` trong `uses` (rỗng nếu không có hoặc hơn một); `unit` luôn rỗng; `components` = `uses`; `confirmed_by = "user"` khi người dùng đã chốt một nhánh A/B của đề bài đó, ngược lại `null`. Tên trường trùng `powerbi.planning.KpiDefinition` để giai đoạn 2 nạp thẳng; trường rỗng khiến `kpi_readiness` trả `needs_clarification` đúng như mong muốn.
- `typeFixes`: mọi cảnh báo có `fixKind ≠ none` mà `columns` giao với `uses` của ít nhất một mục `kpis`. Mục `to_date` mang `culture` `en-GB`/`en-US` theo bằng chứng ngày; mục khác mang `null` (009A).
- 011: `schemaVersion` lên `"1.1"`; thêm `decisions` cấp trên (cùng hình dạng nút 1.1) và `measure` trong mỗi KPI, lấy từ cột kiểm của nhánh đã chốt và các thẻ của bảng đó; `measure` là `null` khi kế hoạch không khai cột kiểm. Trường `formula` giữ nguyên.
- Không chứa giá trị ô, đường dẫn, tên file gốc, ghi chú hay tổng tiền theo thẻ.

## 9. Mã lỗi

Mã mới: `AF_GRAIN_NOT_UNIQUE`, `AF_RELATIONSHIP_REJECTED`, `AF_SCOPE_REQUIRED`, `AF_DECISION_REQUIRED` (hai mã sau trả HTTP 409 và không có đường xác nhận rủi ro). 011 thêm `AF_DECISION_MISMATCH` (409, kế hoạch lệch số đối chứng theo quyết định; không có tham số nào vượt qua) và `AF_ASSUMPTION_REVIEW_REQUIRED` (409, còn giả định chưa được chấp nhận hoặc có giả định bị từ chối). Route mới của 011: `POST /api/assistant/assumption-review` — body đúng `{"planningHash", "index", "verdict"}` với `verdict ∈ {accepted, rejected}`. Mọi trường hợp khác dùng mã hiện có (`AF_STAGE_INVALID`, `INVALID_REQUEST`, `REQUEST_LIMIT`, `CODEX_FAILED`, `COORDINATOR_BUSY`). Các route (`grain`, `problem-scope`, `relationship-measure`, `relationship-answer`, `decision`, `assumption-review`) đăng ký qua cơ chế authorization và slot trung tâm hiện có.

## 10. Nguyên văn sửa `AGENTS.md` cho 009A

Feature 009A adds two deterministic in-place corrections under the same guards, each authorized by one explicit click on its own warning and run locally with no Codex call and no value-access grant: converting cells recognised as numbers stored as text when the column's separator style is proven, and rewriting case/whitespace variants to the most frequent spelling of their group.

## 11. Nguyên văn sửa `AGENTS.md` cho 010

Feature 010 lets the user state the day/month order or the thousands/decimal separator for one column whose measured evidence is conflicting or unknown; the same deterministic in-place correction then applies the stated rule under the same guards, with no Codex call and no value-access grant.

# Hợp đồng 017 · Quy tắc làm sạch bổ sung

[spec](../spec.md) · [plan](../plan.md)

**Thiết kế cập nhật 2026-12-21** theo [quyết định mục 3](../spec.md) về P1-B, H05 và K5. Chỉ áp dụng thay đổi này cho 017 sau 019F.

## 0. Quy ước chung

- **K5.notices12/13** kiểm đúng tập trường cũ cộng `keyMatchIfNormalised`, `textClean` và `autoTrim`. Tính độc lập nội dung ba khối, kiểm cả danh sách rỗng. Không bỏ kiểm trường thừa hoặc thiếu. Với 019 thuần, tiếp tục kiểm hợp đồng cũ.
- Trong `textClean`, tính U+200B và U+FEFF vào `byKind.control`, giữ các ký tự định dạng khác. Dùng cùng phép làm sạch khi đo, xem trước và ghi.

- Như 013 mục 0: `scanId` sai hoặc cũ → `LD_JOB_UNKNOWN`; mỗi phiên một việc nền (`LD_SCAN_BUSY`); file nguồn đổi → `LD_SOURCE_CHANGED`.
- Không phản hồi nào chứa đường dẫn tuyệt đối. Không lệnh **mới** nào của đợt này gọi adapter AI; lệnh `grouping/*` của 013 giữ nguyên dạng gói, giới hạn 200 giá trị và điều kiện gửi; nội dung gói có thể gộp từ nhiều bảng (LD-FR122).
- Fixture mới: `F017-K` (khoá), `F017-N` (số), `F017-T` (chữ, cột trùng tên). Bộ kiểm tự tính mọi giá trị mong đợi; không chép số từ code.

## Bước 3 (bổ sung) · Khối `notices` của `scan/result`

```json
{"keyMatchIfNormalised": [
   {"fromTable": "ban_hang", "fromColumn": "Ma_khach", "toTable": "khach_hang",
    "unmatchedRows": 410, "matchIfDefault": 380, "matchIfLeadingZeros": 395}],
 "textClean": [
   {"table": "khach_hang", "column": "Ten", "cells": 1200,
    "byKind": {"innerSpace": 250, "specialSpace": 40, "control": 10}}],
 "autoTrim": [{"table": "ban_hang", "cells": 900}]}
```

- `unmatchedRows`: số dòng có mã không trống không có trong cột đích, so trên giá trị **đã cắt đầu/cuối**, tức đúng phép so của `matchRate` hiện có (LD-D89 làm file sạch khớp với phép so này).
- `matchIfDefault`: trong số đó, số dòng khớp sau phép mặc định (gộp khoảng trắng, không phân biệt hoa/thường) áp cho **cả hai phía**. `matchIfLeadingZeros`: thêm bỏ số 0 đầu (LD-D61).
- `autoTrim`: với mỗi bảng có ít nhất một ô chữ khác đi sau khi cắt đầu/cuối, số ô đó (LD-FR118). Phép cắt là đúng phép lượt A đang dùng trước khi đo.
- Chỉ liệt kê quan hệ có `matchIfDefault` hoặc `matchIfLeadingZeros` lớn hơn 0; chỉ liệt kê cột chữ không phải khoá có `cells` lớn hơn 0. Một ô đếm một lần trong `cells`, có thể có mặt ở nhiều loại trong `byKind`. `textClean` đếm trên giá trị đã cắt đầu/cuối.
- Mọi trường cũ của `scan/result` (gồm `matchRate`, `notices` cũ, `samplePlan`) **giống hệt** trước đợt này.

## Bước 4b · Chuẩn hoá khoá

| Lệnh | Thân | Trả về |
| --- | --- | --- |
| `keys/list` | `{scanId}` | `{"rules": [...]}`: các quy tắc khoá, gồm đề xuất tự sinh từ `keyMatchIfNormalised` ở lần gọi đầu |
| `keys/propose` | `{scanId, column}` | Quy tắc khoá mới ở `proposed` cho một cột khoá bất kỳ đang tham gia quan hệ |
| `keys/edit` | `{ruleId, ops}` | Quy tắc sau sửa, kèm `preview` tính lại; quy tắc đã duyệt trở về `proposed` |
| `keys/approve` | `{ruleId}` | Quy tắc ở `approved`; kèm `duplicates` nếu phía "một" có lặp |
| `keys/remove` | `{ruleId}` | `{"removed": true}` |

Một quy tắc khoá:

```json
{"ruleId": "rule_…", "kind": "key_normalise", "table": null, "groupId": null,
 "params": {"column": "Ma_khach", "ops": ["collapse", "upper"]},
 "appliesTo": ["ban_hang", "khach_hang"], "state": "proposed", "needs": [],
 "preview": {"matchRateBefore": "0.995", "matchRateAfter": "0.99975",
             "oneSide": [{"table": "khach_hang", "distinctBefore": 40000, "distinctAfter": 39999,
                          "duplicateValues": 1, "duplicateRows": 2}],
             "examples": [{"from": "kh001", "to": "KH001"}]}}
```

- `ops` là tập con của `collapse`, `upper` | `lower` (không cả hai), `leadingZeros`; máy luôn áp theo thứ tự `collapse → upper/lower → leadingZeros` bất kể thứ tự gửi, trên giá trị đã cắt đầu/cuối (LD-D89). `ops` rỗng hoặc có `trim`: `LD_RULE_INVALID`.
- `leadingZeros` chỉ đổi giá trị toàn chữ số; toàn số 0 thành `0`.
- `oneSide` đọc nhẹ cột khoá của bảng phía "một" (plan R3); bảng phía "một" lớn hơn 5.000.000 dòng không có ở bộ hợp lệ nên không cần giới hạn riêng.
- Bước 4b cảnh báo nếu khoá phía “một” sau các phép đã chọn còn trùng theo phép so ở bước 9. Cảnh báo không cản duyệt theo LD-D67.
- Khi `duplicateValues` > 0, `keys/approve` thêm vào `duplicateKeys` của phiên một mục `{"tableId", "columns": [column], "origin": "keyRule", "ruleId", "identicalRows", "differentRows"}`. Phân biệt mục theo `tableId`, nguồn phát hiện và `columns`. Giữ ba lựa chọn LD-D04 cho từng mục. Bỏ hoặc sửa quy tắc chỉ xoá mục và quyết định của quy tắc đó. Kiểm trường hợp cùng bảng có mục lượt A và mục `keyRule` trên cột khác.
- `cards/start`: còn quy tắc khoá `proposed` → `LD_KEY_RULES_PENDING`; còn mục `origin: "keyRule"` chưa quyết → `LD_DUPLICATE_PENDING`.
- Sửa, xoá, duyệt quy tắc khoá sau khi lượt B đã chạy: bỏ thẻ, quyết định thẻ, quy tắc bước 6, bài toán và kết quả lượt C của `scanId` (giống chạy lại `cards/start` ở 013).

**Lỗi:** `LD_RULE_INVALID`, `LD_KEY_NOT_RELATED` (cột không tham gia quan hệ nào), `LD_KEY_RULE_EXISTS` (đã có quy tắc khoá cho cột này), `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `INVALID_REQUEST`.

**Kiểm K4b:** trên `F017-K`, `matchIfDefault` và `matchIfLeadingZeros` bằng số bộ kiểm tự tính; `autoTrim` bằng số bộ kiểm tự tính và `KH001 ` không nằm trong `unmatchedRows`; mọi trường cũ của `scan/result` giống hệt khi chạy trên `F012-S`. Duyệt `["collapse","upper"]`: `preview.oneSide` báo đúng 1 giá trị lặp (`KH001`/`kh001`); có mục `origin: "keyRule"`; `cards/start` trả `LD_DUPLICATE_PENDING` tới khi quyết; `keep_all` giữ số dòng. `ops` `["upper","lower"]`: `LD_RULE_INVALID`. Sửa quy tắc sau lượt B: `cards/result` cũ trả `LD_JOB_UNKNOWN`.

## Bước 5 (bổ sung) · Lượt B

- Áp quy tắc khoá đã duyệt lên cột khoá của mọi bảng trong `appliesTo` trước khi đếm ô trống và trước khi xét khớp.
- `cards/result` thêm `relationships: [{fromTable, fromColumn, toTable, matchRateRaw, matchRateNormalised}]`; `matchRateNormalised` vắng khi cột không có quy tắc khoá.

**Kiểm K5.key.** Trên `F017-K`, đối chiếu `matchRateNormalised` và `unmatchedRows` trong bằng chứng thẻ với số đo độc lập từng quan hệ sau chuẩn hoá. `unmatchedRows` chỉ đếm dòng có mã không trống nhưng không có trong cột đích. Số ô trống trên cùng tập dòng không đổi. Không có quy tắc khoá thì `cards/result` giống 013 ngoài trường mới.

## Bước 6 (bổ sung) · Ba loại quy tắc mới và áp nhiều bảng

### Danh mục quy tắc (đóng, 6 loại)

| `kind` | Tham số | Tác dụng trên một ô |
| --- | --- | --- |
| `date_normalise`, `replace_values`, `lookup_column` | Như 013 | Như 013 |
| `key_normalise` | Như bước 4b | Như bước 4b; chỉ tạo ở bước 4b, `rules/propose` từ chối (`LD_RULE_INVALID`) |
| `number_normalise` | `column`; `thousands`: `"."`, `","`, `" "` hoặc `""`; `decimal`: `"."` hoặc `","`; khác `thousands`; `separatorSource`: `"column"` (người dùng chọn riêng), `"evidence"` (kiểu đã chứng minh của cột) hoặc `"set"` (cài đặt của bộ file) | Bỏ một ký hiệu tiền tệ/đơn vị theo bảng dưới, rồi ô đọc được thành số theo hai dấu đã chọn (dấu âm đầu hoặc trong ngoặc đơn) thì ghi dạng chuẩn: không dấu hàng nghìn, dấu chấm thập phân, bỏ số 0 thừa ở phần thập phân. Ô khác giữ nguyên, đếm chưa xử lý |
| `text_clean` | `column` | Đổi tab, khoảng trắng không ngắt dòng và các khoảng trắng Unicode khác thành dấu cách; bỏ ký tự điều khiển; gộp dấu cách liên tiếp; cắt lại đầu cuối nếu việc bỏ ký tự làm lộ dấu cách ở mép. Ô thành rỗng được coi là ô trống |

**Ký hiệu tiền tệ và đơn vị (LD-D63, LD-FR120).** Một ô được bỏ **đúng một** ký hiệu, ở đầu hoặc ở cuối:

| Vị trí | Ký hiệu nhận | Ví dụ nhận | Ví dụ không nhận (giữ nguyên, đếm chưa xử lý) |
| --- | --- | --- | --- |
| Đầu hoặc cuối, sát số hoặc cách một dấu cách | Một ký tự trong `đ ₫ $ € £ ¥` | `$2.500`, `1.000 đ`, `1000₫` | `$ $5` |
| Cuối, sát số hoặc cách một dấu cách | Một chuỗi 1–10 ký tự bắt đầu bằng chữ cái (gồm chữ có dấu), sau các chữ cái có thể có chữ số | `5 kg`, `1.000 VND`, `12cái`, `10 m2` | `5 kg net`, `10 2m` |
| Đầu, **cách** số một dấu cách | Một chuỗi 1–10 chữ cái | `USD 20` | `KH001`, `USD20` |

- Ô có `%` ở bất kỳ đâu không thuộc phép này: giữ nguyên, đếm chưa xử lý.
- `preview` và `clean/result.rules[]` của quy tắc thêm `strippedUnits: [{"unit": "đ", "cells": 900}, {"unit": "$", "cells": 12}]` (so ký hiệu không phân biệt hoa/thường, hiện theo dạng gặp nhiều nhất) và `mixedUnits: true` khi có từ hai ký hiệu trở lên. `mixedUnits` không chặn duyệt.
- **Cột đơn vị (LD-FR123).** `params` nhận thêm `unitColumn: true|false`. Đề xuất đặt `true` khi `mixedUnits`, `false` khi chỉ có một ký hiệu; không có ký hiệu nào thì trường vắng và gửi `true` → `LD_RULE_INVALID`. Khi `true`, quy tắc tạo cột `<cột>_don_vi` ngay sau cột gốc: ký hiệu đã tách của ô đúng như trong nguồn, trống khi ô không có ký hiệu hoặc chưa xử lý. `preview.unitColumn` trả tên cột sẽ tạo. Tên trùng một cột của bảng hoặc một cột do quy tắc khác tạo → `needs: ["unitColumnName"]` và `rules/approve` trả `LD_RULE_INCOMPLETE` tới khi tắt tuỳ chọn. Cột đơn vị có kiểu `text` trong `schema.json`, vào `rulesHash` qua `params`, và không qua bước ô trống thành `N/A`.

**Kiểu viết số của bộ file (LD-D64, LD-FR119).**

| Lệnh | Thân | Trả về |
| --- | --- | --- |
| `number-style/get` | `{scanId}` | `{"thousands", "decimal", "source": "evidence"|"user"|null, "evidence": {"columnsDotThousands": 3, "columnsCommaThousands": 0, "columnsConflict": 1, "csvDelimiters": [";"]}}` |
| `number-style/set` | `{scanId, thousands, decimal}` | Cài đặt mới với `source: "user"`, kèm `rulesReset: [ruleId…]` |

- Điền sẵn (`source: "evidence"`): mọi cột có `number_evidence.style` đã chứng minh cùng một kiểu → kiểu đó; không cột nào được chứng minh và mọi file CSV của bộ ngăn cột bằng `;` → hàng nghìn `"."`, thập phân `","`; còn lại `thousands`/`decimal` là `null`.
- `number-style/set` đưa mọi quy tắc `number_normalise` có `separatorSource: "set"` về `proposed` với tham số và `preview` tính lại; quy tắc `"column"` và `"evidence"` không đổi.
- Cài đặt không vào `rulesHash` (tham số đã giải ra nằm trong từng quy tắc) và không có trong gói gửi AI nào.

- `number_normalise` đề xuất từ `DQ_NUMBER_AS_TEXT`: `number_evidence.style` đã chứng minh điền sẵn `thousands`/`decimal` với `separatorSource: "evidence"`, kèm `differsFromSet: true` khi khác cài đặt của bộ file; `conflict` hoặc `unknown` lấy cài đặt của bộ file (`"set"`); cài đặt còn trống thì `needs: ["separators"]`. `rules/approve` khi còn `needs`: `LD_RULE_INCOMPLETE`.
- `text_clean` đề xuất từ mục `notices.textClean`; cột khoá → `LD_RULE_INVALID` (dùng bước 4b).
- `schema.json`: cột có `number_normalise` mà lượt C không còn ô chưa xử lý thì kiểu `number`; còn thì `text`, và `clean/result.rules[].typeKept` là `"text"` kèm `reason: "unhandled"`.

### Áp nhiều bảng

- `rules/propose` và `rules/list` thêm cho mỗi quy tắc loại `date_normalise`, `replace_values`, `number_normalise`, `text_clean`: `sameName: [{"table", "applicable": true|false, "reason": null|"kind"|"evidence"|"exists"}]`. So tên cột bằng hàm chuẩn hoá tên của thư viện quy tắc.
- Mỗi mục `sameName` có `applicable: true` kèm `proposal` (tham số máy đề xuất cho bảng đó) và `preview` của bảng đó: số dòng đổi và `examples` tối đa 3 cặp `{from, to}` lấy từ chính bảng đó (LD-FR121).
- `POST /api/large/rules/group-apply` với `{ruleId, tables: [{"table", "choice": "proposal"|"custom"|"keep", "params"?}]}`: `proposal` dùng đề xuất của máy; `custom` dùng `params` của riêng bảng đó (cùng `kind`, hợp lệ theo danh mục; sai → `LD_RULE_INVALID`, không quy tắc nào được tạo); `keep` không tạo quy tắc cho bảng đó. Trả các quy tắc anh em ở `proposed`, cùng `groupId` (gán cho cả quy tắc gốc), mỗi quy tắc có `preview` riêng. Với `replace_values`, `map` của bảng anh em chỉ giữ khoá có trong cột của bảng đó; `map` rỗng sau lọc → bảng đó `applicable: false`, `reason: "evidence"`.
- `POST /api/large/rules/group-approve` với `{groupId}`: duyệt mọi quy tắc trong nhóm; có quy tắc còn `needs` → `LD_RULE_INCOMPLETE`, không quy tắc nào được duyệt.
- `rules/edit`, `rules/remove` thêm `scope`: `"rule"` hoặc `"group"`; quy tắc có `groupId` mà thiếu `scope` → `LD_GROUP_SCOPE_REQUIRED`. `scope: "group"` của `rules/edit` chỉ nhận tham số chung (không nhận `map` của `replace_values`: `LD_RULE_INVALID`).
- `rulesHash` không tính `groupId`: nhóm chỉ là cách thao tác, không đổi kết quả (hai bộ quy tắc giống nhau ngoài `groupId` có cùng hash).

- **Gộp nhóm bằng AI cho cột trùng tên (LD-FR122).** Lệnh mở gộp nhóm của 013 trả thêm `sameName` cho cột được chọn (`reason: "kind"` cho bảng có cột không phải kiểu chữ) và nhận thêm `tables: [..]` tuỳ chọn: các bảng khác có cột trùng tên mà người dùng chọn gộp chung. Vắng `tables` hoặc rỗng: chỉ dùng bảng gốc. Có `tables`: `counts` là tổng số dòng của từng giá trị qua bảng gốc và các bảng trong `tables`; gói vẫn do `build_package` dựng, dạng `{column, distinct, values: [{value, rows}]}`, không có tên bảng; quá 200 giá trị sau khi gộp → `LD_GROUPING_TOO_MANY`, adapter AI không bị gọi. Bảng trong `tables` không có cột đó hoặc `applicable: false` → `INVALID_REQUEST`. Một lần gọi adapter cho cả nhóm. Duyệt bảng tra tạo cho **mỗi bảng** một quy tắc bảng tra cùng `groupId`, cùng nội dung bảng tra; `preview` của từng quy tắc có `assignedRows` và `unassignedRows` của bảng đó. `rules/edit` với `scope: "group"` nhận bảng tra mới cho cả nhóm; `scope: "rule"` tách quy tắc đó khỏi nhóm (`groupId` thành `null`) rồi mới sửa.
- **Gộp tại chỗ trước khi gửi (LD-FR124).** Áp cho mọi lần gọi `grouping/disclosure` và `grouping/propose`, một bảng hay nhiều bảng. Sau khi có `counts` (đã cộng qua các bảng nếu có `tables`), máy gom các giá trị theo `spelling_key` (hàm của `notices.py` mà `propose_replace_map` đang dùng). Mỗi nhóm góp **một** mục vào `counts` gửi đi: khoá là cách viết nhiều dòng nhất (bằng nhau thì theo thứ tự chuỗi), `rows` là tổng của nhóm. `build_package` và giới hạn 200 chạy trên `counts` đã gom. Phản hồi của `grouping/disclosure` và `grouping/propose` thêm `localMerged` (số giá trị gốc không gửi); gói gửi adapter **không** có trường này. `check_response` chạy trên `counts` đã gom; sau đó mỗi giá trị gốc nhận `group` của giá trị đại diện. Mỗi dòng duyệt thêm `source`: `"ai"` (giá trị đại diện AI đã gán), `"local"` (biến thể theo giá trị đại diện), `"user"` (người dùng đổi `group` qua `grouping/review`), `null` (chưa gán). `grouping/review` vẫn nhận mọi giá trị gốc, mỗi giá trị đúng một lần.

**Lỗi mới:** `LD_GROUP_SCOPE_REQUIRED`. Các lỗi của 013 giữ nguyên.

**Kiểm K6.num / K6.text / K6.group:** `F017-N`: cột `1.234,5` có `style` đã chứng minh → điền sẵn, duyệt được, file sạch `1234.5`, `controlTotals` bằng tổng bộ kiểm tự tính; cột `conflict` khi cài đặt bộ file còn trống → `LD_RULE_INCOMPLETE`; sau `number-style/set` thì duyệt được và đọc theo cài đặt; đổi cài đặt đưa đúng các quy tắc `"set"` về `proposed`. `1.000 đ`, `$2.500,5`, `5 kg`, `USD 20`, `10 m2` thành `1000`, `2500.5`, `5`, `20`, `10`; `12%`, `KH001`, `USD20` giữ nguyên, đếm chưa xử lý, cột giữ `text`; `strippedUnits` và `mixedUnits` bằng số bộ kiểm tự tính. `unitColumn` được đề xuất `true`; bật thì file sạch có cột `<cột>_don_vi` với `đ`, `$`, `kg`, `USD`, `m2` và trống ở ba ô chưa xử lý; tắt thì không có cột đó; tên cột trùng → `LD_RULE_INCOMPLETE`. `F017-T`: `byKind` đúng; file sạch không còn ký tự điều khiển, khoảng trắng đặc biệt; hoa/thường, dấu tiếng Việt không đổi; `text_clean` chạy trước `replace_values`. `Vung` ở 3 bảng (một bảng kiểu số): `sameName` có 2 bảng `applicable` và 1 bảng `reason: "kind"`; `group-apply` tạo 2 quy tắc anh em; `map` mỗi bảng chỉ chứa giá trị có thật; `rules/remove` thiếu `scope` → `LD_GROUP_SCOPE_REQUIRED`; mỗi bảng `applicable` có tối đa 3 ví dụ của chính nó; `choice: "custom"` chỉ đổi quy tắc của bảng đó; `choice: "keep"` không tạo quy tắc. Gộp nhóm AI cho `Vung` với `tables` gồm 1 bảng khác: bộ trả lời AI giả nhận đúng 1 lần gọi; gói đúng dạng của 013, không có tên bảng hay `groupId`, `rows` của mỗi giá trị bằng tổng hai bảng do bộ kiểm tự tính; hai quy tắc sinh ra cùng `groupId` và cùng bảng tra; cùng giá trị gốc có cùng nhóm trong hai file sạch; `assignedRows`/`unassignedRows` từng bảng đúng. Vắng `tables` trên cột không có biến thể cách viết: gói giống hệt từng byte gói của K6 hiện có. Cột có `Hà Nội`, `ha noi`, `Ha Noi`, `HN`: gói có đúng 2 giá trị (`Hà Nội` với tổng số dòng của ba biến thể, và `HN`), `localMerged` là 2, AI giả không nhận `ha noi` hay `Ha Noi`; sau phản hồi ba biến thể cùng nhóm, hai dòng `source: "local"`; `grouping/review` đổi nhóm của `ha noi` chỉ đổi dòng đó và `source` thành `"user"`. 230 giá trị gốc thành 180 nhóm biến thể: được gửi; 201 nhóm: `LD_GROUPING_TOO_MANY`. Danh sách gộp hơn 200 giá trị: `LD_GROUPING_TOO_MANY`, không lần gọi nào.

## Bước 8 (bổ sung) · Lượt C

**Thứ tự áp mỗi bảng (LD-D66):** cắt đầu/cuối mọi ô (LD-D89) → dòng lặp → `key_normalise` → thẻ → `text_clean` → các quy tắc còn lại theo `order` → ô trống thành `N/A` → chọn cột.

**Cắt đầu/cuối (LD-D89).** Lượt C cắt khoảng trắng đầu/cuối của mọi ô chữ bằng đúng phép lượt A dùng trước khi đo, ở cả chế độ `check` và ghi; không có tham số tắt. `doi_chieu.json` thêm `autoTrim: {"ban_hang": 900}` (mọi bảng, kể cả 0); `clean/result` thêm cùng trường. Bộ quy tắc chỉ có loại của 013 trên bộ dữ liệu **không có ô nào dư khoảng trắng đầu/cuối** cho file sạch **giống hệt từng byte** trước đợt này; có ô dư thì file sạch chỉ khác ở đúng các ô đó.

`clean/start` nhận thêm `writeUnhandled: true|false` (mặc định `false`; bỏ qua ở chế độ `check`).

Khi `writeUnhandled` là `true`, thư mục đích có thêm cho mỗi bảng có ít nhất một ô chưa xử lý:

| File | Nội dung |
| --- | --- |
| `chua_xu_ly_<tên bảng>.csv` | UTF-8 có BOM, dấu phẩy, LF. Cột: `Dong_goc` (số dòng dữ liệu trong file gốc, bắt đầu từ 1), các cột khoá của bảng theo `grain.keys`, `Quy_tac` (tên quy tắc), `Cot`, `Gia_tri_goc`. Mỗi ô chưa xử lý một dòng (LD-D68) |

- `doi_chieu.json` thêm `unhandledFiles: {"chua_xu_ly_ban_hang.csv": {"sha256": "…", "rows": 12}}`; các file này **không** có trong `files` và không có trong `mo_hinh.json`.
- `clean/result.files` liệt kê thêm các file này với `"role": "unhandled"`; phản hồi không chứa giá trị ô.
- Ghi qua thư mục con tạm như 013; huỷ hoặc lỗi thì không file nào được đưa ra.

**Kiểm K8.unhandled:** `F017-N` với `writeUnhandled`: mỗi bảng có ô chưa xử lý có đúng một file; số dòng bằng số bộ kiểm tự tính; tiêu đề đúng năm nhóm cột của LD-D68; hash khớp `doi_chieu.json.unhandledFiles`. `writeUnhandled: false` hoặc chế độ `check`: không có file nào. Bộ quy tắc của `F012-S` (chỉ loại 013): file sạch giống hệt từng byte bản chạy trước đợt này nếu `F012-S` không có ô dư khoảng trắng đầu/cuối; nếu có, 017A ghi lại danh sách ô khác và bộ kiểm khẳng định file chỉ khác ở các ô đó.

**File bảng tra (LD-FR125).** Ở chế độ ghi, mỗi bảng tra gộp nhóm đang được ít nhất một quy tắc đã duyệt dùng có một file trong thư mục đích:

| File | Nội dung |
| --- | --- |
| `bang_tra_<tên cột>.csv` | UTF-8 có BOM, dấu phẩy, LF. Cột: `Gia_tri_goc`, `Nhom` (trống khi chưa gán), `So_dong` (tổng số dòng theo lượt A qua các bảng dùng bảng tra), `Nguon` (`AI`, `May`, `Nguoi_dung`; trống khi chưa gán). Mỗi giá trị gốc một dòng, xếp theo `So_dong` giảm dần rồi theo giá trị |

- Bảng tra dùng chung trong một `groupId`: một file. Hai bảng tra khác nhau cùng tên cột (một bảng đã tách khỏi nhóm hoặc gộp nhóm riêng): file thứ hai là `bang_tra_<tên cột>_<tên bảng>.csv`.
- `doi_chieu.json` thêm `lookupFiles: {"bang_tra_Vung.csv": {"sha256": "…", "rows": 9}}`; các file này **không** có trong `files` và không có trong `mo_hinh.json`. `clean/result.files` liệt kê chúng với `"role": "lookup"`; phản hồi không chứa giá trị ô.
- Chế độ `check` không ghi file nào. Không có tham số tắt ở chế độ ghi.

**Kiểm K8.lookup:** `F017-T` với bảng tra `Vung` dùng chung cho hai bảng: đúng một `bang_tra_Vung.csv`; số dòng bằng số giá trị gốc; bốn cột đúng tên; `Nhom`, `So_dong`, `Nguon` bằng số bộ kiểm tự tính; hash khớp `doi_chieu.json.lookupFiles`. Tách một bảng khỏi nhóm rồi sửa bảng tra của nó: có thêm `bang_tra_Vung_<bảng>.csv`. Chế độ `check` hoặc không có quy tắc gộp nhóm: không có file.

**Kiểm K8.trim:** `F017-K` không có quy tắc nào: file sạch ghi `KH001` cho mọi ô `KH001 `; không ô nào còn khoảng trắng đầu/cuối; `doi_chieu.json.autoTrim` bằng số bộ kiểm tự tính và bằng `notices.autoTrim` của lượt A; file nguồn còn nguyên từng byte.

## Bước 9 (bổ sung)

- **H05-1.** Khi kiểm khoá theo [bước 9 của 014](../../014-powerbi-live-mcp/contracts/workflow-io.md), so giá trị phía “một” bằng `casefold().rstrip()` trên file sạch. Nếu còn trùng, trả `LD_PBI_KEY_NOT_UNIQUE` trước khi tạo quan hệ. Không viết lại mã trong file. Kiểm cặp `KH001` và `kh001` cả khi người dùng không áp quy tắc chữ hoa và khi chọn giữ tất cả.

- `load_folder` kiểm hash của mọi mục trong `unhandledFiles` (sai → `LD_PBI_CLEAN_INVALID`) nhưng không tạo bảng, không đối chiếu, không đọc nội dung chúng.

**Kiểm K9.unhandled:** trên MCP giả, thư mục có file dòng chưa xử lý dựng đủ bảng, không có bảng nào tên `chua_xu_ly_*`; sửa một byte file dòng chưa xử lý → `LD_PBI_CLEAN_INVALID` và MCP giả không nhận `tools/call` nào.

- `load_folder` xử lý `lookupFiles` như `unhandledFiles`: kiểm hash, không tạo bảng, không đọc nội dung. **Kiểm K9.lookup:** thư mục có file bảng tra dựng đủ bảng, không có bảng nào tên `bang_tra_*`; sửa một byte file bảng tra → `LD_PBI_CLEAN_INVALID`.

## Bảng kiểm cộng dồn

| Mức | Chạy lại | Nội dung mới |
| --- | --- | --- |
| K4b | K1–K4 | Bước 4b, số đo lượt A mới |
| K5.key | K1–K5 | Lượt B với quy tắc khoá |
| K6.num / K6.text / K6.group | K1–K6 | Ba nhóm mới của bước 6 |
| K8.trim / K8.unhandled / K8.lookup | K1–K8 | Cắt đầu/cuối (LD-D89), thứ tự LD-D66, file dòng chưa xử lý, giống hệt từng byte khi không có loại mới và không có ô dư khoảng trắng |
| K9.unhandled / K9.lookup | K1–K9 | Bước 9 bỏ qua file dòng chưa xử lý và file bảng tra |


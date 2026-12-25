# Hợp đồng 013 · Đầu vào và đầu ra của bước 3 (bổ sung) và bước 5–8

**Ngày** 2026-12-15 · **Spec** [../spec.md](../spec.md) · **Nối tiếp** [hợp đồng 012](../../012-large-data-sample-rules/contracts/workflow-io.md)

Hợp đồng 012 vẫn đúng cho bước 1–4 (gồm lệnh `sample/import` được thêm ngày 15/12). Phần "Bước 5" tới "Bước 8" và các mức K5–K8 của hợp đồng 012 **bị thay bằng tài liệu này**. Bước 9–10 và K9–K10 của 012 không còn hiệu lực; phần Power BI sẽ có hợp đồng riêng ở đợt 3.

## 0. Quy ước chung

- Mọi lệnh là `POST`, thân JSON, có token phiên như các lệnh `/api/large/*` hiện có. Thân có trường lạ hoặc thiếu trường: `INVALID_REQUEST`.
- `scanId` cũ, sai hoặc của phiên khác: `LD_JOB_UNKNOWN`.
- Việc chạy nền dùng `JobRegistry` hiện có, mỗi phiên một việc. Theo dõi và huỷ bằng `scan/status` và `scan/cancel` với `jobId`, như bước 2. Bắt đầu một việc khi phiên đang có việc khác: `LD_SCAN_BUSY`.
- Số tiền và tổng là chuỗi thập phân, tính bằng `Decimal`. Tỷ lệ là chuỗi thập phân của một phân số (ví dụ `"0.0015"`).
- **Giá trị ô được phép xuất hiện ở:** `scan/result` (như 012), ví dụ trước và sau của quy tắc, bảng tra gộp nhóm, gói gộp nhóm, và file sạch. Mọi phản hồi lỗi, `scan/status`, log, output của `tools/flow_check.py` và `acceptance.md` không có giá trị ô và không có đường dẫn tuyệt đối.
- File gốc chỉ đọc. Sau mỗi lượt đọc, máy kiểm `stamp` của file; file đổi thì việc dừng ở `failed` với `LD_SOURCE_CHANGED`.
- **Cột khoá** của một lần quét: với mỗi bảng, các cột trong `dataModel.tables[].grain.keys`; với mỗi quan hệ trong `dataModel.relationships` có `status = "measured"`, các cột `fromColumns` (khoá ngoại) và `toColumns`.
- **Cột số** của một bảng: cột có `kind = "number"` trong `dataProfile`, không phải cột khoá.
- **Số dòng của bảng sau quyết định dòng lặp**: `rowCount` trừ `identicalRows` khi quyết định là `drop_identical`; bằng `rowCount` khi là `keep_all`.

### Dữ liệu kiểm

`F012-S` của 012, không đổi. Thêm **bộ phụ `F013-X`** do `tools/make_f013.py` sinh, cùng nguyên tắc với `make_f012.py`: xác định theo seed, tự khẳng định điều kiện, ghi `expected.json`, chạy hai lần cho file giống hệt từng byte.

| File | Dòng | Cột | Cài sẵn |
| --- | --- | --- | --- |
| `don_phu.csv` | 5.000 | `Ma_dong`, `SKU`, `Thang`, `Ma_kho`, `Ngay_giao`, `So_luong`, `Thanh_tien` | `Ma_dong` duy nhất. `Ma_kho` trống ở 3 dòng, cả ba có `So_luong` = 0 và `Thanh_tien` = 0. 7 dòng có `Ma_kho` không có trong `kho.csv`. 25 dòng `So_luong` và `Thanh_tien` âm. 10 dòng `Thanh_tien` = 0 trong khi `So_luong` khác 0. `Ngay_giao` dạng `NN/NN/YYYY` với mọi số ở hai vị trí đầu không quá 12; 4 dòng `Ngay_giao` là chữ không phải ngày. `Thang` dạng `YYYY-MM`. 6 dòng có cặp (`SKU`, `Thang`) không có trong `gia_von.csv` |
| `kho.csv` | 20 | `Ma_kho`, `Ten_kho`, `Khu_vuc` | `Khu_vuc` có ba cách viết của cùng một vùng: `Miền Bắc` (nhiều dòng nhất), `mien bac`, `MIỀN BẮC`; và một tên viết tắt `MB` |
| `gia_von.csv` | 240 | `SKU`, `Thang`, `Gia_von` | Cặp (`SKU`, `Thang`) duy nhất; không cột đơn nào duy nhất |
| `gia_von_trung.csv` | 241 | như trên | Một cặp (`SKU`, `Thang`) xuất hiện hai lần với `Gia_von` khác nhau |

`expected.json` của `F013-X` ghi mọi con số trên, tổng từng cột số, tổng của các dòng thiếu `Ma_kho`, và số dòng từng cách viết của `Khu_vuc`. Bộ tạo tự khẳng định: 3 / 5.000 nhỏ hơn 0,1%; mọi giá trị `Ngay_giao` hợp lệ đọc được theo cả hai thứ tự.

Giá trị mong đợi của mọi mức kiểm chỉ lấy từ hai `expected.json`, hoặc do `tools/flow_check.py` tự tính bằng cách đọc file fixture bằng thư viện chuẩn. `tools/flow_check.py`, `tools/make_f012.py` và `tools/make_f013.py` không import `pbip_assistant.sources.stream`.

## Bước 3 (bổ sung) · Khối báo trong `scan/result`

`scan/result` có thêm một trường; mọi trường cũ giữ nguyên, kể cả `dataProfile` và `dataModel`.

```json
"notices": {
  "numeric": [{"tableId": "tbl_…", "table": "don_phu", "column": "So_luong", "negativeRows": 25, "zeroRows": 0},
              {"tableId": "tbl_…", "table": "don_phu", "column": "Thanh_tien", "negativeRows": 25, "zeroRows": 10}],
  "unmatchedKeys": [{"fromTable": "don_phu", "fromColumn": "Ma_kho", "toTable": "kho", "toColumn": "Ma_kho", "rows": 7}],
  "spellingVariants": [{"tableId": "tbl_…", "table": "kho", "column": "Khu_vuc", "groups": 1, "rows": 5}]
}
```

- `negativeRows`: số dòng mà ô của cột đó là số nhỏ hơn 0.
- `zeroRows`: số dòng mà ô của cột đó là số bằng 0 và ít nhất một cột số khác của cùng dòng là số khác 0.
- Chỉ liệt kê cột số có ít nhất một trong hai số lớn hơn 0. Thứ tự: theo tên bảng, rồi theo thứ tự cột trong file.
- `unmatchedKeys`: với mỗi quan hệ một cột đã đo, số dòng có mã không trống nhưng không có trong cột đích. Chỉ liệt kê khi lớn hơn 0.
- `spellingVariants`: với mỗi cột chữ không phải khoá và còn giữ đủ giá trị ở lượt A (không quá 50.000 giá trị khác nhau), gom các giá trị có cùng dạng chuẩn hoá (bỏ dấu tiếng Việt, `đ` thành `d`, `casefold`, gộp khoảng trắng). `groups` là số nhóm có từ hai cách viết trở lên; `rows` là tổng số dòng của các cách viết không phải cách viết nhiều dòng nhất trong nhóm của nó. Chỉ liệt kê khi `groups` lớn hơn 0. Phát hiện `DQ_CASE_WHITESPACE_VARIANT` của `dataProfile` giữ nguyên như bộ đo cũ; khối này rộng hơn vì bỏ cả dấu.
- Khối này đo trong lượt A, trên mọi dòng, trước mọi quyết định. Nó không sinh thẻ và không chặn lệnh nào.
- K2(d) của 012 vẫn phải đúng: hai lần quét cho `notices` giống hệt.

## Bước 5 · Lượt đọc B và thẻ khoá

**Người dùng đưa vào:** một lần bấm; sau đó là lựa chọn cho từng thẻ.

`POST /api/large/cards/start` với `{scanId}` → `{"jobId": "job_…"}`.

- Bảng nào có mục trong `duplicateKeys` mà chưa có quyết định ở bước 3: `LD_DUPLICATE_PENDING`.
- Chạy lại `cards/start` trên cùng `scanId` bỏ các thẻ và quyết định thẻ cũ, và bỏ theo mọi quy tắc, bài toán và kết quả lượt C của `scanId` đó.

**Máy làm:** đọc lại các file có khoá ngoại, áp quyết định dòng lặp, và với mỗi khoá ngoại một cột đếm các dòng có ô khoá trống: số dòng và tổng từng cột số của các dòng đó. Đồng thời tính tổng từng cột số của cả bảng sau quyết định dòng lặp.

`POST /api/large/cards/result` với `{jobId}` → khi việc `done`:

```json
{"cards": [{
  "cardId": "card_…", "kind": "missing_key",
  "tableId": "tbl_…", "table": "ban_hang", "column": "Ma_khach", "toTable": "khach_hang", "toColumn": "Ma_khach",
  "evidence": {"rows": 120, "tableRows": 79964, "rowShare": "0.00150067…",
               "sums": [{"column": "So_luong", "sum": "…", "tableSum": "…"}, {"column": "Doanh_thu", "sum": "…", "tableSum": "…"}]},
  "options": [{"choice": "na", "rowsCounted": 79964, "text": "…"},
              {"choice": "drop", "rowsCounted": 79844, "text": "…"},
              {"choice": "keep", "rowsCounted": 79964, "text": "…"}],
  "recommended": "na", "recommendedBecause": "carries_value", "reasonText": "…",
  "decision": null}],
 "passB": {"elapsedSeconds": 0, "peakMemoryBytes": 0}}
```

- Một thẻ cho mỗi khoá ngoại có ít nhất một ô trống. Không có thẻ cho khoá chính, cho cột số, hay cho cột không phải khoá. Thứ tự thẻ: theo tên bảng, rồi theo thứ tự cột trong file. `cardId` xác định theo `scanId`, bảng và cột.
- `rowShare` = `rows` / `tableRows`.
- `rowsCounted`: `tableRows − rows` cho `drop`; `tableRows` cho `na` và `keep`.

**Quy tắc đề xuất (LD-D27).** Gọi `S` là tập cột số có `sum` khác 0.

| Điều kiện | `recommended` | `recommendedBecause` |
| --- | --- | --- |
| `S` rỗng và `rowShare` < 0,001 | `drop` | `no_value_few_rows` |
| `S` không rỗng | `na` | `carries_value` |
| `S` rỗng và `rowShare` ≥ 0,001 | `na` | `many_rows` |

**Mẫu câu (LD-D28).** Số nguyên viết có dấu chấm ngăn hàng nghìn; phần thập phân sau dấu phẩy, bỏ số 0 cuối; tỷ lệ phần trăm làm tròn nửa lên tới 3 chữ số thập phân. `{c}` là cột trong `S` có trị tuyệt đối của `sum` lớn nhất (bằng nhau thì lấy cột đứng trước trong file); `{share}` = |`sum`| / |`tableSum`| × 100 (khi `tableSum` bằng 0 thì bỏ mệnh đề ", bằng {share}% tổng của cột").

| Dùng cho | Câu |
| --- | --- |
| `reasonText`, `carries_value` | `{rows} dòng này mang {sum} ở cột {c}, bằng {share}% tổng của cột. Bỏ đi thì tổng hụt đúng số đó.` |
| `reasonText`, `no_value_few_rows` | `{rows} dòng này có mọi cột số cộng lại bằng 0 và chiếm {rowSharePct}% số dòng của bảng. Bỏ đi thì không tổng nào đổi.` |
| `reasonText`, `many_rows` | `{rows} dòng này chiếm {rowSharePct}% số dòng của bảng. Giữ lại thì số dòng không hụt và phần chưa rõ hiện thành một nhóm có tên.` |
| `options[na].text` | `Tổng không đổi. {rows} dòng này hiện thành nhóm "Không rõ" khi nối sang {toTable}.` |
| `options[drop].text`, `S` không rỗng | `Tổng cột {c} hụt {sum} ({share}%) so với file gốc.` |
| `options[drop].text`, `S` rỗng | `Không tổng nào đổi; bảng còn {rowsCounted} dòng.` |
| `options[keep].text` | `Tổng không đổi, nhưng khi nối sang {toTable} các dòng này rơi vào một nhóm trống không tên.` |

`POST /api/large/cards/decide` với `{scanId, cardId, choice}` → thẻ đó với `decision` đã điền. `choice` chỉ nhận `na`, `drop`, `keep`. Đổi quyết định thay quyết định cũ và bỏ kết quả lượt C nếu có.

**Lỗi:** `LD_DUPLICATE_PENDING`, `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `LD_SOURCE_CHANGED`, `INVALID_REQUEST`.

**Kiểm K5 (chạy lại K1–K4):**

- `scan/result` của `F012-S` có `notices.numeric`, `notices.unmatchedKeys` và `notices.spellingVariants` bằng giá trị bộ kiểm tự tính (hai khối đầu rỗng nếu fixture không có số âm hay mã không khớp). `scan/result` của `F013-X` cho đúng: `So_luong` 25 dòng âm; `Thanh_tien` 25 dòng âm và 10 dòng bằng 0; `Ma_kho` 7 mã không khớp; `kho.Khu_vuc` một nhóm cách viết (`MB` không thuộc nhóm).
- `cards/start` trước quyết định dòng lặp trên `F012-S`: `LD_DUPLICATE_PENDING`.
- `F012-S` với `drop_identical`: đúng một thẻ, `ban_hang.Ma_khach`, `rows` 120, `tableRows` 79.964; `sums` và `tableSum` bằng số bộ kiểm tự tính; `recommended` là `na`, `recommendedBecause` là `carries_value`; `reasonText` và ba `text` bằng đúng câu bộ kiểm tự dựng từ mẫu.
- `F013-X`: đúng một thẻ, `don_phu.Ma_kho`, `rows` 3; `recommended` là `drop`, `recommendedBecause` là `no_value_few_rows`; câu đúng mẫu. Bộ kiểm sửa bản sao fixture cho một trong ba dòng có `Thanh_tien` khác 0 rồi quét lại: `recommended` là `na`, `carries_value`. Bộ kiểm sửa bản sao cho 6 dòng thiếu mã (0,12%) với mọi cột số bằng 0: `recommended` là `na`, `many_rows`.
- `cards/decide` với `choice` lạ: `INVALID_REQUEST`. Quyết định `na` rồi đổi sang `drop`: thẻ mang quyết định sau.
- `scan/status` trong lượt B trả lời dưới 1 giây; huỷ lượt B cho `cancelled` và `cards/result` trả `LD_JOB_NOT_DONE`.
- Phản hồi lỗi và `scan/status` không chứa giá trị ô nào của fixture. Các file nguồn còn nguyên từng byte.

## Bước 6 · Quy tắc và gộp nhóm

**Người dùng đưa vào:** bấm vào một phát hiện để tạo quy tắc; sửa tham số; duyệt.

Mọi lệnh của bước này bị từ chối bằng `LD_CARDS_PENDING` khi lượt B chưa `done` hoặc còn thẻ có `decision` là `null`.

### Danh mục quy tắc (đóng)

| `kind` | Tham số | Tác dụng trên một ô |
| --- | --- | --- |
| `date_normalise` | `column`; `order`: `dmy` hoặc `mdy` hoặc `null`; `target`: `date`, `text_iso` hoặc `text_dmy` | Ô đọc được thành ngày thì viết lại theo `target`; ô không đọc được giữ nguyên và được đếm là chưa xử lý |
| `replace_values` | `column`; `map`: `{từ: thành}`, tối đa 500 cặp | Ô bằng đúng một khoá của `map` thì thành giá trị tương ứng |
| `lookup_column` | `keys`: 1 hoặc 2 cột; `from`: bảng tra; `columns`: các cột lấy về (tên mới) | Thêm cột; dòng không tìm thấy thì cột mới trống và được đếm là chưa xử lý |

`target`: `date` và `text_iso` đều ghi `YYYY-MM-DD` vào file sạch; khác nhau ở kiểu cột trong `schema.json` (`date` so với `text`). `text_dmy` ghi `DD/MM/YYYY`, kiểu `text`.

Một quy tắc:

```json
{"ruleId": "rule_…", "order": 1, "name": "Đưa cột ngày về một dạng", "table": "ban_hang", "kind": "date_normalise",
 "params": {"column": "Ngay", "order": "mdy", "target": null},
 "needs": ["target"], "origin": "finding", "state": "proposed",
 "evidence": {"shapes": [{"shape": "YYYY-MM-DD", "rows": 72000}, {"shape": "MM-DD-YYYY", "rows": 8000, "order": "mdy", "proven": true}]},
 "preview": {"rowsChanged": 8000, "examples": [{"before": "…", "after": "…"}]}}
```

- `origin`: `finding`, `library`, `lookup` (bảng tra gộp nhóm đã duyệt) hoặc `manual` (bảng tra hai cột do người dùng tạo).
- `needs`: các tham số còn thiếu. Quy tắc ngày luôn bắt đầu với `target` thiếu (LD-D30). Khi một dạng ngày của cột có cả hai thứ tự đều đọc được và không dòng nào chứng minh thứ tự (theo `dateEvidence` của phát hiện: `order` không xác định), `order` thiếu (LD-D31) và `evidence.shapes[].proven` là `false`.
- `preview` lấy từ số đo lượt A trên toàn bộ file: `rowsChanged` là số dòng sẽ đổi theo tham số hiện tại, hoặc `null` khi còn `needs`. Tối đa 3 ví dụ. Số chính xác sau mọi quyết định có ở bước 8.

### Lệnh

| Lệnh | Thân | Trả về |
| --- | --- | --- |
| `rules/propose` | `{scanId, findingId}` hoặc `{scanId, table, column, kind}` | Quy tắc mới ở `proposed`, hoặc `{"state": "unsupported", "need": {"table", "column", "code", "rows"}}` |
| `rules/edit` | `{ruleId, params}` | Quy tắc sau sửa; quy tắc đã duyệt trở về `proposed` |
| `rules/approve` | `{ruleId}` | Quy tắc ở `approved`. Còn `needs`: `LD_RULE_INCOMPLETE` |
| `rules/remove` | `{ruleId}` | `{"removed": true}` |
| `rules/reorder` | `{scanId, ruleIds}` | Danh sách theo thứ tự mới. `ruleIds` phải là đúng tập quy tắc hiện có |
| `rules/list` | `{scanId}` | `{"rules": […], "rulesHash": "sha256:…"}` |
| `rules/lookup` | `{scanId, table, keys, from, columns}` | Quy tắc `lookup_column`, `origin: "manual"`, ở `proposed` |

- `findingId` là `id` của một phát hiện trong `dataProfile.findings`. `DQ_DATE_AS_TEXT` cho `date_normalise`; `DQ_CASE_WHITESPACE_VARIANT` cho `replace_values`. Dạng thứ hai của thân lệnh tạo quy tắc theo cột: `kind` chỉ nhận `replace_values` (cho cột có trong `notices.spellingVariants`, hoặc bất kỳ cột chữ nào còn giữ đủ giá trị, khi đó `map` đề xuất có thể rỗng) và `date_normalise` (cho cột có phát hiện ngày). Phát hiện loại khác: `unsupported`, và một dòng `{thời điểm, table, column, code, rows}` được thêm vào sổ nhu cầu trên máy. Sổ không chứa giá trị ô và không bao giờ được chạy.
- `replace_values` do máy đề xuất: gom các giá trị của cột có cùng dạng chuẩn hoá (bỏ dấu tiếng Việt, `đ` thành `d`, `casefold`, gộp khoảng trắng); mỗi nhóm có từ hai cách viết trở lên thì mọi cách viết ít dòng hơn trỏ về cách viết nhiều dòng nhất (bằng nhau thì lấy cách viết đứng trước theo thứ tự chữ). Cột đã vượt 50.000 giá trị khác nhau ở lượt A: `unsupported`.
- `rules/edit` cho `replace_values` nhận `map` đầy đủ mới. Khoá của `map` phải là giá trị có trong cột; giá trị đích dài 1–255 ký tự. Sai: `LD_RULE_INVALID`.
- `rules/lookup`: `keys` gồm 1 hoặc 2 cột có mặt, cùng tên, ở cả `table` và `from`; `columns` là cột của `from` không thuộc `keys`, và tên mới không trùng cột có sẵn của `table`. Máy kiểm bảng `from` duy nhất theo `keys` bằng một lượt đọc bảng đó ngay trong lệnh (bảng tra không quá 100.000 dòng; lớn hơn: `LD_LOOKUP_TOO_LARGE`). Không duy nhất: `LD_LOOKUP_NOT_UNIQUE`. `preview.rowsChanged` của loại này là `null`.
- `rulesHash` tính từ danh sách quy tắc đã duyệt theo thứ tự, cùng quyết định dòng lặp và quyết định thẻ.
- Quy tắc đã duyệt được ghi vào thư viện quy tắc trên máy khi được duyệt: `{kind, tên cột đã chuẩn hoá, params}`. Khi `rules/list` được gọi lần đầu cho một `scanId`, mỗi mục thư viện `replace_values` có tên cột trùng một cột của nguồn và có ít nhất một khoá của `map` xuất hiện trong cột đó sinh một quy tắc `proposed` với `origin: "library"`, `map` chỉ gồm các khoá có trong cột. Thư viện không gửi cho AI.

### Gộp nhóm (AI)

`POST /api/large/grouping/disclosure` với `{scanId, table, column}` → đúng gói sẽ gửi:

```json
{"column": "Kenh_ban", "distinct": 30, "values": [{"value": "…", "rows": 2667}]}
```

Cột có hơn 200 giá trị khác nhau: `LD_GROUPING_TOO_MANY`; không gói nào được dựng.

`POST /api/large/grouping/propose` với `{scanId, table, column, acknowledged: true}` gửi đúng gói trên cho AI qua một adapter riêng. Máy kiểm phản hồi: mỗi giá trị thuộc đúng một nhóm; giá trị không có trong dữ liệu bị bỏ; giá trị AI bỏ sót ở trạng thái `unassigned`; tên nhóm dài 1–100 ký tự.

```json
{"lookupId": "lk_…", "table": "ban_hang", "column": "Kenh_ban", "groupColumn": "Nhom_kenh",
 "rows": [{"value": "…", "group": "…", "rows": 2667, "state": "proposed"},
          {"value": "…", "group": null, "rows": 2666, "state": "unassigned"}]}
```

`POST /api/large/grouping/review` với `{lookupId, rows: [{value, group, state}]}`: người dùng đặt nhóm và duyệt từng dòng (`state` thành `approved`). `POST /api/large/grouping/approve` với `{lookupId, groupColumn}`: chỉ nhận khi mọi dòng `approved` (`LD_GROUPING_PENDING` nếu chưa); tạo một quy tắc `lookup_column` với `origin: "lookup"` ở `approved`. Cột gốc giữ nguyên.

**Lỗi:** `LD_CARDS_PENDING`, `LD_RULE_INVALID`, `LD_RULE_INCOMPLETE`, `LD_LOOKUP_NOT_UNIQUE`, `LD_LOOKUP_TOO_LARGE`, `LD_GROUPING_TOO_MANY`, `LD_GROUPING_PENDING`, `LD_JOB_UNKNOWN`, `INVALID_REQUEST`, và lỗi adapter AI hiện có.

**Kiểm K6 (chạy lại K1–K5; AI thay bằng bộ trả lời cố định tiêm qua tham số của `create_server`):**

- `rules/propose` khi còn thẻ chưa quyết: `LD_CARDS_PENDING`.
- `F012-S`, phát hiện ngày của `ban_hang.Ngay`: quy tắc có `evidence.shapes` 72.000 và 8.000, `order` là `mdy` với `proven` đúng, `needs` là `["target"]`; `rules/approve`: `LD_RULE_INCOMPLETE`. Sau `rules/edit` đặt `target`: `preview.rowsChanged` 8.000 và duyệt được.
- `F013-X`, phát hiện ngày của `don_phu.Ngay_giao`: `needs` gồm `order` và `target`; đặt `target` mà chưa đặt `order` vẫn `LD_RULE_INCOMPLETE`; đặt cả hai thì duyệt được.
- `F012-S`: `notices.spellingVariants` có `khach_hang.Vung` với `groups` và `rows` bằng số bộ kiểm tự tính. `rules/propose` theo cột cho `khach_hang.Vung` với `kind: "replace_values"`: `map` đề xuất bằng đúng tập bộ kiểm tự tính theo quy tắc chuẩn hoá (`ha noi` về `Hà Nội`; `HN` không nằm trong đề xuất). `rules/edit` thêm `HN` về `Hà Nội`: `preview.rowsChanged` 2.000. `map` có khoá không có trong cột: `LD_RULE_INVALID`. Bộ trả lời AI không bị gọi lần nào trong các bước trên.
- `F013-X`: `rules/lookup` của `don_phu` với `keys` `["SKU", "Thang"]`, `from` `gia_von`, `columns` `["Gia_von"]` được nhận; với `from` `gia_von_trung`: `LD_LOOKUP_NOT_UNIQUE`.
- Phát hiện không thuộc hai loại trên: `unsupported`; sổ nhu cầu có thêm đúng một dòng và dòng đó không chứa giá trị ô nào của fixture.
- `rules/reorder` đổi thứ tự và `rulesHash` đổi theo; `rules/remove` bỏ quy tắc; `rules/edit` trên quy tắc đã duyệt đưa nó về `proposed`.
- Gộp nhóm `Kenh_ban`: gói `disclosure` chỉ có `column`, `distinct`, `values[].value`, `values[].rows`, với 30 giá trị và số dòng đúng; gói bộ trả lời AI nhận được bằng đúng gói đó. `Ten_khach`: `LD_GROUPING_TOO_MANY` và bộ trả lời AI không bị gọi. Phản hồi AI chứa một giá trị lạ và bỏ sót một giá trị: giá trị lạ bị bỏ, giá trị sót là `unassigned`; `grouping/approve` khi còn dòng chưa duyệt: `LD_GROUPING_PENDING`; duyệt đủ thì có quy tắc `lookup_column` ở `approved`.
- Thư viện: duyệt quy tắc vùng, rồi quét một bản sao của nguồn trong cùng tiến trình: `rules/list` trả một quy tắc `origin: "library"` ở `proposed` với `map` đúng. Bộ kiểm dùng một thư mục thư viện tạm riêng; thư viện và sổ nhu cầu thật của máy không bị đụng.

## Bước 7 · Nêu các bài toán

**Người dùng đưa vào:** danh sách bài toán, mỗi bài toán một câu.

`POST /api/large/problems` với `{scanId, problems: ["…"]}`: 1 tới 10 câu, mỗi câu 1–500 ký tự.

- Còn quy tắc ở `proposed`: `LD_RULES_PENDING`. Còn thẻ chưa quyết: `LD_CARDS_PENDING`.
- Với mỗi câu, máy gọi AI một lần bằng đúng gói và đúng bộ lọc của 007 (`scope_payload`, `build_problem_scope`). Cấu trúc gửi đi là `dataModel` của lần quét cộng các cột do quy tắc đã duyệt tạo ra (tên cột, kiểu chữ). Gói không có giá trị ô, dòng mẫu hay đường dẫn. Tên bảng và cột AI trả về mà không có trong cấu trúc bị bỏ.
- Gọi lại `problems` thay danh sách cũ và bỏ kết quả lượt C nếu có.

```json
{"problems": [{"problemId": "pb_…", "prompt": "…", "metric": "…",
               "uses": [{"table": "ban_hang", "column": "Doanh_thu"}], "joins": […], "dropped": [{"table": "…", "column": "…"}]}],
 "usedColumns": [{"table": "ban_hang", "columns": ["Doanh_thu", "Ma_khach"]}]}
```

`usedColumns` là hợp của `uses` mọi bài toán, theo thứ tự cột trong file.

**Kiểm K7 (chạy lại K1–K6; AI thay bằng bộ trả lời cố định):** `problems` khi còn quy tắc `proposed`: `LD_RULES_PENDING`. Gói bộ trả lời nhận được không chứa giá trị nào của `Ten_khach`, `Ma_giao_dich`, `Vung` trong fixture, và có tên cột `Nhom_kenh` do quy tắc tạo. Phản hồi nêu cột `khong_ton_tai`: cột đó nằm trong `dropped` và không có trong `uses`. `usedColumns` là hợp của ba bài toán và không có `Ghi_chu`. 11 câu, hoặc một câu rỗng: `INVALID_REQUEST`.

## Bước 8 · Lượt đọc C: kiểm và ghi file sạch

**Người dùng đưa vào:** thư mục đích (chỉ cho chế độ ghi), một lần bấm.

`POST /api/large/clean/pick-destination` với `{}` mở hộp chọn thư mục của hệ điều hành và ghi nhớ thư mục đích cho phiên ở phía server → `{"cancelled": false, "name": "<tên thư mục>"}`. Phản hồi không có đường dẫn tuyệt đối. Thư mục đích bị từ chối bằng `LD_DEST_INVALID` khi: trùng thư mục nguồn; nằm trong thư mục nguồn; chứa thư mục nguồn; đi qua reparse point. Bị từ chối bằng `LD_DEST_NOT_EMPTY` khi có bất kỳ mục nào mà không có file dấu `.local-data-copilot-clean` do công cụ này ghi.

`POST /api/large/clean/start` với `{scanId, mode}` → `{"jobId": "job_…"}`. `mode` là `check` hoặc `write`.

- Còn thẻ chưa quyết: `LD_CARDS_PENDING`. Còn quy tắc `proposed`: `LD_RULES_PENDING`. `mode: "write"` mà phiên chưa có thư mục đích: `LD_DEST_INVALID`. Ổ đĩa của thư mục đích còn trống ít hơn 1,2 lần tổng dung lượng các file nguồn: `LD_DEST_NO_SPACE`.

**Máy làm,** với mỗi bảng, theo luồng, đúng thứ tự:

1. Áp quyết định dòng lặp: với `drop_identical`, bỏ dòng giống hệt một dòng đứng trước có cùng khoá gần-khoá.
2. Áp quyết định thẻ của từng khoá ngoại: `drop` bỏ dòng có ô khoá trống; `na` ghi `Không rõ` vào ô khoá trống; `keep` để nguyên.
3. Áp các quy tắc đã duyệt của bảng theo `order`.
4. Với các cột trong `usedColumns`: ô trống của cột chữ thành `N/A`; ô trống của cột số và cột ngày để trống. Cột khoá không thuộc bước này.
5. Chọn cột ghi ra: cột khoá, cột trong `usedColumns`, cột do quy tắc tạo ra hoặc sửa. Khi chưa có bài toán nào: mọi cột. Thứ tự: như file gốc, cột mới ở cuối.

Bảng đích của một thẻ có quyết định `na` được thêm đúng một dòng cuối file: ô khoá là `Không rõ`, mọi cột chữ là `Không rõ`, cột số và cột ngày trống.

**Ở chế độ ghi,** thư mục đích sau khi xong chứa đúng:

| File | Nội dung |
| --- | --- |
| `<tên bảng>_sach.csv` cho mỗi bảng | UTF-8 có BOM, dấu phẩy, xuống dòng LF, dòng đầu là tên cột |
| `schema.json` | Với mỗi file: tên cột và kiểu (`text`, `number`, `date`) |
| `doi_chieu.json` | Khối `tables` và `rules` của kết quả bên dưới, cùng `rulesHash` và hash SHA-256 của từng file sạch |
| `.local-data-copilot-clean` | File dấu, chứa `cleanId` |

Máy ghi vào một thư mục con tạm bên trong thư mục đích rồi mới đưa file ra; huỷ, lỗi hoặc đóng phiên giữa chừng thì thư mục con đó bị xoá và các file cũ (nếu là lần ghi đè) còn nguyên. Ở chế độ `check` không có gì được ghi vào thư mục đích.

`POST /api/large/clean/result` với `{jobId}` → khi việc `done`:

```json
{"cleanId": "cln_…", "mode": "write", "rulesHash": "sha256:…",
 "rules": [{"ruleId": "rule_…", "name": "…", "rowsChanged": 8000, "rowsUnhandled": 0, "unhandledShapes": []}],
 "tables": [{"table": "ban_hang", "rowsIn": 80000, "rowsOut": 79964, "rowsAdded": 0,
             "columns": ["…"], "controlTotals": [{"column": "Doanh_thu", "sum": "…"}]}],
 "files": [{"name": "ban_hang_sach.csv", "rows": 79964, "bytes": 0, "sha256": "…"}],
 "passC": {"elapsedSeconds": 0, "peakMemoryBytes": 0}}
```

- `unhandledShapes`: tối đa 5 dạng, mỗi dạng `{shape, rows}`, trong đó `shape` là dạng của ô (chữ số thành `N`, chữ cái thành `a`), không phải giá trị ô.
- `controlTotals`: tổng từng cột số có trong file ra, tính trên các dòng ra.
- `files` chỉ có ở chế độ `write`. Phản hồi không có đường dẫn tuyệt đối.
- Quy tắc hoặc quyết định đổi sau khi lượt C bắt đầu: kết quả cũ bị bỏ; `clean/result` trả `LD_CLEAN_STALE`.

**Lỗi:** `LD_CARDS_PENDING`, `LD_RULES_PENDING`, `LD_DEST_INVALID`, `LD_DEST_NOT_EMPTY`, `LD_DEST_NO_SPACE`, `LD_CLEAN_STALE`, `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `LD_SOURCE_CHANGED`, `INVALID_REQUEST`.

**Kiểm K8 (chạy lại K1–K7).** Bộ kiểm đặt thư mục đích bằng đúng cơ chế ghi nhớ phía server mà hộp chọn thư mục dùng, không mở hộp chọn thật.

- `clean/start` khi còn quy tắc `proposed`: `LD_RULES_PENDING`. `mode: "write"` chưa có thư mục đích: `LD_DEST_INVALID`. Thư mục đích là thư mục nguồn, thư mục con của nguồn, thư mục cha của nguồn: `LD_DEST_INVALID`. Thư mục đích có sẵn một file lạ: `LD_DEST_NOT_EMPTY`.
- `F012-S`, `drop_identical`, thẻ `Ma_khach` chọn `na`, ba quy tắc đã duyệt (ngày với `target: "date"`; vùng gồm cả `HN`; nhóm kênh), ba bài toán. Chế độ `check`: thư mục đích vẫn trống; `ban_hang.rowsOut` 79.964; quy tắc ngày `rowsChanged` 8.000 và `rowsUnhandled` 0; quy tắc vùng `rowsChanged` 2.000; `khach_hang.rowsAdded` 1; `controlTotals` bằng số bộ kiểm tự tính.
- Cùng cấu hình, chế độ `write`: thư mục đích có đúng các file của bảng trên. Bộ kiểm đọc lại từng file sạch bằng thư viện chuẩn: số dòng, tổng từng cột số, số ô `Ngay` không ở dạng `YYYY-MM-DD` (phải là 0), số ô `Vung` còn là `HN` hoặc `ha noi` (phải là 0), số ô `Ma_khach` là `Không rõ` (120), và có cột `Nhom_kenh` không ô nào trống. `Ghi_chu` không có trong `ban_hang_sach.csv`. `doi_chieu.json` bằng `tables`, `rules`, `rulesHash` của kết quả; hash trong đó bằng hash file trên đĩa. `schema.json` ghi `Ngay` là `date`.
- LD-D32: một bài toán dùng một cột chữ có ô trống và một cột số có ô trống (bộ kiểm chọn từ fixture hoặc từ `F013-X`): trong file sạch, ô trống của cột chữ là `N/A`, ô trống của cột số vẫn trống.
- `F013-X`: quy tắc ngày của `Ngay_giao` báo `rowsUnhandled` 4 với một `unhandledShapes`; quy tắc bảng tra hai cột báo `rowsUnhandled` 6 và cột `Gia_von` trống ở đúng 6 dòng đó; thẻ `Ma_kho` chọn `drop` cho `rowsOut` 4.997.
- Chạy `write` lần hai vào cùng thư mục đích (đã có file dấu): được nhận, kết quả giống lần đầu trừ `cleanId` và `passC`. Huỷ lượt C khi `rowsRead` vượt 10.000: `cancelled`; thư mục đích không có file mới hay thư mục con tạm; file của lần ghi trước còn nguyên từng byte.
- Đổi một quyết định thẻ sau khi lượt C xong: `clean/result` trả `LD_CLEAN_STALE`.
- Phản hồi không chứa đường dẫn tuyệt đối. Các file nguồn còn nguyên từng byte; thư mục nguồn không có file mới.

## Bảng kiểm cộng dồn

| Mức | Chạy lại | Khẳng định mới |
| --- | --- | --- |
| K5 | K1–K4 | Khối báo; lượt B; thẻ khoá, đề xuất và câu lý do |
| K6 | K1–K5 | Quy tắc ngày, thay giá trị, bảng tra hai cột; sổ nhu cầu; thư viện; gộp nhóm và ngưỡng 200 |
| K7 | K1–K6 | Gói bài toán chỉ có cấu trúc; lọc tên lạ; `usedColumns` |
| K8 | K1–K7 | Lượt C: kiểm và ghi; file sạch đọc lại đúng số; chặn thư mục đích; huỷ sạch |

`py tools/flow_check.py --through N` nhận N từ 1 tới 8. `--scale large` chạy cùng các mức trên `F012-L` (bộ phụ `F013-X` giữ nguyên cỡ) và ghi thêm thời gian, bộ nhớ đỉnh của lượt B và lượt C, và dung lượng file sạch. Không có ngưỡng đạt hay trượt về thời gian (LD-D06).

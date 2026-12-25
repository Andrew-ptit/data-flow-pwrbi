# Contract: browse, selection inventory và typed import

Mọi request là `POST /api/preparation/<action>` với `X-Local-Token` như hiện có, body đóng (closed keys) qua `pbip_assistant/sources/preparation/wire.py` + `pbip_assistant/schemas/preparation.schema.json`.

## 1. `browse` — duyệt cây thư mục, không đọc nội dung

**Request**

```json
{
  "action": "browse",
  "preparationId": "prep_…",
  "expectedClaimVersion": 3,
  "root": "C:\\Data\\dataset",
  "relativePath": "sales/2026"
}
```

- `root`: thư mục tuyệt đối người dùng chọn từ dialog (`pick-folder`), phải resolve được và là directory.
- `relativePath`: `""` = gốc; không tuyệt đối, không chứa `..`; đi vào chỉ bằng tên thư mục con.

**Response**

```json
{
  "rootName": "dataset",
  "relativePath": "sales/2026",
  "breadcrumb": [{"name": "dataset", "relativePath": ""}, {"name": "sales", "relativePath": "sales"}, {"name": "2026", "relativePath": "sales/2026"}],
  "parentRelativePath": "sales",
  "entries": [
    {"name": "archive", "kind": "folder"},
    {"name": "dim_locations.csv", "kind": "file", "extension": "csv", "size": 20480, "modified": "2026-11-18T08:00:00+07:00"}
  ],
  "truncated": false
}
```

Luật:

- Chỉ trả `kind: "folder"` và file có đuôi `.csv` / `.xlsx` (casefold). File khác và file ẩn hệ thống bị bỏ qua.
- Sắp xếp: folder trước, sau đó theo `name.casefold()`, hoà thì theo `name`.
- Tối đa 500 entry; vượt → `truncated: true` và vẫn trả 500 entry đầu.
- Không đọc/hash nội dung file, không ghi, không theo reparse point/symlink; thoát root → `DP_BROWSE_ESCAPE`.
- Không trả đường dẫn tuyệt đối của entry, không trả raw path trong lỗi.

**Lỗi**: `DP_BROWSE_ESCAPE`, `DP_BROWSE_LIMIT` (quá 500), `DP_SOURCE_STALE` (thư mục biến mất/đổi).

### `browse-picked` — duyệt thư mục đã chọn trước khi gắn workbook

Coordinator quảng bá `preparationPickedFolderBrowse` trong bootstrap. Request chỉ nhận `{"schemaVersion":1,"action":"browse-picked","relativePath":""}`. Coordinator lấy root từ lần chọn thành công gần nhất của chính phiên xác thực và trả cùng định dạng như `browse`. Hủy hộp thoại giữ lần chọn trước. Đóng hoặc hết hạn phiên xóa quyền duyệt root đã chọn. Thiếu lựa chọn trả `DP_BINDING_REQUIRED`. Nếu root đổi trong lúc đọc, trả `DP_REVIEW_STALE`. Hộp thoại và I/O liệt kê không giữ khóa trạng thái chung của coordinator.

Thao tác liệt kê chỉ đọc metadata. Bước nhập file vẫn cần gắn workbook và qua kiểm tra trước/sau ghi. Task pane dùng `browse` với coordinator đời trước.

## 2. `inventory` — chỉ đọc các file đã tick

**Request**

```json
{
  "action": "inventory",
  "preparationId": "prep_…",
  "expectedClaimVersion": 3,
  "root": "C:\\Data\\dataset",
  "items": [
    {"relativePath": "", "fileName": "dim_products.csv"},
    {"relativePath": "sales/2026", "fileName": "orders.xlsx"}
  ]
}
```

- `items`: 1…200 phần tử; mỗi cặp phải tồn tại, đúng đuôi hỗ trợ, nằm trong root.
- Server chỉ đọc/hash những file này (không đọc cả thư mục). Tổng byte ≤ `MAX_BYTES_PER_SESSION` như hiện có.
- Lỗi của từng file được gom vào `errors[]` (không làm hỏng cả lô), trừ lỗi guard/limit toàn lô.
- Response giữ nguyên shape `SourceInventory.public()` hiện có: `inventoryHash`, `folderName`, `files[]` (`fileId`, `fileName`, `kind`, `byteLength`, `sourceHash`, `csvReading?`, `features?`, `definedNames?`, `tableNames?`, `fileSummary?`), `sheets[]` (`fileId`, `sourceSheetId`, `sourceName`, `proposedName`), `errors[]`.
- **Mới**: mỗi file có `fileSummary` cho UI hiển thị trước khi nhập: `{"columnCount": 8, "kinds": {"number": 5, "date": 2, "text": 1}, "encoding": "utf-8", "delimiter": ",", "headerRow": 1}`. Đây là *thống kê*, không phải preview giá trị.

## 3. `packages` — dựng frame đã định kiểu

**Request** bổ sung `dateSystem`:

```json
{"action": "packages", "preparationId": "prep_…", "reviewHash": "sha256:…", "dateSystem": "1900"}
```

- Client gửi `"1900"` hoặc `"1904"` theo kết quả probe `workbook.functions.date(1904,1,1)` (1462 hoặc 0 tương ứng). Giá trị gửi sai trả `INVALID_REQUEST` ở bước kiểm tra request. Nếu thiếu trường này và CSV có cột ngày, API trả `DP_DATE_SYSTEM_REQUIRED`. Khi không có cột ngày, giá trị mặc định là `"1900"`.

**Response** trả `reviewHash` của bộ dữ liệu đã dựng và một `importReport` cho cả lần nhập. Client gửi `reviewHash` từ response này khi gọi `approve`. Đổi hệ ngày của một CSV có cột ngày hoặc gọi lại `review-import` tạo mã mới; yêu cầu phê duyệt dùng mã cũ trả `DP_REVIEW_STALE`.

```json
{
  "reviewHash": "sha256:…",
  "importReport": {
    "totals": {"files": 8, "sheets": 8, "skipped": 0, "decisions": 12},
    "files": [
      {
        "fileId": "file_…",
        "fileName": "dim_products.csv",
        "status": "imported",
        "reading": {"encoding": "cp1252", "delimiter": ";", "headerRow": 1, "columns": 8},
        "readingDecisions": [{"reasonCode": "ENCODING_FALLBACK"}, {"reasonCode": "DELIMITER_INFERRED"}],
        "sheets": [{"sourceSheetId": "sheet_…", "targetName": "dim_products"}],
        "decisions": [
          {"column": "unit_price", "columnIndex": 3, "kind": "number", "numberFormat": "General",
           "reasonCode": "DECIMAL_DOT", "affectedRows": 1480, "samples": ["1234.56", "0.99"]}
        ],
        "issues": []
      },
      {
        "fileId": "file_…", "fileName": "broken.csv", "status": "skipped",
        "reading": {"encoding": "utf-8", "delimiter": ",", "headerRow": 1, "columns": 4},
        "readingDecisions": [], "sheets": [], "decisions": [],
        "issues": [{"code": "CSV_COLUMN_COUNT", "message": "3 dòng lệch số cột — chưa nhập"}]
      }
    ]
  },
  "packages": [{"fileId": "…", "base64": "…", "sheets": [{"sourceSheetId": "…", "targetName": "…", "values": [[…]], "formulas": [[…]], "formulaCells": [], "numberFormats": [["General", …]], "table": {"rowCount": 1481, "columnCount": 8, "headerHash": "sha256:…"}}]}]

- CSV hợp lệ có thêm `table` với số dòng/cột đã duyệt và hash dòng tiêu đề sau chuẩn hóa. XLSX không có trường này. Trước khi có lệnh ghi, CSV chỉ có tiêu đề trả `CSV_TABLE_EMPTY`. Tiêu đề sau chuẩn hóa rỗng, còn ký tự điều khiển, dài quá 255 ký tự hoặc trùng khi không phân biệt hoa thường bị bỏ qua với mã lỗi tương ứng.
- Receipt `direct-complete`/`complete` có thêm mảng `tables` (không bắt buộc): mỗi CSV sheet đã tạo phải có đúng một phần tử `{sheetId, tableId, name, rowIndex, columnIndex, rowCount, columnCount, showHeaders, showTotals}`. Server tự tính hash tiêu đề từ ảnh đọc lại; client không gửi hash. Receipt `prewrite_failed`/`partial_unknown` cũ vẫn hợp lệ khi không có `tables`.
}
```

Luật frame CSV:

| Loại cột | Giá trị trong `values` | `numberFormats` | Ghi chú |
|---|---|---|---|
| number | JS number (int nếu nguyên) | `"General"` | không bao giờ là chuỗi |
| date | serial số theo `dateSystem` | `"yyyy-mm-dd"` | 1900: gốc 1899-12-31 (trước 1900-03-01) / 1899-12-30; 1904: gốc 1904-01-01 |
| text / identifier / formula-like / header | string | `"@"` | giữ nguyên sau trim |
| empty | `null` | `"General"` | ô để trống; không sinh quyết định theo cột, cột toàn rỗng vẫn `EMPTY_COLUMN` |

- `formulas` = bản sao `values` (CSV không có công thức); `formulaCells` rỗng.
- Tổng ô ≤ `MAX_CELLS` hiện có; nếu vượt, file thành `skipped` với `REQUEST_LIMIT`, không cắt bớt.
- `decisions` ≤ 200/file; `samples` ≤ 2 phần tử, mỗi phần tử ≤ 40 ký tự, không chứa PII log.
- Report chỉ chứa metadata; không chứa giá trị ô ngoài `samples`.
- Mỗi file có mảng `readingDecisions` cho quyết định cách đọc CSV. Mỗi phần tử chỉ có `reasonCode`. Ghi `ENCODING_FALLBACK` khi phải chuyển sang bảng mã dự phòng, rồi `DELIMITER_INFERRED` khi tự chọn dấu phân cách khác dấu phẩy mặc định. Mỗi mã xuất hiện tối đa một lần. Bảng mã và dấu phân cách thực tế lấy từ `reading`. Dùng mảng rỗng cho XLSX và khi không có quyết định cách đọc để báo.
- `decisions` chứa quyết định định kiểu theo cột. `issues` chứa vấn đề khi nhập file. `totals.decisions` đếm phần tử trong `decisions`, `readingDecisions` và `headerChanges` trên tất cả file.

**Hợp đồng đợt bổ sung 008 đã chốt, chờ triển khai.** Mỗi CSV được tính thành công phải có một Excel Table native trong đúng sheet mới và đúng vùng đã duyệt, giữ hàng tiêu đề, dữ liệu và định dạng ô của frame. Trạng thái nhập chỉ xác minh khi đã đọc lại cả dữ liệu và cấu trúc Table. Giữ hợp đồng lượt nhập, giới hạn hiện hành và luồng XLSX. Xem [AQ-FR11 và AQ-AC08](../../008-ai-quality-resolution/spec.md).

Tên cột CSV được cắt khoảng trắng đầu/cuối trước khi tạo Table. Báo cáo của tệp có thay đổi thêm `headerChanges` với `{columnIndex, before, after}` theo thứ tự cột, bắt đầu từ 0. `before` là tên nguồn đúng như CSV đọc được và `after` là tên đã duyệt để dùng trong Excel. Tổng số quyết định tính cả các cặp tên mới. Nếu tên trùng hoặc rỗng sau chuẩn hóa, bỏ qua tệp trước khi ghi. Báo cáo hiển thị khi tự sang **Hiểu dữ liệu**. Phạm vi nghiệm thu là nhập trực tiếp.

## 4. `reasonCode` (đóng)

`DECIMAL_DOT`, `DECIMAL_COMMA`, `GROUP_SEPARATOR`, `DATE_ORDER_DETECTED`, `DATE_DMY_DEFAULT`, `INVALID_DATE_TEXT`, `DATE_UNSUPPORTED_TEXT`, `LEADING_ZERO_TEXT`, `MIXED_TYPE_TEXT`, `PRECISION_TEXT`, `FORMULA_LIKE_TEXT`, `EMPTY_COLUMN`, `ENCODING_FALLBACK`, `DELIMITER_INFERRED`.

Nhãn hiển thị (UI dùng đúng chuỗi này):

| reasonCode | Nhãn |
|---|---|
| `DECIMAL_DOT` | `số · dấu chấm thập phân` |
| `DECIMAL_COMMA` | `số · dấu phẩy thập phân` |
| `GROUP_SEPARATOR` | `số · dấu phân cách nghìn` |
| `DATE_ORDER_DETECTED` | `ngày · thứ tự tự nhận` |
| `DATE_DMY_DEFAULT` | `ngày · mặc định ngày/tháng/năm` |
| `INVALID_DATE_TEXT` | `ngày không hợp lệ · giữ chữ` |
| `DATE_UNSUPPORTED_TEXT` | `ngày chưa hỗ trợ · giữ chữ` |
| `LEADING_ZERO_TEXT` | `mã có số 0 đầu · giữ chữ` |
| `MIXED_TYPE_TEXT` | `cột trộn kiểu · giữ chữ` |
| `PRECISION_TEXT` | `số vượt độ chính xác · giữ chữ` |
| `FORMULA_LIKE_TEXT` | `giống công thức · giữ chữ` |
| `EMPTY_COLUMN` | `cột rỗng` |
| `ENCODING_FALLBACK` | `đã tự chọn bảng mã` |
| `DELIMITER_INFERRED` | `đã tự chọn dấu phân cách` |

## 5. Bất biến

- Không đọc file ngoài `items`; không ghi file nguồn (chỉ `_unchanged` xác nhận).
- Không thêm route ghi mới; import vẫn đi qua approval/permit/read-back hiện có.
- Không log raw cell/value/path; report là metadata do server trả, không ghi xuống log.

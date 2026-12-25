# Hợp đồng 012 · Đầu vào và đầu ra của từng bước

**Ngày** 2026-12-10 · **Đặc tả** [spec.md](../spec.md) · **Kế hoạch** [plan.md](../plan.md) · **Thực thể** [data-model.md](../data-model.md)

Tài liệu này đi hết hành trình 10 bước của bài toán công ty sữa (spec mục 1–2). Mỗi bước ghi: ai đưa gì vào, máy làm gì, ra cái gì, lỗi nào, và phép kiểm của bước đó.

**Mức chi tiết.** Bước 1–4 thuộc đợt 1: hợp đồng ở đây là hợp đồng để làm. Bước 5–10 thuộc đợt 2–3: đầu vào, đầu ra và phép kiểm đã chốt về nghĩa; tên trường có thể đổi khi lập plan của đợt đó, và mọi thay đổi phải sửa file này trước khi viết code.

**Quy ước chung**

- Mọi lệnh là `POST` JSON tới coordinator trên máy, kèm `X-Local-Token`, như các lệnh hiện có.
- Mọi phản hồi lỗi có dạng `{"error": {"code", "detail", "path"}}`.
- Không phản hồi nào chứa đường dẫn tuyệt đối. File được gọi bằng `fileId` và tên file.
- Số tiền và tổng là chuỗi thập phân, không dùng số thực.
- "Ví dụ" lấy theo bài toán đủ cỡ (2.000.000 dòng). "Kiểm" lấy theo fixture `F012-S` (mục 0).

## 0. Dữ liệu dùng để kiểm

Một bộ tạo dữ liệu, một hạt giống cố định, hai cỡ. Bộ tạo tự tính giá trị mong đợi (không gọi code sản phẩm) và ghi ra `expected.json` cạnh dữ liệu.

| | `F012-S` (kiểm thường xuyên) | `F012-L` (kiểm quy mô) |
| --- | --- | --- |
| `ban_hang.csv` | 80.000 dòng | 2.000.000 dòng |
| `khach_hang.csv` | 30.000 dòng | 40.000 dòng |
| `san_pham.xlsx` | 40 dòng, một sheet | 800 dòng |

`san_pham` để ở XLSX để mỗi lần kiểm đều đi qua cả hai loại file (LD-D11).

Cột của `ban_hang`: `Ma_giao_dich`, `Ma_don`, `Ngay`, `Ma_khach`, `SKU`, `Kenh_ban`, `So_luong`, `Don_gia`, `Doanh_thu`, `Ghi_chu`.
Cột của `khach_hang`: `Ma_khach`, `Ten_khach`, `Vung`, `Chi_nhanh`, `Dia_chi`, `Dien_thoai`. Cột của `san_pham`: `SKU`, `Ten_san_pham`, `Danh_muc`, `Don_gia`.

Lỗi cài sẵn trong `F012-S`, biết trước theo cách dựng:

| Lỗi | Số lượng |
| --- | --- |
| Dòng lặp mã giao dịch | 48 dòng: 36 giống hệt một dòng đứng trước, 12 trùng mã nhưng khác `Doanh_thu`. Cả 48 dòng viết ngày dạng `YYYY-MM-DD` |
| Mã giao dịch khác nhau | 79.952 |
| `Ma_khach` để trống | 120 dòng, không dòng nào nằm trong 48 dòng lặp |
| `Ma_khach` có giá trị và có trong `khach_hang` | 79.880 dòng |
| `Ngay` viết `YYYY-MM-DD` / `MM-DD-YYYY` | 72.000 / 8.000 dòng |
| `Kenh_ban` | đúng 30 giá trị khác nhau |
| `Vung` trong `khach_hang` | `Hà Nội` 9.000 · `HN` 1.200 · `ha noi` 800 · `Đà Nẵng` 8.000 · `TP.HCM` 11.000 |
| `Ghi_chu` | có ô trống; không bài toán nào dùng cột này |

Bộ tạo phải tự khẳng định bốn điều, nếu sai thì dừng: `ban_hang` và `khach_hang` đều vượt ngưỡng "vào đủ" của bước 2; `san_pham` nằm dưới ngưỡng; mọi `SKU` trong `ban_hang` có trong `san_pham`; `Ma_giao_dich` là cột gần-khoá duy nhất của cả bộ (mọi cột chữ khác hoặc duy nhất 100%, hoặc dưới 99%).

## Bước 1 · Chọn nguồn và trả lời về định dạng

**Người dùng đưa vào:** thư mục đã chọn bằng hộp thoại hiện có, và danh sách file được tick.

`POST /api/large/select`

```json
{"items": [{"relativePath": "ban_hang.csv"}, {"relativePath": "khach_hang.csv"}, {"relativePath": "san_pham.xlsx"}]}
```

**Máy làm:** kiểm file nằm trong thư mục đã chọn, đúng đuôi, trong giới hạn của luồng này (research B11); đọc 1 MiB đầu của mỗi CSV để nhận bảng mã và dấu phân cách; đọc danh sách sheet của XLSX. Chưa đọc dữ liệu.

**Ra:**

```json
{
  "selectionId": "sel_…",
  "files": [
    {"fileId": "f_…", "name": "ban_hang.csv", "kind": "csv", "bytes": 188743680,
     "reading": {"encoding": "utf-8-sig", "delimiter": ",", "headerRow": 1}, "tableName": "ban_hang"},
    {"fileId": "f_…", "name": "san_pham.xlsx", "kind": "xlsx", "bytes": 41200,
     "sheets": ["San_pham"], "tableName": "san_pham"}
  ],
  "questions": [],
  "ready": true
}
```

Khi máy không tự quyết được, `ready` là `false` và `questions` nêu đúng việc cần trả lời:

| `questions[].kind` | Khi nào | Trả lời bằng |
| --- | --- | --- |
| `delimiter` | CSV có hơn một dấu phân cách hợp lý | một trong các `candidates` |
| `sheet` | XLSX có hơn một sheet có dữ liệu | tên sheet |
| `tableName` | hai file cho ra cùng tên bảng | tên mới |

`POST /api/large/reading` với `{selectionId, answers: [{questionId, value}]}` trả lại đúng cấu trúc trên; lặp tới khi `ready` là `true`.

**Lỗi:** `LD_SOURCE_OUTSIDE` (file ngoài thư mục đã chọn), `LD_SOURCE_UNSUPPORTED` (không phải `.csv`/`.xlsx`), `LD_SOURCE_LIMIT` (vượt giới hạn; `detail` nêu giới hạn nào), `LD_SOURCE_UNREADABLE`.

**Kiểm K1:** ba file được nhận; bảng mã và dấu phân cách đúng với `expected.json`; `questions` rỗng; `ready` đúng. Thêm một CSV dùng cả `;` và `,` hợp lý: có đúng một câu hỏi `delimiter`, trả lời xong thì `ready`. Thêm một file ngoài thư mục: `LD_SOURCE_OUTSIDE`. Sau K1, cả ba file gốc còn nguyên từng byte.

## Bước 2 · Lượt đọc A: lập hồ sơ, tìm lỗi, chọn mẫu

**Người dùng đưa vào:** một lần bấm.

`POST /api/large/scan/start` với `{selectionId}` → `{"jobId": "job_…"}`. Lệnh trả về ngay; việc đọc chạy nền.

`POST /api/large/scan/status` với `{jobId}`:

```json
{"state": "running", "currentFile": "ban_hang.csv", "fileIndex": 1, "fileCount": 3,
 "rowsRead": 1200000, "bytesRead": 113246208, "bytesTotal": 188743680}
```

`state` là `queued`, `running`, `done`, `cancelled` hoặc `failed`. Số dòng chưa biết trước khi đọc xong, nên phần trăm tính theo byte; `rowsRead` là số thật đã đọc.

`POST /api/large/scan/cancel` với `{jobId}` → `{"state": "cancelled"}`. Kết quả dở bị bỏ.

**Máy làm, trong một lượt cho mỗi file, không giữ dòng nào ngoài mẫu:**

1. Đếm cho từng cột: ô có giá trị, ô trống, kiểu, số giá trị khác nhau, nhỏ nhất, lớn nhất, các dạng ngày và số, biến thể cách viết.
2. Tìm khoá của mỗi bảng. Với mỗi **cột gần-khoá** (cột kiểu chữ, không có ô trống, số giá trị khác nhau từ 99% số dòng trở lên nhưng chưa đủ 100%), tách các dòng lặp thành "giống hệt" và "khác nội dung". Tên cột không tham gia vào quy tắc này.
3. Đo tỷ lệ khớp mã giữa các bảng trên mọi dòng.
4. Chọn mẫu theo research B7–B8.

**Quy tắc chọn mẫu (đủ để một bộ kiểm độc lập tính lại):**

- **Cân nặng** của một bảng = số byte UTF-8 của `json.dumps([tiêu đề, *các dòng], ensure_ascii=False, separators=(",", ":"))`, mọi ô là chuỗi. Cách tính này cố ý đơn giản để bộ kiểm tự tính lại được.
- Trần `B` = 2 MiB cân nặng cho **cả lần ghi** (mọi bảng vào đủ cộng mọi bảng mẫu). Con số này suy từ số đo ngày 07–08/12 (gói chuyển thật nặng khoảng 3,3 lần CSV và bị chặn ở 8 MiB); đợt 0 đo lại trên Excel thật và sửa hằng số nếu cần.
- Bảng **vào đủ** khi cân nặng của riêng nó không quá 25% của `B` (512 KiB). Các bảng còn lại được lấy mẫu.
- Nếu gói chuyển thật vẫn bị từ chối vì vượt 8 MiB ở bước 4, máy hạ `t` một bậc và dựng lại; việc này được ghi trong `samplePlan.lowered`.
- Khoá lấy mẫu: cột là khoá của một bảng danh mục, có mặt ở mọi bảng được lấy mẫu; nếu nhiều cột thì lấy cột của bảng danh mục nhiều dòng nhất.
- `u(khoá)` = 8 byte đầu của `sha256(chuẩn_hoá(khoá))` chia cho 2^64. Chuẩn hoá: bỏ khoảng trắng đầu cuối, gộp khoảng trắng liên tiếp, `casefold`.
- Giữ dòng khi `u < t`. `t` là bậc lớn nhất trong thang `1, 1/2, 1/5, 1/10, 1/20, 1/50, 1/100, 1/200, 1/500, 1/1000, 1/2000, 1/5000, 1/10000` sao cho tổng cân nặng của bảng vào đủ cộng mọi bảng mẫu không quá `B`. Mọi bảng mẫu dùng chung một `t`.
- Dòng có khoá trống không vào mẫu theo khoá. Mỗi bảng mẫu kèm tối đa 3 dòng ví dụ cho mỗi loại phát hiện, ghi ở khối riêng (bước 4), không tính vào `t`.

**Ra (khi `state` là `done`):** `POST /api/large/scan/result` với `{jobId}`

```json
{
  "scanId": "scan_…",
  "sourceSetHash": "sha256:…",
  "dataProfile": {"schemaVersion": "1.1", "scope": "full", "tables": [], "findings": []},
  "dataModel": {"schemaVersion": "1.0", "tables": [], "relationships": [], "warnings": []},
  "duplicateKeys": [
    {"tableId": "tbl_…", "table": "ban_hang", "columns": ["Ma_giao_dich"],
     "identicalRows": 900, "conflictingRows": 300, "exampleRows": [41207, 88133, 90210]}
  ],
  "samplePlan": {
    "budgetBytes": 2097152, "key": "Ma_khach", "threshold": "1/200", "lowered": 0,
    "tables": [
      {"table": "san_pham", "mode": "full", "rows": 800, "totalRows": 800},
      {"table": "khach_hang", "mode": "sample", "rows": 203, "totalRows": 40000, "keysKept": 203, "keysTotal": 40000},
      {"table": "ban_hang", "mode": "sample", "rows": 10140, "totalRows": 2000000, "keysKept": 203, "keysTotal": 40000}
    ]
  },
  "passA": {"elapsedSeconds": 0, "peakMemoryBytes": 0}
}
```

`dataProfile` và `dataModel` theo đúng hợp đồng của 006 và 007. `duplicateKeys` là khối mới. Các số trong `samplePlan` của ví dụ là minh hoạ; số thật do quy tắc trên quyết định.

**Lỗi:** `LD_SCAN_BUSY` (phiên đang có một việc đọc), `LD_SOURCE_CHANGED` (file đổi trong lúc đọc; việc dừng ở `failed`), `LD_SOURCE_LIMIT` (vượt số dòng), `LD_DECODE_FAILED` (kèm tên file và số dòng), `LD_JOB_UNKNOWN` (không có việc này trong phiên), `LD_JOB_NOT_DONE` (hỏi kết quả của việc chưa xong, đã huỷ hoặc đã hỏng).

**Kiểm K2 (chạy lại K1 trước):**

- `dataProfile` và `dataModel` **bằng từng trường** với kết quả của `build_data_profile` + `build_data_model` hiện có chạy trên cùng dữ liệu nạp vào bộ nhớ, trừ các trường được liệt kê là khác trong hợp đồng. Phép so này chỉ chạy trên `F012-S` chia nhỏ còn 20.000 dòng `ban_hang` để nằm trong giới hạn 400.000 ô của bộ đo cũ.
- Trên `F012-S` đủ cỡ: `ban_hang` 80.000 dòng; 79.952 mã giao dịch khác nhau; `duplicateKeys` báo 36 giống hệt và 12 khác nội dung; `Ma_khach` trống 120; `Kenh_ban` có 30 giá trị; `Ngay` có hai dạng 72.000 và 8.000; quan hệ `ban_hang.Ma_khach → khach_hang.Ma_khach` khớp 79.880 / 80.000; `ban_hang.SKU → san_pham.SKU` khớp 80.000 / 80.000.
- `samplePlan` bằng đúng kết quả bộ kiểm tự tính từ quy tắc ở trên: cùng khoá, cùng `t`, cùng số dòng mỗi bảng.
- Chạy hai lần: `scanId` khác nhau; `passA.elapsedSeconds` và `passA.peakMemoryBytes` là số đo của từng lần, phải có và lớn hơn 0 nhưng được phép khác nhau; mọi thứ còn lại giống hệt.
- Huỷ khi `rowsRead` vượt 10.000: `state` thành `cancelled`; `scan/result` trả `LD_JOB_NOT_DONE`; phiên bắt đầu lại được từ bước 2.
- Trong lúc đọc, `scan/status` trả lời trong dưới 1 giây và `rowsRead` không giảm.
- Ba file gốc còn nguyên từng byte.

## Bước 3 · Xem phát hiện

**Người dùng đưa vào:** không gì. Màn hình đọc `scan/result`.

**Ra trên màn hình, chưa có bài toán nào:** chỉ các phát hiện về cấu trúc (LD-FR14):

| Hiện | Không hiện ở bước này |
| --- | --- |
| Mỗi bảng: số dòng, khoá, loại bảng | Thẻ thiếu mã, số âm, giá trị 0 (chờ bài toán, bước 6) |
| Quan hệ đã đo kèm tỷ lệ khớp | |
| Dòng lặp khoá: "1.200 dòng lặp mã giao dịch: 900 giống hệt, 300 khác nội dung" | |
| Cột có nhiều dạng ngày, số dạng chữ, biến thể cách viết | |

Dòng lặp khoá là một mục chờ quyết định, với đúng ba lựa chọn: **Bỏ các dòng giống hệt** · **Giữ tất cả** · **Xem các dòng khác nội dung**. Không có lựa chọn nào bỏ dòng khác nội dung một cách tự động (LD-D04).

`POST /api/large/duplicate-decision` với `{scanId, tableId, choice}` → `{"rowsAfter": 1999100}` cho `choice = "drop_identical"`.

**Kiểm K3 (chạy lại K1–K2):** trước quyết định, không số dòng nào đổi. Chọn `drop_identical` trên `F012-S`: `rowsAfter` = 79.964; 12 dòng khác nội dung vẫn được tính. Chọn `keep_all`: `rowsAfter` = 80.000. Không có lựa chọn nào khác được nhận.

## Bước 4 · Ghi mẫu vào Excel và khoá sheet mẫu

**Người dùng đưa vào:** một lần xác nhận ghi mẫu (hoặc lấy mẫu lại theo khoá khác).

`POST /api/large/sample/prepare` với `{scanId}`:

```json
{
  "sampleId": "smp_…",
  "sheets": [
    {"table": "ban_hang", "sheetName": "Mẫu · ban_hang", "mode": "sample", "rows": 10140, "totalRows": 2000000,
     "marker": {"property": "LocalDataCopilotSample", "value": "v1:smp_…:tbl_…"},
     "label": "Mẫu: 10.140 trong 2.000.000 dòng · lấy theo Ma_khach, 1/200", "contentHash": "sha256:…"},
    {"table": "san_pham", "sheetName": "san_pham", "mode": "full", "rows": 800, "totalRows": 800,
     "marker": null, "label": null, "contentHash": "sha256:…"}
  ],
  "examples": {"sheetName": "Mẫu · ví dụ lỗi", "rows": 9,
               "marker": {"property": "LocalDataCopilotSample", "value": "v1:smp_…:examples"}},
  "importItems": []
}
```

Máy ghi mỗi bảng thành một file CSV trong thư mục tạm có đánh dấu của coordinator. `POST /api/large/sample/import` với `{sampleId, preparationId, expectedClaimVersion, existingNames: [..], dateSystem?}` chạy `inventory → review-import → packages` trên máy chủ cho các file mẫu, vì chỉ máy chủ biết thư mục tạm. `preparationId` và `expectedClaimVersion` lấy từ `attach` hiện có; `existingNames` là tên sheet đang có trong workbook. Phản hồi 200: `{sampleId, transfer, sheets: [{table, sheetName, mode, rows, marker, label}], examples}` — `transfer` là nguyên kết quả của đường `packages` hiện có và `sheetName` là tên cuối cùng sau khi tránh trùng `existingNames`; `sample/confirm` kiểm theo tên cuối cùng này. Lỗi: `DP_*` (HTTP 409), `LD_JOB_UNKNOWN`, `INVALID_REQUEST`. Phản hồi không có đường dẫn tuyệt đối và không có tên thư mục tạm. `importItems` giữ lại trong phản hồi của `prepare` chỉ để tương thích. Task pane ghi các gói của `transfer` bằng đường ghi hiện có, tạo Table, gắn thuộc tính `marker` lên sheet, ghi `label` vào dòng ghi chú phía trên bảng, rồi báo lại bằng `sample/confirm`:

`POST /api/large/sample/confirm` với `{sampleId, sheets: [{table, sheetName, rowsWritten}]}` → `{"state": "written"}`. Sau đó thư mục tạm bị xoá.

`POST /api/large/sample/resample` với `{scanId, key}` chạy lại lượt A cho các bảng mẫu với khoá mới (trả `jobId`, theo dõi như bước 2), rồi lặp lại bước 4.

**Chặn sheet mẫu làm nguồn tính (LD-D14):**

- Task pane đọc thuộc tính `LocalDataCopilotSample` của sheet chứa vùng chọn; có thì không gửi, và hiện: "Sheet này là mẫu (10.140 trong 2.000.000 dòng). Con số phải tính trên file gốc."
- `/api/assistant/ingest` từ chối bằng `AF_SAMPLE_SOURCE` khi vùng chọn mang `sampleMarker`, hoặc khi hash nội dung trùng `contentHash` của một bảng mẫu do tiến trình này tạo.

**Sửa tay trên sheet mẫu (LD-D07):** không lệnh nào của luồng này đọc lại giá trị từ sheet mẫu. Sửa một ô không đổi `scan/result` và không tạo quy tắc.

**Sửa tại chỗ của 008, 009A, 010 (LD-D21):** các tính năng này chỉ chạy trên một bảng đã được nhận làm nguồn của trợ lý. Sheet mẫu bị từ chối làm nguồn, nên chúng không với tới sheet mẫu; bảng vào đủ (`san_pham`) vẫn dùng được như hiện nay.

**Kiểm K4 (chạy lại K1–K3):**

- Với mỗi bảng mẫu: mọi dòng trong file tạm có `u(Ma_khach) < t`; mọi dòng của file gốc có `u(Ma_khach) < t` đều có trong file tạm; không thừa, không thiếu.
- Mọi `Ma_khach` trong mẫu `ban_hang` có trong mẫu `khach_hang`.
- `san_pham` có đủ 40 dòng, `marker` là `null`.
- Tổng cân nặng của mọi bảng ghi vào Excel không quá `B`.
- Dòng ví dụ lỗi nằm ở khối `examples`, không nằm trong bảng mẫu.
- Gửi một bảng mẫu qua `/api/assistant/ingest` (có `sampleMarker`, rồi không có `sampleMarker` nhưng đúng nội dung): cả hai trả `AF_SAMPLE_SOURCE`. Gửi `san_pham`: được nhận.
- `sample/import` trả gói cho đúng các sheet của mẫu, số dòng mỗi gói bằng `rows`, phản hồi không có đường dẫn.
- Phần chỉ kiểm được trên Excel thật (sheet có nhãn, có thuộc tính, Table được tạo): ghi `Not run` cho tới khi chạy trên Excel.

> **Thay đổi ngày 2026-12-15.** Phần từ đây tới hết "Bước 10" và các mức K5–K10 không còn hiệu lực. Bước 5–8 theo [hợp đồng 013](../../013-large-data-clean-rules/contracts/workflow-io.md) (thứ tự Thẻ → Quy tắc → Bài toán → file sạch). Bước 9–10 chờ hợp đồng của đợt 3. Nội dung cũ giữ lại để tra.

## Bước 5 · Nêu các bài toán *(đợt 2)*

**Người dùng đưa vào:** danh sách bài toán, mỗi bài toán một câu.

`POST /api/large/problems` với `{scanId, problems: ["Doanh thu theo vùng", "Nhóm khách hàng lớn nhất", "Sản phẩm bị trả nhiều"]}`

**Máy làm:** với mỗi câu, gọi AI một lần bằng đúng gói đã có của 007: đề bài và cấu trúc lấy từ `dataModel` (tên bảng, tên cột, kiểu, khoá, số dòng, quan hệ đã đo). Không có giá trị ô, không có dòng mẫu, không có đường dẫn. Tên bảng và cột AI trả về được đối chiếu với `dataModel`; tên không tồn tại bị bỏ.

**Ra:** mỗi bài toán một phạm vi theo hợp đồng `problemScope` của 007: chỉ số, các cột dùng, các phép nối cần, và những phép nối cần người dùng chọn đường.

```json
{"problems": [{"problemId": "pb_…", "prompt": "Doanh thu theo vùng", "metric": "Doanh thu",
  "uses": [{"table": "ban_hang", "column": "Doanh_thu"}, {"table": "khach_hang", "column": "Vung"}],
  "joins": [{"from": "ban_hang.Ma_khach", "to": "khach_hang.Ma_khach", "matchRate": 0.999}]}],
 "usedColumns": [{"table": "ban_hang", "columns": ["Doanh_thu", "Ma_khach"]}, {"table": "khach_hang", "columns": ["Ma_khach", "Vung"]}]}
```

**Kiểm K5 (chạy lại K1–K4; AI được thay bằng bộ trả lời cố định):** gói gửi đi không chứa giá trị ô nào của fixture (dò từng giá trị của `Ten_khach` và `Ma_giao_dich` trong gói); phản hồi nêu cột `khong_ton_tai` thì cột đó bị bỏ; `usedColumns` là hợp của ba bài toán và không có `Ghi_chu`.

## Bước 6 · Lượt đọc B và thẻ quyết định *(đợt 2)*

**Người dùng đưa vào:** không gì để bắt đầu; sau đó là lựa chọn cho từng thẻ.

`POST /api/large/evidence/start` với `{scanId}` → `{jobId}`; theo dõi và huỷ như bước 2.

**Máy làm:** đọc lại các file, chỉ lấy các cột trong `usedColumns`, và tính bằng chứng cho từng thẻ theo đúng điều kiện và phương án của 011 (thiếu mã, số âm, giá trị 0 đáng ngờ, ô trống ở cột số, xác nhận cách hiểu cột). Quyết định về dòng lặp ở bước 3 được áp trước khi đếm.

**Ra:** danh sách thẻ theo hợp đồng thẻ của 011, mỗi phương án kèm số dòng được tính và tổng sau khi áp.

```json
{"cards": [{"kind": "card_missing_link", "table": "ban_hang", "column": "Ma_khach",
  "evidence": {"rows": 3000, "sums": [{"column": "Doanh_thu", "sum": "1200000000"}]},
  "options": [{"choice": "drop", "rowsCounted": 1996100}, {"choice": "na", "rowsCounted": 1999100}, {"choice": "keep", "rowsCounted": 1999100}]}]}
```

Người dùng quyết bằng sổ quyết định của 010/011. Còn thẻ chưa quyết thì bước 7 trở đi bị khoá.

**Kiểm K6 (chạy lại K1–K5):** trên `F012-S` với lựa chọn `drop_identical` ở bước 3: thẻ thiếu mã `Ma_khach` có 120 dòng và tổng `Doanh_thu` đúng với `expected.json`; phương án bỏ cho 79.844 dòng; không có thẻ nào cho `Ghi_chu`; lượt đọc B không mở cột ngoài `usedColumns` (kiểm bằng bộ đếm cột đã đọc trong kết quả việc).

## Bước 7 · Quy tắc và gộp nhóm *(đợt 2)*

**Người dùng đưa vào:** bấm vào một phát hiện để tạo quy tắc; duyệt từng quy tắc.

`POST /api/large/rules/propose` với `{scanId, findingId}` → một quy tắc đề xuất, diễn đạt bằng phép của danh mục Typed:

```json
{"ruleId": "rule_…", "name": "Thống nhất tên vùng", "order": 2, "table": "khach_hang", "column": "Vung",
 "kind": "replace_values", "map": {"HN": "Hà Nội", "ha noi": "Hà Nội"},
 "origin": "finding", "state": "proposed",
 "preview": {"sampleRowsChanged": 11, "examples": [{"before": "HN", "after": "Hà Nội"}]}}
```

`POST /api/large/rules/approve` với `{ruleId}`; `rules/reorder`; `rules/remove`. `preview` tính trên mẫu, chỉ để xem (LD-FR17).

**Thư viện quy tắc (LD-D15):** quy tắc đã duyệt được ghi vào thư viện trên máy. Khi một cột của nguồn mới khớp một mục trong thư viện, máy tự đề xuất quy tắc với `origin: "library"` kèm số dòng khớp. Không có lần gọi AI nào trên đường này.

**Gộp nhóm (LD-D16):**

`POST /api/large/grouping/disclosure` với `{scanId, table, column}` trả đúng gói sẽ gửi, để màn hình hiện trước:

```json
{"column": "Kenh_ban", "distinct": 30,
 "values": [{"value": "Shopee Mall", "rows": 410000}, {"value": "SP Live", "rows": 12000}]}
```

Cột có hơn 200 giá trị khác nhau: `LD_GROUPING_TOO_MANY`, không có gói nào được dựng.

`POST /api/large/grouping/propose` với `{scanId, table, column, acknowledged: true}` gửi đúng gói trên cho AI. Máy kiểm phản hồi: mỗi giá trị thuộc đúng một nhóm; giá trị không có trong dữ liệu bị bỏ; giá trị AI bỏ sót được xếp vào trạng thái "chưa có nhóm". Kết quả là một bảng tra chờ duyệt từng dòng:

```json
{"lookupId": "lk_…", "column": "Kenh_ban", "groupColumn": "Nhom_kenh",
 "rows": [{"value": "Shopee Mall", "group": "Shopee", "rows": 410000, "state": "proposed"},
          {"value": "ShopeeFood", "group": null, "rows": 9000, "state": "unassigned"}]}
```

Bảng tra đã duyệt thành một quy tắc nối bảng; cột `Kenh_ban` giữ nguyên (LD-FR22).

**Sổ nhu cầu phép (LD-D18):** khi một phát hiện không có loại quy tắc nào xử lý được, `rules/propose` trả `{"state": "unsupported", "need": {"table", "column", "shape", "rows"}}` và ghi một dòng vào sổ nhu cầu trên máy. Dòng trong sổ không bao giờ được chạy; nó chỉ cho biết phép nào thiếu nhiều nhất. AI không thêm được phép hay loại quy tắc.

**Kiểm K7 (chạy lại K1–K6; AI thay bằng bộ trả lời cố định):** quy tắc vùng đề xuất đúng hai giá trị cần đổi; quy tắc ngày nhận đúng hai dạng. Gói gộp nhóm của `Kenh_ban` chỉ có 30 giá trị và số dòng, không có trường nào khác. `Ten_khach` (30.000 giá trị): `LD_GROUPING_TOO_MANY` và bộ trả lời AI không bị gọi. Phản hồi chứa một giá trị bịa: bị bỏ. Một nguồn thứ hai có cột `Vung` cùng cách viết: quy tắc được đề xuất từ thư viện, bộ trả lời AI không bị gọi. Một phát hiện không có loại quy tắc tương ứng: trả `unsupported`, sổ nhu cầu có thêm đúng một dòng, không quy tắc nào được tạo.

## Bước 8 · Lượt đọc C: chạy thử quy tắc *(đợt 2)*

**Người dùng đưa vào:** một lần bấm.

`POST /api/large/dryrun/start` với `{scanId}` → `{jobId}`; theo dõi và huỷ như bước 2.

**Máy làm:** đọc lại mọi file theo luồng, áp quyết định dòng lặp, các quyết định thẻ và mọi quy tắc đã duyệt theo thứ tự. Không ghi gì ra file gốc hay Excel.

**Ra:**

```json
{"dryRunId": "dry_…", "rulesHash": "sha256:…",
 "rules": [{"ruleId": "rule_…", "name": "Thống nhất tên vùng", "rowsChanged": 48210, "rowsUnhandled": 12,
            "unhandledShapes": [{"shape": "chữ thường không dấu", "rows": 12}]}],
 "tables": [{"table": "ban_hang", "rowsIn": 2000000, "rowsOut": 1999100,
             "controlTotals": [{"column": "Doanh_thu", "sum": "…"}, {"column": "So_luong", "sum": "…"}]}]}
```

**Kiểm K8 (chạy lại K1–K7):** trên `F012-S`: quy tắc ngày đổi 8.000 dòng, 0 dòng chưa xử lý; quy tắc vùng đổi 2.000 dòng (`HN` 1.200 + `ha noi` 800); `ban_hang.rowsOut` = 79.964 với `drop_identical`; tổng `Doanh_thu` bằng `expected.json`. Sửa fixture thêm 5 dòng ngày viết `DD/MM/YY`: `rowsUnhandled` = 5 và có một `unhandledShapes`. File gốc còn nguyên từng byte.

## Bước 9 · Gói xuất sang Power BI *(đợt 3)*

**Người dùng đưa vào:** thư mục đích, khác thư mục nguồn.

`POST /api/large/export` với `{dryRunId, destination}`. Chỉ nhận `dryRunId` có `rulesHash` trùng danh sách quy tắc hiện tại; nếu quy tắc đã đổi sau lần chạy thử thì `LD_DRYRUN_STALE`.

**Ra: một thư mục gồm**

| File | Nội dung |
| --- | --- |
| `queries/ban_hang.pq`, `queries/khach_hang.pq`, `queries/san_pham.pq` | Truy vấn Power Query sinh tự động từ quy tắc. Mở đúng một file nguồn qua tham số `ThuMucNguon`; không mở gì khác |
| `queries/Nhom_kenh.pq` | Bảng tra gộp nhóm, giá trị nằm ngay trong truy vấn |
| `model.json` | Quan hệ đã xác nhận; chỉ số (tên, bảng, cột, phép tổng hợp, điều kiện lọc sinh từ quyết định) |
| `pages.json` | Mỗi bài toán một trang: tên, chỉ số, trường phân nhóm, loại biểu đồ đề xuất |
| `reconcile.json` | Số dòng và tổng kiểm soát của từng bảng, lấy từ bước 8 |
| `HUONG_DAN.md` | Các bước dựng báo cáo bằng tay và cách so số |

Hai bài toán dùng cùng tên chỉ số với định nghĩa khác nhau: `LD_MEASURE_CONFLICT`, kèm hai định nghĩa, và không có gói nào được ghi (LD-FR24).

**Kiểm K9 (chạy lại K1–K8):** mỗi truy vấn chỉ chứa một lệnh mở file và tên file đó thuộc danh sách đã chọn; không truy vấn nào có lệnh gọi web, cơ sở dữ liệu hay file khác (dò theo danh sách hàm bị cấm). Bài toán 1 và 2 cùng trỏ một chỉ số `Doanh thu`. `reconcile.json` bằng đúng `tables` của bước 8. Tạo xung đột tên chỉ số: `LD_MEASURE_CONFLICT`, thư mục đích trống. Thư mục nguồn không có file mới.

## Bước 10 · Nạp vào Power BI và đối chiếu *(đợt 3)*

**Người dùng đưa vào:** dựng báo cáo theo `HUONG_DAN.md`, nạp dữ liệu, rồi nhập số dòng và tổng mà Power BI hiển thị cho từng bảng.

`POST /api/large/reconcile` với `{dryRunId, observed: [{table, rows, totals: [{column, sum}]}]}`

**Ra:**

```json
{"tables": [{"table": "ban_hang", "rows": {"expected": 1999100, "observed": 1999100, "match": true},
             "totals": [{"column": "Doanh_thu", "expected": "…", "observed": "…", "match": true}]}],
 "allMatch": true}
```

Add-in không nhìn thấy Power BI; phép đối chiếu này so số người dùng nhập với số của bước 8.

**Kiểm K10 (chạy lại K1–K9):** nhập đúng số: `allMatch` đúng; nhập lệch một dòng: bảng đó `match` sai và nêu rõ cột lệch. Nạp gói thật vào Power BI Desktop: chạy được thì ghi kết quả, không thì ghi `Blocked` kèm lỗi môi trường chính xác.

## Bảng kiểm cộng dồn

`py tools/flow_check.py --through N` chạy từ bước 1 tới bước N trên một coordinator riêng ở cổng tạm, với dữ liệu `F012-S` sinh vào thư mục tạm. Mỗi mức gồm mọi mức trước nó.

| Mức | Chạy lại | Khẳng định mới | Đợt |
| --- | --- | --- | --- |
| K1 | — | Nhận file, nhận dạng định dạng, câu hỏi định dạng | 1 |
| K2 | K1 | Hồ sơ, khoá, khớp mã, dòng lặp, kế hoạch mẫu; tiến trình; huỷ; chạy lại giống hệt | 1 |
| K3 | K1–K2 | Quyết định dòng lặp | 1 |
| K4 | K1–K3 | Nội dung mẫu, trần, khối ví dụ, chặn sheet mẫu | 1 |
| K5 | K1–K4 | Gói gửi AI chỉ có cấu trúc; lọc tên lạ | 2 |
| K6 | K1–K5 | Bằng chứng thẻ trên toàn file; chỉ đọc cột cần | 2 |
| K7 | K1–K6 | Quy tắc, thư viện, gộp nhóm và ngưỡng 200 | 2 |
| K8 | K1–K7 | Chạy thử: dòng đổi, dòng sót, tổng kiểm soát | 2 |
| K9 | K1–K8 | Gói xuất: truy vấn, chỉ số, số đối chiếu | 3 |
| K10 | K1–K9 | Đối chiếu | 3 |

`--scale large` chạy cùng các mức trên `F012-L` và ghi thêm thời gian và bộ nhớ đỉnh của từng lượt đọc. Mức này không có ngưỡng đạt hay trượt về thời gian (LD-D06); nó ghi mốc.

Mỗi lần chạy in một dòng cho mỗi khẳng định: `PASS`, `FAIL` kèm giá trị mong đợi và giá trị nhận được, hoặc `NOT RUN` kèm lý do. Lệnh trả mã khác 0 khi có `FAIL`.

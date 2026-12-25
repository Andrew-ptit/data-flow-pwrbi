# Thực thể 012

**Ngày** 2026-12-10 · **Đặc tả** [spec.md](spec.md) · **Hợp đồng từng bước** [contracts/workflow-io.md](contracts/workflow-io.md)

Mọi thực thể sống trong bộ nhớ của coordinator, gắn với một phiên, và mất khi phiên đóng, trừ `RuleLibrary` (file trên máy) và `ExportPackage` (thư mục người dùng chọn). Không thực thể nào chứa đường dẫn tuyệt đối trong phần trả về cho task pane.

## Sơ đồ phụ thuộc

```text
SourceSelection ──► ScanJob ──► ScanResult ──► SamplePlan ──► SampleWrite
                                    │
                                    ├──► DuplicateDecision
                                    ├──► ProblemSet ──► EvidenceJob ──► Cards + Decisions (sổ của 010/011)
                                    ├──► Rule[] ◄── RuleLibrary
                                    │      └──► GroupingLookup
                                    └──► DryRunJob ──► DryRunResult ──► ExportPackage ──► Reconciliation
```

Mũi tên là "phải có trước". Đổi một thực thể làm mọi thực thể phía sau nó mất hiệu lực.

## Đợt 1

### SourceSelection (bước 1)

| Trường | Kiểu | Ghi chú |
| --- | --- | --- |
| `selectionId` | chuỗi | cấp mới mỗi lần chọn |
| `files[]` | `fileId`, `name`, `kind` (`csv` / `xlsx`), `bytes`, `stamp` (kích thước, thời điểm sửa), `tableName` | `fileId` suy từ đường dẫn tương đối và `stamp` |
| `files[].reading` | CSV: `encoding`, `delimiter`, `headerRow` · XLSX: `sheet` | đủ để đọc lại y hệt ở các lượt B, C |
| `questions[]` | `questionId`, `kind`, `fileId`, `candidates` | rỗng thì `ready` |
| `ready` | đúng / sai | chỉ `ready` mới bắt đầu lượt A được |

Quy tắc: tên bảng không trùng nhau; mọi file nằm trong thư mục đã chọn; tổng dung lượng trong giới hạn (research B11).

### ScanJob, EvidenceJob, DryRunJob (bước 2, 6, 8)

Cùng một hình dạng; mỗi phiên tối đa một việc đang chạy.

| Trường | Ghi chú |
| --- | --- |
| `jobId`, `kind` (`scan` / `evidence` / `dryrun`) | |
| `state` | `queued → running → done`, hoặc `→ cancelled`, hoặc `→ failed` |
| `currentFile`, `fileIndex`, `fileCount`, `rowsRead`, `bytesRead`, `bytesTotal` | cập nhật sau mỗi 5.000 dòng |
| `error` | chỉ khi `failed`: `code`, tên file, số dòng; không có giá trị ô |

Chuyển trạng thái: `cancelled` và `failed` là trạng thái cuối; kết quả dở bị bỏ. Việc `done` giữ kết quả cho tới khi có lượt đọc mới cùng loại hoặc phiên đóng.

### ScanResult (bước 2)

| Trường | Ghi chú |
| --- | --- |
| `scanId` | |
| `sourceSetHash` | hash của danh sách (`tableName`, `reading`, hash nội dung file) |
| `dataProfile` | hợp đồng 006, `scope = "full"` |
| `dataModel` | hợp đồng 007; là số đo duy nhất của bước Hiểu dữ liệu trong luồng này (LD-D19). `dataModel.dataModelHash` là hash của bản hiểu; luồng này không tạo `understandHash` hay `modelView` |
| `duplicateKeys[]` | `tableId`, `columns`, `identicalRows`, `conflictingRows`, `exampleRows` (tối đa 3 số thứ tự dòng) |
| `samplePlan` | xem dưới |
| `passA` | `elapsedSeconds`, `peakMemoryBytes` |

`ScanResult` mất hiệu lực khi một file nguồn đổi `stamp` hoặc hash; mọi lệnh sau đó trả `LD_SOURCE_CHANGED`.

### SamplePlan và SampleWrite (bước 2, 4)

| Trường | Ghi chú |
| --- | --- |
| `budgetBytes` | trần cân nặng của cả lần ghi |
| `key` | cột khoá lấy mẫu; `null` khi không bảng nào cần lấy mẫu |
| `threshold` | một bậc trong thang cố định, viết dạng `1/N` |
| `lowered` | số bậc đã hạ thêm vì gói thật vượt 8 MiB |
| `tables[]` | `table`, `mode` (`full` / `sample`), `rows`, `totalRows`, `keysKept`, `keysTotal` |

`SampleWrite`: `sampleId`, cho mỗi sheet `sheetName`, `marker`, `label`, `contentHash`, và `state` (`prepared → written`). `contentHash` được giữ suốt đời tiến trình để từ chối sheet mẫu làm nguồn tính (LD-D14).

### DuplicateDecision (bước 3)

`tableId`, `columns`, `choice` (`drop_identical` / `keep_all`), `rowsAfter`. Chưa có quyết định thì các bước 6 trở đi bị khoá cho bảng đó. Đổi quyết định làm bằng chứng thẻ và kết quả chạy thử mất hiệu lực.

## Đợt 2

### ProblemSet (bước 5)

`problems[]`: `problemId`, `prompt`, và phạm vi theo hợp đồng `problemScope` của 007 (`metric`, `uses`, `joins`). `usedColumns` là hợp các cột của mọi bài toán. Thêm hoặc sửa bài toán làm `EvidenceJob` cũ mất hiệu lực.

### Thẻ và quyết định (bước 6)

Dùng nguyên sổ quyết định của 010 và thẻ của 011. Khác biệt duy nhất: bằng chứng đến từ lượt đọc B trên file, không từ dòng trong phiên.

### Rule (bước 7)

| Trường | Ghi chú |
| --- | --- |
| `ruleId`, `name`, `order` | thứ tự áp dụng |
| `table`, `column` | |
| `kind` | `parse_dates`, `replace_values`, `lookup_group`, và các loại sửa đã có của 009A/010 |
| tham số | theo `kind`: bản đồ thay thế; danh sách dạng ngày; tham chiếu bảng tra |
| `origin` | `finding` / `library` / `grouping` |
| `state` | `proposed → approved`, hoặc bị gỡ |
| `preview` | số dòng mẫu đổi và vài cặp trước/sau; chỉ để xem |

Mỗi `kind` phải biên dịch được thành phép của danh mục Typed. `rulesHash` là hash của danh sách quy tắc đã duyệt theo thứ tự.

### RuleLibrary (bước 7)

File JSON trong thư mục dữ liệu ứng dụng của người dùng trên máy. Mỗi mục: `kind`, chữ ký để so khớp (tên cột đã chuẩn hoá và tập giá trị nguồn), tham số, ngày duyệt. Không bao giờ nằm trong gói gửi cho AI (LD-D15).

### GroupingLookup (bước 7)

`lookupId`, `table`, `column`, `groupColumn`, `rows[]`: `value`, `group`, `rows`, `state` (`proposed` / `approved` / `unassigned`). Chỉ khi không còn dòng `proposed` thì bảng tra mới thành một `Rule` loại `lookup_group`. Giá trị `unassigned` giữ nhóm trống và được báo trong kết quả chạy thử.

### DryRunResult (bước 8)

`dryRunId`, `rulesHash`, `rules[]` (`rowsChanged`, `rowsUnhandled`, `unhandledShapes`), `tables[]` (`rowsIn`, `rowsOut`, `controlTotals`). Mất hiệu lực khi `rulesHash` hiện tại khác.

## Đợt 3

### ExportPackage (bước 9)

Thư mục gồm `queries/*.pq`, `model.json`, `pages.json`, `reconcile.json`, `HUONG_DAN.md`. Gắn với một `dryRunId`. `model.json` giữ mỗi chỉ số một lần: `name`, `table`, `column`, `aggregation`, `conditions`.

### Reconciliation (bước 10)

Cho mỗi bảng: số dòng và từng tổng kiểm soát, mỗi cái có `expected` (từ `DryRunResult`), `observed` (người dùng nhập), `match`.

## Mã lỗi mới

| Mã | Khi nào |
| --- | --- |
| `LD_SOURCE_OUTSIDE`, `LD_SOURCE_UNSUPPORTED`, `LD_SOURCE_LIMIT`, `LD_SOURCE_UNREADABLE` | bước 1 |
| `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `LD_DECODE_FAILED` | các lượt đọc |
| `LD_SOURCE_CHANGED` | file nguồn đổi sau bước 1 |
| `AF_SAMPLE_SOURCE` | dùng sheet mẫu làm nguồn tính |
| `LD_GROUPING_TOO_MANY` | cột hơn 200 giá trị khác nhau |
| `LD_DRYRUN_STALE`, `LD_MEASURE_CONFLICT` | bước 9 |

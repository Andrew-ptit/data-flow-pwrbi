# Hợp đồng 015 · Bổ sung cho lối vào, bước 1, bước 2 và bước 4

Tài liệu này **bổ sung** hợp đồng của [012](../../012-large-data-sample-rules/contracts/workflow-io.md), [013](../../013-large-data-clean-rules/contracts/workflow-io.md) và [014](../../014-powerbi-live-mcp/contracts/workflow-io.md). Chỗ nào không nêu ở đây thì ba hợp đồng đó giữ nguyên hiệu lực, kể cả quy ước chung (mã lỗi, phiên, không lộ đường dẫn và giá trị ô). Khi có khác biệt, tài liệu này thắng cho đúng các mục nó nêu.

## 0. Phạm vi thay đổi

| Chỗ | Thay đổi |
| --- | --- |
| `GET /api/bootstrap` | thêm năng lực `folderImportV1` |
| `POST /api/large/select` | file XLSX nhiều sheet được đọc đủ, mỗi sheet một mục trong `files`; `items[]` nhận thêm `sheets`; không còn câu hỏi `sheet` |
| `samplePlan` của `scan/result`; `sample/prepare` | thêm cách lấy mẫu khi không có khoá chung; thêm hai trường cho mỗi bảng |
| Task pane | lối vào; câu hỏi bước 2; câu chữ |

Mọi lệnh khác của `/api/large/*`, mọi lệnh `preparation`, và mọi lệnh của luồng tính trong Excel: **không đổi**.

## Bootstrap

`capabilities` có thêm:

```json
{"folderImportV1": false}
```

- Giá trị lấy từ đúng một hằng số `FOLDER_IMPORT_ENABLED` ở server, mặc định `False`. Không có tham số dòng lệnh hay biến môi trường nào đổi nó.
- `largeDataV1`, `largePowerBiV1` và mọi khoá khác của bootstrap không đổi.

**Giao diện đọc hai năng lực như sau:**

| `largeDataV1` | `folderImportV1` | "Chọn thư mục" làm gì |
| --- | --- | --- |
| `true` | `false` | mở quy trình làm sạch (mặc định của đợt này) |
| bất kỳ | `true` | như trước đợt này: duyệt thư mục và nhập file vào workbook |
| không có / `false` | `false` | nút khoá; câu: "Bản coordinator này chưa hỗ trợ đọc dữ liệu từ thư mục. Hãy cập nhật coordinator." |

## Bước 1 · Chọn file (bổ sung)

`POST /api/large/select`: mỗi mục của `items` là `{"relativePath": "…"}` như hiện nay, hoặc cho file XLSX:

```json
{"relativePath": "so_lieu.xlsx", "sheets": ["Don_hang", "Khach_hang"]}
```

- Không có `sheets`: máy đọc **mọi sheet có dữ liệu** của file, không hỏi.
- Có `sheets`: chỉ đọc các sheet nêu tên. Danh sách phải không rỗng, không lặp, mỗi tên là một sheet có dữ liệu của file; sai thì `INVALID_REQUEST`. `sheets` trên file CSV: `INVALID_REQUEST`.

**Mỗi sheet được đọc là một mục trong `files`**, theo thứ tự của `items` rồi thứ tự sheet trong workbook:

```json
{"fileId": "f_…", "name": "so_lieu.xlsx", "kind": "xlsx", "bytes": 41200,
 "sheets": ["Don_hang", "Khach_hang", "Ghi_chu"], "sheet": "Don_hang",
 "reading": {"sheet": "Don_hang"}, "tableName": "Don_hang"}
```

- `sheets`: mọi sheet có dữ liệu của file, theo thứ tự trong workbook (như hiện nay), giống nhau ở mọi mục của cùng file.
- `sheet`: sheet mà mục này đọc. File CSV không có trường `sheet`.
- File cho ra **một** mục (file một sheet, hoặc `sheets` nêu một tên): `fileId` tính như hiện nay; `tableName` là tên file không đuôi.
- File cho ra **nhiều** mục: `fileId` = `"f_"` + SHA-256 của `json.dumps([đường dẫn tương đối, dấu của file, tên sheet])`; `tableName` là tên sheet đã bỏ khoảng trắng đầu cuối.
- Tên bảng trùng (không phân biệt hoa thường): mục đứng sau nhận câu hỏi `tableName`, như hiện nay.
- Câu hỏi `kind: "sheet"` **không còn được sinh ra**. `POST /api/large/reading` không đổi.

**Giới hạn:** 512 MiB mỗi file và 1 GiB cả bộ tính trên file vật lý, mỗi file **một lần** dù cho ra bao nhiêu mục. 5.000.000 dòng tính cho từng bảng.

**Lượt đọc:** mỗi mục là một bảng. `scan/status.fileCount` là số mục; `currentFile` là `name`, kèm `" · " + sheet` khi file đó có nhiều hơn một mục. `bytesTotal` là tổng `bytes` của mọi mục (một file có hai mục được đọc hai lần nên được cộng hai lần); `bytesRead` không bao giờ vượt `bytesTotal`. Hash của một file vật lý được tính một lần cho mỗi lượt đọc. `sourceSetHash` phụ thuộc cả tên sheet (qua `reading`).

**Sheet không đọc được như một bảng** (ví dụ dòng 1 trống): lượt đọc dừng với mã lỗi hiện có; trường tên nguồn của lỗi là `name + " · " + sheet` để người dùng biết bỏ sheet nào.

**Kiểm K1 (bổ sung, không đổi khẳng định cũ):** bộ kiểm tự dựng trong thư mục tạm một file XLSX có ba sheet có dữ liệu và một sheet trống.

- `select` không có `sheets`: ba mục đúng thứ tự, `fileId` khác nhau, `sheet` và `tableName` là ba tên sheet; `questions` rỗng; `ready` đúng. Sheet trống không thành mục.
- `select` với `sheets` hai tên: hai mục. Với một tên: một mục, `tableName` là tên file.
- `sheets` có tên lạ; rỗng; tên lặp; phần tử số; `sheets` trên file CSV: `INVALID_REQUEST`.
- Hai file khác nhau có sheet trùng tên: có câu hỏi `tableName` cho mục đứng sau; đặt tên mới thì `ready`.
- File XLSX một sheet của `F012-S`: một mục như trước, thêm trường `sheet`; `fileId` và `tableName` không đổi so với trước đợt này.
- (Thuộc mức K2, vì cần lượt đọc A) Lượt đọc A trên bộ ba sheet: ba bảng với số dòng, tên cột bằng giá trị bộ kiểm tự tính; `fileCount` là số mục; `bytesRead` ≤ `bytesTotal` ở mọi lần hỏi trạng thái. Thêm một sheet chỉ có một ô ghi chú ở dòng 3: lượt đọc dừng, lỗi nêu đúng tên file và tên sheet đó; `select` lại không có sheet đó thì đọc được.
- File nguồn còn nguyên từng byte.

**Kiểm K8 (bổ sung):** trên một bộ nhỏ do bộ kiểm tự dựng gồm một file XLSX có hai sheet (một sheet danh mục có khoá, một sheet dữ kiện tham chiếu khoá đó), không nêu `sheets`, đi bước 1–8 qua HTTP không có quy tắc nào: quan hệ giữa hai sheet được đo đúng; lượt C ở chế độ ghi tạo đúng hai file `<tên sheet>_sach.csv` với số dòng bằng giá trị bộ kiểm tự tính; cả hai bảng có mặt trong `schema.json`, `doi_chieu.json`, `mo_hinh.json`; file XLSX nguồn còn nguyên từng byte.

## Bước 2 · Kế hoạch mẫu (bổ sung)

Quy tắc của 012 giữ nguyên khi **có khoá chung** (một cột là khoá của một bảng danh mục và có mặt ở mọi bảng được lấy mẫu).

**Khi có ít nhất một bảng phải lấy mẫu và không có khoá chung:**

- Mỗi bảng phải lấy mẫu dùng **khoá riêng**: cột khoá của chính bảng đó khi `grain.keys` của bảng trong `dataModel` có đúng một cột. Hàm `u` và cách chuẩn hoá như 012.
- Bảng không có khoá một cột (không có khoá, hoặc khoá ghép) lấy **đều theo thứ tự dòng**: `u(i)` = 8 byte đầu của `sha256(str(i))` chia cho 2^64, với `i` là số thứ tự dòng dữ liệu tính từ 1 (không kể dòng tiêu đề), `str(i)` là chữ số thập phân mã hoá UTF-8.
- Giữ dòng khi `u < t`. Mọi bảng mẫu dùng chung một `t`: bậc lớn nhất của thang 012 sao cho tổng cân nặng của bảng vào đủ cộng mọi bảng mẫu không quá `B`.
- Nếu ở bậc đó một bảng có dữ liệu được 0 dòng: bảng đó giữ thêm đúng **dòng dữ liệu đầu tiên** của nó. Dòng này tính vào cân nặng.
- Dòng có khoá riêng trống không vào mẫu theo khoá (như 012).
- Cơ chế hạ bậc khi gói chuyển vượt 8 MiB (`samplePlan.lowered`) giữ nguyên.

**`samplePlan`** có thêm hai trường cho mỗi bảng:

```json
{"budgetBytes": 2097152, "key": null, "threshold": "1/5", "lowered": 0,
 "tables": [
   {"table": "don_hang", "mode": "sample", "rows": 8012, "totalRows": 40000,
    "keysKept": 8012, "keysTotal": 40000, "by": "ownKey", "column": "Ma_don"},
   {"table": "nhat_ky", "mode": "sample", "rows": 3990, "totalRows": 20000,
    "keysKept": 0, "keysTotal": 0, "by": "rowNumber", "column": null},
   {"table": "san_pham", "mode": "full", "rows": 800, "totalRows": 800,
    "by": null, "column": null}
 ]}
```

| `by` | Nghĩa | `column` | `samplePlan.key` |
| --- | --- | --- | --- |
| `"sharedKey"` | khoá chung của 012 | tên cột khoá chung | tên cột đó |
| `"ownKey"` | khoá riêng của bảng | tên cột khoá của bảng | `null` |
| `"rowNumber"` | đều theo thứ tự dòng | `null` | `null` |
| `null` | bảng vào đủ | `null` | không đổi |

Trên một bộ có khoá chung, mọi trường cũ của `samplePlan` giữ đúng giá trị trước đợt này; chỉ thêm `by` và `column`.

`POST /api/large/sample/resample` với `{scanId, key}`: không đổi. Nó đặt lại cách lấy mẫu thành khoá chung do người dùng chọn.

**Mọi phần khác của `scan/result`** (`dataProfile`, `dataModel`, `duplicateKeys`, `findings`, `sourceSetHash`) không phụ thuộc cách lấy mẫu.

**Kiểm K2 (bổ sung):**

- `F012-S`: mỗi bảng mẫu có `by: "sharedKey"` và `column` bằng `samplePlan.key`; bảng vào đủ có `by: null`. Mọi khẳng định K2 hiện có giữ nguyên giá trị (khẳng định so nguyên đối tượng `samplePlan` được cập nhật đúng hai trường mới, trong một commit sửa khẳng định riêng).
- Bộ "một bảng có khoá" (bộ kiểm tự dựng: một CSV nặng hơn 512 KiB, một cột mã duy nhất): `key` là `null`; `by: "ownKey"`; `rows` > 0; `rows`, `keysKept`, `threshold` bằng giá trị bộ kiểm tự tính từ quy tắc trên; tổng cân nặng ≤ `budgetBytes`.
- Bộ "không khoá" (một CSV nặng hơn 512 KiB, mọi cột đều có giá trị lặp): `by: "rowNumber"`; `rows` > 0 và bằng giá trị bộ kiểm tự tính.
- Bộ "hai bảng lệch cỡ" khiến một bảng được 0 dòng ở bậc chung: bảng đó có `rows` là 1.
- `dataProfile`, `dataModel`, `duplicateKeys` của bộ "một bảng có khoá" bằng nhau giữa lượt mặc định và lượt sau `resample` theo cột mã.

## Bước 4 · Ghi mẫu (bổ sung)

`POST /api/large/sample/prepare`: thân lệnh và hình dạng phản hồi không đổi. Tập dòng của mỗi sheet theo đúng `by` của bảng. `label` của sheet mẫu:

| `by` | `label` |
| --- | --- |
| `sharedKey` | như 012: `Mẫu: <rows> trong <totalRows> dòng · lấy theo <column>, <t>` |
| `ownKey` | `Mẫu: <rows> trong <totalRows> dòng · lấy theo <column>, <t> · mẫu riêng của bảng này, không nối được với bảng khác` |
| `rowNumber` | `Mẫu: <rows> trong <totalRows> dòng · lấy đều theo thứ tự dòng, <t> · mẫu riêng của bảng này, không nối được với bảng khác` |

Số trong nhãn viết theo cách 012 đang viết. Dấu của sheet mẫu, `contentHash`, khối ví dụ lỗi, `sample/import`, `sample/confirm`: không đổi.

**Kiểm K4 (bổ sung):** trên bộ "một bảng có khoá" và bộ "không khoá": file CSV của sheet mẫu có đúng tập dòng bộ kiểm tự tính (theo thứ tự trong file nguồn); `label` đúng từng ký tự; `rows` > 0; dấu sheet mẫu có mặt. Trên `F012-S`: mọi khẳng định K4 hiện có không đổi.

## Task pane

Phần này được kiểm bằng mô phỏng (DOM và `fetch` giả) và bằng danh sách kiểm tay trên Excel thật; không nằm trong `flow_check.py`.

**Bước Nguồn:**

- Hai nút: "Chọn thư mục", "Dùng dữ liệu trong workbook". Phần tử `assistant-choose-large` không còn trong `taskpane.html`.
- "Chọn thư mục" theo bảng năng lực ở mục Bootstrap. Ở chế độ mặc định: gọi hộp chọn thư mục của bridge **một lần**; khi có thư mục, mở bảng quy trình ở bước 1 với danh sách file của thư mục gốc; khi huỷ, không mở gì.
- Khi bảng quy trình mở: thẻ chọn nguồn và thanh ba bước ẩn. Nút cuối bảng mang chữ "Đóng và về bước Nguồn"; bấm thì bảng ẩn, thẻ chọn nguồn và thanh ba bước hiện lại.
- Bước 1 của bảng vẫn có nút "Đổi thư mục…" để chọn thư mục khác.

**Câu chữ:**

- Tiêu đề bảng: "Làm sạch dữ liệu từ thư mục".
- Câu ở bước 1: "Tick các file .csv hoặc .xlsx cần dùng. Công cụ đọc thẳng file trong thư mục và không sửa file gốc. Excel chỉ nhận bảng nhỏ và mẫu để xem; dữ liệu đầy đủ nằm ở file sạch."
- Không chuỗi hiển thị nào của `large_flow.js` và `taskpane.html` chứa "lớn" để gọi luồng hay file.

**Bước 2, sheet của file XLSX:** với mỗi file XLSX có hơn một sheet có dữ liệu, bảng "Đọc như" hiện từng sheet một dòng kèm ô tick, mặc định **tick hết**, và câu: "File này có nhiều sheet; mỗi sheet thành một bảng. Bỏ tick sheet không phải bảng dữ liệu." Đổi tick thì giao diện gọi lại `select` với `sheets` là các tên còn tick (theo thứ tự của `sheets`); bỏ hết tick của một file thì nút đọc khoá. Người dùng không phải trả lời gì để đọc đủ mọi sheet.

**Bước 2, câu hỏi định dạng:**

| `kind` | Câu hỏi hiển thị (sau tên file) | Điều khiển |
| --- | --- | --- |
| `delimiter` | "File này đọc được với nhiều dấu phân cách. Chọn dấu đúng." | chọn một (radio) trên `candidates` |
| `tableName` | "Tên bảng này trùng với một bảng khác. Đặt tên mới." | ô nhập |

- Nút "Gửi câu trả lời" khoá tới khi mọi câu có trả lời.
- Server trả `INVALID_REQUEST` ở lệnh `reading` hoặc `select`: hiện "Lựa chọn không khớp với file. Hãy chọn lại."; các lựa chọn đã bấm giữ nguyên.
- Lượt đọc dừng vì một sheet không đọc được: hiện "Sheet <tên sheet> của file <tên file> không đọc được như một bảng. Bỏ tick sheet đó rồi đọc lại."
- Mọi tên file, tên sheet, tên bảng vào DOM bằng `textContent`.

**Bước 4:** dưới mỗi bảng mẫu hiện đúng `label` của server. Khi `samplePlan.key` là `null` và có bảng mẫu, hiện thêm một câu: "Bộ này không có mã chung giữa các bảng, nên mỗi bảng được lấy mẫu riêng." Nút lấy mẫu lại theo cột khác giữ nguyên.

## Bảng kiểm cộng dồn

Không thêm mức mới. Các khẳng định bổ sung nằm ở K1, K2, K4, K8 và khẳng định năng lực `K1.cap.folderImportV1`. Lệnh kiểm của dự án vẫn là `py -B tools/flow_check.py --through 10`.

Kiểm trên Excel thật là danh sách kiểm tay ở task cuối, ghi `Blocked` cho tới khi chủ dự án chạy.

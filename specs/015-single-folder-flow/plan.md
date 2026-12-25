# Kế hoạch 015 · Một lối vào cho dữ liệu từ thư mục

[spec](spec.md) · [hợp đồng](contracts/workflow-io.md) · [tasks](tasks.md)

## 1. Tóm tắt

"Chọn thư mục" ở bước Nguồn luôn mở quy trình làm sạch 8 bước; nút "File lớn" bị bỏ; đường nhập thư mục vào workbook tắt ở giao diện bằng một năng lực mới. Để quy trình 8 bước dùng được cho mọi bộ dữ liệu, đợt này sửa ba chỗ: chọn nhiều sheet của file XLSX, mẫu không rỗng khi không có khoá chung, và câu chữ. Không thêm bước, không thêm đường AI, không thêm mức kiểm.

## 2. Điều kiện đầu vào

- Chặng 014E đã `ACCEPT`; `py -B tools/flow_check.py --through 10` không FAIL trên HEAD lúc bắt đầu.
- Thứ tự đã chốt: 015 làm trước 014F.
- Không chạy song song với một chặng khác của 014: cả hai sửa `tools/flow_check.py` và `pbip_assistant/excel_addin/large_flow.js`.

## 3. Bối cảnh kỹ thuật (đã đọc code ngày 2026-12-17, HEAD `31d6304`)

| Chỗ | Hiện trạng |
| --- | --- |
| `pbip_assistant/excel_addin/taskpane.html` | Ba nút `assistant-choose-folder`, `assistant-choose-workbook`, `assistant-choose-large` (ẩn sẵn); bảng quy trình là `#ld-panel`. **Có sửa chưa commit của chủ dự án.** |
| `pbip_assistant/excel_addin/taskpane.js` | Mount `ReqwiseLargeFlow` khi `state.largeDataV1`; nút `assistant-choose-large` gọi `largeFlow.open()`; `onExit` ẩn bảng và hiện lại nút. |
| `pbip_assistant/excel_addin/assistant_entry.js` | `assistant-choose-folder` gọi `browseSource()` (duyệt thư mục để nhập vào workbook). |
| `pbip_assistant/excel_addin/taskpane_core.js` | Đọc `capabilities.largeDataV1`, `largePowerBiV1` từ bootstrap. **Có sửa chưa commit của chủ dự án.** |
| `pbip_assistant/excel_addin/large_flow.js` | Bước 1 có nút "Chọn thư mục…" riêng (`bridge.pickRoot()`); bước 2 chỉ vẽ lựa chọn cho `delimiter`, các loại khác là ô nhập với nhãn là `q.kind`; nút cuối "Đóng luồng dữ liệu lớn". |
| `pbip_assistant/coordinator/server.py` | Khối `capabilities` của bootstrap. **Có sửa chưa commit của chủ dự án.** |
| `pbip_assistant/coordinator/endpoints/large.py` | `selection()` tạo một mục cho mỗi file, câu hỏi `sheet` khi XLSX có hơn một sheet; `apply_answers()` chỉ nhận `value` là chuỗi có trong `candidates`; giới hạn kiểm trong `selection()`. |
| `pbip_assistant/sources/stream/scan.py` | Lượt A và bước ghi mẫu lặp theo mục của `files`, khoá theo `fileId` và `tableName`; hash file tính cho từng mục; `total_bytes` là tổng `bytes` của các mục. |
| `pbip_assistant/sources/stream/sample.py` | `build_sample_plan()`: bảng nặng hơn 512 KiB mà `key` là `None` nhận `rows: 0`. `SampleAccumulator` đã giữ cân nặng và số dòng theo bậc cho **mọi cột**. `label_for()` dựng nhãn. |
| `tools/flow_check.py` | K1 chỉ có file XLSX một sheet (`K1.questions.empty`); chưa có bộ nào thiếu khoá chung. |

## 4. Cấu trúc thay đổi

```text
pbip_assistant/
  coordinator/
    server.py                    + folderImportV1 trong capabilities (tách commit)
    endpoints/large.py           + FOLDER_IMPORT_ENABLED; items[].sheets; mỗi sheet một mục; bỏ câu hỏi sheet
  sources/stream/
    sample.py                    + cách lấy mẫu ownKey / rowNumber; by, column; nhãn
    scan.py                      + dùng by của từng bảng khi ghi mẫu; hash một lần mỗi file; currentFile kèm sheet
  excel_addin/
    taskpane.html                - nút assistant-choose-large (tách commit)
    taskpane_core.js             + đọc folderImportV1 (tách commit)
    taskpane.js                  + nối "Chọn thư mục" theo bảng năng lực; ẩn hiện thẻ nguồn
    assistant_entry.js           + nhường nút "Chọn thư mục" khi không ở chế độ nhập cũ
    large_flow.js                + mở kèm thư mục đã chọn; câu hỏi bước 2; câu chữ; nhãn bước 4
tools/flow_check.py              + K1.cap.*, K1.sheet.*, K8.sheet.*, K2.sample.*, K4.sample.*
docs/, AGENTS.md, README.md      cập nhật (tách commit ở file có sửa của chủ dự án)
specs/015-single-folder-flow/acceptance.md   sổ bằng chứng
```

Không sửa: `clean.py`, `cards.py`, `rules.py`, `grouping.py`, `large_clean.py`, `large_pbi.py`, gói `powerbi/live`, `jobs.py`, các module `preparation`, `tools/excel_addin/manifest.xml`, hai bộ tạo fixture `F012-S` / `F012-L`.

## 5. Giai đoạn và phụ thuộc

| Chặng | Task | Nội dung | Cần Excel thật? |
| --- | --- | --- | --- |
| `015A` | T301–T308 | Server: sổ bằng chứng; nhiều sheet; mẫu không rỗng; năng lực `folderImportV1` | Không |
| `015B` | T309–T313 | Task pane: lối vào; câu hỏi bước 2; câu chữ; mô phỏng | Không |
| `015C` | T314–T317 | Tài liệu; lượt kiểm cuối; danh sách kiểm tay Excel thật | T317 có |

015A trước 015B (giao diện cần hình dạng phản hồi mới). 015C sau cùng.

## 6. Thiết kế từng phần

**Năng lực.** Hằng số `FOLDER_IMPORT_ENABLED = False` đặt trong `endpoints/large.py` (file không có sửa của chủ dự án); `server.py` chỉ thêm một dòng vào `capabilities`. Giao diện quyết định theo bảng ở hợp đồng. Server không chặn lệnh `preparation` nào: bước 4 dùng chúng.

**Nhiều sheet.** Việc tách mục nằm trong `selection()`: với mỗi file XLSX, tạo một mục cho mỗi sheet có dữ liệu (hoặc mỗi sheet nêu trong `items[].sheets`), ghi dấu (`stamps`) cho từng `fileId` trỏ cùng đường dẫn và cùng dấu file; giới hạn dung lượng cộng mỗi file vật lý một lần. Không còn sinh câu hỏi `sheet`; `apply_answers()` không đổi. Lượt A, bước ghi mẫu, thẻ, quy tắc, lượt C đã lặp theo mục nên không cần biết một file có mấy sheet; riêng hash file được nhớ theo đường dẫn trong một lượt để không tính lại, và tên nguồn trong lỗi kèm tên sheet.

**Mẫu không rỗng.** `SampleAccumulator` thêm một "cột ảo" cho thứ tự dòng (cùng cấu trúc cân nặng theo bậc như cột thật) để tính được cân nặng của cách `rowNumber` ở mọi bậc mà không đọc lại file. `build_sample_plan()`: khi `choose_key()` trả `None` và có bảng phải lấy mẫu, gán `by` cho từng bảng theo `grain.keys` của `dataModel`, chọn bậc chung, rồi áp quy tắc "ít nhất một dòng". Bước ghi mẫu trong `scan.py` chọn dòng theo `by` của bảng. `resample` giữ nguyên đường khoá chung.

**Lối vào ở task pane.** `taskpane.js` là nơi quyết định: khi ở chế độ mặc định, nó đăng ký xử lý cho `assistant-choose-folder` (gọi `bridge.pickRoot()`, rồi `largeFlow.open({rootName})`) và báo cho `assistant_entry.js` không gắn `browseSource()` vào nút đó. `large_flow.js` nhận thư mục đã chọn qua `open()` và nạp danh sách file ngay. Ẩn hiện thẻ nguồn và thanh ba bước làm trong `onOpen` / `onExit`.

**Bước 2 ở task pane.** Một bảng `kind` → (câu hỏi, loại điều khiển) trong `large_flow.js` cho `delimiter` và `tableName`. Danh sách sheet của file XLSX nhiều sheet vẽ từ `files[].sheets`; đổi tick thì gọi lại `select` với `items[].sheets`, thay `selectionId` của phiên giao diện.

## 7. Thay đổi ranh giới

Theo spec mục 8; ghi vào `AGENTS.md` ở T314. Không đổi ranh giới AI, quyền ghi, hay giới hạn.

## 8. Rủi ro đã biết

| Rủi ro | Cách xử lý |
| --- | --- |
| Khẳng định K2 đang so nguyên `samplePlan` sẽ lệch vì hai trường mới | Sửa khẳng định trong commit riêng **trước** code, có lý do trong sổ (T304); giá trị các trường cũ không đổi |
| Một file cho nhiều mục làm lệch nơi đang coi mỗi file là một bảng (`stamps`, hash, `total_bytes`, tên trong lỗi) | T302 liệt kê mọi nơi đọc `stamps` và `file["name"]` trước khi sửa; K1–K8 trên `F012-S` phải giữ nguyên |
| Cột ảo thứ tự dòng làm tăng bộ nhớ hoặc thời gian lượt A | Đo lại lượt A trên `F012-L` ở T316; vượt mốc 013 (đỉnh khoảng 130 MB, khoảng 500 giây) quá 10% thì dừng |
| Hai file sửa bởi cả 014F1 và 015 (`flow_check.py`, `large_flow.js`) | Chạy nối tiếp (mục 2) |
| Một sheet ghi chú hoặc sheet tổng hợp không phải bảng làm cả lượt đọc dừng | Lỗi nêu đúng tên sheet; người dùng bỏ tick rồi đọc lại (hợp đồng bước 1) |
| Giao diện mới chỉ được mô phỏng | Ghi rõ là mô phỏng; T317 là danh sách kiểm tay; lỗi câu hỏi sheet hôm 17/12 là ví dụ về điều mô phỏng đã bỏ sót |
| Người dùng có workbook đã nhập theo đường cũ | Vẫn dùng được qua "Dùng dữ liệu trong workbook"; không tự chuyển đổi (spec mục 7) |
| Bảng cỡ vừa không còn vào đủ Excel (LD-D55) | Là hệ quả đã nêu cho chủ dự án ở spec mục 9; câu ở bước 1 nói trước cho người dùng |

## 9. Điểm mở

Không còn điểm nào chặn việc giao. LD-D51 làm theo đề xuất "giữ code" (spec mục 9). Nâng trần ghi vào Excel là đợt 016, ngoài kế hoạch này.

## 10. Chưa làm trong kế hoạch này

- Xoá code đường nhập cũ; đổi tên `/api/large/*`.
- Nâng trần ghi vào Excel (đợt 016: mỗi bảng một lần ghi riêng, bảng vào đủ khi không quá khoảng 2 MiB và 400.000 ô).
- Chọn sheet theo vùng dữ liệu hay dòng tiêu đề khác dòng 1.
- Bằng chứng Excel thật (T317 để chủ dự án chạy).

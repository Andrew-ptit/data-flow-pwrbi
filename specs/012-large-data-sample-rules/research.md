# Nghiên cứu 012 · Kết quả đọc code và các lựa chọn kỹ thuật

**Ngày** 2026-12-10 · **Đặc tả** [spec.md](spec.md) · **Kế hoạch** [plan.md](plan.md)

Mỗi mục ghi: điều đã đọc được trong code, lựa chọn, lý do, phương án bị loại. Mục nào chưa kiểm được thì ghi rõ và giao cho đợt 0.

## A. Hiện trạng đã đọc trong code

| # | Điều đã xác nhận | Nơi |
| --- | --- | --- |
| A1 | Nhập file hiện đi qua `/api/preparation/*`: chọn thư mục (`pick-folder`), duyệt (`browse-picked`), lập danh mục (`inventory`), duyệt nhập (`review-import`), lấy gói (`packages`), rồi task pane ghi sheet và tạo Table. | `coordinator/endpoints/preparation.py`, `sources/preparation/store.py`, `excel_addin/preparation_runtime.js` |
| A2 | Gói chuyển của một lần nhập bị chặn ở 8 MiB JSON cho **tổng mọi file** (`MAX_IMAGE_BYTES`), và 400.000 ô. | `sources/preparation/packages.py` dòng 20–21, 343 |
| A3 | Mọi lỗi `INVALID_REQUEST` của `/api/preparation/*` đều bị task pane đổi thành một câu chung "Không thể đọc lựa chọn hiện tại". Nguyên nhân thật bị che. | `excel_addin/taskpane.js` dòng 161 |
| A4 | Đọc CSV hiện nạp cả file: `resolved.read_bytes()`, giới hạn 64 MB và 100.000 dòng. | `sources/csv_source.py` |
| A5 | Đọc worksheet XLSX đã theo luồng từ 2026-12-10, nhưng vẫn dừng ở 100.000 dòng, 64 MB sau giải nén, và nạp trọn bảng chữ dùng chung. | `sources/xlsx.py` |
| A6 | Hồ sơ và mô hình dữ liệu hiện tính trên danh sách dòng trong bộ nhớ, giới hạn 400.000 ô; vượt thì chỉ đo phần đầu. | `sources/assistant_data_profile.py`, `assistant_data_model.py` |
| A7 | Coordinator không có việc chạy nền. Mỗi lệnh chạy trong luồng của request; phiên giữ khoá suốt lúc nạp. Có sẵn `SessionJob` để giữ phiên sống tới khi việc đã bắt đầu kết thúc. | `coordinator/runtime.py`, `sources/assistant_session.py` |
| A8 | Sheet kết quả đã dùng thuộc tính tuỳ biến của worksheet làm dấu máy đọc được. | `excel_addin/taskpane_typed_pq.js` dòng 1252–1321 |
| A9 | Trợ lý nhận mọi vùng chọn trong workbook làm nguồn; server chỉ thấy tiêu đề và các dòng được gửi lên. | `sources/assistant_ingest.py` `add_workbook_selection` |
| A10 | Bộ biên dịch Typed chỉ sinh nguồn `Excel.CurrentWorkbook()` và chặn chuỗi `File.Contents`. Danh mục có 15 phép biến đổi cộng 2 phép nguồn. | `powerquery/typed/compiler.py` dòng 224, 333; `powerquery/typed/model.py` |
| A11 | Gói `powerbi` chỉ đọc. Phần chuyển sang Power BI hiện là một khối JSON; phép tính có cấu trúc chỉ có tổng. | `powerbi/*.py`, `sources/assistant_powerbi_handoff.py` |

## B. Lựa chọn cho đợt 0 và đợt 1

### B1. Nơi đặt code

- **Chọn:** gói mới `pbip_assistant/sources/stream/`, điều phối qua `coordinator/endpoints/large.py` và `coordinator/jobs.py`.
- **Lý do:** `ARCHITECTURE.md` giao việc đọc và lập hồ sơ CSV/XLSX cho `sources`; việc chạy nền là trách nhiệm của `coordinator`.
- **Loại:** nhét vào `assistant_session.py` (đã 1.600 dòng, giữ khoá suốt lúc chạy).

### B2. Đọc CSV theo luồng

- **Chọn:** mở file nhị phân, giải mã tăng dần, đưa qua `csv.reader`. Bảng mã và dấu phân cách được quyết trên 1 MiB đầu bằng đúng các hàm hiện có; nếu giải mã hỏng ở giữa file thì dừng với lỗi nêu vị trí.
- **Lý do:** dùng lại quy tắc nhận dạng hiện có, không đọc cả file.
- **Khác hành vi hiện tại:** file có nhiều dấu phân cách hợp lý chỉ ở sau 1 MiB đầu sẽ không bị hỏi. Chấp nhận, ghi vào hợp đồng.
- **Loại:** đọc cả file để nhận dạng (trái LD-D12).

### B3. Đọc XLSX theo luồng

- **Chọn:** thêm một hàm sinh dòng dùng chung phần phân tích ô của `xlsx.py`, không giới hạn 100.000 dòng. Bảng chữ dùng chung vẫn nạp vào bộ nhớ.
- **Đã đo T006 (2026-12-11):** XLSX tổng hợp ZIP_STORED 150.000.468 byte, 317.812 dòng dữ liệu × 8 cột; sharedStrings.xml 48.000.077 byte giải nén, 500.000 chuỗi khác nhau dài 80 ký tự. Tiến trình Python mới đọc hết trong 28,116 giây; Windows GetProcessMemoryInfo báo PeakWorkingSetSize 92.254.208 byte, WorkingSetSize trước lượt đọc 23.703.552 byte. Số dòng và hash nguồn khớp sau lượt đọc. Đây là mốc reader, không phải bằng chứng Excel thật hay lượt A hoàn chỉnh.
- **Ngưỡng T006:** `MAX_SHARED_STRINGS_BYTES = 48 * 1024 * 1024` (50.331.648 byte giải nén). Kiểm ZipInfo.file_size trước khi nạp bảng chữ; vượt ngưỡng trả `LD_SOURCE_LIMIT`, không cố đọc. Cận này được chọn sát mốc 48.000.077 byte đã đo; không hứa bộ nhớ đỉnh cố định cho mọi phân bố độ dài/Unicode. Không thay giới hạn của reader XLSX cũ.
- **Loại:** chuyển XLSX sang CSV tạm trước khi đọc (thêm một lượt ghi đĩa, lộ dữ liệu ra file tạm).

### B4. Đếm giá trị khác nhau, khoá và dòng trùng mà không giữ dòng

- **Chọn:** mỗi cột giữ một bộ đếm giá trị tới 50.000 giá trị khác nhau; vượt thì chuyển sang tập hash 64 bit chỉ để đếm và kiểm duy nhất. Dòng trùng khoá: từ điển `hash khoá → hash cả dòng` của lần gặp đầu, đủ để tách "giống hệt" và "khác nội dung".
- **Lý do:** đúng tuyệt đối với xác suất va chạm hash 64 bit không đáng kể ở vài triệu dòng; không giữ giá trị ô.
- **Cột nào được coi là khoá bị lặp:** cột kiểu chữ, không có ô trống, số giá trị khác nhau từ 99% số dòng trở lên nhưng chưa đủ 100%. Quy tắc hiện có (`DQ_DUPLICATE_KEY`) chỉ xét cột có tên kết thúc bằng `id`, `code`, `no`, nên bỏ sót tên tiếng Việt như `Ma_giao_dich`; quy tắc mới không dựa vào tên. Vì chưa biết trước cột nào gần-khoá, lượt A giữ từ điển hash cho mọi cột chữ không có ô trống và bỏ từ điển của một cột ngay khi số giá trị lặp của nó vượt 1% số dòng đã đọc (sau 10.000 dòng đầu).
- **Giá:** bộ nhớ tăng theo số giá trị khác nhau (đúng ngoại lệ đã ghi ở LD-FR01). Ước lượng chưa đo: khoảng 200 MB cho 2 triệu khoá. Đợt 0 đo và ghi mốc.
- **Loại:** `sqlite3` tạm trên đĩa (kiến trúc ghi không đưa cơ sở dữ liệu vào; để dành nếu mốc đo vượt ngưỡng).

### B5. Một phép đo, hai đường vào

- **Chọn:** bộ đo theo luồng trả về đúng hợp đồng `dataProfile` và `dataModel` của 006/007 với `scope = "full"`. Trên dữ liệu nhỏ, kết quả phải **bằng từng trường** với `build_data_profile` + `build_data_model` hiện có.
- **Lý do:** LD-D20 (dùng chung bộ đo) và cho một phép kiểm rẻ, mạnh: so hai kết quả trên fixture.
- **Ngoại lệ đã biết:** `dataProfile.top` và ví dụ dòng lỗi lấy theo thứ tự gặp, hai bên giống nhau; trường nào không thể bằng thì liệt kê trong hợp đồng, không âm thầm bỏ qua.

### B6. Việc chạy nền, tiến trình, huỷ

- **Chọn:** `JobRegistry` trong coordinator: mỗi phiên tối đa một việc đọc; việc chạy trong luồng riêng, giữ một `SessionJob` cho tới khi xong; cờ huỷ được kiểm sau mỗi 5.000 dòng; trạng thái `queued → running → done | cancelled | failed`.
- **Lý do:** LD-D06, LD-FR03. Không dùng khe `codex` hay `excel` vì không gọi hai thứ đó.
- **Huỷ:** kết quả dở bị bỏ; phiên không đổi gì so với trước khi bấm.
- **Loại:** giữ request mở suốt lúc đọc (không huỷ được, không có tiến trình).

### B7. Chọn mẫu trong một lượt

- **Chọn:** `u = sha256(chuẩn_hoá(khoá))` đổi thành số trong [0, 1). Giữ dòng khi `u < ngưỡng`. Ngưỡng đi theo thang cố định `1, 1/2, 1/5, 1/10, 1/20, 1/50, 1/100, 1/200, 1/500, 1/1000, …`. Khi tổng dung lượng mẫu vượt trần thì hạ một bậc và loại các dòng có `u ≥ ngưỡng mới`. Cuối cùng mọi bảng lấy mẫu dùng chung ngưỡng nhỏ nhất.
- **Lý do:** một lượt đọc, kết quả không phụ thuộc thứ tự dòng, chạy lại cho cùng mẫu (LD-FR07), tự điều chỉnh theo trần (LD-FR08). Bộ kiểm độc lập tính lại được chính xác.
- **Chuẩn hoá khoá:** bỏ khoảng trắng đầu cuối, gộp khoảng trắng liên tiếp, đổi về chữ thường theo `casefold`.
- **Trần:** 2 MiB "cân nặng" (JSON thuần của tiêu đề và các dòng) cho **cả lần ghi**, vì A2 cho thấy trần 8 MiB áp cho cả lần nhập và số đo 07–08/12 cho thấy gói thật nặng khoảng 3,3 lần CSV. Dùng cân nặng thuần thay cho kích thước gói thật để bộ kiểm tự tính lại được; nếu gói thật vẫn vượt 8 MiB thì hạ một bậc và dựng lại. Đợt 0 (C2) xác nhận hoặc sửa hằng số.

### B8. Khoá lấy mẫu mặc định

- **Chọn:** trong các cột là khoá của một bảng danh mục và có mặt ở mọi bảng vượt trần, lấy cột của bảng danh mục **nhiều dòng nhất**. Với bài toán mẫu: `Ma_khach` (40.000) thắng `SKU` (800), đúng LD-D02.
- **Bảng vượt trần không có cột đó:** lấy mẫu theo khoá riêng của bảng, và ghi rõ trên sheet rằng mẫu này không khớp khách với các bảng khác.
- **Không tìm được cột nào:** hỏi người dùng trước khi ghi mẫu.

### B9. Ghi mẫu vào Excel

- **Chọn:** ghi mỗi mẫu thành một file CSV trong thư mục tạm có đánh dấu của coordinator, rồi đi đúng đường nhập hiện có (A1). Sau khi nhập, task pane gắn thuộc tính tuỳ biến `LocalDataCopilotSample` và đặt tên sheet có tiền tố `Mẫu · `.
- **Lý do:** đường nhập hiện có đã tạo Table và đọc lại kiểm chứng; không viết thêm đường ghi Excel thứ hai.
- **Loại:** ghi thẳng mảng giá trị từ task pane (trùng chức năng, phải kiểm chứng lại từ đầu).

### B10. Chặn sheet mẫu làm nguồn tính

- **Chọn:** hai lớp. Task pane đọc dấu và không gửi; server từ chối mọi vùng chọn mang `sampleMarker`, và từ chối vùng chọn có hash nội dung trùng một mẫu do chính tiến trình này tạo. Mã lỗi `AF_SAMPLE_SOURCE`.
- **Giới hạn nói thẳng:** nếu người dùng chép giá trị sang sheet khác và sửa một ô, server không nhận ra. Dấu chống nhầm lẫn, không chống cố ý.

### B11. Giới hạn riêng của luồng này

Các giới hạn 64 MB / 128 MB / 100.000 dòng của luồng nhập đầy đủ **không đổi**. Luồng mới có giới hạn riêng, chủ repo chốt ngày 2026-12-11 (LD-D22):

| Giới hạn | Giá trị |
| --- | --- |
| Mỗi file | 512 MiB |
| Cả bộ nguồn | 1 GiB |
| Số dòng mỗi bảng | 5.000.000 |
| Số cột mỗi bảng | 512 (như hiện tại) |
| Ký tự mỗi ô | 10.000 (như hiện tại) |

### B12. Cách kiểm thay cho bộ unit test

- **Chọn:** một lệnh kiểm theo bước, cộng dồn: `py tools/flow_check.py --through N` chạy lại từ bước 1 tới bước N trên fixture `F012`, qua đúng các đường HTTP thật của coordinator, và so đầu ra từng bước với giá trị mong đợi do bộ tạo fixture tính độc lập.
- **Lý do:** yêu cầu của chủ repo ngày 2026-12-10: kiểm đầu vào và đầu ra của từng bước trong hành trình, bước sau kiểm lại mọi bước trước, không viết bộ unit test chạy lâu.
- **Giữ nguyên tắc cũ:** giá trị mong đợi có trước khi viết code của bước; không lấy từ chính code đang kiểm.
- **Phần không thay được:** thao tác trong Excel thật (ghi sheet, hiện nhãn) chỉ kiểm được bằng tay hoặc harness Excel; lệnh kiểm ghi `Not run` cho phần đó, không coi là đạt.

## C. Việc của đợt 0 (chưa có câu trả lời)

| # | Câu hỏi | Cách trả lời | Kết quả cần ghi |
| --- | --- | --- | --- |
| C1 | Vì sao tick 5 file CSV thì báo "Không thể đọc lựa chọn hiện tại"? | Bắt đầu từ A3: bỏ lớp che, ghi lại `error.path` và `error.detail` thật của `/api/preparation/*` khi lặp lại thao tác với 5 file tổng hợp | Nguyên nhân, và sửa hoặc báo cáo |
| C2 | Trần ghi vào Excel thật là bao nhiêu? | Nhập theo bậc trên Excel thật; cần người dùng sideload manifest | Số byte gói và số dòng ở bậc cuối còn đạt; nếu không chạy được thì `Blocked` |
| C3 | Đọc XLSX cỡ 150 MB tốn bao nhiêu bộ nhớ và thời gian? | Sinh file tổng hợp, đo `iter` của B3 | Bộ nhớ đỉnh, thời gian, ngưỡng từ chối |
| C4 | Bộ đếm của B4 tốn bao nhiêu bộ nhớ ở 2 triệu dòng? | Chạy bộ đo trên `F012` cỡ lớn | Bộ nhớ đỉnh; quyết giữ B4 hay chuyển `sqlite3` |

## D. Ghi nhận cho đợt 2 và 3 (chưa thiết kế chi tiết)

- Hai phép mới (LD-D10): trước hết kiểm xem "thay giá trị" làm được bằng bảng tra cộng `table.mergeTables`, và "ngày hai kiểu" làm được bằng `table.addColumn` với biểu thức hiện có hay không. Chỉ thêm phép khi không làm được.
- Bộ chạy thử của lượt C phải là bộ chạy theo luồng mới; bộ chạy Typed tại máy hiện giới hạn 100.000 dòng trong bộ nhớ.
- Truy vấn mở file (LD-D09) cần một đường biên dịch riêng cho gói xuất; đường biên dịch cho workbook giữ nguyên chốt chặn (A10).

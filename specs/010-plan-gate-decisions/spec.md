# Đặc tả 010 · Quyết lỗi trước khi lập kế hoạch

**Cập nhật** 2026-12-06 · **Trạng thái** Đã chốt nghiệp vụ; đã có plan và bàn giao; chờ 009A hoàn tất · **Nền** [007 — Hiểu dữ liệu](../007-understand-data-redesign/spec.md), [008 — Xử lý lỗi bằng AI](../008-ai-quality-resolution/spec.md), [009A — Ngày và số](../009-tier1-date-number-accuracy/spec.md) · **Phụ thuộc** 009A hoàn tất; PG-FR09 và PG-FR10 cần NQ-D01 của 009A được duyệt

## 1. Bốn vấn đề

Tình huống: người dùng nạp một bảng bán hàng và hỏi "doanh thu theo nhân viên bán hàng, theo tháng".

| # | Hiện tại | Hậu quả |
| --- | --- | --- |
| V1 | Bước Hiểu dữ liệu báo "N cần xử lý" nhưng nút sang Đề bài và nút lập kế hoạch không xét các lỗi đó; server cũng không xét | Kế hoạch chạy trên cột ngày, cột tiền còn hỏng |
| V2 | Gói cấu trúc gửi AI khi phân tích đề bài chỉ có kiểu hiện tại của cột; cột ngày đang ở dạng chữ được báo là chữ | AI không chọn được trục thời gian |
| V3 | Khi phân tích đề bài không ra kết quả, giao diện hiện một câu chung và các câu hỏi quan hệ cũ dùng mã `tbl_…`; nút lập kế hoạch vẫn mở | Người dùng không hiểu câu hỏi, không tự đi tiếp được, kế hoạch chạy không có phạm vi |
| V4 | Cột mã có ô trống: máy tự gắn bước bỏ dòng vào kế hoạch | Mất dòng mà không ai đồng ý. Trên bộ Meridian: 6.220 giao dịch thiếu mã nhân viên, 188,3 triệu ₦ |

## 2. Quyết định nghiệp vụ (người dùng chốt 2026-12-06)

| ID | Quyết định |
| --- | --- |
| PG-D01 | **Khóa muộn.** Bước Đề bài mở ngay khi đo xong, như hiện nay. Sau khi biết bài toán dùng cột nào, mỗi lỗi mức 1 trên các cột đó phải có quyết định của người dùng thì mới lập được kế hoạch. Lỗi ở cột bài toán không dùng thì không hỏi. |
| PG-D02 | Quyết định được đưa ra trong một **khung câu hỏi nhỏ** ngay tại lỗi, với danh mục lựa chọn đóng theo loại lỗi (mục 3). Lựa chọn cuối luôn là **Khác** kèm ô ghi chú. |
| PG-D03 | Nếu người dùng đã cấp quyền đọc mẫu và AI đã có lời giải thích cho đúng phát hiện đó, khung hiện thêm một dòng gợi ý của AI. Chưa cấp quyền thì khung vẫn hiện, không có dòng gợi ý. Gợi ý không bao giờ tự chọn thay người dùng. |
| PG-D04 | Cột ngày mâu thuẫn hoặc chưa rõ thứ tự: người dùng chọn **ngày trước** hoặc **tháng trước**. Ô chỉ đọc được một cách vẫn đọc theo cách duy nhất đó; ô đọc được hai cách đọc theo lựa chọn; cả cột hiển thị theo mẫu đã chọn. |
| PG-D05 | Cột mã có ô trống cũng có khung hỏi: **Bỏ các dòng này khỏi phép tính** hoặc **Giữ lại**. Máy chỉ bỏ dòng khi người dùng chọn bỏ. Phương án gán "Unknown", số tiền bị ảnh hưởng và việc ghi vào phần chuyển giao Power BI thuộc 011. |
| PG-D06 | Khi phân tích đề bài không ra kết quả: nêu lý do, có nút **Thử lại**, và cho người dùng tự chọn **bảng rồi cột** (tối đa 40 cột). Không có phạm vi thì không lập được kế hoạch. |
| PG-D07 | Bỏ hẳn câu hỏi quan hệ cũ khỏi bước Đề bài trong mọi trường hợp. Năm loại câu hỏi cũ còn lại (cảnh báo, vai trò, ô trống, giả định, ảnh chụp theo ngày) giữ nguyên cho tới 011. |
| PG-D08 | Quyết định chỉ nhớ trong phiên. Đo lại mà lỗi không đổi thì không hỏi lại; lỗi đổi, nguồn mới hoặc phiên mới thì hỏi lại. Không ghi xuống đĩa hay workbook. |
| PG-D09 | Bảng chỉ đo được phần đầu (dữ liệu vượt ngân sách đo): không sửa tại chỗ được; khung chỉ còn **Để nguyên** và **Khác**. |
| PG-D10 | Cột được chọn **Để nguyên** hoặc **Khác** không được đổi kiểu trong kế hoạch; thẻ kế hoạch ghi rõ cột đó đang để nguyên. |

## 3. Khung câu hỏi theo loại lỗi

Mọi khung có thêm dòng gợi ý của AI theo PG-D03 và lựa chọn cuối **Khác** (ghi chú tối đa 300 ký tự; máy xử lý như **Để nguyên**; ghi chú chỉ lưu trong phiên, không gửi đi đâu).

| Loại lỗi | Điều kiện | Lựa chọn |
| --- | --- | --- |
| Ngày, thứ tự đã chứng minh | `DQ_DATE_AS_TEXT` / `DQ_MIXED_TYPE` trên cột ngày; mọi cách viết có `order` là `DMY` hoặc `MDY` | **Sửa ngay** (luồng 008/009A) · **Để nguyên** |
| Ngày, mâu thuẫn hoặc chưa rõ | Có cách viết với `order` là `conflict` hoặc `unknown` | **Quy về ngày trước (25/01/2024)** · **Quy về tháng trước (01/25/2024)** · **Để nguyên** |
| Số dạng chữ, kiểu đã chứng minh | `DQ_NUMBER_AS_TEXT`, `style` là `A` hoặc `B` | **Đổi sang số** (009A) · **Để nguyên** |
| Số dạng chữ, chưa rõ hoặc mâu thuẫn | `style` là `unknown` hoặc `conflict` | **Dấu phẩy ngăn nghìn (1,250 = 1250)** · **Dấu phẩy là thập phân (1,250 = 1,25)** · **Để nguyên** |
| Sai kiểu khác | `DQ_MIXED_TYPE` không thuộc các dòng trên | **Để nguyên** |
| Mã trùng, dòng trùng | `DQ_DUPLICATE_KEY`, `DQ_DUPLICATE_ROW` mức 1 | **Xử lý dòng trùng** (luồng 008) · **Để nguyên** |
| Thiếu mã | `DQ_MISSING_VALUE` mức 1 | **Bỏ các dòng này khỏi phép tính** · **Giữ lại** |
| Bảng có thể là số chụp theo ngày | Cảnh báo phạm vi `DW_SNAPSHOT_SUM` | **Đúng, không cộng dồn qua các ngày** · **Không, là sự kiện** |

**Chỗ đặt lựa chọn.** Lựa chọn dẫn tới ghi workbook (Sửa ngay, Quy về…, Đổi sang số, Dấu phẩy…, Xử lý dòng trùng) nằm tại chính cảnh báo ở bước Hiểu dữ liệu, nơi các biên nhận ghi của 008 đã hiển thị. Khung ở bước Đề bài hiện các lựa chọn không ghi và một nút **Mở cảnh báo để sửa** đưa người dùng tới đúng cảnh báo đó. Lý do: sau mỗi lần ghi, dữ liệu được đo lại và đề bài phải được phân tích lại.

Sau khi ghi, đọc lại và đo lại thành công, lỗi biến mất nên không còn cần quyết định. Nếu ghi xong mà lỗi vẫn còn (còn ô chưa sửa được) thì lỗi vẫn ở trạng thái chưa quyết và người dùng chọn một lựa chọn không ghi.

## 4. Yêu cầu chức năng

**Khóa trước khi lập kế hoạch (V1)**

- **PG-FR01** Phiên giữ một sổ quyết định trong bộ nhớ: mỗi mục gắn với một lỗi mức 1 (mã, bảng, cột, số ô, bằng chứng) và một lựa chọn thuộc danh mục của mục 3, kèm ghi chú nếu là **Khác**.
- **PG-FR02** Lập kế hoạch bị từ chối ở server với mã mới `AF_DECISION_REQUIRED` khi còn lỗi mức 1 thuộc phạm vi bài toán (cảnh báo trên cột được dùng và cảnh báo phạm vi mức 1) chưa có quyết định. Phản hồi liệt kê các lỗi còn thiếu. Giao diện khóa nút lập kế hoạch theo cùng điều kiện và nói rõ còn bao nhiêu mục.
- **PG-FR03** Đổi một quyết định sau khi đã có kế hoạch thì kế hoạch hiện tại bị hủy, như khi sửa grain hoặc trả lời quan hệ.
- **PG-FR04** Quy tắc nhớ theo PG-D08: sau khi đo lại, mục của sổ còn hiệu lực khi mã, bảng, cột, số ô và bằng chứng của lỗi không đổi; ngược lại bị xóa. Nguồn mới, workbook khác, phiên mới: xóa toàn bộ.

**Kiểu cột gửi AI (V2)**

- **PG-FR05** Trong gói cấu trúc gửi khi phân tích đề bài, mỗi cột mang kiểu dự kiến sau sửa (kiểu gợi ý nếu có, ngược lại kiểu hiện tại) và một cờ cho biết cột còn lỗi mức 1 chưa xử lý. Gói vẫn chỉ gồm cấu trúc: không giá trị ô, không dòng mẫu, không đường dẫn; giới hạn 64 KiB không đổi.

**Khi phân tích đề bài không ra kết quả (V3)**

- **PG-FR06** Phản hồi mang một lý do thuộc danh mục đóng: `codex_unavailable`, `timeout`, `codex_failed`, `invalid_response`, `no_match`, `too_large`. Giao diện hiện câu tương ứng và nút **Thử lại**.
- **PG-FR07** Người dùng tự chọn bảng rồi chọn cột. Máy dựng phạm vi từ lựa chọn đó bằng đúng bộ dựng hiện có (đường nối, câu hỏi quan hệ có ngữ cảnh, cảnh báo theo cột), không gọi AI. Tên chỉ số lấy từ đề bài, cắt ở 120 ký tự. Ít nhất 1 cột, nhiều nhất 40 cột. Phạm vi ghi rõ nguồn gốc là do người dùng chọn.
- **PG-FR08** Lập kế hoạch khi chưa có phạm vi bị từ chối ở server với mã mới `AF_SCOPE_REQUIRED`. Bước Đề bài không hiện câu hỏi quan hệ cũ và không hiện mã bảng ở bất kỳ trạng thái nào.

**Lựa chọn dẫn tới ghi (V1, phụ thuộc NQ-D01)**

- **PG-FR09** **Quy về ngày trước / tháng trước**: đi qua luồng ghi ngày giờ của 008 với thứ tự do người dùng khẳng định cho các cách viết `conflict` hoặc `unknown`, theo đúng PG-D04. Tất định, tại máy, không gọi Codex. Định dạng hiển thị: `dd/mm/yyyy` hoặc `mm/dd/yyyy` theo lựa chọn.
- **PG-FR10** **Dấu phẩy ngăn nghìn / là thập phân**: đi qua `normalize-number` của 009A với kiểu do người dùng khẳng định. Tất định, tại máy, không gọi Codex.

**Thiếu mã (V4)**

- **PG-FR11** Sửa `drop_blank_key` chỉ được đưa vào danh sách sửa bắt buộc của kế hoạch khi sổ có lựa chọn **Bỏ các dòng này khỏi phép tính** cho đúng lỗi đó. **Giữ lại**, **Khác** hoặc chưa quyết: không đưa vào.

**Cột để nguyên**

- **PG-FR12** Kế hoạch có phép đổi kiểu trên một cột nguồn đang **Để nguyên** hoặc **Khác** bị từ chối với `AF_PLAN_INVALID`, nêu tên cột. Thẻ kế hoạch hiện danh sách cột để nguyên mà kế hoạch có dùng.

## 5. Quy tắc bất biến

- **PG-R01** AI không tạo, không sửa và không xóa mục nào của sổ quyết định. Chỉ thao tác của người dùng làm được việc đó.
- **PG-R02** Không có lần gọi Codex mới nào trong 010. Dòng gợi ý dùng lại lời giải thích đã có của 006B, theo đúng quyền đọc mẫu của 006B.
- **PG-R03** Hai khóa `AF_DECISION_REQUIRED` và `AF_SCOPE_REQUIRED` là chặn tất định, không có đường xác nhận rủi ro để vượt qua.
- **PG-R04** Sổ quyết định, ghi chú và lựa chọn bảng/cột không được ghi xuống đĩa, Custom XML hay log.
- **PG-R05** Không nới chốt chặn nào của 008 và 009A. Không sửa `pbip_assistant/powerquery/**`.
- **PG-R06** Không đổi `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`, `dataModelHash`. Thay đổi hình dạng `problemScope` và gói cấu trúc được cập nhật trong hợp đồng 007 cùng lượt.

## 6. Tiêu chí nghiệm thu

Fixture tổng hợp `F010` = bảng `sales` của `F009A` thêm cột `rep_id` (dòng 1–190 lặp `R01`…`R05`, dòng 191–200 trống) và bảng `reps` 5 dòng (`rep_id`, `rep_name`). Giá trị kỳ vọng tính độc lập với code. Tổng `revenue` sau khi đổi sang số: cả 200 dòng = 26.199,50; 190 dòng có mã = 19.000; 10 dòng thiếu mã = 7.199,50.

| ID | Tiêu chí |
| --- | --- |
| PG-AC01 | Còn lỗi mức 1 chưa xử lý: bước Đề bài vẫn mở và phân tích được đề bài. |
| PG-AC02 | Đề bài dùng `revenue` và `region`: chỉ lỗi của `revenue` cần quyết; `order_date`, `ship_date`, `rep_id` không bị hỏi. Chưa quyết: nút lập kế hoạch khóa, gọi thẳng server trả `AF_DECISION_REQUIRED` kèm đúng một lỗi. Quyết xong: lập được kế hoạch. |
| PG-AC03 | `ship_date` chọn **Quy về ngày trước**: 200 ô được ghi, tất cả là 25 tháng 1 năm 2024, hiển thị `dd/mm/yyyy`. `due_date` chọn **Quy về tháng trước**: 10 ô được ghi, tất cả là 5 tháng 3 năm 2024. 0 lần gọi Codex. |
| PG-AC04 | `qty_amb` chọn **Dấu phẩy ngăn nghìn**: 200 ô được ghi, tổng 250.000. Chọn **Dấu phẩy là thập phân** trên bản fixture khác: tổng 250. |
| PG-AC05 | Đề bài dùng `rep_id` và `revenue`. Chọn **Giữ lại**: danh sách sửa bắt buộc không có `drop_blank_key`; kết quả tính trên 200 dòng, tổng 26.199,50. Chọn **Bỏ các dòng này**: có `drop_blank_key`; kết quả trên 190 dòng, tổng 19.000. Chưa chọn: không lập được kế hoạch. |
| PG-AC06 | Chọn **Khác** với ghi chú cho `ship_date`: lỗi được coi là đã quyết; kế hoạch đổi `ship_date` sang ngày bị từ chối `AF_PLAN_INVALID`; ghi chú không xuất hiện trong bất kỳ yêu cầu gửi Codex hay dòng log nào. |
| PG-AC07 | Với từng lý do trong sáu lý do của PG-FR06: giao diện hiện câu tương ứng, nút **Thử lại** và phần chọn bảng/cột; không có chuỗi `tbl_` và không có câu hỏi quan hệ cũ; nút lập kế hoạch khóa; gọi thẳng server trả `AF_SCOPE_REQUIRED`. |
| PG-AC08 | Tự chọn `sales.rep_id`, `sales.revenue`, `reps.rep_name`: có phạm vi với đúng ba cột, một câu hỏi nối `sales` → `reps` hiện tên bảng và tên cột; chỉ lỗi của `rep_id` và `revenue` cần quyết. Chọn 41 cột bị từ chối; chọn 0 cột bị từ chối. 0 lần gọi Codex. |
| PG-AC09 | Gói cấu trúc gửi AI: `paid_date` mang kiểu dự kiến là ngày và cờ còn lỗi; `txn_id` mang kiểu hiện tại, không cờ. Phép kiểm danh mục cho phép của gói vẫn đạt (không giá trị ô). |
| PG-AC10 | Chưa cấp quyền đọc mẫu: khung không có dòng gợi ý. Đã cấp và có lời giải thích cho phát hiện: khung hiện dòng gợi ý có nhãn `AI · chưa kiểm chứng`; không lựa chọn nào được chọn sẵn. |
| PG-AC11 | Quyết xong → đo lại, lỗi không đổi: không hỏi lại. Sửa một ô làm đổi số ô lỗi → đo lại: hỏi lại. Phiên mới: hỏi lại. Đổi quyết định khi đã có kế hoạch: kế hoạch bị hủy. |
| PG-AC12 | Bảng chỉ đo phần đầu: khung chỉ có **Để nguyên** và **Khác**. |
| PG-AC13 | `py tools/run_checks.py fast` đạt; 12 script task-pane đều chạy; hành trình Excel thật chạy hoặc ghi `Blocked` kèm lỗi môi trường chính xác. |

## 7. Ngoài phạm vi

Thẻ quyết định nghiệp vụ đầy đủ, phương án gán "Unknown", số âm, giá bằng 0, cách hiểu cột chiết khấu, ghi quyết định vào phần chuyển giao Power BI, thay năm loại câu hỏi cũ còn lại (011). Giới hạn kích thước dữ liệu. Năm mục của 009B. Bắt người dùng chấp nhận riêng hai sửa tự động `to_date` và `trim_lower`.

## 8. Kết quả xác nhận trước khi lập plan (2026-12-06)

| # | Điều | Kết quả |
| --- | --- | --- |
| 1 | NQ-D01 của 009A | Người dùng duyệt "Cho phép cả hai" ngày 2026-12-06. Câu đã thêm vào `AGENTS.md` cho 009A chỉ nói tới kiểu số **đã chứng minh**; PG-FR09 và PG-FR10 ghi theo thứ tự/kiểu do **người dùng khẳng định**, nên 010 phải bổ sung một câu nữa vào `AGENTS.md`, nguyên văn do người kiểm soạn trong bàn giao. |
| 2 | Hợp đồng 005 | `modelView` tham chiếu ID của câu hỏi `relationship`, `role`, `grain`, `warning` và `counts.needsConfirm` đếm theo chúng; `modelViewHash` không được đổi (PG-R06). Vì vậy 010 **giữ nguyên việc sinh câu hỏi** ở server và chỉ bỏ việc hiển thị câu hỏi `relationship` ở bước Đề bài. |
| 3 | Spec 007 | 010 thay UD25 (đi thẳng tới lập kế hoạch khi không có phạm vi, hiện lại câu hỏi quan hệ cũ) và phần "chỉ hiển thị, không cần xác nhận" của UD33. Ghi chú thay thế được thêm vào spec 007 trong cùng lượt triển khai. Hệ quả: planner luôn đọc bộ đo mới vì luôn có phạm vi. |

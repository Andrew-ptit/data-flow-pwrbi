# 019 · Dữ liệu nội bộ và vòng đời

Tên dưới đây mô tả trách nhiệm, không yêu cầu thêm lớp hoặc schema public.

| Dữ liệu | Định danh và phần cần giữ | Vòng đời và bất biến |
|---|---|---|
| Nguồn | Phiên, đường dẫn đã kiểm trong root, dấu file, thông số đọc, sheet và tên logic | Kiểm tra trước/sau theo hợp đồng. Một hash nội dung cho file vật lý trong lượt A. Không dùng riêng basename làm khóa. |
| Trạng thái đọc | Vị trí byte, decoder state, phần dòng vật lý dở, CR đang chờ, số bản ghi logic | Một stream. Replay không cộng đôi byte hoặc phát hai lần. Đóng khi lỗi/hủy. |
| Dòng | Số thứ tự gốc, giá trị thô, giá trị đã strip, kiểu và kết quả cần dùng | Một dòng/lô. Không dùng kết quả chuẩn hóa thay giá trị ghi. Hash lấy mẫu và hash đếm giữ thuật toán riêng. |
| Bộ đếm cột | Bảng, cột, loại thống kê, số đếm, vị trí và ví dụ đầu | RAM → chuyển tạm → truy vấn → đóng. Không ghi cả hàng vào chỉ mục nếu chỉ cần số dòng. Xóa cả DB dở. |
| Workbook | Dấu nguồn, mapping sheet, chuỗi chung, style, hệ ngày | Dùng chung trong một lượt, kiểm giới hạn XML và kích thước trước khi cấp phát. Không chia sẻ phiên. |
| Ứng viên mẫu | Table ID, chế độ, khóa, thứ tự gốc, mức, dòng đầu, các ví dụ riêng | Chỉ trong prepare có kiểm soát. Tệp chuyển tiếp thuộc workspace đã đánh dấu đến confirm hoặc dọn phiên. |
| Quy tắc đã giải quyết vị trí cột | Header có thứ tự, nguồn, phiên, bộ quyết định và revision, keys, projection | Lập lại mỗi lượt C. Giữ thứ tự quy tắc. Không bỏ qua kiểm duyệt, không chia sẻ từ dry run sang write. |
| Phép đo | Revision và fingerprint, ca, lần, môi trường, thời gian, bộ đếm, kết quả | Chỉ số tổng hợp. Thiếu số đo là null và lý do, không điền 0 thay thế. |

Kết quả so sánh cần phân biệt giá trị null, rỗng, khoảng trắng, số có số 0 ở đầu, dấu Unicode, khoảng trắng nội bộ và khác biệt chữ hoa. Các mốc sinh động được loại trừ đúng theo danh sách trong [hợp đồng](contracts/workflow-io.md).

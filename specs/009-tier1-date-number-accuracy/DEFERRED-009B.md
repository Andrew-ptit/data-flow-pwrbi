# 009B · Hoãn lại, làm khi mở rộng quy mô

**Cập nhật** 2026-12-06 · **Trạng thái** Hoãn theo quyết định của người dùng; chưa có spec, plan hay task · **Liên quan** [009A](spec.md)

Năm mục dưới đây là lỗi phát hiện còn sót ở Tầng 1. Chúng không làm sai doanh thu hay xu hướng theo tháng trên bộ dữ liệu đang dùng (Meridian), nên được để lại. Khi làm, mở feature mới qua `$speckit-specify`; tài liệu này chỉ giữ bằng chứng để khỏi phải khảo sát lại.

| # | Lỗi | Bằng chứng trong code | Bằng chứng trên dữ liệu | Hướng sửa dự kiến |
| --- | --- | --- | --- | --- |
| B1 | Giá trị bằng 0 đáng ngờ không được phát hiện | `assistant_data_profile.py` không có mã nào cho số 0 | Meridian: 1.621 dòng đơn giá 0, doanh thu 0 | Mã phát hiện mới cho cột số có tỷ lệ nhỏ ô bằng 0; quyết định hàng tặng hay lỗi thuộc thẻ nghiệp vụ (011) |
| B2 | Khoảng trắng đầu/cuối bị sót ở cột nhiều giá trị | `_column_findings`: chỉ xét biến thể khi `distinct ≤ MAX_TOP_DISTINCT` (50) và cần có dạng viết khác trong cùng nhóm | Meridian: 0 ô ở cột mã | Phát hiện riêng "ô có khoảng trắng đầu/cuối", không phụ thuộc số giá trị khác nhau |
| B3 | Nhập CSV tự chọn khi mơ hồ | `preparation/csv_typing.py::_date_order` trả `DMY` khi không ô nào > 12 (`DATE_DMY_DEFAULT`); `_number_cells` coi cột toàn dạng `x.xxx` là số nguyên (`GROUP_SEPARATOR`) | Chưa đo | Dùng chung bằng chứng của 009A (`dateEvidence`, `numberEvidence`); mơ hồ thì hỏi người dùng |
| B4 | Nhận cột mã theo tên | `assistant_cells.py::is_code_name` chỉ nhận tên kết thúc bằng `id`, `code`, `no` | Meridian: cột `SKU` có 4.586 ô trống; theo code, mức cảnh báo thấp và mã trùng ở cột tên `SKU` không được kiểm | Nhận cột mã theo dữ liệu: gần như duy nhất, hoặc là đầu của một quan hệ đã đo |
| B5 | Chữ giữ chỗ không được coi là ô trống | `_column_findings` chỉ coi chuỗi rỗng sau khi cắt khoảng trắng là trống | Meridian không có ca nào; suy từ code | Danh mục đóng (`N/A`, `NA`, `-`, `null`, `none`, `#N/A`) tính vào ô thiếu, có hiển thị số ô |

**Đã chuyển sang 009A:** số có dấu ngăn nghìn sẵn trong workbook (cùng cách phát hiện với `DQ_NUMBER_AS_TEXT`).

**Không thuộc 009:** giới hạn kích thước (64 MB mỗi file, 100.000 dòng, 400.000 ô đo). Meridian đầy đủ là 156 MB, 310.000 dòng, 5,9 triệu ô, nên chưa nạp trọn được. Đây là feature riêng về giới hạn và hiệu năng.

**Điều kiện mở lại:** có dữ liệu thật thể hiện một trong năm lỗi, hoặc khi làm feature kích thước dữ liệu.

# Căn cứ lựa chọn 019

Dữ liệu khảo sát trước khi lập spec, chỉ để ưu tiên. Không dùng các con số này làm đối chứng nghiệm thu.

| Quan sát | Quyết định | Cách bác bỏ hoặc xác nhận |
|---|---|---|
| Reader cũ đọc 8 KiB rồi giải mã từng byte. CSV 20.000 dòng có trung vị 0,665 s so với 0,059 s ở bản thử. Bản thử báo sai dòng khi byte hỏng ở dòng 3. | Ưu tiên B, không dùng thẳng TextIOWrapper. | Đo đủ encoding hỗ trợ, biên byte, dòng nhiều dòng và lỗi EOF. |
| F012-S một cặp đo scan + write_sample là 50,18 s và 22,41 s, 4 CSV khớp. Chưa đo Excel. | Kiểm thử lại với nhiều cặp và F012-L. | Đối soát theo [hợp đồng](contracts/workflow-io.md). |
| code_counts và code_first giữ 100.000 mục dù đã chuyển bộ đếm khác sang SQLite. Ước tính một phần 25,44 MiB cho một cột. | Giới hạn theo tác vụ và giữ đúng ví dụ đầu. | Đo riêng ID duy nhất, lặp muộn, bảng rộng, dung lượng tạm. |
| F012-S có 60.080 lần kiểm quan hệ trong RAM, 0 lần ValueIndex qua SQLite. Hash file khoảng 0,044 s trong một lượt. | Không thay đường RAM hay gộp hash nguồn chỉ vì số lượt đọc. | Thêm dữ liệu đối chứng có hơn 50.000 mã ở bảng đích. |
| XLSX mẫu F012 dùng inline strings. Lượt chuẩn bị vừa đo không hạ ngưỡng. | Hai trường hợp này cần fixture riêng. | Đếm lượt mở sharedStrings và số lần quét mỗi khi hạ ngưỡng. |
| elapsedSeconds của passA dừng trước dựng model. PeakWorkingSetSize thuộc cả tiến trình. | Dùng thời gian ngoài và tiến trình riêng. | Kiểm tra bộ đo bằng trễ tổng hợp, không đổi kết quả public. |

Cân nhắc sau 019 nếu có số liệu mới: cơ sở dữ liệu bổ sung, song song hóa, cache liên phiên, bỏ quét khi đổi khóa. Các lựa chọn này cần quyết định riêng về dependency, tài nguyên hoặc hợp đồng. Không nằm trong nhiệm vụ 019.

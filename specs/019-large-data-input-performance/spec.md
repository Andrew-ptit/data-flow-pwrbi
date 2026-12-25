# 019 · Rút ngắn thời gian nhập và xử lý thư mục dữ liệu lớn

Ngày 20/12/2026 · Đã thống nhất hướng tối ưu · Chưa triển khai · [Kế hoạch](plan.md) · [Công việc](tasks.md) · [Bàn giao](HANDOFF.md)

## 1. Mục tiêu và ranh giới

Người phân tích cần thấy kết quả quét và mẫu Excel sớm hơn khi thư mục có cả bảng nhỏ và bảng hàng triệu dòng. Cùng một nguồn, lựa chọn, quy tắc và quyết định phải cho cùng kết quả, kể cả thứ tự ví dụ lỗi. Ưu tiên giảm công việc lặp trước khi tăng bộ nhớ.

Giữ nguyên [012](../012-large-data-sample-rules/contracts/workflow-io.md), [013](../013-large-data-clean-rules/contracts/workflow-io.md), [014](../014-powerbi-live-mcp/contracts/workflow-io.md) và [015](../015-single-folder-flow/contracts/workflow-io.md). Mã IP bên dưới chỉ dùng trong 019. Các bước A, B, C chỉ lượt nghiệp vụ, mỗi lượt có thể mở nguồn nhiều lần. Giao diện vẫn theo thứ tự 015. Mẫu Excel chỉ để xem. Mọi số liệu và quyết định dựa trên nguồn đầy đủ theo hợp đồng.

## 2. Tình huống người dùng và tiêu chí chấp nhận

### US1 · Chờ ít hơn khi đọc CSV (P1)

- Cho một thư mục bán hàng có CSV tiếng Việt, BOM, ô chứa dấu phẩy, dấu nháy kép và xuống dòng. Khi quét và chuẩn bị mẫu, mọi hàng, giá trị và vị trí phải khớp bản chuẩn kể cả ở biên khối đọc.
- Khi dòng logic 3 có byte hỏng sau hai dòng hợp lệ, báo `LD_DECODE_FAILED` tại dòng 3. Nếu có lỗi cấu trúc sớm hơn thì báo đúng lỗi đầu tiên như bản chuẩn. Không được xuất kết quả dở dang.

### US2 · Xử lý bảng có nhiều mã khác nhau (P1)

- Cho cột kênh bán có 5 giá trị và cột OrderID có hơn 100.000 mã. Khi vượt ngưỡng giữ thống kê trong RAM, tổng, số phân biệt, khóa trùng giống/khác nội dung, ví dụ và số thứ tự dòng phải giữ nguyên. Hai dòng trùng có thể cách nhau nhiều lô.
- Khi hủy hoặc nguồn thay đổi, tác vụ kết thúc theo hợp đồng, nhả tài nguyên. Chạy lại với cùng nguồn cho cùng kết quả.

### US3 · Xem mẫu từ nhiều file và sheet (P2)

- Khi chọn nhiều sheet có dữ liệu, mỗi sheet đã chọn vẫn là một bảng đúng tên và thứ tự. Sheet bỏ chọn không được đưa vào phân tích. Workbook khác, kể cả trùng tên, không thừa hưởng bảng chuỗi.
- Khi gói ghi quá lớn và phải hạ nhiều mức, mẫu cuối, nhãn, ví dụ, nội dung file và thứ tự khớp bản chuẩn. Nếu không còn mức hợp lệ, trả `REQUEST_LIMIT`. Đổi khóa vẫn chạy lại lượt A theo hợp đồng.
- Khi xác nhận ghi bị mất phản hồi, xác nhận lại cùng biên nhận không được cấp quyền nhập lần hai. Sheet mẫu tiếp tục bị chặn làm nguồn tính.

### US4 · Đối chiếu và làm sạch trên nguồn đầy đủ (P2)

- Cho 500 mã khác nhau, mỗi mã xuất hiện số lần khác nhau. Khi đo khớp, tổng khớp tính theo số dòng. Cùng khóa qua hai lô vẫn đối chiếu với dòng đầu tiên.
- Với nhiều quy tắc dùng chung bảng tra, chạy thử rồi xuất theo đúng thứ tự đã duyệt. So với bản chuẩn, số dòng, trạng thái, giá trị, thứ tự cột, bằng chứng và file sạch phải khớp. Đổi nguồn giữa hai bước phải bị phát hiện theo hợp đồng.

### US5 · Xác định chính xác thời gian chờ (P1)

- Người kiểm chứng phân biệt được thời gian quét đầy đủ, chuẩn bị mẫu, truyền và ghi Excel. Nếu chỉ chạy mô phỏng thì thời gian ghi Excel thật để trống và ghi rõ chưa chạy. Có thể tái lập phép đo mà không ghi dữ liệu khách hàng.

## 3. Yêu cầu

| ID | Yêu cầu kiểm được | Câu chuyện |
|---|---|---|
| IP-01 | Đo độc lập toàn bộ quét và chuẩn bị mẫu, số lần mở nguồn theo mục đích, CPU, RAM đỉnh và dung lượng tạm. Không đổi phản hồi hiện có. | US5 |
| IP-02 | Đọc CSV theo khối với trạng thái liên tục, giữ encoding, delimiter, header, lỗi đầu tiên, dòng logic và giới hạn nguồn như cũ. | US1 |
| IP-03 | Xử lý lô giới hạn theo dòng và byte, dùng lại phép phân tích cùng nghĩa, giữ riêng giá trị gốc, đã cắt khoảng trắng và khóa chuẩn hóa. | US2 |
| IP-04 | Khống chế phần RAM của thống kê mã có nhiều giá trị, kể cả bộ đếm và ví dụ đầu. Không cắt mẫu thống kê hoặc xấp xỉ kết quả. | US2 |
| IP-05 | Dùng lại thông tin workbook trong cùng lượt khi hợp lệ và đủ bộ nhớ, đóng khi đổi nguồn, hủy hoặc lỗi. | US3 |
| IP-06 | Giảm đọc lại khi hạ ngưỡng, bảo toàn full, sharedKey, ownKey, rowNumber, ví dụ lỗi, marker và mọi trần ghi. Không lưu cache raw qua tác vụ. | US3 |
| IP-07 | Giảm tra cứu lẻ cho quan hệ trên đĩa và kiểm tra dòng đầu, giữ số dòng khớp, mẫu số, ngưỡng tin cậy và quyết định trùng. | US4 |
| IP-08 | Xác định trước vị trí cột và chia sẻ bảng tra tương thích trong một lượt C. Không đổi quy tắc, thứ tự, quyền duyệt hay ngữ nghĩa lookup. | US4 |
| IP-09 | Bảo toàn nguồn chỉ đọc, giới hạn, kiểm tra nguồn thay đổi, hủy, tiến độ, cách ly phiên và dọn tạm trên mọi đường thoát. | US1–US5 |
| IP-10 | Đối soát bản chuẩn và bản mới, kiểm tra mẫu Excel thực tế và bằng chứng hồi quy trước khi công nhận hoàn tất. | US1–US5 |

## 4. Ví dụ xuyên suốt và ngoại lệ

Thư mục tổng hợp có ban_hang.csv (2 triệu dòng), tra_hang.csv (500 nghìn), khach_hang.csv (300 nghìn), danh_muc.xlsx gồm San_pham (80 nghìn), Nha_phan_phoi (2 nghìn), Khu_vuc (63) và kenh_ban.csv (5). Tổng 5 file, 7 bảng, 2.882.068 dòng. Đây là ví dụ MIX, tách khỏi F012-L. Không suy ra chế độ mẫu từ đuôi file hay số dòng.

```text
Chọn file → xác minh nguồn → đọc luồng → cập nhật thống kê theo lô
                                            ├─ ít mã → RAM
                                            └─ nhiều mã → SQLite tạm
                  ↓
A → hồ sơ, quan hệ, kế hoạch mẫu → chuẩn bị mẫu → xác nhận ghi Excel
B → bằng chứng trên các bảng liên quan → người dùng duyệt quy tắc
C → đọc nguồn gốc → chạy thử → xác nhận đích và xuất → đối soát
```

Nếu San_pham cũng cần lấy mẫu và thiếu Ma_KH thì không ép khóa chung. Chạy thêm biến thể có cùng khóa ở mọi bảng cần lấy mẫu. Một bảng có mã giao dịch trùng chưa chắc có khóa đơn. Chỉ dùng thứ tự dòng khi không có khóa đơn phù hợp theo 015. Nếu một hàng hợp lệ có kích thước lớn hơn mục tiêu lô, xử lý riêng hàng đó. Không hạ giới hạn đầu vào.

## 5. Điều kiện thành công

- SC1 · Trung vị thời gian quét đầy đủ cộng chuẩn bị mẫu trên F012-L giảm ít nhất 50% so với nền đối chứng cùng máy. Đo riêng chiến dịch đầu và chạy lặp theo [hợp đồng đo](contracts/workflow-io.md). Không cộng thời gian người dùng suy nghĩ.
- SC2 · Trung vị tốc độ đọc CSV hợp lệ đại diện tăng ít nhất 5 lần trên phép đo reader độc lập. Không suy ra tốc độ Excel từ con số này.
- SC3 · Khớp 100% đầu ra xác định và lỗi đối chứng. Mọi sai lệch có ý nghĩa chặn nghiệm thu dù nhanh hơn.
- SC4 · Trung vị RAM đỉnh tiến trình xử lý trên từng bộ so sánh không vượt 110% nền. Bộ thống kê mã phải chứng minh khoảng lưu giữ được giới hạn khi số mã tăng. Không rò file hoặc handle sau mốc dọn tương ứng.
- SC5 · Không có FAIL mới, kiểm tra K1–K10 và xác minh Excel thật trên bản tổng hợp được báo riêng. Thiếu bằng chứng phải ghi rõ. SC1–SC4 là tiêu chí kỹ thuật 019, không đổi LD-D06 hay tự tăng phiên bản.

## 6. Giả định và phần loại trừ

Chạy cục bộ, thư viện chuẩn Python và SQLite. Không thêm dịch vụ, dependency, AI, UI hay quyền ghi. Không nâng trần 016, không triển khai làm sạch mới 017, chạy lại 018 hoặc thay đổi điều kiện mở Power BI 014. Không bỏ quét lại khi đổi khóa, không thay thuật toán hash, không thêm lưu trữ nguồn lâu dài. Các thông số thử nghiệm có thể hiệu chỉnh trước khi khóa phép đo, không thay tiêu chí sau khi xem kết quả.

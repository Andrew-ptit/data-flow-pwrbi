# Chạy ba phiên 017 và 019

Mở ba phiên tại cùng root `%USERPROFILE%\Downloads\power_bi`. Dùng khi cả ba tác nhân đọc được cùng hệ thống file. Mở S3 trước để tạo trạng thái, rồi mở S1 và S2 ngay. Chỉ cần gửi cho từng phiên một dòng tương ứng hoặc dán toàn bộ prompt nếu công cụ không hỗ trợ mở file theo tên.

| Phiên | Prompt | Đầu ra lượt đầu |
|---|---|---|
| S1 | [Nghiệp vụ 017](S1-017.md) | tasks.md, acceptance.md của 017, ca kiểm và câu hỏi còn mở |
| S2 | [Kỹ thuật 019](S2-019.md) | Bản phân tích đường đọc, thiết kế fallback và đề nghị kiểm CSV |
| S3 | [QA và điều phối](S3-QA.md) | CONTROL.md, baseline, harness, sổ 019, điều kiện giao 019B |

```text
S1  Đọc và thực hiện docs/parallel-017-019/S1-017.md. Bắt đầu lượt độc lập của S1 ngay, báo cáo khi xong.
S2  Đọc và thực hiện docs/parallel-017-019/S2-019.md. Bắt đầu lượt độc lập của S2 ngay, báo cáo khi xong.
S3  Đọc và thực hiện docs/parallel-017-019/S3-QA.md. Khởi tạo CONTROL nếu chưa có và bắt đầu T1901 ngay.
```

## Cách chuyển lượt

Báo cáo sinh khi chạy nằm tại `.artifacts/parallel-017-019/`. Ba file S1-017.md, S2-019.md, S3-QA.md ở đó là kết quả, khác các prompt trong docs. Chỉ S3 cấp quyền qua CONTROL.md. Chưa có CONTROL thì S1 chỉ làm tài liệu, S2 chỉ phân tích. Không ai ngoài S3 chạy benchmark. Không cần mở phiên thứ tư.

- Khi S3 cấp IMPLEMENTING cho một phiên, nhắn phiên đó “Tiếp tục theo CONTROL.md trong .artifacts/parallel-017-019, kiểm tra mã đợt và chỉ làm chặng được giao”.
- Khi phiên đó báo REVIEW, nhắn S3 “Đọc báo cáo mới, khóa thay đổi, kiểm chặng vừa giao và cập nhật CONTROL.md”.
- Nếu S3 kết thúc trước khi S1 hoặc S2 gửi báo cáo, nhắn S3 “Đọc báo cáo mới và tiếp tục từ mốc chưa xong”. Không để ba phiên chờ nhau.
- Nếu Claude/DeepSeek chạy trên máy khác hoặc chỉ có chat web, không giả định có quyền đọc file. Dán prompt và chuyển báo cáo thủ công. Không tải dữ liệu thật hoặc bí mật lên chat.

Ba phiên làm việc đồng thời ở khâu chuẩn bị. Trong một worktree, chỉ một phiên sửa runtime mỗi lần. Chốt 019 trên hành vi cũ trước rồi mới triển khai hành vi mới 017. Chưa tạo branch, worktree hoặc chạy agent bằng việc viết các prompt này.

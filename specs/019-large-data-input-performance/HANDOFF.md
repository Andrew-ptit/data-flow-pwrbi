# Bàn giao 019 · Tối ưu nhập dữ liệu

**Bắt đầu ở T1901.** Bộ hồ sơ chuẩn bị ngày 20/12/2026. Chưa phân công phiên chạy, chưa có thay đổi sản phẩm hoặc kết quả nghiệm thu 019.

## Lệnh giao cho agent điều phối

> Làm việc tại root power_bi, xác nhận có pbip_assistant và specs/019-large-data-input-performance. Đọc AGENTS.md, [spec](spec.md), [plan](plan.md), [hợp đồng](contracts/workflow-io.md), [quickstart](quickstart.md), [tasks](tasks.md) và [sổ](acceptance.md). Đặt biến Spec Kit trong phiên theo quickstart, kiểm FEATURE_DIR trước khi ghi. Chỉ triển khai chặng được giao. Bắt đầu với 019A T1901–T1906. Bảo toàn toàn bộ thay đổi có sẵn. Thu thập nền, kiểm công cụ đo và báo cáo trạng thái từng task. Chưa tối ưu runtime trong A. Dừng ở ranh giới chặng để điều phối đối chiếu đầu ra, sau đó giao chặng kế tiếp theo bảng.

## Giao từng chặng

| Chặng | Người thực hiện | Phạm vi | Đầu vào bắt buộc | Câu hỏi cần trả lời trong báo cáo |
|---|---|---|---|---|
| 019A | QA đo nền | T1901–T1906 | Cây hiện tại và nguồn tổng hợp | Có thể tái lập nền, phân biệt quá trình xử lý với harness và bắt sai khác không? |
| 019B | Reader | T1907–T1910 | Nền A, oracle CSV | Nhanh bao nhiêu, lỗi đầu tiên có đúng vị trí không? |
| 019C | Profiling | T1911–T1915 | B đã đối soát | RAM của thống kê mã còn tăng theo số mã sau spill không? |
| 019D | XLSX và lấy mẫu | T1916–T1919 | C đã đối soát | Giảm được mấy lượt giải nén, đọc nguồn và có giữ mẫu đúng từng byte không? |
| 019E | Model và Clean | T1920–T1924 | D đã đối soát | Lookup nào thực sự nhanh hơn, thứ tự quy tắc và số tiền/số dòng có đổi không? |
| 019F | QA độc lập và điều phối | T1925–T1928 | Ứng viên khóa phiên bản | SC nào đạt, sai lệch nào còn tồn tại, đã kiểm Excel thật chưa? |

Agent chặng sau nhận câu lệnh mẫu trên, thay chặng và khoảng task theo bảng, đọc báo cáo chặng trước. Phạm vi ghi từng chặng theo [plan](plan.md). QA là người duy nhất sửa harness và fixture, có thể đảm nhiệm bước kiểm trong từng chặng. Điều phối là người duy nhất sửa sổ và checkbox. Người rà soát chỉ đọc, báo bằng chứng độc lập. Không giao đồng thời hai chặng có file chung, không benchmark đồng thời. Không tự sinh thêm feature hoặc sửa 017/018.

## Bảo vệ việc đang làm

- HEAD quan sát là `c1a15e8`. Có cả thay đổi staged, unstaged và untracked. Đặc biệt `pbip_assistant/coordinator/endpoints/large.py`, `pbip_assistant/excel_addin/large_flow.js`, `pbip_assistant/sources/stream/model.py`, `pbip_assistant/sources/stream/scan.py` và `tools/flow_check.py` đang khác HEAD. Các thay đổi bao gồm kiểm trần mẫu, kiểm số và xác nhận lặp. Kiểm lại trước khi giao vì trạng thái có thể đổi.
- Chụp danh sách và hash nội dung cần thiết tại thời điểm bắt đầu. Dùng bản nền cục bộ cô lập của đúng cây thực thi, không sao chép dữ liệu thật, khóa, chứng chỉ hay thư mục cá nhân. Nếu agent chạy ở bản clone khác, chuyển cả hồ sơ chưa track và diff liên quan bằng cơ chế nội bộ đã được phép, kiểm fingerprint trước. Không tự gửi ra ngoài.
- Không dùng git add -A, reset, stash, checkout hoặc commit toàn cây. Không đụng index của người dùng. Khi không tách được phần việc, trả patch chỉ của task và đánh dấu BLOCKED cho phần tích hợp. Không tự commit/push khi chưa được giao.
- Nếu công cụ chỉ về 015, dừng thao tác ghi và đặt lại biến phiên. Không sửa mặc định repo. Không khởi động lại hoặc tắt coordinator đang phục vụ người dùng.
- Dừng tích hợp nếu lỗi mới, sai dữ liệu, mất khả năng hủy, vi phạm quyền ghi, thay đổi hợp đồng, nguồn nền thay đổi hoặc phải nới test. Ghi nguyên nhân, tiếp tục kiểm độc lập không bị ảnh hưởng. Nếu thiếu Excel thật, báo BLOCKED cho LIVE, không gán PASS.

## Mẫu phản hồi sau mỗi chặng

```text
Chặng / task / revision / fingerprint / người kiểm
Đã đổi file nào, vì sao, có chạm diff có sẵn không
Lệnh, môi trường, fixture, số lượt và mã thoát
Nền → ứng viên, trung vị, tỷ lệ, RAM, temp, số lượt mở và câu SQL
Đối soát đầu ra, kiểm lỗi, hủy, hồi phục và dọn tạm
PASS / FAIL / BLOCKED / NOT RUN cùng lý do theo từng ca
Vị trí bằng chứng đã khử dữ liệu, hạn chế, task tiếp theo
```

Ghi số thô trong [acceptance.md](acceptance.md) hoặc tham chiếu tệp đo tổng hợp cục bộ có fingerprint. Không dán giá trị, đường dẫn cá nhân hay token. Tách kết luận về hiệu năng, đúng nghiệp vụ, Excel thật và độ sẵn sàng phát hành.

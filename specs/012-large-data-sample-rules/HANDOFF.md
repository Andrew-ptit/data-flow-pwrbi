# Bàn giao 012 · Đợt 0 và đợt 1

**Ngày** 2026-12-10 · **Trạng thái** Kế hoạch chờ chủ repo duyệt; đã có [tasks.md](tasks.md) (T001–T034, đợt 0 và 1); chưa có code của luồng này · **Nhánh hiện tại** `feature/011-business-decision-cards`, mọi thay đổi chưa commit

## Đọc theo thứ tự này

1. [spec.md](spec.md): bài toán công ty sữa, 22 quyết định đã chốt, yêu cầu, tiêu chí nghiệm thu.
2. [contracts/workflow-io.md](contracts/workflow-io.md): đầu vào, đầu ra, lỗi và phép kiểm của từng bước 1–10. Đây là tài liệu để làm theo.
3. [plan.md](plan.md): cấu trúc code, việc của đợt 0 và đợt 1 theo thứ tự phụ thuộc, bảng đối chiếu 22 quyết định.
4. [research.md](research.md): điều đã đọc được trong code và lý do của từng lựa chọn kỹ thuật.
5. [data-model.md](data-model.md), [quickstart.md](quickstart.md).

## Phải có trước khi bắt đầu

- Giới hạn riêng của luồng mới đã chốt ngày 2026-12-11 (LD-D22): 512 MiB mỗi file, 1 GiB cả bộ, 5.000.000 dòng mỗi bảng. Không cần xác nhận thêm.
- `tasks.md` đã sinh ngày 2026-12-11; giao việc theo thứ tự trong đó.

## Cách làm việc bắt buộc

- Kiểm cộng dồn theo bước: làm xong bước N thì chạy `py tools/flow_check.py --through N`, tức là chạy lại bước 1 tới N. Một `FAIL` ở bước trước chặn việc đang làm.
- Giá trị mong đợi do `tools/make_f012.py` tính độc lập và phải có trước khi viết code của bước. Không lấy giá trị mong đợi từ chính code đang kiểm.
- Không viết bộ unit test thay cho phép kiểm trên; không tạo lại thư mục `tests/`.
- Không nới giới hạn hay chốt chặn nào của luồng nhập đầy đủ hiện có. Luồng cũ chỉ được sửa đúng một chỗ: từ chối sheet mẫu làm nguồn tính.
- Phần chỉ kiểm được trên Excel thật ghi `Not run` hoặc `Blocked` kèm lý do; không coi là đạt.
- Đợt 2 và 3 chưa có plan chi tiết: không bắt đầu trước khi chủ repo duyệt plan riêng và các thay đổi ranh giới ở plan mục 8.

## Việc đầu tiên

Đợt 0, theo plan mục 5: 0.1 (lỗi "Không thể đọc lựa chọn hiện tại"), 0.2 (`tools/make_f012.py`), rồi 0.3 và 0.4 (đo XLSX lớn và bộ đếm). 0.5 cần chủ repo sideload manifest.

## Đã biết là chưa kiểm

Mọi con số về trần ghi vào Excel, bộ nhớ và thời gian trong research là ước lượng hoặc suy từ số đo ngày 07–08/12; đợt 0 đo lại. Các lệnh `tools/make_f012.py` và `tools/flow_check.py` chưa tồn tại.

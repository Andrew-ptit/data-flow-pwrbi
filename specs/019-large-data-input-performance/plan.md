# Kế hoạch triển khai 019

[Spec](spec.md) · [Quyết định](research.md) · [Dữ liệu nội bộ](data-model.md) · [Hợp đồng](contracts/workflow-io.md) · [Lệnh kiểm](quickstart.md) · [Tasks](tasks.md)

## Nền và phạm vi

Python 3.13.5 đã quan sát trên Windows, runtime chuẩn và sqlite3. Thư mục dưới đây tính từ root power_bi. Điều phối viên ghi HEAD, dấu vân tay nội dung thực và trạng thái Git trước khi chạy. HEAD c1a15e8 tại lúc lập kế hoạch chưa mô tả đủ cây làm việc. Không lấy HEAD sạch thay cho bản người dùng đang chạy. 015 đã được duyệt theo kế hoạch 017, kiểm Excel T317 vẫn thiếu bằng chứng thật. Không tự xử lý thay đổi của người dùng.

## Trình tự và chủ sở hữu

| Chặng | Phụ thuộc | Chủ trì và file được sửa | Bằng chứng ra khỏi chặng |
|---|---|---|---|
| 019A | Đọc hồ sơ, xác minh nguồn | QA đo nền, tools/perf_019.py mới, tools/flow_check.py cho kiểm hành vi | Bản nền có thể tái lập, số đo theo công đoạn, kiểm dương và âm của bộ đối soát |
| 019B | A | Reader, pbip_assistant/sources/stream/reader.py | CSV hợp lệ và lỗi khớp, tốc độ riêng và thời gian tổng |
| 019C | B | Profiling, stream/scan.py, profile.py, notices.py, sample.py | So sánh lô, giới hạn RAM, trùng qua biên, không mất ví dụ |
| 019D | C | Reader và Sampling nối tiếp, stream/reader.py, scan.py, sample.py | XLSX nhiều sheet, hạ mẫu nhiều lần và kiểm tra nguồn đổi |
| 019E | D | Model rồi Clean, stream/model.py, profile.py, cards.py, clean.py, rules.py | Nguồn/đích RAM và SQLite, lượt B/C, quy tắc đúng thứ tự |
| 019F | E | QA độc lập và điều phối, sổ 019, docs/current/CURRENT_STATUS.md chỉ khi có kết quả đã xác minh và tách sạch thay đổi | Báo cáo so sánh, hành trình thật, danh sách chưa đạt và quyết định |

`stream/` trong bảng là `pbip_assistant/sources/stream/`. QA sở hữu mọi thay đổi công cụ kiểm. Một người ghi [sổ](acceptance.md) và trạng thái tasks. Không giao hai người sửa cùng file. Không chạy song song với chặng 014F/016/017/018 có chung file hoặc tài nguyên đo. Không thay các fixture F012 gốc, không tái tạo tests/.

## Thiết kế theo chặng

1. **A**. Tạo công cụ ngoài runtime, không bật telemetry trên API. Dùng HTTP cục bộ và bộ kiểm độc lập cho hành vi. Bộ đo vi mô có thể gọi reader trong tiến trình con riêng, không dùng code sản phẩm để sinh kết quả mong đợi. Việc đo sâu có instrumentation chạy riêng; không lấy thời gian có cProfile làm điểm so sánh. Đóng băng bản nền trước sửa. Xem [settings](settings.json).
2. **B**. Thay vòng lặp từng byte trong `RowStream._csv`. Lưu trạng thái incremental decoder và phần dòng dở trước mỗi khối. Chỉ phát ký tự khi giải mã khối thành công. Khi lỗi, khôi phục rồi phát lại phần hỏng theo byte qua parser cũ, để dòng hợp lệ trước lỗi vẫn tới csv.reader. Kiểm tra bước final ở EOF và ưu tiên lỗi cấu trúc sớm hơn. Giữ đếm byte vật lý một lần, chặn dòng quá dài cả khi chưa có newline. Không thay validation bằng splitlines đơn giản.
3. **C**. Thử xử lý tuần tự với thông tin ô dùng chung trước khi tích lũy danh sách lô. Dùng theo lô chỉ khi chứng minh lợi ích. Đặt trần theo tổng tài nguyên tác vụ thay vì nhân cache cho mọi cột. Không giữ trọn bảng. Khi spill, chuyển cả code_counts và code_first, giữ thứ tự gặp đầu, số dòng, tối đa ba ví dụ như cũ. Không gộp mã khác nhau chỉ vì cùng hash. Dùng chỉ mục tạm cho mã chính xác khi cần và tuân thủ giới hạn dữ liệu tạm. Dọn trong finally cả khi chuyển dở. Không đổi ngưỡng hay logic thống kê của cột khác.
4. **D**. Dùng context trong một lượt đọc cho các sheet của cùng workbook, không đổi thứ tự. Không tích lũy nhiều workbook. Hạ mẫu bằng lọc tập ứng viên đã chọn khi dữ liệu đủ và nguồn còn hợp lệ. Lưu riêng số thứ tự gốc, dòng đầu và ví dụ cần thiết. Dựng lại nhãn, số ô, trọng lượng, hash và file cuối. Nếu không chứng minh được tập con, dùng đường đọc gốc. Không thay luồng resample, receipt hoặc kiểm tra nguồn.
5. **E**. `ValueIndex` giữ đường set trong RAM. Với SQLite, chia nhóm tham số theo giới hạn kết nối, xử lý nhóm rỗng và cuối lẻ, cộng trọng số nguồn. Đo riêng `_FirstKeyRows.identical` ở B/C, giữ thứ tự dòng đầu nếu xử lý lô. Lập danh sách thao tác hợp lệ từ chính bộ rule đã duyệt, giữ lookup theo bảng, sheet, dấu nguồn, khóa có thứ tự và cột trả về. Tách cache giữa chạy thử và ghi thật. Không đổi cách trim hoặc xử lý khóa thiếu. Đo số lần đọc lại khi xét khóa ghép. Chỉ tối ưu nếu giữ ngân sách, kiểm tra thay đổi và thứ tự ưu tiên khóa 2 trước 3.
6. **F**. Không thay điều kiện kiểm để chạy nhanh hơn. Tách kết quả có thể lặp lại khỏi số đo thăm dò. Nếu thử nghiệm tùy chọn không có lợi, không đưa vào runtime, ghi phương pháp, kết quả và lý do. Mọi yêu cầu bắt buộc chưa đạt tiếp tục để mở.

## Rà soát constitution và rủi ro

- I–II · Các module hiện tại tiếp tục sở hữu logic. Không đổi API, file nguồn, bước duyệt, quyền ghi hay thuật toán hash. Không chỉnh dữ liệu nghiệp vụ để cải thiện số đo.
- III–IV · Dữ liệu tổng hợp cục bộ, workspace tạm, không cloud, không bật đường tính năng tắt, không đổi manifest. Chỉ số để kiểm phát triển, không log nội dung.
- V · Mỗi chặng có kiểm trước sửa, chạy lại đúng lỗi, đường phục hồi và kiểm tích hợp. Tách bằng chứng mô phỏng khỏi Excel thật.
- Rủi ro chính là sai dòng lỗi, tràn bộ nhớ khi bảng rộng, mất thứ tự khi gom nhóm, dùng lại nguồn cũ và sai lệch do bộ nhớ đệm hệ điều hành. Các ca chặn tương ứng nằm trong [hợp đồng](contracts/workflow-io.md).
- Khi hồi quy, chỉ loại bỏ phần thay đổi được cô lập của 019 bằng bản vá có kiểm tra. Không khôi phục hàng loạt hoặc ghi đè việc của người khác. Không đổi release metadata.

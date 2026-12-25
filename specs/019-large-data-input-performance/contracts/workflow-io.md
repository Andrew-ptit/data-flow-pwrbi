# 019 · Hợp đồng bảo toàn hành vi và đo hiệu năng

Phạm vi là công cụ phát triển sẽ tạo ở 019A. Không cài settings vào production, không thêm trường vào API, không đổi giá trị công bố để làm đẹp số đo. [Thông số](../settings.json) chỉ ràng buộc benchmark. Đọc bằng UTF-8, kiểm phiên bản và từ chối trường lạ, kiểu sai, kích thước âm, cặp thiếu hoặc chế độ log bị cấm.

## 1. Đầu vào và phép đo

- Chụp fingerprint của cây thực thi gồm mã ứng dụng, công cụ đo, fixture và cấu hình riêng biệt. So bản nền và ứng viên trên cùng máy, nguồn cùng nội dung, cùng Python, phiên bản SQLite, loại ổ đĩa, cách cấp nguồn, không chạy đồng thời. Không đưa tên máy, thư mục cá nhân hay dữ liệu thật vào báo cáo. Dùng cùng harness cho hai bản. Nếu thay harness, đo lại cả hai.
- Sinh fixture trước đồng hồ. Chạy mỗi biến thể trong tiến trình xử lý mới, tách sinh bộ dữ liệu, máy khách, profiler và đối soát khỏi tiến trình này. Ghi lần đầu riêng, không gọi là cache lạnh nếu chưa chứng minh. Sau một lượt làm nóng mỗi biến thể chạy 3 cặp theo thứ tự settings. Giữ cả lần chậm, ghi nhiễu, nếu lỗi thì báo và chạy lại cả cặp có giải thích. Không chạy đồng thời flow_check.
- `scanMs` từ trước gọi scan đến khi hàm trả về và đóng bộ đếm, gồm dựng profile/model/notices/mẫu. `prepareMs` bao trọn write_sample kể cả retry. Cả hai đo trong cùng tiến trình của một lượt. `totalMs = scanMs + prepareMs`. Không thay bằng passA.elapsedSeconds hoặc tổng thời gian suite. Ghi riêng detection, HTTP, import, ghi và xác nhận Excel khi có. Đo end-to-end từ hành động đến phản hồi, loại trừ thời gian chờ người dùng, không cộng các khoảng lồng nhau.
- `readerMs` gồm mở, giải mã, parse, kiểm tra và duyệt hết stream, không giữ danh sách toàn bộ dòng, không gồm sinh file hoặc profiling. Dùng cùng consumer tối thiểu. Chạy kiểm nội dung riêng. `peakWorkerBytes` là đỉnh working set của worker mới, đo cùng phương pháp. Báo CPU ms, byte tạm cao nhất quan sát được và chu kỳ lấy mẫu, số lượt mở theo mục đích, số hàng, số câu SQL và hit RAM/SQLite. Đếm chi tiết ở lượt chẩn đoán riêng. Không lưu SQL kèm tham số.
- SC1 = median(totalMs mới) / median(totalMs nền) ≤ 0,50 trên F012-L. SC2 = median(readerMs nền) / median(readerMs mới) ≥ 5 trên CSV-OK chính. SC4 = median(peakWorkerBytes mới) / median(peakWorkerBytes nền) ≤ 1,10 từng ca đo tài nguyên. Không chia cho 0. Thiếu cặp, khác fingerprint fixture hoặc thiếu số đo bắt buộc thì không đạt điều kiện kết luận. Báo riêng mức thay đổi từng công đoạn và từng bộ, điều tra mọi hồi quy.
- Thử 1 yếu tố/lần trên ca nhỏ, khóa cấu hình thắng trước chiến dịch chính. 16 MiB là ngân sách thử cho payload lô, không phải trần RAM tiến trình. Một hàng hợp lệ quá lớn phải đi riêng. Các ngưỡng thử không thay giới hạn sản phẩm. Đo kiểm chức năng riêng cho lỗi và LIVE, không áp tỷ lệ tốc độ ở ca cố tình lỗi.

## 2. Ma trận dữ liệu tổng hợp

| Ca | Dựng và kiểm độc lập |
|---|---|
| CSV-OK | Chính: UTF-8 BOM, 200.000 dòng, 6 cột, CRLF. Với i từ 1, ghi bằng csv.writer các giá trị i, SKU nối i%300, i%501 nối ".45", 2026-12-01, Hồ Chí Minh, và chuỗi a,b + LF + hello nếu i chia hết 7, còn lại normal. Đối soát bằng công thức. Biến thể delimiter/encoding được hỗ trợ, CR, LF, nháy kép, header lệch, không newline cuối, ký tự cắt đúng biên ±1. |
| CSV-ERR | Dòng 3 có byte FF sai UTF-8 sau header và một dòng. Thêm lỗi ở cuối block, EOF thiếu byte, lỗi đứng sau ô nhiều dòng, lỗi cấu trúc trước lỗi encoding, sai độ rộng, dòng vật lý quá dài, ô 10.000/10.001 ký tự, cột 512/513. So lỗi đầu và vị trí. |
| F012-S | tools/make_f012.py small, seed 12, 80.000 + 30.000 + 40. Chạy K1–K10, kiểm thứ tự và nội dung từng bảng mẫu. |
| F012-L | Cùng generator large, 2.000.000 + 40.000 + 800. K1–K4, đo SC1. Không thay generator hay lấy số 485,6 s làm mẫu số. |
| MEM | Cột OrderID, ProductCode, InvoiceNo tăng distinct qua từng mốc settings, cột kênh chỉ 5 giá trị, bảng rộng, ô dài, hàng trắng, trùng muộn giống/khác và lỗi khi chuyển SQLite. Đếm số mục RAM còn giữ sau spill, chứng minh có giới hạn, đối soát thứ tự ví dụ. |
| XLSX | Hai workbook trùng basename ở hai thư mục con, mỗi file ≥3 sheet có dữ liệu và một trống, bảng chuỗi chung thực, style ngày, 1900/1904, inline strings, bỏ chọn sheet, công thức thiếu cache, XML vượt giới hạn. Đếm số lần giải nén metadata theo workbook mỗi lượt. |
| SAMPLE | Mẫu đúng biên và vượt 512 KiB, ngân sách 2 MiB, 100.000 dòng tính cả tiêu đề/ghi chú, 400.000 ô kể cả ví dụ, gói 8 MiB. Ép hạ ≥2 mức và trường hợp không thể vừa. Kiểm sharedKey, ownKey, rowNumber, full, fallback dòng đầu đúng nhánh, resample, marker, xác nhận lặp. |
| REL | Nguồn và đích hai phía dưới/trên 50.000 mã theo cả 4 tổ hợp, khóa lặp, rỗng, thiếu, nhóm cuối lẻ. Kiểm tổng theo dòng, bộ khóa ghép 2/3 cột và nhánh hết ngân sách. |
| CLEAN | Nhiều quy tắc đã hỗ trợ trên cùng bảng, lookup cùng và khác thứ tự khóa, cột trả về khác nhau, khóa trùng, giới hạn 100.000/100.001, thay đổi dữ liệu giữa chạy thử và ghi. Kiểm trước/sau và đối soát nguồn đầy đủ. |
| RECOVERY | Hủy tại checkpoint, thay nguồn khi đọc/đổi sheet, lỗi I/O và thiếu chỗ tạm mô phỏng cục bộ, xác nhận thất lạc rồi gửi lại, hết phiên và chạy lại. Không xóa file ngoài workspace do ca đó sở hữu. |
| MIX | Thư mục ở [spec `4](../spec.md), seed 12, so độc lập tổng 2.882.068 hàng, thứ tự 7 bảng, biến thể có/không có khóa chung, chỉ đọc sheet đã chọn. |
| LIVE | Excel Desktop, bản tổng hợp, bước chọn → scan → prepare → import → Table → marker/label → confirm → chặn sheet mẫu làm nguồn. Thử hủy rồi làm lại, đối chiếu read-back từ cả workbook và coordinator. |

## 3. Đối soát và kết quả

Đối chiếu với kỳ vọng tính độc lập và bản nền. So sourceSetHash, profile, model, warnings, notices, duplicateKeys, thống kê giá trị, samplePlan, mức hạ, label, số dòng, thứ tự ví dụ, mã và vị trí lỗi, số liệu thẻ, quyết định, dry run và SHA-256 từng CSV. Kiểm workbook bằng giá trị đọc lại. Chỉ ánh xạ ID sinh mới theo quan hệ một-một (scan/job/sample/clean/preparation, marker tương ứng), thời gian đo, tên workspace ngẫu nhiên và đồng hồ sinh tự động đã xác minh. Không bỏ qua ID nghiệp vụ, khóa, dấu nguồn hoặc hash nội dung. Với metadata có ID động, so cấu trúc sau ánh xạ và xác minh hash gốc từng bên. Dữ liệu nguồn trước và sau phải có cùng fingerprint.

Mỗi lượt ghi case, variant, pair, revision, fingerprint, thông số, số đo và đơn vị, trạng thái, số sai khác và mã lỗi đã làm sạch. Chỉ lưu chỉ số tổng hợp và fingerprint, không lưu nội dung hay đường dẫn cá nhân. `PASS` cần bằng chứng, `FAIL` khi lệch, `BLOCKED` khi thiếu điều kiện cụ thể, `NOT RUN` khi chưa thực hiện. Dùng [sổ nghiệm thu](../acceptance.md).

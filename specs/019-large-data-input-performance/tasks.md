# 019 · Danh sách giao việc

[Spec](spec.md) · [Kế hoạch](plan.md) · [Hợp đồng kiểm](contracts/workflow-io.md) · [Bàn giao](HANDOFF.md) · [Sổ kết quả](acceptance.md)

Thực hiện theo thứ tự bên dưới. Mỗi task phụ thuộc task ngay trước trừ khi ghi rõ. Không đánh dấu khi chưa có chứng cứ. Đường dẫn `stream/` viết tắt cho `pbip_assistant/sources/stream/`. Các tên file trong 019 tính từ thư mục này, tools/ tính từ root repo. QA viết kiểm trước code, ghi kết quả nền và bằng chứng phép kiểm bắt được lỗi cố ý trên dữ liệu tổng hợp. Kiểm hồi quy đã xanh phải tiếp tục xanh. Không sửa kỳ vọng cho khớp sản phẩm.

## 019A · Chuẩn bị và nền bắt buộc

- [x] T1901 Đối chiếu AGENTS.md, [sổ](acceptance.md), HEAD, trạng thái staged và unstaged, diff năm file có thay đổi, fingerprint cây thực và khả năng Excel. Ghi nguồn nền cô lập, danh sách tệp xung đột và cách bảo toàn thay đổi. Chưa sửa runtime.
- [x] T1902 Chạy lệnh nền trong quickstart.md, ghi từng kết quả vào acceptance.md. Nếu có lỗi sẵn, tách lỗi nền và dừng phần phụ thuộc, không tự sửa thay đổi 015.

### US5 · Đo và đối soát (P1)

- [x] T1903 [US5] Tạo tools/perf_019.py với kiểm tự thân cho schema settings.json, các phép tính trung vị, đơn vị, cặp sai fingerprint, thiếu lượt và một thay đổi dữ liệu cố ý. Xác nhận đối soát bắt sai khác và không ghi nội dung.
- [x] T1904 [US5] Hoàn thiện worker, CLI và số đo riêng trong tools/perf_019.py theo contracts/workflow-io.md. Chứng minh chi phí sau passA thuộc scanMs, đo RAM đúng PID, trễ mô phỏng không lọt vào số liệu chính.
- [x] T1905 [US5] Bổ sung bộ sinh CSV-OK, CSV-ERR, MEM, XLSX, SAMPLE, REL, CLEAN, RECOVERY, MIX trong tools/perf_019.py, chia sẻ đầu vào với tools/flow_check.py khi cần. Giữ nguyên tools/make_f012.py. Xác minh số lượng, SHA-256 và kỳ vọng độc lập, không import thuật toán sản phẩm làm oracle.
- [x] T1906 [US5] Đo thử nền F012-S, F012-L và CSV-OK, ghi fingerprint, chi phí theo bước và lượt mở vào acceptance.md. Giữ nền cho đo cặp ở F. Không so với đồng hồ cũ.

## 019B · US1 · Đọc CSV (P1, phạm vi MVP cùng A)

- [x] T1907 [US1] Thêm kiểm CSV-OK và CSV-ERR vào tools/flow_check.py cùng tools/perf_019.py. Bao phủ đủ encoding từ csv_source.py, biên block, CRLF, dấu nháy, ô nhiều dòng, dòng 3 hỏng, EOF, giới hạn, tiến độ, hủy. Ghi nền và chứng minh bản giải mã ngây thơ báo sai dòng.
- [x] T1908 [US1] Sửa stream/reader.py để giải mã theo khối, giữ parser strict và cập nhật bộ đếm vật lý đúng một lần. Kiểm dòng đầu/cuối và ký tự phân mảnh.
- [x] T1909 [US1] Hoàn thiện fallback trong stream/reader.py bằng khôi phục decoder, replay chỉ khối lỗi, giữ ưu tiên lỗi sớm, vị trí và cleanup. T1908–T1909 là một đơn vị tích hợp, không giao bản trung gian thiếu fallback.
- [x] T1910 [US1] Đo các block settings.json bằng tools/perf_019.py, đối soát F012-S qua K4 và CSV-ERR. Ghi phương án thắng, SC2 và mọi sai lệch vào acceptance.md.

## 019C · US2 · Chi phí từng ô và bộ nhớ (P1)

- [ ] T1911 [US2] Viết ca MEM và RECOVERY trong tools/flow_check.py và tools/perf_019.py. Đo số mục còn giữ khi vượt 50.000, trùng hai bên biên batch, mã có số 0 đầu, lỗi giữa lúc spill và trùng muộn.
- [x] T1912 [US2] Tái sử dụng phân tích cùng nghĩa trong stream/profile.py, notices.py, sample.py và scan.py. So sánh giá trị thô, kiểu, decimal, dòng trắng, ví dụ và mẫu. Giữ khác biệt hash theo mục đích.
- [x] T1913 [US2] Thử lô giới hạn theo dòng và payload trong stream/scan.py và profile.py. So với đường streaming một dòng, kiểm hàng lớn, lô cuối, hủy theo checkpoint. Chỉ giữ thay đổi có lợi đo được.
- [x] T1914 [US2] Giới hạn code_counts và code_first trong stream/profile.py bằng cơ chế tạm có giới hạn theo tác vụ. Đối soát giá trị chính xác, thứ tự, ba ví dụ đầu và cleanup kể cả lỗi.
- [ ] T1915 [US2] Chạy MEM, RECOVERY, F012-S và ghi đồ thị số liệu dạng bảng vào acceptance.md. Xác nhận số mục RAM ngừng tăng theo cardinality sau ngưỡng và kiểm trần SC4.

## 019D · US3 · Workbook và mẫu (P2)

- [ ] T1916 [US3] Thêm kiểm XLSX và SAMPLE vào tools/flow_check.py và tools/perf_019.py. Ghi lượt mở ban đầu, kiểm hai workbook trùng tên, lỗi sheet, các biên ghi, hạ nhiều mức, nguồn đổi và receipt lặp.
- [x] T1917 [US3] Tái sử dụng sharedStrings, styles và mapping trong stream/reader.py và scan.py theo đúng workbook và lượt. Đo lượt giải nén, kiểm đóng handle khi hết lượt, hủy hoặc lỗi.
- [x] T1918 [US3] Tối ưu write_sample trong stream/scan.py và sample.py, giữ riêng ví dụ, số thứ tự gốc, fallback và kiểm nguồn. Giảm lượt đọc khi hạ ≥2 mức nếu tập con an toàn. Trường hợp không đủ thông tin chạy đường cũ.
- [x] T1919 [US3] Chạy XLSX, SAMPLE, MIX, RECOVERY và K1–K4 trong tools/flow_check.py cùng công cụ đo. Ghi số lượt mở, nội dung CSV, marker, lỗi REQUEST_LIMIT, resample, confirm và dọn tạm vào acceptance.md.

## 019E · US4 · Quan hệ và thực thi quy tắc (P2)

- [ ] T1920 [US4] Viết ca REL và CLEAN trong tools/flow_check.py cùng tools/perf_019.py. Kiểm trọng số, null, biên lô, SQLite hai phía, khóa ghép, trùng qua lô và nhiều quy tắc trên cùng nguồn.
- [ ] T1921 [US4] Đo và tối ưu ValueIndex và _count_matches trong stream/profile.py và model.py. Giữ set trong RAM, cắt batch theo trần tham số và không làm mất trọng số khóa. Ghi số câu SQL và thời gian.
- [ ] T1922 [US4] Đo riêng _FirstKeyRows trong stream/cards.py và clean.py, thử gom khóa khi có lợi. Phải giữ dòng đầu và thứ tự quyết định trong và giữa các lô. Ghi kết quả kể cả khi giữ code nền.
- [ ] T1923 [US4] Lập trước vị trí cột và chia sẻ bảng tra tương thích trong stream/clean.py và rules.py. Giữ thứ tự quy tắc, cột tạo thêm, lỗi và kiểm tra lookup. Không chia sẻ cache giữa dry run và write.
- [ ] T1924 [US4] Đo mở lại nguồn khi xét khóa ghép tại stream/model.py và scan.py. Chỉ tích hợp phương án giảm lượt khi giữ thứ tự, ngân sách và kiểm nguồn. Chạy REL, CLEAN, K1–K8, ghi đối soát B/C, hash và số dòng trước/sau trong acceptance.md.

## 019F · Đối soát và báo cáo

- [ ] T1925 Đóng băng ứng viên, kiểm lại fingerprint và chạy tuần tự các cặp có đối chứng cho CSV-OK, F012-S/L, MEM, XLSX, SAMPLE, REL, CLEAN và MIX bằng tools/perf_019.py. Ghi số thô và SC1–SC4 trong acceptance.md.
- [ ] T1926 Chạy lại CSV-ERR, RECOVERY, smoke, K1–K10 small, K1–K4 large theo quickstart.md trên đúng ứng viên. Ghi exit code, fail và not-run theo tên. Kiểm trạng thái Git và không còn file tạm.
- [ ] T1927 Xác minh LIVE bằng workbook tổng hợp, đọc lại Excel và coordinator theo contracts/workflow-io.md. Ghi trạng thái và lý do cụ thể vào acceptance.md. Không đánh dấu nếu chỉ có mô phỏng.
- [ ] T1928 Rà độc lập IP-01–IP-10 và SC1–SC5, kiểm phạm vi diff và điểm chưa đo. Cập nhật acceptance.md và tasks.md. Chỉ cập nhật docs/current/CURRENT_STATUS.md nếu có kết quả kiểm chứng và tách được thay đổi. Báo người dùng kết luận, sai lệch và việc tiếp theo.

## Phụ thuộc và phạm vi tối thiểu

A → B → C → D → E → F. MVP kỹ thuật A + B kiểm chứng lợi ích CSV, chưa nghiệm thu cả 019. Không có task ghi song song vì các chặng dùng chung harness, sổ và tài nguyên đo. Rà soát chỉ đọc có thể thực hiện độc lập. Kết quả âm của một thử nghiệm tùy chọn phải được lưu thay vì triển khai thay đổi kém hơn. Nếu mục tiêu bắt buộc chưa đạt, giữ mở mục tương ứng.

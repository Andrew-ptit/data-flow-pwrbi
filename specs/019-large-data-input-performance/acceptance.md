# 019 · Sổ nghiệm thu và báo cáo agent

> **25/12/2026 · PASS phạm vi tích hợp 019 đến 019E theo xác nhận của chủ dự án.** Các kết quả đo, ca chưa chạy và điều kiện nghiệm thu thực tế bên dưới được giữ nguyên. [Trạng thái và lộ trình tiếp theo](../../docs/current/CURRENT_STATUS.md).

## 019E đã tích hợp và 019F bắt đầu đo · 21/12/2026 13:31 (+07)

Theo yêu cầu của chủ dự án, Codex tích hợp năm tệp `pbip_assistant/sources/stream/{model,notices,profile,cards,clean}.py` từ `power_bi_019` vào cây gốc tại HEAD `c1a15e8d5a7e`. Cả 225 tệp runtime khớp từng byte với ứng viên `4669559371b35053`. Giữ riêng bản trước E `8deaaba667cb36ef` và nền W01 `2497e7939f5e569a`. Không commit hay push.

- **T1924 đã sửa P1-C.** Trước mỗi lần đánh giá khoá ghép, `_unique_combination` ghi hết khoá đang chờ vào SQLite tạm. Báo cáo `.artifacts/s2-019/T1921.md` tại `power_bi_019` ghi nhận bộ kiểm khoá từ 4/10 lên 10/10, đối soát bổ sung đạt 72/72. Ca `REL.composite.grain` đã đạt. Các ghi chú P1-C còn mở bên dưới mô tả bản cũ.
- **Trên ứng viên trước tích hợp**, `python -B tools/flow_check.py --qa019 rel,budget,firstkey,clean` đạt 41, lỗi 0, chưa chạy 2, exit 2, 40,170 giây. `REL.budget_branch` có nhóm budget riêng. `CLEAN.multi_rule_shared_lookup` đã kiểm mô-đun, còn thiếu kiểm HTTP. `--through 8` đạt 1.183, lỗi 0, chưa chạy 3, exit 2, 225,595 giây. Ba ca K4 trên Excel thật vẫn chờ.
- **Sau tích hợp**, Python 3.13.5 nhập 171 mô-đun và chạy `--help` của CLI, webapp, coordinator thành công trong 1,85 giây. `git diff --check` đạt trên phạm vi mã tích hợp. `python -B tools/perf_019.py --self-test` đạt 76/76.
- **T1925 đang đo W02** từ 13:31:34. Lệnh `python -B -u .artifacts/parallel-017-019/runs/w02/run_w02.py` dùng harness `af01a8b8fb3366c6`, cấu hình `6844fc9035b263ec`. Mỗi trường hợp làm nóng từng bản một lần rồi đo ba cặp theo thứ tự AB, BA, AB với A là nền W01. Thư mục chạy lưu `manifest.json`, `progress.jsonl`, bản ghi từng lượt và `results.json` sau mỗi trường hợp. Trong 15 trường hợp có 5 bộ REL và 2 bộ CLEAN do trình điều phối chỉ định tệp đầu vào cho bước quét và chuẩn bị mẫu. Thời gian này không đo trực tiếp các lượt B/C. Chưa kết luận SC1–SC5.
- **T1926** chờ kiểm hồi quy sau lượt đo. **T1927–T1928** chờ thử Excel thật và rà soát độc lập theo yêu cầu chủ dự án. Chưa nghiệm thu 019.

## 019E · Bản thử trước khi sửa P1-C ngày 21/12/2026

Codex tiếp quản SS2 tại `power_bi_019`, HEAD `c1a15e8d5a7e`. Bản trước E `8deaaba667cb36ef` và nền W01 `2497e7939f5e569a` được giữ riêng. Runtime ứng viên gồm 225 tệp, fingerprint `495b5a4cf2396162`. Năm tệp khác bản trước E là `model.py`, `notices.py`, `profile.py`, `cards.py` và `clean.py`. Chưa tích hợp 019E, chưa nghiệm thu độc lập. Các số đo dưới đây là phép kiểm phát triển trên dữ liệu tổng hợp, không dùng để kết luận SC1–SC5.

- **T1920.** Bổ sung kiểm trực tiếp mô-đun trước khi sửa. Giả lập bỏ qua dòng lặp, trộn hai bộ cột trả về và đảo thứ tự quy tắc đều bị phát hiện. Bộ kiểm chính thức giữ nguyên. Kiểm nhiều quy tắc ở mức HTTP còn thiếu.
- **T1921.** Giữ cách cộng trọng số của SS2. Khi giảm giới hạn SQLite xuống 63 biến, bản SS2 ném `too many SQL variables`. Bản mới chia theo giới hạn thực tế, tối đa 900. Kết quả khớp phép tính độc lập cả với tập rỗng và lô cuối lẻ.
- **T1922.** Giữ tối đa 50.000 khoá đầu trong RAM, các khoá sau đi vào SQLite. Giữ thứ tự đọc, không đệm nguyên lô dòng. Với 100.013 lần kiểm, số câu SELECT/INSERT giảm từ 200.014 xuống 50.007. Thời gian một lượt có đếm SQL từ 583 xuống 201 ms. Chuỗi quyết định khớp từng phần tử, kể cả xung đột sau lần xuất hiện đầu, qua mốc 5.000, 50.000 và 100.000. Tệp tạm được dọn cả khi giả lập lỗi mở SQLite.
- **T1923.** Tính vị trí cột một lần trên dòng hợp lệ đầu tiên. Chỉ dùng chung ánh xạ cùng bảng nguồn, thứ tự khoá và cột trả về trong một lần gọi. Giới hạn tổng số dòng giữ lại giữa các bảng theo `LOOKUP_MAX_ROWS`. Số lượt đọc bảng tra trong fixture giảm từ 3 xuống 2 ở mỗi chế độ. Kiểm đổi thứ tự khoá, khác cột, bảng tra nhúng, thiếu cột, khoá trùng, nguồn đổi và biên 100.000/100.001. Đã xác nhận `LD_LOOKUP_NOT_UNIQUE`, `LD_SOURCE_CHANGED` và `LD_LOOKUP_TOO_LARGE`.
- **Đối soát B/C.** Cả hai bản giữ 5.004/5.006 dòng ở bảng fact, 1 dòng thiếu mã, tổng 5.033. Lượt C chạy thử và ghi khớp thống kê, giữ thứ tự và nội dung nguồn. CSV của hai bản khớp từng byte với kết quả tính độc lập. SHA-256 của fact là `22e680740a5d9f1801d7114aab45ec6814a87dfa38cb5cc41444e9ad61d46c03`, của more (4 dòng) là `26c0f3afaf1d31e5b35ab42bcdacaa2fd605649feb51d98084f425af52e86846`.
- **T1924, P1-C còn mở.** Đo bằng `scan._reopen_rows` trên CSV bốn cột có khoá hai cột. 4.999 dòng mở lại 1 lần, 247 ms, đúng cặp. 5.000 và 9.000 dòng mở lại 2 lần, 424 và 560 ms, sai thành ba cột. 12.000 dòng mở lại 2 lần, 546 ms, mất khoá. Cả 8 ca thay đổi nguồn trong phép đo đều phát hiện `LD_SOURCE_CHANGED`. Không thay đổi thuật toán khoá ghép khi chưa duyệt sửa lỗi nền. Giữ ca FAIL theo K2.h.

**Lệnh và kết quả.** Dùng Python 3.13.5, cờ `-B`. Trong worktree, import 171 module và chạy `--help` cho CLI, webapp, coordinator đạt trong 3,14 giây. `python -B tools/s2_019e_check.py T1921 T1922 T1923` đạt cả ba nhóm. Chạy thêm T1924 tái hiện lỗi nền. Dùng `FLOW_CHECK_TREE` trỏ vào worktree với harness repo gốc `af01a8b8fb3366c6`:

- `python -B tools/flow_check.py --through 8` đạt 1.183, lỗi 0, chưa chạy 3, exit 2, 248,315 giây. Chưa chạy trên Excel thật gồm `K4.excel.sheet_label`, `K4.excel.custom_property`, `K4.excel.table_created`.
- `python -B tools/flow_check.py --qa019 rel,budget,firstkey,clean` đạt 40, lỗi 1 (`REL.composite.grain`), chưa chạy 2 (`REL.budget_branch` có nhóm budget riêng và `CLEAN.multi_rule_shared_lookup` có kiểm mô-đun riêng), exit 1, 49,369 giây.
- Trong worktree, `python -B tools/s2_019_check.py --group rel,f012s` đạt 53/53, exit 0, 137,4 giây. Với cả nguồn và đích trên SQLite, số câu SQL tại model giảm từ 50.993 xuống 811 và tại notices từ 50.239 xuống 57. Kết quả quét giữ nguyên. Không dùng thời gian của phép kiểm này làm số đo chính thức.

## Tích hợp 019B–D và cấp 019E · 21/12/2026 09:07 (+07)

Chủ dự án duyệt tích hợp gộp 019B–D và giao SS2 chặng 019E sau T1920. Điều phối đã áp dụng đúng bản vá `S2-MILESTONE-01.patch` (SHA-256 `ca30c4b14dbeb0733a995d1550035a556d0d7e9cd7f1ba8eb1065216e3a81dcd`) trong cây làm việc tại HEAD `c1a15e8d5a7e` bằng `git apply --check` rồi `git apply`. Chỉ thay `sources/stream/{reader,scan,profile,notices}.py` trong `pbip_assistant`. Không commit, không push, không cấp quyền tích hợp 019E hoặc 017.

- Trước khi ghi, cây gốc trùng nền W01 `2497e7939f5e569a`. Sau khi ghi, cả 225 tệp runtime trùng từng byte với bản SS2 `8deaaba667cb36ef`. Giữ riêng `.artifacts/parallel-017-019/baseline` làm đối chứng W01 và `.artifacts/parallel-017-019/s2-8deaaba6` làm mốc trước 019E. Không dùng repo gốc đã tích hợp thay cho nền W01.
- Python 3.13.5, harness `9c27ab1cbc02af5a`. Import 171 module theo quickstart và chạy `python -B -m <module> --help` với `pbip_assistant`, `pbip_assistant.webapp`, `pbip_assistant.excel_addin_server` đạt trong 3,43 giây. `python -B tools/flow_check.py --csv019` trên cây tích hợp đạt 21/21, 0 FAIL, 0 NOT RUN, 12,621 giây. `git diff --check` trên bốn tệp không có lỗi.
- SS3 phụ trách T1920 và đối soát hai bản cô lập. SS2 chỉ sửa trong `power_bi_019` khi có bằng chứng kiểm trước code T1920 và đã kết thúc đối chiếu bản SS2. Giữ nguyên kỳ vọng K2.h đối với P1-C, không tối ưu dựa trên kết quả sai. Giữ P1-B ngoài 019.
- **Xử lý P1-C trong 019E.** Ca `REL.composite.grain` trên nền W01 tiếp tục FAIL trong `runs/qa3/baseline-rel.log`. SS3 đối chiếu bản trước E và kiểm giả thuyết bộ đệm ở mục 2.1 của `PLAN-019E.md`. Nếu xác nhận cùng lỗi trên hai bản, tách lỗi nền và giữ nguyên ca FAIL. Các phần độc lập T1921–T1923 có thể tiếp tục sau khi đủ điều kiện T1920. Chặn phần phụ thuộc P1-C ở T1924 và kết luận nghiệm thu liên quan tới khi xác minh cách sửa riêng. Nếu có sai khác mới giữa hai bản, dừng phần liên quan và báo điều phối. Chưa duyệt sửa lỗi nền trong đợt tối ưu này.
- Hồi quy đầy đủ sau tích hợp và LIVE chưa được xác nhận tại mốc này. SS3 kiểm lại K1–K10 small, K1–K4 large và ghi riêng các ca chưa chạy. 019F cần khoá ứng viên, kiểm fingerprint, chuẩn bị cửa sổ đo mới và chạy lại cả nền lẫn ứng viên với cùng harness. Không suy diễn nghiệm thu từ W01.

**Cập nhật 21/12/2026 03:40 (S3, RUN R019-20261220-01, cửa sổ W01)** · 019A đóng (T1901–T1906); 019B–D milestone kỹ thuật ACCEPT trên ứng viên S2 8deaaba667cb36ef; T1911, T1915, T1916 còn mở một phần; 019E–F NOT RUN · 16/28 task đánh dấu · SC1 0,373 / SC2 13,6× / SC3 0 sai khác / SC4 ≤1,031 cho các ca đã đo — **tiến độ milestone, chưa phải nghiệm thu 019** (019F đo lại trên ứng viên cuối). Chi tiết: `.artifacts/parallel-017-019/S3-BENCHMARK-019-01.md`, `S3-REVIEW-019-01.md`.

## Truy vết

| ID | Task | Ca kiểm | Trạng thái |
|---|---|---|---|
| IP-01 | T1901–T1906, T1925 | F012-S, F012-L, CSV-OK | Công cụ đo và nền thử có bằng chứng (019A); kết luận chờ T1925 |
| IP-02 | T1907–T1910 | CSV-OK, CSV-ERR | NOT RUN |
| IP-03 | T1911–T1913, T1915 | MEM, CSV-OK | NOT RUN |
| IP-04 | T1911, T1914–T1915 | MEM, RECOVERY | NOT RUN |
| IP-05 | T1916–T1917, T1919 | XLSX, MIX | NOT RUN |
| IP-06 | T1916, T1918–T1919 | SAMPLE, MIX, RECOVERY | NOT RUN |
| IP-07 | T1920–T1922, T1924 | REL, CLEAN | Đã đối soát trọng số và dòng đầu, đã sửa P1-C và kiểm khoá ghép, chờ rà soát độc lập |
| IP-08 | T1920, T1923–T1924 | CLEAN | Đạt kiểm mô-đun, còn ca HTTP nhiều quy tắc |
| IP-09 | T1907–T1909, T1914–T1919, T1924, T1926–T1927 | CSV-ERR, MEM, RECOVERY, LIVE | NOT RUN |
| IP-10 | T1925–T1928 | F012-S, F012-L, LIVE | NOT RUN |

## Mốc bàn giao

| Chặng | Việc | Trạng thái | Bằng chứng hoặc điểm chặn |
|---|---|---|---|
| 019A | T1901–T1906 | **PASS** (W01) | Máy yên, 0 tiến trình lạ: flow10 nền 1419 PASS / 0 FAIL / 3 NOT RUN (Excel thật, exit 2); flow4L nền 675/0/3. TimeoutError và K2.f cũ không tái hiện → do tải đồng thời của S3 (17:16–19:03), không phải lỗi sản phẩm. F012-L nền 3 cặp: trung vị total 636.517 ms (lượt nhiễm T1906 cũ không dùng) |
| 019B | T1907–T1910 | **PASS milestone** (ứng viên 8deaaba6) | 174 ca reader × khối 8/64/256 KiB khớp oracle và khớp nền từng mã/dòng; csv019 HTTP 21/21; SC2 readerMs 9.271,9 → 679,7 ms = 13,6× (3 cặp); 8 KiB 12,9×, 256 KiB 13,9× (trong nhiễu) → giữ 64 KiB. Chưa chạy E13 (5.000.001 dòng) |
| 019C | T1911–T1915 | T1912–T1914 PASS; T1911, T1915 **một phần** | MEM/MEM-X 0 sai khác; peak 0,892 / 0,749 nền (1 cặp, chỉ báo); hủy và lỗi giải mã sau spill: 0 tệp sót; temp `f012-codes` tăng (MEM-X 1,8 → 76,7 MB). Còn thiếu: RECOVERY đủ hợp đồng (đổi nguồn/đổi sheet, I/O, thiếu chỗ tạm, hết phiên), 3 cặp MEM |
| 019D | T1916–T1919 | T1917–T1919 PASS; T1916 **một phần** | XLSX-X (2 workbook trùng tên, sharedStrings, 1900/1904) 0 sai khác; LOWER hạ 2 mức 0 sai khác (SHA-256 từng CSV), prepare mở nguồn 12 → 4; LIMIT → REQUEST_LIMIT cả hai bản; K4 confirm lặp PASS (flow). Còn thiếu: hủy/đổi nguồn giữa các mức, CSV mẫu bị sửa, mức trước rất lớn (RAM `_lowered_table`, P2-1); fixture XLSX harness có công thức thiếu cache (P2-3) |
| 019E | T1920–T1924 | Đã tích hợp, chưa nghiệm thu | Ứng viên 4669559371b35053 đã sửa P1-C. Còn thiếu kiểm HTTP nhiều quy tắc dùng chung bảng tra. |
| 019F | T1925–T1928 | Đang đo W02 | Bắt đầu 13:31 ngày 21/12. Chờ hồi quy, LIVE và rà soát độc lập. |

## Nhật ký mỗi lượt

Một dòng cho từng lượt và biến thể, không ghi đè lần hỏng. Bổ sung vào cuối sổ theo ngày. Ghi lệnh, mã thoát, môi trường, CPU, bộ nhớ tạm, lượt mở, câu SQL và lý do số đo null ở ghi chú kèm từng nhóm.

| Chặng, ca, cặp | Bản, HEAD, fingerprint | scan ms | prepare ms | reader ms | worker peak bytes | Diff | Kết quả và tham chiếu |
|---|---|---:|---:|---:|---:|---:|---|
| 019A T1906 CSV-OK thử | baseline, c1a15e8, rt 2497e793, fx 6371157c | 60.096,7 | 22.863,4 | 21.747,3 | 65.224.704 | — | ok, A/A nền |
| 019A T1906 CSV-OK thử | candidate (A/A), c1a15e8, rt 2497e793, fx 6371157c | 57.456,9 | 23.587,1 | 18.066,9 | 62.656.512 | 0 | ok |
| 019A T1906 F012-S thử | baseline, c1a15e8, rt 2497e793, fx 9fbc9114 | 54.118,8 | 20.872,6 | — | 101.548.032 | — | ok |
| 019A T1906 F012-S thử | candidate (A/A), c1a15e8, rt 2497e793, fx 9fbc9114 | 53.033,1 | 19.928,1 | — | 100.843.520 | 0 | ok |
| 019A T1906 F012-L thử | baseline, c1a15e8, rt 2497e793, fx c15e4586 | 1.227.953,1 | 279.125,4 | — | 139.366.400 | — | **CÓ THỂ NHIỄM** (S1 chạy kiểm + 2 lượt F012-S lúc 19:15–19:33 trong lượt 19:12:27–19:37:37). Giữ số gốc, không dùng làm nền nghiệm thu/mẫu số SC1. Chú thích: runs/t1906-annotations.json |
| 019A T1906 F012-S chẩn đoán | baseline, rt 2497e793 | (không so sánh) | (không so sánh) | — | 101.744.640 | — | mở nguồn: detect 1, scan 2, prepare 1 mỗi tệp; SQLite 5 kết nối, 250.039 câu trong scan |

Ghi chú 019A: lệnh `py -B tools/perf_019.py --case <ca> --variant <bản> --pair 0 --record runs/t1906-trial.jsonl`, exit 0 cả 6 lượt; Python 3.13.5, SQLite 3.49.1, Windows 11 AMD64, cùng máy, tuần tự. Hai biến thể cùng runtime FP nên đây là A/A đo nhiễu (totalMs 2,3–2,7 %, readerMs 17 %); cùng biến thể F012-S ở hai thời điểm lệch 22 %. tempPeakBytes F012-L 233.243.481 (SQLite tạm + mẫu), 0 byte còn lại sau lượt. excelWriteMs/httpMs null: mô phỏng, không có Excel thật/HTTP. Số chi tiết, CPU và chu kỳ mẫu 50 ms trong `.artifacts/parallel-017-019/runs/t1906-*.jsonl`; báo cáo `.artifacts/parallel-017-019/S3-QA.md`. Chỉ số tổng hợp, không có giá trị ô hay đường dẫn. Không dùng 485,6 s.

| 019A W01 F012-L 3 cặp | nền 2497e793 / ứng viên 8deaaba6, harness 8b23062f | 478.133 / 220.685 | 158.384 / 17.301 | — | 142.462.976 / 144.429.056 | 0 | total 0,373 (SC1) · runs/w01-bench.jsonl |
| 019B W01 CSV-OK 3 cặp | như trên | 27.823 / 11.999 | 9.594 / 1.408 | 9.272 / 680 | 64.143.360 / 66.162.688 | 0 | SC2 13,6× |
| 019A–D W01 F012-S 3 cặp | như trên | 22.307 / 9.924 | 8.349 / 1.084 | — | 102.060.032 / 103.555.072 | 0 | total 0,355 |
| W01 MEM / MEM-X / SAMPLE / MIX 1 cặp | như trên | xem S3-BENCHMARK-019-01 §2 | | | peak ratio 0,892 / 0,749 / 1,018 / 1,004 | 0 | chỉ báo |

| QA sau W01 (21/12) | nền 2497e793, harness aafb77d3 | — | — | — | — | — | `flow_check --qa019`: recovery 16/0/1 (T1911), xlsx 12/0/0 + sample 9/0/0 (T1916), rel 13/1/1 (T1920 viết trước; FAIL nền P1-C grain ghép ≥5.000/12.000 dòng), clean NOT RUN · S3-QA.md §13 |

| QA 21/12 §14 | nền 2497e793 + bản sao S2 8deaaba6, harness 9c27ab1c | — | — | — | — | 0 khác biệt giữa hai bản | `--qa019` recovery 16/0/1, xlsx 12/0/0, sample 9/0/0, rel 13/1/1, budget 4/0/0, clean 22/0/1 (cả hai bản). FAIL chung `REL.composite.grain` = lỗi nền P1-C (`model._unique_combination` kiểm trước flush), sửa tối thiểu đề xuất, chưa áp · S3-QA.md §14 |

| QA 21/12 §15 | nền 2497e793 cô lập; gốc tích hợp 8deaaba6; harness 9c27ab1c | — | — | — | — | — | Đính chính INCIDENT 09:07 (tích hợp có phê duyệt, giữ). Oracle bắt lỗi cố ý REL (+1) và CLEAN (bỏ dòng); ngân sách chưa chứng minh độ nhạy. T1921 sẵn sàng; T1922–T1923 chưa đủ ca; T1924 khóa ghép chặn bởi P1-C · S3-QA.md §15 |

| Hồi quy sau tích hợp 21/12 | gốc 8deaaba6, harness 9c27ab1c | — | — | — | — | — | flow10 1419/0/3 (307 s), flow4L 675/0/3 (1.245 s); NOT RUN = K4.excel.* (Excel thật); giống nền W01 |

## Quyết định cuối

| Mốc | Điều kiện | Kết quả |
|---|---|---|
| SC1 | F012-L, tỷ lệ trung vị tổng ≤ 0,50 | Tiến độ B–D: 0,373 (W01, 3 cặp). Chốt ở 019F |
| SC2 | CSV-OK, tỷ lệ tốc độ ≥ 5 | 13,6× (W01, 3 cặp). Chốt ở 019F |
| SC3 | 0 sai khác ngữ nghĩa, lỗi và kết quả xác định | 0 ở mọi ca đã đo (B–D); REL/CLEAN chưa có |
| SC4 | RAM từng ca ≤ 1,10 lần nền, spill có giới hạn, dọn sạch | ≤ 1,031 ở mọi ca đã đo; dọn sạch; `_lowered_table` mức trước rất lớn NOT RUN |
| SC5 | K1–K10, K1–K4 large, smoke và LIVE được rà độc lập | Hồi quy 0 FAIL (nền và ứng viên); LIVE NOT RUN |

### LIVE · Bản sao tổng hợp trong Excel Desktop

- [ ] Ghi môi trường, phiên bản, fingerprint, định dạng ngày, danh sách bảng và số dòng mong đợi.
- [ ] Chọn nhiều sheet, bỏ chọn một sheet, quét, hủy và chạy lại. Xác minh tiến độ và không đổi nguồn.
- [ ] Chuẩn bị và ghi mẫu, đọc lại Table, header, nhãn, marker, số dòng và tên sau xử lý trùng.
- [ ] Kiểm confirm, mất phản hồi và gửi lại, không nhập hai lần, dọn workspace, chặn AF_SAMPLE_SOURCE.
- [ ] Kiểm đường B/C trên nguồn đầy đủ, đối soát sau chạy thử và xuất, không tự Save hoặc dùng workbook của người dùng.
- [ ] Báo riêng thời gian ghi thật và trạng thái coordinator, mọi lỗi và phần chưa chạy. Không suy diễn trạng thái Power BI Desktop.

Không ghi PASS nếu chưa có bằng chứng. Khi chốt, ghi người kiểm, phiên bản cuối, quyết định từng SC, điều kiện còn thiếu và việc tiếp theo. Không dùng sổ này thay trạng thái phát hành trong docs/current/CURRENT_STATUS.md.

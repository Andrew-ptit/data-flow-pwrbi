# Tasks: 012 · Dữ liệu lớn — đợt 0 và đợt 1 (bước 1–4)

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/workflow-io.md](contracts/workflow-io.md), [quickstart.md](quickstart.md) · **Bàn giao**: [HANDOFF.md](HANDOFF.md) · **Bằng chứng**: `acceptance.md` (tạo ở T001)

**Phạm vi**: đợt 0 (đo và gỡ điểm mù) và đợt 1 (bước 1–4 của hành trình). Bước 5–10 chưa có task; cần plan riêng (plan mục 7).

**Kiểm**: không có unit test (yêu cầu của chủ repo). Mỗi bước có một mức kiểm K1–K4 trong `tools/flow_check.py`; mức của bước được viết **trước** code của bước và phải `FAIL` trước khi làm. Xong bước N thì chạy `py tools/flow_check.py --through N`, tức là chạy lại mọi bước 1..N.

**Tổ chức**: spec không có user story đánh số; mỗi bước của hành trình (spec mục 2) là một story: US1 = bước 1, US2 = bước 2, US3 = bước 3, US4 = bước 4. Các story nối tiếp nhau, không độc lập: bước sau cần đầu ra của bước trước.

## Format: `[ID] [P?] [Story] Mô tả kèm đường dẫn`

- **[P]**: làm song song được (khác file, không phụ thuộc task chưa xong)
- "Hợp đồng" = `contracts/workflow-io.md`; "research Bn/Cn" = mục trong `research.md`

## Quy ước chung

- Đọc `AGENTS.md` và `HANDOFF.md` trước. Chỉ sửa file nêu trong task.
- Giá trị mong đợi chỉ lấy từ `expected.json` do `tools/make_f012.py` tính, hoặc từ quy tắc trong hợp đồng do `flow_check.py` tự tính lại. Hai file trong `tools/` không được import `pbip_assistant.sources.stream`.
- File nguồn chỉ đọc. Không log, không trả về giá trị ô hay đường dẫn tuyệt đối.
- Không sửa luồng nhập đầy đủ hiện có ngoài T026. Không nới giới hạn 64 MB / 128 MB / 100.000 dòng của luồng đó. Không tạo lại `tests/`.
- Mỗi task xong ghi một dòng vào `acceptance.md`: ID, lệnh, commit, số `PASS` / `FAIL` / `NOT RUN`, thời gian. Phần chỉ Excel thật mới kiểm được ghi `Not run` hoặc `Blocked` kèm lý do.

## Điều kiện dừng (mọi task)

1. Một mức kiểm thấp hơn đang `PASS` chuyển thành `FAIL`.
2. Cần đổi hợp đồng, đổi một quyết định LD-D, hoặc sửa file ngoài task.
3. `dataProfile` / `dataModel` lệch bộ đo hiện có ở một trường chưa được liệt kê trong hợp đồng.
4. Số đo của đợt 0 trái với giả định của research (B3, B4, B7).
5. Không chắc thao tác có ghi vào file nguồn, vào workbook người dùng, hoặc gửi dữ liệu ra ngoài.

Khi dừng: không commit phần dở; ghi lại việc đang làm, lệnh và output nguyên văn, câu hỏi cụ thể vào `acceptance.md`.

---

## Phase 1: Setup — bộ dữ liệu kiểm và khung kiểm

- [ ] T001 Tạo `specs/012-large-data-sample-rules/acceptance.md` với bảng bằng chứng (cột: Task, Lệnh, Commit, PASS/FAIL/NOT RUN, Thời gian, Ghi chú) và một dòng cho mỗi task T002–T034.
- [ ] T002 Viết `tools/make_f012.py` theo hợp đồng mục 0: tham số `--scale small|large`, `--out <thư mục>`, `--seed` (mặc định cố định). Sinh `ban_hang.csv`, `khach_hang.csv`, `san_pham.xlsx` (XLSX viết bằng `zipfile`, không thêm thư viện) với đúng cột và đúng số lượng lỗi cài sẵn của `F012-S` (48 dòng lặp = 36 giống hệt + 12 khác `Doanh_thu`; 120 `Ma_khach` trống; ngày 72.000 / 8.000; 30 `Kenh_ban`; `Vung` 9.000 / 1.200 / 800 / 8.000 / 11.000), và `F012-L` cùng loại lỗi ở 2.000.000 / 40.000 / 800 dòng. Ghi `expected.json` (số dòng, số giá trị khác nhau, dòng lặp, tỷ lệ khớp mã, tổng `Doanh_thu` và `So_luong` dạng chuỗi thập phân, hash SHA-256 của từng file). Bộ tạo tự khẳng định bốn điều kiện cuối mục 0 và dừng nếu sai. Chạy hai lần cùng seed phải cho file giống hệt từng byte.
- [ ] T003 Viết khung `tools/flow_check.py`: tham số `--through N` (1–4) và `--scale small|large`; sinh fixture vào thư mục tạm bằng `make_f012`; dựng coordinator riêng ở cổng tạm bằng `create_server`, lấy token qua `/api/bootstrap`; hàm gọi HTTP; in mỗi khẳng định một dòng `PASS` / `FAIL` (kèm mong đợi và nhận được) / `NOT RUN` (kèm lý do); dòng tổng kết `through= pass= fail= not_run= elapsed=`; mã thoát khác 0 khi có `FAIL`; cuối cùng kiểm hash ba file nguồn bằng `expected.json`, tắt coordinator, xoá thư mục tạm.

**Checkpoint**: `py tools/make_f012.py --scale small --out <tmp>` chạy được; `py tools/flow_check.py --through 1` chạy và báo `FAIL` (chưa có lệnh nào).

---

## Phase 2: Foundational — đợt 0 và nền dùng chung

**Chặn mọi story.** T004 độc lập với phần còn lại.

- [ ] T004 [P] Việc 0.1: tìm nguyên nhân "Không thể đọc lựa chọn hiện tại". Trong `pbip_assistant/excel_addin/taskpane.js` (dòng 161), giữ câu thân thiện nhưng gắn thêm `error.path` và `error.detail` thật vào lỗi và ghi ra console (không ghi giá trị ô). Lặp lại thao tác tick 5 file CSV tổng hợp qua các lệnh `/api/preparation/*` bằng HTTP; ghi vào `acceptance.md` lệnh nào từ chối, trường nào, vì sao. Sửa nếu lỗi nằm trong task pane; nếu nằm ở server thì báo cáo kèm bằng chứng, không sửa.
- [ ] T005 Viết `pbip_assistant/sources/stream/__init__.py` và `pbip_assistant/sources/stream/reader.py` (research B2, B3, B11): hằng số giới hạn LD-D22 (512 MiB mỗi file, 1 GiB cả bộ, 5.000.000 dòng mỗi bảng, 512 cột, 10.000 ký tự mỗi ô); `detect_reading(path)` đọc tối đa 1 MiB đầu của CSV và dùng lại `_select_encoding` / `_delimiter_shape` của `pbip_assistant/sources/csv_source.py`, hoặc liệt kê sheet có dữ liệu của XLSX; `iter_rows(path, reading)` sinh tiêu đề và các dòng theo luồng cho CSV (giải mã tăng dần, `csv.reader`) và cho XLSX (dùng lại phần phân tích ô của `pbip_assistant/sources/xlsx.py`, không giới hạn 100.000 dòng), báo số byte đã đọc; lỗi giải mã giữa file nêu tên file và số dòng. Không nạp cả file.
- [ ] T006 Việc 0.3: sinh một XLSX tổng hợp khoảng 150 MB, đo `iter_rows` của `pbip_assistant/sources/stream/reader.py` (thời gian, bộ nhớ đỉnh, kích thước bảng chữ dùng chung). Ghi số đo vào `acceptance.md`; ghi ngưỡng từ chối bảng chữ dùng chung vào `research.md` mục B3 và thành hằng số trong `reader.py`.
- [ ] T007 [P] Viết `pbip_assistant/coordinator/jobs.py` (research B6, data-model "ScanJob"): `JobRegistry` mỗi phiên tối đa một việc; việc chạy trong luồng riêng và giữ một `SessionJob` tới khi kết thúc; trạng thái `queued → running → done | cancelled | failed`; trường tiến trình `currentFile`, `fileIndex`, `fileCount`, `rowsRead`, `bytesRead`, `bytesTotal`; cờ huỷ; `cancelled` và `failed` bỏ kết quả dở; `error` chỉ gồm `code`, tên file, số dòng; dọn việc khi phiên đóng.
- [ ] T008 Tạo `pbip_assistant/coordinator/endpoints/large.py` với lớp `LargeEndpoints` và hàm trả lỗi chung; đăng ký trong `pbip_assistant/coordinator/server.py`: thêm lớp vào handler, thêm các đường `/api/large/*` của hợp đồng bước 1–4 vào `POST_ENDPOINTS` (mỗi đường trả 501 cho tới khi story của nó làm xong), tạo `JobRegistry` trong app và đóng nó khi phiên đóng. Chưa công bố năng lực nào.

**Checkpoint**: coordinator khởi động; mọi đường `/api/large/*` trả 501; `py -B -c "import pbip_assistant.sources.stream.reader, pbip_assistant.coordinator.jobs"` chạy được.

---

## Phase 3: US1 — Bước 1 · Chọn nguồn và trả lời về định dạng

**Goal**: người dùng tick file; máy trả danh sách file kèm cách đọc, và hỏi hết những gì không tự quyết được trước khi đọc (LD-D13, LD-FR02).

**Kiểm độc lập**: `py tools/flow_check.py --through 1` toàn `PASS`.

- [ ] T009 [US1] Viết mức **K1** trong `tools/flow_check.py` đúng đoạn "Kiểm K1" của hợp đồng: ba file được nhận; bảng mã và dấu phân cách bằng `expected.json`; `questions` rỗng và `ready` đúng; một CSV thêm vào có cả `;` và `,` hợp lý cho đúng một câu hỏi `delimiter` và `ready` sau khi trả lời; file ngoài thư mục trả `LD_SOURCE_OUTSIDE`; file `.txt` trả `LD_SOURCE_UNSUPPORTED`. Chạy và xác nhận `FAIL`.
- [ ] T010 [US1] Trong `pbip_assistant/coordinator/endpoints/large.py`: lệnh `POST /api/large/select` và `POST /api/large/reading` theo hợp đồng bước 1 và thực thể `SourceSelection` (`selectionId`; `files[]` gồm `fileId`, `name`, `kind`, `bytes`, `reading`, `tableName`; `questions[]` loại `delimiter` / `sheet` / `tableName`; `ready`). Thư mục gốc lấy từ thư mục đã chọn của phiên (`remember_picked_folder` hiện có); kiểm file nằm trong thư mục gốc, không qua reparse point, đúng đuôi, trong giới hạn LD-D22; `fileId` suy từ đường dẫn tương đối và `stamp`; tên bảng không trùng. Mã lỗi: `LD_SOURCE_OUTSIDE`, `LD_SOURCE_UNSUPPORTED`, `LD_SOURCE_LIMIT`, `LD_SOURCE_UNREADABLE`. Phản hồi không có đường dẫn tuyệt đối.
- [ ] T011 [US1] Chạy `py tools/flow_check.py --through 1`; mọi dòng `PASS`; ghi kết quả vào `specs/012-large-data-sample-rules/acceptance.md`.

**Checkpoint**: K1 đạt.

---

## Phase 4: US2 — Bước 2 · Lượt đọc A: hồ sơ, khoá, dòng lặp, kế hoạch mẫu

**Goal**: một lần bấm đọc mọi file theo luồng, có tiến trình và huỷ; ra `dataProfile`, `dataModel`, `duplicateKeys`, `samplePlan` đo trên toàn bộ file (LD-FR01, FR03–FR08, LD-D19, LD-D20).

**Kiểm độc lập**: `py tools/flow_check.py --through 2` toàn `PASS` (gồm K1).

- [ ] T012 [US2] Viết mức **K2** trong `tools/flow_check.py` đúng đoạn "Kiểm K2" của hợp đồng: (a) so từng trường `dataProfile` / `dataModel` với `build_data_profile` + `build_data_model` hiện có trên lát 20.000 dòng `ban_hang`; (b) trên `F012-S` đủ cỡ: 80.000 dòng, 79.952 mã giao dịch, `duplicateKeys` 36 giống hệt và 12 khác nội dung, `Ma_khach` trống 120, `Kenh_ban` 30 giá trị, ngày 72.000 / 8.000, khớp `Ma_khach` 79.880 / 80.000, khớp `SKU` 80.000 / 80.000; (c) `samplePlan` bằng kết quả do `flow_check.py` tự tính từ quy tắc chọn mẫu của hợp đồng (cân nặng, `B` = 2 MiB, ngưỡng vào đủ 25%, `u(khoá)`, thang ngưỡng); (d) chạy hai lần giống hệt trừ `scanId`; (e) huỷ sau 10.000 dòng cho `cancelled`, `scan/result` trả `LD_JOB_NOT_DONE`, bắt đầu lại được; (f) `scan/status` trả lời dưới 1 giây và `rowsRead` không giảm. Chạy và xác nhận `FAIL`.
- [ ] T013 [US2] Viết `pbip_assistant/sources/stream/profile.py` (research B4, B5): bộ đếm theo cột trong một lượt (ô có giá trị, ô trống, kiểu theo `cell_kind`, số giá trị khác nhau, nhỏ nhất, lớn nhất, top giá trị, dạng ngày và số theo `assistant_cells`, biến thể cách viết); bộ đếm giá trị giữ tới 50.000 giá trị rồi chuyển sang tập hash 64 bit; cột gần-khoá theo hợp đồng bước 2 (cột chữ, không ô trống, từ 99% tới dưới 100% giá trị khác nhau; bỏ từ điển của cột khi tỷ lệ lặp vượt 1% sau 10.000 dòng) với từ điển `hash khoá → hash dòng` để tách `identicalRows` / `conflictingRows` và tối đa 3 `exampleRows`; dựng `dataProfile` theo hợp đồng 006 với `scope = "full"` và các phát hiện hiện có. Không giữ dòng nào.
- [ ] T014 [US2] Việc 0.4: chạy `pbip_assistant/sources/stream/profile.py` trên `ban_hang.csv` của `F012-L`, đo bộ nhớ đỉnh và thời gian; ghi `acceptance.md`. Nếu số đo trái giả định của research B4 thì dừng theo điều kiện dừng 4 và đề xuất phương án file tạm trước khi làm tiếp.
- [ ] T015 [P] [US2] Viết `pbip_assistant/sources/stream/model.py`: từ các bộ đếm của T013 dựng `dataModel` theo hợp đồng 007 (khoá tới 3 cột như `find_grain`, quan hệ và tỷ lệ khớp đo trên mọi dòng với tập khoá đích đầy đủ, cảnh báo, loại bảng, `dataModelHash`). Trên dữ liệu nhỏ phải bằng từng trường với `build_data_model` hiện có; trường nào không thể bằng thì ghi vào hợp đồng bước 2 trước khi tiếp tục. Không tạo `understandHash` hay `modelView`.
- [ ] T016 [P] [US2] Viết `pbip_assistant/sources/stream/sample.py` (research B7, B8; hợp đồng bước 2 "Quy tắc chọn mẫu"): chuẩn hoá khoá (bỏ khoảng trắng đầu cuối, gộp khoảng trắng, `casefold`); `u(khoá)` = 8 byte đầu của SHA-256 chia 2^64; cân nặng bảng = byte UTF-8 của JSON thuần; `B` = 2 MiB cho cả lần ghi; bảng vào đủ khi cân nặng không quá 25% của `B`; khoá mặc định = khoá của bảng danh mục nhiều dòng nhất có mặt ở mọi bảng được lấy mẫu; thang ngưỡng `1, 1/2, 1/5, …, 1/10000`, hạ bậc ngay trong lượt đọc và loại dòng `u ≥ t`; mọi bảng mẫu chung một `t`; dòng khoá trống không vào mẫu; tối đa 3 dòng ví dụ mỗi loại phát hiện ở khối riêng. Trả `SamplePlan` (`budgetBytes`, `key`, `threshold`, `lowered`, `tables[]`).
- [ ] T017 [US2] Viết `pbip_assistant/sources/stream/scan.py`: chạy lượt A cho một `SourceSelection` (đọc mỗi file một lần, đẩy dòng vào `profile`, `model`, `sample`), cập nhật tiến trình và kiểm cờ huỷ sau mỗi 5.000 dòng, kiểm `stamp` và hash file sau khi đọc (`LD_SOURCE_CHANGED`), tính `sourceSetHash`, ghi `passA` (`elapsedSeconds`, `peakMemoryBytes`), trả `ScanResult`.
- [ ] T018 [US2] Trong `pbip_assistant/coordinator/endpoints/large.py`: `POST /api/large/scan/start`, `scan/status`, `scan/cancel`, `scan/result` theo hợp đồng bước 2, chạy `scan.py` qua `JobRegistry`. Mã lỗi: `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `LD_SOURCE_CHANGED`, `LD_SOURCE_LIMIT`, `LD_DECODE_FAILED`. `scan/start` chỉ nhận `selectionId` đang `ready`.
- [ ] T019 [US2] Chạy `py tools/flow_check.py --through 2`; mọi dòng `PASS`; ghi kết quả vào `specs/012-large-data-sample-rules/acceptance.md`.

**Checkpoint**: K1–K2 đạt.

---

## Phase 5: US3 — Bước 3 · Phát hiện và quyết định dòng lặp

**Goal**: đọc xong mới liệt kê phát hiện về cấu trúc; dòng lặp khoá là quyết định của người dùng, máy chỉ đề xuất bỏ dòng giống hệt (LD-D04, LD-FR14).

**Kiểm độc lập**: `py tools/flow_check.py --through 3` toàn `PASS` (gồm K1–K2).

- [ ] T020 [US3] Viết mức **K3** trong `tools/flow_check.py` đúng đoạn "Kiểm K3": trước quyết định không số dòng nào đổi; `drop_identical` cho `rowsAfter` = 79.964; `keep_all` cho 80.000; lựa chọn khác bị từ chối `INVALID_REQUEST`. Chạy và xác nhận `FAIL`.
- [ ] T021 [US3] Trong `pbip_assistant/coordinator/endpoints/large.py`: `POST /api/large/duplicate-decision` với `{scanId, tableId, choice}`; `choice` chỉ nhận `drop_identical` hoặc `keep_all`; trả `rowsAfter`; lưu `DuplicateDecision` gắn với `scanId`; đổi quyết định thay quyết định cũ. `scanId` cũ hoặc sai trả `LD_JOB_UNKNOWN`.
- [ ] T022 [US3] Chạy `py tools/flow_check.py --through 3`; mọi dòng `PASS`; ghi kết quả vào `specs/012-large-data-sample-rules/acceptance.md`.

**Checkpoint**: K1–K3 đạt.

---

## Phase 6: US4 — Bước 4 · Mẫu vào Excel và khoá sheet mẫu

**Goal**: bảng nhỏ vào đủ, bảng lớn vào mẫu theo khách; sheet mẫu có nhãn và dấu; trợ lý từ chối sheet mẫu làm nguồn tính (LD-D01–D03, D07, D14, D21; LD-FR09–FR11).

**Kiểm độc lập**: `py tools/flow_check.py --through 4` toàn `PASS` (gồm K1–K3); phần Excel thật theo quickstart mục 4.

- [ ] T023 [US4] Viết mức **K4** trong `tools/flow_check.py` đúng đoạn "Kiểm K4": mỗi bảng mẫu chứa đúng và đủ các dòng có `u(Ma_khach) < t`; mọi `Ma_khach` của mẫu `ban_hang` có trong mẫu `khach_hang`; `san_pham` đủ 40 dòng và `marker` là `null`; tổng cân nặng không quá `B`; dòng ví dụ chỉ nằm ở khối `examples`; gửi một bảng mẫu qua `/api/assistant/ingest` (có `sampleMarker`, rồi không có nhưng đúng nội dung) đều trả `AF_SAMPLE_SOURCE`; gửi `san_pham` được nhận; sau `sample/confirm` thư mục tạm của mẫu không còn; các điểm Excel thật in `NOT RUN`. Chạy và xác nhận `FAIL`.
- [ ] T024 [US4] Trong `pbip_assistant/sources/stream/sample.py`: ghi mỗi bảng (vào đủ hoặc mẫu) và khối ví dụ thành file CSV UTF-8 trong một thư mục tạm lấy từ `TempWorkspaceManager` của coordinator; tính `contentHash` của mỗi bảng theo đúng công thức `canonical_hash({"header", "rows"})` mà `add_open_workbook` dùng; dựng `sheetName` (`Mẫu · <bảng>` cho bảng mẫu), `marker` (`LocalDataCopilotSample`, `v1:<sampleId>:<tableId>`) và `label` ("Mẫu: N trong M dòng · lấy theo <khoá>, <ngưỡng>").
- [ ] T025 [US4] Trong `pbip_assistant/coordinator/endpoints/large.py`: `POST /api/large/sample/prepare` (trả `sampleId`, `sheets[]`, `examples`, `importItems` dùng được với đường nhập `/api/preparation/*` hiện có), `sample/confirm` (`prepared → written`, xoá thư mục tạm), `sample/resample` với `{scanId, key}` (chạy lại lượt A cho các bảng mẫu qua `JobRegistry`). Nếu gói chuyển thật của đường nhập vượt 8 MiB thì hạ `t` một bậc, dựng lại và tăng `samplePlan.lowered`. Giữ `contentHash` của mọi bảng mẫu suốt đời tiến trình.
- [ ] T026 [US4] Trong `pbip_assistant/sources/assistant_ingest.py` (`add_workbook_selection`) và `pbip_assistant/sources/assistant_session.py` (đường `ingest` cho nguồn workbook): từ chối với `AF_SAMPLE_SOURCE` khi payload có `sampleMarker`, hoặc khi hash nội dung trùng một `contentHash` do tiến trình này tạo; thông báo nêu đây là mẫu và con số phải tính trên file gốc. Thêm mã vào bảng trạng thái lỗi của `pbip_assistant/coordinator/server.py` (409). Bảng không phải mẫu phải được nhận như cũ.
- [ ] T027 [US4] Chạy `py tools/flow_check.py --through 4`; mọi dòng `PASS` trừ các dòng `NOT RUN` của Excel thật; ghi kết quả vào `specs/012-large-data-sample-rules/acceptance.md`.

**Checkpoint**: K1–K4 đạt qua HTTP. Chưa có giao diện.

---

## Phase 7: Giao diện, quy mô, tài liệu

- [ ] T028 Viết `pbip_assistant/excel_addin/large_flow.js` (script cổ điển, dùng `textContent`): chọn file trong thư mục đã chọn và gọi `select` / `reading`; nút đọc gọi `scan/start`, hỏi `scan/status` định kỳ, hiện tên file và số dòng, nút huỷ gọi `scan/cancel`; danh sách phát hiện về cấu trúc từ `scan/result` (bảng, khoá, quan hệ, cột nhiều dạng); mục dòng lặp với đúng ba lựa chọn của hợp đồng bước 3; nút ghi mẫu gọi `sample/prepare`, chạy đường nhập hiện có với `importItems`, rồi `sample/confirm`; nút lấy mẫu lại.
- [ ] T029 Nối giao diện: thêm vùng và thẻ `<script>` cho `large_flow.js` trong `pbip_assistant/excel_addin/taskpane.html` (đúng thứ tự nạp), thêm file vào danh sách cho phép phục vụ tĩnh của `pbip_assistant/coordinator/server.py`, điểm vào ở bước Nguồn trong `pbip_assistant/excel_addin/taskpane.js`, đọc năng lực `largeDataV1` trong `pbip_assistant/excel_addin/taskpane_core.js`; công bố `largeDataV1: true` ở bootstrap của `server.py`. Không có năng lực thì không hiện điểm vào.
- [ ] T030 Trong `pbip_assistant/excel_addin/preparation_runtime.js`: sau khi nhập một sheet có `marker`, gắn thuộc tính tuỳ biến `LocalDataCopilotSample` lên worksheet và ghi `label` vào dòng ghi chú phía trên bảng. Trong đường đọc vùng chọn làm nguồn cho trợ lý (`readSelection` / `readWorkbookSources`): đọc thuộc tính này; có thì không gửi dữ liệu và hiện thông báo của hợp đồng bước 4; mọi payload gửi từ sheet có dấu phải kèm `sampleMarker`.
- [ ] T031 Kiểm tay trên Excel thật theo `specs/012-large-data-sample-rules/quickstart.md` mục 4 (năm dòng của bảng). Ghi từng dòng vào `acceptance.md` là đạt, không đạt, hoặc `Blocked` kèm lý do chính xác. Cần chủ repo sideload manifest và khởi động lại coordinator.
- [ ] T032 Việc 0.5: đo trần ghi vào Excel thật bằng cách nhập theo bậc; ghi số byte gói và số dòng ở bậc cuối còn đạt vào `acceptance.md`; sửa hằng số `B` trong `pbip_assistant/sources/stream/sample.py`, `tools/flow_check.py` và hợp đồng bước 2 nếu số đo khác 2 MiB. Không chạy được thì ghi `Blocked`.
- [ ] T033 Thêm `--scale large` vào `tools/flow_check.py`: chạy K1–K4 trên `F012-L`, in thời gian và bộ nhớ đỉnh của lượt A; ghi mốc vào `acceptance.md`. Không có ngưỡng đạt hay trượt về thời gian (LD-D06).
- [ ] T034 Tài liệu: `docs/current/CURRENT_STATUS.md` (kết quả K1–K4, mốc quy mô, phần `Not run`), `docs/current/ARCHITECTURE.md` (gói `sources/stream`, `coordinator/jobs.py`, việc chạy nền), `docs/current/ASSISTANT_FLOW_SPEC.md` (điểm vào và bước 1–4), `AGENTS.md` (giới hạn LD-D22 của luồng mới; lệnh `tools/flow_check.py`), `README.md` (lệnh kiểm). Chạy lại `py tools/flow_check.py --through 4` lần cuối và ghi kết quả.

---

## Phụ thuộc và thứ tự

```text
T001 ─ T002 ─ T003
T004 (độc lập)
T005 ─ T006
T007 ─ T008 (T008 cần T005)
US1: T009 ─ T010 ─ T011
US2: T012 ─ T013 ─ T014 ─┬ T015 ┬─ T017 ─ T018 ─ T019
                          └ T016 ┘
US3: T020 ─ T021 ─ T022
US4: T023 ─ T024 ─ T025 ─ T026 ─ T027
UI : T028 ─ T029 ─ T030 ─ T031 ; T032 ; T033 ; T034 (sau cùng)
```

- Phase 1 và Phase 2 chặn mọi story. Các story đi nối tiếp: US1 → US2 → US3 → US4.
- Song song được: T004 với mọi thứ; T007 với T005–T006; T015 với T016 (sau T014); T028 bắt đầu được sau T022 nhưng chỉ nối xong sau T027.
- T006 và T014 là hai điểm đo có thể buộc sửa research và hợp đồng; nếu vậy thì sửa tài liệu trước khi làm task kế tiếp.
- T031 và T032 cần Excel thật và chủ repo; không chặn T033–T034, nhưng nếu chưa làm thì kết quả phải ghi `Not run` hoặc `Blocked`.

## Chiến lược

1. **Mốc nhỏ nhất dùng được**: T001–T019. Khi K2 đạt, bộ nguồn lớn đã đọc và đo được qua HTTP, dù chưa có giao diện.
2. Thêm US3 và US4 để có quyết định dòng lặp và mẫu; K4 đạt là xong phần máy của đợt 1.
3. Giao diện và kiểm Excel thật sau cùng.
4. Sau mỗi story: chạy `--through N`, ghi `acceptance.md`, rồi mới sang story sau.

# Tasks: 015 · Một lối vào cho dữ liệu từ thư mục

**Vào**: [spec](spec.md), [plan](plan.md), [hợp đồng](contracts/workflow-io.md). **Lệnh kiểm**: `py -B tools/flow_check.py --through 10`.

Chưa giao việc khi chặng 014E chưa `ACCEPT`. Thứ tự đã chốt: 015 trước 014F. Trần ghi vào Excel giữ nguyên trong đợt này (nâng trần là đợt 016).

## Quy ước chung

- Đọc `AGENTS.md`, spec, plan và hợp đồng trước. Chỉ sửa file nêu trong task, cộng `acceptance.md`.
- Giá trị mong đợi do `flow_check.py` tự tính bằng code độc lập với sản phẩm. `tools/` không import `pbip_assistant.sources.stream` hay `pbip_assistant.powerbi.live`. Fixture mới do `flow_check.py` tự dựng trong thư mục tạm, dữ liệu tổng hợp; không sửa hai bộ tạo fixture `F012-S` / `F012-L`.
- Khẳng định viết trước code, chạy cho ra `FAIL`, commit, rồi mới viết code.
- Không sửa phép kiểm cho khớp code. Sửa một khẳng định đã commit là commit riêng `T3xx: correct <tên>`, lý do ghi sổ trước.
- Không hạ, bỏ, nới khẳng định K1–K10. Phản hồi của mọi lệnh hiện có không đổi ngoài đúng các bổ sung của hợp đồng 015.
- File nguồn chỉ đọc. Không thêm đường AI, không gọi AI thật, mạng, MCP thật, Power BI Desktop, Excel thật trong phép kiểm tự động.
- Chỉ thư viện chuẩn. Gọi Python bằng `py`.
- Mỗi task một commit, tiêu đề `T3xx: <mô tả ngắn>`. Working tree có 398 file xoá đã staged và sửa chưa commit của chủ dự án: commit bằng pathspec; file đang có sửa của chủ dự án (`server.py`, `taskpane.html`, `taskpane_core.js`, `AGENTS.md`, `README.md`, `docs/current/ARCHITECTURE.md`, `docs/current/CURRENT_STATUS.md`, `tools/excel_addin/README.md`) dùng quy trình tách commit của `.artifacts/handover/NEXT-012US4.md`, lưu bản `git diff` trước khi sửa và so lại sau commit. Không `git add -A`, `git commit` không pathspec, `stash`, `checkout`, `reset`, push.
- Giao diện: dữ liệu vào DOM bằng `textContent`; không `innerHTML`; không ghi tên file, tên sheet, token ra console.
- Không chạy hai lượt `flow_check` song song. Không để lại file rác (kể cả `nul`).

## Điều kiện dừng (mọi task)

1. Một khẳng định đang `PASS` chuyển `FAIL` ngoài FAIL có chủ đích sau commit khẳng định.
2. Cần đổi hợp đồng, spec, một quyết định LD-D, hoặc sửa file ngoài task; hoặc không tách sạch được commit ở file của chủ dự án.
3. Một số đo tính trên toàn bộ file (`dataProfile`, `dataModel`, `duplicateKeys`, phát hiện, file sạch) đổi vì cách lấy mẫu hoặc vì tách sheet trên `F012-S`.
4. Lượt A trên `F012-L` chậm hơn hoặc tốn bộ nhớ hơn mốc của 013 quá 10%.
5. Không chắc một thay đổi có mở lại đường ghi vào workbook ngoài bước 4, hoặc có gỡ một ràng buộc của lệnh `preparation`.
6. Hợp đồng và code hiện có không khớp nhau theo cách không sửa được trong file của task.

Khi dừng: dừng thật. Không commit phần dở; ghi việc đang làm, lệnh, output nguyên văn và câu hỏi cụ thể vào sổ; ghi file `READY` của chặng.

---

## Giai đoạn A · Server (chặng `015A`)

- [ ] T301 Tạo `specs/015-single-folder-flow/acceptance.md`: câu phạm vi; bảng một dòng cho mỗi task T301–T317; mốc working tree; dòng tổng kết `--through 10` lúc bắt đầu.
- [ ] T302 Viết `K1.sheet.*` và `K8.sheet.*` trong `tools/flow_check.py` theo "Kiểm K1 (bổ sung)" và "Kiểm K8 (bổ sung)" của hợp đồng (fixture XLSX ba sheet có dữ liệu và một sheet trống, fixture có thêm sheet ghi chú, và fixture hai sheet danh mục–dữ kiện, do bộ kiểm tự dựng). Trước đó ghi vào sổ mọi nơi trong code đọc `stamps` của một lựa chọn hoặc coi mỗi file là một bảng. Chạy, xác nhận `FAIL`.
- [ ] T303 Sửa `pbip_assistant/coordinator/endpoints/large.py` (`items[].sheets`; mỗi sheet có dữ liệu một mục; `fileId` và `tableName` theo hợp đồng; trường `sheet`; giới hạn tính mỗi file một lần; không còn câu hỏi `sheet`) và `pbip_assistant/sources/stream/scan.py` (`currentFile` và tên nguồn của lỗi kèm sheet; hash một lần mỗi file vật lý trong một lượt). `K1.sheet.*` và `K8.sheet.*` `PASS`; K1–K10 khác không đổi.
- [ ] T304 Commit sửa khẳng định: các khẳng định K2 và K4 đang so nguyên `samplePlan` hoặc nguyên mục `tables[]` được cập nhật để gồm `by` và `column`; lý do và danh sách tên ghi sổ trước; giá trị các trường cũ không đổi. Chạy, xác nhận đúng các khẳng định đó `FAIL`.
- [ ] T305 Viết `K2.sample.*` và `K4.sample.*` theo "Kiểm K2 (bổ sung)" và "Kiểm K4 (bổ sung)": ba bộ do bộ kiểm tự dựng ("một bảng có khoá", "không khoá", "hai bảng lệch cỡ"); giá trị mong đợi (bậc, tập dòng, nhãn) tính bằng code của bộ kiểm theo quy tắc trong hợp đồng. Chạy, xác nhận `FAIL`.
- [ ] T306 Sửa `pbip_assistant/sources/stream/sample.py` (cách `ownKey`, `rowNumber`; bậc chung; ít nhất một dòng; `by`, `column`; nhãn) và `pbip_assistant/sources/stream/scan.py` (ghi mẫu theo `by` của từng bảng). Các khẳng định của T304, T305 `PASS`; trên `F012-S` mọi trường cũ không đổi.
- [ ] T307 Viết `K1.cap.folderImportV1` (bootstrap có `folderImportV1: false`; `largeDataV1`, `largePowerBiV1` không đổi), xác nhận `FAIL`, commit; rồi thêm hằng số `FOLDER_IMPORT_ENABLED` trong `endpoints/large.py` và một dòng trong `capabilities` của `pbip_assistant/coordinator/server.py` (tách commit).
- [ ] T308 Chạy `py -B tools/flow_check.py --through 10`; `fail=0`; `NOT RUN` chỉ gồm `K4.excel.*`; ghi sổ.

**Checkpoint**: server đọc đủ mọi sheet, mẫu không rỗng, công bố `folderImportV1`; K1–K10 đạt.

---

## Giai đoạn B · Task pane (chặng `015B`)

- [ ] T309 Lối vào: `taskpane_core.js` đọc `folderImportV1` (tách commit); `taskpane.js` và `assistant_entry.js` nối "Chọn thư mục" theo bảng năng lực của hợp đồng; `large_flow.js` nhận thư mục đã chọn khi mở và nạp danh sách file ngay; ẩn hiện thẻ chọn nguồn và thanh ba bước; nút "Đóng và về bước Nguồn"; nút "Đổi thư mục…" ở bước 1. Bỏ phần tử `assistant-choose-large` khỏi `taskpane.html` (tách commit).
- [ ] T310 Bước 2 trong `large_flow.js`: danh sách sheet có ô tick (mặc định tick hết) cho file XLSX nhiều sheet, đổi tick thì gọi lại `select` với `sheets`; bảng câu hỏi theo `kind` cho `delimiter` và `tableName`; nút gửi khoá tới khi đủ; câu lỗi của LD-FR71 và giữ lựa chọn; câu lỗi sheet không đọc được; bảng "Đọc như" hiện tên sheet.
- [ ] T311 Câu chữ và bước 4 trong `large_flow.js`, `taskpane.html`: tiêu đề bảng, câu bước 1, không còn chữ "lớn" để gọi luồng hay file; bước 4 hiện `label` của server và câu "không có mã chung" khi `samplePlan.key` là `null`.
- [ ] T312 `node --check` mọi file JS đã sửa. Kịch bản `node` mô phỏng (DOM và `fetch` giả, đặt trong `.artifacts/handover/`, không commit) phủ LD-AC41, AC42, AC48: hai nút; hộp chọn thư mục gọi đúng một lần; huỷ; ẩn hiện; ba tổ hợp năng lực; danh sách sheet (mặc định tick hết, bỏ một tick, bỏ hết, lỗi sheet không đọc được); tên sheet chứa mã HTML; bước 4 với ba loại `by`; quét chuỗi hiển thị tìm chữ "lớn". Chạy lại các kịch bản mô phỏng của 013F và 014E; không được hỏng.
- [ ] T313 Ghi kết quả T309–T312 vào sổ, **ghi rõ là mô phỏng, không phải Excel thật**. Chạy lại `--through 10`.

**Checkpoint**: mô phỏng đạt; K1–K10 không đổi.

---

## Giai đoạn C · Tài liệu và kiểm cuối (chặng `015C`)

- [ ] T314 Tài liệu, mỗi câu đối chiếu với code trước khi ghi (bảng đối chiếu câu → file và dòng trong sổ): `docs/current/ASSISTANT_FLOW_SPEC.md` (mục 19: điểm vào, bước 2, bước 4), `docs/current/CURRENT_STATUS.md`, `docs/current/ARCHITECTURE.md`, `AGENTS.md` (spec mục 8; thêm `specs/015-single-folder-flow/` vào dòng nguồn sự thật), `README.md`, `tools/excel_addin/README.md` (hành trình bước Nguồn). Tách commit cho file có sửa của chủ dự án. Không ghi là đạt điều gì mới chỉ mô phỏng.
- [ ] T315 Chạy `py -B tools/flow_check.py --through 10` lần cuối sau tài liệu; `fail=0`.
- [ ] T316 Chạy `py -B tools/flow_check.py --through 4 --scale large` một mình; `fail=0`; ghi thời gian và bộ nhớ đỉnh của lượt A, so với mốc của 013 (điều kiện dừng 4).
- [ ] T317 Kiểm tay trên Excel thật (chủ dự án chạy; môi trường tự động ghi `Blocked`). Viết sẵn danh sách trong sổ, không đánh dấu mục nào là đạt:
  1. Bước Nguồn có đúng hai nút.
  2. "Chọn thư mục" mở hộp chọn thư mục ngay; chọn xong thấy danh sách file; huỷ thì ở lại bước Nguồn.
  3. File XLSX nhiều sheet: không bị hỏi gì; thấy từng sheet kèm ô tick, mặc định tick hết; đọc xong mỗi sheet là một bảng. Bỏ tick một sheet thì bảng đó không được đọc.
  4. Bộ chỉ có một file CSV vài MB: bước 4 ghi một sheet mẫu **có dòng**, nhãn nói đúng cách lấy.
  5. Bộ mẫu `F012-S`: đi hết bước 1–8, kết quả như trước.
  6. "Đóng và về bước Nguồn" đưa về hai nút; "Dùng dữ liệu trong workbook" chạy như trước.
  7. Không màn nào còn chữ "lớn".

**Checkpoint**: `--through 10` không FAIL; `NOT RUN` chỉ gồm điểm Excel thật; T317 `Blocked`.

---

## Phụ thuộc và thứ tự

```text
A: T301 ─ T302 ─ T303 ─ T304 ─ T305 ─ T306 ─ T307 ─ T308
B: T309 ─ T310 ─ T311 ─ T312 ─ T313
C: T314 ─ T315 ─ T316 ; T317
```

- Các giai đoạn nối tiếp A → B → C.
- ID T318–T330 để dành cho task phát sinh từ nghiệm thu.

## Đối chiếu yêu cầu

| Yêu cầu | Task |
| --- | --- |
| LD-FR63 – FR65 | T309, T312 |
| LD-FR66 | T307, T309, T312 |
| LD-FR67 | T302, T303 |
| LD-FR68 | T304 – T306 |
| LD-FR69 | T305, T306, T311 |
| LD-FR70, FR71 | T310, T312 |
| LD-FR72 | T311, T312 |
| LD-AC40 | T307 |
| LD-AC41, AC42 | T309, T312 |
| LD-AC43, AC44 | T302, T303, T308 |
| LD-AC45 – AC47 | T304 – T306, T308 |
| LD-AC48 | T310 – T312 |
| LD-AC49 | T308, T315, T317 |

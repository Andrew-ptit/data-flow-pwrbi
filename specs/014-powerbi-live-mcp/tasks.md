# Tasks: 014 · Power BI Live MCP: mô hình, chỉ số, đối chiếu

**Input**: [spec.md](spec.md), [plan.md](plan.md), [contracts/workflow-io.md](contracts/workflow-io.md) · **Bằng chứng**: `acceptance.md` (tạo ở T201) · **Nền**: feature 012 và 013 (K1–K8)

ID `T201–T240` thuộc feature 014; không trùng `T001–T034` (012) và `T101–T140` (013). "Hợp đồng" = `contracts/workflow-io.md` của 014.

**Kiểm**: không unit test. K9 và K10 trong `tools/flow_check.py`, viết **trước** code và phải `FAIL` trước. K9–K10 chạy trên MCP giả (`tools/fake_pbi_mcp.py`); không task nào trước T231 cần Power BI Desktop.

## Quy ước chung

- Đọc `AGENTS.md`, spec, plan và hợp đồng trước. Chỉ sửa file nêu trong task, cộng `acceptance.md`.
- Giá trị mong đợi do `flow_check.py` tự tính, hoặc lấy từ `expected.json`. `tools/` không import `pbip_assistant.sources.stream` hay `pbip_assistant.powerbi.live`.
- Không sửa phép kiểm cho khớp code. Sửa một khẳng định đã commit phải là commit riêng, có lý do ghi trước trong sổ.
- Không hạ, bỏ, nới khẳng định K1–K8. Phản hồi của mọi lệnh `/api/large/*` hiện có không đổi, trừ đúng bổ sung của T202.
- Thư mục file sạch và file nguồn chỉ đọc. Không lệnh xoá nào gửi cho MCP. Không lưu file Power BI thay người dùng.
- Dữ liệu ô và đường dẫn tuyệt đối: theo hợp đồng mục 0. Gói gửi AI chỉ có các khoá hợp đồng cho phép.
- Không gọi mạng, AI thật, MCP thật hay Power BI Desktop trong bất kỳ phép kiểm tự động nào.
- Chỉ thư viện chuẩn. Gọi Python bằng `py`. Khởi động tiến trình con bằng danh sách đối số, không qua shell.
- Mỗi task một commit, tiêu đề `T2xx: <mô tả ngắn>`. Working tree có thay đổi chưa commit của chủ dự án và 398 file xoá đã staged: commit bằng pathspec; file đang có sửa của chủ dự án thì dùng quy trình tách commit của `.artifacts/handover/NEXT-012US4.md`. Không `git add -A`, `git commit` không pathspec, `stash`, `checkout`, `reset` dạng khác, push.
- Một câu hỏi thiết kế chỉ xác minh một lần: đọc code, ghi kết luận một dòng vào sổ, rồi làm tiếp hoặc dừng.
- Không chạy hai lượt `flow_check` song song.

## Điều kiện dừng (mọi task)

1. Một khẳng định đang `PASS` chuyển `FAIL`.
2. Cần đổi hợp đồng, spec, một quyết định LD-D, hoặc sửa file ngoài task; hoặc patch tách commit xung đột với sửa của chủ dự án.
3. Phản hồi của một lệnh bước 1–8 lệch so với trước task (ngoài T202).
4. Số đo trái giả định: một lệnh hết thời gian chờ; tiến trình con MCP còn sống sau khi việc kết thúc.
5. Không chắc một thao tác có ghi vào thư mục file sạch, file nguồn, một mô hình không mang dấu, hoặc gửi dữ liệu ô hay đường dẫn ra ngoài máy.
6. Hợp đồng và code hiện có không khớp nhau theo cách không sửa được trong file của task.
7. (Chặng F) MCP thật thiếu một khả năng bắt buộc của bước 9, hoặc đối chiếu trên Power BI thật lệch vì kiểu số.

Khi dừng: dừng thật. Không commit phần dở; ghi việc đang làm, lệnh, output nguyên văn và câu hỏi cụ thể vào sổ; ghi file `READY` của chặng.

---

## Giai đoạn A · Nền (chặng `014A`)

- [ ] T201 Tạo `specs/014-powerbi-live-mcp/acceptance.md`: câu phạm vi; bảng bằng chứng sáu cột với một dòng cho mỗi task T201–T232; mốc working tree và dòng tổng kết `--through 8` ban đầu.
- [ ] T202 Bước 8 ghi thêm `mo_hinh.json` theo hợp đồng "Bước 8 (bổ sung)". Viết trước trong `tools/flow_check.py` các khẳng định về nội dung file và cập nhật khẳng định danh sách file của K8 (commit sửa khẳng định riêng, có lý do). Rồi sửa `pbip_assistant/sources/stream/clean.py` (ghi file, thêm vào tập file công cụ, hash trong `doi_chieu.json`) và `pbip_assistant/coordinator/endpoints/large_clean.py` (truyền `dataModel`, quyết định thẻ, bài toán cho lượt C). Thư mục do bản cũ ghi vẫn được nhận. Mọi khẳng định K1–K8 khác không đổi.
- [ ] T203 Viết `tools/fake_pbi_mcp.py`: chương trình nói JSON-RPC 2.0 qua stdio (`initialize`, `tools/list`, `tools/call`); giữ một mô hình trong bộ nhớ; ghi mọi lệnh nhận được ra một file nhật ký do tham số chỉ định; đọc cấu hình kịch bản từ một file JSON (kết quả `run_dax` theo truy vấn, lỗi cố ý, bỏ công cụ, bảng lạ có sẵn, số cửa sổ, không trả lời). Không đọc file sạch. Kèm bảng công cụ và schema của nó.
- [ ] T204 Mở rộng khung `tools/flow_check.py`: `--through` nhận 1–10; khởi tạo MCP giả và bộ trả lời chỉ số cố định để truyền cho `create_server`; mức 9 và 10 in một dòng `FAIL` "chưa có lệnh" cho lệnh đầu của mỗi bước. `--through 8` cho đúng kết quả như sau T202.
- [ ] T205 Viết `pbip_assistant/powerbi/live/__init__.py`, `mcp_client.py`, `adapter.py`, `mappings/fake.json` theo hợp đồng "Adapter MCP": client JSON-RPC qua stdio với thời gian chờ và đóng sạch; 12 thao tác trừu tượng; nạp bảng ánh xạ; so `tools/list` với bảng (`LD_PBI_TOOL_MISMATCH`); phân loại lỗi `run_dax` thành `kind`. Kiểm bằng một kịch bản `py -B -` với MCP giả: đủ 12 thao tác, thiếu công cụ, schema lệch, không trả lời, tiến trình con không còn sau khi đóng.
- [ ] T206 Viết `pbip_assistant/powerbi/live/__main__.py` với lệnh `doctor` theo hợp đồng "Lõi và CLI"; `build` và `measures` trả "chưa có". Kiểm `doctor` trên MCP giả.

**Checkpoint**: `--through 8` không FAIL và có `mo_hinh.json`; `--through 9` FAIL ở lệnh đầu; `doctor` chạy trên MCP giả.

---

## Giai đoạn B · Lõi bước 9 (chặng `014B`)

- [ ] T207 Viết phần lõi của mức **K9** trong `tools/flow_check.py`, gọi qua CLI `build` với MCP giả (chưa qua HTTP): kiểm thư mục; kiểm khoá; chuỗi thao tác; truy vấn M so từng ký tự; bảng lịch; quan hệ; Refresh; đối chiếu khớp và lệch; mô hình có bảng lạ; chạy lại; thời gian chờ; Refresh lỗi; mã thoát; không đường dẫn trong output. Chạy, xác nhận `FAIL`.
- [ ] T208 Viết `pbip_assistant/powerbi/live/clean_input.py`: đọc `mo_hinh.json`, `schema.json`, `doi_chieu.json`, file dấu; kiểm hash theo luồng; kiểm khoá phía "một" duy nhất và không trống; tìm ngày nhỏ nhất và lớn nhất của các cột `date`. Bộ nhớ bị chặn (sqlite tạm hoặc tương đương cho kiểm khoá).
- [ ] T209 Viết `pbip_assistant/powerbi/live/mquery.py`: hàm thuần dựng truy vấn M của một bảng và biểu thức bảng lịch đúng dạng cố định của hợp đồng; thoát tên theo quy tắc M và DAX; từ chối tên có ký tự điều khiển.
- [ ] T210 Viết `pbip_assistant/powerbi/live/build.py`: 11 việc của hợp đồng bước 9 đúng thứ tự; idempotent; dấu của công cụ; `steps`, `calendar`, `reconcile`, `notes`, `error`; tiến trình và cờ huỷ; đóng tiến trình con trong mọi trường hợp.
- [ ] T211 Nối lệnh `build` trong `__main__.py`: in từng việc một dòng; mã thoát 0 / 1 / 2.
- [ ] T212 Chạy `py -B tools/flow_check.py --through 9`; phần lõi của K9 `PASS`; ghi sổ.

**Checkpoint**: CLI `build` đạt K9 phần lõi trên MCP giả.

---

## Giai đoạn C · Lõi bước 10 (chặng `014C`)

- [ ] T213 Viết phần lõi của mức **K10** trong `tools/flow_check.py`, gọi qua CLI `measures` với MCP giả và bộ trả lời cố định: gói AI đúng khoá và không lộ dữ liệu; công thức đúng; lỗi cú pháp và một lần sửa; cột lạ; từ khoá cấm; xung đột tên; không `--approve` thì không tạo; `--approve all`. Chạy, xác nhận `FAIL`.
- [ ] T214 Viết `pbip_assistant/powerbi/live/measures.py`: dựng gói; kiểm hình dạng; bộ quét tham chiếu; từ khoá cấm; truy vấn chạy thử đúng dạng hợp đồng; chỉ giữ kiểu, giá trị tổng, cờ trống, số dòng nhóm; một lần sửa với `previous.errorKind`; xung đột tên; tạo và đọc lại.
- [ ] T215 Viết `pbip_assistant/adapters/codex/large_measures.py` và `pbip_assistant/schemas/codex_large_measure_response.schema.json` theo kiểu `adapters/codex/large_grouping.py`: schema đóng, kiểm trước khi gửi, phân loại lỗi. Adapter thật không chạy trong chặng này; chỉ import smoke.
- [ ] T216 Nối lệnh `measures` trong `__main__.py` với `--approve`; bộ trả lời lấy từ adapter hoặc, cho bộ kiểm, từ một tham số tiêm không công bố trong trợ giúp.
- [ ] T217 Chạy `py -B tools/flow_check.py --through 10`; phần lõi của K10 `PASS`; ghi sổ.

**Checkpoint**: CLI `measures` đạt K10 phần lõi trên MCP giả.

---

## Giai đoạn D · Lệnh HTTP (chặng `014D`)

- [ ] T218 Viết phần HTTP của **K9** và **K10** trong `tools/flow_check.py` theo đúng hai đoạn "Kiểm K9" và "Kiểm K10" của hợp đồng (các khẳng định chưa có ở phần lõi: `LD_PBI_CLEAN_REQUIRED`, `LD_CLEAN_STALE`, `LD_PBI_BUILD_REQUIRED`, `instances`, huỷ, `measures/create` là hành động duyệt, lần dựng cũ sau khi ghi lại file sạch). Chạy, xác nhận `FAIL`.
- [ ] T219 Thêm một loại việc nền cho bước 9–10 vào `pbip_assistant/coordinator/jobs.py` (đúng một giá trị trong tập loại; không đổi hành vi khác). Xác nhận K1–K8 không đổi.
- [ ] T220 Viết `pbip_assistant/coordinator/endpoints/large_pbi.py`: `pbi/instances`, `pbi/build/start`, `pbi/build/result`, `pbi/measures/propose`, `pbi/measures/result`, `pbi/measures/create`; lấy thư mục file sạch và trạng thái lượt C qua hàm công khai của `large_clean.py` (thêm hàm nếu thiếu); trạng thái theo phiên, dọn khi phiên đóng.
- [ ] T221 Đăng ký sáu đường và hai tham số tiêm (lệnh MCP, bộ trả lời chỉ số) trong `pbip_assistant/coordinator/server.py`. Chưa công bố năng lực. `server.py` đang có sửa của chủ dự án: tách commit.
- [ ] T222 Chạy `py -B tools/flow_check.py --through 10`; mọi dòng `PASS` trừ các dòng Excel thật; ghi sổ.

**Checkpoint**: K1–K10 đạt qua HTTP trên MCP giả.

---

## Giai đoạn E · Task pane và tài liệu (chặng `014E`)

- [ ] T223 Trong `pbip_assistant/excel_addin/large_flow.js`: bước 9 (chọn cửa sổ Power BI khi có nhiều hơn một; nút dựng; danh sách việc có trạng thái; bảng đối chiếu khớp hay lệch; câu nhắc người dùng tự lưu file) và bước 10 (đề xuất; mỗi chỉ số hiện công thức, trạng thái, kết quả chạy thử; chọn và duyệt để tạo). Khoá theo mã lỗi server. Dữ liệu vào DOM bằng `textContent`. Không ghi công thức, câu bài toán, token ra console.
- [ ] T224 Công bố năng lực `largePowerBiV1` ở bootstrap trong `server.py` và đọc nó trong `taskpane_core.js`; không có năng lực thì bước 9–10 không hiện. Khẳng định viết trước trong `flow_check.py`. Tách commit.
- [ ] T225 `node --check` mọi file JS đã sửa; kịch bản `node` mô phỏng đi hết bước 9–10 gồm lệch đối chiếu, công thức lỗi, duyệt một phần. Ghi sổ, ghi rõ là mô phỏng.
- [ ] T226 Tài liệu: `docs/current/CURRENT_STATUS.md`, `docs/current/ARCHITECTURE.md`, `docs/current/ASSISTANT_FLOW_SPEC.md`, `AGENTS.md` (mục 8 của spec), `README.md` (lệnh CLI và lệnh kiểm). Ghi rõ: K9–K10 chạy trên MCP giả; chưa có bằng chứng Power BI Desktop thật. Tách commit cho file có sửa của chủ dự án. Chạy lại `--through 10` lần cuối.
- [ ] T227 `py -B tools/flow_check.py --through 10 --scale large` trên file sạch của `F012-L` với MCP giả; ghi thời gian kiểm thư mục và kiểm khoá.

**Checkpoint**: `--through 10` không FAIL; `NOT RUN` chỉ gồm điểm Excel thật.

---

## Giai đoạn F · MCP thật và Power BI Desktop thật (chặng `014F`)

Cần chủ dự án cài Power BI Modeling MCP server và mở Power BI Desktop. Không có thì cả giai đoạn ghi `Blocked`.

- [ ] T228 Chạy `py -m pbip_assistant.powerbi.live doctor` trên MCP thật; lưu danh sách công cụ và schema vào sổ (không có dữ liệu). Lập bảng đối chiếu 12 thao tác trừu tượng với công cụ thật: có, cần ghép nhiều lệnh, hoặc thiếu. Thiếu một thao tác bắt buộc: dừng theo điều kiện 7.
- [ ] T229 Viết `pbip_assistant/powerbi/live/mappings/microsoft.json` và phần ánh xạ tương ứng trong `adapter.py`. Lõi (`build.py`, `measures.py`) không được sửa cho việc này; cần sửa lõi là điều kiện dừng 2. K9–K10 trên MCP giả phải còn nguyên.
- [ ] T230 Kiểm tay bước 9 trên Power BI Desktop thật với file sạch của `F012-S` và một file `.pbix` trống: tham số, ba bảng, kiểu cột, bảng lịch được đánh dấu, hai quan hệ, Refresh, đối chiếu khớp; chạy lại không tạo trùng; mô hình có bảng lạ bị từ chối. Thêm một bộ file sạch tổng hợp có ô chứa dấu phẩy, nháy kép, xuống dòng. Đối chiếu lệch vì kiểu số: dừng theo điều kiện 7.
- [ ] T231 Kiểm tay bước 10 với AI thật một lần trên ba bài toán của bộ mẫu: gói gửi đi được ghi lại và soát không có dữ liệu ô; chỉ số đã duyệt xuất hiện trong Power BI và cho giá trị bằng giá trị chạy thử.
- [ ] T232 Kiểm tay bước 9–10 từ task pane trên Excel thật (sau khi T131 của 013 đã chạy được). Ghi từng dòng là đạt, không đạt, hoặc `Blocked` kèm lý do.

**Checkpoint**: có bằng chứng trên Power BI Desktop thật, hoặc ghi rõ `Blocked`.

---

## Phụ thuộc và thứ tự

```text
A: T201 ─ T202 ─ T203 ─ T204 ─ T205 ─ T206
B: T207 ─ T208 ┬ T210 ─ T211 ─ T212
          T209 ┘
C: T213 ─ T214 ─ T215 ─ T216 ─ T217
D: T218 ─ T219 ─ T220 ─ T221 ─ T222
E: T223 ─ T224 ─ T225 ; T226 ; T227
F: T228 ─ T229 ─ T230 ─ T231 ─ T232
```

- Các giai đoạn nối tiếp A → B → C → D → E. Giai đoạn F chạy được ngay sau B nếu chủ dự án đã cài MCP (để phát hiện sớm lệch giữa MCP giả và MCP thật), nhưng T231 cần C và T232 cần E.
- ID T233–T240 để dành cho task phát sinh từ nghiệm thu.

## Đối chiếu yêu cầu

| Yêu cầu | Task |
| --- | --- |
| LD-FR46 | T202 |
| LD-FR47 | T207, T208 |
| LD-FR48 – FR50 | T203, T205, T206, T210 |
| LD-FR51 – FR56 | T207 – T212 |
| LD-FR57 – FR60 | T213 – T217 |
| LD-FR61 | T206, T211, T216 |
| LD-FR62 | T218 – T225 |
| LD-AC27 | T202 |
| LD-AC28 – AC34, AC37 | T212, T222 |
| LD-AC35, AC36 | T217, T222 |
| LD-AC38 | T225, T232 |
| LD-AC39 | T228 – T231 |

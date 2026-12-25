# Tasks: 013 · Thẻ khoá, quy tắc, bài toán, file sạch

**Input**: [spec.md](spec.md), [plan.md](plan.md), [contracts/workflow-io.md](contracts/workflow-io.md) · **Bằng chứng**: `acceptance.md` (tạo ở T101) · **Nền**: feature 012 (T001–T027 và chặng `012P7M`)

ID `T101–T140` thuộc feature 013; không trùng `T001–T034` của 012. "Hợp đồng" = `contracts/workflow-io.md` của 013. "Hợp đồng 012" = hợp đồng của 012.

**Kiểm**: không unit test. Mỗi bước có mức kiểm K5–K8 trong `tools/flow_check.py`, viết **trước** code của bước và phải `FAIL` trước khi làm. Xong bước N chạy `py tools/flow_check.py --through N`.

## Quy ước chung

- Đọc `AGENTS.md`, spec, plan và hợp đồng trước. Chỉ sửa file nêu trong task, cộng `acceptance.md`.
- Giá trị mong đợi chỉ lấy từ `expected.json` của `make_f012.py` / `make_f013.py`, hoặc do `flow_check.py` tự tính bằng cách đọc fixture bằng thư viện chuẩn. Ba file trong `tools/` không import `pbip_assistant.sources.stream`.
- Không sửa phép kiểm cho khớp code. Không hạ, bỏ, nới khẳng định K1–K4 và các khẳng định K5–K8 đã commit.
- File nguồn chỉ đọc. Giá trị ô chỉ xuất hiện ở những nơi hợp đồng mục 0 cho phép. Không log giá trị ô, không trả đường dẫn tuyệt đối.
- `dataProfile` và `dataModel` của `scan/result` không được đổi một trường nào.
- Không nới giới hạn, TTL, khoá nào. Không bật lại M nâng cao. Không sửa hợp đồng, spec, plan, tasks; cần sửa thì dừng.
- Không gọi mạng. AI trong mọi phép kiểm là bộ trả lời cố định tiêm qua `create_server`.
- Chỉ thư viện chuẩn. Gọi Python bằng `py`.
- Mỗi task một commit, tiêu đề `T1xx: <mô tả ngắn>`. Working tree có thay đổi chưa commit của chủ dự án và file xoá đã staged: commit bằng pathspec; file nào đang có sửa của chủ dự án thì dùng quy trình tách commit của `.artifacts/handover/NEXT-012US4.md`. Không `git add -A`, `stash`, `checkout`, `reset` dạng khác, push.
- Một câu hỏi thiết kế chỉ xác minh một lần: đọc code, ghi kết luận một dòng vào `acceptance.md`, rồi làm tiếp hoặc dừng.
- Xong mỗi task ghi một dòng vào `acceptance.md`: ID, lệnh, tiêu đề commit, số `PASS` / `FAIL` / `NOT RUN`, thời gian, ghi chú.

## Điều kiện dừng (mọi task)

1. Một khẳng định đang `PASS` chuyển `FAIL`.
2. Cần đổi hợp đồng, spec, một quyết định LD-D, hoặc sửa file ngoài task; hoặc patch tách commit xung đột với sửa của chủ dự án.
3. `dataProfile` / `dataModel` lệch so với trước task.
4. Số đo trái giả định: bộ nhớ đỉnh của lượt B hoặc C trên `F012-L` vượt khoảng 200 MB, hoặc một lệnh HTTP hết thời gian chờ.
5. Không chắc thao tác có ghi ra ngoài thư mục đích và thư mục tạm, hoặc gửi dữ liệu ra ngoài máy.
6. Hợp đồng và code hiện có không khớp nhau theo cách không sửa được trong file của task.

Khi dừng: không commit phần dở; ghi việc đang làm, lệnh, output nguyên văn và câu hỏi cụ thể vào `acceptance.md`; ghi file `READY` của chặng.

---

## Giai đoạn A · Chuẩn bị (chặng `013A`)

- [ ] T101 Tạo `specs/013-large-data-clean-rules/acceptance.md`: câu phạm vi, bảng bằng chứng (Task, Lệnh, Commit, PASS/FAIL/NOT RUN, Thời gian, Ghi chú) với một dòng cho mỗi task T102–T140.
- [ ] T102 Viết `tools/make_f013.py` theo hợp đồng mục 0 "Dữ liệu kiểm": tham số `--out`, `--seed`; sinh bốn file của `F013-X` và `expected.json`; tự khẳng định các điều kiện cài sẵn và dừng nếu sai; chạy hai lần cùng seed cho file giống hệt từng byte. Không sửa `make_f012.py`.
- [ ] T103 Mở rộng khung `tools/flow_check.py`: `--through` nhận 1–8; sinh thêm `F013-X` vào thư mục tạm; nhận bộ trả lời AI cố định và thư mục thư viện tạm để truyền cho `create_server`; mức 5–8 in một dòng `FAIL` "chưa có lệnh" cho lệnh đầu của mỗi bước. `--through 4` phải cho đúng kết quả như trước task.
- [ ] T104 Đăng ký mọi đường `/api/large/*` mới của hợp đồng (bước 5–8) trong `pbip_assistant/coordinator/server.py` và tạo `pbip_assistant/coordinator/endpoints/large_clean.py` với lớp xử lý trả 501 cho từng đường; thêm vào `create_server` hai tham số: bộ trả lời gộp nhóm và đường dẫn thư mục thư viện. Chưa công bố năng lực nào. `server.py` đang có sửa của chủ dự án: tách commit.

**Checkpoint**: `py tools/make_f013.py --out <tmp>` chạy được; mọi đường mới trả 501; `--through 4` không đổi; `--through 5` báo `FAIL` ở lệnh đầu.

---

## Giai đoạn B · Bước 3 bổ sung và bước 5 (chặng `013B`, K5)

- [ ] T105 Viết mức **K5** trong `tools/flow_check.py` đúng đoạn "Kiểm K5" của hợp đồng, gồm cả việc tự dựng câu từ bảng mẫu câu và hai biến thể sửa bản sao `F013-X`. Chạy, xác nhận `FAIL` ở K5 và K1–K4 không đổi.
- [ ] T106 Viết `pbip_assistant/sources/stream/notices.py` và nối vào `pbip_assistant/sources/stream/scan.py` (và `profile.py` nếu cần bộ đếm): khối `notices` của hợp đồng bước 3 (`numeric`, `unmatchedKeys`, `spellingVariants`), đo trong lượt A. `scan/result` trả thêm `notices`; mọi trường cũ không đổi.
- [ ] T107 Viết `pbip_assistant/sources/stream/cards.py`: lượt B theo hợp đồng bước 5 (đọc các bảng có khoá ngoại, áp quyết định dòng lặp, cộng `Decimal` theo cột số cho dòng thiếu mã và cho cả bảng, tiến trình và huỷ mỗi 5.000 dòng, kiểm `stamp`); hàm thuần dựng `recommended`, `recommendedBecause`, `reasonText` và `options[].text` đúng bảng điều kiện và bảng mẫu câu; `passB`.
- [ ] T108 Trong `pbip_assistant/coordinator/endpoints/large_clean.py`: `cards/start`, `cards/result`, `cards/decide` theo hợp đồng, chạy qua `JobRegistry`; `LD_DUPLICATE_PENDING`; chạy lại `cards/start` bỏ thẻ, quyết định và mọi thứ phía sau của `scanId`; trạng thái gắn với phiên và được dọn khi phiên đóng.
- [ ] T109 Chạy `py tools/flow_check.py --through 5`; mọi dòng `PASS` trừ các dòng Excel thật của K4; ghi `acceptance.md`.

**Checkpoint**: K1–K5 đạt.

---

## Giai đoạn C · Bước 6 (chặng `013C`, K6)

- [ ] T110 Viết mức **K6** trong `tools/flow_check.py` đúng đoạn "Kiểm K6": bộ trả lời AI cố định cho gộp nhóm (có một giá trị lạ và bỏ sót một giá trị), bộ đếm số lần AI bị gọi, thư mục thư viện tạm. Chạy, xác nhận `FAIL` ở K6.
- [ ] T111 Viết `pbip_assistant/sources/stream/rules.py`: danh mục ba loại; kiểm tham số (`LD_RULE_INVALID`); `needs`; đề xuất `date_normalise` từ `dateEvidence` của phát hiện (dùng `assistant_cells`); đề xuất `replace_values` theo quy tắc chuẩn hoá của hợp đồng; hàm áp một ô cho từng loại trả giá trị mới cùng cờ đổi / chưa xử lý; `preview` từ bộ đếm lượt A; `rulesHash`.
- [ ] T112 Viết `pbip_assistant/sources/stream/library.py`: thư viện quy tắc và sổ nhu cầu trên máy (hai file JSON trong thư mục được truyền vào, ghi bằng file tạm rồi đổi tên); so khớp thư viện với cột của nguồn theo hợp đồng. Sổ nhu cầu không chứa giá trị ô.
- [ ] T113 Trong `large_clean.py`: `rules/propose` (cả hai dạng thân lệnh), `rules/edit`, `rules/approve`, `rules/remove`, `rules/reorder`, `rules/list`; `LD_CARDS_PENDING`, `LD_RULE_INCOMPLETE`; `unsupported` ghi sổ nhu cầu; duyệt quy tắc ghi thư viện; `rules/list` lần đầu sinh quy tắc `origin: "library"`.
- [ ] T114 Bảng tra một hoặc hai cột: trong `rules.py` phần kiểm `keys`, `from`, `columns` và kiểm duy nhất bằng một lượt đọc bảng tra (tối đa 100.000 dòng); trong `large_clean.py` lệnh `rules/lookup`; `LD_LOOKUP_NOT_UNIQUE`, `LD_LOOKUP_TOO_LARGE`.
- [ ] T115 Gộp nhóm: `pbip_assistant/sources/stream/grouping.py` (dựng gói, ngưỡng 200, kiểm phản hồi, bảng tra và trạng thái từng dòng); `pbip_assistant/adapters/codex/large_grouping.py` và `pbip_assistant/schemas/codex_large_grouping_response.schema.json` theo kiểu các adapter hiện có; trong `large_clean.py` các lệnh `grouping/disclosure`, `grouping/propose`, `grouping/review`, `grouping/approve`. Gói gửi đi bằng đúng gói `disclosure`.
- [ ] T116 Chạy `py tools/flow_check.py --through 6`; mọi dòng `PASS` trừ các dòng Excel thật; ghi `acceptance.md`.

**Checkpoint**: K1–K6 đạt.

---

## Giai đoạn D · Bước 7 (chặng `013D`, K7)

- [ ] T117 Viết mức **K7** trong `tools/flow_check.py` đúng đoạn "Kiểm K7": bộ trả lời cố định cho phạm vi bài toán ghi lại gói nhận được; dò giá trị của `Ten_khach`, `Ma_giao_dich`, `Vung` trong gói. Chạy, xác nhận `FAIL` ở K7.
- [ ] T118 Trong `large_clean.py`: `POST /api/large/problems` theo hợp đồng bước 7, dùng `scope_payload` và `build_problem_scope` của `pbip_assistant/sources/assistant_problem_scope.py` trên `dataModel` của lần quét cộng các cột do quy tắc đã duyệt tạo ra; `dropped`; `usedColumns`; `LD_RULES_PENDING`. Không sửa `assistant_problem_scope.py`; nếu hai hàm đó không dùng được nguyên trạng thì dừng (điều kiện 6).
- [ ] T119 Chạy `py tools/flow_check.py --through 7`; mọi dòng `PASS` trừ các dòng Excel thật; ghi `acceptance.md`.

**Checkpoint**: K1–K7 đạt.

---

## Giai đoạn E · Bước 8 (chặng `013E`, K8)

- [ ] T120 Viết mức **K8** trong `tools/flow_check.py` đúng đoạn "Kiểm K8": đặt thư mục đích bằng cơ chế ghi nhớ phía server; đọc lại file sạch bằng thư viện chuẩn và tự tính mọi con số; các trường hợp thư mục đích bị từ chối; ghi lần hai; huỷ giữa chừng. Chạy, xác nhận `FAIL` ở K8.
- [ ] T121 Viết `pbip_assistant/sources/stream/clean.py`: lượt C theo hợp đồng bước 8, đúng thứ tự năm bước; chế độ `check` và `write`; `rowsChanged`, `rowsUnhandled`, `unhandledShapes` (dạng, không phải giá trị); `controlTotals`; dòng `Không rõ` thêm vào bảng đích; ghi vào thư mục con tạm trong thư mục đích rồi đổi tên; `schema.json`, `doi_chieu.json`, file dấu; dọn khi huỷ, lỗi; kiểm `stamp`; `passC`. Không giữ dòng nào trong bộ nhớ ngoài bảng tra.
- [ ] T122 Trong `large_clean.py`: `clean/pick-destination` (hộp chọn thư mục hiện có của app; ghi nhớ riêng theo phiên, không ghi đè thư mục nguồn), `clean/start`, `clean/result`; `LD_DEST_INVALID`, `LD_DEST_NOT_EMPTY`, `LD_DEST_NO_SPACE`, `LD_CLEAN_STALE`; đổi thẻ, quy tắc, bài toán thì bỏ kết quả lượt C.
- [ ] T123 Đo lượt B và lượt C (chế độ `write`) trên `F012-L` trong một tiến trình mới: thời gian, bộ nhớ đỉnh, dung lượng file sạch. Ghi `acceptance.md`. Bộ nhớ đỉnh vượt khoảng 200 MB: dừng theo điều kiện 4.
- [ ] T124 Chạy `py tools/flow_check.py --through 8`; mọi dòng `PASS` trừ các dòng Excel thật; ghi `acceptance.md`.

**Checkpoint**: K1–K8 đạt qua HTTP. Chưa có giao diện.

---

## Giai đoạn F · Giao diện, quy mô, tài liệu (chặng `013F`)

Gộp T028–T030 và T034 của 012 (LD-D36). Bản tham chiếu giao diện: `.artifacts/prototype/large_flow_demo.html`.

- [ ] T125 Viết `pbip_assistant/excel_addin/large_flow.js` (script cổ điển, dữ liệu vào DOM bằng `textContent`): bước 1–4 theo T028 của 012 với đường ghi mẫu `sample/prepare` → `attach` → `sample/import` → ghi gói → `sample/confirm`; bước 3 thêm thẻ "Cột số cần lưu ý" và mã không khớp từ `notices`; bước 5 thẻ với ô Đề xuất, câu lý do, "Lựa chọn khác"; bước 6 danh sách phát hiện, thẻ quy tắc (hỏi thứ tự ngày tháng và dạng đích, khoá nút Duyệt khi còn `needs`), sửa `map`, đổi thứ tự, bỏ, gộp nhóm có xem trước gói, bảng tra hai cột; bước 7 bài toán với thẻ nêu cái gì gửi và không gửi; bước 8 chọn thư mục đích, "Chạy kiểm", "Ghi file sạch", bảng kết quả. Khoá giữa các bước theo mã lỗi của server. Không ghi giá trị ô, token hay đường dẫn ra console. Thêm vào `pbip_assistant/excel_addin/preparation_bridge.js` một hàm công khai ghi một `transfer` đã dựng sẵn bằng đúng phần ghi của `importFiles`.
- [ ] T126 Nối giao diện: vùng và thẻ script trong `pbip_assistant/excel_addin/taskpane.html`; file tĩnh và `largeDataV1: true` ở bootstrap trong `pbip_assistant/coordinator/server.py`; điểm vào ở bước Nguồn trong `pbip_assistant/excel_addin/taskpane.js`; đọc năng lực trong `pbip_assistant/excel_addin/taskpane_core.js`. Không có năng lực thì không hiện điểm vào. Khẳng định mới trong `flow_check.py` viết trước: bootstrap có `largeDataV1`, `GET` `large_flow.js` trả 200. Ba file đang có sửa của chủ dự án: tách commit. Không sửa `tools/excel_addin/manifest.xml`.
- [ ] T127 Trong `pbip_assistant/excel_addin/preparation_runtime.js`: theo T030 của 012 (gắn thuộc tính `LocalDataCopilotSample` và dòng nhãn sau khi ghi sheet có `marker`; đường đọc vùng chọn làm nguồn cho trợ lý không gửi sheet có dấu và hiện thông báo; payload từ sheet có dấu kèm `sampleMarker`).
- [ ] T128 `node --check` cho mọi file JS đã sửa hoặc tạo; một kịch bản `node` inline với Office.js giả và HTTP giả đi hết bước 1–8 của `large_flow.js`, ghi rõ là mô phỏng. Ghi `acceptance.md`.
- [ ] T129 `py tools/flow_check.py --through 8 --scale large`: K1–K8 trên `F012-L`; in thời gian và bộ nhớ đỉnh của lượt A, B, C, thời gian `sample/prepare` và `sample/import`, dung lượng file sạch. Ghi mốc vào `acceptance.md`. Hết thời gian chờ hoặc vượt bộ nhớ: dừng theo điều kiện 4.
- [ ] T130 Tài liệu: `docs/current/CURRENT_STATUS.md` (K1–K8, mốc quy mô, phần `Not run`), `docs/current/ARCHITECTURE.md` (gói `sources/stream`, `coordinator/jobs.py`, `large_clean.py`, việc chạy nền), `docs/current/ASSISTANT_FLOW_SPEC.md` (điểm vào và bước 1–8), `AGENTS.md` (mục 8 của spec và giới hạn LD-D22, lệnh `tools/flow_check.py`), `README.md` (lệnh kiểm, `specs/` tới 013). Các file này đang có sửa của chủ dự án: tách commit; đặt đoạn mới ở mục riêng. Không đổi số phiên bản. Chạy lại `--through 8` lần cuối.
- [ ] T131 Kiểm tay trên Excel thật: năm dòng của quickstart 012 mục 4 cộng bước 5–8 trong task pane. Môi trường không có Excel: ghi `Blocked` kèm lý do và danh sách việc chờ chủ dự án làm tay. Không ghi là đạt từ mô phỏng.

**Checkpoint**: `--through 8` và `--through 8 --scale large` không có `FAIL`; `NOT RUN` chỉ gồm điểm Excel thật.

---

## Phụ thuộc và thứ tự

```text
A: T101 ─ T102 ─ T103 ─ T104
B: T105 ─ T106 ─ T107 ─ T108 ─ T109
C: T110 ─ T111 ─┬ T113 ─┬ T116
                 ├ T112 ─┤
                 ├ T114 ─┤
                 └ T115 ─┘
D: T117 ─ T118 ─ T119
E: T120 ─ T121 ─ T122 ─ T123 ─ T124
F: T125 ─ T126 ─ T127 ─ T128 ; T129 ; T130 (sau cùng) ; T131
```

- Các giai đoạn nối tiếp: A → B → C → D → E → F. Mỗi giai đoạn là một chặng nghiệm thu.
- Trong C: T112, T114, T115 làm được sau T111; T113 cần T111 và T112.
- ID T132–T140 để dành cho task phát sinh từ nghiệm thu; không dùng cho việc khác.

## Đối chiếu yêu cầu

| Yêu cầu | Task |
| --- | --- |
| LD-FR27 | T105, T106 |
| LD-FR28 – FR31 | T105, T107, T108 |
| LD-FR32 – FR35, FR38, FR39 | T110 – T113 |
| LD-FR36 | T114 |
| LD-FR37 | T115 |
| LD-FR40 | T117, T118 |
| LD-FR41 – FR44 | T120 – T123 |
| LD-FR45 | T125 – T128, T131 |
| LD-AC14 – AC16 | T109 |
| LD-AC17 – AC20, AC24 | T116 |
| LD-AC21 | T119 |
| LD-AC22, AC23, AC25 | T124 |
| LD-AC26 | T131 |

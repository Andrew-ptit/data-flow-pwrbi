# Kế hoạch 013 · Thẻ khoá, quy tắc, bài toán, file sạch

**Ngày** 2026-12-15 · **Spec** [spec.md](spec.md) · **Hợp đồng** [contracts/workflow-io.md](contracts/workflow-io.md) · **Tasks** [tasks.md](tasks.md)

## 1. Tóm tắt

Làm bước 5–8 của luồng dữ liệu lớn trên nền bước 1–4 của 012: lượt đọc B sinh thẻ cho cột khoá; quy tắc từ một danh mục đóng ba loại; bài toán qua AI chỉ với cấu trúc; lượt đọc C áp mọi thứ và ghi file sạch. Cuối cùng dựng giao diện task pane bước 1–8 một lần theo demo đã duyệt.

Cách làm giữ nguyên như 012: mỗi bước có một mức kiểm K trong `tools/flow_check.py`, viết trước code và phải `FAIL` trước; xong bước N thì chạy `--through N`; giá trị mong đợi do bộ tạo fixture hoặc bộ kiểm tự tính, không lấy từ code đang kiểm. Không unit test, không tạo lại `tests/`.

## 2. Điều kiện đầu vào

- Phần máy của Phase 7 của 012 đã được nghiệm thu (chặng `012P7M`): lệnh `sample/import`, 409 cho `AF_SAMPLE_SOURCE`, dọn trạng thái khi phiên đóng, `--scale large` cho K1–K4. `py tools/flow_check.py --through 4` không có `FAIL`.
- Giao diện T028–T030 và tài liệu T034 của 012 **không** làm ở Phase 7; chúng được gộp vào giai đoạn F của kế hoạch này (LD-D36).

## 3. Bối cảnh kỹ thuật

| Mục | Giá trị |
| --- | --- |
| Ngôn ngữ | Python 3.13, chỉ thư viện chuẩn; JavaScript cổ điển cho task pane |
| Nền dùng lại | `sources/stream/{reader,profile,model,sample,scan}.py`, `coordinator/jobs.py`, `coordinator/endpoints/large.py`, `tools/flow_check.py`, `tools/make_f012.py` |
| Dùng lại của tính năng khác | `sources/assistant_problem_scope.py` (`scope_payload`, `build_problem_scope`) và adapter phạm vi bài toán của 007; `assistant_cells` cho nhận dạng ngày; `canonical_hash` |
| Không dùng | Danh mục Typed và bộ biên dịch Power Query (quy tắc chỉ chạy trong coordinator); chế độ M nâng cao |
| Bộ nhớ | Không nạp cả file. Cấu trúc theo dòng lớn dùng file tạm sqlite như `profile.py` |
| Giới hạn | LD-D22 của 012 giữ nguyên. Bảng tra của `rules/lookup` không quá 100.000 dòng. `replace_values` tối đa 500 cặp. Gộp nhóm tối đa 200 giá trị |

## 4. Cấu trúc

```text
pbip_assistant/sources/stream/
  notices.py      mới  khối báo của lượt A (số âm, 0 đáng ngờ, mã không khớp, cách viết)
  cards.py        mới  lượt B: bằng chứng, đề xuất, mẫu câu
  rules.py        mới  danh mục, kiểm tham số, đề xuất, xem trước, rulesHash, áp một ô
  grouping.py     mới  gói gộp nhóm, kiểm phản hồi, bảng tra
  library.py      mới  thư viện quy tắc và sổ nhu cầu trên máy
  clean.py        mới  lượt C: áp theo thứ tự, tổng kiểm soát, ghi file, schema, đối chiếu
  profile.py, scan.py   sửa  gọi notices trong lượt A; không đổi dataProfile / dataModel
pbip_assistant/coordinator/endpoints/
  large.py        sửa  điều phối; phần thân mới đặt trong large_clean.py
  large_clean.py  mới  các lệnh cards/*, rules/*, grouping/*, problems, clean/*
pbip_assistant/coordinator/server.py   sửa  đăng ký đường mới, tham số bộ trả lời gộp nhóm, đường dẫn thư viện
pbip_assistant/adapters/codex/large_grouping.py   mới  adapter gộp nhóm
pbip_assistant/schemas/codex_large_grouping_response.schema.json   mới
pbip_assistant/excel_addin/large_flow.js   mới  giao diện bước 1–8
pbip_assistant/excel_addin/{taskpane.html,taskpane.js,taskpane_core.js,preparation_runtime.js,preparation_bridge.js}   sửa
tools/make_f013.py   mới  bộ phụ F013-X
tools/flow_check.py  sửa  K5–K8, --scale large tới 8
specs/013-large-data-clean-rules/acceptance.md   mới  sổ bằng chứng
```

Trạng thái theo phiên của bước 5–8 (thẻ, quyết định, quy tắc, bảng tra, bài toán, thư mục đích, kết quả lượt C) đi cùng cơ chế dọn khi phiên đóng mà Phase 7 thêm vào `large.py`. Không đọc thành viên riêng của module khác ngoài những chỗ đã có.

## 5. Giai đoạn và phụ thuộc

| Giai đoạn | Chặng nghiệm thu | Nội dung | Mức kiểm | Phụ thuộc |
| --- | --- | --- | --- | --- |
| A | `013A` | Sổ bằng chứng; `make_f013.py`; khung K5–K8; đăng ký đường mới (501) | `--through 4` không đổi | `012P7M` |
| B | `013B` | Khối báo; lượt B; thẻ khoá | K5 | A |
| C | `013C` | Quy tắc ngày, thay giá trị, bảng tra hai cột; sổ nhu cầu; thư viện; gộp nhóm | K6 | B |
| D | `013D` | Bài toán | K7 | C |
| E | `013E` | Lượt C: kiểm và ghi file sạch; đo trên `F012-L` | K8 | D |
| F | `013F` | Giao diện bước 1–8; dấu sheet mẫu; `--scale large` tới 8; tài liệu và `AGENTS.md` | `--through 8`, `node --check` | E |

Mỗi chặng kết thúc bằng một file `READY-<chặng>-r<n>.md` trong `.artifacts/handover/`; người kiểm chạy lại `flow_check`, soi commit, ghi `VERDICT`. Chặng sau chỉ bắt đầu sau `VERDICT: ACCEPT`.

## 6. Thiết kế từng phần

**Khối báo (lượt A).** Đếm trong cùng vòng lặp dòng của `scan.py`: số âm và số 0 đáng ngờ cần kiểu của ô ở cấp dòng nên tính ngay khi dòng đi qua; mã không khớp và nhóm cách viết tính sau lượt, từ bộ đếm giá trị theo cột đã có (`iter_counts`, `value_index`). Không thêm trường nào vào `dataProfile` hay `dataModel`, để K2(a) của 012 còn nguyên.

**Lượt B.** Chỉ mở bảng có khoá ngoại. Bỏ dòng giống hệt bằng cùng cách lượt A đã tách dòng lặp (hash khoá và hash dòng trong sqlite tạm), để `tableRows` khớp `rowCount − identicalRows`. Với mỗi khoá ngoại giữ một bộ cộng `Decimal` cho từng cột số trên các dòng có ô khoá trống, và một bộ cộng cho cả bảng. Đề xuất và câu là hàm thuần của bằng chứng; đặt trong `cards.py` để bộ kiểm so từng ký tự.

**Quy tắc.** `rules.py` có một hàm áp cho mỗi loại, nhận một ô (hoặc một dòng cho bảng tra) và trả giá trị mới cùng cờ "đã đổi" hoặc "chưa xử lý". Lượt C và xem trước dùng chung hàm này; xem trước chạy hàm trên bộ đếm giá trị của lượt A (mỗi giá trị khác nhau một lần, nhân với số dòng) nên không cần đọc lại file. Cột ngày có trên 50.000 giá trị khác nhau thì `rowsChanged` của xem trước lấy từ `dateEvidence`.

**Bảng tra hai cột.** Kiểm duy nhất bằng một lượt đọc bảng tra ngay trong lệnh, giới hạn 100.000 dòng, giữ `hash(khoá ghép) → vị trí` trong bộ nhớ. Lượt C nạp bảng tra vào một từ điển theo khoá ghép trước khi đọc bảng chính.

**Gộp nhóm và bài toán.** Hai đường gửi cho AI. Gộp nhóm có adapter và schema phản hồi riêng; bài toán dùng lại adapter phạm vi của 007. `create_server` nhận bộ trả lời cho cả hai để bộ kiểm tiêm bộ trả lời cố định; không có bộ trả lời thì lệnh trả lỗi adapter hiện có, không gọi mạng.

**Thư viện và sổ nhu cầu.** Hai file JSON trong một thư mục dữ liệu của ứng dụng trên máy; đường dẫn là tham số của `create_server` để bộ kiểm trỏ sang thư mục tạm. Ghi bằng cách ghi file tạm rồi đổi tên.

**Lượt C.** Một vòng lặp cho mỗi bảng: bỏ dòng lặp, áp thẻ, áp quy tắc theo thứ tự, xử lý ô trống, chọn cột, cộng tổng, ghi. Chế độ `check` chạy cùng vòng lặp với bộ ghi rỗng. Ghi vào thư mục con tạm trong thư mục đích, tính hash khi ghi, rồi đổi tên từng file ra ngoài và ghi file dấu sau cùng. Kiểm `stamp` nguồn sau mỗi bảng.

**Giao diện.** `large_flow.js` theo bố cục và câu chữ của `.artifacts/prototype/large_flow_demo.html` cho bước 1–7; bước 8 thêm: chọn thư mục đích, nút "Chạy kiểm", nút "Ghi file sạch", bảng kết quả theo quy tắc và theo bảng. Dữ liệu vào DOM bằng `textContent`.

## 7. Thay đổi ranh giới

Ghi vào `AGENTS.md` ở giai đoạn F, theo mục 8 của spec: nơi ghi mới (thư mục đích file sạch), đường gửi gộp nhóm, dùng lại đường gửi cấu trúc cho bài toán của luồng lớn, và giới hạn LD-D22 cùng lệnh `tools/flow_check.py` (phần T034 của 012).

## 8. Rủi ro đã biết

| Rủi ro | Cách xử lý |
| --- | --- |
| Lượt C trên 2.000.000 dòng chậm hoặc tốn bộ nhớ | Đo ở giai đoạn E trên `F012-L`; bộ nhớ đỉnh vượt khoảng 200 MB là điều kiện dừng |
| Nhận dạng ngày của quy tắc lệch với `dateEvidence` của bộ đo cũ | Quy tắc dùng chính `assistant_cells`; K6 so `evidence.shapes` với số bộ kiểm tự tính |
| Thêm `notices` làm đổi `dataProfile` / `dataModel` | Cấm trong hợp đồng; K2(a) và K2(d) chạy lại ở mọi mức |
| Hộp chọn thư mục đích dùng chung cơ chế với thư mục nguồn và ghi đè nó | Ghi nhớ thư mục đích ở một chỗ riêng theo phiên; K8 chạy lại K1 sau khi đặt thư mục đích |
| Sửa `server.py` và các file task pane đang có sửa chưa commit của chủ dự án | Dùng quy trình tách commit của `NEXT-012US4.md`; xung đột thì dừng |
| Phản hồi AI gộp nhóm sai dạng | Schema phản hồi đóng; kiểm lại từng giá trị với bộ đếm của lượt A |
| Giao diện chưa chạy trên Excel thật | Ghi `Not run` / `Blocked`; chủ dự án chạy tay theo quickstart của 012 mục 4 và các bước mới |

## 9. Chưa làm trong kế hoạch này

Power BI qua MCP (LD-D35); trang báo cáo; đối chiếu sau khi nạp; nguồn SQL; tra theo khoảng. Ba giới hạn còn lại của 012 không được xử lý ở đây: quan hệ nhiều cột nguồn không được đo ở bước 2; bảng có nhiều cột gần-khoá lấy mục dòng lặp đầu tiên; lượt đọc lại khoá ghép không báo tiến trình.

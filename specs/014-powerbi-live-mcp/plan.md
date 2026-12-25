# Kế hoạch 014 · Power BI Live MCP: mô hình, chỉ số, đối chiếu

**Ngày** 2026-12-17 · **Spec** [spec.md](spec.md) · **Hợp đồng** [contracts/workflow-io.md](contracts/workflow-io.md) · **Tasks** [tasks.md](tasks.md)

## 1. Tóm tắt

Làm bước 9–10 của luồng dữ liệu lớn trên nền bước 1–8: một lõi Python nối vào Power BI Desktop đang mở qua MCP server của Microsoft, dựng mô hình bằng code cứng từ thư mục file sạch, Refresh, đối chiếu số dòng và tổng, rồi dùng AI viết công thức chỉ số có chạy thử. Lõi và CLI làm trước (lớp 1); bước 9–10 trong task pane làm sau (lớp 2).

Cách làm giữ như 012 và 013: mỗi bước một mức kiểm K trong `tools/flow_check.py`, viết trước code và phải `FAIL` trước; giá trị mong đợi do bộ kiểm tự tính; không unit test, không tạo lại `tests/`. K9–K10 chạy trên một MCP giả.

## 2. Điều kiện đầu vào

- Feature 013 đã được nghiệm thu ở tầng tự động (chặng `013F` r2, HEAD `6d192bd`): `py -B tools/flow_check.py --through 8` cho `pass=965 fail=0 not_run=3`.
- Chủ dự án đã duyệt bốn tài liệu của 014 và trả lời các điểm mở ở mục 9.
- Không cần Power BI Desktop hay MCP thật cho các chặng `014A`–`014E`. Chặng `014F` (xác minh MCP thật) cần chủ dự án cài MCP server.

## 3. Bối cảnh kỹ thuật

| Mục | Giá trị |
| --- | --- |
| Ngôn ngữ | Python 3.13, chỉ thư viện chuẩn (`subprocess`, `json`, `threading`, `decimal`, `csv`); JavaScript cổ điển cho task pane |
| Phụ thuộc lúc chạy, không phải Python | Power BI Desktop (đã có trên máy); Power BI Modeling MCP server của Microsoft (**chưa cài**), do người dùng cài, khởi động bằng một lệnh cấu hình được |
| Nền dùng lại | Thư mục file sạch của bước 8; `coordinator/jobs.py`; `endpoints/large_clean.py` (thư mục đích theo phiên, trạng thái lượt C, bài toán); `adapters/codex/execution.py` và kiểu adapter có schema đóng; `tools/flow_check.py` |
| Không dùng | `powerbi/tmdl.py`, `powerbi/pbir.py`, `tools/tmdl_bridge` (chỉ đọc PBIP, không liên quan mô hình đang mở); danh mục Typed; M nâng cao |
| Bộ nhớ | Đọc file sạch theo luồng cho kiểm hash, kiểm khoá, tìm khoảng ngày. Không nạp cả file |
| Giới hạn | LD-D22 giữ nguyên. Công thức tối đa 4.000 ký tự; tối đa 10 bài toán (như bước 7) |

## 4. Cấu trúc

```text
pbip_assistant/powerbi/live/
  __init__.py
  __main__.py       CLI: build, measures, doctor
  clean_input.py    đọc và kiểm thư mục file sạch; kiểm khoá; khoảng ngày
  mcp_client.py     JSON-RPC 2.0 qua stdio với tiến trình con; thời gian chờ; đóng sạch
  adapter.py        12 thao tác trừu tượng; nạp bảng ánh xạ; kiểm tools/list
  mappings/fake.json    bảng ánh xạ tham chiếu cho MCP giả
  mappings/microsoft.json   chỉ được tạo ở chặng 014F, sau xác minh
  mquery.py         dựng truy vấn M và biểu thức bảng lịch (hàm thuần)
  build.py          bước 9: thứ tự việc, idempotent, đối chiếu
  measures.py       bước 10: gói AI, kiểm tham chiếu, chạy thử, sửa một lần, xung đột
pbip_assistant/adapters/codex/large_measures.py          adapter AI cho chỉ số
pbip_assistant/schemas/codex_large_measure_response.schema.json
pbip_assistant/sources/stream/clean.py                    sửa: ghi thêm mo_hinh.json
pbip_assistant/coordinator/endpoints/large_clean.py       sửa: truyền dữ liệu cho mo_hinh.json
pbip_assistant/coordinator/endpoints/large_pbi.py         mới: các lệnh pbi/*
pbip_assistant/coordinator/server.py                      sửa: đăng ký đường, hai tham số tiêm
pbip_assistant/excel_addin/large_flow.js                  sửa: bước 9–10
tools/fake_pbi_mcp.py     MCP giả cho K9–K10
tools/flow_check.py       sửa: K9, K10, --through tới 10
specs/014-powerbi-live-mcp/acceptance.md                  sổ bằng chứng
```

Lõi `powerbi/live` không import gì từ `coordinator/`; coordinator gọi lõi. Trạng thái theo phiên của bước 9–10 (lần dựng, đề xuất chỉ số) đi cùng cơ chế dọn khi phiên đóng đã có.

## 5. Giai đoạn và phụ thuộc

| Giai đoạn | Chặng | Nội dung | Mức kiểm | Phụ thuộc |
| --- | --- | --- | --- | --- |
| A | `014A` | Sổ bằng chứng; `mo_hinh.json` ở bước 8; MCP giả; khung K9–K10; `mcp_client.py` và `adapter.py` với bảng ánh xạ giả; `doctor` | K8 không đổi; khung K9 FAIL | 013 |
| B | `014B` | Lõi bước 9 và CLI `build` | K9 phần lõi | A |
| C | `014C` | Lõi bước 10, adapter AI và CLI `measures` | K10 phần lõi | B |
| D | `014D` | Lệnh HTTP `pbi/*`; nối `JobRegistry`; khoá giữa bước | K9, K10 đầy đủ | C |
| E | `014E` | Bước 9–10 trong task pane; mô phỏng; tài liệu và `AGENTS.md` | `--through 10`, `node --check` | D |
| F | `014F` | Xác minh MCP thật: `doctor` trên bản cài thật, ghi `mappings/microsoft.json`, kiểm tay trên Power BI Desktop | Danh sách kiểm tay | E, và chủ dự án cài MCP |

Mỗi chặng kết thúc bằng `READY-<chặng>-r<n>.md` trong `.artifacts/handover/`; người kiểm chạy lại `flow_check`, soi commit, ghi `VERDICT`. Chặng sau chỉ bắt đầu sau `VERDICT: ACCEPT`. Chặng F có phần chỉ chủ dự án làm được.

## 6. Thiết kế từng phần

**`mo_hinh.json`.** Lượt C nhận thêm dữ liệu đã có sẵn trong trạng thái phiên (`dataModel` của lần quét, quyết định thẻ, danh sách bài toán) và ghi file trong cùng thư mục con tạm. Đây là thay đổi duy nhất của code 013; mọi phản hồi và file khác giữ nguyên. Thư mục do bản cũ ghi vẫn được nhận để ghi đè.

**Client MCP.** Một tiến trình con; một luồng đọc stdout tách dòng JSON; hàng đợi phản hồi theo `id`; mỗi lệnh có thời gian chờ; stderr được đọc bỏ để không tắc ống. Đóng: gửi kết thúc, chờ ngắn, rồi `terminate`, rồi `kill`. Không dùng shell để khởi động; lệnh là danh sách đối số.

**Adapter và bảng ánh xạ.** Mỗi thao tác trừu tượng là một mục trong file JSON: tên công cụ, cách dựng tham số từ đầu vào, cách đọc kết quả, hash của `inputSchema`. Lõi không biết tên công cụ thật. Với MCP giả, bảng ánh xạ do dự án định nghĩa. Với MCP thật, bảng chỉ được ghi ở chặng F sau khi chạy `doctor` trên bản cài thật và đối chiếu từng thao tác; một thao tác cần nhiều lệnh thật (hoặc không có lệnh tương ứng) được xử lý trong adapter, không đổi lõi. Nếu MCP thật không làm được một thao tác bắt buộc (ví dụ đánh dấu bảng ngày, tạo tham số M, Refresh), đó là điều kiện dừng: báo chủ dự án, không lách.

**Bước 9.** Một danh sách việc tuyến tính; mỗi việc là "đọc trạng thái hiện có, so, rồi tạo hoặc sửa hoặc bỏ qua". Dấu của công cụ là chú thích cấp mô hình `LocalDataCopilot.cleanId`; đối tượng do công cụ tạo được nhận ra bằng tên nằm trong `mo_hinh.json` cộng chú thích đó. Không có lệnh xoá nào trong lõi ở đợt này.

**Truy vấn M và bảng lịch.** Hàm thuần trả chuỗi; bộ kiểm dựng lại chuỗi độc lập và so từng ký tự. Bảng lịch là bảng tính bằng DAX (`CALENDAR` cùng các cột dẫn xuất), khoảng ngày do lõi tìm trên file sạch, nên không phụ thuộc Auto Date/Time.

**Đối chiếu.** Một truy vấn mỗi bảng. Giá trị trả về được đổi sang `Decimal` qua chuỗi; so chính xác với `doi_chieu.json`. Nếu trên Power BI thật cột `number` (số thực kép) cho tổng lệch ở chữ số thứ 15 trở đi so với tổng thập phân, đó là điều kiện dừng ở chặng F: báo số đo và hỏi chủ dự án về kiểu cột (số thập phân cố định) hoặc dung sai; không tự nới.

**Bước 10.** Tham chiếu trong công thức được tách bằng một bộ quét ký tự nhỏ (chuỗi trong nháy kép, tên bảng trong nháy đơn, tên trong ngoặc vuông), không phải bộ phân tích DAX đầy đủ; mục tiêu là chặn tên lạ và từ khoá cấm trước khi chạy, còn đúng sai ngữ nghĩa do lần chạy thử trên dữ liệu thật quyết. Chạy thử dùng `DEFINE MEASURE` nên mô hình không đổi trước khi người dùng duyệt.

**Coordinator.** `create_server` nhận thêm hai tham số tiêm: lệnh khởi động MCP và bộ trả lời chỉ số. Bộ kiểm tiêm MCP giả và bộ trả lời cố định. Loại việc nền: `JobRegistry` hiện có ba loại và xoá việc cũ cùng loại; bước 9 và bước 10 cần loại riêng để không xoá kết quả lượt A, B, C. Thêm loại việc là sửa `jobs.py` (một dòng) và phải được ghi rõ trong task.

**Task pane.** Hai màn hình mới trong `large_flow.js`, theo phong cách bước 8: chọn cửa sổ Power BI, danh sách việc có trạng thái, bảng đối chiếu, danh sách chỉ số với công thức, kết quả chạy thử và nút duyệt. Chưa có bản demo cho hai màn hình này; chủ dự án duyệt mô phỏng ở chặng E.

## 7. Thay đổi ranh giới

Ghi vào `AGENTS.md` ở chặng E, theo mục 8 của spec: nơi ghi mới (mô hình của cửa sổ Power BI Desktop đã chọn); phụ thuộc lúc chạy mới (MCP server); đường gửi AI mới (chỉ số); MCP giả không phải bằng chứng Power BI Desktop.

## 8. Rủi ro đã biết

| Rủi ro | Cách xử lý |
| --- | --- |
| Tên công cụ, schema và khả năng của MCP thật chưa được kiểm trên máy này | Adapter và bảng ánh xạ tách riêng; `doctor`; chặng F; thiếu khả năng bắt buộc thì dừng |
| MCP giả hành xử khác MCP thật, nên K9–K10 đạt mà Desktop thật hỏng | LD-R15; chặng F có danh sách kiểm tay; không ghi là đạt từ MCP giả |
| Tổng số thực kép trong Power BI lệch tổng thập phân | Điều kiện dừng ở chặng F; quyết định kiểu cột hoặc dung sai thuộc chủ dự án |
| Truy vấn M cố định không đọc đúng CSV có xuống dòng trong ô hoặc ký tự đặc biệt | File sạch do công cụ ghi theo một định dạng duy nhất; chặng F kiểm bằng dữ liệu tổng hợp có các ký tự đó |
| Lệnh ghi lên mô hình người dùng đang làm việc | Chỉ mô hình trống hoặc mang dấu; không có lệnh xoá; không lưu file thay người dùng |
| Thông báo lỗi DAX của Power BI chứa giá trị ô và bị gửi cho AI | Adapter phân loại lỗi thành `kind`; nguyên văn không rời adapter |
| Sửa `server.py`, `large_flow.js`, `AGENTS.md` đang có sửa chưa commit của chủ dự án | Quy trình tách commit của `NEXT-012US4.md`; xung đột thì dừng |
| Huỷ giữa chừng để mô hình dở | Mọi việc idempotent; chạy lại hoàn tất; phản hồi nêu rõ |
| AI viết công thức đúng cú pháp nhưng sai nghĩa | Người dùng xem công thức và giá trị chạy thử rồi mới duyệt; AI không duyệt |

## 9. Điểm mở cần chủ dự án xác nhận trước khi giao việc

1. Bước 8 ghi thêm `mo_hinh.json` (thay đổi nhỏ ở code 013) — đồng ý, hay truyền bài toán và quan hệ cách khác?
2. Thứ tự "chạy thử, người dùng duyệt, rồi mới tạo chỉ số" thay cho "tạo rồi chạy thử" — đồng ý?
3. Chỉ dựng vào mô hình trống hoặc do công cụ dựng trước đó — đồng ý?
4. Đối chiếu không dung sai; nếu Power BI thật lệch vì số thực kép thì dừng và hỏi — đồng ý?
5. Bảng `Calendar` chỉ tạo khi có bài toán dùng một cột `date` — đúng ý "bài toán cần so sánh kỳ"?
6. Thêm một loại việc nền vào `jobs.py` cho bước 9–10 — đồng ý?
7. Ai cài MCP server và khi nào (cần cho chặng F)?

## 10. Chưa làm trong kế hoạch này

Trang báo cáo và PBIR; Power BI Service; nguồn SQL; lưu `.pbix`; bảo mật mức dòng; các ghi chú còn treo của 012–013 (câu lý do khi tổng âm, `sample/prepare` đồng bộ, quan hệ nhiều cột nguồn, kiểm tay Excel thật của T131).

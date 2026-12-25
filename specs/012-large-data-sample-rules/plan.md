# Kế hoạch 012 · Dữ liệu lớn: đo trên file, xem trên mẫu, sửa bằng quy tắc

**Thư mục** `specs/012-large-data-sample-rules` · **Ngày** 2026-12-10 · **Đặc tả** [spec.md](spec.md) · **Nghiên cứu** [research.md](research.md) · **Thực thể** [data-model.md](data-model.md) · **Đầu vào/đầu ra từng bước** [contracts/workflow-io.md](contracts/workflow-io.md) · **Cách chạy kiểm** [quickstart.md](quickstart.md)

**Phạm vi của kế hoạch này:** đợt 0 và đợt 1 ở mức đủ để giao việc. Đợt 2 và 3 có hợp đồng đầu vào/đầu ra và phép kiểm, nhưng cần một lượt lập plan riêng trước khi làm. Đã có [tasks.md](tasks.md) (T001–T034); chưa có dòng code nào của luồng này.

## 1. Tóm tắt

Bài toán: công ty sữa có `ban_hang.csv` 2.000.000 dòng, `khach_hang.csv` 40.000 dòng, `san_pham` 800 dòng, cần ba câu trả lời trên Power BI. Sản phẩm hiện không nhận được hai file đầu.

Cách làm: coordinator đọc thẳng file trên đĩa theo luồng và đo mọi thứ trên toàn bộ file; Excel chỉ nhận một mẫu lấy theo khách hàng để người dùng nhìn; mọi cách sửa là quy tắc; con số cuối do Power BI tính và được đối chiếu với lượt chạy thử.

| Bước | Vào | Ra | Đợt |
| --- | --- | --- | --- |
| 1 Chọn nguồn | thư mục, file được tick | danh sách file kèm cách đọc; câu hỏi định dạng nếu có | 1 |
| 2 Lượt đọc A | một lần bấm | hồ sơ cột, khoá, tỷ lệ khớp mã, dòng lặp, kế hoạch mẫu; tiến trình; huỷ được | 1 |
| 3 Phát hiện | — | danh sách phát hiện về cấu trúc; quyết định dòng lặp | 1 |
| 4 Mẫu vào Excel | xác nhận | sheet mẫu có nhãn và dấu; bảng nhỏ vào đủ; trợ lý từ chối sheet mẫu làm nguồn | 1 |
| 5 Bài toán | các câu hỏi kinh doanh | bảng và cột mỗi bài toán dùng (AI chỉ thấy cấu trúc) | 2 |
| 6 Lượt đọc B | — | thẻ quyết định kèm số dòng và số tiền trên toàn file | 2 |
| 7 Quy tắc | bấm vào phát hiện; nhờ AI gộp nhóm | danh sách quy tắc có thứ tự; bảng tra gộp nhóm | 2 |
| 8 Lượt đọc C | một lần bấm | mỗi quy tắc: dòng đổi, dòng sót; số dòng và tổng sau quy tắc | 2 |
| 9 Gói xuất | thư mục đích | truy vấn, chỉ số, mô tả trang, số đối chiếu | 3 |
| 10 Đối chiếu | số Power BI hiển thị | khớp hay lệch từng bảng | 3 |

Chi tiết từng bước, kèm ví dụ JSON và phép kiểm: [contracts/workflow-io.md](contracts/workflow-io.md).

## 2. Bối cảnh kỹ thuật

| Mục | Giá trị |
| --- | --- |
| Ngôn ngữ | Python 3.13, chỉ thư viện chuẩn; JavaScript thuần cho task pane (script cổ điển, không module) |
| Phụ thuộc mới | Không |
| Lưu trữ | Bộ nhớ của coordinator theo phiên; thư mục tạm có đánh dấu cho file mẫu; một file JSON trên máy cho thư viện quy tắc (đợt 2) |
| Nền tảng | Windows, Excel Desktop; coordinator chạy trên máy người dùng |
| Kiểm | `py tools/flow_check.py --through N`: kiểm cộng dồn theo bước qua HTTP thật, thay cho bộ unit test (research B12) |
| Mục tiêu hiệu năng | Không có ngưỡng thời gian (LD-D06). Ghi mốc thời gian và bộ nhớ đỉnh trên `F012-L` |
| Ràng buộc | Không nạp cả file vào bộ nhớ; file gốc chỉ đọc; không gửi giá trị ô ngoài các đường đã ghi; không nới chốt chặn hiện có |
| Quy mô | 2.000.000 dòng × 10 cột, 180 MB cho bảng lớn nhất; giới hạn riêng của luồng ở research B11 |

Không còn mục nào "cần làm rõ" về nghĩa. Bốn điểm chưa đo được giao cho đợt 0 (research mục C).

## 3. Đối chiếu nguyên tắc dự án

| Nguyên tắc | Kết quả | Ghi chú |
| --- | --- | --- |
| I. Giữ quyền sở hữu hợp đồng và ranh giới module | Đạt | Đọc và đo nằm trong `sources`; việc chạy nền và lệnh HTTP nằm trong `coordinator`; hợp đồng `dataProfile`/`dataModel` của 006/007 được dùng lại, không sửa |
| II. Giữ nguyên nguồn và phê duyệt chính xác | Đạt | File gốc chỉ đọc; mẫu ghi vào sheet mới qua đường nhập đã có; quyết định dòng lặp và mọi quy tắc do người dùng duyệt |
| III. Giữ giới hạn thực thi và công bố | Đạt ở đợt 1 | Đợt 1 không gửi gì cho AI. Đợt 2 thêm đúng một đường gửi mới (gộp nhóm), phải ghi vào `AGENTS.md` trước khi làm |
| IV. Tôn trọng giới hạn năng lực | Đạt ở đợt 1 | Đợt 1 không đụng danh mục Typed hay bộ biên dịch. Đợt 2–3 đổi hai ranh giới; xem mục 8 |
| V. Kiểm ở đúng lớp bị ảnh hưởng | Đạt, có điều chỉnh | Kiểm qua HTTP thật trên dữ liệu tổng hợp; phần chỉ Excel thật mới kiểm được ghi `Not run`. Không có bộ unit test theo yêu cầu của chủ repo |

Sau khi thiết kế xong: không phát sinh vi phạm mới.

## 4. Cấu trúc

```text
specs/012-large-data-sample-rules/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/workflow-io.md
└── checklists/requirements.md

pbip_assistant/
├── sources/stream/              # mới
│   ├── reader.py                # sinh dòng theo luồng cho CSV và XLSX; nhận dạng cách đọc
│   ├── profile.py               # bộ đếm theo cột, khoá, dòng lặp; dựng dataProfile
│   ├── model.py                 # quan hệ và dataModel từ các bộ đếm
│   ├── sample.py                # hash khoá, thang ngưỡng, trần, kế hoạch mẫu, ghi file mẫu
│   └── scan.py                  # điều phối một lượt đọc; tiến trình; kiểm cờ huỷ
├── coordinator/
│   ├── jobs.py                  # mới: việc chạy nền theo phiên
│   └── endpoints/large.py       # mới: các lệnh /api/large/*
├── sources/assistant_ingest.py  # sửa: từ chối sheet mẫu (AF_SAMPLE_SOURCE)
└── excel_addin/
    ├── large_flow.js            # mới: chọn nguồn, tiến trình, phát hiện, ghi mẫu
    ├── taskpane.html, taskpane.js, taskpane_core.js   # sửa: nạp script mới, điểm vào, năng lực
    └── preparation_runtime.js   # sửa: gắn dấu và nhãn lên sheet mẫu sau khi nhập

tools/
├── make_f012.py                 # mới: sinh F012-S / F012-L và expected.json
└── flow_check.py                # mới: kiểm cộng dồn theo bước
```

Quyết định cấu trúc: thêm một gói con trong `sources` và hai file trong `coordinator`, theo bảng ranh giới của `ARCHITECTURE.md`. Luồng nhập đầy đủ hiện có không bị sửa ngoài một chỗ: từ chối sheet mẫu.

## 5. Đợt 0 · Đo và gỡ điểm mù

Không sửa hành vi sản phẩm, trừ việc bỏ lớp che lỗi ở 0.1.

| Việc | Vào | Ra | Xong khi |
| --- | --- | --- | --- |
| 0.1 Lỗi "Không thể đọc lựa chọn hiện tại" | 5 file CSV tổng hợp, lặp lại thao tác tick | `error.path` và `error.detail` thật của lệnh `/api/preparation/*` bị từ chối | Nêu được lệnh nào, trường nào; sửa nếu nằm trong task pane, hoặc báo cáo kèm bằng chứng |
| 0.2 `tools/make_f012.py` | hạt giống, cỡ `S` hoặc `L` | ba file nguồn và `expected.json` | Bộ tạo tự khẳng định bốn điều kiện của hợp đồng mục 0; chạy hai lần cho file giống hệt |
| 0.3 Mốc XLSX lớn | file XLSX tổng hợp khoảng 150 MB | thời gian, bộ nhớ đỉnh, kích thước bảng chữ dùng chung | Có số đo, và một ngưỡng từ chối cho research B3 |
| 0.4 Mốc bộ đếm | `F012-L` | bộ nhớ đỉnh của cách đếm ở research B4 | Quyết giữ cách đếm trong bộ nhớ hay chuyển sang file tạm |
| 0.5 Trần ghi vào Excel thật | nhập theo bậc trên Excel thật | số byte gói và số dòng ở bậc cuối còn đạt | Có số đo, hoặc `Blocked` kèm lý do. Cần người dùng sideload manifest |

0.3 và 0.4 cần một bản nháp của `reader.py`; nếu số đo buộc đổi thiết kế thì sửa research và hợp đồng trước khi sang đợt 1.

## 6. Đợt 1 · Bước 1 đến 4

Thứ tự theo phụ thuộc. Mỗi việc xong khi mức kiểm của nó đạt **và mọi mức trước nó vẫn đạt**.

| Việc | Nội dung | Phụ thuộc | Kiểm |
| --- | --- | --- | --- |
| 1.1 | `tools/flow_check.py`: dựng coordinator ở cổng tạm, sinh `F012-S`, khung in `PASS` / `FAIL` / `NOT RUN`; mức K1 viết trước, chạy ra `FAIL` | 0.2 | — |
| 1.2 | `reader.py`: nhận dạng cách đọc trên 1 MiB đầu; sinh dòng CSV và XLSX theo luồng; giới hạn riêng của luồng | 0.3 | — |
| 1.3 | `endpoints/large.py`: `select`, `reading`; mã lỗi bước 1 | 1.2 | **K1** |
| 1.4 | `coordinator/jobs.py`: việc chạy nền, tiến trình, huỷ, mỗi phiên một việc | — | — |
| 1.5 | `profile.py`: bộ đếm theo cột, cột gần-khoá, dòng lặp giống hệt và khác nội dung; dựng `dataProfile` | 1.2, 0.4 | — |
| 1.6 | `model.py`: khoá, quan hệ, cảnh báo; dựng `dataModel` bằng từng trường với bộ đo hiện có trên dữ liệu nhỏ | 1.5 | — |
| 1.7 | `sample.py`: hash khoá, khoá mặc định, thang ngưỡng, trần, kế hoạch mẫu | 1.5 | — |
| 1.8 | `scan.py` và các lệnh `scan/start`, `status`, `cancel`, `result` | 1.4–1.7 | **K1–K2** |
| 1.9 | Lệnh `duplicate-decision` | 1.8 | **K1–K3** |
| 1.10 | Ghi file mẫu vào thư mục tạm; lệnh `sample/prepare`, `confirm`, `resample`; dọn thư mục tạm | 1.8 | — |
| 1.11 | Từ chối sheet mẫu trong `/api/assistant/ingest` (`AF_SAMPLE_SOURCE`) | 1.10 | **K1–K4** |
| 1.12 | Giao diện: điểm vào ở bước Nguồn, thanh tiến trình và nút huỷ, danh sách phát hiện, quyết định dòng lặp, ghi mẫu, gắn nhãn và dấu, thông báo từ chối sheet mẫu | 1.9, 1.11 | K1–K4 vẫn đạt; phần Excel thật theo quickstart mục 4 |
| 1.13 | `--scale large`: chạy K1–K4 trên `F012-L`, ghi mốc thời gian và bộ nhớ | 1.11 | Có mốc; không có ngưỡng đạt/trượt |
| 1.14 | Tài liệu: `CURRENT_STATUS.md`, `ARCHITECTURE.md` (gói mới, việc chạy nền), `ASSISTANT_FLOW_SPEC.md`, năng lực `largeDataV1` ở bootstrap | 1.12 | — |

1.4 độc lập với 1.2–1.3. 1.6 và 1.7 độc lập với nhau sau 1.5.

**Nguyên tắc kiểm của đợt này**

- Giá trị mong đợi nằm trong `expected.json` do bộ tạo dữ liệu tính, có trước khi viết code của bước.
- Mỗi lần chạy `--through N` bắt đầu từ thư mục tạm và coordinator mới, chạy lại mọi bước 1..N, và kiểm file gốc còn nguyên từng byte sau cùng.
- Một `FAIL` ở mức thấp hơn chặn việc đang làm, kể cả khi mức của việc đó đạt.
- Kết quả ghi vào `acceptance.md` của thư mục này: lệnh, commit, số `PASS` / `FAIL` / `NOT RUN`, thời gian.

## 7. Đợt 2 và 3 · Chưa lập plan chi tiết

| Đợt | Bước | Việc phải làm trước khi lập plan |
| --- | --- | --- |
| 2 | 5–8 | Kiểm xem "thay giá trị" làm được bằng bảng tra và phép nối bảng, "ngày hai kiểu" làm được bằng phép thêm cột hay không (LD-FR16). Thiết kế bộ chạy quy tắc theo luồng. Ghi đường gửi gộp nhóm vào `AGENTS.md` |
| 3 | 9–10 | Thiết kế đường biên dịch riêng cho gói xuất (được mở file đã chọn). Chọn định dạng `model.json` và `pages.json`. Ghi ngoại lệ mở file vào `AGENTS.md` |

Mức kiểm K5–K10 đã định nghĩa trong hợp đồng; khi làm, mỗi mức vẫn chạy lại toàn bộ các mức trước.

## 8. Thay đổi ranh giới

| Ranh giới hiện tại | Thay đổi | Khi nào |
| --- | --- | --- |
| Giới hạn 64 MB mỗi file, 128 MB mỗi lần nhập, 100.000 dòng | Giữ nguyên cho luồng nhập đầy đủ. Luồng mới có giới hạn riêng: 512 MiB mỗi file, 1 GiB cả bộ, 5.000.000 dòng mỗi bảng | Đã chốt 2026-12-11 (LD-D22); áp dụng từ đợt 1 |
| Danh mục Typed đóng ở 15 phép | Có thể thành 17, tuỳ kết quả kiểm ở đợt 2 | Đợt 2 |
| Chỉ gửi giá trị ô sau khi cấp quyền đọc giá trị | Thêm đường gửi danh sách giá trị khác nhau của một cột, không quá 200 giá trị, theo từng lần bấm | Đợt 2 |
| Bộ biên dịch chặn mọi truy vấn mở file | Cho phép trong gói xuất, chỉ file đã chọn | Đợt 3 |

## 9. Đối chiếu 22 quyết định với kế hoạch

| Quyết định | Nằm ở đâu trong kế hoạch | Đợt |
| --- | --- | --- |
| LD-D01 Dữ liệu đầy đủ không vào Excel | Bước 1–2: coordinator đọc file trên đĩa; bước 4: chỉ mẫu vào Excel | 1 |
| LD-D02 Mẫu theo khách hàng | Bước 2, quy tắc chọn mẫu; research B7–B8 | 1 |
| LD-D03 Bảng vượt trần chỉ vào mẫu | Bước 2: ngưỡng "vào đủ"; `khach_hang` thành bảng mẫu trong cả hai cỡ fixture | 1 |
| LD-D04 Dòng lặp là quyết định của người dùng | Bước 2 `duplicateKeys`; bước 3 `duplicate-decision`; K3 | 1 |
| LD-D05 Power BI tính con số | Bước 8 chỉ ra số dòng và tổng kiểm soát; bước 9–10 xuất và đối chiếu; add-in không tính câu trả lời | 2–3 |
| LD-D06 Không ngưỡng thời gian; tiến trình; huỷ | Bước 2 `scan/status`, `scan/cancel`; việc 1.4, 1.13 | 1 |
| LD-D07 Không nhận sửa tay trên sheet mẫu | Bước 4; quickstart mục 4 | 1 |
| LD-D08 Đầu ra là gói xuất | Bước 9 | 3 |
| LD-D09 Truy vấn được mở file đã chọn | Bước 9; K9; mục 8 | 3 |
| LD-D10 Hai phép mới | Bước 7 (`parse_dates`, `replace_values`); mục 7 | 2 |
| LD-D11 Cả CSV và XLSX | Fixture có `san_pham.xlsx`; việc 1.2; việc 0.3 | 0–1 |
| LD-D12 Không nạp cả file; ba lượt đọc | Bước 2, 6, 8 là lượt A, B, C; research B2–B4 | 1–2 |
| LD-D13 Hỏi định dạng trước, đọc liền, rồi liệt kê | Bước 1 hỏi; bước 2 không dừng; bước 3 liệt kê | 1 |
| LD-D14 Trợ lý từ chối sheet mẫu | Bước 4; việc 1.11; K4 | 1 |
| LD-D15 Thư viện quy tắc trên máy | Bước 7; K7 | 2 |
| LD-D16 Gộp nhóm, ngưỡng 200 | Bước 7 `grouping/*`; K7 | 2 |
| LD-D17 Tắt và ẩn M nâng cao | Đã làm 2026-12-10, ngoài kế hoạch này | — |
| LD-D18 AI không tự thêm phép | Bước 7 sổ nhu cầu phép; bước 8 `unhandledShapes`; thư viện quy tắc | 2 |
| LD-D19 Bản hiểu dùng `dataModel` | Bước 2: `dataModel.dataModelHash`; không tạo `understandHash` hay `modelView` | 1 |
| LD-D20 Chạy song song, chung bộ đo | Mục 4: luồng cũ không sửa; K2 so từng trường với bộ đo hiện có | 1 |
| LD-D21 Sửa tại chỗ chỉ cho bảng vào đủ | Bước 4 | 1 |
| LD-D22 Giới hạn riêng của luồng mới | Bước 1 (`LD_SOURCE_LIMIT`), bước 2 (số dòng); việc 1.2; mục 8 | 1 |

## 10. Rủi ro đã biết

| Rủi ro | Xử lý |
| --- | --- |
| Bảng chữ dùng chung của XLSX lớn vẫn phải nạp trọn | Đo ở 0.3; vượt ngưỡng thì từ chối file với lỗi rõ ràng, không cố đọc |
| Bộ đếm khoá tốn bộ nhớ ở vài triệu dòng | Đo ở 0.4; nếu vượt thì chuyển sang file tạm trước khi làm 1.5 |
| Trần ghi vào Excel dựa trên số đo một lần, chưa đo trên Excel thật | Hằng số trần đặt một chỗ; 0.5 đo lại; có cơ chế hạ bậc khi gói thật bị từ chối |
| Kết quả bộ đo mới lệch bộ đo cũ ở vài trường | K2 so từng trường trên dữ liệu nhỏ; trường nào không thể bằng phải được liệt kê trong hợp đồng, không âm thầm bỏ qua |
| Việc chạy nền là khái niệm mới trong coordinator | Giữ `SessionJob` để phiên không hết hạn giữa chừng; mỗi phiên một việc; huỷ bỏ sạch kết quả dở |
| Nhận dạng cách đọc chỉ nhìn 1 MiB đầu | Lỗi giải mã ở giữa file dừng việc với tên file và số dòng; ghi rõ trong hợp đồng |
| Dấu sheet mẫu không chống được người cố ý chép giá trị và sửa | Nói rõ trong research B10; hai lớp chặn chỉ chống nhầm lẫn |
| Không có bộ test hồi quy cho luồng cũ | Luồng cũ chỉ sửa một chỗ (từ chối sheet mẫu); K4 kiểm cả trường hợp bảng thường vẫn được nhận. Thay đổi lớn hơn thì chạy cổng lịch sử ngoài repo như `AGENTS.md` mô tả |
| Prototype trong `.artifacts/prototype` trái với LD-D04 và LD-FR15 | Chỉ dùng để tham khảo giao diện; không lấy code hay truy vấn từ đó |

## 11. Chưa làm trong lượt lập plan này

- `tasks.md` đã có (T001–T034) cho đợt 0 và 1; đợt 2 và 3 chưa có task.
- Chưa có `acceptance.md`; tạo khi chạy mức kiểm đầu tiên.
- Chưa đo gì: mọi con số về trần, bộ nhớ và thời gian trong research là ước lượng hoặc suy từ số đo ngày 07–08/12, và được đánh dấu như vậy.

# Spec 015 · Một lối vào cho dữ liệu từ thư mục: luôn đi quy trình làm sạch

**Cập nhật** 2026-12-17 · **Trạng thái** Chủ dự án đã chốt LD-D48 – D50, LD-D52 – D55, cách xử lý khi server thiếu năng lực, và thứ tự làm (015 trước 014F); LD-D51 làm theo đề xuất "giữ code" vì chủ dự án chưa nêu ý khác (mục 9); chưa có code · **Nền** [012](../012-large-data-sample-rules/spec.md), [013](../013-large-data-clean-rules/spec.md), [014](../014-powerbi-live-mcp/spec.md) · [plan](plan.md) · [hợp đồng](contracts/workflow-io.md) · [tasks](tasks.md)

Tài liệu này chỉ nêu phần **thay đổi** so với 012–014. Điều gì không nhắc tới thì giữ nguyên.

## 1. Bài toán

Bước Nguồn của task pane hiện có ba nút: "Chọn thư mục" (nhập file vào workbook rồi tính trong Excel), "Dùng dữ liệu trong workbook", và "File lớn ngoài workbook (CSV/XLSX)…" (quy trình 8 bước của 012–013). Người dùng phải tự biết bộ dữ liệu của mình là "lớn" hay "nhỏ" để chọn đúng nút, trong khi hai nút đầu và cuối đều bắt đầu bằng việc chọn một thư mục.

Chủ dự án chốt ngày 2026-12-17: đích đến của dữ liệu từ thư mục **luôn là Power BI**. Vì vậy "Chọn thư mục" luôn đi quy trình làm sạch 8 bước (rồi bước 9–10 khi có), với mọi kích thước, không có ngưỡng; nút "File lớn" bị bỏ.

Lần chạy đầu tiên trên Excel thật của chủ dự án (2026-12-17) và việc đọc lại code cho thấy quy trình 8 bước chưa sẵn sàng làm lối vào duy nhất, ở ba chỗ. Đợt này sửa cả ba:

1. **File XLSX nhiều sheet:** câu hỏi chọn sheet hiện một ô nhập trống thay vì danh sách tên sheet; gõ lệch một ký tự là `INVALID_REQUEST`. Ngoài ra mỗi file XLSX chỉ đọc được một sheet. Bộ kiểm K1 chưa có ca nào cho file nhiều sheet.
2. **Bộ không có bảng danh mục dùng chung:** khi một bảng nặng hơn 512 KiB mà không có khoá lấy mẫu chung (ví dụ chỉ chọn một file CSV 40.000 dòng), kế hoạch mẫu cho ra **0 dòng**; sheet mẫu trong Excel trống. Đã tái hiện bằng `build_sample_plan` ngày 2026-12-17.
3. **Chữ trên giao diện** nói "file lớn", "luồng dữ liệu lớn"; sai khi luồng dùng cho mọi kích thước.

## 2. Hành trình sau thay đổi

| # | Người dùng làm | Máy làm |
| --- | --- | --- |
| 0 | Ở bước Nguồn, bấm **"Chọn thư mục"** | Mở hộp chọn thư mục; chọn xong thì mở thẳng bước 1 của quy trình làm sạch với danh sách file |
| 1 | Tick file `.csv` / `.xlsx` | Như 012 bước 1 |
| 2 | Xem danh sách bảng sẽ đọc; chỉ phải trả lời khi máy không tự quyết được (dấu phân cách, tên bảng trùng). Có thể **bỏ tick** sheet không phải bảng dữ liệu | File XLSX nhiều sheet: **đọc đủ mọi sheet có dữ liệu, không hỏi**; mỗi sheet thành một bảng; rồi lượt đọc A như 012 |
| 3–8 | Như 012–013 | Như 012–013. Riêng mẫu ghi vào Excel **không rỗng khi bộ thiếu khoá chung** (mục 4, LD-FR68) |
| 9–10 | Như 014, khi có năng lực | Như 014 |

"Dùng dữ liệu trong workbook" giữ nguyên: đọc dữ liệu đã nằm trong workbook, rồi Hiểu dữ liệu → Đề bài → tính trong Excel.

## 3. Quyết định nghiệp vụ

**Chủ dự án chốt 2026-12-17:**

| Mã | Quyết định |
| --- | --- |
| LD-D48 | "Chọn thư mục" **luôn** đi quy trình làm sạch 8 bước (và bước 9–10 khi có), với mọi kích thước dữ liệu. **Không có ngưỡng** rẽ nhánh theo kích thước. Trong một bộ có cả file lớn và file nhỏ, mọi file đi chung quy trình. |
| LD-D49 | Bỏ nút "File lớn ngoài workbook (CSV/XLSX)…". |
| LD-D50 | Luồng tính trong Excel (Hiểu dữ liệu → Đề bài → kế hoạch → ghi kết quả) chỉ còn cho **"Dùng dữ liệu trong workbook"**. |

**Người viết đề xuất, chờ xác nhận (mục 9):**

| Mã | Quyết định |
| --- | --- |
| LD-D51 | Đường nhập file từ thư mục vào workbook của luồng cũ **tắt ở giao diện, giữ nguyên code**, bật lại được bằng một hằng số ở server (cùng cách dự án đã tắt Advanced M). Không xoá code, không xoá lệnh HTTP: bước 4 của quy trình làm sạch vẫn dùng chính các lệnh đó để ghi mẫu. |
| LD-D52 | File XLSX có nhiều sheet có dữ liệu: máy **đọc đủ mọi sheet, không hỏi**; mỗi sheet là một bảng. Người dùng có thể bỏ tick sheet không phải bảng dữ liệu trước khi đọc. |
| LD-D53 | Khi không có khoá chung theo LD-D02, mẫu ghi vào Excel **không bao giờ 0 dòng** cho một bảng có dữ liệu: mỗi bảng lấy mẫu theo khoá riêng của nó; bảng không có khoá một cột thì lấy đều theo thứ tự dòng. Nhãn sheet nói rõ cách lấy và rằng mẫu của các bảng **không nối được với nhau**. |
| LD-D54 | Trên giao diện, luồng mang tên **"Làm sạch dữ liệu từ thư mục"**; không còn chữ "lớn". Mã `LD-*`, đường `/api/large/*`, tên file code và năng lực `largeDataV1` **không đổi**. |
| LD-D55 | Giữ nguyên trần ghi vào Excel của 012 (bảng vào đủ khi không quá 512 KiB cân nặng; cả lần ghi 2 MiB). Hệ quả chấp nhận: ở luồng này Excel là **nơi xem**; bảng cỡ vừa (vài MB) cũng chỉ hiện mẫu. Dữ liệu đầy đủ nằm ở file sạch và Power BI. |

**Thay thế và giữ lại:**

| Điều cũ | Số phận |
| --- | --- |
| Điểm vào riêng của 012–013 (nút thứ ba, hiện khi có `largeDataV1`) | Thay bằng LD-D48, LD-D49. |
| LD-D22 (012), câu "giới hạn của luồng nhập đầy đủ hiện có (64 MB mỗi file, 128 MB mỗi lần nhập, 100.000 dòng) giữ nguyên" | Giữ trong code; không còn lối vào từ giao diện (LD-D51). Giới hạn của quy trình làm sạch (512 MiB, 1 GiB, 5.000.000 dòng) không đổi. |
| LD-D02 (012), mẫu theo khách hàng | Giữ khi có khoá chung. Bổ sung LD-D53 cho trường hợp không có. |
| LD-D03 (012), bảng dưới trần vào nguyên vẹn | Giữ (LD-D55). |
| LD-D14 (012), sheet mẫu bị từ chối làm nguồn tính | Giữ. Sheet "vào đủ" không mang dấu nên vẫn dùng được qua "Dùng dữ liệu trong workbook", như hiện nay. |
| LD-FR02 (012), hỏi trước khi đọc | Giữ cho dấu phân cách và tên bảng trùng. Câu hỏi chọn sheet bị bỏ (LD-D52). |

## 4. Yêu cầu chức năng

### Lối vào

- **LD-FR63** Ở bước Nguồn chỉ có hai lựa chọn: "Chọn thư mục" và "Dùng dữ liệu trong workbook". Không còn nút thứ ba.
- **LD-FR64** Bấm "Chọn thư mục" mở hộp chọn thư mục ngay (không qua một nút "Chọn thư mục…" thứ hai). Chọn xong: mở bước 1 của quy trình làm sạch với danh sách file của thư mục đó. Huỷ hộp chọn: ở lại bước Nguồn, không đổi gì.
- **LD-FR65** Trong lúc quy trình làm sạch đang mở, thẻ chọn nguồn và thanh ba bước (Nguồn → Hiểu dữ liệu → Đề bài) của luồng tính trong Excel không hiện. Nút đóng của quy trình đưa về bước Nguồn với hai lựa chọn.
- **LD-FR66** Server công bố ở bootstrap năng lực `folderImportV1`, giá trị lấy từ đúng một hằng số, mặc định `false`. Khi `folderImportV1` là `true`, "Chọn thư mục" làm như trước đợt này (LD-D51). Khi `largeDataV1` không có và `folderImportV1` là `false`, "Chọn thư mục" bị khoá kèm một câu giải thích; "Dùng dữ liệu trong workbook" vẫn dùng được.

### File XLSX nhiều sheet

- **LD-FR67** Với file XLSX có hơn một sheet có dữ liệu, máy đọc **mọi sheet có dữ liệu** mà không hỏi; mỗi sheet thành một bảng riêng đi qua mọi bước sau (hồ sơ, khoá, quan hệ, mẫu, thẻ, quy tắc, file sạch, mô hình). Trước khi đọc, người dùng bỏ tick được từng sheet; phải còn ít nhất một sheet. Một sheet không đọc được như một bảng thì lỗi nêu đúng tên file và tên sheet. Giới hạn 512 MiB mỗi file và 1 GiB cả bộ tính mỗi file vật lý **một lần**; giới hạn 5.000.000 dòng tính cho từng bảng. File XLSX một sheet: như hiện nay.

### Mẫu không rỗng

- **LD-FR68** Khi có ít nhất một bảng phải lấy mẫu mà không có khoá chung, kế hoạch mẫu theo LD-D53 và mọi bảng có dữ liệu được ít nhất một dòng trong Excel. Khi có khoá chung, kế hoạch mẫu của 012 không đổi. Tổng cân nặng vẫn không vượt trần của 012. Mọi con số khác (hồ sơ, khoá, quan hệ, phát hiện) vẫn tính trên toàn bộ file và **không đổi** vì cách lấy mẫu.
- **LD-FR69** Nhãn của sheet mẫu và màn bước 4 nói đúng cách lấy mẫu của từng bảng: theo khoá chung (như 012), theo khoá riêng của bảng, hoặc đều theo thứ tự dòng; hai cách sau kèm câu "mẫu của các bảng không nối được với nhau".

### Giao diện bước 2 và câu chữ

- **LD-FR70** Câu hỏi định dạng còn lại (dấu phân cách, tên bảng trùng) có một câu hỏi tiếng Việt đầy đủ; dấu phân cách trả lời bằng **bấm chọn**, tên bảng trùng bằng ô nhập. Nút gửi khoá tới khi mọi câu có trả lời.
- **LD-FR71** Khi server từ chối một lựa chọn ở bước 1–2, giao diện nói rõ lựa chọn không khớp với file và giữ nguyên các lựa chọn đã bấm; không hiện riêng mã lỗi trần.
- **LD-FR72** Không chỗ nào trên giao diện của quy trình còn chữ "lớn" để gọi tên luồng hay file (LD-D54). Câu ở bước 1 nói đúng việc: công cụ đọc thẳng file trong thư mục, không sửa file gốc, Excel chỉ nhận bảng nhỏ và mẫu để xem.

## 5. Quy tắc bất biến

- **LD-R17** Đợt này không thêm đường AI nào, không đổi gói gửi AI nào, không thêm quyền ghi nào ra ngoài thư mục tạm, sheet mẫu và thư mục đích đã có.
- **LD-R18** Cách lấy mẫu không được làm đổi bất kỳ số đo nào tính trên toàn bộ file (LD-R02 của 012), kết quả thẻ, quy tắc, file sạch hay mô hình.
- **LD-R19** Tắt đường nhập thư mục vào workbook là thay đổi ở giao diện. Không lệnh HTTP nào bị gỡ; các ràng buộc của lệnh đó (xác nhận, phiên bản claim, ghi có kiểm đọc lại) giữ nguyên.

## 6. Tiêu chí nghiệm thu

| Mã | Tiêu chí |
| --- | --- |
| LD-AC40 | Bootstrap công bố `folderImportV1: false` và `largeDataV1: true`; hai năng lực khác không đổi. |
| LD-AC41 | Mô phỏng task pane: bước Nguồn có đúng hai nút; bấm "Chọn thư mục" gọi hộp chọn thư mục đúng một lần và mở bước 1 có danh sách file; huỷ thì ở lại bước Nguồn; không có phần tử nào mang chữ "File lớn". |
| LD-AC42 | Mô phỏng: khi quy trình mở, thẻ chọn nguồn và thanh ba bước ẩn; đóng thì hiện lại. Với `folderImportV1: true`, "Chọn thư mục" đi đường cũ. Không có `largeDataV1` và `folderImportV1: false`: nút khoá kèm câu giải thích. |
| LD-AC43 | XLSX ba sheet có dữ liệu và một sheet trống: không câu hỏi nào; ba bảng với tên bảng, số dòng, cột đúng bằng giá trị bộ kiểm tự tính; nêu hai sheet thì hai bảng; nêu một sheet thì một bảng mang tên file; tên lạ, danh sách rỗng, tên lặp bị từ chối. Sheet chỉ có ghi chú làm lượt đọc dừng với lỗi nêu đúng tên sheet. |
| LD-AC44 | Hai sheet của cùng một file đi trọn bước 1–8 trên bộ nhỏ: mỗi sheet có một file `*_sach.csv`, có mặt trong `schema.json`, `doi_chieu.json`, `mo_hinh.json`; file nguồn còn nguyên từng byte. |
| LD-AC45 | Bộ chỉ có một file CSV nặng hơn 512 KiB, có một cột khoá: kế hoạch mẫu có số dòng lớn hơn 0, ghi rõ lấy theo khoá riêng; tập dòng được chọn bằng tập bộ kiểm tự tính theo quy tắc của hợp đồng; tổng cân nặng không vượt trần. |
| LD-AC46 | Bảng nặng hơn 512 KiB không có khoá một cột: lấy đều theo thứ tự dòng, số dòng lớn hơn 0, tập dòng bằng tập bộ kiểm tự tính. |
| LD-AC47 | Trên `F012-S` (có khoá chung): kế hoạch mẫu, tập dòng mẫu, hồ sơ, khoá, quan hệ, phát hiện giống hệt trước đợt này, ngoài đúng các trường mới của hợp đồng. Hồ sơ và mô hình của bộ ở LD-AC45 giống hệt khi đổi cách lấy mẫu. |
| LD-AC48 | Mô phỏng bước 2: file nhiều sheet hiện từng sheet kèm ô tick, mặc định tick hết, đọc được ngay không cần trả lời; bỏ một tick thì gọi lại `select` với đúng các sheet còn lại; bỏ hết thì nút đọc khoá; lỗi sheet không đọc được hiện đúng tên sheet; tên sheet chứa mã HTML hiện nguyên văn dạng chữ. Không còn chuỗi "lớn" trong chữ hiển thị của `large_flow.js` và `taskpane.html`. |
| LD-AC49 | `py -B tools/flow_check.py --through 10` không FAIL; `NOT RUN` chỉ gồm điểm Excel thật. Trên Excel thật: ghi `Blocked` cho tới khi chủ dự án chạy tay theo danh sách ở task cuối; không ghi là đạt. |

## 7. Ngoài phạm vi

- Xoá code của đường nhập thư mục vào workbook.
- Đổi tên mã `LD-*`, đường `/api/large/*`, tên file, tên năng lực hiện có.
- Nâng trần ghi vào Excel; cho sửa dữ liệu trực tiếp trên sheet ở luồng này.
- Đổi luồng "Dùng dữ liệu trong workbook", tab PQ_Code-M, web UI chỉ-nguồn.
- Mọi việc của 014F (MCP thật, Power BI Desktop thật).
- Tự chuyển workbook đã nhập theo đường cũ sang quy trình mới.

## 8. Thay đổi ranh giới phải ghi vào `AGENTS.md` khi làm

- Dữ liệu từ thư mục chỉ có một lối vào ở task pane: quy trình làm sạch (bước 1–8, rồi 9–10). Không có ngưỡng kích thước.
- Đường nhập file từ thư mục vào workbook đang tắt ở giao diện từ ngày triển khai (`folderImportV1` là `false`); không bật lại và không xoá code nếu chưa có quyết định của chủ dự án. Các lệnh `preparation` vẫn chạy vì bước 4 dùng chúng.
- Một file XLSX cho một bảng mỗi sheet có dữ liệu, không hỏi; người dùng bỏ được sheet trước khi đọc.
- Mẫu trong Excel có ba cách lấy; hai cách không theo khoá chung cho mẫu không nối được giữa các bảng. Không con số nào được tính từ mẫu (không đổi).

## 9. Trạng thái các điểm cần chủ dự án quyết

**Đã chốt ngày 2026-12-17:**

- **LD-D52:** file XLSX nhiều sheet được đọc đủ, không hỏi (chủ dự án đổi từ đề xuất "hỏi chọn sheet"). Người viết thêm: người dùng bỏ tick được sheet không phải bảng dữ liệu, vì một sheet ghi chú sẽ làm cả lượt đọc dừng.
- **LD-D53:** cách lấy mẫu khi không có khoá chung, và câu "không nối được với nhau" trên nhãn.
- **LD-D54:** tên hiển thị "Làm sạch dữ liệu từ thư mục".
- **Khi server không có `largeDataV1`:** khoá nút kèm câu giải thích (LD-FR66).
- **Thứ tự:** làm 015 trước 014F. Hai việc sửa chung `tools/flow_check.py` và `large_flow.js` nên chạy nối tiếp.
- **LD-D55:** đợt 015 giữ trần hiện tại (bảng vào đủ khi không quá 512 KiB; cả lần ghi 2 MiB). Việc nâng trần tách thành **đợt 016**, làm sau khi 015 đã được thử trên Excel thật. Hướng chủ dự án đã chọn cho 016: bước 4 ghi mỗi bảng thành một lần ghi riêng; một bảng vào đủ khi riêng nó không quá khoảng 2 MiB cân nặng và 400.000 ô; bảng lớn hơn vẫn chỉ hiện mẫu. Đợt 016 cần spec riêng; không task nào của 015 làm việc này.

**Làm theo đề xuất, chủ dự án chưa nêu ý khác:**

- **LD-D51:** tắt đường nhập cũ ở giao diện và giữ code. Lựa chọn này đảo lại được: nếu sau này chủ dự án muốn xoá hẳn, đó là một việc riêng (phải tách trước phần bước 4 đang dùng).

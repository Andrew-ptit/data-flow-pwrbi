# Đặc tả 012 · Dữ liệu lớn: đo trên file, xem trên mẫu, sửa bằng quy tắc

> **Thay đổi ngày 2026-12-15.** Bước 5–8 (đợt 2) theo [spec 013](../013-large-data-clean-rules/spec.md), trong đó có bảng các quyết định và yêu cầu của spec này bị thay (LD-D05, D08, D09, LD-R05, LD-FR12–18, FR23). Bước 1–4 của spec này giữ nguyên.

**Cập nhật** 2026-12-10 · **Trạng thái** Đã chốt nghiệp vụ với người dùng (mục 3, gồm LD-D19 – D21 chốt cùng ngày và LD-D22 chốt 2026-12-11); đã có [plan](plan.md) và [tasks](tasks.md) cho đợt 0 và 1; chưa sửa code sản phẩm cho luồng này · **Nền** [007 — Hiểu dữ liệu](../007-understand-data-redesign/spec.md), [010 — Quyết lỗi trước khi lập kế hoạch](../010-plan-gate-decisions/spec.md), [011 — Thẻ quyết định](../011-business-decision-cards/spec.md) · **Nguồn** trao đổi 07–10/12/2026 và bản nháp `.artifacts/prototype/NOTES.md`, `REQUIREMENTS.md`

## 1. Bài toán doanh nghiệp

Mọi con số trong mục này là ví dụ đặt ra để mô tả, không phải số đo, trừ ba giới hạn ghi ở cuối mục.

Một công ty phân phối sữa có ba chi nhánh (Hà Nội, Đà Nẵng, TP.HCM). Kế toán xuất từ phần mềm bán hàng ra ba file:

| File | Số dòng | Mỗi dòng là gì |
| --- | --- | --- |
| `ban_hang.csv` (180 MB) | 2.000.000 | một dòng hàng trong một đơn |
| `khach_hang.csv` | 40.000 | một khách hàng |
| `san_pham.csv` | 800 | một sản phẩm |

Giám đốc cần một báo cáo Power BI trả lời ba câu: doanh thu theo vùng, nhóm khách hàng lớn nhất, sản phẩm nào bị trả nhiều.

Dữ liệu có những lỗi thường gặp:

- 1.200 dòng trùng mã giao dịch: 900 dòng giống hệt nhau, 300 dòng trùng mã nhưng khác số tiền.
- 3.000 dòng bán hàng để trống mã khách.
- Cột ngày viết hai kiểu: `2025-03-15` và `03-15-2025`.
- Cột vùng viết ba kiểu: `Hà Nội`, `HN`, `ha noi`.
- Cột kênh bán có 30 giá trị (`Shopee Mall`, `SP Live`, `TikTok Shop`…) cần gộp về vài nhóm.

Với sản phẩm hiện tại, người phân tích không làm được việc này:

| Giới hạn hiện tại | Hệ quả với bộ nguồn trên |
| --- | --- |
| Add-in nhập trọn tối đa khoảng 15.000 dòng × 19 cột (đo ngày 07–08/12; thứ chặn là gói chuyển 8 MiB) | `ban_hang.csv` và `khach_hang.csv` đều không vào được |
| Mỗi nguồn tối đa 100.000 dòng, 64 MB mỗi file, 128 MB mỗi lần nhập | `ban_hang.csv` bị từ chối ngay khi đọc |
| Một sheet Excel chứa tối đa 1.048.576 dòng | 2.000.000 dòng không thể nằm trong một sheet |
| Sửa lỗi là sửa ô trong workbook | Sửa không tới được dữ liệu không nằm trong workbook |

## 2. Hành trình mới, kể theo bài toán trên

| Bước | Người phân tích làm | Máy làm | Thấy gì |
| --- | --- | --- | --- |
| 1 | Chọn ba file, bấm một nút | Hỏi trước những gì không tự quyết được về định dạng file (ví dụ dấu phân cách) | Câu hỏi về định dạng, nếu có |
| 2 | Chờ, hoặc bấm huỷ | **Lượt đọc A**: đọc từng file theo luồng, lập hồ sơ mọi cột, tìm lỗi, chọn mẫu | "Đang đọc `ban_hang.csv`, 1.200.000 / 2.000.000 dòng" |
| 3 | Xem danh sách phát hiện | Không hỏi gì trong lúc đọc; đọc xong mới liệt kê | 1.200 dòng trùng mã (900 giống hệt, 300 khác tiền); 3.000 dòng thiếu mã khách; ngày hai kiểu; vùng ba kiểu |
| 4 | Xem dữ liệu thật trên sheet mẫu | Ghi mẫu vào Excel: `san_pham` vào đủ; `khach_hang` và `ban_hang` vào mẫu theo khách | Sheet có nhãn "mẫu" kèm số dòng thật của file |
| 5 | Nêu cả ba bài toán | Gửi cho AI đề bài và cấu trúc (tên bảng, tên cột, kiểu, khoá, số dòng, quan hệ đã đo), không có giá trị ô; kiểm tên bảng, cột AI trả về | Bảng và cột mỗi bài toán dùng |
| 6 | Quyết từng thẻ | **Lượt đọc B**: chỉ đọc các cột ba bài toán dùng, tính số dòng và số tiền cho từng thẻ | "3.000 dòng thiếu mã khách, trị giá …: bỏ, gom vào `N/A`, hay giữ?" Cột không bài toán nào dùng thì không hỏi |
| 7 | Duyệt quy tắc; bấm nhờ AI đề xuất gộp kênh bán | Tạo quy tắc từ cảnh báo; với gộp nhóm, gửi cho AI danh sách 30 giá trị kèm số dòng, kiểm lại, chờ duyệt từng dòng | Xem trước và sau trên mẫu |
| 8 | Bấm chạy thử | **Lượt đọc C**: áp mọi quy tắc đã duyệt lên toàn bộ file theo luồng, không ghi gì | "Thống nhất tên vùng: đổi 48.210 dòng, 12 dòng chưa xử lý được"; số dòng và tổng sau quy tắc |
| 9 | Nhận gói xuất, tự dựng báo cáo | Xuất truy vấn nạp ba file kèm quy tắc, danh sách chỉ số, mô tả ba trang | Một nền dữ liệu chung; mỗi bài toán một trang |
| 10 | Nạp vào Power BI, so số | Đưa số dòng và tổng của lượt C để đối chiếu | Khớp hay lệch, lệch ở bảng nào |

## 3. Quyết định nghiệp vụ (người dùng chốt 2026-12-10)

| ID | Quyết định |
| --- | --- |
| LD-D01 | Dữ liệu đầy đủ **không đi vào Excel**. Máy đọc thẳng file trên đĩa để đo; Excel chỉ chứa mẫu để xem. |
| LD-D02 | Mẫu lấy **theo khách hàng**: chọn một phần khách theo hash của mã khách, rồi lấy mọi dòng của những khách đó ở mọi bảng. Máy chọn mặc định; có nút lấy mẫu lại theo khoá khác. |
| LD-D03 | Bảng nào vượt trần ghi vào Excel thì chỉ vào mẫu, kể cả bảng danh mục như `khach_hang`. Bảng dưới trần vào nguyên vẹn. |
| LD-D04 | Dòng trùng khoá là **một quyết định của người dùng**, không phải quy tắc tự chạy. Máy chỉ đề xuất bỏ những dòng giống hệt nhau; dòng trùng khoá nhưng khác nội dung được nêu riêng kèm số liệu. |
| LD-D05 | Con số trả lời bài toán do **Power BI tính**. Add-in chỉ chạy thử quy tắc để lấy số dòng và tổng dùng cho đối chiếu. |
| LD-D06 | Không đặt mục tiêu thời gian cụ thể. Thay vào đó: đo một lần trên bộ 2 triệu dòng làm mốc, luôn hiện tiến trình thật, và **huỷ được giữa chừng**. |
| LD-D07 | Trên sheet mẫu **không nhận sửa tay**; mọi cách sửa phải là quy tắc có tên, có thứ tự. |
| LD-D08 | Đầu ra sang Power BI là **một gói xuất** (truy vấn, danh sách chỉ số, mô tả trang) để người dùng tự dựng. Máy chưa ghi thẳng file dự án Power BI. |
| LD-D09 | Truy vấn trong gói xuất **được mở file trên đĩa**, nhưng chỉ đúng những file người dùng đã chọn và chỉ trong gói xuất; đường dẫn là tham số. |
| LD-D10 | Thêm trước mắt **hai phép làm sạch**: thay giá trị viết sai, và đọc cột ngày có hai cách viết. Phép khác thêm khi gặp. |
| LD-D11 | Làm cho **cả CSV và XLSX**. |
| LD-D12 | Bỏ yêu cầu "mỗi file đọc một lượt". Yêu cầu đúng là **không bao giờ nạp cả file vào bộ nhớ**; chấp nhận ba lượt đọc A, B, C có tên và tiến trình riêng. |
| LD-D13 | "Một nút bấm" nghĩa là: hỏi về định dạng **trước**, chạy lượt A liền một mạch, đọc xong **mới** liệt kê phát hiện để quyết. |
| LD-D14 | Sheet mẫu mang dấu nhận biết. Trợ lý **từ chối** dùng sheet mẫu làm nguồn tính toán và nói rõ lý do. |
| LD-D15 | Quy tắc đã duyệt được lưu thành **thư viện trên máy**. Lần sau máy tự so khớp và đề xuất lại. Thư viện **không gửi cho AI**. |
| LD-D16 | Gộp nhóm: AI **đề xuất**, người dùng duyệt từng dòng. Chỉ gửi khi người dùng bấm trên đúng cột đó, màn hình hiện danh sách sẽ gửi, và cột có **không quá 200 giá trị khác nhau** (ngưỡng tạm). Kết quả là một bảng tra; cột gốc giữ nguyên. Giá trị mới chưa có nhóm thì chờ người dùng, không tự đẩy vào "Khác". |
| LD-D17 | Chế độ **M nâng cao** bị tắt và ẩn khỏi giao diện (đã làm 2026-12-10). Xoá hẳn code là một đợt dọn riêng. |
| LD-D18 | AI không tự thêm phép hay loại thẻ. Hệ thống tích luỹ qua ba đường: số dòng quy tắc chưa xử lý được; sổ ghi "cần một phép chưa có" do AI báo (không bao giờ được chạy); thư viện quy tắc ở LD-D15. |
| LD-D19 | Bước Hiểu dữ liệu của luồng này dùng `dataModel` làm số đo duy nhất; bản hiểu mang một phiên bản mới có hash tính từ `dataModel`. Luồng nhập đầy đủ hiện có giữ nguyên `understandHash` và `modelView`. Lý do: engine cũ chỉ đo được trên dòng nằm trong phiên, tức là trên mẫu, và tính duy nhất trên mẫu không nói gì về toàn file. |
| LD-D20 | Luồng mới chạy **song song** với luồng nhập đầy đủ hiện có và dùng chung bộ đo. |
| LD-D21 | Các tính năng sửa tại chỗ của 008, 009A, 010 chỉ áp dụng cho bảng nhập đầy đủ; bảng chỉ có mẫu trong Excel chỉ được sửa bằng quy tắc. |
| LD-D22 | Luồng mới có **giới hạn riêng**: 512 MiB mỗi file, 1 GiB cả bộ nguồn, 5.000.000 dòng mỗi bảng (chốt 2026-12-11). Giới hạn của luồng nhập đầy đủ hiện có (64 MB mỗi file, 128 MB mỗi lần nhập, 100.000 dòng) giữ nguyên. |

## 4. Yêu cầu chức năng

**Đọc và lập hồ sơ (lượt A)**

- **LD-FR01** Máy đọc CSV và XLSX đã chọn theo luồng. Bộ nhớ dùng không tăng theo số dòng của file, ngoài phần đếm giá trị khác nhau của từng cột.
- **LD-FR02** Trước khi đọc, máy hỏi hết những gì nó không tự quyết được về định dạng (dấu phân cách, bảng trùng tên). Trong lúc đọc không dừng để hỏi.
- **LD-FR03** Việc đọc chạy nền: giao diện hiện tên file đang đọc và số dòng đã đọc; người dùng huỷ được, và sau khi huỷ phiên trở về trạng thái trước khi bấm.
- **LD-FR04** Hồ sơ mỗi cột được đo trên toàn bộ file: kiểu, ô trống, số giá trị khác nhau, dạng ngày và số, biến thể cách viết, giá trị hiếm gần giống giá trị phổ biến.
- **LD-FR05** Máy đo khoá của mỗi bảng và tỷ lệ khớp mã giữa các bảng trên toàn bộ file, và trả kết quả theo đúng hợp đồng `dataModel` của 007.
- **LD-FR06** Với dòng trùng khoá, máy tách hai số: dòng giống hệt nhau và dòng trùng khoá nhưng khác nội dung.

**Mẫu**

- **LD-FR07** Bảng vượt trần được lấy mẫu theo hash của mã khách đã chuẩn hoá (bỏ khoảng trắng thừa, không phân biệt hoa thường). Cùng file cho cùng mẫu ở mọi lần chạy; các bảng chung mã khách chọn trùng khách.
- **LD-FR08** Tỷ lệ lấy mẫu tự điều chỉnh để mẫu nằm dưới trần ghi vào Excel. Trần tính theo dung lượng gói chuyển, không theo số dòng cố định.
- **LD-FR09** Các dòng ví dụ cho từng loại lỗi được ghi tách khỏi mẫu, có nhãn riêng, và không tính vào tỷ lệ mẫu.
- **LD-FR10** Sheet mẫu có nhãn "mẫu" kèm số dòng thật của file, và một dấu mà máy đọc được. Trợ lý từ chối sheet mang dấu này làm nguồn tính toán (LD-D14).
- **LD-FR11** Có nút lấy mẫu lại theo khoá khác; việc này đọc lại file và thay sheet mẫu.

**Bài toán và thẻ (lượt B)**

- **LD-FR12** Người dùng liệt kê nhiều bài toán trong một lần. Lần gọi AI phân tích đề bài giữ nguyên như 007: chỉ gửi cấu trúc.
- **LD-FR13** Bằng chứng của thẻ (số dòng, tổng tiền) được tính bằng một lượt đọc chỉ gồm các cột bài toán dùng, chung cho mọi bài toán đã liệt kê.
- **LD-FR14** Trước khi có bài toán, máy chỉ hiện các phát hiện về cấu trúc (khoá, dòng trùng, khớp mã, kiểu cột). Thẻ quyết định chỉ hiện cho cột bài toán dùng, theo 011.

**Quy tắc (lượt C)**

- **LD-FR15** Mỗi cách sửa được duyệt thành một quy tắc có tên, có thứ tự, diễn đạt bằng danh mục phép Typed. Không có quy tắc nào là M tự do.
- **LD-FR16** Danh mục thêm hai phép theo LD-D10. Trước khi thêm, plan phải kiểm xem phép nối bảng và thêm cột hiện có đã diễn đạt được chưa.
- **LD-FR17** Người dùng xem trước và sau của từng quy tắc trên mẫu.
- **LD-FR18** Chạy thử áp mọi quy tắc đã duyệt lên toàn bộ file theo luồng, không ghi gì, và báo cho từng quy tắc: số dòng đổi, số dòng chưa xử lý được kèm dạng của chúng; cuối cùng là số dòng và tổng của các cột số sau quy tắc.
- **LD-FR19** Quy tắc đã duyệt được lưu vào thư viện trên máy. Khi một cột của nguồn mới khớp một quy tắc đã lưu, máy đề xuất lại kèm số dòng khớp; người dùng vẫn phải duyệt.

**Gộp nhóm**

- **LD-FR20** Trên cột có không quá 200 giá trị khác nhau, người dùng bấm để nhờ AI đề xuất gộp nhóm. Gói gửi chỉ gồm tên cột, danh sách giá trị khác nhau và số dòng của mỗi giá trị; màn hình hiện đúng gói đó trước khi gửi.
- **LD-FR21** Máy kiểm đề xuất: mọi giá trị thuộc đúng một nhóm, không có giá trị nào ngoài dữ liệu. Máy tính số dòng của từng nhóm. Người dùng duyệt hoặc sửa từng dòng.
- **LD-FR22** Kết quả là một bảng tra (giá trị gốc → nhóm) nối với bảng dữ liệu bằng phép nối bảng; cột gốc không bị ghi đè.

**Xuất sang Power BI**

- **LD-FR23** Gói xuất gồm: một truy vấn cho mỗi bảng nguồn, sinh tự động từ danh sách quy tắc; các quan hệ đã xác nhận; danh sách chỉ số; mô tả từng trang.
- **LD-FR24** Mỗi chỉ số định nghĩa một lần (cột, phép tổng hợp, điều kiện lọc sinh từ quyết định). Hai bài toán dùng cùng tên chỉ số nhưng khác định nghĩa thì máy báo và yêu cầu đặt hai tên.
- **LD-FR25** Gói xuất kèm số dòng và tổng của lượt C cho từng bảng để người dùng đối chiếu sau khi Power BI nạp xong.

**Chế độ M nâng cao**

- **LD-FR26** Coordinator không công bố chính sách M nâng cao và trả 410 `PQ_ADVANCED_DISABLED` cho ba đường `/api/pq/run-sheet`, `/api/pq/propose`, `/api/pq/check-source`. Task pane ẩn thanh chọn chế độ; tab Power Query chỉ còn Typed Steps. Xem thử của Typed và chẩn đoán từng bước không đổi. *(Đã làm 2026-12-10.)*

## 5. Quy tắc bất biến

- **LD-R01** File gốc không bị ghi ở bất kỳ bước nào.
- **LD-R02** Mọi con số (hồ sơ, bằng chứng thẻ, kết quả chạy thử) được tính tại máy trên toàn bộ file. Không con số nào được tính hay suy ra từ mẫu.
- **LD-R03** Dữ liệu đầy đủ không rời máy. Ngoài các đường gửi đã có trong `AGENTS.md`, luồng này chỉ thêm đúng một đường: danh sách giá trị khác nhau của một cột ở LD-FR20. Thư viện quy tắc và các dòng ví dụ lỗi không được gửi.
- **LD-R04** AI không tạo quy tắc, không thêm phép, không duyệt thay người dùng. Đề xuất của AI không có bằng chứng đo được thì bị bỏ.
- **LD-R05** Truy vấn mở file trên đĩa chỉ tồn tại trong gói xuất. Bộ biên dịch dùng cho workbook vẫn chặn như hiện nay.
- **LD-R06** Không nới chốt chặn nào của 008, 009A, 010, 011 và không nới giới hạn nào chỉ để thử.
- **LD-R07** Kết quả chạy thử, gói xuất hay bản minh hoạ không phải là kiểm chứng trên Power BI Desktop hay Excel thật.

## 6. Tiêu chí nghiệm thu

Fixture tổng hợp `F012` giữ đúng cấu trúc và tỷ lệ lỗi của mục 1 ở cỡ nhỏ; plan xác định số dòng cụ thể và giá trị mong đợi tính độc lập. Bộ 2 triệu dòng sinh từ cùng bộ tạo dữ liệu, chỉ dùng cho tiêu chí về quy mô.

| ID | Tiêu chí |
| --- | --- |
| LD-AC01 | Đọc `F012`: hồ sơ, khoá, tỷ lệ khớp mã và số dòng trùng (tách giống hệt và khác nội dung) đúng với giá trị mong đợi. |
| LD-AC02 | Chạy hai lần trên cùng file cho cùng một mẫu. Mọi khách có trong mẫu `ban_hang` đều có trong mẫu `khach_hang`. `san_pham` vào đủ mọi dòng. |
| LD-AC03 | Bộ 2 triệu dòng: đọc xong không lỗi giới hạn; bộ nhớ đỉnh được ghi lại làm mốc; tiến trình hiện đúng số dòng; huỷ giữa chừng đưa phiên về trạng thái trước khi bấm. |
| LD-AC04 | Trỏ trợ lý vào sheet mẫu làm nguồn tính: bị từ chối với thông báo nêu rõ đây là mẫu. |
| LD-AC05 | Sửa tay một ô trên sheet mẫu không làm đổi bất kỳ số đo hay quy tắc nào. |
| LD-AC06 | Máy không tự bỏ dòng trùng. Chọn "bỏ dòng giống hệt" thì số dòng giảm đúng bằng số dòng giống hệt; các dòng trùng khoá khác nội dung còn nguyên. |
| LD-AC07 | Bài toán chỉ dùng cột doanh thu và vùng: có thẻ thiếu mã khách kèm số dòng và tổng tiền đúng; không có thẻ nào cho cột không dùng. |
| LD-AC08 | Quy tắc ngày và quy tắc vùng: xem trước trên mẫu đúng; chạy thử báo số dòng đổi và số dòng chưa xử lý được đúng với giá trị mong đợi. |
| LD-AC09 | Gộp nhóm trên cột 30 giá trị: gói gửi chỉ gồm giá trị và số dòng. Cột trên 200 giá trị: nút không bấm được và không có gì được gửi. Đề xuất chứa giá trị không có trong dữ liệu bị bỏ. |
| LD-AC10 | Quy tắc vùng đã duyệt được đề xuất lại trên một nguồn thứ hai có cùng cách viết; không có lần gọi AI nào. |
| LD-AC11 | Gói xuất: truy vấn chỉ mở đúng các file đã chọn; hai bài toán dùng chung một định nghĩa doanh thu; số dòng và tổng trong gói bằng số của lượt C. |
| LD-AC12 | M nâng cao: thanh chọn chế độ không hiện; ba đường nêu ở LD-FR26 trả 410; tạo kế hoạch Typed vẫn tới được bước kiểm đầu vào của nó. *(Đã kiểm 2026-12-10 bằng lệnh gọi HTTP thật tới coordinator; giao diện chưa kiểm trên Excel thật.)* |
| LD-AC13 | Nạp gói xuất vào Power BI Desktop và so số: chạy được hoặc ghi `Blocked` kèm lỗi môi trường chính xác. |

## 7. Chia đợt

| Đợt | Nội dung | Yêu cầu |
| --- | --- | --- |
| 0 | Tìm nguyên nhân lỗi "Không thể đọc lựa chọn hiện tại"; đo lại trần ghi vào Excel trên Excel thật; đo mốc đọc XLSX lớn | — |
| 1 | Đọc theo luồng, hồ sơ, mẫu, phát hiện, dấu sheet mẫu, chạy nền và huỷ | LD-FR01 – FR11, FR14 |
| 2 | Bài toán và thẻ trên file; quy tắc; hai phép mới; chạy thử; thư viện; gộp nhóm | LD-FR12 – FR13, FR15 – FR22 |
| 3 | Gói xuất và đối chiếu | LD-FR23 – FR25 |

## 8. Ngoài phạm vi

- Lần xuất dữ liệu tiếp theo (file mới bổ sung hay thay thế file cũ) và khách hàng có nhiều bản ghi lịch sử. Người dùng đã xếp hai điểm này ra ngoài ngày 2026-12-10.
- Máy ghi thẳng file dự án Power BI.
- Nối bảng theo khoảng thời gian.
- Nâng trần ghi vào Excel bằng cách ghi từng khối.
- Xoá hẳn code của chế độ M nâng cao.
- Gỡ engine đo cũ đứng sau `understandHash` và `modelView`.

## 9. Thay đổi ranh giới và điểm chưa kiểm

**Thay đổi ranh giới sản phẩm phải ghi vào `AGENTS.md` khi làm từng đợt**

| Ranh giới hiện tại | Đổi thành | Đợt |
| --- | --- | --- |
| Danh mục Typed đóng ở 15 phép | 17 phép, nếu LD-FR16 xác nhận cần phép mới | 2 |
| Chỉ gửi giá trị ô sau khi cấp quyền đọc giá trị trong phiên | Thêm đường gửi của LD-FR20 với điều kiện riêng | 2 |
| Bộ biên dịch chặn mọi truy vấn mở file | Cho phép trong gói xuất theo LD-R05 | 3 |

**Chưa kiểm**

- Đọc theo luồng một file XLSX cỡ 149 MB: chưa đo. Phần chữ dùng chung của XLSX vẫn phải nạp trọn vào bộ nhớ, và giới hạn hiện tại là 64 MB sau giải nén.
- Con số trần 15.000 dòng × 19 cột: mỗi bậc chỉ chạy một lần, chưa đo trên Excel thật, và kết quả thô đã bị xoá trong đợt dọn 2026-12-08.
- Prototype trong `.artifacts/prototype` tự bỏ dòng trùng khoá và dùng truy vấn viết tay; cả hai trái với LD-D04 và LD-FR15, nên prototype chỉ còn giá trị minh hoạ giao diện.
- Ba nơi chạy cùng một quy tắc (xem trước trên mẫu, chạy thử, Power Query) phải cho cùng kết quả. Sản phẩm hiện chưa đối chiếu được bộ chạy tại máy với Power Query cho các phép mới.

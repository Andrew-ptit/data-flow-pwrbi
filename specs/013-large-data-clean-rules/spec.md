# Spec 013 · Dữ liệu lớn, đợt 2: thẻ khoá, quy tắc, bài toán, file sạch

**Ngày** 2026-12-15 · **Trạng thái** Yêu cầu do chủ dự án chốt ngày 15/12/2026 qua bản demo bấm được; chưa có code · **Tiếp nối** [spec 012](../012-large-data-sample-rules/spec.md) (đợt 0 và 1, bước 1–4) · **Hợp đồng** [contracts/workflow-io.md](contracts/workflow-io.md) · **Kế hoạch** [plan.md](plan.md) · **Tasks** [tasks.md](tasks.md)

Nguồn của các quyết định: `.artifacts/prototype/REQUIREMENTS-DOT2.md` (bản ghi trao đổi) và `.artifacts/prototype/large_flow_demo.html` (demo bước 1–7 chủ dự án đã xem và đồng ý). Hai file đó nằm ngoài git; khi chúng khác spec này thì spec này đúng.

Thư mục này viết tay theo kiểu của 012. Script `create-new-feature.ps1` của Spec Kit không được chạy vì nó đổi nhánh, trong khi working tree đang có thay đổi chưa commit của chủ dự án.

## 1. Bài toán

Sau đợt 1, máy đọc được bộ nguồn lớn và đưa mẫu vào Excel. Người phân tích cần đi tiếp: quyết các dòng thiếu mã, sửa lỗi cách viết bằng quy tắc, nêu bài toán, rồi có một bộ file sạch đủ mọi dòng để nạp vào Power BI. Spec 012 đã phác bước 5–8 theo thứ tự "bài toán trước, thẻ sau" và để Power BI tự áp quy tắc. Chủ dự án đổi cả hai điểm đó.

## 2. Hành trình sau thay đổi

| Bước | Người dùng làm | Máy làm | Thấy gì |
| --- | --- | --- | --- |
| 3 (bổ sung) | Xem phát hiện | Thêm dòng báo số âm, giá trị 0 đáng ngờ và mã không khớp bảng tra | "`So_luong`: 18.400 dòng âm". Chỉ để biết |
| 5 | Quyết từng thẻ | **Lượt đọc B**: đếm trên toàn bộ file cho các cột khoá | Thẻ thiếu mã, có đề xuất kèm lý do |
| 6 | Bấm vào phát hiện để tạo quy tắc; duyệt | Đề xuất quy tắc từ danh mục đóng; gộp nhóm bằng AI có xem trước gói gửi | Quy tắc có tên, có thứ tự |
| 7 | Nêu các bài toán | Gọi AI với đề bài và cấu trúc | Chỉ số, cột dùng, phép nối của từng bài toán |
| 8 | Chọn thư mục đích, bấm chạy | **Lượt đọc C**: áp quyết định và quy tắc lên toàn bộ file, ghi file sạch | File sạch, số dòng đổi, số dòng chưa xử lý, số đối chiếu |

Bước 9–10 của 012 (xuất truy vấn, đối chiếu) không thuộc spec này. Phần Power BI là đợt 3 và sẽ dựng mô hình qua Power BI Authoring MCP server (LD-D35).

## 3. Quyết định nghiệp vụ (chủ dự án chốt 2026-12-15)

Đánh số nối tiếp spec 012.

| ID | Quyết định |
| --- | --- |
| LD-D23 | Thứ tự là **Thẻ → Quy tắc → Bài toán**. Người phân tích làm sạch dữ liệu trước rồi mới đặt bài toán. Thay thứ tự Bài toán → Thẻ → Quy tắc của 012. |
| LD-D24 | Thẻ **chỉ sinh cho cột khoá**: khoá chính của mỗi bảng (một cột hoặc ghép tối đa 3 cột) và các cột nối sang khoá chính của bảng khác, đúng như máy đã đo ở bước 2, bất kể vị trí cột trong file. |
| LD-D25 | **Không có bước cho người dùng xác nhận hay sửa danh sách khoá.** Máy chỉ nhận khoá ngoại khi cột trùng tên với khoá chính của bảng kia; hai cột khác tên thì người dùng tự đổi tên trong file nguồn rồi chọn lại nguồn. |
| LD-D26 | Mỗi thẻ có **một đề xuất kèm lý do ở trên, các lựa chọn khác ở dưới**. Đề xuất do máy tính từ số đo, không gọi AI và không tự áp; người dùng vẫn phải chọn. |
| LD-D27 | Thẻ thiếu mã đề xuất **"Bỏ"** chỉ khi các dòng thiếu mã có mọi cột số cộng lại bằng 0 và chiếm dưới 0,1% số dòng của bảng. Mọi trường hợp khác đề xuất **"Không rõ"**. |
| LD-D28 | Câu "Vì sao" **sinh theo số liệu của chính thẻ đó** bằng mẫu câu cố định có chỗ điền số do máy đo. Không gọi AI. |
| LD-D29 | Số âm và giá trị 0 đáng ngờ ở cột số **không sinh thẻ, không chặn bước nào, dữ liệu giữ nguyên**; màn hình Phát hiện báo một dòng cho mỗi cột. |
| LD-D30 | Quy tắc ngày phải hỏi **đưa cả cột về dạng nào**: kiểu ngày thật (khuyến nghị), chữ `YYYY-MM-DD`, hoặc chữ `DD/MM/YYYY`. Chưa chọn thì không duyệt được. Sau quy tắc, cột chỉ còn một dạng. |
| LD-D31 | Khi dữ liệu không chứng minh được thứ tự ngày và tháng, máy **hỏi người dùng** cột đó đọc ngày trước hay tháng trước, kèm vài giá trị ví dụ. Máy không tự đoán. Chưa trả lời thì không duyệt được. |
| LD-D32 | Cột bài toán dùng mà có ô trống: **không hỏi, không chặn, không quay lại bước Thẻ**. Cột số và cột ngày để trống; cột chữ ghi `N/A`. |
| LD-D33 | **Hướng B**: máy áp quyết định và quy tắc trên toàn bộ file rồi **ghi file sạch** vào một thư mục đích do người dùng chọn; Power BI chỉ nạp file sạch. Thay LD-D08 và LD-D09 của 012 (gói xuất truy vấn mở file gốc). |
| LD-D34 | **Tra theo hai cột** (khoá ghép, ví dụ giá theo `SKU` và `Thang`) làm trong đợt này. **Tra theo khoảng** không làm. |
| LD-D35 | Mô hình và chỉ số trong Power BI sẽ dựng qua Power BI Authoring MCP server của Microsoft. **Làm sau khi spec này được nghiệm thu**; không thuộc spec này. |
| LD-D36 | Giao diện task pane cho bước 1–8 **dựng một lần ở cuối đợt này** theo bản demo đã duyệt. Phase 7 của 012 chỉ còn phần máy. |

**Quyết định của 012 bị thay hoặc thu hẹp**

| ID của 012 | Thay đổi |
| --- | --- |
| LD-D05 | Giữ ý "con số trả lời bài toán do Power BI tính". Bỏ ý "add-in chỉ chạy thử": máy giờ ghi file sạch (LD-D33). |
| LD-D08, LD-D09, LD-R05, LD-FR23 | Không còn gói xuất truy vấn mở file gốc. Thay bằng LD-D33. |
| LD-FR12 – FR14 | Thứ tự đổi theo LD-D23; thẻ theo cột khoá (LD-D24), không theo cột bài toán dùng. |
| LD-FR15, LD-FR16 | Quy tắc không còn phải diễn đạt bằng danh mục Typed và không dịch sang Power Query, vì chỉ coordinator chạy chúng. Quy tắc dùng danh mục đóng riêng của luồng này (LD-FR33). Danh mục Typed giữ nguyên 15 phép. |
| LD-FR17 | Xem trước của quy tắc lấy từ số đo lượt A trên toàn bộ file, không tính trên mẫu. |
| LD-FR18 | "Chạy thử không ghi" thành một chế độ của lượt C (LD-FR41). |

Giữ nguyên: LD-D01–D04, D06, D07, D10–D22; LD-R01–R04, R06, R07.

## 4. Yêu cầu chức năng

**Phát hiện (bổ sung bước 3)**

- **LD-FR27** Kết quả lượt A có thêm khối báo: với mỗi cột số không phải khoá, số dòng âm và số dòng bằng 0 trong khi một cột số khác của cùng dòng khác 0; với mỗi quan hệ đã đo, số dòng có mã không trống nhưng không có ở bảng đích. Khối này không sinh thẻ và không chặn bước nào.

**Thẻ khoá (bước 5, lượt đọc B)**

- **LD-FR28** Lượt B chạy nền, có tiến trình và huỷ được như lượt A. Nó chỉ mở các cột khoá và các cột số của những bảng có khoá ngoại. Quyết định dòng lặp ở bước 3 được áp trước khi đếm.
- **LD-FR29** Mỗi khoá ngoại có ô trống sinh một thẻ thiếu mã, kèm: số dòng, tỷ lệ so với bảng, tổng từng cột số của các dòng đó, và ba phương án (xếp vào "Không rõ", bỏ, giữ ô trống) mỗi phương án có số dòng được tính.
- **LD-FR30** Thẻ nêu phương án đề xuất theo LD-D27 và câu lý do theo LD-D28. Phương án khác cũng có câu hệ quả sinh theo số liệu.
- **LD-FR31** Còn thẻ chưa quyết thì các lệnh của bước 6 trở đi bị từ chối. Bảng có dòng lặp khoá chưa được quyết ở bước 3 thì lượt B bị từ chối.

**Quy tắc (bước 6)**

- **LD-FR32** Mỗi cách sửa là một quy tắc có tên, có thứ tự, ở trạng thái đề xuất hoặc đã duyệt. Người dùng duyệt, sửa tham số, đổi thứ tự, bỏ.
- **LD-FR33** Danh mục quy tắc đóng, gồm đúng ba loại: đưa cột ngày về một dạng; thay giá trị viết sai; thêm cột bằng bảng tra theo một hoặc hai cột khoá. AI không thêm được loại.
- **LD-FR34** Quy tắc ngày theo LD-D30 và LD-D31.
- **LD-FR35** Quy tắc thay giá trị: máy tự đề xuất gộp các cách viết chỉ khác hoa thường, khoảng trắng hoặc dấu về cách viết nhiều dòng nhất; người dùng thêm, sửa, bỏ từng cặp. Không gọi AI.
- **LD-FR36** Bảng tra theo hai cột (LD-D34): bảng đích phải duy nhất theo các cột khoá; không thì quy tắc bị từ chối. Dòng không tìm thấy trong bảng tra thì cột mới để trống và được đếm là chưa xử lý.
- **LD-FR37** Gộp nhóm bằng AI giữ nguyên LD-D16, LD-FR20 – FR22 của 012: chỉ khi người dùng bấm, màn hình hiện đúng gói sẽ gửi, không quá 200 giá trị, duyệt từng dòng; kết quả là một quy tắc bảng tra, cột gốc giữ nguyên.
- **LD-FR38** Phát hiện không loại quy tắc nào xử lý được: máy trả "chưa có phép" và ghi một dòng vào sổ nhu cầu trên máy (LD-D18). Thư viện quy tắc trên máy theo LD-D15: quy tắc đã duyệt được lưu; nguồn mới có cột khớp thì máy đề xuất lại, người dùng vẫn phải duyệt.
- **LD-FR39** Còn quy tắc ở trạng thái đề xuất thì lệnh của bước 7 và bước 8 bị từ chối.

**Bài toán (bước 7)**

- **LD-FR40** Người dùng nêu nhiều bài toán trong một lần. Mỗi bài toán một lần gọi AI với đúng gói của 007: đề bài và cấu trúc (tên bảng, tên cột, kiểu, khoá, số dòng, quan hệ đã đo), cộng tên các cột do quy tắc đã duyệt tạo ra. Không giá trị ô, không dòng mẫu, không đường dẫn. Tên bảng và cột AI trả về mà không có trong cấu trúc thì bị bỏ.

**File sạch (bước 8, lượt đọc C)**

- **LD-FR41** Lượt C chạy nền, có tiến trình và huỷ được. Nó đọc lại mọi file theo luồng và áp theo thứ tự: quyết định dòng lặp, quyết định thẻ, các quy tắc đã duyệt, xử lý ô trống theo LD-D32. Có hai chế độ: chỉ kiểm (không ghi gì) và ghi.
- **LD-FR42** Ở chế độ ghi, máy ghi mỗi bảng thành một file CSV trong thư mục đích, kèm một file mô tả kiểu cột và một file số đối chiếu (số dòng vào, số dòng ra, tổng các cột số). Thư mục đích do người dùng chọn bằng hộp chọn thư mục, phải khác và không lồng với thư mục nguồn, và phải trống hoặc là kết quả của một lần ghi trước của chính công cụ này.
- **LD-FR43** Kết quả lượt C báo cho từng quy tắc: số dòng đổi, số dòng chưa xử lý kèm dạng của chúng. Huỷ hoặc lỗi giữa chừng không để lại file dở trong thư mục đích.
- **LD-FR44** File sạch chứa: các cột khoá, các cột bài toán dùng, các cột quy tắc tạo ra hoặc sửa. Khi chưa nêu bài toán nào thì chứa mọi cột.

**Giao diện**

- **LD-FR45** Task pane có luồng dữ liệu lớn bước 1–8 theo bản demo đã duyệt, gồm phần gắn dấu sheet mẫu và chặn sheet mẫu làm nguồn tính của 012.

## 5. Quy tắc bất biến

Giữ LD-R01 – R04, R06, R07 của 012. Thêm:

- **LD-R08** Lượt C chỉ ghi vào thư mục đích người dùng đã chọn trong phiên. Không ghi vào thư mục nguồn, workbook, hay nơi nào khác ngoài thư mục tạm của coordinator.
- **LD-R09** Đề xuất và câu lý do của thẻ không qua AI. Hai đường duy nhất luồng này gửi cho AI là gói gộp nhóm (LD-FR37) và gói đề bài kèm cấu trúc (LD-FR40), mỗi đường sau một lần bấm của người dùng.
- **LD-R10** Thư viện quy tắc và sổ nhu cầu nằm trên máy và không gửi cho AI. Sổ nhu cầu không chứa giá trị ô.
- **LD-R11** Mọi con số trên thẻ, trên quy tắc và trong file đối chiếu được tính trên toàn bộ file. Không con số nào tính từ mẫu.

## 6. Tiêu chí nghiệm thu

| ID | Tiêu chí |
| --- | --- |
| LD-AC14 | Trên `F012-S` với lựa chọn bỏ dòng giống hệt: có đúng một thẻ thiếu mã cho `ban_hang.Ma_khach` với 120 dòng; đề xuất là "Không rõ"; câu lý do nêu đúng số dòng, tổng và tỷ lệ mà bộ kiểm tự tính. Không có thẻ nào cho cột số hay cột không phải khoá. |
| LD-AC15 | Trên bộ phụ: các dòng thiếu mã có mọi cột số bằng 0 và dưới 0,1% số dòng thì đề xuất là "Bỏ"; đổi dữ liệu để vượt một trong hai ngưỡng thì đề xuất thành "Không rõ". |
| LD-AC16 | Khối báo nêu đúng số dòng âm, số dòng bằng 0 đáng ngờ và số mã không khớp của bộ phụ; không sinh thẻ và không chặn bước nào. |
| LD-AC17 | Quy tắc ngày của `ban_hang.Ngay` không duyệt được khi chưa chọn dạng đích. Quy tắc ngày của cột không chứng minh được thứ tự không duyệt được khi chưa trả lời thứ tự. |
| LD-AC18 | Quy tắc vùng tự đề xuất đúng các cách viết chỉ khác hoa thường và dấu; thêm tay một cặp thì quy tắc nhận. Không lần gọi AI nào xảy ra trên đường này. |
| LD-AC19 | Bảng tra hai cột có khoá ghép duy nhất được nhận và báo đúng số dòng không tìm thấy; bảng tra có khoá ghép lặp bị từ chối. |
| LD-AC20 | Gói gộp nhóm chỉ gồm tên cột, giá trị và số dòng; cột hơn 200 giá trị bị từ chối và AI không bị gọi. |
| LD-AC21 | Gói gửi cho AI ở bước Bài toán không chứa giá trị ô nào của fixture; cột AI nêu mà không tồn tại bị bỏ; cột do quy tắc tạo ra có trong cấu trúc gửi đi. |
| LD-AC22 | Lượt C ở chế độ ghi trên `F012-S`: `ban_hang` ra 79.964 dòng; 8.000 ngày được đổi, 0 dòng chưa xử lý; 2.000 tên vùng được đổi; 120 dòng thiếu mã thành "Không rõ"; tổng các cột số bằng số bộ kiểm tự tính; file trên đĩa đọc lại cho đúng các số đó. |
| LD-AC23 | Thư mục đích trùng hoặc lồng với thư mục nguồn, hoặc không trống mà không phải kết quả lần ghi trước, bị từ chối. Huỷ giữa chừng không để lại file nào. Ba file nguồn còn nguyên từng byte. |
| LD-AC24 | Còn thẻ chưa quyết thì lệnh quy tắc bị từ chối; còn quy tắc chưa duyệt thì lệnh bài toán và lượt C bị từ chối. |
| LD-AC25 | Cột chữ bài toán dùng có ô trống ra `N/A`; cột số và cột ngày bài toán dùng có ô trống vẫn trống. |
| LD-AC26 | Giao diện bước 1–8 trên Excel thật: ghi `Not run` hoặc `Blocked` cho tới khi chủ dự án chạy tay. |

## 7. Ngoài phạm vi

- Mô hình, chỉ số, trang báo cáo trong Power BI, và việc đối chiếu số sau khi Power BI nạp (đợt 3, LD-D35).
- Đọc thẳng nguồn SQL.
- Tra theo khoảng; tra hai chiều trên bảng dạng lưới.
- Thẻ cho số âm, giá trị 0, ô trống ở cột số (LD-D29, LD-D32).
- Bước xác nhận khoá (LD-D25).
- Lần xuất dữ liệu kế tiếp tự nối vào kết quả cũ; mỗi kỳ người dùng chạy lại luồng.

## 8. Thay đổi ranh giới phải ghi vào `AGENTS.md` khi làm

| Ranh giới hiện tại | Đổi thành |
| --- | --- |
| Luồng dữ liệu lớn không ghi gì ngoài thư mục tạm và sheet mẫu | Thêm một nơi ghi: thư mục đích của file sạch, do người dùng chọn trong phiên (LD-R08) |
| Chỉ gửi giá trị ô sau khi cấp quyền đọc giá trị | Thêm đường gửi của gộp nhóm: tên một cột, không quá 200 giá trị khác nhau và số dòng của mỗi giá trị, sau một lần bấm có xem trước |
| Gửi đề bài và cấu trúc cho bước phạm vi bài toán | Dùng lại cho luồng lớn, cộng tên cột do quy tắc tạo ra |

## 9. Điểm người viết tự quyết, chủ dự án chưa xác nhận

- Mã không khớp bảng tra (có mã nhưng không tìm thấy ở bảng đích) được báo ở khối báo, không sinh thẻ. Lý do: chủ dự án chỉ nói tới thẻ thiếu mã.
- Phương án "Không rõ" ghi chữ `Không rõ` vào cột khoá ngoại và thêm một dòng `Không rõ` vào file sạch của bảng đích, để nhóm đó có tên khi nối bảng.
- Trong câu lý do, cột được nêu là cột số có tổng lớn nhất về trị tuyệt đối, và tên cột ghi nguyên như trong file.
- Lượt C có thêm chế độ chỉ kiểm, không ghi.
- Xem trước của quy tắc lấy từ số đo lượt A thay vì tính trên mẫu.
- File sạch chỉ chứa cột khoá, cột bài toán dùng và cột quy tắc tạo hoặc sửa (theo câu "Ghi_chu không được xuất" trong demo).

# Spec 018 · Chạy lại bộ quy tắc cho đợt dữ liệu mới

**Cập nhật** 2026-12-17 · **Trạng thái** Chủ dự án đã chốt hướng (mục 3); không còn điểm chờ quyết (mục 10); **để chờ**: làm sau khi 015 xong, 017 được duyệt và làm; chưa có plan, chưa có code · **Nền** [012](../012-large-data-sample-rules/spec.md), [013](../013-large-data-clean-rules/spec.md), [014](../014-powerbi-live-mcp/spec.md), [015](../015-single-folder-flow/spec.md), [017](../017-extra-clean-rules/spec.md)

Tài liệu này chỉ nêu phần **thay đổi** so với 012–017. Điều gì không nhắc tới thì giữ nguyên.

## 1. Bài toán

Sau 013–017, người phân tích đi trọn bước 1–8 cho **một** bộ file raw: quyết dòng lặp, quyết thẻ, tạo và duyệt quy tắc, nêu bài toán, rồi ghi thư mục file sạch. Nhưng dữ liệu đến theo đợt: tháng sau có thư mục raw mới, cùng cấu trúc, cùng lỗi quen thuộc và vài lỗi mới. Hôm nay họ phải làm lại từ đầu mọi quyết định; thư viện quy tắc chỉ nhớ quy tắc thống nhất cách viết và vẫn bắt duyệt lại từng cái.

Chạy lại máy móc cũng nguy hiểm: một giá trị mới không có trong bảng thay thế lọt vào file sạch; một quyết định "bỏ dòng thiếu mã" hợp lý khi chỉ có 10 dòng sẽ làm hụt tổng khi đợt mới có 5.000 dòng mang doanh thu; một file raw chỉ có nửa tháng vẫn được ghi ra như bình thường.

Đợt này cho phép **lưu toàn bộ quyết định thành một bộ quy tắc có phiên bản**, rồi **chạy lại** bộ đó trên thư mục raw mới. Máy tự áp những gì còn đúng, **dừng và đề xuất** ở mọi chỗ đợt mới khác đợt trước, người dùng duyệt, rồi ghi thư mục file sạch mới kèm **so sánh với đợt trước**.

## 2. Hành trình

### Lần đầu (lưu bộ quy tắc)

| # | Người dùng làm | Máy làm |
| --- | --- | --- |
| 1–8 | Như 012–017 | Như 012–017 |
| 8+ | Sau khi ghi file sạch thành công, bấm **"Lưu thành bộ quy tắc"**, đặt tên (vd "Bán hàng tháng") | Lưu vào thư viện trên máy: phiên bản 1 gồm mọi quyết định và quy tắc đã duyệt, bài toán, cấu trúc nguồn, và bản tóm tắt đối chiếu của đợt này |

### Đợt sau (chạy lại)

| # | Người dùng làm | Máy làm |
| --- | --- | --- |
| R1 | Ở bước Nguồn, bấm "Chọn thư mục", chọn thư mục raw mới; chọn **"Chạy lại bộ quy tắc"** và chọn bộ (vd "Bán hàng tháng", phiên bản mới nhất) | Liệt kê file; **đề xuất ghép** từng file/sheet với bảng của bộ quy tắc (theo tên bảng, rồi theo tập cột) |
| R2 | Xác nhận hoặc sửa cách ghép; trả lời câu hỏi định dạng nếu có | Như bước 1 của 012/015 |
| R3 | Chờ hoặc huỷ | **Lượt đọc A** như 012 (không ghi mẫu vào Excel). So cấu trúc với bộ quy tắc |
| R4 | Trả lời **câu hỏi cấu trúc**: cột thiếu, cột lạ, cột đổi kiểu | Quy tắc dùng cột thiếu được **tạm tắt** cho đợt này; cột lạ được giữ hay bỏ theo lựa chọn; cột lạ được giữ thì máy đề xuất cách xử lý |
| R5 | Duyệt **các đề xuất của đợt mới** | Áp lại quyết định và quy tắc; mọi chỗ đợt mới khác đợt trước thành một mục đề xuất: giá trị mới chưa có trong bảng thay thế, dạng ngày mới, mã mới không có trong bảng tra, khoá phía "một" lặp mới, thẻ có số liệu khác hẳn đợt trước, dòng lặp khoá mới |
| R6 | Chọn thư mục đích; bấm chạy | **Lượt đọc C** như 013/017; ghi file sạch, `doi_chieu.json` và **`so_sanh_dot.json`** |
| R7 | Xem bảng so sánh với đợt trước | Cảnh báo mục chênh quá **10%**; không chặn |
| R8 | Nếu có thay đổi đã duyệt ở R4–R5, bấm "Lưu phiên bản mới" | Bộ quy tắc lên phiên bản mới; phiên bản cũ giữ nguyên |
| R9 | (Khi có bước 9–10) Bấm "Cập nhật mô hình" | Trỏ mô hình đã dựng sang thư mục file sạch mới, refresh, đối chiếu lại; chỉ số đã tạo được giữ |

## 3. Quyết định nghiệp vụ

**Chủ dự án chốt 2026-12-17:**

| Mã | Quyết định |
| --- | --- |
| LD-D69 | Bộ quy tắc lưu trong **thư viện trên máy**. Không ghi kèm vào thư mục file sạch. |
| LD-D70 | Thư viện lưu **mỗi lần duyệt thay đổi là một phiên bản** (ngày, nội dung thay đổi). Phiên bản cũ không bị sửa hay xoá ngầm. `so_sanh_dot.json` ghi đợt mới dùng phiên bản nào. |
| LD-D71 | Có nút **"Xuất / Nhập bộ quy tắc"** ra một file, để mang sang máy khác hoặc giữ bản sao. |
| LD-D72 | Thiếu cột mà một quy tắc dùng: quy tắc **tạm tắt cho đợt này**, vẫn nằm trong bộ quy tắc; đợt sau có lại cột thì tự bật lại. Không xoá quy tắc. |
| LD-D73 | Có cột lạ: **hỏi giữ hay bỏ**. Nếu giữ, máy đo cột đó như lượt A và **đề xuất cách xử lý** (làm sạch chữ, chuẩn hoá ngày, chuẩn hoá số, thống nhất cách viết); người dùng duyệt. |
| LD-D74 | Cột đổi kiểu so với đợt trước (vd số thành chữ lẫn `N/A`): **hỏi riêng**, đặt cùng chỗ với câu hỏi cột thiếu/cột lạ. |
| LD-D75 | Giá trị mới chưa có trong bảng thay thế, và mọi tình huống tương tự (dạng ngày mới, mã mới không có trong bảng tra, thẻ có số liệu khác hẳn): **dừng trước khi ghi**, máy **đề xuất**, người dùng duyệt. Duyệt thì thêm vào quy tắc. Không tự gộp, không tự áp khi chưa duyệt. |
| LD-D76 | So sánh đợt cũ và đợt mới bằng **`so_sanh_dot.json`** trong thư mục file sạch mới. Ngưỡng cảnh báo **10%**. **Chỉ cảnh báo**, không chặn ghi. |
| LD-D77 | Chạy lại **không ghi mẫu vào Excel** (bỏ bước 4). Gộp các lượt đọc khi bộ quy tắc đủ để không cần hỏi giữa chừng. |
| LD-D78 | Có tuỳ chọn **"giữ mọi cột"** cho bộ quy tắc dùng lâu dài, để thêm bài toán sau không phải chạy lại lượt C chỉ vì thiếu cột. |
| LD-D79 | **Cập nhật mô hình Power BI** khi có đợt mới (khi bước 9–10 đã bật). |
| LD-D88 | Mỗi đợt chạy lại ghi vào **một thư mục đích mới**; thư mục file sạch của các đợt trước được giữ nguyên. Power BI được trỏ sang thư mục mới khi cập nhật mô hình (LD-FR115). Lý do: giữ được file sạch và bằng chứng của đợt cũ, hợp với hướng partition theo đợt và việc nâng trần làm sau. |
| LD-D80 | Partition theo đợt và chế độ cộng dồn **để sau** khi xong các việc khác (chốt ngày 2026-12-17). Trong đợt này, mỗi lần chạy lại cho ra **một thư mục file sạch đầy đủ** thay cho đợt trước trong mô hình. |

**Người viết đề xuất, chờ xác nhận (mục 10 nếu có ý khác):**

| Mã | Quyết định |
| --- | --- |
| LD-D81 | Ghép file đợt mới với bảng của bộ quy tắc: máy **đề xuất** theo tên bảng (sau khi bỏ phần số/ngày tháng ở cuối tên file, vd `ban_hang_2027_01.csv` → `ban_hang`), rồi theo độ trùng tập cột; người dùng **xác nhận** trước khi đọc. Bảng của bộ quy tắc không có file ghép → hỏi: chạy thiếu bảng đó hay dừng. File không ghép được → hỏi: bỏ qua hay coi là bảng mới (bảng mới đi lại bước 5–6 của lần đầu cho riêng nó). |
| LD-D82 | Thẻ thiếu mã được coi là **khác hẳn** đợt trước, và phải hỏi lại, khi một trong các điều sau xảy ra: đề xuất của máy theo LD-D27 đổi (vd từ "Bỏ" sang "Không rõ"); tỷ lệ dòng thiếu mã vượt qua mốc 0,1%; tập cột số mang giá trị chuyển giữa rỗng và không rỗng; hoặc số dòng thiếu mã chênh quá 10% so với đợt trước. Ngoài các trường hợp đó, quyết định cũ được áp lại và hiện kèm số liệu đợt mới. |
| LD-D83 | Quyết định dòng lặp khoá được áp lại; nếu đợt trước chọn "Bỏ dòng giống hệt" thì vẫn bỏ dòng giống hệt. Nếu đợt mới có dòng lặp **khác nội dung** mà đợt trước không có, máy hỏi lại mục đó với ba lựa chọn của LD-D04. |
| LD-D84 | Bài toán được lấy từ bộ quy tắc, **không gọi lại AI**. Nếu một cột mà bài toán dùng bị thiếu ở đợt mới, máy báo bài toán đó "thiếu cột" và hỏi: chạy tiếp không có cột đó, hay dừng. Nêu lại bài toán (gọi AI theo 013 bước 7) là thao tác tự chọn. |
| LD-D85 | File xuất bộ quy tắc **có thể chứa giá trị ô** (khoá và đích của bảng thay thế, giá trị của bảng tra nhóm). Màn xuất nói rõ điều này. File chỉ ghi vào nơi người dùng chọn; không bao giờ gửi AI. Nhập một file thì máy kiểm định dạng, phiên bản định dạng và danh mục quy tắc đóng; loại quy tắc lạ → từ chối cả file. |
| LD-D86 | So sánh đợt dùng đợt **gần nhất đã ghi bằng cùng bộ quy tắc** làm mốc. Thư viện giữ bản tóm tắt đối chiếu (số dòng, tổng, số dòng đổi và chưa xử lý mỗi quy tắc; không giá trị ô) của mỗi đợt đã ghi, tối đa 24 đợt gần nhất cho mỗi bộ. |
| LD-D87 | Gộp lượt đọc (LD-D77): khi bộ quy tắc không có quy tắc khoá và đợt mới không có câu hỏi cấu trúc, lượt A và lượt B chạy trong **một lần đọc**. Có quy tắc khoá hoặc câu hỏi cấu trúc thì giữ hai lượt để người dùng trả lời ở giữa. Lượt C luôn là một lần đọc riêng. |

**Thay thế và giữ lại:**

| Điều cũ | Số phận |
| --- | --- |
| Thư viện quy tắc của 013 (chỉ đề xuất lại `replace_values` theo tên cột) | Giữ cho luồng lần đầu. Bộ quy tắc là một thứ mới trong cùng thư mục thư viện, không thay thế. |
| Bước 4 ghi mẫu (012) | Giữ cho lần đầu; bỏ khi chạy lại (LD-D77). Người dùng vẫn bấm được "Ghi mẫu" khi muốn xem. |
| LD-D04 (012), dòng lặp là quyết định của người dùng | Giữ: quyết định cũ chỉ được áp lại khi đợt mới không có dòng lặp khác nội dung mới (LD-D83). |
| LD-D26 – D28 (013), đề xuất thẻ tính tại máy | Giữ; LD-D82 dùng đúng các đề xuất đó để biết khi nào hỏi lại. |
| Bước 7 (013), gọi AI cho bài toán | Không gọi khi chạy lại (LD-D84). |
| 014, dựng mô hình chỉ vào file trống hoặc file do tool tạo | Giữ. Cập nhật mô hình (LD-D79) chỉ chạy trên mô hình có dấu của tool. |

## 4. Yêu cầu chức năng

### Lưu bộ quy tắc

- **LD-FR93** Sau một lượt C ở chế độ ghi thành công, người dùng lưu được bộ quy tắc với một tên (1–100 ký tự, không trùng tên bộ khác trong thư viện). Bộ quy tắc gồm: quyết định dòng lặp, quyết định thẻ, mọi quy tắc đã duyệt kèm thứ tự và nhóm, các bài toán và phạm vi đã kiểm của chúng, tuỳ chọn "giữ mọi cột", và **mô tả cấu trúc** của từng bảng (tên bảng, tên và kiểu cột, khoá, quan hệ đã đo). Không chứa đường dẫn tuyệt đối, không chứa dòng dữ liệu.
- **LD-FR94** Mỗi lần lưu tạo một **phiên bản** đánh số tăng dần, kèm ngày và danh sách thay đổi so với phiên bản trước (quy tắc thêm, sửa, xoá, tạm tắt; quyết định đổi; bài toán đổi). Phiên bản đã lưu không sửa được; xoá một bộ quy tắc phải được người dùng xác nhận và xoá mọi phiên bản của bộ đó.
- **LD-FR95** Kèm mỗi lần lưu (và mỗi đợt chạy lại đã ghi), thư viện giữ bản **tóm tắt đối chiếu** theo LD-D86.

### Xuất / Nhập

- **LD-FR96** "Xuất" ghi một phiên bản của bộ quy tắc ra một file vào nơi người dùng chọn qua hộp chọn của hệ điều hành; màn xuất nêu rõ file có thể chứa giá trị ô (LD-D85). "Nhập" đọc một file như vậy, kiểm theo LD-D85, rồi thêm vào thư viện như một bộ mới (trùng tên → hỏi đổi tên hoặc thêm làm phiên bản mới của bộ đó).
- **LD-FR97** Không lệnh nào gửi nội dung bộ quy tắc, file xuất hay bản tóm tắt đối chiếu cho AI.

### Ghép nguồn đợt mới

- **LD-FR98** Chọn "Chạy lại bộ quy tắc" sau khi chọn thư mục: máy đề xuất ghép theo LD-D81 và hiện cho mỗi bảng của bộ quy tắc: file/sheet được ghép, độ trùng tập cột, hoặc "không có file". Người dùng sửa được từng cặp ghép; một file chỉ ghép với một bảng. Nút đọc khoá tới khi mọi bảng đã có file hoặc đã được chọn "chạy thiếu bảng này", và mọi file thừa đã được chọn "bỏ qua" hoặc "bảng mới".
- **LD-FR99** Giới hạn của 012/015 (512 MiB mỗi file, 1 GiB cả bộ, 5.000.000 dòng mỗi bảng) và luật chỉ đọc file nguồn giữ nguyên.

### Câu hỏi cấu trúc

- **LD-FR100** Sau lượt A, máy so cấu trúc từng bảng với mô tả cấu trúc trong bộ quy tắc và lập một danh sách câu hỏi cấu trúc, mỗi mục một trong ba loại: **cột thiếu**, **cột lạ**, **cột đổi kiểu**. So tên cột bằng hàm chuẩn hoá tên của thư viện quy tắc.
- **LD-FR101** Cột thiếu: mỗi quy tắc, thẻ, quan hệ hoặc bài toán dùng cột đó được liệt kê; quy tắc chuyển sang **tạm tắt cho đợt này** (LD-D72) mà không cần trả lời. Cột thiếu là khoá của một quan hệ: quan hệ đó và các thẻ của nó không có ở đợt này, và màn hình nói rõ. Bài toán dùng cột thiếu: theo LD-D84.
- **LD-FR102** Cột lạ: người dùng chọn **giữ** hoặc **bỏ**. Bỏ: cột không có trong file sạch. Giữ: máy dùng số đo lượt A của cột đó để đề xuất 0 hoặc nhiều quy tắc (danh mục đóng của 017, trừ chuẩn hoá khoá) ở trạng thái "Đề xuất"; cột được giữ trong file sạch khi bộ quy tắc có "giữ mọi cột" hoặc người dùng đánh dấu cột đó cho một bài toán.
- **LD-FR103** Cột đổi kiểu: hiện kiểu cũ, kiểu mới, số ô không đọc được theo kiểu cũ kèm tối đa 3 dạng ô (không hiện giá trị). Người dùng chọn: **giữ kiểu cũ** (ô không đọc được được đếm là chưa xử lý; nếu cột có quy tắc chuẩn hoá thì quy tắc vẫn áp) hoặc **theo kiểu mới** (cột ghi theo kiểu mới trong `schema.json`; quy tắc cũ của cột không hợp kiểu mới được tạm tắt).
- **LD-FR104** Lượt B (hoặc lượt gộp, LD-D87) không bắt đầu khi còn câu hỏi cấu trúc chưa trả lời.

### Đề xuất của đợt mới

- **LD-FR105** Sau lượt B (hoặc lượt gộp), máy lập danh sách **đề xuất của đợt mới**. Mỗi mục thuộc một loại, kèm số dòng bị ảnh hưởng và tối đa 3 ví dụ:
  - **Giá trị mới cho bảng thay thế**: giá trị của cột có quy tắc thống nhất cách viết, chưa có trong bảng thay thế và khác mọi giá trị đích. Nếu giá trị đó sau chuẩn hoá trùng một đích có sẵn, máy điền sẵn đích đó; nếu không, mục ở dạng "chưa có đích", người dùng chọn đích có sẵn, nhập đích mới, hoặc "giữ nguyên".
  - **Giá trị mới cho bảng tra nhóm** (từ gộp nhóm bằng AI): giá trị chưa có trong bảng tra; người dùng chọn nhóm có sẵn hoặc "giữ chưa gán". Không gọi lại AI tự động; người dùng bấm được "Nhờ AI gộp" theo đúng đường và gói của 013 cho riêng các giá trị mới.
  - **Dạng ngày mới**: dạng ngày của cột có quy tắc chuẩn hoá ngày mà đợt trước không có; nếu thứ tự ngày/tháng không chứng minh được, hỏi như LD-D31.
  - **Dạng số mới**: cột có quy tắc chuẩn hoá số mà đợt mới có kiểu dấu phân cách đo được khác tham số đã duyệt.
  - **Mã mới không có trong bảng tra** (quy tắc thêm cột từ bảng tra): số dòng không tìm thấy tăng so với đợt trước.
  - **Khoá lặp mới sau chuẩn hoá** (quy tắc khoá, 017): theo LD-D67.
  - **Thẻ khác hẳn**: theo LD-D82; người dùng chọn lại trong ba lựa chọn của 013.
  - **Dòng lặp khác nội dung mới**: theo LD-D83.
- **LD-FR106** Mục không thuộc loại nào ở trên thì không sinh đề xuất: quyết định và quy tắc được áp lại như đã duyệt. Màn đề xuất nêu tổng số quy tắc được áp lại không cần hỏi.
- **LD-FR107** Lượt C không bắt đầu (`LD_RERUN_PENDING`) khi còn mục đề xuất chưa duyệt. Duyệt một mục là chấp nhận, sửa, hoặc chọn "giữ nguyên" (giá trị lọt qua như hiện tại và được đếm là chưa xử lý ở quy tắc đó); không có lựa chọn "áp tất cả" mà không xem từng loại, nhưng duyệt được cả một loại bằng một lần bấm sau khi đã thấy danh sách của loại đó.
- **LD-FR108** Thay đổi đã duyệt ở R4–R5 (quy tắc tạm tắt, bảng thay thế thêm giá trị, quyết định thẻ đổi, cột lạ giữ/bỏ, quy tắc mới cho cột lạ) chỉ có hiệu lực cho đợt đang chạy cho tới khi người dùng lưu phiên bản mới (R8). Không lưu thì phiên bản cũ của bộ quy tắc không đổi.

### Ghi và so sánh

- **LD-FR109** Thư mục đích của đợt chạy lại phải là một thư mục mới (LD-D88): thư mục rỗng, hoặc chưa có; chọn lại thư mục file sạch của một đợt trước (có file dấu của tool) bị từ chối bằng `LD_DEST_NOT_EMPTY` kèm câu giải thích. Lượt C của đợt chạy lại theo đúng 013/017 (thứ tự, ghi an toàn qua thư mục con tạm, các file và tuỳ chọn file dòng chưa xử lý), cộng thêm `so_sanh_dot.json` trong thư mục đích.
- **LD-FR110** `so_sanh_dot.json` gồm: tên bộ quy tắc, phiên bản dùng cho đợt này, phiên bản và ngày của đợt mốc (LD-D86); với mỗi bảng: số dòng ra, tổng từng cột số trong tổng kiểm soát, của hai đợt và chênh lệch tương đối; với mỗi quy tắc: số dòng đổi và số dòng chưa xử lý của hai đợt; danh sách bảng/cột/quy tắc chỉ có ở một trong hai đợt; danh sách mục **cảnh báo** là mọi số có chênh lệch tương đối lớn hơn 10% (chênh từ 0 sang khác 0 luôn là cảnh báo). Không chứa giá trị ô.
- **LD-FR111** Màn kết quả hiện bảng so sánh và tô nổi các mục cảnh báo. Cảnh báo **không chặn** ghi (LD-D76). Khi không có đợt mốc (lần đầu của bộ, hoặc thư viện đã xoá tóm tắt), `so_sanh_dot.json` vẫn được ghi với `baseline: null` và không có cảnh báo.

### Chạy nhanh

- **LD-FR112** Chạy lại không ghi mẫu vào Excel (LD-D77); nút "Ghi mẫu" vẫn có ở màn kết quả lượt A cho người muốn xem.
- **LD-FR113** Khi đủ điều kiện của LD-D87, lượt A và lượt B chạy trong một lần đọc; mọi số đo phải giống hệt chạy hai lượt riêng.

### Giữ mọi cột

- **LD-FR114** Bộ quy tắc có tuỳ chọn "giữ mọi cột" (mặc định tắt, như 013). Khi bật, bước chọn cột của lượt C giữ mọi cột của nguồn (trừ cột người dùng chọn "bỏ" ở LD-FR102) thay vì chỉ cột khoá, cột bài toán dùng và cột do quy tắc tạo. Luật ô trống thành `N/A` của LD-D32 vẫn chỉ áp cho cột bài toán dùng.

### Cập nhật mô hình Power BI

- **LD-FR115** Khi `largePowerBiV1` có (014) và cửa sổ Power BI được chọn có mô hình mang dấu của tool, "Cập nhật mô hình" làm theo thứ tự: kiểm thư mục file sạch mới như bước 9 của 014; so bảng/cột/quan hệ của `mo_hinh.json` mới với mô hình hiện có; trỏ tham số thư mục sang thư mục mới; thêm bảng, cột, quan hệ mới; **không xoá** bảng, cột hay quan hệ không còn trong đợt mới mà liệt kê chúng là "không còn nguồn" (theo luật không có lệnh xoá của 014); refresh; đối chiếu số dòng và tổng như bước 9; cập nhật dấu `cleanId` và `rulesHash`.
- **LD-FR116** Chỉ số đã tạo ở bước 10 được giữ. Sau refresh, máy chạy lại truy vấn thử của từng chỉ số (như bước 10 của 014) và báo chỉ số nào lỗi vì cột/bảng không còn nguồn; không tự sửa, không tự xoá chỉ số.
- **LD-FR117** Mô hình không mang dấu của tool → từ chối như `LD_PBI_MODEL_NOT_EMPTY` của 014. Tool không lưu file `.pbix` cho người dùng (giữ 014).

## 5. Quy tắc bất biến

- **LD-R24** Đợt này không thêm đường AI nào. Chạy lại không tự gọi AI; chỉ hai đường của 013 (gộp nhóm, bài toán) còn dùng được và chỉ khi người dùng bấm, với đúng gói và lần xác nhận của 013.
- **LD-R25** Không quyết định nào được áp ở đợt mới mà người dùng chưa từng duyệt: mọi thay đổi so với phiên bản đang dùng đều đi qua màn đề xuất hoặc câu hỏi cấu trúc.
- **LD-R26** File nguồn chỉ đọc. Ghi mới chỉ gồm: thư viện trên máy (bộ quy tắc, phiên bản, tóm tắt đối chiếu), file xuất ở nơi người dùng chọn, `so_sanh_dot.json` trong thư mục đích.
- **LD-R27** Thư viện, bộ quy tắc, file xuất và tóm tắt đối chiếu không bao giờ được gửi AI. Tóm tắt đối chiếu và `so_sanh_dot.json` không chứa giá trị ô.
- **LD-R28** Phiên bản bộ quy tắc đã lưu là bất biến; mọi thay đổi tạo phiên bản mới.

## 6. Tiêu chí nghiệm thu

| Mã | Tiêu chí |
| --- | --- |
| LD-AC60 | Trên `F012-S` sau một lượt C ghi: lưu bộ quy tắc tạo phiên bản 1 chứa đúng các quyết định, quy tắc, bài toán, mô tả cấu trúc của phiên; không có đường dẫn tuyệt đối, không có dòng dữ liệu (bộ kiểm dò mọi giá trị ô của fixture ngoài khoá/đích bảng thay thế và bảng tra). Lưu lần hai sau một thay đổi tạo phiên bản 2 với danh sách thay đổi đúng; phiên bản 1 giống hệt từng byte. |
| LD-AC61 | Xuất rồi nhập lại vào một thư viện tạm khác: bộ quy tắc giống hệt. File có loại quy tắc lạ hoặc phiên bản định dạng lạ: từ chối cả file, thư viện không đổi. Bộ trả lời AI không bị gọi trong mọi thao tác xuất/nhập. |
| LD-AC62 | Fixture đợt mới `F018-M1` cùng cấu trúc với `F012-S`, tên file có hậu tố tháng: ghép đề xuất đúng mọi bảng. Bỏ một file: bảng đó "không có file", nút đọc khoá tới khi chọn "chạy thiếu bảng này". Thêm một file lạ: phải chọn bỏ qua hoặc bảng mới. |
| LD-AC63 | `F018-M2` thiếu cột `Vung`, thêm cột `Ma_KM`, cột `So_luong` lẫn chữ: đúng ba câu hỏi cấu trúc; quy tắc của `Vung` tạm tắt, vẫn có trong bộ quy tắc; giữ `Ma_KM` sinh đề xuất làm sạch chữ khi cột có khoảng trắng thừa; `So_luong` "giữ kiểu cũ" đếm đúng số ô chưa xử lý. Lượt B bị từ chối khi còn câu hỏi chưa trả lời. |
| LD-AC64 | `F018-M3` có `Ha Noi `, `H.Nội`, `HN2` mới ở `Vung`, dạng ngày `03-Jan-2027`, SKU mới không có trong bảng giá vốn, thẻ `Ma_khach` từ 10 dòng không mang giá trị thành 5.000 dòng mang doanh thu: mỗi tình huống đúng một mục đề xuất đúng loại; `Ha Noi ` được điền sẵn đích `Hà Nội`, `HN2` "chưa có đích"; thẻ được hỏi lại với đề xuất "Không rõ". `clean/start` trả `LD_RERUN_PENDING` tới khi duyệt hết. Bộ trả lời AI không bị gọi. |
| LD-AC65 | Đợt mới không có gì khác đợt trước: không câu hỏi cấu trúc, không mục đề xuất; lượt A và B gộp thành một lần đọc; số đo giống hệt chạy hai lượt; file sạch giống hệt từng byte file sạch của đợt trước khi dữ liệu nguồn giống hệt. Không có lần ghi nào vào Excel. |
| LD-AC66 | `so_sanh_dot.json` của `F018-M3` so với đợt `F012-S`: số dòng, tổng, số dòng đổi và chưa xử lý mỗi quy tắc bằng số bộ kiểm tự tính; mọi chênh lệch lớn hơn 10% (và mọi chênh từ 0 sang khác 0) có trong `warnings`, không có mục nào khác; không chứa giá trị ô; ghi đúng phiên bản bộ quy tắc của hai đợt. Không có đợt mốc: `baseline: null`, không cảnh báo. Lượt C không bị chặn vì cảnh báo. |
| LD-AC67 | Không lưu phiên bản mới sau đợt chạy lại: phiên bản đang có không đổi. Lưu: phiên bản mới chứa bảng thay thế đã thêm, quy tắc tạm tắt vẫn có mặt với trạng thái tạm tắt của đợt đó được ghi trong danh sách thay đổi. |
| LD-AC68 | "Giữ mọi cột" bật: file sạch có mọi cột nguồn trừ cột chọn bỏ; `N/A` chỉ ở cột bài toán dùng. Tắt: như 013. |
| LD-AC69 | Trên MCP giả: "Cập nhật mô hình" với thư mục file sạch mới có thêm một bảng và thiếu một cột: bảng mới được tạo; cột thiếu được liệt kê "không còn nguồn", MCP giả không nhận lệnh xoá nào; đối chiếu lại đúng; chỉ số dùng cột thiếu được báo lỗi, không bị xoá. Mô hình không có dấu: từ chối, không lệnh ghi nào. Phần Desktop thật: `Blocked` tới 014F. |
| LD-AC70 | File nguồn còn nguyên từng byte sau mọi bước của đợt chạy lại. `py -B tools/flow_check.py --through 10` không FAIL; `NOT RUN` chỉ gồm điểm Excel thật và Desktop thật. |

## 7. Thực thể dữ liệu

- **Bộ quy tắc**: tên, danh sách phiên bản, tuỳ chọn "giữ mọi cột".
- **Phiên bản bộ quy tắc** (bất biến): số phiên bản, ngày, danh sách thay đổi, quyết định dòng lặp, quyết định thẻ, quy tắc (6 loại của 017, có thứ tự và nhóm), bài toán và phạm vi, mô tả cấu trúc từng bảng, `rulesHash`.
- **Tóm tắt đối chiếu của một đợt**: bộ quy tắc, phiên bản, ngày, mỗi bảng số dòng và tổng kiểm soát, mỗi quy tắc số dòng đổi và chưa xử lý. Không giá trị ô.
- **Cặp ghép nguồn**: bảng của bộ quy tắc ↔ file/sheet của đợt mới, hoặc "không có file" / "bỏ qua" / "bảng mới".
- **Câu hỏi cấu trúc**: loại (thiếu / lạ / đổi kiểu), bảng, cột, các quy tắc/thẻ/quan hệ/bài toán bị ảnh hưởng, trả lời.
- **Mục đề xuất của đợt mới**: loại (mục LD-FR105), quy tắc hoặc thẻ liên quan, số dòng, ví dụ, đề xuất của máy, trả lời của người dùng.
- **`so_sanh_dot.json`**: như LD-FR110.

## 8. Phụ thuộc

- **017** phải xong trước: bộ quy tắc lưu 6 loại quy tắc và nhóm của 017; đề xuất "khoá lặp mới" dùng LD-D67.
- **014F** (MCP thật) là điều kiện để LD-FR115 – 117 chạy trên Desktop thật; trước đó chỉ kiểm trên MCP giả.
- **015** cho lối vào "Chọn thư mục" duy nhất; "Chạy lại bộ quy tắc" là lựa chọn sau khi chọn thư mục.

## 9. Ngoài phạm vi

- Partition theo đợt trong mô hình Power BI, chế độ cộng dồn nhiều đợt, chống trùng giữa các đợt (LD-D80; làm sau).
- Lịch chạy tự động, chạy không cần người dùng duyệt.
- Chia sẻ thư viện qua mạng; đồng bộ nhiều máy (chỉ có Xuất / Nhập file).
- Gộp hai bộ quy tắc; so sánh hai phiên bản bất kỳ ngoài danh sách thay đổi liền kề.
- Xoá bảng, cột, quan hệ hay chỉ số trong Power BI.

## 10. Trạng thái các điểm cần chủ dự án quyết

**Đã chốt ngày 2026-12-17:**

- **LD-D88:** mỗi đợt ghi vào thư mục đích mới, giữ file sạch của các đợt trước.

**Làm theo đề xuất, chủ dự án chưa nêu ý khác:** LD-D81 – LD-D87.

## 11. Việc để sau (chủ dự án chốt 2026-12-17, ghi lại để không quên)

| Việc | Ghi chú |
| --- | --- |
| **Partition theo đợt** trong mô hình Power BI, chế độ cộng dồn nhiều đợt, chống trùng giữa các đợt | Hai cách đã bàn: (a) mỗi đợt một partition của bảng trong mô hình, cần kiểm chứng Desktop và MCP thật có tạo và refresh từng partition được không; (b) một truy vấn gộp mọi thư mục đợt kèm cột `Dot`, chắc chạy nhưng refresh đọc lại mọi đợt. Hướng đã nêu: làm (b) trước, nâng lên (a) nếu 014F chứng minh được. Thư mục mới mỗi đợt (LD-D88) và `dot.json` dùng chung cho cả hai cách. Mỗi lần import, hỏi người dùng: thêm đợt mới / thay một đợt cũ / thay toàn bộ. |
| **Nâng trần ghi vào Excel** (đợt 016, theo LD-D55 của 015) | Bước 4 ghi mỗi bảng thành một lần ghi riêng; một bảng vào đủ khi riêng nó không quá khoảng 2 MiB cân nặng và 400.000 ô; bảng lớn hơn vẫn chỉ hiện mẫu. Cần spec riêng, làm sau khi 015 đã thử trên Excel thật. |

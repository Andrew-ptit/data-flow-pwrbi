# Spec 017 · Quy tắc làm sạch bổ sung: khoá, số, khoảng trắng, áp nhiều bảng, file dòng chưa xử lý

**Cập nhật 2026-12-21** · Chủ dự án đã duyệt P1-B, H05 và K5 ở mục 3. Các chi tiết LD-FR123–125 ở mục 9 vẫn chờ xác nhận. Xem [kế hoạch](plan.md), [hợp đồng](contracts/workflow-io.md), [công việc](tasks.md) và [nghiệm thu](acceptance.md).

Tài liệu này chỉ nêu phần **thay đổi** so với 012–015. Điều gì không nhắc tới thì giữ nguyên. Đợt 016 (nâng trần ghi vào Excel) là việc riêng; đợt 018 (chạy lại bộ quy tắc theo đợt) làm sau đợt này và dùng các loại quy tắc của đợt này.

## 1. Bài toán

Danh mục quy tắc đóng của 013 chỉ có ba loại: chuẩn hoá ngày, thống nhất cách viết, thêm cột từ bảng tra. Khi rà lại khâu từ làm sạch đến thư mục file sạch cho Power BI (2026-12-17), có bốn chỗ làm sai số hoặc khó kiểm ngay cả khi chỉ chạy một đợt:

1. **Khoá không được chuẩn hoá.** `KH001 ` (dư dấu cách) hoặc `kh001` ở bảng giao dịch không khớp `KH001` ở bảng danh mục. Lượt A báo "mã không khớp", thẻ thiếu mã đếm sai, quan hệ trong Power BI hở. Quy tắc thống nhất cách viết không dùng được cho khoá vì cột khoá thường có quá 50.000 giá trị khác nhau.
2. **Số lưu dạng chữ, dấu phân cách kiểu Việt Nam.** Lượt A đã phát hiện (`DQ_NUMBER_AS_TEXT` kèm kiểu dấu phân cách đo được) nhưng luồng làm sạch không có quy tắc sửa. Bước 9 đặt kiểu cột theo `en-US`, nên `1.234,5` thành lỗi hoặc sai số và bảng đối chiếu lệch mà không rõ vì sao.
3. **Khoảng trắng và ký tự lạ trong cột chữ** (dấu cách đầu/cuối, nhiều dấu cách liền nhau, khoảng trắng không ngắt dòng, ký tự điều khiển) chỉ được báo, không có quy tắc sửa.
4. **Cột trùng tên ở nhiều bảng phải tạo quy tắc từng bảng một**, dễ làm sạch không đồng nhất (`Vung` ở `khach_hang` gộp một kiểu, ở `cua_hang` gộp kiểu khác).

Ngoài ra, các dòng quy tắc **không xử lý được** chỉ được báo theo dạng ô (`NN/NN/NNNN`) và số lượng; người dùng không biết là dòng nào để sửa.

## 2. Hành trình sau thay đổi

| # | Người dùng làm | Máy làm |
| --- | --- | --- |
| 1–3 | Như 012–015 | Như 012–015. Lượt A đo thêm: với mỗi quan hệ một cột, số dòng **sẽ khớp nếu chuẩn hoá khoá**; với mỗi cột chữ, số ô có khoảng trắng thừa hoặc ký tự lạ; với mỗi bảng, số ô sẽ được cắt khoảng trắng đầu/cuối khi ghi file sạch |
| 4 | Như 012–015 | Như 012–015 |
| **4b (mới)** | Xem đề xuất chuẩn hoá khoá cho từng quan hệ; chọn các phép chuẩn hoá; duyệt | Xem trước: tỷ lệ khớp trước/sau, số giá trị khoá bị gộp ở mỗi phía. Quy tắc áp **giống nhau cho cả hai phía** của quan hệ |
| 5 | Như 013 | Lượt B áp quy tắc khoá đã duyệt **trước** khi đếm thẻ; đo lại tỷ lệ khớp sau chuẩn hoá |
| 6 | Như 013, thêm hai loại quy tắc: **chuẩn hoá số**, **làm sạch chữ**. Chọn một lần **kiểu viết số của bộ file** (`1.234,5` hay `1,234.5`). Khi duyệt một quy tắc, trả lời câu "áp cho cả N bảng có cột trùng tên?": xem 3 ví dụ của từng bảng, sửa đề xuất của từng bảng hoặc chọn bảng giữ nguyên | Điền sẵn kiểu viết số từ bằng chứng đo được. Xem trước số dòng đổi và ví dụ **riêng cho từng bảng** |
| 7 | Như 013 | Như 013 |
| 8 | Như 013; chọn thêm tuỳ chọn **"Ghi file dòng chưa xử lý"** | Lượt C **luôn cắt khoảng trắng đầu/cuối của mọi ô**, rồi áp mọi quy tắc theo thứ tự; khi bật tuỳ chọn, ghi thêm `chua_xu_ly_<bảng>.csv` vào thư mục đích; mỗi bảng tra gộp nhóm đã duyệt được ghi thành `bang_tra_<cột>.csv` |
| 9–10 | Như 014 | Như 014. File dòng chưa xử lý và file bảng tra không được nạp vào mô hình |

## 3. Quyết định nghiệp vụ

**Chủ dự án chốt 2026-12-21 cho 017, triển khai sau 019F.** Giữ nguyên nền đối chứng 019.

- **P1-B, phương án B1.** Dùng bộ đếm giá trị phân biệt hiện có của cột cho `distinct`, phân biệt hoa/thường sau khi cắt đầu/cuối ở mọi cỡ dữ liệu. Tách phép đếm gần trùng trên khoá chuẩn hoá. Kiểm tra hai phía mốc 10.000 và 50.000 dòng. Quyết định này không thay đổi cách tìm khoá ghép trong P1-C.
- **H05-1.** Cảnh báo ở bước 4b nếu phía “một” còn trùng khi so không phân biệt hoa/thường và bỏ khoảng trắng cuối. Giữ quyền duyệt quy tắc và quyết định dòng lặp theo LD-D67. Nếu file sạch còn trùng, bước 9 chặn tạo quan hệ.
- **H05-2.** Giữ riêng từng quyết định dòng lặp theo bảng, nguồn phát hiện và cột khoá. Sửa hoặc bỏ quy tắc khoá chỉ làm mất hiệu lực quyết định tương ứng của quy tắc đó. Không ghi đè quyết định lượt A.
- **H05-3.** Thẻ đếm riêng mã trống và mã có giá trị nhưng không khớp. Chuẩn hoá mã không làm giảm số ô trống (LD-AC51).
- **H05-4.** Trong nhóm ký tự định dạng Unicode, quy tắc làm sạch chữ chỉ bỏ thêm U+200B và U+FEFF. Giữ U+200C, U+200D và các ký tự định dạng khác. Đếm ô bị ảnh hưởng vào `byKind.control` theo LD-FR74. Không tự động bỏ hai ký tự này khi chưa áp quy tắc.
- **K5.** Kiểm đủ các trường cũ của `notices` và ba khối mới `keyMatchIfNormalised`, `textClean`, `autoTrim` theo [hợp đồng 017](contracts/workflow-io.md).

**Chủ dự án chốt 2026-12-17:**

| Mã | Quyết định |
| --- | --- |
| LD-D56 | Thêm loại quy tắc **chuẩn hoá khoá**. Các phép chọn được: gộp khoảng trắng liên tiếp, đổi hoa/thường (về chữ hoa, về chữ thường, hoặc giữ), bỏ số 0 đầu. Quy tắc áp **trước lượt B** và **giống nhau cho cả hai phía** của một quan hệ. (Sửa 2026-12-20: phép "cắt khoảng trắng đầu/cuối" bỏ khỏi quy tắc vì lượt C làm tự động, LD-D89.) |
| LD-D57 | Thêm loại quy tắc **chuẩn hoá số**: người dùng chọn dấu phân cách hàng nghìn/thập phân cho một cột. Trong file sạch, số luôn ghi dạng không có dấu hàng nghìn, dấu thập phân là dấu chấm (`1234.5`). |
| LD-D58 | Khi duyệt một quy tắc, máy hỏi **"áp cho cả N bảng có cột trùng tên?"** và cho xem trước số dòng đổi **riêng cho từng bảng**. |
| LD-D59 | Tuỳ chọn **ghi file `chua_xu_ly_<bảng>.csv`** vào thư mục đích. File chỉ nằm trên máy, không gửi AI. |
| LD-D60 | Thêm loại quy tắc **làm sạch chữ** cho cột chữ (từ ý "nếu giữ cột thì máy đọc xem có cần cắt khoảng trắng, làm sạch…"). |
| LD-D67 | Sau chuẩn hoá khoá, nếu phía "một" có giá trị khoá bị lặp: quy tắc **vẫn duyệt được**; các dòng lặp mới đi vào **quyết định dòng lặp như bước 3** (Bỏ dòng giống hệt · Giữ tất cả · Xem dòng khác nội dung). |
| LD-D68 | File dòng chưa xử lý chỉ gồm: số dòng trong file gốc, các cột khoá, tên quy tắc, tên cột và giá trị gốc của ô chưa xử lý. Không ghi cả dòng gốc. |

**Chủ dự án rà lại 2026-12-20** (bản đề xuất ngày 12-17 của người viết đã được thay bằng các dòng dưới):

| Mã | Quyết định |
| --- | --- |
| LD-D61 | **Giữ như đề xuất.** "Bỏ số 0 đầu" **tắt mặc định** và chỉ áp cho giá trị khoá **toàn chữ số** (`00123` → `123`; `KH0012` giữ nguyên). Giá trị toàn số 0 (`000`) thành `0`. |
| LD-D62 | **Sửa.** Làm sạch chữ gồm: gộp khoảng trắng liên tiếp thành một dấu cách, đổi khoảng trắng không ngắt dòng và tab thành dấu cách, bỏ ký tự điều khiển không in được. Cắt đầu/cuối không còn là phép của quy tắc (LD-D89). **Không** đổi hoa/thường, **không** bỏ dấu tiếng Việt: việc đó làm bằng quy tắc thống nhất cách viết ở **bước 6**. |
| LD-D63 | **Sửa.** Chuẩn hoá số **bỏ ký hiệu tiền tệ và đơn vị** rồi chuyển thành số: `1.000 đ` → `1000`, `$2.500,5` → `2500.5`, `5 kg` → `5` (với kiểu viết số `1.234,5`). Cột lẫn nhiều ký hiệu (vừa `đ` vừa `$`) vẫn bỏ ký hiệu; xem trước liệt kê từng ký hiệu đã bỏ kèm số ô để người dùng thấy cột có lẫn đơn vị. Đơn vị có chữ số theo sau cũng được nhận: `10 m2` → `10`. Khi cột có đơn vị, máy **đề nghị thêm một cột đơn vị** (`<cột>_don_vi`) để giữ lại ký hiệu đã tách (`đ`, `kg`, `m2`); người dùng chọn có thêm hay không. **Phần trăm giữ nguyên**: ô `12%` không đổi và được đếm là chưa xử lý. |
| LD-D64 | **Sửa.** Có một cài đặt **kiểu viết số của bộ file** (`1.234,5` hoặc `1,234.5`), hỏi một lần như câu hỏi thứ tự ngày-tháng. Máy điền sẵn từ bằng chứng đo được (kiểu dấu phân cách của các cột đã chứng minh, và dấu ngăn cột của file CSV); không đủ bằng chứng thì người dùng **phải chọn**, máy không tự đoán. Mọi quy tắc chuẩn hoá số dùng cài đặt này làm mặc định; từng cột vẫn đổi riêng được. Cài đặt chỉ nằm trên máy, không gửi AI. |
| LD-D65 | **Sửa.** Áp nhiều bảng tạo **một quy tắc riêng cho mỗi bảng** (mỗi quy tắc có xem trước, thứ tự và trạng thái riêng), gắn chung một mã nhóm. Màn hỏi "áp cho cả N bảng?" hiện cho **từng bảng**: tối đa 3 ví dụ trước/sau và đề xuất của máy; người dùng **sửa đề xuất của riêng bảng đó** (ô "Khác") hoặc chọn **giữ nguyên bảng đó** (không tạo quy tắc). Sửa hoặc xoá một quy tắc trong nhóm thì máy hỏi "chỉ bảng này hay cả nhóm?". Gộp nhóm bằng AI cho cột trùng tên **dùng lại đường AI gộp nhóm đã có** (013, LD-FR37) theo cách **một bảng tra chung**: giá trị của cột đó ở các bảng người dùng chọn được gộp thành một danh sách, gửi **một gói sau một lần bấm**, duyệt một bảng tra, áp cho mọi bảng đã chọn (chủ dự án chốt 2026-12-20). Không mở đường mới. Không áp nhiều bảng cho bảng tra do người dùng tự cung cấp. |
| LD-D66 | **Chủ dự án chốt 2026-12-20.** Thứ tự áp trong lượt C: cắt khoảng trắng đầu/cuối (LD-D89) → quyết định dòng lặp → **chuẩn hoá khoá** → quyết định thẻ → **làm sạch chữ** → các quy tắc còn lại theo thứ tự người dùng xếp → ô trống thành `N/A` (LD-D32). Khoá chuẩn hoá trước thẻ vì thẻ đếm trên khoá; làm sạch chữ chạy trước thống nhất cách viết để bảng thay thế không phải chứa các biến thể chỉ khác khoảng trắng. |
| LD-D89 | **Mới.** File sạch phải khớp với cái lượt A đã đo: lượt C **luôn cắt khoảng trắng đầu/cuối của mọi ô**, không cần quy tắc và không cần duyệt, và ghi số ô đã cắt của từng bảng vào `doi_chieu.json`. Lý do: lượt A vốn cắt khoảng trắng trước khi đo, nên hôm nay `KH001 ` được báo "khớp" ở bước 3 nhưng file sạch vẫn chứa `KH001 `. Phạm vi "mọi ô" đã được chủ dự án xác nhận. |
| LD-D90 | **Mới, chủ dự án chốt 2026-12-20.** Gộp nhóm bằng AI chạy theo hai lớp: **máy gộp tại chỗ trước** các biến thể cách viết (khác hoa/thường, dấu tiếng Việt, khoảng trắng: `Hà Nội`, `ha noi`, `Ha  Noi`), rồi **chỉ gửi AI phần còn sót**: mỗi nhóm biến thể một giá trị đại diện (cách viết nhiều dòng nhất) kèm tổng số dòng của nhóm. Các biến thể còn lại không rời máy và nhận cùng nhóm với giá trị đại diện. Giới hạn 200 giá trị tính sau khi gộp tại chỗ. |
| LD-D91 | **Mới, chủ dự án chốt 2026-12-20.** Mỗi bảng tra gộp nhóm đã duyệt được **ghi thành một file CSV trong thư mục file sạch** (`bang_tra_<cột>.csv`): giá trị gốc, nhóm, số dòng, nguồn của dòng (AI, máy gộp tại chỗ, người dùng sửa). File để kiểm lại và dùng lại bằng tay; chỉ nằm trên máy, không gửi AI, không nạp vào mô hình Power BI. |

**Thay thế và giữ lại:**

| Điều cũ | Số phận |
| --- | --- |
| Danh mục quy tắc đóng 3 loại (013) | Mở rộng thành **6 loại**; vẫn đóng. Không có quy tắc tự viết hay biểu thức tuỳ ý. |
| LD-D23 (013), thứ tự Thẻ → Quy tắc → Bài toán | Giữ. Riêng chuẩn hoá khoá đứng **trước** Thẻ (bước 4b), vì thẻ đếm trên khoá. |
| LD-D25 (013), khoá ngoại chỉ nhận khi cột trùng tên | Giữ. Chuẩn hoá khoá không tạo quan hệ giữa hai cột khác tên. |
| Thư viện quy tắc (013) | Quy tắc loại mới được ghi vào thư viện khi duyệt, nhưng **chỉ** quy tắc thống nhất cách viết được tự đề xuất lại như hiện nay. Đề xuất lại các loại khác thuộc đợt 018. |

## 4. Yêu cầu chức năng

### Đo thêm ở lượt A

- **LD-FR73** Với mỗi quan hệ một cột đã đo, lượt A đếm thêm số dòng có mã không khớp nhưng **sẽ khớp** sau phép chuẩn hoá mặc định (gộp khoảng trắng, không phân biệt hoa/thường), và số dòng sẽ khớp thêm nếu bật bỏ số 0 đầu. "Không khớp" tính trên giá trị đã cắt đầu/cuối, đúng như số đo khớp hiện có của lượt A. Kết quả nằm trong khối báo của `scan/result`; không sinh thẻ, không chặn.
- **LD-FR74** Với mỗi cột chữ, lượt A đếm số ô sẽ đổi nếu áp làm sạch chữ (LD-D62), tách theo loại: khoảng trắng liên tiếp, khoảng trắng đặc biệt, ký tự điều khiển. Cột có số đếm lớn hơn 0 hiện thành một phát hiện bấm được để tạo quy tắc.
- **LD-FR118** Với mỗi bảng, lượt A đếm số ô có khoảng trắng đầu/cuối, tức số ô lượt C sẽ cắt (LD-D89), và hiện số đó trong khối báo của bước 3.
- **LD-FR75** Các số đo mới không làm đổi bất kỳ số đo nào đã có của lượt A (hồ sơ, khoá, quan hệ, phát hiện, mẫu).

### Chuẩn hoá khoá (bước 4b)

- **LD-FR76** Với mỗi quan hệ có số dòng "sẽ khớp" lớn hơn 0 (LD-FR73), máy đề xuất một quy tắc chuẩn hoá khoá ở trạng thái "Đề xuất", điền sẵn các phép làm tăng tỷ lệ khớp. Người dùng cũng tạo được quy tắc cho một cột khoá bất kỳ.
- **LD-FR77** Một quy tắc chuẩn hoá khoá gắn với **tên cột khoá** và áp cho mọi bảng có cột đó tham gia quan hệ (cả phía "một" và phía "nhiều"). Không có cách áp cho chỉ một phía.
- **LD-FR78** Xem trước của quy tắc (tính trên toàn bộ file từ số đo lượt A) cho biết: tỷ lệ khớp trước và sau; số giá trị khác nhau ở phía "một" trước và sau; tối đa 3 ví dụ biến đổi.
- **LD-FR79** Nếu sau chuẩn hoá, phía "một" có giá trị khoá **bị lặp** (hai mã khác nhau trở thành giống nhau), xem trước nêu số giá trị và số dòng bị lặp kèm tối đa 3 ví dụ, và quy tắc vẫn duyệt được (LD-D67). Khi duyệt, mỗi bảng phía "một" có dòng lặp mới nhận một mục **quyết định dòng lặp** như bước 3, tách "giống hệt" và "khác nội dung" trên khoá đã chuẩn hoá, với đúng ba lựa chọn của LD-D04. Lượt B bị từ chối (`LD_DUPLICATE_PENDING`) khi mục đó chưa có quyết định. Bỏ hoặc sửa quy tắc khoá thì mục quyết định này bị bỏ hoặc tính lại.
- **LD-FR80** Lượt B (bước 5) không bắt đầu khi còn quy tắc chuẩn hoá khoá ở trạng thái "Đề xuất". Lượt B áp quy tắc khoá đã duyệt trước khi đếm thẻ, và trả thêm tỷ lệ khớp **đo lại sau chuẩn hoá** cho từng quan hệ.
- **LD-FR81** Sửa, xoá hoặc thêm quy tắc chuẩn hoá khoá sau khi lượt B đã chạy làm thẻ, quyết định thẻ và kết quả lượt C của lần quét đó thành lỗi thời; người dùng phải chạy lại lượt B.

### Chuẩn hoá số

- **LD-FR119** Bước 6 có cài đặt **kiểu viết số của bộ file** (LD-D64) với hai lựa chọn `1.234,5` và `1,234.5`. Máy điền sẵn khi mọi cột có kiểu dấu phân cách đã chứng minh cùng một kiểu; khi không cột nào được chứng minh mà mọi file CSV ngăn cột bằng `;` thì điền sẵn `1.234,5`; các trường hợp khác để trống. Màn hình nêu bằng chứng đã dùng (số cột theo từng kiểu, dấu ngăn cột của file). Đổi cài đặt thì mọi quy tắc chuẩn hoá số đang dùng mặc định được tính lại xem trước và trở về "Đề xuất"; quy tắc đã chọn riêng cho cột thì không đổi.
- **LD-FR82** Từ một phát hiện `DQ_NUMBER_AS_TEXT`, hoặc chọn một cột chữ/hỗn hợp, máy đề xuất quy tắc chuẩn hoá số. Dấu phân cách lấy theo thứ tự: lựa chọn riêng của cột → kiểu đã chứng minh của chính cột đó → cài đặt của bộ file. Không có cái nào thì quy tắc thiếu tham số và không duyệt được (`LD_RULE_INCOMPLETE`). Cột có kiểu đã chứng minh **khác** cài đặt của bộ file thì xem trước nêu rõ điều đó.
- **LD-FR83** Ô đọc được thành số theo dấu phân cách đã chọn thì ghi lại dạng `1234.5` (dấu âm giữ nguyên, bỏ số 0 thừa sau dấu thập phân không được làm đổi giá trị). Ô không đọc được (gồm ô phần trăm, LD-D63) giữ nguyên và được đếm là chưa xử lý.
- **LD-FR120** Trước khi đọc số, quy tắc bỏ **một** ký hiệu tiền tệ hoặc đơn vị ở đầu hoặc cuối ô (LD-D63): ký hiệu tiền (`đ`, `₫`, `$`, `€`, `£`, `¥`) đứng sát hoặc cách số một dấu cách; chuỗi chữ cái, có thể có chữ số theo sau, ở **cuối** ô đứng sát hoặc cách số (`1000đ`, `5 kg`, `1.000 VND`, `10 m2`); chuỗi chữ cái ở **đầu** ô chỉ khi cách số bằng dấu cách (`USD 1,234`). Ô dạng `KH001` hay `USD20` (chữ dính liền trước số) và ô có `%` không thuộc phép này và giữ nguyên. Xem trước và kết quả lượt C liệt kê từng ký hiệu đã bỏ kèm số ô; cột có từ hai ký hiệu trở lên có thêm một dòng cảnh báo "cột lẫn nhiều đơn vị, tổng có thể không có nghĩa". Cảnh báo không chặn duyệt.
- **LD-FR123** Khi xem trước của quy tắc chuẩn hoá số có ít nhất một ký hiệu bị bỏ, máy đề nghị tuỳ chọn **"Thêm cột đơn vị"**: đánh dấu sẵn khi cột có từ hai ký hiệu trở lên, để trống khi chỉ có một. Bật tuỳ chọn thì file sạch có thêm cột `<cột>_don_vi` ngay sau cột gốc, chứa ký hiệu đã tách của từng ô đúng như trong nguồn; ô không có ký hiệu hoặc chưa xử lý thì cột đơn vị trống. Tên cột mới trùng một cột đã có thì quy tắc không duyệt được cho tới khi tắt tuỳ chọn. Cột đơn vị là cột do quy tắc tạo ra (013, LD-FR44) nên luôn có trong file sạch và trong mô hình bước 9 với kiểu chữ. Sau quy tắc, cột có kiểu `number` trong `schema.json` khi không còn ô chưa xử lý; còn ô chưa xử lý thì cột giữ kiểu `text` và màn kết quả nói rõ lý do.
- **LD-FR84** Tổng kiểm soát (`controlTotals`) của lượt C tính trên giá trị số **sau** chuẩn hoá.

### Làm sạch chữ

- **LD-FR85** Quy tắc làm sạch chữ áp cho một cột chữ không phải khoá, đúng các phép của LD-D62. Ô sau làm sạch thành rỗng thì được coi là ô trống (và theo LD-D32 nếu cột được bài toán dùng).
- **LD-FR86** Xem trước cho biết số ô đổi theo từng loại (LD-FR74) và tối đa 3 ví dụ, trong đó khoảng trắng được hiện bằng ký hiệu nhìn thấy được.

### Áp cho nhiều bảng có cột trùng tên

- **LD-FR87** Khi tạo hoặc duyệt một quy tắc chuẩn hoá ngày, thống nhất cách viết, chuẩn hoá số hoặc làm sạch chữ, nếu có bảng khác có cột trùng tên (so theo cách chuẩn hoá tên cột của thư viện quy tắc), máy hỏi "áp cho cả N bảng có cột trùng tên?" và liệt kê các bảng đó.
- **LD-FR121** Màn hỏi áp nhiều bảng hiện cho từng bảng có cột trùng tên: số dòng sẽ đổi, tối đa 3 ví dụ trước/sau lấy từ chính bảng đó, và đề xuất tham số của máy cho bảng đó. Với mỗi bảng người dùng chọn một trong ba: **dùng đề xuất**, **Khác** (sửa tham số của riêng bảng đó; xem trước tính lại), hoặc **giữ nguyên bảng này** (không tạo quy tắc). Mọi đề xuất ở màn này do máy tính tại chỗ.
- **LD-FR122** Khi người dùng gọi gộp nhóm bằng AI (013, LD-FR37) trên một cột mà bảng khác cũng có cột trùng tên, máy hỏi "gộp chung cho cả N bảng?" và liệt kê các bảng; bảng không dùng được (cột không phải kiểu chữ) được liệt kê kèm lý do; người dùng bỏ chọn được bảng nào muốn làm riêng. Máy gộp giá trị của cột đó ở các bảng đã chọn thành **một danh sách**: mỗi giá trị khác nhau một dòng, số dòng là tổng qua các bảng. Màn công bố hiện đúng gói sẽ gửi; gói có **đúng dạng của 013** (tên cột, giá trị, số dòng), không có tên bảng, tên file hay cột khác; danh sách gộp quá 200 giá trị thì bị từ chối và AI không bị gọi. Sau **một lần bấm**, máy gửi **một gói**. Người dùng duyệt **một bảng tra**; khi duyệt, mỗi bảng đã chọn nhận một quy tắc bảng tra cùng mã nhóm, dùng chung bảng tra đó, với xem trước riêng (số dòng được gán nhóm, số dòng chưa gán). Sửa bảng tra thì đổi cho mọi bảng trong nhóm; muốn một bảng khác đi thì tách bảng đó khỏi nhóm. Không chọn bảng nào khác thì hành vi đúng như 013.
- **LD-FR124** Trước khi dựng gói gộp nhóm (một bảng hay nhiều bảng), máy gộp tại chỗ các giá trị có cùng dạng chuẩn hoá cách viết (cùng phép mà quy tắc thống nhất cách viết của 013 dùng để tìm biến thể: bỏ dấu tiếng Việt, không phân biệt hoa/thường, gộp khoảng trắng). Mỗi nhóm biến thể góp vào gói **một** dòng: giá trị đại diện là cách viết có nhiều dòng nhất (bằng nhau thì theo thứ tự chữ), số dòng là tổng của nhóm. Màn công bố hiện đúng gói sẽ gửi và nêu số giá trị đã gộp tại chỗ, không gửi. Giới hạn 200 áp cho số dòng của gói sau khi gộp. Sau phản hồi của AI, mỗi biến thể nhận nhóm của giá trị đại diện; bảng duyệt vẫn hiện **mọi** giá trị gốc, mỗi dòng ghi nguồn (AI · máy gộp tại chỗ · người dùng sửa), và người dùng sửa được từng dòng, kể cả tách một biến thể sang nhóm khác. Máy không bỏ tiền tố (`TP.`, `tỉnh`) và không so khớp mờ.
- **LD-FR88** Chọn áp nhiều bảng: máy tạo một quy tắc cho mỗi bảng được chọn (LD-D65); mỗi quy tắc có xem trước số dòng đổi riêng. Với thống nhất cách viết, bảng thay thế của mỗi bảng chỉ giữ các giá trị có trong cột của bảng đó. Bảng mà quy tắc không áp được (khác kiểu cột, thiếu bằng chứng dấu phân cách) được liệt kê kèm lý do và không có quy tắc.
- **LD-FR89** Người dùng duyệt cả nhóm bằng một lần bấm sau khi đã thấy xem trước của từng bảng, hoặc duyệt từng quy tắc. Quy tắc nào trong nhóm còn thiếu tham số thì không được duyệt theo nhóm.

### File dòng chưa xử lý

- **LD-FR90** Ở chế độ ghi của lượt C, có tuỳ chọn "Ghi file dòng chưa xử lý", **tắt mặc định**. Khi bật, với mỗi bảng có ít nhất một ô chưa xử lý, máy ghi `chua_xu_ly_<bảng>.csv` vào thư mục đích (cùng cách ghi an toàn qua thư mục con tạm của 013). Mỗi dòng của file ứng với một ô chưa xử lý và gồm đúng (LD-D68): số dòng trong file gốc, các cột khoá của bảng, tên quy tắc, tên cột, giá trị gốc của ô. Một dòng gốc có nhiều ô chưa xử lý thì có nhiều dòng trong file. Cùng định dạng CSV với file sạch.
- **LD-FR91** Các file dòng chưa xử lý được liệt kê trong `doi_chieu.json` kèm hash và số dòng, nhưng **không** thuộc danh sách file sạch: bước 9 không nạp chúng vào mô hình và việc kiểm thư mục của bước 9 không coi chúng là file lạ.
- **LD-FR92** Không có lệnh nào gửi nội dung của file dòng chưa xử lý cho AI hay hiện giá trị ô của nó trong phản hồi HTTP; màn kết quả chỉ hiện tên file, số dòng và dạng ô như hiện nay.
- **LD-FR125** Ở chế độ ghi của lượt C, mỗi bảng tra gộp nhóm đã duyệt đang được ít nhất một quy tắc dùng được ghi thành `bang_tra_<cột>.csv` trong thư mục đích (bảng tra dùng chung cho nhiều bảng: một file; hai bảng tra khác nhau cho cùng tên cột: file thứ hai thêm tên bảng). Mỗi dòng là một giá trị gốc: giá trị gốc, nhóm (trống nếu chưa gán), tổng số dòng theo lượt A qua các bảng dùng bảng tra, nguồn. Cùng định dạng CSV và cùng cách ghi an toàn với file sạch. File được liệt kê trong `doi_chieu.json` kèm hash và số dòng, **không** thuộc danh sách file sạch: bước 9 kiểm hash nhưng không nạp vào mô hình. Không lệnh nào gửi nội dung file cho AI; phản hồi HTTP của lượt C chỉ nêu tên file và số dòng.

## 5. Quy tắc bất biến

- **LD-R20** Đợt này không thêm đường AI nào. Ba loại quy tắc mới, cài đặt kiểu viết số và đề xuất ở màn áp nhiều bảng được tính tại máy. Đường gộp nhóm của 013 giữ nguyên dạng gói, giới hạn 200 giá trị và điều kiện "sau một lần bấm có công bố"; nội dung gói đổi ở hai chỗ: có thể là giá trị của **một tên cột gộp từ các bảng người dùng đã chọn** (LD-FR122), và chỉ gồm **một giá trị đại diện cho mỗi nhóm biến thể cách viết** mà máy đã gộp tại chỗ (LD-FR124), tức gửi ít giá trị hơn 013.
- **LD-R21** File nguồn vẫn chỉ đọc. Ghi mới của đợt này chỉ gồm file dòng chưa xử lý (khi người dùng bật tuỳ chọn) và file bảng tra gộp nhóm (LD-FR125), cả hai chỉ trong thư mục đích đã chọn.
- **LD-R22** Danh mục quy tắc vẫn đóng (6 loại). Một quy tắc chỉ đổi ô theo đúng tham số đã duyệt; ô không xử lý được giữ nguyên và được đếm. **Ngoại lệ duy nhất** là phép cắt khoảng trắng đầu/cuối của LD-D89: lượt C làm cho mọi ô mà không cần duyệt, và luôn báo số ô đã cắt.
- **LD-R23** Không quy tắc nào được duyệt ngầm: áp nhiều bảng và đề xuất chuẩn hoá khoá vẫn cần người dùng bấm duyệt sau khi đã thấy xem trước.

## 6. Tiêu chí nghiệm thu

| Mã | Tiêu chí |
| --- | --- |
| LD-AC50 | Bộ kiểm có `ban_hang.Ma_khach` chứa `KH001 `, `kh001`, `KH001` và `khach_hang.Ma_khach` chứa `KH001`: lượt A báo số dòng "sẽ khớp" đúng bằng số bộ kiểm tự tính (`KH001 ` đã được tính là khớp, `kh001` là "sẽ khớp"); số ô sẽ cắt đầu/cuối của từng bảng bằng số bộ kiểm tự tính; mọi số đo cũ của lượt A giống hệt trước đợt này. |
| LD-AC71 | Không tạo quy tắc nào: file sạch của bộ kiểm trên ghi `KH001` cho mọi ô `KH001 `; không ô nào trong file sạch còn khoảng trắng đầu/cuối; `doi_chieu.json` ghi số ô đã cắt của từng bảng bằng số bộ kiểm tự tính; file nguồn còn nguyên từng byte. Bộ dữ liệu không có ô nào dư khoảng trắng đầu/cuối và chỉ dùng quy tắc của 013 cho file sạch giống hệt từng byte trước đợt này. |
| LD-AC51 | Khi duyệt quy tắc chữ hoa, tỷ lệ khớp và số dòng có mã không khớp sau chuẩn hoá phải bằng kết quả tính độc lập trên cùng tập dòng. Mã trống vẫn được đếm riêng và số ô trống không đổi. File sạch của **cả hai bảng** có khoá đã chuẩn hoá. Bật bỏ số 0 đầu thì `00123` → `123`, `KH0012` giữ nguyên. |
| LD-AC59 | Bộ kiểm có `khach_hang.Ma_khach` chứa cả `KH001` và `kh001` (hai khách khác nhau): duyệt quy tắc chữ hoa được; xem trước nêu đúng 1 giá trị lặp; `khach_hang` có mục quyết định dòng lặp với đúng ba lựa chọn; lượt B trả `LD_DUPLICATE_PENDING` tới khi quyết; chọn "Giữ tất cả" thì số dòng không đổi. File dòng chưa xử lý có đúng 5 cột theo LD-D68 (cột khoá tính là một hoặc nhiều cột theo bảng), không có cột nào khác của dòng gốc. |
| LD-AC52 | Lượt B bị từ chối khi còn quy tắc khoá ở "Đề xuất". Sửa quy tắc khoá sau lượt B làm thẻ và kết quả lượt C thành lỗi thời. |
| LD-AC53 | Cột số dạng `1.234,5` (kiểu dấu phân cách đã chứng minh): quy tắc điền sẵn dấu phân cách, duyệt được; file sạch ghi `1234.5`; `controlTotals` bằng tổng bộ kiểm tự tính. Cột có kiểu dấu phân cách `conflict` khi chưa có cài đặt của bộ file: không duyệt được khi chưa chọn. |
| LD-AC72 | Cài đặt kiểu viết số: bộ kiểm có mọi cột đã chứng minh cùng kiểu thì được điền sẵn đúng kiểu đó; bộ kiểm có hai cột đã chứng minh khác kiểu thì để trống. Chọn cài đặt xong, cột `conflict` duyệt được và đọc theo cài đặt; đổi cài đặt thì quy tắc đang dùng mặc định trở về "Đề xuất" với xem trước tính lại, quy tắc đã chọn riêng không đổi. Không lệnh nào của cài đặt gọi bộ trả lời AI. |
| LD-AC73 | Cột kiểu `1.234,5` có `1.000 đ`, `$2.500,5`, `5 kg`, `USD 20`, `10 m2`, `12%`, `KH001`, `USD20`: năm ô đầu thành `1000`, `2500.5`, `5`, `20`, `10`; ba ô sau giữ nguyên và đếm chưa xử lý; tuỳ chọn "Thêm cột đơn vị" được đánh dấu sẵn, và khi bật thì cột `<cột>_don_vi` của năm ô đầu là `đ`, `$`, `kg`, `USD`, `m2`, của ba ô sau là trống; tắt thì file sạch không có cột đó; xem trước liệt kê đúng các ký hiệu đã bỏ kèm số ô và có cảnh báo lẫn đơn vị; cột giữ kiểu `text` vì còn ô chưa xử lý. Cột chỉ có `1.000 đ` và số thường: không còn ô chưa xử lý, cột có kiểu `number`, `controlTotals` bằng tổng bộ kiểm tự tính. |
| LD-AC54 | Cột chữ có khoảng trắng liên tiếp, khoảng trắng không ngắt dòng và ký tự điều khiển: số ô đổi theo từng loại bằng số bộ kiểm tự tính; file sạch không còn các ký tự đó; hoa/thường và dấu tiếng Việt không đổi. Làm sạch chữ chạy trước thống nhất cách viết. |
| LD-AC55 | `Vung` có ở ba bảng: duyệt quy tắc thống nhất cách viết với "áp cho cả 3 bảng" tạo ba quy tắc cùng mã nhóm, mỗi quy tắc có xem trước và bảng thay thế chỉ chứa giá trị có trong bảng đó. Một bảng có `Vung` kiểu số được liệt kê kèm lý do, không có quy tắc. Xoá một quy tắc: máy hỏi chỉ bảng này hay cả nhóm. Màn hỏi trả cho từng bảng tối đa 3 ví dụ lấy từ chính bảng đó; chọn "Khác" cho một bảng chỉ đổi quy tắc của bảng đó; chọn "giữ nguyên" cho một bảng thì bảng đó không có quy tắc và file sạch của nó không đổi ở cột này. |
| LD-AC74 | Gộp nhóm bằng AI cho `Vung` với hai bảng được chọn: bộ trả lời AI giả nhận **đúng một lần gọi**; gói chỉ gồm tên cột, giá trị và số dòng, đúng dạng gói của 013, không có tên bảng; số dòng của mỗi giá trị bằng tổng qua hai bảng do bộ kiểm tự tính. Sau khi duyệt, hai quy tắc sinh ra cùng mã nhóm và cùng bảng tra; cùng một giá trị gốc có cùng nhóm trong file sạch của cả hai bảng; xem trước từng bảng bằng số bộ kiểm tự tính. Bỏ chọn một bảng: gói không có giá trị chỉ thuộc bảng đó. Danh sách gộp hơn 200 giá trị: bị từ chối, AI không bị gọi. Không chọn bảng khác và cột không có biến thể cách viết: gói giống hệt gói của 013. |
| LD-AC75 | Cột có `Hà Nội`, `ha noi`, `Ha Noi`, `HN`: gói gửi có đúng 2 dòng, `Hà Nội` với số dòng bằng tổng ba biến thể và `HN`; màn công bố nêu 2 giá trị đã gộp tại chỗ; AI giả không nhận được `ha noi` hay `Ha Noi`. Sau phản hồi, bảng duyệt có đủ 4 giá trị, ba biến thể cùng nhóm, hai dòng ghi nguồn "máy gộp tại chỗ"; chuyển `ha noi` sang nhóm khác chỉ đổi dòng đó và nguồn thành "người dùng sửa". Cột có 230 giá trị gốc nhưng 180 nhóm biến thể: được gửi; 201 nhóm biến thể: bị từ chối, AI không bị gọi. |
| LD-AC76 | Lượt C ở chế độ ghi với một bảng tra dùng chung cho hai bảng: thư mục đích có đúng một `bang_tra_Vung.csv`; số dòng bằng số giá trị gốc; cột nhóm, số dòng và nguồn bằng số bộ kiểm tự tính; file có trong `doi_chieu.json` kèm hash; bước 9 (MCP giả) không dựng bảng nào từ file đó và không báo `LD_PBI_CLEAN_INVALID`; sửa một byte của file → `LD_PBI_CLEAN_INVALID`. Chế độ chỉ kiểm: không có file. Không có quy tắc gộp nhóm nào: không có file. Phản hồi HTTP không chứa giá trị ô của file. |
| LD-AC56 | Lượt C ghi với tuỳ chọn file dòng chưa xử lý: mỗi bảng có ô chưa xử lý có đúng một file, số dòng bằng số bộ kiểm tự tính; file có trong `doi_chieu.json`; bước 9 (MCP giả) dựng mô hình không có bảng nào từ file đó và không báo `LD_PBI_CLEAN_INVALID`. Tắt tuỳ chọn: không có file đó. |
| LD-AC57 | Ngoài lệnh gộp nhóm của 013 (LD-AC74), không có lệnh nào của đợt này gọi bộ trả lời AI. File nguồn còn nguyên từng byte sau bước 1–8. |
| LD-AC58 | `py -B tools/flow_check.py --through 10` không FAIL; `NOT RUN` chỉ gồm điểm Excel thật. Trên Excel thật: ghi `Blocked` cho tới khi chủ dự án chạy tay; không ghi là đạt. |

## 7. Thực thể dữ liệu

- **Quy tắc** (mở rộng 013): thêm `kind` `key_normalise`, `number_normalise`, `text_clean`; thêm `groupId` (rỗng khi không áp nhiều bảng). Quy tắc khoá gắn với tên cột khoá thay vì một bảng.
- **Số đo khớp sau chuẩn hoá**: với mỗi quan hệ, số dòng sẽ khớp theo phép mặc định và khi bật bỏ số 0 đầu.
- **Số đo làm sạch chữ**: với mỗi cột chữ, số ô đổi theo từng loại.
- **Số ô cắt đầu/cuối**: với mỗi bảng, số ô lượt C sẽ cắt (đo ở lượt A) và đã cắt (ghi trong `doi_chieu.json`).
- **Kiểu viết số của bộ file**: dấu hàng nghìn và dấu thập phân, nguồn (bằng chứng hay người dùng chọn); gắn với lần quét, không gửi AI.
- **Ký hiệu đã bỏ**: với mỗi quy tắc chuẩn hoá số, danh sách ký hiệu tiền tệ/đơn vị đã bỏ kèm số ô.
- **Bảng tra gộp nhóm** (mở rộng 013): mỗi giá trị gốc có nhóm, trạng thái và **nguồn** (AI, máy gộp tại chỗ, người dùng sửa); một bảng tra có thể được nhiều quy tắc cùng mã nhóm dùng chung.
- **File bảng tra**: một file mỗi bảng tra đang dùng, liệt kê trong `doi_chieu.json`, không thuộc danh sách file sạch.
- **File dòng chưa xử lý**: một file mỗi bảng, liệt kê trong `doi_chieu.json`, không thuộc danh sách file sạch.

## 8. Ngoài phạm vi

- Chạy lại bộ quy tắc cho đợt raw mới, phiên bản bộ quy tắc, xuất/nhập bộ quy tắc, hỏi về cột lạ/thiếu/đổi kiểu, `so_sanh_dot.json` (đợt 018).
- Partition theo đợt trong Power BI (để sau 018, theo quyết định ngày 2026-12-17).
- Nâng trần ghi vào Excel (đợt 016).
- Tạo quan hệ giữa hai cột khác tên; tra theo khoảng; chuyển phần trăm thành số; quy đổi giữa các đơn vị hay loại tiền (`kg` ↔ `g`, `$` ↔ `đ`).
- Đề xuất lại từ thư viện cho các loại quy tắc ngoài thống nhất cách viết.
- Danh mục chuẩn (master list) để ép tên nhóm, so khớp mờ, bỏ tiền tố hành chính, độ tự tin / lý do / phương án phụ của AI; chỉ hỏi AI giá trị mới ở đợt sau (đợt 018 hoặc spec riêng).

## 9. Trạng thái các điểm cần chủ dự án quyết

**Đã chốt ngày 2026-12-17:**

- **LD-D67 (LD-FR79):** khoá phía "một" bị lặp sau chuẩn hoá: cho duyệt, các dòng lặp mới đi vào quyết định dòng lặp như bước 3.
- **LD-D68 (LD-FR90):** file dòng chưa xử lý chỉ gồm số dòng gốc, cột khoá, tên quy tắc, tên cột, giá trị gốc của ô.

**Đã chốt ngày 2026-12-20:**

- **LD-D61:** giữ như đề xuất.
- **LD-D62:** gộp hoa/thường là việc của thống nhất cách viết ở bước 6; làm sạch chữ không đụng.
- **LD-D63:** bỏ ký hiệu tiền tệ và đơn vị rồi chuyển thành số, kể cả khi cột lẫn nhiều ký hiệu; phần trăm giữ nguyên.
- **LD-D64:** thêm cài đặt kiểu viết số của bộ file, điền sẵn từ bằng chứng, từng cột đổi riêng được.
- **LD-D65:** màn áp nhiều bảng hiện 3 ví dụ mỗi bảng, có "Khác" và "giữ nguyên bảng này"; gộp nhóm AI cho cột trùng tên dùng **một bảng tra chung, một gói, một lần bấm** (LD-FR122).
- **LD-D90:** gộp nhóm AI: máy gộp biến thể cách viết tại chỗ trước, chỉ gửi AI một giá trị đại diện cho mỗi nhóm.
- **LD-D91:** bảng tra gộp nhóm được ghi thành file CSV trong thư mục file sạch.
- **LD-D89:** file sạch không được còn khoảng trắng đầu/cuối mà lượt A đã bỏ qua khi đo; phạm vi là **mọi ô**.
- **LD-D66:** thứ tự áp đã chốt.
- **LD-FR120:** chữ dính liền trước số (`KH001`, `USD20`) không coi là đơn vị; đơn vị có chữ số theo sau (`10 m2`) được nhận.
- **LD-FR123:** máy đề nghị thêm cột đơn vị để giữ ký hiệu đã tách.

**Người viết đã chọn, chờ chủ dự án xác nhận (đổi được trước khi 017D bắt đầu):**

- **LD-FR123, mặc định của "Thêm cột đơn vị":** đánh dấu sẵn khi cột lẫn từ hai ký hiệu, để trống khi chỉ có một; tên cột `<cột>_don_vi`. Chủ dự án mới nêu "đề nghị thêm cột để tách đơn vị" (2026-12-20), chưa nêu mặc định.
- **LD-FR125, chi tiết file bảng tra:** tên `bang_tra_<cột>.csv`; bốn cột (giá trị gốc, nhóm, số dòng, nguồn); **luôn ghi** ở chế độ ghi khi có bảng tra đang dùng, không có tuỳ chọn tắt; không nạp vào mô hình Power BI.
- **LD-FR124, phạm vi gộp tại chỗ:** chỉ gộp biến thể khác dấu, hoa/thường, khoảng trắng (phép sẵn có của 013). Bỏ tiền tố (`TP.`, `tỉnh`), so khớp mờ, danh mục chuẩn, độ tự tin và lý do của AI **không** thuộc 017.


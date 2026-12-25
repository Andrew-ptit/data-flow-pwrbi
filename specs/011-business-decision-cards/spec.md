# Đặc tả 011 · Thẻ quyết định nghiệp vụ

**Cập nhật** 2026-12-06 · **Trạng thái** Đã chốt nghiệp vụ; đã có plan và bàn giao; chờ 010 hoàn tất · **Nền** [007](../007-understand-data-redesign/spec.md), [009A](../009-tier1-date-number-accuracy/spec.md), [010](../010-plan-gate-decisions/spec.md) · **Phụ thuộc** 010 hoàn tất (sổ quyết định, khóa trước khi lập kế hoạch, phạm vi bắt buộc)

## 1. Năm vấn đề

Tình huống: người dùng hỏi "doanh thu theo nhân viên bán hàng năm 2024" trên một bảng bán hàng. Số đo dưới đây lấy từ bộ FMCG công khai Meridian (310.000 giao dịch; để ngoài repo, không dùng làm fixture).

| # | Hiện tại | Hậu quả |
| --- | --- | --- |
| V1 | AI trả về hai kế hoạch A/B cho cả bài toán; mỗi kế hoạch tự gói các lựa chọn nghiệp vụ, giả định là câu chữ tự do | Người dùng không chọn riêng từng lựa chọn được |
| V2 | Câu hỏi cũ kiểu "Giữ trống / Bỏ dòng / Coi là 0" không có số dòng, số tiền hay hệ quả; câu trả lời gửi cho AI dưới dạng chữ | Quyết định quan trọng đi qua một kênh không kiểm được |
| V3 | Máy chỉ báo "có số âm, chỉ để biết"; không báo giá trị 0 đáng ngờ; không công bố quan hệ giữa các cột số mà nó đã dò được | 4.634 dòng âm (−142,4 triệu ₦), 1.621 dòng đơn giá 0, và việc đơn giá đã trừ chiết khấu đều do AI tự đoán từ 20 dòng mẫu |
| V4 | Đối soát hiện có tính tổng nguồn theo chính bộ lọc mà kế hoạch khai | Kế hoạch lọc sai so với ý người dùng vẫn qua đối soát |
| V5 | Phần chuyển sang Power BI chỉ có quan hệ và sửa kiểu; công thức chỉ số là nguyên văn đề bài | Người dựng dashboard không biết con số được tính theo cách nào |

## 2. Quyết định nghiệp vụ (người dùng chốt 2026-12-06)

| ID | Quyết định |
| --- | --- |
| BD-D01 | Đợt này làm **năm loại thẻ**: thiếu mã, số âm, giá trị 0 đáng ngờ, xác nhận cách hiểu cột, và ô trống ở cột số (người dùng bổ sung 2026-12-06). Ba loại còn lại (mã không có trong danh mục, cấp tính, mã trùng khác thông tin) nằm trong danh mục nhưng hoãn vì chưa có dữ liệu để thử (mục 8). |
| BD-D02 | Phương án gán nhãn cho dòng thiếu mã dùng tên **`N/A`**: một dòng `N/A` trong danh sách nhân viên, khách hàng hoặc sản phẩm. |
| BD-D03 | **Bắt buộc quyết.** Không ô nào được chọn sẵn. Còn thẻ thuộc phạm vi bài toán chưa quyết thì nút lập kế hoạch khóa và nêu số thẻ còn lại. |
| BD-D04 | Kế hoạch không làm đúng một quyết định thì **bị chặn**, không có đường xác nhận rủi ro để vượt qua. |
| BD-D05 | Máy tự tạo thẻ từ số đo tại máy. AI được **gợi ý thêm** thẻ thuộc năm loại trên khi phân tích đề bài (chỉ nhìn cấu trúc); thẻ gợi ý chỉ hiện nếu máy đo được bằng chứng thật, ngược lại bị bỏ. AI không thêm được loại thẻ hay phương án mới. |
| BD-D06 | Thẻ thiếu mã thay cho khung "Bỏ / Giữ lại" của 010 (PG-D05), thêm phương án `N/A` và số tiền bị ảnh hưởng. |
| BD-D07 | Bỏ khỏi bước Đề bài bốn loại câu hỏi cũ: cảnh báo, ô trống, giả định, ảnh chụp theo ngày. Giữ loại "vai trò bảng" vì là câu hỏi cấu trúc. |
| BD-D08 | Mỗi giả định do AI nêu trong kế hoạch phải được người dùng **chấp nhận hoặc từ chối từng cái** trước khi chốt nhánh. Còn giả định chưa xem, hoặc có giả định bị từ chối, thì không chốt được; người dùng lập lại kế hoạch. Máy không tự ghép giả định dạng chữ với thẻ. |
| BD-D09 | Các quyết định đã chốt được **lưu vào workbook** trong bản ghi quyết định (người dùng chốt 2026-12-06) và có trong phần chuyển sang Power BI, cùng công thức chỉ số có cấu trúc. Mở lại workbook vẫn xem được kế hoạch đã chốt được tính theo quyết định nào. Bản ghi cũ vẫn đọc được. |
| BD-D10 | Thẻ số âm giữ đủ ba phương án, kể cả **Tách thành hai chỉ số** (người dùng chốt 2026-12-06). |

## 3. Năm loại thẻ

Mỗi thẻ gồm: câu hỏi, bằng chứng đo tại máy trên toàn bộ dòng đã đo (số dòng, và tổng của tối đa ba cột số mà bài toán dùng trên các dòng đó), các phương án kèm hệ quả tính bằng số, và lựa chọn cuối **Khác** (ghi chú; xử lý như phương án giữ nguyên dữ liệu).

| Loại | Khi nào hiện | Phương án | Dòng được tính sau quyết định |
| --- | --- | --- | --- |
| T1 · Thiếu mã | Cột bài toán dùng là cột mã hoặc là đầu của một phép nối, và có ô trống | **Bỏ khỏi phép tính** · **Gán vào `N/A`** · **Giữ nguyên ô trống** | Bỏ: trừ các dòng thiếu mã. Hai phương án còn lại: mọi dòng |
| T2 · Số âm | Cột số bài toán dùng có giá trị âm, số dòng âm ít hơn một nửa. Một thẻ cho mỗi bảng, gộp mọi cột số có dòng âm | **Tính vào** (số thuần) · **Loại ra** (số gộp) · **Tách thành hai chỉ số** (gộp và phần âm) | Tính vào: mọi dòng. Loại ra: trừ dòng âm. Tách: hai tập dòng |
| T3 · Giá trị 0 đáng ngờ | Cột số bài toán dùng có ô bằng 0, số ô bằng 0 lớn hơn 0 và không quá 5% ô có giá trị | **Là giao dịch thật, giữ** · **Là lỗi nhập, loại khỏi phép tính** | Giữ: mọi dòng. Loại: trừ dòng có giá trị 0 |
| T4 · Xác nhận cách hiểu cột | Máy chứng minh được một quan hệ tích giữa các cột số của bảng (kết quả = a × b) trên toàn bộ dòng đo được, bảng có một cột tỷ lệ phần trăm không tham gia quan hệ, và bài toán dùng cột kết quả hoặc cột tỷ lệ | **Đúng, cột kết quả đã gồm tỷ lệ này, không áp lần nữa** · **Không đúng** | Không đổi tập dòng; ràng buộc tổng của cột kết quả |

| T5 · Ô trống ở cột số | Cột số bài toán dùng, không phải cột mã, có ô trống ở dòng không trống hoàn toàn | **Bỏ qua khi tính** (ô trống không tham gia tổng, trung bình, đếm) · **Coi là 0** · **Bỏ dòng** | Bỏ qua và Coi là 0: mọi dòng. Bỏ dòng: trừ dòng có ô trống. Số ô có giá trị của cột: Bỏ qua giữ nguyên, Coi là 0 bằng số dòng |

Ví dụ T4 trên Meridian: `Revenue = Quantity × Unit_Price` đúng trên 310.000/310.000 dòng; `Discount_%` khác 0 ở 185.902 dòng và không tham gia quan hệ, nên đơn giá đã trừ chiết khấu.

Thứ tự áp dụng khi một dòng thuộc nhiều thẻ (Meridian có 641 dòng như vậy): một dòng bị loại nếu **bất kỳ** thẻ nào loại nó. Bằng chứng trên mỗi thẻ ghi số dòng trùng với thẻ khác.

## 4. Yêu cầu chức năng

**Tạo thẻ**

- **BD-FR01** Sau khi có phạm vi bài toán, máy dựng danh sách thẻ từ số đo tại máy theo điều kiện của mục 3, chỉ cho bảng và cột thuộc phạm vi. Không gọi AI để dựng thẻ hay tính bằng chứng.
- **BD-FR02** Phản hồi của lần phân tích đề bài (lần gọi AI đã có, chỉ gửi cấu trúc) được mở rộng để AI nêu gợi ý thẻ dạng `{loại, bảng, cột}` thuộc năm loại. Gợi ý trỏ tới bảng/cột không tồn tại, loại lạ, hoặc không có bằng chứng đo được thì bị bỏ. Thẻ sinh từ gợi ý mang nhãn nguồn gốc và có cùng phương án như thẻ máy tạo.
- **BD-FR03** Máy công bố các quan hệ tích đã chứng minh giữa các cột số của mỗi bảng (kể cả khi không có dòng vi phạm), kèm số dòng đúng trên số dòng đo. Hiện nay chỉ dòng vi phạm được báo.
- **BD-FR04** Mỗi phương án của thẻ hiện hệ quả bằng số tính tại máy: số dòng được tính và tổng của các cột số bài toán dùng sau khi áp phương án đó.

**Khóa và sổ quyết định**

- **BD-FR05** Thẻ dùng chung sổ quyết định và khóa của 010: thẻ thuộc phạm vi chưa quyết thì lập kế hoạch bị từ chối với `AF_DECISION_REQUIRED`. Đổi quyết định thì kế hoạch hiện tại bị hủy. Quy tắc nhớ trong phiên theo PG-D08.
- **BD-FR06** Danh sách quyết định đã chốt được gửi cho AI lập kế hoạch ở dạng đóng (loại thẻ, bảng, cột, phương án), không kèm ghi chú và không kèm giá trị ô.

**Kiểm kế hoạch theo quyết định**

- **BD-FR07** Với mỗi nhánh kế hoạch, máy tự tính **số đối chứng theo quyết định** trên dữ liệu nguồn đầy đủ: tập dòng còn lại sau khi áp mọi quyết định của phạm vi, số dòng, tổng của cột số chính và, khi có thẻ T5, số ô có giá trị của cột đó. Phép tính này không dùng bộ lọc do kế hoạch khai và không chạy kế hoạch.
- **BD-FR07a** Giới hạn của đợt này: số đối chứng chỉ tính được khi kế hoạch khai một tổng kiểm soát trên một cột nguồn của bảng có thẻ. Hai phương án **Bỏ qua khi tính** và **Coi là 0** của T5 cho cùng một tổng nên không phân biệt được bằng tổng; thẻ ghi rõ điều này và kết luận của riêng mục đó là "không phân biệt được bằng tổng".
- **BD-FR08** So với kết quả của nhánh, có ba kết luận: **khớp**; **lệch** (chặn cứng, nhánh không chọn và không chốt được, theo BD-D04); **không đối chứng được** (kế hoạch không cho ra một tổng so sánh được) thì người dùng phải xác nhận rõ, theo đúng cách xác nhận thiếu tổng kiểm soát hiện có.
- **BD-FR09** Phương án `N/A`: kết quả theo cột mã phải có đúng một nhóm mang nhãn `N/A` với tổng bằng tổng các dòng thiếu mã còn lại sau các quyết định khác; không có thì là **lệch**.
- **BD-FR10** Phương án **Tách thành hai chỉ số** của T2: kết quả phải có hai cột số, tổng lần lượt bằng tổng phần không âm và tổng phần âm.

**Giả định và câu hỏi cũ**

- **BD-FR11** Thực hiện BD-D07 và BD-D08. Câu trả lời dạng chữ của các câu hỏi cũ không còn được gửi cho AI.

**Ghi nhận**

- **BD-FR12** Bản ghi quyết định lưu trong workbook có một phiên bản mới mang danh sách quyết định; bản ghi phiên bản 2.0 đã lưu trước đó vẫn được đọc và xác minh như cũ, không chuyển đổi ngầm. Bản ghi mới và phần chuyển sang Power BI mang danh sách quyết định (loại thẻ, bảng, cột, phương án, số dòng bị ảnh hưởng) và, cho mỗi chỉ số, công thức có cấu trúc: cột số chính, phép tổng hợp, các điều kiện lọc sinh từ quyết định, đơn vị nếu người dùng nhập. Không ghi ghi chú tự do, không ghi giá trị ô, không ghi tổng tiền theo từng thẻ (tổng kiểm soát của đối soát hiện có vẫn được ghi như trước).

## 5. Quy tắc bất biến

- **BD-R01** AI không tạo, sửa hay xóa quyết định; không chọn sẵn phương án; không thêm loại thẻ hay phương án.
- **BD-R02** Mọi số trên thẻ và mọi số đối chứng đều tính tại máy trên toàn bộ dòng đã đo. Bảng chỉ đo được phần đầu: thẻ ghi rõ số đo là trên phần đầu, và kết luận đối chứng là **không đối chứng được**.
- **BD-R03** Không có lần gọi Codex mới. Gói gửi khi phân tích đề bài vẫn chỉ gồm cấu trúc.
- **BD-R04** Không sửa danh mục 15 phép / 10 biểu thức và không sửa `pbip_assistant/powerquery/**`. Mọi phương án đều diễn đạt được bằng phép lọc dòng và thêm cột hiện có.
- **BD-R05** Thẻ không ghi vào workbook nguồn. Mọi quyết định chỉ tác động lên bản tính.
- **BD-R06** Không nới chốt chặn nào của 008, 009A, 010; duyệt và chốt vẫn gắn với đúng bản sửa.

## 6. Tiêu chí nghiệm thu

Fixture tổng hợp `F011`: bảng `sales` 200 dòng, kiểu dữ liệu sạch. `rep_id`: dòng 1–180 lặp `R01`…`R05`, dòng 181–200 trống. `qty` = 10, riêng dòng 177–184 = −2. `unit_price` = 100, riêng dòng 161–164 = 0. `discount_pct` = 0 ở dòng 1–100, = 10 ở dòng 101–200. `amount` = `qty` × `unit_price`. `bonus` = 5 ở dòng 1–190, trống ở dòng 191–200. Bảng `reps` 5 dòng. Kỳ vọng tính độc lập với code: tổng `amount` = 186.400; tổng `qty` = 1.904; tổng `bonus` = 950.

| ID | Tiêu chí |
| --- | --- |
| BD-AC01 | Đề bài "amount theo rep": hiện đúng năm thẻ. T1: 20 dòng, 15.200. T2: 8 dòng, −1.600, trong đó 4 dòng trùng với T1. T3 `amount`: 4 dòng (161–164), trùng 4 dòng với thẻ T3 `unit_price`. T3 `unit_price`: 4 dòng `unit_price` = 0, `amount` 0. T4: `amount = qty × unit_price` đúng 200/200, `discount_pct` khác 0 ở 100 dòng. Không ô nào chọn sẵn; nút lập kế hoạch khóa, ghi "Còn 5 thẻ chưa quyết". |
| BD-AC02 | Đề bài chỉ dùng `qty`: không có thẻ T1 và T4. Đề bài "bonus theo rep": có thẻ T5 với 10 ô trống, cả 10 trùng với T1; **Bỏ qua**: 200 dòng, tổng 950, 190 ô có giá trị; **Coi là 0**: 200 dòng, tổng 950, 200 ô có giá trị; **Bỏ dòng**: 190 dòng, tổng 950. |
| BD-AC03 | T1 = Bỏ, T2 = Tính vào, T3 = Giữ: số đối chứng 180 dòng, tổng 171.200. T1 = `N/A`, T2 = Tính vào: 200 dòng, tổng 186.400, nhóm `N/A` = 15.200. T1 = `N/A`, T2 = Loại ra: 192 dòng, tổng 188.000, nhóm `N/A` = 16.000. T1 = Bỏ, T2 = Loại ra: 176 dòng, tổng 172.000. T3 = Loại: tổng `amount` không đổi, số dòng giảm 4, tổng `qty` giảm 40. |
| BD-AC04 | Kế hoạch giả cho ra tổng khác số đối chứng (ví dụ bỏ dòng thiếu mã khi quyết định là `N/A`): kết luận **lệch**, nhánh không chốt được, không có ô xác nhận nào mở được nó. |
| BD-AC05 | T4 = Đúng; kế hoạch giả nhân thêm `(1 − discount_pct/100)`: tổng 177.760 ≠ 186.400, **lệch**. |
| BD-AC06 | T2 = Tách: kết quả có hai cột, tổng 188.000 và −1.600. Thiếu một cột: **lệch**. |
| BD-AC07 | AI gợi ý thẻ T2 cho cột không có số âm, thẻ loại lạ, thẻ cho cột không tồn tại: cả ba bị bỏ. AI gợi ý T3 cho `discount_pct` (100 ô bằng 0, vượt ngưỡng 5% nên máy không tự tạo): thẻ hiện với nhãn nguồn gốc là gợi ý của AI, bằng chứng 100 dòng do máy đo. |
| BD-AC08 | Kế hoạch có hai giả định: chưa xem đủ thì không chốt được; từ chối một cái thì không chốt được; chấp nhận cả hai thì chốt được. Lập lại kế hoạch thì trạng thái xem giả định bị xóa. |
| BD-AC09 | Bước Đề bài không còn bốn loại câu hỏi cũ; yêu cầu gửi Codex khi lập kế hoạch không chứa câu trả lời dạng chữ, ghi chú hay giá trị ô. |
| BD-AC10 | Chốt và lưu: bản ghi phiên bản mới có đủ các quyết định của phạm vi và công thức có cấu trúc; không có ghi chú hay giá trị ô. Lưu, đóng, mở lại workbook: đọc lại được đúng các quyết định đó. Một bản ghi 2.0 tạo trước 011 vẫn xác minh đạt. Phần chuyển sang Power BI có cùng danh sách. |
| BD-AC11 | Đổi một quyết định sau khi có kế hoạch: kế hoạch bị hủy. Đo lại, bằng chứng không đổi: không hỏi lại. Phiên mới: hỏi lại. |
| BD-AC12 | `py tools/run_checks.py fast` đạt; 12 script task-pane đều chạy; hành trình Excel thật chạy hoặc ghi `Blocked` kèm lỗi môi trường chính xác. |

## 7. Ngoài phạm vi

Giới hạn kích thước dữ liệu; năm mục 009B; từ điển chỉ số theo ngành và mẫu dashboard; suy ngược mã thiếu từ cột khác.

## 8. Ba loại thẻ hoãn

| Loại | Khi nào hiện | Phương án dự kiến | Lý do hoãn |
| --- | --- | --- | --- |
| Mã không có trong danh mục | Mã ở bảng giao dịch không khớp bảng danh mục | Loại ra · Gom vào "Khác" | Meridian: 0 dòng |
| Cấp tính | Bảng chi tiết hơn cấp của chỉ số | Cấp trên · Cấp chi tiết | Meridian: mỗi giao dịch một dòng |
| Mã trùng khác thông tin | Bảng danh mục dùng để nối có khóa trùng, dòng khác nhau | Giữ đầu · Giữ mới nhất · Loại khỏi nối · Dừng | Meridian: 0 mã |

## 9. Kết quả đọc code trước khi lập plan (2026-12-06)

| # | Điều | Kết quả |
| --- | --- | --- |
| 1 | Bản ghi quyết định lưu trong workbook | Workbook chỉ lưu **metadata** của bản ghi (một nút gồm ID, hash, nhánh, nhãn), không lưu toàn bộ bản ghi. Để mở lại vẫn xem được quyết định, nút lưu trong workbook cần phiên bản mới mang danh sách quyết định; nút phiên bản cũ vẫn đọc được. Bản ghi đầy đủ trong phiên là schema đóng phiên bản 2.0: danh sách quyết định bị ghim đúng một mục (chọn nhánh A hoặc B), tối đa 20 giả định, và đã lưu sẵn đề bài cùng tổng kiểm soát. Ghi thêm quyết định nghiệp vụ (BD-FR12) cần một phiên bản bản ghi mới; bản ghi 2.0 cũ phải vẫn đọc được. Người dùng chốt **lưu vào workbook** (BD-D09). |
| 2 | Đối soát hiện có | Kế hoạch tự khai tổng kiểm soát; máy tính tổng nguồn bằng cách chạy lại chính bộ lọc của kế hoạch. Số đối chứng theo quyết định (BD-FR07) chạy **song song**, là một kết quả dẫn xuất riêng trên thẻ nhánh và là điều kiện chốt; không sửa phép đối soát hiện có và không sửa hash của nó. |
| 3 | Phản hồi phân tích đề bài | Schema đóng gồm `metric` và `uses`. BD-FR02 thêm một trường tùy chọn cho gợi ý thẻ; hợp đồng 007 §5 và schema được cập nhật cùng lượt. |
| 4 | Bộ dò quan hệ giữa cột số | Bộ dò hiện có nhận dạng `kết quả = a × b` và `kết quả = a × b − c`, trên tối đa 8 cột số, và chỉ báo khi có dòng vi phạm. T4 dùng lại phép thử đó trong một module dẫn xuất mới, không thêm trường vào hồ sơ dữ liệu và không đổi `profileHash`. |
| 5 | Câu hỏi cũ | Như 010: server vẫn sinh câu hỏi vì `modelView` tham chiếu chúng; 011 bỏ việc hiển thị bốn loại ở bước Đề bài và bỏ việc gửi câu trả lời dạng chữ cho AI. |

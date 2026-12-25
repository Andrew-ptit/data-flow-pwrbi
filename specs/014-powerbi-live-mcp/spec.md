# Spec 014 · Dữ liệu lớn, đợt 3: Power BI Live MCP — mô hình, chỉ số, đối chiếu

**Ngày** 2026-12-17 · **Trạng thái** Khung thiết kế do chủ dự án chốt ngày 17/12/2026; tài liệu chờ chủ dự án duyệt; chưa có code · **Tiếp nối** [spec 013](../013-large-data-clean-rules/spec.md) (bước 5–8, LD-D35) · **Hợp đồng** [contracts/workflow-io.md](contracts/workflow-io.md) · **Kế hoạch** [plan.md](plan.md) · **Tasks** [tasks.md](tasks.md)

Thư mục này viết tay theo kiểu của 012 và 013. Không chạy script Spec Kit vì nó đổi nhánh trong khi working tree có thay đổi chưa commit của chủ dự án.

## 1. Bài toán

Sau đợt 2, người phân tích có một thư mục file sạch đủ mọi dòng. Việc còn lại là đưa chúng vào Power BI thành một mô hình dùng được: bảng đúng kiểu, quan hệ đúng, chỉ số trả lời các bài toán đã nêu, và bằng chứng rằng Power BI nạp đúng số dòng và đúng tổng. Hôm nay người dùng phải tự làm tay toàn bộ việc này, và không có gì kiểm rằng con số trong Power BI khớp con số máy đã đo.

Đợt này nối thẳng vào cửa sổ Power BI Desktop đang mở qua Power BI Modeling MCP server của Microsoft, dựng mô hình bằng code cứng, đối chiếu số thật sau khi nạp, và chỉ dùng AI để viết công thức chỉ số, có kiểm chứng trên dữ liệu thật.

## 2. Hành trình

| Bước | Người dùng làm | Máy làm | Thấy gì |
| --- | --- | --- | --- |
| 8 (bổ sung) | Như 013 | Ghi thêm một file mô tả mô hình vào thư mục file sạch | Thêm `mo_hinh.json` |
| 9 | Mở Power BI Desktop với một file trống; bấm "Dựng mô hình" | Nối MCP; kiểm thư mục file sạch; tạo tham số, bảng, kiểu cột, bảng lịch, quan hệ; Refresh; chạy DAX đối chiếu | Từng việc xanh hoặc đỏ; bảng đối chiếu số dòng và tổng: khớp hay lệch |
| 10 | Bấm "Đề xuất chỉ số"; duyệt từng chỉ số | Gửi AI câu bài toán và cấu trúc; kiểm từng công thức bằng truy vấn DAX trên dữ liệu thật; tạo chỉ số đã duyệt | Công thức, kết quả chạy thử, trạng thái; chỉ số xuất hiện trong Power BI |

Trang báo cáo và biểu đồ không thuộc đợt này.

## 3. Quyết định nghiệp vụ (chủ dự án chốt 2026-12-17)

Đánh số nối tiếp spec 013.

| ID | Quyết định |
| --- | --- |
| LD-D37 | Chế độ **Live MCP**: nối trực tiếp vào Power BI Desktop đang mở trên Windows qua **Power BI Modeling MCP server của Microsoft**, giao tiếp JSON-RPC 2.0 qua stdio. Phía Python chỉ dùng thư viện chuẩn. |
| LD-D38 | Phạm vi đợt này: **mô hình ngữ nghĩa, chỉ số DAX, đối chiếu số thật sau Refresh**. Không vẽ trang báo cáo, không ghi PBIR. |
| LD-D39 | Kiến trúc **hai lớp**. Lớp 1: lõi Python và CLI, đầu vào là thư mục file sạch của bước 8. Lớp 2: bước 9–10 trong task pane Excel, gọi đúng lõi đó qua coordinator. Lớp 1 làm và nghiệm thu trước. |
| LD-D40 | **Code cứng, không AI**, cho: tham số `CleanDataFolder`; từng bảng, truy vấn M nạp `*_sach.csv`, kiểu cột theo `schema.json`; bảng `Calendar`; quan hệ; Refresh; DAX đối chiếu. |
| LD-D41 | Bảng `Calendar` chuẩn, **đánh dấu là bảng ngày**, không dựa Auto Date/Time; chỉ tạo khi có cột kiểu `date` và có bài toán cần so sánh theo kỳ. |
| LD-D42 | Quan hệ chỉ là các quan hệ **một-nhiều đã đo và xác nhận ở 012–013**. AI không được đoán hay thêm quan hệ. |
| LD-D43 | Đối chiếu sau Refresh bằng `COUNTROWS` và `SUM` so với `doi_chieu.json`. **Lệch là dừng, báo đỏ ngay**; bước 10 bị khoá. |
| LD-D44 | AI chỉ dùng ở **một chỗ**: viết công thức chỉ số DAX từ danh sách bài toán. Gói gửi chỉ có cấu trúc (bảng, cột, kiểu), quan hệ và câu bài toán. **Tuyệt đối không gửi giá trị ô hay đường dẫn.** |
| LD-D45 | Mỗi công thức AI viết được **chạy thử bằng `EVALUATE` trên dữ liệu thật** để bắt lỗi cú pháp và ngữ nghĩa trước khi tạo. |
| LD-D46 | Lớp nối MCP là một **adapter tách biệt**. Tên công cụ và schema thật của MCP phải được **xác minh trên bản cài thật** trước khi chốt bản nối Desktop; trước đó mọi thứ chạy trên MCP giả. |
| LD-D47 | Kiểm tự động (K9–K10) dùng **MCP giả** nói JSON-RPC qua stdio, không cần mở Power BI Desktop. Kiểm trên Power BI Desktop thật là một task kiểm tay riêng ở cuối. |

**Điều chỉnh so với 012 / 013**

| ID cũ | Thay đổi |
| --- | --- |
| LD-D08, LD-FR23–FR25 (012) | Đã bị 013 bỏ. Việc đưa sang Power BI giờ là dựng thẳng mô hình qua MCP, không phải gói xuất để người dùng tự dựng. |
| LD-D05 (012) | Giữ: con số trả lời bài toán do Power BI tính. Thêm: máy đối chiếu số dòng và tổng ngay trong Power BI. |
| LD-FR24 (012) | Giữ ý: hai bài toán dùng cùng tên chỉ số với định nghĩa khác nhau thì máy báo và không tạo (LD-FR58). |
| Bước 8 của 013 | Ghi thêm `mo_hinh.json` (LD-FR46). Các file và hành vi khác của bước 8 không đổi. |

## 4. Yêu cầu chức năng

**Đầu vào (bổ sung bước 8)**

- **LD-FR46** Lượt C ở chế độ ghi ghi thêm `mo_hinh.json` vào thư mục file sạch: bảng và cột của file sạch, khoá của từng bảng, các quan hệ đã đo, quyết định thẻ của từng khoá ngoại, danh sách bài toán cùng cột mỗi bài toán dùng, `cleanId` và `rulesHash`. File không chứa giá trị ô ngoài tên bảng, tên cột và câu bài toán; không chứa đường dẫn.
- **LD-FR47** Lõi chỉ nhận một thư mục có file dấu của công cụ, đủ `schema.json`, `doi_chieu.json`, `mo_hinh.json` và mọi `*_sach.csv` được nêu, với hash từng file sạch bằng hash trong `doi_chieu.json`. Sai bất kỳ điều nào thì từ chối trước khi chạm vào Power BI.

**Nối MCP**

- **LD-FR48** Lõi khởi động MCP server như một tiến trình con, nói JSON-RPC 2.0 qua stdio, và hỏi danh sách công cụ. Thiếu công cụ cần, hoặc schema công cụ khác bản đã xác minh, thì từ chối và nêu tên công cụ lệch.
- **LD-FR49** Lõi liệt kê các cửa sổ Power BI Desktop đang mở. Không có cửa sổ nào, hoặc có nhiều hơn một mà người dùng chưa chọn, thì dừng và hỏi.
- **LD-FR50** Lõi chỉ dựng vào một mô hình **trống**, hoặc một mô hình do chính công cụ này dựng trước đó (nhận ra bằng dấu ghi trong mô hình). Mô hình có bảng lạ thì từ chối. Lõi không lưu file `.pbix` thay người dùng.

**Dựng mô hình (bước 9, code cứng)**

- **LD-FR51** Tạo tham số `CleanDataFolder` kiểu chữ, giá trị là thư mục file sạch. Mỗi bảng có một truy vấn M đọc đúng một file `*_sach.csv` qua tham số đó, với bảng mã UTF-8, dấu phẩy, dòng đầu là tiêu đề, và kiểu từng cột theo `schema.json` (`text`, `number`, `date`). Truy vấn không mở file nào khác, không gọi web hay cơ sở dữ liệu.
- **LD-FR52** Tạo bảng `Calendar` theo LD-D41: một dòng mỗi ngày, phủ từ đầu năm của ngày nhỏ nhất tới cuối năm của ngày lớn nhất trong các cột `date`; các cột năm, quý, tháng, tên tháng, ngày; đánh dấu là bảng ngày; nối một-nhiều tới cột ngày của bảng dữ kiện. Tắt Auto Date/Time cho mô hình nếu công cụ cho phép; không thì báo để người dùng tự tắt.
- **LD-FR53** Tạo từng quan hệ trong `mo_hinh.json`: một chiều lọc, phía "một" là khoá của bảng danh mục. Trước khi tạo, lõi kiểm trên file sạch rằng cột phía "một" duy nhất và không trống; không đạt thì không tạo quan hệ đó và dừng.
- **LD-FR54** Gọi Refresh và chờ xong. Refresh lỗi thì dừng, nêu bảng lỗi; không chạy đối chiếu.
- **LD-FR55** Đối chiếu: với mỗi bảng, `COUNTROWS` so với số dòng của file sạch; với mỗi cột số trong `controlTotals`, `SUM` so với tổng đã ghi. So chính xác theo số thập phân, không dung sai. Mọi bảng khớp thì bước 9 xong; lệch thì dừng theo LD-D43 và nêu bảng, cột, số mong đợi, số nhận được.
- **LD-FR56** Chạy lại bước 9 trên cùng mô hình là an toàn: cái đã đúng thì giữ, cái thiếu thì tạo, cái do công cụ tạo mà sai thì sửa; không đụng thứ gì người dùng tự thêm.

**Chỉ số (bước 10)**

- **LD-FR57** Với mỗi bài toán trong `mo_hinh.json`, một lần gọi AI với gói của LD-D44. AI trả tên chỉ số, bảng chứa, công thức DAX, và tuỳ chọn một cột phân nhóm để chạy thử. Tên bảng, cột AI dùng mà không có trong mô hình thì công thức bị loại.
- **LD-FR58** Mỗi công thức được chạy thử bằng một truy vấn DAX có `DEFINE MEASURE`, không làm đổi mô hình: một lần lấy giá trị tổng, và một lần theo cột phân nhóm nếu có. Lỗi cú pháp hoặc ngữ nghĩa thì công thức ở trạng thái "lỗi" kèm loại lỗi. Hai bài toán cho cùng tên chỉ số với công thức khác nhau: báo xung đột, không tạo cái nào.
- **LD-FR59** Người dùng xem công thức và kết quả chạy thử, rồi duyệt từng chỉ số. Chỉ chỉ số đã duyệt và chạy thử đạt mới được tạo trong mô hình. AI không duyệt thay.
- **LD-FR60** Công thức lỗi được gửi lại cho AI tối đa một lần, kèm loại lỗi và công thức cũ, không kèm dữ liệu. Vẫn lỗi thì dừng ở trạng thái "lỗi" cho người dùng tự viết trong Power BI.

**Hai lớp**

- **LD-FR61** CLI chạy được bước 9 và bước 10 từ dòng lệnh trên một thư mục file sạch, in từng việc một dòng, và trả mã khác 0 khi có lỗi hoặc lệch.
- **LD-FR62** Task pane có bước 9 và bước 10 sau bước 8, gọi cùng lõi qua coordinator, chạy nền, có tiến trình và huỷ.

## 5. Quy tắc bất biến

Giữ LD-R01–R04, R06–R11. Thêm:

- **LD-R12** Thư mục file sạch và file nguồn chỉ đọc ở đợt này. Lõi chỉ ghi vào mô hình của cửa sổ Power BI Desktop người dùng đã chọn, và thư mục tạm.
- **LD-R13** Dữ liệu ô không rời máy. MCP server chạy cục bộ; đường dẫn thư mục file sạch chỉ đi tới Power BI Desktop qua MCP cục bộ, không tới AI. Gói gửi AI ở bước 10 chỉ có cấu trúc, quan hệ, câu bài toán, và ở lần sửa: công thức cũ cùng loại lỗi.
- **LD-R14** AI không tạo bảng, cột, quan hệ, tham số; không sửa truy vấn M; không duyệt. Mọi thứ AI trả về chỉ là văn bản công thức, được kiểm rồi mới dùng.
- **LD-R15** Kết quả trên MCP giả không phải bằng chứng trên Power BI Desktop thật.
- **LD-R16** Lõi không gửi cho MCP một lệnh phá huỷ nào (xoá bảng, xoá mô hình) lên đối tượng không mang dấu của công cụ.

## 6. Tiêu chí nghiệm thu

| ID | Tiêu chí |
| --- | --- |
| LD-AC27 | Bước 8 ở chế độ ghi tạo `mo_hinh.json` đúng nội dung; ghi lần hai vào cùng thư mục vẫn được nhận; K1–K8 không đổi. |
| LD-AC28 | Thư mục thiếu file dấu, thiếu `mo_hinh.json`, hoặc có một file sạch bị sửa một byte: bị từ chối, MCP giả không nhận lệnh ghi nào. |
| LD-AC29 | Trên MCP giả với file sạch của `F012-S`: tạo đúng tham số, ba bảng với truy vấn M và kiểu cột đúng, đúng hai quan hệ, một lần Refresh; đối chiếu khớp. Chuỗi lệnh MCP ghi lại bằng chuỗi bộ kiểm tự dựng. |
| LD-AC30 | MCP giả trả số dòng lệch một, hoặc một tổng lệch: bước 9 dừng ở `LD_PBI_RECONCILE_MISMATCH`, nêu đúng bảng và cột; bước 10 bị từ chối. |
| LD-AC31 | Mô hình có bảng lạ: `LD_PBI_MODEL_NOT_EMPTY`, không lệnh ghi nào. Thiếu công cụ hoặc schema lệch: `LD_PBI_TOOL_MISMATCH`. Không có cửa sổ: `LD_PBI_NOT_RUNNING`. |
| LD-AC32 | Bảng `Calendar` được tạo và đánh dấu là bảng ngày khi có cột `date` và bài toán theo kỳ; không được tạo khi thiếu một trong hai. |
| LD-AC33 | Khoá phía "một" lặp hoặc trống trong file sạch: quan hệ đó không được tạo, `LD_PBI_KEY_NOT_UNIQUE`. |
| LD-AC34 | Chạy lại bước 9 trên mô hình đã dựng: không tạo trùng, không xoá đối tượng không mang dấu. |
| LD-AC35 | Gói gửi AI ở bước 10 không chứa giá trị ô nào của fixture và không chứa đường dẫn; chỉ có các khoá hợp đồng cho phép. |
| LD-AC36 | Công thức đúng: chạy thử đạt, sau khi duyệt được tạo. Công thức lỗi cú pháp: trạng thái lỗi, gửi sửa đúng một lần. Công thức dùng cột lạ: bị loại, không chạy thử. Chưa duyệt: không tạo. Hai tên trùng khác công thức: `LD_MEASURE_CONFLICT`. |
| LD-AC37 | CLI chạy trọn bước 9–10 trên MCP giả và trả mã 0; với lệch đối chiếu trả mã khác 0. |
| LD-AC38 | Bước 9–10 trong task pane: mô phỏng đạt; trên Excel thật ghi `Blocked` cho tới khi chủ dự án chạy tay. |
| LD-AC39 | Trên Power BI Desktop thật với MCP thật: ghi `Blocked` cho tới khi chủ dự án cài MCP và chạy tay; không ghi là đạt từ MCP giả. |

## 7. Ngoài phạm vi

- Trang báo cáo, biểu đồ, PBIR; chủ đề; định dạng có điều kiện.
- Power BI Service, Fabric, xuất bản, cổng dữ liệu, làm mới theo lịch.
- Đọc thẳng nguồn SQL; DirectQuery; nạp tăng dần.
- Bảo mật mức dòng, nhóm tính toán, phân cấp, bản dịch.
- Lưu file `.pbix` hay `.pbip` thay người dùng.
- Bộ dữ liệu lớn hơn giới hạn LD-D22.

## 8. Thay đổi ranh giới phải ghi vào `AGENTS.md` khi làm

| Ranh giới hiện tại | Đổi thành |
| --- | --- |
| "Patches/restore may target only an explicitly chosen PBIP copy" | Thêm một nơi ghi: mô hình của cửa sổ Power BI Desktop người dùng chọn trong phiên, chỉ khi mô hình trống hoặc mang dấu của công cụ, chỉ qua MCP cục bộ, và chỉ các đối tượng của LD-D40 cùng chỉ số đã duyệt |
| "Python runtime uses standard library" | Giữ. Thêm một phụ thuộc lúc chạy không phải Python: MCP server của Microsoft, do người dùng cài |
| Các đường gửi cho AI của 013 | Thêm đường của LD-D44: câu bài toán, cấu trúc mô hình, quan hệ; lần sửa thêm công thức cũ và loại lỗi |
| "Static checks/Preview are not Power BI Desktop verification" | Giữ, và áp cho MCP giả (LD-R15) |

## 9. Điểm người viết tự quyết, chủ dự án chưa xác nhận

- Bước 8 ghi thêm `mo_hinh.json`, vì thư mục file sạch hiện không có bài toán và quan hệ (đã kiểm `clean.py`: chỉ có `*_sach.csv`, `schema.json`, `doi_chieu.json`, file dấu). Cách khác là truyền qua trạng thái phiên, nhưng khi đó CLI không tự chạy được.
- Chạy thử công thức bằng `DEFINE MEASURE` trong truy vấn, để không tạo gì trong mô hình trước khi người dùng duyệt.
- Người dùng duyệt từng chỉ số trước khi tạo (khung chủ dự án ghi "tạo qua MCP rồi chạy thử"; người viết đảo thứ tự thành chạy thử, duyệt, rồi tạo, theo quy tắc AI không cấp duyệt).
- Chỉ dựng vào mô hình trống hoặc mang dấu của công cụ.
- Lần gửi sửa cho AI chỉ kèm loại lỗi do lõi phân loại, không kèm nguyên văn thông báo của Power BI (thông báo có thể chứa giá trị ô).
- Đối chiếu không có dung sai.
- "Bài toán cần so sánh theo kỳ" được xác định bằng việc bài toán dùng một cột kiểu `date`.

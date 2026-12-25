# Feature specification: hồ sơ chất lượng dữ liệu ở bước Hiểu

**Feature**: `006-data-quality-profile`. **Created**: 2026-11-24 (Asia/Saigon).
**Status**: Phạm vi do chủ repo chốt trong trao đổi 2026-11-23/24 (mục 2). Tài liệu do người điều phối soạn; chưa phải bằng chứng tính năng đã có.
**Nền**: nhánh `feature/005-relationship-evidence` sau T508. Nối tiếp bản thiết kế `docs/superpowers/specs/2026-11-21-understand-and-suggest-design.md` (đợt Đ2) và thay mục Q02/Q03 của nó ở Đợt B.
**ID**: `DQ*` (yêu cầu), `DC*` (tiêu chí), task `T600+`. Không cấp lại ID của tài liệu khác.

## 1. Vấn đề (đã đo trên code ngày 2026-11-23)

| # | Hiện trạng | Hệ quả |
|---|---|---|
| P1 | Bước Hiểu chỉ trả vai trò bảng, khoá, quan hệ. `profile_table` có tính `nullRate`, `distinctCount` nhưng không hiển thị và không thành cảnh báo | Người dùng không thấy ô trống, giá trị lệch cách viết, mã trùng, dòng trống trước khi đặt đề bài |
| P2 | `csv_typing` tự cắt khoảng trắng và tự chọn DMY khi mơ hồ; chỉ báo ở bước Nguồn | Sửa và giả định âm thầm không xuất hiện ở bước Hiểu |
| P3 | Một bảng 8.400 dòng × 10 cột vượt `MAX_KEY_ROW_EVALUATIONS`; cả bước Hiểu lùi về mẫu 20 dòng | Mọi số đo, kể cả những phép chỉ cần duyệt một lần, bị đo trên mẫu |
| P4 | Không có phép kiểm chéo cột; lỗi "sai nhưng hợp lệ" không bị phát hiện | Ví dụ thành tiền khác số lượng × đơn giá |
| P5 | AI chỉ nhận 20 dòng đầu mỗi nguồn khi lập kế hoạch; không có đường cho AI giải thích lỗi dữ liệu | AI không thấy lỗi hiếm nằm sâu trong file |

## 2. Quyết định của chủ repo

| # | Quyết định |
|---|---|
| D1 | Hồ sơ cột luôn đo trên toàn bộ dòng trong trần 400.000 ô, trình bày kiểu Power BI: tỷ lệ hợp lệ/lỗi/trống, số giá trị khác nhau và duy nhất, min/max, giá trị phổ biến |
| D2 | Tìm khoá và quan hệ tách khỏi hồ sơ cột. Vượt giới hạn tìm khoá thì hồ sơ cột vẫn giữ số đo toàn bộ |
| D3 | Vượt trần 400.000 ô: đo trên N dòng đầu, ghi rõ phạm vi đo, không kết luận "không có lỗi" |
| D4 | AI nhận tối đa 100 dòng mỗi sheet do engine chọn (khoảng 30 dòng đầu, còn lại là dòng bị đánh dấu), kèm hồ sơ cột đã đếm sẵn |
| D5 | Giới hạn theo phiên, có trần tổng dung lượng; quyền không lưu, thu hồi được, phiên mới không thừa hưởng |
| D6 | Sửa `AGENTS.md` và spec liên quan trước khi code phần AI |
| D7 | Không đoán kiểu từ 200 dòng đầu; định kiểu trên toàn bộ dòng giữ nguyên |
| D8 | Thêm: fixture bẩn có đáp án độc lập và fixture sạch; danh mục phát hiện đóng; biên bản đối soát sau làm sạch; xếp phát hiện theo ảnh hưởng và theo đề bài; kiểm tra quy tắc chéo cột; AI diễn giải sau cùng |
| D9 | Hai con số do người điều phối đề xuất, chủ repo giao làm tới Đợt B mà không phản đối: ô cắt ở 256 ký tự; trần 512 KiB mỗi lần gửi. Chủ repo kiểm lại khi nghiệm thu |

### Supersession 2026-11-25 (feature 007)

Feature 007 (`specs/007-understand-data-redesign/`) thay DQ07 (khối "Chất lượng dữ liệu" tách riêng) bằng UD13–UD14, UD19–UD21: mức cảnh báo ba bậc nằm trong `dataModel`, hiện tại chỗ trên cột và trong khối tóm tắt; lưới sáu cột giữ làm chế độ `Thống kê chi tiết` trong thẻ bảng. DQ14 (thời điểm hỏi quyền đọc giá trị) thay bằng UD09: hộp hỏi quyền xuất hiện ngay sau lần quét nguồn và phải trả lời mới sang bước 2. Phần còn lại của 006/006B giữ nguyên.

## 3. Phạm vi

**Trong phạm vi**: khung nhìn dẫn xuất `dataProfile` (hồ sơ cột + phát hiện) do server tính; khối "Chất lượng dữ liệu" ở bước Hiểu; giữ hồ sơ toàn bộ khi tìm khoá vượt giới hạn; biên bản đối soát (engine); xếp hạng và quy tắc chéo cột; Đợt B: quyền đọc giá trị theo phiên, chọn dòng cho AI, AI diễn giải theo schema đóng.

**Ngoài phạm vi**: sửa ô dữ liệu nguồn; tự áp dụng đề xuất của AI; mở rộng catalog Typed; file sai hình dạng (tiêu đề nhiều tầng, bảng xoay); chạy lại theo kỳ (`[HOÃN-K]`); đổi `understand`, `understandHash`, `snapshotHash`, id câu hỏi, golden hiện có; đổi version/manifest; dùng bộ VietLogix làm fixture.

## 4. Yêu cầu

### 006A — hồ sơ và phát hiện (không AI, không đổi hợp đồng dữ liệu)

- **DQ01** `dataProfile` là dẫn xuất: không tham gia `understandHash`, `snapshotHash`, `planHash`, `planningHash`, Spec, Record; không gửi Codex ở 006A.
- **DQ02** Mỗi cột có: `kind`, `filled`, `empty`, `emptyRate`, `distinct`, `unique`, `invalid`, `min`, `max`, `top` theo contract §2.
- **DQ03** Danh mục phát hiện đóng theo contract §3. Mỗi phát hiện có `code`, `severity`, `tableId`, `column`, `count`, `total`, `sentence`, tối đa 3 `examples`. Cùng đầu vào cho cùng `profileHash`.
- **DQ04** Trần 400.000 ô: trong trần thì `scope = "full"`; vượt trần thì đo N dòng đầu mỗi bảng, `scope = "head"`, và UI hiện câu ở contract §5.
- **DQ05** Khi nguồn được nạp ở chế độ mẫu (`measuredOn = "sample"`), `dataProfile.scope = "sample"` trừ khi DQ06 áp dụng.
- **DQ06** Khi lần đo `compute` vượt giới hạn tìm khoá, hồ sơ đã tính trên toàn bộ dòng được giữ và gắn vào kết quả của lần đo mẫu kế tiếp trong cùng phiên nếu tên bảng, tiêu đề và tổng số dòng khớp; khi đó `scope = "full"` dù `modelView.measuredOn = "sample"`.
- **DQ07** Bước Hiểu hiện khối "Chất lượng dữ liệu": dòng phạm vi đo, số phát hiện, danh sách câu của từng phát hiện theo thứ tự server trả; chọn một bảng thì hiện bảng hồ sơ cột. UI chỉ trình bày, không tự phân loại. `textContent`, bàn phím, 360px.
- **DQ08** Fixture `dq-dirty` cài sẵn mỗi mã phát hiện với số lượng biết trước; fixture `dq-clean` không sinh phát hiện nào. Đáp án viết tay, không import module đang test.
- **DQ09** Biên bản đối soát (engine): số dòng vào = số dòng giữ + số dòng loại theo từng lý do; tổng kiểm soát từng cột số trước/sau; `balanced` chỉ đúng khi đẳng thức thoả.

### 006A2 — xếp hạng và quy tắc chéo cột

- **DQ10** Thứ tự phát hiện: mức độ (high → low), rồi số dòng giảm dần, rồi `tableId`, `column`, `code`.
- **DQ11** `planUsage`: với một kế hoạch, mỗi phát hiện có `usedByPlan` đúng khi cột của nó có `columnId` nằm trong `plan.sources` và được một bước của kế hoạch dùng; chỉ là thông tin, không blocker, không lưu vào `_planning`/Spec/Record.
- **DQ12** Quy tắc chéo cột trong cùng bảng, dò trên tối đa 200 dòng đầu rồi kiểm trên toàn bộ: thứ tự ngày (`A ≤ B`) và tích (`C = A × B`, `C = A × B − D`), chỉ báo khi quy tắc đúng ở ít nhất 95% dòng đủ dữ liệu và có ít nhất một dòng vi phạm.

### 006B — AI diễn giải (sau khi hợp đồng được sửa)

- **DQ13** Sửa `AGENTS.md` và owner docs đúng nguyên văn contract §7 trước mọi code của 006B.
- **DQ14** Quyền đọc giá trị: hỏi một lần cho phiên và workbook; mặc định là không; không lưu; thu hồi được; phiên mới không thừa hưởng. Không có quyền thì không có lời gọi AI nào của 006B.
- **DQ15** Gói gửi AI: hồ sơ cột, danh sách phát hiện, và tối đa 100 dòng mỗi bảng do engine chọn (30 dòng đầu; phần còn lại chia đều cho các phát hiện theo thứ tự DQ10, lấy dòng ví dụ của chúng); ô cắt 256 ký tự; tối đa 200 cột; tổng không quá 512 KiB, vượt thì giảm đều số dòng mỗi bảng và ghi số dòng thực gửi. Không gửi đường dẫn, tên file gốc, binary.
- **DQ16** Phản hồi AI theo schema đóng: mỗi mục tham chiếu `findingId` có thật, có `explanation`, `suggestion`, `question` (đều là chữ, giới hạn độ dài). Mục tham chiếu id không tồn tại hoặc tên cột không tồn tại bị loại. AI không viết số liệu được dùng làm số đo; không có đường nào để phản hồi AI tự thay đổi dữ liệu, kế hoạch hay approval.
- **DQ17** UI hiện nhãn `AI · chưa kiểm chứng`, số dòng đã gửi, nút thu hồi. Codex vắng/lỗi/timeout/sai schema: chỉ còn nội dung local, không chặn bước.

## 5. Tiêu chí nghiệm thu

- **DC01** `understandHash`, `snapshotHash`, id câu hỏi của TP-FIN, TP-SALES, TP-UNKNOWN không đổi so với baseline T600.
- **DC02** `dq-dirty` cho đúng tập phát hiện và số đếm trong oracle viết tay; `dq-clean` cho 0 phát hiện.
- **DC03** Chạy hai lần cùng đầu vào cho cùng `profileHash`.
- **DC04** Fixture vượt trần cho `scope = "head"` và câu cảnh báo đúng nguyên văn.
- **DC05** Fixture vượt giới hạn tìm khoá cho `modelView.measuredOn = "sample"` và `dataProfile.scope = "full"` với số đếm bằng oracle toàn bộ.
- **DC06** Hành trình Nguồn → Hiểu → Đề bài → kế hoạch → A/B → chốt → duyệt → ghi → Record và đường khôi phục vẫn đạt (flow tester, task-pane gate, fast gate).
- **DC07** 006B: fixture có giá trị đánh dấu chứng minh không gửi gì khi chưa cấp quyền; gói gửi không vượt trần; phản hồi sai schema bị loại.
- **DC08** Excel thật: `Pass`, `Blocked` hoặc `Not run` kèm lý do; mô phỏng không tính là live.

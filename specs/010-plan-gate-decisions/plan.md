# Kế hoạch 010

**Đặc tả** [spec.md](spec.md) · **Bàn giao** [HANDOFF.md](HANDOFF.md) · **Bằng chứng** [acceptance.md](acceptance.md) · **Điều kiện bắt đầu** 009A (NQ-T01 → NQ-T10) đã được người kiểm chấp nhận

## 1. Cách làm

Sổ quyết định là trạng thái trong bộ nhớ của `AssistantSessionStore`, không vào hash nào và không được lưu. Hai khóa mới nằm ở `plan_draft` phía server; giao diện chỉ phản ánh. Phạm vi do người dùng chọn đi qua đúng `build_problem_scope` hiện có. Lựa chọn dẫn tới ghi workbook dùng nguyên đường attempt/permit/đọc lại của 008 và được đặt **tại cảnh báo ở bước Hiểu dữ liệu**, nơi mọi biên nhận ghi đã hiển thị; khung ở bước Đề bài chứa các lựa chọn không ghi và một nút đưa người dùng tới cảnh báo đó. Sau mỗi lần ghi dữ liệu được đo lại và đề bài phải phân tích lại, nên không lặp lại giao diện ghi ở bước Đề bài.

| Lớp | File chủ | Thay đổi |
| --- | --- | --- |
| Sổ quyết định (thuần) | `pbip_assistant/sources/assistant_decision_ledger.py` (mới) | Danh mục lựa chọn theo loại lỗi, khóa và chữ ký của một lỗi, lỗi nào thuộc phạm vi, lỗi nào còn thiếu quyết định |
| Ràng buộc kế hoạch (thuần) | `pbip_assistant/sources/assistant_decision_binding.py` (mới) | PG-FR12: không đổi kiểu cột đang để nguyên |
| Phiên | `pbip_assistant/sources/assistant_session.py` | Giữ sổ; `decision()`, `problem_scope_manual()`; hai khóa trong `plan_draft`; lọc `drop_blank_key`; xóa sổ đúng lúc; thêm vào `state()` |
| Phạm vi | `pbip_assistant/sources/assistant_problem_scope.py` | Kiểu dự kiến và cờ còn lỗi trong `scope_payload`; `origin` của phạm vi |
| Sửa tại chỗ | `pbip_assistant/sources/assistant_quality_repair.py`, `assistant_quality_repair_session.py` | Hai action theo lựa chọn của người dùng: `normalize-date-assumed`, `normalize-number-assumed` |
| Điều phối | `pbip_assistant/coordinator/endpoints/assistant_scope.py`, `endpoints/assistant.py`, `coordinator/server.py` | Hai route mới: `/api/assistant/decision`, `/api/assistant/problem-scope/manual`; hai action mới ở route `quality/repair/start` hiện có |
| Excel | `pbip_assistant/excel_addin/preparation_runtime.js` | Hai action mới đi cùng nhánh ghi theo ô đã có |
| Giao diện | `assistant_problem_scope.js`, `assistant_understand.js`, `taskpane_flow.js`, `taskpane.js` | Khung câu hỏi, lý do thất bại, Thử lại, chọn bảng/cột, khóa nút lập kế hoạch, bỏ hiển thị câu hỏi quan hệ cũ, hai điều khiển ghi mới tại cảnh báo |
| Hợp đồng | `specs/007…/contracts/data-model.md` (§5, §6, §9), `specs/007…/spec.md` (ghi chú thay UD25, UD33), `pbip_assistant/schemas/assistant_problem_scope.schema.json`, `assistant_quality_payload` không đổi, `docs/current/ASSISTANT_FLOW_SPEC.md`, `docs/current/CURRENT_STATUS.md`, `AGENTS.md` (một câu, nguyên văn ở HANDOFF §8) | Cập nhật cùng lượt |

## 2. Thứ tự và phụ thuộc

| Task | Nội dung | Phụ thuộc |
| --- | --- | --- |
| PG-T01 | Fixture `F010` và kỳ vọng độc lập | — |
| PG-T02 | Sổ quyết định thuần + `decision()` + trạng thái + quy tắc nhớ | T01 |
| PG-T03 | Khóa `AF_DECISION_REQUIRED` trong `plan_draft`; lọc `drop_blank_key`; hủy kế hoạch khi đổi quyết định | T02 |
| PG-T04 | Ràng buộc cột để nguyên (PG-FR12) | T02 |
| PG-T05 | Kiểu dự kiến và cờ trong gói gửi AI (PG-FR05) | T01 |
| PG-T06 | Phạm vi do người dùng chọn + khóa `AF_SCOPE_REQUIRED` + lý do thất bại | T01 |
| PG-T07 | Hai action ghi theo lựa chọn của người dùng (PG-FR09, PG-FR10) + câu sửa `AGENTS.md` | T01 |
| PG-T08 | Giao diện: khung câu hỏi, khóa nút, thất bại/Thử lại/chọn tay, bỏ câu hỏi quan hệ cũ, điều khiển ghi mới | T03–T07 |
| PG-T09 | Hợp đồng, tài liệu, hồi quy đầy đủ, cổng Excel thật | Tất cả |

T04, T05, T06, T07 độc lập với nhau sau T02.

## 3. Giới hạn đã biết và rủi ro

| Điều | Xử lý |
| --- | --- |
| Phiên đo trên mẫu không có `dataModel` nên không dựng được phạm vi | `AF_SCOPE_REQUIRED` và `AF_DECISION_REQUIRED` chỉ áp dụng khi phiên có `dataModel`. Phiên chỉ có số đo mẫu giữ hành vi cũ; ghi rõ trong `CURRENT_STATUS.md`. Thuộc feature giới hạn kích thước |
| `modelView` tham chiếu ID câu hỏi cũ | Không sửa `_questions`; chỉ bỏ hiển thị loại `relationship` ở Đề bài |
| `problemScope` là schema đóng | Thêm đúng một trường `origin`; `scopeHash` giữ nguyên công thức |
| Ca cũ ghim hành vi UD25 (lập kế hoạch không có phạm vi, hiện lại câu hỏi quan hệ) | Sửa ca ghim trong cùng task, ghi vào acceptance; không xóa ca |
| Hành trình A/B hiện có trong `tests/` lập kế hoạch mà không qua phân tích đề bài | Tìm trước ở PG-T01 và liệt kê trong acceptance; các hành trình đó phải thêm bước phạm vi, không được nới khóa cho ca kiểm |
| Cổng Excel thật `Blocked` ở công cụ desktop | Thử sớm; ghi `Blocked` kèm lỗi chính xác nếu không qua |

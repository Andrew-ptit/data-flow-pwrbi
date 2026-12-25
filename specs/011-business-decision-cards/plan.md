# Kế hoạch 011

**Đặc tả** [spec.md](spec.md) · **Bàn giao** [HANDOFF.md](HANDOFF.md) · **Bằng chứng** [acceptance.md](acceptance.md) · **Điều kiện bắt đầu** 010 (PG-T01 → PG-T09) đã được người kiểm chấp nhận

## 1. Cách làm

Thẻ là mục mới trong sổ quyết định của 010: cùng khóa, chữ ký, route `decision`, khóa `AF_DECISION_REQUIRED` và quy tắc nhớ. Bằng chứng và hệ quả của thẻ do một module thuần mới tính trên dữ liệu đã đo; không thêm trường vào `dataProfile` hay `dataModel`. Kiểm kế hoạch theo quyết định là một kết quả dẫn xuất trên thẻ nhánh, chạy song song với đối soát hiện có và là điều kiện chốt. Bản ghi trong phiên lên phiên bản 2.1; nút metadata lưu trong workbook lên 1.1; phiên bản cũ vẫn đọc được.

| Lớp | File chủ | Thay đổi |
| --- | --- | --- |
| Thẻ (thuần) | `pbip_assistant/sources/assistant_decision_cards.py` (mới) | Điều kiện hiện, bằng chứng, hệ quả từng phương án cho T1–T5; quan hệ tích đã chứng minh |
| Sổ | `assistant_decision_ledger.py` (của 010) | Thêm năm `kind` thẻ; `missing_key` của 010 được thay bằng thẻ T1 |
| Đối chứng (thuần) | `pbip_assistant/sources/assistant_decision_check.py` (mới) | Tập dòng theo quyết định, số đối chứng, so với kết quả nhánh |
| Phiên | `assistant_session.py` | Thẻ trong `state()`; quyết định gửi planner; `decisionCheck` trên thẻ nhánh; điều kiện chốt; xem giả định; chuyển quyết định vào bản ghi |
| Phân tích đề bài | `adapters/codex/problem_scope.py`, `schemas/codex_problem_scope_response.schema.json`, `assistant_problem_scope.py` | Trường tùy chọn `cardHints`; lọc gợi ý |
| Lập kế hoạch | `adapters/codex/assistant_plan.py` | `businessDecisions` trong payload và chỉ dẫn; từ chối câu trả lời dạng chữ của câu hỏi cũ |
| Chốt và bản ghi | `assistant_freeze.py`, `assistant_record_v2.py`, `assistant_powerbi_handoff.py`, schema tương ứng | Điều kiện chốt; bản ghi 2.1; nút 1.1; quyết định và công thức có cấu trúc trong phần chuyển giao |
| Điều phối | `coordinator/endpoints/assistant_scope.py`, `assistant_plan.py`, `coordinator/server.py` | Route `/api/assistant/assumption-review`; trường mới ở `freeze` |
| Giao diện | `assistant_problem_scope.js`, `taskpane_flow.js`, `assistant_custom_xml.js` | Thẻ kèm bằng chứng và hệ quả; kết luận đối chứng trên thẻ nhánh; xem giả định; bỏ bốn loại câu hỏi cũ; đọc/ghi nút 1.1 |
| Hợp đồng | hợp đồng 007 (§5, §8, §9), `ASSISTANT_FLOW_SPEC.md`, `ASSISTANT_V2_BUILD_SPEC.md` phần bản ghi, `CURRENT_STATUS.md` | Cập nhật cùng lượt |

## 2. Thứ tự và phụ thuộc

| Task | Nội dung | Phụ thuộc |
| --- | --- | --- |
| BD-T01 | Fixture `F011` và kỳ vọng độc lập | — |
| BD-T02 | Module thẻ: điều kiện, bằng chứng, hệ quả T1–T5 | T01 |
| BD-T03 | Thẻ vào sổ, `state()`, khóa; thay khung thiếu mã của 010 | T02 |
| BD-T04 | Gợi ý thẻ từ AI (`cardHints`) | T03 |
| BD-T05 | Quyết định gửi planner; bỏ câu trả lời dạng chữ; xem giả định | T03 |
| BD-T06 | Số đối chứng theo quyết định và điều kiện chốt | T03 |
| BD-T07 | Bản ghi 2.1, nút 1.1, phần chuyển sang Power BI | T06 |
| BD-T08 | Giao diện | T03–T07 |
| BD-T09 | Hợp đồng, tài liệu, hồi quy đầy đủ, cổng Excel thật | Tất cả |

T04, T05, T06 độc lập với nhau sau T03.

## 3. Rủi ro đã biết

| Rủi ro | Xử lý |
| --- | --- |
| Bản ghi và nút là schema đóng, có ca ghim hash | Phiên bản mới chỉ dùng cho bản ghi có quyết định nghiệp vụ; bản ghi không có thẻ nào vẫn tạo ở 2.0 / 1.0 nên hash của fixture cũ không đổi |
| Nhiều kế hoạch không cho ra một tổng so sánh được | Kết luận `unverifiable` và bắt xác nhận rõ, như xác nhận thiếu tổng kiểm soát hiện có; không tự coi là khớp |
| Số đo tiền dùng chữ trong ô | Dùng `Decimal` và đúng phép đổi kiểu của bộ chạy Typed (`_convert`) như đối soát hiện có; không dùng `float` |
| Thẻ T4 dựa trên bộ dò chỉ xét 200 dòng đầu để đề cử | Module thẻ thử lại quan hệ trên **toàn bộ** dòng đã đo trước khi tạo thẻ; chỉ tạo khi đúng 100% dòng đủ dữ liệu |
| Ca cũ ghim việc hiện bốn loại câu hỏi và gửi `answers` | Sửa ca ghim, ghi vào acceptance; không xóa ca |
| `modelView` tham chiếu ID câu hỏi | Không sửa `_questions`; chỉ bỏ hiển thị và bỏ gửi |

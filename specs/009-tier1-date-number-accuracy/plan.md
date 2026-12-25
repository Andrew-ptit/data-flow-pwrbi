# Kế hoạch 009A

**Đặc tả** [spec.md](spec.md) · **Bàn giao** [HANDOFF.md](HANDOFF.md) · **Bằng chứng** [acceptance.md](acceptance.md)

## 1. Cách làm

Không thêm module ghi mới. Phát hiện mở rộng hồ sơ dữ liệu của 006; sửa tại chỗ đi qua đúng đường attempt/permit/đọc lại của 008; sửa lúc tính đi qua `requiredFixes` của 007. Python chỉ dùng thư viện chuẩn.

| Lớp | File chủ | Thay đổi |
| --- | --- | --- |
| Nhận dạng ô | `pbip_assistant/sources/assistant_cells.py` | Hàm thuần: tách dấu phân cách và ba phần của ngày dạng chữ; nhận mẫu số dạng chữ và đổi theo kiểu A/B |
| Bằng chứng | `pbip_assistant/sources/assistant_data_profile.py` | `dateEvidence`, `numberEvidence`, điều kiện mới của `DQ_DATE_AS_TEXT`, mã `DQ_NUMBER_AS_TEXT` |
| Cảnh báo và sửa lúc tính | `pbip_assistant/sources/assistant_data_model.py`, `assistant_problem_scope.py`, `assistant_fix_usage.py`, `assistant_powerbi_handoff.py` | Mức và lời sửa của mã mới; `culture` trong `requiredFixes`; `applied` chỉ khi đúng culture |
| Chặn kế hoạch | `pbip_assistant/sources/assistant_session.py` (`plan_draft`, đường phục hồi kế hoạch sau khi đọc toàn bộ) + một module thuần mới `assistant_date_binding.py` | NQ-FR11 |
| Sửa tại chỗ | `pbip_assistant/sources/assistant_quality_repair.py`, `assistant_quality_repair_session.py` | Mẫu gạch ngang, một chữ số, `auto`; `normalize_number`, `normalize_variants`; hai action mới |
| Điều phối | `pbip_assistant/coordinator/endpoints/assistant.py`, `coordinator/server.py` | Nhận hai action mới ở route `start` hiện có; không gọi Codex cho chúng |
| Excel | `pbip_assistant/excel_addin/preparation_runtime.js` | `applyQualityRepair` ghi giá trị số / chữ cho hai action mới, cùng cách kiểm nguồn và đọc lại |
| Giao diện | `pbip_assistant/excel_addin/assistant_understand.js`, `taskpane_flow.js` | Dòng bằng chứng, lựa chọn `auto`, nút sửa cho hai mã, biên nhận tại cảnh báo |
| Hợp đồng | `specs/006…/contracts/data-profile.md`, `specs/007…/contracts/data-model.md`, hai schema JSON tương ứng, `assistant_fix_usage.schema.json`, `docs/current/ASSISTANT_FLOW_SPEC.md`, `AGENTS.md` (chỉ sau NQ-D01) | Cập nhật cùng lượt với code |

## 2. Thứ tự và phụ thuộc

| Task | Nội dung | Phụ thuộc | Cần NQ-D01 |
| --- | --- | --- | --- |
| NQ-T01 | Fixture `F009A` + kỳ vọng độc lập | — | Không |
| NQ-T02 | `dateEvidence` + điều kiện mới của `DQ_DATE_AS_TEXT` | T01 | Không |
| NQ-T03 | `DQ_NUMBER_AS_TEXT` + `numberEvidence` | T01 | Không |
| NQ-T04 | `culture` trong `requiredFixes`, lời sửa theo bằng chứng, `fixUsage` | T02 | Không |
| NQ-T05 | Chặn kế hoạch sai thứ tự ngày (NQ-FR11) | T04 | Không |
| NQ-T06 | Bộ sửa ngày: một chữ số, gạch ngang, `auto` | T02 | Không (thuộc quyền ghi ngày giờ đã có) |
| NQ-T07 | `normalize-number` đầu-cuối | T03 | **Có** |
| NQ-T08 | `normalize-variants` đầu-cuối | T01 | **Có** |
| NQ-T09 | Giao diện + hành trình thành công và phục hồi | T05–T08 | Theo từng phần |
| NQ-T10 | Hợp đồng, tài liệu, hồi quy đầy đủ, cổng Excel thật | Tất cả | — |

T02 và T03 độc lập với nhau. Nếu NQ-D01 chưa được duyệt khi tới T07, làm tiếp T09 cho phần ngày rồi dừng và báo.

## 3. Rủi ro đã biết

| Rủi ro | Xử lý |
| --- | --- |
| Hai schema hồ sơ và mô hình dữ liệu là schema đóng; thêm trường làm đổi `profileHash`/`dataModelHash` | Có chủ đích (NQ-R05). Đọc quy tắc phiên bản trong hợp đồng 006 §1 và 007 §1 trước; nếu hợp đồng cấm thêm trường mà không tăng phiên bản thì dừng và hỏi |
| Bộ chạy Typed tại máy phải khớp Excel M (ca parity) | 009A **không** sửa `powerquery/typed_local/executor.py` hay danh mục 15 phép / 10 biểu thức |
| `auto` mâu thuẫn với AQ-D11 (không tự chuyển định dạng) | `auto` chỉ là một lựa chọn người dùng tự chọn; mặc định không đổi (NQ-D04) |
| Ca cũ ghim số lượng định dạng hỗ trợ hoặc danh sách mã phát hiện | Sửa ca ghim trong cùng task, ghi tên ca vào acceptance; không xóa ca |
| Cổng Excel thật đang `Blocked` ở công cụ desktop từ 008 | Thử lại sớm ở T01; không qua được thì ghi `Blocked` kèm lỗi chính xác, không chuyển việc kiểm cho người dùng |

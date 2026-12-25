# Contract bổ sung 006B: quyền đọc giá trị, gói gửi AI, phản hồi AI

Bổ sung cho [data-profile.md](data-profile.md) và [data-profile-a2.md](data-profile-a2.md). Chuỗi tiếng Việt là nguyên văn.

## 1. Quyền đọc giá trị (theo phiên và workbook)

- Trạng thái trong store: `valueAccess` là `"none"` (mặc định) hoặc `"granted"`. Không lưu ra đĩa, không ghi vào workbook, không vào Spec/Record.
- Về `"none"` khi: người dùng thu hồi; nạp/bind nguồn mới; đổi workbook; phiên đóng hoặc hết hạn; phiên mới (không thừa hưởng).
- `state` trả `valueAccess` và `qualityAdvice` (hoặc `null`).
- Khi `valueAccess = "none"`: không có lời gọi Codex nào của 006B; `qualityAdvice` bị xoá.

## 2. Route

| Route | Thân | Kết quả |
|---|---|---|
| `POST /api/assistant/value-access` | `{"granted": true \| false}` | `state` mới. Cấp quyền chỉ hợp lệ khi stage đã có `dataProfile`; ngược lại `409 AF_STAGE_INVALID` |
| `POST /api/assistant/quality-advice` | `{}` | Cần `valueAccess = "granted"` (ngược lại `409 AF_VALUE_ACCESS_REQUIRED`) và có `dataProfile` (ngược lại `409 AF_STAGE_INVALID`). Dùng slot Codex hiện có (bận: `429` như các route Codex khác). Thành công: `state` mới có `qualityAdvice` |

`AF_VALUE_ACCESS_REQUIRED` là mã lỗi mới duy nhất của 006B. Lỗi Codex ánh xạ như các route Codex hiện có (schema `500`, auth/unavailable `503`, rate limit `429`, timeout `504`, lỗi khác `502`); không trả hay log stderr, prompt, gói gửi.

## 3. Gói gửi (`qualityPayload` 1.0), do engine dựng

```json
{"schemaVersion": "1.0", "scope": "full | head | sample",
 "limits": {"maxRowsPerTable": 100, "headRows": 30, "maxCellChars": 256, "maxColumns": 200, "maxBytes": 524288},
 "truncatedByBudget": false,
 "tables": [{"name": "…", "rowCount": 0, "sentRows": 0, "header": ["…"],
             "columns": [ColumnProfile], "rows": [{"row": 1, "cells": ["…"]}]}],
 "findings": [{"id": "dq_…", "code": "…", "severity": "…", "tableName": "…", "column": "… | null",
               "count": 0, "total": 0, "sentence": "…"}]}
```

- Bảng theo thứ tự của `dataProfile.tables`. Chỉ `maxColumns` cột đầu (`header`, `columns`, `cells` cùng cắt).
- Chọn dòng cho mỗi bảng: danh sách chọn = `headRows` dòng đầu (hoặc tất cả nếu ít hơn), rồi các dòng `examples[].row` của các phát hiện thuộc bảng đó theo thứ tự `dataProfile.findings`, bỏ trùng, dừng khi đủ `maxRowsPerTable`. Dòng xuất ra sắp tăng dần theo `row`. `sentRows` = số dòng xuất ra.
- Mỗi ô là chuỗi gốc cắt ở `maxCellChars` ký tự.
- Kích thước = số byte UTF-8 của JSON gọn (`separators=(",", ":")`, `ensure_ascii=False`). Nếu vượt `maxBytes`: giảm hạn mức dòng mỗi bảng từng 1 (cắt từ CUỐI danh sách chọn, tức bỏ dòng ví dụ trước, dòng đầu sau) cho tới khi vừa hoặc hạn mức còn 1; đặt `truncatedByBudget = true`. Vẫn vượt khi hạn mức là 1: ném `REQUEST_LIMIT`.
- Không có: đường dẫn, tên file gốc, `tableId`, `snapshotHash`, token, binary.

## 4. Phản hồi AI (`qualityAdvice`), schema đóng

Codex trả đúng:

```json
{"summary": "…", "items": [{"findingId": "dq_…", "explanation": "…", "suggestion": "…", "question": "…"}]}
```

- Giới hạn: `summary` ≤ 800 ký tự; `items` ≤ 20; `explanation`, `suggestion` ≤ 600; `question` ≤ 300 (cho phép chuỗi rỗng). Mọi object `additionalProperties: false`.
- Server kiểm sau schema: mục có `findingId` không thuộc `dataProfile.findings` hiện tại bị LOẠI; mục trùng `findingId` chỉ giữ mục đầu. Không còn mục nào và `summary` rỗng: coi như không có lời khuyên.
- `state.qualityAdvice`:

```json
{"schemaVersion": "1.0", "profileHash": "sha256:…", "summary": "…",
 "items": [{"findingId": "…", "explanation": "…", "suggestion": "…", "question": "…"}],
 "dropped": 0,
 "sent": {"tables": [{"name": "…", "sentRows": 0}], "rows": 0, "bytes": 0, "truncatedByBudget": false}}
```

- `qualityAdvice` gắn với `profileHash`; `dataProfile` đổi hoặc mất thì `qualityAdvice` bị xoá.
- Lời khuyên AI không tạo approval, không sửa kế hoạch, không sửa dữ liệu, không vào Spec/Record, không tham gia hash nào. Không có đường code nào đọc `qualityAdvice` để ra quyết định.

## 5. Chuỗi giao diện

| Nơi | Nguyên văn |
|---|---|
| Câu hỏi quyền | `Cho phép AI đọc một phần giá trị để giải thích các phát hiện?` |
| Thông báo gửi gì | `Sẽ gửi qua Codex: hồ sơ cột, danh sách phát hiện và tối đa 100 dòng mỗi sheet do máy chọn (dòng đầu và dòng có vấn đề), mỗi ô tối đa 256 ký tự. Không gửi cả workbook, đường dẫn hay file.` |
| Nút cấp quyền | `Cho phép trong phiên này` |
| Nút thu hồi | `Thu hồi quyền` |
| Nút gọi AI | `Nhờ AI giải thích` |
| Sau khi gửi | `Đã gửi {rows} dòng từ {tables} sheet.` |
| Nhãn nội dung AI | `AI · chưa kiểm chứng` |
| Codex lỗi/vắng/sai schema | `Chưa có giải thích từ AI.` |
| Đang gọi | `Đang nhờ AI giải thích…` |

## 6. Nguyên văn sửa `AGENTS.md`

Đúng đoạn ở [data-profile.md](data-profile.md) §7, thêm thành một gạch đầu dòng ngay sau dòng bắt đầu bằng "- Excel Analyze may send only the submitted prompt" trong mục "Product boundaries". Không sửa dòng nào khác của `AGENTS.md`.

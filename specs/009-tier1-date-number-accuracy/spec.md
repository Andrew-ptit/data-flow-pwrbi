# Đặc tả 009A · Ngày và số đúng ngay từ bước Hiểu dữ liệu

**Cập nhật** 2026-12-06 · **Trạng thái** Đã chốt nghiệp vụ; NQ-D01 được duyệt 2026-12-06 · **Nền** [006 — Chất lượng dữ liệu](../006-data-quality-profile/spec.md), [007 — Hiểu dữ liệu](../007-understand-data-redesign/spec.md), [008 — Xử lý lỗi bằng AI](../008-ai-quality-resolution/spec.md) · **Triển khai** [Kế hoạch](plan.md) · **Bàn giao** [HANDOFF](HANDOFF.md) · **Bằng chứng** [Ma trận nghiệm thu](acceptance.md) · **Hoãn** [009B](DEFERRED-009B.md)

## 1. Vì sao có đợt này

Đo trên bộ dữ liệu FMCG công khai Meridian (310.000 giao dịch, để ngoài repo, không dùng làm fixture) cho thấy ba lỗi làm sai trực tiếp doanh thu và xu hướng theo tháng mà add-in chỉ báo "sai kiểu" và không sửa được:

| Lỗi | Số đo trên Meridian | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| Một cột `Date` lẫn ba cách viết: `2024-09-27` (294.300), `27/09/2024` (9.358), `09-27-2024` (6.342) | Gạch chéo: 5.744 ô có phần đầu > 12, 0 ô có phần giữa > 12, 3.614 ô mơ hồ. Gạch ngang: 0 / 3.835 / 2.507 | 15.700 giao dịch không có ngày |
| `Revenue_NGN` có 6.233 ô dạng chữ `₦33,892.56` | 186,9 triệu ₦ | Tổng doanh thu thiếu |
| `Region` có 24 cách viết cho 6 vùng (3.838 ô lệch) | — | Sửa tự động hiện đổi hết về chữ thường |

Đối chiếu code còn ba lỗi cùng nhóm: thứ tự ngày/tháng do AI chọn lúc lập kế hoạch, phát hiện không ghi bằng chứng thứ tự, và bộ sửa không nhận ngày/tháng một chữ số.

## 2. Quyết định nghiệp vụ

| ID | Quyết định | Trạng thái |
| --- | --- | --- |
| NQ-D01 | Mở rộng quyền ghi tại chỗ của 008 từ **một** quy tắc (ngày giờ) thành **ba** quy tắc đóng: ngày giờ, số đang ở dạng chữ, biến thể chữ hoa/khoảng trắng. Hai quy tắc mới là tất định, chạy tại máy, **không gọi Codex và không cần quyền đọc mẫu**. Giữ nguyên mọi chốt chặn của 008: một lần bấm cho đúng workbook, phiên bản nguồn và cột; chỉ ghi ô đã kiểm tại máy; permit một lần; kiểm nguồn trước ghi; đọc lại để xác minh; không Save. Quyết định này sửa một dòng trong `AGENTS.md` (mục Product boundaries, feature 008). | Đã duyệt 2026-12-06 |
| NQ-D02 | Thứ tự ngày/tháng của một cột chỉ được kết luận từ bằng chứng đếm trên toàn bộ ô đã đo, **theo từng dấu phân cách** (`/`, `-`, `.`). Có ô phần đầu > 12 và không ô nào phần giữa > 12: ngày trước. Ngược lại: tháng trước. Cả hai cùng có: mâu thuẫn. Không có ô nào > 12: chưa rõ. | Đã chốt |
| NQ-D03 | AI không được chọn thứ tự ngày/tháng. Kế hoạch đổi một cột chữ sang ngày phải dùng đúng thứ tự đã chứng minh; cột mâu thuẫn hoặc chưa rõ thì kế hoạch đó bị chặn, không âm thầm đọc theo mặc định. | Đã chốt |
| NQ-D04 | Thêm lựa chọn **Theo từng cách viết** trong ô chọn định dạng của 008. Chỉ hiện khi cột có từ hai cách viết trở lên và **mọi** cách viết đều đã chứng minh được thứ tự. Mặc định của AQ-D11 (`dd/MM/yyyy`) không đổi; add-in không tự chuyển sang lựa chọn này. Định dạng hiển thị sau khi ghi: `dd/mm/yyyy`. | Đã chốt |
| NQ-D05 | Số ở dạng chữ chỉ được đổi khi kiểu viết của cột đã chứng minh: kiểu A (`,` ngăn nghìn, `.` thập phân) hoặc kiểu B (`.` ngăn nghìn, `,` thập phân). Cột chỉ có ô mơ hồ (ví dụ toàn `1,250`) thì không sửa, chỉ báo. | Đã chốt |
| NQ-D06 | Biến thể chữ hoa/khoảng trắng được sửa về **cách viết phổ biến nhất** của nhóm (đã gộp khoảng trắng thừa), không đổi về chữ thường. Hòa số lượng thì lấy chuỗi nhỏ hơn theo thứ tự so sánh chuỗi, như phép đo hiện có. | Đã chốt |

## 3. Yêu cầu chức năng

**Phát hiện (tại máy, chỉ đọc)**

- **NQ-FR01** Phát hiện ngày của một cột mang `dateEvidence`: số ô ISO, và với mỗi dấu phân cách có mặt: `dayFirst` (phần đầu > 12), `monthFirst` (phần giữa > 12), `ambiguous`, `order` ∈ {`DMY`, `MDY`, `conflict`, `unknown`}. Áp dụng cho `DQ_DATE_AS_TEXT` và `DQ_MIXED_TYPE` trên cột ngày.
- **NQ-FR02** Cột chữ mà (ô ISO + ô ngày dạng chữ) ≥ 90% ô có giá trị và có ít nhất một ô không phải ISO thì sinh `DQ_DATE_AS_TEXT`. Hiện tại cột như vậy có thể không có cảnh báo nào.
- **NQ-FR03** Mã phát hiện mới `DQ_NUMBER_AS_TEXT`: ô khớp mẫu số có ký hiệu tiền tệ và/hoặc dấu ngăn nghìn. Sinh khi cột kiểu số có ô sai kiểu khớp mẫu, hoặc cột chữ có ≥ 90% ô có giá trị khớp mẫu. Mang `numberEvidence`: `style` ∈ {`A`, `B`, `conflict`, `unknown`} cùng số ô chứng minh từng kiểu và số ô mơ hồ. Mức 1.
- **NQ-FR04** Danh mục ký hiệu tiền tệ đóng: tiền tố `₦ $ € £ ¥ ₫`; hậu tố `₫`, `đ`, `VND`. Dấu âm đứng trước hoặc sau ký hiệu. Không nhận dạng ngoặc đơn kế toán trong đợt này.

**Sửa tại chỗ (phụ thuộc NQ-D01, trừ NQ-FR05–06)**

- **NQ-FR05** Bộ sửa ngày nhận ngày và tháng một hoặc hai chữ số, và thêm hai mẫu gạch ngang `dd-MM-yyyy`, `MM-dd-yyyy` (kèm biến thể giờ như các mẫu gạch chéo).
- **NQ-FR06** Lựa chọn `auto` theo NQ-D04: mỗi ô được đọc theo thứ tự đã chứng minh của dấu phân cách của chính nó; ô ISO đọc theo ISO. Ô không khớp cách viết nào được giữ nguyên và tính vào "cần xác minh".
- **NQ-FR07** Hành động `normalize-number`: ghi giá trị số cho đúng các ô khớp mẫu của `DQ_NUMBER_AS_TEXT` theo kiểu đã chứng minh; ô khác giữ nguyên. 0 lần gọi Codex.
- **NQ-FR08** Hành động `normalize-variants`: ghi cách viết chuẩn (NQ-D06) cho đúng các ô khác cách viết chuẩn của nhóm. 0 lần gọi Codex.
- **NQ-FR09** Cả ba hành động báo kết quả theo khuôn 008: số ô đã sửa, số ô cần xác minh, tối đa 10 địa chỉ ô ví dụ, rồi đo lại. Huy hiệu chỉ đổi sau khi đo lại xác nhận lỗi gốc đã hết (AQ-D08).

**Sửa trên bản sao lúc tính (không ghi workbook)**

- **NQ-FR10** `requiredFixes` của sửa `to_date` mang thêm `culture`: `en-GB` khi bằng chứng là `DMY`, `en-US` khi `MDY`. Chỉ đề xuất `to_date` khi cột có đúng một dấu phân cách là `/` và thứ tự đã chứng minh; mọi trường hợp khác `fixKind` là `none` và lời hướng dẫn chỉ tới việc sửa ở bước Hiểu dữ liệu. Câu mô tả sửa nêu đúng thứ tự đã chứng minh, không còn câu cố định "đọc ngày trước, tháng sau".
- **NQ-FR11** Sau khi Codex trả kế hoạch, máy kiểm mọi phép đổi sang kiểu ngày trên cột nguồn có `dateEvidence`: culture khác bằng chứng, hoặc cột có `order` là `conflict`/`unknown`, hoặc cột có nhiều cách viết thì từ chối kế hoạch với `AF_PLAN_INVALID` và thông báo nêu tên cột. Không có đường vượt qua.

## 4. Quy tắc bất biến

- **NQ-R01** Mọi số đếm và kết luận thứ tự đều tính tại máy trên toàn bộ ô đã đo; không số nào lấy từ AI.
- **NQ-R02** Hai hành động mới không gửi gì ra ngoài máy. Giá trị ô không được ghi vào log.
- **NQ-R03** Không nới bất kỳ chốt chặn nào của 008 (permit một lần, kiểm nguồn trước ghi, đọc lại, chặn phát lại, không Save, không xóa hàng).
- **NQ-R04** Cột không đủ bằng chứng thì không ghi ô nào và không đổi kiểu lúc tính.
- **NQ-R05** Không đổi `understandHash`, `snapshotHash`, `modelViewHash`. `profileHash` và `dataModelHash` đổi theo trường mới là có chủ đích; hợp đồng 006/007 được cập nhật cùng lượt.

## 5. Tiêu chí nghiệm thu

Fixture tổng hợp `F009A` (200 dòng, mô tả đầy đủ ở [HANDOFF §2](HANDOFF.md)). Giá trị kỳ vọng dưới đây được tính độc lập với code.

| ID | Tiêu chí |
| --- | --- |
| NQ-AC01 | `order_date`: `dateEvidence` = ISO 180; `/` → dayFirst 7, monthFirst 0, ambiguous 5, `DMY`; `-` → 0, 5, 3, `MDY`. |
| NQ-AC02 | `ship_date` (có cả `25/01/2024` và `01/25/2024`): `/` → `conflict`. `due_date` (10 ô `03/05/2024`): `/` → `unknown`. Cả hai: không có lựa chọn `auto`, `to_date` là `none`, 0 ô được ghi. |
| NQ-AC03 | Chọn `auto` cho `order_date`: 200 ô được ghi thành ngày thật, 0 ô cần xác minh; `27/09/2024` và `09-27-2024` cùng ra 27 tháng 9 năm 2024; `03/05/2024` ra 3 tháng 5; `04-06-2024` ra 6 tháng 4. Đo lại: cảnh báo hết. |
| NQ-AC04 | Ô `5/3/2024` trong cột đã chứng minh `DMY` được ghi thành 5 tháng 3 năm 2024. |
| NQ-AC05 | `revenue`: `DQ_NUMBER_AS_TEXT` đếm 10 ô, kiểu `A`. Sau `normalize-number`: 10 ô được ghi, tổng cột = 26.199,50; `₦-2,500.50` thành −2500,5 và `-₦300` thành −300. 0 lần gọi Codex. |
| NQ-AC06 | `amount_vn`: 200 ô, kiểu `B`; sau sửa tổng cột = 150.200.060. `qty_amb` (toàn `1,250`): `unknown`, không có nút sửa, 0 ô được ghi. |
| NQ-AC07 | `region`: 25 ô biến thể. Sau `normalize-variants`: 25 ô được ghi, cột còn đúng hai giá trị `Lagos` và `North`. |
| NQ-AC08 | Kế hoạch đổi `order_date` sang ngày bằng bất kỳ culture nào: bị từ chối `AF_PLAN_INVALID` (nhiều cách viết). Kế hoạch đổi cột chỉ có `/` đã chứng minh `DMY` bằng `en-US`: bị từ chối; bằng `en-GB`: được nhận và `fixUsage` là `applied`. |
| NQ-AC09 | Phục hồi: nguồn đổi trước khi ghi → 0 ô ghi, yêu cầu đo lại; phát lại permit → bị chặn; mất phản hồi sau ghi → `Chưa xác minh được kết quả ghi`, Đề bài yêu cầu đọc lại nguồn. Áp dụng cho cả hai hành động mới. |
| NQ-AC10 | `py tools/run_checks.py fast` đạt; 12 script task-pane đều chạy; hành trình Excel thật chạy hoặc ghi `Blocked` kèm lỗi môi trường chính xác. |

## 6. Ngoài phạm vi

Giới hạn kích thước dữ liệu (64 MB, 100.000 dòng, 400.000 ô), năm mục của [009B](DEFERRED-009B.md), duyệt Tầng 1 trước Đề bài (010), thẻ quyết định nghiệp vụ (011), ngoặc đơn kế toán, số có ký hiệu phần trăm, ngày viết bằng tên tháng.

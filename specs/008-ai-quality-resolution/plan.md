# Kế hoạch triển khai xử lý lỗi dữ liệu bằng AI trong Excel

**Spec** [spec.md](spec.md) · **Nền** [007 — Hiểu dữ liệu](../007-understand-data-redesign/plan.md) · **Trạng thái** Đợt bổ sung 2026-11-29 đã chốt, chờ triển khai · **Bàn giao** [HANDOFF.md](HANDOFF.md)

**Mục tiêu** Một lần bấm sửa trực tiếp các ô đủ điều kiện của cột đang dùng, giữ các ô mơ hồ, đo lại và tự nhận dữ liệu đã lưu khi mở lại workbook.

Với lỗi trùng, thêm luồng xác nhận khóa nghiệp vụ, duyệt đúng danh sách xóa và chỉ xóa bản sao giống hệt trong vùng bảng được hỗ trợ.

**Kiến trúc** Codex chọn quy tắc giới hạn. Lớp nguồn tính tập ô đích và giá trị kỳ vọng tại máy từ toàn bộ dữ liệu. Coordinator giữ quyền ghi dùng một lần. Office.js sửa đúng tập ô, đọc lại và báo kết quả. Cùng bảng Excel hiện hữu là nguồn vận hành và nguồn sau khi mở lại.

**Công nghệ** Python 3.13 thư viện chuẩn, JSON Schema, JavaScript/Office.js và harness Excel tổng hợp. Giữ manifest và phiên bản phát hành hiện tại.

## 1. Hiện trạng và hướng triển khai

| Đang có | Sử dụng trong feature |
| --- | --- |
| `pbip_assistant/excel_addin/assistant_understand.js` dựng khối tóm tắt, chip rời, thẻ bảng, cảnh báo cột và giải thích theo finding. | Giữ thẻ, thao tác mở và thống kê; bỏ bốn dòng đầu và chip; đặt nút cạnh lỗi có quy tắc ghi. |
| `sources/assistant_session.py::quality_advice`, `assistant_quality_payload.py` và `adapters/codex/quality_advice.py` có grant, mẫu giới hạn, transport và schema tư vấn. | Dùng lại grant, mẫu và transport. Thêm hợp đồng cho quyết định chọn quy tắc. Giữ caller tư vấn hiện hành. |
| `assistant_data_model.py` phân cấp cảnh báo. `assistant_fix_usage.py` và planner 007 giữ phép sửa riêng theo ngữ cảnh bài toán. | Giữ nguyên định danh bảng, thay phiên bản nội dung rồi xây lại phép đo; không áp dụng lại quy tắc cho ô đã đúng kiểu. Đảm bảo pipeline hiện có giữ ô còn lỗi theo luồng cảnh báo. |
| `assistant_data_profile.py` chỉ sinh `DQ_DATE_AS_TEXT` khi cột được đo là chữ và ít nhất 90% giá trị đã điền khớp mẫu ngày. `taskpane_flow.js` chuyển số có định dạng ngày Excel thành giá trị đưa sang phép đo. | Dùng bằng chứng kiểu ô/định dạng native và kết quả phân loại để giữ cảnh báo theo AQ-R05. Đo lại từ native khi mở lại. Không dùng sự biến mất của riêng mã `DQ_DATE_AS_TEXT` làm bằng chứng đã sửa hết. |
| `taskpane_flow.js::flowReadOpenWorkbook` có nhánh Excel Table và usedRange. Luồng preparation đọc snapshot theo sheet và giữ `scannedReview` trước khi bàn giao cho Đề bài. | Map từ phạm vi đang được phân tích sang đúng bảng native, xác minh ID, toàn bộ header và vùng dữ liệu. Nếu không khớp chính xác thì chặn xóa và hiện lý do. Sau ghi, thay snapshot đã quét và đọc lại từ cùng workbook; không đưa bản `scannedReview` cũ sang Đề bài. |
| `sources/preparation/direct.py` và `excel_addin/preparation_bridge.js` có mẫu native ID, quyền một lần và đọc lại. | Dùng primitive phù hợp cho snapshot, đối chiếu và đọc lại. Lượt sửa cột dùng quyền riêng, không đi đường duyệt preparation hoặc Typed. |
| `AGENTS.md`, constitution, quy định trợ lý và 007 D2 đang giới hạn quyền ghi. | Trước code ghi, cập nhật hợp đồng chủ quản cho ngoại lệ tại chỗ. Nút cấp quyền cho thao tác cụ thể theo phạm vi mục 2. Các luồng hiện có giữ phương thức duyệt của chúng. |

## 2. Hợp đồng triển khai

| Bản ghi | Ràng buộc |
| --- | --- |
| `FindingRef` | `tableId`, `findingId`, `profileHash`, `dataVersion`. Lấy từ pane đang hiển thị. Server so sánh với phiên hiện hành; không thay stale bằng latest. |
| `RuleDecision` | Schema đóng. `needs_verification {reasonCode}` hoặc `select_rule {ruleId, evidenceRef}`, với `ruleId = normalize_datetime` ở bản đầu. `evidenceRef` trỏ tới định dạng đã xác nhận, gắn phiên bản nguồn. Model không trả tọa độ, giá trị thay thế, file path, truy vấn hay mã. |
| `RepairAttempt` | `attemptId`, khóa chống trùng, session, workbook/native sheet ID, nguồn bảng/phạm vi, cột, `FindingRef`, phiên bản grant, fingerprint trước sửa, digest kết quả dự kiến, tập địa chỉ hợp lệ, số ô dự kiến sửa/bỏ qua/còn lỗi. Grant và thao tác bấm chỉ cấp phạm vi một lần. Lượt ghi có TTL và được tiêu thụ một lần. |
| `VerifiedRepair` | `attemptId`, native sheet ID, fingerprint trước/sau, digest đọc lại, số ô đã sửa/còn lỗi, vị trí lỗi còn lại, `dataVersion` mới. Không sinh bản ghi verified từ phản hồi ghi riêng lẻ. Không lưu giá trị ô trong log. |
| `DuplicateDeletionProposal` | Native sheet/table ID, phiên bản và fingerprint nguồn, danh sách cột khóa đã xác nhận, thứ tự nguồn, dòng giữ/xóa theo nhóm, nhóm xung đột và digest kết quả dự kiến. Bản duyệt phải trỏ đúng fingerprint bản đề xuất đang hiển thị. |

Các route dưới `/api/assistant/quality/` gồm `repair/start` (kiểm quyền, chọn quy tắc ngày giờ, tính dự kiến), `repair/propose-delete` (tính đề xuất xóa tại máy), `repair/begin-write` (đọc lại native và tiêu thụ quyền), `repair/complete` (nhận kết quả đọc lại) và `repair/status` (phục hồi). Route chọn quy tắc thả khóa trạng thái trong khi chờ Codex để người dùng vẫn thu hồi quyền được, rồi kiểm lại quyền và phiên bản trước khi cấp lượt. Tính đề xuất xóa không chịu hạn mức Codex. Request nội bộ qua coordinator xác thực, chỉ gửi mẫu giới hạn lúc gọi Codex.

Trạng thái chính `requested → computing → ready_to_write → writing → verified`. `verified` ghi nhận `complete` hoặc `partial_expected` tùy còn lỗi. Sau khi quyền đã tiêu thụ, mất phản hồi hoặc sai kết quả chuyển `write_unknown`. Nếu đã có lần đọc lại native kiểm cả vùng ngoài đích rồi mất phản hồi, đối chiếu lại vùng đích và gửi lại biên nhận. Với lượt chưa có bằng chứng native đó, việc đọc riêng vùng đích chỉ cho biết nguồn có thay đổi hay không. Kết thúc lượt cũ, đo lại dữ liệu thực tế rồi cho phép thao tác mới. Không phát lại ghi và không có cam kết rollback.

**Phạm vi sửa tại Excel.** Dùng định danh workbook, native sheet và nguồn bảng đã gắn, kèm fingerprint ảnh chụp dữ liệu. Tạo danh sách các dải liên tiếp chỉ từ tập ô đủ điều kiện. Tách dải khi có ô phải giữ nguyên. Chỉ cập nhật giá trị và định dạng cần thiết trong các dải đó. Dừng nếu quyền, phiên bản, bảo vệ hoặc cấu hình không còn đúng. Phụ thuộc ngoài đích có tác dụng phụ chưa thiết lập được thì chặn trường hợp đó trước ghi. Đặt giới hạn kích thước/lượt ghi theo native API và trần capture hiện có. Đọc lại tập ô đích và phần ngoài phạm vi trong ảnh chụp được hỗ trợ; chỉ cập nhật trạng thái sau khi kiểm khớp. Thiếu bằng chứng về bảo toàn nguồn liên quan thì không cấp quyền.

**Tự nhận khi mở lại.** Đọc native workbook hiện hành qua luồng nguồn sẵn có. Dùng dữ liệu đã sửa trong cùng sheet và table identity, xây hash và hồ sơ mới. Dữ liệu thật trong Excel là nguồn chuẩn, nên không cần map sang sheet kết quả, lưu riêng bản sửa hoặc phát lại quyết định AI. Dữ liệu trên đĩa phụ thuộc Save/AutoSave của Excel. Khi còn một lượt ghi chưa rõ, hủy hiệu lực các dẫn xuất phụ thuộc, yêu cầu quét lại bản thật; phiên mới hủy authority cũ.

**Xóa bản sao đã duyệt.** Dùng luồng duyệt gắn đúng phiên bản đề xuất. Giữ thẩm quyền xóa riêng với quyền sửa ô một lần bấm, kiểm lại khóa, thứ tự và fingerprint trước khi tiêu thụ. Nếu AI gợi ý khóa thì vẫn áp dụng grant và giới hạn mẫu. Có thể chọn khóa thủ công. Phép nhóm/so sánh, vị trí cần xóa và kết quả dự kiến được tính hoàn toàn tại máy. Đường ghi ban đầu dùng hàng của Excel Table có định danh và phạm vi được xác minh. Xác nhận trên fixture rằng phép xóa native bảo toàn dữ liệu ngoài bảng và phụ thuộc được hỗ trợ. Dữ liệu dạng range và trường hợp không chứng minh được tác động ở trạng thái chặn. Không dùng lệnh xóa cả hàng worksheet. Đọc lại số hàng và thứ tự giá trị, giữ nhóm xung đột, rồi đo lại hoặc đưa vào `write_unknown`.

## 3. Giai đoạn triển khai và tiêu chí qua cổng

### Giai đoạn 0 · Hợp đồng và readiness Excel

- [ ] Cập nhật `docs/current/ASSISTANT_FLOW_SPEC.md`, phần Product boundaries trong `AGENTS.md` và constitution dẫn xuất, ghi nhận quyền sửa cột một lần bấm theo AQ-D01–03 và quyền xóa dòng theo đúng bản duyệt AQ-D04. Hợp đồng nêu ranh giới hai quyền, điều kiện đủ, thời điểm bắt đầu ghi và phân biệt sửa một phần có chủ đích với lỗi ghi.
- [ ] Dùng fixture tổng hợp để xác nhận Excel đọc được giá trị/kiểu/định dạng, bản đồ tọa độ, hệ ngày 1900/1904 và điều kiện bảo vệ đích. Xác nhận có thể kiểm phạm vi/cấu trúc bị ảnh hưởng khi ghi tại chỗ. Ca runtime không hỗ trợ dừng trước ghi và có mã lý do.
- [ ] Chuẩn bị fixture chuẩn cho 8 bảng/3 lỗi, 5.199 ô hợp lệ và 1 ô mơ hồ, ô đã đúng kiểu và trống, định dạng không xác nhận, mã trùng, tham chiếu sai và mất phản hồi. Ghim kiểu, giá trị, địa chỉ, phạm vi không đổi và số đếm kỳ vọng bằng dữ liệu độc lập.

**Qua cổng khi** hợp đồng cho phép bổ sung đường ghi tại chỗ và đã xác định vùng native có thể bảo vệ. Nếu thiếu môi trường hoặc hợp đồng, giai đoạn 1–2 tiếp tục trong phạm vi không ghi.

### Giai đoạn 1 · Giao diện theo lỗi

- [ ] Viết ca đỏ trong `tests/taskpane/taskpane_assistant_understand.js` cho 0/1/2 thẻ, bỏ khối/chip, nút theo lỗi, khai báo định dạng, giữ thống kê, trạng thái quyền và panel 360px.
- [ ] Sửa `assistant_understand.js`, `taskpane.html`, `taskpane.css` trong `pbip_assistant/excel_addin/`. Hiển thị sheet/cột đích trước khi bấm. Chuyển disclosure đến gần thao tác; giữ thông tin số dòng đã gửi và thu hồi quyền. Trạng thái **Đã sửa một phần** hiển thị số đếm và vị trí còn lỗi.
- [ ] Chạy `node tests/taskpane/taskpane_assistant_understand.js` và `py -m unittest tests.taskpane.test_taskpane_js -v`.

**Qua cổng khi** AQ-AC01 đạt ở task pane mô phỏng.

### Giai đoạn 2 · Danh mục sửa, AI và ánh xạ ô

- [ ] Viết ca đỏ trong test engine và payload cho ngày thuần/đã đúng kiểu/trống, 1900/1904, định dạng và thứ tự ngày, ngày lỗi, nguồn trộn, tập ô không liên tiếp, không có ô hợp lệ, schema/ID/bằng chứng sai và sample bị giới hạn. Fixture 5.199 + 1 phải có đúng tập ghi và không gom dải qua ô còn lỗi.
- [ ] Tạo engine cục bộ trong `pbip_assistant/sources/assistant_quality_repair.py`. Dựng tập giá trị kỳ vọng và danh mục giữ nguyên. Thêm schema quyết định vào `pbip_assistant/schemas/` qua `core.resources` và adapter trong `adapters/codex/`. Dùng lại primitive payload giới hạn của `assistant_quality_payload.py`. Mã tra cứu ngoài danh mục ghi, xóa trùng dùng batch riêng ở giai đoạn 3.
- [ ] Chạy ca unit mới và `py -m unittest tests.unit.test_assistant_quality_payload tests.unit.test_codex_quality_advice tests.unit.test_assistant_quality_regressions -v`.

**Qua cổng khi** AQ-AC02 và AQ-AC03 đạt ở engine, AQ-AC04 đạt ở lớp payload và schema.

### Giai đoạn 3 · Ghi tại cột, đọc lại và phục hồi

- [ ] Viết ca đỏ API/Office.js cho đổi workbook, sheet/cột hoặc nguồn trước ghi, grant thu hồi, bảo vệ công thức/vùng gộp, bấm đúp, sai tập ghi, ghi vật lý một phần và mất phản hồi sau khi Excel ghi.
- [ ] Nối `coordinator/server.py`, authority trong owner phiên assistant, `excel_addin/taskpane_flow.js` và primitive của `preparation_bridge.js`. Ghi trong phạm vi mục 2; đối chiếu read-back gồm ô đích và ảnh chụp ngoài phạm vi. Trạng thái recovery xác minh bản thực tế và không tự ghi tiếp.
- [ ] Chạy ca API/JS mới và `py -m unittest tests.integration.test_assistant_value_access_api tests.integration.test_assistant_flow_api tests.integration.test_preparation_direct -v`. Kiểm các hợp đồng ghi hiện hành.

**Qua cổng khi** AQ-AC02, AQ-AC04 và AQ-AC05 đạt ở HTTP và mô phỏng Office.js; xác minh cùng native sheet, không đổi số sheet hoặc kích thước bảng.

**Batch xóa dòng trùng**, chạy sau khi quyền một lần và phục hồi đã có ở giai đoạn 3.

- [ ] Viết ca đỏ cho P100/P200, cùng fixture ở usedRange, nhiều Excel Table trên cùng sheet, ID bảng không khớp dù tên giống, cột đầu lặp hợp lệ, khóa ở cột khác, khóa ghép, khóa thiếu, cùng khóa khác đúng một thuộc tính, ba dòng có hai giống và một khác, hủy xóa, thay đổi/đổi thứ tự sau duyệt và phụ thuộc ngoài vùng bảng.
- [ ] Thêm màn hình xác nhận khóa và xác nhận danh sách xóa ở `assistant_understand.js`. Tính danh sách xóa tại owner cục bộ, ràng buộc quyền theo bản duyệt hiện hành. Dùng primitive Excel Table phù hợp trong `preparation_bridge.js`, kiểm lại trước ghi và đọc lại sau ghi. Nếu phải chia thành nhiều nhóm hàng, lập thứ tự ghi ổn định từ cuối bảng lên để chỉ số chưa xử lý không bị dịch.
- [ ] Chạy unit, contract HTTP và task pane của batch cùng `node tests/taskpane/taskpane_assistant_understand.js`. Qua cổng AQ-AC07 khi mock xác nhận chỉ xóa P100 thứ hai, giữ hai P200, phủ đúng quyền/hủy/stale và phục hồi. Qua cổng native ở giai đoạn 5.

### Giai đoạn 4 · Đề bài và mở lại workbook

- [ ] Viết ca đỏ cho hai lần sửa trong cùng cột, 1 ô còn lỗi khi cảnh báo ban đầu biến mất, quay từ Đề bài, nguồn đổi bằng tay sau khi sửa, hết hạn kế hoạch, gắn phiên mới, reopen có 1 ô còn lỗi và reopen khi bỏ lưu. Thêm ca chuyển bước giữa lượt ghi và chống dùng lại `scannedReview` cũ.
- [ ] Xây lại hồ sơ, nguồn hiệu lực và các dẫn xuất với identity bảng hiện hữu. Vô hiệu hóa phạm vi, quan hệ, kế hoạch và kết quả phụ thuộc phiên bản trước. Khi ghi chưa xác minh, chặn sử dụng kế hoạch cũ; sau khi đo lại mới mở tác vụ phụ thuộc. Quét khi mở lại đọc workbook thật và grant phiên mới mặc định chưa cấp.
- [ ] Chạy `node tests/taskpane/taskpane_assistant_journey.js` và `py -m unittest tests.integration.test_assistant_scope_journey tests.integration.test_assistant_data_model_api -v` cùng ca mới.

**Qua cổng khi** AQ-AC06 đạt ở hành trình mô phỏng; ca lưu/mở lại được kiểm native ở giai đoạn 5.

### Giai đoạn 5 · Kiểm chứng Excel thật

- [ ] Mở rộng `tools/live_excel_gate.py` và fixture/driver dưới `tests/live/`. Chỉ dùng workbook tổng hợp có marker đúng run ID. Chạy **Nguồn → Hiểu dữ liệu → xử lý lỗi → đọc lại cùng sheet → Đề bài → lưu và mở lại → quét phiên mới**. Kiểm cả sửa cột toàn phần, một phần đúng dự kiến, xóa dòng trùng đã duyệt, hủy xóa, lỗi ghi, bỏ lưu và nguồn đổi. Với xóa dòng, kiểm số hàng, thứ tự còn lại và fingerprint ngoài bảng.
- [ ] Chạy `py tools/run_checks.py fast`, `py tools/run_checks.py runtime` và `py -m unittest discover -s tests -v`. Bảo toàn required-case guard và các ca task pane.
- [ ] Kiểm Codex thật riêng với harness quyết định giả. Khi có opt-in, đặt `$env:PQPC_LIVE_CODEX='1'` rồi chạy `py tools/run_checks.py codex` sau khi suite có ca feature. Ghi riêng bằng chứng AI và bằng chứng native Excel.
- [ ] Ghi revision, command, tầng kiểm, pass/fail/skip, thời gian, mã lỗi, số ô mục tiêu/đã sửa/còn lại, fingerprint toàn bảng trước/sau và fingerprint ngoài đích. Thiếu Excel/Codex/auth/UI ghi Blocked/Not run. Cập nhật `docs/current/CURRENT_STATUS.md` theo bằng chứng.

**Qua cổng khi** AQ-AC01 đến AQ-AC07 có bằng chứng đúng tầng. Mỗi giai đoạn thực hiện test đỏ, sửa phạm vi nhỏ nhất, test xanh và review hành trình bị ảnh hưởng.

## 4. Truy vết

| Yêu cầu | Giai đoạn | Bằng chứng |
| --- | --- | --- |
| AQ-FR01–02 | 1, 3, 4, 5 | AQ-AC01; đúng thẻ, đúng đích và điều hướng |
| AQ-FR03–05 | 0, 2, 3, 5 | AQ-AC02, AQ-AC03 và AQ-AC04; payload giới hạn, định dạng và tập ô |
| AQ-FR06, AQ-FR08 | 0, 3, 5 | AQ-AC02, AQ-AC04 và AQ-AC05; quyền một lần, kiểm toàn vẹn và phục hồi |
| AQ-FR07, AQ-FR09 | 1, 3, 4, 5 | AQ-AC03, AQ-AC05 và AQ-AC06; dùng dữ liệu mới, còn lỗi, mở lại |
| AQ-FR10 | 0, 3, 4, 5 | AQ-AC07; khóa đã xác nhận, duyệt/hủy, P100/P200, bảo toàn ngoài bảng |
| AQ-FR11 | AQ-T08, AQ-T12 | AQ-AC08; một Table mỗi CSV, receipt `tables`, bỏ qua tiêu đề không tương thích |
| AQ-FR12 | AQ-T09, AQ-T12 | AQ-AC09; route `precheck` chỉ đọc, 5 trạng thái, **Đo lại dữ liệu** tại cảnh báo |
| AQ-FR13 | AQ-T10, AQ-T12 | AQ-AC10; số đếm 4/1/2, P300 nhóm trộn, route `cancel` |
| AQ-FR14 | AQ-T11, AQ-T12 | AQ-AC11; tiến độ tại chỗ, `repairOutcome` theo cột cảnh báo gốc, biên nhận theo phiên đo |

Ưu tiên review các ca ô phải giữ nằm giữa hai dải ghi, công thức/phụ thuộc ngoài phạm vi, workbook đổi ngay trước khi ghi, lỗi giữa các dải và mở lại khi workbook chưa lưu. Các giai đoạn 0–5 mô tả kế hoạch nền. Xem [bằng chứng nền](acceptance.md) trước khi tiếp tục.

## 5. Đợt bổ sung 2026-11-29

Thực hiện theo thứ tự dưới đây. Mỗi mục bắt đầu bằng ca tái hiện, chạy kiểm tra theo phạm vi, rồi kiểm luồng thành công và phục hồi bị ảnh hưởng. Ca kiểm, trách nhiệm từng file và các điểm cần đối chiếu nằm trong [bàn giao](HANDOFF.md).

| Mã việc | Phụ thuộc | Kết quả cần giao | Cổng |
| --- | --- | --- | --- |
| AQ-T08 | Chốt nghiệp vụ | Nhập CSV thành Table đúng vùng. Package/receipt ràng buộc kết quả cấu trúc, đọc lại dữ liệu và Table trước khi báo thành công. | AQ-AC08 |
| AQ-T09 | Có fixture Table từ AQ-T08 hoặc fixture native hiện hữu | Kiểm chỉ đọc trước form xác nhận khóa, lý do riêng, đo lại trong ngữ cảnh và khóa đề xuất dạng gọn. | AQ-AC09 |
| AQ-T10 | AQ-T09 | Hiện bốn nhóm số đếm, dòng giữ/xóa và bước duyệt chính xác. Khóa đổi/hủy phải hủy quyền dùng đề xuất tương ứng. | AQ-AC10 |
| AQ-T11 | AQ-T09–10 | Tiến độ/kết quả tại cảnh báo, đọc lại rồi đo mới, phân biệt kết quả lượt ghi với lỗi gốc còn lại. Bảo toàn luồng sửa ngày giờ và phục hồi. | AQ-AC11, AQ-AC02–06 |
| AQ-T12 | AQ-T08–11 | Hồi quy đầy đủ và luồng Excel thật trên workbook tổng hợp, cập nhật bằng chứng theo tầng. | AQ-AC12, AQ-AC01–11 |

Chi tiết luồng, hợp đồng route `quality/repair/precheck`, receipt Table, chữ hiển thị và ca kiểm từng task nằm ở [HANDOFF.md](HANDOFF.md) §2–§7. Mốc tiếp theo là **AQ-T08**, đồng thời chạy readiness của Excel thật để nhận diện sớm cổng môi trường. Không dùng kết quả đợt trước để đánh dấu đạt các yêu cầu mới.

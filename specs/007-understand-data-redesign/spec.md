# Feature specification: thiết kế lại bước Hiểu dữ liệu và chuyển câu hỏi quan hệ sang bước Đề bài

**Feature**: `007-understand-data-redesign`. **Created**: 2026-11-24 (Asia/Saigon).
**Status**: Chủ repo duyệt spec, plan và tasks ngày 2026-11-24 và cho triển khai (mục 2). Tài liệu này không phải bằng chứng tính năng đã có; bằng chứng nằm ở [acceptance.md](acceptance.md).
**Nền**: nhánh `feature/006-data-quality-profile` (004, 005, 006 đã có trên nhánh; chưa merge vào `main`).
**Input**: bản nháp "Bước Hiểu dữ liệu (Reqwise taskpane)" của chủ repo; phản biện và các quyết định trong trao đổi 2026-11-24; mockup tĩnh `.superpowers/brainstorm/1590-1795275786/content/understand-flow-v5.html` (dữ liệu giả, không kết nối Excel/AI).
**ID**: `UD*` (yêu cầu), `US*` (kịch bản), `UC*` (tiêu chí) là alias feature-local. Task `T700+`. Không cấp lại ID của tài liệu khác.
**Git**: không reset/stash/checkout toàn repo; không đổi release metadata.
**Kế hoạch**: [plan.md](plan.md), [tasks.md](tasks.md) (T700–T733), [acceptance.md](acceptance.md).

## 0. Mục tiêu

Đích cuối của sản phẩm là dashboard Supply Chain trong Power BI để theo dõi số liệu. Feature này là **giai đoạn 1**: hoàn thiện luồng `1. Nguồn → 2. Hiểu dữ liệu → 3. Đề bài` trong Excel và lưu lại những gì giai đoạn 2 (sinh model/biểu đồ Power BI, spec riêng) sẽ cần.

| # | Sau feature này |
|---|---|
| G1 | Bước 2 chỉ để xem. Dữ liệu ổn thì người dùng đi qua bằng một nút `Tiếp tục`; không phải xác nhận quan hệ. |
| G2 | Mọi con số ở bước 2 được đo trên toàn bộ dòng. Một bảng quá tải khi tìm khoá không kéo các bảng khác về mẫu 20 dòng. |
| G3 | Cảnh báo nằm ngay trên cột liên quan, có mức độ và cách xử lý; không khoá nút `Tiếp tục`. |
| G4 | Quan hệ được hỏi ở bước 3, chỉ những quan hệ bài toán cần, kể cả đường đi qua bảng trung gian. |
| G5 | Quan hệ đã xác nhận, định nghĩa chỉ số và các bước sửa định dạng được giữ trong phiên theo hình dạng dùng lại được cho Power BI. |

## 1. Vấn đề hiện tại (đọc code ngày 2026-11-24 trên `feature/006-data-quality-profile`)

| # | Hiện trạng | Hệ quả |
|---|---|---|
| P1 | `assistant_keys._candidate_keys` thử tổ hợp tới `MAX_COMPOSITE_KEY_COLUMNS = 16` cột dưới trần `MAX_KEY_ROW_EVALUATIONS = 5_000_000`. Một bảng không có khoá gọn ném giới hạn; `understand()` trả `AF_UNDERSTAND_LIMIT` và task pane nạp lại **mọi bảng** ở `discover` (20 dòng) | Tỉ lệ khớp, khoá, quan hệ của cả bộ dữ liệu bị đo trên mẫu. Tính tay: 5.200 dòng × 10 cột vượt trần ở tổ hợp 4 cột. Đo ở T700 trên bộ 8 bảng của chủ repo (286.900 ô): bảng 6.000 dòng × 8 cột chạm giới hạn này sau khoảng 8 giây. Server có giữ hồ sơ toàn bộ (006 DQ06), nhưng `taskpane_flow.js::preparationBusinessHandoff` gọi lại `POST /api/assistant/session` trước lần nạp mẫu, `reset()` xoá bản đang giữ, nên màn hình vẫn hiện số đo trên 20 dòng |
| P2 | `_join_columns` chỉ ghép cột trùng tên; phía đích chỉ cần có tên kiểu định danh, không bắt buộc duy nhất. 005 tách nhóm ở tầng hiển thị nhưng vẫn liệt kê ứng viên yếu | Danh sách có quan hệ fact ↔ fact; số đếm "ứng viên yếu" gây nhiễu |
| P3 | `structural_roles` chỉ chọn một bảng fact (bảng nhiều dòng nhất) | Bộ dữ liệu có nhiều bảng sự kiện không được phân loại đúng |
| P4 | Quan hệ chỉ được tra theo cặp bảng trực tiếp | Hai bảng nối được qua bảng trung gian vẫn bị coi là không có quan hệ |
| P5 | Bước 2 hỏi `Đúng` / `Sai, không được nối` / `Chưa chắc` khi chưa có đề bài (005 R10) | Người dùng xác nhận mà chưa thấy tác dụng |
| P6 | Danh sách bảng, bảng hồ sơ cột và danh sách phát hiện nằm ở ba khu riêng (004 H06, 006 DQ07) | Người dùng tự đối chiếu giữa ba nơi |
| P7 | Hệ thống chỉ biết kế hoạch dùng bảng/cột nào sau khi Codex trả kế hoạch (`joinUsage`, `planUsage`) | Không hỏi được quan hệ có ngữ cảnh trước khi lập kế hoạch |
| P8 | Quyền đọc giá trị (006B) chỉ được hỏi khi người dùng bấm nút ở khối chất lượng | Người dùng không được hỏi ngay sau khi nhập nguồn |
| P9 | Module `powerbi` chỉ đọc (`ARCHITECTURE.md`: "Read-only"); `planning.py` có khuôn `KpiDefinition` và `SUPPORTED_OPERATIONS = {measure.add, query.add, visual.add, visual.rebind}` nhưng chưa sinh TMDL/PBIR; không có thao tác relationship | Kết quả của bước 2–3 chưa có nơi nhận ở phía Power BI |

Ràng buộc đã kiểm: `understand`, `understandHash`, `snapshotHash`, id câu hỏi và golden WL1–WL7 được ghim bởi test (005 §1). `dataProfile` 1.1 có schema đóng và fixture ghim (006).

## 2. Quyết định của chủ repo (2026-11-24)

| # | Quyết định |
|---|---|
| D1 | Bước 2 không còn xác nhận quan hệ. Quan hệ được hỏi ở bước 3, chỉ những quan hệ bài toán cần. |
| D2 | Lỗi định dạng không khoá nút `Tiếp tục`. Máy tự sửa trên bản sao lúc tính đúng ba loại: chữ → ngày, cắt khoảng trắng + đổi về chữ thường, loại dòng trống mã. Chuyển ngày giờ dạng chữ không tự động; người dùng sửa ở bước Nguồn. Dữ liệu gốc không đổi. |
| D3 | Dò quan hệ theo tên cột như Autodetect của Power BI, bắt buộc phía đích là khoá duy nhất; không đủ tin cậy thì không hiển thị; luôn có đường chọn cột bằng tay. |
| D4 | Khi hai bảng không nối thẳng được, máy tìm đường qua bảng trung gian. |
| D5 | Khi có hai đường tự dò được cho cùng cặp bảng, máy không tự chọn mà hỏi người dùng. |
| D6 | Bước 3 dùng hai lần gọi AI: lần 1 xác định bài toán dùng bảng/cột nào; lần 2 lập kế hoạch. |
| D7 | Giữ nguyên các kết quả mẫu đã ghim; phần đo mới được xây bên cạnh dưới dạng dẫn xuất. |
| D8 | Hỏi quyền cho AI đọc giá trị ngay sau khi quét nguồn; phải trả lời mới sang bước 2. Cho phép không có nghĩa là gửi ngay. |
| D9 | Bỏ hẳn sơ đồ quan hệ và cửa sổ `Mở rộng` khỏi sản phẩm: gỡ cả giao diện, code, asset và test ngay trong feature này, không tách việc riêng. |
| D10 | Đích cuối là dashboard Supply Chain trong Power BI. Feature này là giai đoạn 1; sinh model/biểu đồ là giai đoạn 2, spec riêng. |
| D11 | Duyệt nguyên văn sửa `AGENTS.md` cho lần gọi AI thứ nhất (mục 12). File được sửa ở task mở đầu phần E, trước mọi code của phần đó. |
| D12 | Task đầu tiên T700 đo trước khi code vì sao bộ 8 bảng rơi về mẫu 20 dòng. Thời gian của lần gọi AI thứ nhất do chủ repo tự đo sau bằng Codex thật; trong feature ghi `Not run`. |
| D13 | Quan hệ đã xác nhận và các bước sửa bắt buộc được đưa vào `requestHash` của riêng các phiên đi qua lần gọi AI thứ nhất; đổi câu trả lời thì kế hoạch tự mất hiệu lực. |
| D14 | Trong flow tester: gỡ C4, C5, F1–F8, H4 và thay bằng ca kiểm bước 2 mới; viết lại C3, H3 và phần liên quan của D2, H6, H7 theo bước 3. |
| D15 | Với phiên đi qua lần gọi AI thứ nhất, planner nhận quan hệ và loại bảng từ bộ đo mới (`dataModel`) thay cho bộ đo cũ. Phiên khác giữ nguyên. Nếu T700 thấy vướng test đang ghim nội dung gửi planner thì giữ bộ đo cũ và báo chủ repo. |
| D16 | Chủ repo duyệt xoá tài liệu điều phối đã xong và rác cục bộ theo [plan.md](plan.md) §2.4 (2026-11-24). |

## 3. Phạm vi

**Trong phạm vi**

- Khung nhìn dẫn xuất mới `dataModel` do server tính: khoá và grain từng bảng, loại bảng, quan hệ theo khoá, đường nối qua bảng trung gian, phạm vi đo từng bảng.
- Bước 1: hộp hỏi quyền đọc giá trị sau khi quét.
- Bước 2: khối tóm tắt, thẻ bảng mở rộng được, danh sách cột dọc có cảnh báo tại chỗ, chế độ `Thống kê chi tiết`, sửa grain khi chưa rõ, thanh hành động cố định.
- Bổ sung danh mục phát hiện của 006 và mức hiển thị ba bậc.
- Bước 3: lần gọi AI thứ nhất, câu hỏi quan hệ có ngữ cảnh, đường qua bảng trung gian, chọn giữa hai đường, chọn cột bằng tay, cảnh báo liên quan, lưu câu trả lời trong phiên.
- Bản ghi `powerBiHandoff` giữ trong phiên (mục 7).
- Gỡ sơ đồ quan hệ và hộp thoại `Mở rộng` của 004–005: giao diện, script, asset, route asset và test (phần G).
- Sửa `AGENTS.md` và owner docs cho luồng gửi mới của lần gọi AI thứ nhất, trước mọi code của phần đó.

**Ngoài phạm vi**

- Sinh TMDL/DAX/Power Query/PBIR, ghi vào PBIP, mọi thay đổi module `powerbi` (giai đoạn 2).
- Sửa `assistant_keys.py`, `assistant_roles.py`, `build_understand`, `_questions`, `_HASH_BASIS`, golden WL1–WL7, schema và fixture `dataProfile` hiện có.
- Đổi nội dung planner Codex nhận ở phiên không có `problemScope` (mọi fixture và golden hiện có): các phiên đó vẫn đọc `understand` như hiện tại.
- Sửa ô dữ liệu nguồn; người dùng tự thêm quy tắc kiểm tra; công cụ thiết kế model đầy đủ.
- Đổi contract/schema `modelView` (kể cả trường `wireState` mà `joinUsage` đang dùng).
- Typed, Problem Chain, Advanced M, bước Nguồn của 003 ngoài hộp hỏi quyền; manifest, version, dependency.

## 4. User Scenarios & Testing

Fixture tổng hợp `ud-supply` (mục 8) dùng cho mọi kịch bản; đáp án viết tay, không import module đang test.

### US1 — Đo đúng trên toàn bộ dữ liệu (P1)

- **US01** Bộ `ud-supply` có `ton_kho` vượt giới hạn tìm khoá: `ton_kho` có grain `unknown`; mọi bảng khác có khoá, tỉ lệ khớp và hồ sơ cột đo trên toàn bộ dòng, kể cả khi bộ đo cũ buộc task pane nạp lại mẫu để có stage `understood` (UD04).
- **US02** Trong khi quét, task pane hiện tiến độ theo sheet (`Đang quét sheet {i}/{n}: {tên}`, chuỗi hiện có của bước Nguồn), rồi `Đang đo cấu trúc dữ liệu…` trong lúc chờ server.
- **US03** Vượt trần 400.000 ô: phạm vi đo theo 006 DQ04 (`head`), mọi tỉ lệ có nhãn ước lượng, không có câu kết luận "không có lỗi".

### US2 — Hỏi quyền sau khi nhập nguồn (P1)

- **US04** Quét và đo xong, bước Nguồn hiện hộp hỏi quyền; hai tab bước sau và các nút chọn nguồn bị khoá cho tới khi trả lời.
- **US05** `Cho phép`: sang bước 2, `valueAccess` được cấp, **không** có request Codex nào. `Không cho phép`: sang bước 2, mọi số đo local vẫn đủ.
- **US06** Chưa cấp quyền mà bấm `Nhờ AI giải thích`: hỏi lại quyền. Đã cấp: gọi ngay. `Thu hồi quyền` xoá nội dung AI.

### US3 — Bước 2 chỉ để xem (P1)

- **US07** Với `ud-supply`, từ bước 2 sang bước 3 bằng đúng một thao tác `Tiếp tục`, kể cả khi còn cảnh báo mức `Cần xử lý`.
- **US08** Không có nút trả lời quan hệ, không có số đếm "ứng viên yếu", không có nút `Sơ đồ`/`Mở rộng`.
- **US09** Mỗi thẻ bảng hiện tên, loại, số dòng · số cột, câu grain, huy hiệu mức cao nhất kèm số lượng. Thẻ có mức `Cần xử lý` có viền và đứng trên cùng.
- **US10** Mở thẻ: mỗi cột một dòng với kiểu, kiểu gợi ý, thống kê một dòng, huy hiệu khoá, huy hiệu cảnh báo. Bấm huy hiệu hiện thông báo và cách xử lý. Chuyển được sang `Thống kê chi tiết` (lưới sáu cột của 006).
- **US11** Bấm chip ở khối tóm tắt: mở đúng thẻ, cuộn tới đúng cột.
- **US12** Bảng grain `unknown` hiện `Chưa xác định mỗi dòng đại diện cho gì.` và nút `Sửa`; chọn tổ hợp cột → server kiểm trên toàn bộ dòng → duy nhất thì cập nhật grain và loại bảng, không duy nhất thì báo và giữ `unknown`.

### US4 — Quan hệ có ngữ cảnh ở bước 3 (P1)

- **US13** "Doanh thu theo sản phẩm": quan hệ tin cậy cao, khớp ≥ 95% → dòng thông tin `Mình sẽ nối … với …` kèm `Sửa`; không có câu hỏi bắt buộc.
- **US14** "Tồn kho theo sản phẩm": khớp 91% → câu hỏi `Đúng` / `Sai, chọn cột khác` / `Không cần nối`; `Lập kế hoạch` khoá cho tới khi trả lời.
- **US15** "Doanh thu theo khu vực khách hàng": không có quan hệ trực tiếp → máy đi `don_hang → khach_hang → dia_diem`, hiện cả chuỗi và tên bảng trung gian.
- **US16** "Doanh thu theo khu vực": hai đường (qua `khach_hang`, qua `kho`) → máy hỏi chọn đường theo nghĩa; chưa chọn thì `Lập kế hoạch` khoá; `Chọn đường khác` làm kế hoạch mất hiệu lực.
- **US17** "Doanh thu theo khu vực giao hàng" (dùng `ship_to_loc_id`): máy chỉ tìm được hai đường qua `khach_hang` và `kho`, không đường nào đúng ý → người dùng bấm `Chọn cột khác`, chọn `ship_to_loc_id` ↔ `location_id`; server đo cặp cột trên toàn bộ dòng (khớp 98%) và nhận. Cặp có đích không duy nhất hoặc khớp 0% bị từ chối kèm lý do. Cặp bảng không có đường nào (ví dụ `san_pham` ↔ `dia_diem`) vào thẳng trạng thái chọn cột.
- **US18** "Doanh thu theo tháng": một bảng → `Bài toán này chỉ dùng một bảng, không cần nối.`
- **US19** Chỉ hiện cảnh báo của cột bài toán dùng; mức `Cần xử lý` đứng đầu và hiện trước nút `Lập kế hoạch`.
- **US20** Quan hệ đã trả lời ở một đề bài không bị hỏi lại ở đề bài sau trong cùng phiên trên cùng nguồn.
- **US21** `Sửa` một quan hệ sau khi có kế hoạch: kế hoạch mất hiệu lực theo cơ chế hiện có.

### US5 — Giữ lại cho Power BI (P2)

- **US22** Sau khi lập kế hoạch cho một đề bài, `state` có `powerBiHandoff` với đúng quan hệ đã xác nhận, một định nghĩa chỉ số và các bước sửa định dạng của cột bài toán dùng (mục 7).

### Edge Cases

Một bảng duy nhất; bảng 0 dòng; mọi bảng đều grain `unknown`; khoá ghép 2–3 cột; hai quan hệ trực tiếp giữa cùng cặp bảng; đường dài hơn 3 chặng; ba đường trở lên; đường có chặng tin cậy trung bình; AI lần 1 trả tên bảng/cột không tồn tại; AI lần 1 lỗi/timeout/sai schema; đổi nguồn khi đang ở bước 3; phiên hết hạn; tên bảng/cột chứa HTML; panel 360px.

## 5. Yêu cầu chức năng

**A. Đo lường (`dataModel`, dẫn xuất)**

- **UD01** `dataModel` là khung nhìn dẫn xuất mới theo [contracts/data-model.md](contracts/data-model.md), schema đóng, nạp qua `core.resources`, đi kèm phản hồi `understand`/`state`. Không tham gia `understandHash`, `snapshotHash`, `planHash`, `planningHash`, Spec, Record. `understand`, `modelView`, `dataProfile` và mọi hash hiện có không đổi một byte trên fixture hiện có.
- **UD02** Ba phép đo độc lập: hồ sơ cột (006, không đổi), tìm khoá từng bảng, tỉ lệ khớp từng cặp. Phép nào vượt ngân sách thì chỉ kết quả của phép đó, cho đúng bảng/cặp đó, mang trạng thái `unknown`/`unmeasured`. Không phép nào làm phép khác lùi về mẫu.
- **UD03** Tìm khoá theo luật §6.1 (tối đa 3 cột, ngân sách riêng từng bảng). Vượt ngân sách: `grain.confidence = "unknown"`, không ném lỗi.
- **UD04** `understand()` hiện có vẫn chạy như cũ cho planner. Khi nó ném `AF_UNDERSTAND_LIMIT`, task pane vẫn nạp lại `discover` một lần như 004 H20 để có stage `understood`, nhưng `dataModel` và `dataProfile` hiển thị ở bước 2 giữ số đo toàn bộ (mở rộng cơ chế 006 DQ06 cho `dataModel`). Lần nạp mẫu để lùi không được gọi lại `POST /api/assistant/session`, vì việc gắn lại phiên xoá số đo đang giữ; gắn phiên mới ở mọi trường hợp khác vẫn xoá như hiện tại.
- **UD05** Mỗi bảng có `measuredOn {mode: full|head, rows}`. Mọi tỉ lệ hiển thị đi kèm phạm vi đo; câu "Chưa thể kết luận…" chỉ hiện khi `mode ≠ full`.
- **UD06** Loại bảng theo luật §6.2: `event`, `snapshot`, `lookup`, `bridge`, `unknown`. Nhiều bảng có thể cùng là `event`.
- **UD07** Quan hệ trực tiếp theo luật §6.3. Quan hệ không đạt mức `medium` không có trong `dataModel.relationships`.
- **UD08** Tiến độ quét: dùng lại tiến độ theo sheet hiện có của `preparation_bridge.scanWorkbook` (`Đang quét sheet {i}/{n}: {tên}`) và câu `Đang đo cấu trúc dữ liệu…` hiện có trong lúc chờ server. Không thêm cơ chế tiến độ mới.

**B. Quyền đọc giá trị**

- **UD09** Sau khi quét xong và trước khi mở bước 2, task pane hỏi quyền theo nguyên văn §9. Phải chọn một trong hai mới đi tiếp.
- **UD10** Quyền dùng đúng cơ chế `valueAccess` của 006B (theo phiên và workbook, không lưu, thu hồi được, phiên mới không thừa hưởng). Cấp quyền không phát sinh lời gọi Codex; lời gọi chỉ xảy ra khi người dùng bấm `Nhờ AI giải thích`. Gói gửi không đổi so với 006 DQ15.
- **UD11** Đổi nguồn, thêm nguồn, đổi workbook: quyền về `none` và hộp hỏi xuất hiện lại sau lần quét kế tiếp.

**C. Bước 2**

- **UD12** Thứ tự màn hình: thanh tiến trình, `+ Thêm nguồn`, khối tóm tắt, danh sách thẻ bảng, thanh hành động cố định (`Tiếp tục`, `Nhờ AI giải thích`, `Thu hồi quyền` khi đã cấp).
- **UD13** Khối tóm tắt: dòng đếm (số bảng, tổng dòng, số bảng theo loại), dòng phạm vi đo, dòng trạng thái quyền AI, và khi có cảnh báo mức 1–2 thì dòng đếm kèm chip bấm được. Không có cảnh báo: câu ở §9.
- **UD14** Thẻ bảng và danh sách cột theo US09–US11. Thứ tự thẻ: có mức 1 trước, rồi grain `unknown`, rồi mức 2, còn lại theo thứ tự nguồn.
- **UD15** Bước 2 không render câu hỏi `topic: "relationship"`, `"role"`, `"grain"` của `_questions`, không render nhóm quan hệ, sơ đồ, nút `Mở rộng`, số đếm ứng viên. Câu hỏi vẫn tồn tại ở server (id không đổi).
- **UD16** Câu grain: `Mỗi dòng ứng với một {cột khoá}` (khoá ghép nối bằng ` + `). Không suy diễn tên nghiệp vụ từ tên cột (giữ 004 HS02).
- **UD17** Sửa grain (US12) là thao tác duy nhất ở bước 2 nhận quyết định của người dùng. Kết quả lưu trong phiên, gắn `snapshotHash`; nguồn đổi thì mất.
- **UD18** `Tiếp tục` bật khi stage `understood` trên đúng snapshot hiện tại, không phụ thuộc cảnh báo hay grain.

**D. Chất lượng dữ liệu (bổ sung 006)**

- **UD19** Mức hiển thị ba bậc là dẫn xuất trong `dataModel`, không đổi trường `severity` của `dataProfile`:

| Mức | Nhãn | Mã |
|---|---|---|
| 1 | `Cần xử lý` | `DQ_DATE_AS_TEXT`, `DQ_MIXED_TYPE`, `DQ_DUPLICATE_KEY`, `DQ_MISSING_VALUE` ở cột mã |
| 2 | `Có thể làm lệch số liệu` | `DQ_CASE_WHITESPACE_VARIANT`, `DQ_RULE_PRODUCT`, `DQ_RULE_DATE_ORDER`, `DQ_NEGATIVE_NUMBER`, `DQ_DUPLICATE_ROW`, `DQ_BLANK_ROW`, `DQ_DISCOUNT_OVER_TOTAL`, `DQ_MISSING_VALUE` > 20% ở cột không phải mã |
| 3 | `Chỉ để biết` | `DQ_CONSTANT_COLUMN`, `DQ_OUTLIER`, `DQ_MISSING_VALUE` còn lại |

- **UD20** Ba mã mới, tính trong `dataModel` (không thêm vào schema `dataProfile` 1.1):
  - `DQ_CONSTANT_COLUMN`: `distinct = 1` và `measuredRows ≥ 2`.
  - `DQ_DISCOUNT_OVER_TOTAL`: chỉ khi 006 đã dò được quy tắc `C = A × B − D` cho bảng; đếm dòng có `D > A × B`.
  - `DQ_OUTLIER`: cột số, giá trị cách trung vị hơn `k` lần khoảng tứ phân vị; `k` là hằng số có tên, mặc định 10. Khi khoảng tứ phân vị bằng 0 thì không báo (sửa ngày 2026-12-10: trước đó mọi giá trị khác trung vị đều bị đếm).
- **UD21** Mỗi cảnh báo có `level`, `message`, `fix` (câu cách xử lý, nguyên văn theo [contracts/data-model.md](contracts/data-model.md) §4). Mức 1–2 hiện ở khối tóm tắt và trên cột; mức 3 chỉ hiện trên cột khi mở thẻ.
- **UD22** Ngưỡng 20%, `k`, 95% và các ngân sách là hằng số có tên trong module, được test ở biên.

**E. Bước 3**

- **UD23** Sau khi có đề bài, nút `Phân tích đề bài` gọi `POST /api/assistant/problem-scope` (route mới). Gói gửi Codex là allowlist đóng: đề bài; tên bảng; tên cột, kiểu, loại bảng, grain; số dòng; quan hệ trong `dataModel`. Không giá trị ô, không dòng mẫu, không đường dẫn, không tên file gốc.
- **UD24** Trước nút có dòng thông báo cố định nêu đúng những gì được gửi (§9). Lời gọi chỉ xảy ra sau thao tác của người dùng.
- **UD25** Phản hồi theo schema đóng: danh sách `{table, column}` bài toán dùng và tên chỉ số đề xuất. Mục tham chiếu bảng/cột không tồn tại bị loại. Kết quả rỗng sau khi lọc, Codex vắng, lỗi, timeout hoặc sai schema: hiện `Chưa xác định được bảng và cột của bài toán.` và cho người dùng đi thẳng tới `Lập kế hoạch` theo luồng hiện có (không câu hỏi quan hệ có ngữ cảnh; `flow-questions` hiện lại câu hỏi `topic: "relationship"` của bộ đo cũ như luồng không có `modelView`, và `joinUsage` của 005 vẫn hiện trên thẻ). **Ghi chú 2026-12-07 (010):** UD25 được thay thế — không có phạm vi thì `plan_draft` trả `AF_SCOPE_REQUIRED`; bước Đề bài hiện lý do, nút Thử lại và khối tự chọn bảng/cột (1–40 cột), và không bao giờ hiện lại câu hỏi `relationship`.
- **UD26** Với mỗi cặp bảng bài toán cần nối, server tra theo luật §6.4 và trả một trong: `info` (không hỏi), `ask` (hỏi), `choose` (nhiều đường), `manual` (không có đường).
- **UD27** `ask`: lời hỏi `Để {mục tiêu}, mình nối {from} với {to}. Đúng không?` kèm dòng căn cứ (mức tin cậy, phần trăm khớp, số dòng không khớp, phạm vi đo). Lựa chọn: `Đúng`, `Sai, chọn cột khác`, `Không cần nối`.
- **UD28** `info`: `Mình sẽ nối {from} với {to}.` kèm căn cứ và nút `Sửa`. Đường nhiều chặng hiện cả chuỗi và tên bảng trung gian. `Sửa` mở lại các lựa chọn của UD29.
- **UD29** `choose`: liệt kê từng đường kèm chuỗi cột; người dùng chọn một. Máy không tự chọn. Mọi trạng thái (`info`, `ask`, `choose`) đều có lối `Chọn cột khác` (sang chọn cột tay) và `Không cần nối`.
- **UD30** `manual` và `Sai, chọn cột khác`: chọn một cột mỗi bên; server đo cặp trên toàn bộ dòng (contract §6); chỉ nhận khi phía đích duy nhất và khớp > 0; ngược lại trả lý do.
- **UD31** Câu trả lời lưu trong phiên theo khoá và hình dạng ở contract §6 (`path`, `none`, `manual`; `by: auto|user`); chỉ được đặt ở bước 3. Lựa chọn giữa nhiều đường được lưu theo từng đề bài, vì cùng cặp bảng có thể mang nghĩa khác ở đề bài khác. Đề bài sau dùng cùng khoá không hỏi lại. Nguồn đổi thì xoá.
- **UD32** `Lập kế hoạch` bật khi mọi cặp bảng cần nối đã có trạng thái `info` hoặc đã trả lời, và disclosure hiện có đã tick. Các quan hệ đã xác nhận đi vào request lập kế hoạch như ngữ cảnh ràng buộc. `joinUsage` (005) tiếp tục đối chiếu kế hoạch với câu trả lời; verdict `rejected`/`unconfirmed` vẫn là cảnh báo, không phải blocker mới.
- **UD33** Cảnh báo liên quan: chỉ các cảnh báo có cột thuộc danh sách UD25, sắp theo mức; mức 1 hiện trước nút `Lập kế hoạch`. Chỉ hiển thị, không cần xác nhận. Bảng `snapshot` hoặc grain `unknown` nằm trong bài toán sinh một cảnh báo mức 1 về cộng dồn qua ngày. **Ghi chú 2026-12-07 (010):** phần "chỉ hiển thị, không cần xác nhận" được thay thế — mỗi cảnh báo mức 1 trong phạm vi cần một quyết định trong sổ phiên trước khi lập kế hoạch (`AF_DECISION_REQUIRED`).
- **UD34** Sửa câu trả lời quan hệ hoặc chọn đường khác sau khi có kế hoạch làm kế hoạch mất hiệu lực theo cơ chế hiện có, nhờ `requestHash` của phiên có `problemScope` bao gồm `confirmedJoins` và `requiredFixes` (contract §6). Phiên không có `problemScope` giữ công thức cũ.
- **UD43** Ba bước sửa tự động (`to_date`, `trim_lower`, `drop_blank_key`) được gửi cho planner dưới dạng `requiredFixes`; mỗi thẻ nhánh có khối `fixUsage` đối chiếu kế hoạch với danh sách đó và gắn nhãn `Cần xem lại bước sửa định dạng` khi thiếu (contract §4). Không mở rộng catalog Typed; không blocker mới.

- **UD44** Với phiên có `problemScope`, request lập kế hoạch lấy `relationships` và vai trò bảng từ `dataModel` thay cho `understand.relationships`/`understand.roles` (contract §6); `assumptions`, `warnings`, nguồn, mẫu 20 dòng và disclosure không đổi. Ở các phiên đó `joinUsage` đối chiếu phép nối của kế hoạch với `confirmedJoins` và `dataModel.relationships`. Phiên không có `problemScope` gửi đúng request cũ byte-đối-byte. Không gửi thêm giá trị ô nào.

**F. Chung**

- **UD35** `AGENTS.md` và owner docs được sửa cho luồng gửi của UD23 trước mọi code của phần E (nguyên văn đề xuất ở §12).
- **UD36** Mọi văn bản từ dữ liệu render bằng `textContent`. Bàn phím đi hết thẻ, chip, câu hỏi; `aria-live` cho tiến độ và kết quả; không tràn ngang ở 360px; hit target ≥ 32px; mức cảnh báo có nhãn chữ, không chỉ màu.
- **UD37** Không log tên sheet/cột, giá trị ô, đường dẫn.
- **UD38** Mọi hành vi mới có test tự động; mọi script task-pane đang có trong gate tiếp tục chạy; required-case registry khớp discovery. Test của hành vi bị thay (nút trả lời quan hệ ở bước 2, sơ đồ trong bước 2) chỉ được gỡ khi có test thay thế cho hành vi mới tương ứng.

**G. Gỡ sơ đồ và hộp thoại `Mở rộng`**

Danh sách dưới đây đọc từ code ngày 2026-11-24; T700 đối chiếu lại trước khi gỡ.

- **UD39** Gỡ khỏi sản phẩm: `excel_addin/assistant_model_diagram.js`, `model_dialog.html`, `model_dialog.js`; thẻ script và các nút `Sơ đồ`/`Mở rộng`/công tắc ứng viên yếu trong `taskpane.html`; phần gọi sơ đồ và `displayDialogAsync` trong `assistant_understand.js`; CSS `wire-*`, `understand-diagram-*`, `model-dialog-*`; bốn route tĩnh `/model_dialog.html`, `/assets/assistant_model_diagram.js`, `/assets/model_dialog.html`, `/assets/model_dialog.js` trong `coordinator/server.py`. Sau khi gỡ, bốn đường dẫn đó trả 404 như mọi asset không tồn tại.
- **UD40** Gỡ test của hành vi đã bỏ: `tests/taskpane/taskpane_model_diagram.js`, `taskpane_model_dialog.js`; hai ca `test_model_diagram_layout_and_render`, `test_model_dialog_expand_protocol_and_stale`; ca `test_model_dialog_assets_are_served_without_token_and_never_expose_it`; các đoạn kiểm sơ đồ/hộp thoại trong `taskpane_assistant_journey.js`, `tests/live/flow_tester.py` và `flow_tester_driver.js`. Ba ID tương ứng rời `tests/required_cases.json`.
- **UD41** Mỗi ca bị gỡ có ca thay thế được giữ, kiểm hành vi mới: (a) bước 2 không có điều khiển sơ đồ/mở rộng và không gọi `displayDialogAsync`; (b) bốn đường dẫn cũ trả 404 và không lộ token; (c) hành trình task pane và flow tester đi qua bước 2 mới. Registry khớp discovery sau khi đổi. 12 script task-pane bắt buộc không nằm trong danh sách gỡ.
- **UD42** Không đổi `assistant_model_view.py`, schema `modelView`, `assistant_join_usage.py`. Trường `wireState` và nhãn liên quan vẫn tồn tại ở tầng dữ liệu vì `joinUsage` dùng.

## 6. Luật (bắt buộc, tất định)

### 6.1 Khoá và grain

1. Cột ứng viên: không có ô rỗng và có hơn một giá trị.
2. Khoá đơn: cột ứng viên có số giá trị khác nhau bằng số dòng. Nhiều khoá đơn: ưu tiên tên kết thúc bằng `id`, `key`, `code`, `no` (sau khi bỏ ký tự không phải chữ/số, đổi thường), rồi cột đứng sớm nhất.
3. Không có khoá đơn: thử tổ hợp 2 cột rồi 3 cột theo thứ tự cột; dừng ở tổ hợp duy nhất đầu tiên của kích thước nhỏ nhất.
4. Ngân sách riêng cho từng bảng, tính trước theo trường hợp xấu nhất: chi phí của mức `k` cột = `C(số cột ứng viên, k) × số dòng × k`. Một mức chỉ được thử khi tổng chi phí từ mức 1 tới mức đó không vượt `KEY_EVALUATION_BUDGET` (hằng số có tên, mặc định 5.000.000). Mức bị cắt: `confidence = "unknown"`, `reason = "budget"`. Kết quả vì thế chỉ phụ thuộc số dòng và số cột ứng viên, không phụ thuộc thứ tự dữ liệu.
5. `confidence = "high"` khi tìm được khoá trên `mode = full`; `"low"` khi `mode = head`; `"unknown"` khi không tìm được hoặc hết ngân sách; `"user"` khi người dùng chọn và kiểm tra đạt.

### 6.2 Loại bảng

Xét theo thứ tự, dừng ở luật đầu tiên khớp:

1. 0 dòng hoặc grain `unknown` → `unknown`.
2. Thoả luật snapshot của 004 §6.2 trên khoá đã chọn → `snapshot`.
3. Khoá gồm ≥ 2 cột, mỗi cột khoá là cột nguồn của một quan hệ §6.3, và không có cột số ngoài khoá → `bridge`.
4. Là đích của ít nhất một quan hệ §6.3 có bảng nguồn nhiều dòng hơn → `lookup`.
5. Có ít nhất một cột ngày (kiểu `date`/`datetime`, hoặc cột chữ có `DQ_DATE_AS_TEXT`) và một cột số ngoài khoá → `event`.
6. Còn lại → `unknown`.

Tên bảng (`fact_`, `dim_`) không được dùng. Cột đích của quan hệ chỉ là khoá đã chọn của bảng đích (§6.1), không phải mọi cột duy nhất.

### 6.3 Quan hệ trực tiếp

1. Ứng viên: cặp cột của hai bảng khác nhau có tên trùng sau chuẩn hoá (bỏ ký tự không phải chữ/số, đổi thường), và cột đích là khoá đơn của bảng đích theo §6.1. Khoá ghép: cả hai bảng có đủ các cột của khoá ghép bên đích.
2. `matchRate` = số dòng nguồn có giá trị khoá không rỗng và tồn tại ở đích ÷ số dòng nguồn, tính trên toàn bộ dòng đã đo.
3. `confidence`: `high` khi `matchRate ≥ 0.95`; `medium` khi `0.5 ≤ matchRate < 0.95`; thấp hơn thì không đưa vào `dataModel`.
4. Hai bảng `event` trùng tên cột mà không bên nào duy nhất: không phải quan hệ.

### 6.4 Tra quan hệ cho một cặp bảng của bài toán

1. Có câu trả lời đã lưu (UD31) → dùng, trạng thái `info`.
2. Tập đường: mọi đường trong đồ thị quan hệ §6.3 đi từ bảng nguồn tới bảng đích, mỗi chặng theo chiều nguồn → đích duy nhất, không lặp bảng, tối đa 3 chặng. Chỉ giữ các đường có số chặng nhỏ nhất. Nếu trong số đó có đường mà mọi bảng trung gian đều thuộc danh sách bảng bài toán dùng (UD25) thì chỉ giữ các đường đó.
3. Độ tin cậy của đường = mức thấp nhất của các chặng; `matchRate` của đường = tích `matchRate` các chặng.
4. Không có đường → `manual`. Hơn một đường → `choose`. Một đường `high` với `matchRate ≥ 0.95` → `info`. Một đường còn lại → `ask`.

Ngưỡng 0,95, 0,5 và 3 chặng là đề xuất của người thiết kế, chưa kiểm bằng dữ liệu thật; là hằng số có tên, test ở biên.

## 7. `powerBiHandoff` (giữ trong phiên, dẫn xuất)

Mục đích: giai đoạn 2 đọc lại mà không phải hỏi người dùng lần nữa. Không ghi vào workbook, PBIP, Spec, Record; không tham gia hash nào; không gửi Codex.

| Phần | Nội dung | Ghi chú đối chiếu `powerbi/planning.py` |
|---|---|---|
| `relationships` | Mỗi chặng đã xác nhận: bảng/cột nguồn, bảng/cột đích, `matchRate`, nguồn gốc (`auto`, `confirmed`, `manual`) | Chưa có thao tác tương ứng trong `SUPPORTED_OPERATIONS`; giai đoạn 2 phải thêm |
| `kpis` | Mỗi đề bài đã lập kế hoạch: `name`, `formula` (mô tả chữ), `grain`, `date_role`, `unit`, `components`, `confirmed_by` | Cùng tên trường với `KpiDefinition`; trường chưa biết để chuỗi rỗng để `kpi_readiness` báo `needs_clarification` |
| `typeFixes` | Mỗi cột có cảnh báo mức 1–2 mà bài toán dùng: bảng, cột, loại sửa (`to_date`, `trim_lower`, `drop_blank_key`) | Ứng với thao tác `query.add` |

Hình dạng chi tiết: [contracts/data-model.md](contracts/data-model.md) §8; schema đóng.

## 8. Fixture tổng hợp `ud-supply`

Dựng trong `tests/support/`, cùng hình dạng với mockup; giá trị kỳ vọng viết tay. Không dùng bộ VietLogix.

| Bảng | Dòng | Điểm cài sẵn |
|---|---|---|
| `don_hang` | 5.200 × 9 cột | khoá `order_id`; `order_datetime` dạng chữ có giờ; `ship_to_loc_id` trống 104 dòng (2%), phần còn lại khớp `dia_diem.location_id`; `order_status` hằng số; có `product_id`, `customer_id`, `kho_id`, `qty`, `amount` |
| `san_pham` | 500 | khoá `product_id` |
| `khach_hang` | 1.200 | khoá `customer_id`; có `location_id` |
| `kho` | 4 | khoá `kho_id`; có `location_id` |
| `dia_diem` | 50 | khoá `location_id`; `region` có 2 dòng viết khác cách của cùng một miền (khác hoa/thường, thừa dấu cách cuối) |
| `ton_kho` | 5.200 × 15 cột (4 kho × 13 ngày × 100 mã hàng) | mức 3 cột vượt ngân sách mặc định (78.000 + 1.092.000 + 7.098.000 > 5.000.000) nên grain `unknown`; khoá thật `ngay + kho_id + product_id`; 91/100 mã hàng có trong `san_pham` (4.732/5.200 dòng = 91%); cùng bảng này làm bộ đo cũ ném `AF_UNDERSTAND_LIMIT` |

T700 chạy thử fixture; nếu engine không cho đúng hình dạng trên thì chỉnh **fixture**, ghi hình dạng cuối vào acceptance.

## 9. Nguyên văn giao diện

| Vị trí | Nội dung |
|---|---|
| Tiêu đề bước 2 | `Dữ liệu của bạn trông như thế nào?` |
| Dòng tóm tắt | `{n} bảng · {r} dòng tổng · {a} bảng sự kiện, {b} bảng tra cứu, …` |
| Phạm vi đo | `Đo trên toàn bộ dòng.` / `Ước lượng trên {n} dòng đầu, chưa phải toàn bộ.` |
| Không có cảnh báo | `Chưa phát hiện vấn đề rõ ràng trong {n} dòng đã kiểm tra.` |
| Có cảnh báo | `Có {n} điểm cần lưu ý, {a} cần xử lý trước khi tính:` |
| Grain chưa rõ | `Chưa xác định mỗi dòng đại diện cho gì.` + nút `Sửa` |
| Nhãn mức | `Cần xử lý` · `Có thể làm lệch số liệu` · `Chỉ để biết` |
| Nhãn loại | `Sự kiện` · `Ảnh chụp` · `Tra cứu` · `Nối` · `Chưa phân loại` |
| Hỏi quyền | `Đã đọc xong {n} bảng. Cho phép AI đọc một phần giá trị dữ liệu không?` + mô tả gói gửi của 006 + `Cho phép` / `Không cho phép` |
| Trạng thái quyền | `AI được phép đọc một phần giá trị trong phiên này.` / `AI chưa được phép đọc giá trị.` |
| Trước lần gọi AI 1 | `Chỉ gửi đề bài và cấu trúc: tên bảng, tên cột, kiểu, số dòng, quan hệ đã đo. Không gửi giá trị ô.` |
| Qua bảng trung gian | `{a} và {b} không có cột chung, nên mình đi qua bảng trung gian {giữa}.` |
| Nhiều đường | `Có {n} đường nối {a} với {b}, mỗi đường cho một bảng số khác nhau.` |
| Không có đường | `Chưa tìm được quan hệ giữa {a} và {b}. Chọn cột để nối:` |
| Hỏi quan hệ | `Để {mục tiêu}, mình nối {from} với {to}. Đúng không?` |
| Báo quan hệ | `Mình sẽ nối {from} với {to}.` |
| Một bảng | `Bài toán này chỉ dùng một bảng, không cần nối.` |
| AI lần 1 không trả được | `Chưa xác định được bảng và cột của bài toán.` |
| Nhãn thẻ kế hoạch | `Cần xem lại bước sửa định dạng` |
| Nút | `Tiếp tục` · `Nhờ AI giải thích` · `Thu hồi quyền` · `Cho phép` · `Không cho phép` · `Phân tích đề bài` · `Lập kế hoạch` · `Sửa` · `Đúng` · `Sai, chọn cột khác` · `Chọn cột khác` · `Không cần nối` · `Chọn đường khác` |

## 10. Success Criteria

- **UC01** `understandHash`, `snapshotHash`, id câu hỏi, `modelViewHash`, `profileHash` của TP-FIN, TP-SALES, TP-UNKNOWN, `rel-evidence`, `dq-dirty`, `dq-clean`, `dq-rules` bằng baseline T700.
- **UC02** `dataModel` của `ud-supply` khớp oracle viết tay (khoá, grain, loại, quan hệ, `matchRate`, mức cảnh báo, ba mã mới); hai lần chạy cho cùng hash.
- **UC03** US01: `ton_kho` `unknown`, các bảng khác `mode = full`; không có request ingest `discover` do `dataModel` gây ra.
- **UC04** US04–US06: không có request Codex nào trước khi người dùng bấm `Nhờ AI giải thích`; fixture có giá trị đánh dấu chứng minh không gửi gì khi chưa cấp quyền.
- **UC05** US07–US12 đạt trên task pane giả ở 360px, bằng bàn phím.
- **UC06** Gói gửi của lần gọi AI thứ nhất không chứa giá trị ô (fixture có giá trị đánh dấu); phản hồi sai schema hoặc tên không tồn tại bị loại; lỗi Codex không chặn `Lập kế hoạch`.
- **UC07** US13–US18: sáu đề bài cho đúng sáu trạng thái theo oracle.
- **UC08** US20–US21 đạt; nguồn đổi xoá câu trả lời.
- **UC09** `powerBiHandoff` của US22 khớp oracle và hợp lệ schema; không xuất hiện trong Spec, Record, request Codex.
- **UC10** Hành trình trọn vẹn Nguồn → Hiểu → Đề bài → kế hoạch → A/B → chốt → duyệt → ghi → Record và đường khôi phục (đổi câu trả lời, đổi nguồn, AI lần 1 lỗi) đạt bằng test HTTP, task-pane journey và flow tester; không có lỗi mới so với baseline T700.
- **UC11** `py tools/run_checks.py fast` xanh; `runtime` và full discovery không có lỗi mới so với baseline T700.
- **UC12** Excel thật: `Pass`, `Blocked` hoặc `Not run` kèm lý do. Mô phỏng không tính là live. Quét `ud-supply` thật ghi lại thời gian đo.
- **UC13** Sau khi gỡ theo phần G: không còn tham chiếu tới `assistant_model_diagram`, `model_dialog`, `displayDialogAsync` trong `pbip_assistant/` và `tests/`; bốn đường dẫn cũ trả 404; mọi ca thay thế ở UD41 xanh; registry bằng discovery.
- **UC14** `fixUsage`: ba `verdict` đều có test; kế hoạch thiếu bước sửa mang nhãn; `planHash`/`planningHash` của cùng kế hoạch không đổi khi có `fixUsage`; cột ngày giờ dạng chữ không sinh `requiredFixes`.
- **UC15** Phiên có `problemScope`: request gửi planner (planner giả) chứa đúng quan hệ của `dataModel` theo oracle và không chứa quan hệ chỉ có ở `understand`; `joinUsage` phản ánh `confirmedJoins`. Phiên không có `problemScope`: request bằng request trước feature, so trực tiếp trong cùng lần chạy.

## 11. Supersession

- 004 H06, H10–H13, HS08–HS12, US3, US4 (sơ đồ, hộp thoại `Mở rộng`) và 004 HC05, HC06, 005 R12, R13, RC04: bị huỷ và gỡ khỏi sản phẩm theo phần G, có ghi ngày. Contract `modelView` giữ nguyên.
- 004 H05/HS07 (câu hỏi grain ở bước 2): thay bằng UD12/UD33.
- 005 R08–R13, RS08–RS11 (nhóm quan hệ, nút trả lời, công tắc ứng viên yếu ở bước 2): thay bằng UD15 và phần E. 005 R14 (dòng tóm tắt quan hệ ở bước 3) thay bằng UD26–UD31. `joinUsage` (005 R05–R07, R15) giữ nguyên.
- 006 DQ07 (khối "Chất lượng dữ liệu" tách riêng): thay bằng UD13–UD14, UD19–UD21; lưới sáu cột giữ làm chế độ `Thống kê chi tiết`. 006 DQ14 (thời điểm hỏi quyền): thay bằng UD09; phần còn lại của 006B giữ nguyên.
- `ASSISTANT_FLOW_SPEC.md`, `TASKPANE_UI.md`: cập nhật vị trí và nội dung bước 2–3 khi triển khai.

## 12. Assumptions & open points

- **T700 đo trước khi code:** vì sao bộ dữ liệu 8 bảng của chủ repo rơi về mẫu 20 dòng và vì sao 006 DQ06 không giữ được hồ sơ toàn bộ trong ca đó — P1 hiện là suy luận từ code. Thời gian của lần gọi AI thứ nhất chưa được đo; chủ repo tự đo sau (D12). Nếu quá chậm để dùng tương tác thì đó là một quyết định mới, không tự bỏ lần gọi.
- **Planner đọc bộ đo mới ở phiên có `problemScope`** (D15, UD44). Chưa kiểm test nào ghim nguyên nội dung request gửi planner hoặc kỳ vọng `joinUsage` theo `modelView`; T700 liệt kê. Nếu không thể giữ các test đó xanh mà không sửa golden: dừng, giữ bộ đo cũ cho planner và báo chủ repo. Khi AI lần 1 lỗi (UD25) phiên không có `problemScope`, nên planner vẫn đọc bộ đo cũ, có thể đang ở mẫu trong ca UD04.
- **Bốn route mới** (`grain`, `problem-scope`, `relationship-measure`, `relationship-answer`) và hai mã lỗi mới theo contract §3, §5, §6, §9; đăng ký qua authorization và slot trung tâm hiện có.
- **Request lập kế hoạch có thêm khối `confirmedJoins`** khi phiên có `problemScope` (contract §6). Đọc code 2026-11-24: `requestHash = canonical_hash({goal, answers})` và `answers` chỉ nhận `questionId` của `_questions`, nên câu trả lời quan hệ mới không đi qua `answers` được. Plan phải chọn: đưa `confirmedJoins` vào `requestHash` của riêng các phiên có `problemScope` (đổi câu trả lời thì kế hoạch tự mất hiệu lực), hoặc giữ `requestHash` và thêm cơ chế vô hiệu hoá riêng. Chủ repo chọn cách thứ nhất (D13). Phiên không có `problemScope` (mọi fixture và golden hiện có) giữ request cũ byte-đối-byte; T700 xác nhận bằng test, nếu sai thì dừng và báo, không tự sửa golden.
- **Bước sửa tự động** (D2, UD43): planner là bên viết bước sửa; máy chỉ yêu cầu và đối chiếu, không tự chèn bước vào kế hoạch. Kế hoạch thiếu bước chỉ bị gắn nhãn, không bị chặn. `to_date` cần culture để đọc ngày trước/tháng sau; đã đọc bộ tính local (`typed_local/executor.py`), chưa kiểm phần sinh M — T700 xác nhận cả hai cho cùng kết quả trên fixture. `drop_blank_key` loại dòng nên làm đổi tổng; số dòng bị loại phải hiện trên thẻ kế hoạch.
- **Nguyên văn sửa `AGENTS.md`** (thêm sau gạch đầu dòng "Data-quality interpretation…"), chủ repo duyệt 2026-11-24 (D11); file chưa được sửa, sẽ sửa ở task mở đầu phần E:
  > Problem scoping may send, only after the user's action on the problem step, the submitted prompt plus structure only: sheet names, column names and kinds, table kind and grain, row counts and locally measured relationships. Show the disclosure; never send cell values, sample rows, local paths or file binaries. The response only names tables and columns; it is validated against the measured structure and never applies a change.
- **Gỡ sơ đồ/hộp thoại** (phần G) làm giảm số ca trong registry; đây là thay đổi được chủ repo duyệt (D9) và phải ghi trong acceptance kèm danh sách ca gỡ và ca thay thế. Trong `tests/live/flow_tester.py`, các ca kiểm sơ đồ/hộp thoại là C4, C5, F1–F8, H4 (gỡ, thay bằng ca kiểm bước 2 mới); các ca kiểm trả lời quan hệ tại bước 2 là C3, H3 và một phần D2, H6, H7 (viết lại theo bước 3). `flow_tester_driver.js` có `runDialog` và quan sát `diagram` phải gỡ theo. T700 đối chiếu lại danh sách này với từng dataset.
- Chính tả: chuỗi giao diện viết `khóa` (như chuỗi hiện có của sản phẩm); văn xuôi tài liệu viết `khoá`. Không sửa chuỗi cho khớp văn xuôi.
- Tên cột trùng là điều kiện bắt buộc của §6.3, nên cột khác tên luôn đi qua `manual`. Dò theo giá trị là mở rộng về sau.
- `DQ_OUTLIER` với `k = 10` chưa kiểm bằng dữ liệu thật; nếu vẫn nhiễu trên `ud-supply` thì báo, không tự đổi ngưỡng.
- Giai đoạn 2 (Power BI) chưa có spec; `powerBiHandoff` có thể phải đổi hình dạng khi spec đó được viết.

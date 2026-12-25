# Feature specification: quan hệ có căn cứ khoá và xác nhận theo mục đích

**Feature**: `005-relationship-evidence`. **Created**: 2026-11-23 (Asia/Saigon).
**Status**: Draft — bảng quyết định Q1–Q8 của chủ repo đã chép vào §2 ngày 2026-11-25. **Chưa giao agent code** cho tới khi T500 pass.
**Nền**: nhánh `feature/004-understand-data-step` tại `4a36b1e` (feature 004 đã có T400–T411; chưa merge vào `main`).
**Input**: phản hồi của chủ repo ngày 2026-11-23 về bước `2. Hiểu dữ liệu`, và kết quả đọc code cùng ngày (§1).
**ID**: `R*` (yêu cầu), `RS*` (kịch bản), `RC*` (tiêu chí) là alias feature-local. Task `T500–T509`. Không cấp lại ID của tài liệu khác.

## 0. Mục tiêu đạt được

Sau feature này, người dùng trả lời được ba câu mà hiện tại màn hình không trả lời được:

| # | Câu hỏi của người dùng | Trạng thái sau feature |
|---|---|---|
| G1 | "Vì sao hệ thống bảo bảng A nối với bảng B?" | Mỗi quan hệ hiện căn cứ đo được: cột nào, cột đích có phải khoá duy nhất không, bao nhiêu phần trăm dòng khớp, bao nhiêu dòng lệch, tên cột trùng hay gần giống |
| G2 | "Nối thì phải theo khoá chính – khoá ngoại chứ?" | Danh sách chính chỉ gồm quan hệ có cột đích duy nhất và có giá trị khớp (`reference`). Mọi cặp còn lại (không khớp giá trị, cột đích không duy nhất, chiều ngược) bị tách sang nhóm "ứng viên yếu", thu gọn, không tính vào số mục cần xác nhận |
| G3 | "Chưa có bài toán thì xác nhận nối để làm gì?" | Bước Hiểu chỉ hỏi quan hệ có **đúng về cấu trúc** không (trả lời được bằng căn cứ ở G1). Quyết định **dùng quan hệ nào** xuất hiện sau khi có đề bài: mỗi kế hoạch A/B liệt kê phép nối nó dùng và đối chiếu với điều người dùng đã xác nhận/từ chối |

Không đạt một trong ba mục trên thì feature chưa xong, dù test xanh.

## 1. Vấn đề hiện tại (đọc code ngày 2026-11-23 trên `4a36b1e`)

| # | Hiện trạng | Hệ quả |
|---|---|---|
| P1 | `assistant_keys._join_columns` sinh ứng viên từ mọi cột trùng tên (hoặc trùng sau khi bỏ đuôi `code`/`id`) mà bên đích là khoá ứng viên **hoặc chỉ cần có tên kiểu định danh** (`…id`, `…code`, `…no`, …) | Bên đích không bắt buộc là khoá; sinh cả quan hệ `N:N`, `1:N` |
| P2 | `_foreign_keys` duyệt mọi cặp bảng có thứ tự và không lọc theo overlap; `understand.relationships = report["relationships"]` nguyên vẹn; `ASSISTANT_WL2.md` ghi "Candidate zero/low overlap vẫn được báo" | Danh sách có quan hệ khớp 0% và cả hai chiều A→B, B→A |
| P3 | `build_model_view` chép đúng `understand.relationships` (contract 004 §3); `assistant_understand.js` vẽ mọi mục thành một danh sách phẳng | Người dùng thấy quan hệ rác ngang hàng quan hệ thật |
| P4 | Dòng quan hệ chỉ hiện `A.cột → B.cột · cardinality · trạng thái`; `evidence.name`, `evidence.type`, tính duy nhất của cột đích không được trình bày | Không có căn cứ để bấm xác nhận |
| P5 | `_questions` hỏi `"Xác nhận nối A với B theo khóa đã đề xuất?"` với lựa chọn `Xác nhận` / `Không nối` / `Cần làm rõ`, hiện ở bước Hiểu khi chưa có đề bài | Câu hỏi nghe như quyết định nối cho một bài toán chưa tồn tại |
| P6 | Câu trả lời chỉ đi vào request lập kế hoạch dưới dạng văn bản ngữ cảnh cho Codex (`assistant_plan._request`). Không có bước nào đối chiếu phép nối trong kế hoạch (`table.mergeTables`) với quan hệ đã đo hay câu trả lời | Người dùng chọn `Không nối` nhưng không biết kế hoạch có tôn trọng không |
| P7 | `renderFlowQuestions` ở bước Đề bài liệt kê lại toàn bộ câu hỏi, gồm câu hỏi quan hệ của ứng viên rác | Lặp và gây nhiễu |
| P8 | Mọi quan hệ `fanOutRisk = high` đều có cột đích không duy nhất (nhân dòng chỉ xảy ra khi giá trị đích lặp), tức theo G2 chúng là ứng viên yếu, không phải quan hệ khoá | Hiện đang được trình bày như quan hệ chính "cần xác nhận" |

Ràng buộc đã kiểm: 133 chỗ trong `tests/` dùng chuỗi câu hỏi/lựa chọn/`needs_confirm`; `tests/fixtures/assistant/tp-*/wl2_understand.json` … `wl7_decision_record.json` ghim hash nối chuỗi từ `understand`. Vì vậy feature này **không** sửa `understand`, `understandHash`, `_questions` (id, câu, lựa chọn), `assistant_keys.py`, `assistant_roles.py`.

## 2. Quyết định thiết kế (bảng quyết định Q1–Q8 chép từ `HANDOFF.md` §4 ngày 2026-11-25 trước khi xoá tài liệu điều phối)

| # | Quyết định |
|---|---|
| D1 | Phân loại quan hệ là dữ liệu **dẫn xuất** trong `modelView` (schema 1.1). `understand` và mọi hash hiện có không đổi một byte. |
| D2 | Hai nhóm: `reference` (cột đích duy nhất, có giá trị khớp, không phải chiều ngược) và `candidate` (còn lại) kèm lý do đóng. Luật ở §6. |
| D3 | Chuỗi lựa chọn lưu trong `flow.answers` giữ nguyên (`Xác nhận` / `Không nối` / `Cần làm rõ`). Bước Hiểu chỉ đổi **lời hiển thị** của câu hỏi và nhãn nút. |
| D4 | Mỗi thẻ kế hoạch A/B có thêm `joinUsage`: danh sách phép nối của kế hoạch, truy về bảng/cột nguồn, đối chiếu với quan hệ và câu trả lời. Dẫn xuất, không tham gia `planHash`, `planningHash`, Spec, Record. |
| D5 | `joinUsage` là **cảnh báo, không phải blocker mới**. Cổng cứng hiện có (`AF_FANOUT_RISK` ở đối soát) giữ nguyên. |
| D6 | Codex planner vẫn nhận `understand.relationships` như hiện nay. Lọc dữ liệu gửi planner là việc của feature sau (đổi `requestHash`). |

### Bảng quyết định mặc định của chủ repo (chép từ `HANDOFF.md` §4 ngày 2026-11-25 trước khi xoá tài liệu điều phối)

Chủ repo sửa bảng này trước khi gửi nếu không đồng ý. Agent không tự đổi.

| # | Quyết định | Mặc định |
|---|---|---|
| Q1 | Không sửa `understand`, `understandHash`, câu hỏi của engine, golden WL1–WL7. Phân loại quan hệ nằm trong `modelView` 1.1 (dẫn xuất) | Duyệt |
| Q2 | Luật hai nhóm ở spec §6: `reference` = cột đích duy nhất + có giá trị khớp + không phải chiều ngược; còn lại là `candidate`. Hệ quả: quan hệ nhân dòng luôn là ứng viên yếu | Duyệt |
| Q3 | `joinUsage` trên thẻ kế hoạch chỉ là cảnh báo. Không thêm blocker, không thêm ô xác nhận bắt buộc. Cổng `AF_FANOUT_RISK` hiện có giữ nguyên | Duyệt. Nếu đổi thành "bắt buộc tick trước khi chốt": dừng, cần spec bổ sung vì đổi hợp đồng luồng |
| Q4 | Commit hai file đang untracked `tests/live/flow_tester.py` và `tests/live/flow_tester_driver.js` (nguyên trạng, một commit riêng ở T500) để T507 sửa chúng có lịch sử | Duyệt. Nếu không: giữ untracked, T507 vẫn sửa file, acceptance ghi SHA-256 trước/sau |
| Q5 | Nhánh mới `feature/005-relationship-evidence` tách từ `feature/004-understand-data-step`. Không merge, không push, không PR, không xoá nhánh | Duyệt |
| Q6 | Codex planner vẫn nhận toàn bộ `understand.relationships` như hiện nay. Lọc cho planner để feature sau | Duyệt |
| Q7 | Nhãn tiếng Việt ở contract §4, §5, §8 dùng đúng nguyên văn | Duyệt |
| Q8 | Không commit `.agents/`, `.specify/`, `.superpowers/`, `.vscode/`, `reports/`, `VietLogix_SupplyChain_eDA2026_Dataset/`, `docs/current/CODEX_HANDOFF_2026-11-22.md`, file `nul`. Không đụng `tools/excel_addin/manifest.xml` (đang sửa dở, chưa commit) và `C:\AddinManifests\` | Duyệt |

### Supersession 2026-11-25 (feature 007)

Feature 007 (`specs/007-understand-data-redesign/`, spec §11) thay R08–R13, RS08–RS11 (nhóm quan hệ, nút trả lời, công tắc ứng viên yếu ở bước 2) bằng UD15 và phần E: bước 2 chỉ để xem, câu hỏi quan hệ chuyển sang bước 3 với bốn trạng thái `info`/`ask`/`choose`/`manual`. R14 (dòng tóm tắt quan hệ ở bước 3) thay bằng UD26–UD31. `joinUsage` (R05–R07, R15) giữ nguyên, thêm nhánh tính theo `confirmedJoins` cho phiên có `problemScope` (T724).

## 3. Phạm vi

**Trong phạm vi**

- `modelView` 1.1: `tier`, `tierReason`, `mirrorOf`, `targetUnique`, `nameMatch`, `typeMatch` cho từng quan hệ; `counts.referenceRelationships`, `counts.candidateRelationships`; định nghĩa lại `counts.needsConfirm`.
- Bước Hiểu: danh sách tách nhóm, dòng căn cứ, lời câu hỏi cấu trúc, nhãn nút, số đếm; sơ đồ và hộp thoại mặc định chỉ vẽ `reference`, có công tắc hiện ứng viên yếu.
- Bước Đề bài: không lặp câu hỏi quan hệ khi đã có bước Hiểu.
- Thẻ kế hoạch: khối "Quan hệ kế hoạch này dùng" từ `joinUsage`.
- Test hành trình trọn vẹn Nguồn → Hiểu → Đề bài → kế hoạch → A/B → chốt → duyệt → ghi → Record, cả đường thành công và đường khôi phục.
- Owner docs và acceptance matrix.

**Ngoài phạm vi**

- Sửa `assistant_keys.py`, `assistant_roles.py`, `assistant_understand.py`, `_questions`, `_HASH_BASIS`, id/câu/lựa chọn câu hỏi, golden WL1–WL7.
- Lọc hay đổi nội dung gửi Codex; lời gọi AI mới; route mới; mã lỗi mới; blocker mới.
- Người dùng tự thêm quan hệ, khai báo khoá, ghép cột khác tên, kéo thả dây.
- Typed, Problem Chain, Advanced M, PBIP, Domain Pack, Brief/Spec/Record, backend preparation, bước Nguồn.
- Manifest, version, dependency.

## 4. User Scenarios & Testing

### US1 — Thấy căn cứ của từng quan hệ (P1)

**Independent test**: fixture `rel-evidence` (§7) → dòng `orders → customers` hiện đủ: cặp cột, "khoá duy nhất", phần trăm khớp, số dòng lệch, mức trùng tên; mọi số khớp oracle viết tay.

- **RS01** Mỗi quan hệ `reference` hiện một dòng căn cứ theo mẫu ở contract §4, số liệu lấy từ `modelView`, không tính lại ở UI.
- **RS02** Quan hệ đo trên mẫu (`measuredOn = sample`) có thêm nhãn "đo trên mẫu" ngay trong dòng căn cứ.
- **RS03** Tên bảng/cột chứa HTML hiện dạng chữ.

### US2 — Danh sách theo khoá, ứng viên yếu tách riêng (P1)

**Independent test**: fixture `rel-evidence` → nhóm chính có đúng các quan hệ `reference` theo oracle; nhóm "Ứng viên yếu" thu gọn chứa đúng phần còn lại, mỗi mục có đúng lý do; số "cần xác nhận" không tính ứng viên yếu.

- **RS04** Quan hệ khớp 0% → `candidate / no_overlap`.
- **RS05** Quan hệ có cột đích không duy nhất → `candidate / target_not_unique`, kể cả khi `fanOutRisk = high`; dòng hiện `rowsBefore → rowsAfter`.
- **RS06** Chiều ngược của một quan hệ `reference` → `candidate / mirror`, trỏ `mirrorOf` tới quan hệ gốc.
- **RS07** Cặp `1:1` hai chiều: đúng một chiều là `reference` theo luật §6.4, chạy hai lần cho cùng kết quả.
- **RS08** Sơ đồ (task pane và hộp thoại) mặc định chỉ vẽ dây `reference`; bật "Hiện cả ứng viên yếu" vẽ thêm dây `candidate` với lớp và nhãn chữ riêng.
- **RS09** Không có quan hệ `reference` nào nhưng có `candidate`: nhóm chính hiện "Chưa tìm thấy quan hệ theo khoá", nhóm ứng viên vẫn xem được; `Tiếp tục: Đề bài` vẫn bật.

### US3 — Xác nhận cấu trúc, không phải quyết định nối (P1)

**Independent test**: bấm nút "Sai, không được nối" trên một quan hệ `reference` → `setAnswer(questionId, "Không nối")`; request lập kế hoạch (planner giả) chứa đúng `questionId` và chuỗi `Không nối`; `understandHash` và danh sách `id` câu hỏi bằng giá trị trước feature.

- **RS10** Lời câu hỏi và nhãn nút ở bước Hiểu theo contract §5; chuỗi lưu là chuỗi `options` gốc.
- **RS11** Khối Quan hệ có một câu dẫn cố định nói rõ đây là quan hệ suy ra từ dữ liệu và chưa phải quyết định nối cho bài toán nào.
- **RS12** Bước Đề bài không hiện lại câu hỏi `topic: "relationship"` khi `modelView` khác `null`; thay bằng một dòng tóm tắt. Khi `modelView` là `null` (luồng cũ), danh sách giữ nguyên như hiện tại.
- **RS13** Câu trả lời cho quan hệ `candidate` vẫn trả lời được trong nhóm thu gọn và vẫn đi vào request lập kế hoạch.

### US4 — Kế hoạch cho biết nó dùng quan hệ nào (P1)

**Independent test**: planner giả trả kế hoạch A nối `orders ⟕ customers` theo `customer_id` (đã `Xác nhận`) và kế hoạch B nối theo quan hệ đã chọn `Không nối` → thẻ A hiện `confirmed`, thẻ B hiện `rejected` kèm nhãn "Cần xem lại phép nối"; `planHash`/`planningHash` của cùng kế hoạch bằng giá trị khi không có `joinUsage`.

- **RS14** Mỗi bước `table.mergeTables` cho một mục `joinUsage` với `verdict` theo contract §7.
- **RS15** Khoá nối là cột trung gian (cột tính thêm, cột bung từ bảng lồng, cột sau gộp nhóm) → `unresolved`, không đoán.
- **RS16** Kế hoạch không có phép nối → khối hiện "Kế hoạch này không nối bảng."
- **RS17** Đổi câu trả lời sau khi có kế hoạch → kế hoạch mất hiệu lực theo cơ chế hiện có; tạo lại → `verdict` phản ánh câu trả lời mới.
- **RS18** `joinUsage` không có trong Spec đã chốt, Record, request gửi Codex.

### US5 — Hành trình trọn vẹn không vỡ (P1)

**Independent test**: xem §8 `RC07`–`RC09` và task T507–T509.

- **RS19** Đường thành công: Nguồn → Hiểu (trả lời 2 quan hệ) → Đề bài → kế hoạch → A/B → chốt → duyệt → ghi → Record; nguồn không đổi fingerprint.
- **RS20** Đường khôi phục: (a) đổi câu trả lời sau kế hoạch; (b) nguồn đổi ở bước Hiểu và ở bước kế hoạch; (c) `AF_UNDERSTAND_LIMIT` → đo trên mẫu; (d) `per_sheet`; (e) phiên hết hạn khi hộp thoại mở. Mỗi đường kết thúc ở trạng thái nhất quán, không hiện kết quả cũ như hiện hành.

### Edge Cases

Không có quan hệ nào; chỉ có `candidate`; hai quan hệ `reference` giữa cùng cặp bảng; quan hệ khoá ghép 2–3 cột; tự tham chiếu; cột khác tên nhưng cùng tên ngữ nghĩa (`CustomerCode` ↔ `CustomerID`); bảng 0 dòng; `measuredOn = sample`; kế hoạch có 2 phép nối liên tiếp; phép nối `leftAnti`/`fullOuter`; kế hoạch nối bảng với chính nó; đổi tên cột khoá trước khi nối (vẫn truy được vì `columnId` giữ nguyên); panel 360px; payload hộp thoại gần giới hạn.

## 5. Yêu cầu chức năng

**Engine / contract**

- **R01** `modelView.schemaVersion = "1.1"`. Mỗi phần tử `relationships` có thêm `tier`, `tierReason`, `mirrorOf`, `targetUnique`, `nameMatch`, `typeMatch` theo [contracts/relationship-evidence.md](contracts/relationship-evidence.md). Tập, thứ tự và các trường 1.0 của `relationships` không đổi.
- **R02** Luật phân loại ở §6 là tất định, chỉ dùng số đo đã có trong `understand.relationships`; không đo lại dữ liệu, không đọc `raw_tables` cho mục đích này.
- **R03** `counts` thêm `referenceRelationships`, `candidateRelationships` (tổng bằng `counts.relationships`). `counts.needsConfirm` = số câu hỏi `role` + `grain` + câu hỏi `relationship` gắn với quan hệ `reference`.
- **R04** `understand`, `understandHash`, `snapshotHash`, danh sách `id`/câu/lựa chọn câu hỏi của mọi fixture bằng đúng giá trị trước feature.
- **R05** Hàm thuần `plan_join_usage(plan, model_view, questions, answers)` trả danh sách theo contract §6–§7. Không I/O, không mutate đầu vào, không import coordinator/Office/adapter Codex.
- **R06** Mỗi thẻ nhánh trong mọi phản hồi công khai đang trả thẻ nhánh (lập kế hoạch, trạng thái, tính nhánh) có thêm `joinUsage`. Giá trị được tính lúc chiếu ra phản hồi, không lưu vào `_planning`, không vào `planHash`/`planningHash`/Spec/Record. Giới hạn 64 KiB của thẻ kế hoạch vẫn áp dụng sau khi thêm.
- **R07** Không route mới, không mã lỗi mới, không đổi request. Lỗi khi tính `joinUsage` do dữ liệu kế hoạch không như kỳ vọng → mục đó là `unresolved`; không làm hỏng phản hồi kế hoạch.

**Bước Hiểu**

- **R08** Khối Quan hệ: câu dẫn cố định (contract §5); nhóm chính "Quan hệ theo khoá (n)"; nhóm `<details>` đóng mặc định "Ứng viên yếu (m)". Thứ tự trong mỗi nhóm là thứ tự của `modelView.relationships`.
- **R09** Dòng căn cứ của mỗi quan hệ theo contract §4. Lý do của ứng viên yếu theo bảng nhãn contract §4.
- **R10** Lời câu hỏi và nhãn nút cho câu hỏi `relationship` theo contract §5; `setAnswer` nhận chuỗi `options` gốc; nhãn "Đã trả lời" dùng nhãn hiển thị. Lựa chọn không có trong bảng nhãn hiện nguyên chuỗi.
- **R11** Tổng quan và chân trang đếm theo R03; tổng quan ghi "`n` quan hệ theo khoá · `m` ứng viên yếu".
- **R12** Sơ đồ focus và sơ đồ đầy đủ của hộp thoại nhận tuỳ chọn `includeCandidates` (mặc định `false`). Công tắc "Hiện cả ứng viên yếu" ở task pane và ở hộp thoại; trạng thái công tắc không lưu qua phiên. Dây `candidate` có lớp `wire-candidate` và nhãn chữ "ứng viên yếu"; trạng thái không chỉ thể hiện bằng màu.
- **R13** Hộp thoại nhận `modelView` 1.1 qua giao thức hiện có; cột trái tách hai nhóm như R08; không thêm loại message.

**Bước Đề bài và thẻ kế hoạch**

- **R14** Khi `flow.modelView` khác `null`, `flow-questions` không render câu hỏi `topic: "relationship"`; hiện một dòng: "Quan hệ: đã trả lời `x` / `y` mục cần xác nhận. Sửa ở bước 2. Hiểu dữ liệu." (`y` theo R03 phần quan hệ). Khi `null`: hành vi cũ.
- **R15** Mỗi thẻ nhánh có khối "Quan hệ kế hoạch này dùng" render từ `joinUsage` theo contract §8. Có ít nhất một mục thuộc `rejected`, `weak`, `unmeasured`, `unconfirmed`, `unresolved` → thẻ có nhãn "Cần xem lại phép nối". Không khoá nút nào vì lý do này.
- **R16** Mọi văn bản từ dữ liệu render bằng `textContent`; không `innerHTML` với dữ liệu.

**Chung**

- **R17** Không gọi AI/Codex mới; không gửi thêm dữ liệu ra ngoài; không log tên sheet/cột, giá trị ô, đường dẫn. `joinUsage` chỉ có tên bảng/cột và mã trạng thái, không có giá trị ô.
- **R18** Accessibility như 004 H15: bàn phím đi hết nhóm thu gọn, công tắc, khối kế hoạch; `aria-live` cho kết quả; không tràn ngang ở 360px; hit target ≥ 32px.
- **R19** Mọi hành vi mới có test tự động; mọi script task-pane hiện có tiếp tục chạy trong gate; required-case registry khớp discovery.
- **R20** Kiểm chứng cuối là **toàn bộ hành trình**, không chỉ test của feature (§8 RC07–RC10, T507–T509).

## 6. Luật phân loại `tier` (bắt buộc, tất định)

Với mỗi quan hệ `r` của `understand.relationships`, đặt `overlap = r.evidence.overlap`, `P(r)` = tập cặp `(fromColumns[i], toColumns[i])`.

1. `targetUnique(r)` = `r.cardinality ∈ {"N:1", "1:1"}`.
2. `mirror(r)` = quan hệ `m` có `m.fromTable = r.toTable`, `m.toTable = r.fromTable` và `P(m) = {(b, a) : (a, b) ∈ P(r)}`. Nếu nhiều hơn một → lấy `id` nhỏ nhất theo thứ tự chuỗi. Không có → `null`. `mirrorOf = mirror(r).id` hoặc `null`.
3. Xét theo thứ tự, dừng ở luật đầu tiên khớp:
   1. `overlap = 0` → `candidate`, `no_overlap`.
   2. không `targetUnique(r)`: nếu `mirror(r)` tồn tại, `targetUnique(mirror)` và `mirror.overlap > 0` → `candidate`, `mirror`; ngược lại → `candidate`, `target_not_unique`.
   3. `r.cardinality = "1:1"`, `mirror(r)` tồn tại, `mirror.cardinality = "1:1"`, `mirror.overlap > 0`, và `mirror` **thắng** `r` → `candidate`, `mirror`.
   4. còn lại → `reference`, `tierReason = null`.
4. "Thắng" ở 3.3: `overlap` lớn hơn thắng; bằng nhau thì `id` nhỏ hơn theo thứ tự chuỗi thắng.
5. Hệ quả phải được test: mọi quan hệ `fanOutRisk = "high"` là `candidate`; mọi quan hệ `reference` có `wireState ∈ {safe, orphan}`.
6. So sánh `overlap` dùng đúng giá trị số trong `understand` (đã quantize 0,001); không làm tròn lại.

## 7. Fixture tổng hợp `rel-evidence`

Dựng trong `tests/support/` (không đọc file người dùng), giá trị kỳ vọng viết tay, không import module đang test. Tối thiểu:

| Bảng | Cột | Ghi chú |
|---|---|---|
| `orders` (40 dòng) | `order_id` (duy nhất), `customer_id`, `product_id`, `region_code`, `order_date`, `amount` | Bảng lớn nhất; 3 dòng có `customer_id` không tồn tại ở `customers` |
| `customers` (10) | `customer_id` (duy nhất), `customer_name` | Đích của quan hệ có orphan |
| `products` (8) | `product_id` (duy nhất), `product_name` | Đích của quan hệ an toàn |
| `shipments` (25) | `shipment_id` (duy nhất), `order_id` (lặp), `ship_date` | `orders → shipments` theo `order_id` là `1:N`; chiều ngược là `N:1` |
| `targets` (6) | `region_code` (lặp), `month`, `target_amount` | `region_code` lặp ở cả hai bên → `N:N`, nhân dòng |
| `legacy` (5) | `product_id` (duy nhất, giá trị không trùng với `products`/`orders`) | Quan hệ khớp 0% |

T500 chạy thử fixture qua `build_understand`; nếu engine không sinh đúng các loại quan hệ trên (ví dụ không tìm được bảng fact), điều chỉnh **fixture**, không sửa engine, và ghi lại hình dạng cuối cùng vào acceptance.

## 8. Success Criteria

- **RC01** `understandHash`, `snapshotHash`, `id` câu hỏi của TP-FIN, TP-SALES, TP-UNKNOWN bằng giá trị trước feature (so trước/sau trong cùng lần chạy).
- **RC02** `tier`/`tierReason`/`mirrorOf`/`counts` của `rel-evidence`, TP-SALES, TP-FIN khớp oracle viết tay; hai lần chạy cho cùng `modelViewHash`; đầu ra hợp lệ với schema 1.1.
- **RC03** UI bước Hiểu: nhóm, dòng căn cứ, lý do, lời câu hỏi, nhãn nút, số đếm khớp contract; chuỗi lưu là chuỗi gốc.
- **RC04** Sơ đồ và hộp thoại: mặc định không có dây `candidate`; bật công tắc có đủ; bố cục tất định ở cả hai chế độ.
- **RC05** `joinUsage`: sáu `verdict` đều có test; `planHash`/`planningHash` không đổi; không xuất hiện trong Spec, Record, request Codex.
- **RC06** Bước Đề bài không lặp câu hỏi quan hệ khi có `modelView`; luồng không có `modelView` không đổi.
- **RC07** Test hành trình HTTP mới (`tests/integration/test_assistant_relationship_journey.py`) đi trọn RS19 và RS20 (a)(b)(d) bằng coordinator test server và planner giả; xác nhận nguồn giữ nguyên fingerprint.
- **RC08** Test hành trình task pane (`taskpane_assistant_journey.js` mở rộng) đi Nguồn → Hiểu → Đề bài → thẻ kế hoạch với DOM/Office giả, gồm đường khôi phục.
- **RC09** `py -m tests.live.flow_tester` chạy toàn bộ nhóm A–G cùng nhóm H mới: `fail=0`; mọi `blocked`/`notrun`/`decide` được giải thích trong acceptance.
- **RC10** `py tools/run_checks.py fast` xanh; `runtime` và full discovery không có lỗi mới so với baseline T500; 12 script task-pane bắt buộc cùng script của 004 vẫn trong gate.
- **RC11** Live Excel synthetic: chạy nếu môi trường có; không có thì `Not run`/`Blocked` kèm lý do. Mô phỏng không được ghi là bằng chứng live.

## 9. Supersession

- Feature 004 `contracts/model-view.md` §2–§3: các trường và định nghĩa `counts.needsConfirm` được bổ sung/thay bằng contract của feature này, có ghi ngày. Phần còn lại của 004 giữ nguyên.
- Feature 004 HS08 ("ba trạng thái dây"): thêm trạng thái hiển thị thứ tư `candidate` cho dây ứng viên yếu; ba trạng thái cũ không đổi nghĩa.
- `ASSISTANT_WL2.md`: câu "Candidate zero/low overlap vẫn được báo" vẫn đúng ở tầng `understand`; bổ sung rằng tầng `modelView` phân nhóm chúng.
- Feature 007 (2026-11-25) thay nhóm quan hệ và nút trả lời ở bước 2 bằng view thẻ chỉ để xem; câu hỏi quan hệ chuyển sang bước 3. Xem `specs/007-understand-data-redesign/spec.md` §11 và mục Supersession ở §2.

## 10. Assumptions & open points

- Truy cột khoá nối về nguồn dựa trên việc `columnId` của cột nguồn giữ nguyên qua `renameColumns`/`changeTypes`/`selectColumns`/`filterRows`/`sortRows` (đọc `powerquery/typed/validation.py` ngày 2026-11-23). T500 xác nhận lại bằng test; nếu sai → dừng.
- Tên bảng trong catalog nguồn của kế hoạch (`sheetName`) bằng `modelView.tables[].name` (đọc `assistant_source_catalog`). T500 xác nhận; nếu sai → dừng.
- Chưa biết test nào ghim tập khoá đóng của thẻ nhánh. T500 liệt kê; cập nhật test đó để chấp nhận `joinUsage` là thay đổi được phép và phải được ghi trong acceptance.
- `tests/live/flow_tester.py` và `flow_tester_driver.js` hiện chưa được Git theo dõi. Xử lý theo Q4 của bảng quyết định ở §2.
- Quyết định D5 (chỉ cảnh báo) có thể chưa đủ mạnh với người dùng; nâng thành ô xác nhận bắt buộc trước khi chốt là thay đổi hợp đồng luồng, cần spec riêng.
- Nhãn tiếng Việt ở contract §4–§8 là đề xuất của người thiết kế; chủ repo có thể sửa trước khi giao.

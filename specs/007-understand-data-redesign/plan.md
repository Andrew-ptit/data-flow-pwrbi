# Plan — feature 007 (thiết kế lại bước Hiểu dữ liệu, chuyển câu hỏi quan hệ sang bước Đề bài)

**Spec**: [spec.md](spec.md) · **Contract**: [contracts/data-model.md](contracts/data-model.md) · **Tasks**: [tasks.md](tasks.md) · **Evidence**: [acceptance.md](acceptance.md)
**Nền**: `feature/006-data-quality-profile` tại `d8b8f00`. Nhánh làm việc: `feature/007-understand-data-redesign`.
**Mục tiêu một câu**: bước 2 chỉ để xem với số đo trên toàn bộ dữ liệu; bước 3 hỏi đúng quan hệ bài toán cần và giữ lại kết quả cho Power BI.
**Công nghệ**: Python 3.13 chỉ dùng thư viện chuẩn; JS thuần chạy bằng Node trong test; không dependency mới; không đổi manifest/version.

Tài liệu này ghi những gì đã đọc được từ source ngày 2026-11-24 và các quyết định kỹ thuật rút ra. Nó chưa phải bằng chứng đã triển khai. Mọi dòng "đã đọc" có file kèm theo; mọi dòng "chưa kiểm" được giao cho T700.

## 1. Ràng buộc toàn cục

- Không đổi một byte: `understand`, `understandHash`, `snapshotHash`, id/câu/lựa chọn của `_questions`, `modelView` + `modelViewHash`, `dataProfile` + `profileHash`, golden WL1–WL7, `planHash`/`planningHash` của phiên **không** có `problemScope`.
- Không sửa `assistant_keys.py`, `assistant_roles.py`, `assistant_understand.py`, `assistant_model_view.py`, schema `modelView`/`dataProfile`, module `powerbi/`, Typed catalog, Problem Chain, Advanced M, backend preparation.
- Mọi thứ mới là dẫn xuất: không vào Spec, Record, `_planning` (trừ `requestHash` của phiên có `problemScope`, D13).
- Không gửi giá trị ô ở lần gọi AI thứ nhất. `AGENTS.md` được sửa trước mọi code của phần Đề bài (T720).
- Chuỗi giao diện đúng nguyên văn spec §9 và contract; render bằng `textContent`; bàn phím, `aria-live`, 360px, hit target ≥ 32px.
- Không log tên sheet/cột, giá trị ô, đường dẫn. Fixture tổng hợp; không dùng bộ VietLogix.
- TDD: test đỏ đúng lý do → code tối thiểu → xanh. Giá trị kỳ vọng viết tay, không import module đang test để tính.
- Git: `git add <từng đường dẫn>`; cấm `add -A`, `stash`, `reset`, `clean`, `--amend`, push. `tools/excel_addin/manifest.xml` giữ nguyên trạng thái ` M`.
- **Không tồn đọng**: task nào thay một hành vi thì gỡ code cũ, CSS, id, nhãn và test của hành vi đó trong chính commit ấy, hoặc trong task gỡ được nêu tên ngay sau. Không để hai đường code cùng làm một việc qua ranh giới giai đoạn. Script tạm của task nằm trong `.artifacts/` và bị xoá trước khi commit.

## 2. Kết quả đọc lại source: dùng lại, tái cấu trúc, gỡ

### 2.1 Dùng lại nguyên trạng

| Thứ có sẵn | Ở đâu | Dùng cho |
|---|---|---|
| Hồ sơ cột (`kind`, `empty`, `distinct`, `unique`, `min`, `max`) và 10 phát hiện | `sources/assistant_data_profile.py::build_data_profile` | Cột ứng viên khoá lấy thẳng từ hồ sơ (`unique` và `empty = 0`), không quét lại; mức cảnh báo ánh xạ từ `findings` |
| Luật ảnh chụp | `sources/assistant_model_view.py::grain_kind(raw_table, candidate_keys)` | Phân loại `snapshot` trên khoá đã chọn |
| Giữ hồ sơ qua giới hạn tìm khoá | `assistant_session.py::_keep_pending_profile`, `_resolve_data_profile`, `_profile_signature` | Mở rộng cùng cơ chế cho `dataModel`; không viết bản thứ hai |
| Quyền đọc giá trị | `assistant_session.py::value_access`, route `value-access`, `taskpane_flow.js::flowSetValueAccess` | Hộp hỏi quyền sau khi quét gọi lại đúng route này |
| Tiến độ theo sheet | `preparation_bridge.js::scanWorkbook` → `Đang quét sheet {i}/{n}: {tên}`; `assistant_entry.js::progress` | UD08, không thêm cơ chế |
| Truy cột kế hoạch về cột nguồn | `assistant_join_usage.py::_resolved_columns`, `_key_pairs`, `_side`, `_unresolved_item` | `joinUsage` ở phiên có phạm vi và `fixUsage` |
| Chạy Codex có schema đóng | `adapters/codex/execution.py::run_structured_process` | Adapter phạm vi bài toán |
| Đăng ký route, slot Codex | `coordinator/server.py` dòng 164 (route dùng slot `codex`) và 464–480 (bảng route) | Bốn route mới |
| Khuôn chỉ số | `powerbi/planning.py::KpiDefinition` | Tên trường của `powerBiHandoff.kpis` |
| Cách dựng fixture tổng hợp | `tests/support/relationship_fixtures.py` | `tests/support/data_model_fixtures.py` |

### 2.2 Tái cấu trúc có giới hạn (giữ nguyên hành vi, có test chặn)

| Trùng lặp đã thấy | Bằng chứng | Xử lý | Task |
|---|---|---|---|
| Ba bản `_NUMBER_RE`; hai bản `_DATE_RE`/`_DATETIME_RE`, `_example`, `MAX_TEXT_CHARS`; `_cell_kind`, `_is_code_name` là hàm riêng mà engine mới cũng cần | `assistant_data_profile.py:25–66`, `assistant_data_rules.py:25–90`, `assistant_cleaning_receipt.py:17` | Gom vào `sources/assistant_cells.py`; ba module import lại; `profileHash` của `dq-dirty`/`dq-clean`/`dq-rules` không đổi | T702 |
| Bộ kiểm "schema đóng" và bộ phân loại lỗi Codex bị chép ở ba adapter; adapter mới sẽ là bản thứ tư | `adapters/codex/quality_advice.py:53,108`, `typed.py:46,134`, `problem_chain.py:47,132` | Thêm `assert_closed_schema`, `classify_codex_failure` vào `adapters/codex/execution.py`; adapter mới và `quality_advice.py` dùng chung. `typed.py`/`problem_chain.py` không đụng (ngoài phạm vi, có test ghim điểm vá) | T722 |
| `assistant_understand.js` (641 dòng) trộn hộp thoại, sơ đồ, danh sách quan hệ, khối chất lượng và AI | `assistant_understand.js:100–177, 262–333, 516–560` | Viết lại tại chỗ thành view thẻ bảng; không tạo file thứ hai cho cùng bước | T711 |
| Nhãn quan hệ nằm trong module sơ đồ (`diagramApi.labels`) | `assistant_understand.js:14–29` | Bước 2 không còn cần; nhãn của thẻ kế hoạch nằm ở `taskpane_flow.js` | T711, T725 |

Không tái cấu trúc: `assistant_session.py` (988 dòng) và `taskpane_flow.js` (1.600 dòng) ngoài phần thêm mới và hàm bị thay. Tách hai file này là việc riêng, không có lợi ích đo được cho feature.

### 2.3 Gỡ trong feature này

| Thứ bị gỡ | Vì sao | Task |
|---|---|---|
| `excel_addin/assistant_model_diagram.js` (344 dòng), `model_dialog.html` (32), `model_dialog.js` (220); bốn route tĩnh ở `coordinator/server.py:431,444,446,447`; thẻ script ở `taskpane.html:15` | D9 | T712 |
| Trong `taskpane.html:148–176`: năm id khối chất lượng tách riêng, khối quan hệ, nút `Danh sách`/`Sơ đồ`/`Mở rộng`, công tắc ứng viên yếu, `assistant-understand-selection`, khối cảnh báo cũ | UD12–UD15 | T711 |
| CSS `wire-*`, `understand-diagram-*`, `model-dialog-*`, `understand-candidates-toggle`, `understand-quality-list`, `understand-finding` (`taskpane.css:824–858`) | Theo giao diện bị gỡ | T711, T712 |
| `taskpane_flow.js::flowRelationshipSummary`; nhãn `FLOW_JOIN_USAGE_VERDICTS` nhắc "bước 2. Hiểu dữ liệu" | Câu hỏi quan hệ đã sang bước 3 | T725 |
| `tests/taskpane/taskpane_model_diagram.js` (350), `taskpane_model_dialog.js` (622); ba ID trong `tests/required_cases.json` | UD40 | T712 |
| Flow tester: ca C4, C5, F1–F8, H4; `runDialog` và quan sát `diagram` trong driver | D14 | T713 |
| 44 ca cũ của `taskpane_assistant_understand.js` kiểm quan hệ/sơ đồ/khối chất lượng tách riêng | Thay bằng ca của view mới, cùng file | T711 |

### 2.4 Tài liệu và file tạm đã xong việc — chủ repo đã duyệt xoá ngày 2026-11-24 (D16)

Nhóm (a) xoá ở T731 (cần chép bảng quyết định và sửa liên kết trước). Nhóm (b), (c) do người điều phối xoá trước T700; kết quả ghi ở `acceptance.md`. Trong `.artifacts/` chỉ xoá log, thư mục `flow-test-*` và script debug rời; giữ hai git worktree, `spec-kit-venv` và `delegation/` (đang dùng để giao việc).

| Nhóm | Mục | Đã kiểm | Việc làm kèm |
|---|---|---|---|
| (a) Tài liệu điều phối đã dùng xong, có trong Git | `docs/current/CODEX_HANDOFF_PROMPTS.md` (986 dòng), `docs/current/CONVERSATION_LOG_2026-10-26.md` | Không file nào trong repo tham chiếu | Không |
| (a) | `docs/current/DEEPSEEK_HANDOFF.md` | Có một dòng trong `docs/current/README.md`; `specs/004…/HANDOFF.md` nhắc tới | Gỡ dòng mục lục |
| (a) | `specs/003-source-import-redesign/`: `CODEX_HANDOFF.md`, `CODEX_MASTER_PROMPT.md`, `PROMPT.txt`, `PROMPT_AUDIT.txt`, `PROMPT_CONTINUE.txt`, `STATUS_2026-11-20.md`, `agent-prompts.md`, `batch-runner.md` | Chỉ tham chiếu lẫn nhau và từ `tasks.md` của 003 | Sửa liên kết trong `tasks.md` của 003 |
| (a) | `specs/004-understand-data-step/`: `HANDOFF.md`, `MANAGER_PROMPT.txt`, `PROMPT.txt`, `SUPERVISOR.md`; `specs/005-relationship-evidence/`: `HANDOFF.md`, `PROMPT.txt` | `spec.md`/`plan.md`/`tasks.md` của 004, 005 trỏ tới bảng quyết định trong `HANDOFF.md` | Chép bảng quyết định vào `spec.md` tương ứng trước khi xoá |
| (b) Chưa vào Git | `docs/current/CODEX_HANDOFF_2026-11-22.md` | `acceptance.md` của 005, 006 nhắc tới | Xoá |
| (c) Rác cục bộ, không trong Git | `nul` (55 byte, do lỗi chuyển hướng shell) | Không ai tham chiếu | Không |
| (c) | Mockup cũ trong `.superpowers/brainstorm/1590-…/content/`: `understand-step.html`, `understand-relationships-v2.html`, `flow-overview-v3.html` | Đã bị `flow-overview-v4.html` (đầu vào của spec 004) và `understand-flow-v5.html` thay | Không |
| (c) | `.artifacts/` (462 MB, 269 mục): log, `flow-test-*`, script debug, bản ghi giao việc | Chứa **hai git worktree đang đăng ký** và `spec-kit-venv` | Xoá theo danh sách con; worktree gỡ bằng `git worktree remove` |
| (c) | `reports/audit/` (572 KB) | Chưa vào Git | Xoá |

Không thuộc diện xoá: `spec.md`/`plan.md`/`tasks.md`/`acceptance.md`/`contracts/` của 001–006 (giữ ID và bằng chứng) và mọi contract trong `docs/current/`.

## 3. Kiến trúc

```text
understand()  (assistant_session.py, cùng một khoá)
  1. dataProfile  ← build_data_profile                      (006, không đổi)
  2. dataModel    ← build_data_model(tables, dataProfile)   MỚI, không ném giới hạn
  3. understand   ← build_understand                        (bộ đo cũ; có thể ném AF_UNDERSTAND_LIMIT)
       └─ ném giới hạn → giữ (dataProfile, dataModel) chờ lần nạp mẫu khớp chữ ký
  4. modelView, questions                                   (004/005, không đổi)

Bước 3
  POST problem-scope      → Codex (chỉ cấu trúc) → build_problem_scope
  POST relationship-answer / relationship-measure / grain → cập nhật phiên, huỷ kế hoạch đang có
  POST plan-draft (hiện có) + ngữ cảnh phạm vi → confirmedJoins, requiredFixes, understand dựng từ dataModel
  thẻ nhánh: joinUsage (chế độ phạm vi), fixUsage, planUsage (không đổi)
  state: powerBiHandoff
```

Hai điểm thiết kế quyết định:

- **Ngân sách tìm khoá tính trước, không tính lúc chạy.** Chi phí mức `k` = `C(số cột ứng viên, k) × số dòng × k`; một mức chỉ được thử khi tổng chi phí tới mức đó ≤ 5.000.000. Kết quả tất định theo kích thước bảng, tính tay được, và một bảng vượt ngân sách không ảnh hưởng bảng khác. Khi được phép chạy, mỗi tổ hợp dừng ngay ở giá trị trùng đầu tiên.
- **Một ngữ cảnh phạm vi duy nhất chọn đường mới hay đường cũ.** Phiên có `problemScope` đi đường mới ở mọi chỗ (request planner, `requestHash`, `joinUsage`); phiên không có đi đường cũ byte-đối-byte. Không có trạng thái lai.

## 4. Bản đồ file

**Tạo mới**

| File | Trách nhiệm |
|---|---|
| `pbip_assistant/sources/assistant_cells.py` | Nhận dạng ô, tên cột mã, ví dụ, hằng số dùng chung |
| `pbip_assistant/sources/assistant_data_model.py` | Khoá, grain, loại bảng, quan hệ, mức cảnh báo, ba mã mới, `dataModelHash`, kiểm grain, đo cặp cột |
| `pbip_assistant/sources/assistant_problem_scope.py` | Gói gửi AI lần 1, lọc phản hồi, `JoinLookup`, `confirmedJoins`, `requiredFixes`, khối `understand` cho planner |
| `pbip_assistant/sources/assistant_fix_usage.py` | `fixUsage` của thẻ nhánh |
| `pbip_assistant/sources/assistant_powerbi_handoff.py` | `powerBiHandoff` |
| `pbip_assistant/adapters/codex/problem_scope.py` | Runner Codex cho phạm vi bài toán |
| `pbip_assistant/coordinator/endpoints/assistant_scope.py` | Bốn route mới, lớp HTTP mỏng |
| `pbip_assistant/schemas/`: `assistant_data_model.schema.json`, `assistant_problem_scope.schema.json`, `assistant_powerbi_handoff.schema.json`, `assistant_fix_usage.schema.json`, `codex_problem_scope_response.schema.json` | Schema đóng |
| `pbip_assistant/excel_addin/assistant_problem_scope.js` | View phạm vi bài toán ở bước 3 |
| `tests/support/data_model_fixtures.py`; `tests/fixtures/assistant/data_model/*.json` | Fixture `ud-supply` và đáp án |
| `tests/unit/`: `test_assistant_cells.py`, `test_assistant_data_model.py`, `test_assistant_problem_scope.py`, `test_assistant_fix_usage.py`, `test_assistant_powerbi_handoff.py`, `test_codex_problem_scope.py` | Test engine |
| `tests/contracts/test_data_model_contract.py`; `tests/integration/`: `test_assistant_data_model_api.py`, `test_assistant_problem_scope_api.py`, `test_assistant_scope_journey.py`; `tests/taskpane/taskpane_assistant_problem_scope.js` | Test hợp đồng, HTTP, task pane |

**Sửa**: `sources/assistant_session.py`, `assistant_join_usage.py`, `assistant_data_profile.py`, `assistant_data_rules.py`, `assistant_cleaning_receipt.py`; `adapters/codex/assistant_plan.py`, `execution.py`, `quality_advice.py`; `coordinator/server.py`, `coordinator/endpoints/assistant.py`; `excel_addin/assistant_understand.js` (viết lại), `assistant_entry.js`, `taskpane_flow.js`, `taskpane.js`, `taskpane.html`, `taskpane.css`; test liên quan; `tests/required_cases.json`; `AGENTS.md`; owner docs.

**Xoá**: mục 2.3.

## 5. Giai đoạn, làn việc và người phụ trách

| Vai | Việc | Vùng file được sửa |
|---|---|---|
| **Điều phối** | T700 và bốn cổng giai đoạn; soạn đề bài từng task; tự chạy lại lệnh kiểm chứng và flow tester; ghi `acceptance.md` | `specs/007-understand-data-redesign/`; không code sản phẩm |
| **Làn E** — engine, server (Python) | T701–T705, T721–T724, T726 | `pbip_assistant/sources`, `adapters`, `coordinator`, `schemas`; `tests/unit`, `contracts`, `integration`, `support`, `fixtures` |
| **Làn U** — task pane (JS/HTML/CSS) | T710–T712, T725 | `pbip_assistant/excel_addin`, `tests/taskpane`; chạm `coordinator/server.py` chỉ để thêm/gỡ route asset |
| **Làn Q** — hành trình, mô phỏng | T713, T727 | `tests/live/flow_tester.py`, `flow_tester_driver.js`, test hành trình |
| **Làn D** — tài liệu, dọn dẹp | T720, T730–T732 | `AGENTS.md`, `docs/current/`, `specs/` |
| **Chủ repo** | Tự kiểm bằng Excel thật và Codex thật sau khi feature xong; quyết các điểm dừng | — |

| Giai đoạn | Task | Người dùng thấy gì sau giai đoạn | Cổng |
|---|---|---|---|
| 0. Nền | T700 | Chưa có | Baseline và phép đo D12 |
| A. Đo đúng | T701–T705 | Chưa có (server đã trả `dataModel`) | T706 |
| B. Bước 1–2 | T710–T713 | Hỏi quyền sau khi quét; màn thẻ bảng; không còn sơ đồ | T714 |
| C. Bước 3 | T720–T727 | Phân tích đề bài, câu hỏi quan hệ, bước sửa, lưu cho Power BI | T728 |
| D. Dọn dẹp, chốt | T730–T733 | Không đổi hành vi | T733 |

Thứ tự mặc định là tuần tự theo số task trên một working tree. Có ba chỗ chạy song song được, chỉ khi mỗi làn có git worktree riêng và điều phối gộp ở cổng: T702–T705 (E) với T710 (U); T711 (U, dựa trên fixture của T701) với T703–T705 (E); T725 (U, dựa trên fixture của T721) với T722–T724 (E). `tests/required_cases.json` là file tranh chấp duy nhất; làn commit sau nối ID của mình vào bản mới nhất.

## 6. Kiểm thử theo giai đoạn

| Giai đoạn | Unit (engine thuần) | Contract | Integration (HTTP) | Task pane (Node) | Mô phỏng / live |
|---|---|---|---|---|---|
| A | `test_assistant_cells`, `test_assistant_data_model` | `test_data_model_contract`; `test_data_profile_contract` giữ xanh | `test_assistant_data_model_api` | — | — |
| B | — | `test_taskpane_asset_routes`, `test_taskpane_asset_order` | `test_excel_addin_server` (asset cũ trả 404) | `taskpane_assistant_entry`, `taskpane_assistant_understand` (viết lại), `taskpane_assistant_journey` | Flow tester nhóm C, F (gỡ), H, I, J |
| C | `test_assistant_problem_scope`, `test_assistant_fix_usage`, `test_assistant_powerbi_handoff`, `test_codex_problem_scope`; thêm ca vào `test_assistant_join_usage`, `test_assistant_plan_draft` | Schema phạm vi, handoff, `fixUsage` | `test_assistant_problem_scope_api`, `test_assistant_scope_journey` | `taskpane_assistant_problem_scope`, `taskpane_assistant_flow`, `taskpane_assistant_journey` | Flow tester nhóm K mới |
| D | — | Registry bằng discovery | — | — | `fast` đầy đủ, flow tester đầy đủ; `runtime`, live Excel, live Codex: `Pass`/`Blocked`/`Not run` kèm lý do |

Mỗi cổng giai đoạn chạy: test của giai đoạn; `py -m unittest tests.taskpane.test_taskpane_js -v`; `py tools/run_checks.py fast --quiet`; so `understandHash`/`snapshotHash`/id câu hỏi/`modelViewHash`/`profileHash` với baseline T700; và phép quét tồn đọng của giai đoạn (lệnh `rg` ghi trong task cổng). Số ca không được giảm ngoài danh sách gỡ ở mục 2.3; mỗi ca gỡ có ca thay thế được nêu tên trong `acceptance.md`.

## 7. Điểm cần soi khi review

1. **Khoá lệch định dạng** (`"001"` ở bảng này, `"1"` ở bảng kia): tỉ lệ khớp thấp nên quan hệ không hiện; người dùng chọn tay cũng bị từ chối `no_overlap`. Người dùng phải thấy lý do. Test ở T704, T723.
2. **Hai cột cùng bảng chuẩn hoá ra cùng tên** (`product_id`, `Product ID`): mỗi cột là một ứng viên riêng, không ghi đè nhau. Test ở T704.
3. **Nguồn đổi giữa lúc phân tích đề bài và lúc trả lời quan hệ**: câu trả lời cũ không được áp vào snapshot mới; route trả `AF_STAGE_INVALID`, task pane về bước Nguồn. Test ở T723, T727.
4. **Bấm đúp và đổi ý nhanh** trên `Phân tích đề bài`, `Cho phép`, `Đúng`: đúng một request; kết quả của request cũ không ghi đè lựa chọn mới. Test ở T710, T725.
5. **Bảng rất rộng hoặc chỉ một bảng**: trên 200 cột thì cắt có ghi chú; một bảng thì bước 3 không hỏi gì và vẫn lập kế hoạch được. Test ở T703, T721.
6. **Tên bảng/cột chứa HTML hoặc rất dài**: hiện dạng chữ, không vỡ bố cục 360px. Test ở T711, T725.

## 8. Rủi ro đã biết

- Bộ đo cũ vẫn chạy và vẫn có thể ném `AF_UNDERSTAND_LIMIT`; khi đó stage `understood` có được nhờ lần nạp mẫu, còn màn hình dùng số đo toàn bộ đã giữ. T705 chứng minh bằng fixture `ud-supply`.
- Planner là bên viết bước sửa định dạng; máy chỉ yêu cầu và đối chiếu. Kế hoạch thiếu bước chỉ bị gắn nhãn.
- Chưa đo thời gian lần gọi AI thứ nhất; chủ repo tự đo sau bằng Codex thật (D12). Chưa kiểm phần sinh M của `table.changeTypes` có culture cho kết quả giống bộ tính local; thuộc T700.
- Gỡ sơ đồ làm số ca giảm; danh sách ca gỡ và ca thay thế phải nằm trong `acceptance.md`.

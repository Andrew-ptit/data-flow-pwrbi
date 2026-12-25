# Assistant WL2 — Hiểu dữ liệu

WL2 là engine slice tất định, không gọi AI, không phải Excel runtime verification.
Phạm vi là Pha 1 của ASSISTANT_FLOW_SPEC v1.1; đầu vào là raw tables và snapshot từ WL1.

| Module | API |
|---|---|
| sources/assistant_keys.py | candidate_keys, foreign_key_candidates, relationships, key_report, has_finance_schema |
| sources/assistant_roles.py | structural_roles, column_roles, assumption_ledger, warning_classification |
| sources/assistant_understand.py | build_understand, understand_hash |

Assembler xác minh hash snapshot và các field profile WL1 sở hữu trước khi bind raw table copies.
Hỗ trợ snapshot WL1 runtime và snapshot fixture canonical; không đọc fixture hoặc file nguồn trong assembler.
ID được bind từ snapshot đã kiểm, không hardcode ID/tên fixture hoặc mutate raw/snapshot.
snapshotHash trong output luôn bằng hash của snapshot được caller cung cấp.

## Khóa và quan hệ

Khóa ứng viên đo trên toàn bộ dòng thô: unique đúng tuyệt đối, không null; không dùng ratio làm tròn để quyết định.
Composite key phải tối thiểu; GL.(DocNo,LineNo) không unique và GL raw vẫn có 31 dòng.
View quan hệ ledger được nhận từ schema: exact-row dedupe, Month từ các ngày ISO nhất quán.
FX lookup dùng các dòng RateType=average. Các bảng khác không bị tự dedupe.
orphan đếm số dòng trái không có tuple khóa bên phải; overlap=(rows-orphan)/rows.
Overlap và inflationFactor dùng Decimal, quantize 0.001, ROUND_HALF_UP; score=overlap.
Fan-out mô phỏng left join bằng multiplicity, không tạo payload joined rows.
rowsAfter>rowsBefore luôn fanOutRisk=high và needs_confirm.
Theo quyết định người dùng, cardinality phản ánh uniqueness: 1:1, N:1, 1:N hoặc N:N.
Generic có orphan cần xác nhận; finance pack dùng ngưỡng overlap 0.5 trên phân số gốc.
Finance schema được dò từ cột tài khoản và FX, không dựa vào tên bảng.
Candidate zero/low overlap vẫn được báo; không coi zero overlap là bằng chứng role/FK thực.
Tầng `modelView` 1.1 (feature 005) phân nhóm các quan hệ này: chỉ quan hệ có cột đích duy nhất và có giá trị khớp là `reference`; phần còn lại là `candidate` kèm lý do. `understand.relationships` vẫn giữ nguyên.

## Vai, nghĩa cột và ledger

Fact lớn nhất cần repeated FK và ít nhất hai bảng đích có overlap dương; được phép có row PK unique.
Không đủ bằng chứng fact thì báo lỗi, không gán theo tên.
Dim dựa trên full raw PK; partial non-PK lookup từ fact ưu tiên hơn candidate N:N phụ.
Bridge chỉ khi có N:N; mọi role có evidence đo được và confidence 0..1, không verified.
column_roles trả proposal riêng; không sửa type/role trong snapshot WL1.
Currency ưu tiên role currency khi đồng thời là khóa, vẫn giữ evidence khóa theo lựa chọn người dùng.
Date/amount dùng ngưỡng 95%; percent theo tên; text cần distinctRatio ít nhất 0.5.
Không đủ bằng chứng thì null/unknown; Segment2 giữ unknown.
Ledger chỉ phát data và pack thực sự được chọn; không bịa history/user hoặc provenance llm.
Thiếu average được dùng là blocker; closing hoặc rate không dùng chỉ warning.
Diagnostic không echo currency cell tùy ý, chỉ mã có format phù hợp hoặc thông báo đếm chung.

## Hash, giới hạn và kiểm tra

understandHash bind snapshotHash, pack, roles, relationships, assumptions, warnings và variant metadata.
Hash dùng canonical_hash của WL1; cùng input cho cùng output; nguồn vẫn chỉ đọc.
Composite pool tối đa 16 cột, 100.000 combinations và 5.000.000 row×column evaluations mỗi bảng.
FK/relationship giới hạn 10.000 candidate và 5.000.000 row×column evaluations; vượt cap báo lỗi rõ.
Golden chỉ so cặp/giá trị dẫn xuất đã quy định; cho phép superset, không so prose role/ledger/warning/hash.
Chạy: py -m unittest tests.contracts.test_assistant_wl2 -v
Unit: py -m unittest tests.unit.test_assistant_keys tests.unit.test_assistant_roles tests.unit.test_assistant_understand -v
Hồi quy: py tools/run_checks.py fast

Chưa làm WL3+, Decision Brief, UI, HTTP/Office wiring hoặc ghi workbook.
Không gọi AI/LLM/Codex/network; không xác nhận policy nghiệp vụ hoặc KPI.
Các test synthetic và engine không thay cho kiểm chứng Excel/Power BI Desktop.

## modelView và grainKind (feature 004 — đang triển khai T401–T408)

- `sources/assistant_model_view.py` (mới, T402): `grain_kind`, `build_model_view`, `model_view_hash` — thuần, không I/O, không import coordinator/Office/Codex adapter.
- `modelView` là khung nhìn dẫn xuất cấp trên trả kèm `understand`/`state`; không đổi `understand`/`understandHash`, không tham gia `planningHash`, `specFingerprint` hay Record. Schema đóng: `pbip_assistant/schemas/assistant_model_view.schema.json`.
- `grainKind` theo spec 004 §6: `snapshot` khi có khóa ứng viên ≥ 2 cột gồm đúng 1 cột ngày, ≥ 3 ngày khác nhau và ≥ 50% tổ hợp thực thể lặp lại; `event` khi có cột ngày mà không thỏa snapshot; `unknown` khi không có cột ngày hoặc bảng 0 dòng. Ngưỡng 95% / 3 / 50% là hằng số có tên, test ở biên.
- Bảng `snapshot` không phải `dim`/`lookup` sinh câu hỏi `topic: "grain"`; id các câu hỏi hiện có không đổi.
- `measuredOn = full` khi nạp `compute`, `sample` khi `discover`; `rowCount` là tổng dòng nguồn, `measuredRows` là số dòng engine đo.
- Vượt giới hạn tính toán WL2 ("exceeds the bounded …") hoặc giới hạn request → `AF_UNDERSTAND_LIMIT` (HTTP 409, mã mới duy nhất của feature); task pane lùi về `discover` đúng một lần và hiện cảnh báo "đo trên mẫu".
- `modelView` không chứa giá trị ô hay evidence thô; ngoại lệ duy nhất là `dateRange.min/max` (hai ngày ISO, chỉ hiển thị local, không log, không đưa vào request Codex).

## Quan hệ có căn cứ khoá (feature 005 — contract; engine T502–T503, UI T504–T506)

- `modelView` schema 1.1 thêm sáu trường cho mỗi quan hệ: `tier` (`reference` | `candidate`), `tierReason` (`null` | `no_overlap` | `target_not_unique` | `mirror`), `mirrorOf`, `targetUnique`, `nameMatch`, `typeMatch`. `counts` thêm `referenceRelationships`, `candidateRelationships`.
- Luật phân loại tất định ở `specs/005-relationship-evidence/spec.md` §6: `targetUnique` khi `cardinality ∈ {N:1, 1:1}`; `overlap = 0` → `candidate/no_overlap`; cột đích không duy nhất → `candidate/target_not_unique` hoặc `candidate/mirror` nếu chiều ngược là quan hệ theo khoá; cặp `1:1` hai chiều thì chiều thắng theo `overlap` rồi `id`. Mọi quan hệ `fanOutRisk = high` là `candidate`.
- `counts.needsConfirm` = số câu hỏi `role` + `grain` + câu hỏi `relationship` gắn với quan hệ `reference`. Ứng viên yếu không tính vào mục cần xác nhận.
- Bước Hiểu chỉ hỏi quan hệ có **đúng về cấu trúc** không; chuỗi lưu trong `flow.answers` vẫn là `Xác nhận` / `Không nối` / `Cần làm rõ`.
- `joinUsage` trên thẻ nhánh là dữ liệu dẫn xuất theo contract 005 §6–§8: liệt kê phép nối của kế hoạch, truy về cột nguồn bằng `columnId`, đối chiếu với quan hệ đã đo và câu trả lời. Đây là **cảnh báo**, không phải blocker mới, không khoá nút, không vào `planHash`/`planningHash`/Spec/Record/request Codex.
- Planner vẫn nhận toàn bộ `understand.relationships` như hiện nay; lọc dữ liệu gửi planner là việc của feature sau.
- Từ 2026-11-25 (feature 007), phiên có `problemScope` gửi planner `relationships`/`roles` dựng từ `dataModel`; phiên không có `problemScope` giữ request cũ byte-đối-byte.
- Trạng thái: contract, schema và fixture ở T501; engine `tier`/`counts` ở T502; `joinUsage` ở T503; UI bước Hiểu/sơ đồ/hộp thoại/Đề bài ở T504–T506. Các mục này **chưa** có trong bản phát hành.

## dataModel và phạm vi bài toán (feature 007 — đã có trong working tree; live Excel `Not run`)

- `sources/assistant_data_model.py` dựng khung nhìn dẫn xuất `dataModel` (schema đóng `1.0`) bên cạnh `understand`: khoá/grain từng bảng (tối đa 3 cột; ngân sách `KEY_EVALUATION_BUDGET = 5.000.000` tính trước theo `C(số cột ứng viên, k) × dòng × k`), loại bảng `event`/`snapshot`/`lookup`/`bridge`/`unknown`, quan hệ trực tiếp có cột đích là khoá đơn, `matchRate` đo trên toàn bộ dòng đã đo, và mức cảnh báo ba bậc.
- Vượt ngân sách tìm khoá chỉ làm grain của đúng bảng đó `unknown`/`budget`; vượt ngân sách đo cặp chỉ làm đúng cặp đó `unmeasured`; không phép đo nào kéo phép khác về mẫu. `understand` vẫn chạy như cũ cho planner và vẫn có thể ném `AF_UNDERSTAND_LIMIT`; khi đó task pane nạp lại mẫu một lần nhưng `dataModel`/`dataProfile` giữ số đo toàn bộ đã tính.
- Ba mã mới `DQ_CONSTANT_COLUMN`, `DQ_DISCOUNT_OVER_TOTAL`, `DQ_OUTLIER` chỉ nằm trong `dataModel`, không thêm vào schema `dataProfile` 1.1.
- `sources/assistant_problem_scope.py` lọc phản hồi AI lần 1 theo cấu trúc đã đo, tra đường nối ngắn nhất (tối đa 3 chặng), giữ câu trả lời trong phiên và dựng `confirmedJoins`/`requiredFixes`/`understand` cho planner ở phiên có `problemScope`.
- Bước Hiểu chỉ để xem; câu hỏi quan hệ chuyển sang bước 3. `understand`, `understandHash`, `snapshotHash`, `modelView`, `profileHash`, `dataProfile` và request planner của phiên không có `problemScope` không đổi.
- Chi tiết: `specs/007-understand-data-redesign/spec.md` §6–§7 và `specs/007-understand-data-redesign/contracts/data-model.md`.

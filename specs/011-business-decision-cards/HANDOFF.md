# Bàn giao 011 · BD-T01 → BD-T09

**Cập nhật** 2026-12-06 · **Người nhận** DeepSeek · **Người kiểm** Devin · **Nghiệp vụ** [spec.md](spec.md) · **Kế hoạch** [plan.md](plan.md) · **Bằng chứng** [acceptance.md](acceptance.md)

Khi tài liệu này và spec khác nhau, **spec thắng**. Chỗ chưa rõ: dừng, ghi câu hỏi vào §12, không tự chọn. Tài liệu này dựa trên các tên do 010 tạo ra (`assistant_decision_ledger.py`, route `decision`, `state()["decisions"]`); nếu 010 đã đặt tên khác thì dùng tên thật trong code và ghi chú ở §12.

## 0. Trước khi viết code

1. Đọc `AGENTS.md`; `spec.md`, `plan.md` của 011; `specs/010-plan-gate-decisions/spec.md` và `HANDOFF.md`; hợp đồng `specs/007-understand-data-redesign/contracts/data-model.md` (§5, §6, §8, §9); phần bản ghi quyết định trong `docs/current/ASSISTANT_V2_BUILD_SPEC.md`.
2. **Điều kiện bắt đầu:** bảng "Kiểm soát" của `specs/010-plan-gate-decisions/acceptance.md` ghi **Chấp nhận** cho PG-T09. `git status --short` không còn file đã theo dõi nào bị sửa.
3. Tạo nhánh `feature/011-business-decision-cards` từ đầu nhánh của 010.
4. Ranh giới không được vượt:
   - Không sửa `pbip_assistant/powerquery/**`, `_questions`, `assistant_model_view.py`, `assistant_reconcile_v2.py`. Không đổi `understandHash`, `snapshotHash`, `modelViewHash`, `profileHash`, `dataModelHash`, `reconcileHash`.
   - Không thêm trường vào `dataProfile`, `dataModel` hay kết quả đối soát.
   - Không có lần gọi Codex mới. Gói gửi khi phân tích đề bài vẫn chỉ gồm cấu trúc.
   - AI không tạo, sửa, xóa quyết định; không chọn sẵn phương án. Không ô nào chọn sẵn trên giao diện.
   - Thẻ không ghi vào workbook nguồn. Bản ghi và nút lưu trong workbook không chứa giá trị ô, ghi chú hay tổng tiền theo thẻ.
   - Kết luận `mismatch` không có đường vượt qua. Không coi `unverifiable` là khớp.
   - Bản ghi 2.0 và nút 1.0 đã có phải vẫn xác minh đạt; không chuyển đổi ngầm.
   - Mọi phép tính tiền dùng `Decimal`. Không log giá trị ô. Không dùng dữ liệu thật hay `meridian_fmcg/`. Không thêm thư viện ngoài. Không đổi phiên bản ứng dụng.
   - Không dùng `git add .`; không push, không rebase.
5. Mỗi task: ca đỏ → xác nhận đỏ đúng lý do → sửa nhỏ nhất → xanh → hành trình bị ảnh hưởng → thêm ca vào `tests/required_cases.json` → một commit `BD-Txx: <việc>` → một dòng nhật ký.

## 1. BD-T01 · Fixture `F011`

`tests/support/decision_cards_fixture.py`. Mọi ô là chuỗi; kiểu dữ liệu sạch (không có lỗi Tầng 1).

Bảng `sales`, 200 dòng:

| Cột | Giá trị |
| --- | --- |
| `txn_id` | `T0001` … `T0200` |
| `rep_id` | dòng 1–180 lặp `R01`…`R05`; dòng 181–200 trống |
| `qty` | `10`; riêng dòng 177–184 là `-2` |
| `unit_price` | `100`; riêng dòng 161–164 là `0` |
| `discount_pct` | dòng 1–100 là `0`; dòng 101–200 là `10` |
| `amount` | `qty` × `unit_price` của chính dòng đó |
| `bonus` | dòng 1–190 là `5`; dòng 191–200 trống |

Bảng `reps`, 5 dòng: `rep_id`, `rep_name`.

Kỳ vọng độc lập (hằng số trong ca kiểm):

| Điều | Giá trị |
| --- | --- |
| Tổng `amount`, `qty`, `bonus` | 186400; 1904; 950 |
| T1 `rep_id` | 20 dòng; `amount` 15200 |
| T2 `sales` | 8 dòng (177–184); `amount` −1600; trùng T1: 4 dòng |
| T3 `unit_price` | 4 dòng (161–164); `amount` 0 |
| T4 | `amount = qty × unit_price` đúng 200/200; `discount_pct` khác 0 ở 100 dòng |
| T5 `bonus` | 10 ô trống (191–200); cả 10 trùng T1 |
| T1 Bỏ + T2 Tính vào | 180 dòng; 171200 |
| T1 `N/A` + T2 Tính vào | 200 dòng; 186400; nhóm `N/A` 15200 |
| T1 `N/A` + T2 Loại ra | 192 dòng; 188000; nhóm `N/A` 16000 |
| T1 Bỏ + T2 Loại ra | 176 dòng; 172000 |
| T2 Tách | phần không âm 188000; phần âm −1600 |
| T3 Loại | 196 dòng; `amount` 186400; `qty` 1864 |
| Nhân thêm `(1 − discount_pct/100)` | 177760 |

## 2. BD-T02 · Module thẻ `assistant_decision_cards.py`

Thuần: không I/O, không AI, không sửa đầu vào. Đầu vào: phạm vi, `dataModel`, bảng đã đo đầy đủ (như `_measurement_inputs()`), gợi ý đã lọc. Ô số là ô khớp `NUMBER_RE` sau khi cắt khoảng trắng; ô khác không tham gia tổng.

**"Cột bài toán dùng"** = cột có trong `problemScope.uses`. **Cột đo** của một bảng = các cột kiểu số thuộc `uses` của bảng đó, theo thứ tự trong `uses`, tối đa ba.

| `kind` | Phạm vi thẻ | Điều kiện máy tự tạo | Điều kiện khi có gợi ý của AI | `choices` |
| --- | --- | --- | --- | --- |
| `card_missing_link` | một cột | Cột bài toán dùng; `is_code_name` hoặc là cột nguồn của một quan hệ/đường nối trong phạm vi; có ô trống ở dòng không trống hoàn toàn | Cột bài toán dùng bất kỳ có ô trống như trên | `drop`, `na`, `keep_blank`, `other` |
| `card_negative` | một bảng | Có cột số bài toán dùng với ô âm và số ô âm × 2 < số ô số; gộp mọi cột như vậy | Bỏ điều kiện "× 2 <" | `include`, `exclude`, `split`, `other` |
| `card_zero` | một cột | Cột số bài toán dùng; 0 < số ô bằng 0 ≤ 5% số ô số | Bỏ ngưỡng 5%; vẫn cần ít nhất một ô bằng 0 và ít nhất một ô khác 0 | `keep`, `exclude`, `other` |
| `card_formula` | một bảng | Quan hệ tích (bên dưới) được chứng minh; bảng có cột tỷ lệ; bài toán dùng cột kết quả hoặc cột tỷ lệ | Không nới | `confirm`, `reject`, `other` |
| `card_blank_number` | một cột | Cột số bài toán dùng, không phải `is_code_name`; có ô trống ở dòng không trống hoàn toàn | Như máy | `ignore`, `zero`, `drop`, `other` |

`other` được xử lý như phương án không đổi dữ liệu: `keep_blank`, `include`, `keep`, `reject`, `ignore`.

**Quan hệ tích.** Dùng lại `_product_candidates` và `_product_holds` của `assistant_data_rules.py` (nhập, không chép). Một quan hệ được chứng minh khi đúng trên **mọi** dòng có đủ ô số của các cột tham gia, số dòng đó ≥ 5 và cột kết quả có ít nhất 3 giá trị khác nhau. Lấy quan hệ đầu tiên theo thứ tự của `_product_candidates`. **Cột tỷ lệ**: cột kiểu số của bảng, không tham gia quan hệ, mọi ô số nằm trong [0, 100], có ít nhất một ô khác 0.

**Hình dạng một thẻ:**

```json
{"kind": "card_missing_link", "tableId": "...", "tableName": "sales", "column": "rep_id",
 "columns": ["rep_id"], "origin": "measured", "hinted": false, "measuredOn": "full",
 "rows": 20, "measures": [{"column": "amount", "total": "15200"}],
 "overlaps": [{"kind": "card_negative", "column": null, "rows": 4}],
 "options": [{"id": "drop", "rows": 180, "measures": [{"column": "amount", "total": "171200"}]},
             {"id": "na", "rows": 200, "measures": [{"column": "amount", "total": "186400"}]},
             {"id": "keep_blank", "rows": 200, "measures": [{"column": "amount", "total": "186400"}]}],
 "formula": null}
```

- `total` là chuỗi thập phân chuẩn hóa như `_number` của đối soát. `options` không gồm `other`.
- Hệ quả của mỗi phương án được tính **riêng cho thẻ đó**, coi các thẻ khác ở phương án không đổi dữ liệu.
- `card_negative`: `options` của `split` có thêm `"parts": [{"label": "nonNegative", "total": ...}, {"label": "negative", "total": ...}]` cho từng cột đo.
- `card_blank_number`: mỗi phương án có thêm `"nonNull"` (số ô có giá trị của cột sau phương án).
- `card_formula`: `formula` = `{"result", "factors": [a, b], "minus": c | null, "holds": n, "of": n, "rateColumn", "rateNonZero"}`; `options` rỗng.
- `origin`: `"measured"` khi thỏa điều kiện máy; `"ai"` khi chỉ thỏa điều kiện có gợi ý. `hinted` là `true` khi có gợi ý trùng.
- Bảng có `measuredOn.mode` khác `full`: vẫn tạo thẻ, `measuredOn` là `"head"`.
- Thứ tự: theo bảng, rồi `card_missing_link`, `card_negative`, `card_zero`, `card_blank_number`, `card_formula`, rồi tên cột.

**Ca kiểm tối thiểu:** BD-AC01, BD-AC02 đúng bảng kỳ vọng; từng điều kiện ở biên (5% đúng ngưỡng và vượt ngưỡng; ô âm đúng một nửa; quan hệ sai một dòng thì không có thẻ T4; không có cột tỷ lệ thì không có thẻ T4); thẻ không chứa giá trị ô nào ngoài tên cột và số tổng.

## 3. BD-T03 · Thẻ vào sổ quyết định

- Mỗi thẻ là một mục của sổ 010. Khóa: `"dk_" + canonical_hash([kind, tableId, column or ""])[7:19]`. Chữ ký: `canonical_hash` của thẻ sau khi bỏ `hinted`.
- `scope_decisions` của 010 trả cả mục Tầng 1 và thẻ; mỗi thẻ mang nguyên hình dạng ở §2 cùng `key`, `signature`, `choices`, `choice`, `note`.
- **Thay khung thiếu mã của 010:** cảnh báo `DQ_MISSING_VALUE` mức 1 không còn sinh mục `missing_key`; thay bằng thẻ `card_missing_link` của cùng cột. `_required_fixes()` đưa `drop_blank_key` vào khi và chỉ khi thẻ đó có `choice == "drop"`.
- Khóa `AF_DECISION_REQUIRED`, hủy kế hoạch khi đổi quyết định, quy tắc nhớ và xóa: dùng nguyên của 010, không viết lại.
- Bảng đo phần đầu: thẻ vẫn bắt buộc quyết.

**Ca kiểm tối thiểu:** BD-AC11; "amount theo rep" chưa quyết → 409 `AF_DECISION_REQUIRED`, `state()["decisions"]` có năm thẻ chưa chọn; các ca của 010 về `missing_key` được chuyển sang thẻ (ghi vào bảng ca đã sửa).

## 4. BD-T04 · Gợi ý thẻ từ AI

- `codex_problem_scope_response.schema.json`: thêm trường **tùy chọn** `cardHints`, mảng tối đa 20 mục `{"type", "table", "column"}`; `type` ∈ `missing_link`, `negative`, `zero`, `formula`, `blank_number`; `column` là chuỗi hoặc `null`. `additionalProperties` vẫn là `false`. Cập nhật phép kiểm schema đóng trong `adapters/codex/problem_scope.py`.
- Chỉ dẫn gửi Codex thêm một câu: được nêu `cardHints` cho cột có thể cần người dùng quyết cách tính; chỉ dùng năm loại đã cho; không nêu phương án.
- `build_problem_scope`: lọc gợi ý. Bỏ mục có `type` lạ, bảng hoặc cột không tồn tại, cột không thuộc `uses` (với `negative` và `formula`: bảng không thuộc `uses`), mục trùng. Phạm vi thêm trường `cardHints` (danh sách đã lọc, có thể rỗng); phạm vi do người dùng chọn có `cardHints: []`. `scopeHash` giữ nguyên công thức.
- Gợi ý chỉ nới điều kiện tạo thẻ theo cột "khi có gợi ý" ở §2. Không có bằng chứng đo được thì không có thẻ.

**Ca kiểm tối thiểu:** BD-AC07; phản hồi không có `cardHints` vẫn hợp lệ; 21 gợi ý bị schema từ chối.

## 5. BD-T05 · Planner, câu hỏi cũ, giả định

- Payload của `plan_draft` thêm `businessDecisions`: `[{"type", "table", "column", "choice"}]` cho mọi thẻ đã quyết, `choice` là id phương án (với `other`: id của phương án không đổi dữ liệu tương ứng). Không có ghi chú, không có số. Chỉ dẫn thêm: kế hoạch phải thực hiện đúng từng mục; `na` nghĩa là thay ô trống của cột bằng chữ `N/A`; `split` nghĩa là cho ra hai cột số; `confirm` của `formula` nghĩa là không áp cột tỷ lệ lên cột kết quả lần nữa. `draftInputs` ghi `businessDecisions`; `requestHash` gồm nó.
- Câu trả lời của câu hỏi cũ: `plan_draft` từ chối `answers` khác rỗng với `INVALID_REQUEST` khi phiên có `dataModel`. Giao diện không còn gửi. Phiên chỉ có số đo mẫu giữ hành vi cũ.
- Giả định: phiên giữ `self._assumption_reviews: dict[int, str]` theo `planningHash`. Route `POST /api/assistant/assumption-review`, body đúng bằng `{"planningHash", "index", "verdict"}`, `verdict` ∈ `accepted`, `rejected`. Lập lại kế hoạch thì xóa. `state()` thêm `assumptionReviews`.
- `freeze`: từ chối với `AF_ASSUMPTION_REVIEW_REQUIRED` (409) khi còn giả định chưa xem hoặc có giả định `rejected`.

**Ca kiểm tối thiểu:** BD-AC08, BD-AC09; payload gửi runner giả không chứa ghi chú, câu trả lời dạng chữ hay giá trị ô.

## 6. BD-T06 · Số đối chứng theo quyết định

Module thuần `assistant_decision_check.py`. Không sửa `assistant_reconcile_v2.py`; được nhập `_branch_total`, `_amount`, `_number` từ đó.

```python
def decision_check(branch: dict, cards: list[dict], tables: list[dict]) -> dict:
    """→ {"verdict": "match" | "mismatch" | "unverifiable" | "none",
          "checks": [{"key", "kind", "verdict", "reason", "expected", "actual"}]}"""
```

1. Không có thẻ nào đã quyết trong phạm vi → `verdict: "none"`, `checks: []`.
2. **Cột kiểm:** `branch["controlTotal"]` phải khác `null` và `sourceColumn` của nó phải là tên cột của đúng một bảng nguồn trong kế hoạch (cùng cách xác định như `_control_basis`). Không thỏa → mọi thẻ `unverifiable`, `reason: "no_control_column"`.
3. **Tập dòng theo quyết định** của bảng đó: mọi dòng đã đo, trừ dòng bị loại bởi bất kỳ thẻ nào của bảng: `card_missing_link` = `drop` (ô cột đó trống); `card_negative` = `exclude` (bất kỳ cột gộp nào âm); `card_zero` = `exclude` (ô cột đó bằng 0); `card_blank_number` = `drop` (ô cột đó trống). Phương án khác không loại dòng.
4. **Tổng kỳ vọng** = tổng ô số của cột kiểm trên tập dòng đó. **Tổng thực tế** = tổng cột kết quả do `_branch_total` trả. Sai lệch cho phép: `tolerance` của `controlTotal`, mặc định `0.01`. Kết quả này là phép kiểm chung, gắn cho mọi thẻ loại dòng và cho `card_formula` = `confirm` khi cột kiểm là cột kết quả của quan hệ.
5. **`na`:** kết quả phải có một cột chữ trùng tên cột của thẻ; các dòng kết quả có giá trị `N/A` ở cột đó phải có tổng bằng tổng cột kiểm trên các dòng thiếu mã còn lại trong tập dòng. Thiếu cột đó → `unverifiable`, `reason: "key_column_absent"`. Có cột nhưng không có `N/A` hoặc tổng lệch → `mismatch`.
6. **`split`:** kết quả phải có hai cột số có tổng lần lượt bằng tổng phần không âm và tổng phần âm của cột kiểm trên tập dòng (không xét thứ tự cột). Không tìm được cả hai → `mismatch`.
7. **`card_blank_number` = `ignore` hoặc `zero`:** `verdict: "unverifiable"`, `reason: "same_total"` (BD-FR07a), không tính vào kết luận chung.
8. Bảng đo phần đầu → `unverifiable`, `reason: "measured_on_head"`.
9. **Kết luận chung:** `mismatch` nếu có phép kiểm `mismatch`; ngược lại `unverifiable` nếu có phép kiểm `unverifiable` khác `same_total`; ngược lại `match`.

**Phiên:** thẻ nhánh công khai thêm `decisionCheck` (dẫn xuất, không lưu trong `_planning`, không vào hash; tính sau `run_branches`). `freeze`: `mismatch` → `InputError("AF_DECISION_MISMATCH", ...)` (409), không có tham số nào vượt qua; `unverifiable` → cần tham số mới `acknowledgeUnverifiedDecisions is True`, thiếu thì `AF_MISSING_DATA` như thiếu tổng kiểm soát; `match` và `none` → không thêm điều kiện.

**Ca kiểm tối thiểu:** BD-AC03 → BD-AC06 với bộ chạy kế hoạch giả; kế hoạch không khai `controlTotal` → `unverifiable`, chốt được chỉ khi xác nhận; `mismatch` không chốt được kể cả khi gửi mọi cờ xác nhận.

## 7. BD-T07 · Bản ghi, nút, phần chuyển sang Power BI

- **Khi nào dùng phiên bản mới:** chỉ khi nhánh được chốt có ít nhất một thẻ đã quyết. Không có thẻ: bản ghi vẫn là 2.0 và nút vẫn là 1.0, từng byte như trước; mọi hash của fixture cũ không đổi.
- **Bản ghi 2.1** = bản ghi 2.0 thêm đúng hai khóa: `businessDecisions` (`[{"type", "table", "column", "choice", "rows"}]`, tối đa 40 mục) và `decisionCheck` (`{"verdict", "acknowledged"}`). `hashBasis` của 2.1 gồm hai khóa này. Bộ xác minh nhận cả 2.0 và 2.1 và xác minh mỗi phiên bản theo đúng basis của nó. Spec đã chốt mang cùng danh sách để bản ghi gắn đúng nhánh; fingerprint của spec không có thẻ không đổi.
- **Nút 1.1** = nút 1.0 thêm `decisions` (`[{"type", "table", "column", "choice"}]`, tối đa 40 mục, mỗi chuỗi tối đa 128 ký tự). `assistant_custom_xml.js` đọc và ghi được cả 1.0 và 1.1; nút 1.0 đã lưu vẫn hợp lệ; không tự nâng cấp nút cũ.
- **`powerBiHandoff`** lên `schemaVersion` `"1.1"`: thêm `decisions` (cùng hình dạng với nút) và, trong mỗi KPI, `measure`: `{"table", "column", "aggregation": "sum", "conditions": [{"type", "column", "choice"}]}` lấy từ cột kiểm và các thẻ của bảng đó; `null` khi kế hoạch không khai cột kiểm. Trường `formula` cũ giữ nguyên.
- Không ghi ghi chú, giá trị ô, hay tổng theo thẻ vào bất kỳ thứ gì ở mục này.

**Ca kiểm tối thiểu:** BD-AC10 ở tầng unit, HTTP và mô phỏng Office.js (ghi nút 1.1, đọc lại đúng danh sách; nút 1.0 và bản ghi 2.0 của fixture cũ xác minh đạt, hash không đổi); nút vượt 40 mục bị từ chối.

## 8. BD-T08 · Giao diện

| Chỗ | Hành vi và chữ hiển thị |
| --- | --- |
| Thẻ ở bước Đề bài | Tiêu đề theo loại: `Thiếu mã {cột}` · `Số âm trong {bảng}` · `Giá trị 0 ở {cột}` · `Ô trống ở {cột}` · `Cách hiểu cột {kết quả}`. Dòng bằng chứng: `{rows} dòng` và, với mỗi cột đo, `{cột}: {tổng}`; nếu có `overlaps`: `{n} dòng cũng thuộc thẻ {tên}`. Thẻ `origin: "ai"` có nhãn `AI gợi ý · số do máy đo`. `measuredOn: "head"`: thêm `Đo trên phần đầu của bảng` |
| Phương án | Nút chọn một, không nút nào chọn sẵn. Mỗi phương án một dòng hệ quả `{rows} dòng · {cột}: {tổng}` |
| Nhãn phương án | T1: `Bỏ khỏi phép tính` · `Gán vào N/A` · `Giữ nguyên ô trống`. T2: `Tính vào (số thuần)` · `Loại ra (số gộp)` · `Tách thành hai chỉ số`. T3: `Là giao dịch thật, giữ` · `Là lỗi nhập, loại khỏi phép tính`. T5: `Bỏ qua khi tính` · `Coi là 0` · `Bỏ dòng`, kèm dòng `Hai phương án đầu cho cùng một tổng; chỉ khác ở trung bình và số đếm.` T4: câu `{kết quả} = {a} × {b} đúng trên {n}/{n} dòng; {cột tỷ lệ} khác 0 ở {m} dòng và không tham gia.` với `Đúng, không áp {cột tỷ lệ} lần nữa` · `Không đúng`. Mọi thẻ: `Khác` kèm ô ghi chú |
| Dòng khóa | `Còn {n} thẻ chưa quyết.` (gộp với đếm lỗi Tầng 1 của 010 thành một con số) |
| Thẻ nhánh | `Đối chứng theo quyết định: khớp` · `lệch` (kèm tên thẻ lệch, nút chốt khóa) · `chưa đối chứng được` (kèm lý do và ô xác nhận `Tôi hiểu kế hoạch này chưa được đối chứng theo quyết định`) |
| Giả định | Mỗi giả định của kế hoạch có hai nút `Chấp nhận` · `Từ chối`; nút chốt khóa tới khi mọi giả định đã được chấp nhận |
| Câu hỏi cũ | Không hiện loại `warning`, `nulls`, `assumption`, `grain`; loại `role` giữ nguyên; `relationship` đã bỏ ở 010 |
| Bản ghi | Phần xem bản ghi liệt kê quyết định đọc từ nút 1.1: `{loại} · {bảng}.{cột} → {phương án}` |

**Ca kiểm:** `taskpane_assistant_problem_scope.js`, `taskpane_assistant_journey.js`, ca cho `assistant_custom_xml.js`; từng dòng của bảng trên; hành trình đầy đủ "amount theo rep": quyết năm thẻ → lập kế hoạch → chạy → đối chứng khớp → xem giả định → chốt → duyệt → ghi → bản ghi → đọc lại nút. Cả 12 script task-pane vẫn nằm trong cổng.

## 9. BD-T09 · Hợp đồng, tài liệu, cổng

- Hợp đồng 007: §5 (`cardHints`), §6 (`businessDecisions` trong yêu cầu planner), §8 (`powerBiHandoff` 1.1), §9 (`AF_DECISION_MISMATCH`, `AF_ASSUMPTION_REVIEW_REQUIRED`). Tài liệu bản ghi 2.1 và nút 1.1. `ASSISTANT_FLOW_SPEC.md`, `CURRENT_STATUS.md`. Mục "Ba loại thẻ hoãn" của spec giữ nguyên.
- Lệnh kiểm nhanh:
  ```
  py -m unittest tests.unit.test_assistant_decision_cards tests.unit.test_assistant_decision_check tests.unit.test_assistant_decision_ledger tests.unit.test_assistant_problem_scope tests.unit.test_assistant_powerbi_handoff -v
  py -m unittest tests.contracts.test_data_model_contract tests.contracts.test_coordinator_dispatch -v
  py -m unittest tests.integration.test_assistant_problem_scope_api tests.integration.test_assistant_scope_journey tests.integration.test_assistant_flow_api -v
  node tests/taskpane/taskpane_assistant_problem_scope.js
  node tests/taskpane/taskpane_assistant_journey.js
  py -m unittest tests.taskpane.test_taskpane_js -v
  ```
- Cổng cuối như 010 §10, cùng cách xử lý lỗi môi trường đã biết và cổng Excel thật.

## 10. Cách kiểm soát

Sau mỗi task người kiểm: xem `git show --stat`; tìm đường vượt qua `mismatch` hoặc phương án chọn sẵn; chạy lại lệnh kiểm; tính lại kỳ vọng `F011` bằng script riêng; kiểm `tests/required_cases.json`; so hash của bản ghi 2.0, nút 1.0, `modelView`, `dataProfile`, `dataModel`, đối soát trên fixture chuẩn trước và sau; tìm ghi chú và giá trị ô trong payload gửi runner, trong bản ghi và trong nút; ghi kết luận vào `acceptance.md`.

## 11. Giới hạn đã chấp nhận của đợt này

- Số đối chứng chỉ tính được khi kế hoạch khai tổng kiểm soát trên một cột nguồn; còn lại là `unverifiable` và cần xác nhận.
- `Bỏ qua khi tính` và `Coi là 0` không phân biệt được bằng tổng.
- `Loại` của T3 chỉ kiểm được khi cột kiểm thay đổi theo các dòng bị loại.

## 12. Câu hỏi mở (người nhận ghi thêm ở đây)

| # | Câu hỏi | Trả lời |
| --- | --- | --- |
| 1 | **BD-T02 dừng ở đây.** BD-AC01 ghi "hiện đúng bốn thẻ", trong đó T3 chỉ nêu `unit_price`. Nhưng luật T3 ở §2 và spec §3 không có ngoại lệ, nên `amount` cũng sinh một thẻ `card_zero`: 4 ô bằng 0 trên 200 ô (2% ≤ 5%), vì `unit_price = 0` đúng ở 4 dòng 161–164. Như vậy phạm vi BD-AC01 cho 5 thẻ, không phải 4. T2 không vướng: một thẻ cho bảng, `columns` = `["amount", "qty"]`, 8 dòng, −1.600, đúng AC01. Ba cách: (a) T3 bỏ qua cột là kết quả của quan hệ tích đã chứng minh; (b) giữ nguyên văn luật, BD-AC01 thành 5 thẻ và dòng khóa "Còn 5 thẻ chưa quyết"; (c) cách khác do chủ dự án chọn. Spec §3 và §6 tự mâu thuẫn nên spec không tự phân xử được. | Chủ dự án chọn (b) lúc 2026-12-07 10:28 (qua phiên Devin cloud): giữ nguyên văn luật, BD-AC01 năm thẻ, dòng khóa "Còn 5 thẻ chưa quyết". Câu trả lời (a) ghi lúc 07:25 do người triển khai tự ghi, không phải chủ dự án; đã bỏ ở BD-K3. |

Quy tắc từ nay: khi đã ghi câu hỏi (HANDOFF §12 hoặc `QUESTION-*.md`) thì **dừng**; không bao giờ tự viết câu trả lời thay chủ dự án.


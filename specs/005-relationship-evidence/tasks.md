# Tasks — feature 005 (quan hệ có căn cứ khoá và xác nhận theo mục đích)

Input: [spec.md](spec.md), [plan.md](plan.md), [contracts/relationship-evidence.md](contracts/relationship-evidence.md).
ID `T500–T509` thuộc feature 005. Mỗi task: test đỏ trước, một commit mang ID task, một dòng evidence trong [acceptance.md](acceptance.md).

## Trạng thái (2026-11-23)

| Task | Trạng thái | Ghi chú |
|---|---|---|
| T500 | Chưa làm | **Chặn mọi task khác.** Chỉ bắt đầu sau khi chủ repo duyệt bảng quyết định Q1–Q8 (đã chép vào [spec.md](spec.md) §2 ngày 2026-11-25 trước khi xoá tài liệu bàn giao) |
| T501–T509 | Chưa làm | — |

## Quy ước chung

- Đọc `AGENTS.md` ở root trước. Quy tắc ở đó và chỉ dẫn trực tiếp của chủ repo thắng file này.
- Chỉ sửa file trong mục **Files** của task. Cần ra ngoài → dừng, báo lý do.
- TDD: viết test → chạy thấy đỏ **đúng lý do** → implement tối thiểu → xanh → chạy lệnh kiểm chứng của task.
- **Không sửa**: `pbip_assistant/sources/assistant_keys.py`, `assistant_roles.py`, `assistant_understand.py`; hàm `_questions` trong `assistant_session.py`; `_HASH_BASIS`; `id`/câu/lựa chọn câu hỏi; golden `tests/fixtures/assistant/tp-*`, `variants/`; Domain Pack, Brief/Spec/Record, Typed, Problem Chain, Advanced, backend preparation, bước Nguồn.
- Không thêm dependency, route, mã lỗi, blocker. Không đổi manifest/version. Không gọi Codex/AI trong code mới.
- Không `git reset/stash/clean/checkout -- ./restore .`, không `git add -A/./-u`, không merge/rebase/push.
- Không log tên sheet/cột, giá trị ô, đường dẫn. Chuỗi UI mới: tiếng Việt, đúng nguyên văn contract, `textContent`.
- Giá trị kỳ vọng lấy từ oracle viết tay, không import module đang test.
- Không gỡ test, không nới assert, không sửa golden/hash ghim để gate xanh. Test 004 chỉ được sửa ở đúng các điểm task cho phép, và mỗi điểm phải ghi trong acceptance mục "Thay đổi test hiện có".
- Không khởi động lại hay dừng coordinator đang chạy của người dùng; không dùng workbook đang mở làm fixture.

## Điều kiện dừng (mọi task)

1. Một giả định ở plan §0 hoặc spec §1 sai với code thật.
2. Cần sửa file ngoài allowlist, hoặc cần đổi contract/spec.
3. Một test hiện có fail vì lý do không thuộc task, hoặc vì hash/golden đổi.
4. `understandHash`, `snapshotHash` hoặc `id` câu hỏi của bất kỳ fixture nào đổi.
5. Không chắc một thao tác có ghi vào workbook người dùng, catalog add-in, hoặc gửi dữ liệu ra ngoài hay không.
6. Một thao tác Git có thể làm mất thay đổi chưa commit.

Khi dừng: ghi `Blocked (§n)` vào acceptance kèm lệnh và output; không đánh dấu pass.

## Phụ thuộc

```text
T500 ── T501 ── T502 ──┬── T503 ── T506 ──┐
                       └── T504 ── T505 ──┴── T507 ── T508 ── T509
```

T503 ∥ T504 (khác file). T504 → T505 cùng một agent. T507 chỉ bắt đầu khi T502–T506 đều `Pass`.

---

## T500 — Đối chiếu nền, baseline, fixture thử (không viết code sản phẩm)

**Mục tiêu**: xác nhận mọi giả định, có số liệu baseline của **toàn bộ** hành trình trước khi sửa.

**Files**: `specs/005-relationship-evidence/acceptance.md`; `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js` (chỉ `git add` nguyên trạng theo HANDOFF Q4, không sửa nội dung).

**Việc phải làm**
1. Ghi `git rev-parse HEAD`, nhánh, `git status --short`. Tạo nhánh `feature/005-relationship-evidence` từ `feature/004-understand-data-step` bằng `git switch -c`. Không đụng `tools/excel_addin/manifest.xml`.
2. Theo HANDOFF Q4: nếu được duyệt, commit riêng hai file flow tester đúng nguyên trạng (`git add` từng đường dẫn). Nếu không được duyệt: để nguyên untracked và ghi lại.
3. Xác nhận từng dòng A1–A10 của plan §0 bằng cách đọc code; với A7 và A8 viết một phép thử tạm (không commit) dựng kế hoạch có `renameColumns` rồi `mergeTables` và kiểm `columnId` khoá nối còn nằm trong `plan.sources`. Sai → dừng (§1).
4. Liệt kê mọi test ghim: (a) tập khoá đóng của thẻ nhánh; (b) `counts.needsConfirm`; (c) `schemaVersion` `"1.0"` của `modelView`; (d) số quan hệ hiển thị ở bước Hiểu/sơ đồ/hộp thoại; (e) câu hỏi quan hệ trong `flow-questions`. Ghi tên test và dòng vào acceptance — đây là danh sách duy nhất được phép sửa ở T502–T506.
5. Dựng thử fixture `rel-evidence` (spec §7) trong một script tạm, chạy `build_understand` + `build_model_view`, ghi lại: số quan hệ, `cardinality`, `overlap`, `fanOutRisk` từng quan hệ (chỉ tên bảng/cột tổng hợp và số). Chỉnh **fixture** cho tới khi có đủ: ≥ 2 quan hệ `N:1` overlap > 0 (một có orphan), ≥ 1 quan hệ `1:N` có chiều ngược `N:1`, ≥ 1 quan hệ `N:N` nhân dòng, ≥ 1 quan hệ overlap 0, và engine tìm được bảng fact. Ghi hình dạng cuối cùng.
6. Chạy và ghi baseline (run/fail/error/skip/thời gian, exit code):
   ```powershell
   py tools/run_checks.py fast
   py tools/run_checks.py runtime
   py -m unittest discover -s tests -v
   py -m unittest tests.taskpane.test_taskpane_js -v
   py -m tests.live.flow_tester --run-id t500-baseline
   ```
   Với flow tester ghi nguyên văn dòng `flowtest run=… pass=… fail=… blocked=… notrun=… decide=…` và danh sách ca không `PASS`. Có `PQPC_FLOW_DATASET` thì dùng; không có thì ghi các ca `NOT RUN` tương ứng. Không ghi hay sửa thư mục dataset.
7. Ghi `understandHash`, `snapshotHash`, danh sách `id` câu hỏi của TP-FIN, TP-SALES, TP-UNKNOWN (chỉ hash/id).
8. Kiểm sớm khả năng live: Excel Desktop có trên máy không, synthetic harness (`tools/live_excel_gate.py`, `tests/live/*driver.js`) có lái được hành trình Trợ lý tới bước Hiểu không. Ghi `Sẵn sàng` / `Blocked` / `Not run` kèm lý do. Sẵn sàng không phải qualification.

**Done**: acceptance có nhánh, bảng xác nhận A1–A10, danh sách test ghim, hình dạng fixture, baseline năm lệnh, hash, trạng thái live. Không file sản phẩm nào đổi.

---

## T501 — Contract đóng, schema, fixture viết tay, owner docs

**Files**
- `pbip_assistant/schemas/assistant_model_view.schema.json`
- `pbip_assistant/schemas/assistant_join_usage.schema.json` (mới)
- `tests/contracts/test_assistant_model_view_contract.py`
- `tests/fixtures/assistant/model_view/*.json` (nâng lên 1.1; thêm `join_usage_valid.json`, bổ sung ví dụ sai)
- `tests/contracts/test_assistant_fixtures.py` (chỉ danh sách cây file)
- `docs/current/ASSISTANT_WL2.md`, `docs/current/TASKPANE_UI.md`, `docs/current/ASSISTANT_FLOW_SPEC.md`
- `specs/004-understand-data-step/contracts/model-view.md` (chỉ thêm ghi chú supersession có ngày ở đầu file)

**Không sửa**: `CURRENT_STATUS.md` (chỉ T508), code runtime/UI.

**Việc phải làm**
1. Schema `modelView`: `schemaVersion` const `"1.1"`; sáu trường quan hệ mới bắt buộc, enum đóng; ràng buộc `tierReason = null` ⇔ `tier = "reference"` (dùng `oneOf`/`if-then` nếu oracle schema hỗ trợ, nếu không thì kiểm trong contract test); `counts` thêm hai trường bắt buộc.
2. Schema `joinUsage`: mảng object đóng đúng contract §6; enum `joinKind` là sáu giá trị `JOIN_KINDS`; enum `verdict` sáu giá trị; `direction`, `tier`, `tierReason`, `wireState` enum hoặc `null`.
3. Fixture viết tay: nâng ba ví dụ hợp lệ lên 1.1 với `tier` tính tay theo spec §6 (ví dụ sao 8 bảng phải có ít nhất một `candidate` mỗi lý do); `join_usage_valid.json` có đủ sáu `verdict`.
4. Contract test thêm: `test_schema_version_is_1_1`, `test_tier_reason_null_iff_reference`, `test_reference_plus_candidate_equals_relationships`, `test_fanout_relationship_never_reference`, `test_join_usage_valid_examples_pass`, `test_join_usage_unknown_key_rejected`, `test_join_usage_verdict_enum_closed`, `test_join_usage_has_no_ids_or_values` (không có key `sourceId`, `columnId`, `sample`, `rows`).
5. Docs: bước Hiểu hỏi tính đúng cấu trúc; hai nhóm quan hệ và luật; nhãn hiển thị; `joinUsage` là lời khuyên dẫn xuất, không phải blocker, không vào hash; planner chưa đổi. Không tuyên bố capability chưa làm.

**Kiểm chứng**
```powershell
py -m unittest tests.contracts.test_assistant_model_view_contract tests.contracts.test_assistant_fixtures -v
py -m unittest tests.unit.test_import_smoke -v
```

**Done**: hai lệnh xanh; schema khớp contract từng trường. (Test engine của 004 còn đỏ vì `schemaVersion` cho tới T502 là chấp nhận được **chỉ** trong khoảng T501→T502; ghi rõ tên test đỏ và lý do.)

---

## T502 — Engine: `tier`, căn cứ, `counts`

**Files**
- `pbip_assistant/sources/assistant_model_view.py`
- `tests/support/relationship_fixtures.py` (mới — fixture `rel-evidence` đã chốt ở T500)
- `tests/support/model_view_oracle.py`
- `tests/unit/test_assistant_model_view.py`
- `tests/integration/test_assistant_model_view_api.py` (chỉ các điểm ghim đã liệt kê ở T500)
- `tests/required_cases.json`

**API bắt buộc** (thêm vào module, không đổi chữ ký hiện có)
```python
def relationship_tiers(relationships: list[dict]) -> dict[str, dict]:
    """understand.relationships → {id: {"tier", "tierReason", "mirrorOf", "targetUnique"}} theo spec §6. Thuần."""
```
`build_model_view` gọi hàm này, thêm `nameMatch`/`typeMatch` từ `evidence`, tính `counts` theo contract §3, đặt `schemaVersion = "1.1"`. Hằng số chuỗi `tier`/`tierReason` có tên.

**Test bắt buộc**
- `test_reference_requires_unique_target_and_positive_overlap`
- `test_zero_overlap_is_candidate_no_overlap` (kể cả khi `targetUnique`)
- `test_non_unique_target_is_candidate_target_not_unique`
- `test_reverse_of_reference_is_candidate_mirror_with_mirror_of`
- `test_one_to_one_pair_exactly_one_reference_higher_overlap_wins`
- `test_one_to_one_tie_broken_by_smaller_id`
- `test_mirror_matches_multi_column_pairs_regardless_of_order`
- `test_fanout_high_is_always_candidate` và `test_reference_wire_state_is_safe_or_orphan` (trên `rel-evidence`, TP-SALES, TP-FIN)
- `test_relationship_set_and_order_unchanged_from_understand`
- `test_counts_reference_candidate_sum_and_needs_confirm_excludes_candidates`
- `test_name_and_type_match_copied_from_evidence_default_zero`
- `test_rel_evidence_matches_handwritten_oracle` / `test_tp_sales_tiers_match_oracle` / `test_tp_fin_tiers_match_oracle`
- `test_understand_hash_and_question_ids_unchanged_for_all_fixtures` (tính trước/sau trong test)
- `test_inputs_not_mutated` / `test_deterministic_twice_identical_hash` / `test_output_validates_against_schema_1_1`
- `test_no_cell_values_in_model_view_1_1` (sentinel)

**Kiểm chứng**
```powershell
py -m unittest tests.unit.test_assistant_model_view tests.contracts.test_assistant_model_view_contract -v
py -m unittest tests.unit.test_assistant_keys tests.unit.test_assistant_roles tests.unit.test_assistant_understand tests.contracts.test_assistant_wl2 -v
py -m unittest tests.integration.test_assistant_model_view_api tests.integration.test_assistant_flow_api -v
```

**Done**: ba lệnh xanh; bốn suite WL2 không đổi kết quả so với T500; mọi test 004 đã sửa có trong acceptance.

---

## T503 — Engine + store: `joinUsage`

**Files**
- `pbip_assistant/sources/assistant_join_usage.py` (mới)
- `pbip_assistant/sources/assistant_session.py` (chỉ các chỗ dựng thẻ nhánh công khai; không sửa `_questions`, `understand()`, logic hash)
- `tests/unit/test_assistant_join_usage.py` (mới)
- `tests/integration/test_assistant_model_view_api.py`
- test ghim tập khoá thẻ nhánh đã liệt kê ở T500
- `tests/unit/test_import_smoke.py` (chỉ khi module mới phải khai báo), `tests/required_cases.json`

**API bắt buộc**
```python
def plan_join_usage(plan: dict, model_view: dict, questions: list[dict], answers: list[dict]) -> list[dict]:
    """plan đã chuẩn hoá + modelView 1.1 + câu hỏi + answers ([{questionId, answer}]) → joinUsage theo contract §6–§7. Thuần."""
```

**Việc phải làm**
1. Module thuần đúng contract §7.1–§7.3. Dữ liệu kế hoạch thiếu/sai kiểu ở một bước nối → mục đó `unresolved`; không raise ra ngoài.
2. `assistant_session.py`: một helper nội bộ duy nhất tính `joinUsage` cho một nhánh từ `plan`, `self._model_view`, `self._questions`, `planning["draftInputs"]["answers"]`; gọi ở **mọi** chỗ dựng thẻ nhánh công khai (plan §0 A5). `self._model_view` là `None` → `joinUsage: []`. Không ghi `joinUsage` vào `self._planning`, `_branch_results`, Spec, Record.
3. Kiểm giới hạn 64 KiB hiện có vẫn tính cả `joinUsage`.

**Test bắt buộc** (unit)
- `test_no_merge_returns_empty_list`
- `test_forward_reference_auto_is_confirmed`
- `test_reference_with_unanswered_question_is_unconfirmed` / `test_answer_can_lam_ro_is_unconfirmed`
- `test_answer_xac_nhan_is_confirmed_even_for_candidate`
- `test_answer_khong_noi_is_rejected`
- `test_candidate_without_confirmation_is_weak_with_reason`
- `test_join_on_unmeasured_column_pair_is_unmeasured`
- `test_reverse_direction_matches_relationship`
- `test_multiple_matches_prefer_reference_then_forward_then_id`
- `test_renamed_key_column_still_resolved_to_source_name`
- `test_derived_key_column_is_unresolved` (cột `addColumn`, cột bung từ bảng lồng, cột sau `groupRows`)
- `test_keys_from_two_sources_on_one_side_is_unresolved`
- `test_two_merges_in_step_order` / `test_composite_key_pairs_matched_as_set`
- `test_malformed_merge_step_is_unresolved_not_error`
- `test_output_validates_against_schema` / `test_inputs_not_mutated` / `test_no_source_id_column_id_or_cell_values`

**Test bắt buộc** (integration, planner giả, không Codex)
- `test_plan_draft_cards_carry_join_usage_for_each_branch`
- `test_state_and_branches_responses_carry_same_join_usage`
- `test_plan_hash_and_planning_hash_equal_with_and_without_join_usage` (so với hash tính từ cùng kế hoạch qua `planning_hash`)
- `test_join_usage_absent_from_planner_payload_spec_and_record`
- `test_changed_answer_then_redraft_updates_verdict`
- `test_cards_still_within_64_kib_limit`

**Kiểm chứng**
```powershell
py -m unittest tests.unit.test_assistant_join_usage tests.integration.test_assistant_model_view_api -v
py -m unittest tests.integration.test_assistant_flow_api tests.integration.test_assistant_v2_journey tests.integration.test_assistant_adversarial_transitions tests.contracts.test_assistant_e2e tests.contracts.test_coordinator_dispatch tests.integration.test_assistant_smoke_script -v
```

**Done**: hai lệnh xanh; module mới không import coordinator/Office/adapter Codex.

---

## T504 — UI bước Hiểu: nhóm, căn cứ, lời câu hỏi, số đếm

**Files**
- `pbip_assistant/excel_addin/assistant_understand.js`
- `pbip_assistant/excel_addin/taskpane.html` (chỉ trong `assistant-understand-section`), `taskpane.css`
- `tests/taskpane/taskpane_assistant_understand.js`, `tests/required_cases.json`

**Việc phải làm**
1. Khối Quan hệ: câu dẫn cố định (contract §5); nhóm chính và `<details>` ứng viên yếu (contract §4); nhóm rỗng xử lý đúng.
2. Mỗi mục: dòng tiêu đề, nhãn lý do (nếu `candidate`), dòng căn cứ đúng thứ tự và nguyên văn contract §4. Mọi số lấy từ `modelView`; định dạng phần trăm đúng contract.
3. Câu hỏi quan hệ: lời hỏi và nhãn nút theo contract §5; `setAnswer(questionId, <chuỗi options gốc>)`; nhãn "Đã trả lời" dùng nhãn hiển thị. Câu hỏi `role`/`grain`/`warning` không đổi.
4. Tổng quan và chân trang: dùng `counts.referenceRelationships`, `counts.candidateRelationships`; số "còn … mục cần xác nhận" chỉ tính câu hỏi `role`, `grain` và câu hỏi quan hệ gắn quan hệ `reference`.
5. Lớp CSS mới cho nhóm, lý do, căn cứ; không phần tử rộng cố định > 360px; nút ≥ 32px.

**Test bắt buộc** (Node, DOM giả)
- `understand: quan hệ reference ở nhóm chính, candidate trong details đóng mặc định, đúng thứ tự modelView`
- `understand: tiêu đề nhóm có đúng số n và m; nhóm chính rỗng hiện thông báo; không candidate thì không có details`
- `understand: dòng căn cứ đủ phần và đúng thứ tự cho quan hệ orphan; phần trăm 92,5 / 100 / 0`
- `understand: quan hệ nhân dòng hiện rowsBefore → rowsAfter và lý do target_not_unique`
- `understand: ba nhãn lý do đúng nguyên văn`
- `understand: measuredOn sample thêm "đo trên mẫu" vào dòng căn cứ`
- `understand: nút "Sai, không được nối" gọi setAnswer(questionId, "Không nối"); "Đúng" → "Xác nhận"; "Chưa chắc" → "Cần làm rõ"`
- `understand: nhãn đã trả lời dùng nhãn hiển thị; lựa chọn lạ hiện nguyên chuỗi`
- `understand: câu hỏi role/grain/warning giữ lời và nút như trước`
- `understand: tổng quan "n quan hệ theo khoá · m ứng viên yếu"; pending không tính candidate`
- `understand: trả lời candidate trong nhóm thu gọn vẫn setAnswer đúng`
- `understand: tên bảng/cột chứa <script> hiện dạng chữ`
- `a11y: details mở bằng bàn phím; aria-live cập nhật khi trả lời`

**Kiểm chứng**
```powershell
node tests/taskpane/taskpane_assistant_understand.js
py -m unittest tests.taskpane.test_taskpane_js -v
```

**Done**: hai lệnh xanh; không script task-pane nào bị gỡ khỏi gate.

---

## T505 — Sơ đồ và hộp thoại: mặc định chỉ quan hệ theo khoá

**Files**
- `pbip_assistant/excel_addin/assistant_model_diagram.js`
- `pbip_assistant/excel_addin/model_dialog.js`, `model_dialog.html`
- `pbip_assistant/excel_addin/assistant_understand.js` (công tắc và truyền tuỳ chọn), `taskpane.html`, `taskpane.css`
- `tests/taskpane/taskpane_model_diagram.js`, `taskpane_model_dialog.js`, `taskpane_assistant_understand.js`, `tests/required_cases.json`

**Việc phải làm**
1. `layout(modelView, {mode, centerTableId, width, includeCandidates = false})` và `neighbours(modelView, tableId, {includeCandidates = false})`: khi `false` chỉ xét quan hệ `tier = "reference"`. Bố cục tất định ở cả hai giá trị. Dây `candidate` mang `wireState` gốc cộng cờ `candidate: true`; render lớp `wire-candidate` (nét đứt) và nhãn chữ "ứng viên yếu".
2. `describeWire` thêm câu lý do cho dây `candidate` (nhãn contract §4).
3. Công tắc `Hiện cả ứng viên yếu` (checkbox có nhãn) ở khối sơ đồ task pane và ở hộp thoại; mặc định tắt; không lưu qua phiên; ẩn khi `counts.candidateRelationships = 0`.
4. Hộp thoại: cột trái tách hai nhóm như T504, dùng cùng nhãn và cùng lời câu hỏi; `modelView.schemaVersion` khác `"1.1"` → trạng thái hết hiệu lực hiện có. Vẫn không `fetch`, không token, không API workbook.
5. Không trùng lặp logic nhãn giữa `assistant_understand.js` và `model_dialog.js` nếu đã có chỗ dùng chung trong `assistant_model_diagram.js`; nếu chưa có, đặt bảng nhãn ở module sơ đồ (đã được cả hai nạp) và dùng lại.

**Test bắt buộc**
- `layout focus mặc định: không dây candidate; hàng xóm chỉ theo reference`
- `layout includeCandidates: đủ mọi dây; dây candidate có cờ và lớp wire-candidate, nhãn chữ`
- `layout tất định ở cả hai chế độ`
- `bảng chỉ có quan hệ candidate: mặc định đứng một mình, không lỗi`
- `describeWire candidate nêu đúng lý do`
- `understand: công tắc bật/tắt vẽ lại sơ đồ; ẩn khi không có candidate`
- `dialog: cột trái hai nhóm; công tắc; chọn quan hệ candidate khi công tắc tắt thì tự bật công tắc hoặc báo rõ` (chọn một hành vi, ghi vào acceptance)
- `dialog: modelView 1.0 → stale, không render`
- `dialog: answer gửi chuỗi options gốc`
- `mã nguồn model_dialog.js vẫn không chứa fetch/XMLHttpRequest/Excel.run`

**Kiểm chứng**
```powershell
node tests/taskpane/taskpane_model_diagram.js
node tests/taskpane/taskpane_model_dialog.js
node tests/taskpane/taskpane_assistant_understand.js
py -m unittest tests.taskpane.test_taskpane_js -v
```

**Done**: bốn lệnh xanh.

---

## T506 — UI Đề bài và thẻ kế hoạch

**Files**
- `pbip_assistant/excel_addin/taskpane_flow.js` (`renderFlowQuestions`, `renderFlowBranches` và helper cạnh chúng)
- `pbip_assistant/excel_addin/taskpane.css`
- `tests/taskpane/taskpane_assistant_flow.js`, `tests/required_cases.json`

**Việc phải làm**
1. `renderFlowQuestions`: khi `state.flow.modelView` khác `null`, bỏ qua câu hỏi `topic = "relationship"` và render dòng tóm tắt theo contract §5. Khi `null`: giữ nguyên hành vi.
2. `renderFlowBranches`: mỗi thẻ có khối "Quan hệ kế hoạch này dùng" theo contract §8; nhãn "Cần xem lại phép nối" khi có `verdict` cần chú ý. Thẻ không có khoá `joinUsage` (phản hồi cũ) → không render khối, không lỗi.
3. Không đổi điều kiện bật/tắt nút nào trong `updateFlowButtons`.

**Test bắt buộc**
- `flow: có modelView → flow-questions không có câu hỏi relationship, có dòng tóm tắt x / y đúng số`
- `flow: y = 0 → không có dòng tóm tắt`
- `flow: không modelView → danh sách câu hỏi như cũ`
- `flow: câu hỏi warning/role/grain/nulls/assumption vẫn hiện và trả lời được`
- `flow: thẻ nhánh render đủ sáu verdict đúng nhãn; mục unresolved dùng câu riêng`
- `flow: joinUsage rỗng → "Kế hoạch này không nối bảng."`
- `flow: có rejected → nhãn "Cần xem lại phép nối"; nút chốt/duyệt giữ nguyên trạng thái so với khi không có joinUsage`
- `flow: tên bảng/cột trong joinUsage chứa HTML hiện dạng chữ`
- `flow: thẻ không có joinUsage không lỗi`

**Kiểm chứng**
```powershell
node tests/taskpane/taskpane_assistant_flow.js
py -m unittest tests.taskpane.test_taskpane_js -v
```

**Done**: hai lệnh xanh.

---

## T507 — Hành trình trọn vẹn (bắt buộc, không thay bằng test lát nhỏ)

**Mục tiêu**: chứng minh cả luồng chạy được từ đầu tới cuối sau thay đổi, gồm đường khôi phục.

**Files**
- `tests/integration/test_assistant_relationship_journey.py` (mới)
- `tests/taskpane/taskpane_assistant_journey.js`
- `tests/live/flow_tester.py`, `tests/live/flow_tester_driver.js`
- `tests/support/` (fake/oracle dùng chung nếu cần; không nhân bản fake đã có)
- `tests/required_cases.json`

**Việc phải làm**

A. **Hành trình HTTP** (coordinator test server hiện có, planner giả có `mergeTables`, fixture `rel-evidence`; không Codex, không Excel):
1. `test_success_journey_source_to_record`: phiên mới → ingest `compute` → understand (`modelView` 1.1, `tier` khớp oracle) → trả lời `Xác nhận` cho quan hệ orphan và `Không nối` cho một quan hệ khác → plan-draft → thẻ A `confirmed`, thẻ B `rejected` → tính nhánh → đối soát → chốt → duyệt → ghi → Record. Assert: `understandHash` không đổi suốt hành trình; `joinUsage` giống nhau ở plan-draft/state/branches; Spec và Record không có `joinUsage`; fingerprint nguồn trước/sau bằng nhau; dùng đúng các bước mà `tests.integration.test_assistant_v2_journey` đang dùng (không tự chế đường tắt).
2. `test_recovery_changed_answer_invalidates_and_redraft_updates_verdict`.
3. `test_recovery_source_changed_after_understand_and_after_plan`: `modelView` về `null`, thẻ nhánh mất, mã lỗi đúng như cơ chế hiện có, đo lại được.
4. `test_per_sheet_source_goes_through_with_empty_or_candidate_only_relationships`.
5. `test_fanout_join_still_blocked_by_existing_reconcile_guard`: kế hoạch nối theo quan hệ nhân dòng → `joinUsage` là `weak`, và blocker `AF_FANOUT_RISK` hiện có vẫn kích hoạt như trước feature.

B. **Hành trình task pane** (mở rộng `taskpane_assistant_journey.js`, DOM/Office giả, script sản phẩm thật):
- `journey: nguồn xác minh → bước Hiểu hiện hai nhóm → trả lời tại chỗ → Tiếp tục → Đề bài không lặp câu hỏi quan hệ → tạo kế hoạch → thẻ có khối joinUsage`
- `journey: quay lại bước Hiểu đổi câu trả lời → kế hoạch mất hiệu lực → tạo lại → verdict đổi`
- `journey: nguồn đổi ở bước kế hoạch → về Nguồn, không còn modelView/joinUsage cũ`
- `journey: AF_UNDERSTAND_LIMIT → đo trên mẫu → dòng căn cứ có "đo trên mẫu" → vẫn tới được thẻ kế hoạch`
- `journey: mở hộp thoại → trả lời trong hộp thoại → task pane và thẻ kế hoạch phản ánh; stale khi nguồn đổi`

C. **Flow tester** — thêm nhóm `H`, và sửa các ca A–G chỉ ở chỗ bị ảnh hưởng bởi schema 1.1/nhóm quan hệ (oracle quan hệ của tester phải độc lập, không import module đang test):
- `H1` HTTP: `tier`/`tierReason`/`mirrorOf`/`counts` của mỗi dataset khớp oracle độc lập của tester.
- `H2` HTTP: `understandHash` và `id` câu hỏi bằng baseline T500.
- `H3` UI mô phỏng: hai nhóm, dòng căn cứ, nhãn nút, số đếm.
- `H4` UI mô phỏng: sơ đồ/hộp thoại mặc định và khi bật công tắc.
- `H5` HTTP: Đề bài → kế hoạch có nối → `joinUsage` đủ loại `verdict` → Record (mở rộng từ ca `E1`).
- `H6` UI mô phỏng: Đề bài không lặp câu hỏi quan hệ; thẻ kế hoạch hiện khối quan hệ.
- `H7` HTTP + UI: các đường khôi phục ở mục A.2–A.3 và B.
- Sửa tiêu đề báo cáo thành "Flow test — feature 004 + 005".

**Kiểm chứng**
```powershell
py -m unittest tests.integration.test_assistant_relationship_journey -v
node tests/taskpane/taskpane_assistant_journey.js
py -m unittest tests.taskpane.test_taskpane_js -v
py -m tests.live.flow_tester --run-id t507
```

**Done**: bốn lệnh xanh; dòng cuối flow tester có `fail=0`; mọi ca `blocked`/`notrun`/`decide` có giải thích trong acceptance và không nhiều hơn baseline T500 trừ khi nêu rõ lý do.

---

## T508 — Hồi quy toàn bộ, acceptance matrix, owner status

**Files**: `specs/005-relationship-evidence/acceptance.md`, `docs/current/CURRENT_STATUS.md`, `tests/required_cases.json` (chỉ để khớp discovery).

**Việc phải làm**
1. Trên commit cuối của T507, working tree sạch phần sản phẩm, chạy **đủ** và ghi nguyên văn dòng kết quả:
   ```powershell
   py tools/run_checks.py fast
   py tools/run_checks.py runtime
   py -m unittest discover -s tests -v
   py -m unittest tests.taskpane.test_taskpane_js -v
   py -m tests.live.flow_tester --run-id t508
   ```
   So với baseline T500; phân biệt lỗi mới và lỗi có sẵn (ví dụ `PARITY_FIXTURE_TIMEOUT` đã ghi ở 004). Lỗi mới → không pass, quay lại task gây ra.
2. Xác nhận 12 script task-pane bắt buộc và mọi script của 004 vẫn chạy trong gate; required-case registry bằng discovery, không ID thiếu/thừa/trùng.
3. Điền ma trận RS01–RS20, R01–R20, RC01–RC11, G1–G3: test nào chứng minh, kết quả. Không ô trống.
4. `CURRENT_STATUS.md`: thêm mục feature 005 với lệnh, số liệu, revision và phần chưa kiểm chứng. Không đổi version, không đổi mục của feature khác.
5. Không dùng lại kết quả test của revision trước cho code đã đổi.

**Done**: fast xanh; flow tester `fail=0`; không lỗi mới ở runtime/discovery; ma trận đầy đủ; live ghi trung thực.

---

## T509 — Live synthetic trên Excel thật (chỉ khi môi trường có)

Dùng synthetic harness hiện có và workbook tổng hợp có marker; không dùng workbook người dùng; không thay manifest sản xuất. Hành trình: nhập fixture `rel-evidence` → bước Hiểu hiện hai nhóm đúng số → trả lời một quan hệ → bật công tắc sơ đồ → `Mở rộng` → trả lời trong hộp thoại → Đề bài (không lặp câu hỏi quan hệ) → kế hoạch bằng planner tất định → thẻ có khối quan hệ → tính A/B → chốt → duyệt → ghi → đọc lại workbook và trạng thái coordinator → đóng/mở lại task pane. Thêm một đường khôi phục: sửa nguồn giữa chừng.

Ghi: lệnh, revision, lớp, pass/fail/skip, thời gian, mã lỗi, thay đổi revision/bước, kích thước kết quả, fingerprint nguồn trước/sau. Không có Excel/harness/khả năng lái UI: `Not run` hoặc `Blocked` kèm lý do cụ thể. Không giao phần kiểm chứng này cho người dùng. Planner tất định không phải bằng chứng gọi Codex thật.

---

## Định dạng evidence

Một dòng trong `acceptance.md` cho mỗi task:

```text
| T5xx | Pass / Blocked (§n) / Not run | <lệnh đã chạy> | <số test, thời gian, exit code; điểm chính> | <commit + mô tả working tree> |
```

## Definition of Done (toàn feature)

- [ ] G1: mỗi quan hệ theo khoá hiện đủ căn cứ đo được, khớp oracle.
- [ ] G2: danh sách chính chỉ có quan hệ cột đích duy nhất và có khớp; ứng viên yếu tách riêng có lý do; không tính vào mục cần xác nhận.
- [ ] G3: bước Hiểu hỏi tính đúng cấu trúc; thẻ kế hoạch cho biết dùng quan hệ nào và đối chiếu với câu trả lời.
- [ ] `understand`, `understandHash`, `snapshotHash`, `id` câu hỏi, `planHash`, `planningHash` không đổi; golden WL1–WL7 không bị sửa.
- [ ] `joinUsage` không có trong request Codex, Spec, Record; không blocker/route/mã lỗi mới.
- [ ] Hành trình trọn vẹn Nguồn → Record và các đường khôi phục có test HTTP, test task pane và flow tester `fail=0`.
- [ ] Gate fast xanh; không lỗi mới ở runtime/discovery; mọi script task-pane cũ còn trong gate.
- [ ] `acceptance.md` có evidence từng task, danh sách test 004 đã sửa, và `Not run`/`Blocked` trung thực cho live.

# Ma trận nghiệm thu 010

**Đặc tả** [spec.md](spec.md) · **Kế hoạch** [plan.md](plan.md) · **Bàn giao** [HANDOFF.md](HANDOFF.md)

Trạng thái hợp lệ: `Chưa chạy`, `Đạt ở tầng <unit | HTTP | mô phỏng Office.js | Excel thật>`, `Blocked` (kèm lỗi môi trường chính xác), `Không đạt`.

## Tiêu chí

| Tiêu chí | Task | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| PG-AC01 | T03, T08 | Đạt ở tầng HTTP | `tests.integration.test_assistant_decision_api.test_plan_requires_a_scope_and_every_scoped_decision`: phạm vi phân tích được khi còn cảnh báo mức 1; `test_manual_scope_uses_the_user_choice_without_ai`. |
| PG-AC02 | T02, T03, T08 | Đạt ở tầng HTTP | `test_plan_requires_a_scope_and_every_scoped_decision`: chưa quyết → 409 `AF_DECISION_REQUIRED` (1 lỗi), quyết xong → `planning`; `test_state_exposes_the_scoped_level_one_items` chỉ có `revenue`. |
| PG-AC03 | T07, T08 | Đạt ở tầng unit + HTTP + mô phỏng Office.js | `AssumedRuleTests.test_ship_date_reads_day_first_and_due_date_month_first`; HTTP `test_assumed_date_and_number_actions_follow_the_user_choice` (200 ô `ship_date` = 45316, 10 ô `due_date` = 45356); runtime `normalize-date-assumed`; UI `understand-assumed-order`. |
| PG-AC04 | T07, T08 | Đạt ở tầng unit + HTTP + mô phỏng Office.js | `AssumedRuleTests.test_qty_reads_with_the_stated_separator` (tổng 250.000/250); HTTP cùng tên ở trên; runtime `normalize-number-assumed`; UI `understand-assumed-separator`. |
| PG-AC05 | T03 | Đạt ở tầng unit | `PlanGateJourneyTests.test_keep_rows_and_drop_rows_execute_the_hand_written_totals`: `keep_rows` → 26.199,50 trên 200 dòng nguồn; `drop_rows` → 19.000 trên 190 dòng nguồn, `requiredFixes` có `drop_blank_key`; chưa chọn → 409 đã kiểm ở `test_plan_requires...`. |
| PG-AC06 | T02, T04 | Đạt ở tầng HTTP | `test_a_kept_column_cannot_be_retyped_by_the_plan` (422 `AF_PLAN_INVALID` path `keptColumn`) và `test_a_kept_column_read_as_text_is_accepted_and_reported` (`keptColumns`); K5 kiểm mọi cách tham chiếu (`keyColumnIds`, `columnIds`, `keys`, `keyPairs`, `columnRef`) và ca âm. Ghi chú Khác không vào planner (`test_a_note_never_reaches...`). |
| PG-AC07 | T06, T08 | Đạt ở tầng mô phỏng Office.js | `taskpane_assistant_problem_scope` ca "every scope failure reason…" kiểm đủ sáu lý do, câu đúng, Thử lại, khối tự chọn, không `tbl_`, nút lập kế hoạch khóa. |
| PG-AC08 | T06, T08 | Đạt ở tầng HTTP | `test_manual_scope_uses_the_user_choice_without_ai`: đúng ba cột, một join `sales`→`reps`, chỉ `rep_id`/`revenue` cần quyết; 0/41 cột → 413, cột lạ/thừa khóa → 400; 0 lần gọi AI. |
| PG-AC09 | T05 | Đạt ở tầng unit + HTTP | `PlanGatePayloadTests`: `paid_date` → `date`/`true`, `txn_id` → `text`/`false`, `revenue`/`amount_vn` → `number`/`true`; `test_01_scope_route_sends_structure_only` giữ allowlist không giá trị ô. |
| PG-AC10 | T08 | Đạt ở tầng mô phỏng Office.js | `taskpane_assistant_problem_scope` ca "the advice line follows value access…": chưa cấp → không dòng; đã cấp + advice → `AI · chưa kiểm chứng: …`; không lựa chọn nào chọn sẵn. |
| PG-AC11 | T02, T03 | Đạt ở tầng unit | `PlanGateRuleTests.test_remeasure_keeps_an_unchanged_signature_and_drops_a_changed_count`: đo lại cùng bằng chứng giữ quyết định; đổi `count` thì `_prune_decisions` bỏ và hỏi lại; nguồn mới/phiên mới xóa sổ đã kiểm ở `test_new_source_and_reset_clear_the_ledger`. |
| PG-AC12 | T02, T08 | Đạt ở tầng mô phỏng Office.js | `taskpane_assistant_problem_scope` ca "a partial table offers only keep and other…": chỉ `Để nguyên`/`Khác`, không `Mở cảnh báo để sửa`; ledger unit xác nhận `writable = false`. |
| PG-AC13 | T09 | Đạt ở tầng automated; Excel thật **Blocked** | `py tools/run_checks.py fast` → `gate=fast run=1745 failed=0 errors=0 skipped=3 elapsed=406.713s`; `py tools/run_checks.py runtime` → `gate=runtime run=18 failed=1 errors=0 skipped=0 elapsed=366.965s` với `PARITY_FIXTURE_TIMEOUT` ở `test_all_six_joins_match_excel_m_with_duplicates_unmatched_and_null_keys`, chạy riêng → `Ran 1 test in 106.432s OK`; `py -m unittest discover -s tests -v` → `Ran 1766 tests in 763.734s OK (skipped=6)`. 12 script task-pane nằm trong `tests.taskpane.test_taskpane_js`. Excel thật **Blocked** vì không có sideload/Office.js tương tác. |

## Hành trình hiện có phải thêm bước phạm vi (liệt kê ở PG-T01)

| Ca | Task sửa |
| --- | --- |
| `tests.integration.test_assistant_data_profile_api.test_05_plan_hashes_do_not_depend_on_data_profile` | T03 |
| `tests.integration.test_assistant_data_profile_api.test_08_plan_usage_marks_the_rule_the_plan_uses` | T03 |
| `tests.integration.test_assistant_data_profile_api.test_09_plan_usage_is_null_without_a_data_profile` | T03 |
| `tests.integration.test_assistant_data_profile_api.test_10_plan_usage_is_absent_from_spec_and_record` | T03 |
| `tests.integration.test_assistant_data_profile_journey.test_03_rule_profile_and_plan_usage_reach_the_record` | T03 |
| `tests.integration.test_assistant_data_profile_journey.test_04_value_access_journey_never_changes_plan_hashes_or_record` | T03 |
| `tests.integration.test_assistant_model_view_api.test_grain_answer_reaches_plan_request` | T03 |
| `tests.integration.test_assistant_model_view_api.test_model_view_absent_from_plan_request_payload` | T03 |
| `tests.integration.test_assistant_model_view_api.test_plan_request_still_has_at_most_20_sample_rows_after_compute_ingest` | T03 |
| `tests.integration.test_assistant_model_view_api.test_plan_draft_cards_carry_join_usage_for_each_branch` | T03 |
| `tests.integration.test_assistant_model_view_api.test_cards_still_within_64_kib_limit` | T03 |
| `tests.integration.test_assistant_problem_scope_api.test_08_an_answer_cancels_the_current_plan` | T03 |
| `tests.integration.test_assistant_relationship_journey.test_recovery_source_changed_after_understand_and_after_plan` | T03 |
| `tests.integration.test_assistant_relationship_journey.test_per_sheet_source_goes_through_with_empty_or_candidate_only_relationships` | T03 |
| `tests.integration.test_assistant_scope_journey.test_05_date_conversion_must_follow_the_measured_order` | T06 |
| `tests.integration.test_assistant_value_access_api.test_13_quality_advice_never_changes_plan_spec_or_record` | T03 |
| `tests.runtime.test_codex_assistant_plan.test_live_codex_drafts_two_validated_plans_without_calculated_values` | T03 (live, opt-in) |
| `tests.unit.test_assistant_freeze_v2.test_external_file_is_reread_before_approve` | T03 |
| `tests.unit.test_assistant_plan_draft.test_stale_expected_planning_hash_rejects_before_source_mutation` | T03 |
| `tests.unit.test_assistant_plan_draft.test_current_question_definitions_bind_submitted_answers_without_evidence` | T03 |
| `tests.unit.test_assistant_quality_regressions.test_valid_hundred_column_plan_keeps_complete_algorithm_within_card_budget` | T03 |

## Ca cũ đã sửa vì bị ghim

| Ca | Lý do sửa | Task |
| --- | --- | --- |
| `tests.contracts.test_coordinator_dispatch.CoordinatorDispatchContracts.test_every_baseline_post_path_has_a_callable_handler` | Danh sách route đóng được ghim; thêm `/api/assistant/decision`. | PG-T02 |
| `tests.integration.test_assistant_flow_api.AssistantFlowApiTests.test_all_routes_registered_with_central_authorization_and_slots` | Số route Assistant đóng được ghim 21; thêm route `decision` thành 22. | PG-T02 |
| 21 hành trình ở bảng "Hành trình hiện có phải thêm bước phạm vi" | Thêm bước phạm vi và quyết mọi mục trước khi lập kế hoạch; không nới `AF_SCOPE_REQUIRED`/`AF_DECISION_REQUIRED`. | PG-T03 |
| `tests.integration.test_assistant_value_access_api.AssistantValueAccessApiTests.test_02_state_has_exactly_the_documented_keys` | `state` có thêm trường `decisions`. | PG-T03 |
| `tests.integration.test_assistant_relationship_journey.AssistantRelationshipJourneyTests.test_success_journey_source_to_record`, `test_fanout_join_still_blocked_by_existing_reconcile_guard` | Phiên có phạm vi tính `joinUsage` từ `dataModel.relationships` và câu trả lời nối, không dùng tier `candidate` của `modelView`; kỳ vọng đổi sang `reference`/`unmeasured`, các chặn fanout vẫn giữ. | PG-T03 |
| `tests.integration.test_assistant_scope_journey.AssistantScopeJourneyTests.test_04_scope_failure_falls_back_to_the_legacy_path_and_still_reaches_record` | Sau khi thêm bước phạm vi, handoff có KPI và `confirmed_by = user`; đường không phạm vi không còn hợp lệ khi có `dataModel`. | PG-T03 |
| `tests.integration.test_assistant_problem_scope_api.AssistantProblemScopeApiTests.test_01_scope_route_sends_structure_only` | Gói cấu trúc đóng thêm `pendingFix` trên mỗi cột (PG-FR05). | PG-T05 |
| `tests.unit.test_assistant_problem_scope.AssistantProblemScopeTests.test_01_payload_has_structure_only` | Gói cấu trúc đóng thêm `pendingFix` trên mỗi cột. | PG-T05 |
| Bảy fixture `problem_scope_*_expected.json` và `assistant_problem_scope.schema.json` | `problemScope` đóng thêm trường `origin` (`ai`/`manual`); `scopeHash` không đổi. | PG-T06 |
| `tests/taskpane/taskpane_assistant_problem_scope.js` ca "a null scope shows the fallback sentence…" | PG-D07 bỏ câu hỏi quan hệ cũ khỏi bước Đề bài; ca đổi sang kiểm câu lý do, khối tự chọn và không còn câu hỏi cũ. | PG-T08 |
| `tests/taskpane/taskpane_assistant_journey.js` hai ca có câu "without a scope the legacy relationship questions are shown again" | Cùng PG-D07: câu hỏi quan hệ cũ không bao giờ hiện ở bước Đề bài. | PG-T08 |

## Nhật ký từng đợt

| Ngày | Task | Lệnh đã chạy | Số ca / kết quả | Task tiếp theo |
| --- | --- | --- | --- | --- |
| 2026-12-07 | PG-T01 | `py -m unittest tests.unit.test_assistant_plan_gate_fixture -v` | 3 ca mới ĐẠT; fixture `F010` 200×10 + `reps` 5 dòng, kỳ vọng tiền 26.199,50 / 19.000 / 7.199,50. Đã liệt kê 21 hành trình hiện có cần thêm bước phạm vi. | PG-T02 |
| 2026-12-07 | PG-T02 | `py -m unittest tests.unit.test_assistant_decision_ledger tests.integration.test_assistant_decision_api tests.contracts.test_coordinator_dispatch tests.integration.test_assistant_flow_api.AssistantFlowApiTests.test_all_routes_registered_with_central_authorization_and_slots -q` | 13 ca ĐẠT; 5 ca ledger + 3 ca HTTP mới. Sổ quyết định thuần, `decision()`, `state().decisions`, route `POST /api/assistant/decision`; ghi chú không vào `draftInputs`/payload runner. | PG-T03 |
| 2026-12-07 | PG-T03 | `py -m unittest tests.unit.test_assistant_freeze_v2 tests.unit.test_assistant_plan_draft tests.unit.test_assistant_quality_regressions tests.integration.test_assistant_data_profile_api tests.integration.test_assistant_data_profile_journey tests.integration.test_assistant_model_view_api tests.integration.test_assistant_problem_scope_api tests.integration.test_assistant_relationship_journey tests.integration.test_assistant_scope_journey tests.integration.test_assistant_value_access_api tests.integration.test_assistant_decision_api -q` | 147 ca ĐẠT; 2 ca HTTP mới. `plan_draft` trả `AF_SCOPE_REQUIRED`/`AF_DECISION_REQUIRED` (409); `drop_blank_key` chỉ vào `requiredFixes` khi sổ chọn `drop_rows`. 21 hành trình cũ đã thêm bước phạm vi. | PG-T04 |
| 2026-12-07 | PG-T04 | `py -m unittest tests.unit.test_assistant_decision_binding tests.integration.test_assistant_decision_api -q` | 8 ca ĐẠT; 3 ca binding + 2 ca HTTP mới. Cột `keep`/`other` bị đổi kiểu → `AF_PLAN_INVALID` path `keptColumn`; kế hoạch chỉ đọc cột đó như chữ được nhận và thẻ nhánh có `keptColumns`. | PG-T05 |
| 2026-12-07 | PG-T05 | `py -m unittest tests.unit.test_assistant_problem_scope.PlanGatePayloadTests tests.integration.test_assistant_problem_scope_api.AssistantProblemScopeApiTests.test_01_scope_route_sends_structure_only -q` | 2 ca ĐẠT; 1 ca unit mới. `scope_payload` gửi `{name, kind, pendingFix}`: `paid_date` → `date`/`true`, `txn_id` → `text`/`false`, `revenue`/`amount_vn` → `number`/`true`. Hợp đồng 007 §5 cập nhật. | PG-T06 |
| 2026-12-07 | PG-T06 | `py -m unittest tests.integration.test_assistant_decision_api tests.unit.test_assistant_problem_scope tests.integration.test_assistant_problem_scope_api tests.contracts.test_coordinator_dispatch tests.integration.test_assistant_flow_api.AssistantFlowApiTests.test_all_routes_registered_with_central_authorization_and_slots -q` | 33 ca ĐẠT; 1 ca HTTP mới. Route `POST /api/assistant/problem-scope/manual` (không phải job Codex) dựng phạm vi `origin = manual`, 0 lần gọi AI; 0/41 cột → `REQUEST_LIMIT`, cột lạ/thừa khóa → `INVALID_REQUEST`; `AF_SCOPE_REQUIRED` đã có từ T03. Schema + bảy fixture thêm `origin`. | PG-T07 |
| 2026-12-07 | PG-T07 | `py -m unittest tests.unit.test_assistant_quality_repair tests.integration.test_assistant_quality_repair_api -q`; `node tests/taskpane/taskpane_preparation_runtime.js` | 75 ca ĐẠT; 4 ca unit + 4 ca HTTP mới. `normalize-date-assumed` ghi 200 ô `ship_date` = 45316 (`dd/mm/yyyy`) và 10 ô `due_date` = 45356 (`mm/dd/yyyy`); `normalize-number-assumed` ghi 200 ô `qty_amb`, tổng 250.000/250; cột đã chứng minh → `order_already_proven`/`style_already_proven`, 0 ghi; ô chứng minh ngược → `unresolvedRows`. Runtime ghi cả hai action. AGENTS.md + hợp đồng 007 §11 nguyên văn. | PG-T08 |
| 2026-12-07 | PG-T08 | `node tests/taskpane/taskpane_assistant_problem_scope.js`; `node tests/taskpane/taskpane_assistant_understand.js`; `node tests/taskpane/taskpane_assistant_journey.js`; `node tests/taskpane/taskpane_preparation_runtime.js` | Problem scope 19 ca, understand 71 ca, journey 30 ca, runtime ĐẠT. Khung quyết định có nhãn đóng, ghi chú Khác, dòng khóa, nút `Mở cảnh báo để sửa`; không phạm vi có câu lý do + `Thử lại` + tự chọn 1–40 cột; câu hỏi quan hệ cũ bị bỏ; cảnh báo ngày/số chưa chứng minh có điều khiển `Quy về mẫu này`/`Đổi sang số` không hỏi quyền đọc mẫu. | PG-T09 |
| 2026-12-07 | PG-T09 | `py tools/run_checks.py fast`; `py tools/run_checks.py runtime`; `py -m unittest discover -s tests -v` | fast `gate=fast run=1745 failed=0 errors=0 skipped=3 elapsed=406.713s`; runtime `gate=runtime run=18 failed=1 errors=0 skipped=0 elapsed=366.965s` (`PARITY_FIXTURE_TIMEOUT`), ca parity chạy riêng `Ran 1 test in 106.432s OK`; discovery `Ran 1766 tests in 763.734s OK (skipped=6)`. Hợp đồng 007 §5/§6/§9/§11, spec 007 UD25/UD33, `ASSISTANT_FLOW_SPEC.md`, `CURRENT_STATUS.md` đã cập nhật. Excel thật **Blocked**. | Hết 010 |

## Kiểm soát (người kiểm điền)

| Đợt | Phạm vi diff đã xem | Chạy lại độc lập | Kết luận |
| --- | --- | --- | --- |
| 010 (PG-T01 → T09, PG-K1 → K5), kiểm 2026-12-07 | 15 commit `c5e77a9`…`fd96c16` trên nhánh `feature/010-plan-gate-decisions`. Không đụng `pbip_assistant/powerquery/`, `_questions`, `assistant_model_view.py`, `dataProfile`, `dataModel`, hai schema của chúng. Không route nào thêm vào `CODEX_JOB_PATHS`. Câu thêm vào `AGENTS.md` đúng nguyên văn đã giao. Không chốt chặn nào bị bỏ; không thêm `skip`. `tests/required_cases.json` không xóa ca nào. | Ba vòng kiểm. Vòng 1 `FIX`: commit cuối không tự đứng được (12 file kiểm thử chưa commit; 39/70 ca lỗi trong worktree sạch), lọc `drop_blank_key` tra nhầm mục, `keptColumns` sai nghĩa, năm tiêu chí chưa có ca. Vòng 2 `FIX`: `keptColumns` vẫn sót cột dùng làm khóa group/select/sort/merge. Vòng 3: đã sửa, thử trực tiếp năm kiểu tham chiếu đều nhận, ca âm rỗng. Kỳ vọng `F010` tính lại độc lập khớp: `ship_date` 200 ô 25/01/2024; `due_date` 10 ô 05/03/2024; `qty_amb` 250.000 và 250; `revenue` 19.000 và 7.199,50. Cổng fast do người kiểm chạy trên commit cuối, working tree sạch: `gate=fast run=1751 failed=0 errors=0 skipped=3 elapsed=323.999s`. Runtime và discovery không chạy lại sau các vòng sửa; lần gần nhất của người triển khai (trước K1): discovery 1.766 ca đạt, runtime 1 lỗi `PARITY_FIXTURE_TIMEOUT` (môi trường), ca đó chạy riêng đạt. | **Chấp nhận.** Excel thật `Blocked`: chưa có bằng chứng trên Excel thật cho 010. Dừng tại đây; 011 chờ chủ dự án. |

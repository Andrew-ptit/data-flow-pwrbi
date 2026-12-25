# Current implementation status

Updated: 2026-12-25 (Asia/Saigon). This page is a current status summary. Historical reports are available through Git.

## 25 December 2026 · Integration decision

The project owner accepted the following integrated scope for continued development.

| Feature | Integration status | Verification boundary |
| --- | --- | --- |
| [017 · Additional cleaning rules](../../specs/017-extra-clean-rules/acceptance.md) | **PASS** · owner accepted 017A–F | Feature-specific synthetic run recorded 1,421 passed, 0 failed and 3 live Excel cases not run. |
| [019 · Input performance](../../specs/019-large-data-input-performance/acceptance.md) | **PASS** · owner accepted the integrated changes through 019E | The W02 benchmark was paused. No conclusion on the full performance targets. |

The integration decision is separate from release qualification. On 25 December the legacy K1–K10 command on the publication snapshot reported 919 passed, 2 failed and 8 not run in 184.345 seconds. This run was excluded from the publishing decision. No live Excel or Power BI Desktop verification was performed for this publication.

## Next development roadmap

Follow the [interactive four-step review](https://andrew-ptit.github.io/data-flow-pwrbi/overview.html) in order. Start with CSV/XLSX ingestion, session-scoped DuckDB and Parquet preparation and a synthetic benchmark. Use each verified output in the next journey, with independent expected values.

| Step | Design groups | Intended output |
| --- | ---: | --- |
| 1 · Data Engineering | 10 | Source-preserving cache, logical types and verified profiles |
| 2 · Data Understanding | 16 | Validated key candidates, grain, table roles and relationships |
| 3 · Data Quality & Cleaning | 17 | Approved, reconciled clean data and reusable rules, including the planned 018 workflow |
| 4 · Business Understanding & Model Recommendation | 10 | Approved objectives, metrics, model and Power BI handoff |

The 53 design groups guide future work. The nine review proposals in the HTML remain open. Step 5 will cover automation and verification in Power BI.

## Folder cleaning 017 · Local trial, 21 December 2026

Integrated 017A–F on 019E in the working tree, runtime `554e61cb14cae9ec`. Development checks cover synthetic HTTP journeys, number and text rules, separate duplicate decisions, staged exports, auxiliary hash checks and simulated task-pane actions. See the [017 verification record](../../specs/017-extra-clean-rules/acceptance.md). Live Excel, Power BI Desktop and independent acceptance remain open. The paused W02 performance run targets a separate 019E snapshot.

## Planned work

- [Spec 018](../../specs/018-rerun-rule-set/spec.md): lưu bộ quy tắc có phiên bản, chạy lại cho thư mục raw mới, `so_sanh_dot.json`, mỗi đợt một thư mục đích mới. Phụ thuộc 017; phần cập nhật mô hình phụ thuộc 014F.
- **Để sau, chưa có spec:** đợt 016 nâng trần ghi vào Excel (LD-D55 của 015); partition theo đợt và cộng dồn trong Power BI (spec 018 mục 11).
## Single folder flow (feature 015) — automated pass; UI evidence is simulation only

[Spec 015](../../specs/015-single-folder-flow/spec.md) makes the folder clean flow the single folder entry in the task pane ("Chọn thư mục" → bảng "Làm sạch dữ liệu từ thư mục", không còn nút "file/thư mục lớn"), reads every populated sheet of a multi-sheet XLSX as its own table, adds the `ownKey`/`rowNumber` sample modes next to `sharedKey` (every sampled table gets at least one row), and switches the old folder-to-workbook import off in the UI via `folderImportV1` (hằng `FOLDER_IMPORT_ENABLED` trong `coordinator/endpoints/large.py`, mặc định `false`; các lệnh `preparation` vẫn chạy vì bước 4 dùng chúng ghi mẫu).

- `py -B tools/flow_check.py --through 10` (scale small): `through=10 pass=1411 fail=0 not_run=3 elapsed=678.003s`, mã thoát 2 — NOT RUN chỉ `K4.excel.*` (Excel Desktop thật).
- `py -B tools/flow_check.py --through 4 --scale large` (F012-L, 2.000.000 dòng): `through=4 pass=667 fail=0 not_run=3 elapsed=3088.366s`. Đo bộ kiểm: `passA.elapsedSeconds=485.605` · `prepare.elapsedSeconds=163.552` · `passA.peakMemoryBytes=3291066368` (bộ nhớ tiến trình bộ kiểm, không phải sản phẩm).
- `--through 10 --scale large`: Not run (không thuộc chặng).
- Bằng chứng giao diện của feature này toàn bộ là **mô phỏng** DOM/HTTP trong node: `sim_single_entry.js` 85, `sim_large_flow_015.js` 42, `sim_pbi_steps.js` 90, `sim_k1_sample_source.js` 9 khẳng định. **Chưa có bằng chứng Excel thật** — T317 `Blocked`, chờ chủ dự án kiểm tay theo danh sách trong sổ 015.
- `folderImportV1` là `false` trên bản coordinator hiện tại: đường nhập file từ thư mục vào workbook đang tắt ở giao diện; `largePowerBiV1` vẫn tắt cho tới khi 014F xác minh MCP thật (xem mục feature 014).
- Nâng trần ghi vào Excel (LD-D55) là đợt 016 — chưa có spec.

## Large-data clean rules (feature 013) — K1–K8 automated pass at small scale; live Excel/AI not run

[Spec 013](../../specs/013-large-data-clean-rules/spec.md) extends the feature-012 large-data flow with decision cards (pass B), cleaning rules, AI grouping, problem scoping and pass C clean export. Full stack built: `sources/stream/{scan,cards,rules,grouping,clean}.py`, `coordinator/endpoints/{large,large_clean}.py`, `coordinator/jobs.py` background jobs, and the task-pane flow `excel_addin/large_flow.js` behind the `largeDataV1` capability. Contract: `specs/013-large-data-clean-rules/contracts/workflow-io.md` plus `specs/012-large-data-sample-rules/contracts/workflow-io.md`.

- `py -B tools/flow_check.py --through 8` (scale small): `pass=965 fail=0 not_run=3` — NOT RUN chỉ `K4.excel.*` (Excel Desktop thật), mã thoát 2.
- `py -B tools/flow_check.py --through 8 --scale large` (F012-L, 2.000.000 dòng): `pass=917 fail=0 not_run=3` (10.336 s; NOT RUN chỉ `K4.excel.*`). Đo bộ kiểm: passA 508 s · prepare 173 s · import 2,2 s · passB 345 s · passC 334 s · `clean.totalBytes` 90.909.628 · `scan/status` trung bình 0,108 s.
- Per-pass measures on F012-L (VERDICT-013E-r1, product, separate processes): pass A scan 130 MB / 502 s · pass B cards 44 MB / 283 s · pass C clean 45 MB / 316 s.
- `peakMemoryBytes` printed by flow_check measures the harness process, not the product.
- Not run / Blocked: Excel Desktop thật (task pane, marker sheet, Office.js) — **Blocked**, chờ chủ dự án sideload `tools/excel_addin/manifest.xml`; AI thật cho `grouping/propose` và `problems` — **Not run** (kiểm dùng bộ trả lời cố định); mọi bằng chứng task pane hiện có là **mô phỏng DOM/HTTP**, không phải Excel thật.
- **Feature 012 và 013 chưa có bằng chứng Excel thật nào** — mọi mức "PASS" ở hai feature này là kiểm HTTP/mô phỏng trên dữ liệu tổng hợp.

## Live Power BI MCP (feature 014) — K9–K10 automated pass on the fake MCP; nothing real verified yet

[Spec 014](../../specs/014-powerbi-live-mcp/spec.md) extends the large-data flow with steps 9–10: build a Power BI model over the pass-C clean folder through Microsoft's Power BI Modeling MCP, then propose and create DAX measures. Core lives in `pbip_assistant/powerbi/live/` (`mcp_client`, `adapter`, `mquery`, `clean_input`, `build`, `measures`, `__main__` CLI); HTTP routes in `coordinator/endpoints/large_pbi.py`; task-pane steps 9–10 in `excel_addin/large_flow.js` behind the `largePowerBiV1` capability.

- `py -B tools/flow_check.py --through 10` (scale small): `pass=1220 fail=0 not_run=3` — NOT RUN chỉ `K4.excel.*` (Excel Desktop thật), mã thoát 2.
- `py -B tools/flow_check.py --through 10 --scale large` (F012-L, 2.000.000 dòng): `pass=1172 fail=0 not_run=3` (14.123,9 s; NOT RUN chỉ `K4.excel.*`; đo `k9.folderCheck` + `k9.keyCheck` trên thư mục sạch F012-L).
- K9–K10 chạy hoàn toàn trên `tools/fake_pbi_mcp.py` (MCP giả theo kịch bản JSON-RPC/stdio); hai lệnh đồng bộ `pbi/instances` + `measures/create` bị chặn 30 giây (`_PBI_SYNC_TIMEOUT`), hai việc nền 300 giây.
- `largePowerBiV1` chỉ `true` khi có lệnh MCP **và** file `powerbi/live/mappings/<tên>.json`; hiện chỉ có `mappings/fake.json` nên trên máy người dùng năng lực này **đang tắt** (bước 9–10 không hiện) cho tới khi 014F xác minh MCP thật.
- **Chưa có bằng chứng**: Power BI Desktop thật, MCP thật (`mappings/microsoft.json` chưa tồn tại), AI thật (kiểm dùng `FixedMeasureResponder`), Excel thật. Bằng chứng task pane bước 9–10 là **mô phỏng DOM/HTTP** (90 khẳng định), không phải Excel thật.

## Large-data flow (feature 012) — specified, not built; Advanced M switched off

[Spec 012](../../specs/012-large-data-sample-rules/spec.md) records the business decisions the user confirmed on 2026-12-10 for sources that do not fit in Excel: measure on the files, show a sample, fix with named rules, export a package for Power BI. A plan for waves 0 and 1 exists (`plan.md`, `research.md`, `data-model.md`, `contracts/workflow-io.md`, `quickstart.md`) and awaits the owner's review; `tasks.md` lists T001–T034 for those two waves, and none of that flow is implemented. The plan replaces a unit-test suite with a cumulative step check (`tools/flow_check.py --through N`, not yet written) at the owner's request. All 22 decisions are confirmed (LD-D22, the new flow's own size limits, on 2026-12-11); four unverified points are listed in its §9.

The only part built is LD-FR26: free-form Advanced M is switched off. `ADVANCED_M_ENABLED = False`; the bootstrap capability `advancedMPolicy` is `null`; `/api/pq/run-sheet`, `/api/pq/propose` and `/api/pq/check-source` answer 410 `PQ_ADVANCED_DISABLED` before reading the body; the task pane keeps the Power Query mode bar hidden while no policy is advertised. Checked with real HTTP calls against a coordinator on an ephemeral port: the three routes return 410 and `/api/pq/v2/plans` still reaches its own input validation. The historical fast gate (run outside the tree as described below) gives 17 failures: the 4 listed in the next section and 13 that assert Advanced M is available (`test_advanced_policy_crosscheck`, the `run-sheet`/`propose` cases of `test_pq_api`, `test_full_v2_api_and_advanced_contract_coexist`, and two slot cases of `test_coordinator_server` that use `run-sheet` as their vehicle). With the switch set back to `True` in the gate copy those four modules pass, so the 13 come from the switch alone; the task-pane script cases pass. The task pane change has not been exercised in Excel: Not run.

## Measurement fixes and speed-up (2026-12-10) — historical gate run outside the tree

Scope: `sources` (CSV/XLSX readers, ingest, the WL2 key report, `dataProfile`/`dataModel`) and the coordinator POST error path. Nothing here is live Excel evidence; live gates remain Not run.

Unchanged results, less work: one `key_report` per understand call instead of four; CSV ingest no longer builds the discarded per-column profile; table copies use a row-level copy instead of `deepcopy`; `profile_table` and `_iso_date` avoid per-cell generator and exception cost; `_table_kind` skips the date scan for single-column grains; worksheets are parsed as a stream.

Changed behaviour (each was a defect):

| Area | Before | Now |
|---|---|---|
| `dataModel` relationships in `head` scope | target key set built from head rows only, so a lookup larger than the head lost its relationship | target key set covers every row of the target table |
| `DQ_OUTLIER` | zero interquartile range flagged every value different from the median | zero interquartile range reports no outlier |
| Workbook payload numbers | floats below 1e-4 or from 1e16 stored in exponent form and counted as text | stored in plain decimal form |
| XLSX table range | a table `ref` could yield more than 100,000 rows | `XLSX_LIMIT` |
| XLSX number cells holding `NaN`, `inf` or `1_000` | accepted as numbers | kept as text with an issue |
| XLSX cells without `r` | `INVALID_XLSX` | positioned after the previous cell |
| WL2 candidate-key search | budget exhaustion raised `AF_UNDERSTAND_LIMIT` even when the table already had a key | the keys found so far are kept; a table with no key still raises |
| Coordinator POST | an unexpected exception dropped the connection | JSON 500 `INTERNAL_ERROR`; the log carries only the exception type and code location |

Evidence. The fast gate of commit `1a18a72` was extracted outside the repository (`git archive HEAD`), given the working-tree `pbip_assistant` plus the eight compatibility files removed on 2026-12-08, and run with `py tools/run_checks.py fast -q` (1820 cases):

| Run | Result |
|---|---|
| Before these changes | 1 failure: `test_preparation_gate` (`Preparation gate never became ready`) |
| Unchanged-results batch only | the same 1 failure, nothing else |
| All changes | 4 failures: the same one, plus `test_06_key_limit_keeps_full_profile_for_the_next_sample_measurement`, `test_07_new_compute_load_discards_the_held_full_profile` and `test_wl2_limit_maps_to_af_understand_limit_409_and_leaves_no_partial_state` |

The three added failures assert the old key-limit behaviour (409 for a table that has a key) and now receive 200. One run also hit the known connection flake in `test_12_busy_codex_slot_returns_429_without_calling_the_adapter`; the module passes alone. Runtime, Codex and live gates: Not run.

Timing on synthetic CSV (orders/customers/products), old and new code back to back on the same machine:

| Rows | Ingest compute | Understand |
|---|---|---|
| 5k / 1k / 200 | 0.33 s → 0.23 s | 5.60 s → 1.47 s |
| 30k / 5k / 500 | 1.83 s → 0.84 s | `AF_UNDERSTAND_LIMIT` after 6.07 s → 6.27 s, succeeds |
| 100k / 50k / 2k | 6.93 s → 3.94 s | `AF_UNDERSTAND_LIMIT` after 15.92 s → 17.32 s, succeeds |

XLSX, one sheet of 100,000 × 10: 12.09 s → 10.71 s; peak traced memory 699 MB → 111 MB.

Not addressed: everything is still held in memory and bounded at 100,000 rows per source; the legacy WL2 measurement (`assistant_keys`, `assistant_roles`, `assistant_model_view`) and the 007 `dataModel` still both run in one understand call and dominate its time at 100k rows.

## Repository cleanup (2026-12-08) — no automated gate

At the user's request the tree was reduced to product code, contracts and tools. Removed: `tests/` (381 files), `tools/run_checks.py`, `tools/check_timings.py`, `tools/live_excel_gate.py`, `tools/review_003.py`, `tools/assistant_flow_smoke.ps1`, the three Python scripts under `examples/`, the five flat schema aliases and the unused `pbir`/`planning`/`tmdl` facades. All are recoverable from Git commit `1a18a72`. Verification after the cleanup: every `pbip_assistant` module imports (147/147), the CLI and source-UI entrypoints answer `--help`, and every `schema_path` name resolves. No fast/runtime/live gate exists any more, so the gate results recorded below describe commits up to `1a18a72` and cannot be re-run from the current tree; references to `tests/...` in this page and in `specs/` are historical evidence.

## Business decision cards (feature 011) — automated pass, live Blocked

Feature 011 (BD-T01 → BD-T09) implements the five measured decision-card kinds, the 010 ledger integration, filtered `cardHints`, `businessDecisions` for the planner with assumption review, the decision-based control check and freeze gate, record 2.1 / node 1.1 / `powerBiHandoff` 1.1, and the task-pane card, branch-check, assumption, question and record views. T3 follows the owner's choice (b): the literal zero rule, so F011 "amount theo rep" shows five cards and the lock line `Còn 5 thẻ chưa quyết.`

Verification on the final commit: fast gate ran twice — each run had one known connection flake (different test each time, each passes alone) and no product failure; runtime gate passed (`run=18 failed=0 errors=0`, Excel COM + Power Query M six-join parity Pass); full discovery passed (`Ran 1841 tests ... OK (skipped=6)`); all 12 task-pane scripts are in the gate. Known limits: cards, `AF_DECISION_REQUIRED`, the refusal of text `answers` and `decisionCheck` apply only when the session has a `dataModel`; a sample-only session keeps the old behaviour (no cards, text answers still sent). The task-pane journey stops at freeze (the Office.js double cannot write sheets) — approve → apply → record → node read-back is proven by `test_10_record_2_1_and_node_1_1_over_http`; the UI never sends old text answers once a `dataModel` exists; the node limit is 128 characters per decision string. Live Excel is **Blocked** (no interactive Excel/Office.js in this environment); no live Excel claim is made.

## Plan gate and session decisions (feature 010) — automated pass, live Blocked

Feature 010 is implemented through PG-T09 on `feature/010-plan-gate-decisions`. The problem step keeps an in-memory decision ledger for every level-1 finding in scope; `plan_draft` rejects a measured session with `AF_SCOPE_REQUIRED` or `AF_DECISION_REQUIRED` until a scope and every decision exist. A failed scope analysis shows a closed reason, retry and a 1-40 column manual picker (`origin = manual`, no AI call); the legacy relationship questions are removed from this step. The two write choices use `normalize-date-assumed` and `normalize-number-assumed`, which apply the user's stated order/separator under the existing 008 attempt, one-use permit, pre-write check and read-back, with no Codex call and no value-access grant. `drop_blank_key` is only proposed after the explicit `drop_rows` choice, and a kept column cannot be retyped (`AF_PLAN_INVALID`).

Automated evidence: quick checks and the final fast/runtime/discovery gates are recorded in the [010 acceptance matrix](../../specs/010-plan-gate-decisions/acceptance.md). Live Excel remains **Blocked** at the same desktop sideload/Office.js boundary as 009A. A sample-only session (`dataModel = null`) keeps the pre-010 behavior and is not gated; this is the known size-limit boundary. No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0).

## Tier-1 date and number accuracy (feature 009A) — automated pass, live Blocked

Feature 009A is implemented through NQ-T10 on `feature/009a-tier1-date-number`. `DQ_DATE_AS_TEXT` now fires when ISO plus text dates reach 90% and at least one cell is not ISO; findings carry `dateEvidence` per separator, and a date plan fix is `to_date` only for one proven `/` order with the matching `en-GB`/`en-US` culture. `DQ_NUMBER_AS_TEXT` carries `numberEvidence` with a proven A/B separator style. Two local in-place actions, `normalize-number` and `normalize-variants`, run without Codex or a value-access grant and reuse the 008 attempt, one-use permit, pre-write source check and verified read-back; the warning UI shows the measured evidence and both buttons, and the format picker offers `Theo từng cách viết` only when the machine proved at least two writing styles.

Automated evidence: `py tools/run_checks.py fast` -> `gate=fast run=1717 failed=0 errors=0 skipped=3 elapsed=451.380s`; `py tools/run_checks.py runtime` -> `gate=runtime run=18 failed=1 errors=0 skipped=0 elapsed=625.085s` with the known environment `PARITY_FIXTURE_TIMEOUT; [parity] save-synthetic-fixture`, and the affected parity case passed alone (`Ran 1 test in 32.258s OK`); `py -m unittest discover -s tests -v` -> `Ran 1738 tests in 917.236s OK (skipped=6)`. The 12 task-pane scripts remain in the fast gate. Live Excel qualification is **Blocked**: this session has no interactive sideload/Office.js execution for the synthetic `tests/live` harness, so no native write/read-back/reopen evidence exists. Exact per-ID matrix: [feature 009A acceptance](../../specs/009-tier1-date-number-accuracy/acceptance.md). No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0).

## CSV Table and duplicate repair review on 2026-11-30

The direct import initially created the sheet but failed Table read-back with Office.js `PropertyNotLoaded: items`. It now reads the same Table collection proxy it loaded and synchronized. An isolated native Excel run imported a synthetic CSV as a Table, measured 29 rows × 2 columns, confirmed `product_id`, deleted one exact duplicate, resumed **Đề bài**, saved, reopened, and measured 28 rows with one remaining warning. The isolated folder selection used a fixed synthetic source. Backup package validation still rejects the Table-bearing output. See [acceptance evidence](../../specs/008-ai-quality-resolution/acceptance.md#kiểm-tra-sau-bàn-giao-2026-11-30).

The approved direct CSV import trims leading and trailing whitespace in column names and displays the original and resulting names after advancing to **Hiểu dữ liệu**. The native two-file run verified one Table import and one rejected file with duplicated normalized column names. Backup is outside the agreed scope. See [CSV header evidence](../../specs/008-ai-quality-resolution/acceptance.md#chuẩn-hóa-tiêu-đề-csv-theo-quyết-định-2026-11-30).

## Folder selection and import latency

Folder browsing uses the current session's picker selection before attaching to Excel. The picker and directory listing run outside the global coordinator state lock. Choosing a folder skips a startup scan that has yet to begin and prevents a pending scan from advancing the pane. The source pane shows status while the dialog is opening and after cancellation, including when the startup workbook read finishes in the meantime.

Verified on base `40737e6` plus the working tree. Five loopback HTTP listings of 500 synthetic files took a median 16.3 ms and a maximum 16.9 ms, with zero workbook attachments. The isolated Excel task pane on port 3078 opened the native picker, listed a single synthetic CSV, imported its two rows and two columns into one sheet, reread the workbook, and reached **Đề bài**. Closing the fixture without saving preserved its original SHA-256 `7050bdd4a5ca142e2bbd347b4f592f1404d85dc9e58314f8edd5c8eeb0aff0a5`. After the follow-up startup guards, `py -m tests.live.flow_tester --only FT-A3-tp-fin --run-id folder-flow-import-final` passed in 4.0 s with seven imported sheets, and `py -m tests.live.flow_tester --only FT-D1-tp-fin --run-id folder-flow-continue-final` passed in 4.8 s and reached **Đề bài**. See the [folder browse contract](../../specs/003-source-import-redesign/contracts/source-import.md). The pre-existing coordinator on port 3079 was left running with its previously loaded code.

Final `py tools/run_checks.py fast --quiet` exited 0 with `run=1624 failed=0 errors=0 skipped=3 elapsed=442.166s`. Two measurements timed out during the earlier concurrent run. Each passed on the isolated retry with the original deadline and in the final regression gate.

## Quality repair in the Understand step (feature 008)

The working tree adds scoped in-place date/time repair for eligible cells and exact duplicate deletion inside an identified Excel Table. Date repair writes only the eligible cells after value access and an explicit action. Deletion requires confirming the business key and approving the exact removal list. The coordinator rejects stale target identity and one-use permit replay. It requires native read-back to verify a write and rereads the source before using it in the problem step. See the [acceptance evidence](../../specs/008-ai-quality-resolution/acceptance.md).

The fast regression gate ran 1,622 cases with zero failures or errors and three skips in 529.910 seconds. Real Codex returned the closed date-repair rule on a synthetic, two-row sample. The native Office.js gate is **Blocked** at desktop tooling, so Excel write/delete and reopen are pending live qualification. The separate Typed/M runtime test timed out during synthetic Excel fixture setup on retry (`PARITY_FIXTURE_TIMEOUT`).

2026-11-29 supplement: each successful CSV import now creates one verified Excel Table per new sheet, and the server accepts the import only when its read-back receipt matches exactly one Table at A1 with the reviewed shape and header hash. The duplicate flow first runs a read-only scope precheck; the key form opens only when eligible, shows the suggested key and business question, separates affected rows, exact copies, conflicts and missing keys, and a server-side cancel invalidates a proposal when the user changes or cancels the key. Progress (`Đang ghi`, `Đang kiểm tra lại`) and the final receipt are drawn at the warning from a full remeasure, so a composite-key deletion that leaves `product_id` duplicated shows `Đã xóa 1 dòng · product_id vẫn còn trùng` instead of `Đã xử lý`.

Automated evidence on this working tree: `py tools/run_checks.py fast --quiet` -> `gate=fast run=1635 failed=0 errors=0 skipped=3 elapsed=421.883s`, exit 0; `py tools/run_checks.py runtime --quiet` passed once with `run=18 failed=0 errors=0 skipped=0 elapsed=539.838s`; later reruns hit the documented environment timeout `PARITY_FIXTURE_TIMEOUT; [parity] save-synthetic-fixture`, and each affected parity case passed alone. `py -m unittest discover -s tests -v` ran `1656 tests in 684.686s` with the same single environment failure and 6 skips. Exact commands and evidence are in the [feature 008 acceptance matrix](../../specs/008-ai-quality-resolution/acceptance.md). Live Excel remains **Blocked** at desktop tooling; package-level native Table evidence and CSV header trimming are open items in HANDOFF §12. No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0).

## Understand-data redesign (feature 007) - automated pass, live Not run

2026-11-25. `2. Hiểu dữ liệu` is now a read-only step over measurements taken on all measured rows. Step 1 asks the value-access question right after the scan and blocks the later steps until answered; the answer uses the existing session-scoped `valueAccess` and granting it sends no Codex request. Step 2 shows `Dữ liệu của bạn trông như thế nào?` with a summary, a scope line, three-level warnings, expandable table cards, per-column warnings with a fix, the six-column `Thống kê chi tiết` view and a `Sửa` control for an unknown grain. The new derived `dataModel` (closed schema `1.0`) carries keys/grain, table kind, relationships, measurement scope and warnings, including the new `DQ_CONSTANT_COLUMN`, `DQ_DISCOUNT_OVER_TOTAL` and `DQ_OUTLIER`; `understand`, `understandHash`, `snapshotHash`, `modelView`, `profileHash` and `dataProfile` are unchanged. Step 3 runs `POST /api/assistant/problem-scope` only after the user's action, sends the prompt and structure only (no cell values), and asks only the relationships the problem needs (`info`/`ask`/`choose`/`manual`), including paths through an intermediate table. Confirmed joins and the three automatic type fixes are kept for the planner; `powerBiHandoff` keeps the confirmed relationships, one KPI per planned problem and the type fixes for phase 2. The relationship diagram and the `Mở rộng` dialog are removed.

Automated evidence on `f5c3e51` (T730):
- `py tools/run_checks.py fast --quiet` -> `gate=fast run=1597 failed=0 errors=0 skipped=3 elapsed=371.968s`, exit 0.
- `py -m unittest tests.taskpane.test_taskpane_js` -> `Ran 17 tests in 6.150s`, `OK`, exit 0.
- `py -m tests.live.flow_tester --run-id t727` -> `flowtest run=97 pass=91 fail=4 blocked=0 notrun=2 decide=0 elapsed=241.0s`, exit 1. The 4 failures (`FT-A4-tp-sales`, `FT-A5-synthetic`, `FT-A6a-synthetic`, `FT-G9-synthetic`) and 2 not-runs (no `PQPC_FLOW_DATASET`) are the pre-007 baseline after the removed diagram/dialog cases; all `FT-K*` cases pass.

`py tools/run_checks.py runtime` and `py -m unittest discover -s tests -v` are **Not run** for this feature. Live Excel end-to-end is **Not run**: no Excel Desktop or live harness was used in this environment. Live Codex for the first problem-scope call is **Not run** (the repo owner measures it later, D12). Unit, HTTP, task-pane and flow-tester simulation is not live Excel evidence. Exact per-ID matrix: [feature 007 acceptance](../../specs/007-understand-data-redesign/acceptance.md). No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0). Feature branch `feature/007-understand-data-redesign`; not merged, not pushed.

## Data-quality profile (feature 006) - automated pass, live Blocked

> Step-2 UI superseded 2026-11-25 by feature 007: the separate `Chất lượng dữ liệu` block (DQ07) and the value-access timing (DQ14) are replaced by the card/column view and the post-scan prompt above. The profile, findings, `planUsage` and value-access grant mechanics below remain in effect.

2026-11-24. `2. Hiểu dữ liệu` now shows a `Chất lượng dữ liệu` block from a derived `dataProfile` (closed schema `1.1`). Each column reports `kind`, `filled`, `empty`, `emptyRate`, `distinct`, `unique`, `invalid`, `min`, `max` and up to five `top` values; the ten closed findings (`DQ_DUPLICATE_KEY`, `DQ_BLANK_ROW`, `DQ_DUPLICATE_ROW`, `DQ_CASE_WHITESPACE_VARIANT`, `DQ_MIXED_TYPE`, `DQ_MISSING_VALUE`, `DQ_DATE_AS_TEXT`, `DQ_NEGATIVE_NUMBER`, `DQ_RULE_DATE_ORDER`, `DQ_RULE_PRODUCT`) carry severity, counts, `columns`, a server-built sentence and at most three examples. Cross-column rules are probed on the first 200 measured rows and checked on all measured rows (≥ 95% correct with at least one violation); a 2,000,000-evaluation budget sets `rules.truncated` instead of failing. Findings are ordered by severity, count desc, `tableId`, `column`, `code`. The profile measures every row within a 400,000-cell budget (`scope = "full"`); over the budget it measures the first N rows per table (`scope = "head"`), and a sample reload reports `scope = "sample"`. A full profile measured before a key-search limit is retained and reused for a matching sample reload (`scope = "full"` while `modelView.measuredOn = "sample"`). `profileHash` is deterministic. The block shows the exact scope sentence, the finding count, one native button per finding in server order and, on selection, the six-column profile table with Vietnamese kind labels; without a profile the whole block is hidden. Every public branch card also carries a derived `planUsage` (`schemaVersion "1.0"`) listing only findings whose `columns` intersect the source columns the plan actually uses, in `dataProfile` order; it is information only (no blocker, route, error code or confirmation control). `dataProfile`/`planUsage` are derived: they are not part of `understandHash`, `snapshotHash`, `planHash`/`planningHash`, Spec, Record or the Codex payload. The cleaning-receipt engine exists as an engine only (T606) and is not yet wired to the plan card.
2026-11-24. 006B adds a session-scoped value-access grant and AI explanation of findings. `valueAccess` defaults to `"none"`; granting requires an existing `dataProfile`; revoking, loading or binding a new source, changing the workbook, a new session or expiry return it to `"none"`, and a new session never inherits it. Without a grant, no 006B Codex call happens. After an explicit grant, `POST /api/assistant/quality-advice` builds the payload locally: column profiles, findings and at most 100 engine-selected rows per sheet (the first 30 plus rows named by finding examples), cells cut at 256 characters, at most 200 columns and 512 KiB per request; over the byte ceiling it reduces rows per table and reports the actual rows sent. The Codex response uses a closed schema (`summary` ≤ 800 characters, at most 20 items, `explanation`/`suggestion` ≤ 600, `question` ≤ 300); items naming unknown findings are dropped and duplicate `findingId`s keep the first. The UI asks `Cho phép AI đọc một phần giá trị để giải thích các phát hiện?`, shows what will be sent, the sent-row line, the label `AI · chưa kiểm chứng`, the summary and per-finding explanation/suggestion/question, a revoke button, and `Chưa có giải thích từ AI.` on Codex absence/error/schema failure without blocking `Tiếp tục: Đề bài`. Advice is bound to `profileHash`, is cleared when the profile changes, and never changes data, plan, approval, Spec, Record or any existing hash.

Automated evidence on the T614 working tree (base `f2a4332`):
- `py tools/run_checks.py fast --quiet` -> `gate=fast run=1446 failed=0 errors=0 skipped=3 elapsed=238.393s`, exit 0.
- `py -m unittest tests.taskpane.test_taskpane_js -v` -> `Ran 18 tests in 4.757s`, `OK`, exit 0.
- `py -m tests.live.flow_tester --run-id t614-full` -> `flowtest run=102 pass=94 fail=6 blocked=0 notrun=2 decide=0 elapsed=147.9s`, exit 1. All 11 `FT-I*` cases pass, including new `FT-I6-dq-rules-synthetic` (`planUsage` on both cards, `used=[1, 1]`) and `FT-I7-dq-rules-synthetic` (exactly the two rule codes); the 6 failures (`FT-A4-tp-sales`, `FT-A5-synthetic`, `FT-A6a-synthetic`, `FT-C4-tp-sales`, `FT-C4-tp-fin`, `FT-G9-synthetic`) and 2 not-runs (no `PQPC_FLOW_DATASET`) are exactly the pre-006 baseline.
- Focused: `tests.unit.test_assistant_data_rules` 6/6 + `tests.unit.test_assistant_plan_usage` 10/10 + `tests.contracts.test_data_profile_contract` 6/6 (`Ran 22 tests in 0.037s`, `OK`), `tests.integration.test_assistant_data_profile_api` 10/10 (`Ran 10 tests in 8.928s`, `OK`), `tests.integration.test_assistant_data_profile_journey` 3/3 (`Ran 3 tests in 4.786s`, `OK`).

Automated evidence on the T625 working tree (base `8428c14`):
- `py tools/run_checks.py fast --quiet` -> `gate=fast run=1485 failed=0 errors=0 skipped=3 elapsed=240.201s`, exit 0.
- `py -m unittest tests.taskpane.test_taskpane_js -v` -> `Ran 18 tests in 4.074s`, `OK`, exit 0.
- `py -m tests.live.flow_tester --run-id t625-full` -> `flowtest run=107 pass=99 fail=6 blocked=0 notrun=2 decide=0 elapsed=167.3s`, exit 1. All 5 `FT-J*` cases pass: J1 no Codex call before the grant; J2 one call, `Đã gửi 3 dòng từ 1 sheet.`, label `AI · chưa kiểm chứng`, summary and explanation under the finding; J3 revoke clears the AI content; J4 `CODEX_FAILED` shows `Chưa có giải thích từ AI.` and still reaches Đề bài; J5 reaches Record with plan hashes unchanged. The 6 failures (`FT-A4-tp-sales`, `FT-A5-synthetic`, `FT-A6a-synthetic`, `FT-C4-tp-sales`, `FT-C4-tp-fin`, `FT-G9-synthetic`) and 2 not-runs (`FT-A2-vietlogix-outer`, `FT-E2-vietlogix-inner`, no `PQPC_FLOW_DATASET`) are exactly the pre-006 baseline.
- Focused: `tests.integration.test_assistant_data_profile_journey` 4/4 (`Ran 4 tests in 4.437s`, `OK`); `tests.required_cases.json` 1506 unique IDs, gate runs 1485 fast cases.

`py tools/run_checks.py runtime` and `py -m unittest discover -s tests -v` are **Not run**: phiên Excel của chủ repo đang mở. Live Excel end-to-end for feature 006 is **Blocked** for the same reason; unit, HTTP, task-pane and flow-tester simulation is not live Excel evidence. Exact per-ID matrix: [feature 006 acceptance](../../specs/006-data-quality-profile/acceptance.md). No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0). Feature branch `feature/006-data-quality-profile`; not merged, not pushed. Live Codex (`PQPC_LIVE_CODEX=1`): **Not run** — cần chủ repo bật opt-in; flow tester dùng Codex giả.

## Relationship evidence (feature 005) - automated pass, live Blocked

> Step-2 UI superseded 2026-11-25 by feature 007: the relationship block, answer buttons and weak-candidate toggle are removed; relationship questions live in step 3. `joinUsage` and the `modelView` 1.1 fields below remain in effect.

2026-11-24. `2. Hiểu dữ liệu` now separates key relationships (`reference`: unique target column and positive overlap) from weak candidates (`candidate`: no overlap, non-unique target, or the mirror direction), with a measured evidence line (key uniqueness, overlap %, orphan rows, fan-out, name/type match, sample marker). `understand`, `understandHash`, `snapshotHash` and question ids are unchanged. The derived `modelView` is schema `1.1`: each relationship carries `tier`, `tierReason`, `mirrorOf`, `targetUnique`, `nameMatch`, `typeMatch`; `counts` adds `referenceRelationships`/`candidateRelationships`, and `counts.needsConfirm` counts `role`/`grain` plus relationship questions attached to a `reference` only. The relationship question asks whether the structure is correct and the buttons show `Đúng`/`Sai, không được nối`/`Chưa chắc` while `flow.answers` still stores `Xác nhận`/`Không nối`/`Cần làm rõ`. The problem step no longer repeats relationship questions when a `modelView` exists. Every public branch card carries a derived `joinUsage` warning (`confirmed`/`unconfirmed`/`rejected`/`weak`/`unmeasured`/`unresolved`); it is not stored in `_planning`, `planHash`, `planningHash`, Spec, Record or the Codex request, and adds no blocker, route or error code.

Automated evidence on `0fc1b61` (T507) plus the T508 documentation commit:
- `py tools/run_checks.py fast` -> `gate=fast run=1397 failed=0 errors=0 skipped=3 elapsed=205.346s`, exit 0. T500 baseline was 1,338/0/0/3; the +59 cases are T501–T507 and there is no new failure.
- `py -m unittest tests.taskpane.test_taskpane_js -v` -> `Ran 18 tests in 4.180s`, `OK`, exit 0. The gate calls all 25 task-pane JS test scripts, including the 12 retained scripts and the 004/005 understand, diagram, dialog, journey and flow scripts.
- `py -m tests.live.flow_tester --run-id t508` -> `flowtest run=91 pass=83 fail=6 blocked=0 notrun=2 decide=0 elapsed=137.7s`, exit 1. The 13 new H cases pass. The 6 failures (`FT-A4-tp-sales`, `FT-A5-synthetic`, `FT-A6a-synthetic`, `FT-C4-tp-sales`, `FT-C4-tp-fin`, `FT-G9-synthetic`) and 2 not-runs (`FT-A2-vietlogix-outer`, `FT-E2-vietlogix-inner`, no `PQPC_FLOW_DATASET`) are exactly the pre-005 baseline, not new; the feature does not reach the literal `fail=0` criterion without changing those out-of-scope cases.
- `tests.required_cases.json`: 1,418 unique ids, 0 missing from discovery, 0 ids unknown to discovery, 0 duplicates; registry equals discovery (1,418). T508 added the 100 previously unregistered ids.
- Final T508 documentation-tree rerun: first `gate=fast run=1397 failed=0 errors=1 skipped=3 elapsed=209.377s` (one unrelated transport `ConnectionAbortedError: [WinError 10053]` in `tests.integration.test_preparation_api.PreservationEvidenceApiTests.test_native_evidence_upload_requires_auth_and_retires_with_transport`), immediate retry `gate=fast run=1397 failed=0 errors=0 skipped=3 elapsed=215.528s`, exit 0; after registry reconciliation `gate=fast run=1397 failed=0 errors=0 skipped=3 elapsed=226.252s`, exit 0.

`py tools/run_checks.py runtime` and `py -m unittest discover -s tests -v` are **Not run**: phiên Excel của chủ repo đang mở; người điều phối không cho chạy Excel COM. The pre-existing `PARITY_FIXTURE_TIMEOUT` is not re-measured. Live Excel end-to-end for feature 005 (T509) is **Blocked** for the same reason; unit, HTTP, task-pane and flow-tester simulation is not live Excel evidence. Exact per-ID matrix: [feature 005 acceptance](../../specs/005-relationship-evidence/acceptance.md). No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0). Feature branch `feature/005-relationship-evidence`; not merged, not pushed.

## Understand-data step and wire diagram (feature 004) - automated pass, live Not run

> Step-2 UI superseded 2026-11-25 by feature 007: the overview/relationship list, the `Danh sách | Sơ đồ` diagram and the `Mở rộng` dialog are removed; the `modelView` contract and the one-fallback rule below remain in effect.

Approved 2026-11-22: the assistant source journey is three steps, `1. Nguồn → 2. Hiểu dữ liệu → 3. Đề bài`. After a verified source the pane automatically ingests in `compute` mode and measures structure; `2. Hiểu dữ liệu` shows overview counts, per-table role/rows/key sentence/`grainKind`, relationships (Danh sách | Sơ đồ focus diagram) and warnings, with in-place answers using the existing `flow.answers` state. `AF_UNDERSTAND_LIMIT`/`REQUEST_LIMIT` falls back to `discover` exactly once with a fixed "đo trên mẫu" warning; `Đề bài` is gated on a ready `modelView` (server stage `understood`), so the old measure button only re-measures after invalidation. The `Mở rộng` button opens a 1:3 same-origin dialog (only with `DialogApi 1.2`) that is a pure view (no fetch/token/workbook API) and syncs answers and stale state. `understand`/`understandHash` are byte-identical; the derived `modelView` (closed schema `pbip_assistant/schemas/assistant_model_view.schema.json`) rides along on `understand`/`state` responses only.

Automated evidence: `py tools/run_checks.py fast` passed 1,338 cases (0 failure/error, 3 skips, 204.893 s, exit 0; log `.artifacts/gate_t407b.log`), baseline before feature was 1,293 on `main` 592e1d3. `py -m unittest discover -s tests` and `py tools/run_checks.py runtime` results are recorded in `.artifacts/discovery_t407.log` / `.artifacts/runtime_t407.log`; the pre-existing `tests.runtime.test_typed_local_parity` `PARITY_FIXTURE_TIMEOUT` is not feature 004. Task-pane gate: 18 tests green, including the understand view, three-step journey, wire diagram and dialog scripts. Exact per-ID matrix: [feature 004 acceptance](../../specs/004-understand-data-step/acceptance.md). Feature branch `feature/004-understand-data-step`; not merged, not pushed.

Live Excel end-to-end (dialog capability probe `DialogApi 1.2`, message-size budget, synthetic journey T408) is **Not run**: no Excel Desktop or live harness was used in this environment. Native qualification remains `user_pending`. No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0).

## Codebase consolidation - structure only, no behaviour change

2026-11-21. The product and test structure were consolidated for reuse, debugging and scale. **No version, schema, hash basis, HTTP shape, error code or guard order changed.** Application/npm metadata remains 0.1.0 and the Office manifest 1.1.0.0.

| Change | Detail |
|---|---|
| Shared HTTP framing | `core/http_io.py` owns body reading and loopback Host/Origin checks; both servers keep their own writers, CSP and error envelopes |
| Chain document | `ProblemChainStore._new_chain_document()` replaces two duplicated candidate literals |
| `create_problem` | 233 -> 164 lines behind four named guards `_check_request`, `_create_root_problem`, `_check_active_chain`, `_check_mode_preconditions`; the committed-chain recheck stays inside its lock |
| Source workflow | `profile_sources_only` 128 -> 48 lines; per-source profiling, reading-problem decision and summary counts extracted |
| PBIR catalog | `_catalog_modern_report` 139 -> 20 lines; scan, contract check, object collection and page-reference checks are separate phases, called in the original issue order |
| PBIP fixture | `make_retail_pbip` 119 lines split into four writers so a new variant touches one function |
| Task pane scripts | `taskpane.js` (5,434 lines) split into six ordered classic scripts; `taskpane.html`, the add-in allowlist, the Node loader and the Python cross-check loader are pinned together by `tests/contracts/test_taskpane_asset_order.py` |
| Test suite | Five duplicated module basenames removed, `tests/live` importable, 19 previously unpinned `test_csv_typing` cases pinned, 4 asset-order cases added; `tests/README.md` documents area ownership and the registry rule |
| Gate tooling | `tools/check_timings.py` reports per-test and per-module time; `run_checks.py --quiet` prints one dot per test instead of one line |
| Ownership probe timeout | The PowerShell probe in `tests/unit/test_excel_process_ownership.py` gets 60 s instead of 10 s. It is a harness bound, not a product guard: the assertions are unchanged, and the probe timed out once under unrelated CPU load after passing every earlier run |

Evidence: `py tools/run_checks.py fast --quiet` -> `gate=fast run=1242 failed=0 errors=0 skipped=3 elapsed=166.623s`, exit 0, against a registry of 1,263 pinned case IDs. Timing is machine-dependent: paired runs on this workstation measured 279.7 s before `--quiet` and 166-212 s after, with one 2272 s outlier under unrelated system load; treat the absolute figure as an upper bound, not a promise.

Deliberately not changed: `TypedPlanStore` keeps its lock, staging slot, cache authority and cross-store invalidation in one owner, because `increment_problem_data_version` must evict previews, invalidate approvals and stale staging atomically with the version bump. Extracting that cache would move the lock out of its owner and is not a refactor.

## Source-import tab (feature 003) - automated pass, live Excel Not run

Approved 2026-11-20: the assistant source journey is two steps, `1. Nguồn → 2. Đề bài`. `1. Nguồn` browses an authenticated local folder (breadcrumb, up control, multi-folder selection), reads selected CSV/XLSX only on `Nhập vào workbook`, writes each CSV as a typed sheet (number/date/text with `General`/`yyyy-mm-dd`/`@`), leaves empty CSV cells blank with `General`, probes the workbook date system once (1900/1904) and blocks the import when the probe fails, then reports `Đã nhập N file → M sheet`, the automatic exceptions by column and skipped files with reasons. `2. Đề bài` is enabled only after a verified re-read of the workbook; the business handoff uses that scan, not a cleaning Apply. Cleaning previews, per-column format questions, the workbook date-system selector and the cleaning wizard are removed from the assistant tab; `sources/preparation/cleaning.py`, the journal/evidence modules and the native `applyCleanup` adapter remain unmounted compatibility code.

Automated evidence: `py tools/run_checks.py fast` passed 1,288 cases (0 failure/error, 3 skips, 215.501 s, exit 0). `py -m unittest discover -s tests` ran 1,304 cases with 1 failure and 7 skips; `py tools/run_checks.py runtime` ran 13 with 2 failures - all three failures are the pre-existing `tests.runtime.test_typed_local_parity` `PARITY_FIXTURE_TIMEOUT` (no usable Excel COM fixture), not feature 003. Task-pane: 15 tests green, including the new source-browser and two-step journey scripts. Exact per-ID matrix: [feature 003 acceptance](../../specs/003-source-import-redesign/acceptance.md).

Live Excel end-to-end import/read-back is **Not run**: no Excel Desktop or live harness was used in this environment. Native qualification remains `user_pending`. No application, npm, HTTP or Office manifest version changed (application/npm/HTTP 1.2.0, manifest 1.2.0.0).

## Preparation phase 1 - no-backup flow, manual acceptance pending

Approved change 2026-11-16: backup is removed from the complete preparation journey (import and cleaning). Active composition advertises `preparationBackups: false`, allocates neither recovery journal nor package-evidence store, and rejects legacy backup/restore HTTP actions. It does not export the target workbook package, upload before/after recovery images, persist preparation recovery XML or show preparation Undo/Redo. Typed, Problem Chain, PBIP and Advanced boundaries remain unchanged.

The direct protocol binds exact approval to a transient semantic before-read and native sheet IDs, consumes one write permit, then validates the observed result. Full before/expected/after images are not retained as restoration history. Original CSV/XLSX source checks and native whole-XLSX insertion remain. Verified session imports can be cleaned in place; existing personal sheets receive separate result copies. Personal copies with Tables, scoped names or formulas requiring unsupported native retargeting are blocked before writing. Semantic bounds remain 400,000 cells and 8 MiB per capture; removing backup does not remove scan limits or constitute a full style/structure comparison of the destination.

After verified import the panel immediately opens Cleaning while it scans workbook sheets with progress. Applying cleaning still requires answers and exact preview approval. Uncertain native writes block replay. Lost begin/permit/completion responses expose explicit New session: a fresh native read retires the old attempt and its authority, and delayed old requests cannot affect the fresh claim. It does not inherit imported-sheet ownership, approvals or answers. No automatic rollback or Excel Ctrl+Z guarantee is offered.

Focused automated evidence: `py -m unittest tests.taskpane.test_taskpane_js tests.integration.test_preparation_direct tests.integration.test_preparation_sessions tests.integration.test_preparation_mutation tests.integration.test_preparation_api tests.contracts.test_preparation_contracts -q` passed 66 cases in 13.374s before the final lost-begin-response regression. That regression was observed failing with a raw TypeError before the fix and passing afterward. Exact-current full gate is recorded in `specs/002-data-preparation/acceptance.md`; log `.artifacts/preparation-no-backup-fast.log`.

Exact-current full gate passed: `py tools/run_checks.py fast`, 1,219 run, 0 failures/errors, 3 skips, 174.562s, exit 0. The preceding route-fixture mismatch was corrected before this complete rerun. Evidence uses HEAD `bf26fda` plus dirty code fingerprint `sha256:3b50c71cf18e729206260095e4ecf6c4c726c8fddc651d55a354173e1edace5e`. Deployed coordinator PID 19968 returns backups false, writes true and user-pending native qualification; all five changed served JS files equal source. Repository/catalog manifests match SHA256 `6b2b9437b5f257d2438e73e9233f52db78f9264864eaeec3427491b097358174`. Close/reopen the pane after the restart.

The user's earlier attempt created eight CSV sheets before old backup verification stopped. These sheets are existing workbook data after a fresh no-backup session; choose Use workbook data to scan them without importing duplicates. No new sample workbook or import/cleanup against that user workbook was performed for this change. The user owns final hands-on acceptance and requested no additional native test fixtures. Native full-journey acceptance remains Not run, `preparationNativeQualification: user_pending`; no release version is changed.

## Assistant v2

The main assistant now connects source ingestion, measured understanding, Codex-authored A/B Typed plans, local Decimal execution, independent reconciliation, exact-revision freeze/approval, one-shot values-only handoff/read-back and Decision Record metadata persistence. Its eight-card UI replaces formula advice. Six Typed join kinds remain supported. No application, npm, HTTP or manifest version was changed for this work.

| Evidence | Result and limit |
|---|---|
| Wave E exact common retry | `gate=fast run=1041 failed=0 errors=0 skipped=3 elapsed=153.056s`. The first run had two transport errors under slowdown; both exact cases passed a focused rerun before the complete retry. |
| Wave F common gate | `gate=fast run=1060 failed=0 errors=0 skipped=3 elapsed=178.196s`. |
| Wave G exact-current common gate | `gate=fast run=1057 failed=0 errors=0 skipped=3 elapsed=268.885s`. All 12 retained task-pane JS scripts ran. Required registry equals discovery: 1077 IDs (+230, -3 mapped legacy IDs), no missing, unregistered or duplicate IDs; fast 1057, runtime 17, Codex 3. The preceding in-progress final run was stopped for the reviewed UI copy/freshness-warning correction, not counted as a completed result. |
| Exact-current real Codex | `PQPC_LIVE_CODEX=1 py tools/run_checks.py codex`: `gate=codex run=3 failed=0 errors=0 skipped=0 elapsed=50.317s`. Synthetic Assistant v2 planning passed in 28.458 s, two validated actual plans; independent expected A=12/B=15, each 1×1. Problem Chain left merge (5 steps) and structured planning (3 steps) also passed. |
| Exact-current isolated backend smoke | Windows PowerShell 5.1, `tools/assistant_flow_smoke.ps1 -StopAfter record`, owned injected plan-only synthetic coordinator: FIN 127 assertions/5.227 s, Sales 75/4.451 s, repeated FIN 127/4.222 s; all passed. Ten snapshot/understanding/planning/plan/preview/Spec/Record/node hashes matched across FIN repeats. Empty root exited 1; each planner sample had 20 rows. Synthetic input package stayed byte-identical. Receipt is simulated; no Excel was opened or written. |
| Typed-local versus M runtime parity | Blocked: `py -m unittest tests.runtime.test_typed_local_parity_runtime -v` failed after 60.319 s with `PARITY_FIXTURE_TIMEOUT` at `Workbooks.Add(-4167)`. Owned Excel processes were cleaned; no workbook, output dimensions or fingerprints were obtained. Six-join live parity was not run. |
| Assistant v2 Office.js end-to-end | Not run: no usable Excel workbook/runtime fixture could be created. Unit, HTTP, fake Office.js and synthetic-receipt smoke do not establish a live write journey. Product metadata remains `parityChecked: none`. |

The fast skips are unavailable symlink privilege, an absent optional private CSV and the retained unit parity scaffold. The implemented runtime parity test is separately blocked, not silently skipped. Full smoke uses 13 POSTs for 11 logical routes (including compute re-ingest and the `/apply` receipt); its receipt is synthetic and its source package stays unchanged.

Custom XML contains only metadata. Its node hash is separate from the full Decision Record hash; reopening that node cannot verify the full record or current sources. Decimal values are written as Text to preserve precision, and the add-in never calls Save. Retained consumed-write outcomes identify the workbook bound to the Spec, including after a workbook switch; refreshing cannot mask the warning with a progress message. General input, privacy and lifecycle limits are described in [the UI contract](TASKPANE_UI.md) and [the add-in runbook](../../tools/excel_addin/README.md).

Assistant evidence above was collected on `efe9afef4d57d3ac81a0c264620a23bb3b8cc303` plus the current uncommitted workspace, using synthetic fixtures only. Automated and live Codex qualification passed; release qualification remains incomplete because live Office.js writing/persistence/reopen and runtime M parity are not verified. No user workbook was used as a fixture, and no version or dependency was changed for this work.

## Code and architecture

Canonical modules are grouped by source processing, Power BI, Excel, Typed Power Query, history and diagnostics. HTTP endpoint adapters, a closed operation registry, injected runner protocols, shared subprocess transport and compatibility facades are implemented. See [architecture](ARCHITECTURE.md) for ownership and remaining boundaries.

Source fingerprints now resolve referenced styles by content so importing a result sheet does not invalidate unchanged source data. Changes to referenced source cell/row/column formatting still invalidate the fingerprint. Canonical persisted history/schema/hash fields are unchanged.

This is a maintainable modular foundation, not a claim that every function or end-to-end path is fully optimized. The Codex draft and continuation planners were extracted from the two stores into `adapters/codex/typed.py` (208 lines) and `adapters/codex/problem_chain.py` (209 lines); the stores shrank from 1273 to 1099 lines and from 878 to 703 lines while re-exporting the moved names. The step-diagnostic use cases then moved into `powerquery/typed/diagnostics_service.py` (163 lines), which sequences them against store authority; the store keeps the lock, the single staging slot, the cache and every promotion guard, so it only fell from 1099 to 1055 lines and the combined total grew by about 120 lines. That trade is deliberate: the sequencing is readable in one place while the atomic guards did not move. Large Typed/history stores and task-pane orchestration still remain candidates for smaller internal services. Compiler lookup uses maps; runtime Excel/Codex latency has no demonstrated overall improvement.

## Verification

| Check | Current result |
|---|---|
| `py tools/run_checks.py fast` on `efe9afe` plus the fixture move, import smoke, Codex adapter split and diagnostic extraction | 386 run, 384 pass, 0 failure/error, 2 skip; 50.504 s |
| Step-diagnostic guard characterization (`tests/integration/test_typed_step_diagnostic_guards.py`) | 7 cases written against the pre-extraction code, still passing after it; 17 guard codes/messages before and after with none lost |
| `py tools/run_checks.py runtime`, isolated Excel COM | 16 run, 16 pass, 0 skip; 427.694 s |
| Import smoke over `pbip_assistant`, `tests/support` and `examples` (`tests/unit/test_import_smoke.py`) | 93 modules, 0 failures; 0.250 s. Verified to fail and name the offending module when a stale import is reintroduced |
| Focused checks on the seven modules whose fixture imports moved | 50 pass, 0 failure/skip; 5.278 s |
| Fingerprint/cache/Typed/diagnostics/history focused checks | 64 pass, 0 failure/skip; 4.446 s |
| Real Office.js root and child commit/Preview/Confirm before the fingerprint fix | Completed on a synthetic workbook; root 4 rows x 10 columns, child 2 rows x 10 columns; source preserved |
| Real cache-hit/recovery journey after the fingerprint fix | Blocked, no evidence: the isolated gate add-in loads and the gate server receives its asset request, but that Excel instance exposes no ribbon control to UI Automation, so the task-pane driver never starts |
| Advanced M | Switched off and hidden since 2026-12-10 at the user's request; its code remains present and unverified |
| Exact-current Assistant regression/live Codex/release qualification | Fast and live Codex passed as recorded above; live Office.js and runtime M parity remain unverified, so release qualification is incomplete. |

The earlier foundation run had two skips: unavailable symlink privilege and an absent optional private CSV. The current Assistant fast run also retains the separate unit parity scaffold, for three skips. Simulation/unit checks are not a completed live UI journey.

## Version and scope

Application/npm metadata remains 0.1.0 and Office manifest 1.1.0.0. The target application release is 1.2.0 with manifest 1.2.0.0; it has not been issued. Version changes wait for the required exact-current gates. API/schema/spec versions are independent.

Annotation editing, semantic/runtime diff and persisted runtime summaries are outside the product scope. Reserved persisted metadata fields accept only null, preserving workbook history compatibility. MCP/pilot backlog and unsupported PBIP patching are not completed capabilities.

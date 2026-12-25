# Acceptance ledger — feature 013 (Thẻ khoá, quy tắc, bài toán, file sạch)

Phạm vi chặng này (`013F`): **F0 (đóng T123/T124), T125–T131** (Giai đoạn F · giao diện bước 1–8, cỡ lớn, tài liệu). Các chặng trước (`013C` T110–T116, `013D` T117–T119, `013E` T120–T124) đã ACCEPT — 013E dừng tại T123 và được ACCEPT kèm điều kiện đo lại theo từng lượt (VERDICT-013E-r1).

Môi trường: Windows, `py`, chỉ thư viện chuẩn, không gọi mạng.

## Mốc trước khi làm

- HEAD `ee9bc63` (cuối 013E, VERDICT ACCEPT).
- `git diff --cached --name-status | wc -l` → **398** (toàn `D`); `git status --short`: **24** dòng ` M` (sửa chưa commit của chủ dự án), **16** dòng `??`.
- Baseline chặng này: `py -B tools/flow_check.py --through 8` → `pass=963 fail=0 not_run=3` (mã thoát 2; NOT RUN chỉ `K4.excel.*`). Output lưu tại `.artifacts/handover/wip-013F/baseline-through8.txt`.

## Bảng bằng chứng

| Task | Lệnh | Commit | PASS/FAIL/NOT RUN | Thời gian | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| T101 | - | `T101: create the 013 acceptance evidence table` | - | - | Sổ bằng chứng mở đầu; baseline 541/0/3. |
| T102 | `py -B tools/make_f013.py --out <tmp>` (×2) | `T102: generate the deterministic F013-X fixture` | PASS | ~1s mỗi lần | Hai lần chạy giống hệt từng byte; từ chối ghi đè; đọc lại độc lập 47/47 PASS. |
| T103 | `py -B tools/flow_check.py --through 4` / `--through 5` | `T103: extend the check harness to levels 5-8` | PASS | ~166s mỗi lệnh | `--through 4` 541/0/3 như mốc; `--through 5` đúng một FAIL `K5.cards/start actual=404` + `NOT RUN K5.behavior`. |
| T104 | `py -B tools/flow_check.py --through 4` / `--through 5` + probe 18 đường | `T104: register the step 5-8 routes as stubs` | PASS | ~170s mỗi lệnh | `--through 4` 541/0/3 như mốc; `--through 5` đúng một FAIL `K5.cards/start actual=501`; 18 đường → 501, không token → 403; bootstrap không `largeDataV1`. |
| T105 | `py -B tools/flow_check.py --through 5` | `T105: check notices and key cards through HTTP` | FAIL như thiết kế | ~193s | K5 viết trước code: 13 FAIL toàn K5.*; K1–K4 không đổi; `--through 4` không chạy lại (K5 chỉ kích ở level 5). |
| T106 | `py -B tools/flow_check.py --through 5` | `T106: report numeric, unmatched-key and spelling notices` | PASS | ~204s | `notices` đúng cả hai bộ (K5.notices12/13 + 5 kiểm điểm PASS); lượt A trước 23.308s → sau 23.240s; `dataProfile`/`dataModel`/`duplicateKeys`/`samplePlan` không đổi (K2.a 355 dòng + K2.d PASS). |
| T107 | `py -B tools/flow_check.py --through 5` | `T107: measure missing-key evidence and build card text` | PASS | ~217s | `cards.py`: lượt B chỉ đọc bảng có khoá ngoại, dedup giống hệt lượt A (key_hash→row_hash đầu trên sqlite tạm), Decimal sums, hàm thuần LD-D27/D28; `tableRows` = rowCount − identicalRows kiểm bằng RuntimeError khi lệch. |
| T108 | `py -B tools/flow_check.py --through 5` | `T108: serve key cards and their decisions over HTTP` | PASS | ~217s | `pass=737 fail=0 not_run=3`; `cards/start` dùng `kind="evidence"` (không xoá việc `scan`), `LD_DUPLICATE_PENDING`, `cards/result` trộn quyết định, `cards/decide` đè quyết định; `scan/status`/`scan/cancel` nhận việc evidence nguyên trạng; chữ ký quyết định phát hiện thẻ cũ; `close_clean_state` dọn theo phiên; accessor `large_scan_state` trong `large.py`. |
| T109 | `py -B tools/flow_check.py --through 5` + `--through 4` | `T109: record passing K1-K5 verification` | PASS | ~217s + ~175s | `--through 5` = `pass=737 fail=0 not_run=3` (mã thoát 2, NOT RUN chỉ `K4.excel.*`); `--through 4` = `pass=541 fail=0 not_run=3` (không đổi). |
| T110 | `py -B tools/flow_check.py --through 6` | `T110: check rules, library and grouping through HTTP` | FAIL như thiết kế | ~288s | K6 viết trước code: **40 FAIL toàn `K6.*`**; K1–K5 không đổi (737→760 vì 23 khẳng định K6 vô hại đã PASS). |
| T111 | `py -B tools/flow_check.py --through 6` | `T111: add the closed rule catalogue and keep pass-A value counts` | PASS (K6 còn FAIL do T114/T115 chưa viết) | ~295s | `rules.py`: danh mục đóng 3 loại, `validate_params`, `propose_date`/`propose_replace_map`, hàm `apply_*` thuần, `preview`, `rules_hash`, `check_lookup_unique`; Q1: `_valueCounts` trong `scan()` giữ `{tableId:{col:{value:rows}}}` cho cột ≤50.000 giá trị khác nhau; `scan/result` bỏ khoá khỏi HTTP (K2/K5 không đổi); accessor `large_value_counts` + dọn trong `close_session_state`. |
| T112 | `py -B tools/flow_check.py --through 6` | `T112: keep the rule library and the need ledger on disk` | PASS (chung) | ~295s | `library.py`: `rules-library.json` + `needs-ledger.json`, ghi qua file `.tmp` rồi `os.replace`; file hỏng đọc như rỗng; entry quy tắc chỉ `{kind,column,params}` (column đã `spelling_key`); approve lại cùng `(kind,column)` đè entry; ledger chỉ `{time,table,column,code,rows}`; `matching_replace_rules` lọc khoá còn trong cột. |
| T113 | `py -B tools/flow_check.py --through 6` | `T113: serve rule proposal, editing and approval over HTTP` | PASS (chung) | ~295s | `rules/*` trong `large_clean.py`: `LD_CARDS_PENDING` khi lượt B chưa `done` hoặc còn thẻ chưa quyết; `propose` hai dạng thân; `unsupported` ghi sổ nhu cầu; `approve` → `LD_RULE_INCOMPLETE` + ghi thư viện; `list` lần đầu sinh quy tắc `origin:"library"`; `cards/start` lặp lại hoặc đổi quyết định dòng lặp bỏ rules+lookups của scan đó. |
| T114 | `py -B tools/flow_check.py --through 6` | `T114: add one- and two-column lookup rules` | PASS (chung) | ~295s | `check_lookup_unique` đọc bảng `from` một lượt theo luồng (khoá nối bằng `normalise_key` + `hash64`, ≤100.000 dòng → `LD_LOOKUP_TOO_LARGE`, trùng → `LD_LOOKUP_NOT_UNIQUE`); `rules/lookup` kiểm stamp trước khi đọc, `from`/`keys`/`columns` phải thuộc bảng của cùng lần quét; `needs_of` coi `from` hoặc `lookup` nhúng đều đủ. |
| T115 | `py -B tools/flow_check.py --through 6` | `T115: propose value grouping through a disclosed AI package` | PASS (chung) | ~295s | `grouping.py`: gói chỉ `{column,distinct,values[]}` (rows giảm dần rồi tên), ngưỡng 200, `check_response` bỏ giá trị lạ + đánh `unassigned` + kiểm tên nhóm; adapter `codex/large_grouping.py` + schema đóng theo mẫu `problem_scope` (chưa chạy Codex thật — Not run); `grouping/*` trong `large_clean.py`, `propose` bắt `acknowledged:true`, `approve` → quy tắc `lookup_column` `origin:"lookup"` ở `approved` + ghi thư viện; lazy runner qua `app.large_grouping_runner`. |
| T116 | `py -B tools/flow_check.py --through 6` | `T116: record passing K1-K6 verification` | PASS | ~296s | `through=6 pass=833 fail=0 not_run=3` (mã thoát 2; NOT RUN chỉ `K4.excel.*`); `--through 5` đối chứng `737/0/3` không đổi. |
| T117 | `py -B tools/flow_check.py --through 7` | `T117: check problem scoping through HTTP` | FAIL như thiết kế | ~368s | K7 viết trước code: **16 FAIL toàn `K7.*`** (501/`NOT_IMPLEMENTED`); K1–K6 không đổi (833→853 vì 20 khẳng định K7 vô hại/điều kiện đã PASS). |
| T118 | `py -B tools/flow_check.py --through 7` | `T118: scope the stated problems against the measured structure` | PASS | ~366s | `problems` trong `large_clean.py`: thân đúng `{scanId,problems}` 1–10 câu 1–500 ký tự sau strip; `LD_CARDS_PENDING`/`LD_RULES_PENDING` trước khi gọi AI; gói = `scope_payload(prompt, bản sao dataModel + cột do quy tắc tạo)`; lọc = `build_problem_scope(...,{})`; `dropped` = cặp AI nêu mà bị lọc (tính ở endpoint); `joins` = `confirmed_joins(scope)["joins"]`; `usedColumns` theo thứ tự cột trong file; lưu `_large_problems`, bỏ khi quyết định dòng lặp đổi, `cards/start` chạy lại hay quy tắc thêm/sửa/bỏ/đổi thứ tự/duyệt lại. |
| T119 | `py -B tools/flow_check.py --through 7` | `T119: record passing K1-K7 verification` | PASS | ~366s | `through=7 pass=887 fail=0 not_run=3` (mã thoát 2; NOT RUN chỉ `K4.excel.*`); `--through 6` đối chứng `833/0/3` không đổi. |
| T120 | `py -B tools/flow_check.py --through 8` | `T120: check the clean pass and its output files` | FAIL như thiết kế → PASS | ~440s | K8 viết trước code: baseline stub `fail=1` (`K8.clean/start` 501) + `NOT RUN K8.behavior` (`baseline-through8.txt`); lượt tích hợp đầu `pass=910 fail=1` — FAIL duy nhất `harness.completed` KeyError do lỗi harness `name[:-4]` trên `san_pham.xlsx` (đã sửa bằng `Path.stem`, cùng commit); mọi khẳng định K8 tới `dest` đã PASS. |
| T121 | `py -B tools/flow_check.py --through 8` | `T121: apply decisions and rules in a streaming clean pass` | PASS | ~492s | `clean.py`: vòng lặp luồng theo `tableName`; dedup bằng `_FirstKeyRows` của `cards.py` (sqlite tạm `f013-cards-`), lệch `identicalRows` → lỗi; bảng tra `lookup` nạp một lần ≤100.000 dòng (`_load_lookup`, strip header như `check_lookup_unique`); không giữ dòng nào trong bộ nhớ ngoài bảng tra; `unhandledShapes` ≤5 dạng, tối đa 1.000 dạng theo dõi; `controlTotals` `Decimal` trên cột số của file ra; checkpoint+`check_cancelled` mỗi `CHECKPOINT_ROWS`, `stamp` trước/sau bảng → `LD_SOURCE_CHANGED`; `check` chạy cùng vòng lặp với `destination=None`; `write` → `.ldc-tmp-<cleanId>` rồi `os.replace` + file dấu cuối; `apply_date` trả cờ `empty` (E3) — K6 nguyên. |
| T122 | `py -B tools/flow_check.py --through 8` | `T122: serve destination choice and the clean pass over HTTP` + `T122: keep clean results per job so stale checks survive eviction` | PASS | ~492s | `clean/pick-destination`→`{cancelled,name}` qua `app.folder_picker()`; `remember_clean_destination` công khai chạy cùng phép kiểm (`check_destination`: reparse, trùng/con/chứa nguồn, trống hoặc file dấu); `clean/start` theo thứ tự thân→`LD_CARDS_PENDING`→`LD_RULES_PENDING`→`LD_DEST_*` (`shutil.disk_usage` ≥1,2×), từ chối `INVALID_REQUEST` khi hai `tableName` trùng `casefold`; việc nền `kind="dryrun"`; `clean/result` so `_clean_signature` (`rulesHash`+`problemIds`) → `LD_CLEAN_STALE`; `_large_cleans` khóa `jobId` (commit hai: vá `LD_JOB_UNKNOWN` nuốt stale vì khóa `scanId` bị ghi đè); `close_clean_state` dọn đích + liên kết. Không sửa `server.py`; không công bố `largeDataV1`. |
| T123 | `py -B - < .artifacts/handover/wip-013E/measure_t123.py` | `T123: measure pass B and pass C on the large fixture` | ~~DỪNG — điều kiện 4~~ → **GIẢI QUYẾT** | ~1143s | Phép đo trong cùng tiến trình ghi đỉnh tích lũy 289.243.136 B (~276 MB). Người kiểm đo lại **từng lượt trong tiến trình riêng** ngày 16/12 (VERDICT-013E-r1): **A=130 MB / 502 s, B=44 MB / 283 s, C=45 MB / 316 s** — cả ba dưới ngưỡng ~200 MB → điều kiện dừng 4 không còn (mục "T123 resolution"). |
| T124 | `py -B tools/flow_check.py --through 8` | `T124: record passing K1-K8 verification` | PASS | ~519s | `through=8 pass=963 fail=0 not_run=3` (mã thoát 2; NOT RUN chỉ `K4.excel.*`). Output đầy đủ: `.artifacts/handover/wip-013F/baseline-through8.txt`. |
| T125 | `node --check` hai file | `T125: add the large-data task-pane flow for steps 1-8` | code-only | - | `large_flow.js` mới (máy trạng thái bước 1–8, DOM qua `textContent`, poll `scan/status` 1s + huỷ + `LD_SCAN_BUSY` retry 0,5s/10s theo G2, đồng hồ `sample/prepare` theo G1, `reasonText`/`options[].text` nguyên văn theo G4, bảng kết quả + `+1 dòng Không rõ` theo G3); `preparation_bridge.js` thêm đúng một hàm `importTransfer` (cùng `transaction`+`performImport` như `importSelection`). `node --check` sạch. |
| T126 | `py -B tools/flow_check.py --through 1` | `T126: check the capability flag and the static script` + `T126: wire the large-data entry point and publish largeDataV1` | FAIL trước → PASS sau | ~2,4s | FAIL trước: `T126.capability.largeDataV1` False + `T126.asset.large_flow_js` (404,False). Sau wire: PASS cả hai. `server.py` thêm file tĩnh + cờ; `taskpane_core.js` đọc cờ vào `state.largeDataV1`; `taskpane.html` script (trước `taskpane.js`) + nút vào trong `#assistant-source-choice` + `#ld-panel`; `taskpane.js` mount `ReqwiseLargeFlow` khi có cờ + bridge (điểm vào đặt ở bước Nguồn trong `taskpane.js` — file này nắm `bridge` cục bộ; `assistant_entry.js` ngoài danh sách nên không chọn); `taskpane.css` chỉ lớp `ld-` mới. Tách commit bốn phép kiểm ở mục riêng. |
| T127 | `node --check` + smoke + sim | `T127: mark sample sheets and refuse them as assistant sources` + `T127: skip marked sample sheets in the workbook scan` (FIX r1, K1) | PASS (mức code) | - | `preparation_runtime.js`: `readSelection` nạp custom prop `LocalDataCopilotSample` của sheet đang hoạt và ném lỗi `AF_SAMPLE_SOURCE` ("Sheet này là mẫu … Con số phải tính trên file gốc.", kèm `sampleMarker`); `readWorkbookSources` **bỏ hẳn** sheet có dấu khỏi `sources` — chỉ `warn("AF_SAMPLE_SOURCE", …)` (r2: sửa theo K1 — stub `{headers:[],sampleMarker}` trước đây làm `source-set` schema reject toàn bộ); hàm mới `applySampleMarkers({Excel}, entries)` đặt `customProperties.add` + chèn dòng nhãn phía trên bảng (ghi nhãn đúng `rowIndex` của hàng tiêu đề cũ sau `insert`). Không Save, không ghi sheet khác. Smoke: `node --check` OK; import-smoke toàn `pbip_assistant` OK; `py -B -m pbip_assistant --help` + `webapp --help` OK; `git diff --check` sạch; 398 `D` nguyên. Sim `wip-013F/sim_k1_sample_source.js` (mô phỏng): FAIL-first 3/9 → sau sửa **9/9**. |
| T128 | `node --check` + kịch bản `node` | `T128: record static checks and the simulated task-pane journey` | PASS (mô phỏng) | - | `node --check` sạch mọi file JS đã tạo/sửa (`large_flow.js`, `preparation_bridge.js`, `preparation_runtime.js`, `taskpane.js`, `taskpane_core.js`). Kịch bản `.artifacts/handover/wip-013F/sim_large_flow.js` (DOM giả, HTTP giả đúng hình hợp đồng, Office.js giả — **MÔ PHỎNG**, không phải Excel thật): **42/42 khẳng định PASS** — đi hết bước 1–8: câu hỏi định dạng (select `ready:false` → màn step 2), huỷ quét rồi quét lại, `LD_SCAN_BUSY` sau huỷ tự thử lại (3 lệnh `scan/start` ghi nhận), khoá nút khi chưa quyết dòng lặp (`LD_DUPLICATE_PENDING` semantics), thẻ quyết định trước khi mở bước 6, quy tắc ngày hỏi `order`/`target` trước khi duyệt, gộp nhóm có màn `disclosure` trước `propose`, bài toán, `clean/start` mode `check` rồi `write`, bảng `+1 dòng Không rõ`. Thứ tự lệnh ghi nhận đúng luồng; thân lệnh chỉ mang khoá hợp đồng; `console.*` không mang giá trị ô/token (1 lời gọi ghi nhận là dòng in của chính kịch bản). Sửa thật trong `large_flow.js` trong khi mô phỏng: `select` trả `ready:false` → `S.step=2` (màn câu hỏi nằm ở bước 2). |
| T129 | `py -B tools/flow_check.py --through 8 --scale large` | `T129: print pass C measures and the harness-memory note` + `T129: run and record K1-K8 on the large fixture` + `T129: derive pass-C expected counts from the oracle so K8 scales` (FIX r1) | **PASS** | 10335,9s | Sửa bộ kiểm `0076392`: `MEASURE passC.*`, `MEASURE clean.totalBytes`, NOTE G6. Lượt r2 `pass=913 fail=4 not_run=3 elapsed=10785.652s` (`wip-013F/scale-large-r2.txt`) — bốn FAIL đều là hằng oracle cỡ nhỏ không scale (`K8.check.rowsOut/date.changed/vung.changed`, `write.na_rows`); các `actual` khớp đúng phép đo sản phẩm 013E → sản phẩm đúng, oracle sai. Sửa `18962b8`: `_oracle_clean` trả thêm `rule_stats` (đếm `changed`/`unhandled` trong cùng vòng lặp oracle — ngữ nghĩa y hệt `clean.py` `_RuleStats`), bốn hằng số → giá trị oracle; **không nới khẳng định**. Lượt r3 sạch: **`through=8 pass=917 fail=0 not_run=3 elapsed=10335.909s`** (`wip-013F/scale-large-r3.txt`; NOT RUN chỉ `K4.excel.*`). Đo bộ kiểm: `passA 508s · prepare 173s · import 2,2s · passB.f012 345s · passC 334s · clean.totalBytes 90.909.628 · scan/status avg 0,108s / max 0,300s` — `K6.scan.status_lt_1s` PASS. Kiểm chứng cỡ nhỏ sau sửa: `pass=965 fail=0` (stats oracle = đúng hằng cũ). F013-X giữ cỡ nhỏ. |
| T130 | docs + rerun | `T130: document the large-data flow, its boundaries and its checks` | PASS docs; rerun bị tranh chấp | ~4min×2 | Năm file docs: `CURRENT_STATUS.md` (mục mới: K1–K8, mốc cỡ lớn, bảng đo từng lượt, Not run/Blocked — ghi rõ 012+013 **chưa có bằng chứng Excel thật**); `ARCHITECTURE.md` (mục `sources/stream` từng module, `jobs.py` 3 loại việc, hai endpoints, thư mục thư viện, `sample/import`); `ASSISTANT_FLOW_SPEC.md` (mục 19: điểm vào + bước 1–8); `AGENTS.md` (đoạn ranh giới LD-D22 mục 8 spec 013 + `specs/012-013` vào nguồn sự thật); `README.md` (lệnh kiểm + specs tới 013). Rerun `--through 8` hai lần song song với lượt lớn: cả hai `harness.completed` **TimeoutError** tại `sample/prepare` (client timeout 10s của cỡ nhỏ khi máy bị lượt lớn chiếm; r2 thêm `temporary.cleanup` OSError) — **không phải hồi quy K**: mọi khẳng định K đã chạy đều PASS (468/467), gồm `T126.capability.largeDataV1` + `T126.asset.large_flow_js`. Quyết định không chạy lại trong lúc lượt lớn sống để tránh làm hỏng `K6.scan.status_lt_1s` của nó — **cần chạy lại `--through 8` sạch sau khi lượt lớn kết thúc**. Tách commit bốn phép kiểm ở mục riêng. FIX r1 (K2): commit `cb9926b` sửa docs đúng code — giới hạn LD-D22 (512 MiB/file, 1 GiB/bộ, 5M dòng/bảng, 512 cột; tick file trong thư mục, không glob), `RULE_KINDS` ba loại (gộp nhóm → `lookup_column`), endpoints `large.py` 1–4 / `large_clean.py` 5–8, job kinds `scan`/`evidence`/`dryrun`, thư viện `%LOCALAPPDATA%\LocalDataCopilot\large-library`, đích theo phiên, bảng module thêm `notices.py`/`library.py`, `CURRENT_STATUS` `pass=965`, §19 bước 1 hỏi delimiter/sheet/tên bảng + bước 6 thêm `rules/lookup|reorder`. Tách commit parity ±lines khớp `owner.patch` cả bốn file M. |
| T131 | - | - | **Blocked** | - | Cần Excel Desktop thật: chủ dự án sideload `tools/excel_addin/manifest.xml` vào `C:\AddinManifests` và khởi động lại coordinator, rồi tự chạy task pane. Việc chờ chủ dự án làm tay: năm dòng của quickstart 012 mục 4 (chọn nguồn lớn → trả lời câu hỏi định dạng → quét → quyết dòng lặp → ghi mẫu vào workbook), rồi bước 5–8 trong task pane trên dữ liệu tổng hợp: thẻ quyết định, quy tắc, **một** lần gộp nhóm bằng AI thật, **một** lần bài toán bằng AI thật, chạy kiểm, ghi file sạch vào một thư mục trống. Mô phỏng DOM/HTTP của T128 **không** phải bằng chứng Excel thật. Không có code để commit. |

(T132–T140 để dành; không tạo dòng.)

## Bằng chứng chi tiết

### T101 — sổ bằng chứng

Baseline `py -B tools/flow_check.py --through 4` (output đầy đủ: `.artifacts/handover/wip-013A/baseline.txt`):

```text
through=4 pass=541 fail=0 not_run=3
```

Mã thoát 2 (NOT RUN không có FAIL — mã mong đợi của chặng này).

### T102 — `tools/make_f013.py` (bộ fixture `F013-X`)

Lệnh: `py -B tools/make_f013.py --out <tmp1>` và `--out <tmp2>` (hai thư mục tạm mới), seed mặc định 13. Output (hai lần giống nhau):

```text
PASS ma_dong_unique
PASS missing_ma_kho_rows
PASS missing_ma_kho_share
PASS unmatched_ma_kho_rows
PASS negative_rows
PASS zero_so_luong_rows
PASS zero_thanh_tien_rows
PASS non_date_ngay_giao
PASS ngay_giao_both_orders
PASS unmatched_sku_thang_rows
PASS gia_von_pairs_unique
PASS gia_von_no_unique_column
PASS gia_von_trung_one_duplicate
PASS khu_vuc_variants
PASS don_phu.csv sha256=a649ddf65db198d3bac62f3844e6bb75813c85050d1a25e15840519f1cb0baaf
PASS kho.csv sha256=b7e9f62bca16ab77890cf080c1c00d42c1d1fbbb7bc4705d575ee142620cd95f
PASS gia_von.csv sha256=ad7347b157b3b6df934e696622b2ea6e80183f28efbdc4ed3540f05e08647e66
PASS gia_von_trung.csv sha256=0cbeb8c55738c9c3917ff077d6dd07f9cfcf336c934a48e8023f16962533ed95
fixture=f013-x seed=13 pass=18 fail=0
```

- `cmp` từng file giữa hai lần chạy: `don_phu.csv`, `kho.csv`, `gia_von.csv`, `gia_von_trung.csv`, `expected.json` đều **identical**.
- Chạy lại vào cùng thư mục: `FAIL fixture generation (FileExistsError)`, mã thoát 1 — từ chối ghi đè như `make_f012.py`.
- Kịch bản `py -B -` đọc lại bằng `csv` và tính lại độc lập mọi con số của `expected.json`: **47/47 PASS** (gồm hash + số byte + BOM + LF-only từng file).

Cấu trúc `expected.json`: `tables.don_phu.{header, rows, totals, missingKey, unmatchedKeys, negativeRows, zeroRows, nonDateCells, unmatchedPairs}`, `tables.kho.{header, rows, khuVuc}`, `tables.gia_von.{header, rows, totals}`, `tables.gia_von_trung.{header, rows, totals, duplicatePairs}`, `files.<tên>.{sha256, bytes, reading}`, `assertions` (14 khoá, toàn `true`).

Lựa chọn tự quyết (hợp đồng không nói rõ):

- Seed mặc định `13` (kế `DEFAULT_SEED = 12` của `make_f012.py`).
- `Ngay_giao` viết `NN/NN/YYYY` dùng dấu `/` (theo ký hiệu `NN/NN/YYYY` của hợp đồng); các dải dòng đặc biệt xếp liền ở đầu file và rời nhau: 1–3 thiếu `Ma_kho`, 4–10 mã không khớp, 11–35 âm, 36–45 `Thanh_tien`=0, 46–49 không phải ngày, 50–55 thiếu cặp (`SKU`,`Thang`).
- Bốn giá trị `Ngay_giao` không phải ngày là chữ ASCII không dấu (`chua ro`, `khong ro`, `tam hoan`, `sap co`).
- `Khu_vuc` phân bố `Miền Bắc` ×12, `mien bac` ×3, `MIỀN BẮC` ×2, `MB` ×1, `Miền Nam` ×1, `Miền Trung` ×1 → một nhóm cách viết (`rows` phát sinh = 5); `MB`, `Miền Nam`, `Miền Trung` mỗi cái một cách viết → không thành nhóm.
- `Gia_von` = `10000 + s*100 + (m%3)*25 + seed` nên lặp theo `(s, m%3)` → không cột đơn nào duy nhất; cặp lặp của `gia_von_trung.csv` là (`SKU0001`, `2026-01`) với `Gia_von` cộng thêm `500.00`.

### T103 — khung `tools/flow_check.py` cho mức 5–8

- `--through` nhận 1–8. Khi `through` ≥ 5: `make_f013.generate` sinh `F013-X` vào thư mục tạm riêng `f013/` trong cùng root (không trộn `F012`), khẳng định `f013.fixture.assertions`; cuối lượt kiểm `f013.source.unchanged.<file>` cho cả bốn file (trong `finally`, cùng chỗ `source.unchanged` của `F012`).
- `FixedGroupingResponder` (đếm `calls`, giữ `requests`, trả `{"groups": {}}`) và thư mục thư viện tạm `f013-library` được tạo khi `through` ≥ 5, giữ sau dict `server_args` rỗng — T104 nối vào `create_server`.
- Mức 5–8: `STUB_LEVELS` ánh `5→cards/start/T105`, `6→rules/list/T110`, `7→problems/T117`, `8→clean/start/T120`; `check_level_stub` in đúng một `FAIL K<i>.<lệnh> expected=200 actual=<mã>` và `NOT RUN K<i>.behavior`.
- K4 đóng phiên đầu (`/api/session/close`); khi `through` ≥ 5 và K1–K4 đã PASS, harness bootstrap lại để có token sống (`bootstrap.reopened.status/token`), không thì mọi lệnh sau nhận 401 chứ không phải 404/501 của đường.

Output `py -B tools/flow_check.py --through 4` (không đổi so với mốc):

```text
through=4 pass=541 fail=0 not_run=3 elapsed=165.329s   (mã thoát 2)
```

Output `py -B tools/flow_check.py --through 5` trước T104 (đuôi file):

```text
PASS bootstrap.reopened.status expected=200 actual=200
PASS bootstrap.reopened.token expected=True actual=True
FAIL K5.cards/start expected=200 actual=404
NOT RUN K5.behavior reason=behavioral checks land with T105
through=5 pass=548 fail=1 not_run=4 elapsed=166.592s   (mã thoát 1)
```

(Hai lần chạy song song `--through 4` + `--through 5` cho `TimeoutError` ở `sample/prepare` do tranh CPU — timeout 10s của nhánh nhỏ; chạy tuần tự thì sạch.)

### T104 — đăng ký 18 đường của bước 5–8 (501)

- `pbip_assistant/coordinator/endpoints/large_clean.py` (mới): `LargeCleanEndpoints._post_large_clean_pending` — xác thực token (`sessions.authenticate(..., touch=False)`), đọc thân JSON giới hạn 512 KiB như `LargeEndpoints`, trả 501 `NOT_IMPLEMENTED` đúng phong bì `_error(..., path="large")`.
- `server.py`: import `LargeCleanEndpoints`; thêm vào bases của `ExcelAddinRequestHandler`; 18 dòng `POST_ENDPOINTS` → `'_post_large_clean_pending'` (cards 3, rules 7, grouping 4, problems 1, clean 3); `ExcelAddinApp.__init__` và `create_server` nhận thêm **`large_grouping_runner: Any = None`** và **`large_library_dir: Path | None = None`**, chỉ lưu `self.large_grouping_runner` / `self.large_library_dir`, chưa dùng.
- `tools/flow_check.py`: `server_args` nhận `large_grouping_runner=FixedGroupingResponder()` và `large_library_dir=<thư mục tạm>` khi `through` ≥ 5.
- Không `largeDataV1` ở bootstrap; không file tĩnh; `endpoints/large.py` không sửa.

Kết luận đường tiêm bộ trả lời phạm vi bài toán (cho 013D): **chưa có tham số `create_server` nào** — `endpoints/assistant_scope.py` đọc `getattr(self.app, "assistant_problem_runner", None)` và tự dựng `CodexProblemScopeRunner` khi vắng; muốn tiêm trong kiểm phải gán trực tiếp `app.assistant_problem_runner`, không qua `create_server`.

Probe `py -B -` (coordinator riêng, runner giả): 18/18 đường có token → `501 NOT_IMPLEMENTED`; `/api/large/cards/start` không token → `403 TOKEN_REQUIRED` giống hệt `/api/large/select`; `capabilities` của bootstrap không chứa `largeDataV1`; `app.large_grouping_runner` và `app.large_library_dir` là đúng đối tượng truyền vào.

Output `py -B tools/flow_check.py --through 4` sau T104 (không đổi so với mốc):

```text
through=4 pass=541 fail=0 not_run=3 elapsed=167.797s   (mã thoát 2)
```

Output `py -B tools/flow_check.py --through 5` sau T104 (đuôi file):

```text
PASS bootstrap.reopened.status expected=200 actual=200
PASS bootstrap.reopened.token expected=True actual=True
FAIL K5.cards/start expected=200 actual=501
NOT RUN K5.behavior reason=behavioral checks land with T105
through=5 pass=548 fail=1 not_run=4 elapsed=170.021s   (mã thoát 1)
```

Tách commit `server.py` (4 hunk sửa chưa commit của chủ dự án, quy trình `NEXT-012US4`, thư mục `.artifacts/handover/wip-013A/T104/`): patch T104 chuẩn hoá có đúng 7 hunk (import, bases, 18 route, 2×2 tham số); `git apply --cached --check` PASS. Bốn phép kiểm sau commit `418da10`:

1. `git show --stat HEAD`: chỉ `large_clean.py` (13+), `server.py` (29±), `acceptance.md`, `tools/flow_check.py` — đúng file T104.
2. `git diff --cached --name-status | wc -l` = **398**, toàn `D`.
3. `git diff -- pbip_assistant/coordinator/server.py` có các dòng thêm/bớt **giống hệt** `owner.patch` (chỉ lệch số dòng hunk).
4. Working copy `server.py` **bằng từng byte** `wip-013A/T104/after/server.py`.

Smoke sau T104: import 156 module `pbip_assistant` PASS; `py -B -m pbip_assistant --help` và `py -B -m pbip_assistant.webapp --help` PASS; `git diff --check` trên 5 file đã sửa: sạch.

### T105 — toàn bộ khẳng định K5 trong `tools/flow_check.py` (trước code)

- `check_level5` chạy sau bootstrap lại: chọn + quét `F012-S` trong phiên 2, so `notices` bằng `_expected_notices` (đọc lại fixture bằng `csv`/`zipfile`, cột số/khoá suy từ `dataProfile`+`dataModel` của chính kết quả), `cards/start` trước quyết định → `LD_DUPLICATE_PENDING`, quyết định `drop_identical`, `cards/start` → `cards/result` (đúng 1 thẻ `ban_hang.Ma_khach`, `rows`/`tableRows`/`sums`/`tableSum`/`rowShare` tự tính bằng `Decimal`, `recommended`/`recommendedBecause`, `reasonText` + 3 `options[].text` so từng ký tự qua `_compare_fields` — chỉ in tên khẳng định, không in câu), `cards/decide` lạ/`na`/`drop`, huỷ một lượt B (`scan/cancel` → `cancelled`, `cards/result` → `LD_JOB_NOT_DONE`), mỗi `scan/status` lượt B < 1 giây.
- `F013-X`: so `notices` đầy đủ + kiểm điểm hợp đồng (`So_luong` 25 âm; `Thanh_tien` 25 âm + 10 bằng 0; `Ma_kho` 7 không khớp; `Khu_vuc` 1 nhóm/`rows` 5); thẻ `don_phu.Ma_kho` `drop`/`no_value_few_rows`; hai biến thể `_don_phu_copy` ghi bản sao trong thư mục tạm (`f013-v1`: 1 dòng thiếu mã `Thanh_tien`≠0 → `na`/`carries_value`; `f013-v2`: 6 dòng thiếu mã toàn 0 → `na`/`many_rows`); không đụng `make_f013.py`.
- K2(d) so mọi trường ngoài `scanId`/`passA.*` qua `_collect_diff` → `notices` được bao tự động khi có mặt; khẳng định ghi nhận `K5.k2d.covers_notices`.
- Value-free: `K5.cards.pending.value_free`, `K5.passB.status.value_free`, `K5.decide.invalid.value_free`, `K5.errors.value_free` (tập cấm F012 ∪ `Khu_vuc`+`Ma_kho` của F013).
- Lựa chọn tự quyết (hợp đồng không nói rõ): `{sum}`/`{share}` trong câu lấy trị tuyệt đối như công thức `share`; khi `tableSum` = 0 cả `options[drop].text` bỏ luôn `({share}%)`; `rows` của `spellingVariants` = tổng dòng nhóm − số dòng của cách viết nhiều nhất (đồng nhất giữa fixture và code); `rowShare`/`sum`/`tableSum` là chuỗi `Decimal` đầy đủ (`str(Decimal)/format(normalize(),"f")`), `%` trong câu làm tròn nửa lên 3 chữ số thập phân.
- Tự kiểm không qua server: trên `F012-S` mô phỏng lượt B cho `identical`=36, `tableRows`=79.964, `rows`=120 — khớp hợp đồng.

Output `py -B tools/flow_check.py --through 5` sau T105 (toàn bộ FAIL; K1–K4 không đổi):

```text
FAIL K5.notices12
FAIL K5.cards.pending.code expected=LD_DUPLICATE_PENDING actual=NOT_IMPLEMENTED
FAIL K5.cards.start.status expected=200 actual=501
FAIL K5.cards.start.jobId expected=True actual=False
FAIL K5.notices13
FAIL K5.notices13.so_luong.negative expected=25 actual=None
FAIL K5.notices13.thanh_tien.negative expected=25 actual=None
FAIL K5.notices13.thanh_tien.zero expected=10 actual=None
FAIL K5.notices13.ma_kho.rows expected=7 actual=None
FAIL K5.notices13.khu_vuc expected=[1, 5] actual=None
FAIL K5.cards13.base.start expected=200 actual=501
FAIL K5.cards13.v1.start expected=200 actual=501
FAIL K5.cards13.v2.start expected=200 actual=501
through=5 pass=558 fail=13 not_run=3 elapsed=193.052s   (mã thoát 1)
```

(`pass` tăng 10 so với baseline: các khẳng định K5 đã đúng ngay — `K5.scan12.result`, `K5.k2d.covers_notices`, `K5.cards.pending.status`, `K5.cards.pending.value_free`, `K5.decision12.status`, `K5.scan13.result`, `K5.scan13.{base,v1,v2}.result`.) Output đầy đủ: `.artifacts/handover/wip-013B/after-t105-through5.txt`.

### T106 — `pbip_assistant/sources/stream/notices.py` + nối vào `scan.py`

- `NumericTracker.add_row` ghi mỗi dòng một mẫu `(zero_mask, nonzero_mask)` (bit theo thứ tự cột; ô phải `NUMBER_RE.fullmatch` sau `strip`, giá trị bằng `Decimal`); chỉ dòng có ô số 0 mới vào dict → số mẫu bị chặn theo tự nhiên dữ liệu. `negativeRows` tái dùng `ColumnAccumulator.negative_count` sẵn có (đã đếm `kind=="number" + NUMBER_RE + Decimal<0` trên mọi dòng). `zero_rows(numeric)` lọc mẫu theo danh sách cột số cuối (bit `i` trong `zero_mask` và `nonzero_mask & N ≠ ∅`; `i` không thể nằm trong `nonzero_mask` khi đang ở `zero_mask` → điều kiện "cột số khác" tự đúng).
- `unmatchedKeys`: quan hệ `measured` một cột; `sum(n for key,n in from_column.iter_counts() if not index.contains(key))` — cùng phép so `hash64` thô như `model._count_matches` (vì vậy `matched`+`unmatched`+`blank` = `total`); `value_index()` vắng (cột đích không giữ giá trị) → `rows = from_column.filled`.
- `spellingVariants`: chỉ cột `kind=="text"`, không phải khoá, `column.values is not None` (tức distinct ≤ 50.000 — `values` rỗng-`None` khi đã chuyển sqlite); `spelling_key` = NFD + bỏ `Mn` + `đ→d` + `casefold` + gộp khoảng trắng; `rows` = tổng dòng − dòng của cách viết nhiều nhất (đồng nhất T105).
- Thứ tự: `numeric`/`spellingVariants` theo tên bảng rồi thứ tự cột trong file; `unmatchedKeys` theo tên bảng nguồn, cột nguồn, bảng đích — hai lần quét giống hệt (`K5.k2d.covers_notices` + `K2.d.other_fields_equal` PASS).
- `scan.py`: một tracker mỗi file trong vòng dòng (`tracker.add_row(values)` — tracker tự strip ô để khớp profiler); `build_notices(accumulators, trackers, profile, model)` sau `build_data_model`; kết quả thêm đúng một trường `notices`. `profile.py` không sửa.
- Đo lượt A trên `F012-S` (`MEASURE passA.elapsedSeconds`): trước T106 **23.307678s** → sau T106 **23.239513s** (không chậm hơn; xa ngưỡng 1,5×).

Output `py -B tools/flow_check.py --through 5` sau T106 — còn đúng 6 FAIL `K5.cards*` (501, chưa có bước 5): `pass=588 fail=6 not_run=3` (mã thoát 1); output đầy đủ `.artifacts/handover/wip-013B/after-t106-through5.txt`.

### T107 — `pbip_assistant/sources/stream/cards.py` (lượt đọc B + thẻ)

- `pass_b(selection, root, stamps, result, decisions, context, scan_id)`: chỉ đọc lại file có quan hệ `measured` một cột đi ra (`fromColumns`); kiểm `stamp` trước và sau khi đọc mỗi file (`LD_SOURCE_CHANGED`); `context.update` + `check_cancelled` mỗi 5.000 dòng; không giữ dòng nào trong bộ nhớ.
- Dedup giống hệt lượt A: `_FirstKeyRows` (sqlite tạm, `key_hash → row_hash` của dòng đầu; xoá khi xong/huỷ/lỗi). Dòng trùng khoá gần-khoá (`hash64(normalise_key(ô.strip()))`) là "giống hệt" khi `hash64(compact(dòng_thô_đệm))` bằng hash dòng đầu — đúng định nghĩa `_update_key`/`_finalize_keys`. `tableRows` = số dòng còn lại; nếu `identical` đếm được ≠ `duplicateKeys.identicalRows` → `RuntimeError` (điều kiện dừng 6 — không chỉnh số cho khớp).
- Bảng không có mục `duplicateKeys` hoặc quyết định `keep_all`: không dedup, `tableRows` = `rowCount`.
- `Decimal` sums: `sum` trên các dòng ô khoá trống, `tableSum` trên toàn bảng còn lại; ô không `NUMBER_RE` bỏ qua. `sums` theo thứ tự cột trong file. `rowShare` = `str(Decimal(rows)/Decimal(tableRows))`.
- `card_text(evidence, to_table)` — hàm thuần LD-D27/D28: `S` = cột có `sum` khác 0; `{c}` = `|sum|` lớn nhất, bằng nhau lấy cột trước trong file; `rowShare < 0,001` so bằng `rows*1000 < tableRows` (không float); mẫu câu đúng từng ký tự, bỏ mệnh đề `share` khi `tableSum` = 0.
- `cardId` = `card_` + sha256(`scanId|tableId|column`)[:16] — xác định theo quét/bảng/cột. Thẻ chỉ cho khoá ngoại có ≥1 ô trống; thứ tự theo tên bảng rồi thứ tự cột.
- `passB` = `{elapsedSeconds, peakMemoryBytes}` (cùng `_peak_memory_bytes` của lượt A).

### T108 — `cards/start|result|decide` trong `endpoints/large_clean.py`

- `cards/start {scanId}`: accessor `large_scan_state(app, sid, scan_id)` (hàm công khai mới trong `large.py`, trả `saved, inputs, decisions`, `LD_JOB_UNKNOWN` khi scan lạ/khác phiên); bảng có `duplicateKeys` chưa quyết định → `LD_DUPLICATE_PENDING`; worker chạy `pass_b` qua `large_jobs.start(token, worker, kind="evidence")` — **không** `kind="scan"` vì `JobRegistry.start` xoá việc cũ cùng kind (ghi chú A3 của VERDICT-013A); `scan/status`/`scan/cancel` nhận việc `evidence` không cần sửa gì (registry không lọc kind).
- Trạng thái `app._large_cards[scanId] = {sid, jobId, scanId, signature, decisions}`; `signature` = `(tableId, choice)` sắp xếp — đổi quyết định dòng lặp sau khi có thẻ → `cards/result`/`cards/decide` trả `LD_JOB_UNKNOWN` cho tới khi `cards/start` chạy lại (chạy lại ghi entry mới, `decisions` rỗng → thẻ và quyết định thẻ cũ bị bỏ).
- `cards/result {jobId}`: tìm entry theo `jobId` + `sid` (job không phải thẻ → `LD_JOB_UNKNOWN`); chữ ký lệch → `LD_JOB_UNKNOWN`; việc chưa xong/huỷ/hỏng → `LD_JOB_NOT_DONE` từ `JobRegistry.result`; trả `cards` trộn `decision` + `passB`.
- `cards/decide {scanId, cardId, choice}`: `choice ∉ {na,drop,keep}` → `INVALID_REQUEST`; `cardId` lạ → `LD_JOB_UNKNOWN` (lựa chọn: coi như "không thuộc phiên này"); ghi `decisions[cardId]`, đè quyết định cũ; trả thẻ với `decision` điền.
- `close_clean_state(app, sid)` dọn `_large_cards` theo phiên, được `close_session_state` gọi (import trong hàm — không vòng); `large.py` chỉ thêm `large_scan_state` + lời gọi đó; `server.py`, `jobs.py` không sửa.
- 15 đường còn lại vẫn 501 (đường không phải thẻ → `NOT_IMPLEMENTED` trước khi đọc quyền).
- Sửa harness (cùng commit, không nới khẳng định): `_scan_picked_dir`/`_cards_start` retry khi `LD_SCAN_BUSY` — worker bị huỷ giữ lease trong lúc teardown nên lệnh kế hợp lệ cần thử lại; `_expected_card` sửa `sum` → `|sum|` cho khớp lựa chọn đã ghi ở T105.

### T109 — chạy cuối và bằng chứng mức K5

`py -B tools/flow_check.py --through 5` → `through=5 pass=737 fail=0 not_run=3 elapsed=216.517s` (mã thoát 2); output đầy đủ `.artifacts/handover/wip-013B/final-through5.txt`. `py -B tools/flow_check.py --through 4` → `through=4 pass=541 fail=0 not_run=3 elapsed=175.034s` (mã thoát 2; không đổi so baseline) — output `.artifacts/handover/wip-013B/final-through4.txt`.

Ba dòng NOT RUN (chỉ `K4.excel.*`, cần host Excel thật):

```text
NOT RUN K4.excel.sheet_label reason=label row above the Table needs a live Excel host
NOT RUN K4.excel.custom_property reason=LocalDataCopilotSample property needs a live Excel host
NOT RUN K4.excel.table_created reason=Excel Table creation needs a live Excel host
```

Đo lượt B (`passB`) và lượt A cuối (chỉ số thời gian/bộ nhớ):

```text
MEASURE passA.elapsedSeconds=23.579791 passA.peakMemoryBytes=207777792
MEASURE passB.f012.elapsedSeconds=11.469271 passB.f012.peakMemoryBytes=251084800
MEASURE passB.f013.base.elapsedSeconds=0.244959 passB.f013.peakMemoryBytes=251084800
MEASURE passB.f013.v1.elapsedSeconds=0.269429 passB.f013.peakMemoryBytes=251084800
MEASURE passB.f013.v2.elapsedSeconds=0.231714 passB.f013.peakMemoryBytes=251084800
```

Lượt A trước T106: 23.307678s → sau T106: 23.239513s → cuối chặng: 23.579791s (≈1,01× baseline, xa ngưỡng 1,5× — điều kiện dừng 4 không chạm).

Phép kiểm phụ sau T108: import smoke 158 module `pbip_assistant` không lỗi; `py -B -m pbip_assistant --help` exit 0; `py -B -m pbip_assistant.webapp --help` exit 0; `git diff --check` sạch trên mọi file đã sửa.

### Lựa chọn tự quyết trong chặng (hợp đồng không nói rõ)

- `{c}` trong mẫu câu là cột có **`|sum|` lớn nhất** (không phải sum dấu): "tổng" của cột âm toàn phần không nhỏ hơn cột dương theo ý nghĩa đo; harness `_expected_card` đã chỉnh cùng hướng.
- `cardId` = `card_` + sha256(`scanId|tableId|column`)[:16]: đủ duy nhất trong một quét, không lộ giá trị ô; quét lại khác scanId → cardId khác.
- `rowShare` (field trong card) = chuỗi `str(Decimal(rows)/Decimal(tableRows))` để client hiển thị nguyên; phép so `<0,001` trong code và harness đều dùng `rows*1000 < tableRows` (số nguyên).
- `cards/decide` với `cardId` lạ → `LD_JOB_UNKNOWN` (coi như không thuộc phiên), giống cách các lệnh khác trả cho id lạ.
- Lệnh thẻ kiểm chữ ký quyết định dòng lặp `sorted((tableId, choice))` để phát hiện thẻ cũ sau khi đổi quyết định ở bước 3 — hợp đồng chỉ nói "thẻ cũ không còn đúng", cách phát hiện do chặng chọn.
- `cards/start` chạy lại trên cùng scanId: `JobRegistry.start(kind="evidence")` xoá việc evidence cũ — entry `_large_cards` mới với `decisions` rỗng → thẻ/quyết định cũ bị bỏ đúng hợp đồng.
- Worker bị huỷ giữ "scan lease" trong lúc teardown → `scan/start`/`cards/start` ngay sau nhận `LD_SCAN_BUSY`: hành vi hợp lệ của registry; flow_check retry (50×0,1s) thay vì coi là lỗi — không nới khẳng định.
- `unmatchedKeys` với `value_index()` bị cắt (quá ngưỡng giá trị khác nhau) → `rows` = số ô khoá đã fill (không đếm được chính xác) — ghi theo hợp đồng "rows = filled".

### T110 — K6 viết trước code (fail-first)

`py -B tools/flow_check.py --through 6` → `through=6 pass=760 fail=40 not_run=3 elapsed=287.835s` (mã thoát 1); output `.artifacts/handover/wip-013C/after-t110-through6.txt`. Cả 40 FAIL đều là `K6.*` (501/`NOT_IMPLEMENTED` trên mọi lệnh bước 6 + các khẳng định thư viện/gộp nhóm); K1–K5 không đổi (không FAIL nào ngoài K6).

`check_level6` đi qua trạng thái hợp lệ: quét F012-S → `rules/propose` + `rules/list` khi chưa có lượt B → `LD_CARDS_PENDING`; quyết dòng lặp + lượt B xong nhưng thẻ chưa quyết → `LD_CARDS_PENDING`; quyết hết thẻ → `rules/list` rỗng có `rulesHash`; rồi quy tắc ngày (`ban_hang.Ngay`, `don_phu.Ngay_giao`), `replace_values` (`khach_hang.Vung`), reorder/remove/edit-on-approved, gộp nhóm `Kenh_ban`, `Ten_khach` quá 200, bảng tra `gia_von`/`gia_von_trung`, phát hiện không hỗ trợ → sổ nhu cầu, và cuối cùng quét lại bản sao F012 để thấy quy tắc `origin:"library"`.

Giá trị mong đợi tự tính từ fixture (không nhập tay): `evidence.shapes`/`order`/`needs` qua `_date_rule_expected` (đếm ISO + dạng `DD/MM/YYYY` theo đúng bộ nhận dạng `assistant_cells`); `map` đề xuất qua `_replace_map_expected` (cùng `spelling_key` của notices); `rowsChanged` qua `_rows_changed_expected`; số dòng `Kenh_ban` qua `_column_counts`. `FixedGroupingResponder` trả nhóm chẵn/lẻ, thêm một giá trị lạ (`Gia_tri_la_013`) và bỏ sót giá trị cuối → kiểm `unassigned` + bỏ giá trị lạ; ghi `requests`/`calls` để khẳng định gói gửi và số lần gọi. Không in giá trị ô: so `map`/ví dụ/gói bằng `report.field` (chỉ in tên khẳng định và đúng/sai).

### Sửa khẳng định K6 (commit riêng theo B2)

- `K6.library.needs.value_free`: so chuỗi con chỉ với giá trị ô dài ≥5 ký tự — giá trị fixture 2 ký tự `MB` (Khu_vuc) trùng substring của hằng `DQ_NEGATIVE_NUMBER` (từ "NUMBER") → dương tính giả; bù bằng khẳng định mới `K6.library.needs.keys` (mỗi entry đúng tập `{time,table,column,code,rows}` nên không thể nhét giá trị ô vào trường khác). 
- `K6.rule.edit.approved_to_proposed`: đổi đối tượng kiểm từ quy tắc `Vung` sang quy tắc ngày `Ngay` — edit-on-approved của Vung đặt lại map (bỏ `HN`) trước khi approve lại, làm thư viện giữ map khác với map mà `K6.library.vung_entry`/`rule.map` cần khẳng định; bản chất khẳng định (approved → proposed) không đổi.

### T116 — kết quả cuối chặng

```text
py -B tools/flow_check.py --through 6
through=6 pass=833 fail=0 not_run=3 elapsed=295.684s   (mã thoát 2)
```

NOT RUN đúng ba dòng `K4.excel.*` (thiếu Excel host). Output nguyên văn: `.artifacts/handover/wip-013C/after-t115-through6.txt`.

Đối chứng không hồi quy:

```text
py -B tools/flow_check.py --through 5
through=5 pass=737 fail=0 not_run=3 elapsed=222.798s   (mã thoát 2)
```

Số đo Q1 (lưu `_valueCounts` cho bước 6) — `_scan_dir` đo mọi cuộc gọi `scan/status` + `scan/result` của lượt A trên F012-S:

```text
trước T111: MEASURE scan.status.avg_seconds=0.1389 scan.status.max_seconds=0.2562 scan.result.elapsed_seconds=0.0107
sau  T115:  MEASURE scan.status.avg_seconds=0.1338 scan.status.max_seconds=0.2451 scan.result.elapsed_seconds=0.1140
```

`scan/status` max 0,25s ≪ 1s (điều kiện dừng 4 không chạm); `scan/result` 0,114s (deepcopy ~30k giá trị trước khi `pop` — vẫn xa dưới ngưỡng). Lượt A: 23,56s so với 23,31s trước chặng (≈1,01×, xa ngưỡng 1,5×).

Phép kiểm phụ sau T115: import smoke **162 module** `pbip_assistant` không lỗi; `py -B -m pbip_assistant --help` exit 0; `py -B -m pbip_assistant.webapp --help` exit 0; `git diff --check` sạch (chỉ warning CRLF sẵn có của chủ dự án). Adapter Codex thật (`large_grouping.py` với runner thật): **Not run** — chỉ import smoke + `FixedGroupingResponder`.

### Lựa chọn tự quyết trong chặng 013C (hợp đồng không nói rõ)

- `rules/list` lần đầu của một `scanId` nối quy tắc `origin:"library"` **vào cuối** danh sách (theo thứ tự ghi vào thư viện) — hợp đồng không chỉ thứ tự.
- Đổi quyết định dòng lặp hoặc `cards/start` lặp lại bỏ **cả** rules lẫn lookups của `scanId` đó (hợp đồng chỉ nói "quy tắc").
- `grouping/approve` tạo quy tắc `lookup_column` với `from: None` và bảng tra **nhúng** trong `params.lookup` (`{columns, rows}`) — bảng nhóm do AI sinh không phải bảng của lần quét.
- `groupColumn` mặc định = `"Nhom_" + <token đầu của tên cột>.lower()` (gợi ý hiển thị, client có thể đổi trước khi approve).
- Gói gộp nhóm sắp `values` theo `rows` giảm dần rồi tên giá trị (thứ tự xác định); `distinct` = số giá trị khác nhau đếm được; cột >50k (Q1) hoặc >200 giá trị → `LD_GROUPING_TOO_MANY`.
- `check_response`: giá trị lạ trong phản hồi AI bị **bỏ** (không lỗi), giá trị bị sót → nhóm `unassigned`, tên nhóm cắt 1–100 ký tự.
- `rules/lookup` re-stamp file nguồn bảng tra trước khi đọc (`LD_SOURCE_CHANGED` nếu đổi); đọc một lượt theo luồng, khoá nối = `normalise_key` + `hash64`, >100.000 dòng → `LD_LOOKUP_TOO_LARGE`.
- Thư viện chỉ lưu `replace_values` + `lookup_column` (map quy tắc ngày không chứa giá trị ô để lưu — hợp đồng "so khớp thư viện với cột"); `append_rule` đè entry cùng `(kind, column)`.
- `needs-ledger` mọi entry đúng tập khoá `{time,table,column,code,rows}` — không giá trị ô, không id.
- `rules/edit` trên quy tắc `approved` đưa về `proposed` và **không** xoá entry thư viện cũ (thư viện đã ghi là dữ liệu đã duyệt; approve lại sẽ đè).

### T117 — K7 viết trước code (fail-first)

`py -B tools/flow_check.py --through 7` → `through=7 pass=853 fail=16 not_run=3 elapsed=368.429s` (mã thoát 1); output `.artifacts/handover/wip-013D/after-t117-through7.txt`. Cả 16 FAIL đều là `K7.*` (501/`NOT_IMPLEMENTED`); K1–K6 không đổi.

```text
FAIL K7.problems.cards_pending expected=LD_CARDS_PENDING actual=NOT_IMPLEMENTED
FAIL K7.problems.rules_pending expected=LD_RULES_PENDING actual=NOT_IMPLEMENTED
FAIL K7.problems.status expected=200 actual=501
FAIL K7.responder.calls expected=3 actual=0
FAIL K7.problems.count expected=3 actual=0
FAIL K7.problems.prompts
FAIL K7.usedColumns
FAIL K7.problems.invalid.eleven expected=INVALID_REQUEST actual=NOT_IMPLEMENTED
FAIL K7.problems.invalid.empty_list expected=INVALID_REQUEST actual=NOT_IMPLEMENTED
FAIL K7.problems.invalid.blank expected=INVALID_REQUEST actual=NOT_IMPLEMENTED
FAIL K7.problems.invalid.too_long expected=INVALID_REQUEST actual=NOT_IMPLEMENTED
FAIL K7.problems.invalid.not_list expected=INVALID_REQUEST actual=NOT_IMPLEMENTED
FAIL K7.responder.calls.invalid expected=3 actual=0
FAIL K7.problems.recall.status expected=200 actual=501
FAIL K7.problems.recall.count expected=2 actual=0
FAIL K7.responder.calls.recall expected=5 actual=0
```

`check_level7` đi qua trạng thái hợp lệ: một lần quét riêng (pass B xong, thẻ chưa quyết) cho cổng `LD_CARDS_PENDING`; lần quét chính trên F012-S qua quyết dòng lặp → lượt B → quyết thẻ → `problems` bị `LD_RULES_PENDING` khi còn quy tắc `proposed` → duyệt quy tắc ngày (`Ngay`), thay giá trị (`Vung`), gộp nhóm `Kenh_ban` tới khi `Nhom_kenh` approved → `problems` 3 câu → kiểm gói, `dropped`, `usedColumns`, các dạng thân sai (`INVALID_REQUEST`, bộ trả lời không bị gọi) → gọi lại 2 câu thay danh sách → `scan/result` gọi lại kiểm `dataModel` nguyên và không có `Nhom_kenh` → đề xuất thêm quy tắc mới thì danh sách bài toán đã lưu bị bỏ (đọc `_large_problems`).

`FixedProblemResponder` ghi `calls`/`requests`; ba phản hồi cố định theo thứ tự gọi — câu 2 nêu `khach_hang.khong_ton_tai` (vào `dropped`), câu 3 dùng `Nhom_kenh`, không phản hồi nào dùng `Ghi_chu`. Dò giá trị ô trong gói: giá trị ≥5 ký tự so chuỗi con trên JSON; giá trị ngắn (<5, như `HN`) so **khớp nguyên phần tử chuỗi** qua `_json_strings` — tránh dương tính giả kiểu `MB`⊂`NUMBER` của chặng trước. Không in gói, câu bài toán hay giá trị ô.

Xác minh một lần (điều kiện dừng 6 không chạm): `dataModel` của luồng lớn có đủ mọi trường `scope_payload`/`build_problem_scope` đọc nguyên trạng — `tables[].{tableId,name,kind,rowCount,grain.{keys,confidence},columns[].{name,kind,suggestedKind}}`, `warnings[].{id,code,level,tableId,columns}`, `relationships[].{id,fromTable,toTable,fromColumns,toColumns,confidence,matchRate,status}`, `snapshotHash`, `dataModelHash`; cột do quy tắc tạo thêm vào bản sao dưới dạng `{"name","kind":"text"}` hợp lệ với cả hai hàm.

### T118 — lệnh `POST /api/large/problems`

- Ánh xạ trả lời: `problemId` = `pb_` + hex ngẫu nhiên; `prompt` = câu đã strip; `metric` ← `scope["metric"]` (`null` khi scope lọc hết); `uses` ← `scope["uses"]` rút gọn `{table,column}`; `joins` ← `confirmed_joins(scope)["joins"]` (các hop đã xác định — path `info`/`auto` hoặc trả lời tay; cặp `ask`/`manual` chưa chốt không xuất hiện); `dropped` ← các cặp `{table,column}` trong `response["uses"]` không có trong `uses` sau lọc (tính ở `large_clean.py`, bỏ trùng, `build_problem_scope` chỉ trả số đếm); `usedColumns` = hợp `uses` theo thứ tự bảng của `dataModel` và thứ tự cột trong file.
- Bộ trả lời: `getattr(app, "assistant_problem_runner", None)`, vắng thì dựng lười `CodexProblemScopeRunner(workspace_manager=app.runtime.temp_workspaces)` đúng mẫu `assistant_scope.py`; `server.py` không sửa; bộ kiểm gán `server.app.assistant_problem_runner = FixedProblemResponder()`.
- Khoá cấp cao nhất của gói gửi đi (khẳng định `K7.package.*.keys`): **`prompt`, `tables`, `relationships`** — không có giá trị ô, dòng mẫu, đường dẫn, `map`, bảng tra, số đếm, notices hay thẻ.
- Cách bỏ bài toán: `_drop_problems(scan_id)` được gọi tại mọi điểm đổi cấu trúc — `_rules_state` khi chữ ký quyết định đổi (dọn rules), `cards/start` (lượt B mới), `rules/propose`, `rules/lookup`, `rules/list` khi nó nạp quy tắc `origin:"library"`, `rules/edit`, `rules/approve`, `rules/remove`, `rules/reorder`, `grouping/approve` (thêm quy tắc `lookup_column`). "Bỏ kết quả lượt C": chưa có trạng thái lượt C ở chặng này (T120) — không gì để dọn.
- Lỗi bộ trả lời: `InputError` (gồm `CODEX_*`) lan tới `_large_error` như mọi lệnh bước 5/6 khác; danh sách bài toán chỉ được ghi sau khi **toàn bộ** câu lọc xong → lỗi giữa chừng không lưu kết quả dở, danh sách cũ giữ nguyên.
- `large_problems_state(app, sid, scan_id)` (hàm công khai module) cho lượt C: trả `{problems, usedColumns, rules}` — rules = các quy tắc `approved` của `scanId` thuộc phiên; vắng entry trả danh sách rỗng.
- Phép kiểm phụ sau T118: `git diff --check` sạch; import smoke + hai entrypoint chạy ở phần T119 dưới.

### T119 — kết quả cuối chặng

```text
py -B tools/flow_check.py --through 7
through=7 pass=887 fail=0 not_run=3 elapsed=365.633s   (mã thoát 2)
```

NOT RUN đúng ba dòng `K4.excel.*`. Output nguyên văn: `.artifacts/handover/wip-013D/after-t118-through7.txt`.

Đối chứng không hồi quy:

```text
py -B tools/flow_check.py --through 6
through=6 pass=833 fail=0 not_run=3 elapsed=298.093s   (mã thoát 2)
```

Phép kiểm phụ sau T118: import smoke mọi module `pbip_assistant`; `py -B -m pbip_assistant --help` exit 0; `py -B -m pbip_assistant.webapp --help` exit 0; `git diff --check` sạch trên file đã sửa. Adapter `CodexProblemScopeRunner` thật: **Not run** (chỉ dựng lười; bộ kiểm luôn tiêm `FixedProblemResponder`). `--scale large`: Not run (ngoài chặng).

### Lựa chọn tự quyết trong chặng 013D (hợp đồng không nói rõ)

- `joins` ← `confirmed_joins(scope)["joins"]` — hợp đồng nói "các phép nối đã xác định"; JoinLookup chưa trả lời không phải phép nối đã xác định.
- Cột do quy tắc tạo xuất hiện **cuối** danh sách `columns` của bảng trong bản sao (không có vị trí trong file); `kind:"text"` theo "kiểu chữ" của NEXT; trong `usedColumns` cột sinh cũng xếp cuối.
- `usedColumns` xếp bảng theo thứ tự `dataModel.tables` (thứ tự tableId, vì file không áp thứ tự bảng); hợp đồng chỉ định thứ tự cho cột.
- `dropped` bỏ trùng theo thứ tự AI nêu — mỗi cặp `{table,column}` lạ một lần; khi `build_problem_scope` trả `None` mọi cặp AI nêu đều là `dropped` và `uses`/`joins` rỗng, `metric` null.
- Kiểm thân lệnh (`INVALID_REQUEST`) chạy **trước** các cổng `LD_CARDS_PENDING`/`LD_RULES_PENDING` — giống thứ tự kiểm body của mọi lệnh bước 5/6.
- `problems` lưu câu **đã strip** làm `prompt` — hợp đồng giới hạn ký tự tính sau khi bỏ khoảng trắng hai đầu.
- `problems` không đụng `JobRegistry`: lệnh đồng bộ; lỗi runner lan như `InputError` qua `_large_error` (giống grouping, không re-raise `CODEX_*` — chính sách slot/cooldown trung tâm chỉ áp cho đường 007).

### T120 — K8 viết trước code (fail-first)

Baseline: `--through 8` → `through=8 pass=887 fail=1 not_run=3` (mã thoát 1): FAIL `K8.clean/start expected=200 actual=501` + `NOT RUN K8.behavior` (file `.artifacts/handover/wip-013E/baseline-through8.txt`).

Sau khi viết `check_level8` + oracle `_oracle_clean`/`_oracle_totals` (oracle tự tính năm bước trên fixture: bỏ dòng giống hệt dòng đầu của khoá gần-khoá, thẻ, quy tắc theo `order`, ô trống `usedColumns`, chọn cột), lượt đầu `--through 8` → `pass=910 fail=1`: mọi `K8.*` tới `K8.dest.source_unchanged` PASS; FAIL duy nhất `harness.completed actual=KeyError` — lỗi harness `name[:-4]` sinh `"san_pham."` → oracle không tra được tableId. Sửa bằng `Path(name).stem` trong cùng commit (output `after-t120-through8.txt`).

K8 kiểm: cổng `LD_CARDS_PENDING`/`LD_RULES_PENDING`/`LD_DEST_INVALID`(không đích, trùng nguồn, con nguồn, cha nguồn)/`LD_DEST_NOT_EMPTY`(file lạ, dấu+file lạ); nguồn phiên không đổi sau mỗi lần đặt đích; `check` không ghi gì; `write` → đúng 6 file, đọc lại từng `*_sach.csv` bằng `csv` và so nguyên dòng với oracle (kể cả dòng `Không rõ` được thêm ở `khach_hang`); `schema.json` ghi `Ngay` là `date`; `doi_chieu.json` khớp `tables`/`rules`/`rulesHash` và hash file trên đĩa; ghi lần hai byte-identical trừ file dấu; huỷ giữa lượt → `cancelled`, không file mới/thư mục tạm, file cũ nguyên byte; đổi quyết định thẻ → `LD_CLEAN_STALE`; `F013-X`: `rowsOut` 4997, quy tắc ngày `rowsUnhandled` 4 một dạng, bảng tra `rowsUnhandled` 6; bản sao `F013-X` có ô `Ngay_giao`/`Thang`/`So_luong` trống → `rowsUnhandled` vẫn 4 (ô trống không đếm), `N/A` ở cột chữ, cột số giữ trống, ô ngày-giờ `2024-03-05T10:20:30` → `2024-03-05` tính đổi.

### Sửa khẳng định đã commit (luật B2)

- `K8.f013.date.shapes`: khẳng định ban đầu đoán 4 ô ngày không đọc được (`chua ro`, `khong ro`, `tam hoan`, `sap co` trong `tools/make_f013.py` — `NON_DATE_VALUES`) chia một hình dạng; thực tế chúng cho 4 hình dạng ký tự khác nhau (`aaa aa`, `aaa aaaa`, `aaaa aa`, `aaaaa aa`). Hợp đồng chỉ chốt `rowsUnhandled` và ngữ nghĩa `unhandledShapes` (hình dạng ký tự), nên sửa khẳng định thành so danh sách shape kỳ vọng tính từ các giá trị fixture — commit riêng `T120: correct K8.cancel.no_tmp and K8.f013.date.shapes`.
- `K8.cancel.no_tmp`: `JobRegistry.cancel` lật `state="cancelled"` ngay khi đặt cờ, trước khi thread worker dọn thư mục con tạm — `_wait_job` trả về sớm và khẳng định chạy khi `.ldc-tmp-*` chưa xoá (mô phỏng gọi trực tiếp `pass_c` cho thấy cleanup đúng). Sửa khẳng định thành poll `dest` tới khi hết `.ldc-tmp-*` (trần 10s) — cùng commit trên. Không sửa `jobs.py` (điều kiện dừng 2).
- Lỗi code tìm được: `_large_cleans` khóa theo `scanId` nên `clean/start` thứ hai ghi đè → `clean/result` của job cũ trả `LD_JOB_UNKNOWN` thay `LD_CLEAN_STALE`; đổi khóa sang `jobId` (chữ ký so trước khi đụng registry, nên stale vẫn thắng kể cả khi registry đã đuổi việc `dryrun` cũ) — commit `T122: keep clean results per job so stale checks survive eviction`.

### T123 — đo F012-L → ĐIỀU KIỆN DỪNG 4

Lệnh: `py -B - < .artifacts/handover/wip-013E/measure_t123.py` (một tiến trình mới; sinh `F012-L` vào thư mục tạm; A=`scan`, B=`pass_b` với `drop_identical`, C=`pass_c` `mode="write"` với thẻ `na` + quy tắc ngày `target:"date"` + quy tắc vùng; đo `time.perf_counter` và `PeakWorkingSetSize` sau từng lượt; xoá cả hai thư mục tạm sau đo).

Output nguyên văn (lượt chạy thứ hai — lượt đầu bị hỏng hàm đo do sai layout `PROCESS_MEMORY_COUNTERS`, `peak*=0`; giờ dùng đúng `_peak_memory_bytes` của `scan.py`):

```text
elapsedA=516.908
elapsedB=279.665
elapsedC=346.459
peakA=289243136
peakB=289243136
peakC=289243136
passC_peakMemoryBytes=289243136
cleanBytes=179116614
rowsOut={"ban_hang": 1999100, "khach_hang": 40000, "san_pham": 800}
ban_hang_rows_ok=True
```

Đánh giá: `rowsOut.ban_hang` = 1.999.100 = 2.000.000 − 900 (đúng); lượt C ≈ 0,67× lượt A (không chạm ngưỡng 3×); dung lượng sạch ~171 MB. **Nhưng đỉnh bộ nhớ tiến trình = 289.243.136 B (~276 MB) vượt ngưỡng ~200 MB** — `PeakWorkingSetSize` là đỉnh tích lũy của tiến trình nên ba con số trùng nhau; không tách được đỉnh đạt ở `generate()` hay lượt A (mốc đo lượt A riêng ngày 16/12 là 126 MB trên một tiến trình khác). Điều kiện dừng 4 được kích hoạt → **dừng tại T123**, T124 không chạy.

Câu hỏi mở cho chủ dự án: (a) ngưỡng ~200 MB tính trên đỉnh tích lũy của cả tiến trình (gồm cả `generate` + giữ `_valueCounts` trong `scan` result) hay trên delta từng lượt? (b) nếu giữ ngưỡng: cần giảm bộ nhớ ở đâu — `_valueCounts`/`dataModel` của lượt A hay cấu trúc giữa các lượt (ví dụ truyền `result` nguyên vẹn vào `pass_c`)?

### T123 resolution (013F, F0)

Người kiểm trả lời trong `VERDICT-013E-r1` (E-4): ngưỡng ~200 MB tính cho **từng lượt trong tiến trình riêng**, không tính bộ tạo dữ liệu — cùng cách đã dùng cho T014 và cho lượt A ngày 16/12. Phép đo lại theo từng lượt:

| Lượt | Bộ nhớ đỉnh | Thời gian | Ghi chú |
| --- | --- | --- | --- |
| A (quét, gồm giữ số đếm giá trị) | 130 MB | 502 s | |
| B (thẻ) | 44 MB | 283 s | 1 thẻ `Ma_khach`: 3.000 dòng / 1.999.100, đề xuất `na` |
| C (ghi file sạch) | 45 MB | 316 s | `ban_hang` 2.000.000 → 1.999.100; ngày đổi 200.000, sót 0; vùng đổi 2.666; `khach_hang` thêm 1 dòng |

Cả ba lượt dưới ngưỡng → **điều kiện dừng 4 không còn**. Con số 289 MB trong bản ghi dừng là `PeakWorkingSetSize` tích lũy của một tiến trình chạy cả `generate` + A + B + C — phép đo này không phản ánh bộ nhớ từng lượt của sản phẩm.

Ghi chú từ VERDICT-013E-r1 ảnh hưởng giao diện (013F): E-1 (tmp `.ldc-tmp-*` dọn trễ sau huỷ → giao diện đợi `scan/status` ổn định), E-2 (`rowsOut` không gồm dòng `Không rõ` → hiện `rowsAdded` riêng — quyết định G3), E-3 (lượt C ~5 phút ở 2M dòng → chạy nền + tiến trình + huỷ).

### Lựa chọn tự quyết (hợp đồng không nói rõ)

- Ô số cho `controlTotals`: đọc từ giá trị ô **sau khi đã áp quyết định/quy tắc** trên dòng ra (`values[index].strip()` khớp `NUMBER_RE` → `Decimal`); oracle của bộ kiểm tính theo cùng cách → hai bên khớp nguyên dòng.
- "Cột chữ/số/ngày" cho bước ô trống và `schema.json`: suy từ `dataModel` (`kind` ∈ `number`/`date` còn lại là `text`) — cột do quy tắc ngày `target:"date"` sửa xếp `date`, cột `lookup_column` tạo xếp `number`/`text` theo `kind` của cột tra; `date`/`number` mục đích `N/A` chỉ cho cột `text`.
- `passC` trên `F012-S` (in-process, `mode="check"`, đo `19:0x`): `{"elapsedSeconds": 15.467715, "peakMemoryBytes": 94322688}`.
- Smoke sau T122: import-smoke toàn bộ `pbip_assistant` OK; `py -B -m pbip_assistant --help` OK; `py -B -m pbip_assistant.webapp --help` OK; `git diff --check` trên bốn file đã sửa: sạch.

### Vòng sửa FIX r1 (VERDICT-013F-r1)

Người kiểm trả `VERDICT: FIX` với bốn điểm; từng điểm đã đối chiếu code trước khi sửa:

- **K1 (bug thật T127)** — commit `4652469` `T127: skip marked sample sheets in the workbook scan`. Nguyên nhân đúng như verdict: `readWorkbookSources` đẩy stub `{headers:[],rows:[],sampleMarker}` vào `sources` → `source-set` schema (closed) từ chối toàn bộ → quét workbook hỏng với mọi sheet khi có một sheet mẫu. Sửa: bỏ hẳn sheet có dấu khỏi `sources`, chỉ `warn("AF_SAMPLE_SOURCE", …)` rồi `continue` (không đẩy stub); `readSelection` giữ nguyên (ném `AF_SAMPLE_SOURCE` khi sheet đang hoạt có dấu). Sim FAIL-trước `.artifacts/handover/wip-013F/sim_k1_sample_source.js` (workbook giả 1 sheet thường + 1 sheet có dấu + ca toàn-sheet-có-dấu): trước sửa 3/9 PASS → sau sửa **9/9** — `read.sources` chỉ còn sheet thường, không khoá `sampleMarker`, đủ khoá schema bắt buộc, `warnings` có `AF_SAMPLE_SOURCE`, toàn-dấu ném `DP_NO_TABULAR_SOURCES`. Sim chính `sim_large_flow.js` vẫn **42/42**; `node --check` sạch.
- **K2 (docs sai so với code)** — commit `cb9926b` `T130: correct large-data flow docs to match code (K2 fix round)`, bốn file: `AGENTS.md` (giới hạn đúng: 512 MiB/file, 1 GiB/bộ, 5.000.000 dòng/bảng; chọn = tick file trong thư mục đã chọn, không glob), `docs/current/ARCHITECTURE.md` (bảng module đủ `reader/profile/model/notices/scan/sample/cards/rules/grouping/library/clean`; `RULE_KINDS` đúng ba loại `date_normalise`/`replace_values`/`lookup_column`; gộp nhóm tạo `lookup_column`; endpoints `large.py` bước 1–4, `large_clean.py` bước 5–8; job kinds `scan`/`evidence`/`dryrun`; thư mục thư viện `%LOCALAPPDATA%\LocalDataCopilot\large-library`; thư mục đích nhớ theo **phiên**; `AF_SAMPLE_SOURCE` = bỏ qua + cảnh báo), `docs/current/CURRENT_STATUS.md` (`pass=963` → `pass=965`), `docs/current/ASSISTANT_FLOW_SPEC.md` §19 (bước 1 hỏi dấu phân cách/sheet/tên bảng; bước 6 thêm `rules/lookup|reorder`). Tách commit: `before/` = snapshot T130 (đã kiểm chủ không sửa thêm — owner-only = 0 dòng), patch T0→T1 áp lên blob HEAD (không `merge-file` lần này — vùng sửa nằm trong mục đã commit); parity ±lines khớp `owner.patch` cả bốn file; 398 `D` staged nguyên.
- **K3 (lượt `--scale large`)** — lượt trước chết vì tiến trình bị giết khi phiên kết thúc (dừng ghi tại K2.e, 379 PASS). Phóng lại **detached**, chạy một mình. Lượt r2 hoàn tất: `pass=913 fail=4 not_run=3` (`wip-013F/scale-large-r2.txt`) — bốn FAIL đều là hằng oracle cỡ nhỏ trong `flow_check.py` (không scale), `actual` đúng theo phép đo sản phẩm 013E → sửa oracle (`18962b8`, stats suy từ cùng vòng lặp oracle, không nới K) rồi chạy lại detached lần nữa. Lượt r3 **sạch**: `pass=917 fail=0 not_run=3 elapsed=10335.909s` (`wip-013F/scale-large-r3.txt`). Lưu ý: có một khoảnh khắc hai lượt lớn chạy song song (hai tiến trình trùng lệnh khởi động cách nhau 11 s) — đã giết bản trùng ngay khi phát hiện để giữ đúng điều kiện "chạy một mình".
- **K4** — file `nul` 278 B ở gốc đã xoá; `??` về 16.

Ghi chú không cần sửa vòng này (ghi nhận): F1 thêm "dòng nhãn marker đẩy bảng khỏi A1" vào danh sách thao tác tay T131; F2 (`6b725b5` trộn sửa 2 dòng code vào commit ghi sổ); F3 (sim bỏ sót K1 vì mock không mô phỏng schema `source-set`); B1 chờ quyết định chủ dự án.

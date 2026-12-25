# Acceptance - 012 large-data-sample-rules

Initial run authorized T001-T003; continuation authorizes T004-T008. Commit references use unique commit subjects (resolve with `git log --all --grep`), avoiding a self-referential commit hash. Existing staged changes are excluded. The previous run authorized T009-T011. This run authorizes T012-T019.

This run (2026-12-14) reopens **T013 and T015** under the owner's explicit authority to fix two contract deviations of step 2, and grants **T020–T022** (step 3). The following run (NEXT-012US4) grants **T023–T027** (step 4). The NEXT-012P7 run grants **P7-0, T028–T030, T033, T034** with **T031–T032 Blocked** (no Excel Desktop / sideloaded manifest in this environment); it stopped at T028 under condition 6 — see the stop section at the end of this file.

| Task | Lệnh | Commit | PASS/FAIL/NOT RUN | Thời gian | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| T001 | `py -B -` (inline table check below) | `T001: create acceptance evidence table` | 2/0/0 | 0.000366s | All six columns; exactly one row per T001-T034. |
| T002 | `py tools/make_f012.py --scale small --out <tmp>` twice; `--scale large`; inline byte/reread checks | `T002: generate deterministic F012 fixtures and expectations` | 29/0/0 | 3.191s + 2.376s; large 82.139s; reread 3.133s | 7 checks per generation (3 runs), 4 byte comparisons, 4 reread checks; see stdout below. |
| T003 | `py tools/flow_check.py --through 1` | `T003: add isolated cumulative HTTP check harness` | 8/1/1 | 2.869s | Exit 1 is required at this stage: select is HTTP 404; complete K1 belongs to T009. |
| T004 | Inline `py -B -` HTTP journey; `node --check pbip_assistant/excel_addin/taskpane.js`; inline `node` diagnostic replay | `T004: preserve preparation rejection diagnostics` | 10/0/2 | HTTP 1.446s | Five synthetic CSVs succeed. Original rejection not reproduced; live Excel Not run. |
| T005 | Inline `py -B -` streaming journeys; `py -B -c "import pbip_assistant.sources.stream.reader"` | `T005: add bounded CSV and XLSX row streams` | 15/0/0 (final; historical failure below) | See evidence below | Authorized reopen: parse-time cell/column guards replace post-allocation-only validation. |
| T006 | Inline `py -B -` ZIP generation, fresh-process RSS measurement, SST bound checks | `T006: measure large XLSX and cap shared strings` | 3/1/0 | scan 28.116s; bounded load 2.343s | Initial measurement helper ABI failed before scan; corrected helper, no product workaround. |
| T007 | Inline `py -B -` registry lifecycle journey | `T007: add session-pinned background job registry` | 7/0/0 (final; historical failure below) | See evidence below | Authorized reopen: durable closed-session barrier covers pending registrations. |
| T008 | Inline `py -B -` HTTP route/session journey; `py tools/flow_check.py --through 1`; import smoke/entrypoints | `T008: register large-data stubs and session lifecycle` | HTTP 14/0/0; flow 8/1/1 | HTTP 0.671s; flow 6.713s | All ten routes 501, capability absent; K1 remains intentionally incomplete. |
| T009 | `py tools/flow_check.py --through 1` | `T009: check source selection over HTTP` | 8/12/0 | 2.716s | Stub baseline, exit 1. |
| T010 | `py tools/flow_check.py --through 1` + smoke below | `T010: select local sources and resolve reading questions` | K1 20/0/0 | 4.977s | Exit 0. |
| T011 | `py tools/flow_check.py --through 1` | `T011: record passing K1 HTTP verification` | 20/0/0 | 7.396s | Exit 0 on T010 commit 5a9bbce. |
| T012 | `py tools/flow_check.py --through 2` (K2 implemented in `tools/flow_check.py`) | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 434/0/0 | 92.941 s | K2(a)–(f) pass. K2 was written after the step code, so the required pre-code FAIL was not captured. |
| T013 | Inline `py -B -` legacy-equality probes (20k slice, full F012-S) | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 4/0/0 | see evidence | Streaming `profile.py` equals `build_data_profile` field for field on both datasets. |
| T014 | Inline `py -B -` 2,000,000-row `profile.py` measurement | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 1/0/0 | 244.839 s | sqlite3 temp key table; peak 100,200,448 B; no leftover key tables. Stop condition 4 resolved. |
| T015 | Inline equality probe; covered by the K2 run | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 1/0/0 | - | `dataModel` equals legacy on slice/full. |
| T016 | Covered by K2(c) in the K2 run | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 1/0/0 | - | Sample plan equals the independently recomputed plan. |
| T017 | Covered by the K2 run | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 1/0/0 | - | Scan/progress/cancel/restart pass. |
| T018 | Covered by the K2 run | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 1/0/0 | - | Scan endpoints pass K2. |
| T019 | `py tools/flow_check.py --through 2` | `T012-T019: stream step 2 scan, model, sample and K2 checks` | 434/0/0 | 92.941 s | K1–K2 pass. |
| T020 | `py tools/flow_check.py --through 3` (K3 written before the endpoint) | `T020: check the key-duplicate decision through HTTP` | 453/6/0 | 122.023 s | Exit 1 is required at this stage; K1–K2 fully PASS. |
| T021 | Inline HTTP probe; covered by the T022 run | `T021: accept the key-duplicate decision over HTTP` | probe 5/0/0 | see evidence | `sample/*` still 501; `largeDataV1` absent. |
| T022 | `py tools/flow_check.py --through 3` | `T022: record passing K1-K3 verification` | 459/0/0 | 112.296 s | Exit 0; K1–K3 all PASS. |
| T023 | `py tools/flow_check.py --through 4` (K4 written before the step-4 code) | `T023: check the sample write and sheet blocking through HTTP` | 463/1/3 | 134.201 s | Exit 1 is required at this stage; K1–K3 fully PASS; 3 Excel-only NOT RUN. |
| T024 | Import smoke `py -B -c "import pbip_assistant.sources.stream.{sample,scan}"` | `T024: write sample tables and the examples block as CSV` | 1/0/0 | - | Full verification arrives with T027 (the K4 run needs the endpoints). |
| T025 | Import smoke + covered by the T027 and P7M K4 runs | `T025: serve sample prepare, confirm and resample over HTTP`; `T025: build sample import packages on the server` | 1/0/0 | - | Three routes implemented; `lowered` applied when serving `scan/result`. Reopened for `/api/large/sample/import` (Quyết định D). |
| T026 | Import smoke + covered by the T027 K4 run | `T026: reject sample sheets as ingest sources` | 1/0/0 | - | Marker + contentHash rejection; split-commit procedure per NEXT-012US4. |
| T027 | `py tools/flow_check.py --through 4` | `T027: record passing K1-K4 verification` | 515/0/3 | 140.516 s | Exit 2 — NOT RUN without FAIL, the expected code for this stage; K1–K3 keep 459 PASS. |
| T028 | - | - | 0/0/1 | - | Chuyển sang feature 013 giai đoạn F (quyết định 15/12) — UI built once at the end of 013. |
| T029 | `py tools/flow_check.py --through 4` | `T029: clear large-flow state when the session closes` | 541/0/3 | 166.518 s | Session-close cleanup (L5) done: `_large_*` state dropped, prepared workspace closed; UI part (entry point, `largeDataV1`, static files) chuyển sang feature 013 giai đoạn F (quyết định 15/12). |
| T030 | - | - | 0/0/1 | - | Chuyển sang feature 013 giai đoạn F (quyết định 15/12). |
| T031 | - | - | 0/0/1 | - | Blocked: needs real Excel Desktop; owner must sideload `tools/excel_addin/manifest.xml` to `C:\AddinManifests` and restart the coordinator |
| T032 | - | - | 0/0/1 | - | Blocked: needs real Excel Desktop (same prerequisites as T031) |
| T033 | `py tools/flow_check.py --through 4 --scale large` | `T033: measure the large-scale K1-K4 run` | 493/0/3 | 3013.797 s | K1–K4 on `F012-L` PASS, exit 2; passA 472.6 s / peak 3.0 GiB (see T033 evidence); import 3,263,127 B. |
| T034 | - | - | 0/0/1 | - | Chuyển sang feature 013 giai đoạn F (quyết định 15/12). |

## Execution choices (T001-T003)

- User scope overrides workflow-generated ledgers, extra plan files, worktrees and unit tests. Work proceeds in the current feature checkout; only the three authorized files are edited. `acceptance.md` is the sole ledger. No product code is changed.
- T001's inline verification asserts the six table headings and exactly one row for every ID from T001 to T034; output: `PASS acceptance columns=6 task_rows=34 elapsed=0.000366s`.
- Contract does not specify fixture seed or cell contents: seed defaults to 12 and shifts customer/product/quantity cycles. Keys, labels, repeated order IDs, date values, decimal prices and blank notes are synthetic deterministic choices. Dates use an unambiguous day 15. CSV: UTF-8 BOM, comma, LF. XLSX: one San_pham sheet, inline strings, fixed ZIP metadata, no compression. All cells are strings for the specified JSON weight.
- Large error counts are scaled by 25 with sales: 900 identical, 300 conflicting duplicates, 3,000 blank customer codes, 1,800,000 ISO / 200,000 US dates; still 30 channels. Customer region cumulative boundaries scale by 40,000/30,000 with integer floors (12,000 / 1,600 / 1,066 / 10,667 / 14,667). The contract specifies only the same error types for large.
- `expected.json` has no prescribed wire schema; local schemaVersion 1 uses tables (rows, header, distinct nonblank values, blanks, exact JSON weights, totals, duplicateKeys/dateFormats/regions), relationships (matched/total), files (sha256/bytes/reading), and the four assertions. Empty cells are counted separately from distinct values.
- Generator refuses existing output names, so repeatability is checked in two fresh temporary directories. No user sources/workbooks are used.

## T002 evidence

Commands: `py tools/make_f012.py --scale small --out <temporary>/first` and the same command with `<temporary>/second`; default seed on both. Absolute temporary paths are deliberately not logged. Both exit 0; elapsed 3.191s / 2.376s. Both stdout streams are identical:

```text
PASS sales_and_customers_above_full_limit
PASS products_below_full_limit
PASS all_sales_sku_match
PASS only_transaction_near_key
PASS ban_hang.csv sha256=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS khach_hang.csv sha256=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS san_pham.xlsx sha256=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
fixture=small seed=12 pass=7 fail=0
```

Inline `py -B -` compares `Path.read_bytes()` of all four corresponding outputs:

```text
PASS byte_equal ban_hang.csv
PASS byte_equal khach_hang.csv
PASS byte_equal san_pham.xlsx
PASS byte_equal expected.json
```

Inline `py -B -` reads CSV using csv.reader and XLSX using zipfile/ElementTree, recalculates counts, full json.dumps weight, distinct nonblank counts, Decimal totals and duplicate row comparisons against earlier transaction IDs (exit 0):

```text
PASS reread ban_hang rows weight distinct totals
PASS reread khach_hang rows weight distinct totals
PASS reread san_pham rows weight distinct totals
PASS reread duplicates identical=36 conflicting=12
elapsed=3.133s
```

Additional command: `py tools/make_f012.py --scale large --out <temporary>`; exit 0, elapsed 82.139s. This validates generator support, not research B3/B4/B7 performance measurements (T006/T014/T032 remain Not run).

```text
PASS sales_and_customers_above_full_limit
PASS products_below_full_limit
PASS all_sales_sku_match
PASS only_transaction_near_key
PASS ban_hang.csv sha256=4aaad9e52b8751ed3d2bbed82c503c23ef8dbcf7b552b58b55cd9d82bb58eb40
PASS khach_hang.csv sha256=30b7c8a4534fe668042b26c020f8e9a607b48caeb0edf4b6da2bddd54d110611
PASS san_pham.xlsx sha256=cf72d694a47dba393cf8b8daa0d5cc9971c4f90debf1926db1f1ed35b48a2444
fixture=large seed=12 pass=7 fail=0
```

## T003 evidence

Command: `py tools/flow_check.py --through 1`; exit 1. Verbatim stdout:

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
FAIL K1.select.available expected=200 actual=404
NOT RUN K1.behavior reason=full K1 assertions belong to T009; T003 is the harness only
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=8 fail=1 not_run=1 elapsed=2.869s
```

- T003 is a skeleton: only K1 endpoint availability is probed. K1 behavioral assertions are explicitly NOT RUN, reserved for T009. K2-K4 are placeholders, not implementations of T012/T020/T023. No previously passing level regressed; the initial FAIL is explicitly required by T003/checkpoint, not a stop-condition regression.
- Uses create_server(port=0) in this process, its own session and temp workspace manager, real loopback HTTP and bootstrap token. Folder authority is established via the existing session-bound remember_picked_folder; it does not open a native folder picker. External runners are disabled. Session TTL/locks/limits are unchanged.
- The contract does not specify exit code for NOT RUN without FAIL: chosen 2 (incomplete); FAIL returns 1; only all-pass returns 0. HTTP request/response bodies and exception messages are never printed. Coordinator emits its existing method/endpoint log lines.
- Finalization stops the server before hash verification to avoid late writes, closes runtime resources, checks every source against persisted expected.json, then removes its owned temporary directory. Cleanup failures count as FAIL.
- Additional verification: inline `py -B -` imported all 147 pbip_assistant modules (PASS, 1.229s), parsed both tool ASTs and rejected forbidden stream imports (2 PASS). `py -B -m pbip_assistant --help`, `py -B -m pbip_assistant.webapp --help` and targeted `git diff --check` exited 0.
- Live Excel/manual workbook journey: Not run; no Excel/product behavior is changed or claimed. Large cumulative K1-K4 qualification (T033): Not run. No tests/ directory or unit tests were created.

Final static independent review: no important code findings. The reviewer found shell-stdin encoding had replaced Unicode headings in acceptance.md; repaired using explicit Unicode escapes and verified below. Initial T001 table check compared the same corrupted literal, so it did not detect this presentation defect. T003 pending row was filled before completion. Review was read-only; behavioral evidence above remains the actual command runs.

Final inline `py -B -` table verification output (exit 0):

```text
FAIL acceptance Unicode headings before correction
PASS acceptance Unicode headings and 34 unique task rows elapsed=0.001700s
```

This was a documentation-encoding correction within the allowed acceptance file, not a previously passing K level regression. No task stop condition was triggered.

## T004 continuation evidence

Scope: only taskpane.js and this ledger. Uses executing-plans/systematic-debugging; existing approved plan retained. Keeps friendly error.message, attaches the original error.path/error.detail and logs only action/code/path/detail for INVALID_REQUEST (no body, token or cells). Inspected preparation INVALID_REQUEST producers: fixed messages and schema/field paths.

Command: inline `py -B -` creates five two-row CSVs (sales, customers, products, orders, stock), a private temporary runtime and coordinator, a synthetic attachment fingerprint/native identity, then invokes the same HTTP actions as preparation_bridge. Native folder picker is substituted with the owned synthetic folder; no Excel workbook is opened. This is HTTP evidence only. Verbatim output:

```text
[excel-addin] GET /api/bootstrap
bootstrap status=200
[excel-addin] POST /api/preparation/pick-folder
pick-folder status=200
[excel-addin] POST /api/preparation/browse-picked
browse-picked status=200
[excel-addin] POST /api/preparation/attach
attach status=200
[excel-addin] POST /api/preparation/inventory
inventory status=200
[excel-addin] POST /api/preparation/review-import
review-import status=200
[excel-addin] POST /api/preparation/packages
packages status=200
PASS source hashes unchanged=5 coordinator stopped=True
PASS temporary directory removed=True
elapsed=1.446s
```

`node --check pbip_assistant/excel_addin/taskpane.js`: exit 0, no output. Inline Node extracts the real preparationPost function and replays a synthetic INVALID_REQUEST response; it verifies friendly message plus exact code/path/detail and one console record:

```text
PASS taskpane diagnostic retains friendly message, code, path, detail; one bounded console record
```

Counts: seven HTTP statuses, source/cleanup verification grouped as one, JS syntax, diagnostic replay = 10 PASS. Original reported rejection NOT RUN (not reproduced by the specified synthetic journey; no actual failing request was provided). Live Excel success/recovery NOT RUN. No server bug is claimed or fixed. T004's diagnostic change is complete; original incident root cause remains unresolved. T005-T008 are independent foundational work and do not rely on claiming the incident fixed.

## T005 evidence

Before implementation: `py -B -c "import pbip_assistant.sources.stream.reader"` exited 1 with `ModuleNotFoundError: No module named 'pbip_assistant.sources.stream'`. After implementation the same import exits 0.

Inline `py -B -`: generate F012-S using make_f012, independently compare streamed header/count/Decimal totals to expected.json and final SHA-256, require monotonic bytes_read; exercise ambiguous delimiters and decoding corruption in logical record 3. Output:

```text
PASS ban_hang.csv rows=80000 totals=matched hash=unchanged bytesRead=7024471
PASS khach_hang.csv rows=30000 totals=matched hash=unchanged bytesRead=1982256
PASS san_pham.xlsx rows=40 totals=matched hash=unchanged bytesRead=14052
PASS ambiguous delimiter candidates=2
PASS late decode code=LD_DECODE_FAILED row=3
elapsed=10.482s
```

Inline `py -B -`: create a synthetic XLSX with header plus 100001 data rows using make_f012.write_xlsx and consume the stream:

```text
PASS xlsx data_rows=100001 legacy_limit_unchanged=True
elapsed=2.137s
```

Inline `py -B -`: CR-only CSV, quoted multiline CRLF values and UTF-16 CSV (count and exact multiline content; no values logged):

```text
PASS CR, CRLF quoted multiline, UTF16 rows preserved
```

API choices absent from task: iter_rows returns a closeable iterator yielding header then rows, exposing bytes_read, row_number and shared_strings_bytes; XLSX cells retain existing _cell_value types, absent cells are None. CSV width mismatch blocks. detect_reading returns CSV encoding/delimiter/headerRow/candidates or XLSX sheets/sheet/headerRow; unresolved choices are None. Callers stopping early must close. Byte progress counts physical reads (including ZIP metadata rereads); it is not elapsed progress or a row estimate. File selection's aggregate 1 GiB check belongs to T010; this module exposes the constant and enforces each file bound.

Safety: rejects source reparse points, encrypted/duplicate ZIP members, malformed XML and missing formula caches without exposing absolute paths or values. Metadata parts have a 16 MiB bound; shared strings have a provisional 512 MiB expanded-byte bound to be measured/replaced by T006. Worksheet XML rows are cleared after consumption; shared strings remain in memory per B3. No product schemas/contracts were modified. No live Excel claim.

## T006 evidence

Inline `py -B -` builds a ZIP_STORED XLSX in a fresh temporary folder: 500000 distinct 80-character shared strings, then 8 shared-string cells per data row until the archive reaches 150000000 bytes. Header has eight columns. The generator independently records the expected rows and SST bytes; a separate fresh Python process consumes iter_rows and asserts every row has eight cells, the total matches and SHA-256 is unchanged. No workbook/Excel process is opened.

First measurement attempt failed in the measurement helper before consuming the reader: ctypes GetProcessMemoryInfo lacked HANDLE argtypes on 64-bit Windows. Exact output:

```text
GENERATED bytes=150000468 rows=317812 columns=8 sharedStringsBytes=48000077 strings=500000
Traceback (most recent call last):
  File "<stdin>", line 16, in <module>
  File "<stdin>", line 12, in memory
ctypes.ArgumentError: argument 1: OverflowError: int too long to convert
```

Corrected the inline helper's GetProcessMemoryInfo argtypes to HANDLE, POINTER(PROCESS_MEMORY_COUNTERS), DWORD, restype BOOL; GetCurrentProcess restype HANDLE. Fresh `py -B -` measurement output:

```text
PROGRESS rows=100000
PROGRESS rows=200000
PROGRESS rows=300000
PASS {"baselineWorkingSetBytes": 23703552, "bytes": 150000468, "columns": 8, "elapsedSeconds": 28.116, "peakWorkingSetBytes": 92254208, "rows": 317812, "sha256": "e8cc90c8ab649bca75cd043b008781b712c7e28fd071f583e28aaaef26a40853", "sharedStringsBytes": 48000077}
```

Choose a 48 MiB expanded sharedStrings.xml bound (50,331,648 bytes), close to the measured 48,000,077-byte part. It is a conservative input bound, not a universal RSS guarantee; string lengths/Unicode distribution affect memory. Record in research B3 and reader.py only. B3 had no fixed performance target; this measurement does not contradict its in-memory SST design. B4/B7 measurements remain outside this batch.

After changing the constant, inline `py -B -` opens the measured SST and reads the header, then closes early; a separate synthetic compressed ZIP declares an actual SST of bound+1 bytes and is rejected before parsing:

```text
PASS measured SST accepted bound=50331648 elapsed=2.343s
PASS oversized expanded SST rejected before XML parsing code=LD_SOURCE_LIMIT row=0
```

Original 150 MB fixture is retained in the owned system temporary folder for reproducibility; no private path is logged. research.md already existed untracked and is added as part of its explicitly authorized T006 update, preserving its other content.

## T007 evidence

Before implementation `py -B -c "import pbip_assistant.coordinator.jobs"` exited 1 (ModuleNotFoundError). Registry implementation is confined to coordinator/jobs.py. It obtains SessionJob before dispatch, owns progress/state under a lock and releases the lease only after worker completion. Cancelled/failed jobs cannot return results. One unfinished worker per session remains enforced even after a cancel request. Worker errors expose only allowlisted code, safe fileName and nonnegative rowNumber. Session close marks jobs for cancellation and discards results; it never joins itself or calls session callbacks while holding the registry lock.

Inline `py -B -` exercises real SessionManager + JobRegistry with event-controlled synthetic workers: busy rejection, progress at 5000 rows, cancellation, partial result denial, successful restart, failure sanitization, closing while pinned and replacement session after worker exit. First attempt passed the first three groups but expected SESSION_BUSY; actual existing runtime raises `COORDINATOR_BUSY` at path `session`. This was an incorrect harness expectation, not a product defect or a passing K-level regression. Corrected expectation only; complete rerun output:

```text
PASS busy + progress + cancellation + partial-result guard + lease release
PASS restart after cancellation -> done result
PASS failure diagnostic closed and result discarded
PASS session close cancels + pins until worker exit + clears results + fresh session
elapsed=0.014s
```

API choices: start(token, worker, kind='scan') returns opaque job ID; worker receives JobContext.update/check_cancelled; status/result/cancel authenticate and bind to the owning session. Error keys are code/fileName/rowNumber. Worker checkpoint frequency (every 5000 rows) belongs to T017; this registry supplies cancellation checks without inventing row reads. close_session is nonblocking; process close requests cancellation and waits at most one second per worker, retaining the lease for an uncooperative worker. No Excel/Codex slots, TTL modifications or unit-test files.

## T008 evidence (continuation 2026-12-12)

Only endpoints/large.py and server.py implement T008; this ledger records evidence. Added exactly ten step 1-4 routes, all using an authenticated bounded JSON request and standard 501 NOT_IMPLEMENTED error envelope. JobRegistry belongs to the app; session invalidation clears jobs, explicit /api/session/close also requests cancellation before closing the pinned session, and app close shuts down the registry. No largeDataV1 capability is advertised. Preparation detach/TTL retain SessionManager's existing deferred invalidation until pinned work exits; no owner lock or TTL was changed.

Command: inline `py -B -` with fresh temporary coordinator, disabled external runners, HTTP bootstrap token, each route, missing-token request, a cancellable synthetic registry job and HTTP session close followed by fresh bootstrap. Output:

```text
[excel-addin] GET /api/bootstrap
PASS bootstrap no largeDataV1
[excel-addin] POST /api/large/select
PASS /api/large/select status=501
[excel-addin] POST /api/large/reading
PASS /api/large/reading status=501
[excel-addin] POST /api/large/scan/start
PASS /api/large/scan/start status=501
[excel-addin] POST /api/large/scan/status
PASS /api/large/scan/status status=501
[excel-addin] POST /api/large/scan/cancel
PASS /api/large/scan/cancel status=501
[excel-addin] POST /api/large/scan/result
PASS /api/large/scan/result status=501
[excel-addin] POST /api/large/duplicate-decision
PASS /api/large/duplicate-decision status=501
[excel-addin] POST /api/large/sample/prepare
PASS /api/large/sample/prepare status=501
[excel-addin] POST /api/large/sample/confirm
PASS /api/large/sample/confirm status=501
[excel-addin] POST /api/large/sample/resample
PASS /api/large/sample/resample status=501
[excel-addin] POST /api/large/select
PASS unauthenticated request rejected=403
[excel-addin] POST /api/session/close
[excel-addin] GET /api/bootstrap
PASS HTTP close cancels worker, clears registry, releases pin, permits fresh session
PASS coordinator and owned temporary directory closed
elapsed=0.671s
```

`py -B -c "import pbip_assistant.sources.stream.reader, pbip_assistant.coordinator.jobs"`: exit 0, no output.

`py tools/flow_check.py --through 1`: exit 1, expected until T009/T010; the pre-T008 run had the same eight PASS and initial FAIL with actual=404 (2.856s), now actual=501. No previously passing K level regressed. Verbatim output:

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
FAIL K1.select.available expected=200 actual=501
NOT RUN K1.behavior reason=full K1 assertions belong to T009; T003 is the harness only
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=8 fail=1 not_run=1 elapsed=6.713s
```

Final verification: inline import smoke `PASS import_smoke modules=151 elapsed=1.531s`; CLI and webapp `--help`, `node --check pbip_assistant/excel_addin/taskpane.js`, scoped `git diff --check` all exit 0. Live Excel remains Not run. No T009 or later work implemented. Earlier user modifications to server.py must remain unstaged and outside the T008 commit.

## STOP before T008 commit - 2026-12-12

Independent read-only final review found two significant issues, both reproduced by the implementer. Task stop condition 2 applies: fixes require earlier-task files (T005 reader.py and T007 jobs.py), outside T008's allowed implementation files. No contract was changed and the unfinished T008 work is NOT committed. T004-T007 commits remain in history; T005 and T007 are not qualified as complete after this review. The newly reproduced failures are not K1 regressions; K1 has never passed.

Question for the user: May we reopen T005 and T007 to correct the two findings, consolidate each correction into its task commit to retain one commit per task, rerun affected checks, and then finish T008?

### Reproduction 1: pending registration escapes session close

Command: the following program was piped to `py -B -` (no file created):

```python
from threading import Event, Thread
from pbip_assistant.coordinator.runtime import SessionManager
from pbip_assistant.coordinator.jobs import JobRegistry
sessions=SessionManager(); registry=JobRegistry(sessions); issued=sessions.bootstrap()
leased=Event(); resume=Event(); executed=Event(); finished=Event(); result={}
original=sessions.begin_job
def paused_begin(token):
    lease=original(token); leased.set(); assert resume.wait(3); return lease
sessions.begin_job=paused_begin
def start():
    try: result['jobId']=registry.start(issued.token,lambda ctx:executed.set())
    except Exception as exc: result['errorType']=type(exc).__name__
    finally: finished.set()
thread=Thread(target=start); thread.start(); assert leased.wait(3)
registry.close_session(issued.session.session_id); sessions.close(issued.token)
resume.set(); assert finished.wait(3); thread.join()
ran=executed.wait(1)
print(f'FAIL close_start_race expected_worker_started=False actual_worker_started={ran}')
print(f'OBSERVED start_returned_job_id={"jobId" in result}')
registry.close()
assert ran and 'jobId' in result
```

Verbatim output, process exit 0 confirms reproduction (not product PASS):

```text
FAIL close_start_race expected_worker_started=False actual_worker_started=True
OBSERVED start_returned_job_id=True
```

Cause: start obtains a SessionJob before registration; close_session returns early if the registry is empty, leaving no barrier for that pending start. Required fix: synchronize registration with a durable close barrier, preserving session pinning and avoiding owner-lock inversion.

### Reproduction 2: oversized XLSX cell retained before bound

Command: the following program was piped to `py -B -`; ZIP is in memory, no source/workbook written:

```python
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from pbip_assistant.sources.stream.reader import _rows_xml, MAIN, MAX_CELL_CHARS
payload=('<worksheet xmlns="'+MAIN+'"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>'+'x'*1048576+'</t></is></c></row></sheetData></worksheet>').encode()
buffer=BytesIO()
with ZipFile(buffer,'w',compression=ZIP_DEFLATED) as archive:
    archive.writestr('xl/worksheets/sheet1.xml',payload)
size=len(buffer.getvalue()); buffer.seek(0)
with ZipFile(buffer) as archive:
    rows=_rows_xml(archive,'xl/worksheets/sheet1.xml'); row=next(rows)
    retained=len(row.find('.//{'+MAIN+'}t').text); rows.close()
print(f'FAIL xlsx_preallocation_limit expected_max_chars={MAX_CELL_CHARS} actual_retained_chars={retained}')
print(f'OBSERVED compressed_zip_bytes={size}; no source files or workbook written')
assert retained>MAX_CELL_CHARS
```

Verbatim output, process exit 0 confirms reproduction:

```text
FAIL xlsx_preallocation_limit expected_max_chars=10000 actual_retained_chars=1048576
OBSERVED compressed_zip_bytes=1322; no source files or workbook written
```

Cause: _rows_xml retains the complete row subtree before _cell_value/_validate checks cell and column limits. detect_reading uses the same parser. Larger memory exhaustion is a risk inferred from this allocation behavior; no OOM was attempted. Required fix: enforce limits during parsing before retaining oversized cell/row content, then repeat affected reader and large-XLSX evidence.

No automatic fix, additional task, contract edit or T008 commit follows this stop. Working tree retains T008 server/endpoint changes plus this evidence. Existing unrelated staged/unstaged changes must remain untouched.

## Authorized reopen and completion - 2026-12-12

The user explicitly authorized reopening T005/T007, consolidating fixes into their respective commits and completing T008. This supersedes the STOP above; that section is retained as historical evidence. No contract change or T009 implementation is authorized or performed.

T005 correction: replace iterparse's whole-row materialization with a bounded-feed XMLParser target. Character-data callbacks check the 10000-character cell bound before passing text to TreeBuilder; start callbacks check the 512-column/cell bound. DTDs are rejected, nesting/markup are bounded and unfinished tokens are bounded between callbacks. Both detection and iteration use the guarded parser and carry only the file name in errors. No full worksheet tree is retained.

T007 correction: close_session records a durable closed-session ID even with no registered jobs. Finishing workers no longer erase that barrier. A pending start that already pinned its lease must fail at registration, release its lease and never invoke the worker. Session IDs are not reused; these small tombstones live for the registry's lifetime. Existing session TTL and pinning rules remain unchanged.

Inline `py -B -` reran the event-controlled race and compressed-cell/column reproductions, plus the exact valid cell boundary. Output:

```text
PASS close_start_race worker_started=False error=LD_JOB_UNKNOWN lease_released=True
PASS oversized rejected_during_parse=LD_SOURCE_LIMIT
PASS columns rejected_during_parse=LD_SOURCE_LIMIT
PASS exact_limit chars=10000 accepted
```

Inline `py -B -` reran F012-S against independently generated expected.json:

```text
PASS F012-S ban_hang.csv rows=80000 totals=matched hash=unchanged
PASS F012-S khach_hang.csv rows=30000 totals=matched hash=unchanged
PASS F012-S san_pham.xlsx rows=40 totals=matched hash=unchanged
```

Inline `py -B -` reran ten HTTP routes and registry success/recovery through a fresh coordinator. Summary lines (coordinator also printed each method/endpoint):

```text
PASS ten routes=501 capability=absent
PASS busy progress cancellation discarded result restart success
PASS HTTP close active worker cleanup new session
PASS runtime temporary cleanup
```

`py tools/flow_check.py --through 1` exit 1 is still expected: identical assertion output to the T008 run above, with final line `through=1 pass=8 fail=1 not_run=1 elapsed=15.246s`. Its sole FAIL remains `K1.select.available expected=200 actual=501`; full K1 is not implemented. Source hashes and cleanup remain PASS.

Final import smoke: `PASS import_smoke modules=151 elapsed=4.251s`. Node syntax and scoped git diff checks exit 0. Original T004 incident remains not reproduced; live Excel remains Not run. No unit tests or tests/ directory were added.

History consolidation uses an isolated Git index and commit trees, with compare-and-swap ref update. Existing T004 is retained, T005 includes its reader fix, T006 preserves the measured SST bound on that reader, T007 includes its lifecycle fix, and T008 includes only its own server delta, endpoint and ledger. A saved server baseline is transformed and compared to the working file to prove earlier user edits are excluded. Main-index unrelated staged changes are compared before and after.

## Final resumed evidence - 2026-12-13

The previous long-running measurement session and its temporary fixture disappeared after environment restart. Its unfinished large-reader run is NOT treated as a pass. The repository, fixes and prepared Git objects survived; current reader/jobs contents were compared byte-for-byte with those consolidated objects before reuse. Generated a fresh 150 MB synthetic fixture using the same streaming ZIP generator (500000 distinct 80-character shared strings, 8 columns, stop at 150000000 bytes), then read it with the corrected parser. The fixture generator and scan share this fresh Python process; reported peak working set covers that process, while elapsedSeconds measures the scan only. Generator uses bounded write buffers.

Command: inline `py -B -` (generator + iter_rows + Windows GetProcessMemoryInfo); exit 0. Exact output:

```text
GENERATED bytes=150000468 expectedRows=317812
PROGRESS rows=100000
PROGRESS rows=200000
PROGRESS rows=300000
PASS {"bytes": 150000468, "columns": 8, "elapsedSeconds": 27.062, "peakWorkingSetBytes": 97443840, "rows": 317812, "sha256": "ff5c7e2c27085c6d64f7b7ac07357952259d2cc6518f0a2d68c6c8fc51b71264", "sharedStringsBytes": 48000077}
```

SHA-256 was compared before and after reading this regenerated fixture. Its hash differs from the previous fixture because the benchmark ZIP generator uses current ZIP timestamps (F012's separate deterministic generator is unchanged). The new measurement supports keeping T006's 48 MiB SST bound; the older B3 measurement remains a historical observation, not a claim of identical runtime across revisions.

Final commands: `py -B -c "import pbip_assistant.sources.stream.reader, pbip_assistant.coordinator.jobs"` exits 0; `py tools/flow_check.py --through 1` exits 1 as expected. Verbatim final flow output:

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
FAIL K1.select.available expected=200 actual=501
NOT RUN K1.behavior reason=full K1 assertions belong to T009; T003 is the harness only
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=8 fail=1 not_run=1 elapsed=2.810s
```

Final T005 count: original 8 checks plus 3 parser boundary cases, 3 F012 rereads, 1 large reread. Final T007 count: original 4 lifecycle groups plus fixed race, repeated busy/cancel/restart group and HTTP session-close group. Review failures and mistaken/interrupted measurement attempts are retained above rather than erased. T008 remains the 501 foundation only. T004 original incident and live Excel remain unresolved/Not run as recorded; no claim of fixing that incident.

## T009–T011 evidence

T009 before endpoint implementation, exit 1:

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
FAIL K1.select.available expected=200 actual=501
FAIL K1.files expected=True actual=False
FAIL K1.questions.empty expected=True actual=False
FAIL K1.ready expected=True actual=False
FAIL K1.ban_hang.csv.encoding expected=True actual=False
FAIL K1.ban_hang.csv.delimiter expected=True actual=False
FAIL K1.khach_hang.csv.encoding expected=True actual=False
FAIL K1.khach_hang.csv.delimiter expected=True actual=False
[excel-addin] POST /api/large/select
FAIL K1.ambiguous expected=True actual=False
[excel-addin] POST /api/large/reading
FAIL K1.answer expected=True actual=False
[excel-addin] POST /api/large/select
FAIL K1.LD_SOURCE_OUTSIDE expected=True actual=False
[excel-addin] POST /api/large/select
FAIL K1.LD_SOURCE_UNSUPPORTED expected=True actual=False
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=8 fail=12 not_run=0 elapsed=2.716s
```

T010 decisions and verification

- Dispatch select/reading inside the existing shared stub handler so the existing route registration still applies to all ten routes.
- One current successful selection per coordinator, bound to authenticated session ID and picked root. Replacement bounds retained state. Read the preparation store's folder mapping under its existing lock and recheck after detection because the picker can change concurrently.
- Opaque random selection/question IDs prevent accidental reuse. File ID hashes a JSON pair of normalized relative path and stat stamp (size, mtime_ns, device, inode) to avoid disclosing paths while distinguishing replacements.
- Use the filename stem as tableName. Compare with casefold, keep the first spelling, and ask for a distinct name on subsequent collisions. For answers require trimmed nonempty names up to 255 characters, without controls, separators or colon, to keep names displayable.
- Reuse T005 CSV detection and populated-sheet discovery. A single sheet is selected automatically. Zero viable delimiters or populated sheets means unreadable. Expose the reader's headerRow for CSV and sheet for XLSX.
- Reject duplicate file items and malformed/stale answers with INVALID_REQUEST. Apply each answer batch atomically and allow partial batches so the client can answer remaining questions. Client errors return HTTP 400 with a field label and safe detail.
- Reuse the existing 512 KiB request bound. Validate relative path components, reject reparse points, check source size and cumulative bytes before detection and recheck stamp afterwards. Row/cell limits belong to row iteration in T005 since selection does not scan all data rows.
- HTTP K1: 20 PASS, exit 0 in 4.977s. Import smoke via py -B with pkgutil.walk_packages and importlib.import_module: PASS imports 151. Both `py -B -m pbip_assistant --help` and `py -B -m pbip_assistant.webapp --help` exited 0. `git diff --check HEAD~1 -- tools/flow_check.py pbip_assistant/coordinator/endpoints/large.py specs/012-large-data-sample-rules/acceptance.md` exited 0.
- Live Excel: Not run. US1 acceptance exercises the coordinator through local HTTP with synthetic sources.

T011 final run on 5a9bbce, exit 0:

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.select.available expected=200 actual=200
PASS K1.files expected=True actual=True
PASS K1.questions.empty expected=True actual=True
PASS K1.ready expected=True actual=True
PASS K1.ban_hang.csv.encoding expected=True actual=True
PASS K1.ban_hang.csv.delimiter expected=True actual=True
PASS K1.khach_hang.csv.encoding expected=True actual=True
PASS K1.khach_hang.csv.delimiter expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.ambiguous expected=True actual=True
[excel-addin] POST /api/large/reading
PASS K1.answer expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.LD_SOURCE_OUTSIDE expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.LD_SOURCE_UNSUPPORTED expected=True actual=True
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=20 fail=0 not_run=0 elapsed=7.396s
```

## T012–T019 evidence

T012 stopped before implementation under condition 2. K2(d) specifies exact equality except scanId. The response also contains actual per-run elapsedSeconds and peakMemoryBytes. Equality of those measurements cannot be guaranteed. No K2 comparison exception has been assumed, no contract edit or partial commit made.

Command: `rg -n 'elapsedSeconds|scanId.*giống hệt' specs/012-large-data-sample-rules/contracts/workflow-io.md | Select-Object -First 2`

```text
144:  "passA": {"elapsedSeconds": 0, "peakMemoryBytes": 0}
157:- Chạy hai lần: `scanId` khác nhau, mọi thứ còn lại giống hệt.
```

Baseline command: `py tools/flow_check.py --through 1`, exit 0.

```text
PASS fixture.assertions expected=4 actual=4
[excel-addin] GET /api/bootstrap
PASS bootstrap.status expected=200 actual=200
PASS bootstrap.token_present expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.select.available expected=200 actual=200
PASS K1.files expected=True actual=True
PASS K1.questions.empty expected=True actual=True
PASS K1.ready expected=True actual=True
PASS K1.ban_hang.csv.encoding expected=True actual=True
PASS K1.ban_hang.csv.delimiter expected=True actual=True
PASS K1.khach_hang.csv.encoding expected=True actual=True
PASS K1.khach_hang.csv.delimiter expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.ambiguous expected=True actual=True
[excel-addin] POST /api/large/reading
PASS K1.answer expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.LD_SOURCE_OUTSIDE expected=True actual=True
[excel-addin] POST /api/large/select
PASS K1.LD_SOURCE_UNSUPPORTED expected=True actual=True
PASS coordinator.stopped expected=False actual=False
PASS source.unchanged.ban_hang.csv expected=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2 actual=bd23501cc682e1f2df75d7572f45c9a8ab1c34e243ef9b6978964cee58567fa2
PASS source.unchanged.khach_hang.csv expected=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d actual=90accda29c331d2794181cba090872c57a3f9ed0e6aa8ce3116335c68b14e64d
PASS source.unchanged.san_pham.xlsx expected=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899 actual=66af9fc2516459775e47d6b368be11abdb686b1b20764400b05bb4f8f4975899
PASS temporary.removed expected=False actual=False
through=1 pass=20 fail=0 not_run=0 elapsed=9.512s
```

Decision requested: May K2(d) exclude only passA.elapsedSeconds and passA.peakMemoryBytes from equality, still require real measurements on both runs and record both, while requiring different scanIds and exact equality for every remaining field? K2, T014 benchmark, live Excel and large K1-K2 qualification were not run.

### K2(d) decision — 2026-12-13

The owner approved different scanIds and separate per-run assertions for finite positive elapsedSeconds and positive integer peakMemoryBytes. Compare every remaining field exactly, including additional fields within passA. Stop if another field varies.

Before:

- Chạy hai lần: `scanId` khác nhau, mọi thứ còn lại giống hệt.

After:

- Chạy hai lần: `scanId` khác nhau; `passA.elapsedSeconds` và `passA.peakMemoryBytes` là số đo của từng lần, phải có và lớn hơn 0 nhưng được phép khác nhau; mọi thứ còn lại giống hệt.

### T012 stop on K2(a) — 2026-12-13

Condition 2. K2(a) requires the HTTP result to equal the existing profile field for field. The execution instructions prohibit returning source cell values except for exampleRows and the sample. The existing profile returns verbatim cell strings in columns[].top[].value and in non-null min/max. Its findings[].examples can also contain cell text. Redacting these fields would change the profile and its hash. The following local probe used the first 20,000 sales rows and printed counts and booleans only.

```powershell
@'
import csv, sys, tempfile
from itertools import islice
from pathlib import Path
sys.path.insert(0, "tools")
from make_f012 import generate
from pbip_assistant.sources.assistant_data_profile import build_data_profile
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    generate(root, "small")
    with (root / "ban_hang.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        rows = list(islice(reader, 20000))
    table = dict(id="tbl_sales", name="ban_hang", header=header, rows=rows)
    profile = build_data_profile([table], snapshot_hash="local-probe")
    columns = profile["tables"][0]["columns"]
    col = next(c for c in columns if c["name"] == "Kenh_ban")
    values = {r[header.index("Kenh_ban")] for r in rows}
    print("rows =", len(rows))
    print("Kenh_ban.top entries =", len(col["top"]))
    print("all top.value entries equal source cells =", all(e["value"] in values for e in col["top"]))
    print("columns returning non-null min/max =", sum(c["min"] is not None or c["max"] is not None for c in columns))
'@ | py -B -
```

Output (exit 0):

```text
rows = 20000
Kenh_ban.top entries = 5
all top.value entries equal source cells = True
columns returning non-null min/max = 3
```

Decision requested: May the authenticated local scan/result response return the exact legacy dataProfile/dataModel, including source values required by those schemas, with logs and errors still value-free? Otherwise K2(a) needs an explicit redaction contract and hash semantics. No K2 implementation or partial commit. T013–T019, including the T014 benchmark, remain pending this decision. Live Excel and large-scale K1–K2 are outside this batch.

### K2(a) decision — 2026-12-13

Chốt (đã được chủ repo phê duyệt). Phản hồi 200 của `POST /api/large/scan/result` cho phiên cục bộ đã xác thực trả `dataProfile` và `dataModel` đúng schema 006/007, gồm cả các giá trị ô mà schema đó yêu cầu: `columns[].top[].value`, `min`, `max` và `examples` trong `findings`. Không che, không đổi cách cắt ngắn; dùng đúng giới hạn độ dài và số lượng của bộ đo hiện có; `profileHash` và `dataModelHash` tính như bộ đo hiện có. Đây không phải đường gửi dữ liệu mới: luồng nhập đầy đủ hiện có đã trả các trường này cho task pane.

Phạm vi của lệnh "không trả về giá trị ô" từ nay chỉ áp cho: log của coordinator, mọi phản hồi lỗi, `scan/status`, `scan/cancel`, trường `error` của việc nền, output của `tools/flow_check.py` và nội dung `acceptance.md`. Những chỗ này tuyệt đối không có giá trị ô và không có đường dẫn tuyệt đối.

Ngoại lệ chỉ gồm: `dataProfile`, `dataModel` theo 006/007; `exampleRows` của `duplicateKeys` (là số dòng, không phải nội dung dòng, đúng như ví dụ trong hợp đồng); và mẫu ở bước 4. Không thêm trường mới nào mang giá trị ô vào `scan/result`. Nếu thấy cần thì dừng và hỏi.

Không gửi bất kỳ phần nào của `scan/result` ra ngoài máy (Codex, mạng). Đợt này không có lệnh gọi AI nào.

K2(a) so từng trường, kể cả các trường mang giá trị, nhưng `flow_check.py` chỉ in tên trường và kết quả đúng/sai, không in giá trị mong đợi hay giá trị nhận được của các trường đó. Thêm một khẳng định K2: phản hồi của `scan/status` và của một lỗi (ví dụ `LD_JOB_NOT_DONE`) không chứa giá trị nào của cột `Kenh_ban` hay `Ten_khach` trong fixture.

Hợp đồng và `tasks.md` không bị sửa cho quyết định này. Mục dừng phía trên được giữ nguyên làm bằng chứng lịch sử.

## T012–T019 implementation evidence — 2026-12-13

Scope: `pbip_assistant/sources/stream/{profile,model,sample,scan}.py`, the scan routes in `pbip_assistant/coordinator/endpoints/large.py`, and K2 in `tools/flow_check.py`. `contracts/` and `tasks.md` were not edited. The two `tools/` files do not import `pbip_assistant.sources.stream`.

`profile.py` keeps only counters, bounded example indexes, a 200-row head for the existing rule probes and 64-bit hashes. `model.py` mirrors `build_data_model` from those counters. `sample.py` implements the contract's key normalisation, `u`, JSON weight, 2 MiB budget, 25% full threshold and threshold ladder. `scan.py` reads each file once for measurement, checks the stamp before and after, hashes each file once after the pass for `sourceSetHash`/`LD_SOURCE_CHANGED`, publishes progress every 5,000 rows and checks cancellation.

### T013 equality evidence

Inline `py -B -` compared the streaming `build_data_profile`/`build_data_model` with the existing `build_data_profile`/`build_data_model` on (a) the first 20,000 `ban_hang` rows and (b) the full `F012-S` three-table set (legacy `cell_budget` raised so the legacy path measures the same full scope). Every field matched, including `top[].value`, `min`, `max`, findings examples, `profileHash` and `dataModelHash`. The only difference in (b) was the deliberately raised legacy `cellBudget`; the streaming profile keeps `cellBudget=400000` with `scope="full"`. Output: `slice diffs 0`, `full model diffs 0`, hashes equal. No cell values were printed.

### T012/T019 K2 evidence

Command: `py tools/flow_check.py --through 2`; exit 0. Verbatim final line:

```text
through=2 pass=434 fail=0 not_run=0 elapsed=103.746s
```

Key assertions (the K2(a) field-by-field lines are 355 `PASS K2.a.dataProfile…`/`K2.a.dataModel…` path lines; values are never printed):

```text
PASS K2.a.sourceSetHash expected=sha256:32a9333fb5a62f3dbdc4537e91e182030ce6bcc2032bb8bc48f6b2cf2e9e1104 actual=sha256:32a9333fb5a62f3dbdc4537e91e182030ce6bcc2032bb8bc48f6b2cf2e9e1104
PASS K2.a.scope expected=full actual=full
PASS K2.b.ban_hang.rows expected=80000 actual=80000
PASS K2.b.Ma_giao_dich.distinct expected=79952 actual=79952
PASS K2.b.Ma_khach.empty expected=120 actual=120
PASS K2.b.Kenh_ban.distinct expected=30 actual=30
PASS K2.b.duplicate.identical expected=36 actual=36
PASS K2.b.duplicate.conflicting expected=12 actual=12
PASS K2.b.Ngay.us_dates expected=8000 actual=8000
PASS K2.b.Ngay.iso_dates expected=72000 actual=72000
PASS K2.b.rel.Ma_khach.matched expected=79880 actual=79880
PASS K2.b.rel.SKU.matched expected=80000 actual=80000
PASS K2.b.status.value_free expected=0 actual=0
PASS K2.c.key expected=Ma_khach actual=Ma_khach
PASS K2.c.threshold expected=1/10 actual=1/10
PASS K2.c.ban_hang.rows expected=8325 actual=8325
PASS K2.c.khach_hang.rows expected=3118 actual=3118
PASS K2.d.scanId_different expected=True actual=True
PASS K2.d.other_fields_equal
PASS K2.e.cancel.state expected=cancelled actual=cancelled
PASS K2.e.result.code expected=LD_JOB_NOT_DONE actual=LD_JOB_NOT_DONE
PASS K2.e.error.value_free expected=0 actual=0
PASS K2.e.restart.state expected=done actual=done
PASS K2.f.status.under_1s expected=True actual=True
PASS K2.f.status.rows_read_non_decreasing expected=True actual=True
PASS K2.f.status.running_observed expected=True actual=True
```

The K2(a) comparison runs on a separate `k2a/ban_hang.csv` containing the first 20,000 data rows; the legacy oracle is built from the same file with `tableId = "tbl_" + sha256("ban_hang")[:12]` and `snapshotHash = sourceSetHash`, matching the streaming scan. K2(d) ran two full scans; only `scanId`, `passA.elapsedSeconds` and `passA.peakMemoryBytes` differed. K2(e) cancelled after `rowsRead > 10,000`, got `LD_JOB_NOT_DONE`, then restarted to `done`. The harness output contains no `Kênh …`/`Khách …` cell value and no absolute path (`grep -c` = 0 for all three checks).

Process note: K2 was written after the step code, so the required pre-code `FAIL` was not captured. This is recorded rather than claimed as a pass of that sub-step.

### T014 measurement and stop condition 4 — 2026-12-13

Command: `py tools/make_f012.py --scale large --out <temporary>`; then a fresh `py -B -` fed `ban_hang.csv` to `TableAccumulator` with `csv.reader` and measured the Windows process peak with `GetProcessMemoryInfo`. The temporary fixture was removed afterwards; its path is not recorded. Verbatim output:

```text
PROGRESS rows=250000 elapsed=40.2s
PROGRESS rows=500000 elapsed=73.1s
PROGRESS rows=750000 elapsed=102.5s
PROGRESS rows=1000000 elapsed=137.4s
PROGRESS rows=1250000 elapsed=169.5s
PROGRESS rows=1500000 elapsed=197.6s
PROGRESS rows=1750000 elapsed=232.1s
PROGRESS rows=2000000 elapsed=263.9s
MEASURED {"rows": 2000000, "expectedRows": 2000000, "elapsedSeconds": 263.879, "baselineWorkingSetBytes": 23433216, "peakWorkingSetBytes": 506433536, "distinct": {"Ma_giao_dich": 1998800, "Ma_khach": 40000}, "duplicateKeys": [{"table": "ban_hang", "columns": ["Ma_giao_dich"], "identicalRows": 900, "conflictingRows": 300, "exampleRows": [1998801, 1998802, 1998803]}]}
```

The row count and duplicate counts match `F012-L` (36×25 = 900 identical, 12×25 = 300 conflicting). **The peak working set is 506,433,536 bytes (~483 MiB), not the ~200 MB estimated in research B4.** This is stop condition 4: the measurement contradicts the B4 assumption, and T014 requires stopping and proposing a temporary-file approach before continuing.

Cause: the near-key dictionary `hash(key) → hash(row)` keeps about 2,000,000 entries, and the distinct-value counter keeps a second 2,000,000-entry 64-bit hash set for `Ma_giao_dich`. Both are in memory at once. The duplicate-key counts themselves are correct.

No T012–T019 commit was made. The working tree retains the implementation and this evidence. The decision needed before committing is: accept ~483 MiB for 2,000,000 rows (and the ~1.2 GiB extrapolation for the 5,000,000-row limit), or replace the in-memory near-key/distinct structures with the research B4 temporary-file fallback (or a compact open-addressing table) and re-measure T014. T015–T019 are implemented and covered by the passing K2 run, but are held behind this decision.

### T014 resolution — 2026-12-13

The owner chose the research B4 sqlite3 temporary-file fallback. `profile.py` now switches a near-key candidate column at 10,000 rows to a temp sqlite table `keys(key_hash, row_hash, row_number)` and appends key rows in 10,000-row batches. At finalize it creates one index, counts distinct keys, and runs one grouped query to split identical/conflicting duplicate rows and take the first 3 row ordinals. The separate 2M-entry distinct hash set is no longer kept for those columns. Temp tables store only 64-bit hashes and row numbers, are created under the system temp directory, and are closed and deleted in `TableAccumulator.close()` (also on cancel/error). No path is returned or logged.

Re-measurement (same method as the stop): 2,000,000 rows, `csv.reader` feeding `TableAccumulator`, Windows `GetProcessMemoryInfo`. Verbatim output:

```text
PROGRESS rows=500000 elapsed=64.3s
PROGRESS rows=1000000 elapsed=121.9s
PROGRESS rows=1500000 elapsed=181.6s
PROGRESS rows=2000000 elapsed=244.8s
MEASURED {"rows": 2000000, "expectedRows": 2000000, "elapsedSeconds": 244.839, "baselineWorkingSetBytes": 24297472, "peakWorkingSetBytes": 100200448, "leftoverKeyTables": 0, "distinct": {"Ma_giao_dich": 1998800, "Ma_khach": 40000}, "duplicateKeys": [{"table": "ban_hang", "columns": ["Ma_giao_dich"], "identicalRows": 900, "conflictingRows": 300, "exampleRows": [1998801, 1998802, 1998803]}]}
```

Peak working set is now 100,200,448 bytes (~95.6 MiB), below the ~200 MB B4 estimate. Row count, distinct counts, and duplicate counts still match `F012-L`. The historical 506,433,536-byte stop measurement above is retained as evidence.

Also re-ran the K1–K2 check after the sqlite change: `py tools/flow_check.py --through 2` exit 0, `through=2 pass=434 fail=0 not_run=0 elapsed=92.941s`; no `f012-key-*.sqlite` file remained. T013 equality was re-checked after the change: slice and full profile/model field diffs 0 (legacy `cellBudget` aside).

The bounded behaviours listed at the start of `profile.py` remain: `DQ_DUPLICATE_ROW` comes from the near-key table (exact for the fixtures); rule probes use the bounded 200-row head; a column whose final kind differs from its head kind is not probed; composite grain search keeps the legacy budget arithmetic but does not verify joint uniqueness from per-column counters when the budget does not cut; a relationship column that is not kept in exact-value mode cannot contribute an exact row match rate. These are documented in the module docstrings and did not change any K2 field.

## T015 reopen — wide keys and composite grain — 2026-12-14

Scope: `pbip_assistant/sources/stream/{profile,model,scan}.py`, K2(g)/(h) in `tools/flow_check.py`, and this ledger. `contracts/`, `tasks.md`, `reader.py`, `jobs.py`, `server.py` and the legacy measurement are not edited. No new private (`_`-prefixed) import from another module is added.

Two deviations from the step-2 contract were reopened here:

1. **Wide key columns.** `_target_keys` returned an empty set and `_count_matches` returned 0 once a column had switched from its exact value dictionary to the 64-bit hash set at `MAX_EXACT_VALUES = 50,000`, so a relationship on such a column was dropped silently (match rate 0).
2. **Composite grain.** `_find_grain` computed the legacy budget arithmetic and then returned `no_key_within_3` without testing any two- or three-column combination.

### Pre-fix evidence (checks written first)

Command: `py tools/flow_check.py --through 2`; exit 1. The two new groups are `K2.g` (a 60,000-code catalogue and a 70,000-row transaction table whose 500 non-matching rows are fixed by construction) and `K2.h` (a 300-row table whose only key is `Ma_don` + `Dong`). Expected values are computed inside `flow_check.py` from the generated rows; `K2.h` compares with the existing `find_grain` on the same rows. `tools/flow_check.py` does not import `pbip_assistant.sources.stream`.

```text
FAIL K2.g.rel.present expected=True actual=False
FAIL K2.g.rel.status expected=measured actual=None
FAIL K2.g.rel.matched expected=69500 actual=None
FAIL K2.g.rel.total expected=70000 actual=None
FAIL K2.g.rel.matchRate expected=0.993 actual=None
FAIL K2.h.grain.keys expected=['Ma_don', 'Dong'] actual=[]
FAIL K2.h.grain.confidence expected=high actual=unknown
FAIL K2.h.grain.reason expected=found actual=no_key_within_3
through=2 pass=438 fail=8 not_run=0 elapsed=85.971s
```

Every pre-existing assertion still passed (`pass=438` is the 434 baseline plus the four `K2.g.started/state` and `K2.h.started/state` lines that already pass before the fix).

### Fix — 2026-12-14

1. **`profile.py` — bounded value counts.** Past `MAX_EXACT_VALUES = 50,000` distinct values the exact dictionary is replaced by a temp sqlite table `counts(hash INTEGER PRIMARY KEY, n INTEGER)`, created with the same pragmas as the existing near-key table (`journal_mode=OFF`, `synchronous=OFF`, `cache_size=-8192`). The 50,001 values already counted are inserted in one batch; later values are appended every 10,000 rows with `INSERT … ON CONFLICT(hash) DO UPDATE SET n = n + excluded.n`. Only a 64-bit hash and a count are stored; the value set is no longer kept in RAM past the switch. `distinct` reads `COUNT(*)`, `iter_counts()` yields `(hash, count)` from the dictionary or the table, and `value_index()` gives exact membership (a set of at most 50,000 hashes, or `SELECT 1 FROM counts WHERE hash = ?`). The table is closed and unlinked in `ColumnAccumulator.close()`, which `scan()`'s `finally` reaches on success, cancellation and error.
2. **`model.py` — full-set relationship measurement.** `_target_keys` now returns the target column's `ValueIndex` and `_count_matches` sums the source column's counts whose hash is in that index, so both sides stay exact past the 50,000 switch and a wide key is no longer dropped.
3. **`model.py` — composite grain.** The legacy budget arithmetic is unchanged (same `comb(len(candidates), level) * measured * level` cost, same per-level cut, same header order). When a level is within budget the combinations are now really checked: `scan.py` sets `accumulator.reopen` to one extra bounded pass over that file through `iter_rows`, which re-checks the file stamp afterwards and raises `LD_SOURCE_CHANGED`. Composite 64-bit hashes go into a temp sqlite table `seen(combo, key)`, combos are eliminated every 5,000 rows, and the file is unlinked in `finally`. `no_key_within_3` is therefore only returned after every combination inside the budget was tested.
4. **Relationship budget decision.** `RELATIONSHIP_EVALUATION_BUDGET` no longer cuts in the stream: contract step 2 item 3 requires the rate on every row, and an `unmeasured` entry would contradict it, so the parameter was removed from the stream `build_data_model`. K2(a) is unaffected and still equal field for field: the 20,000-row slice is a single table and produces no relationship candidate at all, and on the full `F012-S` the two candidates cost 80,000 each (160,000) against a 5,000,000 budget, so the legacy path never emits `unmeasured` on any fixture. No fixture reaches the old cut; on a source set large enough to exceed it the stream now measures instead of marking, which is a deliberate deviation from the legacy measurement, recorded here rather than silent.
5. **`large.py`.** `scan/start` now compares the session's picked folder with the folder of the saved selection (as `reading` already does) and refuses with `INVALID_REQUEST` when they differ.
6. No new private (`_`-prefixed) import from another module. Private imports kept unchanged, listed for the owner's later decision: `profile.py` ← `assistant_data_profile.{_finding, _finding_sort_key, _rate}` and `assistant_data_rules.{_at_least_ninety_five, _date_value, _finding as _rule_finding, _product_candidates, _product_holds, _product_values}`; `model.py` ← `assistant_data_model.{_DATETIME_TEXT_FIX, _DATE_UNPROVEN_FIX, _FIXES, _LEVELS, _MISSING_CODE_FIX, _grain, _identifier_name, _new_warning, _rate, _source_columns, _summary}`; `scan.py` ← `assistant_ingest._cell_text`. `large.py` imports no private name; it already read `store._lock` / `store._picked_folders` and keeps doing so.

### Post-fix evidence

Command: `py tools/flow_check.py --through 2`; exit 0. Verbatim new lines and summary:

```text
PASS K2.g.started expected=True actual=True
PASS K2.g.state expected=done actual=done
PASS K2.g.rel.present expected=True actual=True
PASS K2.g.rel.status expected=measured actual=measured
PASS K2.g.rel.matched expected=69500 actual=69500
PASS K2.g.rel.total expected=70000 actual=70000
PASS K2.g.rel.matchRate expected=0.993 actual=0.993
PASS K2.h.started expected=True actual=True
PASS K2.h.state expected=done actual=done
PASS K2.h.grain.keys expected=['Ma_don', 'Dong'] actual=['Ma_don', 'Dong']
PASS K2.h.grain.confidence expected=high actual=high
PASS K2.h.grain.reason expected=found actual=found
through=2 pass=446 fail=0 not_run=0 elapsed=86.882s
```

`pass=446` is the 434 baseline plus the 12 new assertions; all 359 `K2.a` field lines still pass, so `dataProfile`/`dataModel` remain field-for-field equal to the legacy measurement on the 20,000-row slice.

Inline probe (not part of `flow_check.py`), same coordinator setup as the harness: a 240-row XLSX with no single unique column returns `grain.keys = ["Ma_don", "Dong"]`, equal to `find_grain` on the same rows (exercises the reopen path through the XLSX stream); after `remember_picked_folder` is pointed at another directory, `scan/start` on the previous selection is refused with `INVALID_REQUEST`. Output: `PASS probe.select`, `PASS probe.scan.done`, `PASS probe.xlsx.grain`, `PASS probe.folder.guard`.

### T014 re-measurement after the fix

Same method as T014: `py tools/make_f012.py --scale large --out <temporary>`; a fresh `py -B -` fed `ban_hang.csv` to `TableAccumulator` through `csv.reader` and read the Windows process peak with `GetProcessMemoryInfo`. The temporary fixture was removed afterwards; its path is not recorded. Verbatim:

```text
MEASURED {"rows": 2000000, "expectedRows": 2000000, "elapsedSeconds": 276.629, "baselineWorkingSetBytes": 24236032, "peakWorkingSetBytes": 84045824, "leftoverKeyTables": 0, "distinct": {"Ma_giao_dich": 1998800, "Ma_khach": 40000}, "duplicateKeys": [{"tableId": "tbl_ban_hang", "table": "ban_hang", "columns": ["Ma_giao_dich"], "identicalRows": 900, "conflictingRows": 300, "exampleRows": [1998801, 1998802, 1998803]}]}
```

An earlier run of the same script (before it reported `duplicate_keys` instead of its own counter dump) reported `peakWorkingSetBytes` 83,963,904 and `elapsedSeconds` 293.38 with the same row count, distinct counts and 900/300 duplicate split.

Peak working set is 84,045,824 bytes (83,963,904 on the earlier run, ~80 MiB), below both the previous 100,200,448 bytes and the ~200 MB research B4 estimate, so stop condition 4 is not triggered. Elapsed rose from 244.839 s to 276.6–293.4 s because `Ma_giao_dich` (1,998,800 distinct) and `Ma_don` (400,000 distinct) now also keep a sqlite count table next to their key tables. Row count, both distinct counts and the 900/300 duplicate split still match `F012-L`, and no `f012-*.sqlite` file remained after `close()`.

## T020–T022 evidence — 2026-12-14

Scope: K3 in `tools/flow_check.py` and `POST /api/large/duplicate-decision` in `pbip_assistant/coordinator/endpoints/large.py`. `server.py` already routes the path to the large handler, so no registration file is edited. The three `sample/*` routes stay `501` and `largeDataV1` is still not advertised.

### T020 — K3 written first

`check_duplicate_decision` starts one scan of the three fixtures, reads `scan/result`, and then: asserts the pre-decision row count (80,000) and the 36 identical / 12 conflicting duplicate rows from `expected.json`; calls `drop_identical` and expects `rowsAfter = 79,964` with `{"rowsAfter"}` as the only field; re-reads `scan/result` and expects it unchanged; calls `keep_all` and expects 80,000; calls an unlisted choice and expects `INVALID_REQUEST`; calls an unknown `scanId` and expects `LD_JOB_UNKNOWN`. Command: `py tools/flow_check.py --through 3`; exit 1. Verbatim failures:

```text
FAIL K3.drop_identical.status expected=200 actual=501
FAIL K3.drop_identical.rowsAfter expected=79964 actual=None
FAIL K3.drop_identical.only_counts expected=True actual=False
FAIL K3.keep_all.rowsAfter expected=80000 actual=None
FAIL K3.invalid_choice expected=True actual=False
FAIL K3.unknown_scan expected=LD_JOB_UNKNOWN actual=NOT_IMPLEMENTED
through=3 pass=453 fail=6 not_run=0 elapsed=122.023s
```

`pass=453` is the 446 K1–K2 baseline plus the seven K3 lines that already hold before the endpoint exists (start, state, the three pre-decision counts, the unchanged result and the value-free error check). K1–K2 stayed fully `PASS`.

### T021 — implementation

`POST /api/large/duplicate-decision` accepts exactly `{scanId, tableId, choice}`; `choice` must be `drop_identical` or `keep_all`, otherwise `INVALID_REQUEST`. Serving `scan/result` records `scanId → (session, jobId)` in app memory, so the endpoint resolves the scan without keeping a second copy of the result and without reading the job registry's private state. An unknown `scanId`, one owned by another session, or a stale one whose job the registry has already dropped returns `LD_JOB_UNKNOWN`. An unknown `tableId` returns `INVALID_REQUEST`. `rowsAfter` is the table's `rowCount` minus its `duplicateKeys.identicalRows` for `drop_identical`, and `rowCount` for `keep_all`; the decision is stored per `scanId` and `tableId`, so a later call replaces the previous one. The response body is only `{"rowsAfter": …}` — no cell value, no path.

Self-decided: when a table has more than one near-key column, the first `duplicateKeys` entry for that table (header order) supplies `identicalRows`; no fixture table has more than one. The `scanId` map holds ids only, so it adds no cell values to memory.

The three `sample/*` routes and `largeDataV1` are unchanged. Inline probe on the same coordinator setup: `PASS probe.bootstrap`, `PASS probe.no_largeDataV1`, `PASS probe.sample/prepare.501`, `PASS probe.sample/confirm.501`, `PASS probe.sample/resample.501`.

### T022 — final run

Command: `py tools/flow_check.py --through 3`; exit 0. Verbatim key lines and summary:

```text
PASS K2.g.rel.matched expected=69500 actual=69500
PASS K2.h.grain.keys expected=['Ma_don', 'Dong'] actual=['Ma_don', 'Dong']
PASS K3.drop_identical.rowsAfter expected=79964 actual=79964
PASS K3.keep_all.rowsAfter expected=80000 actual=80000
PASS K3.invalid_choice expected=True actual=True
PASS K3.unknown_scan expected=LD_JOB_UNKNOWN actual=LD_JOB_UNKNOWN
through=3 pass=459 fail=0 not_run=0 elapsed=112.296s
```

K1–K2 stayed at their post-fix counts (446) and K3 adds 13, so no earlier assertion was weakened, removed or made conditional.

### Final verification

- Import smoke of every module: `py -B -` walked `pkgutil.walk_packages(pbip_assistant)` and imported each one; output `import_smoke modules=155 failed=0 []`.
- `py -B -m pbip_assistant --help` → exit 0, prints its usage line.
- `py -B -m pbip_assistant.webapp --help` → exit 0, prints its usage line.
- `git diff --check` on the five edited files and on the whole worktree → exit 0, no whitespace errors.
- No `f012-*.sqlite` temp table remained in the system temp directory after the runs.
- **Not run:** Excel thật (sheet label, marker property, Table creation, step-4 quickstart) — no Excel host or sideloaded manifest in this environment; it belongs to T031 and later.
- **Not run:** `py tools/flow_check.py --through 3 --scale large` — `--scale large` is T033 and out of this run's scope; the 2,000,000-row measurement above was a direct `TableAccumulator` run, not the HTTP harness.

Next task: T023 (K4), not started.

## T023–T027 evidence — NEXT-012US4

### T023 — K4 checks written before any step-4 code

`check_sample_write` in `tools/flow_check.py` implements the contract's "Kiểm K4": the expected kept rows are recomputed independently from the fixture CSV/XLSX content (`u` = first 8 bytes of sha256 over the normalised key, `t` from the plan's threshold label, JSON weight per the fixture's own formula, `B` = 2 MiB); `pbip_assistant.sources.stream` is not imported for expected values. The three Excel-only checks report `NOT RUN`.

Command: `py tools/flow_check.py --through 4`; exit 1 (FAIL present). Verbatim tail:

```text
NOT RUN K4.excel.sheet_label reason=label row above the Table needs a live Excel host
NOT RUN K4.excel.custom_property reason=LocalDataCopilotSample property needs a live Excel host
NOT RUN K4.excel.table_created reason=Excel Table creation needs a live Excel host
FAIL K4.prepare.status expected=200 actual=501
through=4 pass=463 fail=1 not_run=3 elapsed=134.201s
```

K1–K3 stayed fully PASS (463); the only FAIL is the still-stubbed `sample/prepare` returning 501.

### T024 — sample CSV writer

`pbip_assistant/sources/stream/sample.py` gained the write-side helpers: the sample-content registry (`register_sample_content`/`sample_content_hashes`, process lifetime), `threshold_index`/`threshold_boundary`, `marker_for` (`v1:<sampleId>:<tableId>`), `sheet_name` (`Mẫu · <table>` for sampled sheets, clipped to Excel's 31-character limit), `label_for` (`Mẫu: N trong M dòng · lấy theo <key>, <threshold>` with vi thousands separators), `csv_filename` (sanitised, deduplicated), `write_csv` (UTF-8 with BOM, one LF per row), `example_ordinals` (at most three 1-based source row ordinals per sampled table and finding kind) and `estimate_transfer` (research B7: the real package is about 3.3× the measured weight). `build_sample_plan` accepts an optional `key` override for `resample`.

`pbip_assistant/sources/stream/scan.py` gained `write_sample`: one bounded, stamp-checked re-read per selected file (the same `iter_rows`/`_cell_text` conversion pass A used), keeping exactly the rows whose `u(key) < t` — or every row for a full table — and capturing up to three example rows per sampled table/finding kind into a separate `examples.csv`. While the estimated real package exceeds the 8 MiB preparation ceiling the threshold is lowered one rung and the sampled sheets are rewritten (`lowered` counts the rungs). `scan` accepts `sample_key` for `resample`. scan.py is touched because `write_sample` needs the row-conversion and stamp machinery that already lives there — the same reason `resample` needs the `sample_key` parameter. `column_index` was renamed from `_column_index` so the write pass uses it without a new private import.

Self-decided: the examples CSV has header `[table, finding, row, cells]` and each row carries the source row as compact JSON — the contract only fixes the sheet name, marker and row count.

### T025 — the three sample endpoints

`sample/prepare {scanId}` resolves the scan through the `scanId → (session, jobId)` map written when `scan/result` was served, recovers the scan inputs stored at `scan/start` in `app._large_scan_inputs` (per-session tuples `(sid, root, selection, stamps)` — file metadata only, no cell values), opens a `TempWorkspaceManager` workspace and keeps its context manager open in `app._large_samples[sampleId]` so the directory survives until `confirm` (the janitor still reaps a leaked run by marker mtime). `write_sample` fills it; every sampled `contentHash` plus the examples hash is registered via `register_sample_content` for the process lifetime. The response is `{sampleId, sheets, examples, importItems}` exactly as the contract shows; `importItems` are `{relativePath: <run dir name>, fileName: <csv>}` — relative names only, usable with the existing `/api/preparation/*` inventory flow against the workspace root.

`sample/confirm {sampleId, sheets}` requires every written sheet name (tables plus the examples sheet when present) exactly once, each with `rowsWritten` equal to the prepared count; on success it exits the workspace context (which deletes the tree) and answers `{"state": "written"}`.

`sample/resample {scanId, key}` validates the key is a column of every sampled table in the current plan, then starts a `JobRegistry` "scan" job re-running pass A with `scan(..., scan_id=scanId, sample_key=key)`; the registry evicts the earlier scan job, and serving the new `scan/result` re-points the same `scanId` at the new job.

Self-decided: `samplePlan.lowered` is patched into the `scan/result` response for the job that prepared the sample (max over that job's prepared samples), since the registry stores results immutably. New session-keyed app state: `_large_scan_inputs`, `_large_samples` — same lifetime and cleanup story as the existing `_large_scans`/`_large_duplicate_decisions` (handover note N1).

### T026 — sheet mẫu bị chặn làm nguồn

`add_workbook_selection` rejects a payload carrying `sampleMarker`, and any workbook selection whose `canonical_hash({"header","rows"})` equals a `contentHash` this process prepared — the registry lives in `stream.sample` and is imported lazily inside the function because `stream.sample` reaches `assistant_ingest` again through `stream.profile -> assistant_data_profile -> assistant_data_rules`. `_collect_ingest_parts` also rejects a request-level `sampleMarker` before dispatch. Both raise `InputError("AF_SAMPLE_SOURCE", "workbook", …)`; the message states the sheet is a sample and figures must be computed on source files — no cell values, no paths. `server.py` adds the code to the 409 conflict set of `_input_error`. Note: `/api/assistant/ingest` routes through `_assistant_error`, whose `_ASSISTANT_STATUS` (endpoints/assistant.py, outside this task's file list) does not name the code, so the ingest response is 422 with `error.code == AF_SAMPLE_SOURCE`; the server.py table makes the code a 409 conflict wherever `_input_error` serves it.

### T024 correction — threshold boundary mapping

First `--through 4` run after T025: `K4.ban_hang.rows`/`K4.khach_hang.rows` and both `rows_count` lines FAILED (written counts 90/34 instead of 8325/3118). Cause: `_BOUNDARIES` is sorted ascending, so indexing it by the `LEVELS` level picked the boundary of `LEVELS[12-level]` — a 100× stricter cut. `threshold_boundary` now computes `-(-num*SHIFT//den)` for `LEVELS[level]` directly, identical to the independent oracle in `tools/flow_check.py`.

### T026 — split-commit verification (NEXT-012US4 procedure, step 6)

- `git show --stat HEAD` (commit `d9cf5b7`): only `server.py` (+1), `assistant_ingest.py` (+9), `assistant_session.py` (+3), `acceptance.md`.
- `git diff --cached --name-status | wc -l` → 398, all `D` — the pre-staged deletions untouched.
- `git diff -- <3 files>` produces 17 hunks — the same added/removed lines as `wip-012US4/owner.patch` (17 hunks); only blob-index and hunk line numbers differ.
- Working copies of all three files are byte-identical with `wip-012US4/after/`.
- Post-checks: `import_smoke modules=155 failed=0`; `py -B -m pbip_assistant --help` and `py -B -m pbip_assistant.webapp --help` exit 0; `git diff --check` on all edited files clean. The non-sample workbook probe is `K4.ingest.full_table` below: `san_pham`'s full content is accepted by `/api/assistant/ingest` with `errors == []`.

### T027 — final run

Command: `py tools/flow_check.py --through 4`; **actual exit code 2** — the harness returns 2 when NOT RUN lines exist without FAIL, the expected code for this stage. Verbatim K4 tail:

```text
PASS K4.ban_hang.rows expected=True actual=True
PASS K4.ban_hang.rows_count expected=8325 actual=8325
PASS K4.khach_hang.rows expected=True actual=True
PASS K4.khach_hang.rows_count expected=3118 actual=3118
PASS K4.weight.budget expected=True actual=True
PASS K4.keys.covered expected=True actual=True
PASS K4.san_pham.rows expected=40 actual=40
PASS K4.examples.rows expected=12 actual=12
PASS K4.examples.content expected=12 actual=12
PASS K4.examples.not_in_sample expected=0 actual=0
PASS K4.ingest.marked expected=AF_SAMPLE_SOURCE actual=AF_SAMPLE_SOURCE
PASS K4.ingest.hash expected=AF_SAMPLE_SOURCE actual=AF_SAMPLE_SOURCE
PASS K4.ingest.full_table expected=True actual=True
PASS K4.confirm.state expected=written actual=written
PASS K4.workspace.removed expected=True actual=True
NOT RUN K4.excel.sheet_label reason=label row above the Table needs a live Excel host
NOT RUN K4.excel.custom_property reason=LocalDataCopilotSample property needs a live Excel host
NOT RUN K4.excel.table_created reason=Excel Table creation needs a live Excel host
through=4 pass=515 fail=0 not_run=3 elapsed=140.516s
```

K1–K3 keep their 459 PASS lines; the only NOT RUN lines are the three Excel-host checks of K4.

**Not run:** Excel thật (sheet label row, `LocalDataCopilotSample` sheet property, Table creation) — no Excel host/sideloaded manifest in this environment. `py tools/flow_check.py --through 4 --scale large` — `--scale large` belongs to T033.

## NEXT-012P7 stop at T028 — 2026-12-15 (stop condition 6)

Baseline before any T028 work — command `py tools/flow_check.py --through 4`:

```text
through=4 pass=515 fail=0 not_run=3 elapsed=157.023s
```

Exit code 2 (NOT RUN without FAIL — expected). Index baseline preserved: `git diff --cached --name-status | wc -l` = 398 (all `D`); `git status --short` = 24 ` M` + 12 `??` before this file's own ledger edit; HEAD `09b28ac`. No product code was written; nothing was committed.

### The gap

Contract step 4 says `importItems` is a list to hand directly to the existing `/api/preparation/*` import path, and the accepted T025 implementation emits items as `{relativePath: <run dir name>, fileName: <csv>}` — relative to the coordinator temp-workspace root (`manager.root`, e.g. `%TEMP%\local-data-copilot`). The existing path, however, is `attach` → `inventory` → `review-import` → `packages` → native write, and the `inventory` action resolves items against a **client-supplied absolute `root`**:

- `store.inventory(transport, pid, root, items)` → `inventory_selection(root, items)` → resolves `root/run_xxx/file.csv` — so `root` must equal `manager.root` for `importItems` to resolve.
- `inventory` reads `body["root"]` only (`store.py` line 333–342); it does **not** consult `_picked_folders` — only `browse_picked_folder` (line 315) and the large-flow `select` (`endpoints/large.py` line 168) use the server-side picked root.
- The request schema constrains `root` to an absolute path (`sourceRoot` pattern); a relative or name-only value is rejected.
- `importItems[].relativePath` can never carry the absolute root: `_relative_parts` rejects any part containing `:`.

The task pane can never learn `manager.root`:

- `sample/prepare` response — `K4.prepare.path_free` asserts `str(manager.root)` is absent (contract forbids disclosing the internal path).
- `browse-picked` — returns `rootName` = folder name only (e.g. `local-data-copilot`), `breadcrumb`/`relativePath` names; never an absolute path. Even if `sample/prepare` called `store.remember_picked_folder(sid, manager.root)`, `browse-picked` would browse the workspace but `inventory` would still need the absolute `root` client-side.
- `pick-folder` — returns only the user-chosen source folder path (`result["path"]`), stored client-side as `bridge.sourceRoot` and passed as `inventory`'s `root` — that is the only sanctioned absolute-path channel and it carries the source folder, not `manager.root`.
- `select`/`scan`/`sample/*` responses carry no absolute paths.

Consequence if the client calls `inventory` with `root` = `sourceRoot` (the only absolute path it holds): `inventory_selection` resolves `sourceRoot/run_xxx/file.csv` → `DP_SOURCE_STALE` errors → empty `sheets` → `review-import`/`packages` produce zero packages → the import silently writes nothing.

### Why no fix fits the allowed scope

Every workable fix needs either a contract change or a file outside the allowed list:

1. `sample/prepare` returning `manager.root` — violates the contract's path-free response rule (`K4.path_free` already asserts it).
2. A new `inventory`-variant that reads `_picked_folders` or a `sampleId` — changes `endpoints/preparation.py`/`store.py` (not in the allowed file list) and the contract.
3. `sample/prepare` calling `remember_picked_folder(sid, manager.root)` plus a client-side inventory over the picked root — still blocked by point 2: `inventory` ignores `_picked_folders`.
4. Placing the sample workspace inside `sourceRoot` — breaks the contract's coordinator-marked temp isolation and touches read-only source folders.

This matches stop condition 6 verbatim: "Hợp đồng bước 4 và đường nhập `/api/preparation/*` hiện có không khớp nhau (ví dụ `importItems` không thể dùng nguyên trạng)". It also overlaps condition 2 (fix needs files outside the allowed list).

### Question for the owner

How should the task pane reach the existing `inventory` call for the sample CSVs?

- (a) May `sample/prepare` or a `sample/confirm`-side endpoint return the workspace path or a bound `root` reference — i.e. relax `path_free` for the workspace root only? (contract change)
- (b) Should `inventory` gain a picked/workspace-root mode (`inventory` reading `_picked_folders`, or an `inventory-picked`/`sample`-scoped variant)? (server change in `preparation.py`/`store.py` + contract)
- (c) Should `sample/prepare` call `remember_picked_folder(sid, manager.root)` so `browse-picked` can list `run_xxx`, with `inventory` then accepting a sentinel root like `"picked"`? (still needs the `inventory` change)
- (d) Or is the intended mechanism different — e.g. the import performed through a large-endpoint server-side inventory call rather than the client path?

### Not run this stage

- P7-0, T028–T030, T033–T034: not started (T028 investigation consumed the stage).
- T031, T032: **Blocked** — require real Excel Desktop; the owner must sideload `tools/excel_addin/manifest.xml` into `C:\AddinManifests` and restart the coordinator, then run quickstart §4 by hand.
- The three `K4.excel.*` lines remain the only `NOT RUN` entries of `--through 4`.

## 012P7M evidence (BẢN 3 scope, 2026-12-16)

This round grants **P7-D** (server-side `sample/import`, Quyết định D), **P7-0** (409 for `AF_SAMPLE_SOURCE`), the **L5 session-close cleanup** of T029, and **T033** (`--scale large` for K1–K4). UI parts of T028/T029/T030, T034 documentation and `largeDataV1` move to feature 013 phase F (owner decision 15/12). T031/T032 remain `Blocked` (real Excel Desktop required).

Baseline before this round (HEAD `09b28ac`):

- `git diff --cached --name-status | wc -l` → 398 (all `D`); `git status --short` → 25 ` M` lines, 13 `??` entries.
- `py tools/flow_check.py --through 4`: `through=4 pass=515 fail=0 not_run=3`, exit 2 — **requires UTF-8 stdout**. On a cp1252 console the run aborts on the first Vietnamese check name (`FAIL harness.completed expected=no exception actual=UnicodeEncodeError`); a separate earlier attempt also showed one transient `TimeoutError` on `sample/prepare` (10 s client budget) that did not repeat. `PYTHONIOENCODING=utf-8` reproduces 515/0/3 at 152.708 s.
- Self-decided fix recorded once: `flow_check.py` now reconfigures stdout to UTF-8 so the required command works in any console. Check names and counts are unchanged.
- Owner confirmation (16/12): exactly one `POST_ENDPOINTS` route line for `/api/large/sample/import` may be added to `server.py`, plus the session-close cleanup call; still no `largeDataV1`, no static JS/HTML, clean split commit for `server.py`.

### P7-D — server-side `sample/import` (Quyết định D)

Checks written before the endpoint; verbatim FAIL lines from the pre-code run (`pass=517 fail=7 not_run=3`, exit 1 — the 515 old lines all PASSed):

```text
FAIL K4.import.status expected=200 actual=404
FAIL K4.import.packages expected=4 actual=0
FAIL K4.import.sheets expected=3 actual=0
FAIL K4.import.collision.status expected=200 actual=404
FAIL K4.import.collision.renamed expected=True actual=False
FAIL K4.import.unknown expected=LD_JOB_UNKNOWN actual=NOT_FOUND
FAIL K4.import.after_confirm expected=LD_JOB_UNKNOWN actual=NOT_FOUND
```

After implementing `/api/large/sample/import` (`store.inventory` on `temp_workspaces.root` + `safe_sheet_name` dedupe against `existingNames` + `review_import` + `packages(..., reuse_reviewed=False)`, `DP_*` → HTTP 409): `through=4 pass=536 fail=0 not_run=3`, exit 2, elapsed 158.741 s.

Self-decided choices (one-line each, verified once):

- Final sheet names are computed with the same `safe_sheet_name` the review path uses, against `existingNames` — `review_import` *rejects* colliding names rather than renaming, so the rename must happen server-side before review; `record["written"]` is rewritten with the final names so `sample/confirm` binds them.
- `sample/import` is idempotent while the sample stays `prepared` (task pane may retry); each call rewrites `record["written"]` with the names of the latest review.
- Response `sheets`/`examples` emit exactly the fields Decision D lists; `transfer` is the verbatim `store.packages` result.

Measurement (F012-S): `MEASURE import.elapsedSeconds=1.880 import.bytes=3057169` — 3,057,169 bytes ≈ 2.92 MiB, under the 8 MiB envelope and under the 3.3×-of-2-MiB estimate (L2). Not a stop condition.

Contract edit (`contracts/workflow-io.md` bước 4, untracked, in place, no `git add`):

- Before: `… ; importItems là danh sách đưa thẳng vào đường nhập hiện có của /api/preparation/*. Task pane nhập, tạo Table, gắn thuộc tính marker lên sheet, ghi label vào dòng ghi chú phía trên bảng, rồi báo lại:`
- After: `… . POST /api/large/sample/import với {sampleId, preparationId, expectedClaimVersion, existingNames: [..], dateSystem?} chạy inventory → review-import → packages trên máy chủ cho các file mẫu … Task pane ghi các gói của transfer bằng đường ghi hiện có, tạo Table, gắn thuộc tính marker lên sheet, ghi label vào dòng ghi chú phía trên bảng, rồi báo lại bằng sample/confirm:` (full text in the contract file)
- Added K4 bullet: `` `sample/import` trả gói cho đúng các sheet của mẫu, số dòng mỗi gói bằng `rows`, phản hồi không có đường dẫn.``

### P7-0 — 409 for `AF_SAMPLE_SOURCE`

`K4.ingest.marked.status` and `K4.ingest.hash.status` tightened from `>= 400` to `== 409`; pre-code run `pass=534 fail=2 not_run=3`, exit 1, verbatim:

```text
FAIL K4.ingest.marked.status expected=409 actual=422
FAIL K4.ingest.hash.status expected=409 actual=422
```

After adding `AF_SAMPLE_SOURCE → HTTPStatus.CONFLICT` to `_ASSISTANT_STATUS` (`endpoints/assistant.py`, one line): covered by the next passing run.

### T029 (L5) — clear large-flow state when the session closes

Assertion written before code; pre-code run `pass=539 fail=2 not_run=3`, exit 1, verbatim:

```text
FAIL K4.close.workspace_removed expected=True actual=False
FAIL K4.close.state expected=0 actual=21
```

After `close_session_state(app, session_id)` in `endpoints/large.py` (drops the session's `_large_selection`, `_large_scans`, `_large_duplicate_decisions`, `_large_scan_inputs`, `_large_samples`; closes the marked workspace of every still-`prepared` sample; registered `contentHash` entries are kept) plus one call in `_session_invalidated` next to `large_jobs.close_session`: `through=4 pass=541 fail=0 not_run=3`, exit 2, elapsed 166.518 s.

Self-decided choice: the cleanup is a module-level `close_session_state(app, sid)` in `endpoints/large.py` and `server.py` adds exactly one call inside `_session_invalidated`; the `/api/session/close` route already funnels through `sessions.close` → `on_invalidate`, and `_clear_session_state` intentionally is not used because it runs on replacement bootstrap while the old session may still be live.

### T033 — K1–K4 at `--scale large` (F012-L, 2M data rows)

`LocalHTTP` gained a `timeout` parameter; the client uses 3600 s under `--scale large` (unchanged 10 s otherwise) and the run prints `MEASURE` lines. Small scale re-run after the harness change: `through=4 pass=541 fail=0 not_run=3`, exit 2, elapsed 164.677 s — check set unchanged.

Large run (`py tools/flow_check.py --through 4 --scale large`, output in `.artifacts/handover/wip-012P7M/large.txt`):

```text
MEASURE passA.elapsedSeconds=472.575826 passA.peakMemoryBytes=3211034624
MEASURE prepare.elapsedSeconds=186.870
MEASURE import.elapsedSeconds=2.102 import.bytes=3263127
through=4 pass=493 fail=0 not_run=3 elapsed=3013.797s
```

Exit 2; `not_run` is exactly the three real-Excel points (`K4.excel.sheet_label`, `K4.excel.custom_property`, `K4.excel.table_created`). `pass=493` vs 541 on F012-S is expected: assertions emitted per finding / per-column `top[]` / `warningIds` are data-dependent and the two fixtures produce different finding sets — diffing the check names shows only those families vary.

Recorded measurement findings (stop condition 4 — numbers recorded, design unchanged):

- `passA.peakMemoryBytes=3,211,034,624` (~3.0 GiB) exceeds the ~200 MB reference mark. This is the whole-process peak of the in-process harness + server + 2M-row in-memory fixture/kept-row lists, not the engine's streaming accumulators alone; reported as measured for the owner, not self-fixed.
- `sample/import` response `import.bytes=3,263,127` (~3.11 MiB) stays under the 8 MiB envelope at 2M rows.
- `passA.elapsedSeconds=472.576` (~7.9 min) and `prepare.elapsedSeconds=186.870` (~3.1 min); total run 3013.797 s (~50 min) — no HTTP timeout under the 3600 s client budget.

### 012P7M close-out summary

Commits this stage (oldest first): `499221b` flow_check UTF-8 stdout; `bad5935` T023 sample/import checks (fail-first); `4bc8cb6` T025 server-side sample import; `129e3e0` T023-style 409 assertions (fail-first); `aaf5233` T026 `AF_SAMPLE_SOURCE` → 409; `d7555fa` T029 session-close cleanup; `b861aaa` T033 large-scale measurement; `d05f196` + this record (acceptance.md only). Four clean split commits applied to `server.py` (route line + cleanup call only; owner's other hunks untouched, verified by blob-hash/hunk equality each time). `contracts/workflow-io.md` edited in place (untracked). No JS/HTML edits, no `largeDataV1`, `specs/013-*` untouched.

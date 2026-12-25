# Architecture and refactor decisions

## Feature 017 · Folder cleaning

`stream/keys.py` and `keystats.py` measure both ends of a key relationship. `large_keys.py` owns step 4b and invalidation of downstream results. Pass B and pass C share duplicate filters keyed by table, origin and columns. The profile counts distinct values separately from the folded keys used for duplicate checks.

`large_clean.py` resolves separator settings per scan, stages group edits and checks approval. `rules.py` and `normalise.py` implement the cell operations. `grouping.py` reduces spelling variants before disclosure and expands responses for review. `clean.py` stages exports and records auxiliary hashes in `doi_chieu.json`. `powerbi/live/clean_input.py` verifies those hashes, excludes auxiliary CSVs from the model and blocks duplicate one-side keys under case-insensitive comparison with trailing whitespace removed.

## Preparation active extension

Current assistant preparation is `1. Nguồn → 2. Hiểu dữ liệu → 3. Đề bài`, with Browse/file selection, native sheet import, automatic all-sheet scan, a read-only understand step and exact preview/Apply. Feature 007 (2026-11-25) added the derived `dataModel`, problem-scope and `powerBiHandoff` views plus four routes (`grain`, `problem-scope`, `relationship-measure`, `relationship-answer`), and removed the relationship diagram and the `Mở rộng` dialog. The user removed backup across the flow on 2026-11-16. `preparationBackups: false` selects transient semantic/native-ID validation and direct begin/one-use permit/read-back completion. Active composition creates no target package evidence, recovery images/journal or preparation recovery XML; UI shows no preparation Undo/Redo. Historical session/journal modules remain isolated compatibility code. Imported in-place cleanup needs current-session verified ownership; existing personal sheets receive separate results. Unsupported personal-copy dependencies block before writing. Uncertain writes cannot replay; explicit fresh attachment revokes old authority and requires review again. No full target style/structure comparison, rollback or Ctrl+Z promise is made. Typed, Problem Chain and Advanced history semantics remain unchanged. Manual native acceptance is user-pending; see CURRENT_STATUS.md and specs/002-data-preparation/backup-removal-plan.md.

## Large-data stream flow (features 012–013, 015)

For sources too large for Excel (LD-D22 limits: 512 MiB per file, 1 GiB per set, 5,000,000 rows per table, 512 columns; the user ticks files inside the picked directory — no glob), the flow runs entirely on the server against the source files, never through the workbook. Since feature 015 this is the single folder entry in the task pane, with no size threshold. `pbip_assistant/sources/stream/` holds the pass implementations:

| Module | Responsibility |
|---|---|
| `reader.py` | Bounded forward-only CSV/XLSX rows: file/set byte limits, row/column/cell caps, detection header first |
| `profile.py` | Streaming column counters + derived `dataProfile` (multi-kind columns, bounded examples, 200-row head, 64-bit hashes) |
| `model.py` | Derived `dataModel` from the counters: grain, keys, relationships, warnings, table kinds |
| `notices.py` | Step-3 notices measured in the same pass-A loop: numeric warnings, unmatched keys, `spellingVariants` |
| `scan.py` | Pass A driver: stream every selected file, assemble `dataModel`/`dataProfile`/notices/duplicates; keeps per-file read stamps and value counts for downstream passes |
| `sample.py` | Deterministic sample plan from counters (key normalisation, SHA-256 weighting, 2 MiB `BUDGET_BYTES`, 25% `FULL_LIMIT_BYTES` full threshold); three modes `sharedKey`/`ownKey`/`rowNumber`, and a sampled table without a shared key always gets at least one row |
| `cards.py` | Pass B: decision cards per key column (counts only — no values); `cards/start|status|result|decide` drive the background job |
| `rules.py` | Three rule kinds only: `date_normalise`, `replace_values`, `lookup_column`; per-rule `needs` prompts, order edits, approve; persists the approved rule set per scan |
| `grouping.py` | AI grouping: disclosure → `grouping/propose` (one column, ≤ 200 distinct values + counts) → per-row `grouping/review` → `grouping/approve` materialises a `lookup_column` rule |
| `library.py` | On-disk rule library (`rules-library.json`) and need ledger inside the library directory |
| `clean.py` | Pass C: stream-apply approved rules per table, temp dir `.ldc-tmp-<cleanId>` next to destination, `os.replace` on completion, `schema.json`/`doi_chieu.json` reports, `controlTotals` |

`coordinator/endpoints/large.py` exposes steps 1–4 (`select`, `reading`, `scan/*`, `duplicate-decision`, `sample/prepare|import|confirm|resample`); `selection()` expands one multi-sheet XLSX into one `files[]` entry per chosen populated sheet — `fileId` is hashed from `[relativePath, stamp, sheet]`, `tableName` is the sheet name and the display name is `name · sheet`. `FOLDER_IMPORT_ENABLED` in `large.py` is advertised as `folderImportV1` (default `False`) so the task pane can route "Chọn thư mục" to the folder-to-workbook import path; no HTTP route is removed and the `preparation` commands still run because step 4 reuses them to write samples. `coordinator/endpoints/large_clean.py` exposes steps 5–8 (`cards/*`, `rules/*`, `grouping/*`, `problems`, `clean/pick-destination|start|result`) keyed by `jobId` and remembers the chosen destination per session.

`coordinator/jobs.py` is a thread-based `JobRegistry` with four job kinds: `scan` (pass A), `evidence` (pass B cards), `dryrun` (pass C, `mode` `check|write`) and `pbi` (Power BI build/measure-propose jobs). Status is polled through `scan/status`; cancel is cooperative via `check_cancelled` between chunks — for `pbi` jobs a daemon watcher (`watch_cancel`) closes the MCP adapter so a hung call ends `cancelled`. A second start while one runs answers `LD_SCAN_BUSY`. Pass B/C reject out-of-order calls with `LD_CARDS_PENDING`/`LD_RULES_PENDING`/`LD_DUPLICATE_PENDING`/`LD_CLEAN_STALE` rather than letting the UI infer state.

The rule library and the needs ledger live on disk under `%LOCALAPPDATA%\LocalDataCopilot\large-library` (or the configured `large_library_dir`): rules approved in one scan reappear in later scans of the same sources, `unsupported` kinds are listed but never sent to AI. `sample/import` reuses the existing preparation import path (`preparation_bridge.importTransfer` → same `transaction`/`performImport` as `importSelection`) to write sample packages as marked worksheets; `preparation_runtime.applySampleMarkers` sets the `LocalDataCopilotSample` custom property and label row, and the assistant source readers skip marked sheets with an `AF_SAMPLE_SOURCE` warning (`readSelection` refuses them outright).

Task-pane side: `excel_addin/large_flow.js` (`ReqwiseLargeFlow`) mounts into `#ld-panel` from `taskpane.js` when `state.largeDataV1` is set. The entry is the "Chọn thư mục" button on the source step: `onBrowse` in `taskpane.js` calls `bridge.pickRoot()` once and then `open({rootName})` (when `folderImportV1` is `true` it takes the old workbook-import path instead; with neither capability the button is disabled with an explanation). While the panel is open `flow-source-section` and `nav.assistant-journey` are hidden; "Đóng và về bước Nguồn" restores them. Sheet ticks are remembered by relative path (`itemPaths`/`sheetTicks`, entries paired with the sent `items` order), so two files with the same name in different subfolders stay distinct. All data goes into the DOM through `textContent`.

Steps 9–10 (feature 014) talk to Power BI Desktop over Microsoft's Modeling MCP. The live core is `pbip_assistant/powerbi/live/`:

| Module | Responsibility |
|---|---|
| `mcp_client.py` | JSON-RPC 2.0 over stdio: spawn the MCP command, `initialize`/`tools/list`/`tools/call`, per-call timeout, never retries |
| `adapter.py` | Typed wrapper over `tools/call` using a mapping file (`mappings/<name>.json`); `OPS`: `list_instances`, `connect`, `read_model`, `set_annotation`, `upsert_parameter`, `upsert_table`, `upsert_calculated_table`, `mark_date_table`, `upsert_relationship`, `refresh`, `run_dax`, `upsert_measure`; `LiveError` codes map tool failures |
| `mquery.py` | Power Query M expressions for the clean tables + the `CleanDataFolder` parameter |
| `clean_input.py` | `load_folder`: verifies marker `cleanId`, `mo_hinh.json` (`schemaVersion`, `tables`, `relationships`, `problems`), `doi_chieu.json`/`schema.json` and per-file hashes; streams control facts (row counts, totals, year range) |
| `build.py` | `build_model`: empty-or-tool-stamped model gate, parameter/tables/relationships upserts, Calendar link when a date column needs it, refresh, reconcile vs `doi_chieu.json` facts, `LocalDataCopilot.*` annotations; `watch_cancel` for cooperative cancel |
| `measures.py` | `propose_measures` (structure-only responder payload → shape/semantic/DAX-test → `tested`/`rejected`/`error`/`conflict`/`merged`) and `create_measures` (upsert only user-picked `tested` proposals, read-back verify, `LocalDataCopilot.measures` stamp) |
| `__main__.py` | CLI `doctor`/`build`/`measures` for manual runs; `--mcp` argv or `LDC_PBI_MCP_COMMAND` env (JSON argv list) |
| `mappings/fake.json` | Tool-name mapping for `tools/fake_pbi_mcp.py` — the scripted JSON-RPC/stdio MCP stand-in that every K9–K10 check and the `doctor`/`build`/`measures` CLI runs against; the real `mappings/microsoft.json` does not exist yet |

`coordinator/endpoints/large_pbi.py` exposes the six routes (`pbi/instances`, `pbi/build/start|result`, `pbi/measures/propose|result|create`) on top: write/built gates (`LD_PBI_CLEAN_REQUIRED`/`LD_CLEAN_STALE`/`LD_PBI_BUILD_REQUIRED`), `pbi` background jobs for build/propose, synchronous `instances`/`create` bounded at 30 s (`_PBI_SYNC_TIMEOUT`) vs 300 s for the background jobs. The pass-C export `mo_hinh.json` is the single document the core reads — it carries table/column/key/relationship/problem structure, never cell values. `adapters/codex/large_measures.py` (`CodexLargeMeasureRunner`) adapts the measure responder port to Codex: closed-schema preflight, structure-only payload, response re-validated in code; the check harness injects a fixed responder instead. `largePowerBiV1` (`ExcelAddinApp.large_pbi_ready`) requires both an MCP command and an existing mapping file.

## Boundaries

| Package | Responsibility | Side effects / protection |
|---|---|---|
| core | Input errors, bounded workbook snapshot contract, resource paths, shared HTTP framing | No session state; resources resolved from one package/repository root |
| sources | CSV/XLSX profile, schema comparison, source fingerprint and import workflows; assistant measurement (`dataModel`) and problem-scope views | Reads local inputs; preserves row/encoding ambiguity gates and source hashes |
| powerbi | PBIP inventory, PBIR catalog, TMDL bridge, proposal contracts | Read-only; pinned bridge; static status never grants patch/runtime verification |
| coordinator | Composition, HTTP adapter groups, sessions, slots, temporary workspaces | Guard order remains host/origin ? session ? execution slot ? state lock; fail-closed limits |
| excel | Fixture plan and isolated connector | Explicit copy target, calculate/read-back, source unchanged |
| powerquery/typed | Closed operation catalog, validation, M compiler, runtime store | Pure validation/compiler separated from approval/cache/session authority |
| powerquery/history | Canonical documents/hashes and candidate/commit store | Immutable revision history, CAS, exact HEAD binding; no implicit Save |
| powerquery/advanced | Server-owned trusted-M policy and preview | Runtime on temporary export; separately confirmed values-only Apply |
| powerquery/diagnostics | Local bounded sampling and cache | Source fingerprint/version checks; samples remain bounded |
| adapters/codex | Planner and problem-scope prompts/schemas with shared subprocess transport | Bounded opt-in input; schema preflight, timeout and failure mapping stay explicit |

Static assets remain in excel_addin/web. PowerShell helpers and the .NET bridge remain in tools. No database repository or dynamic plugin framework is introduced.

## Shared request framing

`core/http_io.py` owns the two decisions both local servers must answer identically: how a request body is bounded and read, and whether a `Host`/`Origin` header is a loopback origin. The coordinator and the source-only UI keep their own response writers, security headers and error envelopes, because those deliberately differ (the task pane allows the Office CDN in its CSP; the source UI accepts only `http` origins). Only the framing is shared, so a fix in one surface cannot drift from the other.

## Task pane scripts

The task pane loads ordered classic scripts, not modules: `taskpane_core.js` (state, DOM helpers, the network seam, bootstrap), `taskpane_flow.js` (assistant journey), `taskpane_workspace.js` (workbook read/render), `taskpane_problem_chain.js` (Custom XML and revision tree), `taskpane_typed_pq.js` (typed editor, step diagnostics, preview/approve/apply) and `taskpane.js` (boot and session). `taskpane.html` and the add-in server allowlist must agree on that order; the contract test that enforced it was removed with the test suite on 2026-12-08, so check it by hand when the list changes. Splitting the file into modules is a separate, larger change: the Node harnesses load it as one classic-script concatenation and replace four dependency bindings at run time, so it needs its own budget and cannot be done piecemeal.

## Patterns applied

- Explicit HTTP dispatcher with grouped adapter handlers; domain stores remain application services. Transport helpers do not approve changes.
- Existing Protocol runner interfaces support dependency injection and independent fake/runtime implementations.
- Typed operation registry pairs real normalization/compiler handlers for the 15 allowed operations; expression kinds stay a closed 10-kind catalog.
- Pure history/document and Typed contracts remove mutual store dependencies. Stores retain locks and authority; runtime invalidation remains distinct from closing/clearing confirmed caches.
- Identity compatibility facades preserve the original flat imports and module-level monkeypatch boundaries. CLI/server module entrypoints remain supported.
- One resource resolver owns paths to JSON schemas, static assets and offline helper binaries. New canonical modules must not infer repository location using their own parent counts.

## Review decisions for stable modules

Module boundaries follow responsibilities and side effects. Static caller searches are navigation hints; behavioral evidence comes from executable tests and real runtime journeys.

CSV/XLSX parsing, schema comparison, PBIP/PBIR cataloging, TMDL fingerprint checks and proposal validation already have narrow responsibilities. They are relocated with behavior preserved instead of introducing a strategy class for each pure function. Source-only UI orchestration remains separate from PBIP/Codex orchestration to preserve its local-only boundary. Source fingerprints, defensive copies, immutable history and explicit stale checks are retained.

Compiler producer lookup now uses a per-compile map. Hoisted membership sets avoid repeated construction. Performance evidence is a synthetic compiler microbenchmark only; no Excel/Codex end-to-end speedup is claimed.

## Compatibility and cancelled scope

HTTP URLs, response/error contracts, API versions, schema/policy versions and canonical hash inputs remain stable. The legacy modules are supported adapters; implementation work belongs in canonical packages.

Name/note editing, semantic/runtime diff and persisted runtime summary are cancelled. Persisted name/note/annotationUpdatedAt/runtimeSummary fields remain required-null reserved fields: old workbook histories load without rewriting them. Non-null metadata remains unsupported and fails closed. This cleanup does not enable annotations, remove integrity tests or migrate stored hashes.

## Maintainability and performance

This is a modular application, not a dynamic plugin/skill runtime. Features belong in the existing domain packages; reusable AI/developer workflow instructions can be separate skills without owning application state or approval authority.

HTTP adapters and pure compiler/validation/document modules have explicit boundaries. Typed and history stores still combine several stateful use cases; their locks and commit authority remain centralized. The Codex draft and continuation planners now live in `adapters/codex/typed.py` and `adapters/codex/problem_chain.py`; the store modules re-export those names, so patch seams for `find_codex_executable`, `subprocess.run` and the schema preflights belong to the adapter modules. The step-diagnostic use cases live in `powerquery/typed/diagnostics_service.py`: it sequences context derivation, the isolated preview call, the staging size check and the public projection, while `TypedPlanStore` keeps the lock, the single staging slot, the diagnostic cache and every guard that may promote or discard a staging. The task pane is still a large script. These are concrete remaining opportunities for extracting small internal services/controllers while preserving atomic operations and public interfaces.

Only measured hot paths should receive performance changes. Compiler producer maps avoid repeated searches, but no Excel/Codex end-to-end speedup has been established. Fingerprints and defensive copies remain safety checks. Source fingerprints resolve referenced styles semantically, so unused result-sheet styles do not create false cache misses while source formatting changes remain stale.

## Verification and cleanup

The automated suite was removed on 2026-12-08 at the user's request (recoverable from Git commit `1a18a72`); until one is restored, verification is an import smoke plus the affected manual journey. [Current status](CURRENT_STATUS.md) records unverified boundaries. Historical reports, migration ledgers and completed design handoffs live in Git history rather than the current tree. Personal inputs, certificates, licenses and offline helper binaries remain separate from obsolete-source cleanup.

Legacy schema resource aliases: the five flat-package JSON copies were removed on 2026-12-08 together with the unused `pbir`, `planning` and `tmdl` facades. The running coordinator was started after the refactor and resolves schemas through `core.resources.schema_path`, so nothing reads the flat paths. The remaining flat facades stay because canonical modules and the `excel_addin_server`/`webapp` entrypoints import through them.

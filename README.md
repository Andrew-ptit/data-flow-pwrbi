# Local Data Copilot

**Integration milestone · 25 December 2026** — **PASS** for 017 (additional cleaning rules) and **PASS** for the integrated 019 input improvements through 019E, as accepted by the project owner. [Verification scope and open checks](docs/current/CURRENT_STATUS.md).

**Inspect spreadsheet data, review cleaning decisions, and prepare a Power BI handoff on your own machine.**

[Project overview](https://andrew-ptit.github.io/data-flow-pwrbi/) · [Tiếng Việt](README.vi.md) · [Interactive design review (VI)](https://andrew-ptit.github.io/data-flow-pwrbi/overview.html) · [Verification status](docs/current/CURRENT_STATUS.md)

Local Data Copilot is a development-stage Python project for analysts working with CSV files, Excel workbooks and Power BI projects. It combines a local profiling UI, an Excel task pane and tools for inspecting a Power BI Project (PBIP). Much of the UI and the design documentation is in Vietnamese.

## Next development roadmap

[Explore the 53 design groups in Vietnamese](https://andrew-ptit.github.io/data-flow-pwrbi/overview.html) or [download the offline HTML](https://raw.githubusercontent.com/Andrew-ptit/data-flow-pwrbi/main/docs/tong-quan-buoc-1-4.html).

| Step | Scope | Handoff |
| --- | --- | --- |
| 01 · Data Engineering | 10 groups | CSV/XLSX ingestion, DuckDB and session-scoped Parquet profiles |
| 02 · Data Understanding | 16 groups | PK/FK validation, grain, Fact/Dimension roles and relationship graph |
| 03 · Data Quality & Cleaning | 17 groups | Reviewed rules, reconciled exports and repeatable workflows |
| 04 · Business & Model Recommendation | 10 groups | Business goals, KPIs, formulas and approved model configuration |

Start with a synthetic ingestion benchmark. Reuse each verified output in the next workflow. Step 5 will address Power BI automation and native verification.

## Try the local profiler

Use Python 3.13 on Windows. The Python profiler uses the standard library. From PowerShell, clone this repository into a new folder and start the loopback web app.

```powershell
git clone https://github.com/Andrew-ptit/data-flow-pwrbi.git
cd data-flow-pwrbi
py -B -m pbip_assistant.webapp --port 8765 --open
```

Open the synthetic [orders CSV](examples/orders-demo.csv) in the profiler. Order A01 appears twice because it has two different line items. Check the pair of order and line IDs before treating either row as a duplicate. The four rows represent three orders and total 1,700,000 VND. Stop the server with Ctrl+C.

## What you can evaluate

| Area | Current scope |
| --- | --- |
| Local profiling | Explore CSV/XLSX structure and quality findings locally. The source-only UI does not call AI. |
| Excel workflow | Review samples, cleaning proposals and exports. The add-in requires Windows, Excel Desktop and [local setup](tools/excel_addin/README.md). Some approved actions can edit workbook values. Use synthetic copies first. |
| Power BI projects | Inspect PBIP assets with the [CLI](docs/current/README.md). The TMDL bridge requires [.NET 8 and a pinned restore](tools/tmdl_bridge/README.md). Apply supported patches only to a chosen copy. |
| Live modeling | The folder workflow uses a simulated MCP adapter for development checks. Real Desktop integration remains unverified and disabled by default. |

The [four-step design](docs/tong-quan-buoc-1-4.html) describes planned DuckDB/Parquet processing, key discovery, cleaning and model recommendations. Its two-million-row target is a design constraint. It is not a published throughput result. The current clean-folder handoff uses CSV.

## Data boundaries

The local profiler and the Excel assistant have different data flows. Optional AI actions in Excel can transmit the submitted prompt, structural metadata or bounded samples depending on the action and permission. Read the disclosure before granting access. Keep real workbooks, credentials, certificates and generated exports out of Git and issue reports.

## Run the development checks

From the repository root with Python 3.13 and Node.js 24 available, run the cumulative synthetic journey and the simulated task-pane checks.

```powershell
py -B tools/flow_check.py --through 10
node --test tools/check_folder_ui.js
```

These checks do not establish live Excel or Power BI compatibility. See the [current status](docs/current/CURRENT_STATUS.md), [architecture](docs/current/ARCHITECTURE.md), [feature specifications](specs/) and [contributing guide](CONTRIBUTING.md).

## License

Project-owned material is available under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) and the [Lucide license](third_party/lucide/LICENSE.txt) for attribution. Microsoft Excel, Power BI and other external dependencies are separately licensed. This independent project is not affiliated with Microsoft or Anthropic.

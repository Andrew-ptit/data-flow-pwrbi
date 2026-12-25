# Bàn giao đợt bổ sung 008 · AQ-T08 → AQ-T12

**Cập nhật** 2026-11-29 · **Người nhận** DeepSeek V4 Flash High · **Nghiệp vụ** [spec.md](spec.md) (AQ-D05–D08, AQ-FR11–FR14, AQ-R08–R10, AQ-AC08–AC12) · **Kế hoạch** [plan.md §5](plan.md) · **Bằng chứng** [acceptance.md](acceptance.md)

Tài liệu này mô tả đầy đủ luồng cần làm, file cần sửa, hợp đồng dữ liệu, chữ hiển thị, ca kiểm và tiêu chí qua cổng. Khi tài liệu này và spec khác nhau, **spec thắng**; hãy dừng lại và ghi câu hỏi vào cuối file này, đừng tự chọn.

---

## 0. Trước khi viết dòng code nào

1. Đọc `AGENTS.md` (gốc repo), toàn bộ `spec.md`, `plan.md` của 008, và `docs/current/ASSISTANT_FLOW_SPEC.md` mục 134–135.
2. Working tree đang có thay đổi chưa commit của 008 nền (xem `git status`). **Không** revert, stash, hay format lại các file đó. Chỉ sửa đúng chỗ ghi trong tài liệu này.
3. Ranh giới không được vượt (trích AGENTS.md, áp dụng cho mọi task dưới đây):
   - Không tự Save, không xóa nguyên hàng worksheet, không chạy mã tùy ý, không ghi ngoài vùng đã duyệt.
   - Xóa dòng trùng **chỉ** trong Excel Table đã định danh, sau **hai** bước: xác nhận khóa, rồi **Xác nhận xóa N dòng** cho đúng bản đề xuất.
   - Kiểm tra vùng, đo lại, xác nhận khóa đều **chỉ đọc**, không cấp quyền ghi.
   - Không log giá trị ô, đường dẫn riêng hay toàn bộ workbook. Log chỉ chứa mã lý do, số đếm, ID kỹ thuật, fingerprint.
   - Không nới guard, TTL hay giới hạn để test chạy được. Không dùng workbook thật của người dùng làm fixture.
4. Quy trình mỗi task: **viết ca đỏ → chạy thấy đỏ → sửa nhỏ nhất → chạy xanh → chạy hành trình bị ảnh hưởng (thành công + phục hồi)**. Ca mới Python phải được thêm vào `tests/required_cases.json` (giữ thứ tự alphabet như file hiện có). Không xóa ca cũ trừ khi có ca thay thế kiểm cùng hành vi.
5. Lệnh kiểm nhanh dùng xuyên suốt:
   ```
   node tests/taskpane/taskpane_assistant_understand.js
   node tests/taskpane/taskpane_assistant_journey.js
   node tests/taskpane/taskpane_preparation_runtime.js
   node tests/taskpane/taskpane_preparation_bridge.js
   py -m unittest tests.unit.test_preparation_packages -v
   py -m unittest tests.unit.test_assistant_quality_repair tests.unit.test_assistant_quality_repair_attempt -v
   py -m unittest tests.integration.test_assistant_quality_repair_api -v
   py -m unittest tests.integration.test_preparation_direct tests.integration.test_preparation_mutation tests.unit.test_preparation_journal -v
   py -m unittest tests.contracts.test_coordinator_dispatch tests.integration.test_assistant_flow_api.AssistantFlowApiTests.test_all_routes_registered_with_central_authorization_and_slots -v
   py -m unittest tests.taskpane.test_taskpane_js -v
   ```
   Cổng cuối: `py tools/run_checks.py fast`, `py tools/run_checks.py runtime`, `py -m unittest discover -s tests -v`.

---

## 1. Yêu cầu của người dùng và chỗ code đang lệch

| # | Người dùng yêu cầu | Code hiện tại | Phải đổi |
| --- | --- | --- | --- |
| 1 | Kiểm tra điều kiện **trước** khi mở phần chọn khóa. Vùng ô thường thì nói rõ. Vùng đã đổi thì có **Đo lại dữ liệu** ngay tại `product_id`. Vùng đủ điều kiện thì hiện gọn **Khóa đề xuất: product_id** và **Đổi khóa**. Câu hỏi: *“Mỗi product_id có đại diện cho đúng một sản phẩm không?”*. `product_name` duy nhất trong lần đo **chưa** phải khóa nghiệp vụ. | `assistant_understand.js::renderDuplicateAction` (dòng 286–344): bấm **Xử lý dòng trùng** mở ngay danh sách checkbox mọi cột, không kiểm tra gì. Vùng thường/đổi chỉ bị chặn muộn ở `propose-delete` với một câu lỗi chung. Thẻ bảng còn hiện `grain.text` tự suy (“Mỗi dòng ứng với một product_name”) như một kết luận. | Thêm bước **precheck** chỉ đọc (§3, AQ-T09). Form khóa chỉ mở khi `eligible`. Hiển thị gọn khóa đề xuất. Checkbox chỉ mở khi bấm **Đổi khóa**. |
| 2 | Tách số dòng bị ảnh hưởng khỏi số được phép xóa. “44 dòng có mã trùng” đếm cả dòng giữ. Sau xác nhận khóa: số bản sao giống hệt có thể xóa và số dòng cùng mã khác thông tin cần xác minh. Giữ **Xác nhận xóa N dòng**. | `renderDeleteReview` (257–284) chỉ liệt kê giữ/xóa/xung đột theo nhóm, không có các số tổng tách riêng. Cảnh báo gốc hiện `message` “44 dòng có mã trùng” không giải thích. | Server trả thêm số đếm (§4.3). View hiện 4 số tách bạch (§5.3, AQ-T10). |
| 3 | Trạng thái ngay tại cảnh báo: **Đang ghi** → **Đang kiểm tra lại** → **Đã xử lý** nếu hết, hoặc **Đã sửa 5.199 ô · 1 ô cần xác minh**. Ca xóa theo khóa ghép thành công nhưng `product_id` vẫn trùng phải hiện **Đã xóa 1 dòng · product_id vẫn còn trùng**. | `renderRepairResult` (180–214) vẽ vào hộp chung `#assistant-understand-repair-result`, chỉ có “Đang xử lý cảnh báo…”, và **trạng thái lấy từ kết quả tính trước** (`verified`/`partial_expected`), không xét phép đo lại. Vì vậy ca khóa ghép đang hiện sai “Đã xử lý 1 dòng”. Khi đo lại thất bại sau ghi đã xác minh, `flowQualityRepair` trả `write_unknown`, gộp hai việc khác nhau (vi phạm AQ-R07). | Thêm callback tiến độ, biên nhận gắn vào vị trí cảnh báo, và hàm đánh giá kết quả từ phép đo mới (§6, AQ-T11). |
| 4 | CSV nhập mới thành Excel Table ngay từ đầu, để xử lý trùng đi thẳng tới xác nhận khóa. Dữ liệu đã nhập trước đó vẫn chuyển riêng. | `preparation_runtime.js::importReviewedSources` (659–729) chỉ ghi giá trị vào sheet mới. Không có Table. Receipt và server không kiểm Table. | Tạo Table trong cùng lượt ghi, đọc lại, đưa bằng chứng Table vào receipt, server xác minh (§2, AQ-T08). |

**Ví dụ chuẩn dùng xuyên suốt** (fixture P100/P200, sheet `dim_products`, Table `tbl_dim_products` tại `A1:C5`):

| Dòng Excel | product_id | product_name | price |
| --- | --- | --- | --- |
| 1 | *(tiêu đề)* | | |
| 2 | P100 | Bút xanh | 10000 |
| 3 | P100 | Bút xanh | 10000 |
| 4 | P200 | Bút đỏ | 12000 |
| 5 | P200 | Bút đỏ | 15000 |

Kỳ vọng độc lập sau khi xác nhận khóa `product_id`: **4** dòng thuộc nhóm trùng, **1** bản sao giống hệt đề xuất xóa (dòng 3, giữ dòng 2), **2** dòng cùng mã khác thông tin cần xác minh (dòng 4, 5), **0** dòng thiếu khóa. Nút: **Xác nhận xóa 1 dòng**. Sau xóa và đo lại: `product_id` vẫn trùng (P200), nên kết quả là **Đã xóa 1 dòng · product_id vẫn còn trùng**, không phải **Đã xử lý**.

Ca khóa ghép tái hiện lỗi của người dùng: thêm cột `size`, dữ liệu `P100,S` ×2 giống hệt và `P100,M` ×1. Khóa `product_id + size` cho 1 bản sao xóa, 0 xung đột. Sau đo lại, `product_id` vẫn trùng (`P100,S` và `P100,M`), nên hiện **Đã xóa 1 dòng · product_id vẫn còn trùng**.

---

## 2. AQ-T08 · Nhập CSV thành Excel Table

### 2.1 Luồng

```
Bấm "Nhập vào workbook"
 └ bridge.importSelection → inventory → review-import → packages (server)
     └ server: kiểm tiêu đề tương thích Table cho từng CSV
          ├ không tương thích → file "skipped" với mã lý do, KHÔNG có trong packages
          └ tương thích → package.sheets[i].table = {headerHash, rowCount, columnCount}
 └ performImport → approve → direct-begin/begin (server lưu expectedTables)
 └ runtime.importReviewedSources
     ├ trước authorize: đặt tên Table duy nhất cho từng CSV sheet (không ghi)
     ├ authorize (tiêu thụ permit)
     ├ với mỗi CSV sheet: worksheets.add → numberFormat → values → tables.add(range, true)
     │   → table.name = tên đã đặt, showTotals = false → sync
     ├ đọc lại: tables của sheet mới (id, name, range, showHeaders, showTotals, headers)
     └ capture(after) như hiện tại
 └ receipt.tables gửi lên direct-complete/complete
     └ server: verified chỉ khi fingerprint khớp VÀ mỗi CSV sheet có đúng 1 Table đúng khung
 └ onImported → readWorkbook → quét và đo lại (luồng hiện có)
```

### 2.2 Server: tiêu đề tương thích Table

File `pbip_assistant/sources/preparation/packages.py`.

- Thêm vào `_SKIP_MESSAGES` (dòng 183–194):
  - `"CSV_TABLE_EMPTY": "CSV chỉ có dòng tiêu đề. Excel Table cần ít nhất một dòng dữ liệu."`
  - `"CSV_TABLE_HEADER": "Tên cột sau khi chuẩn hóa không hợp lệ cho Excel Table."`
- Trong `build_packages`, sau `_csv_frame` (dòng 290) và trước khi append sheet, gọi hàm mới `_table_header_issue(frame) -> str | None`:
  - `len(values) < 2` → `CSV_TABLE_EMPTY`.
  - Với mỗi ô tiêu đề `h = values[0][c]`: không phải `str`, rỗng, `h != h.strip()`, chứa ký tự điều khiển `\x00-\x1f`, hoặc `len(h) > 255` → `CSV_TABLE_HEADER`.
  - `len({h.casefold()}) != width` → `CSV_TABLE_HEADER` (inventory đã chặn trùng sau `strip`, đây là chốt chặn thứ hai).
  - Có lỗi thì `files.append(_skipped(entry["fileId"], entry["fileName"], code))` và `continue`, giống nhánh `REQUEST_LIMIT` hiện có. File bị bỏ qua **trước** khi có lệnh ghi.
- Với sheet hợp lệ thêm `"table": {"rowCount": len(values), "columnCount": width, "headerHash": canonical_hash(values[0])}` vào phần tử `package["sheets"]`. Dùng `canonical_hash` có sẵn trong repo (`sources/assistant_ingest.py`). Không thêm trường nào chứa nội dung tiêu đề thô ngoài `values` đã có.
- XLSX giữ nguyên luồng hiện có (không có `table`).

### 2.3 Server: lưu kỳ vọng và xác minh receipt

- `sources/preparation/direct.py::direct_begin` (41–74): sau khi có `packages`, dựng
  `a["expectedTables"] = [{"targetName": s["targetName"], "rowCount": ..., "columnCount": ..., "headerHash": ...} for csv sheets]`.
  Không pop trường này ở `direct_write_ready` (dòng 91 chỉ pop `writePermit, packages, changes, target, targetCopies`); nó chỉ chứa hash và số đếm.
- `direct_complete` (97–134): `verified` chỉ đúng khi điều kiện hiện có đúng **và** `_tables_verified(a, after_ids, receipt.get("tables"))` đúng:
  - Với mỗi phần tử `expectedTables`: `sheetId = after_ids[targetName]`. Trong `receipt.tables` có **đúng một** phần tử với `sheetId` đó, `rowIndex == 0`, `columnIndex == 0`, `rowCount`/`columnCount` khớp, `showHeaders is True`, `showTotals is False`, `tableId` là chuỗi không rỗng, `name` bắt đầu bằng `tbl_`. Server **tự tính** `canonical_hash(sheet["values"][0])` từ `after_image` của sheet đó và so với `headerHash` đã lưu; client không gửi hash.
  - Không CSV sheet nào có Table thứ hai.
  - Không thỏa thì đi nhánh `partial_unknown` như hiện tại (không báo thành công, không cấp permit mới, không phát lại).
- `sources/preparation/mutation.py` (nhánh backup, khoảng dòng 420–520) và `journal.py` (dòng ~206, ~324): áp dụng đúng cùng kiểm tra cho `kind == "import"`. Tách `_tables_verified` thành hàm module-level dùng chung cho cả hai owner, đặt trong `direct.py` hoặc một file nhỏ cạnh đó.
- `pbip_assistant/schemas/preparation.schema.json` `$defs/receipt` (dòng ~287–335): thêm thuộc tính **không bắt buộc** `tables`, mảng tối đa 200 phần tử, mỗi phần tử `additionalProperties: false` với `sheetId` (`worksheetId`), `tableId` (string 1–128), `name` (string 1–255), `rowIndex`, `columnIndex`, `rowCount`, `columnCount` (`counter`), `showHeaders`, `showTotals` (boolean). Không có `headerHash` trong receipt. Không thêm `tables` vào `required`, để receipt `prewrite_failed/partial_unknown` cũ vẫn hợp lệ.

### 2.4 Runtime: tạo Table

File `pbip_assistant/excel_addin/preparation_runtime.js::importReviewedSources`.

- **Đặt tên trước authorize** (sau vòng kiểm package, trước dòng 699). Hàm thuần `tableNameFor(targetName, occupied)`:
  1. `base = "tbl_" + targetName.normalize("NFC").replace(/[^\p{L}\p{N}_.]/gu, "_")`, cắt còn tối đa 250 ký tự (không cắt đôi cặp surrogate).
  2. Nếu `base.toLowerCase()` đã có trong `occupied` (gồm `tableNames` + `namespaceNames` đã load ở dòng 663–668 + tên đã cấp trong lượt này) thì thử `base + "_2"`, `"_3"`, …
  3. Thêm tên đã chọn vào `occupied`.
  Tiền tố `tbl_` bảo đảm ký tự đầu hợp lệ và tên không trông giống địa chỉ ô (`A1`, `R1C1`). Ví dụ: sheet `dim_products` → `tbl_dim_products`.
- **Ghi** (thay dòng 705–709 cho CSV):
  ```js
  const sheet = context.workbook.worksheets.add(s.targetName);
  const range = sheet.getRangeByIndexes(0, 0, s.values.length, s.values[0].length);
  range.numberFormat = clone(s.numberFormats); await context.sync();
  range.values = clone(s.values);
  const table = sheet.tables.add(range, true);
  table.name = s.tableName; table.showTotals = false;
  sheet.load("id"); table.load("id"); await context.sync();
  ```
- **Đọc lại** ngay sau khi chèn nhóm, trước `capture(after)`: với mỗi CSV sheet, load `tables.items/id,name,showHeaders,showTotals`, `getRange()` của từng table (`rowIndex,columnIndex,rowCount,columnCount`) và `getHeaderRowRange().values`. Bắt buộc: đúng 1 table, khung `0,0,len(values),width`, header đọc lại `canonical()` bằng `s.values[0]`, `showHeaders === true`, `showTotals === false`. Sai thì `throw Error(...)`, khối `catch` hiện có biến thành `DP_PARTIAL_UNKNOWN` vì `started = true`.
- Trả `tables` trong kết quả: `{phase:"verified", operation:"import", before, after, createdSheetIds, tables:[{sheetId, tableId, name, rowIndex, columnIndex, rowCount, columnCount, showHeaders, showTotals}]}`. Client không tính hash tiêu đề; server tự tính từ `after_image` (§2.3).
- `pbip_assistant/excel_addin/preparation_bridge.js::receipt` (dòng 56–60): thêm `tables: result.tables || []`.
- `redo` của import (dòng 757–758) dùng lại `importReviewedSources`, nên tự có Table. Undo xóa cả sheet nên Table đi theo, không cần sửa.

### 2.5 Báo cáo nhập

`assistant_browser.js::renderReport` đã hiện mục **Bỏ qua** từ `file.issues[0].message`. Thêm vào map lý do tiếng Việt (nếu file đang có `REASON_LABELS` hoặc map tương tự cho issues; nếu không có, hiện `message` server):
- `CSV_TABLE_EMPTY` → “Chỉ có dòng tiêu đề, chưa tạo được Excel Table.”
- `CSV_TABLE_HEADER` → “Tên cột sau khi chuẩn hóa không hợp lệ cho Excel Table.”

Tóm tắt thành công giữ dạng hiện tại, thêm hậu tố: `Đã nhập 2 file → 2 sheet · 2 Excel Table`.

### 2.6 Ca kiểm AQ-T08 (viết đỏ trước)

| Tầng | File | Ca |
| --- | --- | --- |
| Unit Python | `tests/unit/test_preparation_packages.py` | Header-only → `CSV_TABLE_EMPTY`. Khoảng trắng đầu/cuối được cắt và báo trước–sau. Tiêu đề sau chuẩn hóa quá 255 ký tự hoặc trùng thì bị bỏ qua. Trong batch CSV và XLSX, Table mới theo hợp đồng CSV. |
| HTTP | `tests/integration/test_preparation_direct.py`, `test_preparation_mutation.py` | receipt đủ `tables` đúng → `verified`; thiếu Table, Table sai khung, hai Table, `showTotals: true`, header khác → `partial_unknown` và không có permit mới; receipt `prewrite_failed` không có `tables` vẫn hợp lệ. |
| Runtime JS | `tests/taskpane/taskpane_preparation_runtime.js` | Mở rộng fake Excel hiện có: `sheet.tables.add(range, hasHeaders)` trả object có `id`, `name`, `showTotals`, `getRange()`, `getHeaderRowRange()`. Ca: tạo đúng một Table/CSV với tên `tbl_<sheet>`; tên trùng table hoặc defined name → hậu tố `_2`; `tables.add` ném lỗi sau khi đã ghi giá trị → `DP_PARTIAL_UNKNOWN`; header đọc lại khác → `DP_PARTIAL_UNKNOWN`; sheet có sẵn và các sheet khác giữ nguyên fingerprint. |
| Bridge JS | `tests/taskpane/taskpane_preparation_bridge.js` | receipt mang `tables` từ runtime. |

**Qua cổng AQ-AC08** khi các ca trên xanh và hành trình nhập hiện có (`taskpane_preparation_startup.js`, `taskpane_assistant_browser.js`) vẫn xanh.

---

## 3. AQ-T09 · Kiểm tra vùng trước khi mở phần chọn khóa

### 3.1 Luồng

```
Bấm "Xử lý dòng trùng" tại cảnh báo (vd dim_products.product_id)
 └ view: precheck = {phase:"checking"} → hiện "Đang kiểm tra vùng…" tại cảnh báo
 └ flowQualityPrecheck(request)          (taskpane_flow.js, hàm mới)
     ├ table.measuredOn.mode !== "full"  → {status:"sampled"}         (không đọc Excel)
     ├ runtime.precheckQualityDelete(window, selector)               (chỉ đọc)
     │   ├ ném quality_repair_source_stale → {status:"source_changed", reasonCode:"native_changed"}
     │   ├ ném quality_repair_unsupported(reason) → {status:"unsupported", reasonCode:reason}
     │   └ trả {snapshot, nativeReason|null}
     └ POST /api/assistant/quality/repair/precheck {…, before: snapshot, businessRows, nativeReason}
         └ server trả status theo thứ tự ưu tiên §3.3
 └ view hiển thị khối theo status (§5.2)
     └ eligible → "Khóa đề xuất: product_id" · câu hỏi · [Đúng, dùng khóa này] [Đổi khóa] [Hủy]
```

Precheck **không** tạo attempt, không tiêu thụ quyền, không gọi Codex, không chịu hạn mức Codex.

### 3.2 Runtime chỉ đọc

File `preparation_runtime.js`.

- Gắn `reason` cho mọi lỗi `qualityUnsupported`: đổi `qualityUnsupported = (message, reason) => Object.assign(failure("quality_repair_unsupported", message), {reason})`. Mã lý do dùng chung client/server:

| reason | Chỗ ném hiện tại | Ý nghĩa |
| --- | --- | --- |
| `excel_api` | `qualityHost` | Excel không hỗ trợ ExcelApi 1.14 |
| `workbook_guard` | dòng 218–221 | Workbook chỉ đọc/bảo vệ, có query/pivot, không rõ hệ ngày |
| `sheet_protected` | dòng 230–232 | Sheet bị bảo vệ hoặc trống |
| `table_not_exact` | dòng 245–248 | Sheet có Excel Table nhưng Table không trùng khớp toàn bộ vùng dữ liệu |
| `table_headers` | dòng 256–258 | Table ẩn tiêu đề hoặc thiếu ID |
| `merged_or_array` | dòng 269–271 | Có ô gộp, công thức mảng hoặc spill |
| `scope_limit` | `qualitySheetImage` | Vượt giới hạn kiểm |
| `totals_or_filter` | `qualityWritePlan` nhánh delete | Table có dòng tổng hoặc đang lọc |
| `formula_or_error` | `qualityWritePlan` nhánh delete | Có công thức hoặc ô lỗi |
| `cells_below_table` | `qualityWritePlan` dòng 349–355 và `assertQualityDependencyFree` dòng 372 | Có dữ liệu/định dạng ngay dưới Table |
| `data_validation` | `assertQualityDependencyFree` dòng 371 | Có data validation |
| `dependents` | `assertQualityDependencyFree` dòng 380 | Có công thức khác phụ thuộc vùng này |

- Tách phần kiểm delete **không phụ thuộc danh sách dòng** của `qualityWritePlan` (dòng 331–338 trừ các điều kiện về `plan.deleteRows`, cùng vòng 349–355) thành `qualityDeleteEligibility(current) -> reason|null`. `qualityWritePlan` gọi lại hàm này nên hành vi ghi không đổi.
- Hàm mới, export cạnh `readQualityRepairTarget`:
  ```js
  async function precheckQualityDelete(environment, selector) {
    const Excel = qualityHost(environment);
    return Excel.run(async context => {
      const current = await captureQualityTarget(context, Excel, clone(selector || {}));
      if (!current.table) return {snapshot: current.snapshot, nativeReason: "plain_range"};
      let reason = qualityDeleteEligibility(current);
      if (!reason) {
        try { await assertQualityDependencyFree(context, current, {action: "delete"}); }
        catch (error) { if (error.code !== "quality_repair_unsupported") throw error; reason = error.reason; }
      }
      return {snapshot: current.snapshot, nativeReason: reason};
    });
  }
  ```
  Kiểm rằng `assertQualityDependencyFree` với `{action:"delete"}` chỉ dùng `current.body` và không cần `plan.deleteRows`. Hàm hiện tại đã như vậy.
- Thêm `precheckQualityDelete` vào `api` (dòng 827–828).

### 3.3 Server precheck

**Route mới** `/api/assistant/quality/repair/precheck`. Cần sửa đủ các chỗ sau, thiếu chỗ nào thì test contract sẽ đỏ:
- `coordinator/server.py`: thêm `"quality/repair/precheck"` vào `ASSISTANT_PATHS` (dòng 156–161). Route tự rơi vào `STATE_PATHS`. **Không** thêm vào `CODEX_JOB_PATHS` hay `EXCEL_JOB_PATHS`. Thêm `'/api/assistant/quality/repair/precheck': '_post_assistant_quality_repair_precheck'` vào bảng dispatch (dòng ~491–495).
- `coordinator/endpoints/assistant.py`: `_post_assistant_quality_repair_precheck` gọi `self.app.assistant.quality_repair_precheck(body)` qua cùng khung try/except của `_quality_repair`.
- `tests/fixtures/contracts/route_paths.json`: thêm đường dẫn theo thứ tự alphabet.
- `tests/integration/test_assistant_flow_api.py` dòng ~272–276: thêm `assertNotIn(".../precheck", CODEX_JOB_PATHS)` và `assertNotIn(..., EXCEL_JOB_PATHS)`.

**Hợp đồng request** (đóng, `set(body) == expected`, sai thì `INVALID_REQUEST`):
```json
{"action": "precheck-delete", "tableId": "…", "warningId": "dw_…", "profileHash": "sha256:…",
 "before": { …snapshot đúng 15 trường như _validate_target… }, "businessRows": [[…]],
 "nativeReason": null | "plain_range" | "<reason ở bảng §3.2>"}
```

**Hợp đồng response**:
```json
{"status": "eligible" | "plain_range" | "source_changed" | "sampled" | "unsupported",
 "reasonCode": "…" | null,
 "suggestedKey": ["product_id"],
 "measuredUniqueColumns": ["product_name"],
 "worksheetRowOffset": 1}
```
`suggestedKey` và `measuredUniqueColumns` chỉ có khi `eligible`; các status khác trả `[]`.

**Thứ tự quyết định**, trong `AssistantQualityRepairSession.quality_repair_precheck` (file `assistant_quality_repair_session.py`), giữ `self._lock` suốt hàm, không gọi runner:
1. `_guard_quality_repair_refresh()` lỗi, không `_workbook_only`, thiếu model/profile, hoặc `profileHash` lệch → `source_changed / measurement_stale`.
2. Không tìm thấy warning `(warningId, tableId)`, warning không còn `level == 1`, hoặc mã không thuộc `DQ_DUPLICATE_KEY`/`DQ_DUPLICATE_ROW` → `source_changed / warning_gone`.
3. `table.measuredOn.mode != "full"` → `sampled / sampled`.
4. Không tìm thấy raw table → `source_changed / table_gone`.
5. Gọi `_validate_target(before, raw, businessRows, delete=False)`, bắt `InputError`:
   - `before.tableId` khác null nhưng `raw.qualityNative.tableId` là null → `source_changed / converted_to_table`. Đây là ca người dùng vừa Ctrl+T sau lần đo.
   - còn lại → `source_changed / values_changed`.
   Tách một hàm phân loại nhỏ thay vì đọc message lỗi. Gợi ý: kiểm `tableId` trước khi gọi `_validate_target`.
6. `nativeReason == "plain_range"` hoặc `before.tableId is None` → `plain_range / plain_range`.
7. `nativeReason` khác null → `unsupported / nativeReason`. Server tự kiểm `formulaCells`/`valueTypes` như nhánh `delete` của `_validate_target` → `unsupported / formula_or_error`.
8. Còn lại → `eligible`.

**Khóa đề xuất** (AQ-R08):
- `DQ_DUPLICATE_KEY` → `warning["columns"]` (ví dụ `["product_id"]`).
- `DQ_DUPLICATE_ROW` → `table["grain"]["keys"]` **chỉ khi** `grain.confidence == "user"`. Nếu không, lấy cột đầu tiên có tên dạng ID (dùng `_identifier_name` trong `assistant_data_model.py`, import vào). Không có thì lấy cột đầu tiên.
- **Không bao giờ** đề xuất một cột chỉ vì nó duy nhất trong lần đo.

**measuredUniqueColumns**: các cột của bảng có `"candidateKey"` trong `flags`, hoặc nằm trong `grain.keys` khi `grain.confidence != "user"`, trừ các cột thuộc `suggestedKey`. Server chỉ trả số đo; câu chữ do view tạo.

### 3.4 Chỗ gọi trong flow

`taskpane_flow.js`: thêm `async function flowQualityPrecheck(request)` cạnh `flowQualityRepair`.
- Dùng lại cách dựng `selector` và `businessRows` ở dòng 637–647. Tách thành hàm `flowQualityRepairSelector(flow, tableId)` để hai chỗ dùng chung.
- Không đặt `flow.busy` cố định suốt lượt. Đặt `flow.qualityPrecheckInFlight = true` để view khóa nút và tránh bấm đúp.
- Lỗi `OFFICE_*` hoặc mất phản hồi → `{status:"unsupported", reasonCode:"read_failed"}`. Không bao giờ coi là `eligible`.
- `taskpane.js` (khối mount, dòng 229–251): thêm `precheck: request => flowQualityPrecheck(request)`, `cancelProposal: attemptId => flowQualityRepairCancel(attemptId)` (§4.1) và `remeasure` (định nghĩa ở §6.4) vào `ReqwiseAssistantUnderstand.mount`.

### 3.5 Ca kiểm AQ-T09

| Tầng | Ca |
| --- | --- |
| Unit/HTTP Python (`tests/integration/test_assistant_quality_repair_api.py`) | Table khớp → `eligible`, `suggestedKey == ["product_id"]`, `measuredUniqueColumns == ["product_name"]`; cùng fixture dạng usedRange → `plain_range`; sửa một ô sau khi đo → `source_changed/values_changed`; đo dạng vùng thường rồi gửi snapshot có `tableId` → `source_changed/converted_to_table`; đo mẫu → `sampled`; `nativeReason="cells_below_table"` → `unsupported`; profileHash cũ → `source_changed/measurement_stale`. **Mọi ca**: `_repair_attempt` vẫn `None`, runner Codex không được gọi, `begin-write` bằng bất kỳ attemptId nào đều bị từ chối. |
| Runtime JS | `precheckQualityDelete` với Table khớp → `nativeReason null`; usedRange → `plain_range`; Table có totals, đang lọc, có validation, có ô dưới Table → reason tương ứng; hai Table chồng vùng → ném `table_not_exact`; Table bị thay bằng Table khác cùng tên nhưng khác ID → `quality_repair_source_stale`. Fake ghi nhận **0 lần gán `values`/`numberFormat`/`delete()`**. |
| View JS | Bấm **Xử lý dòng trùng**: khi đang kiểm không có checkbox; `eligible` hiện đúng khối gọn; `plain_range`, `source_changed`, `sampled`, `unsupported` hiện đúng chữ §5.2 và **không** có checkbox, **không** có nút xác nhận xóa; `source_changed` có nút **Đo lại dữ liệu** nằm trong hàng cảnh báo `dim_products.product_id` (chọn bằng `[data-column="dim_products.product_id"]`); bấm đúp chỉ gọi `precheck` một lần. |

**Qua cổng AQ-AC09** khi các ca trên xanh, và hành trình **vùng thường → Ctrl+T giả lập trong fake → Đo lại dữ liệu → precheck eligible** chạy được trong `taskpane_assistant_journey.js`.

---

## 4. AQ-T10 · Xác nhận khóa và tách số đếm

### 4.1 Luồng

```
eligible
 ├ [Đúng, dùng khóa này] → propose-delete {keyColumns: suggestedKey}
 ├ [Đổi khóa] → mở checkbox (mặc định chọn suggestedKey) → [Xác nhận khóa] → propose-delete
 └ [Hủy] → đóng khối, không gọi server
propose-delete (chỉ tính tại máy, tạo attempt "ready" có proposalHash)
 ├ deleteCount == 0 → hiện số đếm + "Chưa có bản sao giống hệt để xóa." (không có nút xóa)
 └ deleteCount > 0 → hiện số đếm + vị trí + [Xác nhận xóa N dòng] [Đổi khóa] [Hủy]
     ├ Đổi khóa/Hủy → POST quality/repair/cancel {attemptId} → server hủy attempt "ready"; view bỏ đề xuất
     └ Xác nhận xóa N dòng → confirm-delete (luồng ghi hiện có, có thêm tiến độ §6)
```

**Hủy đề xuất phía server** (plan AQ-T10: “Khóa đổi/hủy phải hủy quyền dùng đề xuất tương ứng”). Route mới `/api/assistant/quality/repair/cancel`, sửa cùng các chỗ như route precheck ở §3.3: `ASSISTANT_PATHS`, dispatch `_post_assistant_quality_repair_cancel`, `route_paths.json`, và assert không thuộc `CODEX_JOB_PATHS`/`EXCEL_JOB_PATHS`.
- Request đóng: `{"attemptId": "…"}`.
- Hàm `quality_repair_cancel(body)` trong `AssistantQualityRepairSession`, giữ `self._lock`:
  - `_repair_attempt` tồn tại, cùng id và `phase == "ready"` → đặt `self._repair_attempt = None`, trả `{"status": "cancelled"}`.
  - Không có attempt hoặc khác id → trả `{"status": "cancelled"}` (idempotent).
  - `phase` là `writing` hoặc `finished` → `AF_SPEC_STALE` “Lượt xử lý đã bắt đầu ghi, không hủy được.”
- `taskpane_flow.js`: `flowQualityRepairCancel(attemptId)` gọi route này, rồi xóa `flow.qualityRepairAttempt` nếu trùng id. View gọi hàm này khi bấm **Đổi khóa** hoặc **Hủy** lúc đang có đề xuất, khi thu gọn thẻ, khi chuyển sang **Thống kê chi tiết**, và khi model đổi. Lỗi mạng khi hủy không chặn giao diện, vì `begin-write` vẫn kiểm `proposalHash` và TTL 180 giây.
- Ca HTTP: propose → cancel → `begin-write` với attempt cũ bị từ chối `AF_SPEC_STALE`. Gọi cancel hai lần đều trả `cancelled`. Cancel sau `begin-write` bị từ chối và attempt vẫn còn để `complete`/`status` phục hồi.
- Ca view: **Đổi khóa** và **Hủy** khi đang có đề xuất gọi `cancel` đúng một lần với đúng `attemptId`.

### 4.2 Câu hỏi nghiệp vụ (AQ-R08)

Hàm thuần trong `assistant_understand.js`, export qua `api` để test:
```js
function keyQuestion(tableName, columns)
// 1 cột : "Mỗi product_id có đại diện cho đúng một sản phẩm không?"
// ≥2 cột: "Mỗi tổ hợp order_id + line_no có đại diện cho đúng một dòng đơn hàng không?"
```
Danh từ thực thể lấy từ tên bảng: bỏ tiền tố `dim_`, `fact_`, `tbl_`, tách theo `_`, tra từ cuối cùng (bỏ `s`/`es` số nhiều) trong bảng sau, không có thì dùng `"bản ghi trong bảng <tableName>"`:

| token | danh từ |
| --- | --- |
| product | sản phẩm |
| customer | khách hàng |
| order | đơn hàng |
| line, item, detail | dòng đơn hàng |
| store, shop | cửa hàng |
| supplier, vendor | nhà cung cấp |
| employee, staff | nhân viên |
| warehouse | kho |
| shipment | lô hàng |
| invoice | hóa đơn |
| category | nhóm hàng |
| region | khu vực |

Riêng `fact_sales_orders` cho `order` → “một đơn hàng”, chấp nhận được. Danh từ chỉ là câu chữ, không ảnh hưởng tính toán.

**Ghi chú số đo**: khi `measuredUniqueColumns` không rỗng, hiện thêm *“product_name không trùng trong lần đo này. Đó chỉ là số đo, chưa đủ để kết luận là khóa nghiệp vụ.”* (nhiều cột thì nối bằng `, `). Trong danh sách **Đổi khóa**, **không** chọn sẵn các cột này.

**Thẻ bảng**: trong `renderCard` (dòng 546–548), khi `grain.confidence !== "user"` và bảng có cảnh báo `DQ_DUPLICATE_KEY`/`DQ_DUPLICATE_ROW` thì hiện `Ước lượng từ lần đo: ` + `grain.text` thay cho `grain.text`. Bảng khác giữ nguyên.

### 4.3 Server: số đếm tách riêng

`assistant_quality_repair_session.py::quality_repair_start` nhánh `delete` (dòng 82–110), sau `duplicate_rows(...)`, bổ sung vào `report`:
```python
affected = len({row for g in report["duplicateGroups"] for row in [g["keepRow"], *g["removeRows"]]}
                | {row for g in report["conflictGroups"] for row in g["rows"]})
report.update(affectedRows=affected,
              deleteCount=len(report["deleteRows"]),
              keepCount=len(report["duplicateGroups"]),
              conflictRows=sum(len(g["rows"]) for g in report["conflictGroups"]),
              missingKeyCount=len(report["missingKeyRows"]),
              keyColumns=list(columns),
              worksheetColumnOffset=before["columnIndex"])
```
**Đổi thuật toán `duplicate_rows`** (`sources/assistant_quality_repair.py` dòng 143–187), theo quyết định của người dùng ngày 2026-11-29. Khóa đã xác nhận thì mọi dòng trùng khóa là lỗi, nên bản sao giống hệt luôn xóa được, kể cả khi nhóm có dòng khác:
```python
for group in groups.values():              # các dòng cùng khóa, theo thứ tự nguồn
    if len(group) < 2: continue
    clusters = {}                           # bộ dòng giống hệt: typed record + number formats
    for index in group:
        clusters.setdefault(signature(index), []).append(index)
    for members in clusters.values():       # dict giữ thứ tự xuất hiện đầu tiên
        if len(members) > 1:
            duplicates.append({"keepRow": members[0], "removeRows": members[1:]})
            deletes.extend(members[1:])
    if len(clusters) > 1:
        conflicts.append({"rows": sorted(members[0] for members in clusters.values())})
```
`conflictGroups[].rows` giờ chỉ chứa **các dòng còn lại sau xóa**, mỗi bộ một dòng, không chứa dòng sẽ xóa. Phép ánh xạ `retained_row` ở `quality_repair_start` dòng 100–106 vẫn đúng. `qualityWritePlan` phía runtime (dòng 339–347, “mỗi dòng xóa phải có bản giống hệt đứng trước được giữ”) vẫn thỏa, không cần sửa. Ca unit `test_composite_key_skips_missing_keys_and_retains_entire_conflict_group` phải **sửa kỳ vọng** theo quy tắc mới và đổi tên thành `test_composite_key_skips_missing_keys_and_deletes_exact_copies_inside_conflict_group`. Cập nhật tên trong `tests/required_cases.json`. Đây là thay ca có ca thay thế, không phải xóa ca.

Các trường này phải có **cả** ở response `needs_verification` (khi `deleteCount == 0`) **và** `review_required`. Nhánh normalize thêm `worksheetColumnOffset=before["columnIndex"] + index` để view dựng địa chỉ ô (§6.3).

Cảnh báo gốc không đổi `message` ở profile, để tránh đổi hash và các schema. View tự viết lại chữ cho cảnh báo trùng (§5.1).

### 4.4 Ca kiểm AQ-T10

| Tầng | Ca (kỳ vọng tính tay, không lấy từ code) |
| --- | --- |
| HTTP | P100/P200, khóa `product_id` → `affectedRows 4, deleteCount 1, keepCount 1, conflictRows 2, missingKeyCount 0, deleteRows [1]`; thêm dòng `product_id` trống → `missingKeyCount 1`, `affectedRows` vẫn 4; bảng không trùng theo khóa `product_name` → `needs_verification` với `deleteCount 0`, `affectedRows 0`, không có `attemptId`; khóa ghép `product_id + size` theo ví dụ §1 → `affectedRows 2, deleteCount 1, conflictRows 0`; nhóm `P300` 3 dòng (dòng 6, 7 giống hệt; dòng 8 khác giá) → `deleteCount 1` (xóa dòng 7), `keepCount 1`, `conflictRows 2` (dòng 6, 8), `affectedRows 3`; sau xóa, phép đo lại vẫn có `DQ_DUPLICATE_KEY` trên `product_id`. |
| View JS | Sau **Đúng, dùng khóa này** hiện đúng 4 dòng chữ §5.3 với số `4 / 1 / 2`, vị trí `Giữ dòng 2, xóa dòng 3`, `Cần xác minh: dòng 4, 5`, nút **Xác nhận xóa 1 dòng**. **Đổi khóa** mở checkbox, `product_id` được chọn sẵn, `product_name` không. **Hủy** ở bất kỳ bước nào không gọi `repair`. Model đổi (`dataModelHash` mới) làm mất đề xuất đang hiện. `keyQuestion` cho các tên bảng mẫu ở §4.2. |
| Journey JS | Xác nhận khóa rồi **Hủy** → gọi `applyQualityRepair` 0 lần, fake vẫn đủ 4 dòng. |

**Qua cổng AQ-AC10.**

---

## 5. Chữ hiển thị (dùng đúng nguyên văn)

Số dùng `new Intl.NumberFormat("vi-VN").format(n)` → `5.199`, `5.200`. Mỗi khối dưới đây vẽ **trong hàng cảnh báo** (phần tử `.understand-column` chứa cảnh báo), ngay sau nhãn đích `.understand-repair-target`. Mỗi khối có `role="status"` và `aria-live="polite"`.

### 5.1 Cảnh báo trùng khi chưa xác nhận khóa

- `DQ_DUPLICATE_KEY`: `{count} dòng nằm trong nhóm có {column} trùng (tính cả dòng sẽ giữ).`
- `DQ_DUPLICATE_ROW`: `{count} dòng trùng hoàn toàn với dòng khác.` (giữ ý nghĩa cũ)
- Nút: **Xử lý dòng trùng**.

### 5.2 Kết quả precheck

| status / reason | Chữ | Hành động |
| --- | --- | --- |
| checking | `Đang kiểm tra vùng…` | không |
| `plain_range` | `{sheet} là vùng ô thường, chưa phải Excel Table. Add-in chỉ xóa dòng trong Excel Table để giữ nguyên dữ liệu xung quanh.` · `Chọn vùng dữ liệu trong Excel, bấm Ctrl+T (chọn “My table has headers”), rồi bấm Đo lại dữ liệu.` | **Đo lại dữ liệu** · **Hủy** |
| `source_changed / values_changed` | `Dữ liệu trong Excel đã thay đổi sau lần đo. Đo lại để cập nhật cảnh báo trước khi xử lý.` | **Đo lại dữ liệu** |
| `source_changed / converted_to_table` | `Vùng này vừa được chuyển thành Excel Table. Đo lại dữ liệu để tiếp tục.` | **Đo lại dữ liệu** |
| `source_changed / measurement_stale, warning_gone, table_gone, native_changed` | `Kết quả đo không còn khớp workbook hiện tại. Đo lại dữ liệu để tiếp tục.` | **Đo lại dữ liệu** |
| `sampled` | `Bảng mới được đo trên một phần dữ liệu. Đo toàn bộ trước khi xử lý dòng trùng.` | **Đo lại dữ liệu** |
| `unsupported / <reason>` | `Chưa hỗ trợ xóa dòng trong vùng này: {lý do}.` với lý do: `table_not_exact` “Excel Table không trùng khớp toàn bộ vùng dữ liệu của sheet”; `totals_or_filter` “Table đang có dòng tổng hoặc đang lọc”; `formula_or_error` “bảng có công thức hoặc ô lỗi”; `cells_below_table` “có dữ liệu hoặc định dạng ngay dưới Table”; `data_validation` “vùng có kiểm tra dữ liệu (data validation)”; `dependents` “có công thức khác đang tham chiếu vùng này”; `merged_or_array` “có ô gộp hoặc công thức mảng”; `sheet_protected`, `workbook_guard` “workbook hoặc sheet đang được bảo vệ hoặc có kết nối dữ liệu”; `table_headers` “Table đang ẩn dòng tiêu đề”; `scope_limit` “bảng vượt giới hạn kiểm tra”; `excel_api`, `read_failed` “chưa đọc được vùng trong Excel”. | **Đo lại dữ liệu** · **Hủy** |
| `eligible` | Dòng 1: `Khóa đề xuất: {cột + cột}` · Dòng 2: câu `keyQuestion` · Dòng 3 (nếu có): ghi chú số đo §4.2 | **Đúng, dùng khóa này** · **Đổi khóa** · **Hủy** |

Khi `Đổi khóa`: legend `Chọn một hoặc nhiều cột làm khóa`, nút **Xác nhận khóa** (vô hiệu khi chưa chọn cột nào), câu hỏi cập nhật theo lựa chọn hiện tại.

### 5.3 Sau khi xác nhận khóa

```
Khóa đã xác nhận: product_id
4 dòng thuộc nhóm có product_id trùng
1 bản sao giống hệt có thể xóa · giữ dòng đầu của mỗi bộ giống hệt
2 dòng cùng product_id nhưng khác thông tin, cần xác minh
(nếu có) 1 dòng thiếu khóa, cần xác minh
Giữ dòng 2, xóa dòng 3.                     ← mỗi nhóm một dòng, tối đa 10, sau đó "và N nhóm khác"
Cần xác minh: dòng 4, 5                      ← tối đa 20 số dòng, sau đó "và N dòng khác"
Vị trí hiển thị theo số dòng Excel.
[Xác nhận xóa 1 dòng] [Đổi khóa] [Hủy]
```
Khi `deleteCount == 0` thay hai dòng cuối bằng `Chưa có bản sao giống hệt để xóa. Các dòng trên cần bạn xác minh trong Excel.` và chỉ còn **Đổi khóa** · **Hủy**.

### 5.4 Tiến độ và kết quả

| Pha / kết quả | Chữ chính | Chữ phụ / hành động |
| --- | --- | --- |
| preparing (normalize) | `AI đang chọn quy tắc…` | — |
| preparing (delete) | `Đang chuẩn bị…` | — |
| writing | `Đang ghi` | — |
| verifying | `Đang kiểm tra lại` | — |
| Sửa ngày giờ, lỗi gốc đã hết | `Đã xử lý` | `Đã sửa {changed} ô` |
| Sửa ngày giờ, còn ngoại lệ | `Đã sửa {changed} ô · {unresolved} ô cần xác minh` | `Ô cần xác minh: E5201` (tối đa 10, rồi `và N ô khác`) · `{unchanged} ô đã đúng kiểu · {blank} ô trống` |
| Xóa trùng, lỗi gốc đã hết | `Đã xử lý` | `Đã xóa {changed} dòng` |
| Xóa trùng, lỗi gốc còn | `Đã xóa {changed} dòng · {column} vẫn còn trùng` (DQ_DUPLICATE_ROW: `· vẫn còn dòng trùng hoàn toàn`) | Nếu `conflictRows > 0`: `{conflictRows} dòng cùng khóa nhưng khác thông tin, cần xác minh.` |
| Đã ghi xác minh, đo lại thất bại | `Đã sửa {changed} ô · Cần đo lại dữ liệu` / `Đã xóa {changed} dòng · Cần đo lại dữ liệu` | **Đo lại dữ liệu** |
| Đã ghi xác minh, đo lại chỉ trên mẫu | `… · Chưa đo toàn bộ, chưa thể kết luận cảnh báo đã hết` | **Đo lại dữ liệu** |
| Dừng trước ghi | `Chưa xử lý được` | lý do; nếu stale thì **Đo lại dữ liệu** |
| Ghi chưa rõ | `Chưa xác minh được kết quả ghi` | **Đọc lại để kiểm tra** (giữ nút recover hiện có) |
| Thiếu quyền đọc mẫu | `Cần quyền đọc mẫu để dùng AI` | disclosure hiện có |

---

## 6. AQ-T11 · Tiến độ và kết quả tại cảnh báo

### 6.1 Callback tiến độ

`taskpane_flow.js::flowQualityRepair(request, refresh, onPhase = () => {})`:
- Gọi `onPhase("preparing")` ngay đầu lượt (sau các guard).
- Trong callback `authorize` (dòng 670–688), **sau** khi `begin-write` trả `permitted === true` và plan khớp → `onPhase("writing")` rồi `return true`.
- Sau `complete` trả `verified` (dòng 690), trước `refresh()` → `onPhase("verifying")`.
- `taskpane.js` truyền `onPhase` từ view: `repair: (request, onPhase) => flowQualityRepair(request, refreshAfterRepair, onPhase)`.
- View `submitRepair` truyền `phase => { pendingPhase = phase; render(); }`.

### 6.2 Đo lại sau ghi và kết quả trả về

Sửa nhánh `if (result.refreshRequired)` (dòng 702–718):
- Refresh thành công:
  - `flow.qualityRepairPending = false; flow.qualityRepairAttempt = null;`
  - trả `{...result, remeasured: true, modelVersion: state.flow.dataModel?.dataModelHash || null}`.
- Refresh thất bại **khi `result.status === "verified"`**:
  - vẫn `flowInvalidateSourceAuthority(flow)`. Hàm này xóa model/kế hoạch, nên Đề bài và tính toán phụ thuộc bị khóa.
  - `flow.qualityRepairPending = false`, vì lượt ghi đã xác minh.
  - đặt `flow.remeasureRequired = true`.
  - trả `{...result, remeasured: false, message: "Chưa đo lại được dữ liệu đã ghi."}`.
  - **Không** trả `write_unknown` (AQ-R07).
- Refresh thất bại khi `result.status !== "verified"` (nhánh recover `failed`): giữ hành vi hiện tại.
- `showProblem` trong `taskpane.js` (dòng 222–226): thêm điều kiện chặn `state.flow.remeasureRequired`. Mọi phép đo thành công (`flowUnderstand` trả kết quả) đặt `flow.remeasureRequired = false`.

### 6.3 Biên nhận gắn vào cảnh báo

Thay `repairResult` toàn cục trong `assistant_understand.js` bằng `receipts = new Map()`:
- Khóa: `anchorKey(tableName, column)` = `tableName + "\u0000" + (column ?? "")`. Dùng `tableName` vì warning id đổi khi mã cảnh báo đổi (`DQ_DATE_AS_TEXT` → `DQ_MIXED_TYPE`), còn `tableId` = `src_` + hash(name + origin) ổn định theo tên.
- Giá trị: `{phase, result, family: "date" | "duplicate", originalCode, column, tableName, keyColumns, modelVersion}`.
- Đang chạy: `{phase: "preparing" | "writing" | "verifying"}` và vẽ chữ §5.4.
- Xong: lưu `result`. Nếu `result.remeasured === true` thì `modelVersion = result.modelVersion`.

**Quy tắc sống của biên nhận**:
- Biên nhận **đang chạy** (`preparing`/`writing`/`verifying`) không bao giờ bị xóa vì model đổi. Lúc lượt ghi tự đo lại, model đổi **trước** khi kết quả về.
- Biên nhận **đã xong có `modelVersion`** chỉ được vẽ khi `modelVersion === context.modelVersion`. Khi `context.modelVersion` đổi sang một giá trị khác `modelVersion` của nó thì xóa. Như vậy biên nhận sống trên đúng phép đo do chính lượt ghi tạo ra, và mất khi người dùng **Đo lại dữ liệu** độc lập hoặc nhập file mới (AQ-FR14).
- Biên nhận **đã xong không có `modelVersion`** (`write_unknown`, `remeasured === false`, dừng trước ghi) bị xóa ngay khi `render()` thấy một model **khác null** có `dataModelHash` khác lúc biên nhận được tạo. Lưu `createdOnModel = context.modelVersion` khi tạo để so.
- Thứ tự trong `render()`: (1) cập nhật context, (2) dọn biên nhận theo ba quy tắc trên, (3) vẽ.
- Đổi `sessionId` thì xóa toàn bộ `receipts` (như `changedSession` hiện tại).
- Khi có biên nhận `write_unknown`, mọi nút **AI xử lý**/**Xử lý dòng trùng** khác vẫn bị khóa (giữ `repairBlocked`).

**Hàm đánh giá kết quả thuần**, export qua `api` để test:
```js
function repairOutcome(receipt, model) -> {
  kind: "closed" | "remaining" | "sampled" | "remeasure_required" | "unknown" | "failed",
  headline, details: [string]
}
```
- `result.status === "write_unknown"` → `unknown`.
- `result.status` thuộc `failed`, `needs_verification` hoặc `grant_required` → `failed`, dùng chữ “dừng trước ghi” ở §5.4.
- `result.remeasured === false` → `remeasure_required`.
- Tìm bảng theo `tableName` trong `model.tables`. Không thấy, hoặc `measuredOn.mode !== "full"` → `sampled`.
- **Lỗi gốc còn lại**: các cảnh báo `level <= 2` của bảng đó thỏa:
  - `family === "date"`: `column === receipt.column` và `code ∈ {DQ_DATE_AS_TEXT, DQ_MIXED_TYPE}`.
  - `family === "duplicate"` và `originalCode === "DQ_DUPLICATE_KEY"`: `code === "DQ_DUPLICATE_KEY"` và `column === receipt.column`. **Cột gốc của cảnh báo**, không phải cột khóa đã chọn. Đây là chỗ sửa ca khóa ghép.
  - `family === "duplicate"` và `originalCode === "DQ_DUPLICATE_ROW"`: `code === "DQ_DUPLICATE_ROW"`.
- Không còn → `closed`. Còn → `remaining`.
- `changed` và `unresolved` lấy từ `result` (đã đọc lại khớp). **Không** tính lại từ model.
- Địa chỉ ô: `columnLetter(result.worksheetColumnOffset) + (row + result.worksheetRowOffset + 1)`. Sao `columnLetter` vào view thành hàm thuần, vì view không được gọi Office. Không có `worksheetColumnOffset` thì dùng `Dòng Excel {n}` như hiện tại.

**Vẽ**:
- `renderWarning`: nếu `receipts.get(anchorKey(table.name, warning.column))` có giá trị thì vẽ khối kết quả tại hàng đó thay cho nút hành động. Riêng ca `remaining` vẫn hiện lại nút (**AI xử lý** / **Xử lý dòng trùng**) **dưới** khối kết quả để người dùng xử lý tiếp. Ví dụ: xác nhận khóa `product_id` sau khi đã xóa theo khóa ghép.
- `renderCards` (dòng 587–595): bảng có `count === 0` nhưng có biên nhận `closed` trong `modelVersion` hiện hành vẫn được vẽ một thẻ thu gọn. Thẻ có tên bảng, huy hiệu `Đã xử lý`, và khi mở chỉ có các hàng cột mang biên nhận. Như vậy người dùng thấy **Đã xử lý** ngay tại chỗ, trong khi cảnh báo đã khỏi số cần xử lý (AQ-FR01).
- `renderAlerts` giữ nguyên: số `Có X điểm cần lưu ý, Y cần xử lý` luôn lấy từ model mới.
- Bỏ vẽ vào `#assistant-understand-repair-result`. Xóa phần tử này khỏi `taskpane.html` và sửa các test JS đang tìm nó. Dòng `Đã gửi N dòng cho lượt xử lý.` ở `renderAi` vẫn lấy `sentRows` từ biên nhận gần nhất.

### 6.4 Nút Đo lại dữ liệu

`taskpane.js`: tách closure refresh hiện có (dòng 237–241) thành `const refreshAfterRepair = async () => { state.workbook = await readWorkbook(); await bridge.scanWorkbook(); return measureWithFallback(); }`. Thêm `remeasure` cho view:
```js
remeasure: async () => {
  if (state.flow.busy || state.flow.qualityRepairInFlight) return null;
  const result = await refreshAfterRepair();
  state.flow.remeasureRequired = false;
  if (state.flow.qualityRepairPending) {        // lượt ghi chưa rõ: phiên assistant mới đã bỏ attempt cũ
    state.flow.qualityRepairPending = false;
    state.flow.qualityRepairAttempt = null;
  }
  return result;
}
```
`bridge.scanWorkbook` → `preparationBusinessHandoff` (rebind) → `AssistantSession.reset()`. Bước này đặt `_repair_attempt = None` và tạo `_repair_generation` mới (assistant_session.py dòng 174–177), nên attempt cũ không phát lại được. Quyền đọc mẫu cũng về `none`; đây là hành vi hiện có, giữ nguyên.

View: nút **Đo lại dữ liệu** gọi `remeasure()`, đặt chữ `Đang đo lại…` tại chính hàng đó. Xong thì `render()`, lúc này context mới xóa precheck và biên nhận cũ theo §6.3. Lỗi thì hiện `Chưa đo lại được dữ liệu. Thử lại.` tại hàng, giữ nút.

### 6.5 Ca kiểm AQ-T11

| Tầng | Ca |
| --- | --- |
| View JS (`taskpane_assistant_understand.js`) | (a) `repair` giả gọi `onPhase` lần lượt: thấy `Đang ghi` rồi `Đang kiểm tra lại` **trong hàng** `fact_sales_orders.order_datetime`. (b) Normalize, model mới không còn cảnh báo cột → `Đã xử lý` + `Đã sửa 5.200 ô`; badge thẻ biến mất khỏi số cần xử lý; thẻ thu gọn vẫn hiện. (c) 5.199 + 1, model mới còn `DQ_MIXED_TYPE` cùng cột → `Đã sửa 5.199 ô · 1 ô cần xác minh` và `Ô cần xác minh: E5201` (theo fixture). (d) **Ca người dùng**: khóa ghép `product_id + size`, `result.status = "verified"`, `changed = 1`, model mới còn `DQ_DUPLICATE_KEY` trên `product_id` → `Đã xóa 1 dòng · product_id vẫn còn trùng`, **không** có chữ `Đã xử lý`, nút **Xử lý dòng trùng** vẫn có. (e) `remeasured:false` → `Cần đo lại dữ liệu` + nút. (f) `write_unknown` → chữ và nút recover như cũ, các nút khác khóa. (g) Đo lại độc lập (đổi `dataModelHash` không qua repair) làm mất biên nhận. (h) Đổi `sessionId` làm mất biên nhận. (i) Phản hồi đến sau khi `sessionId` đổi không được gắn vào phiên mới (giữ guard dòng 166–169). (j) `repairOutcome` thuần cho đủ bảng nhánh §6.3. |
| Journey JS (`taskpane_assistant_journey.js`) | Full: nhập → đo → precheck → xác nhận khóa → xóa → đọc lại → đo lại → biên nhận đúng → **Tiếp tục** sang Đề bài dùng model mới. Recovery: refresh ném lỗi sau `complete` verified → `remeasureRequired`, Đề bài bị chặn, **Đo lại dữ liệu** mở lại; mất phản hồi `complete` → `write_unknown` → recover. Giữ 20 ca hiện có xanh. |
| HTTP Python | Phản hồi `propose-delete`/`start` có đủ `worksheetColumnOffset`; luồng ghi hiện có không đổi. |

**Qua cổng AQ-AC11** cùng AQ-AC02–AC06 hiện có vẫn xanh.

---

## 7. AQ-T12 · Hồi quy và Excel thật

1. `py tools/run_checks.py fast`, `py tools/run_checks.py runtime`, `py -m unittest discover -s tests -v`. Ghi exact command, số ca run/failed/errors/skipped, thời gian. Lỗi môi trường đã biết (`PARITY_FIXTURE_TIMEOUT`, socket timeout `test_03_key_limit…` có trên bản nền `40737e6`) phải được đối chứng lại trên bản nền, không tự bỏ qua.
2. Excel thật: mở rộng `tests/live/quality_repair_gate_driver.js` và kịch bản `--scenario quality_repair` của `tools/live_excel_gate.py`, **chỉ** với workbook tổng hợp do `py -m tests.live.create_fixture <out> <run-id>` tạo có marker run ID. Hành trình: **nhập CSV P100/P200 → kiểm có Table `tbl_dim_products` → đo → precheck eligible → xác nhận `product_id` → 4/1/2 → Xác nhận xóa 1 dòng → Đang ghi → Đang kiểm tra lại → `Đã xóa 1 dòng · product_id vẫn còn trùng` → Đề bài → lưu, đóng, mở lại → quét phiên mới**. Thêm ca vùng thường (CSV cũ không Table) → `plain_range` và 0 ghi; ca sửa ô sau precheck → `source_changed`. Ghi fingerprint toàn bảng trước/sau và fingerprint ngoài đích.
3. Thiếu Excel, Computer Use hay auth thì ghi **Blocked/Not run** kèm lỗi chính xác vào `acceptance.md`. Không chuyển việc kiểm cho người dùng.
4. Nếu `tools/excel_addin/manifest.xml` đổi thì đồng bộ sang `C:\AddinManifests\manifest.xml` và so SHA-256. Đợt này **không** cần đổi manifest. Không đổi version phát hành.

---

## 8. Tài liệu chủ quản cần cập nhật cùng code

- `AGENTS.md` mục Product boundaries, câu về feature 008: thêm vào cuối câu “Quality repair feature 008 …”: *“Each CSV import creates one verified Excel Table per new sheet; previously imported plain ranges are converted by the user in Excel. Duplicate precheck and key confirmation are read-only.”* Chỉ thêm, không sửa câu khác.
- `docs/current/ASSISTANT_FLOW_SPEC.md` dòng 135: đổi “sẽ tạo/chờ triển khai” thành mô tả hành vi đã làm, **chỉ sau khi** có bằng chứng.
- `docs/current/CURRENT_STATUS.md` và `acceptance.md` bảng “Đợt bổ sung 2026-11-29”: ghi bằng chứng đúng tầng (mô phỏng, HTTP hay Excel thật) cho AQ-AC08–AC12.
- `specs/003-source-import-redesign/contracts/source-import.md`: thêm `table` trong package CSV và `tables` trong receipt.

---

## 9. Những lỗi dễ mắc

- Đề xuất `product_name` làm khóa vì nó duy nhất. **Sai**, xem AQ-R08.
- Đánh giá kết quả xóa theo **cột khóa đã chọn** thay vì **cột của cảnh báo gốc**. Đây chính là lỗi người dùng tái hiện.
- Coi `verified` của attempt là “lỗi đã hết”. `verified` chỉ nghĩa là Excel đọc lại đúng bản dự kiến. Đóng lỗi cần phép đo mới **đầy đủ**.
- Để precheck tạo attempt hoặc gọi Codex. Precheck chỉ đọc.
- Bỏ qua thứ tự ưu tiên §3.3 làm bảng đo mẫu bị báo nhầm là “dữ liệu đã thay đổi”.
- Đổi `message` của finding trong profile. Việc này làm đổi `profileHash` và hàng loạt test; chữ mới làm ở view.
- Tạo Table bằng tên trùng defined name hoặc tên giống địa chỉ ô. Excel sẽ ném lỗi **sau** khi đã ghi giá trị, nên phải đặt tên trước authorize.
- CSV chỉ có tiêu đề: `tables.add` sẽ thêm một dòng trống và làm lệch fingerprint. Phải bỏ qua ở server.
- Dùng `worksheet.getRange(...).delete(Up)` hay xóa nguyên hàng. Chỉ dùng `table.rows.getItemAt(i).delete()` như hiện có.
- Hiện tiến độ trong hộp chung đầu bước thay vì ngay tại cảnh báo.

---

## 10. Thứ tự giao và điểm dừng

Cột cuối là **cổng tự kiểm**. Đạt thì làm tiếp bước sau, không dừng chờ người duyệt. Không đạt thì sửa tới khi đạt. Bị chặn bởi môi trường thì ghi Blocked và làm tiếp bước độc lập.

| Bước | Việc | Cổng tự kiểm |
| --- | --- | --- |
| 1 | AQ-T08 server (§2.2–2.3) + ca Python | Ca HTTP receipt xanh |
| 2 | AQ-T08 runtime/bridge (§2.4–2.5) + ca JS | `taskpane_preparation_runtime.js` xanh |
| 3 | AQ-T09 runtime + route + session (§3.2–3.3) | Contract route + HTTP precheck xanh |
| 4 | AQ-T09 flow + view (§3.4, §5.1–5.2) | View precheck xanh |
| 5 | AQ-T10 (§4): thuật toán nhóm, số đếm, route `cancel`, view | Ca 4/1/2, P300, khóa ghép, cancel xanh |
| 6 | AQ-T11 (§6) | Ca (d) khóa ghép xanh, journey xanh |
| 7 | AQ-T12 (§7–8) | Fast/runtime/full + live hoặc Blocked có lý do |

Sau mỗi bước, ghi trạng thái vào bảng “Đợt bổ sung” trong `acceptance.md` (Chưa chạy / Đạt ở tầng X / Blocked) và tên bước tiếp theo.

## 11. Quyết định đã chốt với người dùng (2026-11-29)

| Câu hỏi | Quyết định |
| --- | --- |
| Nhóm cùng khóa vừa có bản sao giống hệt vừa có dòng khác | Xóa bản sao giống hệt; giữ dòng khác để xác minh (§4.3, spec AQ-D04/AQ-R02). |
| Quyền đọc mẫu sau mỗi lần đo lại | Giữ như hiện tại: mỗi lần đo lại đặt quyền về chưa cấp; người dùng bấm **Cho phép** lại. Không sửa `AssistantSession.reset()`. |
| CSV không tạo được Table với tiêu đề đã duyệt | Bỏ qua cả file và nêu lý do trước khi ghi (§2.2). Tiêu đề chuẩn hóa theo §12. |
| Kiểu Table khi tạo | Dùng kiểu mặc định của Excel. Không gán `table.style`; không kiểm kiểu khi đọc lại. |

## 12. Quyết định bổ sung ngày 2026-11-30

- **Backup ngoài phạm vi.** Nghiệm thu CSV → Excel Table trên chế độ nhập trực tiếp. Giữ chế độ backup tắt ở coordinator hiện hành. Bộ xác minh gói XLSX backup từ chối Table, như ghi trong [bằng chứng](acceptance.md).
- **Tiêu đề CSV.** Dùng phần cắt khoảng trắng ở đầu/cuối của `build_typed_frame`. Tên Excel là kết quả chuẩn hóa, giữ khoảng trắng ở giữa. Báo từng tên trước–sau theo tệp qua `headerChanges`; bỏ qua tệp nếu tiêu đề sau chuẩn hóa bị trùng, rỗng hoặc không hợp lệ cho Table. Đối chiếu Table theo tên đã chuẩn hóa.

## 13. Đợt 3

AQ-D09: Khi chuẩn hóa ngày giờ ra "Cần xác minh", phải nêu lý do (định dạng đã chọn không khớp dữ liệu, hoặc AI chưa đủ căn cứ), số ô cần xác minh, tối đa 10 địa chỉ ô ví dụ và hành động tiếp theo.
AQ-D10: Khóa nghiệp vụ đã xác nhận được nhớ trong phiên hiện tại cho đúng bảng và cột cảnh báo, kể cả sau khi xóa hoặc đo lại. Lần sau bấm "Xử lý dòng trùng", add-in vẫn kiểm tra vùng; nếu đủ điều kiện thì đi thẳng tới đề xuất xóa, hiện "Khóa đã xác nhận: …" và "Đổi khóa". Phiên mới, hoặc bảng mới đo không còn đủ cột khóa, thì hỏi lại. Không lưu xuống server hay đĩa. Không thay bước "Xác nhận xóa N dòng".
AQ-D11: Ô chọn định dạng ngày giờ mặc định thuộc nhóm dd/MM/yyyy. Add-in tự chọn biến thể (dd/MM/yyyy, dd/MM/yyyy HH:mm, dd/MM/yyyy HH:mm:ss) có nhiều ô khớp nhất; nếu không biến thể nào khớp thì giữ dd/MM/yyyy. Các định dạng khác chỉ do người dùng chọn thêm, không bao giờ tự chuyển sang. Mỗi lựa chọn hiện số ô khớp. Bấm "AI xử lý" là bước người dùng xác nhận định dạng.
AQ-FR15: Danh sách ứng viên định dạng tính tại máy từ dữ liệu đã đo đầy đủ của cột. Chỉ đọc: không đọc Excel, không gọi Codex, không tạo attempt, không cần quyền đọc mẫu, không cấp quyền ghi. Response chỉ chứa tên định dạng và số đếm.
AQ-FR16: Mọi needs_verification của chuẩn hóa ngày giờ có reasonCode thuộc danh mục đóng {format_not_selected, format_no_match, ai_needs_verification} cùng số đếm.
AQ-FR17: Mọi kết quả của "Đúng, dùng khóa này" và "Xác nhận khóa" phải đổi trạng thái ngay tại cảnh báo: "Đang lập đề xuất…", rồi tới đề xuất xóa hoặc lỗi cụ thể kèm hành động. Không kết quả nào được vẽ lại im lặng thành màn cũ.
AQ-AC13: Fixture có order_datetime dạng "dd/MM/yyyy HH:mm". Người dùng chọn dd/MM/yyyy: 0 ghi, 0 lần gọi Codex, hiện "Không ô nào khớp dd/MM/yyyy" với đúng số ô và địa chỉ ví dụ.
AQ-AC14: Cùng fixture, mặc định là dd/MM/yyyy HH:mm và hiện đúng số ô khớp. Fixture ISO (yyyy-MM-dd HH:mm): mặc định vẫn là dd/MM/yyyy, có hiện ứng viên ISO kèm số ô, không tự chuyển.
AQ-AC15: propose-delete trả failed (có hoặc không message), write_unknown, grant_required, hoặc submitRepair trả null: lỗi hiện tại hàng cảnh báo, nút bật lại, 0 ghi, repair không bị gọi lần hai.
AQ-AC16: Xác nhận product_id → Hủy → mở lại: không hỏi lại khóa. Xóa → đo lại → mở lại: vẫn nhớ. Đổi sessionId, mất cột khóa, hoặc bấm Đổi khóa: hỏi lại.
Badge "Cần xử lý" giữ nguyên hành vi AQ-D08: chỉ đổi sau khi đã ghi, đo lại đầy đủ và xác nhận lỗi gốc đã hết.

## 14. Quyết định bổ sung ngày 2026-12-01

- **Mẫu chỉ có ngày cắt giờ.** Người dùng chốt: với cột `dd/MM/yyyy HH:mm`, chọn `dd/MM/yyyy` thì ghi ngày, bỏ giờ/phút/giây và đặt định dạng hiển thị của ô theo mẫu đã chọn (`dd/mm/yyyy`). Đây là thay đổi có chủ đích, ghi đè kỳ vọng "0 ghi" cũ của AQ-AC13; AQ-R01 thêm ngoại lệ và AQ-D12 ghi quyết định. Mẫu không khớp dữ liệu vẫn 0 ghi và 0 lần gọi Codex. Khi hòa số ô khớp trong nhóm `dd/MM/yyyy`, mặc định giữ biến thể nhiều thời gian nhất để không tự cắt giờ.

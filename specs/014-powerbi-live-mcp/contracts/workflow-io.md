# Hợp đồng 014 · Đầu vào và đầu ra của bước 8 (bổ sung), bước 9 và bước 10

**Ngày** 2026-12-17 · **Spec** [../spec.md](../spec.md) · **Nối tiếp** [hợp đồng 013](../../013-large-data-clean-rules/contracts/workflow-io.md)

Hợp đồng 012 (bước 1–4) và 013 (bước 5–8) giữ nguyên, trừ đúng một bổ sung cho bước 8 nêu ở đây. Phần "Bước 9", "Bước 10" và K9–K10 của hợp đồng 012 đã hết hiệu lực từ 013; tài liệu này là hợp đồng của chúng.

## 0. Quy ước chung

- Lệnh HTTP: `POST`, thân JSON, token phiên như mọi lệnh `/api/large/*`. Thân có trường lạ hoặc thiếu trường: `INVALID_REQUEST`.
- Việc chạy nền dùng `JobRegistry` hiện có; theo dõi và huỷ bằng `scan/status` và `scan/cancel`. Mỗi phiên một việc: `LD_SCAN_BUSY`.
- Số dòng là số nguyên. Tổng là chuỗi thập phân, so bằng `Decimal`, không dung sai.
- **Dữ liệu ô không có ở:** mọi phản hồi của bước 9–10, lỗi, log, output của CLI và của `tools/flow_check.py`, `acceptance.md`, và gói gửi AI. Tên bảng, tên cột, tên chỉ số, công thức DAX và câu bài toán không tính là dữ liệu ô.
- **Đường dẫn tuyệt đối:** đường dẫn thư mục file sạch chỉ xuất hiện ở đúng một nơi là giá trị tham số `CleanDataFolder` gửi cho MCP cục bộ. Không có trong phản hồi HTTP, log, lỗi, gói gửi AI.
- Thư mục file sạch và file nguồn chỉ đọc.
- Giá trị mong đợi của K9–K10 do `tools/flow_check.py` tự tính từ fixture và từ file sạch nó tự dựng lại, hoặc lấy từ `expected.json`. `tools/` không import `pbip_assistant.sources.stream` hay `pbip_assistant.powerbi.live`.

## Bước 8 (bổ sung) · `mo_hinh.json`

Lượt C ở chế độ `write` ghi thêm một file vào thư mục đích, cùng lúc và cùng cách với các file khác (thư mục con tạm rồi `os.replace`; file dấu vẫn ghi sau cùng):

```json
{
  "schemaVersion": 1,
  "cleanId": "cln_…", "rulesHash": "sha256:…",
  "tables": [
    {"table": "ban_hang", "file": "ban_hang_sach.csv", "kind": "event",
     "keys": [], "rows": 79964,
     "columns": [{"name": "Ma_giao_dich", "type": "text"}, {"name": "Ngay", "type": "date"}]},
    {"table": "khach_hang", "file": "khach_hang_sach.csv", "kind": "lookup",
     "keys": ["Ma_khach"], "rows": 30001,
     "columns": [{"name": "Ma_khach", "type": "text"}]}
  ],
  "relationships": [
    {"fromTable": "ban_hang", "fromColumn": "Ma_khach", "toTable": "khach_hang", "toColumn": "Ma_khach",
     "cardChoice": "na"}
  ],
  "problems": [
    {"problemId": "pb_…", "prompt": "…", "metric": "…",
     "uses": [{"table": "ban_hang", "column": "Doanh_thu"}]}
  ]
}
```

- `tables[].rows` là số dòng của file sạch, gồm cả dòng `Không rõ` được thêm. `columns` đúng thứ tự và kiểu của `schema.json`. `kind` và `keys` lấy từ `dataModel` của lần quét.
- `relationships` chỉ gồm quan hệ một cột có `status = "measured"` mà cả hai cột có mặt trong file sạch. `cardChoice` là quyết định thẻ của khoá ngoại đó (`na`, `drop`, `keep`), hoặc `null` khi không có thẻ.
- `problems` là danh sách đã lưu ở bước 7 (rỗng khi chưa nêu bài toán), bỏ `joins` và `dropped`.
- File không có đường dẫn, không có giá trị ô ngoài tên bảng, tên cột, câu bài toán và tên chỉ số.
- `mo_hinh.json` được thêm vào tập file công cụ được phép nằm cạnh file dấu, và được ghi hash trong `doi_chieu.json` như các file khác. Thư mục đích do bản cũ ghi (không có `mo_hinh.json`) vẫn được nhận để ghi đè.
- Mọi phản hồi, file và hành vi khác của bước 8 không đổi. K8 hiện có phải PASS nguyên; khẳng định "thư mục đích có đúng các file" được cập nhật để gồm file mới, trong một commit sửa khẳng định riêng.

## Lõi và CLI

```
py -m pbip_assistant.powerbi.live build   --clean <thư mục file sạch> [--mcp <lệnh khởi động MCP>] [--instance <id>]
py -m pbip_assistant.powerbi.live measures --clean <thư mục file sạch> [--mcp …] [--instance <id>] [--approve all|<tên,…>]
py -m pbip_assistant.powerbi.live doctor  [--mcp …]
```

- `--mcp` vắng thì lấy từ biến môi trường `LDC_PBI_MCP_COMMAND`; vắng cả hai: `LD_PBI_MCP_MISSING`.
- `doctor` chỉ khởi động MCP, in danh sách công cụ cùng hash schema của từng công cụ và danh sách cửa sổ Power BI Desktop. Không ghi gì.
- Mỗi việc in một dòng `OK`, `SKIP` (đã có và đúng), `FAIL` kèm mã, hoặc `MISMATCH`. Mã thoát: 0 khi xong không lỗi; 1 khi có `FAIL` hoặc `MISMATCH`; 2 khi bị từ chối trước khi làm.
- `measures` không có `--approve` thì chỉ đề xuất và chạy thử, không tạo.
- CLI không in đường dẫn tuyệt đối, giá trị ô, hay nội dung gói gửi AI.

## Adapter MCP

Lõi không gọi tên công cụ của Microsoft trực tiếp. Nó gọi một adapter có đúng các thao tác trừu tượng sau; adapter ánh xạ mỗi thao tác sang một hoặc nhiều lệnh `tools/call` thật.

| Thao tác | Vào | Ra |
| --- | --- | --- |
| `list_instances` | — | `[{instanceId, title}]` |
| `connect` | `instanceId` | — |
| `read_model` | — | `{tables: [{name, columns, marked}], relationships, measures, parameters, annotations}` |
| `set_annotation` | `key`, `value` | — |
| `upsert_parameter` | `name`, `value` | — |
| `upsert_table` | `name`, `mExpression`, `columns: [{name, type}]` | — |
| `upsert_calculated_table` | `name`, `daxExpression`, `columns` | — |
| `mark_date_table` | `table`, `column` | — |
| `upsert_relationship` | `fromTable`, `fromColumn`, `toTable`, `toColumn` | — |
| `refresh` | `tables` | `{state}` |
| `run_dax` | `query` | `{columns, rows}` hoặc lỗi có `kind` |
| `upsert_measure` | `table`, `name`, `expression` | — |

- Giao thức: JSON-RPC 2.0 qua stdio của tiến trình con; `initialize`, `tools/list`, rồi `tools/call`. Mỗi lệnh có thời gian chờ; quá hạn: `LD_PBI_MCP_TIMEOUT`. Tiến trình con được đóng khi xong, khi huỷ, khi lỗi.
- **Bảng ánh xạ** (thao tác → tên công cụ thật, khoá tham số, hash schema) nằm trong một file dữ liệu của adapter. Lúc nối, adapter so `tools/list` với bảng: thiếu công cụ hoặc hash schema khác thì `LD_PBI_TOOL_MISMATCH`, nêu tên thao tác và tên công cụ, không gọi lệnh ghi nào.
- Bảng ánh xạ của **MCP giả** là bản tham chiếu, dùng cho K9–K10. Bảng ánh xạ của **MCP thật** chỉ được ghi sau bước xác minh trên bản cài thật (xem plan mục 6); trước đó nối vào MCP thật luôn trả `LD_PBI_TOOL_MISMATCH`.
- Lỗi của `run_dax` được adapter phân loại thành `kind`: `syntax`, `unknown_object`, `type`, `other`. Nguyên văn thông báo của Power BI không được trả ra ngoài adapter.

## Bước 9 · Dựng mô hình và đối chiếu

`POST /api/large/pbi/instances` với `{}` → `{"instances": [{"instanceId": "…", "title": "…"}]}`.

`POST /api/large/pbi/build/start` với `{scanId, instanceId}` → `{"jobId": "job_…"}`.

- Thư mục file sạch là thư mục đích đã ghi nhớ của phiên; kết quả lượt C của `scanId` phải ở chế độ `write`, chưa cũ (`LD_CLEAN_STALE`), và `cleanId` của nó bằng `cleanId` trong file dấu của thư mục. Không thoả: `LD_PBI_CLEAN_REQUIRED`.

**Lõi làm, đúng thứ tự; việc nào lỗi thì dừng ngay:**

1. **Kiểm thư mục** (LD-FR47): file dấu, `schema.json`, `doi_chieu.json`, `mo_hinh.json`, mọi `*_sach.csv`; hash từng file bằng `doi_chieu.json`. Sai: `LD_PBI_CLEAN_INVALID`.
2. **Kiểm khoá**: với mỗi quan hệ, đọc theo luồng cột phía "một" trong file sạch; có giá trị lặp hoặc ô trống: `LD_PBI_KEY_NOT_UNIQUE` kèm tên bảng và cột.
3. **Nối**: khởi động MCP; `tools/list`; kiểm bảng ánh xạ; `connect`.
4. **Đọc mô hình**: không có bảng nào, hoặc có chú thích `LocalDataCopilot.cleanId` → đi tiếp. Có bảng mà không có chú thích: `LD_PBI_MODEL_NOT_EMPTY`.
5. **Tham số** `CleanDataFolder`.
6. **Bảng**: mỗi bảng của `mo_hinh.json` một lần `upsert_table`, theo thứ tự tên bảng.
7. **Bảng lịch** khi có điều kiện (xem dưới).
8. **Quan hệ**: mỗi quan hệ một lần `upsert_relationship`, theo thứ tự (`fromTable`, `fromColumn`).
9. **Chú thích** `LocalDataCopilot.cleanId` và `LocalDataCopilot.rulesHash`.
10. **Refresh** mọi bảng; chờ xong. Lỗi: `LD_PBI_REFRESH_FAILED` kèm tên bảng.
11. **Đối chiếu**: với mỗi bảng một truy vấn `EVALUATE ROW("rows", COUNTROWS('<bảng>'), "<cột>", SUM('<bảng>'[<cột>]), …)` cho mọi cột trong `controlTotals` của bảng đó.

**Truy vấn M của một bảng** (dạng cố định; chỉ thay tên file, số cột, danh sách kiểu):

```
let
  Source = Csv.Document(File.Contents(CleanDataFolder & "\<tên file>"), [Delimiter=",", Columns=<n>, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
  Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
  Typed = Table.TransformColumnTypes(Promoted, {{"<cột>", <kiểu>}, …}, "en-US")
in
  Typed
```

Kiểu: `text` → `type text`; `number` → `type number`; `date` → `type date`. Tên bảng, tên cột được thoát theo quy tắc của M; tên chứa ký tự điều khiển bị từ chối bằng `LD_PBI_CLEAN_INVALID`. Truy vấn không có hàm nào ngoài năm hàm trên.

**Bảng lịch** được tạo khi `mo_hinh.json` có ít nhất một cột kiểu `date` **và** có ít nhất một bài toán có `uses` trỏ tới một cột kiểu `date`. Tên bảng `Calendar`; cột `Date` (ngày), `Year`, `Quarter`, `Month`, `MonthName`, `Day`. Khoảng ngày: từ ngày 1 tháng 1 của năm nhỏ nhất tới ngày 31 tháng 12 của năm lớn nhất, lấy từ các cột `date` của file sạch (lõi đọc theo luồng để tìm nhỏ nhất và lớn nhất). `mark_date_table('Calendar', 'Date')`. Với mỗi bảng dữ kiện có đúng một cột `date`: quan hệ một-nhiều từ `Calendar[Date]` tới cột đó. Bảng có nhiều cột `date`: không tự nối, ghi vào `notes`. Bảng đã có tên `Calendar` mà không do công cụ tạo: `LD_PBI_MODEL_NOT_EMPTY`.

`POST /api/large/pbi/build/result` với `{jobId}` → khi việc `done`:

```json
{"buildId": "pbi_…", "cleanId": "cln_…", "instanceTitle": "…",
 "steps": [{"step": "table", "name": "ban_hang", "state": "ok"}],
 "calendar": {"created": true, "from": "2026-01-01", "to": "2026-12-31", "linked": ["ban_hang.Ngay"]},
 "reconcile": {"allMatch": true,
   "tables": [{"table": "ban_hang",
     "rows": {"expected": 79964, "observed": 79964, "match": true},
     "totals": [{"column": "Doanh_thu", "expected": "…", "observed": "…", "match": true}]}]},
 "notes": []}
```

- `steps[].state`: `ok`, `skip` (đã có và đúng), hoặc `fail`. Khi một việc `fail`, việc nền vẫn kết thúc ở `done` với `steps` tới chỗ lỗi và một trường `error: {code, table?, column?}`; không có `reconcile`.
- Đối chiếu lệch: `reconcile.allMatch` là `false`, `error.code` là `LD_PBI_RECONCILE_MISMATCH`.
- Chạy lại `build/start` trên cùng cửa sổ: mọi `upsert_*` là idempotent; không tạo trùng; không xoá hay sửa đối tượng không do công cụ tạo.
- Huỷ giữa chừng: các đối tượng đã tạo còn lại trong mô hình (Power BI không có giao dịch qua nhiều lệnh); lần chạy lại hoàn tất phần còn thiếu. Phản hồi của việc bị huỷ nêu điều này.

**Lỗi:** `LD_PBI_MCP_MISSING`, `LD_PBI_MCP_TIMEOUT`, `LD_PBI_TOOL_MISMATCH`, `LD_PBI_NOT_RUNNING`, `LD_PBI_INSTANCE_UNKNOWN`, `LD_PBI_CLEAN_REQUIRED`, `LD_PBI_CLEAN_INVALID`, `LD_PBI_KEY_NOT_UNIQUE`, `LD_PBI_MODEL_NOT_EMPTY`, `LD_PBI_REFRESH_FAILED`, `LD_PBI_RECONCILE_MISMATCH`, `LD_CLEAN_STALE`, `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `INVALID_REQUEST`.

**Kiểm K9 (chạy lại K1–K8).** MCP giả là một chương trình Python trong `tools/`, nói JSON-RPC qua stdio, giữ một mô hình trong bộ nhớ, ghi lại mọi lệnh nhận được, và trả kết quả `run_dax` do bộ kiểm cấu hình trước. Nó không đọc file sạch.

- `mo_hinh.json` sau bước 8 của `F012-S`: bảng, cột, kiểu, số dòng, khoá, hai quan hệ với `cardChoice` đúng, ba bài toán, bằng giá trị bộ kiểm tự dựng; không chứa đường dẫn hay giá trị của `Ten_khach`, `Ma_giao_dich`, `Vung`. K8 hiện có không đổi ngoài danh sách file.
- `build/start` khi lượt C mới ở chế độ `check`, hoặc đã cũ: `LD_PBI_CLEAN_REQUIRED` / `LD_CLEAN_STALE`.
- Sửa một byte của một file sạch (trên bản sao): `LD_PBI_CLEAN_INVALID`; xoá `mo_hinh.json`: `LD_PBI_CLEAN_INVALID`. Trong cả hai, MCP giả không nhận lệnh `tools/call` nào.
- Lượt đạt trên `F012-S`: chuỗi thao tác MCP giả nhận được bằng chuỗi bộ kiểm tự dựng (tham số; ba bảng theo thứ tự tên; bảng lịch khi có điều kiện; quan hệ; chú thích; một lần Refresh; ba truy vấn đối chiếu). Mỗi truy vấn M bằng từng ký tự với chuỗi bộ kiểm tự dựng từ `schema.json`. `reconcile.allMatch` đúng; từng số bằng `doi_chieu.json`.
- Giá trị `CleanDataFolder` MCP giả nhận được là thư mục đích của bộ kiểm; phản hồi HTTP và output không chứa đường dẫn đó.
- MCP giả cấu hình trả số dòng `ban_hang` lệch một: `LD_PBI_RECONCILE_MISMATCH`, nêu `ban_hang` và `rows`. Cấu hình một tổng lệch: nêu đúng cột.
- MCP giả có sẵn một bảng lạ: `LD_PBI_MODEL_NOT_EMPTY`, không lệnh ghi nào. Thiếu một công cụ: `LD_PBI_TOOL_MISMATCH` nêu tên thao tác. Không có cửa sổ: `LD_PBI_NOT_RUNNING`. Hai cửa sổ: `instances` trả hai mục; `instanceId` lạ: `LD_PBI_INSTANCE_UNKNOWN`.
- Bản sao file sạch có khoá `khach_hang.Ma_khach` lặp (bộ kiểm tự dựng, cập nhật hash cho khớp): `LD_PBI_KEY_NOT_UNIQUE`, quan hệ không được tạo.
- Bảng lịch: có khi có bài toán dùng cột `date`; không có khi danh sách bài toán không dùng cột `date`; khoảng ngày bằng giá trị bộ kiểm tự tính.
- Chạy lại `build/start`: không lệnh tạo trùng; mọi `steps[].state` là `skip` trừ Refresh và đối chiếu.
- MCP giả không trả lời một lệnh: `LD_PBI_MCP_TIMEOUT`; tiến trình con không còn sau đó.
- Refresh lỗi: `LD_PBI_REFRESH_FAILED`; không có truy vấn đối chiếu nào được gửi.
- Huỷ trong lúc Refresh: `cancelled`; tiến trình con không còn.
- CLI `build` trên cùng thư mục và MCP giả: mã thoát 0; với lệch: mã thoát 1; output không có đường dẫn tuyệt đối.
- File sạch và file nguồn còn nguyên từng byte.

## Bước 10 · Chỉ số DAX

Mọi lệnh của bước này bị từ chối bằng `LD_PBI_BUILD_REQUIRED` khi chưa có một lần dựng của `scanId` với `reconcile.allMatch` đúng, hoặc khi lần dựng đó đã cũ (thư mục file sạch đã được ghi lại với `cleanId` khác).

`POST /api/large/pbi/measures/propose` với `{scanId}` → `{"jobId": "job_…"}`. `mo_hinh.json` không có bài toán: `LD_PBI_NO_PROBLEMS`.

**Gói gửi AI,** mỗi bài toán một lần:

```json
{"prompt": "…", "metric": "…",
 "tables": [{"name": "ban_hang", "kind": "event", "keys": [],
             "columns": [{"name": "Doanh_thu", "type": "number"}]}],
 "relationships": [{"from": "ban_hang.Ma_khach", "to": "khach_hang.Ma_khach"}],
 "calendar": {"table": "Calendar", "dateColumn": "Date", "linked": ["ban_hang.Ngay"]},
 "uses": [{"table": "ban_hang", "column": "Doanh_thu"}]}
```

Không có khoá nào khác. Không số dòng, không tổng, không giá trị ô, không đường dẫn, không tên cửa sổ Power BI.

**Phản hồi AI** (schema đóng): `{"name": "…", "table": "…", "expression": "…", "groupBy": {"table": "…", "column": "…"} | null}`.

**Lõi kiểm, theo thứ tự:**

1. Hình dạng và giới hạn: `name` 1–100 ký tự, không ký tự điều khiển, không `[` `]`; `expression` 1–4.000 ký tự.
2. `table` và `groupBy` phải có trong mô hình.
3. Mọi tham chiếu `'<bảng>'[<cột>]` và `<bảng>[<cột>]` trong `expression` phải trỏ tới bảng và cột có trong mô hình; tham chiếu `[<tên>]` trần phải là chỉ số đã có hoặc chỉ số khác trong cùng lượt đề xuất. Sai: trạng thái `rejected`, `reason: "unknown_object"`, **không chạy thử, không gửi sửa**.
4. `expression` chứa một trong các từ khoá bị cấm (`EVALUATE`, `DEFINE`, `EXTERNALMEASURE`, và mọi chuỗi `//`, `/*`, `--`): `rejected`, `reason: "forbidden"`.
5. Chạy thử: `DEFINE MEASURE '<table>'[<name>] = <expression> EVALUATE ROW("value", [<name>])`; khi có `groupBy`, thêm một truy vấn `EVALUATE TOPN(20, SUMMARIZECOLUMNS('<bảng>'[<cột>], "value", [<name>]))`. Lõi chỉ giữ: kiểu của giá trị tổng, giá trị tổng có trống hay không, số dòng trả về. **Giá trị theo nhóm không được lưu và không được trả ra.** Giá trị tổng được trả ra (là một con số tổng hợp).
6. `run_dax` lỗi: trạng thái `error` với `kind`. Lõi gửi lại AI đúng một lần gói trên cộng `{"previous": {"expression": "…", "errorKind": "syntax"}}`; kiểm lại từ bước 1. Vẫn lỗi: giữ `error`.
7. Hai đề xuất cùng `name` (so không phân biệt hoa thường) mà `expression` khác nhau: cả hai `conflict`, mã `LD_MEASURE_CONFLICT`. Cùng `name` và cùng `expression`: gộp làm một.

`POST /api/large/pbi/measures/result` với `{jobId}`:

```json
{"measures": [{"measureId": "ms_…", "problemId": "pb_…", "name": "…", "table": "ban_hang",
               "expression": "…", "state": "tested", "reason": null,
               "test": {"valueType": "number", "value": "…", "isBlank": false, "groupRows": 5},
               "repaired": false}]}
```

`state`: `tested`, `rejected`, `error`, `conflict`, `created`.

`POST /api/large/pbi/measures/create` với `{scanId, measureIds}` → tạo từng chỉ số `tested` được nêu bằng `upsert_measure`, rồi đọc lại mô hình để xác nhận; trả danh sách với `state: "created"`. `measureId` không ở trạng thái `tested`: `LD_PBI_MEASURE_NOT_READY`. Chỉ số trùng tên một chỉ số không do công cụ tạo: `LD_MEASURE_CONFLICT`. Đây là hành động duyệt của người dùng; không lệnh nào khác tạo chỉ số.

**Lỗi:** `LD_PBI_BUILD_REQUIRED`, `LD_PBI_NO_PROBLEMS`, `LD_PBI_MEASURE_NOT_READY`, `LD_MEASURE_CONFLICT`, các mã MCP của bước 9, lỗi adapter AI hiện có, `LD_SCAN_BUSY`, `LD_JOB_UNKNOWN`, `LD_JOB_NOT_DONE`, `INVALID_REQUEST`.

**Kiểm K10 (chạy lại K1–K9; AI thay bằng bộ trả lời cố định tiêm qua `create_server`; MCP giả như K9):**

- `measures/propose` trước khi dựng, và sau một lần dựng lệch đối chiếu: `LD_PBI_BUILD_REQUIRED`; bộ trả lời AI không bị gọi.
- Ba bài toán, bộ trả lời bị gọi đúng ba lần. Mỗi gói nhận được có đúng các khoá của hợp đồng; không chứa giá trị nào của `Ten_khach`, `Ma_giao_dich`, `Vung`, không chứa đường dẫn thư mục đích, không chứa số dòng hay tổng nào của `doi_chieu.json`.
- Công thức đúng: `tested`; truy vấn chạy thử MCP giả nhận được bằng từng ký tự với chuỗi bộ kiểm tự dựng; `test` đúng hình dạng và không có giá trị theo nhóm.
- Công thức MCP giả báo lỗi cú pháp: bộ trả lời bị gọi thêm đúng một lần với `previous.errorKind` là `syntax` và không có nguyên văn lỗi; lần hai đúng thì `tested` với `repaired: true`; lần hai vẫn lỗi thì `error`, không gọi lần ba.
- Công thức dùng cột `khong_ton_tai`: `rejected` / `unknown_object`; MCP giả không nhận truy vấn chạy thử nào cho nó; bộ trả lời không bị gọi lại.
- Công thức chứa `EVALUATE` hoặc chú thích: `rejected` / `forbidden`.
- Hai bài toán trả cùng tên khác công thức: cả hai `conflict`.
- `measures/create` với một `measureId` ở `error`: `LD_PBI_MEASURE_NOT_READY`. Với hai chỉ số `tested`: MCP giả nhận đúng hai `upsert_measure`; trạng thái `created`. Trước lệnh `create`, MCP giả chưa nhận `upsert_measure` nào.
- Ghi lại file sạch (lượt C mới) rồi gọi `measures/create`: `LD_PBI_BUILD_REQUIRED`.
- CLI `measures` không có `--approve`: không `upsert_measure` nào; với `--approve all`: tạo đúng các chỉ số `tested`; mã thoát đúng.
- Phản hồi lỗi không chứa giá trị ô. File sạch và file nguồn còn nguyên từng byte.

## Bảng kiểm cộng dồn

| Mức | Chạy lại | Khẳng định mới |
| --- | --- | --- |
| K9 | K1–K8 | `mo_hinh.json`; kiểm thư mục; adapter và bảng ánh xạ; tham số, bảng, truy vấn M, bảng lịch, quan hệ; Refresh; đối chiếu; chạy lại an toàn; CLI `build` |
| K10 | K1–K9 | Gói AI chỉ có cấu trúc; kiểm tham chiếu; chạy thử; một lần sửa; xung đột tên; chỉ tạo khi được duyệt; CLI `measures` |

`py -B tools/flow_check.py --through N` nhận N từ 1 tới 10. K9–K10 chạy trên MCP giả và không cần Power BI Desktop. `--scale large` cho K9–K10 dùng file sạch của `F012-L` với MCP giả và chỉ thêm số đo thời gian của bước kiểm thư mục và kiểm khoá; không có ngưỡng thời gian.

Kiểm trên Power BI Desktop thật với MCP thật không nằm trong `flow_check.py`; nó là danh sách kiểm tay ở task cuối và được ghi `Blocked` cho tới khi chủ dự án chạy.

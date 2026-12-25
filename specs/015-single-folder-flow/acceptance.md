# Sổ nghiệm thu — 015 · Luồng một thư mục

## Kiểm tra lại bước 1–5 ngày 18/12/2026

Bản làm việc trên HEAD `c1a15e8`, chưa commit. Phạm vi T305–T306 và T309–T312. Dùng coordinator tạm, nguồn giả lập, không ghi vào Book1. Không đổi giới hạn 8 MiB và 400.000 ô.

- Trước sửa, CSV 110.000 dòng × 2 cột lọt qua dự toán byte nhưng bị từ chối khi nhập (`INVALID_REQUEST`). Xác nhận lại sau khi đã dọn thư mục tạm trả HTTP 400. Giao diện bỏ sót sheet ví dụ và cho ghi lại sau lỗi. Bước 3 đọc sai trường số dòng, khóa và quan hệ.
- Sau sửa, `py -B tools/flow_check.py --through 5` đạt 919, lỗi 0, chưa chạy 3, 358,891 giây, mã thoát 2. Lượt A của K4 mất 29,925 giây, đỉnh 296.873.984 byte. Chuẩn bị 8,570 giây, nhập gói 2,094 giây. K4 xác nhận lần hai trả 200 cho cùng biên nhận, từ chối biên nhận khác với `INVALID_REQUEST`. Nhập lại sau xác nhận vẫn bị chặn.
- `node --test tools/check_folder_ui.js` đạt 14/14 trên DOM và Excel mô phỏng, gồm cả cầu nối ghi và hàm đánh dấu thật. `node .artifacts/handover/wip-015B/sim_single_entry.js` đạt 85/85. Mô phỏng cũ `sim_large_flow_015.js` đạt 42/42 khi sửa chữ ký hàm giả lập trong bộ nhớ cho đúng đối số `{onProgress}`. Import 173 module và chạy `--help` cho CLI, webapp và excel_addin_server đều đạt.

Các lượt HTTP riêng dùng CSV giả lập trong thư mục tạm và hàm `image_fingerprint` trên gói nhập. Cả năm lượt đều tới kết quả thẻ ở bước 5. SHA-256 tổng hợp từ các hash file theo thứ tự tên giống nhau trước và sau từng lượt.

| Nguồn | Dòng dữ liệu đưa vào gói | Số ô gồm tiêu đề và ví dụ | Giây | SHA-256 nguồn |
| --- | ---: | ---: | ---: | --- |
| 12 × 4 | 12 | 52 | 1,53 | `ba2cce46796f7be042dedac64abf10c7a557ba3646b308c39be1422487518650` |
| 8 CSV, 31.200 dòng | 24.423 và 6 ví dụ | 122.183 | 19,00 | `fa570145965e45444ab4b1bdf9c61b8a6fefc84facaaf216f32d81eca3fa2e94` |
| 82.000 × 5 | 40.988 | 204.945 | 33,59 | `19bd8d81e7eff4aa59fe8b8398bcff5af24bf8adf0b7bb2a74aebbd4b01beaee` |
| 110.000 × 2 | 55.014 | 110.030 | 19,79 | `73387e7c70754bb297972179396b5574efebe2bb6df4077a0cf67865f9081a00` |
| 150.000 × 4 | 74.915 | 299.664 | 40,80 | `4cb92118099812bcd50c210a4704fd9a25e451e030253c7dba59fc340de72ba2` |

T317 còn Blocked trên bản sửa. `K4.excel.sheet_label`, `K4.excel.custom_property`, `K4.excel.table_created` là Not run. Coordinator đang phục vụ phiên Excel hiện có chưa nạp lại mã Python. Bước tiếp theo là kiểm tra ghi, đọc lại và phục hồi trong phiên Excel riêng với workbook giả lập. T315–T316 chưa chạy lại cho bản sửa này.

Phạm vi 015A (Giai đoạn A · Server): T301–T308 — xong.
Phạm vi 015C (Giai đoạn C · Tài liệu và kiểm cuối): T314 (sáu file tài liệu đối chiếu code), T315 (`--through 10` cuối), T316 (`--through 4 --scale large`), T317 ghi `Blocked`. Không sửa file code sản phẩm nào.

## Bảng tiến độ

| Task | Nội dung | Trạng thái |
| --- | --- | --- |
| T301 | Tạo sổ bằng chứng `acceptance.md` | Xong |
| T302 | Viết `K1.sheet.*`, `K2.sheet.*`, `K8.sheet.*` trước code; ghi nơi đọc `stamps`; FAIL | Xong |
| T303 | Code nhiều sheet (`large.py`, `scan.py`, `clean.py`, `cards.py`) theo A1–A6 | Xong |
| T304 | Sửa khẳng định K2/K4 thêm `by`+`column` (commit riêng, FAIL đúng) | Xong |
| T305 | Viết `K2.sample.*`, `K4.sample.*` trên 3 bộ tự dựng; FAIL | Xong |
| T306 | Code mẫu không rỗng (`sample.py`, `scan.py`) theo A7 | Xong |
| T307 | `K1.cap.folderImportV1`; code năng lực `FOLDER_IMPORT_ENABLED` | Xong |
| T308 | `--through 10` xanh + `--through 4 --scale large` trong mốc; ghi sổ | Xong |
| P1·015B | Khẳng định A15-1/A15-2: `K2.sample.{ownkey2,rownum2,skew2}.*`, `K4.sample.*2` | Xong |
| P2·015B | `sample.py` tinh dong ep giu vao ngan sach chon bac | Xong |
| T312a | Kịch bản mô phỏng FAIL-first `wip-015B/sim_single_entry.js` | Xong |
| T309 | Lối vào task pane (JS/HTML) — chặng 015B | Xong |
| T310 | Bước 2 `large_flow.js` tick sheet — chặng 015B | Xong |
| T311 | Câu chữ + bước 4 — chặng 015B | Xong |
| T312 | `node --check` + mô phỏng — chặng 015B | Xong |
| T313 | Ghi sổ mô phỏng — chặng 015B | Xong |
| T314 | Tài liệu 6 file đối chiếu code — chặng 015C | Xong |
| T315 | `--through 10` lần cuối — chặng 015C | Xong |
| T316 | `--through 4 --scale large` — chặng 015C | Xong |
| T317 | Kiểm tay Excel thật — chủ dự án | Blocked: cần chủ dự án chạy tay trên Excel Desktop |

## Mốc lúc bắt đầu

- HEAD: `0cf427b` (`T227: record fix-round r2 verdict fixes and runs in the ledger`), nhánh `feature/011-business-decision-cards`.
- Working tree: **398** file `D` đã staged (của chủ dự án); **24** dòng ` M` chưa commit của chủ dự án; **23** dòng `??` (trong đó `specs/015-single-folder-flow/` 4 file spec/plan/tasks/hợp đồng của chủ, `specs/017-…`, `specs/018-…` — không đụng).
- Baseline `py -B tools/flow_check.py --through 10`:
  `through=10 pass=1220 fail=0 not_run=3 elapsed=640.638s` (mã thoát 2; `not_run=3` chỉ `K4.excel.*`). Bản đầy đủ: `.artifacts/handover/wip-015A/baseline-through10.txt`.
- E14-1: file rác `NUL` ở gốc repo đã xác nhận untracked (`git status --short -- NUL` → `??`; `git ls-files -- NUL nul` → rỗng) và **đã xoá** bằng `\\?\` prefix (script `wip-015A/delnul.py`). Số `??` sau khi xoá: 23.
- `pbip_assistant/coordinator/server.py` có sửa chưa commit của chủ dự án; đã lưu `wip-015A/server_py-owner.diff` (41 dòng) trước khi sửa.

## Bằng chứng theo task

### T301 — sổ bằng chứng

File này. Commit: (điền sau).

### T302 — K1.sheet / K2.sheet / K8.sheet trước code

**Nơi đọc `stamps` của một lựa chọn hoặc coi mỗi file là một bảng** (file · vị trí · kết luận):

- `pbip_assistant/coordinator/endpoints/large.py` · `selection()` ~L81 — dựng `stamps[fileId]` một bản ghi mỗi mục; **SỬA**: mỗi sheet có dữ liệu thành một mục (fileId/tableName theo hợp đồng), không còn câu hỏi `sheet`.
- `pbip_assistant/sources/stream/scan.py` · `scan()` ~L114–147 — `stamps.get(file["fileId"])` theo mục, `iter_rows` theo `reading` của mục (đã có `reading.sheet`); **SỬA**: `currentFile` + tên nguồn lỗi kèm sheet khi file có nhiều mục (A6); hash mỗi đường dẫn một lần (A5).
- `pbip_assistant/sources/stream/scan.py` · `write_sample()` ~L218 — tra `stamps` theo `fileId`, `iter_rows` theo `reading` của mục; **SỬA**: tên nguồn lỗi kèm sheet (A6) + chọn dòng theo `by`/`column` (A7, phần T306).
- `pbip_assistant/sources/stream/scan.py` · `_reopen_rows()` ~L83 — đọc lại cùng file cho kiểm grain ghép, báo lỗi theo `name`; **SỬA**: nhận tên hiển thị `name · sheet` từ caller.
- `pbip_assistant/sources/stream/clean.py` · `pass_c()` ~L246–300 — lặp `selection["files"]` theo `tableName`, tra `stamps.get(file["fileId"])`, lookup-table theo `tableName`; `iter_rows` theo `reading` của mục nên mỗi sheet đã là một bảng đúng; **SỬA**: `currentFile` + tên nguồn lỗi kèm sheet (A6). `_hash_file` ở đây băm file ĐẦU RA trong `tmp_dir`, không phải nguồn → không đụng.
- `pbip_assistant/sources/stream/cards.py` · `pass_b()` ~L158–228 — lặp file có FK theo `tableName`, tra `stamps`, `iter_rows` theo `reading` của mục; **SỬA**: `currentFile` + tên nguồn lỗi kèm sheet (A6).
- `pbip_assistant/coordinator/endpoints/large_clean.py` · `_post_rules_lookup` ~L406–415 — tra `stamps` của `from_name` theo `tableName` cho `check_lookup_unique`; vẫn đúng vì `tableName` đã là tên sheet → **KHÔNG SỬA**.
- `pbip_assistant/coordinator/endpoints/large_clean.py` · `_post_clean_start` ~L847–849 — đọc `tableName` của từng mục để chặn trùng tên file `_sach.csv`; theo hợp đồng hai sheet cùng file luôn có `tableName` khác nhau (trùng thì đã có câu hỏi) → **KHÔNG SỬA**.
- `pbip_assistant/coordinator/endpoints/large.py` · `_post_scan`/`_post_sample` ~L247–470 — chỉ chuyển `stamps` nguyên trạng vào `scan`/`write_sample`/`large_scan_state` → **KHÔNG SỬA** (ngoài năng lực T307).
- `pbip_assistant/sources/stream/reader.py` · `detect_reading`/`iter_rows` — đã trả `sheets` và đọc theo `reading["sheet"]`; hợp đồng không đổi giao diện này → **KHÔNG SỬA**.

**Khẳng định mới** (`tools/flow_check.py`): `K1.compat.*` (mục XLSX của F012-S thêm `sheet`, mọi trường cũ giữ nguyên — A1); `K1.sheet.*` (mọi gạch "Kiểm K1 (bổ sung)" trừ gạch K2); `K2.sheet.*` (lượt đọc A trên ba sheet; sheet ghi chú dòng 1 trống → lỗi nêu `name · sheet`; chọn lại không có sheet đó đọc được); `K8.sheet.*` (hai sheet danh mục–dữ kiện đi bước 1–8 qua HTTP, không quy tắc).

**FAIL trước code** — `py -B tools/flow_check.py --through 10` → `through=10 pass=43 fail=19 not_run=9 elapsed=3.153s`, mã thoát 1 (bản đầy đủ `wip-015A/fail-t302.txt`). Các dòng FAIL nguyên văn:

```
FAIL K1.compat.sheet expected=San_pham actual=None
FAIL K1.sheet.entries expected=3 actual=1
FAIL K1.sheet.order expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=['so_lieu']
FAIL K1.sheet.sheet_field expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=[None]
FAIL K1.sheet.fileIds
FAIL K1.sheet.questions expected=[] actual=[{'questionId': 'q_…', 'kind': 'sheet', 'fileId': 'f_…', 'candidates': ['Don_hang', 'Khach_hang', 'Ghi_chu']}]
FAIL K1.sheet.ready expected=True actual=False
FAIL K1.sheet.subset2.status expected=200 actual=400
FAIL K1.sheet.subset2.order expected=['Don_hang', 'Khach_hang'] actual=[]
FAIL K1.sheet.subset2.sheets
FAIL K1.sheet.subset1.status expected=200 actual=400
FAIL K1.sheet.subset1.entries expected=1 actual=0
FAIL K1.sheet.subset1.tableName expected=so_lieu actual=None
FAIL K1.sheet.subset1.sheet expected=Don_hang actual=None
FAIL K1.sheet.subset1.sheets expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=None
FAIL K1.sheet.collision.questions expected=1 actual=0
FAIL K1.sheet.collision.entry expected=khac.xlsx actual=None
FAIL K1.sheet.collision.tableName expected=Don_hang actual=None
FAIL K1.sheet.collision.ready expected=True actual=False
```

`K1.sheet.*` FAIL ⇒ K2–K10 bị chặn theo đúng cơ chế cumulative (`NOT RUN K2…K10`) — mọi khẳng định cũ chạy được đều PASS, không khẳng định cũ nào FAIL.

`K2.sheet.*` và `K8.sheet.*` không tới được trong lượt trên (bị chặn), nên FAIL-first của chúng được chứng minh bằng driver mini `wip-015A/mini_driver.py` (server + fixture thật, chỉ gọi ba hàm kiểm mới — không commit): `MINI pass=14 fail=32`, trong đó `K2.sheet.*` FAIL 14 dòng (`scan.state`, `scan.fileCount`, `tables`, `S_mot/S_hai/S_ba.rows+columns`, `all.entries`, `note.state/code/file`, `reselect.state`) và `K8.sheet.scan` FAIL (lượt đọc trên workbook nhiều sheet không thành lập được trước khi có code).

### T303 — code nhiều sheet

**File sửa và lý do** (theo danh sách nơi đọc `stamps` ở T302):

- `pbip_assistant/coordinator/endpoints/large.py` · `selection()` — A2/A3/A4: mục nhận `sheets` (chỉ XLSX; CSV + `sheets` → `INVALID_REQUEST`; danh sách phải không rỗng, không trùng, mỗi tên thuộc sheet có dữ liệu); 1 sheet → một mục (fileId như cũ + trường `sheet` + `reading.sheet`, `tableName` = gốc tên file); >1 sheet → một mục mỗi sheet (fileId có thêm tên sheet, `tableName` = tên sheet bỏ khoảng trắng đầu cuối, câu hỏi `tableName` khi trùng/không hợp lệ); không còn câu hỏi `kind:"sheet"`; `stamps` một bản ghi mỗi `fileId`; giới hạn dung lượng cộng mỗi file vật lý một lần.
- `pbip_assistant/sources/stream/scan.py` — A5/A6: `_entry_names(files, stamps)` đếm mục theo đường dẫn tương đối trong `stamps` → tên hiển thị `name` hoặc `name · sheet`; `scan()` dùng cho `currentFile` (kể cả bản cập nhật cuối), `InputError` phát sinh khi đọc một mục được gắn `exc.file_name = <tên hiển thị>` (job serialise `fileName` chỉ đọc `exc.file_name`; `InputError` vốn không có thuộc tính này); `_file_hash` tính một lần mỗi đường dẫn (`hash_by_path`), dấu file vẫn kiểm trước/sau **mỗi** mục; `write_sample()` gắn `exc.file_name` tương tự và đã dùng `_entry_names` cho `LD_SOURCE_CHANGED`.
- `pbip_assistant/sources/stream/clean.py` · `pass_c()` — cùng A6 cho lượt đọc C: `currentFile` và `exc.file_name` kèm `· sheet` khi file có nhiều mục. (Không đổi hành vi nào khác; `_hash_file` chỉ băm file đầu ra.)
- `pbip_assistant/sources/stream/cards.py` · `pass_b()` — cùng A6 cho lượt đọc B; `_entry_names` tính trên toàn bộ `selection["files"]` (số mục của file chứ không phải danh sách đã lọc theo FK).

**Sửa khẳng định đã commit** (commit riêng `T303: correct the multi-sheet check order and bytes_progress`):

- `K2.sheet.scan.bytes_progress` — giá trị cũ yêu cầu `bytesRead <= bytesTotal` trên mọi body trạng thái; body đầu tiên của job chưa mang các trường đếm (`context.update` mới đặt chúng) nên so `(0) <= (missing → -1)` luôn sai. Giá trị mới: chỉ so trên các body có `bytesTotal` và yêu cầu có ít nhất một body như vậy — vẫn khẳng định đúng tinh thần hợp đồng ("`bytesRead <= bytesTotal` ở mọi lần hỏi trạng thái" mà tiến trình đang báo hai trường). Lý do: hợp đồng không quy định body đầu phải có trường đếm.
- Vị trí + session của `check_multi_sheet_flow` — bản commit T302 chạy flow hai-sheet trên **session chính** ở cuối `check_level8`: `_pbi_write_scan` chọn job write **cuối cùng** của session làm nền cho K9/K10 → chọn nhầm scan hai-sheet (không có rule approved → `K9.http.build.stale` FAIL, K10 bị chặn: lượt T303-1 `pass=1165 fail=1 not_run=4`). Hai hướng sửa thất bại trước khi chốt: (a) đưa lên **đầu** `check_level8` → `pick-destination` của flow sheet đặt `_large_destinations[sid]` → cổng `K8.clean.no_dest` mất `LD_DEST_INVALID`, mọi `clean/start` sau trả 400 (lượt T303-2 `pass=989 fail=11 not_run=5`); (b) session riêng qua `LocalHTTP` + `/api/bootstrap` → **không được vì `SessionManager.bootstrap` trả về session hiện hành** (`_current_locked`); client "mới" nhận lại token của session chính nên `session/close` cuối flow đã **đóng luôn session chính** → `check_level9_http` hỏng ở `authenticate` với `InputError: TOKEN_EXPIRED` (lượt T303-3/4 `pass=1127 fail=1 not_run=3`, traceback trong `wip-015A/pass-t303-4.txt`). Sửa cuối: giữ session chính, gọi `check_multi_sheet_flow` **sau write F012-S cuối cùng (`K8.cancel.*`) và trước phần F013-X** — đích của nó bị `_dest_expect` của F013 ghi đè, write của F013-copy vẫn là write-mode pass C cuối cho `_pbi_write_scan`, và không còn `source_intact` nào sau điểm đó. Fixture chuyển từ `sources/k015c/` sang `root/k8sheet-src/` để không viết vào thư mục nguồn F012-S. Lý do: khẳng định K8/K9/K10 đã commit đòi hỏi trạng thái session chính không bị flow mới nhiễu, và coordinator chỉ phục vụ một session hiện hành nên không thể tách session.

**PASS sau code** — lượt T303-5 `py -B tools/flow_check.py --through 10` → `through=10 pass=1290 fail=0 not_run=3 elapsed=637.877s`, mã thoát 2 (bản đầy đủ `wip-015A/pass-t303-5.txt`; `not_run=3` chỉ `K4.excel.*`; 1290 = mốc 1220 + 70 khẳng định mới; `K9.http`/`K10` chạy đủ 163 dòng PASS). Mini-driver (`MINI pass=64 fail=0`) chạy riêng ba hàm kiểm trước đó.

### T304 — sửa khẳng định K2/K4 cho `by` + `column`

**Khẳng định so `samplePlan.tables[]` (điểm xuất phát: `_expected_sample_plan` + nơi dùng)**:

- `tools/flow_check.py` · `_expected_sample_plan()` ~L545–561 — dựng từng mục `tables[]` mong đợi. Giá trị cũ: mục `full` = `{mode, rows, totalRows}`; mục `sample` = `{mode, rows, totalRows, keysKept, keysTotal}`. Giá trị mới: thêm `by`/`column` — mục `sample` → `by: "sharedKey"`, `column` = `samplePlan.key` (khoá chung F012-S); mục `full` → `by: null`, `column: null`. Mọi trường cũ giữ nguyên giá trị. Lý do: hợp đồng 015 "Bước 2 · Kế hoạch mẫu (bổ sung)" thêm `by`/`column` vào mỗi mục `tables[]`.
- `tools/flow_check.py` · vòng `K2.c` ~L853–858 — duyệt trường `("mode", "rows", "totalRows", "keysKept", "keysTotal")` trên mỗi mục mong đợi; thêm `"by"`, `"column"` → sinh các khẳng định `K2.c.<bảng>.by` / `K2.c.<bảng>.column` trên cả bảng mẫu lẫn bảng vào đủ. Trường vắng mặt báo `__ABSENT__` thay `None` để phân biệt `by: null` (đúng hợp đồng, mục `full`) với không phát trường — không đổi kết quả PASS của trường cũ.
- `tools/flow_check.py` · `K2.d` (`_collect_diff`) — so nguyên hai kết quả scan; `by`/`column` giống nhau giữa hai lượt nên không cần đổi.
- `tools/flow_check.py` · K4 ~L1100 — chỉ đọc `plan.key`/`plan.threshold`/`mode` của từng mục; **K4 giữ nguyên trên F012-S** (đúng chỉ thị).

**Các dòng FAIL mong đợi** — `K2.c.<bảng>.by`/`K2.c.<bảng>.column` cho mọi bảng của F012-S (product chưa phát hai trường → `actual=__ABSENT__`).

**Kết quả lượt chạy** — `py -B tools/flow_check.py --through 10` → `through=10 pass=504 fail=6 not_run=8 elapsed=98.880s`, mã thoát 1 (bản đầy đủ `wip-015A/fail-t304.txt`). Đúng sáu khẳng định vừa đổi FAIL, mọi khẳng định khác PASS (K2.c FAIL ⇒ K3–K10 bị chặn theo cơ chế cumulative):

```
FAIL K2.c.ban_hang.by expected=sharedKey actual=__ABSENT__
FAIL K2.c.ban_hang.column expected=Ma_khach actual=__ABSENT__
FAIL K2.c.khach_hang.by expected=sharedKey actual=__ABSENT__
FAIL K2.c.khach_hang.column expected=Ma_khach actual=__ABSENT__
FAIL K2.c.san_pham.by expected=None actual=__ABSENT__
FAIL K2.c.san_pham.column expected=None actual=__ABSENT__
```

### T305 — K2.sample / K4.sample trước code

**Khẳng định mới** (`tools/flow_check.py`, fixture tự dựng `_sample_mode_fixtures` ghi vào `sources/k015c`, `sources/k015d` — ba bộ theo "Kiểm K2 (bổ sung)"; giá trị mong đợi tính lại bằng code bộ kiểm: `_mode_levels` (cân nặng/số dòng theo bậc cho cột khoá riêng hoặc thứ tự dòng `u(i)=sha256(str(i))[:8]`), `_shared_level` (bậc lớn nhất khớp `B`), `_rownum_key`, `_vi_num`):

- Bộ "một bảng có khoá" `k015c/don_hang.csv` (~590 KiB, `Ma_don` duy nhất → `grain.keys=["Ma_don"]`): `K2.sample.ownkey.*` — `key:null`, `by:"ownKey"`, `column:"Ma_don"`, `threshold`/`rows`/`keysKept`/`keysTotal`/`totalRows` bằng giá trị tự tính, `rows>0`, tổng cân nặng ≤ `budgetBytes`. `K2.sample.resample.*` — `sample/resample {"key":"Ma_don"}`: `dataProfile`/`dataModel`/`duplicateKeys` của lượt sau bằng lượt mặc định (LD-R18), `key:"Ma_don"`, `by:"sharedKey"`, `column:"Ma_don"`.
- Bộ "không khoá" `k015c/nhat_ky.csv` (~590 KiB, mọi cột lặp): `K2.sample.rownum.*` — `key:null`, `by:"rowNumber"`, `column:null`, `rows` = số dòng có `u(i)<t` tự tính, `rows>0`, `keysKept:0`, `keysTotal:0`.
- Bộ "hai bảng lệch cỡ" `k015d/bang_a.csv` + `bang_b.csv` (~1,15 MiB mỗi bảng; mọi khoá riêng của `bang_a` có `u ≥ 1/2`): `K2.sample.skew.*` — bậc chung `1/2` tự tính, `bang_a` được 0 dòng ở bậc đó → `rows:1` (dòng đầu), `keysKept:0`; `bang_b` `rows`/`keysKept` tự tính; `by:"ownKey"` cho cả hai.
- `K4.sample.{ownkey,rownum}.*` (trong `check_sample_modes_write`, gọi sau khối reprepare và trước `session/close` của `check_sample_write` để `session/close` dọn luôn scan của nó): file CSV của sheet mẫu có đúng tập dòng tự tính **theo thứ tự trong file nguồn**; `label` đúng từng ký tự theo bảng hợp đồng (ownKey/rowNumber); `rows`>0; dấu `LocalDataCopilotSample` `v1:<sampleId>:<tableId>` có mặt; `confirm` chạy để dọn workspace.

**FAIL trước code** — `K4.sample.*` chạy sau K2 trong lượt đầy đủ nên được chứng minh bằng mini driver (`wip-015A/mini_driver.py`, tham số `sample2`/`sample4`; không commit):

- `sample2`: `MINI pass=21 fail=19` — đúng các FAIL mong đợi: `by`/`column` vắng (`actual=None`), `rows=0`, `keysKept/keysTotal=0`, `skew.level expected=1/2 actual=1` (chưa có lựa chọn bậc khi không khoá chung), `skew.a.rows expected=1 actual=0` (chưa có quy tắc ít nhất một dòng). `resample.profile/model/duplicates` PASS ngay vì `resample` đã chạy lại scan với khoá chung.
- `sample4`: `MINI pass=2 fail=2` — `K4.sample.{ownkey,rownum}.prepare expected=200 actual=500` (`INTERNAL_ERROR AttributeError at sample.py:206`: `write_sample` gọi `column_index(header, key)` với `key=None` → `name.casefold()`), `state=done` PASS.

**Kết quả lượt chạy** — `py -B tools/flow_check.py --through 10` → `through=10 pass=525 fail=25 not_run=8 elapsed=109.921s`, mã thoát 1 (bản đầy đủ `wip-015A/fail-t305.txt`). 25 FAIL = 6 khẳng định K2.c của T304 (vẫn FAIL đúng chủ đích — `by`/`column` chưa có trong `tables[]`) + 19 khẳng định `K2.sample.*` mới; mọi khẳng định khác PASS (K2 FAIL ⇒ K3–K10 chặn theo cumulative). `K4.sample.*` không tới được trong lượt này (chặn sau K2) — FAIL-first của nó đã chứng ở mini driver ở trên.

### T306 — code mẫu không rỗng

**File sửa và lý do** (theo A7):

- `pbip_assistant/sources/stream/sample.py` · `SampleAccumulator` — thêm track thứ tự dòng `ord_weight_diff`/`ord_count_diff` (một `u(i)` = `sha256(str(i))[:8]` mỗi dòng, cùng kỹ thuật difference-array → mọi bậc tính được không đọc lại file; bộ nhớ thêm là hằng số/bảng) và `first_row_weight` cho quy tắc ít nhất một dòng; hàm `ordinal_key` + `ordinal_weight`/`ordinal_rows`.
- `pbip_assistant/sources/stream/sample.py` · `build_sample_plan()` — có khoá chung (kể cả khoá do `resample` truyền): đúng như cũ, mục mẫu thêm `by:"sharedKey"`, `column`=khoá; mục vào đủ `by:null`, `column:null`. Không khoá chung và có bảng mẫu: `by` theo `grain.keys` của `dataModel` (đúng một cột và cột đó tra được trong header → `ownKey`/`column`; còn lại → `rowNumber`/`column:null`), chọn bậc chung lớn nhất khớp `B` (cân nặng từ cột khoá riêng hoặc track thứ tự dòng), bảng được 0 dòng ở bậc đó ghi `rows:1`; `rowNumber` có `keysKept:0`, `keysTotal:0`.
- `pbip_assistant/sources/stream/sample.py` · `label_for()` — đổi chữ ký `(rows, total, by, column, threshold)`; nhãn `sharedKey` giữ nguyên từng ký tự, `ownKey`/`rowNumber` theo bảng nhãn hợp đồng Bước 4 (nối thêm ` · mẫu riêng của bảng này, không nối được với bảng khác`).
- `pbip_assistant/sources/stream/scan.py` · `write_sample()` — chọn dòng theo `by`/`column` của **từng** mục kế hoạch (`sharedKey`/`ownKey` → `key_value` trên cột `column`; `rowNumber` → `ordinal_key` trên số dòng); khi `by != "sharedKey"` và mẫu rỗng thì giữ đúng dòng dữ liệu đầu tiên (áp cả khi `lowered` hạ bậc làm rỗng); `label` truyền `by`/`column`.
- `large.py` không sửa: `sample/prepare`/`resample` không cần chuyển trường mới — `by`/`column` đi trong `samplePlan` và `label` được tạo trong `write_sample`.

**Sửa khẳng định đã commit** (commit riêng `T306: correct the K4.sample check position`): vị trí gọi `check_sample_modes_write` — bản T305 đặt **trước** khối reprepare của `check_sample_write`. Nhưng `JobRegistry.start` (jobs.py L101–103) xoá mọi job cùng `kind` khi một job mới khởi động → hai lượt scan của `check_sample_modes_write` đá job scan F012-S → `sample/prepare` của `K4.reprepare` không còn đọc được `job.result` → `LD_JOB_UNKNOWN` 400 (lượt T306-1 `pass=658 fail=3 not_run=9`: `K4.reprepare.status/workspace`, `K4.close.workspace_removed`). Sửa: gọi `check_sample_modes_write` **sau** `K4.reprepare.workspace`, trước `session/close` — nó tự scan → prepare ngay (job còn sống) rồi `confirm`, và `close_session_state` dọn nốt `_large_scans`/`_large_scan_inputs`/`_large_samples` của nó nên `K4.close.state` vẫn đếm 0. Lý do: khẳng định `K4.reprepare.*`/`K4.close.*` đã commit đòi hỏi scan job của K4 còn sống tới điểm reprepare.

**Kết quả lượt chạy** — `py -B tools/flow_check.py --through 10` → `through=10 pass=1352 fail=0 not_run=3 elapsed=653.048s`, mã thoát 2 (bản đầy đủ `wip-015A/pass-t306-2.txt`; `not_run=3` chỉ `K4.excel.*`; 1352 = 1290 mốc T303 + 6 `K2.c.*` của T304 + 40 `K2.sample.*` + 16 `K4.sample.*`; mini-driver trước đó `sample2` 40/40 và `sample4` 16/16).

### T307 — năng lực `folderImportV1`

**Khẳng định mới** trong `check_large_ui` (được gọi ngay sau bootstrap của server chính; thêm tham số `expect_powerbi` vì server chính chỉ gán `large_pbi_mcp_command` + `large_pbi_mapping="fake"` khi `through >= 9`):

- `K1.cap.largeDataV1` → `True`; `K1.cap.folderImportV1` → `False` (theo A8: hằng `FOLDER_IMPORT_ENABLED = False`); `K1.cap.largePowerBiV1` → `through >= 9` (khớp kỳ vọng `K10.cap.*`: server có command + mapping `fake` ⇒ `True`, còn lại `False`).

**FAIL trước code** — `py -B tools/flow_check.py --through 10` → `through=10 pass=64 fail=1 not_run=9 elapsed=3.299s`, mã thoát 1 (bản đầy đủ `wip-015A/fail-t307.txt`): đúng `FAIL K1.cap.folderImportV1 expected=False actual=None`; `K1.cap.largeDataV1`/`K1.cap.largePowerBiV1` PASS; K2–K10 chặn theo cumulative.

**Code A8** — `large.py`: hằng `FOLDER_IMPORT_ENABLED = False` (trước `class LargeEndpoints`). `server.py`: thêm `FOLDER_IMPORT_ENABLED` vào dòng import đã có từ `endpoints/large` + đúng một dòng `"folderImportV1": FOLDER_IMPORT_ENABLED` vào `capabilities`. Không lệnh `preparation` nào bị chặn/đổi.

**Commit `5a81dd6`** qua index tạm (quy trình NEXT-012US4): blob `server.py` dựng từ `HEAD` + riêng hai hunk của tôi (`server_t307.py`), `large.py` add từ working copy; `write-tree` → `commit-tree` → `update-ref HEAD` → `git reset -q HEAD -- <hai file>` đồng bộ index thật chỉ cho hai file. Kiểm sau commit: `git show --stat HEAD` = đúng 2 file (`large.py` +3, `server.py` +5/−1); `git diff --cached --name-status | wc -l` = 398; `git diff -- pbip_assistant/coordinator/server.py` so với `wip-015A/server_py-owner.diff`: tập dòng `+`/`−` **giống hệt** (8 dòng `+`, 1 dòng `−` — `server_py-after.diff`), phần sửa của chủ dự án còn nguyên.

**Lượt xanh + smoke** — `py -B tools/flow_check.py --through 10` → `through=10 pass=1355 fail=0 not_run=3 elapsed=653.246s`, mã thoát 2 (bản đầy đủ `wip-015A/pass-t307.txt`; `not_run=3` chỉ `K4.excel.*`). Smoke (`wip-015A/smoke.txt`): import đủ 173 module `pbip_assistant`, 0 lỗi; `py -B -m pbip_assistant --help` exit 0; `py -B -m pbip_assistant.webapp --help` exit 0; `git diff --check` trên các file đã sửa → 0 dòng.

### T308 — chạy và ghi

**Lệnh phải đạt 1** — `py -B tools/flow_check.py --through 10` → `through=10 pass=1355 fail=0 not_run=3 elapsed=653.246s`, mã thoát 2 (`wip-015A/pass-t307.txt`; `not_run=3` chỉ `K4.excel.*`). **1355 = 1220 mốc + 135 khẳng định mới** — phân bổ: `K1.cap.*` 3 + `K1.compat.*` 6 + `K1.sheet.*` 29 + `K2.c.<bảng>.{by,column}` 6 + `K2.sheet.*` 16 + `K2.sample.*` 40 + `K4.sample.*` 16 + `K8.sheet.*` 19 = 135.

Mọi dòng khẳng định của các nhóm mới trong lượt xanh (giá trị dài rút gọn, nguyên văn trong `pass-t307.txt`):

```
PASS K1.cap.largeDataV1 expected=True actual=True
PASS K1.cap.folderImportV1 expected=False actual=False
PASS K1.cap.largePowerBiV1 expected=True actual=True
PASS K1.compat.sheet expected=San_pham actual=San_pham
PASS K1.compat.sheets expected=['San_pham'] actual=['San_pham']
PASS K1.compat.reading expected={'sheet': 'San_pham'} actual={'sheet': 'San_pham'}
PASS K1.compat.tableName expected=san_pham actual=san_pham
PASS K1.compat.fileId
PASS K1.compat.csv_no_sheet
PASS K1.sheet.select expected=200 actual=200
PASS K1.sheet.entries expected=3 actual=3
PASS K1.sheet.order expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=['Don_hang', 'Khach_hang', 'Ghi_chu']
PASS K1.sheet.sheet_field expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=['Don_hang', 'Khach_hang', 'Ghi_chu']
PASS K1.sheet.fileIds
PASS K1.sheet.sheets_field
PASS K1.sheet.reading
PASS K1.sheet.meta
PASS K1.sheet.questions expected=[] actual=[]
PASS K1.sheet.ready expected=True actual=True
PASS K1.sheet.subset2.status expected=200 actual=200
PASS K1.sheet.subset2.order expected=['Don_hang', 'Khach_hang'] actual=['Don_hang', 'Khach_hang']
PASS K1.sheet.subset2.sheets
PASS K1.sheet.subset1.status expected=200 actual=200
PASS K1.sheet.subset1.entries expected=1 actual=1
PASS K1.sheet.subset1.tableName expected=so_lieu actual=so_lieu
PASS K1.sheet.subset1.sheet expected=Don_hang actual=Don_hang
PASS K1.sheet.subset1.sheets expected=['Don_hang', 'Khach_hang', 'Ghi_chu'] actual=['Don_hang', 'Khach_hang', 'Ghi_chu']
PASS K1.sheet.invalid.unknown expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.invalid.empty expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.invalid.dupe expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.invalid.nonstring expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.invalid.emptysheet expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.invalid.csv expected=INVALID_REQUEST actual=INVALID_REQUEST
PASS K1.sheet.collision.status expected=200 actual=200
PASS K1.sheet.collision.questions expected=1 actual=1
PASS K1.sheet.collision.entry expected=khac.xlsx actual=khac.xlsx
PASS K1.sheet.collision.tableName expected=Don_hang actual=Don_hang
PASS K1.sheet.collision.ready expected=True actual=True
PASS K2.c.ban_hang.by expected=sharedKey actual=sharedKey
PASS K2.c.ban_hang.column expected=Ma_khach actual=Ma_khach
PASS K2.c.khach_hang.by expected=sharedKey actual=sharedKey
PASS K2.c.khach_hang.column expected=Ma_khach actual=Ma_khach
PASS K2.c.san_pham.by expected=None actual=None
PASS K2.c.san_pham.column expected=None actual=None
PASS K2.sheet.scan.state expected=done actual=done
PASS K2.sheet.scan.fileCount expected=3 actual=3
PASS K2.sheet.scan.bytes_progress
PASS K2.sheet.tables expected=['S_ba', 'S_hai', 'S_mot'] actual=['S_ba', 'S_hai', 'S_mot']
PASS K2.sheet.S_mot.rows expected=120 actual=120
PASS K2.sheet.S_mot.columns expected=['Ma', 'Ten', 'Khu_vuc'] actual=['Ma', 'Ten', 'Khu_vuc']
PASS K2.sheet.S_hai.rows expected=80 actual=80
PASS K2.sheet.S_hai.columns expected=['So', 'Mo_ta'] actual=['So', 'Mo_ta']
PASS K2.sheet.S_ba.rows expected=40 actual=40
PASS K2.sheet.S_ba.columns expected=['Cot_1'] actual=['Cot_1']
PASS K2.sheet.all.entries expected=4 actual=4
PASS K2.sheet.note.state expected=failed actual=failed
PASS K2.sheet.note.code expected=LD_SOURCE_UNREADABLE actual=LD_SOURCE_UNREADABLE
PASS K2.sheet.note.file expected=bo_ba.xlsx · Ghi_chu actual=bo_ba.xlsx · Ghi_chu
PASS K2.sheet.reselect.state expected=done actual=done
PASS K2.sheet.source_intact expected=5181904199cbf8f7ac764fc25c565d1668fdc7dfdebabd77993f8b70315fddfc actual=5181904199cbf8f7ac764fc25c565d1668fdc7dfd ... <rut gon; day du trong pass-t307.txt>
PASS K2.sample.ownkey.state expected=done actual=done
PASS K2.sample.ownkey.key expected=None actual=None
PASS K2.sample.ownkey.by expected=ownKey actual=ownKey
PASS K2.sample.ownkey.column expected=Ma_don actual=Ma_don
PASS K2.sample.ownkey.threshold expected=1 actual=1
PASS K2.sample.ownkey.rows expected=4410 actual=4410
PASS K2.sample.ownkey.rows_positive
PASS K2.sample.ownkey.totalRows expected=4410 actual=4410
PASS K2.sample.ownkey.keysKept expected=4410 actual=4410
PASS K2.sample.ownkey.keysTotal expected=4410 actual=4410
PASS K2.sample.ownkey.weight_budget
PASS K2.sample.resample.status expected=200 actual=200
PASS K2.sample.resample.started expected=True actual=True
PASS K2.sample.resample.state expected=done actual=done
PASS K2.sample.resample.profile expected={'schemaVersion': '1.1', 'snapshotHash': 'sha256:b993c31b00785cfb9e03fe416f6df5805da925c7293e1c22971e5823027c ... <rut gon; day du trong pass-t307.txt>
PASS K2.sample.resample.model expected={'schemaVersion': '1.0', 'snapshotHash': 'sha256:b993c31b00785cfb9e03fe416f6df5805da925c7293e1c22971e5823027cb3 ... <rut gon; day du trong pass-t307.txt>
PASS K2.sample.resample.duplicates expected=[] actual=[]
PASS K2.sample.resample.key expected=Ma_don actual=Ma_don
PASS K2.sample.resample.by expected=sharedKey actual=sharedKey
PASS K2.sample.resample.column expected=Ma_don actual=Ma_don
PASS K2.sample.rownum.state expected=done actual=done
PASS K2.sample.rownum.key expected=None actual=None
PASS K2.sample.rownum.by expected=rowNumber actual=rowNumber
PASS K2.sample.rownum.column expected=None actual=None
PASS K2.sample.rownum.threshold expected=1 actual=1
PASS K2.sample.rownum.rows expected=5080 actual=5080
PASS K2.sample.rownum.rows_positive
PASS K2.sample.rownum.keysKept expected=0 actual=0
PASS K2.sample.rownum.keysTotal expected=0 actual=0
PASS K2.sample.skew.state expected=done actual=done
PASS K2.sample.skew.level expected=1/2 actual=1/2
PASS K2.sample.skew.a.level_rows expected=0 actual=0
PASS K2.sample.skew.a.by expected=ownKey actual=ownKey
PASS K2.sample.skew.a.column expected=Ma actual=Ma
PASS K2.sample.skew.a.rows expected=1 actual=1
PASS K2.sample.skew.a.keysKept expected=0 actual=0
PASS K2.sample.skew.b.by expected=ownKey actual=ownKey
PASS K2.sample.skew.b.column expected=Ma_b actual=Ma_b
PASS K2.sample.skew.b.rows expected=5252 actual=5252
PASS K2.sample.skew.b.keysKept expected=5252 actual=5252
PASS K4.sample.ownkey.state expected=done actual=done
PASS K4.sample.ownkey.prepare expected=200 actual=200
PASS K4.sample.ownkey.header expected=['Ma_don', 'Mo_ta', 'Khu_vuc', 'Ghi_chu'] actual=['Ma_don', 'Mo_ta', 'Khu_vuc', 'Ghi_chu']
PASS K4.sample.ownkey.rows_order expected=[['MD000001', 'don hang 1', 'KV1', 'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.ownkey.rows_positive
PASS K4.sample.ownkey.label expected=Mẫu: 4.410 trong 4.410 dòng · lấy theo Ma_don, 1 · mẫu riêng của bảng này, không nối được với bảng khác actual=Mẫ ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.ownkey.marker expected={'property': 'LocalDataCopilotSample', 'value': 'v1:smp_c6d0a5cb96ab31a0b3f35a837d36c8f1:tbl_d61de692ba10'} actu ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.ownkey.sheet_rows expected=4410 actual=4410
PASS K4.sample.rownum.state expected=done actual=done
PASS K4.sample.rownum.prepare expected=200 actual=200
PASS K4.sample.rownum.header expected=['Loai', 'Khu', 'So', 'Mo'] actual=['Loai', 'Khu', 'So', 'Mo']
PASS K4.sample.rownum.rows_order expected=[['L1', 'K1', '1', 'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.rownum.rows_positive
PASS K4.sample.rownum.label expected=Mẫu: 5.080 trong 5.080 dòng · lấy đều theo thứ tự dòng, 1 · mẫu riêng của bảng này, không nối được với bảng khác  ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.rownum.marker expected={'property': 'LocalDataCopilotSample', 'value': 'v1:smp_ef9ae63e8e4c38819d910fa77c293a26:tbl_a1f6824acda1'} actu ... <rut gon; day du trong pass-t307.txt>
PASS K4.sample.rownum.sheet_rows expected=5080 actual=5080
PASS K8.sheet.scan expected=True actual=True
PASS K8.sheet.tables expected=['Danh_muc', 'Giao_dich'] actual=['Danh_muc', 'Giao_dich']
PASS K8.sheet.rel.status expected=measured actual=measured
PASS K8.sheet.rel.matched expected=60 actual=60
PASS K8.sheet.rel.total expected=60 actual=60
PASS K8.sheet.cards expected=True actual=True
PASS K8.sheet.cards.state expected=done actual=done
PASS K8.sheet.dest expected=None actual=None
PASS K8.sheet.clean.start expected=True actual=True
PASS K8.sheet.clean.state expected=done actual=done
PASS K8.sheet.clean.result expected=200 actual=200
PASS K8.sheet.files
PASS K8.sheet.Danh_muc.rows expected=[['DM01', 'danh muc 1', 'A'], ['DM02', 'danh muc 2', 'A'], ['DM03', 'danh muc 3', 'A'], ['DM04', 'danh muc 4', 'A ... <rut gon; day du trong pass-t307.txt>
PASS K8.sheet.Giao_dich.rows expected=[['GD0001', 'DM01', '1000'], ['GD0002', 'DM02', '2000'], ['GD0003', 'DM03', '3000'], ['GD0004', 'DM04', '4000'], ... <rut gon; day du trong pass-t307.txt>
PASS K8.sheet.mohinh.tables
PASS K8.sheet.mohinh.relationship
PASS K8.sheet.schema.tables
PASS K8.sheet.doichieu.files
PASS K8.sheet.source_intact expected=f0ed42afe4db23565ec5cc8449d7dd037f104e4b61f95d1c74fc61a24db84d0b actual=f0ed42afe4db23565ec5cc8449d7dd037f104e4b6 ... <rut gon; day du trong pass-t307.txt>
```

**Lệnh phải đạt 2** — `py -B tools/flow_check.py --through 4 --scale large` (chạy một mình, sau lệnh 1) → `through=4 pass=611 fail=0 not_run=3 elapsed=3083.207s`, mã thoát 2 (`wip-015A/pass-t308-large.txt`; `not_run=3` chỉ `K4.excel.*`).

```
MEASURE passA.elapsedSeconds=490.867722 passA.peakMemoryBytes=3285032960
MEASURE prepare.elapsedSeconds=175.920
MEASURE import.elapsedSeconds=3.531 import.bytes=3263127
```

So mốc 014E r2 (điều kiện dừng 4): `passA.elapsedSeconds` **490,868 s nằm trong dải mốc 480–500 s** (~0,98× của 499,559 s) — không chậm hơn quá 10 %; `prepare.elapsedSeconds` 175,920 s (~1,02× của ~173 s); `passA.peakMemoryBytes` 3 285 032 960 (~3,06 GiB, của tiến trình bộ kiểm — nó nạp cả fixture vào bộ nhớ để tự tính mong đợi) so 3 282 628 608 (~3,29 GB) của lượt trước → **+0,07 %**, xa ngưỡng +10 %. `--through 10 --scale large` không thuộc chặng: **Not run**.


### P1·015B — khẳng định A15-1 (mẫu riêng `ownKey`/`rowNumber` ở bậc phân số) và A15-2 (dòng ép giữ trong ngân sách bậc)

**Khẳng định mới** trong `check_sample_modes` (nối vào cuối `check_scan`) và `check_sample_modes_write` (trong `check_sample_write`, sau `K4.reprepare`), `tools/flow_check.py`; hai bộ tự dựng nặng hơn 2 MiB cân nặng + bộ "first row decides":

- `K2.sample.ownkey2.*` (13) — bộ một CSV một khoá (`Ma_don`), cân nặng > 2 MiB: `by: "ownKey"`, `key: null`, `threshold` phân số (`1/2`), `rows < totalRows` và bằng đúng số dòng bộ kiểm tính bằng `u(i)`; `weight_budget` (tổng cân nặng ≤ `budgetBytes`), `level_max` (bậc lớn hơn kế tiếp thì vượt trần ⇒ bậc là lớn nhất).
- `K2.sample.rownum2.*` (13) — bộ một CSV không khoá một cột: `by: "rowNumber"`, cùng dạng khẳng định trên (`rows` tính theo `u(i)` của `ordinal_key`).
- `K2.sample.skew2.*` (11) — bộ `k015f/bang_c.csv` + `k015f/bang_d.csv`: `bang_c` mọi khoá riêng ở `u ≥ 1/2` với **dòng dữ liệu đầu rất nặng** (trải ~129 ô, mỗi ô < `MAX_CELL_CHARS` 10 000 — ô đơn > 10 000 ký tự bị `LD_SOURCE_LIMIT` ở `reader.py:293`). `differs` chứng bậc có/không tính dòng ép giữ khác nhau; `level`/`budget`/`budget_over` chứng bậc chọn có tính dòng ép giữ và vẫn vượt trần nếu lên bậc lớn hơn; `c.*`/`d.*` khẳng định `by`/`column`/`rows`/`keysKept` từng bảng.
- `K4.sample.ownkey2.*` (8) và `K4.sample.rownum2.*` (8) — file CSV của sheet mẫu đúng tập dòng bộ kiểm tự tính, đúng thứ tự; `label` đúng từng ký tự; `marker` đúng `{property, value}`.
- `K2.sample.skew.budget_forced` (1) — trong bộ lệch cỡ cũ, tổng cân nặng gồm cả dòng đầu bị ép giữ không vượt `budgetBytes` (đã PASS ngay: bậc `1/2` của bộ này để `bang_a` giữ 0 dòng và dòng ép giữ nhỏ).

**FAIL-first** — mini driver (`wip-015B/mini_driver.py sample2`/`sample4`, chạy riêng các hàm kiểm mới trên server in-process):
- Lượt đầu `MINI pass=69 fail=11`: `bang_c.csv` bản đầu có một ô > 10 000 ký tự → scan `LD_SOURCE_LIMIT` tại `rowNumber: 2` (`reader.py` `MAX_CELL_CHARS`, không ai đặt `csv.field_size_limit`). Sửa fixture: trải dòng nặng qua ~129 ô ≤ 10 KiB.
- Sau sửa fixture `MINI pass=76 fail=4`: đúng bốn khẳng định chờ FAIL của A15-2 — `skew2.level` (expected `1/5`, actual `1/2`), `skew2.budget`, `skew2.d.rows` (expected 4894, actual 12010), `skew2.d.keysKept`. `K4` leg `MINI pass=32 fail=0`.
- **Đạt ngay** (sản phẩm đã đúng, khớp phép thử của Fable ở bậc `1/5`): toàn bộ `ownkey2.*`/`rownum2.*` (K2 + K4), `skew2.differs`, `skew2.budget_over`, `skew2.c.*`, `skew2.d.by`, `skew2.d.column`, `skew.budget_forced`.

**Lượt `--through 10` (trước code)** — `through=10 pass=589 fail=4 not_run=8 elapsed=124.902s`, mã thoát 1 (bản đầy đủ `wip-015B/pass-p1-failfirst.txt`): đúng 4 FAIL của A15-2; `not_run=8` gồm 3 `K4.excel.*` cộng các khối chặn sau K2 (K3–K10, `K4.sample.*`).

**Luot `--through 10` xanh (sau code P2)** - `through=10 pass=1411 fail=0 not_run=3 elapsed=692.086s`, ma thoat 2 (ban day du `wip-015B/pass-p2-green.txt`). 1411 = 1355 moc 015A + 56 khang dinh `sample` moi cua P1 (dem trong output: `ownkey2`/`rownum2`/`skew2`/`budget_forced`, K2+K4).

### T312a - kich ban mo phong mot loi vao (FAIL-first)

Kich ban `.artifacts/handover/wip-015B/sim_single_entry.js` (khong commit): mo phong DOM + `fetch` + bridge trong node, nap dung cac file JS thuc cua repo qua `vm` (8 file taskpane/large_flow) va doc `taskpane.html` that; the gioi nang luc doi duoc qua `SIM_CAPS`; thu muc ma nguon file qua `SIM_ADDIN_DIR`.

Ban sim cuoi (73 khang dinh) chay tren code o `HEAD` (trich `git show HEAD:` vao `wip-015B/head-js/`): **`SIM pass=21 fail=49`** - ban day du `wip-015B/sim-fail.txt`. 70/73 khang dinh chay toi; 3 khang dinh o nhanh sau khong den duoc vi code cu khong mo bang khi bam "Chon thu muc".

FAIL-first dung ky vong: phan lon khang dinh FAIL - toan bo LD-AC42 (khoa/mo nut), LD-AC48 + B6/B7 (tick sheet, cau hoi dinh dang, gui cau tra loi, loi sheet), B8 (nhan mau cua server, cau khong-ma-chung), B9 (chuoi "lon"). Cac khang dinh PASS tren code cu la phan da dung san (vi du `ac41.step1_title` do `mount()` render san buoc 1 vao panel du panel con `hidden`).

Ba chu y khi viet sim: (1) lang nghe `change` chu khong `click` cho checkbox/radio theo code that; (2) truong loi scan la `fileName` dang `"<file> · <sheet>"` (jobs.py), khong phai `file`; (3) `files[]` cua `select` khong co `relativePath` - client map `name -> relativePath` qua `S.filePaths` dung tu `S.checked` o buoc 1.

### T309 - loi vao (commit `3eca69a`)

- `taskpane_core.js`: them `state.folderImportV1` (1 dong, index tam - file co sua cua chu; sau commit diff con lai = dung 1 hunk cua chu `@@ -323`, so sanh `wip-015B/taskpane_core_js-owner.diff`).
- `taskpane.html`: bo `assistant-choose-large`; `ld-panel-title` doi thanh "Làm sạch dữ liệu từ thư mục" (index tam; diff con lai = dung 1 hunk cua chu `@@ -274`, `wip-015B/taskpane_html-owner.diff`).
- `taskpane.js`: mount `ReqwiseLargeFlow` khong con nut; `onExit` phuc hoi `flow-source-section` + `nav.assistant-journey`; `onBrowse` dinh tuyen - `folderImportV1` -> trinh duyet cu, `largeDataV1` -> `pickRoot()` 1 lan roi `open({rootName})`, ca hai tat -> `folderEnabled:false`.
- `assistant_entry.js`: them opt `folderEnabled`; nut thu muc `disabled` + cau khoa trong `assistant-source-message` khi khong du nang luc; workbookEnabled giu nguyen.
- `large_flow.js` (chi hunk T309): buoc 1 doi tieu de/nut "Đổi thư mục…" + `resetFlow()`; `open(options)` - `open({rootName})` nap thu muc, `open()` khong tham so giu hanh vi cu; footer "Đóng và về bước Nguồn".

### T310 - buoc 2 (commit `b878425`)

- State moi `filePaths`/`sheetTicks`/`sheetMeta`; `initSheetTicks()` ghi meta cho file xlsx nhieu sheet va tick san cac sheet co muc; `itemsForSelect()` sinh `{relativePath, sheets:[...tick]}` (gom ca nhom da bo het tick nho `sheetMeta`); `toggleSheet()` goi lai `select` khi con >=1 tick, bo het thi chi `render()` (khong goi server) + cau nhac + khoa nut doc.
- `renderStep2` viet lai: bang "Doc nhu" moi muc mot dong (`f.sheet`), moi sheet file nhieu-sheet mot dong voi o tick (ca sheet da bo tick, nho `sheetMeta`); cau hoi `delimiter` -> radio, `tableName` -> o nhap, kind la -> ten kind + o nhap; nut "Gửi câu trả lời" `disabled` toi khi du cau tra loi; loi scan doc `error.fileName` dang `"<file> · <sheet>"` -> cau bao dung ten; `INVALID_REQUEST` (moi lenh, trong `act()`) -> "Lựa chọn không khớp với file. Hãy chọn lại.".

### T311 - cau chu + buoc 4 (commit `ef969cb`)

- B8: duoi bang mau hien `s.label` cua server tung sheet (khong tu dung); khi `samplePlan.key == null` va co it nhat mot bang `mode:"sample"` hien "Bộ này không có mã chung giữ a các bảng, nên mỗi bảng được lấy mẫu riêng."; nut lay mau lai giu nguyen.
- B9: viet lai 3 chuoi con "lớn": `LD_SOURCE_LIMIT` -> "File vượt giới hạn 512 MiB mỗi file hoặc 1 GiB cả bộ."; loi dong -> "Đã đóng quy trình làm sạch."; hint buoc 4 -> "Với bộ nhiều dòng, bước này có thể mất vài phút. Không đóng task pane.". `grep "lớn"` tren `large_flow.js` + `taskpane.html` = 0 ket qua.

### T312 - DUNG THEO DIEU KIEN 1

- `node --check` 4/4 file da sua: OK (`large_flow.js`, `taskpane.js`, `assistant_entry.js`, `taskpane_core.js`).
- `sim_single_entry.js` tren code moi: **`SIM pass=73 fail=0`** (`wip-015B/sim-pass.txt`).
- Sim cu: `wip-013F/sim_k1_sample_source.js` -> `PASS 9 / 9`; `wip-014E/sim_pbi_steps.js` -> `PASS 90 / 90`.
- **`wip-013F/sim_large_flow.js` HONG** - crash tai dong 186:
  `SIM ERROR TypeError: Cannot read properties of undefined (reading 'click')`
  Nguyen nhan: sim tim nut "Chọn thư mục" o buoc 1; nut nay da doi thanh "Đổi thư mục…" theo B5.
- Bang chung sim nay DANG XANH truoc khi doi: ban sao `wip-015B/sim_large_flow_head.js` (chi doi duong dan nap sang `head-js/large_flow.js` = code o `HEAD` cu) chay **`PASS 42 / 42`**.
- Quyet dinh: DUNG theo dieu kien 1 vi ly do hong (nut buoc 1 doi ten theo B5; `open({rootName})` cua B2) **nam ngoai hai truong hop duoc phep sua ban sao** (bam `assistant-choose-large`, so chuoi chua "lớn"). Luu y: bridge gia cua sim co san `pickRoot`, nen ban sao neu duoc phep chi can doi toi thieu (nhan nut + cach mo `open({rootName})`).

- **Cau hoi**: cho phep sua ban sao `sim_large_flow.js` trong `wip-015B/` cho ly do doi ten nut buoc 1 (B5) / chu ky `open({rootName})` (B2) khong? Neu khong: danh dau kich ban nay loi thoi cho 015B va ghi vao so?

### FIX r2 - VERDICT FIX (K1-K5)

VERDICT-015B-r1 tra loi cau hoi dung: cho phep sua ban sao kich ban 013F cho phan mo dau buoc 1. Ba loi giao dien Fable tim them: K2 (nut thu muc sang nhung khong co duong di), K3 (hai file cung ten), K4 (cau INVALID_REQUEST ap cho moi lenh). Moi fix deu viet ca mo phong FAIL truoc trong `sim_single_entry.js`.

- **K1 - ban sao kich ban 013F** `wip-015B/sim_large_flow_015.js`: chi doi **1 dong** o hanh trinh buoc 1 - `findBtn(panel, "Chọn thư mục").click()` -> `findBtn(panel, "Đổi thư mục").click()` (nut doi ten theo B5); them 1 dong chu thich dau file. Khong cham khang dinh buoc 2-8. Ket qua **`PASS 42 / 42`**. Sim goc 013F nguyen ven.
- **K2 - nut chi bat khi co duong di** (`taskpane.js`, commit `77b120a`): `folderEnabled` = `folderImportV1 === true || Boolean(state.largeFlow)` (truoc do `largeDataV1 || folderImportV1` -> khi bang quy trinh khong mount duoc thi nut van sang nhung `onBrowse` thoat im). Ca mo phong the gioi D (`largeDataV1` nhung thieu `#ld-panel`): FAIL truoc (`k2.folder_locked`, `k2.lock_message`), PASS sau.
- **K3 - khoa sheet theo duong dan tuong doi** (`large_flow.js`, commit `c6c11f9`): `filePaths` (khoa theo basename) bo, thay `itemPaths` + `lastItems`; `fileRels()` ghep tung muc `files[]` voi `relativePath` da gui **theo thu tu** (server tra items theo thu tu gui, sheet mot file lien nhau; muc co `sheets` chiem dung `sheets.length` dong); `sheetTicks`/`sheetMeta` khoa theo `relativePath`; cot File hien `rel` khi hai file trung ten (`disp()`). Ca mo phong `2025/so_lieu.xlsx` + `2026/so_lieu.xlsx`: FAIL truoc (5 khang dinh `k3.*`), PASS sau - select gui hai `relativePath` khac nhau, file 1 giu 3 sheet, file 2 con 2.
- **K4 - INVALID_REQUEST chi cho select/reading** (`large_flow.js`, commit `2d2f6a4`): `call()` gan `error.command = action` khi nem loi; `act()` chi dung cau "Lựa chọn không khớp..." khi `error.command` la `select`/`reading`; lenh khac (rules/edit, sample/prepare, pbi/*) giu `failureText(error) + " (CODE)"` nhu cu. Ca mo phong `INVALID_REQUEST` tu `sample/prepare`: FAIL truoc (`k4.not_selection_text`, `k4.code_shown`), PASS sau.

**Ket qua sim sau fix:** `SIM pass=85 fail=0` (73 cu + 12 moi: k2 x4, k3 x6, k4 x2). `sim_large_flow_015.js` 42/42, `sim_k1_sample_source.js` 9/9, `sim_pbi_steps.js` 90/90. `node --check` `large_flow.js` + `taskpane.js`: OK.

### T313 - chay lai sau vong FIX (mo phong, khong Excel that)

`py -B tools/flow_check.py --through 10` sau ba fix K2/K3/K4: **`through=10 pass=1411 fail=0 not_run=3 elapsed=671.104s`**, ma thoat 2 (ban day du `wip-015B/pass-r2-through10.txt`). `not_run=3` = chi `K4.excel.*`; `--scale large` Not run (khong thuoc chang). Cac fix chi cham JS task pane - khong duoi mat khu vuc `flow_check` phu, nhung lenh bat buoc van chay lai.

**Luu y**: moi bang chung giao dien (T309-T311 + K1-K4) la MO PHONG DOM trong node (`sim_single_entry.js` 85/85, `sim_large_flow_015.js` 42/42, `sim_pbi_steps.js` 90/90, `sim_k1_sample_source.js` 9/9); khong phai kiem tren Excel that.

### T314 — tài liệu: bảng đối chiếu câu ↔ code (số dòng ở HEAD `9b801c6d`)

Mọi câu mới trong 5 file tài liệu được đối chiếu trước khi ghi. `docs/current/CURRENT_STATUS.md` ghi sau T315–T316 với số thật.

| Câu trong tài liệu | Chứng cứ code |
| --- | --- |
| Bước Nguồn có đúng hai nút "Chọn thư mục"/"Dùng dữ liệu trong workbook" | `taskpane.html`:82–83 (hai `button`); không còn `assistant-choose-large` |
| Bảng quy trình tên "Làm sạch dữ liệu từ thư mục" | `taskpane.html`:142–143 (`#ld-panel`, `ld-panel-title`) |
| `folderEnabled = folderImportV1 === true || Boolean(state.largeFlow)` | `taskpane.js`:317 |
| `folderImportV1===true` → đường cũ `browser.open()/reopen()` | `taskpane.js`:297–298 |
| `largeDataV1` → `pickRoot()` rồi `open({rootName})` | `taskpane.js`:301–307; `large_flow.js`:1598–1602 |
| Khi mở: `flow-source-section` + `nav.assistant-journey` ẩn; đóng hiện lại | `taskpane.js`:303–306 (ẩn), 196–201 (khôi phục trong `showSource`); `large_flow.js`:1593–1596 (`close()` → `onExit`) |
| Không năng lực nào → nút khoá + câu giải thích | `assistant_entry.js`:66–68 (disabled + "Bản coordinator này chưa hỗ trợ đọc dữ liệu từ thư mục. Hãy cập nhật coordinator."), 170 (guard click) |
| Bước 1: nút "Đổi thư mục…" | `large_flow.js`:272–280 (`pickRoot` + `resetFlow` + `browse("")`) |
| `INVALID_REQUEST` của `select`/`reading` → "Lựa chọn không khớp với file. Hãy chọn lại." | `large_flow.js`:1546–1550 (`error.command` ∈ {`select`,`reading`}); `call()` gắn `error.command` |
| Bước 2: mỗi sheet một dòng ô tick, mặc định tick hết, nhớ theo đường dẫn tương đối | `large_flow.js`:328 (`itemPaths`), 353 (`fileRels()` ghép theo thứ tự `items`), 368–391 (`sheetTicks` khoá theo `rel`), 484 (`cb.checked`) |
| Bỏ hết tick một file → câu nhắc + "Bắt đầu đọc" khoá | `large_flow.js`:523–524 (`emptyGroup` + hint), 560 (`start.disabled`) |
| Lỗi sheet: "Sheet X của file Y không đọc được như một bảng…" | `large_flow.js`:553–556 (tách `err.fileName` theo " · "); `scan.py`:101–113 (`name · sheet`); `large.py`:102 (`LD_SOURCE_UNREADABLE`) |
| Nút "Đóng và về bước Nguồn" | `large_flow.js`:1571 |
| Màn bước 4/nhãn sheet hiện `label` của server | `large_flow.js`:719 (`s.label`); `sample.py`:83–94 (`label_for`) |
| Ba cách lấy mẫu `sharedKey`/`ownKey`/`rowNumber`; bảng không khoá chung ≥ 1 dòng | `sample.py`:311 (`sharedKey`), 320–321 (floor `rows==0→1`), 325 (`ownKey`/`rowNumber`); `BUDGET_BYTES`:25 (2 MiB), `FULL_LIMIT_BYTES`:26 (512 KiB = 25%) |
| `folderImportV1` lấy từ một hằng số, mặc định `false` | `large.py`:224 (`FOLDER_IMPORT_ENABLED = False`); `server.py`:481 (capabilities) |
| Một XLSX nhiều sheet → một mục `files[]` mỗi sheet, `fileId` theo `[relativePath, stamp, sheet]` | `large.py`:124–130 (vòng `chosen`, `material` gồm `relative`/`mark`/`sheet`, `tableName=sheet.strip()`) |
| mount `largeFlow` khi `state.largeDataV1` + panel có mặt | `taskpane.js`:193–205 |
| `open()`/`onExit`/resetFlow | `large_flow.js`:83, 1574, 1593–1602 |

**Phép so tách commit:** `git diff -- <file>` sau mỗi commit index tạm có tập dòng `+`/`-` bằng bản lưu `wip-015C/*-owner.diff` (không tính dòng `index`, `@@`, `+++`/`---`): AGENTS.md ✓, ARCHITECTURE.md ✓, README.md ✓, `tools/excel_addin/README.md` ✓. `ASSISTANT_FLOW_SPEC.md` sạch trước khi sửa (commit trực tiếp).

**Lựa chọn tự quyết:** tiêu đề §19 ghi "bước 1–10" (bảng đã có 10 hàng); câu mô tả `FOLDER_IMPORT_ENABLED` nói "quảng bá năng lực" chứ không "khoá lệnh" (grep: hằng chỉ đọc ở `server.py`:481); bảng năng lực nêu đúng ba tổ hợp của LD-FR66 (`folderImportV1=true` nuốt `largeDataV1` vì `onBrowse` xét `folderImportV1` trước — `taskpane.js`:298).

### T315 — lượt kiểm cuối (sau 5/6 file tài liệu)

`py -B tools/flow_check.py --through 10`, chạy một mình sau khi năm file tài liệu của T314 đã commit (`CURRENT_STATUS.md` chờ T316 để mang số thật):
**`through=10 pass=1411 fail=0 not_run=3 elapsed=678.003s`**, mã thoát 2 (`wip-015C/pass-t315-through10.txt`). `not_run=3` = chỉ `K4.excel.*`. Mốc đầu chặng (trước khi sửa tài liệu): `pass=1411 fail=0 not_run=3 elapsed=691.598s` (`wip-015C/baseline-through10.txt`) — khớp, không hồi quy.

### T316 — lượt cỡ lớn (`F012-L`, chạy một mình)

`py -B tools/flow_check.py --through 4 --scale large` sau lượt T315:
**`through=4 pass=667 fail=0 not_run=3 elapsed=3088.366s`**, mã thoát 2 (`wip-015C/pass-t316-large.txt`). `not_run=3` = `K4.excel.*`.

| Đo | Lượt này | Mốc 015A | Tỉ lệ |
| --- | --- | --- | --- |
| `passA.elapsedSeconds` | 485.605135 s | 490,9 s | ~0,99× — trong mốc |
| `passA.peakMemoryBytes` | 3 291 066 368 | 3 285 032 960 | +0,18 % — trong mốc (bộ nhớ tiến trình bộ kiểm, không phải sản phẩm) |
| `prepare.elapsedSeconds` | 163.552 s | ~175,9 s | ~0,93× |

Điều kiện dừng 4 (chậm/tốn hơn mốc >10 %): **không chạm**. `--through 10 --scale large` không thuộc chặng: **Not run**.


### T317 — danh sách kiểm tay Excel thật: `Blocked`

Môi trường tự động không chạm Excel thật; **không mục nào được đánh dấu đạt**. Chủ dự án chạy tay trên Excel Desktop với add-in sideload (`tools/excel_addin/manifest.xml`). Mỗi mục ghi "bấm gì → phải thấy gì":

1. Mở tab Assistant, ở bước Nguồn → thấy đúng hai nút: **"Chọn thư mục"** và **"Dùng dữ liệu trong workbook"**; không nút thứ ba.
2. Bấm "Chọn thư mục" → hộp chọn thư mục mở ngay (không qua một nút thứ hai); chọn một thư mục có file .csv/.xlsx → bước 1 hiện danh sách file của thư mục đó; huỷ hộp chọn → ở lại bước Nguồn, không đổi gì.
3. Bộ có file XLSX nhiều sheet (ví dụ `kho.xlsx` ba sheet + một sheet trống) → bước 2 không hỏi chọn sheet; từng sheet có dữ liệu một dòng kèm ô tick, mặc định tick hết; đọc xong mỗi sheet là một bảng; bỏ tick một sheet → bảng đó không được đọc.
4. Bộ chỉ một file CSV vài MB → bước 4 ghi một sheet mẫu **có dòng**; nhãn sheet nói đúng cách lấy (theo khoá riêng / đều theo thứ tự dòng) kèm "mẫu riêng của bảng này, không nối được với bảng khác".
5. Bộ `F012-S` (có khoá chung) → đi hết bước 1–8, kết quả như trước đợt này (nhãn "lấy theo <khoá chung>").
6. Bấm "Đóng và về bước Nguồn" → về hai nút; "Dùng dữ liệu trong workbook" chạy như trước.
7. Đi qua mọi màn của quy trình → không chỗ nào còn chữ "lớn".
8. Khi bảng quy trình mở → thẻ "Bạn muốn lấy dữ liệu từ đâu?" (`flow-source-section`) và thanh ba bước (`nav.assistant-journey`) **không còn trên màn hình**; bấm "Đóng và về bước Nguồn" thì hiện lại (B15-4).
9. Hai file cùng tên ở hai thư mục con, mỗi file nhiều sheet → bảng bước 2 hiện tên kèm thư mục con; bỏ tick một sheet của file thứ hai không làm đổi file thứ nhất.
10. Bỏ hết tick của một file nhiều sheet → có câu "Chọn ít nhất một sheet, hoặc bỏ file này ở bước 1." và nút "Bắt đầu đọc" khoá.
11. File XLSX có một sheet ghi chú (dòng 1 trống) → lượt đọc dừng với câu "Sheet <tên> của file <tên> không đọc được như một bảng. Bỏ tick sheet đó rồi đọc lại."; bỏ tick sheet đó thì đọc được.
12. Bộ có khoá chung (`F012-S`) → nhãn sheet mẫu như trước đợt này ("lấy theo <khoá>, <bậc>").
13. Sau khi ghi mẫu, mở "Dùng dữ liệu trong workbook" → sheet mẫu (dấu `LocalDataCopilotSample`) bị từ chối làm nguồn tính (`AF_SAMPLE_SOURCE`); sheet "vào đủ" không mang dấu, vẫn dùng được.

## Lựa chọn hợp đồng không nói rõ

- `K2.sheet.scan.bytes_progress` so `bytesRead <= bytesTotal` chỉ trên các body trạng thái có `bytesTotal`: hợp đồng nói "ở mọi lần hỏi trạng thái" nhưng không bắt body đầu của job (chưa có số đo) phải mang trường đếm.
- `K1.cap.largePowerBiV1` kỳ vọng `through >= 9`: hợp đồng chỉ yêu cầu năng lực khớp cấu hình server; server chính của bộ kiểm chỉ gán `large_pbi_mcp_command` + mapping `fake` khi `through >= 9`, nên khẳng định tham số hoá theo `through` cho khớp kỳ vọng `K10.cap.*` đang có.
- `check_multi_sheet_flow` chạy trên session chính, đặt sau write F012-S cuối (`K8.cancel.*`) và trước phần F013-X: `SessionManager.bootstrap` trả về session hiện hành nên không tách được client/session phụ; đích `pick-destination` riêng của flow bị `_dest_expect` của F013 ghi đè lại sau đó.
- `check_sample_modes_write` đặt sau khối `K4.reprepare` và trước `session/close` của `check_sample_write`: `JobRegistry.start` xoá mọi job cùng `kind` khi một job mới khởi động, nên hai lượt scan của nó phải đứng sau lần `sample/prepare` cuối còn cần job F012-S; `session/close` dọn luôn job của nó.
- Trường vắng mặt trong kết quả được khẳng định báo `__ABSENT__` (không phải `None`): phân biệt `by: null`/`column: null` đúng hợp đồng (mục `full`) với không phát trường.
- Fixture `K8.sheet` (`kho.xlsx`) dựng trong `<root>/k8sheet-src/` thay vì `sources/` của F012-S để không viết vào thư mục nguồn; flow đi bước 1–8 không áp quy tắc nào (hợp đồng không yêu cầu quy tắc).
- `S.filePaths` map `name -> relativePath` dung tu `S.checked` o buoc 1: `files[]` cua `select` khong tra `relativePath` nhung `items[].sheets` can no de giu nhan dien file; gia dinh `name` duy nhat trong bo (server dat `name` theo `relativePath` khi trung ten). Hop dong khong chi ro.
- `S.sheetMeta` nho `{kind, bytes, sheets}` cho file nhieu sheet: khi bo het tick cua mot file, `select` lan truoc da bo file khoi `files[]` nen can meta rieng de van ve dong sheet cho tick lai (hop dong yeu cau dung "moi sheet cua file" hien sau khi bo tick).
- `open(options)`: `open({rootName})` la duong mo moi cua B2; `open()` khong tham so giu nguyen hanh vi cu (chi `render()`) de mount-time va cac diem goi cu khong doi.
- `INVALID_REQUEST` duoc map o `act()` chung cho moi lenh (khong chi `select`/`reading`): cung mot cau hop dong; an toan hon la dat o hai diem goi.
- Sim `sim_single_entry.js`: checkbox/radio dispatch `change` (khong `click`) vi san pham lang `change`; truong loi `fileName` (khong `file`); moi chuoi duoc ve bang `textContent` nen sim kiem bang `allText` + khong co phan tu `img`.
- `fileRels()` ghep `files[]` voi `items` da gui bang thu tu: dem muc khong co `sheets` bang `entry.sheets.length` (xlsx nhieu sheet) hoac 1; `S.lastItems` luu dung danh sach items lan gui cuoi de tinh dung nhom khi `select` lap lai. Verdict K3 chi ro cach ghep theo thu tu.
- `error.command` duoc gan trong `call()` ngay truoc `throw` (chi khi chua co): cach nhe nhat de `act()` biet lenh nao loi ma khong doi chu ky `call`/`apiPost`.
- `disp(rel)`: hien `relativePath` thay basename khi co trung ten trong `S.itemPaths` - verdict K3 yeu cau them thu muc con vao ten hien thi khi trung.

## `git show --stat` sau từng commit

Sau **mỗi** commit đều chạy `git show --stat` + `git diff --cached --name-status | wc -l`: số staged luôn **398** (toàn `D` của chủ dự án), số file trong commit đúng số định commit.

| Commit | Tiêu đề | `git show --stat` |
| --- | --- | --- |
| `e16366b` | T301: create the 015 acceptance evidence table | 1 file: `acceptance.md` +76 |
| `439e607` | T302: check multi-sheet workbooks through steps 1-8 | 2 file: `flow_check.py` +356, `acceptance.md` +43/−1 |
| `977b716` | T303: correct the multi-sheet check order and bytes_progress | 1 file: `flow_check.py` +16/−10 |
| `c16002e` | T303: read every populated sheet of a workbook as its own table | 5 file: `large.py`, `cards.py`, `clean.py`, `scan.py`, `acceptance.md` (+342/−249) |
| `9beaa60` | T304: correct sample-plan assertions for the by and column fields | 2 file: `acceptance.md`, `flow_check.py` (+28/−4) |
| `c034c63` | T305: check own-key and row-number sampling | 2 file: `acceptance.md`, `flow_check.py` (+302/−1) |
| `e9827a4` | T306: correct the K4.sample check position | 2 file: `acceptance.md`, `flow_check.py` (+13/−4) |
| `6e21ec1` | T306: never write an empty sample when no shared key exists | 3 file: `sample.py`, `scan.py`, `acceptance.md` (+101/−23) |
| `d25a2c4` | T307: check the folderImportV1 capability | 2 file: `acceptance.md`, `flow_check.py` (+16/−3) |
| `5a81dd6` | T307: publish folderImportV1 as off | 2 file (index tạm): `large.py` +3, `server.py` +5/−1 |
| (commit T308) | T308: record the passing run with multi-sheet and non-empty samples | 1 file: `acceptance.md` (mục này) |
| `c841237` | T312: record the failing single-entry simulation before the UI change | 1 file: `acceptance.md` +12/-1 |
| `3eca69a` | T309: route Chọn thư mục to the clean flow and drop the large-file entry | 5 file: `assistant_entry.js` +10/-3, `large_flow.js` +31/-6, `taskpane.html` +1/-2, `taskpane.js` +25/-10, `taskpane_core.js` +1/0 |
| `b878425` | T310: list workbook sheets with ticks and lock the reading answers | 1 file: `large_flow.js` +139/-20 |
| `ef969cb` | T311: rename the flow on screen and show the server sample labels | 1 file: `large_flow.js` +6/-3 |
| `227c22b` | T306: count the forced first row in the sample budget | 1 file: `sample.py` +9/-2 |
| `c6c11f9` | T310: key workbook sheets and ticks by relative path | 1 file: `large_flow.js` +71/-50 |
| `2d2f6a4` | T310: scope the selection-mismatch text to select and reading | 1 file: `large_flow.js` +4/-1 |
| `77b120a` | T309: only enable the folder button when a folder route exists | 1 file: `taskpane.js` +1/-1 |
| `33d7b21` | T312: record static checks and the simulated single-entry journey | 1 file: `acceptance.md` +237/-177 (dinh EOL hon hop, chi dong tien do/evidence doi) |
| (commit T313) | T313: record the 015B simulation evidence and the passing run | 1 file: `acceptance.md` (muc nay) |
| `d4ab0b3` | T314: normalise line endings of the 015 ledger | 1 file: `acceptance.md` +173/-173 (`git show -w` rỗng — chỉ đổi xuống dòng, LF 276/CRLF 172/CR 1 → LF) |
| `e02c62a` | T314: document the single folder entry — ASSISTANT_FLOW_SPEC.md | 1 file: `ASSISTANT_FLOW_SPEC.md` +13/−5 |
| `764666e` | T314: document the single folder entry — AGENTS.md | 1 file: `AGENTS.md` +2/−1 (index tạm) |
| `79f9ad4` | T314: document the single folder entry — ARCHITECTURE.md | 1 file: `ARCHITECTURE.md` +5/−5 (index tạm) |
| `06909c6` | T314: document the single folder entry — README.md | 1 file: `README.md` +1/−1 (index tạm) |
| `9b801c6` | T314: document the single folder entry — excel_addin README.md | 1 file: `tools/excel_addin/README.md` +2 (index tạm) |
| (commit T314-sổ) | T314: record the documentation cross-check in the 015 ledger | 1 file: `acceptance.md` (mục này + 6 dòng bảng task viết lại có dấu — B15-2) |
| (commit T315) | T315: record the final through-10 run | 1 file: `acceptance.md` |
| `ae83d03` | T314: document the single folder entry — CURRENT_STATUS.md | 1 file: `CURRENT_STATUS.md` +11 (index tạm; số thật T315/T316) |
| `624c6e4` | T315: record the final through-10 run | 1 file: `acceptance.md` +7/−1 |
| `3c45072` | T316: record the final small and large runs | 1 file: `acceptance.md` +39/−4 (mục T316 + danh sách T317 + tiến độ + phạm vi) |
| (commit T317) | T317: record the manual Excel checklist as Blocked | 1 file: `acceptance.md` (dòng thống kê này) |

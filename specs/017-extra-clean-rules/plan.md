# Kế hoạch 017 · Quy tắc làm sạch bổ sung

[spec](spec.md) · [hợp đồng](contracts/workflow-io.md) · tasks: chưa sinh

**Trạng thái** 2026-12-20: chủ dự án đã duyệt 015 và rà lại LD-D61 – D66 (spec mục 3, mục 9); kế hoạch đã sửa theo. Chưa sinh tasks, chưa có code. Còn hai điều kiện đầu vào chưa đạt (mục 2).

## 1. Tóm tắt

Mở rộng danh mục quy tắc đóng của 013 từ 3 lên 6 loại (chuẩn hoá khoá, chuẩn hoá số có bỏ ký hiệu tiền tệ/đơn vị, làm sạch chữ), thêm cài đặt kiểu viết số của bộ file, cho phép áp một quy tắc cho nhiều bảng có cột trùng tên (mỗi bảng có ví dụ, sửa riêng hoặc giữ nguyên), tuỳ chọn ghi file dòng chưa xử lý, và ghi mỗi bảng tra gộp nhóm thành một file CSV trong thư mục đích. Trước khi gửi AI, máy gộp tại chỗ các biến thể cách viết và chỉ gửi một giá trị đại diện cho mỗi nhóm (LD-D90). Thêm một bước 4b (chuẩn hoá khoá) trước lượt B. Lượt C luôn cắt khoảng trắng đầu/cuối của mọi ô (LD-D89). Không thêm đường AI; dạng gói gửi AI không đổi (đường gộp nhóm của 013 có thể gửi một gói gộp giá trị của cột trùng tên ở các bảng người dùng chọn, LD-FR122); không thêm quyền ghi ngoài thư mục đích.

## 2. Điều kiện đầu vào

- 015 đã `ACCEPT` (VERDICT-015C-r1, HEAD `c1a15e8`) và chủ dự án đã duyệt ngày 2026-12-20. **Đạt.**
- `py -B tools/flow_check.py --through 10` không FAIL trên HEAD lúc bắt đầu. **Chưa đạt:** cây làm việc có sửa đổi chưa commit từ tối 2026-12-18 ở `coordinator/endpoints/large.py`, `sources/stream/scan.py`, `sources/stream/model.py`, `tools/flow_check.py`, `excel_addin/large_flow.js` và sổ 015; chúng chưa qua lượt kiểm nào. Phải commit (hoặc bỏ) và chạy lại `--through 10` trước 017A.
- Chủ dự án xác nhận điểm còn lại ở spec mục 9 (mặc định của "Thêm cột đơn vị", LD-FR123). **Chưa đạt**; chỉ chặn 017D. Phạm vi LD-D89, ranh giới LD-FR120, thứ tự LD-D66 và cách gộp nhóm AI chung cho cột trùng tên (LD-FR122) đã chốt ngày 2026-12-20.
- Không chạy song song với 016 hay 014F: cùng sửa `tools/flow_check.py` và `large_flow.js`.

## 3. Bối cảnh kỹ thuật (đọc code ngày 2026-12-17, HEAD `077b25e`)

| Chỗ | Hiện trạng liên quan |
| --- | --- |
| `sources/stream/rules.py` | `RULE_KINDS = ("date_normalise", "replace_values", "lookup_column")`; `validate_params`, `needs_of`, `propose_*`, `apply_*`, `preview`, `rules_hash`. Nơi thêm 3 loại mới. |
| `sources/stream/profile.py` | `TableAccumulator.add_row` **đã cắt khoảng trắng đầu/cuối** (`cell.strip()`) trước khi đo; `normalise_key` = gộp khoảng trắng + `casefold`, dùng cho dòng lặp và biến thể cách viết. `DQ_NUMBER_AS_TEXT` đã kèm `number_evidence` với `style` `A` / `B` / `conflict` / `unknown`. |
| `sources/stream/model.py` | `_count_matches` so giá trị **đã cắt khoảng trắng nhưng phân biệt hoa/thường**. Quan hệ chỉ cho khoá một cột, cột trùng tên. |
| `sources/stream/notices.py` | Khối `notices` (số âm, số 0, mã không khớp, biến thể cách viết). Nơi thêm số đo "sẽ khớp" và số đo làm sạch chữ. |
| `sources/stream/cards.py` | `pass_b` đọc file có khoá ngoại, đếm ô khoá trống. Chưa có bước áp quy tắc trước khi đếm. |
| `sources/stream/clean.py` | `pass_c`: dòng lặp → thẻ → quy tắc theo `order` → `N/A`; ghi qua thư mục con tạm rồi `os.replace`; `doi_chieu.json.files` là map tên → hash. Ô chưa xử lý chỉ được đếm và lấy dạng. |
| `sources/stream/library.py` | Ghi mọi quy tắc đã duyệt; chỉ đề xuất lại `replace_values`. |
| `coordinator/endpoints/large_clean.py` | Route bước 5–8 (`cards/*`, `rules/*`, `grouping/*`, `problems`, `clean/*`). |
| `powerbi/live/clean_input.py` | `load_folder` kiểm file dấu, ba JSON, mọi file trong `mo_hinh.json.tables` và **mọi mục trong `doi_chieu.json.files`** theo hash; không quét file lạ trong thư mục. |
| `tools/flow_check.py` | K1–K10; fixture `F012-S`, `F013-X`, `F012-L`. |

**Phát hiện khi đọc code, đã có quyết định (LD-D89, 2026-12-20):** lượt A đo khớp khoá trên giá trị **đã cắt khoảng trắng**, nhưng lượt C ghi giá trị **gốc** vào file sạch. Nghĩa là hôm nay `KH001 ` được tính là "khớp" ở bước 3 còn file sạch vẫn chứa `KH001 `. Chủ dự án quyết: file sạch phải sạch, nên lượt C cắt đầu/cuối mọi ô bằng đúng phép của lượt A. Số đo "sẽ khớp" (LD-FR73) vì vậy tính trên giá trị đã cắt, cùng phép với `matchRate` hiện có.

## 4. Nghiên cứu (giai đoạn 0)

| Mã | Câu hỏi | Cách trả lời | Quyết định tạm |
| --- | --- | --- | --- |
| R1 | Lượt A hiện cắt khoảng trắng trước khi đo khớp; file sạch giữ giá trị gốc. Power BI có coi `KH001 ` và `KH001` là một khi nối quan hệ không? | Đọc tài liệu Microsoft về cách so chuỗi của engine; kiểm trên MCP giả không đủ, ghi `Blocked` phần Desktop cho 014F | **Không còn chặn** (LD-D89): file sạch luôn được cắt đầu/cuối nên câu hỏi về dấu cách cuối không ảnh hưởng kết quả. Còn lại một câu phải trả lời bằng tài liệu Microsoft: mô hình Power BI so khoá **có phân biệt hoa/thường không**. Nếu không phân biệt, `KH001` và `kh001` ở phía "một" sẽ bị coi là trùng khoá khi dựng quan hệ; khi đó 017A ghi lại và đề nghị chủ dự án quyết có cảnh báo ở bước 4b hay không. Phần Desktop thật vẫn `Blocked`. |
| R6 | Phép cắt đầu/cuối của lượt A cắt những ký tự nào (dấu cách, tab, khoảng trắng không ngắt dòng, xuống dòng), và `F012-S` / `F013-X` / `F012-L` có ô nào bị cắt không | Đọc `profile.py`, `cards.py`, `clean.py`; chạy đếm trên ba fixture | Lượt C dùng **một hàm chung** với lượt A. Fixture cũ có ô bị cắt thì khẳng định "giống hệt từng byte" của K8 đổi thành "chỉ khác ở các ô đó", ghi danh sách vào sổ. |
| R7 | Dấu ngăn cột của từng file CSV có sẵn trong kết quả lượt A không (để điền sẵn kiểu viết số, LD-FR119) | Đọc `reader.py`, `scan.py` | Có thì dùng; không thì thêm một trường nội bộ, không đưa vào `scan/result` cũ. |
| R8 | Lệnh mở gộp nhóm của 013 lấy `counts` của một cột từ đâu, và cộng `counts` của nhiều bảng ở đâu mà không đổi `build_package` / `check_response` (LD-FR122) | Đọc `grouping.py`, `large_clean.py`, K6 hiện có | Cộng `counts` trong `large_clean.py` trước khi gọi `build_package`; `grouping.py` không đổi; vắng `tables` thì gói giống hệt từng byte (khẳng định trong K6.group). |
| R9 | Cột đang dùng để kiểm gộp nhóm ở K6 (`F013-X`, gói 30 giá trị) có biến thể cách viết theo `spelling_key` không | Chạy `spelling_key` trên các giá trị của cột đó trong fixture | Không có biến thể: K6 cũ giữ nguyên từng byte. Có: số giá trị của gói giảm; 017A ghi số trước/sau và sửa khẳng định K6 thành commit riêng **trước** khi đổi code (LD-FR124). |
| R2 | Đo "sẽ khớp" mà không giữ thêm tập giá trị lớn | Dựng tập giá trị đích đã chuẩn hoá trong cùng kho SQLite tạm mà `value_index` đang dùng, chỉ cho cột là đích của quan hệ | Một bảng phụ mỗi phép chuẩn hoá (mặc định; mặc định + bỏ số 0). Đo lại bộ nhớ lượt A trên `F012-L`. |
| R3 | Làm sao lượt C tạo dòng lặp mới trên khoá đã chuẩn hoá (LD-D67) mà không thêm một lượt đọc | Lượt B đã đọc lại file phía "một"; tính dòng lặp trên khoá đã chuẩn hoá trong lượt B | Mục quyết định dòng lặp mới do **bước 4b** tính bằng một lượt đọc nhẹ chỉ cột khoá của bảng phía "một" (giống `check_lookup_unique`), trước lượt B. |
| R4 | Phân tích số với dấu phân cách đã chọn: tái dùng mã của feature 009A/010 hay viết mới | Đọc `powerquery` / `excel` để tìm hàm chuyển số đã có kiểm chứng | Tái dùng nếu có hàm thuần không phụ thuộc Excel; không thì viết trong `rules.py` theo cùng quy tắc. |
| R5 | So tên cột "trùng tên" | `library._rule_column` đã chuẩn hoá tên cột | Dùng đúng hàm đó. |

## 5. Cấu trúc thay đổi

```text
pbip_assistant/
  sources/stream/
    rules.py          + key_normalise, number_normalise, text_clean: validate/needs/propose/apply/preview; groupId; rules_hash gồm loại mới
    notices.py        + keyMatchIfNormalised, textClean, autoTrim (số đo lượt A)
    profile.py        + bộ đếm làm sạch chữ theo loại, bộ đếm ô cắt đầu/cuối (không đổi số đo cũ); hàm cắt dùng chung với lượt C
    model.py          + đếm "sẽ khớp" theo R1/R2 (không đổi matchRate cũ)
    keys.py (mới)     bước 4b: xem trước quy tắc khoá, đọc nhẹ cột khoá phía "một", dòng lặp trên khoá đã chuẩn hoá
    cards.py          + áp quy tắc khoá trước khi đếm; tỷ lệ khớp đo lại
    clean.py          + cắt đầu/cuối mọi ô (LD-D89) và doi_chieu.json.autoTrim; thứ tự LD-D66; áp loại mới; strippedUnits; ghi chua_xu_ly_<bảng>.csv và bang_tra_<cột>.csv; doi_chieu.json.unhandledFiles, lookupFiles
    library.py        + ghi loại mới (không đề xuất lại)
  coordinator/endpoints/
    large_clean.py    + keys/* (bước 4b); number-style/*; rules/propose nhận 3 loại mới; rules/group-* (choice proposal/custom/keep); grouping/* nhận tables (gộp chung cột trùng tên), gộp biến thể tại chỗ trước khi dựng gói, source từng dòng; clean/start nhận writeUnhandled
  powerbi/live/
    clean_input.py    + bỏ qua unhandledFiles và lookupFiles khi kiểm thư mục (vẫn kiểm hash)
  excel_addin/
    large_flow.js     + màn bước 4b; cài đặt kiểu viết số; tham số 3 loại mới; màn áp nhiều bảng (3 ví dụ, Khác, giữ nguyên, gộp nhóm AI chung cho cột trùng tên); số ô đã cắt; tuỳ chọn file dòng chưa xử lý
tools/flow_check.py   + K4b.*, K5.key.*, K6.num.*, K6.text.*, K6.group.*, K8.trim.*, K8.unhandled.*, K8.lookup.*, K9.unhandled.*, K9.lookup.*
docs/current/, AGENTS.md   cập nhật danh mục 6 loại, phép cắt đầu/cuối tự động và ranh giới ghi file dòng chưa xử lý
specs/017-extra-clean-rules/acceptance.md   sổ bằng chứng
```

Không sửa: `scan.py` (trừ khi R2 hoặc R7 cần móc vào lượt A), `sample.py`, `build_package` và `check_response` của `grouping.py` (cộng số dòng giữa các bảng và gộp biến thể tại chỗ là các hàm mới chạy trước chúng), `large_pbi.py`, `measures.py`, `mquery.py`, gói gửi AI, manifest.

## 6. Giai đoạn và phụ thuộc

| Chặng | Nội dung | Phụ thuộc | Cần Excel thật? |
| --- | --- | --- | --- |
| `017A` | Nghiên cứu R1–R8; sổ bằng chứng; fixture `F017-K` (khoá dư khoảng trắng, hoa/thường, số 0 đầu, `KH001`/`kh001` hai khách), `F017-N` (số `1.234,5`, `1,234.5`, xung đột, `1.000 đ`, `$2.500,5`, `5 kg`, `USD 20`, `10 m2`, `12%`, `KH001`, `USD20`; một file CSV ngăn cột bằng `;`), `F017-T` (khoảng trắng đặc biệt, ký tự điều khiển, `Vung` ở 3 bảng, một bảng kiểu số) | 015 `ACCEPT`, `--through 10` sạch trên HEAD | Không |
| `017B` | Số đo lượt A (LD-FR73 – 75, LD-FR118) và K2 không đổi; lượt C cắt đầu/cuối mọi ô (LD-D89, LD-AC71) | 017A | Không |
| `017C` | Bước 4b: quy tắc khoá, dòng lặp mới, chặn lượt B, lỗi thời (LD-FR76 – 81) | 017B | Không |
| `017D` | Cài đặt kiểu viết số, chuẩn hoá số có bỏ ký hiệu, làm sạch chữ, áp nhiều bảng, gộp nhóm AI chung cho cột trùng tên, gộp tại chỗ trước khi gửi (LD-FR82 – 89, LD-FR119 – 124) | 017B | Không |
| `017E` | Lượt C: thứ tự LD-D66, file dòng chưa xử lý, file bảng tra, bước 9 bỏ qua (LD-FR90 – 92, LD-FR125) | 017C, 017D | Không |
| `017F` | Task pane; tài liệu; lượt kiểm cuối `--through 10` và `--scale large`; danh sách kiểm tay | 017E | Có (kiểm tay) |

017C và 017D chạy được song song nếu không cùng sửa `rules.py` một lúc; mặc định làm nối tiếp.

## 7. Thiết kế từng phần

**Quy tắc khoá gắn với tên cột.** Một quy tắc `key_normalise` có `table: null`, `params.column` là tên cột khoá, `params.ops` là danh sách phép đã chọn theo thứ tự cố định (gộp → hoa/thường → bỏ số 0), áp trên giá trị đã cắt đầu/cuối. Bảng áp dụng = mọi bảng có cột đó tham gia một quan hệ đã đo. Thứ tự cố định để kết quả không phụ thuộc thứ tự người dùng bấm.

**Bước 4b.** `keys/propose` sinh đề xuất từ `notices.keyMatchIfNormalised`. `keys/preview` đọc nhẹ cột khoá của bảng phía "một" (R3) để đếm giá trị lặp sau chuẩn hoá. `keys/approve` ghi quy tắc và, nếu có lặp, thêm mục vào `duplicateKeys` của phiên với `origin: "keyRule"` để màn bước 3 và `duplicate-decision` dùng lại nguyên cơ chế cũ. `cards/start` thêm điều kiện: không còn quy tắc khoá `proposed` (`LD_KEY_RULES_PENDING`).

**Cắt đầu/cuối (LD-D89).** Một hàm cắt duy nhất, dùng ở lượt A (đang có), lượt B (đang có) và lượt C (mới: áp cho mọi ô ngay sau khi đọc dòng, trước dòng lặp). Lượt C đếm số ô khác đi sau khi cắt cho từng bảng và ghi vào `doi_chieu.json.autoTrim`; lượt A đếm cùng con số để bước 3 báo trước. Hai con số phải bằng nhau (K8.trim).

**Kiểu viết số của bộ file.** Lưu theo `scanId` trong phiên, cạnh bộ quy tắc. Quy tắc `number_normalise` luôn mang `thousands`/`decimal` đã giải ra và `separatorSource`; lượt C chỉ đọc tham số trong quy tắc, không đọc cài đặt. `number-style/set` tính lại các quy tắc `"set"` và đưa chúng về `proposed`.

**Bỏ ký hiệu tiền tệ/đơn vị.** Một hàm thuần trong `rules.py` tách ô thành (ký hiệu, phần số) theo đúng bảng của hợp đồng, rồi mới gọi hàm đọc số (R4). Không có danh sách đơn vị: ranh giới là hình dạng của ô (LD-FR120). Bộ đếm `strippedUnits` giới hạn 50 ký hiệu khác nhau mỗi quy tắc; vượt thì gộp phần còn lại vào một dòng "khác". Tuỳ chọn `unitColumn` (LD-FR123) ghi ký hiệu đã tách vào cột `<cột>_don_vi`, theo cùng cách quy tắc bảng tra của 013 thêm cột vào file sạch.

**Áp nhiều bảng.** `rules/propose` và `rules/approve` trả thêm `sameName: [{table, applicable, reason, proposal, preview}]`, mỗi bảng có tối đa 3 ví dụ của chính nó. `rules/group-apply` nhận lựa chọn từng bảng (`proposal` / `custom` / `keep`) và tạo các quy tắc anh em với cùng `groupId`. Gộp nhóm AI cho cột trùng tên: lệnh mở gộp nhóm nhận `tables`, cộng số dòng của từng giá trị qua các bảng đã chọn, gửi một gói; bảng tra đã duyệt sinh mỗi bảng một quy tắc bảng tra cùng `groupId` (R8). `rules/edit` / `rules/remove` nhận `scope: "rule" | "group"`; thiếu `scope` khi quy tắc có `groupId` thì `LD_GROUP_SCOPE_REQUIRED`.

**File dòng chưa xử lý.** Trong `pass_c`, khi `writeUnhandled` bật, mỗi `RuleStats.add_unhandled` ghi thêm một dòng vào file tạm của bảng; file chỉ được đưa ra khi có ít nhất một dòng. `doi_chieu.json` thêm `unhandledFiles: {tên: {sha256, rows}}`, tách khỏi `files`; `clean_input.load_folder` kiểm hash của `unhandledFiles` nhưng không coi chúng là bảng.

**Gộp tại chỗ trước khi gửi AI (LD-FR124).** Một hàm thuần mới trong `grouping.py`: nhận `counts` gốc, trả `counts` đã gom theo `spelling_key` và bảng "biến thể → giá trị đại diện". `build_package` và `check_response` nhận `counts` đã gom, không đổi. Sau `check_response`, các dòng duyệt được mở lại cho mọi giá trị gốc với `source`. Bảng "biến thể → đại diện" chỉ nằm trong phiên.

**File bảng tra (LD-FR125).** Trong `pass_c` ở chế độ ghi, sau khi ghi các bảng: mỗi bảng tra đang dùng ghi một file qua cùng thư mục con tạm; `So_dong` lấy từ `counts` của lượt A đã lưu cùng bảng tra, không đếm lại. `doi_chieu.json.lookupFiles` tách khỏi `files`; `clean_input.load_folder` xử lý như `unhandledFiles`.

## 8. Rủi ro đã biết

| Rủi ro | Cách xử lý |
| --- | --- |
| Đổi thứ tự áp trong lượt C làm lệch kết quả K8 cũ | Chỉ chèn bước mới khi có quy tắc loại mới; bộ quy tắc chỉ có loại cũ trên dữ liệu không có ô dư khoảng trắng đầu/cuối phải cho file sạch giống hệt từng byte trước đợt này (khẳng định mới trong K8) |
| LD-D89 đổi file sạch của người đã chạy 013 trên dữ liệu có ô dư khoảng trắng | Đây là thay đổi có chủ ý; `doi_chieu.json.autoTrim` và màn kết quả nêu số ô đã cắt; tài liệu 017F ghi rõ |
| Bỏ ký hiệu biến mã thành số (`KH001` → `1`) hoặc cộng lẫn đơn vị | Chữ dính liền trước số không coi là đơn vị (LD-FR120); xem trước liệt kê từng ký hiệu và cảnh báo `mixedUnits`; quy tắc vẫn phải được duyệt |
| Bảng tra chung gộp sai khi cùng chữ nhưng khác nghĩa giữa các bảng | Người dùng bỏ chọn bảng đó trước khi gửi, hoặc tách quy tắc của bảng đó khỏi nhóm sau khi duyệt; màn hỏi nêu rõ bảng tra sẽ dùng chung |
| Nội dung gói gộp nhóm đổi so với cam kết của 013 ("một cột") | Dạng gói, giới hạn 200 và một lần bấm có công bố giữ nguyên; 017F sửa câu cam kết trong `AGENTS.md` và tài liệu thành "giá trị của một tên cột, gộp từ các bảng người dùng đã chọn"; K6.group so gói từng byte khi không chọn bảng khác |
| Gộp tại chỗ làm đổi gói của các lần gộp nhóm một bảng đã kiểm ở 013 | R9 đo trên fixture cũ; khẳng định K6 cũ được sửa thành commit riêng trước khi đổi code; gói chỉ có thể **ít** giá trị hơn, không bao giờ nhiều hơn |
| Gộp tại chỗ gom nhầm hai giá trị khác nghĩa chỉ khác dấu (ví dụ `Hòa` và `Hoa`) | Bảng duyệt hiện mọi giá trị gốc kèm nguồn "máy gộp tại chỗ"; người dùng tách được từng dòng trước khi duyệt |
| Số đo mới làm tăng bộ nhớ, thời gian lượt A | Đo trên `F012-L`; vượt mốc 015 quá 10% thì dừng và báo chủ dự án |
| Quy tắc khoá làm hai khách khác nhau thành một | LD-D67: luôn hiện số giá trị lặp và đưa vào quyết định dòng lặp; không tự gộp |
| R1 không chốt được nếu chưa có Desktop thật | Ghi `Blocked` phần Desktop; quyết định tạm ở mục 4 không phụ thuộc kết quả |
| Giao diện chỉ được mô phỏng | Ghi rõ là mô phỏng; 017F có danh sách kiểm tay |

## 9. Kiểm hiến chương

| Nguyên tắc | Đánh giá |
| --- | --- |
| I. Chủ sở hữu hợp đồng, ranh giới module | Mọi thay đổi trong `sources/stream`, `coordinator/endpoints`, `powerbi/live`, `excel_addin`; mã LD-* thuộc spec 017 |
| II. Bảo toàn nguồn, duyệt đúng bản | File nguồn chỉ đọc; mọi quy tắc cần duyệt; áp nhiều bảng vẫn duyệt sau xem trước. **Một ngoại lệ có chủ ý, chủ dự án quyết ngày 2026-12-20:** cắt khoảng trắng đầu/cuối trong file sạch không qua duyệt (LD-D89, LD-R22), luôn được đếm và báo |
| III. Thực thi và công bố có giới hạn | Không đường AI mới; gói gộp nhóm của 013 không đổi, mỗi lần gửi vẫn sau một lần bấm có công bố; danh mục quy tắc vẫn đóng; file dòng chưa xử lý chỉ trong thư mục đích |
| IV. Không nhận năng lực chưa hỗ trợ | R1 ghi `Blocked` phần Desktop; không đánh dấu bước 9 thật là đạt |
| V. Kiểm ở đúng tầng | K-mức mới trong `flow_check.py`; Excel thật là kiểm tay, ghi `Blocked`/`Not run` |

Không có vi phạm ngoài ngoại lệ đã nêu ở dòng II.

## 10. Chưa làm trong kế hoạch này

- `tasks.md`: sinh bằng `$speckit-tasks` khi chủ dự án duyệt bắt đầu 017.
- Mọi việc của 018 (chạy lại theo đợt) và partition theo đợt.

# Tasks: 017 · Quy tắc làm sạch bổ sung

**Vào**: [spec](spec.md), [plan](plan.md), [hợp đồng](contracts/workflow-io.md), [sổ nghiệm thu](acceptance.md). **Lệnh kiểm**: `py -B tools/flow_check.py --through 10` và `py -B tools/flow_check.py --through 4 --scale large` (chỉ S3 chạy).

**Tiến độ 21/12/2026** · Bản thử 017A–F đã tích hợp trên nền 019E theo chỉ định của chủ dự án. [Sổ kiểm tra](acceptance.md) phân biệt kết quả phát triển với nghiệm thu độc lập. Các ô công việc chưa có bằng chứng nghiệm thu vẫn để mở. Quy trình S1/S3 dưới đây mô tả đợt phân công trước khi chủ dự án chuyển phần phát triển sang Codex.

## Quy ước chung

- Đọc `AGENTS.md`, `docs/current/DEVELOPMENT_WORKFLOWS.md`, spec, plan và hợp đồng trước. Chỉ sửa file nêu trong task, cộng `acceptance.md`; không sửa spec, plan, hợp đồng, `.specify/feature.json` hoặc cấu hình chung.
- Trong một worktree chỉ một phiên sửa runtime mỗi lần. S1 chỉ sửa runtime khi `CONTROL.md` cấp đúng `RUN`, đúng chặng, đúng fingerprint và `RUNTIME_WRITER = S1`; S2 không đang sửa; nền đáp ứng plan 017 mục 2; đã có bằng chứng kiểm trước code của S3. `STATE = MEASURING` khóa mọi thay đổi code và công cụ đo.
- S3 sở hữu `tools/flow_check.py`, fixture sinh trong thư mục tạm, mọi phép kiểm trước/sau và bằng chứng đo. S1 không viết `tools/flow_check.py`, `tools/perf_019.py`, fixture chung, hồ sơ 019 hay cấu hình chung. S1 không chạy `flow_check`, benchmark, fixture lớn hay kiểm Excel.
- Giá trị mong đợi do `tools/flow_check.py` tự tính bằng code độc lập với sản phẩm (không import `pbip_assistant.sources.stream` hay `pbip_assistant.powerbi.live`). Không chép số từ code sản phẩm. Không sửa kỳ vọng K1–K10 để che lỗi; nếu sửa khẳng định cũ phải theo quy trình riêng của S3 và ghi lý do vào sổ trước.
- Viết khẳng định trước code: S3 bổ sung kiểm, chạy xác nhận `FAIL`, ghi bằng chứng; sau đó S1 mới sửa runtime. Mỗi task bàn giao QA ghi rõ ca kiểm và kỳ vọng độc lập.
- Chỉ dùng dữ liệu tổng hợp, thư viện chuẩn, workspace tạm. Không tạo `tests/`, không dùng workbook đang mở, không log giá trị ô thật, token hay đường dẫn cá nhân. Không gọi AI thật, mạng, MCP thật, Power BI Desktop hay Excel thật trong kiểm tự động.
- Không sửa hai bộ sinh `F012-S` / `F012-L` và không sửa fixture cũ `F013-X`; fixture mới `F017-K`, `F017-N`, `F017-T` do `tools/flow_check.py` tự dựng trong thư mục tạm. Không tự chạy `F012-L`; chỉ S3 chạy khi đo.
- Không `git add`, `git commit`, `git push`, `git stash`, `git checkout`, `git reset`, đổi nhánh hoặc dừng coordinator của người dùng. Working tree có sửa đổi chưa commit của chủ dự án ở `pbip_assistant/coordinator/endpoints/large.py`, `pbip_assistant/excel_addin/large_flow.js`, `pbip_assistant/sources/stream/model.py`, `pbip_assistant/sources/stream/scan.py`, `tools/flow_check.py` và hồ sơ 017/019 chưa track: bảo toàn phần đó, không đồng bộ về HEAD.
- Giao diện: dữ liệu vào DOM bằng `textContent`; không `innerHTML`; không ghi tên file, tên sheet, token hay giá trị ô ra console. Phản hồi HTTP không chứa đường dẫn tuyệt đối, giá trị ô của file dòng chưa xử lý hay file bảng tra.
- Chỉ thêm đường AI đã có của 013 (`grouping/*`) theo đúng LD-FR122; ba loại quy tắc mới, cài đặt kiểu viết số và đề xuất áp nhiều bảng tính tại máy. Không thêm phụ thuộc runtime.

## Điều kiện dừng (mọi chặng)

1. Một khẳng định đang `PASS` chuyển `FAIL` ngoài FAIL có chủ đích đã ghi trước.
2. Cần đổi hợp đồng, spec, một quyết định `LD-D*`, hoặc sửa file ngoài task; hoặc không tách sạch được thay đổi khỏi phần đang sửa của chủ dự án.
3. Một số đo tính trên toàn bộ file (`dataProfile`, `dataModel`, `duplicateKeys`, phát hiện, file sạch) đổi ngoài đúng bổ sung của hợp đồng 017.
4. Lượt A trên `F012-L` chậm hơn hoặc tốn bộ nhớ hơn mốc của 013 quá 10% (chỉ S3 đo; S1 dừng và báo chủ dự án).
5. Có dấu hiệu mở lại đường ghi vào workbook ngoài bước 4, nới ràng buộc `preparation`, hoặc ghi file ngoài thư mục đích đã chọn.
6. Hợp đồng và code hiện có không khớp nhau theo cách không sửa được trong file của task.
7. Thiếu `CONTROL.md`, sai `RUN`/fingerprint, `RUNTIME_WRITER` không phải S1, S2 đang sửa, `STATE = MEASURING`, hoặc chưa có bằng chứng kiểm trước code của S3.
8. Có lệnh gọi adapter AI ngoài đường gộp nhóm của 013; file nguồn đổi byte; giá trị ô lọt vào phản hồi HTTP, báo cáo hoặc gói AI ngoài dạng đã công bố.

Khi dừng: dừng thật, không sửa phần dở, ghi việc đang làm, lệnh, mã thoát và câu hỏi cụ thể vào `acceptance.md` và `.artifacts/parallel-017-019/S1-017.md`; công bố `BLOCKED` hoặc `FAIL`, không tự công nhận `PASS`.

---

## Giai đoạn A · Nghiên cứu và fixture (chặng `017A`)

**Điều kiện bắt đầu**: 015 đã `ACCEPT`; `CONTROL.md` có `RUN` và cho phép S1 hồ sơ 017; chưa cần quyền sửa runtime.

**Điều kiện dừng**: chưa có baseline `--through 10` trên cây hiện tại hoặc còn sửa đổi chưa commit của chủ dự án chưa được xử lý → chỉ `READY` hồ sơ, chưa mở 017B. Thiếu dữ kiện fixture cho R6/R9 → ghi `NOT RUN`, không tự đoán.

- [ ] T1701 [S1] Tạo `specs/017-extra-clean-rules/acceptance.md` làm sổ bằng chứng: phạm vi, bảng một dòng cho mỗi task T1701–T1746, mốc working tree/HEAD, ma trận LD-FR/LD-AC/LD-D, điều kiện bắt đầu/dừng từng chặng, danh sách chặn và câu hỏi mở; mọi mục runtime để `NOT RUN`.
  - **Phụ thuộc**: không. **File**: `specs/017-extra-clean-rules/acceptance.md`.
  - **Bằng chứng**: file này; ghi rõ T1701 xong phần khung, không có nghĩa 017A xong.

- [ ] T1702 [S3] Chạy baseline đọc-only `py -B tools/flow_check.py --through 10` trên đúng cây hiện tại (HEAD `c1a15e8` + diff chưa commit), ghi mã thoát, `pass/fail/not_run`, thời gian, `HEAD`, fingerprint và lệnh vào `.artifacts/parallel-017-019/S3-QA.md`. Không sửa runtime.
  - **Phụ thuộc**: không. **File**: `.artifacts/parallel-017-019/S3-QA.md` (S3 ghi; S1 không sửa hộ).
  - **Bàn giao QA**: kết quả baseline để S1 ghi `acceptance.md`; nêu rõ nếu có FAIL sẵn và nguồn gốc (diff 015 hay mã nền).

- [ ] T1703 [S1] Đối chiếu điều kiện đầu vào plan 017 mục 2 với bằng chứng T1702 và `CONTROL.md`: 015 `ACCEPT`; `--through 10` không `FAIL` trên HEAD đúng sau khi chủ dự án xử lý diff chưa commit; chưa cần/đã có quyết định LD-FR123. Ghi `READY`/`BLOCKED` từng điều kiện vào `acceptance.md`; không đánh dấu 017A xong nếu điều kiện nền chưa đạt.
  - **Phụ thuộc**: T1701, T1702. **File**: `specs/017-extra-clean-rules/acceptance.md`.
  - **Kỳ vọng độc lập**: đối chiếu nguyên văn plan mục 2 và `S3-QA.md`; không suy diễn từ trạng thái im lặng của phiên khác.

- [ ] T1704 [S1] Hoàn tất danh sách nghiên cứu R1–R9 theo plan mục 4, ghi vào `acceptance.md` và `.artifacts/parallel-017-019/S1-017.md`: câu hỏi, cách trả lời (chỉ đọc code / cần kiểm fixture / tài liệu chính thức Microsoft / cần MCP giả), trạng thái (`Đã trả lời`/`Một phần`/`Blocked`/`Chưa chạy`), quyết định tạm và chặng bị ảnh hưởng. R1 phần Desktop ghi `Blocked`; R6 và R9 chờ số đếm fixture của S3 (T1707); R2/R3/R4/R5/R7/R8 chỉ đọc code.
  - **Phụ thuộc**: T1701; T1707 cho R6/R9. **File**: `specs/017-extra-clean-rules/acceptance.md`, `.artifacts/parallel-017-019/S1-017.md`.
  - **Kỳ vọng độc lập**: mỗi mã R có đúng câu hỏi, nguồn và trạng thái như plan mục 4; không nâng trạng thái khi chưa có bằng chứng.

- [ ] T1705 [S3] Dựng fixture `F017-K` (biến thể cơ bản và biến thể có khoá phía "một" trùng sau chuẩn hoá) cùng oracle độc lập trong `tools/flow_check.py` (hoặc công cụ QA trong `tools/` nếu S3 chọn, không import mã sản phẩm). Phủ: khoá dư khoảng trắng đầu/cuối, khác hoa/thường, số 0 đầu (`00123`/`123`, `KH0012`), hai khách khác nhau `KH001`/`kh001`, ô chữ dư khoảng trắng để đo `autoTrim`, một ô không xử lý được để sinh file dòng chưa xử lý. Ghi rõ số dòng, giá trị mong đợi tự tính và SHA-256 nguồn.
  - **Phụ thuộc**: T1701. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: mọi số đếm (`unmatchedRows`, `matchIfDefault`, `matchIfLeadingZeros`, `autoTrim`, tỷ lệ khớp, số dòng lặp, số dòng file chưa xử lý) tính bằng code QA; không lấy từ `pbip_assistant.sources.stream`. Không sửa generator `F012-S`/`F012-L`.
  - **Bàn giao QA**: ca kiểm K4b/K5.key/K8.trim/K8.unhandled dùng fixture này; đặc tả chi tiết ở `.artifacts/parallel-017-019/S1-017.md` mục "Đặc tả ca F017-K".

- [ ] T1706 [S3] Dựng fixture `F017-N` (số: `1.234,5`, `1,234.5`, cột xung đột, `1.000 đ`, `$2.500,5`, `5 kg`, `USD 20`, `10 m2`, `12%`, `KH001`, `USD20`, một file CSV ngăn cột bằng `;`, biến thể mọi cột đã chứng minh cùng kiểu / hai cột khác kiểu / không cột nào chứng minh với CSV `;`, tên cột đơn vị trùng) và `F017-T` (khoảng trắng liên tiếp, NBSP/tab/khoảng trắng Unicode khác, ký tự điều khiển, ô thành rỗng sau làm sạch, `Vung` ở ba bảng trong đó một bảng kiểu số, bộ giá trị biến thể `Hà Nội`/`ha noi`/`Ha Noi`/`HN`, bộ 230 giá trị gốc/180 nhóm và 201 nhóm) cùng oracle độc lập trong `tools/flow_check.py`. Ghi SHA-256 và kỳ vọng tự tính.
  - **Phụ thuộc**: T1701. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: `byKind`, `strippedUnits`, `mixedUnits`, tổng kiểm soát, số dòng đổi, số nhóm biến thể và số dòng gộp tính bằng code QA theo đúng spec/hợp đồng; không chép từ mã sản phẩm.
  - **Bàn giao QA**: ca K6.num/K6.text/K6.group/K8.lookup/K9.lookup dùng các fixture này; đặc tả chi tiết ở `.artifacts/parallel-017-019/S1-017.md` mục "Đặc tả ca F017-N" và "F017-T".

- [ ] T1707 [S3] Đếm đọc-only cho R6 và R9: (a) trên `F012-S`, `F013-X`, `F012-L` có ô nào bị lượt A cắt khoảng trắng đầu/cuối không, liệt kê dạng ô/số lượng và bảng; (b) chạy phép tương đương `spelling_key` (code QA độc lập) trên cột dùng cho K6 hiện có để xem có biến thể cách viết không, ghi số giá trị trước/sau. Ghi vào `.artifacts/parallel-017-019/S3-QA.md` để S1 ghi sổ. Không chạy lại `F012-L` ngoài phạm vi đo đã được phép; nếu cần đo lớn, chỉ S3 chạy khi không có `MEASURING` khác.
  - **Phụ thuộc**: T1702. **File**: `.artifacts/parallel-017-019/S3-QA.md`.
  - **Kỳ vọng độc lập**: đếm bằng code QA, không import mã sản phẩm; kết quả quyết định khẳng định "giống hệt từng byte" của K8 và K6.group.

- [ ] T1708 [S1] Chốt chặng `017A`: ghi kết quả R1–R9, fixture, baseline, điều kiện plan mục 2 vào `acceptance.md`; cập nhật `.artifacts/parallel-017-019/S1-017.md`. Nếu đủ, báo `READY` phần hồ sơ 017A (không phải `PASS` triển khai) và nêu điều kiện mở 017B; nếu thiếu, báo `BLOCKED` kèm điều kiện cụ thể.
  - **Phụ thuộc**: T1701–T1707. **File**: `specs/017-extra-clean-rules/acceptance.md`, `.artifacts/parallel-017-019/S1-017.md`.

**Checkpoint 017A**: danh sách R1–R9 có trạng thái; ba fixture F017-K/N/T có đặc tả và oracle độc lập; baseline được ghi; điều kiện plan mục 2 được đối chiếu. Chưa có dòng code runtime nào được sửa.

---

## Giai đoạn B · Số đo lượt A và cắt khoảng trắng (chặng `017B`)

**Điều kiện bắt đầu**: 017A đạt và điều kiện nền plan mục 2 đạt (bao gồm `--through 10` không `FAIL` trên HEAD đúng sau khi chủ dự án xử lý diff chưa commit); `CONTROL.md` cấp `017B`, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `MEASURING`; S3 đã ghi bằng chứng `FAIL` cho T1709 và T1712.

**Điều kiện dừng**: bất kỳ số đo cũ nào của `scan/result` đổi trên `F012-S`; `K2.*` FAIL; `F012-L` chậm/tốn bộ nhớ quá 10% so với mốc 013; file sạch của bộ quy tắc 013 khác đi ngoài các ô dư khoảng trắng đầu/cuối (LD-D89/LD-AC71).

- [ ] T1709 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K4b.*` cho số đo lượt A: `notices.keyMatchIfNormalised` (`unmatchedRows`, `matchIfDefault`, `matchIfLeadingZeros`), `notices.textClean` (`cells`, `byKind`: `innerSpace`, `specialSpace`, `control`), `notices.autoTrim`; chỉ liệt kê quan hệ/cột có số > 0; một ô đếm một lần trong `cells`; số đo trên giá trị đã cắt đầu/cuối; mọi trường cũ của `scan/result` (gồm `matchRate`, `notices` cũ, `samplePlan`) giống hệt khi chạy `F012-S`. Chạy xác nhận `FAIL` và ghi vào sổ.
  - **Phụ thuộc**: T1705, T1706. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: oracle QA tính trên fixture F017-K/N/T và `F012-S`; không lấy số từ sản phẩm.
  - **Bàn giao QA**: T1710 cần bằng chứng `FAIL` này; sau code chạy lại để xác nhận `PASS`.

- [ ] T1710 [S1] Cài số đo lượt A trong `pbip_assistant/sources/stream/notices.py`, `pbip_assistant/sources/stream/profile.py`, `pbip_assistant/sources/stream/model.py` (chỉ chạm `pbip_assistant/sources/stream/scan.py` nếu R2/R7 kết luận cần móc vào lượt A): thêm `keyMatchIfNormalised` theo R1/R2, `textClean` theo LD-FR74/LD-D62, `autoTrim` theo LD-FR118; dùng một hàm cắt đầu/cuối dùng chung với lượt C; không đổi bất kỳ số đo cũ nào (LD-FR75). Ghi rõ nếu thêm bảng phụ SQLite tạm cho tập giá trị đích đã chuẩn hoá và dọn sạch sau lượt.
  - **Phụ thuộc**: T1709 `FAIL`; `CONTROL.md` cấp `017B`. **File**: `pbip_assistant/sources/stream/notices.py`, `pbip_assistant/sources/stream/profile.py`, `pbip_assistant/sources/stream/model.py`, (tùy R2/R7) `pbip_assistant/sources/stream/scan.py`.
  - **Kỳ vọng độc lập**: các số `unmatchedRows`, `matchIfDefault`, `matchIfLeadingZeros`, `textClean`, `autoTrim` khớp oracle QA; không sửa kỳ vọng K4b.

- [ ] T1711 [S3] Chạy lại `K4b.*`, `K2.*` và K1–K4 trên `F017-K`, `F017-N`, `F017-T`, `F012-S`; xác nhận mọi trường cũ giống hệt và số đo mới khớp oracle; ghi bằng chứng PASS/FAIL, thời gian và mã thoát vào `acceptance.md` (qua S1 cập nhật) và `S3-QA.md`.
  - **Phụ thuộc**: T1710. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1712 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K8.trim.*`: `F017-K` không có quy tắc nào → file sạch ghi `KH001` cho mọi ô `KH001 `; không ô nào còn khoảng trắng đầu/cuối; `doi_chieu.json.autoTrim` bằng số bộ kiểm tự tính và bằng `notices.autoTrim` của lượt A; file nguồn còn nguyên từng byte; bộ quy tắc 013 trên `F012-S` cho file sạch giống hệt từng byte nếu không có ô dư, hoặc chỉ khác đúng các ô R6 đã liệt kê; `clean/result` có cùng trường `autoTrim`. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1705, T1707. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: số ô đã cắt, danh sách ô khác và hash nguồn do QA tự tính.

- [ ] T1713 [S1] Cài cắt khoảng trắng đầu/cuối mọi ô trong lượt C tại `pbip_assistant/sources/stream/clean.py` (và `pbip_assistant/coordinator/endpoints/large_clean.py` chỉ nếu cần truyền `autoTrim` qua phản hồi): dùng đúng hàm cắt chung với lượt A, áp ở cả `check` và `write`, ngay sau khi đọc dòng và trước xử lý dòng lặp; đếm số ô khác đi cho từng bảng (kể cả 0); ghi `doi_chieu.json.autoTrim` và `clean/result.autoTrim`; không có tham số tắt; giữ an toàn thư mục tạm của 013. Không thêm bước nào làm đổi file sạch của 013 ngoài các ô dư khoảng trắng.
  - **Phụ thuộc**: T1712 `FAIL`; T1710 (hàm cắt chung). **File**: `pbip_assistant/sources/stream/clean.py`, (nếu cần) `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: `autoTrim` của lượt C khớp `notices.autoTrim` lượt A và oracle QA; nguồn giữ nguyên byte.

- [ ] T1714 [S3] Chạy lại `K8.trim.*`, K8 hiện có và K1–K8 trên `F017-K`, `F012-S`, `F013-X`; xác nhận K8 cũ không đổi ngoài ô dư đã ghi; ghi bằng chứng PASS/FAIL và thời gian vào `S3-QA.md`.
  - **Phụ thuộc**: T1713. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1715 [S1] Ghi kết quả 017B (T1709–T1714) vào `specs/017-extra-clean-rules/acceptance.md`, nêu rõ phần nào PASS, phần nào `NOT RUN`, không đánh dấu chặng xong nếu S3 chưa có bằng chứng PASS.
  - **Phụ thuộc**: T1711, T1714. **File**: `specs/017-extra-clean-rules/acceptance.md`.

**Checkpoint 017B**: số đo lượt A mới khớp oracle; mọi số đo cũ giữ nguyên; file sạch tự cắt đầu/cuối mọi ô và báo `autoTrim`; nguồn chỉ đọc.

---

## Giai đoạn C · Chuẩn hoá khoá và bước 4b (chặng `017C`)

**Điều kiện bắt đầu**: 017B đạt; `CONTROL.md` cấp `017C`, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `MEASURING`; S3 đã ghi `FAIL` cho T1716. Chặng C làm nối tiếp trước 017D vì cùng sửa `pbip_assistant/sources/stream/rules.py`.

**Điều kiện dừng**: quy tắc khoá làm thay đổi `matchRate` cũ ngoài trường mới; đường dòng lặp mới bỏ qua quyết định ba lựa chọn của LD-D04; `cards/result` đổi trường cũ ngoài bổ sung hợp đồng; quy tắc khoá áp lệch hai phía của quan hệ.

- [ ] T1716 [S3] Viết trước trong `tools/flow_check.py` các khẳng định bước 4b và lượt B có quy tắc khoá: `keys/list` tự sinh đề xuất từ `keyMatchIfNormalised`; `keys/propose`/`keys/edit`/`keys/approve`/`keys/remove`; `ops` là tập con của `collapse`, `upper`/`lower` (không cả hai), `leadingZeros`; `ops` rỗng hoặc có `trim` → `LD_RULE_INVALID`; `ops` `["upper","lower"]` → `LD_RULE_INVALID`; thứ tự cố định `collapse → upper/lower → leadingZeros`; `leadingZeros` chỉ đổi giá trị toàn chữ số (`00123`→`123`, `000`→`0`, `KH0012` giữ nguyên) và tắt mặc định; lỗi `LD_KEY_NOT_RELATED`, `LD_KEY_RULE_EXISTS`; `preview` có `matchRateBefore`, `matchRateAfter`, `oneSide` (distinct trước/sau, `duplicateValues`, `duplicateRows`), tối đa 3 ví dụ; phía "một" lặp (`KH001`/`kh001`) → `duplicateKeys` mục `origin: "keyRule"` với `identicalRows`/`differentRows`; `cards/start` trả `LD_KEY_RULES_PENDING` khi còn quy tắc `proposed`, `LD_DUPLICATE_PENDING` khi mục `keyRule` chưa quyết; `keep_all` giữ số dòng; `cards/result.relationships[]` có `matchRateRaw`, `matchRateNormalised` (vắng khi không có quy tắc khoá); sửa/xoá/duyệt quy tắc khoá sau lượt B làm `cards/result` cũ trả `LD_JOB_UNKNOWN`; không có quy tắc khoá thì `cards/result` giống hệt 013 ngoài trường mới. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1705. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: tỷ lệ khớp, số dòng thiếu mã trên thẻ, số giá trị/dòng lặp tính bằng oracle QA trên F017-K.

- [ ] T1717 [S1] Cài loại `key_normalise` trong `pbip_assistant/sources/stream/rules.py`: mở rộng danh mục đóng thêm `key_normalise`; `validate_params` (cột, `ops`, từ chối `trim`/rỗng/`upper`+`lower`), `needs_of`, `apply_key` theo thứ tự cố định trên giá trị đã cắt đầu/cuối, `preview` dùng số đo/đọc nhẹ, `rules_hash` gồm loại mới (không gồm `groupId`), tên quy tắc. Không đổi hành vi ba loại cũ.
  - **Phụ thuộc**: T1716 `FAIL`; `CONTROL.md` cấp `017C`. **File**: `pbip_assistant/sources/stream/rules.py`.
  - **Kỳ vọng độc lập**: các ví dụ biến đổi và tỷ lệ khớp khớp oracle QA; không đổi `RULE_KINDS` cũ ngoài bổ sung.

- [ ] T1718 [S1] Tạo `pbip_assistant/sources/stream/keys.py` cho bước 4b và nối route `keys/list`, `keys/propose`, `keys/edit`, `keys/approve`, `keys/remove` trong `pbip_assistant/coordinator/endpoints/large_clean.py`: đề xuất tự sinh từ `notices.keyMatchIfNormalised` ở lần gọi đầu; quy tắc gắn tên cột khoá (`table: null`) và `appliesTo` mọi bảng có cột tham gia quan hệ đo được; `keys/propose` cho cột khoá bất kỳ đang tham gia quan hệ (không thì `LD_KEY_NOT_RELATED`; đã có → `LD_KEY_RULE_EXISTS`); `keys/preview`/`edit` đọc nhẹ cột khoá phía "một" theo R3 để đếm lặp sau chuẩn hoá; `keys/approve` thêm mục `duplicateKeys` `origin: "keyRule"` khi có lặp; bỏ/sửa quy tắc thì bỏ hoặc tính lại mục và quyết định của nó; không gọi adapter AI. Không sửa `pbip_assistant/coordinator/endpoints/large.py` ngoài phạm vi được cấp.
  - **Phụ thuộc**: T1717. **File**: `pbip_assistant/sources/stream/keys.py` (mới), `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: `preview.oneSide` báo đúng 1 giá trị lặp cho `KH001`/`kh001`; `duplicateKeys` có đúng một mục `origin: "keyRule"`; không gọi AI.

- [ ] T1719 [S1] Áp quy tắc khoá đã duyệt trong lượt B tại `pbip_assistant/sources/stream/cards.py`: áp lên cột khoá của mọi bảng trong `appliesTo` trước khi đếm ô trống và xét khớp; thêm `matchRateRaw`/`matchRateNormalised` vào `cards/result.relationships` (vắng `matchRateNormalised` khi cột không có quy tắc khoá); `cards/start` từ chối `LD_KEY_RULES_PENDING`/`LD_DUPLICATE_PENDING`; sửa/xoá/duyệt quy tắc khoá sau lượt B làm thẻ, quyết định thẻ, quy tắc bước 6, bài toán và kết quả lượt C của `scanId` lỗi thời (cùng cơ chế `cards/start` ở 013). Không đổi hành vi khi không có quy tắc khoá.
  - **Phụ thuộc**: T1718. **File**: `pbip_assistant/sources/stream/cards.py`, `pbip_assistant/coordinator/endpoints/large_clean.py` (phần vô hiệu hóa/lỗi thời thuộc phạm vi `cards/start` và `cards/result`).
  - **Kỳ vọng độc lập** theo LD-AC51 và H05-3. Tính riêng `matchRateNormalised`, số mã trống và `unmatchedRows` trên cùng tập dòng. Số mã trống không đổi, số mã có giá trị nhưng không khớp giảm đúng số dòng khớp thêm trên F017-K. `keep_all` không đổi số dòng.

- [ ] T1720 [S3] Chạy lại `K4b.*`, `K5.key.*` và hồi quy K1–K5 trên `F017-K` và `F012-S`; kiểm `LD_AC51`, `LD_AC59`, `LD_AC52`; xác nhận không có lời gọi AI giả ngoài đường gộp nhóm; ghi bằng chứng PASS/FAIL, thời gian, mã lỗi vào `S3-QA.md`.
  - **Phụ thuộc**: T1719. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1721 [S1] Ghi kết quả 017C vào `specs/017-extra-clean-rules/acceptance.md`; không đánh dấu xong nếu thiếu bằng chứng PASS của S3.
  - **Phụ thuộc**: T1720. **File**: `specs/017-extra-clean-rules/acceptance.md`.

**Checkpoint 017C**: bước 4b có đề xuất/xem trước/duyệt/xoá quy tắc khoá; dòng lặp mới đi qua quyết định bước 3; lượt B áp quy tắc khoá trước khi đếm và báo tỷ lệ khớp sau chuẩn hoá; thay đổi sau lượt B làm lỗi thời.

---

## Giai đoạn D · Số, chữ, áp nhiều bảng và gộp nhóm dùng chung (chặng `017D`)

**Điều kiện bắt đầu**: 017B đạt; 017C đạt (làm nối tiếp vì cùng sửa `rules.py`); `CONTROL.md` cấp `017D`, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `MEASURING`; S3 đã ghi `FAIL` cho T1722, T1726, T1729; chủ dự án đã xác nhận mặc định "Thêm cột đơn vị" của LD-FR123 (và các điểm còn chờ ở spec mục 9 nếu S3/chủ dự án yêu cầu trước 017D/E).

**Điều kiện dừng**: chưa có quyết định mặc định LD-FR123 → **chặn 017D**, không tự chọn; có lệnh gọi AI ngoài `grouping/*` của 013; gói gộp nhóm đổi khi vắng `tables` và cột không có biến thể cách viết; quá 200 giá trị sau gộp tại chỗ không bị từ chối; tên cột đơn vị trùng không trả `LD_RULE_INCOMPLETE`; thêm phụ thuộc ngoài thư viện chuẩn.

- [ ] T1722 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K6.num.*`: `number-style/get` điền sẵn từ bằng chứng (mọi cột đã chứng minh cùng kiểu → đúng kiểu; hai cột khác kiểu → trống; không cột nào chứng minh và mọi CSV ngăn `;` → `"."`/`","`; bằng chứng gồm số cột theo kiểu và dấu ngăn cột); `number-style/set` đặt `source: "user"`, trả `rulesReset`; đổi cài đặt đưa quy tắc `separatorSource: "set"` về `proposed` với tham số/preview tính lại, không đổi `"column"`/`"evidence"`; không lệnh nào gọi adapter AI; `number_normalise` từ `DQ_NUMBER_AS_TEXT` điền sẵn theo `number_evidence.style` (`evidence`), có `differsFromSet` khi khác cài đặt, `conflict`/`unknown` lấy cài đặt bộ file (`set`), thiếu thì `needs: ["separators"]` và duyệt trả `LD_RULE_INCOMPLETE`; file sạch `1.234,5` → `1234.5`; `controlTotals` bằng tổng oracle; `1.000 đ`→`1000`, `$2.500,5`→`2500.5`, `5 kg`→`5`, `USD 20`→`20`, `10 m2`→`10`; `12%`, `KH001`, `USD20` giữ nguyên, đếm chưa xử lý, cột giữ `text` kèm `typeKept: "text"`, `reason: "unhandled"`; cột chỉ có `1.000 đ` và số thường không còn ô chưa xử lý → kiểu `number`; `strippedUnits` và `mixedUnits` bằng oracle; `unitColumn` đề xuất theo quyết định đã chốt; bật có `<cột>_don_vi` với `đ`, `$`, `kg`, `USD`, `m2` và trống ở ba ô chưa xử lý; tắt không có cột đó; tên cột trùng → `needs: ["unitColumnName"]`, duyệt `LD_RULE_INCOMPLETE` tới khi tắt. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1706, quyết định LD-FR123. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: mọi tổng, số ô, danh sách ký hiệu, kiểu cột và mã lỗi do oracle QA tính trên F017-N.

- [ ] T1723 [S1] Cài `number-style/get` và `number-style/set` trong `pbip_assistant/coordinator/endpoints/large_clean.py`: lưu cài đặt theo `scanId` trong phiên cạnh bộ quy tắc; điền sẵn từ `number_evidence.style` của các cột đã chứng minh và dấu ngăn cột CSV theo LD-FR119 (dùng R7); `set` đặt `source: "user"` và trả `rulesReset`; tính lại các quy tắc `number_normalise` có `separatorSource: "set"` về `proposed`; không ghi cài đặt vào `rulesHash`; không gửi AI. Không sửa `pbip_assistant/sources/stream/scan.py` nếu R7 không cần.
  - **Phụ thuộc**: T1722 `FAIL`; `CONTROL.md` cấp `017D`; quyết định LD-FR123. **File**: `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: kết quả `get` khớp bằng chứng oracle; `set` chỉ reset đúng nhóm `"set"`; không gọi adapter AI.

- [ ] T1724 [S1] Cài loại `number_normalise` trong `pbip_assistant/sources/stream/rules.py`: mở rộng danh mục đóng; `validate_params` (`column`, `thousands` thuộc `"."`, `","`, `" "`, `""`; `decimal` thuộc `"."`, `","`; khác nhau; `separatorSource` thuộc `column`/`evidence`/`set`; `unitColumn` boolean), `needs_of` (`separators`, `unitColumnName`), tách đúng một ký hiệu tiền tệ/đơn vị theo bảng LD-FR120 (chữ dính liền trước số và ô có `%` không nhận), đọc số theo dấu đã chọn (dấu âm đầu hoặc trong ngoặc đơn), ghi dạng chuẩn không dấu hàng nghìn, dấu chấm thập phân, bỏ số 0 thừa; ô không đọc được giữ nguyên và đếm chưa xử lý; `preview` có `strippedUnits` (tối đa 50 ký hiệu khác nhau, phần vượt gộp dòng "khác"), `mixedUnits`, `unitColumn`; `apply_number` trả cả ký hiệu đã tách để ghi cột đơn vị; `rules_hash` gồm tham số. Không tự chọn mặc định `unitColumn` trái quyết định.
  - **Phụ thuộc**: T1723. **File**: `pbip_assistant/sources/stream/rules.py`.
  - **Kỳ vọng độc lập**: các ví dụ biến đổi, danh sách ký hiệu và tổng khớp oracle QA; không đổi hành vi loại cũ.

- [ ] T1725 [S1] Cài loại `text_clean` trong `pbip_assistant/sources/stream/rules.py`: đổi tab, khoảng trắng không ngắt dòng và khoảng trắng Unicode khác thành dấu cách; bỏ ký tự điều khiển; gộp dấu cách liên tiếp; cắt lại đầu/cuối nếu bỏ ký tự làm lộ dấu cách ở mép; không đổi hoa/thường hay dấu tiếng Việt; ô thành rỗng được coi là ô trống; `preview` trả số ô đổi theo từng loại và tối đa 3 ví dụ hiện khoảng trắng bằng ký hiệu nhìn thấy được; từ chối cột khoá (`LD_RULE_INVALID`). Không đổi hành vi loại cũ.
  - **Phụ thuộc**: T1722 `FAIL`; `CONTROL.md` cấp `017D`. **File**: `pbip_assistant/sources/stream/rules.py`.
  - **Kỳ vọng độc lập**: `byKind`, số ô đổi, ví dụ và kết quả làm sạch khớp oracle QA trên F017-T.

- [ ] T1726 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K6.text.*`: `F017-T` có `byKind` đúng; file sạch không còn ký tự điều khiển, khoảng trắng đặc biệt; hoa/thường và dấu tiếng Việt không đổi; `text_clean` chạy trước `replace_values`; ô thành rỗng được coi là ô trống và theo LD-D32 nếu cột được bài toán dùng; cột khoá bị từ chối `LD_RULE_INVALID`; xem trước hiện khoảng trắng bằng ký hiệu nhìn thấy được. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1706. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: số ô theo loại và kết quả file sạch do oracle QA tính.

- [ ] T1727 [S1] Thêm `sameName` cho `rules/propose` và `rules/list` trong `pbip_assistant/coordinator/endpoints/large_clean.py` (dùng `library._rule_column` để so tên cột) cho bốn loại `date_normalise`, `replace_values`, `number_normalise`, `text_clean`: mỗi bảng trùng tên có `{table, applicable, reason, proposal?, preview?}`; lý do `kind`/`evidence`/`exists`; bảng `applicable: true` có đề xuất tham số và xem trước riêng (số dòng đổi, tối đa 3 cặp `{from, to}` lấy từ chính bảng đó). Mọi đề xuất tính tại máy.
  - **Phụ thuộc**: T1724, T1725. **File**: `pbip_assistant/coordinator/endpoints/large_clean.py`, `pbip_assistant/sources/stream/rules.py` (nếu cần hàm đề xuất/so tên).
  - **Kỳ vọng độc lập**: `sameName` trên `F017-T` có 2 bảng `applicable` và 1 bảng `reason: "kind"`; mỗi bảng tối đa 3 ví dụ lấy từ chính bảng đó.

- [ ] T1728 [S1] Cài `rules/group-apply`, `rules/group-approve`, `rules/edit`, `rules/remove` trong `pbip_assistant/coordinator/endpoints/large_clean.py` và phần liên quan trong `pbip_assistant/sources/stream/rules.py`: `group-apply` nhận `{ruleId, tables: [{table, choice: "proposal"|"custom"|"keep", params?}]}`; `proposal` dùng đề xuất máy; `custom` dùng tham số riêng hợp lệ (sai → `LD_RULE_INVALID`, không tạo quy tắc nào); `keep` không tạo quy tắc; tạo quy tắc anh em `proposed` cùng `groupId` (gán cả quy tắc gốc), mỗi quy tắc có `preview` riêng; `replace_values` lọc `map` theo giá trị có thật của bảng anh em, rỗng sau lọc → `applicable: false`, `reason: "evidence"`; `group-approve` duyệt cả nhóm, có quy tắc `needs` → `LD_RULE_INCOMPLETE` và không duyệt quy tắc nào; `edit`/`remove` nhận `scope: "rule"|"group"`, thiếu `scope` khi có `groupId` → `LD_GROUP_SCOPE_REQUIRED`; `edit` `scope: "group"` chỉ nhận tham số chung (không nhận `map` của `replace_values` → `LD_RULE_INVALID`); `rulesHash` không tính `groupId`.
  - **Phụ thuộc**: T1727. **File**: `pbip_assistant/coordinator/endpoints/large_clean.py`, `pbip_assistant/sources/stream/rules.py`.
  - **Kỳ vọng độc lập**: số quy tắc anh em, `groupId`, nội dung `map` từng bảng, lỗi `LD_GROUP_SCOPE_REQUIRED`/`LD_RULE_INCOMPLETE` khớp oracle QA; hai bộ quy tắc chỉ khác `groupId` có cùng `rulesHash`.

- [ ] T1729 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K6.group.*`: `Vung` ở 3 bảng → `sameName` có 2 bảng `applicable`, 1 bảng `reason: "kind"`; `group-apply` tạo 2 quy tắc anh em; `map` mỗi bảng chỉ chứa giá trị có thật; `rules/remove` thiếu `scope` → `LD_GROUP_SCOPE_REQUIRED`; mỗi bảng `applicable` tối đa 3 ví dụ của chính nó; `choice: "custom"` chỉ đổi quy tắc bảng đó; `choice: "keep"` không tạo quy tắc; `group-approve` với một quy tắc thiếu tham số → `LD_RULE_INCOMPLETE` và không quy tắc nào được duyệt; gộp nhóm AI cho `Vung` với `tables` gồm 1 bảng khác: bộ trả lời AI giả nhận đúng 1 lần gọi, gói đúng dạng 013 (`{column, distinct, values:[{value, rows}]}`, không có tên bảng/`groupId`), `rows` mỗi giá trị bằng tổng hai bảng, hai quy tắc sinh ra cùng `groupId` và cùng bảng tra, cùng giá trị gốc cùng nhóm trong hai file sạch, `assignedRows`/`unassignedRows` từng bảng đúng; vắng `tables` trên cột không có biến thể cách viết: gói giống hệt từng byte gói K6 hiện có (R9); cột `Hà Nội`, `ha noi`, `Ha Noi`, `HN`: gói có đúng 2 giá trị, `Hà Nội` với tổng số dòng ba biến thể, `localMerged` = 2, AI giả không nhận `ha noi` hay `Ha Noi`; sau phản hồi bảng duyệt có đủ 4 giá trị, ba biến thể cùng nhóm, hai dòng `source: "local"`, đổi nhóm của `ha noi` qua `grouping/review` chỉ đổi dòng đó và `source` thành `"user"`; 230 giá trị gốc thành 180 nhóm biến thể được gửi, 201 nhóm bị `LD_GROUPING_TOO_MANY` và AI giả không nhận lần gọi nào; danh sách gộp >200 giá trị sau gộp → `LD_GROUPING_TOO_MANY`, không gọi AI; bỏ chọn một bảng thì gói không có giá trị chỉ thuộc bảng đó; bảng không có cột hoặc `applicable: false` trong `tables` → `INVALID_REQUEST`. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1706, T1707 (R9). **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: số dòng, số giá trị, `localMerged`, `source`, số lần gọi AI và dạng gói do oracle QA kiểm; không lấy từ sản phẩm.

- [ ] T1730 [S1] Cài gộp tại chỗ trước khi gửi và gộp nhóm dùng chung cho cột trùng tên: hàm thuần mới trong `pbip_assistant/sources/stream/grouping.py` gom `counts` theo `spelling_key` (đại diện là cách viết nhiều dòng nhất, hoà thì theo thứ tự chuỗi; `rows` là tổng nhóm), trả bảng "biến thể → đại diện" chỉ lưu trong phiên; `build_package` và `check_response` **không đổi** (nhận `counts` đã gom); trong `pbip_assistant/coordinator/endpoints/large_clean.py` các route `grouping/*`: nhận `tables` tuỳ chọn, cộng `counts` qua bảng gốc và bảng chọn trước khi gộp, kiểm bảng trong `tables` có cột và `applicable` (không thì `INVALID_REQUEST`), gói do `build_package` dựng, quá 200 sau gộp → `LD_GROUPING_TOO_MANY` và không gọi adapter, một lần gọi adapter cho cả nhóm, trả `localMerged` (không có trong gói gửi adapter), sau `check_response` mở lại mọi giá trị gốc với `source` (`ai`/`local`/`user`/`null`), `grouping/review` nhận mọi giá trị gốc đúng một lần; duyệt bảng tra tạo cho **mỗi bảng** một quy tắc `lookup_column` cùng `groupId`, cùng bảng tra, `preview` riêng `assignedRows`/`unassignedRows`; `rules/edit` `scope: "group"` nhận bảng tra mới cho cả nhóm, `scope: "rule"` tách bảng đó (`groupId: null`) rồi sửa; bảng tra dùng chung giữ một bản trong phiên. Không sửa `build_package`/`check_response`.
  - **Phụ thuộc**: T1729 `FAIL`; T1728. **File**: `pbip_assistant/sources/stream/grouping.py`, `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: gói giống hệt 013 khi vắng `tables` và không biến thể; số dòng cộng đúng; `localMerged`/`source`/`assignedRows`/`unassignedRows` khớp oracle QA; AI giả chỉ nhận một gói đúng dạng.

- [ ] T1731 [S1] Nối ba loại mới và thứ tự LD-D66 vào lượt C tại `pbip_assistant/sources/stream/clean.py`: thứ tự mỗi bảng `cắt đầu/cuối (LD-D89) → quyết định dòng lặp → key_normalise → quyết định thẻ → text_clean → các quy tắc còn lại theo order → ô trống thành N/A (LD-D32) → chọn cột`; áp `number_normalise` (ghi `1234.5`, `strippedUnits`, `mixedUnits`, cột `<cột>_don_vi` ngay sau cột gốc khi `unitColumn: true`, không qua bước N/A), `text_clean` (ô thành rỗng coi là ô trống), `key_normalise`; `schema.json` cột `number_normalise` không còn ô chưa xử lý → `number`, còn thì `text`; `clean/result.rules[]` có `typeKept`/`reason: "unhandled"` khi còn ô chưa xử lý; `controlTotals` tính trên giá trị số sau chuẩn hoá; cột đơn vị kiểu `text` và vào `rulesHash` qua `params`; giữ an toàn thư mục tạm của 013.
  - **Phụ thuộc**: T1724, T1725, T1730. **File**: `pbip_assistant/sources/stream/clean.py` (và `pbip_assistant/sources/stream/rules.py` nếu cần hàm phụ trợ).
  - **Kỳ vọng độc lập**: file sạch, `schema.json`, `controlTotals`, `strippedUnits`, cột đơn vị và kiểu cột khớp oracle QA; `text_clean` chạy trước `replace_values`; không đổi kết quả bộ quy tắc 013 ngoài cắt đầu/cuối.

- [ ] T1732 [S3] Chạy lại `K6.num.*`, `K6.text.*`, `K6.group.*` và hồi quy K1–K6 trên `F017-N`, `F017-T`, `F012-S`, `F013-X`; kiểm `LD_AC53`, `LD_AC72`, `LD_AC73`, `LD_AC54`, `LD_AC55`, `LD_AC74`, `LD_AC75`, `LD_AC57` (không lệnh nào ngoài `grouping/*` gọi adapter AI; đếm lời gọi AI giả); ghi bằng chứng PASS/FAIL, thời gian, mã lỗi vào `S3-QA.md`.
  - **Phụ thuộc**: T1731. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1733 [S1] Ghi kết quả 017D vào `specs/017-extra-clean-rules/acceptance.md`; nêu rõ phần nào bị chặn bởi quyết định LD-FR123; không đánh dấu xong nếu thiếu bằng chứng PASS.
  - **Phụ thuộc**: T1732. **File**: `specs/017-extra-clean-rules/acceptance.md`.

**Checkpoint 017D**: cài đặt kiểu viết số và ba loại quy tắc mới hoạt động; `sameName`/`group-apply`/`group-approve`/`scope` đúng; gộp nhóm AI dùng chung bảng tra cho cột trùng tên; gộp tại chỗ trước khi gửi giữ dạng gói 013 và giới hạn 200; không có đường AI mới.

---

## Giai đoạn E · Xuất sạch, file dòng chưa xử lý và file bảng tra (chặng `017E`)

**Điều kiện bắt đầu**: 017C và 017D đạt; `CONTROL.md` cấp `017E`, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `MEASURING`; S3 đã ghi `FAIL` cho T1734.

**Điều kiện dừng**: file nào bị ghi ngoài thư mục đích đã chọn hoặc ngoài thư mục con tạm của 013; lỗi/huỷ để lại file; chế độ `check` ghi file; phản hồi HTTP lộ giá trị ô của file dòng chưa xử lý/bảng tra; bước 9 tạo bảng hoặc đọc nội dung các file đó; file nguồn đổi byte.

- [ ] T1734 [S3] Viết trước trong `tools/flow_check.py` các khẳng định `K8.unhandled.*`, `K8.lookup.*`, `K9.unhandled.*`, `K9.lookup.*`: `F017-N` với `writeUnhandled: true` mỗi bảng có ô chưa xử lý có đúng một `chua_xu_ly_<bảng>.csv`, số dòng bằng oracle, tiêu đề đúng các nhóm cột LD-D68 (`Dong_goc`, các cột khoá theo `grain.keys`, `Quy_tac`, `Cot`, `Gia_tri_goc`), không có cột khác của dòng gốc, một dòng cho mỗi ô chưa xử lý, hash khớp `doi_chieu.json.unhandledFiles`; `writeUnhandled: false` hoặc `check`: không có file; `F017-T` với bảng tra `Vung` dùng chung cho hai bảng: đúng một `bang_tra_Vung.csv`, số dòng bằng số giá trị gốc, bốn cột `Gia_tri_goc`, `Nhom`, `So_dong`, `Nguon` (`AI`/`May`/`Nguoi_dung`), `Nhom`/`So_dong`/`Nguon` bằng oracle, xếp theo `So_dong` giảm dần rồi giá trị, hash khớp `lookupFiles`; tách một bảng khỏi nhóm rồi sửa bảng tra của nó → có thêm `bang_tra_Vung_<bảng>.csv`; `check` hoặc không có quy tắc gộp nhóm: không có file; bước 9 MCP giả dựng đủ bảng, không có bảng tên `chua_xu_ly_*`/`bang_tra_*`, không báo `LD_PBI_CLEAN_INVALID`; sửa một byte file dòng chưa xử lý/bảng tra → `LD_PBI_CLEAN_INVALID` và MCP giả không nhận `tools/call` nào; phản hồi HTTP không chứa giá trị ô của các file này. Chạy xác nhận `FAIL`, ghi sổ.
  - **Phụ thuộc**: T1705, T1706. **File**: `tools/flow_check.py` (S3 sở hữu).
  - **Kỳ vọng độc lập**: số dòng, tiêu đề, thứ tự, nội dung `Nhom`/`So_dong`/`Nguon`, hash và mã lỗi do oracle QA tính.

- [ ] T1735 [S1] Cài tuỳ chọn `writeUnhandled` trong `pbip_assistant/sources/stream/clean.py` và `pbip_assistant/coordinator/endpoints/large_clean.py` (`clean/start` nhận `writeUnhandled: true|false`, mặc định `false`, bỏ qua ở `check`): trong `pass_c` khi bật, mỗi `RuleStats.add_unhandled` ghi thêm dòng vào file tạm của bảng; chỉ đưa ra file `chua_xu_ly_<bảng>.csv` khi có ít nhất một dòng; UTF-8 có BOM, dấu phẩy, LF; cột `Dong_goc` (số dòng dữ liệu trong file gốc bắt đầu từ 1), các cột khoá theo `grain.keys`, `Quy_tac`, `Cot`, `Gia_tri_goc`; `doi_chieu.json.unhandledFiles` tách khỏi `files`; `clean/result.files` liệt kê với `"role": "unhandled"`, không chứa giá trị ô; ghi qua thư mục con tạm, lỗi/huỷ không để lại file.
  - **Phụ thuộc**: T1734 `FAIL`; `CONTROL.md` cấp `017E`. **File**: `pbip_assistant/sources/stream/clean.py`, `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: tên file, số dòng, tiêu đề, hash khớp oracle QA; không có giá trị ô trong phản hồi HTTP; `check` không ghi file.

- [ ] T1736 [S1] Cài ghi file bảng tra trong `pbip_assistant/sources/stream/clean.py` và `pbip_assistant/coordinator/endpoints/large_clean.py`: ở chế độ ghi, mỗi bảng tra gộp nhóm đang được ít nhất một quy tắc đã duyệt dùng ghi một `bang_tra_<tên cột>.csv` (UTF-8 có BOM, dấu phẩy, LF; cột `Gia_tri_goc`, `Nhom` trống khi chưa gán, `So_dong` tổng số dòng theo lượt A qua các bảng dùng bảng tra, `Nguon` `AI`/`May`/`Nguoi_dung` trống khi chưa gán; mỗi giá trị gốc một dòng, xếp `So_dong` giảm dần rồi theo giá trị); bảng tra dùng chung trong một `groupId` một file; hai bảng tra khác nhau cùng tên cột thì file thứ hai là `bang_tra_<tên cột>_<tên bảng>.csv`; `doi_chieu.json.lookupFiles` tách khỏi `files`; `clean/result.files` với `"role": "lookup"`, không chứa giá trị ô; `check` không ghi; không có tham số tắt; ghi qua thư mục con tạm, lỗi/huỷ không để lại file.
  - **Phụ thuộc**: T1735 (cùng cơ chế ghi tạm/doi_chieu). **File**: `pbip_assistant/sources/stream/clean.py`, `pbip_assistant/coordinator/endpoints/large_clean.py`.
  - **Kỳ vọng độc lập**: tên file, bốn cột, thứ tự, số dòng và hash khớp oracle QA; không có giá trị ô trong phản hồi HTTP.

- [ ] T1737 [S1] Cập nhật `pbip_assistant/powerbi/live/clean_input.py`: `load_folder` kiểm hash mọi mục trong `unhandledFiles` và `lookupFiles` (sai → `LD_PBI_CLEAN_INVALID`) nhưng không tạo bảng, không đối chiếu, không đọc nội dung, không coi là file lạ; giữ nguyên kiểm `files`/`mo_hinh.json`/`schema.json`/`doi_chieu.json` hiện có. Không sửa `large_pbi.py`, `measures.py`, `mquery.py`.
  - **Phụ thuộc**: T1735, T1736. **File**: `pbip_assistant/powerbi/live/clean_input.py`.
  - **Kỳ vọng độc lập**: thư mục có file dòng chưa xử lý/bảng tra dựng đủ bảng, không có bảng từ các file đó; sửa một byte → `LD_PBI_CLEAN_INVALID` và không có `tools/call`.

- [ ] T1738 [S3] Chạy lại `K8.trim.*`, `K8.unhandled.*`, `K8.lookup.*`, `K9.unhandled.*`, `K9.lookup.*` và hồi quy K1–K9 trên `F017-K`, `F017-N`, `F017-T`, `F012-S`, `F013-X`; kiểm `LD_AC71`, `LD_AC56`, `LD_AC76`, `LD_AC57`, `LD_AC58` phần tự động; ghi bằng chứng PASS/FAIL, thời gian, mã lỗi vào `S3-QA.md`.
  - **Phụ thuộc**: T1737. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1739 [S1] Ghi kết quả 017E vào `specs/017-extra-clean-rules/acceptance.md`; không đánh dấu xong nếu thiếu bằng chứng PASS.
  - **Phụ thuộc**: T1738. **File**: `specs/017-extra-clean-rules/acceptance.md`.

**Checkpoint 017E**: lượt C đúng thứ tự LD-D66; file dòng chưa xử lý và file bảng tra ghi an toàn vào thư mục đích, có trong `doi_chieu.json`, không vào mô hình bước 9; sửa byte bị từ chối; không lộ giá trị ô.

---

## Giai đoạn F · Task pane, tài liệu và nghiệm thu (chặng `017F`)

**Điều kiện bắt đầu**: 017E đạt; `CONTROL.md` cấp `017F`, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `MEASURING`; S3 có khả năng chạy lượt kiểm cuối; thay đổi tài liệu tách được khỏi phần đang sửa của chủ dự án.

**Điều kiện dừng**: cần sửa file ngoài `pbip_assistant/excel_addin/large_flow.js` và danh sách tài liệu trong T1742 mà chưa được cấp; tài liệu ghi đạt năng lực chưa có bằng chứng; không có bằng chứng Excel thật nhưng ghi đạt; dùng `innerHTML` hoặc ghi giá trị/token ra console.

- [ ] T1740 [S1] Cập nhật `pbip_assistant/excel_addin/large_flow.js` cho các màn mới của 017: màn bước 4b (danh sách quan hệ, chọn phép chuẩn hoá khoá, xem trước trước/sau, số giá trị/dòng lặp, cảnh báo, nút duyệt); cài đặt kiểu viết số của bộ file kèm bằng chứng; tham số ba loại quy tắc mới (số, chữ, khoá); màn hỏi áp nhiều bảng (3 ví dụ từng bảng, `Khác`, giữ nguyên bảng này, duyệt nhóm); gộp nhóm AI chung cho cột trùng tên (chọn bảng, công bố gói và `localMerged`, bảng duyệt có `source`, sửa/tách dòng); hiển thị số ô đã cắt đầu/cuối; tuỳ chọn "Ghi file dòng chưa xử lý"; liệt kê tên file + số dòng của file dòng chưa xử lý/bảng tra, không hiện giá trị ô. Dùng `textContent`, không `innerHTML`; không ghi tên file/sheet/token ra console; chạy `node --check` trên file đã sửa.
  - **Phụ thuộc**: T1739. **File**: `pbip_assistant/excel_addin/large_flow.js`.
  - **Kỳ vọng độc lập**: các nút gọi đúng route/thân theo hợp đồng; màn hình không hiện giá trị ô của file chưa xử lý/bảng tra; không có chuỗi gọi là "lớn".

- [ ] T1741 [S3] Viết kịch bản `node` mô phỏng (DOM và `fetch` giả, đặt trong `.artifacts/parallel-017-019/`, không commit) phủ các luồng 017 của T1740 và ca âm: thiếu quyết định dòng lặp, thiếu tham số, chọn `keep`/`Khác`, gộp nhóm chung, vượt 200 nhóm, file chưa xử lý/bảng tra chỉ hiện tên + số dòng, tên chứa mã HTML; ghi rõ là **mô phỏng, không phải Excel thật** vào `S3-QA.md`; báo lỗi trong phạm vi `large_flow.js` cho S1.
  - **Phụ thuộc**: T1740. **File**: `.artifacts/parallel-017-019/` (S3 ghi), `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1742 [P] [S1] Cập nhật tài liệu theo plan mục 5, đối chiếu code đã có bằng chứng trước khi ghi: `docs/current/ASSISTANT_FLOW_SPEC.md` (danh mục 6 loại quy tắc, bước 4b, cài đặt kiểu viết số, áp nhiều bảng, gộp nhóm chung, cắt đầu/cuối tự động, file dòng chưa xử lý/bảng tra), `docs/current/CURRENT_STATUS.md` (chỉ trạng thái đã kiểm chứng; không đánh dấu bước 9 thật/Excel thật là đạt), `docs/current/ARCHITECTURE.md` (module `keys.py`, trách nhiệm mới trong `rules.py`/`grouping.py`/`clean.py`/`clean_input.py`), `AGENTS.md` (danh mục 6 loại, phép cắt đầu/cuối tự động, ranh giới ghi file dòng chưa xử lý/bảng tra, sửa câu cam kết gộp nhóm thành "giá trị của một tên cột, gộp từ các bảng người dùng đã chọn"), `README.md` và `tools/excel_addin/README.md` nếu có câu liên quan. Bảo toàn phần đang sửa của chủ dự án; không sửa `docs/current/SPEC.md` hay nguồn hợp đồng khác.
  - **Phụ thuộc**: T1740 (và bằng chứng 017E). **File**: `docs/current/ASSISTANT_FLOW_SPEC.md`, `docs/current/CURRENT_STATUS.md`, `docs/current/ARCHITECTURE.md`, `AGENTS.md`, `README.md`, `tools/excel_addin/README.md`.
  - **Kỳ vọng độc lập**: mỗi câu tài liệu đối chiếu được với file/dòng code hoặc bằng chứng K; không ghi năng lực chưa xác minh.

- [ ] T1743 [S3] Chạy lượt kiểm cuối trên đúng HEAD/ứng viên: `py -B tools/flow_check.py --through 10` và `py -B tools/flow_check.py --through 4 --scale large` (một mình, không chạy song song); ghi mã thoát, `pass/fail/not_run` theo tên, thời gian, bộ nhớ đỉnh lượt A, so với mốc 013; `NOT RUN` chỉ gồm điểm Excel thật; ghi vào `S3-QA.md` để S1 ghi `acceptance.md`.
  - **Phụ thuộc**: T1738, T1740. **File**: `tools/flow_check.py`, `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1744 [S1] Ghi danh sách kiểm tay trên Excel thật vào `acceptance.md` (chủ dự án chạy; môi trường tự động ghi `Blocked`/`Not run`, không đánh dấu đạt): bước 4b hiện đề xuất và xem trước; cài đặt kiểu viết số; áp nhiều bảng với `Khác`/giữ nguyên; gộp nhóm AI chung một lần bấm; tuỳ chọn ghi file dòng chưa xử lý; màn kết quả chỉ hiện tên + số dòng; bước 9 không nạp file chưa xử lý/bảng tra; mọi số liệu khớp xem trước. Không suy diễn từ mô phỏng.
  - **Phụ thuộc**: T1740. **File**: `specs/017-extra-clean-rules/acceptance.md`.

- [ ] T1745 [S3] Rà độc lập ma trận bao phủ và bằng chứng 017 (đọc-only): mọi LD-FR, LD-AC, LD-D, LD-R trong spec 017 có ít nhất một task và một bằng chứng hoặc lý do `NOT RUN`/`Blocked`; không có ID trùng; không có khẳng định PASS thiếu output; không có `PASS` cho Excel thật/Power BI Desktop thật; ghi kết quả vào `S3-QA.md`.
  - **Phụ thuộc**: T1743, T1744. **File**: `.artifacts/parallel-017-019/S3-QA.md`.

- [ ] T1746 [S1] Chốt sổ `specs/017-extra-clean-rules/acceptance.md` và báo cáo `.artifacts/parallel-017-019/S1-017.md`: cập nhật trạng thái từng task, bằng chứng cuối, các mục còn `Blocked`/`Not run`, câu hỏi mở, việc tiếp theo và chủ nhân; không tự công nhận `PASS` cho kiểm thử chưa chạy.
  - **Phụ thuộc**: T1745. **File**: `specs/017-extra-clean-rules/acceptance.md`, `.artifacts/parallel-017-019/S1-017.md`.

**Checkpoint 017F**: task pane có đủ màn mới (mô phỏng được kiểm, Excel thật `Blocked`); tài liệu khớp code đã kiểm chứng; `--through 10` không FAIL, `NOT RUN` chỉ còn Excel thật; sổ và ma trận đầy đủ.

---

## Phụ thuộc và thứ tự

```text
A: T1701 ─ T1702 ─ T1703
   T1701 ─ T1704 (chờ T1707 cho R6/R9)
   T1701 ─ T1705 ─ T1706 ─ T1707 ─ T1708
B: T1709 ─ T1710 ─ T1711
   T1712 ─ T1713 ─ T1714 ─ T1715
C: T1716 ─ T1717 ─ T1718 ─ T1719 ─ T1720 ─ T1721
D: T1722 ─ T1723 ─ T1724 ─ T1725 ─ T1726 ─ T1727 ─ T1728 ─ T1729 ─ T1730 ─ T1731 ─ T1732 ─ T1733
E: T1734 ─ T1735 ─ T1736 ─ T1737 ─ T1738 ─ T1739
F: T1740 ─ T1741 ; T1742 ; T1743 ─ T1744 ─ T1745 ─ T1746
```

- A → B → C → D → E → F. Chặng C và D cùng sửa `pbip_assistant/sources/stream/rules.py` nên làm nối tiếp (C trước D). Không chạy hai lượt `flow_check` song song.
- T1742 (tài liệu) có thể làm song song với T1741 (mô phỏng S3) vì khác file, nhưng chỉ ghi nội dung đã có bằng chứng.
- ID `T1747`–`T1760` để dành cho task phát sinh từ nghiệm thu.

## Đối chiếu yêu cầu

### LD-FR → task → fixture → bằng chứng

| LD-FR | Task | Fixture | Bằng chứng |
| --- | --- | --- | --- |
| LD-FR73 | T1705, T1709, T1710, T1711 | F017-K, F012-S | `K4b.*`; `acceptance.md` 017B |
| LD-FR74 | T1706, T1709, T1710, T1711 | F017-T, F012-S | `K4b.*`; `acceptance.md` 017B |
| LD-FR118 | T1705, T1709, T1710, T1711 | F017-K, F012-S | `K4b.*`, `K8.trim.*` |
| LD-FR75 | T1709, T1711 | F012-S | `K2.*` không đổi; `K4b.*` |
| LD-FR76 | T1716, T1718 | F017-K | `K4b.*`; `keys/list` |
| LD-FR77 | T1716, T1717, T1718, T1720 | F017-K | `K4b.*`, `K5.key.*` |
| LD-FR78 | T1716, T1718, T1720 | F017-K | `K4b.*` (`preview.oneSide`) |
| LD-FR79 | T1716, T1718, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*`; `LD_DUPLICATE_PENDING` |
| LD-FR80 | T1716, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*`; `LD_KEY_RULES_PENDING` |
| LD-FR81 | T1716, T1719, T1720 | F017-K | `K4b.*` (lỗi thời `LD_JOB_UNKNOWN`) |
| LD-FR119 | T1722, T1723, T1732 | F017-N | `K6.num.*`; `number-style/get|set` |
| LD-FR82 | T1722, T1724, T1732 | F017-N | `K6.num.*`; `LD_RULE_INCOMPLETE` |
| LD-FR83 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*`; `K8.*`; `controlTotals` |
| LD-FR120 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` (`strippedUnits`, `mixedUnits`) |
| LD-FR123 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` (`unitColumn`, `<cột>_don_vi`, `LD_RULE_INCOMPLETE`) — **chờ quyết định mặc định** |
| LD-FR84 | T1722, T1731, T1732 | F017-N | `K6.num.*` (`controlTotals`) |
| LD-FR85 | T1725, T1726, T1731, T1732 | F017-T | `K6.text.*`; `schema.json` |
| LD-FR86 | T1725, T1726, T1732 | F017-T | `K6.text.*` (`byKind`, ví dụ) |
| LD-FR87 | T1727, T1729, T1732 | F017-T | `K6.group.*` (`sameName`) |
| LD-FR121 | T1727, T1728, T1729, T1732 | F017-T | `K6.group.*` (3 ví dụ, `custom`, `keep`) |
| LD-FR122 | T1729, T1730, T1732 | F017-T | `K6.group.*` (gói chung, một bảng tra, một lần gọi) |
| LD-FR124 | T1729, T1730, T1732 | F017-T | `K6.group.*` (`localMerged`, `source`, 200 sau gộp) |
| LD-FR88 | T1728, T1729, T1732 | F017-T | `K6.group.*` (`group-apply`, lọc `map`) |
| LD-FR89 | T1728, T1729, T1732 | F017-T | `K6.group.*` (`group-approve`, `LD_RULE_INCOMPLETE`) |
| LD-FR90 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` |
| LD-FR91 | T1734, T1735, T1737, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` |
| LD-FR92 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` (không giá trị ô) |
| LD-FR125 | T1734, T1736, T1737, T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` |

### LD-AC → task → fixture → bằng chứng

| LD-AC | Task | Fixture | Bằng chứng |
| --- | --- | --- | --- |
| LD-AC50 | T1705, T1709, T1710, T1711 | F017-K, F012-S | `K4b.*`; `K2.*` không đổi |
| LD-AC71 | T1705, T1712, T1713, T1714 | F017-K, F012-S | `K8.trim.*`; hash nguồn |
| LD-AC51 | T1705, T1716, T1717, T1718, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` |
| LD-AC59 | T1705, T1716, T1718, T1719, T1720, T1735, T1738 | F017-K, F017-N | `K4b.*`, `K5.key.*`, `K8.unhandled.*` |
| LD-AC52 | T1716, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` |
| LD-AC53 | T1706, T1722, T1723, T1724, T1731, T1732 | F017-N | `K6.num.*` |
| LD-AC72 | T1706, T1722, T1723, T1732 | F017-N | `K6.num.*` (`number-style/*`) |
| LD-AC73 | T1706, T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` (`strippedUnits`, `unitColumn`) |
| LD-AC54 | T1706, T1725, T1726, T1731, T1732 | F017-T | `K6.text.*` |
| LD-AC55 | T1706, T1727, T1728, T1729, T1732 | F017-T | `K6.group.*` |
| LD-AC74 | T1706, T1729, T1730, T1732 | F017-T | `K6.group.*` (gộp nhóm chung) |
| LD-AC75 | T1706, T1729, T1730, T1732 | F017-T | `K6.group.*` (gộp tại chỗ, 230/180/201) |
| LD-AC76 | T1706, T1734, T1736, T1737, T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` |
| LD-AC56 | T1734, T1735, T1737, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` |
| LD-AC57 | T1732, T1738, T1743 | F017-K/N/T, F012-S | đếm lời gọi AI giả; hash nguồn |
| LD-AC58 | T1743, T1744, T1746 | F017-*, F012-S | `--through 10`; `--through 4 --scale large`; danh sách Excel thật `Blocked` |

### LD-D → task → fixture → bằng chứng

| LD-D | Task | Fixture | Bằng chứng |
| --- | --- | --- | --- |
| LD-D56 | T1716, T1717, T1718, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` |
| LD-D57 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` |
| LD-D58 | T1727, T1729, T1732 | F017-T | `K6.group.*` (`sameName`) |
| LD-D59 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` |
| LD-D60 | T1725, T1726, T1732 | F017-T | `K6.text.*` |
| LD-D61 | T1716, T1717, T1720 | F017-K | `K4b.*`, `K5.key.*` (`leadingZeros`) |
| LD-D62 | T1725, T1726, T1732 | F017-T | `K6.text.*` |
| LD-D63 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` |
| LD-D64 | T1722, T1723, T1732 | F017-N | `K6.num.*` (`number-style/*`) |
| LD-D65 | T1727, T1728, T1729, T1730, T1732 | F017-T | `K6.group.*` |
| LD-D66 | T1731, T1732, T1738 | F017-T, F017-N | `K6.text.*`, `K8.*` |
| LD-D67 | T1716, T1718, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` |
| LD-D68 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` |
| LD-D89 | T1709, T1710, T1712, T1713, T1714 | F017-K, F012-S | `K4b.*`, `K8.trim.*` |
| LD-D90 | T1729, T1730, T1732 | F017-T | `K6.group.*` |
| LD-D91 | T1734, T1736, T1737, T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` |

### LD-R (bất biến) → task → bằng chứng

| LD-R | Task | Bằng chứng |
| --- | --- | --- |
| LD-R20 | T1732, T1738, T1743 | đếm lời gọi adapter AI giả; gói gộp nhóm đúng dạng |
| LD-R21 | T1712, T1714, T1734, T1735, T1736, T1738 | hash nguồn; chỉ ghi trong thư mục đích/tạm |
| LD-R22 | T1709–T1714, T1732, T1738 | quy tắc đóng; ô chưa xử lý giữ nguyên; chỉ cắt đầu/cuối tự động theo LD-D89 |
| LD-R23 | T1716, T1722, T1727, T1729, T1732 | mọi quy tắc/áp nhiều bảng đều ở `proposed` tới khi duyệt sau xem trước |

### Kiểm tra ID

- Task: `T1701`–`T1746` liên tiếp, **46** task, không trùng, không hở; `T1747`–`T1760` để dành.
- LD-FR: 28 mã (`73–92`, `118–125`), mỗi mã có ít nhất một task; không có mã lạ ngoài spec 017.
- LD-AC: 16 mã (`50–59`, `71–76`), mỗi mã có ít nhất một task.
- LD-D: 16 mã (`56–68`, `89–91`), mỗi mã có ít nhất một task; LD-R: 4 mã (`20–23`).
- Không có task nào trùng ID hoặc thiếu đường dẫn file; task QA ghi rõ `tools/flow_check.py` hoặc `.artifacts/parallel-017-019/S3-QA.md`.

## Câu hỏi mở cho chủ dự án

1. **LD-FR123 — mặc định của "Thêm cột đơn vị"**: spec mục 4 (LD-FR123) và hợp đồng ghi "đánh dấu sẵn khi cột lẫn từ hai ký hiệu trở lên, để trống khi chỉ có một", nhưng spec mục 9 xếp đây là lựa chọn của người viết **chờ chủ dự án xác nhận**, và plan mục 2 ghi đây là điều kiện đầu vào **chưa đạt, chỉ chặn 017D**. Đề nghị chủ dự án xác nhận rõ: giữ mặc định "bật khi `mixedUnits`, tắt khi chỉ một ký hiệu", hay đổi quy tắc? Trong lúc chờ, T1722–T1733 không được bắt đầu.
2. **Số điểm chờ xác nhận ở spec mục 9**: đầu spec ghi "còn hai điểm chờ xác nhận (mục 9)" nhưng mục 9 liệt kê ba mục (LD-FR123 mặc định, LD-FR125 chi tiết file bảng tra, LD-FR124 phạm vi gộp tại chỗ). Đề nghị chủ dự án xác nhận cả ba trước 017D/017E; S1 không tự chọn.
3. **Điều kiện nền plan mục 2**: `--through 10` chưa được chạy lại trên HEAD đúng sau khi xử lý các sửa đổi chưa commit của chủ dự án (`large.py`, `large_flow.js`, `model.py`, `scan.py`, `tools/flow_check.py`). Cần chủ dự án quyết định commit hoặc bỏ các thay đổi đó và để S3 chạy lại `--through 10` trước khi mở 017B.

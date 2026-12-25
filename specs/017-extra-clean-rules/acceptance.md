# Sổ nghiệm thu — 017 · Quy tắc làm sạch bổ sung

> **25/12/2026 · PASS phạm vi tích hợp 017A–F theo xác nhận của chủ dự án.** Các kết quả đo, ca chưa chạy và điều kiện nghiệm thu thực tế bên dưới được giữ nguyên. [Trạng thái và lộ trình tiếp theo](../../docs/current/CURRENT_STATUS.md).

## Tích hợp 017 trên nền 019E · 21/12/2026

**Bản thử cho chủ dự án, chưa nghiệm thu chính thức.** Chủ dự án duyệt triển khai 017D–F, quyết định ở mục 3 và cả ba chi tiết tại mục 9, đồng thời cho phép tích hợp vào cây gốc trong lúc W02 tạm dừng. Quyết định này thay các điều kiện chờ ghi ngày 20/12 ở các mục lịch sử bên dưới. Giữ SS3 ngưng và không giao thêm cho SS2. Không thay CONTROL, bảng đo chính thức hoặc bộ kiểm gốc.

- HEAD khi tích hợp `c1a15e8d5a7e`. Nền 019E `4669559371b35053` lưu tại `.artifacts/parallel-017-019/019e-46695593`. Bản 017 mốc 01.2 `e815a0eef7e5d178` lưu riêng tại `017-01.2-e815a0ee` cùng cấp. W02 dừng sau 7 trường hợp hoàn chỉnh và cặp đầu MIX. Nếu chạy lại phải trỏ về đúng bản 019E và kiểm tra fingerprint. Không dùng 017 nối vào chuỗi đo này.
- Đã xử lý bảy vị trí chồng lấn trong `profile.py`, `notices.py`, `cards.py` và `clean.py`. Giữ sửa lỗi khoá ghép 019E. Đã tích hợp 16 tệp runtime so với cây gốc trước đó. `power_bi` và `power_bi_017` khớp 229 tệp, SHA-256 `554e61cb14cae9ec426bee5b05f8a2a1d1d9a04a12821a6474a030cdda5dcfbc`. Không commit hay push.
- T1701–T1721 dựa trên mốc kỹ thuật 01.2. P1-B dùng bộ đếm giá trị sau cắt mép, giữ phân biệt hoa thường. H05 tách quyết định dòng lặp theo bảng, nguồn và cột, đếm riêng mã trống và mã không khớp sau chuẩn hoá. Xem trước cảnh báo trùng phía một theo `casefold().rstrip()`. Bước 9 chặn quan hệ còn trùng. Quy tắc chữ bỏ thêm U+200B, U+FEFF và giữ U+200C, U+200D.
- T1722–T1733 dùng LD-FR123–124 đã duyệt. Kiểu viết số có thể đặt cho bộ file hoặc từng cột. Cột đơn vị mặc định bật từ hai ký hiệu, tên `<cột>_don_vi`. Gộp tại chỗ theo dấu, hoa thường, khoảng trắng. Gói AI chỉ có tên cột, số giá trị đại diện và danh sách giá trị kèm số dòng, giới hạn 200. Thử bằng bộ trả lời giả.
- T1734–T1739 ghi dòng chưa xử lý khi bật và luôn ghi bảng tra gộp nhóm đang dùng theo LD-FR125. Đối chiếu mã băm và số dòng trong `doi_chieu.json`, kiểm tra mã băm khi mở thư mục sạch. Hai loại file phụ không vào mô hình. T1740–T1744 đã nối giao diện và ghi danh sách thử trên Excel. T1745–T1746 chờ rà soát độc lập và thử thực tế.

[Đặc tả](spec.md) · [Kế hoạch](plan.md) · [Hợp đồng](contracts/workflow-io.md) · [Công việc](tasks.md)

### Bằng chứng phát triển

Dùng Python 3.13.5, Node 24, dữ liệu tổng hợp trong thư mục tạm. Đường dẫn dưới đây tính từ `.artifacts/parallel-017-019/codex017` trừ khi ghi khác. Bản kiểm phát triển giữ các phép so sánh cũ và bổ sung hợp đồng 017 riêng cho K5, K6, K8. Mã kiểm cũ tại gốc vẫn theo 013. Các số đếm thuộc từng lượt, không cộng gộp các ca trùng nhau.

1. Trước sửa, kiểm phát hiện `distinct=9999` ở mốc 10.000, quyết định nguồn mới thay mất nguồn cũ, thiếu cảnh báo và quy tắc chữ bỏ sót ký tự ẩn. HTTP trả 404 với `number-style/get`. Mô phỏng DOM thiếu bước 4b. Bộ kiểm cũ dùng hai tham số khi bọc `iter_rows`, bản kiểm mới chuyển tiếp cả `workbook` của 019. Đã điều chỉnh phép kiểm H05 theo quyết định mới, giữ khẳng định quyết định lượt A phải tồn tại sau khi bỏ quy tắc.
2. Hai lỗi phát hiện trong hồi quy đã được sửa và kiểm lại. Kiểm tính duy nhất của bảng tra phải trả `LD_LOOKUP_NOT_UNIQUE` trước khi xét trùng tên với quy tắc khác. Mở lại quy tắc với `params={}` phải đưa về đề xuất và làm kết quả ghi cũ hết hiệu lực. Bản thử trước khi sửa lỗi sau có 6 lỗi HTTP bước 9, K10 chưa chạy.
3. Từ gốc, `python -B .artifacts/parallel-017-019/codex017/runtime_smoke.py` nhập 177 mô-đun và kiểm `--help` cho CLI, webapp, coordinator, exit 0 trong 1,94 giây. `node --check pbip_assistant/excel_addin/large_flow.js` và `git diff --check` đạt. SHA-256 manifest khớp bản trong danh mục Excel.
4. `python -B verify_017.py` chạy 13 nhóm, tất cả trả mã 0. Bộ mới có 10 kiểm thử, hai hành trình HTTP cho kiểu số và xuất file, kiểm cả lỗi, thay đổi quy tắc và bảo toàn nguồn. Bộ kiểm kế thừa đạt 155 ca unit, 89 HTTP, 63 tác vụ, 7 quyết định, 34 đồng thời, 4 đóng phiên, 14 ma trận và 22 dữ liệu lớn tổng hợp. Mô phỏng DOM 017 và 14 ca giao diện thư mục đều đạt. Thời gian từng nhóm và kết quả ở `verify.log` và `verify0.log` đến `verify12.log`.
5. Từ gốc, đặt `$env:FLOW_CHECK_TREE=(Get-Location).Path` rồi chạy `python -B -u .artifacts/parallel-017-019/codex017/tools/check_017_flow.py --through 10` trên bản tích hợp. Kết quả `through=10 pass=1421 fail=0 not_run=3 elapsed=375.365s`, mã thoát 2 do ba ca cần Excel thật là `K4.excel.sheet_label`, `K4.excel.custom_property`, `K4.excel.table_created`. Kiểm nguồn không đổi và dọn thư mục tạm đạt. Xem `flow5.log`.

**Chưa chạy** Excel Desktop, Codex thật, Power BI Desktop thật, bộ đo thời gian chính thức và `--through 4 --scale large` trên bản 017. Không kết luận tiêu chí hiệu năng F012-L. Kiểm bằng mô phỏng không thay cho xác nhận trên Excel. Bộ CSV mẫu và hướng dẫn tại [Thử 017](../../.artifacts/parallel-017-019/demo-017/THU-017.md).

## Phạm vi và nguyên tắc ghi sổ

- Sổ này chỉ ghi việc đã có bằng chứng. `READY` chỉ có nghĩa đã chuẩn bị hồ sơ; `PASS` chỉ khi S3 đã chạy và ghi output; kiểm thử chưa chạy là `NOT RUN`, phụ thuộc bên ngoài là `BLOCKED`. Không suy diễn từ mô phỏng sang Excel thật/Power BI Desktop thật.
- S1 giữ sổ này và cập nhật từ báo cáo của S3; S3 giữ `tools/flow_check.py`, công cụ đo và `.artifacts/parallel-017-019/S3-QA.md`. S1 không chạy `flow_check`, benchmark, fixture lớn hay kiểm Excel.
- Mọi thay đổi runtime chỉ thực hiện khi `CONTROL.md` cấp đúng `RUN`, đúng chặng, đúng fingerprint, `RUNTIME_WRITER = S1`, S2 không đang sửa, không `STATE = MEASURING`, và đã có bằng chứng kiểm trước code của S3.
- Không ghi giá trị ô thật, token, đường dẫn cá nhân hay nội dung workbook vào sổ; chỉ dùng dữ liệu tổng hợp và đường dẫn tương đối trong repo.

## Mốc bắt đầu (2026-12-20)

- HEAD: `c1a15e8d5a7e0f895e9f242583bdac1dda1a83c6` (`c1a15e8`), nhánh `feature/011-business-decision-cards`, một worktree.
- Working tree có thay đổi chưa commit của chủ dự án; không đồng bộ về HEAD, không stash/reset/checkout:
  - Sửa đang có: `pbip_assistant/coordinator/endpoints/large.py`, `pbip_assistant/excel_addin/large_flow.js`, `pbip_assistant/sources/stream/model.py`, `pbip_assistant/sources/stream/scan.py`, `tools/flow_check.py`.
  - Hồ sơ chưa track: `specs/017-extra-clean-rules/`, `specs/019-large-data-input-performance/`.
  - Các file đã xoá staged và sửa khác của chủ dự án (gồm `AGENTS.md`, `README.md`, `docs/current/*`, `pbip_assistant/coordinator/server.py`, `pbip_assistant/sources/stream/*`, `taskpane*`) được giữ nguyên.
- `CONTROL.md` lúc khởi động: `RUN = R019-20261220-01`, `PHASE = 019A`, `STATE = PREPARING`, `RUNTIME_WRITER = NONE`, `QA_WRITER = S3`, `ALLOWED = S1 hồ sơ 017 · S2 báo cáo chỉ đọc · S3 T1901–T1906`. S1 chỉ được làm hồ sơ.
- `.specify/feature.json` vẫn trỏ `specs/015-single-folder-flow`; S1 chỉ dùng biến môi trường trong tiến trình (`SPECIFY_FEATURE=017-extra-clean-rules`, `SPECIFY_FEATURE_DIRECTORY=specs/017-extra-clean-rules`, `SPECIFY_FEATURE_NO_PERSIST=1`) khi chạy `setup-tasks.ps1 -Json` và đã xác nhận `FEATURE_DIR = specs/017-extra-clean-rules`, `AVAILABLE_DOCS = ["contracts/"]`.
- Baseline `py -B tools/flow_check.py --through 10` trên cây hiện tại: **NOT RUN bởi S1** (chỉ S3 chạy; giao T1702). Chưa có số pass/fail/not_run để ghi.

## Điều kiện đầu vào ban đầu theo plan mục 2

| Điều kiện | Trạng thái | Bằng chứng / điểm chặn |
| --- | --- | --- |
| 015 đã `ACCEPT` (VERDICT-015C-r1, HEAD `c1a15e8`) và chủ dự án duyệt 2026-12-20 | ĐẠT (theo plan mục 2) | Plan 017 mục 2; chưa có tài liệu mới ghi đè |
| `py -B tools/flow_check.py --through 10` không `FAIL` trên HEAD lúc bắt đầu | CHƯA ĐẠT | Chưa chạy lại trên HEAD đúng; còn 5 file sửa chưa commit của chủ dự án (`large.py`, `large_flow.js`, `model.py`, `scan.py`, `tools/flow_check.py`). Giao T1702/T1703 |
| Chủ dự án xác nhận mặc định "Thêm cột đơn vị" (LD-FR123) | CHƯA ĐẠT — chỉ chặn 017D | Spec mục 4 (LD-FR123) và hợp đồng ghi một quy tắc; spec mục 9 xếp là lựa chọn người viết chờ xác nhận; plan mục 2 ghi điều kiện này chưa đạt. Không tự chọn |
| Không chạy song song 016/014F (cùng sửa `tools/flow_check.py`, `large_flow.js`) | ĐẠT trong phạm vi phiên này | `CONTROL.md` `PHASE = 019A`, `RUNTIME_WRITER = NONE` |

## Bảng tiến độ task

| Task | Nội dung ngắn | Chặng | Trạng thái |
| --- | --- | --- | --- |
| T1701 | Tạo sổ bằng chứng `acceptance.md` | 017A | Đã ghi hồ sơ phát triển |
| T1702 | Baseline `--through 10` (S3) | 017A | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1703 | Đối chiếu điều kiện đầu vào plan mục 2 | 017A | Đã ghi hồ sơ phát triển |
| T1704 | Nghiên cứu R1–R9 | 017A | Một phần, chờ kiểm thực tế và dữ liệu lớn |
| T1705 | Fixture F017-K + oracle (S3) | 017A | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1706 | Fixture F017-N/F017-T + oracle (S3) | 017A | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1707 | Đếm R6/R9 trên fixture cũ (S3) | 017A | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1708 | Chốt chặng 017A | 017A | Đã ghi hồ sơ phát triển |
| T1709 | Kiểm `K4b.*` trước code (S3) | 017B | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1710 | Số đo lượt A (`notices.py`, `profile.py`, `model.py`) | 017B | Đã tích hợp, chờ nghiệm thu |
| T1711 | Chạy `K4b.*`/`K2.*` (S3) | 017B | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1712 | Kiểm `K8.trim.*` trước code (S3) | 017B | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1713 | Cắt đầu/cuối lượt C (`clean.py`) | 017B | Đã tích hợp, chờ nghiệm thu |
| T1714 | Chạy `K8.trim.*` + hồi quy (S3) | 017B | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1715 | Ghi sổ 017B | 017B | Đã ghi hồ sơ phát triển |
| T1716 | Kiểm bước 4b/`K5.key.*` trước code (S3) | 017C | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1717 | `key_normalise` trong `rules.py` | 017C | Đã tích hợp, chờ nghiệm thu |
| T1718 | `keys.py` + route `keys/*` | 017C | Đã tích hợp, chờ nghiệm thu |
| T1719 | Lượt B áp quy tắc khoá (`cards.py`) | 017C | Đã tích hợp, chờ nghiệm thu |
| T1720 | Chạy `K4b.*`/`K5.key.*` + hồi quy (S3) | 017C | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1721 | Ghi sổ 017C | 017C | Đã ghi hồ sơ phát triển |
| T1722 | Kiểm `K6.num.*` trước code (S3) | 017D | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1723 | `number-style/*` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1724 | `number_normalise` trong `rules.py` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1725 | `text_clean` trong `rules.py` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1726 | Kiểm `K6.text.*` trước code (S3) | 017D | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1727 | `sameName` cho `rules/propose`/`rules/list` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1728 | `group-apply`/`group-approve`/`scope` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1729 | Kiểm `K6.group.*` trước code (S3) | 017D | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1730 | Gộp tại chỗ + gộp nhóm chung (`grouping.py`, `large_clean.py`) | 017D | Đã tích hợp, chờ nghiệm thu |
| T1731 | Nối loại mới và thứ tự LD-D66 vào `clean.py` | 017D | Đã tích hợp, chờ nghiệm thu |
| T1732 | Chạy `K6.num/text/group.*` + hồi quy (S3) | 017D | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1733 | Ghi sổ 017D | 017D | Đã ghi hồ sơ phát triển |
| T1734 | Kiểm `K8/K9.unhandled/lookup` trước code (S3) | 017E | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1735 | `writeUnhandled` + file `chua_xu_ly_<bảng>.csv` | 017E | Đã tích hợp, chờ nghiệm thu |
| T1736 | File `bang_tra_<cột>.csv` | 017E | Đã tích hợp, chờ nghiệm thu |
| T1737 | `clean_input.load_folder` bỏ qua file chưa xử lý/bảng tra | 017E | Đã tích hợp, chờ nghiệm thu |
| T1738 | Chạy `K8.trim/unhandled/lookup`, `K9.*` + hồi quy (S3) | 017E | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1739 | Ghi sổ 017E | 017E | Đã ghi hồ sơ phát triển |
| T1740 | Task pane `large_flow.js` | 017F | Đã tích hợp, chờ nghiệm thu |
| T1741 | Mô phỏng giao diện (S3) | 017F | Xem bằng chứng phát triển, chưa xác nhận QA độc lập toàn bộ |
| T1742 | Cập nhật tài liệu | 017F | Đã ghi hồ sơ phát triển |
| T1743 | Lượt kiểm cuối `--through 10` + `--scale large` (S3) | 017F | Xem hồi quy phát triển ở đầu sổ, chưa đo lớn chính thức |
| T1744 | Danh sách kiểm tay Excel thật | 017F | Đã ghi hồ sơ phát triển |
| T1745 | Rà độc lập ma trận/bằng chứng (S3) | 017F | Chờ rà soát và nghiệm thu |
| T1746 | Chốt sổ và báo cáo | 017F | Chờ rà soát và nghiệm thu |

## Ma trận bao phủ ban đầu trước khi tích hợp

### LD-FR

| LD-FR | Task | Fixture | Bằng chứng dự kiến | Trạng thái |
| --- | --- | --- | --- | --- |
| LD-FR73 | T1705, T1709–T1711 | F017-K, F012-S | `K4b.*` | NOT RUN |
| LD-FR74 | T1706, T1709–T1711 | F017-T, F012-S | `K4b.*` | NOT RUN |
| LD-FR118 | T1705, T1709–T1711 | F017-K, F012-S | `K4b.*`, `K8.trim.*` | NOT RUN |
| LD-FR75 | T1709, T1711 | F012-S | `K2.*` không đổi | NOT RUN |
| LD-FR76 | T1716, T1718 | F017-K | `K4b.*` | NOT RUN |
| LD-FR77 | T1716–T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-FR78 | T1716, T1718, T1720 | F017-K | `K4b.*` | NOT RUN |
| LD-FR79 | T1716, T1718–T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-FR80 | T1716, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-FR81 | T1716, T1719, T1720 | F017-K | `K4b.*` | NOT RUN |
| LD-FR119 | T1722, T1723, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-FR82 | T1722, T1724, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-FR83 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*`, `K8.*` | BLOCKED — LD-FR123 |
| LD-FR120 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-FR123 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — chờ quyết định mặc định |
| LD-FR84 | T1722, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-FR85 | T1725, T1726, T1731, T1732 | F017-T | `K6.text.*` | NOT RUN |
| LD-FR86 | T1725, T1726, T1732 | F017-T | `K6.text.*` | NOT RUN |
| LD-FR87 | T1727, T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR121 | T1727–T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR122 | T1729, T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR124 | T1729, T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR88 | T1728, T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR89 | T1728, T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-FR90 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` | NOT RUN |
| LD-FR91 | T1734, T1735, T1737, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` | NOT RUN |
| LD-FR92 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` | NOT RUN |
| LD-FR125 | T1734, T1736–T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` | NOT RUN |

### LD-AC

| LD-AC | Task | Fixture | Bằng chứng dự kiến | Trạng thái |
| --- | --- | --- | --- | --- |
| LD-AC50 | T1705, T1709–T1711 | F017-K, F012-S | `K4b.*`, `K2.*` | NOT RUN |
| LD-AC71 | T1705, T1712–T1714 | F017-K, F012-S | `K8.trim.*` | NOT RUN |
| LD-AC51 | T1705, T1716–T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-AC59 | T1705, T1716, T1718–T1720, T1735, T1738 | F017-K, F017-N | `K4b.*`, `K5.key.*`, `K8.unhandled.*` | NOT RUN |
| LD-AC52 | T1716, T1719, T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-AC53 | T1706, T1722–T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-AC72 | T1706, T1722, T1723, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-AC73 | T1706, T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-AC54 | T1706, T1725, T1726, T1731, T1732 | F017-T | `K6.text.*` | NOT RUN |
| LD-AC55 | T1706, T1727–T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-AC74 | T1706, T1729, T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-AC75 | T1706, T1729, T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-AC76 | T1706, T1734, T1736–T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` | NOT RUN |
| LD-AC56 | T1734, T1735, T1737, T1738 | F017-N, F017-K | `K8.unhandled.*`, `K9.unhandled.*` | NOT RUN |
| LD-AC57 | T1732, T1738, T1743 | F017-*, F012-S | đếm lời gọi AI giả; hash nguồn | NOT RUN |
| LD-AC58 | T1743, T1744, T1746 | F017-*, F012-S | `--through 10`; `--scale large`; Excel thật `Blocked` | NOT RUN |

### LD-D và LD-R

| Mã | Task | Fixture | Bằng chứng dự kiến | Trạng thái |
| --- | --- | --- | --- | --- |
| LD-D56 | T1716–T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-D57 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-D58 | T1727, T1729, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-D59 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` | NOT RUN |
| LD-D60 | T1725, T1726, T1732 | F017-T | `K6.text.*` | NOT RUN |
| LD-D61 | T1716, T1717, T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-D62 | T1725, T1726, T1732 | F017-T | `K6.text.*` | NOT RUN |
| LD-D63 | T1722, T1724, T1731, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-D64 | T1722, T1723, T1732 | F017-N | `K6.num.*` | BLOCKED — LD-FR123 |
| LD-D65 | T1727–T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-D66 | T1731, T1732, T1738 | F017-T, F017-N | `K6.text.*`, `K8.*` | NOT RUN |
| LD-D67 | T1716, T1718–T1720 | F017-K | `K4b.*`, `K5.key.*` | NOT RUN |
| LD-D68 | T1734, T1735, T1738 | F017-N, F017-K | `K8.unhandled.*` | NOT RUN |
| LD-D89 | T1709, T1710, T1712–T1714 | F017-K, F012-S | `K4b.*`, `K8.trim.*` | NOT RUN |
| LD-D90 | T1729, T1730, T1732 | F017-T | `K6.group.*` | NOT RUN |
| LD-D91 | T1734, T1736–T1738 | F017-T | `K8.lookup.*`, `K9.lookup.*` | NOT RUN |
| LD-R20 | T1732, T1738, T1743 | F017-* | đếm lời gọi AI giả; dạng gói | NOT RUN |
| LD-R21 | T1712, T1714, T1734–T1736, T1738 | F017-* | hash nguồn; phạm vi ghi | NOT RUN |
| LD-R22 | T1709–T1714, T1732, T1738 | F017-*, F012-S | quy tắc đóng; cắt đầu/cuối tự động | NOT RUN |
| LD-R23 | T1716, T1722, T1727, T1729, T1732 | F017-* | quy tắc ở `proposed` tới khi duyệt | NOT RUN |

## Điều kiện bắt đầu và dừng từng chặng

| Chặng | Bắt đầu | Dừng |
| --- | --- | --- |
| 017A | 015 `ACCEPT`; `CONTROL.md` có `RUN`, S1 được làm hồ sơ | Chưa có baseline `--through 10` hoặc diff chưa commit chưa được xử lý → chỉ `READY` hồ sơ; thiếu dữ kiện R6/R9 → ghi `NOT RUN`, không đoán |
| 017B | 017A đạt; plan mục 2 đạt; CONTROL cấp `017B`, `RUNTIME_WRITER = S1`; S2 không sửa; không `MEASURING`; S3 đã ghi `FAIL` cho T1709, T1712 | Số đo cũ đổi trên `F012-S`; `K2.*` FAIL; `F012-L` quá 10%; file sạch 013 khác ngoài ô dư khoảng trắng |
| 017C | 017B đạt; CONTROL cấp `017C`, `RUNTIME_WRITER = S1`; S2 không sửa; không `MEASURING`; S3 đã ghi `FAIL` cho T1716 | `matchRate` cũ đổi ngoài trường mới; bỏ qua quyết định dòng lặp; quy tắc áp lệch hai phía |
| 017D | 017B đạt; 017C đạt (nối tiếp vì cùng sửa `rules.py`); CONTROL cấp `017D`; S2 không sửa; không `MEASURING`; S3 đã ghi `FAIL` cho T1722, T1726, T1729; chủ dự án xác nhận LD-FR123 (và các điểm chờ ở spec mục 9) | **Chưa có quyết định LD-FR123 → chặn 017D**; có AI ngoài `grouping/*`; gói gộp nhóm đổi khi vắng `tables`/không biến thể; quá 200 sau gộp không bị từ chối; tên cột đơn vị trùng không trả `LD_RULE_INCOMPLETE` |
| 017E | 017C và 017D đạt; CONTROL cấp `017E`; S2 không sửa; không `MEASURING`; S3 đã ghi `FAIL` cho T1734 | Ghi file ngoài thư mục đích/tạm; lỗi/huỷ để lại file; `check` ghi file; lộ giá trị ô; bước 9 tạo bảng/đọc nội dung; nguồn đổi byte |
| 017F | 017E đạt; CONTROL cấp `017F`; S2 không sửa; không `MEASURING`; S3 chạy được lượt cuối; tài liệu tách được khỏi phần chủ dự án đang sửa | Cần sửa file ngoài danh sách được cấp; tài liệu ghi đạt chưa có bằng chứng; ghi đạt Excel thật khi chưa chạy; dùng `innerHTML` hoặc ghi giá trị/token ra console |

## Danh sách chặn tại thời điểm lập kế hoạch

1. **BLOCKED — điều kiện nền plan mục 2**: chưa có baseline `py -B tools/flow_check.py --through 10` trên HEAD đúng sau khi chủ dự án xử lý 5 file sửa chưa commit (`pbip_assistant/coordinator/endpoints/large.py`, `pbip_assistant/excel_addin/large_flow.js`, `pbip_assistant/sources/stream/model.py`, `pbip_assistant/sources/stream/scan.py`, `tools/flow_check.py`). Cần chủ dự án quyết định commit hoặc bỏ và để S3 chạy lại trước 017B.
2. **BLOCKED — LD-FR123 (chỉ chặn 017D)**: mâu thuẫn trạng thái quyết định. Spec mục 4 (LD-FR123) và hợp đồng ghi "đánh dấu sẵn khi cột có từ hai ký hiệu trở lên, để trống khi chỉ có một"; spec mục 9 xếp đây là lựa chọn của người viết **chờ chủ dự án xác nhận**; plan mục 2 ghi điều kiện này **chưa đạt, chỉ chặn 017D**. S1 không tự chọn; câu hỏi đã chuyển trong `tasks.md` và `.artifacts/parallel-017-019/S1-017.md`.
3. **Cần xác nhận — số điểm chờ ở spec mục 9**: đầu spec ghi "còn hai điểm chờ xác nhận (mục 9)" nhưng mục 9 liệt kê ba mục: LD-FR123 mặc định, LD-FR125 chi tiết file bảng tra, LD-FR124 phạm vi gộp tại chỗ. Đề nghị chủ dự án xác nhận cả ba trước 017D/017E.
4. **Chưa có `S3-QA.md`/`S2-019.md` tại thời điểm S1 lập hồ sơ**: chỉ có `CONTROL.md`; S1 không đọc tin nhắn cũ hay thời gian chờ làm quyền sửa.
5. **Chưa có bằng chứng nào cho `F017-*` hoặc các K mới**: mọi mục runtime để `NOT RUN`/`BLOCKED`; `F012-L` không do S1 chạy.

## Nghiên cứu R1–R9 (trạng thái đầu)

| Mã | Câu hỏi (plan mục 4) | Cách trả lời | Trạng thái | Quyết định tạm / ảnh hưởng |
| --- | --- | --- | --- | --- |
| R1 | Power BI so chuỗi khoá thế nào (khoảng trắng, hoa/thường) khi nối quan hệ | Tài liệu chính thức Microsoft; MCP giả không đủ; Desktop thật `Blocked` cho 014F | Một phần — chờ tài liệu Microsoft; phần Desktop `Blocked` | LD-D89 bỏ ảnh hưởng dấu cách cuối; còn câu phân biệt hoa/thường. Nếu không phân biệt, 017A ghi lại và đề nghị chủ dự án quyết cảnh báo bước 4b |
| R2 | Đo "sẽ khớp" mà không giữ thêm tập giá trị lớn | Đọc `pbip_assistant/sources/stream/model.py` (`_count_matches`, `_target_keys`), `profile.py` (`value_index`, `ColumnAccumulator`); đề xuất bảng phụ SQLite tạm cho cột đích của quan hệ | Đã rà code (chỉ đọc); đo bộ nhớ trên `F012-L` giao S3 khi được phép | Một bảng phụ mỗi phép chuẩn hoá (mặc định; mặc định + bỏ số 0); không giữ tập giá trị lớn trong RAM |
| R3 | Lượt C tạo dòng lặp mới trên khoá đã chuẩn hoá mà không thêm lượt đọc | Đọc `cards.py` (`pass_b`, `_FirstKeyRows`), `clean.py`, `rules.py` (`check_lookup_unique`) | Đã rà code; thiết kế theo plan | Bước 4b tính bằng lượt đọc nhẹ cột khoá phía "một" trước lượt B |
| R4 | Tái dùng mã chuyển số của 009A/010 hay viết mới | Đọc `pbip_assistant/sources/assistant_cells.py` (`number_text_kind`, `number_evidence`) và phần `powerquery`/`excel` liên quan | Đã rà code liên quan; cần chốt khi làm T1724 | `number_text_kind`/`number_evidence` chỉ phân loại bằng chứng, chưa phải hàm chuyển số theo dấu phân cách; nếu không có hàm thuần phù hợp thì viết trong `rules.py` theo cùng quy tắc |
| R5 | So tên cột "trùng tên" | Đọc `pbip_assistant/sources/stream/library.py` (`_rule_column` dùng `spelling_key`) | Đã trả lời | Dùng đúng `library._rule_column` |
| R6 | Phép cắt đầu/cuối của lượt A cắt ký tự nào; fixture cũ có ô nào bị cắt không | Đọc `profile.py` (`add_row`: `cell.strip()`), `cards.py`, `clean.py`; S3 đếm trên `F012-S`, `F013-X`, `F012-L` (T1707) | Đã rà code; số đếm fixture `NOT RUN` (chờ S3) | Lượt C dùng chung hàm với lượt A (`str.strip()`); nếu fixture cũ có ô bị cắt, khẳng định K8 đổi thành "chỉ khác ở các ô đó", ghi danh sách vào sổ |
| R7 | Dấu ngăn cột CSV có sẵn trong kết quả lượt A không | Đọc `reader.py` (`detect_reading`, `_csv`, trả `delimiter`), `scan.py` | Đã rà code; cần chốt cách đưa vào `number-style/get` | `detect_reading` trả `delimiter` cho từng file; nếu không có sẵn trong kết quả lượt A thì thêm trường nội bộ, không đổi `scan/result` cũ |
| R8 | Lệnh gộp nhóm 013 lấy `counts` từ đâu; cộng nhiều bảng ở đâu mà không đổi `build_package`/`check_response` | Đọc `grouping.py` (`build_package`, `check_response`), `large_clean.py` (`_post_grouping_disclosure`, `_post_grouping_propose`, `_column_counts`) | Đã rà code | Cộng `counts` trong `large_clean.py` trước khi gọi `build_package`; `grouping.py` không đổi; vắng `tables` thì gói giống hệt từng byte (K6.group) |
| R9 | Cột dùng ở K6 hiện có (`F013-X`) có biến thể cách viết theo `spelling_key` không | S3 chạy phép tương đương `spelling_key` bằng code QA trên cột đó (T1707) | NOT RUN — chờ S3 | Không biến thể: K6 cũ giữ nguyên từng byte; có biến thể: ghi số trước/sau và sửa khẳng định K6 thành commit riêng trước khi đổi code |

## Bằng chứng theo chặng

### 017A — hồ sơ và chuẩn bị

- **T1701 (2026-12-20)**: tạo `specs/017-extra-clean-rules/tasks.md`, `specs/017-extra-clean-rules/acceptance.md` và `.artifacts/parallel-017-019/S1-017.md`. Không sửa mã runtime, spec, plan, hợp đồng, `.specify/feature.json`.
- **Xác nhận Spec Kit**: chạy `setup-tasks.ps1 -Json` với biến môi trường trong tiến trình; `FEATURE_DIR = specs/017-extra-clean-rules`, `AVAILABLE_DOCS = ["contracts/"]`, template `.specify/templates/tasks-template.md`; mã thoát 0; `.specify/feature.json` giữ nguyên `specs/015-single-folder-flow`.
- **Chưa chạy**: `flow_check` (chỉ S3); không có kết quả PASS/FAIL nào cho 017.
- **Bằng chứng S3 cần cung cấp cho 017A**: baseline T1702, fixture T1705/T1706, số đếm R6/R9 T1707.

### 017B–017F

Chưa có bằng chứng; mọi mục `NOT RUN`/`BLOCKED` cho tới khi có báo cáo S3 và `CONTROL.md` mở chặng.

## Danh sách kiểm tay trên Excel thật (chủ dự án chạy)

**Chưa chạy Excel thật.** Chủ dự án sẽ tự kiểm tra trên bản tích hợp.

- [ ] Bước 4b hiện đề xuất chuẩn hoá khoá, xem trước trước/sau và cảnh báo lặp; duyệt được; lượt B báo tỷ lệ khớp sau chuẩn hoá.
- [ ] Cài đặt kiểu viết số hiện bằng chứng và đổi được; cột xung đột duyệt được sau khi chọn cài đặt.
- [ ] Quy tắc chuẩn hoá số bỏ ký hiệu tiền tệ/đơn vị đúng; tuỳ chọn "Thêm cột đơn vị" hoạt động; cảnh báo lẫn đơn vị hiển thị.
- [ ] Làm sạch chữ đổi đúng khoảng trắng đặc biệt/ký tự điều khiển, giữ hoa/thường và dấu tiếng Việt.
- [ ] Áp nhiều bảng: xem 3 ví dụ từng bảng, sửa `Khác`, giữ nguyên bảng; xoá/sửa hỏi phạm vi; duyệt nhóm.
- [ ] Gộp nhóm AI chung cho cột trùng tên: công bố gói và số giá trị gộp tại chỗ; một lần bấm; bảng duyệt có nguồn; sửa/tách dòng; bảng tra chung.
- [ ] Tuỳ chọn "Ghi file dòng chưa xử lý": file có đúng cột, màn kết quả chỉ hiện tên + số dòng; tắt thì không có file.
- [ ] File bảng tra trong thư mục đích; bước 9 không nạp file dòng chưa xử lý/bảng tra vào mô hình.
- [ ] Không màn nào ghi giá trị ô của file chưa xử lý/bảng tra ra HTTP hoặc console.

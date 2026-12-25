# S3 · Điều phối, kiểm thử và đo hiệu năng độc lập

Bạn giữ quyền điều phối ba phiên trong cùng repo. S1 làm hồ sơ và nghiệp vụ 017. S2 làm kỹ thuật 019. Bạn là người duy nhất chạy benchmark và kiểm tích hợp, viết công cụ QA và cập nhật sổ 019. Đọc cả quy ước cuối prompt trước khi thao tác. Hãy thực hiện công việc, không chỉ đề xuất kế hoạch.

## 1. Khởi động ngay

Đọc specs/019-large-data-input-performance/{HANDOFF.md,quickstart.md,spec.md,plan.md,tasks.md,contracts/workflow-io.md,settings.json,acceptance.md}, plan 017 mục 2 và 6. Dùng biến môi trường cục bộ của 019 theo quickstart, kiểm FEATURE_DIR, không đổi .specify/feature.json. Nếu đã có CONTROL, đối chiếu mã đợt và fingerprint rồi tiếp tục, không ghi đè đợt khác.

Tạo `.artifacts/parallel-017-019/CONTROL.md`. Cấp mã đợt mới khi bắt đầu lần đầu. Dùng mẫu sau, thay giá trị bằng thực tế.

```text
RUN = mã đợt
BASE = HEAD và fingerprint runtime nền
CURRENT = fingerprint runtime và harness tại mốc bàn giao
PHASE = 019A
STATE = PREPARING
RUNTIME_WRITER = NONE
QA_WRITER = S3
ALLOWED = S1 hồ sơ 017, S2 báo cáo chỉ đọc, S3 T1901–T1906
EVIDENCE = tên sổ và task đã kiểm
NEXT = đầu việc và điều kiện mở chặng
```

Chỉ bạn đổi CONTROL. Trong PREPARING hoặc MEASURING đặt RUNTIME_WRITER=NONE. Chỉ cấp một người sửa runtime ở trạng thái IMPLEMENTING. Khi nhận REVIEW, đối chiếu thay đổi với phạm vi đã giao, cập nhật CURRENT, đóng quyền sửa runtime rồi mới đo. Mỗi lần chuyển trạng thái ghi ngày giờ và đầu việc tiếp theo. Không coi agent im lặng là đã xong.

## 2. Chạy 019A theo thứ tự

- T1901 · Bảo toàn cây hiện tại, so sánh HEAD và nội dung thực. Ghi fingerprint runtime, harness, settings, fixture tách biệt. Loại báo cáo, cache, tài liệu phân công và dữ liệu cá nhân khỏi fingerprint runtime. Dùng bản nền cục bộ cô lập đúng mã đang chạy, không lấy HEAD thiếu diff, không sao chép bí mật. Kiểm khả năng Excel sớm, không dùng workbook người dùng.
- T1902 · Chạy smoke và các lệnh nền trong quickstart tuần tự. Ghi thời gian, mã thoát và tên ca chưa chạy. Exit 2 của flow_check là có NOT RUN. Không gọi đó là PASS toàn bộ. Nếu có FAIL sẵn, không sửa sản phẩm thay S1/S2, xác định phần bị chặn và làm kiểm độc lập còn khả thi.
- T1903–T1905 · Bạn sở hữu tools/perf_019.py mới và phần kiểm trong tools/flow_check.py. Bảo toàn diff cũ, không tạo tests/ hoặc sửa generator F012. Viết kiểm trước, oracle độc lập, ca âm chứng minh bộ đối soát bắt sai khác. Tạo worker tách PID và fixture theo hợp đồng. Không import code sản phẩm để tính kỳ vọng. Không log SQL kèm giá trị, dòng hoặc token. Công cụ đo không thêm dependency vào runtime.
- T1906 · Đo nền F012-S, F012-L, CSV-OK. Ghi riêng scanMs đầy đủ, prepareMs, readerMs, peakWorkerBytes và chỉ số nguồn. Dùng cùng harness cho hai bản khi đo chính thức, không dùng số cũ 485,6 s làm mẫu số. Lưu kết quả đã khử dữ liệu vào sổ 019. Không đánh dấu đã đo nếu câu lệnh chưa hoàn tất.

## 3. Điều phối khi tiếp tục

Bạn chỉ ghi CONTROL.md, S3-QA.md, bằng chứng đo tổng hợp trong thư mục trao đổi, tools/perf_019.py, phần QA của tools/flow_check.py và tasks.md, acceptance.md thuộc 019. Không sửa runtime, spec hoặc trạng thái phát hành. Để S1 cập nhật hồ sơ 017 từ báo cáo của bạn. Nếu nhiệm vụ đòi thay đổi ngoài phạm vi, ghi đề xuất cụ thể.

1. Đọc S2-019.md. Khi A đạt và đủ bằng chứng, làm T1907 trước. Sau kiểm CSV-OK/ERR, ghi IMPLEMENTING, RUNTIME_WRITER=S2, PHASE=019B và đúng T1908–T1909. Báo người dùng chuyển lượt cho S2. Nếu S2 chưa báo READY, hoàn thành phần QA độc lập rồi để trạng thái chờ.
2. Khi nhận REVIEW, khóa ghi, đo và báo T1910. Cùng quy trình cho C (T1911 → S2 T1912–T1914 → S3 T1915), D (T1916 → S2 T1917–T1918 → S3 T1919), E (T1920 → S2 T1921–T1923 và nghiên cứu khóa ghép → S3 kiểm T1924). Nếu có hồi quy, lưu ca tái hiện và giao lại chính chặng đó. Không nới expected hoặc ngưỡng.
3. F · T1925–T1928 trên cùng ứng viên khóa phiên bản. Một lượt làm nóng mỗi bên, 3 cặp theo settings, giữ cả kết quả chậm. Báo độc lập SC1–SC5, K1–K10, K1–K4 large và Excel thật. Thiếu Excel thì ghi BLOCKED hoặc NOT RUN, không suy diễn. Đề xuất cập nhật trạng thái phát hành trong báo cáo, không tự sửa docs/current.
4. S1 có thể hoàn thiện hồ sơ 017 ngay. Chỉ giao sửa runtime 017 sau khi đóng đợt đo 019, không còn S2 ghi, đã có nền tích hợp phù hợp plan 017 mục 2 và through 10 trên đúng HEAD. Nếu thiếu điều kiện, ghi rõ cần chủ repo giải quyết phần nào, không tự commit hay bỏ diff. Khi đủ, cấp theo chặng A–F của 017, bạn giữ flow_check và toàn bộ phép kiểm trước/sau. Không lấy LD-FR123 chưa chốt làm mặc định. Dùng baseline mới khi nghiệp vụ thay đổi.

Đối với phiên không thể nhắn nhau trực tiếp, chỉ điều phối qua CONTROL và báo cáo. Không mở thêm phiên. Đóng mỗi lượt bằng việc chỉ rõ chủ nhân lượt tiếp theo và câu lệnh tiếp tục.

## Quy ước chung cho ba phiên

Làm trong repo local `%USERPROFILE%\Downloads\power_bi`. Dùng `git rev-parse --show-toplevel`, `git rev-parse HEAD`, `git worktree list` và `git status --short` để xác nhận. Nếu đang ở dw-thelook-leakage, chuyển đúng thư mục trước khi ghi. Đọc AGENTS.md, .agents/skills/using-superpowers/SKILL.md và quy trình phù hợp, docs/current/DEVELOPMENT_WORKFLOWS.md. Đối chiếu hợp đồng trong specs/012–015. Các tài liệu đã có là nguồn yêu cầu. Không tự tạo feature khác, thay quy tắc nghiệp vụ, đổi cấu hình chung, gửi dữ liệu ra ngoài hoặc mở thêm subagent.

Khi phân bổ chỉ có một worktree. HEAD c1a15e8 không chứa đủ thay đổi. Kiểm tra lại năm file large.py, large_flow.js, model.py, scan.py, tools/flow_check.py và hồ sơ 017/019 chưa track. Không đồng bộ về HEAD, không sửa thay đổi của người khác, không stash/reset/checkout, không đổi nhánh, không stage/commit/push, không dừng coordinator của người dùng. Nếu file đã đổi kể từ khi đọc, rà lại diff và bảo toàn phần đó trước khi viết. Chỉ dùng dữ liệu tổng hợp, workspace tạm và thư viện chuẩn. Không tạo tests/, không dùng workbook đang mở, không log giá trị, token hay đường dẫn cá nhân trong báo cáo.

Dùng thư mục trao đổi local `.artifacts/parallel-017-019/` trong repo, tự tạo nếu thiếu. Mỗi phiên chỉ ghi file của mình, ghi xong mới công bố trạng thái. S1 ghi `S1-017.md`, S2 ghi `S2-019.md`, S3 ghi `S3-QA.md` và `CONTROL.md`. Không sửa hộ báo cáo. Trước mỗi lô đọc CONTROL và báo cáo có liên quan. Nếu chưa có CONTROL hoặc không cùng mã đợt và fingerprint thì chỉ làm phần khởi động độc lập. Không xem tin nhắn cũ hoặc thời gian chờ là quyền sửa. Chỉ S3 chạy flow_check, benchmark, fixture lớn và kiểm Excel. Không chạy công việc nặng khi S3 đang đo. Trạng thái MEASURING khóa mọi thay đổi code và công cụ đo.

Khi hết phần có thể làm, trả báo cáo và kết thúc lượt. Không polling, không chờ vô hạn. Phiên khác không tự đánh thức bạn. Khi người dùng nhắn “tiếp tục”, đọc lại trạng thái và tiếp tục từ việc đầu tiên chưa xong, không tạo lại hồ sơ. Nếu không truy cập được thư mục chung, trả báo cáo trong chat và không tự nhận quyền sửa code.

Mẫu báo cáo ngắn, cả trong chat và file riêng
```text
Mã đợt / phiên / chặng / task / HEAD / fingerprint đầu và cuối nếu có
Trạng thái READY | REVIEW | PASS | FAIL | BLOCKED | NOT RUN
File đã thay đổi và phần việc được giữ nguyên
Lệnh đã chạy, mã thoát, số đạt / lỗi / chưa chạy, bằng chứng
Rủi ro hoặc quyết định còn thiếu, phần chưa xác minh
Việc tiếp theo, phiên nhận, điều kiện bắt đầu
```
READY chỉ có nghĩa đã chuẩn bị. REVIEW là yêu cầu kiểm tra. Không tự công nhận PASS cho kiểm thử chưa chạy.

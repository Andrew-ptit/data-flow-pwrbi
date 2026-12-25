# Cách chạy kiểm 012

**Ngày** 2026-12-10 · **Hợp đồng** [contracts/workflow-io.md](contracts/workflow-io.md) · **Kế hoạch** [plan.md](plan.md)

Các lệnh dưới đây là lệnh sẽ có sau việc 0.2 và 1.1 của kế hoạch. Hôm nay chúng chưa tồn tại.

## 1. Cần có

- Python 3.13. Không cài thêm gì.
- Không cần Excel cho mục 2 và 3. Mục 4 cần Excel Desktop và add-in đã sideload.
- Không dùng coordinator đang phục vụ task pane của bạn: lệnh kiểm tự dựng một coordinator riêng ở cổng tạm và tắt nó khi xong.

## 2. Kiểm cộng dồn theo bước

```powershell
py tools/flow_check.py --through 1     # chỉ bước 1
py tools/flow_check.py --through 2     # bước 1 rồi bước 2
py tools/flow_check.py --through 4     # trọn đợt 1
```

Mỗi lần chạy:

1. Sinh `F012-S` vào một thư mục tạm mới (80.000 dòng bán hàng, 30.000 khách, 40 sản phẩm) cùng `expected.json`.
2. Dựng coordinator riêng, mở phiên.
3. Chạy lần lượt bước 1 tới bước N qua đúng các lệnh `/api/large/*`.
4. So đầu ra từng bước với `expected.json` và với các quy tắc trong hợp đồng.
5. Kiểm ba file nguồn còn nguyên từng byte.
6. Tắt coordinator, xoá thư mục tạm.

Kết quả mong đợi khi mọi thứ đúng (số dòng khẳng định là ví dụ):

```text
K1 select              PASS  3 files, readings match
K1 delimiter question  PASS  1 question, ready after answer
K1 outside root        PASS  LD_SOURCE_OUTSIDE
K2 profile parity      PASS  dataProfile/dataModel equal on the 20,000-row slice
K2 duplicates          PASS  identical=36 conflicting=12
K2 sample plan         PASS  key=Ma_khach threshold matches independent computation
K2 cancel              PASS  cancelled, no result kept
K2 repeat              PASS  identical except scanId
…
sources unchanged      PASS  3/3
through=2  pass=11  fail=0  not_run=0  elapsed=…s
```

Một dòng `FAIL` in giá trị mong đợi và giá trị nhận được, và lệnh trả mã khác 0. Một `FAIL` ở bước trước chặn việc ở bước sau.

## 3. Kiểm quy mô

```powershell
py tools/flow_check.py --through 4 --scale large
```

Chạy cùng các mức trên `F012-L` (2.000.000 dòng bán hàng) và in thêm thời gian và bộ nhớ đỉnh của lượt đọc A. Không có ngưỡng đạt hay trượt về thời gian; con số được ghi làm mốc trong `acceptance.md`.

## 4. Phần chỉ kiểm được trên Excel thật

Lệnh ở mục 2 ghi `NOT RUN` cho các điểm sau. Làm bằng tay trên một workbook trống, với thư mục `F012-S` do `py tools/make_f012.py --scale small --out <thư mục>` sinh ra:

| Việc | Kết quả mong đợi |
| --- | --- |
| Chọn ba file, bấm đọc | Thanh tiến trình hiện tên file và số dòng tăng dần; nút huỷ dừng được và đưa màn hình về trước khi bấm |
| Xem phát hiện | Có mục "48 dòng lặp mã giao dịch: 36 giống hệt, 12 khác nội dung" với ba lựa chọn |
| Ghi mẫu | `san_pham` có 40 dòng, không nhãn. Hai sheet `Mẫu · …` có dòng nhãn nêu số dòng mẫu và số dòng thật |
| Chọn một sheet mẫu làm nguồn cho trợ lý | Bị từ chối, thông báo nêu đây là mẫu |
| Sửa một ô trên sheet mẫu, rồi xem lại phát hiện | Không số nào đổi |

Không chạy được trên Excel thì ghi `Blocked` kèm lý do chính xác; không coi là đạt.

## 5. Ghi kết quả

Mỗi lần chạy mục 2–4 ghi một dòng vào `acceptance.md`: lệnh, commit, số `PASS` / `FAIL` / `NOT RUN`, thời gian, và với mục 3 là bộ nhớ đỉnh.

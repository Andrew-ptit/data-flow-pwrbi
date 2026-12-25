# 019 · Khởi động trong PowerShell

Mở tại root repo power_bi. [Bàn giao](HANDOFF.md) phân vai và phạm vi. Chỉ đặt biến trong cửa sổ PowerShell riêng của 019. Không sửa .specify/feature.json đang trỏ 015.

```powershell
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short
$env:SPECIFY_FEATURE = '019-large-data-input-performance'
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/019-large-data-input-performance'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
Get-Content "$env:SPECIFY_FEATURE_DIRECTORY/settings.json" -Encoding utf8 -Raw | ConvertFrom-Json
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .specify/scripts/powershell/check-prerequisites.ps1 -Json -RequireSpec -RequireTasks -IncludeTasks
```

Chỉ dùng lệnh trên với script Spec Kit đã kiểm tra trong repo. Tham số ExecutionPolicy chỉ áp dụng cho tiến trình con. Xác nhận FEATURE_DIR kết thúc đúng 019 trước mọi lệnh ghi. Đóng cửa sổ khi xong. Không chạy lại setup hay sinh lại task trong lúc triển khai.

## Các lệnh hiện có cho agent QA ở A/F

```powershell
py -V
py -B -m pbip_assistant --help
py -B -m pbip_assistant.webapp --help
py -B -c "import importlib,pkgutil,pbip_assistant as p; [importlib.import_module(m.name) for m in pkgutil.walk_packages(p.__path__,p.__name__+'.') if not m.name.endswith('.__main__')]"
py -B tools/flow_check.py --through 10
py -B tools/flow_check.py --through 4 --scale large
```

Chạy tuần tự, ghi mã thoát ngay sau từng lệnh. 0 đạt, 1 có lỗi, 2 có NOT RUN đối với flow_check. Đọc từng tên ca, không coi 2 là đạt Excel. Không dùng dữ liệu đang mở. Xác minh CLI entrypoint riêng khi module có tác dụng lúc import.

## Giao diện dự kiến cho công cụ T1903, chưa tồn tại ở bước viết spec

```powershell
py -B tools/perf_019.py --settings specs/019-large-data-input-performance/settings.json --case CSV-OK --variant baseline
py -B tools/perf_019.py --settings specs/019-large-data-input-performance/settings.json --case CSV-OK --variant candidate
```

Mỗi lệnh chạy một lượt trên cây tương ứng. QA điều phối thứ tự trong settings, thay tên ca theo hợp đồng. LIVE là checklist thủ công. Không thay đổi cây bằng checkout để chuyển phiên bản. Giữ bản nền cục bộ được cô lập, dùng cùng harness cho hai bản. Không dùng môi trường thiếu thay đổi chưa commit của người dùng làm đối chứng.

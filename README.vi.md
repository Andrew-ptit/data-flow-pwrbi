# Local Data Copilot

Trợ lý local cho CSV/XLSX, Power BI Project và Excel task pane. Xem [trạng thái hiện tại](docs/current/CURRENT_STATUS.md) và [hợp đồng chức năng](docs/current/README.md). Lịch sử thay đổi được lưu trong Git; cây thư mục chỉ giữ code, tài liệu và công cụ còn sử dụng.

## Chạy ứng dụng

Python 3.13; Python runtime dùng standard library. Excel runtime cần Windows/Excel Desktop; TMDL cần .NET 8 và bridge đã build.

```powershell
py -m pbip_assistant --pbip <thư-mục-PBIP> --excel <file.xlsx> --csv <file.csv>
py -m pbip_assistant.webapp --port 8765 --open
py -m pbip_assistant.excel_addin_server

# Live Power BI (feature 014): cần Microsoft Power BI Modeling MCP + Power BI Desktop
py -m pbip_assistant.powerbi.live doctor --mapping <tên> --mcp <lệnh MCP>      # kiểm tra read-only
py -m pbip_assistant.powerbi.live build --clean <thư-mục-sạch> --mapping <tên> --mcp <lệnh MCP>
py -m pbip_assistant.powerbi.live measures --clean <thư-mục-sạch> --mapping <tên> --mcp <lệnh MCP> [--approve all|tên,...]
# hoặc đặt LDC_PBI_MCP_COMMAND='["<exe>","--args"]' thay cho --mcp
```

Web UI xử lý nguồn local. Task pane chỉ gửi dữ liệu khi người dùng thao tác: `Phân tích đề bài` chỉ gửi đề bài và cấu trúc (tên bảng, tên cột, kiểu, số dòng, quan hệ đã đo — không gửi giá trị ô); `Nhờ AI giải thích` chỉ gửi hồ sơ cột, phát hiện và tối đa 100 dòng mỗi sheet sau khi người dùng cấp quyền đọc giá trị; lập kế hoạch gửi đề bài, 20 dòng mẫu đã chọn và thống kê mô tả. Xem [runbook Excel](tools/excel_addin/README.md) để cấu hình HTTPS/catalog.

```powershell
dotnet restore .\tools\tmdl_bridge\TmdlBridge.csproj --locked-mode
dotnet build .\tools\tmdl_bridge\TmdlBridge.csproj -c Release --no-restore
```

NuGet restore chỉ phục vụ setup; bridge chạy offline.

## Kiểm tra

Bộ test tự động (`tests/`, `tools/run_checks.py` và các script smoke/gate) đã được gỡ ngày 2026-12-08 theo yêu cầu; khôi phục được từ Git commit `1a18a72` (local). Hiện không có gate tự động: kiểm tra bằng import smoke và thao tác thật trên bản sao dữ liệu tổng hợp.

Luồng dữ liệu từ thư mục (feature 012–015) có bộ kiểm tích lũy riêng: `py -B tools/flow_check.py --through 10` (K1–K10 trên fixture tổng hợp và MCP giả; thêm `--scale large` để chạy trên fixture 2.000.000 dòng).

## Thư mục

| Thư mục | Nội dung hiện dùng |
|---|---|
| `pbip_assistant/` | Product code theo domain/feature; xem [kiến trúc](docs/current/ARCHITECTURE.md) |
| `docs/current/` | Hợp đồng, kiến trúc, trạng thái và hướng dẫn hiện hành |
| `specs/` | Artifact Spec Kit theo từng feature (001–019) |
| `tools/` | Excel helper (`excel_connector/`), cấu hình add-in (`excel_addin/`), TMDL bridge (`tmdl_bridge/`) và CLI Spec Kit local |
| `examples/` | Mẫu M query dùng thử |
| `third_party/` | License của tài nguyên bên thứ ba đang sử dụng |

Workbook/CSV/ảnh cá nhân và certificate là dữ liệu local riêng. Nguồn Excel/PBIP mặc định chỉ đọc; AI không cấp approval. Typed history dùng Custom XML/CAS. Advanced M đang tạm hoãn kiểm chứng theo yêu cầu người dùng.

### Thử luồng 017

Chọn thư mục dữ liệu trong Excel, xem quy tắc khoá ở bước 4b, sau đó chọn kiểu viết số và áp quy tắc theo bảng ở bước 6. Ở bước 8, chạy kiểm trước khi ghi vào thư mục đích riêng. [Danh sách kiểm trên Excel](specs/017-extra-clean-rules/acceptance.md) ghi các bước cần xác minh.

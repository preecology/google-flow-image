# PFS — Creative Production Studio (`flow-img`)

**PFS v1.0.0** là **Creative Production Studio đa nền tảng (macOS & Windows)** tích hợp công cụ **CLI tự động hóa** và **Desktop / Web Studio cục bộ**, kết nối **Google Flow (`flow.google.com`)** thông qua [`gflow-cli`](https://github.com/ffroliva/gflow-cli) để tạo ảnh **Nano Banana 2.1 / 3** và **tự động upscale lên 2K** hoàn toàn **headless (không bật cửa sổ Chrome)**, **0 credit** (chạy được cả trên tài khoản Google miễn phí, không cần Gemini API key).

## Tính năng chính (v1.0.0 · Cross-Platform macOS & Windows + SQLite `pfs.db`)

1. **4 Không gian làm việc chuẩn Creative Agency (`PFS`)**:
   - **✦ Studio:** Trợ lý tạo Prompt 4 bước (*6 Danh mục · 8 Thể loại · 6 Mẫu 1-chạm*), đính kèm **Brand Kit & tối đa 14 ảnh tham chiếu (`image i2i`)**, tạo ảnh **2K 0 credit**, lưu thẳng lên **Google Drive cá nhân** hoặc mở trong **Finder / Explorer**.
   - **🎨 Boards (`Moodboard` · `Creative Board / KV` · `Director's Treatment`):** Sinh trọn bộ 4 khung đồng bộ Visual DNA (khóa chung mã màu HEX, ánh sáng, vùng đặt chữ *Copy Safe-Zone* hoặc *Nhân vật xuyên suốt*), sửa ghi chú Art Director trực tiếp, **xuất bảng Board PNG 2K** và đồng bộ 1 chạm lên Google Drive.
   - **🔤 Type & Layers (Nano Banana 3 mới nhất):**
     - **Layered SVG chữ sống (`gflow image svg`):** Chỉnh sửa chữ, Việt hóa EN↔VI, đổi Font, cỡ chữ, màu HEX, và **đẩy lớp chữ ra sau chủ thể** ngay trên canvas mà không cần tạo lại ảnh; xuất `.SVG` (Figma/Illustrator), **`.PPTX`** và lưu lên Drive.
     - **Tách Layer RGBA (`gflow image layers` & chế độ Offline cục bộ):** Tách ảnh phẳng thành 3–6 lớp PNG trong suốt, quản lý/xóa bộ layer đã lưu & tải trọn bộ `.ZIP`.
   - **🏷 Brand Kit chuẩn Canva:** Quản lý nhiều thương hiệu gồm **Brand Voice & Visual Do's/Don'ts**, **Logos** (Primary / Light / Dark / Icon Mark, hỗ trợ SVG & PNG), **Đa Bảng màu HEX**, **Hệ thống 5 bậc Phông chữ** xem trước trực tiếp tiếng Việt, **Ảnh sản phẩm/Nhân vật** (14 ảnh tham chiếu), **Đồ họa & Chất liệu**, và **Brand Templates** kích hoạt 1 chạm sang Studio.
2. **Kiến trúc lưu trữ SQLite (`pfs.db`)**:
   - Toàn bộ lịch sử ảnh (`images`), **Brand Kits & Assets**, **Creative Boards & Frames**, **Layered SVG Designs**, **RGBA Layer Sets**, và cấu hình/nhật ký **Google Drive Sync** được lưu bền vững trong **SQLite (`pfs.db`)** ngay trong thư mục dữ liệu người dùng.
   - **Tự động di trú (zero-loss migration):** Khi mở PFS v1.0.0 trên thư mục cũ có các file JSON (`history.json`, `brand_kits.json`, `boards.json`, `svg_designs.json`, `layer_sets.json`, `gdrive_config.json`, `gdrive_sync_log.json`), ứng dụng tự nhập vào `pfs.db` mà không nhân bản dữ liệu.
3. **☁️ Đồng bộ Google Drive cá nhân (macOS & Windows)**:
   - Tự động nhận diện **Google Drive for Desktop** trên macOS (`~/Library/CloudStorage/GoogleDrive-*/My Drive`) và Windows (`G:\My Drive`, `Drive của tôi`, v.v.) hoặc `gdrive` CLI nếu có — không cần cấu hình Google Cloud OAuth phức tạp.
   - Hỗ trợ **Tự động lưu (Auto-Sync)** vào `My Drive/Flow Studio/{Images,Boards,Typography,Brand Kits}`.
4. **CLI tự động hóa 1 lệnh (`flow-img`)**:
   - Hỗ trợ `--category` và `--style`, tạo ảnh headless + tự động **upscale 2K (0 credit)**, batch `.txt`/`.json` kèm `--resume` và retry tự động.

---

## Cài đặt nhanh 1 dòng lệnh (Desktop App)

### macOS (macOS 12+ · Apple Silicon M1–M4 hoặc Intel)

Mở **Terminal** và chạy đúng 1 dòng lệnh:

```bash
curl -fsSL https://raw.githubusercontent.com/preecology/google-flow-image/main/macos/install.sh | bash
```

Bộ cài tự động cài `uv`, `gflow-cli[pptx]` + Chromium headless, cài `google-flow-image[macos]` (`pywebview` WKWebView) và đóng gói **`/Applications/PFS.app`** (mở qua **Spotlight** hoặc ghim lên **Dock**). Ảnh và `pfs.db` lưu tại `~/Pictures/PFS` (tự giữ `~/Pictures/GoogleFlowImage` nếu đã tồn tại).

> Gỡ cài đặt trên macOS: chạy `macos/Uninstall-Google-Flow-Image.command`.

### Windows (Windows 10/11)

Mở **PowerShell** và chạy đúng 1 dòng lệnh:

```powershell
irm https://raw.githubusercontent.com/preecology/google-flow-image/main/windows/install.ps1 | iex
```

Bộ cài tự động kiểm tra/cài `uv` và Git, cài `gflow-cli[pptx]` + Chromium headless, tải repo vào `%LOCALAPPDATA%\PFS\repo`, tạo `.venv` Python 3.12 với `google-flow-image[windows]`, tạo **`PFS.ico`**, launcher ẩn console **`PFS.vbs`** / **`PFS.bat`**, và shortcut **`PFS`** trên **Desktop** & **Start Menu**. Ảnh và `pfs.db` lưu tại `%USERPROFILE%\Pictures\PFS`.

> Gỡ cài đặt trên Windows: chạy `powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\PFS\repo\windows\Uninstall-PFS.ps1"` (giữ nguyên toàn bộ ảnh & `pfs.db` trong `Pictures\PFS`).

---

## Cài đặt thủ công / Linux (CLI & Web UI)

### 1. Cài `gflow-cli` & đăng nhập Google Flow đúng 1 lần duy nhất
Yêu cầu: Python 3.11–3.14 (khuyên dùng 3.12), [`uv`](https://docs.astral.sh/uv/getting-started/installation/) và trình duyệt Chromium (Google Chrome, Brave, Edge hoặc Vivaldi).

```bash
# Cài gflow-cli[pptx] và Chromium runtime
uv tool install --with 'gflow-cli[pptx]' gflow-cli
uv tool run --from gflow-cli playwright install chromium

# Mở trình duyệt đăng nhập Google Flow ĐÚNG 1 LẦN DUY NHẤT để lưu phiên
gflow auth login --browser chrome
gflow auth status
```

> Từ sau bước này, bạn **không cần mở cửa sổ trình duyệt** nữa — mọi lệnh tạo ảnh & upscale 2K đều chạy ngầm (headless).

### 2. Cài `google-flow-image`

```bash
git clone https://github.com/preecology/google-flow-image.git
cd google-flow-image

# Cách 1: Dùng uv (khuyên dùng)
uv venv && source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
uv pip install -e ".[desktop]"

# Cách 2: Dùng pip tiêu chuẩn
python -m venv .venv && source .venv/bin/activate
pip install -e ".[desktop]"
```

Extras khả dụng trong `pyproject.toml`: `macos`, `windows`, `desktop` (`pywebview>=5.1`), và `dev` (`pytest`, `httpx`).

---

## Cách sử dụng

### A. Chạy Desktop App hoặc Web Studio cục bộ

```bash
# Mở cửa sổ Desktop gốc (macOS / Windows, có fallback Chromium --app)
flow-img app

# Hoặc chạy Web Studio trên trình duyệt tại http://127.0.0.1:8765
flow-img ui --open
```

- Góc trên bên phải hiển thị trạng thái kết nối `gflow-cli` và phiên Google Flow.
- Toàn bộ ảnh lưu trong `<output_dir>/YYYY-MM-DD/` cùng cơ sở dữ liệu SQLite **`<output_dir>/pfs.db`** (mặc định `~/Pictures/PFS` hoặc `%USERPROFILE%\Pictures\PFS`; ghi đè qua `FLOW_IMG_OUTPUT_DIR`).

### B. Chạy CLI tự động hóa

```bash
# Kiểm tra gflow-cli và phiên đăng nhập Flow
flow-img status

# Tạo ảnh Nano Banana 2.1 + tự động upscale 2K (headless, 0 credit)
flow-img generate "A serene Japanese tea house beside a misty emerald mountain lake at dawn" \
  --model nano2 --aspect 16:9 --upscale 2k

# Tạo ảnh Nano Banana 3 + tự động upscale 2K (đường headless chuẩn ở 9:16)
flow-img generate "Cinematic portrait in neon rain, 35mm film" \
  --model nano3 --aspect 9:16 --upscale 2k

# Chạy hàng loạt từ file .txt hoặc .json (có hỗ trợ --resume nếu bị ngắt giữa chừng)
flow-img batch prompts.example.txt --model nano2 --aspect 16:9 --upscale 2k --resume
flow-img batch prompts.example.json --resume

# Chạy thử chế độ Demo offline (không cần cài gflow hay đăng nhập Google)
flow-img generate "Cyberpunk rainy alley in Tokyo" --demo
```

---

## Lưu ý kỹ thuật về chế độ Headless

- **`nano2` (Nano Banana 2.1)**: Hỗ trợ đầy đủ 5 tỷ lệ chuẩn (`16:9`, `9:16`, `1:1`, `4:3`, `3:4`) và `count` 1–4 ở chế độ headless direct HTTP.
- **`nano3` (Nano Banana 3)** và **`nano2-lite`**: Đường headless direct của `gflow-cli` hiện đo chuẩn nhất ở `9:16`, `count=1`.
- **Upscale 2K**: Chạy headless direct HTTP (`SPrCad`), **0 credit** kể cả tài khoản miễn phí. Mức `4k`/`8k` yêu cầu tài khoản Google AI Pro/Ultra (nếu upscale thất bại, tool tự động giữ lại bản 1K gốc để không mất ảnh).
- **Xác thực**: Nếu Google yêu cầu làm mới phiên, dùng nút đăng nhập ngay trong app hoặc chạy lại `gflow auth login --browser chrome` 1 lần.

---

## Chạy bộ kiểm thử (Tests)

```bash
uv pip install -e ".[dev]"
pytest -v
```

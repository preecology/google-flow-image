# PFS — Creative Production Studio (`flow-img`)

**PFS v1.4.0** là **Creative Production Studio đa nền tảng (macOS & Windows)** tích hợp công cụ **CLI tự động hóa** và **Desktop / Web Studio cục bộ**, kết nối **Google Flow (`flow.google.com`)** qua [`gflow-cli`](https://github.com/ffroliva/gflow-cli) để tạo ảnh **Nano Banana 2.1 / 3** và **tự động upscale lên 2K** hoàn toàn **headless**, **0 credit**, kết hợp **Neural 4-Layer Cutout & Clean Inpainting**, **Interactive Depth SVG Studio**, **HyperFrames / 2.5D Motion Video**, **Native Multi-Layer `.PPTX`**, và **Canva Connect API (OAuth 2.0 + PKCE)**.

## Tính năng chính (v1.4.0 · Cross-Platform macOS & Windows + SQLite `pfs.db` Schema v2)

1. **Giao diện tối giản chuẩn Google Flow Labs (`#131314` Dark & `#F8F9FA` Light)**:
   - **2 Tab rõ ràng**: **`Khám phá`** (Trang chủ tham chiếu 10 mẫu xu hướng Nano Banana 3 & 2.1 nạp 1 chạm) và **`Thư viện`** (Lưu trữ toàn bộ tác phẩm đã tạo: Ảnh 2K, Board 4 khung, Depth SVG, Layer PNG).
   - **1 Floating Omnibar** gọn gàng có chọn model (`Nano 3` / `Nano 2.1` / `Nano 2 Lite`), tỉ lệ, phong cách, Brand Kit và kéo-thả ảnh để tách lớp ngay.
2. **Tách 4 Lớp Neural AI Cục Bộ & Inpaint Nền Sạch (`layer_engine.py`)**:
   - **macOS 14+**: Apple Vision Neural Engine (`VNGenerateForegroundInstanceMaskRequest` + `VNGeneratePersonSegmentationRequest`) — ~1.5s, 0 MB model tải thêm.
   - **Đa nền tảng (Windows / Linux / macOS fallback)**: `rembg` ONNX (extra `[neural]`) + PFS Smart Salient Matting (pure NumPy bảo toàn vùng áo trắng không thủng lỗ).
   - **Khử viền (De-halo) & Tái tạo nền sạch (`Layer 0`)**: Alpha unmixing + 2px inner color pull-back, kèm OpenCV Telea Inpainting (hoặc harmonic pyramid thuần NumPy) giúp xóa sạch bóng chủ thể khi đặt **chữ Depth phía sau chủ thể**.
   - Xuất đủ 4 lớp: `Layer 0 Nền sạch (Inpainted)` · `Layer 1 Chủ thể (RGBA)` · `Layer 2 Bóng đổ tự nhiên (RGBA)` · `Layer 3 Alpha Matte (L)`. Vẫn giữ **`Google Flow AI`** (`media_id` reuse) làm tùy chọn phụ.
3. **Interactive Depth SVG Studio (`studio_canvas.js`) & Native `.PPTX` Compiler (`pptx_builder.py`)**:
   - Kéo-thả trực tiếp trên canvas (`setPointerCapture` + phím mũi tên), đường gióng căn giữa thông minh, **Safe Zone `9:16` / `16:9`**, sửa chữ tiếng Việt nhiều dòng `<tspan>`, **Undo/Redo**, **6 bố cục Agency Lockup**, **chèn Logo Brand Kit**, và nút 1 chạm **`"Đặt chữ sau chủ thể (Depth)"`**.
   - Biên dịch trực tiếp sang **`.PPTX` đa lớp thuần Python (`python-pptx`)** — **100% offline không cần `gflow`**, giữ nguyên thứ tự Z-order (`Layer 0` → `TextBox sống` → `Layer 1 RGBA` → `CTA`).
4. **HyperFrames (`heygen-com/hyperframes`) & `motion-package-factory` 2.5D Motion (`motion_bridge.py`)**:
   - Xuất gói dự án **HyperFrames `.ZIP`** (`index.html`, `compositions/scene-main.html`, `package-cue-sheet.json` `schemaVersion: 1`, `assets/`, GSAP timeline dừng xác định).
   - Render trực tiếp **`.MP4` 2.5D Parallax Depth Poster** và **`.WEBM` VP9 Sparse-Alpha Overlay** bằng FFmpeg Direct Pipe (0 PNG trung gian trên ổ cứng).
5. **Kết nối trực tiếp Canva Connect REST API v1 (OAuth 2.0 + PKCE `S256`) & Canva MCP (`canva_connect.py`)**:
   - Kết nối OAuth 2.0 + PKCE (`S256`) với Redirect URI cố định **`http://127.0.0.1:8787/oauth/canva/callback`**, tự gia hạn token mỗi 55 phút, lưu nhật ký đồng bộ trong SQLite **`canva_sync_log`** (Schema v2).
   - 1 chạm **`"Mở trên Canva"`** đẩy thiết kế `.PPTX` đa lớp qua `/v1/imports` trả về `edit_url` sửa trực tiếp trên Canva; đồng bộ lẻ từng lớp RGBA / Logo Brand qua `/v1/asset-uploads`.
   - Kèm nút 1 chạm sao chép cấu hình **Canva MCP (`https://mcp.canva.com/mcp`)**.
6. **Brand Kit chuẩn Canva, AI Extractor & Đồng bộ Google Drive cá nhân**:
   - Tự trích xuất Brand Kit (Website URL, link Canva công khai, HTML/PDF/PNG/SVG Guideline, hoặc Prompt), kho 62+ Google Fonts lọc tiếng Việt, **Auto-Sync Google Drive for Desktop** (macOS & Windows), và cơ sở dữ liệu thống nhất **SQLite `pfs.db`**.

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

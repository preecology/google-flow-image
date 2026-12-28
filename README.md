# Google Flow Image (`flow-img`)

Công cụ **CLI tự động hóa** và **Web Studio cục bộ** kết nối **Google Flow (`flow.google.com`)** thông qua [`gflow-cli`](https://github.com/ffroliva/gflow-cli) để tạo ảnh **Nano Banana 2.1 / 3** và **tự động upscale lên 2K** hoàn toàn **headless (không bật cửa sổ Chrome)**, **0 credit** (chạy được cả trên tài khoản Google miễn phí, không cần Gemini API key).

## Tính năng chính (v0.4.0 · Canva-Style Brand Kit + Google Drive Sync)

1. **4 Không gian làm việc chuẩn Creative Agency (`Flow Studio`)**:
   - **✦ Studio:** Trợ lý tạo Prompt 4 bước (*6 Danh mục · 8 Thể loại · 6 Mẫu 1-chạm*), đính kèm **Brand Kit & tối đa 14 ảnh tham chiếu (`image i2i`)**, tạo ảnh **2K 0 credit**, lưu thẳng lên **Google Drive cá nhân** hoặc mở trong Finder.
   - **🎨 Boards (`Moodboard` · `Creative Board / KV` · `Director's Treatment`):** Sinh trọn bộ 4 khung đồng bộ Visual DNA (khóa chung mã màu HEX, ánh sáng, vùng đặt chữ *Copy Safe-Zone* hoặc *Nhân vật xuyên suốt*), sửa ghi chú Art Director trực tiếp, **xuất bảng Board PNG 2K** và đồng bộ 1 chạm lên Google Drive.
   - **🔤 Type & Layers (Nano Banana 3 mới nhất):**
     - **Layered SVG chữ sống (`gflow image svg`):** Chỉnh sửa chữ, Việt hóa EN↔VI, đổi Font, cỡ chữ, màu HEX, và **đẩy lớp chữ ra sau chủ thể** ngay trên canvas mà không cần tạo lại ảnh; xuất `.SVG` (Figma/Illustrator), **`.PPTX`** và lưu lên Drive.
     - **Tách Layer RGBA (`gflow image layers`):** Tách ảnh phẳng thành 3–6 lớp PNG trong suốt & tải trọn bộ `.ZIP`.
   - **🏷 Brand Kit chuẩn Canva:** Quản lý nhiều thương hiệu theo bố cục Canva gồm **Brand Voice & Visual Do's/Don'ts**, **Logos** (Primary / Light / Dark / Icon Mark, hỗ trợ SVG & PNG), **Đa Bảng màu HEX** (click copy nhanh), **Hệ thống 5 bậc Phông chữ** xem trước trực tiếp tiếng Việt, **Ảnh sản phẩm/Nhân vật** (14 ảnh tham chiếu), **Đồ họa & Chất liệu**, và **Brand Templates** kích hoạt 1 chạm sang Studio.
2. **☁️ Đồng bộ Google Drive cá nhân (Zero-Friction cho macOS)**:
   - Tự động nhận diện thư mục **Google Drive for Desktop** (`~/Library/CloudStorage/GoogleDrive-*/My Drive`) trên Mac (hoặc `gdrive` CLI nếu có) mà không cần cấu hình Google Cloud OAuth phức tạp.
   - Hỗ trợ **Tự động lưu (Auto-Sync)** vào `My Drive/Flow Studio/{Images,Boards,Typography,Brand Kits}` và nút **☁️ Lưu vào Google Drive** ngay trên Lightbox, Boards, Typography, Brand Kit và Cài đặt.
3. **CLI tự động hóa 1 lệnh (`flow-img`)**:
   - Hỗ trợ `--category` và `--style`, tạo ảnh headless + tự động **upscale 2K (0 credit)**, batch `.txt`/`.json` kèm `--resume` và retry tự động.

---

## Cài đặt nhanh macOS App (1 dòng lệnh — hiện trong Applications & Dock)

Yêu cầu: macOS 12+ (Apple Silicon M1–M4 hoặc Intel) và Google Chrome đã cài sẵn.

Mở **Terminal** trên Mac và chạy đúng 1 dòng lệnh:

```bash
curl -fsSL https://raw.githubusercontent.com/preecology/google-flow-image/main/macos/install.sh | bash
```

Bộ cài sẽ tự động:
1. Cài `uv`, `gflow-cli` và Chromium chạy ngầm (nếu chưa có).
2. Cài **Google Flow Image** với cửa sổ native macOS (`WKWebView`).
3. Tạo ứng dụng **`/Applications/Google Flow Image.app`** có icon riêng — mở bằng **Spotlight (`Cmd + Space`)** hoặc ghim lên **Dock**.
4. Ảnh 2K tự động lưu gọn vào **`~/Pictures/GoogleFlowImage`**, có nút **📁 Thư mục ảnh** và **📂 Hiện file trong Finder** ngay trong app.

> Nếu tải repo về máy, bạn cũng có thể bấm đúp trực tiếp file `macos/Install-Google-Flow-Image.command` (và gỡ bằng `macos/Uninstall-Google-Flow-Image.command`).

---

## Cài đặt thủ công / Windows / Linux (CLI & Web UI)

### 1. Cài `gflow-cli` & đăng nhập Google Flow đúng 1 lần duy nhất
Yêu cầu: Python 3.12–3.14, [`uv`](https://docs.astral.sh/uv/getting-started/installation/) và Google Chrome đã cài trên máy.

```bash
# Cài gflow-cli và Chromium runtime
uv tool install gflow-cli
uv tool run --from gflow-cli playwright install chromium

# Mở Chrome đăng nhập Google Flow ĐÚNG 1 LẦN DUY NHẤT để lưu phiên
gflow auth login --browser chrome
gflow auth status
```

> Từ sau bước này, bạn **không cần mở cửa sổ Chrome** nữa — mọi lệnh tạo ảnh & upscale 2K đều chạy ngầm (headless).

### 2. Cài `google-flow-image`

```bash
git clone https://github.com/preecology/google-flow-image.git
cd google-flow-image

# Cách 1: Dùng uv (khuyên dùng)
uv venv && source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
uv pip install -e .

# Cách 2: Dùng pip tiêu chuẩn
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

---

## Cách sử dụng

### A. Chạy Web Studio cục bộ

```bash
flow-img ui --open
```

Mở trình duyệt tại `http://127.0.0.1:8765`:
- Góc trên bên phải hiển thị trạng thái kết nối `gflow-cli` và phiên Google Flow.
- Nhập prompt (hoặc chuyển sang tab **Hàng loạt (Batch)** để dán nhiều dòng prompt), chọn model (`nano2` / `nano3`), tỷ lệ, và bấm **Tạo ảnh 2K (Headless · 0 Credit)**.
- Toàn bộ ảnh được lưu gọn trong `outputs/YYYY-MM-DD/` cùng lịch sử `outputs/history.json`.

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
- **Xác thực**: Nếu Google yêu cầu làm mới phiên, chạy lại `gflow auth login --browser chrome` 1 lần.

---

## Chạy bộ kiểm thử (Tests)

```bash
uv pip install -e ".[dev]"
pytest -v
```

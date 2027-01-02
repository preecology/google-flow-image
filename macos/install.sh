#!/bin/bash
set -euo pipefail

# PFS — One-Click macOS App Installer
# Installs uv (if needed), gflow-cli + Chromium, google-flow-image[macos],
# and builds /Applications/PFS.app (or ~/Applications fallback).

export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

REPO_URL="https://github.com/preecology/google-flow-image.git"
INSTALL_ROOT="$HOME/.local/share/google-flow-image"
VENV_DIR="$INSTALL_ROOT/.venv"

echo ""
echo "============================================================"
echo "  PFS — Cài đặt macOS Creative Studio (Headless 2K)"
echo "============================================================"
echo ""

if [ "$(uname -s)" != "Darwin" ]; then
  echo "⚠️  Script này dành cho macOS."
  exit 1
fi

if [ ! -d "/Applications/Google Chrome.app" ] && [ ! -d "/Applications/Brave Browser.app" ] && [ ! -d "/Applications/Microsoft Edge.app" ]; then
  echo "ℹ️  Khuyên cài sẵn Chrome / Brave / Edge trong /Applications để đăng nhập Google Flow."
  echo ""
fi

# 1. Install uv if missing
if ! command -v uv >/dev/null 2>&1; then
  echo "▶ [1/5] Đang cài đặt uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
else
  echo "✓ [1/5] Đã có uv: $(uv --version)"
fi

# 2. Install / upgrade gflow-cli (with pptx extra for Pitch Deck export) + Playwright Chromium
echo "▶ [2/5] Đang cài / cập nhật gflow-cli & Chromium headless..."
uv tool install --with 'gflow-cli[pptx]' --upgrade gflow-cli || uv tool install --upgrade gflow-cli
uv tool run --from gflow-cli playwright install chromium

# 3. Clone or update PFS source into ~/.local/share/google-flow-image
echo "▶ [3/5] Đang tải mã nguồn PFS mới nhất..."
mkdir -p "$(dirname "$INSTALL_ROOT")"
SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/pyproject.toml" ] && [ "$SCRIPT_DIR" != "$INSTALL_ROOT" ]; then
  rm -rf "$INSTALL_ROOT/src" "$INSTALL_ROOT/macos"
  mkdir -p "$INSTALL_ROOT"
  cp -R "$SCRIPT_DIR/pyproject.toml" "$SCRIPT_DIR/README.md" "$SCRIPT_DIR/src" "$SCRIPT_DIR/macos" "$INSTALL_ROOT/"
elif [ -d "$INSTALL_ROOT/.git" ]; then
  git -C "$INSTALL_ROOT" fetch --depth 1 origin main
  git -C "$INSTALL_ROOT" reset --hard FETCH_HEAD
else
  rm -rf "$INSTALL_ROOT"
  git clone --depth 1 "$REPO_URL" "$INSTALL_ROOT"
fi

# 4. Create Python 3.12 venv and install package with macOS native WKWebView (pywebview)
echo "▶ [4/5] Đang cài môi trường ứng dụng macOS (pywebview + FastAPI)..."
uv venv --python 3.12 --clear "$VENV_DIR"
uv pip install --python "$VENV_DIR/bin/python" -e "$INSTALL_ROOT[macos]"

# 5. Stop previous app instance (if running), remove legacy bundle name, and build PFS.app
pkill -f "flow-img app" 2>/dev/null || true

APP_DEST="/Applications"
if [ ! -w "$APP_DEST" ]; then
  APP_DEST="$HOME/Applications"
  mkdir -p "$APP_DEST"
fi

# Clean up old Google Flow Image.app so only PFS.app appears in Spotlight / Applications
rm -rf "$APP_DEST/Google Flow Image.app" 2>/dev/null || true

echo "▶ [5/5] Đang đóng gói ứng dụng vào $APP_DEST/PFS.app ..."
"$VENV_DIR/bin/python" "$INSTALL_ROOT/macos/build_app.py" \
  --dest "$APP_DEST" \
  --venv "$VENV_DIR"

# Remove macOS quarantine attribute if present so the locally built app launches cleanly
xattr -dr com.apple.quarantine "$APP_DEST/PFS.app" 2>/dev/null || true

echo ""
echo "✅ Cập nhật / cài đặt thành công (PFS v1.4.0 — Neural 4-Layer, Depth SVG Studio, Motion 2.5D & Canva Connect)!"
echo "   Ứng dụng : $APP_DEST/PFS.app"
echo "   Ảnh lưu  : $HOME/Pictures/PFS (giữ $HOME/Pictures/GoogleFlowImage nếu đã tồn tại)"
echo "   Mẹo      : Cài thêm FFmpeg (brew install ffmpeg) để render video Motion 2.5D .mp4/.webm ngay trong app."
echo ""

# Optional one-time interactive Flow sign-in if not already authenticated
if ! gflow auth status >/dev/null 2>&1; then
  echo "ℹ️  Bạn chưa đăng nhập Google Flow trên máy này."
  if [ -t 0 ]; then
    read -r -p "Mở trình duyệt đăng nhập Google Flow ngay bây giờ (chỉ cần 1 lần duy nhất)? [Y/n] " REPLY
    if [[ ! "${REPLY:-Y}" =~ ^[Nn]$ ]]; then
      gflow auth login --browser chrome || true
    fi
  else
    echo "   Sau khi mở app PFS, bấm nút 'Đăng nhập bằng Google (1 lần)' ngay trên góc phải."
  fi
fi

echo ""
echo "🚀 Đang mở PFS.app ..."
open -n "$APP_DEST/PFS.app"

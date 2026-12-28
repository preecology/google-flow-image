#!/bin/bash
set -euo pipefail

echo "Đang gỡ PFS.app..."
rm -rf "/Applications/PFS.app" "$HOME/Applications/PFS.app" "/Applications/Google Flow Image.app" "$HOME/Applications/Google Flow Image.app"
rm -rf "$HOME/.local/share/google-flow-image"
echo "✅ Đã gỡ ứng dụng. (Thư mục ảnh của bạn tại ~/Pictures/GoogleFlowImage vẫn được giữ nguyên)."
echo ""
read -r -p "Nhấn Enter để đóng cửa sổ này..."

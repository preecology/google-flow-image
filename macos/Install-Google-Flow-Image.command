#!/bin/bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
bash "$DIR/install.sh"
echo ""
read -r -p "Nhấn Enter để đóng cửa sổ này..."

#!/usr/bin/env python3
"""Build a genuine macOS `Google Flow Image.app` bundle with custom ICNS icon and launcher."""

from __future__ import annotations

import argparse
import io
import os
import plistlib
import shutil
import stat
import struct
from pathlib import Path

from PIL import Image, ImageDraw

APP_NAME = "Google Flow Image"
BUNDLE_ID = "com.preecology.googleflowimage"
EXEC_NAME = "GoogleFlowImage"


def render_app_icon_png(size: int) -> bytes:
    """Render a crisp anti-aliased macOS squircle icon with a luminous star mark."""
    # Supersample 2x for smooth edges
    scale = 2
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    # Build gradient background (electric indigo -> deep violet -> emerald glow)
    grad = Image.new("RGBA", (s, s), (0, 0, 0, 255))
    px = grad.load()
    for y in range(s):
        ty = y / max(1, s - 1)
        for x in range(s):
            tx = x / max(1, s - 1)
            r = int(28 + 75 * (1 - tx) * (1 - ty * 0.4) + 18 * tx * ty)
            g = int(34 + 58 * (1 - ty) + 150 * tx * ty)
            b = int(78 + 165 * (1 - ty * 0.5) + 72 * tx * ty)
            px[x, y] = (min(255, r), min(255, g), min(255, b), 255)

    # Rounded macOS icon mask (~22.5% corner radius inside 8.5% safe margin)
    margin = int(s * 0.085)
    radius = int((s - 2 * margin) * 0.225)
    mask = Image.new("L", (s, s), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        (margin, margin, s - margin, s - margin),
        radius=radius,
        fill=255,
    )
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img, "RGBA")

    # Subtle glass border highlight
    draw.rounded_rectangle(
        (margin + 2, margin + 2, s - margin - 2, s - margin - 2),
        radius=max(1, radius - 2),
        outline=(255, 255, 255, 65),
        width=max(2, s // 128),
    )

    # Soft inner glow circle
    cx, cy = s // 2, s // 2
    glow_r = int(s * 0.27)
    draw.ellipse(
        (cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r),
        fill=(255, 255, 255, 26),
    )

    # Crisp 4-point Sparkle (✦) emblem
    outer = s * 0.26
    inner = s * 0.082
    pts = [
        (cx, cy - outer),
        (cx + inner, cy - inner),
        (cx + outer, cy),
        (cx + inner, cy + inner),
        (cx, cy + outer),
        (cx - inner, cy + inner),
        (cx - outer, cy),
        (cx - inner, cy - inner),
    ]
    draw.polygon(pts, fill=(255, 255, 255, 245))

    # Secondary small accent sparkle at top-right
    sx, sy = int(cx + s * 0.19), int(cy - s * 0.19)
    so, si = s * 0.068, s * 0.022
    spts = [
        (sx, sy - so),
        (sx + si, sy - si),
        (sx + so, sy),
        (sx + si, sy + si),
        (sx, sy + so),
        (sx - si, sy + si),
        (sx - so, sy),
        (sx - si, sy - si),
    ]
    draw.polygon(spts, fill=(167, 243, 208, 240))

    final = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final.save(buf, format="PNG")
    return buf.getvalue()


def generate_icns_bytes() -> bytes:
    """Build a valid Apple ICNS container embedding 128, 256, 512, and 1024px PNG icons."""
    chunk_specs = [
        (b"ic07", 128),
        (b"ic08", 256),
        (b"ic09", 512),
        (b"ic10", 1024),
    ]
    chunks: list[bytes] = []
    for tag, px_size in chunk_specs:
        png_bytes = render_app_icon_png(px_size)
        chunks.append(tag + struct.pack(">I", 8 + len(png_bytes)) + png_bytes)

    body = b"".join(chunks)
    return b"icns" + struct.pack(">I", 8 + len(body)) + body


def build_macos_app(
    *,
    dest_dir: Path,
    venv_dir: Path,
    output_dir: str | None = None,
    version: str = "0.4.2",
) -> Path:
    """Create `Google Flow Image.app` inside dest_dir pointing to venv_dir."""
    dest_dir = dest_dir.expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    app_bundle = dest_dir / f"{APP_NAME}.app"
    if app_bundle.exists():
        shutil.rmtree(app_bundle)

    contents = app_bundle / "Contents"
    macos_dir = contents / "MacOS"
    resources_dir = contents / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    resources_dir.mkdir(parents=True, exist_ok=True)

    # 1. Write AppIcon.icns
    icon_path = resources_dir / "AppIcon.icns"
    icon_path.write_bytes(generate_icns_bytes())

    # 2. Write Info.plist
    plist_data = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": APP_NAME,
        "CFBundleExecutable": EXEC_NAME,
        "CFBundleIconFile": "AppIcon",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSAppTransportSecurity": {
            "NSAllowsLocalNetworking": True,
        },
    }
    with (contents / "Info.plist").open("wb") as fh:
        plistlib.dump(plist_data, fh)

    # 3. Write executable launcher script
    venv_bin = str(venv_dir.expanduser().resolve() / "bin" / "flow-img")
    out_export = f'export FLOW_IMG_OUTPUT_DIR="{output_dir}"\n' if output_dir else ""
    launcher_script = f"""#!/bin/bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
APP_BUNDLE_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
export FLOW_IMG_APP_ICON="$APP_BUNDLE_DIR/Contents/Resources/AppIcon.icns"
{out_export}
LOG_FILE="$HOME/Library/Logs/GoogleFlowImage.log"
mkdir -p "$(dirname "$LOG_FILE")"

FLOW_IMG_BIN="{venv_bin}"
if [ ! -x "$FLOW_IMG_BIN" ]; then
  FLOW_IMG_BIN="$HOME/.local/share/google-flow-image/.venv/bin/flow-img"
fi

if [ ! -x "$FLOW_IMG_BIN" ]; then
  osascript -e 'display alert "Google Flow Image" message "Không tìm thấy môi trường Python (.venv). Hãy chạy lại Install-Google-Flow-Image.command để cài đặt." as critical' || true
  exit 1
fi

echo "=== Launch $(date) ===" >> "$LOG_FILE"
exec "$FLOW_IMG_BIN" app >> "$LOG_FILE" 2>&1
"""
    exec_path = macos_dir / EXEC_NAME
    exec_path.write_text(launcher_script, encoding="utf-8")
    exec_path.chmod(exec_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    return app_bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Build macOS Google Flow Image.app bundle")
    parser.add_argument(
        "--dest",
        type=Path,
        default=Path("/Applications"),
        help="Destination folder for Google Flow Image.app (default: /Applications)",
    )
    parser.add_argument(
        "--venv",
        type=Path,
        default=Path.home() / ".local" / "share" / "google-flow-image" / ".venv",
        help="Path to the installed virtual environment containing `flow-img`",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Optional default image output directory (default: ~/Pictures/GoogleFlowImage)",
    )
    args = parser.parse_args()

    bundle = build_macos_app(dest_dir=args.dest, venv_dir=args.venv, output_dir=args.out)
    print(f"Built macOS app bundle: {bundle}")


if __name__ == "__main__":
    main()

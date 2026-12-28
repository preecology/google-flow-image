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


def _find_logo_source() -> Path | None:
    here = Path(__file__).resolve().parent
    candidates = [
        here / "app-logo.png",
        here.parent / "src" / "google_flow_image" / "static" / "app-logo.png",
    ]
    for p in candidates:
        if p.exists() and p.is_file():
            return p
    return None


def render_app_icon_png(size: int) -> bytes:
    """Render a crisp macOS Dock squircle icon from the PFS logo asset (with procedural fallback)."""
    logo_src = _find_logo_source()
    if logo_src is not None:
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        # Apple macOS HIG: ~8.5% transparent safe margin so icon matches native Dock sizing
        margin = max(2, int(round(size * 0.085)))
        inner_size = size - 2 * margin
        with Image.open(logo_src) as raw:
            art = raw.convert("RGBA").resize((inner_size, inner_size), Image.Resampling.LANCZOS)
        # Re-apply crisp rounded squircle alpha mask at target resolution
        mask = Image.new("L", (inner_size, inner_size), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, inner_size - 1, inner_size - 1),
            radius=max(4, int(round(inner_size * 0.225))),
            fill=255,
        )
        canvas.paste(art, (margin, margin), mask)
        buf = io.BytesIO()
        canvas.save(buf, format="PNG")
        return buf.getvalue()

    # Procedural fallback if logo file is missing
    scale = 2
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    margin = int(s * 0.085)
    radius = int((s - 2 * margin) * 0.225)
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle((margin, margin, s - margin, s - margin), radius=radius, fill=(17, 28, 68, 255))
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
    version: str = "0.4.3",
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

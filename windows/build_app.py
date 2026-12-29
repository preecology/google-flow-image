#!/usr/bin/env python3
"""Build a Windows PFS launcher bundle with multi-size PFS.ico, PFS.bat, PFS.vbs, and shortcuts."""

from __future__ import annotations

import argparse
import io
import os
import struct
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

APP_NAME = "PFS"
APP_USER_MODEL_ID = "com.preecology.pfs"
DEFAULT_ICO_SIZES: tuple[int, ...] = (16, 32, 48, 64, 128, 256)


def _find_logo_source(explicit: Path | None = None) -> Path | None:
    here = Path(__file__).resolve().parent
    candidates = [
        explicit,
        here.parent / "macos" / "app-logo.png",
        here.parent / "src" / "google_flow_image" / "static" / "app-logo.png",
    ]
    for p in candidates:
        if p is not None and p.exists() and p.is_file():
            return p
    return None


def _render_fallback_logo_rgba(size: int) -> Image.Image:
    """Procedural squircle fallback if the PFS logo PNG asset is missing."""
    scale = 2
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    margin = max(2, int(s * 0.06))
    radius = max(4, int((s - 2 * margin) * 0.225))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle((margin, margin, s - margin, s - margin), radius=radius, fill=(17, 28, 68, 255))
    return img.resize((size, size), Image.Resampling.LANCZOS)


def _encode_ico_from_payloads(size_payloads: list[tuple[int, bytes]]) -> bytes:
    """Pack RGBA PNG payloads into a valid Windows ICO binary container."""
    count = len(size_payloads)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries: list[bytes] = []
    blobs: list[bytes] = []
    for px_size, png_bytes in size_payloads:
        # Per ICO spec, 256px width/height must be encoded as byte 0
        dim = 0 if px_size >= 256 else int(px_size)
        entries.append(
            struct.pack(
                "<BBBBHHII",
                dim,
                dim,
                0,
                0,
                1,
                32,
                len(png_bytes),
                offset,
            )
        )
        blobs.append(png_bytes)
        offset += len(png_bytes)
    return header + b"".join(entries) + b"".join(blobs)


def build_ico_bytes(logo_png: Path, sizes: tuple[int, ...] = DEFAULT_ICO_SIZES) -> bytes:
    """Build a multi-size Windows .ico binary containing embedded RGBA PNG images."""
    if not logo_png.exists() or not logo_png.is_file():
        raise FileNotFoundError(f"Logo PNG not found: {logo_png}")

    size_payloads: list[tuple[int, bytes]] = []
    with Image.open(logo_png) as raw:
        rgba = raw.convert("RGBA")
        for px_size in sizes:
            resized = rgba.resize((px_size, px_size), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, format="PNG")
            size_payloads.append((px_size, buf.getvalue()))
    return _encode_ico_from_payloads(size_payloads)


def _build_fallback_ico_bytes(sizes: tuple[int, ...] = DEFAULT_ICO_SIZES) -> bytes:
    size_payloads: list[tuple[int, bytes]] = []
    for px_size in sizes:
        buf = io.BytesIO()
        _render_fallback_logo_rgba(px_size).save(buf, format="PNG")
        size_payloads.append((px_size, buf.getvalue()))
    return _encode_ico_from_payloads(size_payloads)


def _create_windows_shortcuts(dest_dir: Path, vbs_path: Path, ico_path: Path) -> None:
    """Create Desktop and Start Menu PFS.lnk shortcuts pointing to wscript.exe + PFS.vbs."""
    ps_script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$shell = New-Object -ComObject WScript.Shell\n"
        "$targets = @(\n"
        "  (Join-Path ([Environment]::GetFolderPath('Desktop')) 'PFS.lnk'),\n"
        "  (Join-Path ([Environment]::GetFolderPath('Programs')) 'PFS.lnk')\n"
        ")\n"
        "foreach ($lnkPath in $targets) {\n"
        "  $parent = Split-Path -Parent $lnkPath\n"
        "  if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }\n"
        "  $sc = $shell.CreateShortcut($lnkPath)\n"
        "  $sc.TargetPath = (Join-Path $env:WINDIR 'System32\\wscript.exe')\n"
        "  $sc.Arguments = '\"' + $env:PFS_VBS_PATH + '\"'\n"
        "  $sc.WorkingDirectory = $env:PFS_DEST_DIR\n"
        "  $sc.IconLocation = $env:PFS_ICO_PATH + ',0'\n"
        "  $sc.Description = 'PFS — Creative Production Studio'\n"
        "  $sc.Save()\n"
        "}\n"
    )
    env = os.environ.copy()
    env["PFS_VBS_PATH"] = str(vbs_path)
    env["PFS_ICO_PATH"] = str(ico_path)
    env["PFS_DEST_DIR"] = str(dest_dir)
    kwargs: dict[str, object] = {"check": True, "env": env}
    if sys.platform == "win32":
        kwargs["creationflags"] = int(getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        **kwargs,  # type: ignore[arg-type]
    )


def build_windows_app(
    dest_dir: Path,
    venv_dir: Path,
    *,
    create_shortcuts: bool = True,
) -> Path:
    """Create Windows PFS.ico, PFS.bat, windowless PFS.vbs, and optional Desktop/Start Menu shortcuts."""
    dest_dir = dest_dir.expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    venv_scripts = venv_dir.expanduser().resolve() / "Scripts"

    # 1. Multi-size Windows icon
    ico_path = dest_dir / f"{APP_NAME}.ico"
    logo_src = _find_logo_source()
    if logo_src is not None:
        ico_path.write_bytes(build_ico_bytes(logo_src))
    else:
        ico_path.write_bytes(_build_fallback_ico_bytes())

    # 2. Batch launcher (prepends user local bin + venv Scripts, exports app icon)
    bat_path = dest_dir / f"{APP_NAME}.bat"
    bat_content = (
        "@echo off\r\n"
        "setlocal\r\n"
        'set "FLOW_IMG_APP_ICON=%~dp0PFS.ico"\r\n'
        f'set "PATH=%USERPROFILE%\\.local\\bin;%USERPROFILE%\\.cargo\\bin;%LOCALAPPDATA%\\Programs\\uv;{venv_scripts};%PATH%"\r\n'
        f'if exist "{venv_scripts}\\pythonw.exe" (\r\n'
        f'    start "" "{venv_scripts}\\pythonw.exe" -m google_flow_image.desktop\r\n'
        f') else if exist "{venv_scripts}\\flow-img-app.exe" (\r\n'
        f'    start "" "{venv_scripts}\\flow-img-app.exe"\r\n'
        ") else (\r\n"
        "    echo [PFS] Khong tim thay moi truong Python (.venv). Hay chay lai lenh cai dat PFS.\r\n"
        "    pause\r\n"
        "    exit /b 1\r\n"
        ")\r\n"
    )
    bat_path.write_text(bat_content, encoding="utf-8", newline="")

    # 3. Windowless VBScript launcher so Desktop/Start Menu shortcuts never flash cmd.exe
    vbs_path = dest_dir / f"{APP_NAME}.vbs"
    vbs_content = (
        "Option Explicit\r\n"
        "Dim fso, shell, scriptDir, batPath\r\n"
        'Set fso = CreateObject("Scripting.FileSystemObject")\r\n'
        'Set shell = CreateObject("WScript.Shell")\r\n'
        "scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)\r\n"
        'batPath = fso.BuildPath(scriptDir, "PFS.bat")\r\n'
        'shell.Run """" & batPath & """", 0, False\r\n'
    )
    vbs_path.write_text(vbs_content, encoding="utf-8", newline="")

    # 4. Desktop & Start Menu shortcuts (Windows only)
    if create_shortcuts and sys.platform == "win32":
        _create_windows_shortcuts(dest_dir, vbs_path, ico_path)

    return dest_dir


def main() -> None:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    default_dest = Path(local_app) / APP_NAME

    parser = argparse.ArgumentParser(description="Build Windows PFS launcher bundle and shortcuts")
    parser.add_argument(
        "--dest",
        type=Path,
        default=default_dest,
        help="Destination folder for PFS.ico, PFS.bat, and PFS.vbs",
    )
    parser.add_argument(
        "--venv",
        type=Path,
        default=default_dest / ".venv",
        help="Path to the installed virtual environment containing Scripts\\pythonw.exe",
    )
    parser.add_argument(
        "--skip-shortcuts",
        action="store_true",
        help="Skip creating Desktop and Start Menu .lnk shortcuts",
    )
    args = parser.parse_args()

    out_dir = build_windows_app(
        dest_dir=args.dest,
        venv_dir=args.venv,
        create_shortcuts=not args.skip_shortcuts,
    )
    print(f"Built Windows app bundle: {out_dir}")


if __name__ == "__main__":
    main()

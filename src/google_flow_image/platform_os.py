"""Cross-platform OS abstraction layer for PFS (macOS, Windows, Linux).

Centralizes all OS-specific behavior so core modules (desktop, server, auth_popup,
gdrive_sync, agency) remain clean, portable, and free of scattered platform hacks.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any


def get_os_family(platform: str | None = None) -> str:
    """Return normalized OS family: 'macos' | 'windows' | 'linux'."""
    plat = platform or sys.platform
    if plat == "darwin":
        return "macos"
    if plat.startswith("win"):
        return "windows"
    return "linux"


def get_file_manager_label(platform: str | None = None) -> str:
    """Return user-facing file manager label for UI ('Finder', 'Explorer', or 'Thư mục')."""
    fam = get_os_family(platform)
    if fam == "macos":
        return "Finder"
    if fam == "windows":
        return "Explorer"
    return "Thư mục"


def ensure_runtime_path(platform: str | None = None) -> None:
    """Prepend standard user tool paths (`uv`, `gflow`, Homebrew, Win local bin) to PATH."""
    fam = get_os_family(platform)
    home = Path.home()
    if fam == "windows":
        local_app = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        extra_dirs = [
            home / ".local" / "bin",
            home / ".cargo" / "bin",
            local_app / "Programs" / "uv",
            local_app / "PFS" / ".venv" / "Scripts",
        ]
    elif fam == "macos":
        extra_dirs = [
            Path("/opt/homebrew/bin"),
            Path("/opt/homebrew/sbin"),
            Path("/usr/local/bin"),
            home / ".local" / "bin",
            home / ".cargo" / "bin",
            home / ".local" / "share" / "google-flow-image" / ".venv" / "bin",
        ]
    else:
        extra_dirs = [
            Path("/usr/local/bin"),
            home / ".local" / "bin",
            home / ".cargo" / "bin",
        ]

    current = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    merged: list[str] = []
    for d in [str(p) for p in extra_dirs] + current:
        if d and d not in merged:
            merged.append(d)
    os.environ["PATH"] = os.pathsep.join(merged)


def default_user_output_dir(home: Path | None = None) -> Path:
    """Resolve PFS default user output directory, preserving legacy Mac folder if it already exists."""
    env_override = os.environ.get("FLOW_IMG_OUTPUT_DIR", "").strip()
    if env_override:
        return Path(env_override).expanduser()
    h = (home or Path.home()).expanduser()
    legacy = h / "Pictures" / "GoogleFlowImage"
    if legacy.exists():
        return legacy
    return h / "Pictures" / "PFS"


def open_in_file_manager(
    path: Path,
    *,
    reveal: bool = False,
    platform: str | None = None,
    popen_fn: Any = None,
) -> None:
    """Open a directory or reveal a file in macOS Finder, Windows Explorer, or Linux file manager."""
    fam = get_os_family(platform)
    target = str(path.resolve())
    runner = popen_fn or subprocess.Popen
    if fam == "macos":
        cmd = ["open", "-R", target] if reveal else ["open", target]
        runner(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif fam == "windows":
        if reveal and path.is_file():
            runner(["explorer", f"/select,{target}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            folder = str(path.parent.resolve()) if path.is_file() else target
            runner(["explorer", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        folder = str(path.parent.resolve()) if (reveal and path.is_file()) else target
        runner(["xdg-open", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def find_system_truetype_font(*, bold: bool = False, platform: str | None = None) -> Path | None:
    """Locate a crisp Unicode-capable TrueType font on macOS, Windows, or Linux."""
    fam = get_os_family(platform)
    if fam == "macos":
        candidates = (
            [
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
            ]
            if bold
            else [
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
            ]
        )
    elif fam == "windows":
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        candidates = (
            [
                str(win_fonts / "segoeuib.ttf"),
                str(win_fonts / "arialbd.ttf"),
                str(win_fonts / "calibrib.ttf"),
            ]
            if bold
            else [
                str(win_fonts / "segoeui.ttf"),
                str(win_fonts / "arial.ttf"),
                str(win_fonts / "calibri.ttf"),
            ]
        )
    else:
        candidates = (
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ]
            if bold
            else [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]
        )

    for fp in candidates:
        p = Path(fp)
        if p.exists() and p.is_file():
            return p
    return None


def discover_windows_drive_mounts(
    *,
    drive_roots: list[Path] | None = None,
    home: Path | None = None,
) -> list[dict[str, str]]:
    """Detect Google Drive for Desktop synced folders on Windows (G:\\My Drive, localized names, %USERPROFILE%)."""
    mounts: list[dict[str, str]] = []
    seen: set[str] = set()
    home_dir = (home or Path.home()).expanduser()

    roots = drive_roots
    if roots is None:
        roots = [Path(f"{letter}:\\") for letter in "GHIJKLMNOPQRSTUVWXYZDEF"]

    my_drive_names = ("My Drive", "Drive của tôi", "Mon Drive", "Meine Ablage", "Mi unidad")
    for root in roots:
        if not root.exists():
            continue
        for sub in my_drive_names:
            cand = root / sub
            if cand.exists() and cand.is_dir():
                resolved = str(cand.resolve())
                if resolved not in seen:
                    seen.add(resolved)
                    mounts.append(
                        {
                            "label": f"Google Drive ({root})",
                            "email": "",
                            "path": resolved,
                        }
                    )

    for legacy in (home_dir / "Google Drive", home_dir / "My Drive"):
        if legacy.exists() and legacy.is_dir():
            resolved = str(legacy.resolve())
            if resolved not in seen:
                seen.add(resolved)
                mounts.append({"label": legacy.name, "email": "", "path": resolved})

    return mounts


def detect_windows_default_browser_prog_id() -> str | None:
    """Read the user's default HTTPS browser ProgId from Windows Registry (non-fatal on other OSes)."""
    if sys.platform != "win32":
        return None
    try:
        import winreg  # type: ignore[import-not-found]

        key_path = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            prog_id, _ = winreg.QueryValueEx(key, "ProgId")
            return str(prog_id).strip().lower() or None
    except Exception:
        return None


def get_windows_chromium_candidates() -> list[dict[str, Any]]:
    """Return prioritized Chromium-family browser specs on Windows (Chrome, Brave, Edge, Vivaldi)."""
    pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    pf86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
    return [
        {
            "id": "chrome",
            "name": "Google Chrome",
            "prog_ids": ("chromehtml",),
            "paths": [
                rf"{pf}\Google\Chrome\Application\chrome.exe",
                rf"{pf86}\Google\Chrome\Application\chrome.exe",
                rf"{local}\Google\Chrome\Application\chrome.exe",
            ],
        },
        {
            "id": "brave",
            "name": "Brave",
            "prog_ids": ("bravehtml",),
            "paths": [
                rf"{pf}\BraveSoftware\Brave-Browser\Application\brave.exe",
                rf"{pf86}\BraveSoftware\Brave-Browser\Application\brave.exe",
                rf"{local}\BraveSoftware\Brave-Browser\Application\brave.exe",
            ],
        },
        {
            "id": "edge",
            "name": "Microsoft Edge",
            "prog_ids": ("msedgehtm",),
            "paths": [
                rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
                rf"{pf}\Microsoft\Edge\Application\msedge.exe",
            ],
        },
        {
            "id": "vivaldi",
            "name": "Vivaldi",
            "prog_ids": ("vivaldihtm",),
            "paths": [
                rf"{local}\Vivaldi\Application\vivaldi.exe",
                rf"{pf}\Vivaldi\Application\vivaldi.exe",
            ],
        },
    ]


def apply_windows_app_id(app_id: str = "com.preecology.pfs") -> None:
    """Set Windows AppUserModelID so taskbar pins & icons group under PFS instead of python.exe."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)  # type: ignore[attr-defined]
    except Exception:
        pass


def decode_data_uri_bytes(raw_data: str) -> bytes:
    """Decode either a `data:...;base64,...` URI, URL-encoded data URI, raw `<svg>`, or raw base64 string."""
    raw = (raw_data or "").strip()
    if not raw:
        raise ValueError("Dữ liệu tệp rỗng.")
    if "," in raw and raw.lower().startswith("data:"):
        header, payload = raw.split(",", 1)
        if ";base64" in header.lower():
            return base64.b64decode(payload)
        return urllib.parse.unquote(payload).encode("utf-8")
    if raw.lstrip().startswith("<svg"):
        return raw.encode("utf-8")
    return base64.b64decode(raw)


def windows_no_window_creationflags() -> int:
    """Return subprocess CREATE_NO_WINDOW flag on Windows (0 on macOS/Linux)."""
    if sys.platform == "win32":
        return int(getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
    return 0


def find_executable(name: str) -> str | None:
    """Cross-platform `shutil.which` helper that ensures user tool PATH is active first."""
    found = shutil.which(name)
    if found:
        return found
    ensure_runtime_path()
    return shutil.which(name)

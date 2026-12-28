"""Clean frameless OAuth-style Google Flow login popup launcher (Chrome --app mode).

Why Chrome --app mode instead of WKWebView/pywebview?
1. Google blocks `accounts.google.com` inside embedded WebViews (`403 disallowed_useragent`).
2. `gflow-cli` reads authenticated cookies from its Chrome persistent profile directory.
3. Chrome `--app=<url>` renders a compact, chromeless popup dialog (no tabs, no URL bar,
   no bookmarks bar) that looks like a native OAuth popup, passes Google's security checks
   with zero automation flags, and saves cookies directly into gflow-cli's profile.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path
from typing import Any

FLOW_LOGIN_URL = "https://labs.google/fx/tools/flow?hl=en"


def resolve_gflow_home() -> Path:
    """Resolve GFLOW_CLI_HOME matching gflow-cli's platformdirs layout."""
    env_home = os.environ.get("GFLOW_CLI_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()
    if sys.platform == "darwin":
        return (Path.home() / "Library" / "Application Support" / "gflow-cli").resolve()
    if sys.platform.startswith("win"):
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return (Path(local_app) / "ffroliva" / "gflow-cli").resolve()
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return (Path(xdg) / "gflow-cli").resolve()


def resolve_gflow_profile_name(home: Path, profile: str | None = None) -> str:
    """Determine active gflow profile name using gflow-cli's precedence rules."""
    if profile and profile.strip():
        return profile.strip()
    env_prof = os.environ.get("GFLOW_CLI_PROFILE", "").strip()
    if env_prof:
        return env_prof
    cfg_file = home / "config.toml"
    if cfg_file.exists():
        try:
            parsed = tomllib.loads(cfg_file.read_text(encoding="utf-8"))
            default_prof = str(parsed.get("default_profile") or "").strip()
            if default_prof:
                return default_prof
        except Exception:
            pass
    # If exactly one existing profile_* directory exists, reuse it
    if home.exists():
        existing = sorted(p.name.removeprefix("profile_") for p in home.iterdir() if p.is_dir() and p.name.startswith("profile_"))
        if len(existing) == 1:
            return existing[0]
    return "default"


def resolve_gflow_profile_dir(profile: str | None = None, *, home: Path | None = None) -> tuple[Path, str]:
    """Return (profile_dir, profile_name), ensuring the directory and config.toml default exist."""
    gflow_home = (home or resolve_gflow_home()).resolve()
    gflow_home.mkdir(parents=True, exist_ok=True)
    name = resolve_gflow_profile_name(gflow_home, profile)
    pdir = gflow_home / f"profile_{name}"
    pdir.mkdir(parents=True, exist_ok=True)

    # Ensure config.toml records default_profile on first run so gflow-cli always finds it
    cfg_file = gflow_home / "config.toml"
    if not cfg_file.exists():
        cfg_file.write_text(f'default_profile = "{name}"\n', encoding="utf-8")

    # Mark Chrome strategy so gflow-cli keeps real-Chrome channel and never downgrades
    marker = pdir / ".gflow_browser_strategy"
    if not marker.exists():
        marker.write_text("chrome", encoding="utf-8")

    return pdir, name


def find_chrome_binary() -> str | None:
    """Locate the genuine installed Google Chrome executable (never bundled Playwright Chromium)."""
    candidates: list[str | None] = []
    if sys.platform == "darwin":
        candidates.extend([
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ])
    elif sys.platform.startswith("win"):
        candidates.extend([
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ])
    candidates.extend([
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chromium"),
    ])
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(cand)
    return None


def build_popup_chrome_args(
    chrome_exe: str,
    profile_dir: Path,
    *,
    width: int = 560,
    height: int = 760,
    x: int = 440,
    y: int = 70,
    platform: str | None = None,
) -> list[str]:
    """Build Chrome --app popup arguments compatible with gflow-cli's cookie store."""
    plat = platform or sys.platform
    args = [
        chrome_exe,
        f"--user-data-dir={profile_dir}",
        f"--app={FLOW_LOGIN_URL}",
        f"--window-size={width},{height}",
        f"--window-position={x},{y}",
        "--no-first-run",
        "--no-default-browser-check",
        "--password-store=basic",
        "--disable-features=CloudSyncedFolderChecker",
    ]
    if plat == "darwin":
        # Exact switch gflow-cli requires on macOS to match Playwright cookie decryption
        # without reading/altering the user's real Keychain cookies.
        args.append("--use-mock-keychain")
    return args


class LoginPopupController:
    """Tracks the active frameless Google sign-in popup process so the UI can close & verify it."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[Any] | None = None
        self._profile: str | None = None

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def launch(self, *, profile: str | None = None) -> dict[str, Any]:
        """Open a clean OAuth-style Chrome popup window (falling back to gflow CLI if Chrome is absent)."""
        chrome_exe = find_chrome_binary()
        if chrome_exe:
            profile_dir, profile_name = resolve_gflow_profile_dir(profile)
            args = build_popup_chrome_args(chrome_exe, profile_dir)
            with self._lock:
                # Close any stale popup from an earlier click
                if self._proc is not None and self._proc.poll() is None:
                    try:
                        self._proc.terminate()
                        self._proc.wait(timeout=2)
                    except Exception:
                        pass
                self._proc = subprocess.Popen(
                    args,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self._profile = profile_name
            return {
                "status": "launched",
                "mode": "app_popup",
                "profile": profile_name,
                "message": (
                    "Đã mở cửa sổ đăng nhập Google gọn (Popup). "
                    "Sau khi đăng nhập vào tới trang Flow, hãy đóng cửa sổ đó hoặc bấm 'Tôi đã đăng nhập xong' để kết nối ngay!"
                ),
            }

        # Fallback: gflow CLI if system Chrome wasn't found at standard paths
        gflow_bin = shutil.which("gflow")
        if not gflow_bin:
            raise RuntimeError(
                "Chưa tìm thấy Google Chrome hoặc bộ kết nối Google Flow trên máy. Hãy cài Google Chrome trước."
            )
        cmd = [gflow_bin, "auth", "login", "--browser", "chrome"]
        if profile:
            cmd.extend(["--profile", profile])
        with self._lock:
            self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._profile = profile
        return {
            "status": "launched",
            "mode": "gflow_cli",
            "profile": profile or "default",
            "message": "Đã mở cửa sổ đăng nhập Google. Sau khi đăng nhập xong, ứng dụng sẽ tự động sẵn sàng!",
        }

    def close_popup(self) -> bool:
        """Gracefully close the active login popup so Chrome flushes cookies to disk for verification."""
        with self._lock:
            proc = self._proc
            self._proc = None
        if proc is None or proc.poll() is not None:
            return False
        try:
            proc.terminate()
            proc.wait(timeout=4)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        # Give Chrome a brief moment to release SQLite cookie lock
        time.sleep(0.4)
        return True

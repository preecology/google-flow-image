"""Clean frameless OAuth-style Google Flow login popup launcher (Chromium --app mode).

Why Chromium --app mode instead of Safari/Firefox or WKWebView?
1. Google blocks `accounts.google.com` inside embedded WebViews (`403 disallowed_useragent`).
2. `gflow-cli` reads authenticated cookies from its Chromium `--user-data-dir` SQLite cookie store
   (`Default/Network/Cookies`) and cannot read Safari (WebKit) or Firefox (Gecko) profiles.
3. On macOS, we inspect the user's actual default browser first: if it is a Chromium-based browser
   (Google Chrome, Brave, Microsoft Edge, Vivaldi, Helium, Chromium), we open the clean 560x760
   `--app=` popup with THAT default browser and record `CHROME_BINARY` for `gflow-cli`.
   If the system default is Safari/Firefox/Arc, we gracefully fall back to an installed Chromium
   browser (Chrome -> Brave -> Edge -> Vivaldi).
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path
from typing import Any

from google_flow_image.platform_os import (
    detect_windows_default_browser_prog_id,
    get_windows_chromium_candidates,
)

FLOW_LOGIN_URL = "https://labs.google/fx/tools/flow?hl=en"
BROWSER_BINARY_MARKER = ".flow_studio_browser_binary"

MACOS_CHROMIUM_BUNDLES: dict[str, tuple[str, list[str]]] = {
    "com.google.chrome": (
        "Google Chrome",
        [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ],
    ),
    "com.brave.browser": (
        "Brave Browser",
        [
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "~/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        ],
    ),
    "com.microsoft.edgemac": (
        "Microsoft Edge",
        [
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "~/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ],
    ),
    "com.vivaldi.vivaldi": (
        "Vivaldi",
        [
            "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
            "~/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
        ],
    ),
    "net.imput.helium": (
        "Helium",
        [
            "/Applications/Helium.app/Contents/MacOS/Helium",
            "~/Applications/Helium.app/Contents/MacOS/Helium",
        ],
    ),
    "org.chromium.chromium": (
        "Chromium",
        [
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "~/Applications/Chromium.app/Contents/MacOS/Chromium",
        ],
    ),
}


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

    cfg_file = gflow_home / "config.toml"
    if not cfg_file.exists():
        cfg_file.write_text(f'default_profile = "{name}"\n', encoding="utf-8")

    marker = pdir / ".gflow_browser_strategy"
    if not marker.exists():
        marker.write_text("chrome", encoding="utf-8")

    return pdir, name


def detect_macos_default_browser_bundle_id(*, home: Path | None = None) -> str | None:
    """Read the user's macOS default HTTPS browser bundle ID from LaunchServices preferences."""
    if sys.platform != "darwin" and home is None:
        return None
    base_home = (home or Path.home()).expanduser()
    plist_path = base_home / "Library" / "Preferences" / "com.apple.LaunchServices" / "com.apple.launchservices.secure.plist"
    if not plist_path.exists():
        return None
    try:
        with plist_path.open("rb") as fh:
            data = plistlib.load(fh)
        for handler in data.get("LSHandlers") or []:
            if not isinstance(handler, dict):
                continue
            scheme = str(handler.get("LSHandlerURLScheme") or "").lower()
            if scheme in ("https", "http"):
                role = str(handler.get("LSHandlerRoleAll") or "").strip().lower()
                if role:
                    return role
    except Exception:
        pass
    return None


def _resolve_existing_path(candidates: list[str]) -> str | None:
    for raw in candidates:
        p = Path(raw).expanduser()
        if p.exists() and p.is_file():
            return str(p)
    return None


def find_preferred_chromium_browser(
    *,
    home: Path | None = None,
    platform: str | None = None,
) -> tuple[str | None, str, bool]:
    """Return (binary_path, display_name, is_system_default_chromium).

    Prefers the user's macOS/Windows default browser if it is Chromium-compatible (Chrome, Brave,
    Edge, Vivaldi, Helium, Chromium); otherwise falls back to Google Chrome or another
    installed Chromium browser.
    """
    plat = platform or sys.platform
    if plat == "darwin" or (home is not None and not plat.startswith("win")):
        default_bid = detect_macos_default_browser_bundle_id(home=home)
        if default_bid and default_bid in MACOS_CHROMIUM_BUNDLES:
            label, paths = MACOS_CHROMIUM_BUNDLES[default_bid]
            found = _resolve_existing_path(paths)
            if found:
                return (found, label, True)
        # Fallback order on macOS: Chrome -> Brave -> Edge -> Vivaldi -> Helium -> Chromium
        for label, paths in MACOS_CHROMIUM_BUNDLES.values():
            found = _resolve_existing_path(paths)
            if found:
                return (found, label, False)

    if plat.startswith("win"):
        default_prog = detect_windows_default_browser_prog_id()
        win_candidates = get_windows_chromium_candidates()
        if default_prog:
            default_prog_low = default_prog.strip().lower()
            for candidate in win_candidates:
                prog_ids = tuple(str(pid).strip().lower() for pid in candidate.get("prog_ids", ()))
                if default_prog_low in prog_ids:
                    found = _resolve_existing_path(list(candidate.get("paths", ())))
                    if found:
                        return (found, str(candidate["name"]), True)
        for candidate in win_candidates:
            found = _resolve_existing_path(list(candidate.get("paths", ())))
            if found:
                return (found, str(candidate["name"]), False)

    for label, cmd in [
        ("Google Chrome", "google-chrome"),
        ("Google Chrome", "google-chrome-stable"),
        ("Brave Browser", "brave-browser"),
        ("Microsoft Edge", "microsoft-edge"),
        ("Chromium", "chromium"),
    ]:
        found = shutil.which(cmd)
        if found:
            return (found, label, False)

    return (None, "", False)


def find_chrome_binary() -> str | None:
    """Locate the best compatible Chromium/Chrome executable."""
    binary, _, _ = find_preferred_chromium_browser()
    return binary


def get_saved_browser_binary(profile: str | None = None, *, home: Path | None = None) -> str | None:
    """Return custom CHROME_BINARY saved for a profile (e.g. Brave/Edge/Vivaldi) if still present."""
    try:
        gflow_home = (home or resolve_gflow_home()).resolve()
        name = resolve_gflow_profile_name(gflow_home, profile)
        marker = gflow_home / f"profile_{name}" / BROWSER_BINARY_MARKER
        if marker.exists():
            saved = marker.read_text(encoding="utf-8").strip()
            if saved and Path(saved).exists():
                return saved
    except Exception:
        pass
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
    """Build Chromium --app popup arguments compatible with gflow-cli's cookie store."""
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
        """Open a clean OAuth-style Chromium popup (preferring user's default Chromium browser)."""
        chrome_exe = find_chrome_binary()
        if chrome_exe:
            _, browser_name, is_default = find_preferred_chromium_browser()
            browser_label = browser_name or "Google Chrome"
            profile_dir, profile_name = resolve_gflow_profile_dir(profile)

            # Persist non-Chrome Chromium binary so gflow-cli uses the matching CHROME_BINARY
            bin_marker = profile_dir / BROWSER_BINARY_MARKER
            chrome_low = chrome_exe.lower()
            if "google chrome" in chrome_low or chrome_low.endswith(
                ("google-chrome", "google-chrome-stable", "chrome.exe")
            ):
                bin_marker.unlink(missing_ok=True)
            else:
                bin_marker.write_text(chrome_exe, encoding="utf-8")

            args = build_popup_chrome_args(chrome_exe, profile_dir)
            with self._lock:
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
                "browser": browser_label,
                "used_default_browser": is_default,
                "profile": profile_name,
                "message": (
                    f"Đã mở cửa sổ đăng nhập Google gọn ({browser_label} Popup). "
                    "Sau khi đăng nhập vào tới trang Flow, hãy đóng cửa sổ đó hoặc bấm 'Tôi đã đăng nhập xong' để kết nối ngay!"
                ),
            }

        gflow_bin = shutil.which("gflow")
        if not gflow_bin:
            raise RuntimeError(
                "Chưa tìm thấy trình duyệt Chromium (Chrome / Brave / Edge) hoặc bộ kết nối Google Flow trên máy."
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
            "browser": "Google Chrome",
            "used_default_browser": False,
            "profile": profile or "default",
            "message": "Đã mở cửa sổ đăng nhập Google. Sau khi đăng nhập xong, ứng dụng sẽ tự động sẵn sàng!",
        }

    def close_popup(self) -> bool:
        """Gracefully close the active login popup so Chromium flushes cookies to disk for verification."""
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
        time.sleep(0.4)
        return True

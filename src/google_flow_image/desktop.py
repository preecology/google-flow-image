"""Native desktop window launcher (macOS WKWebView via pywebview, with browser fallback)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from google_flow_image.platform_os import (
    apply_windows_app_id,
    default_user_output_dir,
    ensure_runtime_path,
)


def ensure_macos_path() -> None:
    """Backward-compatible wrapper that ensures standard tool paths are present on PATH."""
    ensure_runtime_path()


def default_desktop_output_dir() -> Path:
    """Resolve PFS default user output directory (preserving legacy Mac folder if present)."""
    return default_user_output_dir().resolve()


def find_free_port(host: str = "127.0.0.1", preferred: int = 8765) -> int:
    """Return preferred port if free, otherwise pick an available ephemeral localhost port."""
    for port in (preferred, *range(preferred + 1, preferred + 20), 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return int(sock.getsockname()[1])
            except OSError:
                continue
    raise RuntimeError("Không tìm được cổng localhost trống để khởi chạy PFS.")


def wait_for_server(url: str, timeout: float = 10.0) -> bool:
    """Wait until the local FastAPI server responds to /api/meta."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/meta", timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.12)
    return False


def _open_fallback_window(url: str) -> None:
    """Fallback when pywebview is unavailable: try Chromium --app window, else default browser."""
    from google_flow_image.auth_popup import find_chrome_binary

    preferred = find_chrome_binary()
    if preferred and Path(preferred).exists():
        subprocess.Popen(
            [preferred, f"--app={url}", "--window-size=1360,860"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return
    chrome_candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
    ]
    for candidate in chrome_candidates:
        if candidate and Path(candidate).exists():
            subprocess.Popen(
                [candidate, f"--app={url}", "--window-size=1360,860"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
    webbrowser.open(url)


def _apply_macos_app_branding() -> None:
    """Apply PFS AppIcon.icns and app name to Cocoa NSApplication on macOS."""
    if sys.platform != "darwin":
        return
    try:
        from AppKit import NSApplication, NSImage  # type: ignore[import-not-found]
        from Foundation import NSBundle  # type: ignore[import-not-found]

        bundle = NSBundle.mainBundle()
        if bundle is not None:
            info = bundle.localizedInfoDictionary() or bundle.infoDictionary()
            if info is not None:
                info["CFBundleName"] = "PFS"
                info["CFBundleDisplayName"] = "PFS"

        icon_env = os.environ.get("FLOW_IMG_APP_ICON", "").strip()
        icon_candidates = [
            Path(icon_env) if icon_env else None,
            Path("/Applications/PFS.app/Contents/Resources/AppIcon.icns"),
            Path.home() / "Applications/PFS.app/Contents/Resources/AppIcon.icns",
            Path("/Applications/Google Flow Image.app/Contents/Resources/AppIcon.icns"),
        ]
        for icon_path in icon_candidates:
            if icon_path and icon_path.exists():
                ns_img = NSImage.alloc().initWithContentsOfFile_(str(icon_path))
                if ns_img is not None:
                    NSApplication.sharedApplication().setApplicationIconImage_(ns_img)
                break
    except Exception:
        pass


def launch_desktop(
    *,
    output_dir: Path | None = None,
    preferred_port: int = 8765,
    host: str = "127.0.0.1",
) -> None:
    """Start the local FastAPI backend and open the native macOS/Windows desktop window."""
    ensure_runtime_path()
    apply_windows_app_id("com.preecology.pfs")
    resolved_out = (output_dir or default_desktop_output_dir()).resolve()
    resolved_out.mkdir(parents=True, exist_ok=True)

    port = find_free_port(host=host, preferred=preferred_port)
    url = f"http://{host}:{port}"

    from google_flow_image.server import create_app

    app = create_app(output_dir=resolved_out, desktop_mode=True)
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    # Prevent uvicorn from hijacking SIGINT inside a GUI app thread
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]

    thread = threading.Thread(target=server.run, name="pfs-http", daemon=True)
    thread.start()

    if not wait_for_server(url, timeout=12.0):
        raise RuntimeError(f"Không thể khởi chạy server cục bộ tại {url}")

    try:
        import webview  # type: ignore[import-not-found]
    except ImportError:
        _open_fallback_window(url)
        print(f"PFS đang chạy tại {url} (Nhấn Ctrl+C để thoát).")
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            server.should_exit = True
        return

    try:
        _apply_macos_app_branding()
        webview.create_window(
            title="PFS",
            url=url,
            width=1380,
            height=880,
            min_size=(980, 680),
            background_color="#0b0d13",
            text_select=True,
        )
        webview.start(func=_apply_macos_app_branding, debug=False)
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)

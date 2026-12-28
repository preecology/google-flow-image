"""Tests for macOS .app bundle builder, ICNS icon format, desktop helpers, and Finder endpoints."""

from __future__ import annotations

import importlib.util
import plistlib
import stat
import struct
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from google_flow_image.desktop import ensure_macos_path, find_free_port
from google_flow_image.server import create_app


def _load_build_app_module():
    script = Path(__file__).resolve().parent.parent / "macos" / "build_app.py"
    spec = importlib.util.spec_from_file_location("build_app", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_macos_app_bundle_structure_and_valid_icns(tmp_path: Path) -> None:
    mod = _load_build_app_module()
    fake_venv = tmp_path / "venv"
    (fake_venv / "bin").mkdir(parents=True)

    bundle = mod.build_macos_app(dest_dir=tmp_path / "Applications", venv_dir=fake_venv)
    assert bundle.name == "Google Flow Image.app"
    assert bundle.is_dir()

    # Verify Info.plist
    plist_path = bundle / "Contents" / "Info.plist"
    assert plist_path.exists()
    with plist_path.open("rb") as fh:
        plist = plistlib.load(fh)
    assert plist["CFBundleName"] == "Google Flow Image"
    assert plist["CFBundleExecutable"] == "GoogleFlowImage"
    assert plist["CFBundleIconFile"] == "AppIcon"
    assert plist["NSHighResolutionCapable"] is True

    # Verify valid Apple ICNS container header + 4 PNG icon sizes
    icns_bytes = (bundle / "Contents" / "Resources" / "AppIcon.icns").read_bytes()
    assert icns_bytes[:4] == b"icns"
    total_len = struct.unpack(">I", icns_bytes[4:8])[0]
    assert total_len == len(icns_bytes)

    tags: list[bytes] = []
    offset = 8
    while offset < len(icns_bytes):
        tag = icns_bytes[offset : offset + 4]
        chunk_len = struct.unpack(">I", icns_bytes[offset + 4 : offset + 8])[0]
        payload = icns_bytes[offset + 8 : offset + chunk_len]
        assert payload[:8] == b"\x89PNG\r\n\x1a\n"
        tags.append(tag)
        offset += chunk_len
    assert tags == [b"ic07", b"ic08", b"ic09", b"ic10"]

    # Verify launcher script is executable, exports AppIcon, and points to venv
    launcher = bundle / "Contents" / "MacOS" / "GoogleFlowImage"
    assert launcher.exists()
    assert launcher.stat().st_mode & stat.S_IXUSR
    launcher_text = launcher.read_text(encoding="utf-8")
    assert str(fake_venv / "bin" / "flow-img") in launcher_text
    assert "/opt/homebrew/bin" in launcher_text
    assert "FLOW_IMG_APP_ICON" in launcher_text


def test_desktop_helpers_path_and_port() -> None:
    ensure_macos_path()
    port = find_free_port(preferred=18765)
    assert 1024 <= port <= 65535


def test_auth_popup_profile_resolution_and_args(tmp_path: Path) -> None:
    from google_flow_image.auth_popup import build_popup_chrome_args, resolve_gflow_profile_dir

    fake_home = tmp_path / "gflow_home"
    pdir, pname = resolve_gflow_profile_dir(None, home=fake_home)
    assert pname == "default"
    assert pdir == (fake_home / "profile_default").resolve()
    assert (pdir / ".gflow_browser_strategy").read_text(encoding="utf-8") == "chrome"
    assert 'default_profile = "default"' in (fake_home / "config.toml").read_text(encoding="utf-8")

    # Respects existing config.toml default_profile
    (fake_home / "config.toml").write_text('default_profile = "agency"\n', encoding="utf-8")
    pdir2, pname2 = resolve_gflow_profile_dir(None, home=fake_home)
    assert pname2 == "agency"
    assert pdir2 == (fake_home / "profile_agency").resolve()

    # Frameless Chrome --app popup args on macOS include --use-mock-keychain and no automation flags
    args = build_popup_chrome_args("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", pdir2, platform="darwin")
    assert any(a.startswith("--app=https://labs.google/fx/tools/flow") for a in args)
    assert "--use-mock-keychain" in args
    assert not any("remote-debugging" in a for a in args)

    # Detect macOS default HTTPS browser from LaunchServices plist
    from google_flow_image.auth_popup import detect_macos_default_browser_bundle_id

    ls_dir = tmp_path / "mac_home" / "Library" / "Preferences" / "com.apple.LaunchServices"
    ls_dir.mkdir(parents=True)
    with (ls_dir / "com.apple.launchservices.secure.plist").open("wb") as fh:
        plistlib.dump({"LSHandlers": [{"LSHandlerURLScheme": "https", "LSHandlerRoleAll": "com.brave.browser"}]}, fh)
    assert detect_macos_default_browser_bundle_id(home=tmp_path / "mac_home") == "com.brave.browser"


def test_server_desktop_meta_open_folder_and_login(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path, desktop_mode=True)
    client = TestClient(app)

    meta = client.get("/api/meta").json()
    assert meta["desktop_mode"] is True
    assert "platform" in meta

    with patch("google_flow_image.server.subprocess.Popen") as popen_mock:
        r = client.post("/api/system/open-folder")
        assert r.status_code == 200
        assert popen_mock.called

    # Chrome App-Mode Popup launch path (no external Python CLI window)
    fake_profile_dir = tmp_path / "gflow_home" / "profile_default"
    fake_profile_dir.mkdir(parents=True)
    with patch("google_flow_image.auth_popup.find_chrome_binary", return_value="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"), patch(
        "google_flow_image.auth_popup.resolve_gflow_profile_dir", return_value=(fake_profile_dir, "default")
    ), patch("google_flow_image.auth_popup.subprocess.Popen") as popen_mock:
        popen_mock.return_value.poll.return_value = None
        r_login = client.post("/api/auth/login")
        assert r_login.status_code == 200
        data = r_login.json()
        assert data["mode"] == "app_popup"
        args = popen_mock.call_args[0][0]
        assert any(a.startswith("--app=") for a in args)
        assert f"--user-data-dir={fake_profile_dir}" in args

        # Complete endpoint closes popup and verifies status
        r_done = client.post("/api/auth/login/complete")
        assert r_done.status_code == 200
        assert popen_mock.return_value.terminate.called

    # Fallback path if Chrome binary isn't found
    with patch("google_flow_image.auth_popup.find_chrome_binary", return_value=None), patch(
        "google_flow_image.auth_popup.shutil.which", return_value="/usr/local/bin/gflow"
    ), patch("google_flow_image.auth_popup.subprocess.Popen") as popen_mock:
        r_fb = client.post("/api/auth/login")
        assert r_fb.status_code == 200
        assert r_fb.json()["mode"] == "gflow_cli"
        assert popen_mock.call_args[0][0] == ["/usr/local/bin/gflow", "auth", "login", "--browser", "chrome"]

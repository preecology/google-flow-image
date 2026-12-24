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

    # Verify launcher script is executable and points to venv
    launcher = bundle / "Contents" / "MacOS" / "GoogleFlowImage"
    assert launcher.exists()
    assert launcher.stat().st_mode & stat.S_IXUSR
    launcher_text = launcher.read_text(encoding="utf-8")
    assert str(fake_venv / "bin" / "flow-img") in launcher_text
    assert "/opt/homebrew/bin" in launcher_text


def test_desktop_helpers_path_and_port() -> None:
    ensure_macos_path()
    port = find_free_port(preferred=18765)
    assert 1024 <= port <= 65535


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

    with patch("google_flow_image.server.shutil.which", return_value="/usr/local/bin/gflow"), patch(
        "google_flow_image.server.subprocess.Popen"
    ) as popen_mock:
        r_login = client.post("/api/auth/login")
        assert r_login.status_code == 200
        args = popen_mock.call_args[0][0]
        assert args == ["/usr/local/bin/gflow", "auth", "login", "--browser", "chrome"]

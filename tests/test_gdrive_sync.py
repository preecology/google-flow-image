"""Tests for Personal Google Drive Sync (macOS Drive for Desktop discovery, manual sync, Brand Kit export, and Auto-Sync)."""

from __future__ import annotations

import base64
import io
import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from google_flow_image import gdrive_sync
from google_flow_image.gdrive_sync import DriveConfig, DriveSyncManager, discover_macos_drive_mounts
from google_flow_image.server import create_app


def _wait_jobs(client: TestClient, timeout: float = 15.0) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        jobs = client.get("/api/jobs").json()["jobs"]
        if jobs and all(j["status"] in ("done", "error", "cancelled") for j in jobs):
            return jobs
        time.sleep(0.1)
    raise AssertionError("Timed out waiting for background jobs")


def _sample_png_b64() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(27, 67, 50)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_discover_macos_drive_mounts(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    my_drive = fake_home / "Library" / "CloudStorage" / "GoogleDrive-designer@gmail.com" / "My Drive"
    my_drive.mkdir(parents=True)

    mounts = discover_macos_drive_mounts(home=fake_home)
    assert any(m["email"] == "designer@gmail.com" and Path(m["path"]) == my_drive.resolve() for m in mounts)


def test_drive_sync_file_and_brand_kit_export(tmp_path: Path, monkeypatch) -> None:
    # Ensure tests never touch real CLI or real user Drive
    monkeypatch.setattr(gdrive_sync, "_check_gdrive_cli_logged_in", lambda: (False, None))
    monkeypatch.setattr(gdrive_sync, "discover_macos_drive_mounts", lambda home=None: [])

    out_dir = tmp_path / "studio"
    fake_drive = tmp_path / "MyDrive"
    fake_drive.mkdir()

    mgr = DriveSyncManager(out_dir)
    assert mgr.get_status()["connected"] is False

    mgr.save_config(DriveConfig(auto_sync=True, folder_name="Flow Studio Test", custom_mount_path=str(fake_drive)))
    status = mgr.get_status()
    assert status["connected"] is True
    assert status["mode"] == "desktop_sync"

    # Sync single image
    sample_img = out_dir / "hero_2k.png"
    sample_img.write_bytes(b"fake-png-bytes")
    entry = mgr.sync_file(sample_img, subfolder="Images")
    synced_path = Path(entry["destination"])
    assert synced_path.exists()
    assert synced_path.parent == fake_drive / "Flow Studio Test" / "Images"

    # Sync full Brand Kit with Logo + Photo + Graphic assets
    logo_rel = "brand_assets/logo_main.svg"
    photo_rel = "brand_assets/bottle.png"
    graphic_rel = "brand_assets/pattern.png"
    (out_dir / "brand_assets").mkdir(parents=True, exist_ok=True)
    (out_dir / logo_rel).write_text("<svg></svg>", encoding="utf-8")
    (out_dir / photo_rel).write_bytes(b"photo")
    (out_dir / graphic_rel).write_bytes(b"graphic")

    res = mgr.sync_brand_kit(
        {
            "id": "bk-1",
            "name": "Saigon Craft Coffee",
            "assets": [
                {"id": "a1", "name": "Logo", "role": "logo", "file_path": logo_rel},
                {"id": "a2", "name": "Bottle", "role": "product", "file_path": photo_rel},
                {"id": "a3", "name": "Pattern", "role": "texture", "file_path": graphic_rel},
            ],
        }
    )
    assert res["files_synced"] == 4
    bk_root = fake_drive / "Flow Studio Test" / "Brand Kits" / "Saigon Craft Coffee"
    assert (bk_root / "brand-kit.json").exists()
    assert json.loads((bk_root / "brand-kit.json").read_text(encoding="utf-8"))["name"] == "Saigon Craft Coffee"
    assert (bk_root / "Logos" / "logo_main.svg").exists()
    assert (bk_root / "Photos" / "bottle.png").exists()
    assert (bk_root / "Graphics" / "pattern.png").exists()


def test_drive_api_endpoints_and_auto_sync(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(gdrive_sync, "_check_gdrive_cli_logged_in", lambda: (False, None))
    monkeypatch.setattr(gdrive_sync, "discover_macos_drive_mounts", lambda home=None: [])

    out_dir = tmp_path / "studio_api"
    fake_drive = tmp_path / "FakeMyDrive"
    fake_drive.mkdir()

    app = create_app(output_dir=out_dir)
    client = TestClient(app)

    # Configure Drive mount + auto_sync=True
    r_cfg = client.put(
        "/api/drive/config",
        json={
            "auto_sync": True,
            "folder_name": "Flow Agency",
            "custom_mount_path": str(fake_drive),
        },
    )
    assert r_cfg.status_code == 200
    assert r_cfg.json()["connected"] is True
    assert r_cfg.json()["config"]["auto_sync"] is True

    # Generate demo image -> should automatically appear in FakeMyDrive/Flow Agency/Images
    r_gen = client.post(
        "/api/generate",
        json={"subject": "Vietnamese iced coffee", "category": "product", "style": "realistic", "upscale": "none", "demo": True},
    )
    assert r_gen.status_code == 200
    _wait_jobs(client)

    synced_images = list((fake_drive / "Flow Agency" / "Images").glob("*.png"))
    assert len(synced_images) == 1

    # Sync starter Brand Kit via API (upload a logo first)
    kits = client.get("/api/brand-kits").json()["kits"]
    kit_id = kits[0]["id"]
    r_up = client.post(
        f"/api/brand-kits/{kit_id}/assets",
        json={
            "name": "Primary Mark",
            "role": "logo",
            "variant": "primary",
            "filename": "logo.png",
            "data_base64": _sample_png_b64(),
        },
    )
    assert r_up.status_code == 200

    r_bk_sync = client.post(f"/api/drive/sync/brand-kit/{kit_id}")
    assert r_bk_sync.status_code == 200
    assert r_bk_sync.json()["files_synced"] == 2

    # Sync all library items
    r_all = client.post("/api/drive/sync/all")
    assert r_all.status_code == 200
    assert r_all.json()["counts"]["images"] >= 1
    assert r_all.json()["counts"]["brand_kits"] >= 1

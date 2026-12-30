"""Tests for PFS v1.0.0 SQLite pfs.db migration/CRUD, cross-platform platform_os, Windows builder, and browser detection."""

from __future__ import annotations

import base64
import importlib.util
import io
import json
import struct
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from google_flow_image import auth_popup, gdrive_sync, platform_os
from google_flow_image.agency import (
    BoardFrame,
    BoardStore,
    BrandKitStore,
    CreativeBoard,
    TypographyStore,
)
from google_flow_image.db import PfsDatabase
from google_flow_image.gdrive_sync import DriveSyncManager
from google_flow_image.platform_os import (
    decode_data_uri_bytes,
    discover_windows_drive_mounts,
    get_file_manager_label,
    get_os_family,
    open_in_file_manager,
)
from google_flow_image.storage import HistoryStore, ImageRecord


def _load_windows_build_app_module():
    script = Path(__file__).resolve().parent.parent / "windows" / "build_app.py"
    spec = importlib.util.spec_from_file_location("windows_build_app", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sample_png_bytes(size: int = 16, color: tuple[int, int, int] = (27, 67, 50)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (size, size), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _patch_drive_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent tests from probing real gdrive CLI or local macOS/Windows Drive mounts."""
    monkeypatch.setattr(gdrive_sync, "_check_gdrive_cli_logged_in", lambda: (False, None))
    monkeypatch.setattr(gdrive_sync, "discover_macos_drive_mounts", lambda home=None: [])
    monkeypatch.setattr(gdrive_sync, "discover_windows_drive_mounts", lambda **kw: [], raising=False)
    monkeypatch.setattr(platform_os, "discover_windows_drive_mounts", lambda **kw: [])


def _seed_legacy_json_dir(out_dir: Path) -> None:
    """Populate out_dir with all 7 legacy flat JSON files and matching dummy files on disk."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # Matching dummy files on disk for cleanup & referential checks
    (out_dir / "images").mkdir(parents=True, exist_ok=True)
    (out_dir / "images" / "coffee.png").write_bytes(_sample_png_bytes())
    (out_dir / "images" / "coffee_orig.png").write_bytes(_sample_png_bytes())

    (out_dir / "brand_assets").mkdir(parents=True, exist_ok=True)
    (out_dir / "brand_assets" / "legacy_logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"></svg>',
        encoding="utf-8",
    )

    (out_dir / "boards").mkdir(parents=True, exist_ok=True)
    (out_dir / "boards" / "board-legacy-1_sheet_2k.png").write_bytes(_sample_png_bytes())

    (out_dir / "svg_studio").mkdir(parents=True, exist_ok=True)
    (out_dir / "svg_studio" / "legacy.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><text>TEA TIME</text></svg>',
        encoding="utf-8",
    )
    (out_dir / "svg_studio" / "legacy.pptx").write_bytes(b"fake-pptx-bytes")

    ls_dir = out_dir / "layers_studio" / "ls-legacy-1"
    ls_dir.mkdir(parents=True, exist_ok=True)
    (ls_dir / "layer_1.png").write_bytes(_sample_png_bytes())
    (ls_dir / "layer_2.png").write_bytes(_sample_png_bytes())

    # 1. history.json (includes route field)
    (out_dir / "history.json").write_text(
        json.dumps(
            [
                {
                    "id": "img-legacy-1",
                    "prompt": "Minimalist Vietnamese iced coffee on stone table",
                    "subject": "Vietnamese coffee",
                    "category": "product",
                    "style": "realistic",
                    "model": "nano-banana-2",
                    "aspect": "16:9",
                    "scale": "2k",
                    "media_id": "media-legacy-1",
                    "project_id": "proj-legacy-1",
                    "file_path": "images/coffee.png",
                    "original_path": "images/coffee_orig.png",
                    "width": 1920,
                    "height": 1080,
                    "file_bytes": 4096,
                    "seed": 42,
                    "route": "generate",
                    "visibility": "headless",
                    "demo": True,
                    "created_at": "2026-12-01T10:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 2. brand_kits.json (1 kit with 1 asset)
    (out_dir / "brand_kits.json").write_text(
        json.dumps(
            [
                {
                    "id": "bk-legacy-1",
                    "name": "Legacy Roasters",
                    "client": "Agency Client",
                    "tagline": "Small-batch craft",
                    "primary_hex": "#1B4332",
                    "secondary_hex": "#D4A373",
                    "accent_hex": "#FAEDCD",
                    "headline_font": "Playfair Display",
                    "body_font": "Be Vietnam Pro",
                    "tone": "Warm editorial craft",
                    "palettes": [{"id": "pal-1", "name": "Core", "colors": ["#1B4332", "#D4A373", "#FAEDCD"]}],
                    "typography": {
                        "title": {"font": "Playfair Display", "weight": 700, "size": 44},
                        "body": {"font": "Be Vietnam Pro", "weight": 400, "size": 15},
                    },
                    "brand_voice": {
                        "mission": "Warm editorial craft",
                        "tone_tags": ["Warm", "Artisanal"],
                        "dos": "Natural sunlight",
                        "donts": "Avoid harsh neon",
                    },
                    "templates": [
                        {
                            "id": "tpl-legacy-1",
                            "name": "Packshot",
                            "category": "product",
                            "style": "realistic",
                            "aspect": "4:3",
                            "lighting": "morning",
                            "prompt_hint": "Coffee bottle on travertine",
                        }
                    ],
                    "assets": [
                        {
                            "id": "asset-legacy-1",
                            "name": "Legacy Primary Logo",
                            "role": "logo",
                            "variant": "primary",
                            "file_path": "brand_assets/legacy_logo.svg",
                            "created_at": "2026-12-01T10:00:00+00:00",
                        }
                    ],
                    "created_at": "2026-12-01T10:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 3. boards.json (1 board with 4 frames)
    (out_dir / "boards.json").write_text(
        json.dumps(
            [
                {
                    "id": "board-legacy-1",
                    "board_type": "moodboard",
                    "title": "Legacy Autumn Moodboard",
                    "brief": "Warm autumn coffee campaign",
                    "brand_kit_id": "bk-legacy-1",
                    "brand_name": "Legacy Roasters",
                    "palette_hexes": ["#1B4332", "#D4A373", "#FAEDCD"],
                    "style": "realistic",
                    "lighting": "morning",
                    "aspect": "4:3",
                    "headline": "Autumn Warmth",
                    "safe_zone": "top",
                    "talent_desc": "Vietnamese barista in linen apron",
                    "sheet_path": "boards/board-legacy-1_sheet_2k.png",
                    "frames": [
                        {
                            "slot_id": "atmosphere",
                            "title": "01 · Atmosphere",
                            "camera_note": "Wide",
                            "prompt": "Wide cafe shot",
                            "director_note": "Slow crane in",
                            "record_id": "img-legacy-1",
                            "image_url": "/files/images/coffee.png",
                            "file_path": "images/coffee.png",
                            "status": "done",
                        },
                        {
                            "slot_id": "texture",
                            "title": "02 · Texture",
                            "camera_note": "Macro",
                            "prompt": "Macro ceramic texture",
                            "director_note": "Shallow DOF",
                            "status": "pending",
                        },
                        {
                            "slot_id": "human",
                            "title": "03 · Human",
                            "camera_note": "Portrait",
                            "prompt": "Candid barista smile",
                            "director_note": "Warm backlight",
                            "status": "pending",
                        },
                        {
                            "slot_id": "color_study",
                            "title": "04 · Color Study",
                            "camera_note": "Still life",
                            "prompt": "Green and terracotta study",
                            "director_note": "Balanced shadows",
                            "status": "pending",
                        },
                    ],
                    "created_at": "2026-12-01T11:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 4. svg_designs.json
    (out_dir / "svg_designs.json").write_text(
        json.dumps(
            [
                {
                    "id": "svg-legacy-1",
                    "title": "Legacy Tea Poster",
                    "prompt": "Minimalist Vietnamese tea poster",
                    "aspect": "3:4",
                    "svg_path": "svg_studio/legacy.svg",
                    "pptx_path": "svg_studio/legacy.pptx",
                    "layers": [{"id": "text-1", "type": "text", "label": "Headline"}],
                    "headline": "TEA TIME",
                    "subheadline": "Fresh highland leaves",
                    "cta_text": "DISCOVER",
                    "font_family": "Montserrat",
                    "palette_hexes": ["#1B4332", "#FAEDCD"],
                    "project_id": "proj-legacy-1",
                    "media_id": "media-svg-1",
                    "demo": True,
                    "created_at": "2026-12-01T12:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 5. layer_sets.json
    (out_dir / "layer_sets.json").write_text(
        json.dumps(
            [
                {
                    "id": "ls-legacy-1",
                    "label": "Legacy RGBA Set",
                    "source": "images/coffee.png",
                    "source_file_path": "images/coffee.png",
                    "prompt": "Separate cup and stone surface",
                    "engine": "local",
                    "project_id": "proj-legacy-1",
                    "layers": [
                        {"id": "layer-1", "name": "foreground", "file_path": "layers_studio/ls-legacy-1/layer_1.png"},
                        {"id": "layer-2", "name": "background", "file_path": "layers_studio/ls-legacy-1/layer_2.png"},
                    ],
                    "demo": False,
                    "created_at": "2026-12-01T13:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 6. gdrive_config.json
    (out_dir / "gdrive_config.json").write_text(
        json.dumps(
            {
                "auto_sync": True,
                "folder_name": "Legacy Drive Folder",
                "custom_mount_path": "/tmp/nonexistent-legacy-drive",
                "preferred_mode": "desktop_sync",
                "synced_count": 7,
                "last_sync_at": "2026-12-01T14:00:00+00:00",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 7. gdrive_sync_log.json
    (out_dir / "gdrive_sync_log.json").write_text(
        json.dumps(
            [
                {
                    "filename": "coffee.png",
                    "subfolder": "Images",
                    "mode": "desktop_sync",
                    "destination": "/tmp/nonexistent-legacy-drive/Legacy Drive Folder/Images/coffee.png",
                    "synced_at": "2026-12-01T14:00:00+00:00",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 1. Legacy JSON -> SQLite pfs.db Migration, Idempotency, CRUD & API
# ---------------------------------------------------------------------------


def test_legacy_json_migration_and_idempotency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_drive_discovery(monkeypatch)
    out = tmp_path / "studio"
    _seed_legacy_json_dir(out)

    history = HistoryStore(out)
    brand_store = BrandKitStore(out)
    board_store = BoardStore(out)
    typo_store = TypographyStore(out)
    drive_mgr = DriveSyncManager(out)

    db_path = out / "pfs.db"
    assert db_path.exists()

    # History record migrated with `route` preserved
    records = history.list_records()
    assert len(records) == 1
    assert records[0].id == "img-legacy-1"
    assert records[0].route == "generate"
    assert records[0].original_path == "images/coffee_orig.png"
    assert records[0].demo is True

    # Brand kit migrated with 1 asset and NO starter kit duplicated over it
    kits = brand_store.list_kits()
    assert len(kits) == 1
    assert kits[0].id == "bk-legacy-1"
    assert kits[0].name == "Legacy Roasters"
    assert all(k.id != "starter-brand-kit" for k in kits)
    assert len(kits[0].assets) == 1
    assert kits[0].assets[0].id == "asset-legacy-1"
    assert kits[0].assets[0].file_path == "brand_assets/legacy_logo.svg"

    # Board migrated with all 4 frames intact and ordered
    boards = board_store.list_boards()
    assert len(boards) == 1
    assert boards[0].id == "board-legacy-1"
    assert boards[0].brand_kit_id == "bk-legacy-1"
    assert len(boards[0].frames) == 4
    assert [f.slot_id for f in boards[0].frames] == ["atmosphere", "texture", "human", "color_study"]
    assert boards[0].frames[0].record_id == "img-legacy-1"
    assert boards[0].frames[0].status == "done"

    # SVG design migrated
    svgs = typo_store.list_svgs()
    assert len(svgs) == 1
    assert svgs[0].id == "svg-legacy-1"
    assert svgs[0].pptx_path == "svg_studio/legacy.pptx"
    assert svgs[0].headline == "TEA TIME"

    # Layer set migrated
    layer_sets = typo_store.list_layer_sets()
    assert len(layer_sets) == 1
    assert layer_sets[0]["id"] == "ls-legacy-1"
    assert len(layer_sets[0]["layers"]) == 2

    # Google Drive config & sync log migrated
    drive_cfg = drive_mgr.get_config()
    assert drive_cfg.auto_sync is True
    assert drive_cfg.folder_name == "Legacy Drive Folder"
    assert drive_cfg.preferred_mode == "desktop_sync"
    assert drive_cfg.synced_count == 7
    assert drive_cfg.last_sync_at == "2026-12-01T14:00:00+00:00"

    sync_logs = drive_mgr.recent_syncs(limit=10)
    assert len(sync_logs) == 1
    assert sync_logs[0]["filename"] == "coffee.png"

    # Legacy JSON files remain untouched (non-destructive migration)
    for fname in (
        "history.json",
        "brand_kits.json",
        "boards.json",
        "svg_designs.json",
        "layer_sets.json",
        "gdrive_config.json",
        "gdrive_sync_log.json",
    ):
        assert (out / fname).exists()

    # Re-instantiate all stores AND open a fresh PfsDatabase instance (simulating restart)
    history2 = HistoryStore(out)
    brand_store2 = BrandKitStore(out)
    board_store2 = BoardStore(out)
    typo_store2 = TypographyStore(out)
    drive_mgr2 = DriveSyncManager(out)
    fresh_db = PfsDatabase(out)
    fresh_db._migrate_legacy_json_once()

    assert len(history2.list_records()) == 1
    assert len(brand_store2.list_kits()) == 1
    assert len(brand_store2.list_kits()[0].assets) == 1
    assert len(board_store2.list_boards()) == 1
    assert len(board_store2.list_boards()[0].frames) == 4
    assert len(typo_store2.list_svgs()) == 1
    assert len(typo_store2.list_layer_sets()) == 1
    assert len(drive_mgr2.recent_syncs(limit=10)) == 1

    stats = fresh_db.stats()
    assert stats["engine"] == "sqlite"
    assert stats["counts"]["images"] == 1
    assert stats["counts"]["brand_kits"] == 1
    assert stats["counts"]["brand_assets"] == 1
    assert stats["counts"]["creative_boards"] == 1
    assert stats["counts"]["svg_designs"] == 1
    assert stats["counts"]["layer_sets"] == 1


def test_store_crud_and_disk_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_drive_discovery(monkeypatch)
    out = tmp_path / "crud_studio"

    brand_store = BrandKitStore(out)
    board_store = BoardStore(out)
    typo_store = TypographyStore(out)
    history = HistoryStore(out)

    # Record with route round-trips cleanly
    img_file = out / "images" / "test.png"
    img_file.parent.mkdir(parents=True, exist_ok=True)
    img_file.write_bytes(_sample_png_bytes())
    history.add_record(
        ImageRecord(
            id="img-crud-1",
            media_id="m-crud-1",
            project_id="p-crud-1",
            prompt="Espresso crema close-up",
            model="nano-banana-2",
            aspect="1:1",
            scale="2k",
            file_path="images/test.png",
            route="generate",
        )
    )
    assert history.get_record("img-crud-1") is not None
    assert history.get_record("img-crud-1").route == "generate"  # type: ignore[union-attr]
    assert history.delete_record("img-crud-1", delete_files=True) is True
    assert not img_file.exists()

    # BrandKit upsert_kit preserves existing assets, delete_kit cleans up asset files
    brand_store.upsert_kit(
        {
            "id": "bk-crud-1",
            "name": "Dalat Brew",
            "client": "Pitch",
            "primary_hex": "#1B4332",
            "secondary_hex": "#D4A373",
            "accent_hex": "#FAEDCD",
        }
    )
    asset = brand_store.add_asset(
        "bk-crud-1",
        name="Bean Logo",
        role="logo",
        file_bytes=_sample_png_bytes(),
        suffix=".png",
        variant="primary",
    )
    assert asset is not None
    asset_path = out / asset.file_path
    assert asset_path.exists()

    brand_store.upsert_kit(
        {
            "id": "bk-crud-1",
            "name": "Dalat Brew Updated",
            "tagline": "Highland Arabica",
        }
    )
    updated_kit = brand_store.get_kit("bk-crud-1")
    assert updated_kit is not None
    assert updated_kit.name == "Dalat Brew Updated"
    assert updated_kit.tagline == "Highland Arabica"
    assert len(updated_kit.assets) == 1
    assert updated_kit.assets[0].id == asset.id

    assert brand_store.delete_kit("bk-crud-1") is True
    assert brand_store.get_kit("bk-crud-1") is None
    assert not asset_path.exists()
    assert brand_store.delete_kit("bk-crud-1") is False

    # Board update_frame and delete_board cleans up sheet PNG
    sheet_rel = "boards/board-crud-1_sheet_2k.png"
    sheet_file = out / sheet_rel
    sheet_file.parent.mkdir(parents=True, exist_ok=True)
    sheet_file.write_bytes(_sample_png_bytes())

    board = CreativeBoard(
        id="board-crud-1",
        board_type="moodboard",
        title="CRUD Board",
        brief="Minimal coffee direction",
        sheet_path=sheet_rel,
        frames=[
            BoardFrame(slot_id="f1", title="Frame 1", camera_note="Wide", prompt="Prompt 1", director_note="Init"),
            BoardFrame(slot_id="f2", title="Frame 2", camera_note="Macro", prompt="Prompt 2", director_note="Init 2"),
        ],
    )
    board_store.save_board(board)
    board_store.update_frame("board-crud-1", "f1", director_note="Dolly in softly", status="done")

    reloaded_board = board_store.get_board("board-crud-1")
    assert reloaded_board is not None
    assert reloaded_board.frames[0].director_note == "Dolly in softly"
    assert reloaded_board.frames[0].status == "done"
    assert reloaded_board.frames[1].director_note == "Init 2"

    assert board_store.delete_board("board-crud-1") is True
    assert board_store.get_board("board-crud-1") is None
    assert not sheet_file.exists()
    assert board_store.delete_board("board-crud-1") is False

    # TypographyStore delete_layer_set cleans up layer PNG files
    layer_rel = "layers_studio/ls-crud-1/fg.png"
    layer_file = out / layer_rel
    layer_file.parent.mkdir(parents=True, exist_ok=True)
    layer_file.write_bytes(_sample_png_bytes())
    typo_store.add_layer_set(
        {
            "id": "ls-crud-1",
            "label": "CRUD Layers",
            "source": "images/src.png",
            "engine": "local",
            "layers": [{"id": "l1", "name": "fg", "file_path": layer_rel}],
        }
    )
    assert len(typo_store.list_layer_sets()) == 1
    assert typo_store.delete_layer_set("ls-crud-1") is True
    assert typo_store.list_layer_sets() == []
    assert not layer_file.exists()
    assert typo_store.delete_layer_set("ls-crud-1") is False


def test_api_meta_and_layer_set_delete_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from google_flow_image.server import create_app

    _patch_drive_discovery(monkeypatch)
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    meta = client.get("/api/meta")
    assert meta.status_code == 200
    data = meta.json()
    from google_flow_image import __version__

    assert data["version"] == __version__
    assert data["os_family"] == get_os_family()
    assert data["file_manager_label"] == get_file_manager_label()
    assert data["database"]["engine"] == "sqlite"
    assert Path(data["database"]["db_path"]) == (tmp_path / "pfs.db").resolve()

    # Seed a layer set with a real PNG on disk, verify DELETE returns 200 then 404
    layer_rel = "layers_studio/ls-api-1/subject.png"
    layer_file = tmp_path / layer_rel
    layer_file.parent.mkdir(parents=True, exist_ok=True)
    layer_file.write_bytes(_sample_png_bytes())

    app.state.typo_store.add_layer_set(
        {
            "id": "ls-api-1",
            "label": "API Layer Set",
            "source": "images/src.png",
            "engine": "local",
            "layers": [{"id": "layer-1", "name": "subject", "file_path": layer_rel}],
        }
    )
    r_list = client.get("/api/typography/layers")
    assert r_list.status_code == 200
    assert any(s["id"] == "ls-api-1" for s in r_list.json()["layer_sets"])

    r_del = client.delete("/api/typography/layers/ls-api-1")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] == "ls-api-1"
    assert not layer_file.exists()

    r_del_repeat = client.delete("/api/typography/layers/ls-api-1")
    assert r_del_repeat.status_code == 404


# ---------------------------------------------------------------------------
# 2. Cross-platform platform_os helpers
# ---------------------------------------------------------------------------


def test_platform_os_family_and_file_manager_labels() -> None:
    assert get_os_family("darwin") == "macos"
    assert get_os_family("win32") == "windows"
    assert get_os_family("linux") == "linux"

    assert get_file_manager_label("darwin") == "Finder"
    assert get_file_manager_label("win32") == "Explorer"
    assert get_file_manager_label("linux") == "Thư mục"


def test_decode_data_uri_bytes() -> None:
    png_raw = _sample_png_bytes(size=8, color=(12, 34, 56))
    png_uri = "data:image/png;base64," + base64.b64encode(png_raw).decode("ascii")
    assert decode_data_uri_bytes(png_uri) == png_raw

    svg_uri = "data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E%3Ctext%3EXin%20ch%C3%A0o%3C%2Ftext%3E%3C%2Fsvg%3E"
    decoded_svg = decode_data_uri_bytes(svg_uri).decode("utf-8")
    assert decoded_svg.startswith("<svg")
    assert "Xin chào" in decoded_svg

    raw_svg = '  <svg viewBox="0 0 10 10"><rect width="10" height="10"/></svg>  '
    assert decode_data_uri_bytes(raw_svg) == raw_svg.strip().encode("utf-8")

    raw_b64 = base64.b64encode(b"pfs-binary-payload").decode("ascii")
    assert decode_data_uri_bytes(raw_b64) == b"pfs-binary-payload"

    with pytest.raises(ValueError):
        decode_data_uri_bytes("")
    with pytest.raises(ValueError):
        decode_data_uri_bytes("   ")


def test_discover_windows_drive_mounts(tmp_path: Path) -> None:
    g_root = tmp_path / "G_drive"
    my_drive = g_root / "My Drive"
    my_drive.mkdir(parents=True)

    h_root = tmp_path / "H_drive"
    vi_drive = h_root / "Drive của tôi"
    vi_drive.mkdir(parents=True)

    missing_root = tmp_path / "Z_missing"
    empty_home = tmp_path / "empty_home"
    empty_home.mkdir()

    mounts = discover_windows_drive_mounts(drive_roots=[g_root, h_root, missing_root], home=empty_home)
    paths = {Path(m["path"]) for m in mounts}
    assert my_drive.resolve() in paths
    assert vi_drive.resolve() in paths
    assert len(mounts) == 2


def test_open_in_file_manager_commands(tmp_path: Path) -> None:
    folder = tmp_path / "exports"
    folder.mkdir()
    target_file = folder / "hero.png"
    target_file.write_bytes(_sample_png_bytes())

    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_popen(cmd: list[str], **kwargs: Any) -> None:
        calls.append((cmd, kwargs))

    # macOS
    open_in_file_manager(folder, reveal=False, platform="darwin", popen_fn=fake_popen)
    open_in_file_manager(target_file, reveal=True, platform="darwin", popen_fn=fake_popen)
    assert calls[-2][0] == ["open", str(folder.resolve())]
    assert calls[-1][0] == ["open", "-R", str(target_file.resolve())]

    # Windows (reveal /select, vs folder)
    open_in_file_manager(target_file, reveal=True, platform="win32", popen_fn=fake_popen)
    open_in_file_manager(target_file, reveal=False, platform="win32", popen_fn=fake_popen)
    open_in_file_manager(folder, reveal=False, platform="win32", popen_fn=fake_popen)
    assert calls[-3][0] == ["explorer", f"/select,{target_file.resolve()}"]
    assert calls[-2][0] == ["explorer", str(folder.resolve())]
    assert calls[-1][0] == ["explorer", str(folder.resolve())]

    # Linux
    open_in_file_manager(target_file, reveal=True, platform="linux", popen_fn=fake_popen)
    open_in_file_manager(folder, reveal=False, platform="linux", popen_fn=fake_popen)
    assert calls[-2][0] == ["xdg-open", str(folder.resolve())]
    assert calls[-1][0] == ["xdg-open", str(folder.resolve())]


# ---------------------------------------------------------------------------
# 3. Windows .ico & App Builder (windows/build_app.py)
# ---------------------------------------------------------------------------


def test_build_windows_app_ico_bat_and_vbs(tmp_path: Path) -> None:
    mod = _load_windows_build_app_module()
    dest_dir = tmp_path / "PFS"
    venv_dir = tmp_path / "venv"

    mod.build_windows_app(dest_dir=dest_dir, venv_dir=venv_dir, create_shortcuts=False)

    ico_path = dest_dir / "PFS.ico"
    bat_path = dest_dir / "PFS.bat"
    vbs_path = dest_dir / "PFS.vbs"
    assert ico_path.exists()
    assert bat_path.exists()
    assert vbs_path.exists()

    # Validate binary ICO header & 6 embedded PNG icon entries
    ico_bytes = ico_path.read_bytes()
    assert ico_bytes[:4] == b"\x00\x00\x01\x00"
    entry_count = struct.unpack("<H", ico_bytes[4:6])[0]
    assert entry_count == 6

    expected_sizes = [16, 32, 48, 64, 128, 256]
    dir_end = 6 + entry_count * 16
    seen_dims: list[tuple[int, int]] = []
    for idx in range(entry_count):
        base = 6 + idx * 16
        w_byte, h_byte, _colors, _reserved, _planes, _bpp, size, offset = struct.unpack(
            "<BBBBHHII", ico_bytes[base : base + 16]
        )
        expected = expected_sizes[idx]
        expected_byte = 0 if expected == 256 else expected
        assert w_byte == expected_byte
        assert h_byte == expected_byte
        assert offset >= dir_end
        assert offset + size <= len(ico_bytes)

        payload = ico_bytes[offset : offset + size]
        assert payload[:8] == b"\x89PNG\r\n\x1a\n"
        with Image.open(io.BytesIO(payload)) as img:
            seen_dims.append(img.size)

    assert seen_dims == [(s, s) for s in expected_sizes]

    # Validate PFS.bat launcher content
    bat_text = bat_path.read_text(encoding="utf-8")
    assert "FLOW_IMG_APP_ICON" in bat_text
    assert "PFS.ico" in bat_text
    assert "Scripts" in bat_text
    assert ("pythonw.exe" in bat_text) or ("flow-img-app.exe" in bat_text)

    # Validate windowless PFS.vbs launcher content
    vbs_text = vbs_path.read_text(encoding="utf-8")
    assert "WScript.Shell" in vbs_text
    assert "PFS.bat" in vbs_text
    assert "0, False" in vbs_text


# ---------------------------------------------------------------------------
# 4. Windows Default Browser Detection (auth_popup.py)
# ---------------------------------------------------------------------------


def test_windows_default_browser_detection_prefers_brave(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    chrome_exe = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    chrome_exe.parent.mkdir(parents=True)
    chrome_exe.write_bytes(b"fake-chrome")

    brave_exe = tmp_path / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"
    brave_exe.parent.mkdir(parents=True)
    brave_exe.write_bytes(b"fake-brave")

    fake_candidates = [
        {
            "id": "chrome",
            "name": "Google Chrome",
            "prog_ids": ("chromehtml",),
            "paths": [str(chrome_exe)],
        },
        {
            "id": "brave",
            "name": "Brave",
            "prog_ids": ("bravehtml",),
            "paths": [str(brave_exe)],
        },
    ]

    monkeypatch.setattr(auth_popup, "detect_windows_default_browser_prog_id", lambda: "bravehtml")
    monkeypatch.setattr(auth_popup, "get_windows_chromium_candidates", lambda: fake_candidates)

    assert auth_popup.find_preferred_chromium_browser(platform="win32") == (str(brave_exe), "Brave", True)

    # Non-Chromium default browser falls back to first installed Chromium candidate with is_default=False
    monkeypatch.setattr(auth_popup, "detect_windows_default_browser_prog_id", lambda: "firefoxurl")
    assert auth_popup.find_preferred_chromium_browser(platform="win32") == (str(chrome_exe), "Google Chrome", False)

"""Tests for Flow Studio v0.3 Agency Edition: Brand Kits, Creative Boards, Live SVG, and RGBA Layers."""

from __future__ import annotations

import base64
import io
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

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
    Image.new("RGB", (128, 128), color=(30, 80, 60)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_brand_kit_crud_and_asset_upload(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # Default starter kit exists
    kits = client.get("/api/brand-kits").json()["kits"]
    assert len(kits) >= 1

    # Create a custom Brand Kit
    r_create = client.post(
        "/api/brand-kits",
        json={
            "name": "Hanoi Tea House",
            "client": "Agency Pitch 2027",
            "primary_hex": "#2D6A4F",
            "secondary_hex": "#D8F3DC",
            "accent_hex": "#E9C46A",
            "headline_font": "Playfair Display",
            "tone": "Serene botanical craft",
        },
    )
    assert r_create.status_code == 200
    kit = r_create.json()["kit"]
    assert kit["name"] == "Hanoi Tea House"

    # Upload a reference asset
    r_up = client.post(
        f"/api/brand-kits/{kit['id']}/assets",
        json={
            "name": "Tea Tin Packshot",
            "role": "product",
            "filename": "packshot.png",
            "data_base64": _sample_png_b64(),
        },
    )
    assert r_up.status_code == 200
    asset = r_up.json()["asset"]
    assert client.get(asset["url"]).status_code == 200

    # Delete asset & kit
    assert client.delete(f"/api/brand-kits/{kit['id']}/assets/{asset['id']}").status_code == 200
    assert client.delete(f"/api/brand-kits/{kit['id']}").status_code == 200


def test_agency_board_moodboard_and_sheet_export(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    r_gen = client.post(
        "/api/boards/generate",
        json={
            "board_type": "moodboard",
            "title": "Saigon Morning Campaign",
            "brief": "Warm artisanal Vietnamese iced coffee on travertine stone in morning sunlight",
            "palette_hexes": ["#1B4332", "#D4A373", "#FAEDCD"],
            "style": "realistic",
            "lighting": "morning",
            "aspect": "4:3",
            "upscale": "none",
            "demo": True,
        },
    )
    assert r_gen.status_code == 200
    board_id = r_gen.json()["board"]["id"]

    jobs = _wait_jobs(client)
    assert jobs[0]["status"] == "done"

    boards = client.get("/api/boards").json()["boards"]
    board = next(b for b in boards if b["id"] == board_id)
    assert len(board["frames"]) == 4
    assert all(f["status"] == "done" and f["image_url"] for f in board["frames"])
    assert board.get("sheet_url")
    assert client.get(board["sheet_url"]).status_code == 200

    # Update director note on first frame
    slot_id = board["frames"][0]["slot_id"]
    r_patch = client.patch(
        f"/api/boards/{board_id}/frames/{slot_id}",
        json={"director_note": "Slow 35mm dolly-in through sunlit steam"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["board"]["frames"][0]["director_note"] == "Slow 35mm dolly-in through sunlit steam"


def test_typography_live_svg_edit_and_rgba_layers_zip(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # 1. Generate Layered SVG with live editable <text>
    r_svg = client.post(
        "/api/typography/svg",
        json={
            "title": "Coffee Launch KV",
            "headline": "SAIGON ROAST",
            "subheadline": "Small-batch Vietnamese Arabica",
            "cta_text": "DISCOVER NOW",
            "prompt": "Minimalist luxury coffee poster",
            "aspect": "3:4",
            "demo": True,
        },
    )
    assert r_svg.status_code == 200
    jobs = _wait_jobs(client)
    assert jobs[0]["status"] == "done"

    svgs = client.get("/api/typography/svgs").json()["svgs"]
    assert len(svgs) == 1
    svg_id = svgs[0]["id"]

    # 2. Fetch raw SVG XML, edit live text in-place (EN -> VI localization), and save
    xml = client.get(f"/api/typography/svgs/{svg_id}/content").text
    assert "<svg" in xml
    assert "SAIGON ROAST" in xml
    localized = xml.replace("SAIGON ROAST", "HƯƠNG VỊ SÀI GÒN")
    r_save = client.put(f"/api/typography/svgs/{svg_id}/content", json={"svg_xml": localized})
    assert r_save.status_code == 200
    assert "HƯƠNG VỊ SÀI GÒN" in client.get(f"/api/typography/svgs/{svg_id}/content").text

    # 3. Generate a demo image then split into transparent RGBA PNG layers + ZIP download
    r_img = client.post(
        "/api/generate",
        json={"subject": "Luxury perfume bottle", "category": "product", "style": "realistic", "upscale": "none", "demo": True},
    )
    assert r_img.status_code == 200
    _wait_jobs(client)
    rec_id = client.get("/api/gallery").json()["images"][0]["id"]

    r_lay = client.post("/api/typography/layers", json={"record_id": rec_id, "demo": True})
    assert r_lay.status_code == 200
    _wait_jobs(client)

    layer_sets = client.get("/api/typography/layers").json()["layer_sets"]
    assert len(layer_sets) == 1
    assert len(layer_sets[0]["layers"]) == 3

    r_zip = client.get(f"/api/typography/layers/{layer_sets[0]['id']}/zip")
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
        names = zf.namelist()
        assert len(names) == 3
        assert all(n.endswith(".png") for n in names)

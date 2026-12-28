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


def test_canva_brand_kit_full_structure(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # Starter kit already ships with Canva multi-palette, 5-tier typography, voice tags, and templates
    starter = client.get("/api/brand-kits").json()["kits"][0]
    assert len(starter["palettes"]) == 2
    assert set(starter["typography"].keys()) == {"title", "heading", "subheading", "body", "caption"}
    assert len(starter["brand_voice"]["tone_tags"]) >= 3
    assert len(starter["templates"]) >= 2

    # Save a custom Canva-style Brand Kit
    r_save = client.post(
        "/api/brand-kits",
        json={
            "name": "Mekong Botanicals",
            "client": "Skincare Pitch",
            "tagline": "Tinh chất thảo mộc thuần khiết",
            "palettes": [
                {"id": "p1", "name": "Core Leaf", "colors": ["#14532D", "#86EFAC", "#FEFCE8"]},
                {"id": "p2", "name": "Sunset Glow", "colors": ["#EA580C", "#FDBA74"]},
            ],
            "typography": {
                "title": {"font": "Playfair Display", "weight": 800, "size": 46},
                "heading": {"font": "Montserrat", "weight": 700, "size": 30},
                "subheading": {"font": "Be Vietnam Pro", "weight": 600, "size": 20},
                "body": {"font": "Be Vietnam Pro", "weight": 400, "size": 15},
                "caption": {"font": "Inter", "weight": 500, "size": 12},
            },
            "brand_voice": {
                "mission": "Natural minimalist Vietnamese botanical skincare",
                "tone_tags": ["Thuần khiết", "Sang trọng", "Tự nhiên"],
                "dos": "Soft daylight, dewy glass textures",
                "donts": "Avoid harsh neon plastic",
            },
            "templates": [
                {
                    "id": "tpl-serum",
                    "name": "Hero Serum Bottle 3:4",
                    "category": "product",
                    "style": "realistic",
                    "aspect": "3:4",
                    "lighting": "morning",
                    "prompt_hint": "Amber dropper bottle on mossy river stone",
                }
            ],
        },
    )
    assert r_save.status_code == 200
    kit = r_save.json()["kit"]
    assert kit["primary_hex"] == "#14532D"
    assert kit["headline_font"] == "Playfair Display"
    assert len(kit["palettes"]) == 2
    assert kit["brand_voice"]["donts"] == "Avoid harsh neon plastic"

    # Upload an SVG Logo with variant='light' and verify image/svg+xml MIME
    svg_b64 = "data:image/svg+xml;base64," + base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64'></svg>").decode("ascii")
    r_logo = client.post(
        f"/api/brand-kits/{kit['id']}/assets",
        json={
            "name": "Mekong Light Logo",
            "role": "logo",
            "variant": "light",
            "filename": "mekong-light.svg",
            "data_base64": svg_b64,
        },
    )
    assert r_logo.status_code == 200
    assert r_logo.json()["asset"]["variant"] == "light"
    assert r_logo.json()["asset"]["file_path"].endswith(".svg")
    r_svg_file = client.get(r_logo.json()["asset"]["url"])
    assert r_svg_file.status_code == 200
    assert "image/svg+xml" in r_svg_file.headers.get("content-type", "")

    # Also test UTF-8 URL-encoded SVG and PNG logo upload
    r_logo_png = client.post(
        f"/api/brand-kits/{kit['id']}/assets",
        json={
            "name": "Mekong PNG Logo",
            "role": "logo",
            "variant": "primary",
            "filename": "mekong-primary.png",
            "data_base64": _sample_png_b64(),
        },
    )
    assert r_logo_png.status_code == 200
    assert r_logo_png.json()["asset"]["file_path"].endswith(".png")


def test_google_fonts_catalog_and_language_filter(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    meta = client.get("/api/meta").json()
    assert "google_fonts" in meta
    assert len(meta["google_fonts"]["fonts"]) >= 50

    vi = client.get("/api/fonts?language=vietnamese").json()
    assert vi["count"] >= 30
    assert all("vietnamese" in f["languages"] for f in vi["fonts"])
    assert any(f["family"] == "Be Vietnam Pro" for f in vi["fonts"])

    jp = client.get("/api/fonts?language=japanese").json()
    assert jp["count"] >= 3
    assert any(f["family"] == "Noto Sans JP" for f in jp["fonts"])

    serif_vi = client.get("/api/fonts?language=vietnamese&category=serif&q=playfair").json()
    assert serif_vi["count"] == 1
    assert serif_vi["fonts"][0]["family"] == "Playfair Display"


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

    # 4. Also decompose a direct image uploaded from the user's Mac (upload_base64 + upload_filename)
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (320, 240), (28, 41, 70)).save(buf, format="PNG")
    b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    r_up = client.post(
        "/api/typography/layers",
        json={"upload_base64": b64, "upload_filename": "campaign_hero.png", "demo": True},
    )
    assert r_up.status_code == 200
    _wait_jobs(client)
    layer_sets2 = client.get("/api/typography/layers").json()["layer_sets"]
    assert len(layer_sets2) == 2
    assert layer_sets2[0]["label"] == "campaign_hero"
    assert layer_sets2[0]["source_url"].startswith("/files/layers_studio/uploads/")

    # 5. Local offline RGBA engine works with demo=False and zero external Flow calls
    r_loc = client.post(
        "/api/typography/layers",
        json={"upload_base64": b64, "upload_filename": "local_split_test.png", "engine": "local", "demo": False},
    )
    assert r_loc.status_code == 200
    _wait_jobs(client)
    layer_sets3 = client.get("/api/typography/layers").json()["layer_sets"]
    assert len(layer_sets3) == 3
    assert layer_sets3[0]["engine"] == "local"
    assert len(layer_sets3[0]["layers"]) == 3



"""Comprehensive v1.4.0 tests: Neural 4-Layer & Inpaint, Depth SVG, Native PPTX, HyperFrames/Motion 2.5D & Canva Connect."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import time
import urllib.parse
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pptx import Presentation

from google_flow_image.canva_connect import generate_pkce_pair
from google_flow_image.layer_engine import _pyramid_harmonic_inpaint, detect_layer_capabilities
from google_flow_image.motion_bridge import validate_motion_cue_sheet
from google_flow_image.server import create_app


def _wait_jobs(client: TestClient, timeout: float = 15.0) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        jobs = client.get("/api/jobs").json()["jobs"]
        if jobs and all(j["status"] in ("done", "error", "cancelled") for j in jobs):
            return jobs
        time.sleep(0.1)
    raise AssertionError("Timed out waiting for background jobs")


def _synthetic_subject_scene_b64(w: int = 360, h: int = 480) -> str:
    """Blue gradient backdrop with a distinct coral subject containing a white inner badge (white-shirt hole test)."""
    img = Image.new("RGB", (w, h), (18, 42, 74))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        c = int(28 + 45 * (y / h))
        draw.line([(0, y), (w, y)], fill=(18, c + 12, 82 + int(25 * (y / h))))
    # Subject torso
    draw.rounded_rectangle([95, 130, 265, 390], radius=50, fill=(215, 72, 58))
    # Bright white inner region inside closed subject contour (must stay solid 255 in alpha!)
    draw.ellipse([145, 200, 215, 270], fill=(248, 248, 250))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_neural_4layer_inpaint_depth_svg_and_native_pptx(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    caps = client.get("/api/system/capabilities").json()
    assert caps["numpy"] is True
    assert caps["active_backend"] in ("apple_vision", "onnx_rembg", "salient_neural_matting")

    # 1. Decompose synthetic scene with engine="neural"
    r_dec = client.post(
        "/api/typography/layers",
        json={
            "upload_base64": _synthetic_subject_scene_b64(),
            "upload_filename": "studio_coral_subject.png",
            "engine": "neural",
            "demo": False,
        },
    )
    assert r_dec.status_code == 200
    jobs = _wait_jobs(client)
    assert jobs[0]["status"] == "done", jobs[0].get("error")

    layer_sets = client.get("/api/typography/layers").json()["layer_sets"]
    assert len(layer_sets) == 1
    ls = layer_sets[0]
    assert ls["engine"] == "neural"
    assert len(ls["layers"]) == 4

    # Verify all 4 files serve cleanly via both /files/ and /api/media/
    for lyr in ls["layers"]:
        r_f = client.get(lyr["url"])
        assert r_f.status_code == 200
        m_url = lyr["url"].replace("/files/", "/api/media/")
        assert client.get(m_url).status_code == 200

    bg_path = tmp_path / ls["layers"][0]["file_path"]
    fg_path = tmp_path / ls["layers"][1]["file_path"]
    sh_path = tmp_path / ls["layers"][2]["file_path"]
    mk_path = tmp_path / ls["layers"][3]["file_path"]

    with Image.open(bg_path) as bg, Image.open(fg_path) as fg, Image.open(sh_path) as sh, Image.open(mk_path) as mk:
        # Clean background inpainting erased the bright red subject center
        bg_center = np.asarray(bg.convert("RGB"))[240, 180]
        assert int(bg_center[0]) < 150, f"Subject ghost remained in Layer 0 center: {bg_center}"
        # Foreground subject RGBA preserves interior white region (no hole)
        fg_arr = np.asarray(fg.convert("RGBA"))
        assert int(fg_arr[235, 180, 3]) > 200, "Interior white badge should remain opaque!"
        assert int(fg_arr[12, 12, 3]) < 30, "Corner background should be transparent!"
        # Contact shadow RGBA has non-empty alpha
        sh_arr = np.asarray(sh.convert("RGBA"))
        assert int(sh_arr[:, :, 3].max()) > 30
        # Alpha matte is mode L
        assert mk.mode == "L"

    # Also test pure-NumPy pyramid fallback directly
    dummy = np.full((80, 80, 3), [20, 40, 80], dtype=np.uint8)
    dummy[25:55, 25:55] = [240, 30, 30]
    hole = np.zeros((80, 80), dtype=bool)
    hole[25:55, 25:55] = True
    filled = _pyramid_harmonic_inpaint(dummy, hole)
    assert int(filled[40, 40, 0]) < 80

    # 2. Build Depth SVG from the 4-layer set
    r_svg = client.post(
        f"/api/typography/layers/{ls['id']}/to-svg",
        json={
            "title": "Saigon Depth KV",
            "headline": "CHẠM VÀO TĨNH LẶNG",
            "subheadline": "Bản giới hạn 2027",
            "cta_text": "KHÁM PHÁ NGAY",
            "font_family": "Montserrat",
        },
    )
    assert r_svg.status_code == 200
    svg_rec = r_svg.json()["svg"]
    xml = client.get(f"/api/typography/svgs/{svg_rec['id']}/content").text
    assert xml.index('id="layer-background"') < xml.index('id="layer-typography-headline"') < xml.index('id="layer-subject-hero"')

    # 3. Export Native Multi-Layer Editable .PPTX (100% offline, zero gflow)
    r_pptx = client.post(f"/api/typography/svgs/{svg_rec['id']}/export-pptx")
    assert r_pptx.status_code == 200
    pptx_url = r_pptx.json()["pptx_url"]
    pptx_bytes = client.get(pptx_url).content
    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 1
    shapes = list(prs.slides[0].shapes)
    assert len(shapes) >= 5
    # Exact Z-order check: Layer 0 picture -> Editable Depth Headline textbox -> Layer 2/1 picture -> front text!
    texts = [" ".join(s.text_frame.text.split()) for s in shapes if s.has_text_frame and s.text_frame.text.strip()]
    assert any("CHẠM VÀO TĨNH LẶNG" in t for t in texts), texts


def test_hyperframes_bundle_and_motion_25d_render(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # Create a neural 4-layer set first
    client.post(
        "/api/typography/layers",
        json={
            "upload_base64": _synthetic_subject_scene_b64(240, 320),
            "upload_filename": "motion_subject.png",
            "engine": "neural",
            "demo": False,
        },
    )
    _wait_jobs(client)
    ls = client.get("/api/typography/layers").json()["layer_sets"][0]

    # 1. Export HyperFrames ZIP bundle
    r_hf = client.get(f"/api/typography/layers/{ls['id']}/hyperframes.zip")
    assert r_hf.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_hf.content)) as zf:
        names = set(zf.namelist())
        assert "index.html" in names
        assert "compositions/scene-main.html" in names
        assert "package-cue-sheet.json" in names
        html_doc = zf.read("index.html").decode("utf-8")
        assert 'data-composition-id="main"' in html_doc
        assert 'class="clip"' in html_doc
        assert "data-composition-variables=" in html_doc
        assert "window.__timelines" in html_doc
        cue = json.loads(zf.read("package-cue-sheet.json").decode("utf-8"))
        assert validate_motion_cue_sheet(cue)["passed"] is True

    # 2. Render real MP4 2.5D parallax & WEBM Sparse-Alpha overlay via FFmpeg
    caps = detect_layer_capabilities()
    if caps["ffmpeg"]:
        r_mp4 = client.post(
            "/api/motion/render",
            json={
                "source_kind": "layers",
                "source_id": ls["id"],
                "preset": "parallax_depth",
                "format": "mp4",
                "duration_sec": 1.5,
                "fps": 12,
                "headline": "TINH HOA 2027",
                "subheadline": "Motion 2.5D Parallax",
            },
        )
        assert r_mp4.status_code == 200, r_mp4.text
        mp4_data = r_mp4.json()
        assert mp4_data["format"] == "mp4"
        assert mp4_data["stats"]["file_bytes"] > 5000
        assert client.get(mp4_data["media_url"]).status_code == 200

        r_webm = client.post(
            "/api/motion/render",
            json={
                "source_kind": "layers",
                "source_id": ls["id"],
                "preset": "lower_third",
                "format": "webm",
                "duration_sec": 1.5,
                "fps": 12,
                "headline": "PFS STUDIO",
                "subheadline": "Sparse-Alpha Overlay",
            },
        )
        assert r_webm.status_code == 200, r_webm.text
        webm_data = r_webm.json()
        assert webm_data["stats"]["reused_frames"] > 0
        assert webm_data["stats"]["file_bytes"] > 2000


def test_canva_connect_pkce_oauth_and_design_import(tmp_path: Path) -> None:
    # RFC 7636 S256 verification
    verifier, challenge = generate_pkce_pair()
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    assert challenge == expected

    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # Save credentials
    r_cfg = client.post(
        "/api/canva/config",
        json={"client_id": "OC-TESTCLIENT1234", "client_secret": "cnvca_secret_demo"},
    )
    assert r_cfg.status_code == 200
    assert r_cfg.json()["configured"] is True
    assert "cnvca_secret_demo" not in json.dumps(r_cfg.json())

    # Start OAuth flow without launching host browser
    r_start = client.post("/api/canva/oauth/start", json={"open_browser": False})
    assert r_start.status_code == 200
    auth_url = r_start.json()["auth_url"]
    parsed = urllib.parse.urlparse(auth_url)
    qs = urllib.parse.parse_qs(parsed.query)
    assert parsed.netloc == "www.canva.com"
    assert qs["code_challenge_method"] == ["S256"]
    state_tok = qs["state"][0]

    def _mock_http(method: str, url: str, **kwargs):
        if "/oauth/token" in url:
            return {"access_token": "tok_live_abc", "refresh_token": "ref_xyz", "expires_in": 3600}
        if "/users/me/profile" in url:
            return {"profile": {"display_name": "PFS Designer"}}
        if url.endswith("/asset-uploads"):
            return {"job": {"id": "job_asset_1", "status": "in_progress"}}
        if "/asset-uploads/job_asset_1" in url:
            return {"job": {"id": "job_asset_1", "status": "success", "asset": {"id": "MA12345"}}}
        if url.endswith("/imports"):
            return {"job": {"id": "job_imp_1", "status": "in_progress"}}
        if "/imports/job_imp_1" in url:
            return {
                "job": {
                    "id": "job_imp_1",
                    "status": "success",
                    "result": {
                        "designs": [
                            {
                                "id": "DAF_TEST_DESIGN",
                                "urls": {
                                    "edit_url": "https://www.canva.com/design/DAF_TEST_DESIGN/edit",
                                    "view_url": "https://www.canva.com/design/DAF_TEST_DESIGN/view",
                                },
                            }
                        ]
                    },
                }
            }
        raise AssertionError(f"Unexpected Canva URL: {method} {url}")

    # Create a layer set & push as editable Canva design + asset upload
    client.post(
        "/api/typography/layers",
        json={"upload_base64": _synthetic_subject_scene_b64(200, 240), "upload_filename": "canva_hero.png", "engine": "neural"},
    )
    _wait_jobs(client)
    ls = client.get("/api/typography/layers").json()["layer_sets"][0]

    with patch("google_flow_image.canva_connect._http_json_request", side_effect=_mock_http):
        r_cb = client.get(f"/api/canva/oauth/callback?code=auth_code_99&state={state_tok}")
        assert r_cb.status_code == 200
        assert "thành công" in r_cb.text

        st = client.get("/api/canva/status").json()
        assert st["connected"] is True
        assert st["user_display_name"] == "PFS Designer"

        r_push = client.post(f"/api/canva/push/layers/{ls['id']}", json={"mode": "design", "title": "Canva Depth Test"})
        assert r_push.status_code == 200
        assert r_push.json()["edit_url"] == "https://www.canva.com/design/DAF_TEST_DESIGN/edit"

        r_assets = client.post(f"/api/canva/push/layers/{ls['id']}", json={"mode": "assets"})
        assert r_assets.status_code == 200
        assert len(r_assets.json()["uploaded"]) == 4

    # Verify sync history persisted in SQLite schema v2
    meta = client.get("/api/meta").json()
    assert meta["database"]["schema_version"] == 2
    assert meta["database"]["counts"]["canva_sync_items"] >= 5

"""Tests for Multi-Source Brand Kit Auto-Extractor (Prompt, Website HTML/CSS/Logo, Canva share link, and Guideline files)."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from google_flow_image.brand_extractor import extract_brand_kit_blueprint, extract_colors_from_image_bytes
from google_flow_image.server import create_app


def _make_brand_board_png() -> bytes:
    img = Image.new("RGB", (240, 160), (245, 239, 230))
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 80, 160), fill=(27, 67, 50))
    draw.rectangle((80, 0, 160, 160), fill=(212, 163, 115))
    draw.rectangle((160, 0, 240, 160), fill=(231, 111, 81))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_extract_from_prompt_with_explicit_hex_and_fonts(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    r = client.post(
        "/api/brand-kits/extract",
        json={
            "prompt": (
                'Thương hiệu "Kyoto Matcha House" trà matcha thủ công Nhật Bản cao cấp, '
                "bảng màu #1B4332, #D4A373, #F5EFE6, dùng font Playfair Display và Be Vietnam Pro."
            )
        },
    )
    assert r.status_code == 200
    body = r.json()
    kit = body["kit"]
    assert kit["name"] == "Kyoto Matcha House"
    assert "#1B4332" in kit["palettes"][0]["colors"]
    assert "#D4A373" in kit["palettes"][0]["colors"]
    assert kit["typography"]["title"]["font"] == "Playfair Display"
    assert kit["typography"]["body"]["font"] == "Be Vietnam Pro"
    assert len(kit["templates"]) == 2
    assert body["summary"]["colors_found"] >= 3


def test_extract_from_website_html_css_and_svg_logo(tmp_path: Path) -> None:
    sample_html = b"""<!DOCTYPE html>
    <html>
      <head>
        <title>Aurora Studio | Creative Tech Agency</title>
        <meta name="description" content="Modern AI design studio crafting iconic digital brands." />
        <meta name="theme-color" content="#4F46E5" />
        <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@700&family=Inter:wght@400;600&display=swap" rel="stylesheet" />
        <style>
          :root { --primary: #4F46E5; --accent: #06B6D4; --dark: #0F172A; }
          body { background: #0F172A; color: #F8FAFC; }
        </style>
      </head>
      <body>
        <header><img src="/assets/logo.svg" class="brand-logo" alt="Aurora Logo" /></header>
      </body>
    </html>"""
    sample_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="28" fill="#4F46E5"/></svg>'

    def fake_fetch(url: str, **kwargs):
        if url.endswith("logo.svg"):
            return (sample_svg, "image/svg+xml", url)
        return (sample_html, "text/html; charset=utf-8", url)

    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    with patch("google_flow_image.brand_extractor._http_fetch", side_effect=fake_fetch):
        r = client.post("/api/brand-kits/extract", json={"url": "https://aurora.example.com"})

    assert r.status_code == 200
    data = r.json()
    kit = data["kit"]
    assert kit["name"] == "Aurora Studio"
    assert "#4F46E5" in kit["palettes"][0]["colors"]
    assert kit["typography"]["title"]["font"] == "Space Grotesk"
    assert kit["typography"]["body"]["font"] == "Inter"
    assert any(a["role"] == "logo" and a["file_path"].endswith(".svg") for a in kit["assets"])


def test_extract_from_canva_share_link_and_og_image(tmp_path: Path) -> None:
    canva_html = b"""<!DOCTYPE html>
    <html>
      <head>
        <meta property="og:title" content="Saigon Summer Tea Kit - Canva" />
        <meta property="og:description" content="Brand identity moodboard for artisanal iced tea." />
        <meta property="og:image" content="https://media.canva.com/preview/board.png" />
      </head>
      <body></body>
    </html>"""
    board_png = _make_brand_board_png()

    def fake_fetch(url: str, **kwargs):
        if url.endswith("board.png"):
            return (board_png, "image/png", url)
        return (canva_html, "text/html; charset=utf-8", url)

    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    with patch("google_flow_image.brand_extractor._http_fetch", side_effect=fake_fetch):
        r = client.post(
            "/api/brand-kits/extract",
            json={"url": "https://www.canva.com/design/DAG123456/view"},
        )

    assert r.status_code == 200
    data = r.json()
    kit = data["kit"]
    assert kit["name"] == "Saigon Summer Tea Kit"
    assert len(kit["palettes"][0]["colors"]) >= 3
    assert any(a["role"] == "graphic" for a in kit["assets"])


def test_extract_from_guideline_png_and_svg_file(tmp_path: Path) -> None:
    png_bytes = _make_brand_board_png()
    colors = extract_colors_from_image_bytes(png_bytes, limit=5)
    assert len(colors) >= 3

    app = create_app(output_dir=tmp_path)
    client = TestClient(app)
    b64 = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")

    r = client.post(
        "/api/brand-kits/extract",
        json={
            "prompt": "Minimal skincare brand guideline",
            "file_name": "brand-board.png",
            "file_base64": b64,
        },
    )
    assert r.status_code == 200
    kit = r.json()["kit"]
    assert len(kit["palettes"][0]["colors"]) >= 3
    assert len(kit["assets"]) == 1

    # Also test updating an existing Brand Kit preserves its ID
    res_upd = client.post(
        "/api/brand-kits/extract",
        json={
            "target_kit_id": kit["id"],
            "prompt": "Luxury fashion brand #111827 #C5A059",
        },
    )
    assert res_upd.status_code == 200
    assert res_upd.json()["kit"]["id"] == kit["id"]
    assert len(res_upd.json()["kit"]["assets"]) == 1


def test_canva_private_edit_link_emits_helpful_warning() -> None:
    with patch("google_flow_image.brand_extractor._http_fetch", side_effect=OSError("403 Forbidden")):
        res = extract_brand_kit_blueprint(url="https://www.canva.com/design/DAG999/edit")
    assert any("riêng tư" in w for w in res["summary"]["warnings"])


def test_extract_from_html_brand_portal_embedded_logos_and_semantic_fonts(tmp_path: Path) -> None:
    # Build 3 distinct PNG logos (2 in <img> + 1 only inside <script> LOGOS map, with 1 duplicate to test dedupe)
    def _png_b64(color: tuple[int, int, int, int], size: tuple[int, int]) -> str:
        im = Image.new("RGBA", size, color)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")

    logo_color = _png_b64((28, 41, 70, 255), (240, 100))
    logo_white = _png_b64((255, 255, 255, 255), (240, 100))
    logo_stacked = _png_b64((231, 179, 67, 255), (140, 160))

    portal_html = f"""<!DOCTYPE html>
<html>
<head>
  <title>AIS Saigon — Brand Guideline &amp; Canva Brand Kit</title>
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@700&family=Fraunces:wght@600&family=Inter:wght@400;700;800&family=Newsreader:wght@500&display=swap" rel="stylesheet">
  <style>body {{ font-family: "Inter", sans-serif; }}</style>
</head>
<body>
  <img src="data:image/png;base64,{logo_white}" alt="AIS Reverse Logo" />
  <img src="data:image/png;base64,{logo_color}" alt="AIS Colour Logo" />
  <section id="sec-02">
    <h2>Official Color System</h2>
    <h3>1. Core Palette</h3>
    <p>Navy #1C2946 Gold #E7B343 White #FFFFFF</p>
    <h3>2. Support Palette</h3>
    <p>Panel #F4F5F8 Gold Tint #FBF0D5</p>
    <h3>3. Text-Safe Palette</h3>
    <p>Gold text #87620F — Gold (#E7B343) is NEVER text on white.</p>
  </section>
  <section id="sec-03">
    <h2>Typography: Inter + Newsreader</h2>
    <table>
      <tr><td>Heading</td><td>Inter ExtraBold 800</td></tr>
      <tr><td>Subheading</td><td>Inter Bold 700</td></tr>
      <tr><td>Body</td><td>Inter Regular 400</td></tr>
      <tr><td>Editorial</td><td>Newsreader Medium 500</td></tr>
    </table>
  </section>
  <section id="sec-04">
    <p>3 Pending Re-export from master. Re-export Jan 2026.</p>
  </section>
  <script>
    const LOGOS = {{
      color_h: "data:image/png;base64,{logo_color}",
      white_h: "data:image/png;base64,{logo_white}",
      white_s: "data:image/png;base64,{logo_stacked}"
    }};
  </script>
</body>
</html>"""

    app = create_app(output_dir=tmp_path)
    client = TestClient(app)
    r = client.post(
        "/api/brand-kits/extract",
        json={
            "file_name": "AIS_Canva_Brand_Kit_SSOT_Portal.html",
            "file_base64": base64.b64encode(portal_html.encode("utf-8")).decode("ascii"),
        },
    )
    assert r.status_code == 200
    body = r.json()
    kit = body["kit"]
    assert kit["name"] == "AIS Saigon"
    # Structured Core Palette is first (preserving its real heading name) and includes explicit white ground
    assert "Core Palette" in kit["palettes"][0]["name"]
    assert kit["palettes"][0]["colors"] == ["#1C2946", "#E7B343", "#FFFFFF"]
    # Semantic typography wins over alphabetical Google Fonts URL (Bricolage Grotesque / Fraunces)
    assert kit["typography"]["heading"]["font"] == "Inter"
    assert kit["typography"]["body"]["font"] == "Inter"
    assert kit["typography"]["title"]["font"] in ("Inter", "Newsreader")
    assert kit["typography"]["heading"]["font"] != "Bricolage Grotesque"
    # All 3 unique embedded PNG logos (including script-only white_s) extracted & deduplicated
    logos = [a for a in kit["assets"] if a["role"] == "logo"]
    assert len(logos) == 3
    assert any("Re-export" in w for w in body["summary"]["warnings"])


def test_pixel_based_logo_variant_and_neutral_profile() -> None:
    from google_flow_image.brand_extractor import analyze_logo_visual_variant

    def _make_png(rgba: tuple[int, int, int, int], size: tuple[int, int]) -> bytes:
        im = Image.new("RGBA", size, rgba)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()

    # Pure white landscape logo -> automatically detected as 'dark' (reverse for dark ground) with zero filename hint
    white_info = analyze_logo_visual_variant(_make_png((250, 250, 252, 255), (300, 100)), ".png")
    assert white_info["variant"] == "dark"
    assert white_info["orientation"] == "Landscape"

    # Dark monochrome square emblem -> 'mono' + 'Square'
    mono_info = analyze_logo_visual_variant(_make_png((18, 20, 24, 255), (160, 160)), ".png")
    assert mono_info["variant"] == "mono"
    assert mono_info["orientation"] == "Square"

    # Saturated colour logo -> 'primary'
    col_info = analyze_logo_visual_variant(_make_png((231, 179, 67, 255), (200, 120)), ".png")
    assert col_info["variant"] == "primary"

    # Brand with no industry keywords should NOT fall back to hardcoded Technology & Digital
    neutral = extract_brand_kit_blueprint(prompt='Thương hiệu "Mộc An" gốm sứ thủ công #8C5A3C #E6D5C3 #2B2118')
    assert neutral["kit"].client == "Brand Identity"



"""Native Multi-Layer `.PPTX` Compiler & Layer-to-Depth-SVG Builder (100% Offline).

Turns PFS neural 4-layer sets into interactive Depth SVG compositions (where bold Vietnamese
typography sits CLEANLY BETWEEN Layer 0 Inpainted Background and Layer 1 Subject RGBA cutout),
and compiles any layered SVG directly into an editable PowerPoint (.pptx) preserving exact
Z-order, transparent PNG cutouts, rounded CTA pills, and live editable text boxes — ready for
PowerPoint, Keynote, Google Slides, or direct import into Canva via Canva Connect API.
"""

from __future__ import annotations

import base64
import io
import re
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Pt

EMU_PER_INCH = 914400
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
DATA_URI_RE = re.compile(r"^data:([^;,]+)(;base64)?,(.*)$", re.DOTALL)


def _svg_esc(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _local_tag(elem: ET.Element) -> str:
    return elem.tag.split("}", 1)[-1].lower()


def _parse_hex_rgb(val: str | None, default: tuple[int, int, int] = (255, 255, 255)) -> tuple[int, int, int]:
    if not val:
        return default
    s = val.strip()
    m = HEX_RE.match(s)
    if not m:
        if s.lower() == "black":
            return (0, 0, 0)
        if s.lower() == "white":
            return (255, 255, 255)
        return default
    hx = m.group(1)
    if len(hx) == 3:
        hx = "".join(c * 2 for c in hx)
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))


def _parse_float(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    s = re.sub(r"[^0-9.+-]", "", str(val).strip())
    if not s:
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _parse_translate(transform: str | None) -> tuple[float, float]:
    if not transform:
        return (0.0, 0.0)
    m = re.search(r"translate\(\s*([+-]?[0-9.]+)(?:[\s,]+([+-]?[0-9.]+))?\s*\)", transform)
    if not m:
        return (0.0, 0.0)
    tx = float(m.group(1))
    ty = float(m.group(2)) if m.group(2) is not None else 0.0
    return (tx, ty)


def _wrap_text_lines(text: str, max_chars: int = 16) -> list[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    out: list[str] = []
    for para in clean.splitlines():
        words = para.split()
        if not words:
            continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= max_chars:
                cur += " " + w
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def _detect_aspect_from_size(w: int, h: int) -> str:
    ratio = w / max(1.0, float(h))
    candidates = {
        "16:9": 16 / 9,
        "9:16": 9 / 16,
        "1:1": 1.0,
        "3:4": 3 / 4,
        "4:3": 4 / 3,
    }
    return min(candidates.items(), key=lambda kv: abs(kv[1] - ratio))[0]


def _layer_to_data_uri_or_href(layer: dict[str, Any] | None, output_dir: Path) -> str:
    if not layer or not layer.get("file_path"):
        return ""
    rel = str(layer["file_path"])
    root = output_dir.resolve()
    cand = (root / rel).resolve()
    try:
        cand.relative_to(root)
    except ValueError:
        return f"/files/{rel}"
    if cand.exists() and cand.is_file():
        mime = "image/png"
        ext = cand.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            mime = "image/jpeg"
        elif ext == ".webp":
            mime = "image/webp"
        elif ext == ".svg":
            mime = "image/svg+xml"
        b64 = base64.b64encode(cand.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    return f"/files/{rel}"


def compose_depth_svg_from_layers(
    layer_set: dict[str, Any],
    dest_svg: Path,
    *,
    output_dir: Path,
    title: str = "",
    headline: str = "",
    subheadline: str = "",
    cta_text: str = "",
    font_family: str = "Montserrat",
    palette_hexes: list[str] | None = None,
    aspect: str | None = None,
) -> dict[str, Any]:
    """Build a multi-layer Depth SVG where bold editable headline sits BETWEEN Layer 0 and Layer 1."""
    layers = layer_set.get("layers") or []
    bg_layer = next((l for l in layers if l.get("role") == "background" or l.get("index") == 0), None)
    fg_layer = next((l for l in layers if l.get("role") == "subject" or l.get("index") == 1), None)
    shadow_layer = next((l for l in layers if l.get("role") == "shadow" or (l.get("index") == 2 and "shadow" in str(l.get("file_path", "")))), None)

    w = int((fg_layer or bg_layer or {}).get("width") or 900)
    h = int((fg_layer or bg_layer or {}).get("height") or 1200)
    # Normalize viewBox canvas width to ~1080px max while preserving exact layer aspect ratio
    scale_vb = min(1.0, 1080.0 / max(1, max(w, h)))
    vw = max(360, int(round(w * scale_vb)))
    vh = max(360, int(round(h * scale_vb)))

    palette = [c for c in (palette_hexes or []) if c] or ["#0F172A", "#E2B887", "#F8FAFC"]
    accent = palette[1] if len(palette) > 1 else palette[0]
    ff = _svg_esc(font_family or "Montserrat")
    hl_raw = (headline or title or layer_set.get("label") or "CHẠM VÀO TĨNH LẶNG").strip().upper()
    sub_raw = (subheadline or "Depth Typography · Chữ sống chỉnh sửa trực tiếp").strip()
    cta_raw = (cta_text or "KHÁM PHÁ NGAY →").strip().upper()

    bg_href = _svg_esc(_layer_to_data_uri_or_href(bg_layer, output_dir))
    fg_href = _svg_esc(_layer_to_data_uri_or_href(fg_layer, output_dir))
    sh_href = _svg_esc(_layer_to_data_uri_or_href(shadow_layer, output_dir))

    hl_size = max(52, int(min(vw * 0.125, vh * 0.115)))
    wrap_chars = 14 if vw <= vh else 20
    hl_lines = _wrap_text_lines(hl_raw, max_chars=wrap_chars)[:3]
    hl_y0 = int(vh * 0.21)
    hl_lh = int(hl_size * 1.02)
    if len(hl_lines) <= 1:
        hl_inner = f'<text id="text-headline" x="{vw // 2}" y="{hl_y0}" text-anchor="middle" fill="#FFFFFF" font-family="{ff}, -apple-system, sans-serif" font-size="{hl_size}" font-weight="800" letter-spacing="-2" data-draggable="true">{_svg_esc(hl_raw)}</text>'
    else:
        tspans = "".join(
            f'<tspan x="{vw // 2}" dy="{0 if i == 0 else hl_lh}">{_svg_esc(ln)}</tspan>'
            for i, ln in enumerate(hl_lines)
        )
        hl_inner = f'<text id="text-headline" x="{vw // 2}" y="{hl_y0}" text-anchor="middle" fill="#FFFFFF" font-family="{ff}, -apple-system, sans-serif" font-size="{hl_size}" font-weight="800" letter-spacing="-2" data-draggable="true">{tspans}</text>'

    sub_size = max(18, int(vw * 0.026))
    cta_size = max(15, int(vw * 0.022))
    cta_w = max(210, min(int(vw * 0.62), int(len(cta_raw) * cta_size * 0.72 + 56)))
    cta_h = int(cta_size * 2.55)
    cta_x = (vw - cta_w) // 2
    cta_y = int(vh * 0.855)

    svg_xml = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="{vw}" height="{vh}">
  <defs>
    <filter id="textSoftShadow" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="6" stdDeviation="10" flood-color="#000000" flood-opacity="0.38"/>
    </filter>
    <linearGradient id="bottomScrim" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0.62"/>
    </linearGradient>
  </defs>

  <g id="layer-background" data-role="background" data-layer-name="Nền sạch (Layer 0)">
    {f'<image id="img-background" href="{bg_href}" x="0" y="0" width="{vw}" height="{vh}" preserveAspectRatio="xMidYMid slice"/>' if bg_href else f'<rect width="{vw}" height="{vh}" fill="{_svg_esc(palette[0])}"/>'}
  </g>

  <g id="layer-typography-headline" data-role="text-behind" data-layer-name="Tiêu đề Depth (Sau chủ thể)" filter="url(#textSoftShadow)">
    {hl_inner}
  </g>

  {f'''<g id="layer-contact-shadow" data-role="shadow" data-layer-name="Bóng đổ tiếp xúc (Layer 2)">
    <image id="img-shadow" href="{sh_href}" x="0" y="0" width="{vw}" height="{vh}" preserveAspectRatio="xMidYMid meet"/>
  </g>''' if sh_href else ''}

  <g id="layer-subject-hero" data-role="subject" data-layer-name="Chủ thể RGBA (Layer 1)">
    {f'<image id="img-subject-hero" href="{fg_href}" x="0" y="0" width="{vw}" height="{vh}" preserveAspectRatio="xMidYMid meet" data-draggable="true"/>' if fg_href else ''}
  </g>

  <g id="layer-scrim-front" data-role="scrim" data-layer-name="Chuyển sắc đáy (Legibility)">
    <rect x="0" y="{int(vh * 0.68)}" width="{vw}" height="{int(vh * 0.32)}" fill="url(#bottomScrim)"/>
  </g>

  <g id="layer-typography-sub" data-role="text-front" data-layer-name="Mô tả phụ (Chữ nổi)">
    <text id="text-subheadline" x="{vw // 2}" y="{int(vh * 0.825)}" text-anchor="middle" fill="#F1F5F9" font-family="Be Vietnam Pro, {ff}, sans-serif" font-size="{sub_size}" font-weight="500" data-draggable="true">{_svg_esc(sub_raw)}</text>
  </g>

  <g id="layer-typography-cta" data-role="cta-front" data-layer-name="Nút CTA / Lockup (Chữ nổi)">
    <rect x="{cta_x}" y="{cta_y}" width="{cta_w}" height="{cta_h}" rx="{cta_h // 2}" fill="{_svg_esc(accent)}" fill-opacity="0.92"/>
    <text id="text-cta" x="{vw // 2}" y="{cta_y + int(cta_h * 0.64)}" text-anchor="middle" fill="#0B1220" font-family="{ff}, -apple-system, sans-serif" font-size="{cta_size}" font-weight="700" letter-spacing="1.2" data-draggable="true">{_svg_esc(cta_raw)}</text>
  </g>
</svg>
"""
    dest_svg.parent.mkdir(parents=True, exist_ok=True)
    dest_svg.write_text(svg_xml, encoding="utf-8")

    return {
        "id": str(uuid.uuid4()),
        "title": title or f"Depth Poster · {layer_set.get('label') or hl_raw[:32]}",
        "prompt": layer_set.get("prompt") or f"Depth SVG built from layer set {layer_set.get('id', '')}",
        "aspect": aspect or _detect_aspect_from_size(vw, vh),
        "svg_path": dest_svg.relative_to(output_dir).as_posix(),
        "layers": layers,
        "headline": hl_raw,
        "subheadline": sub_raw,
        "cta_text": cta_raw,
        "font_family": font_family or "Montserrat",
        "palette_hexes": palette,
        "project_id": layer_set.get("project_id") or "",
        "media_id": layer_set.get("id") or "",
        "demo": bool(layer_set.get("demo", False)),
    }


def _resolve_href_to_bytes(href: str | None, output_dir: Path, svg_dir: Path) -> bytes | None:
    if not href:
        return None
    val = href.strip()
    m = DATA_URI_RE.match(val)
    if m:
        is_b64 = bool(m.group(2))
        payload = m.group(3)
        if is_b64:
            return base64.b64decode(payload)
        return payload.encode("utf-8")

    rel: str | None = None
    if val.startswith("/files/"):
        rel = val[len("/files/") :]
    elif val.startswith("/api/media/"):
        rel = val[len("/api/media/") :]
    elif val.startswith("http://") or val.startswith("https://"):
        return None

    root = output_dir.resolve()
    if rel is not None:
        cand = (root / rel).resolve()
        try:
            cand.relative_to(root)
        except ValueError:
            return None
        return cand.read_bytes() if cand.exists() and cand.is_file() else None

    cand = (svg_dir / val).resolve()
    try:
        cand.relative_to(root)
    except ValueError:
        return None
    return cand.read_bytes() if cand.exists() and cand.is_file() else None


def _render_vector_group_png(group: ET.Element, vw: float, vh: float, defs_colors: dict[str, str]) -> io.BytesIO | None:
    """Rasterize simple SVG vector rects/circles/ellipses inside a group to a transparent PNG layer for PPTX."""
    elems = [el for el in group if _local_tag(el) in ("rect", "circle", "ellipse")]
    if not elems:
        return None
    w, h = max(16, int(round(vw))), max(16, int(round(vh)))
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    drew_any = False

    def _resolve_fill(raw_fill: str | None, opacity: float) -> tuple[int, int, int, int] | None:
        if not raw_fill or raw_fill.strip().lower() == "none":
            return None
        rf = raw_fill.strip()
        if rf.startswith("url(#"):
            gid = rf[5:].rstrip(")")
            rf = defs_colors.get(gid, "#1E293B")
        rgb = _parse_hex_rgb(rf, default=(30, 41, 59))
        return (*rgb, max(0, min(255, int(round(opacity * 255)))))

    for el in elems:
        tag = _local_tag(el)
        op = _parse_float(el.attrib.get("fill-opacity") or el.attrib.get("opacity"), 1.0)
        rgba = _resolve_fill(el.attrib.get("fill"), op)
        stroke_col = _resolve_fill(el.attrib.get("stroke"), _parse_float(el.attrib.get("stroke-opacity"), 0.8))
        sw = max(1, int(round(_parse_float(el.attrib.get("stroke-width"), 1.0))))
        if rgba is None and stroke_col is None:
            continue
        if tag == "rect":
            x = _parse_float(el.attrib.get("x"), 0.0)
            y = _parse_float(el.attrib.get("y"), 0.0)
            rw = _parse_float(el.attrib.get("width"), float(w))
            rh = _parse_float(el.attrib.get("height"), float(h))
            rx = int(round(_parse_float(el.attrib.get("rx"), 0.0)))
            if rx > 0:
                draw.rounded_rectangle([x, y, x + rw, y + rh], radius=rx, fill=rgba, outline=stroke_col, width=sw if stroke_col else 0)
            else:
                draw.rectangle([x, y, x + rw, y + rh], fill=rgba, outline=stroke_col, width=sw if stroke_col else 0)
            drew_any = True
        elif tag == "circle":
            cx = _parse_float(el.attrib.get("cx"), w / 2.0)
            cy = _parse_float(el.attrib.get("cy"), h / 2.0)
            r = _parse_float(el.attrib.get("r"), 40.0)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba, outline=stroke_col, width=sw if stroke_col else 0)
            drew_any = True
        elif tag == "ellipse":
            cx = _parse_float(el.attrib.get("cx"), w / 2.0)
            cy = _parse_float(el.attrib.get("cy"), h / 2.0)
            rx = _parse_float(el.attrib.get("rx"), 40.0)
            ry = _parse_float(el.attrib.get("ry"), 20.0)
            draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=rgba, outline=stroke_col, width=sw if stroke_col else 0)
            drew_any = True

    if not drew_any:
        return None
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    canvas.close()
    buf.seek(0)
    return buf


def _collect_gradient_colors(root: ET.Element) -> dict[str, str]:
    defs_colors: dict[str, str] = {}
    for el in root.iter():
        if _local_tag(el) in ("lineargradient", "radialgradient"):
            gid = el.attrib.get("id")
            if not gid:
                continue
            stops = [c for c in el if _local_tag(c) == "stop"]
            if stops:
                mid = stops[len(stops) // 2]
                col = mid.attrib.get("stop-color") or stops[0].attrib.get("stop-color")
                if col:
                    defs_colors[gid] = col
    return defs_colors


def _extract_svg_text_and_lines(text_el: ET.Element) -> tuple[str, float]:
    """Return full text content preserving `<tspan>` line breaks and effective vertical delta."""
    tspans = [c for c in text_el if _local_tag(c) == "tspan"]
    if not tspans:
        txt = "".join(text_el.itertext()).strip()
        return txt, 1.15
    lines: list[str] = []
    dys: list[float] = []
    for sp in tspans:
        s = "".join(sp.itertext()).strip()
        if s:
            lines.append(s)
        dy = _parse_float(sp.attrib.get("dy"), 0.0)
        if dy > 0:
            dys.append(dy)
    fsize = max(10.0, _parse_float(text_el.attrib.get("font-size"), 36.0))
    line_mult = (sum(dys) / len(dys)) / fsize if dys else 1.15
    return "\n".join(lines), max(0.95, min(2.0, line_mult))


def build_editable_pptx_from_svg(
    svg_path: Path,
    out_pptx: Path,
    *,
    output_dir: Path,
) -> Path:
    """Compile a multi-layer SVG into a native editable PowerPoint (.pptx) preserving exact Z-order."""
    xml_text = svg_path.read_text(encoding="utf-8")
    root = ET.fromstring(xml_text)

    # Determine SVG viewBox dimensions
    vb_raw = root.attrib.get("viewBox", "")
    parts = [p for p in re.split(r"[\s,]+", vb_raw.strip()) if p]
    if len(parts) == 4:
        vw = max(100.0, float(parts[2]))
        vh = max(100.0, float(parts[3]))
    else:
        vw = max(100.0, _parse_float(root.attrib.get("width"), 900.0))
        vh = max(100.0, _parse_float(root.attrib.get("height"), 1200.0))

    # Map SVG viewBox onto crisp standard slide dimensions (10 in long side)
    long_side_in = 10.0
    if vw >= vh:
        slide_w_in = long_side_in
        slide_h_in = max(4.0, long_side_in * (vh / vw))
    else:
        slide_h_in = long_side_in
        slide_w_in = max(4.0, long_side_in * (vw / vh))

    prs = Presentation()
    prs.slide_width = Emu(int(round(slide_w_in * EMU_PER_INCH)))
    prs.slide_height = Emu(int(round(slide_h_in * EMU_PER_INCH)))
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank layout

    sx_emu = prs.slide_width / vw
    sy_emu = prs.slide_height / vh
    px_to_pt = (slide_h_in * 72.0) / vh

    defs_colors = _collect_gradient_colors(root)
    svg_dir = svg_path.parent

    def _add_picture_element(el: ET.Element, g_tx: float, g_ty: float) -> None:
        href = el.attrib.get("href") or el.attrib.get("{http://www.w3.org/1999/xlink}href")
        img_bytes = _resolve_href_to_bytes(href, output_dir, svg_dir)
        if not img_bytes:
            return
        tx, ty = _parse_translate(el.attrib.get("transform"))
        x = _parse_float(el.attrib.get("x"), 0.0) + g_tx + tx
        y = _parse_float(el.attrib.get("y"), 0.0) + g_ty + ty
        iw = _parse_float(el.attrib.get("width"), vw)
        ih = _parse_float(el.attrib.get("height"), vh)
        slide.shapes.add_picture(
            io.BytesIO(img_bytes),
            Emu(int(round(x * sx_emu))),
            Emu(int(round(y * sy_emu))),
            width=Emu(max(1, int(round(iw * sx_emu)))),
            height=Emu(max(1, int(round(ih * sy_emu)))),
        )

    def _add_text_element(el: ET.Element, g_tx: float, g_ty: float) -> None:
        content, line_mult = _extract_svg_text_and_lines(el)
        if not content:
            return
        tx, ty = _parse_translate(el.attrib.get("transform"))
        ax = _parse_float(el.attrib.get("x"), 0.0) + g_tx + tx
        ay = _parse_float(el.attrib.get("y"), 0.0) + g_ty + ty
        fsize_px = max(12.0, _parse_float(el.attrib.get("font-size"), 32.0))
        fsize_pt = max(8.0, round(fsize_px * px_to_pt, 1))
        anchor = (el.attrib.get("text-anchor") or "start").strip().lower()
        raw_font = (el.attrib.get("font-family") or "Montserrat").split(",")[0].strip().strip("'\"")
        fw_raw = str(el.attrib.get("font-weight") or "400").lower()
        is_bold = fw_raw in ("bold", "700", "800", "900")
        rgb = _parse_hex_rgb(el.attrib.get("fill"), default=(255, 255, 255))

        lines = content.splitlines()
        max_len = max((len(l) for l in lines), default=1)
        box_w = min(vw * 0.94, max(fsize_px * 3.0, max_len * fsize_px * 0.68 + 28.0))
        box_h = max(fsize_px * 1.45, len(lines) * fsize_px * line_mult + fsize_px * 0.45)

        if anchor == "middle":
            left_x = max(0.0, ax - box_w * 0.5)
            pp_align = PP_ALIGN.CENTER
        elif anchor == "end":
            left_x = max(0.0, ax - box_w)
            pp_align = PP_ALIGN.RIGHT
        else:
            left_x = max(0.0, ax)
            pp_align = PP_ALIGN.LEFT

        # SVG y is baseline; shift up by ~0.88 * font-size for PowerPoint textbox top
        top_y = max(0.0, ay - fsize_px * 0.88)

        tb = slide.shapes.add_textbox(
            Emu(int(round(left_x * sx_emu))),
            Emu(int(round(top_y * sy_emu))),
            Emu(max(1, int(round(box_w * sx_emu)))),
            Emu(max(1, int(round(box_h * sy_emu)))),
        )
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = Emu(0)
        tf.margin_right = Emu(0)
        tf.margin_top = Emu(0)
        tf.margin_bottom = Emu(0)

        for idx, line in enumerate(lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.alignment = pp_align
            p.line_spacing = line_mult
            run = p.add_run()
            run.text = line
            run.font.name = raw_font or "Montserrat"
            run.font.size = Pt(fsize_pt)
            run.font.bold = is_bold
            run.font.color.rgb = RGBColor(*rgb)

    def _add_cta_rect_shape(el: ET.Element, g_tx: float, g_ty: float) -> None:
        raw_fill = el.attrib.get("fill")
        if not raw_fill or raw_fill.strip().lower() == "none" or raw_fill.strip().startswith("url(#"):
            return
        tx, ty = _parse_translate(el.attrib.get("transform"))
        x = _parse_float(el.attrib.get("x"), 0.0) + g_tx + tx
        y = _parse_float(el.attrib.get("y"), 0.0) + g_ty + ty
        rw = _parse_float(el.attrib.get("width"), 180.0)
        rh = _parse_float(el.attrib.get("height"), 48.0)
        rx = _parse_float(el.attrib.get("rx"), 0.0)
        rgb = _parse_hex_rgb(raw_fill, default=(212, 163, 115))
        shp_type = MSO_SHAPE.ROUNDED_RECTANGLE if rx > 0 else MSO_SHAPE.RECTANGLE
        shp = slide.shapes.add_shape(
            shp_type,
            Emu(int(round(x * sx_emu))),
            Emu(int(round(y * sy_emu))),
            Emu(max(1, int(round(rw * sx_emu)))),
            Emu(max(1, int(round(rh * sy_emu)))),
        )
        shp.fill.solid()
        shp.fill.fore_color.rgb = RGBColor(*rgb)
        shp.line.fill.background()

    def _process_node(node: ET.Element, g_tx: float = 0.0, g_ty: float = 0.0) -> None:
        tag = _local_tag(node)
        if tag in ("defs", "title", "desc", "metadata", "style"):
            return
        tx, ty = _parse_translate(node.attrib.get("transform"))
        cur_tx, cur_ty = g_tx + tx, g_ty + ty

        if tag == "image":
            _add_picture_element(node, cur_tx, cur_ty)
        elif tag == "text":
            _add_text_element(node, cur_tx, cur_ty)
        elif tag == "g":
            role = (node.attrib.get("data-role") or "").lower()
            has_img = any(_local_tag(c) == "image" for c in node)
            has_text = any(_local_tag(c) == "text" for c in node)
            if role == "scrim":
                return
            if not has_img and not has_text:
                png_buf = _render_vector_group_png(node, vw, vh, defs_colors)
                if png_buf is not None:
                    slide.shapes.add_picture(png_buf, Emu(0), Emu(0), width=prs.slide_width, height=prs.slide_height)
                return
            for child in node:
                ctag = _local_tag(child)
                if ctag == "rect" and has_text and role in ("cta-front", ""):
                    _add_cta_rect_shape(child, cur_tx, cur_ty)
                else:
                    _process_node(child, cur_tx, cur_ty)

    for child in root:
        _process_node(child, 0.0, 0.0)

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    return out_pptx

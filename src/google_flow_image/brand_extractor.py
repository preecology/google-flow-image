"""Multi-source Brand Kit Auto-Extractor: Website URL, Canva public link, Guideline file (PNG/JPG/SVG/PDF/TXT), and Prompt."""

from __future__ import annotations

import base64
import colorsys
import hashlib
import html as html_lib
import io
import math
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from PIL import Image

from google_flow_image.agency import (
    BrandKit,
    BrandTemplate,
    BrandVoice,
    ColorPalette,
    FontRole,
)
from google_flow_image.google_fonts import GOOGLE_FONTS_CATALOG

_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_RGB_RE = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")
_GFONT_PARAM_RE = re.compile(r"family=([A-Za-z0-9+%\- ]+)")
_CSS_FONT_RE = re.compile(r"font-family\s*:\s*([^;}{]+)", re.IGNORECASE)

_CATALOG_FONTS_BY_LOWER: dict[str, str] = {f["family"].lower(): f["family"] for f in GOOGLE_FONTS_CATALOG}

# Curated creative industry archetypes used when extracting from Prompts or enriching sparse sites
_ARCHETYPES: list[dict[str, Any]] = [
    {
        "id": "fnb",
        "keywords": ["coffee", "cà phê", "cafe", "trà", "tea", "matcha", "bakery", "bánh", "food", "f&b", "nhà hàng", "đồ uống", "roast", "brew"],
        "client": "F&B & Beverage",
        "palettes": [
            ("Core Brand Palette", ["#1B4332", "#2D6A4F", "#D4A373", "#FAEDCD", "#261C15"]),
            ("Seasonal Accent", ["#E76F51", "#F4A261", "#E9C46A", "#264653"]),
        ],
        "headline_font": "Playfair Display",
        "body_font": "Be Vietnam Pro",
        "tone_tags": ["Thủ công", "Ấm áp", "Gần gũi", "Editorial"],
        "dos": "Ánh sáng tự nhiên ấm, bề mặt gốm thô/gỗ mộc, chi tiết giọt sương và hơi ấm chân thực.",
        "donts": "Tránh ánh sáng đèn huỳnh quang lạnh, màu neon gắt hoặc đạo cụ nhựa bóng.",
        "templates": [
            ("Hero Packshot Sản phẩm 3:4", "product", "realistic", "3:4", "morning"),
            ("Lifestyle Campaign KV 16:9", "poster", "editorial", "16:9", "golden"),
        ],
    },
    {
        "id": "beauty",
        "keywords": ["skincare", "beauty", "mỹ phẩm", "cosmetic", "spa", "wellness", "botanical", "thảo mộc", "serum", "perfume", "nước hoa", "organic", "natural"],
        "client": "Beauty & Wellness",
        "palettes": [
            ("Botanical Core", ["#14532D", "#6B8E78", "#E6D5C3", "#FAF7F2", "#1F2937"]),
            ("Dewy Glow Accent", ["#D97757", "#F3C6B8", "#C8B6FF", "#2B2D42"]),
        ],
        "headline_font": "Cormorant Garamond",
        "body_font": "Be Vietnam Pro",
        "tone_tags": ["Thuần khiết", "Tinh tế", "Tối giản", "Sang trọng"],
        "dos": "Ánh sáng ban mai mềm mại, chất liệu thủy tinh mờ, đá tự nhiên và giọt nước tinh khiết.",
        "donts": "Tránh bố cục rối rắm, tương phản gắt hoặc màu sắc công nghiệp nặng nề.",
        "templates": [
            ("Studio Packshot Mỹ phẩm 3:4", "product", "realistic", "3:4", "morning"),
            ("Editorial Beauty KV 4:3", "portrait", "editorial", "4:3", "soft"),
        ],
    },
    {
        "id": "tech",
        "keywords": ["tech", "saas", "ai", "app", "software", "fintech", "công nghệ", "startup", "digital", "cloud", "dev", "crypto", "gaming", "agency"],
        "client": "Technology & Digital",
        "palettes": [
            ("Electric Core", ["#0F172A", "#6366F1", "#06B6D4", "#F8FAFC", "#1E293B"]),
            ("Signal Accent", ["#10B981", "#8B5CF6", "#F59E0B", "#EC4899"]),
        ],
        "headline_font": "Space Grotesk",
        "body_font": "Inter",
        "tone_tags": ["Hiện đại", "Tiên phong", "Sắc nét", "Tối giản"],
        "dos": "Bố cục sạch có lưới rõ ràng, ánh sáng studio kính/kim loại tinh xảo, tương phản sắc nét.",
        "donts": "Tránh phong cách cổ điển rườm rà, hiệu ứng stock cũ kỹ hoặc chữ khó đọc.",
        "templates": [
            ("Hero Tech Key Visual 16:9", "poster", "3d", "16:9", "studio"),
            ("Social Feature Card 1:1", "product", "minimal", "1:1", "neon"),
        ],
    },
    {
        "id": "luxury",
        "keywords": ["luxury", "cao cấp", "thời trang", "fashion", "jewelry", "trang sức", "hotel", "resort", "bất động sản", "real estate", "kiến trúc", "architecture", "watch"],
        "client": "Luxury & Lifestyle",
        "palettes": [
            ("Heritage Luxury", ["#111827", "#C5A059", "#F3ECE1", "#374151", "#78350F"]),
            ("Editorial Slate", ["#1E293B", "#94A3B8", "#E2E8F0", "#B45309"]),
        ],
        "headline_font": "Playfair Display",
        "body_font": "Montserrat",
        "tone_tags": ["Đẳng cấp", "Tinh xảo", "Vượt thời gian", "Editorial"],
        "dos": "Ánh sáng điêu khắc (chiaroscuro), bề mặt đá marble, kim loại chải xước và bố cục khoảng thở rộng.",
        "donts": "Tránh màu cầu vồng chói, sticker hoạt hình hoặc khung hình chật chội.",
        "templates": [
            ("Editorial Lookbook 3:4", "portrait", "editorial", "3:4", "dramatic"),
            ("Flagship Campaign KV 16:9", "landscape", "cinematic", "16:9", "golden"),
        ],
    },
    {
        "id": "youth",
        "keywords": ["gen z", "streetwear", "năng động", "thể thao", "sport", "âm nhạc", "music", "festival", "trẻ trung", "pop", "bold", "sáng tạo", "creative"],
        "client": "Youth & Culture",
        "palettes": [
            ("Bold Pop Core", ["#18181B", "#FF4D4F", "#FACC15", "#38BDF8", "#FAFAFA"]),
            ("Neon Energy", ["#A855F7", "#22C55E", "#FB923C", "#09090B"]),
        ],
        "headline_font": "Bricolage Grotesque",
        "body_font": "Plus Jakarta Sans",
        "tone_tags": ["Táo bạo", "Năng động", "Cá tính", "Bắt trend"],
        "dos": "Góc máy năng động, màu sắc tương phản mạnh, typography lớn ấn tượng và ánh sáng flash editorial.",
        "donts": "Tránh tông màu nhạt nhòa, bố cục cứng nhắc kiểu văn phòng.",
        "templates": [
            ("Bold Poster KV 3:4", "poster", "editorial", "3:4", "dramatic"),
            ("Reels / Story Visual 9:16", "portrait", "cinematic", "9:16", "neon"),
        ],
    },
    {
        "id": "education",
        "keywords": [
            "school", "trường", "quốc tế", "international", "academy", "university", "đại học",
            "education", "giáo dục", "campus", "admissions", "tuyển sinh", "student", "học sinh",
            "igcse", "ib ", "curriculum", "prospectus", "ais",
        ],
        "client": "Education & International School",
        "palettes": [
            ("Academic Heritage Core", ["#1C2946", "#E7B343", "#FFFFFF", "#F4F5F8", "#565D72"]),
            ("Editorial Support", ["#FBF0D5", "#87620F", "#DDE0E8", "#131D33"]),
        ],
        "headline_font": "Inter",
        "body_font": "Newsreader",
        "tone_tags": ["Chuyên nghiệp", "Học thuật", "Gần gũi", "Editorial"],
        "dos": "Ảnh chân thực học sinh và khuôn viên trường với ánh sáng tự nhiên, bố cục tạp chí editorial rõ ràng, khoảng thở rộng.",
        "donts": "Tránh ảnh stock công nghiệp, cắt xén logo, dùng chữ màu vàng sáng trên nền trắng thiếu tương phản hoặc hiệu ứng hoạt hình rẻ tiền.",
        "templates": [
            ("Editorial Admissions KV 4:5", "portrait", "editorial", "3:4", "morning"),
            ("Campus Life & Achievements 16:9", "landscape", "cinematic", "16:9", "golden"),
        ],
    },
]


def _normalize_hex(raw: str) -> str | None:
    s = raw.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return None
    try:
        int(s, 16)
    except ValueError:
        return None
    return f"#{s.upper()}"


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _color_distance(h1: str, h2: str) -> float:
    """Perceptual Redmean weighted RGB distance (far closer to human vision than raw Euclidean RGB)."""
    r1, g1, b1 = _hex_to_rgb(h1)
    r2, g2, b2 = _hex_to_rgb(h2)
    rmean = (r1 + r2) / 2.0
    dr, dg, db = r1 - r2, g1 - g2, b1 - b2
    return math.sqrt(
        (2.0 + rmean / 256.0) * (dr * dr)
        + 4.0 * (dg * dg)
        + (2.0 + (255.0 - rmean) / 256.0) * (db * db)
    ) * 0.52


def _relative_luminance(hex_str: str) -> float:
    """WCAG 2.1 relative luminance in [0.0, 1.0]."""
    def _lin(ch: int) -> float:
        s = ch / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_str)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_contrast_ratio(h1: str, h2: str) -> float:
    """Compute WCAG 2.1 contrast ratio between two HEX colors (1.0 to 21.0)."""
    l1, l2 = _relative_luminance(h1), _relative_luminance(h2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _dedupe_distinct_colors(hexes: list[str], *, min_dist: float = 42.0, limit: int = 8) -> list[str]:
    """Keep visually distinct colors in order, skipping near-duplicates."""
    kept: list[str] = []
    for raw in hexes:
        norm = _normalize_hex(raw)
        if not norm:
            continue
        if all(_color_distance(norm, k) >= min_dist for k in kept):
            kept.append(norm)
        if len(kept) >= limit:
            break
    return kept


def extract_colors_from_image_bytes(img_bytes: bytes, *, limit: int = 6) -> list[str]:
    """Extract visually distinct dominant brand HEX colors from a PNG/JPG/WebP image via PIL quantization."""
    with Image.open(io.BytesIO(img_bytes)) as raw:
        im = raw.convert("RGBA")
        im.thumbnail((220, 220), Image.Resampling.LANCZOS)
        # Filter out fully transparent pixels
        raw_pixels = getattr(im, "get_flattened_data", im.getdata)()
        opaque_pixels = [(r, g, b) for (r, g, b, a) in raw_pixels if a > 128]
        if not opaque_pixels:
            return []
        rgb_img = Image.new("RGB", (len(opaque_pixels), 1))
        rgb_img.putdata(opaque_pixels)
        pal_img = rgb_img.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
        palette = pal_img.getpalette() or []
        counts = Counter(getattr(pal_img, "get_flattened_data", pal_img.getdata)())

    scored: list[tuple[float, str]] = []
    total = max(1, sum(counts.values()))
    for idx, cnt in counts.most_common(16):
        r, g, b = palette[idx * 3 : idx * 3 + 3]
        hex_c = f"#{r:02X}{g:02X}{b:02X}"
        _, sat, val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        freq = cnt / total
        # Slightly boost brand-rich saturated colors while still keeping dark/light anchor tones
        weight = freq * (1.0 + 1.4 * sat) * (0.45 if (val > 0.96 and sat < 0.08) else 1.0)
        scored.append((weight, hex_c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return _dedupe_distinct_colors([c for _, c in scored], min_dist=44.0, limit=limit)


def extract_colors_and_fonts_from_text(text: str) -> tuple[list[str], list[str]]:
    """Extract explicit HEX/RGB colors and known Google Font family names from CSS, SVG, PDF text, or prompts."""
    found_hexes: list[str] = []
    for m in _HEX_RE.findall(text):
        norm = _normalize_hex(m)
        if norm:
            found_hexes.append(norm)
    for r_s, g_s, b_s in _RGB_RE.findall(text):
        r, g, b = int(r_s), int(g_s), int(b_s)
        if r <= 255 and g <= 255 and b <= 255:
            found_hexes.append(f"#{r:02X}{g:02X}{b:02X}")

    # Rank non-white/non-black colors first by frequency
    counts = Counter(found_hexes)
    ranked = sorted(
        counts.keys(),
        key=lambda c: (0 if c in ("#FFFFFF", "#000000") else 1, counts[c]),
        reverse=True,
    )
    distinct_colors = _dedupe_distinct_colors(ranked, min_dist=36.0, limit=8)

    # Extract Google Fonts from query strings, CSS font-family rules, and direct mentions (preserving text order)
    found_fonts: list[str] = []
    for raw_fam in _GFONT_PARAM_RE.findall(text):
        clean = urllib.parse.unquote_plus(raw_fam).split(":")[0].strip()
        if clean and clean not in found_fonts:
            found_fonts.append(clean)

    for raw_rule in _CSS_FONT_RE.findall(text):
        for part in raw_rule.split(","):
            clean = part.strip().strip("'\"").strip()
            low = clean.lower()
            if low in _CATALOG_FONTS_BY_LOWER:
                canonical = _CATALOG_FONTS_BY_LOWER[low]
                if canonical not in found_fonts:
                    found_fonts.append(canonical)

    text_low = text.lower()
    mention_hits: list[tuple[int, str]] = []
    for low, canonical in _CATALOG_FONTS_BY_LOWER.items():
        if len(low) >= 5:
            match = re.search(rf"\b{re.escape(low)}\b", text_low)
            if match:
                mention_hits.append((match.start(), canonical))
    mention_hits.sort(key=lambda item: item[0])
    for _, canonical in mention_hits:
        if canonical not in found_fonts:
            found_fonts.append(canonical)

    return distinct_colors, found_fonts


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """Best-effort PDF text extraction (uses pypdf if available, else pure-Python zlib stream scan)."""
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        reader = PdfReader(io.BytesIO(pdf_bytes))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:12])
    except Exception:
        pass

    chunks: list[str] = [pdf_bytes.decode("latin-1", errors="ignore")]
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        try:
            decompressed = zlib.decompress(match.group(1))
            chunks.append(decompressed.decode("latin-1", errors="ignore"))
        except Exception:
            continue
    return "\n".join(chunks)


class _WebsiteMetaParser(HTMLParser):
    """Lightweight stdlib HTML parser extracting title, OpenGraph meta, stylesheets, logos, and inline logo SVG."""

    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._in_style = False
        self.inline_css: list[str] = []
        self.meta: dict[str, str] = {}
        self.stylesheets: list[str] = []
        self.google_font_urls: list[str] = []
        self.logo_candidates: list[tuple[int, str]] = []  # (priority, url)
        self.in_header_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t == "h1" and not self.h1_parts:
            self._in_h1 = True
        elif t == "style":
            self._in_style = True
        elif t in ("header", "nav"):
            self.in_header_depth += 1
        elif t == "meta":
            key = (attr.get("property") or attr.get("name") or "").strip().lower()
            content = attr.get("content", "").strip()
            if key and content and key not in self.meta:
                self.meta[key] = content
        elif t == "link":
            rel = attr.get("rel", "").lower()
            href = attr.get("href", "").strip()
            if not href:
                return
            if "fonts.googleapis.com" in href:
                self.google_font_urls.append(href)
            elif "stylesheet" in rel:
                self.stylesheets.append(href)
            elif "apple-touch-icon" in rel:
                self.logo_candidates.append((80, href))
            elif "icon" in rel:
                prio = 85 if href.lower().endswith(".svg") else 70
                self.logo_candidates.append((prio, href))
        elif t == "img":
            src = attr.get("src", "").strip()
            alt = attr.get("alt", "").lower()
            cls = attr.get("class", "").lower()
            if src and not src.startswith("data:"):
                if "logo" in src.lower() or "logo" in alt or "logo" in cls or "brand" in cls:
                    prio = 95 if src.lower().endswith(".svg") else 90
                    self.logo_candidates.append((prio, src))
                elif self.in_header_depth > 0:
                    self.logo_candidates.append((65, src))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "h1":
            self._in_h1 = False
        elif t == "style":
            self._in_style = False
        elif t in ("header", "nav") and self.in_header_depth > 0:
            self.in_header_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        elif self._in_h1:
            self.h1_parts.append(data)
        elif self._in_style:
            self.inline_css.append(data)


_DATA_URI_IMG_RE = re.compile(
    r'([a-zA-Z0-9_-]{0,40})\s*[:=]\s*["\']data:image/([a-zA-Z0-9+.-]+);base64,([A-Za-z0-9+/=\s]+)["\']'
)
_IMG_TAG_DATA_RE = re.compile(
    r'<img\b([^>]*?)src=["\']data:image/([a-zA-Z0-9+.-]+);base64,([A-Za-z0-9+/=\s]+)["\']([^>]*)>',
    re.IGNORECASE | re.DOTALL,
)
_INLINE_SVG_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)


def analyze_logo_visual_variant(raw_bytes: bytes, ext: str = ".png") -> dict[str, Any]:
    """Dynamically classify any PNG/WebP/JPG/SVG logo by pixel luminance, saturation, and geometry.

    Returns {variant: 'primary'|'dark'|'mono', orientation: 'Landscape'|'Portrait'|'Square', width, height}.
    Works regardless of filename or variable naming!
    """
    ext_low = ext.lower()
    if ext_low == ".svg":
        text = raw_bytes.decode("utf-8", errors="ignore")
        vb_m = re.search(r'viewBox=["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)', text, re.IGNORECASE)
        w, h = (float(vb_m.group(1)), float(vb_m.group(2))) if vb_m else (100.0, 100.0)
        ratio = w / max(1.0, h)
        orientation = "Landscape" if ratio >= 1.35 else ("Portrait" if ratio <= 0.85 else "Square")
        hexes = [_normalize_hex(m) for m in _HEX_RE.findall(text)]
        hexes = [c for c in hexes if c]
        if hexes:
            lums = [_relative_luminance(c) for c in hexes]
            sats = [colorsys.rgb_to_hsv(*[v / 255.0 for v in _hex_to_rgb(c)])[1] for c in hexes]
            avg_lum = sum(lums) / len(lums)
            avg_sat = sum(sats) / len(sats)
            if avg_lum > 0.72 and avg_sat < 0.22:
                variant = "dark"
            elif avg_lum < 0.18 and avg_sat < 0.22:
                variant = "mono"
            else:
                variant = "primary"
        elif re.search(r'fill=["\'](?:#fff|#ffffff|white)["\']', text, re.IGNORECASE):
            variant = "dark"
        else:
            variant = "primary"
        return {"variant": variant, "orientation": orientation, "width": int(w), "height": int(h)}

    try:
        with Image.open(io.BytesIO(raw_bytes)) as raw:
            w, h = raw.size
            im = raw.convert("RGBA")
            im.thumbnail((128, 128), Image.Resampling.BILINEAR)
            pixels = getattr(im, "get_flattened_data", im.getdata)()
            opaque = [(r, g, b) for (r, g, b, a) in pixels if a > 64]
            ratio = w / max(1, h)
            orientation = "Landscape" if ratio >= 1.35 else ("Portrait" if ratio <= 0.85 else "Square")
            if not opaque:
                return {"variant": "primary", "orientation": orientation, "width": w, "height": h}
            # Sample up to 2000 pixels evenly for fast, deterministic luminance & saturation scoring
            step = max(1, len(opaque) // 2000)
            sample = opaque[::step]
            lums: list[float] = []
            chromas: list[float] = []
            for r, g, b in sample:
                lums.append((0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0)
                chromas.append((max(r, g, b) - min(r, g, b)) / 255.0)
            avg_lum = sum(lums) / len(lums)
            avg_chroma = sum(chromas) / len(chromas)
            if avg_lum > 0.76 and avg_chroma < 0.16:
                variant = "dark"  # Light/White artwork intended for dark backgrounds
            elif avg_lum < 0.22 and avg_chroma < 0.12:
                variant = "mono"  # Dark monochrome artwork
            else:
                variant = "primary"
            return {"variant": variant, "orientation": orientation, "width": w, "height": h}
    except Exception:
        return {"variant": "primary", "orientation": "Square", "width": 0, "height": 0}


def _classify_logo_label_and_variant(
    raw_bytes: bytes,
    ext: str,
    raw_key: str,
    alt_text: str,
    idx: int,
) -> tuple[str, str]:
    """Infer logo display name and variant using real pixel/SVG visual analysis first, refined by alt/key metadata."""
    vis = analyze_logo_visual_variant(raw_bytes, ext)
    variant = vis["variant"]
    orientation = vis["orientation"]

    combined = f"{raw_key} {alt_text}".lower()
    if variant == "primary" and any(tok in combined for tok in ("white", "reverse", "knockout", "invert")):
        variant = "dark"
    elif variant == "primary" and any(tok in combined for tok in ("mono", "black", "single")):
        variant = "mono"

    tone_label = {"dark": "Reverse / White", "mono": "Monochrome", "primary": "Full Colour"}[variant]
    if alt_text.strip() and len(alt_text.strip()) >= 3:
        return alt_text.strip()[:60], variant
    if raw_key and raw_key.lower() not in ("src", "href", "url", "image", "img") and not raw_key.startswith("inline_svg"):
        return f"Logo {orientation} ({tone_label})", variant
    return f"Logo {orientation} · {tone_label} #{idx}", variant


def _extract_embedded_assets_from_html(html_text: str, brand_name: str = "") -> list[dict[str, Any]]:
    """Extract all unique embedded base64 PNG/SVG/WebP/JPG logos (from <img> and <script> maps) and inline <svg> logos."""
    by_hash: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    def _register(raw_bytes: bytes, ext: str, key: str, alt: str, has_explicit_label: bool) -> None:
        if len(raw_bytes) < 120:
            return
        digest = hashlib.sha256(raw_bytes).hexdigest()[:12]
        name, variant = _classify_logo_label_and_variant(raw_bytes, ext, key, alt, len(order) + 1)
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or f"logo-{len(order) + 1}"
        filename = f"{slug}{ext}"
        if digest in by_hash:
            if has_explicit_label and by_hash[digest]["name"].startswith("Logo "):
                by_hash[digest]["name"] = name
                by_hash[digest]["filename"] = filename
            return
        order.append(digest)
        by_hash[digest] = {
            "name": name,
            "role": "logo",
            "variant": variant,
            "filename": filename,
            "bytes": raw_bytes,
        }

    # 1. Embedded <img src="data:image/..."> tags (captures alt text)
    for m in _IMG_TAG_DATA_RE.finditer(html_text):
        attrs = f"{m.group(1)} {m.group(4)}"
        fmt = m.group(2).lower()
        b64 = m.group(3)
        alt_m = re.search(r'alt=["\']([^"\']*)["\']', attrs, re.IGNORECASE)
        alt_text = html_lib.unescape(alt_m.group(1)).strip() if alt_m else ""
        try:
            blob = base64.b64decode(b64)
        except Exception:
            continue
        ext = ".svg" if "svg" in fmt else (".webp" if "webp" in fmt else (".jpg" if "jpeg" in fmt or "jpg" in fmt else ".png"))
        _register(blob, ext, "src", alt_text, has_explicit_label=bool(alt_text))

    # 2. Embedded data:image/* inside JS objects/variables
    for m in _DATA_URI_IMG_RE.finditer(html_text):
        key = m.group(1) or ""
        fmt = m.group(2).lower()
        b64 = m.group(3)
        try:
            blob = base64.b64decode(b64)
        except Exception:
            continue
        ext = ".svg" if "svg" in fmt else (".webp" if "webp" in fmt else (".jpg" if "jpeg" in fmt or "jpg" in fmt else ".png"))
        is_named = bool(key) and key.lower() not in ("src", "href", "url")
        _register(blob, ext, key, "", has_explicit_label=is_named)

    # 3. Inline <svg> logo candidates (non-tiny decorative icons)
    for idx, svg_m in enumerate(_INLINE_SVG_RE.finditer(html_text)):
        svg_str = svg_m.group(0)
        if len(svg_str) < 220 or len(svg_str) > 300_000:
            continue
        low_head = svg_str[:220].lower()
        if any(tok in low_head for tok in ("logo", "brand", "wordmark", "emblem")) or len(order) == 0:
            _register(
                svg_str.encode("utf-8"),
                ".svg",
                f"inline_svg_{idx + 1}",
                f"{brand_name or 'Brand'} Vector Logo" if idx == 0 else f"Vector Logo #{idx + 1}",
                has_explicit_label=True,
            )
            if len(order) >= 8:
                break

    return [by_hash[h] for h in order[:8]]


def _strip_html_to_lines(html_text: str) -> str:
    """Strip scripts/styles/data URIs and convert HTML blocks into readable lines."""
    no_code = re.sub(r"<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>", "\n", html_text, flags=re.IGNORECASE | re.DOTALL)
    no_uri = re.sub(r'data:image/[^"\')\s]+', "", no_code)
    spaced = re.sub(r"</?(?:p|div|li|tr|h[1-6]|section|br|td|th)[^>]*>", "\n", no_uri, flags=re.IGNORECASE)
    plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", spaced))
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in plain.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _extract_html_guideline_semantics(html_text: str) -> dict[str, Any]:
    """Dynamically extract structured palettes, CSS/table typography roles, and EN/VI visual rules from any HTML document."""
    plain = _strip_html_to_lines(html_text)
    plain_low = plain.lower()
    lines = plain.splitlines()

    def _find_fonts_in_order(snippet: str) -> list[str]:
        s_low = snippet.lower()
        hits: list[tuple[int, str]] = []
        for low, canonical in _CATALOG_FONTS_BY_LOWER.items():
            if len(low) >= 4:
                m = re.search(rf"\b{re.escape(low)}\b", s_low)
                if m:
                    hits.append((m.start(), canonical))
        hits.sort(key=lambda x: x[0])
        out: list[str] = []
        for _, fam in hits:
            if fam not in out:
                out.append(fam)
        return out

    # 1. Dynamic Typography Role Extraction (EN + VI tables, headings, and CSS selector scoring)
    role_fonts: dict[str, tuple[str, int]] = {}
    priority_fonts: list[str] = []

    # 1a. Explicit "Typography / Kiểu chữ / Font chữ: FontA + FontB" heading declaration
    m_type_head = re.search(r"(?:typography|kiểu\s+chữ|font\s+chữ)\s*[:\-–—]\s*([^\n]{3,90})", plain, re.IGNORECASE)
    if m_type_head:
        for fam in _find_fonts_in_order(m_type_head.group(1)):
            if fam not in priority_fonts:
                priority_fonts.append(fam)

    # 1b. Bilingual role-to-font pairs in tables or specs
    role_patterns = [
        ("title", re.compile(r"^(?:title|display|editorial|tiêu\s*đề\s*chính)\b", re.IGNORECASE)),
        ("heading", re.compile(r"^(?:heading|headline|h1|tiêu\s*đề)\b", re.IGNORECASE)),
        ("subheading", re.compile(r"^(?:subheading|subhead|h2|phụ\s*đề)\b", re.IGNORECASE)),
        ("body", re.compile(r"^(?:body|paragraph|reading\s*text|nội\s*dung|văn\s*bản)\b", re.IGNORECASE)),
        ("caption", re.compile(r"^(?:label|caption|eyebrow|quote|chú\s*thích|nhãn)\b", re.IGNORECASE)),
    ]
    for i, ln in enumerate(lines):
        window = " ".join(lines[i : min(len(lines), i + 3)])
        for role_key, pat in role_patterns:
            if role_key in role_fonts:
                continue
            if pat.search(ln) and len(ln) <= 80:
                found = _find_fonts_in_order(window)
                if found:
                    w_m = re.search(r"\b(300|400|500|600|700|800|900)\b", window)
                    default_w = {"title": 800, "heading": 700, "subheading": 600, "body": 400, "caption": 500}[role_key]
                    role_fonts[role_key] = (found[0], int(w_m.group(1)) if w_m else default_w)
                    if found[0] not in priority_fonts:
                        priority_fonts.append(found[0])

    # 1c. CSS selector-aware font scoring (h1/h2/.hero vs body/p)
    for sel_pat, target_roles in [
        (r"(?:h1|h2|\.hero|\.title|\.heading)[^{]*\{([^}]+)\}", ("heading", "title")),
        (r"(?:^|[\s,}])(?:body|html|p)\s*\{([^}]+)\}", ("body",)),
    ]:
        for css_m in re.finditer(sel_pat, html_text, re.IGNORECASE | re.DOTALL):
            ff_m = _CSS_FONT_RE.search(css_m.group(1))
            if not ff_m:
                continue
            found = _find_fonts_in_order(ff_m.group(1))
            if found:
                if found[0] not in priority_fonts:
                    priority_fonts.append(found[0])
                for r_key in target_roles:
                    if r_key not in role_fonts:
                        role_fonts[r_key] = (found[0], 700 if r_key != "body" else 400)

    # 2. Dynamic Bilingual Palette Section Scanner (handles ANY EN/VI palette headings + :root CSS variables)
    structured_palettes: list[ColorPalette] = []
    palette_heading_re = re.compile(
        r"^(?:\d+\.\s*)?([^\n]{3,65}?(?:palette|bảng\s*màu|màu\s*chính|màu\s*phụ|màu\s*nhấn|text-safe|brand\s*extensions|direction\s*a)[^\n]{0,35})$",
        re.IGNORECASE,
    )
    heading_positions: list[tuple[int, str]] = []
    offset = 0
    for ln in lines:
        m = palette_heading_re.match(ln)
        if m and not re.search(r"official\s+\d+-swatch|color\s+system|hệ\s+thống\s+màu", ln, re.IGNORECASE):
            heading_positions.append((offset, m.group(1).strip()))
        offset += len(ln) + 1

    for idx, (start_pos, raw_heading) in enumerate(heading_positions):
        end_pos = heading_positions[idx + 1][0] if idx + 1 < len(heading_positions) else min(len(plain), start_pos + 1600)
        chunk = plain[start_pos:end_pos]
        next_sec = re.search(r"\b(?:SECTION|PHẦN)\s+0?\d\b", chunk[20:], re.IGNORECASE)
        if next_sec:
            chunk = chunk[: 20 + next_sec.start()]
        raw_hexes: list[str] = []
        for h in _HEX_RE.findall(chunk):
            norm = _normalize_hex(h)
            if norm and norm not in raw_hexes:
                raw_hexes.append(norm)
        if raw_hexes:
            clean_name = re.sub(r"^\d+\.\s*", "", raw_heading)
            clean_name = re.sub(r"\s*\(\d+\s*swatches?\)", "", clean_name, flags=re.IGNORECASE).strip()[:48]
            pid = f"pal-{re.sub(r'[^a-z0-9]+', '-', clean_name.lower()).strip('-')[:24] or idx}"
            structured_palettes.append(ColorPalette(id=pid, name=clean_name, colors=raw_hexes[:6]))

    # Fallback: extract named :root CSS custom properties when no explicit palette headings exist
    if not structured_palettes:
        root_m = re.search(r":root\s*\{([^}]+)\}", html_text, re.IGNORECASE | re.DOTALL)
        if root_m:
            var_hexes: list[str] = []
            for var_m in re.finditer(r"--([a-zA-Z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,6})\b", root_m.group(1)):
                norm = _normalize_hex(var_m.group(2))
                if norm and norm not in var_hexes:
                    var_hexes.append(norm)
            if len(var_hexes) >= 3:
                structured_palettes.append(ColorPalette(id="pal-css-core", name="Core CSS Palette", colors=var_hexes[:5]))
                if len(var_hexes) > 5:
                    structured_palettes.append(ColorPalette(id="pal-css-support", name="Support & Surface", colors=var_hexes[5:10]))

    # 3. Dynamic Bilingual Visual Do's / Don'ts Extraction (EN + VI)
    dos_hits: list[str] = []
    donts_hits: list[str] = []
    dont_markers = ("never ", "do not ", "don't ", "avoid ", "zero stock", "nothing cut", "stays out of", "tránh ", "không dùng ", "không được ")
    do_markers = ("always ", "must use", "approved ", "safe zone", "clear space", "editorial", "nên dùng ", "luôn giữ ", "ưu tiên ", "chuẩn ")
    for ln in lines:
        if len(ln) < 16 or len(ln) > 220:
            continue
        l_low = ln.lower()
        if any(k in l_low for k in dont_markers):
            if ln not in donts_hits:
                donts_hits.append(ln)
        elif any(k in l_low for k in do_markers):
            if ln not in dos_hits:
                dos_hits.append(ln)

    # 4. Detect pending / missing logo slots noted inside the guideline itself
    warnings: list[str] = []
    pending_reexport = len(re.findall(r"re-export|pending\s+(?:re-export|export|asset)", plain_low))
    if pending_reexport >= 2:
        warnings.append(
            "Tài liệu gốc ghi chú một số biến thể logo đang chờ 'Re-export' (chưa nhúng file thật trong HTML). "
            "PFS đã trích xuất đủ toàn bộ các file logo thật đang có sẵn bên trong tệp."
        )

    return {
        "plain_text": plain,
        "role_fonts": role_fonts,
        "priority_fonts": priority_fonts,
        "structured_palettes": structured_palettes,
        "dos": " · ".join(dos_hits[:3]),
        "donts": " · ".join(donts_hits[:3]),
        "warnings": warnings,
    }


def _http_fetch(url: str, *, timeout: int = 12, max_bytes: int = 2_500_000) -> tuple[bytes, str, str]:
    """Fetch a URL safely and return (bytes, content_type, final_url)."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,image/svg+xml,image/*,text/css,*/*;q=0.8",
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = resp.headers.get("Content-Type", "")
        final_url = resp.geturl()
        body = resp.read(max_bytes)
        return body, ctype, final_url


def _synthesize_neutral_profile(colors: list[str]) -> dict[str, Any]:
    """Derive a clean, non-hardcoded brand profile from extracted palette temperature & saturation when no industry keyword matches."""
    warm_votes = 0
    vivid_votes = 0
    for c in colors[:4]:
        r, g, b = _hex_to_rgb(c)
        h, s, _ = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if s >= 0.45:
            vivid_votes += 1
        if h <= 0.16 or h >= 0.85:
            warm_votes += 1
    is_warm = warm_votes >= max(1, len(colors[:4]) // 2)
    is_vivid = vivid_votes >= max(1, len(colors[:4]) // 2)
    return {
        "id": "custom",
        "client": "Brand Identity",
        "palettes": [
            ("Core Brand Palette", colors[:5] if len(colors) >= 3 else ["#1E293B", "#3B82F6", "#F8FAFC", "#64748B"]),
            ("Accent & Support", ["#F59E0B", "#10B981", "#E2E8F0", "#0F172A"]),
        ],
        "headline_font": "Playfair Display" if (is_warm and not is_vivid) else "Plus Jakarta Sans",
        "body_font": "Be Vietnam Pro",
        "tone_tags": (["Ấm áp", "Tinh tế", "Editorial"] if is_warm else ["Hiện đại", "Rõ ràng", "Chuyên nghiệp"])
        + (["Nổi bật"] if is_vivid else ["Tối giản"]),
        "dos": "Giữ nhất quán hệ màu thương hiệu, khoảng thở bố cục rõ ràng và ánh sáng tự nhiên sắc nét.",
        "donts": "Tránh lệch mã màu HEX thương hiệu, cắt xén logo hoặc dùng hình ảnh stock rời rạc.",
        "templates": [
            ("Campaign Key Visual 4:5", "poster", "editorial", "3:4", "morning" if is_warm else "studio"),
            ("Hero Presentation Visual 16:9", "landscape", "realistic", "16:9", "golden" if is_warm else "soft"),
        ],
    }


def _pick_archetype(text: str, colors: list[str] | None = None) -> dict[str, Any]:
    low = text.lower()
    best = _ARCHETYPES[0]
    best_score = 0
    for arch in _ARCHETYPES:
        score = sum(1 for kw in arch["keywords"] if kw in low)
        if score > best_score:
            best_score = score
            best = arch
    return best if best_score > 0 else _synthesize_neutral_profile(colors or [])


def _infer_brand_name_from_prompt(prompt: str) -> str:
    quoted = re.search(r"[\"“'«]([^\"”'»]{2,40})[\"”'»]", prompt)
    if quoted:
        return quoted.group(1).strip()
    m = re.search(r"(?:thương hiệu|brand|nhãn hàng|dự án|cho)\s+([A-ZÀ-Ỹ][\w\s&\-]{1,32})", prompt, re.IGNORECASE)
    if m:
        cleaned = re.split(r"[,.\-–—:|(\n]", m.group(1))[0].strip()
        if len(cleaned) >= 2:
            return cleaned[:40]
    words = [w for w in re.split(r"\s+", prompt.strip()) if w]
    return " ".join(words[:4])[:36] if words else "Brand Kit mới"


def extract_brand_kit_blueprint(
    *,
    prompt: str = "",
    url: str = "",
    file_name: str | None = None,
    file_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Extract a complete Canva-style BrandKit blueprint + downloaded/uploaded assets from URL, Canva link, file, or prompt."""
    clean_url = (url or "").strip()
    clean_prompt = (prompt or "").strip()

    # Auto-detect URL pasted directly inside the prompt field!
    if not clean_url and clean_prompt:
        m_url = re.search(r"https?://[^\s<>\"']+", clean_prompt)
        if m_url:
            clean_url = m_url.group(0).rstrip(".,);")

    if clean_url and not clean_url.startswith(("http://", "https://")):
        clean_url = f"https://{clean_url}"

    sources_used: list[str] = []
    warnings: list[str] = []
    extracted_colors: list[str] = []
    extracted_fonts: list[str] = []
    extracted_assets: list[dict[str, Any]] = []  # {name, role, variant, filename, bytes}
    semantic_role_fonts: dict[str, tuple[str, int]] = {}
    structured_palettes: list[ColorPalette] = []
    extracted_dos = ""
    extracted_donts = ""

    brand_name = ""
    client_label = ""
    tagline = ""
    mission = ""
    corpus_parts: list[str] = []

    if clean_prompt:
        sources_used.append("Prompt mô tả")
        corpus_parts.append(clean_prompt)
        p_colors, p_fonts = extract_colors_and_fonts_from_text(clean_prompt)
        extracted_colors.extend(p_colors)
        extracted_fonts.extend(p_fonts)

    def _ingest_html_document(html_text: str, *, allow_embedded_assets: bool = True) -> _WebsiteMetaParser:
        nonlocal brand_name, tagline, mission, extracted_dos, extracted_donts
        parser = _WebsiteMetaParser()
        parser.feed(html_text)
        raw_title = (
            parser.meta.get("og:site_name")
            or parser.meta.get("og:title")
            or "".join(parser.title_parts).strip()
            or "".join(parser.h1_parts).strip()
        )
        raw_title = html_lib.unescape(raw_title)
        raw_title = re.sub(r"\s*[-|–—]\s*Canva\s*$", "", raw_title, flags=re.IGNORECASE).strip()
        if raw_title and not brand_name:
            brand_name = re.split(r"\s*[|\-–—]\s*", raw_title)[0].strip()[:48] or raw_title[:48]
        desc = html_lib.unescape(parser.meta.get("og:description") or parser.meta.get("description") or "").strip()
        if desc and not tagline:
            tagline = desc[:110].strip()
            mission = desc[:300].strip()
            corpus_parts.append(desc)
        if raw_title:
            corpus_parts.append(raw_title)
        if parser.meta.get("theme-color"):
            norm = _normalize_hex(parser.meta["theme-color"])
            if norm:
                extracted_colors.insert(0, norm)

        sem = _extract_html_guideline_semantics(html_text)
        corpus_parts.append(sem["plain_text"][:5000])
        if sem["role_fonts"]:
            semantic_role_fonts.update(sem["role_fonts"])
        # Semantic priority fonts (explicit Typography declarations & body CSS) ALWAYS precede alphabetical Google Fonts URLs
        for pf in reversed(sem["priority_fonts"]):
            if pf in extracted_fonts:
                extracted_fonts.remove(pf)
            extracted_fonts.insert(0, pf)
        if sem["structured_palettes"] and not structured_palettes:
            structured_palettes.extend(sem["structured_palettes"])
            for pal in sem["structured_palettes"]:
                extracted_colors.extend(pal.colors)
        if sem["dos"] and not extracted_dos:
            extracted_dos = sem["dos"]
        if sem["donts"] and not extracted_donts:
            extracted_donts = sem["donts"]
        warnings.extend(sem["warnings"])

        if allow_embedded_assets:
            emb_assets = _extract_embedded_assets_from_html(html_text, brand_name=brand_name)
            extracted_assets.extend(emb_assets)
        return parser

    # 1. Process uploaded Brand Guideline file (HTML / PNG / JPG / WebP / SVG / PDF / TXT)
    if file_bytes and file_name:
        ext = Path(file_name).suffix.lower()
        stem = Path(file_name).stem or "Brand Asset"
        sources_used.append(f"Tệp {file_name}")
        if ext in (".html", ".htm"):
            html_text = file_bytes.decode("utf-8", errors="ignore")
            parser = _ingest_html_document(html_text, allow_embedded_assets=True)
            css_blob = "\n".join([*parser.inline_css, *parser.google_font_urls])
            h_colors, h_fonts = extract_colors_and_fonts_from_text(css_blob)
            extracted_colors.extend(h_colors)
            for f in h_fonts:
                if f not in extracted_fonts:
                    extracted_fonts.append(f)
        elif ext == ".svg":
            svg_text = file_bytes.decode("utf-8", errors="ignore")
            s_colors, s_fonts = extract_colors_and_fonts_from_text(svg_text)
            extracted_colors.extend(s_colors)
            extracted_fonts.extend(s_fonts)
            extracted_assets.append(
                {"name": stem, "role": "logo", "variant": "primary", "filename": file_name, "bytes": file_bytes}
            )
        elif ext in (".png", ".jpg", ".jpeg", ".webp"):
            try:
                img_colors = extract_colors_from_image_bytes(file_bytes, limit=6)
                extracted_colors.extend(img_colors)
                with Image.open(io.BytesIO(file_bytes)) as im:
                    w, h = im.size
                    has_alpha = im.mode in ("RGBA", "LA")
                # Small or transparent PNG -> likely a Logo; larger raster -> Brand Board / Photo reference
                is_logo = has_alpha and max(w, h) <= 1200 and (0.4 <= (w / max(1, h)) <= 3.5)
                extracted_assets.append(
                    {
                        "name": stem,
                        "role": "logo" if is_logo else "photo",
                        "variant": "primary" if is_logo else "",
                        "filename": file_name,
                        "bytes": file_bytes,
                    }
                )
            except Exception as exc:
                warnings.append(f"Không đọc được màu từ ảnh {file_name}: {exc}")
        elif ext == ".pdf":
            pdf_text = extract_text_from_pdf_bytes(file_bytes)
            corpus_parts.append(pdf_text[:4000])
            p_colors, p_fonts = extract_colors_and_fonts_from_text(pdf_text)
            extracted_colors.extend(p_colors)
            extracted_fonts.extend(p_fonts)
        else:
            txt = file_bytes.decode("utf-8", errors="ignore")
            corpus_parts.append(txt[:4000])
            t_colors, t_fonts = extract_colors_and_fonts_from_text(txt)
            extracted_colors.extend(t_colors)
            extracted_fonts.extend(t_fonts)

    # 2. Fetch Website or Canva Public Link
    if clean_url:
        parsed_u = urllib.parse.urlparse(clean_url)
        host = (parsed_u.netloc or "").lower()
        is_canva = "canva.com" in host or host.endswith(".canva.site")
        is_canva_private_edit = "canva.com" in host and "/edit" in parsed_u.path.lower()

        if is_canva_private_edit:
            warnings.append(
                "Link Canva '/edit' đang ở chế độ riêng tư. Hãy chuyển sang link Chia sẻ công khai ('Bất kỳ ai có liên kết đều xem được' — '/view' hoặc '.canva.site') "
                "hoặc xuất ảnh PNG/PDF từ Canva rồi tải lên ô Tệp Guideline để trích xuất trọn vẹn 100% bảng màu."
            )

        try:
            body, ctype, final_url = _http_fetch(clean_url, timeout=12)
            if "image/" in ctype.lower():
                # Direct image URL (e.g. brand sheet or logo URL)
                sources_used.append(f"Ảnh từ {host}")
                ext = ".svg" if "svg" in ctype.lower() else ".png"
                if ext == ".svg":
                    c_hex, c_fnt = extract_colors_and_fonts_from_text(body.decode("utf-8", errors="ignore"))
                    extracted_colors.extend(c_hex)
                    extracted_fonts.extend(c_fnt)
                else:
                    extracted_colors.extend(extract_colors_from_image_bytes(body, limit=6))
                extracted_assets.append(
                    {"name": host or "Web Logo", "role": "logo" if ext == ".svg" else "photo", "variant": "primary" if ext == ".svg" else "", "filename": f"imported{ext}", "bytes": body}
                )
            else:
                html = body.decode("utf-8", errors="ignore")
                sources_used.append(f"Canva ({host})" if is_canva else f"Website ({host})")
                parser = _ingest_html_document(html, allow_embedded_assets=not is_canva)
                if not client_label:
                    client_label = f"Canva Design · {host}" if is_canva else host

                css_blob = "\n".join([*parser.inline_css, *parser.google_font_urls])
                # Fetch up to 2 external CSS files for richer palette & font extraction
                for css_href in parser.stylesheets[:2]:
                    try:
                        abs_css = urllib.parse.urljoin(final_url, css_href)
                        c_bytes, _, _ = _http_fetch(abs_css, timeout=6, max_bytes=450_000)
                        css_blob += "\n" + c_bytes.decode("utf-8", errors="ignore")
                    except Exception:
                        continue

                w_colors, w_fonts = extract_colors_and_fonts_from_text(css_blob)
                extracted_colors.extend(w_colors)
                for wf in w_fonts:
                    if wf not in extracted_fonts:
                        extracted_fonts.append(wf)

                # For Canva links or visual pages, download og:image and quantize real artwork colors!
                og_img_url = parser.meta.get("og:image", "").strip()
                if og_img_url:
                    try:
                        abs_og = urllib.parse.urljoin(final_url, og_img_url)
                        og_bytes, og_ct, _ = _http_fetch(abs_og, timeout=8, max_bytes=4_000_000)
                        if "image/" in og_ct.lower() and "svg" not in og_ct.lower():
                            og_colors = extract_colors_from_image_bytes(og_bytes, limit=6)
                            if is_canva:
                                extracted_colors = og_colors + extracted_colors
                                extracted_assets.append(
                                    {
                                        "name": f"{brand_name or 'Canva'} Preview",
                                        "role": "graphic",
                                        "variant": "",
                                        "filename": "canva-preview.png",
                                        "bytes": og_bytes,
                                    }
                                )
                            elif len(extracted_colors) < 3:
                                extracted_colors.extend(og_colors)
                    except Exception:
                        pass

                # Download best external logo candidates if not already extracted as embedded data URIs
                if not is_canva and parser.logo_candidates:
                    parser.logo_candidates.sort(key=lambda x: x[0], reverse=True)
                    seen_logo_hashes = {hashlib.sha256(a["bytes"]).hexdigest()[:12] for a in extracted_assets if a.get("bytes")}
                    for _, logo_href in parser.logo_candidates[:3]:
                        try:
                            abs_logo = urllib.parse.urljoin(final_url, logo_href)
                            l_bytes, l_ct, _ = _http_fetch(abs_logo, timeout=6, max_bytes=1_500_000)
                            l_hash = hashlib.sha256(l_bytes).hexdigest()[:12]
                            if l_hash in seen_logo_hashes:
                                continue
                            ct_low = l_ct.lower()
                            if "svg" in ct_low or abs_logo.lower().endswith(".svg"):
                                vis = analyze_logo_visual_variant(l_bytes, ".svg")
                                extracted_assets.append(
                                    {
                                        "name": f"{brand_name or host} Logo",
                                        "role": "logo",
                                        "variant": vis["variant"],
                                        "filename": "website-logo.svg",
                                        "bytes": l_bytes,
                                    }
                                )
                                break
                            if any(k in ct_low for k in ("png", "webp", "jpeg", "jpg")):
                                ext = ".png" if "png" in ct_low else (".webp" if "webp" in ct_low else ".jpg")
                                vis = analyze_logo_visual_variant(l_bytes, ext)
                                extracted_assets.append(
                                    {
                                        "name": f"{brand_name or host} Logo",
                                        "role": "logo",
                                        "variant": vis["variant"],
                                        "filename": f"website-logo{ext}",
                                        "bytes": l_bytes,
                                    }
                                )
                                break
                        except Exception:
                            continue

                if is_canva and not extracted_colors:
                    warnings.append(
                        "Canva chặn đọc trực tiếp nội dung thiết kế riêng tư. Anh có thể xuất thiết kế Canva ra PNG/PDF rồi thả vào ô Tệp Guideline để lấy đủ 100% màu & bố cục."
                    )
        except Exception as exc:
            warnings.append(f"Không truy cập được link ({exc}). Đã tự phân tích từ mô tả / tệp đi kèm.")

    # 3. Synthesize cohesive Brand Kit combining extracted signals + dynamic profile
    full_corpus = " ".join(corpus_parts)
    arch = _pick_archetype(full_corpus, extracted_colors)

    if not brand_name:
        brand_name = _infer_brand_name_from_prompt(clean_prompt) if clean_prompt else (Path(file_name).stem if file_name else "Brand Kit mới")
    if not client_label:
        client_label = arch["client"]
    if not mission:
        mission = clean_prompt if clean_prompt else f"Bản sắc thị giác chuẩn {arch['client']} được trích xuất tự động cho {brand_name}."
    if not tagline:
        tagline = (clean_prompt[:90].strip() if clean_prompt else f"Nhận diện thương hiệu {brand_name}")

    deduped_colors = _dedupe_distinct_colors(extracted_colors, min_dist=38.0, limit=12)
    palettes: list[ColorPalette] = []
    if structured_palettes:
        palettes.extend(structured_palettes)
        total_colors = sum(len(p.colors) for p in palettes)
    elif len(deduped_colors) >= 3:
        palettes.append(ColorPalette(id="pal-extracted", name="Core Brand Palette (Trích xuất)", colors=deduped_colors[:5]))
        if len(deduped_colors) > 5:
            palettes.append(ColorPalette(id="pal-secondary", name="Secondary & Surface", colors=deduped_colors[5:9]))
        else:
            palettes.append(ColorPalette(id="pal-accent", name=arch["palettes"][1][0], colors=list(arch["palettes"][1][1])))
        total_colors = len(deduped_colors)
    else:
        base = list(deduped_colors)
        for fallback_c in arch["palettes"][0][1]:
            if len(base) >= 5:
                break
            if all(_color_distance(fallback_c, x) >= 35 for x in base):
                base.append(fallback_c)
        palettes.append(ColorPalette(id="pal-core", name=arch["palettes"][0][0], colors=base))
        palettes.append(ColorPalette(id="pal-accent", name=arch["palettes"][1][0], colors=list(arch["palettes"][1][1])))
        total_colors = len(deduped_colors)

    # Typography 5-tier scale (honors explicit semantic role mappings when present!)
    headline_font = (
        semantic_role_fonts.get("heading", (None, 0))[0]
        or (extracted_fonts[0] if len(extracted_fonts) >= 1 else arch["headline_font"])
    )
    body_font = (
        semantic_role_fonts.get("body", (None, 0))[0]
        or (extracted_fonts[1] if len(extracted_fonts) >= 2 else (arch["body_font"] if arch["body_font"] != headline_font else "Be Vietnam Pro"))
    )
    title_f, title_w = semantic_role_fonts.get("title", (headline_font, 800))
    head_f, head_w = semantic_role_fonts.get("heading", (headline_font, 700))
    sub_f, sub_w = semantic_role_fonts.get("subheading", (body_font, 600))
    body_f, body_w = semantic_role_fonts.get("body", (body_font, 400))
    cap_f, cap_w = semantic_role_fonts.get("caption", (body_font, 500))
    typography = {
        "title": FontRole(font=title_f, weight=title_w, size=44),
        "heading": FontRole(font=head_f, weight=head_w, size=28),
        "subheading": FontRole(font=sub_f, weight=sub_w, size=20),
        "body": FontRole(font=body_f, weight=body_w, size=15),
        "caption": FontRole(font=cap_f, weight=cap_w, size=12),
    }

    brand_voice = BrandVoice(
        mission=mission,
        tone_tags=list(arch["tone_tags"]),
        dos=extracted_dos or arch["dos"],
        donts=extracted_donts or arch["donts"],
    )

    templates = [
        BrandTemplate(
            id=f"tpl-{uuid.uuid4().hex[:6]}",
            name=t_name,
            category=t_cat,
            style=t_style,
            aspect=t_aspect,
            lighting=t_light,
            prompt_hint=f"{brand_name} — {tagline}. {brand_voice.dos}",
        )
        for (t_name, t_cat, t_style, t_aspect, t_light) in arch["templates"]
    ]

    kit = BrandKit(
        id=str(uuid.uuid4()),
        name=brand_name,
        client=client_label,
        tagline=tagline,
        headline_font=headline_font,
        body_font=body_font,
        tone=mission,
        palettes=palettes,
        typography=typography,
        brand_voice=brand_voice,
        templates=templates,
    )

    return {
        "kit": kit,
        "assets": extracted_assets,
        "summary": {
            "sources": sources_used or ["Phân tích nhanh"],
            "colors_found": total_colors,
            "fonts_found": extracted_fonts,
            "assets_found": len(extracted_assets),
            "warnings": warnings,
        },
    }

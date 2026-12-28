"""Multi-source Brand Kit Auto-Extractor: Website URL, Canva public link, Guideline file (PNG/JPG/SVG/PDF/TXT), and Prompt."""

from __future__ import annotations

import base64
import colorsys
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
    r1, g1, b1 = _hex_to_rgb(h1)
    r2, g2, b2 = _hex_to_rgb(h2)
    return math.sqrt((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2)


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


def _pick_archetype(text: str) -> dict[str, Any]:
    low = text.lower()
    best = _ARCHETYPES[0]
    best_score = -1
    for arch in _ARCHETYPES:
        score = sum(1 for kw in arch["keywords"] if kw in low)
        if score > best_score:
            best_score = score
            best = arch
    # Default to clean Tech/Agency modern if zero keywords matched
    return best if best_score > 0 else _ARCHETYPES[2]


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

    # 1. Process uploaded Brand Guideline file (PNG / JPG / WebP / SVG / PDF / TXT)
    if file_bytes and file_name:
        ext = Path(file_name).suffix.lower()
        stem = Path(file_name).stem or "Brand Asset"
        sources_used.append(f"Tệp {file_name}")
        if ext == ".svg":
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
                parser = _WebsiteMetaParser()
                parser.feed(html)

                sources_used.append(f"Canva ({host})" if is_canva else f"Website ({host})")
                raw_title = (
                    parser.meta.get("og:site_name")
                    or parser.meta.get("og:title")
                    or "".join(parser.title_parts).strip()
                    or "".join(parser.h1_parts).strip()
                )
                raw_title = re.sub(r"\s*[-|–—]\s*Canva\s*$", "", raw_title, flags=re.IGNORECASE).strip()
                if raw_title and not brand_name:
                    brand_name = re.split(r"\s*[|\-–—]\s*", raw_title)[0].strip()[:48] or raw_title[:48]
                desc = parser.meta.get("og:description") or parser.meta.get("description") or ""
                if desc:
                    tagline = desc[:110].strip()
                    mission = desc[:300].strip()
                    corpus_parts.append(desc)
                corpus_parts.append(raw_title)
                if not client_label:
                    client_label = f"Canva Design · {host}" if is_canva else host

                # Theme color + inline CSS + Google Fonts links
                if parser.meta.get("theme-color"):
                    norm = _normalize_hex(parser.meta["theme-color"])
                    if norm:
                        extracted_colors.insert(0, norm)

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
                extracted_fonts.extend(w_fonts)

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

                # Download best logo candidate (skip Canva's own favicon!)
                if not is_canva and parser.logo_candidates:
                    parser.logo_candidates.sort(key=lambda x: x[0], reverse=True)
                    for _, logo_href in parser.logo_candidates[:3]:
                        try:
                            abs_logo = urllib.parse.urljoin(final_url, logo_href)
                            l_bytes, l_ct, _ = _http_fetch(abs_logo, timeout=6, max_bytes=1_500_000)
                            ct_low = l_ct.lower()
                            if "svg" in ct_low or abs_logo.lower().endswith(".svg"):
                                extracted_assets.append(
                                    {
                                        "name": f"{brand_name or host} Logo",
                                        "role": "logo",
                                        "variant": "primary",
                                        "filename": "website-logo.svg",
                                        "bytes": l_bytes,
                                    }
                                )
                                break
                            if any(k in ct_low for k in ("png", "webp", "jpeg", "jpg")):
                                ext = ".png" if "png" in ct_low else (".webp" if "webp" in ct_low else ".jpg")
                                extracted_assets.append(
                                    {
                                        "name": f"{brand_name or host} Logo",
                                        "role": "logo",
                                        "variant": "primary",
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

    # 3. Synthesize cohesive Canva-style Brand Kit combining extracted signals + creative archetype
    full_corpus = " ".join(corpus_parts)
    arch = _pick_archetype(full_corpus)

    if not brand_name:
        brand_name = _infer_brand_name_from_prompt(clean_prompt) if clean_prompt else (Path(file_name).stem if file_name else "Brand Kit mới")
    if not client_label:
        client_label = arch["client"]
    if not mission:
        mission = clean_prompt if clean_prompt else f"Bản sắc thị giác chuẩn {arch['client']} được trích xuất tự động cho {brand_name}."
    if not tagline:
        tagline = (clean_prompt[:90].strip() if clean_prompt else f"Nhận diện thương hiệu {brand_name}")

    deduped_colors = _dedupe_distinct_colors(extracted_colors, min_dist=38.0, limit=9)
    palettes: list[ColorPalette] = []
    if len(deduped_colors) >= 3:
        palettes.append(ColorPalette(id="pal-extracted", name="Core Brand Palette (Trích xuất)", colors=deduped_colors[:5]))
        if len(deduped_colors) > 5:
            palettes.append(ColorPalette(id="pal-secondary", name="Secondary & Surface", colors=deduped_colors[5:9]))
        else:
            palettes.append(ColorPalette(id="pal-accent", name=arch["palettes"][1][0], colors=list(arch["palettes"][1][1])))
    else:
        base = list(deduped_colors)
        for fallback_c in arch["palettes"][0][1]:
            if len(base) >= 5:
                break
            if all(_color_distance(fallback_c, x) >= 35 for x in base):
                base.append(fallback_c)
        palettes.append(ColorPalette(id="pal-core", name=arch["palettes"][0][0], colors=base))
        palettes.append(ColorPalette(id="pal-accent", name=arch["palettes"][1][0], colors=list(arch["palettes"][1][1])))

    # Typography 5-tier scale
    headline_font = extracted_fonts[0] if len(extracted_fonts) >= 1 else arch["headline_font"]
    body_font = extracted_fonts[1] if len(extracted_fonts) >= 2 else (arch["body_font"] if arch["body_font"] != headline_font else "Be Vietnam Pro")
    typography = {
        "title": FontRole(font=headline_font, weight=800, size=44),
        "heading": FontRole(font=headline_font, weight=700, size=28),
        "subheading": FontRole(font=body_font, weight=600, size=20),
        "body": FontRole(font=body_font, weight=400, size=15),
        "caption": FontRole(font=body_font, weight=500, size=12),
    }

    brand_voice = BrandVoice(
        mission=mission,
        tone_tags=list(arch["tone_tags"]),
        dos=arch["dos"],
        donts=arch["donts"],
    )

    templates = [
        BrandTemplate(
            id=f"tpl-{uuid.uuid4().hex[:6]}",
            name=t_name,
            category=t_cat,
            style=t_style,
            aspect=t_aspect,
            lighting=t_light,
            prompt_hint=f"{brand_name} — {tagline}. {arch['dos']}",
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
            "colors_found": len(deduped_colors),
            "fonts_found": extracted_fonts,
            "assets_found": len(extracted_assets),
            "warnings": warnings,
        },
    }

"""Curated Google Fonts catalog with language-script metadata for Flow Studio's Canva-style Brand Kit."""

from __future__ import annotations

from typing import Any

FONT_LANGUAGES: list[dict[str, str]] = [
    {"id": "all", "label": "Tất cả ngôn ngữ", "sample": "Hương vị thủ công chuẩn bản địa 2027"},
    {"id": "vietnamese", "label": "🇻🇳 Tiếng Việt", "sample": "Đánh thức hương vị thủ công bản địa 2027"},
    {"id": "latin", "label": "🌐 Latin (EN/FR/DE)", "sample": "Modern Craft Brand Identity & Typography 2027"},
    {"id": "japanese", "label": "🇯🇵 Tiếng Nhật (JP)", "sample": "洗練されたブランドデザインと表現 2027"},
    {"id": "korean", "label": "🇰🇷 Tiếng Hàn (KR)", "sample": "세련된 브랜드 아이덴티티 디자인 2027"},
    {"id": "chinese", "label": "🇨🇳 Tiếng Trung (CN)", "sample": "现代极简品牌视觉与字体美学 2027"},
    {"id": "thai", "label": "🇹🇭 Tiếng Thái (TH)", "sample": "สร้างสรรค์เอกลักษณ์แบรนด์ร่วมสมัย 2027"},
    {"id": "cyrillic", "label": "🇺🇦 Cyrillic (RU/UK)", "sample": "Современный дизайн бренда и типографика 2027"},
    {"id": "arabic", "label": "🇸🇦 Arabic (AR)", "sample": "هوية بصرية حديثة وتصميم علامة تجارية 2027"},
]

FONT_CATEGORIES: list[dict[str, str]] = [
    {"id": "all", "label": "Tất cả"},
    {"id": "sans-serif", "label": "Sans-serif"},
    {"id": "serif", "label": "Serif"},
    {"id": "display", "label": "Display"},
    {"id": "handwriting", "label": "Viết tay"},
    {"id": "monospace", "label": "Monospace"},
]

GOOGLE_FONTS_CATALOG: list[dict[str, Any]] = [
    # --- Vietnamese + Latin Agency Favorites (Sans-serif) ---
    {"family": "Be Vietnam Pro", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Montserrat", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Inter", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Plus Jakarta Sans", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Space Grotesk", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Lexend", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Manrope", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Nunito", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Quicksand", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Roboto", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 700, 800]},
    {"family": "Open Sans", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Work Sans", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Barlow", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Josefin Sans", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Mulish", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Oswald", "category": "sans-serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700]},
    {"family": "Anton", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400]},
    {"family": "Bricolage Grotesque", "category": "sans-serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "DM Sans", "category": "sans-serif", "languages": ["latin"], "weights": [400, 500, 600, 700]},
    {"family": "Poppins", "category": "sans-serif", "languages": ["latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Syne", "category": "sans-serif", "languages": ["latin"], "weights": [400, 500, 600, 700, 800]},

    # --- Editorial & Luxury Serif (Vietnamese + Latin) ---
    {"family": "Playfair Display", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Merriweather", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 700]},
    {"family": "Lora", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700]},
    {"family": "Cormorant Garamond", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700]},
    {"family": "EB Garamond", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Prata", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400]},
    {"family": "Newsreader", "category": "serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Fraunces", "category": "serif", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Bitter", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Spectral", "category": "serif", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Cinzel", "category": "serif", "languages": ["latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Bodoni Moda", "category": "serif", "languages": ["latin"], "weights": [400, 500, 600, 700, 800]},

    # --- Display & Poster ---
    {"family": "Big Shoulders Display", "category": "display", "languages": ["vietnamese", "latin"], "weights": [400, 600, 700, 800]},
    {"family": "Archivo Black", "category": "display", "languages": ["latin"], "weights": [400]},
    {"family": "Bebas Neue", "category": "display", "languages": ["latin"], "weights": [400]},
    {"family": "Comfortaa", "category": "display", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700]},
    {"family": "Yeseva One", "category": "display", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400]},
    {"family": "Phudu", "category": "display", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700, 800]},
    {"family": "Abril Fatface", "category": "display", "languages": ["latin"], "weights": [400]},

    # --- Handwriting / Signature ---
    {"family": "Dancing Script", "category": "handwriting", "languages": ["vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Pacifico", "category": "handwriting", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400]},
    {"family": "Patrick Hand", "category": "handwriting", "languages": ["vietnamese", "latin"], "weights": [400]},
    {"family": "Great Vibes", "category": "handwriting", "languages": ["vietnamese", "latin"], "weights": [400]},
    {"family": "Caveat", "category": "handwriting", "languages": ["latin", "cyrillic"], "weights": [400, 500, 600, 700]},

    # --- Monospace ---
    {"family": "JetBrains Mono", "category": "monospace", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700, 800]},
    {"family": "IBM Plex Mono", "category": "monospace", "languages": ["vietnamese", "latin", "cyrillic"], "weights": [400, 500, 600, 700]},
    {"family": "Space Mono", "category": "monospace", "languages": ["vietnamese", "latin"], "weights": [400, 700]},

    # --- Multilingual APAC & Global (JP / KR / CN / TH / AR) ---
    {"family": "Noto Sans JP", "category": "sans-serif", "languages": ["japanese", "latin"], "weights": [400, 500, 700]},
    {"family": "Noto Serif JP", "category": "serif", "languages": ["japanese", "latin"], "weights": [400, 600, 700]},
    {"family": "M PLUS Rounded 1c", "category": "sans-serif", "languages": ["japanese", "latin"], "weights": [400, 500, 700, 800]},
    {"family": "Noto Sans KR", "category": "sans-serif", "languages": ["korean", "latin"], "weights": [400, 500, 700]},
    {"family": "Noto Serif KR", "category": "serif", "languages": ["korean", "latin"], "weights": [400, 600, 700]},
    {"family": "Gowun Batang", "category": "serif", "languages": ["korean", "latin"], "weights": [400, 700]},
    {"family": "Noto Sans SC", "category": "sans-serif", "languages": ["chinese", "latin"], "weights": [400, 500, 700]},
    {"family": "Noto Serif SC", "category": "serif", "languages": ["chinese", "latin"], "weights": [400, 600, 700]},
    {"family": "Noto Sans TC", "category": "sans-serif", "languages": ["chinese", "latin"], "weights": [400, 500, 700]},
    {"family": "Noto Sans Thai", "category": "sans-serif", "languages": ["thai", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Prompt", "category": "sans-serif", "languages": ["thai", "vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Kanit", "category": "sans-serif", "languages": ["thai", "vietnamese", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "IBM Plex Sans Arabic", "category": "sans-serif", "languages": ["arabic", "latin"], "weights": [400, 500, 600, 700]},
    {"family": "Cairo", "category": "sans-serif", "languages": ["arabic", "latin"], "weights": [400, 500, 600, 700, 800]},
]


def get_google_fonts_catalog(
    *,
    language: str | None = None,
    category: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    """Return filtered Google Fonts catalog plus supported language and category metadata."""
    lang = (language or "all").strip().lower()
    cat = (category or "all").strip().lower()
    q = (query or "").strip().lower()

    filtered = []
    for item in GOOGLE_FONTS_CATALOG:
        if lang != "all" and lang not in item["languages"]:
            continue
        if cat != "all" and item["category"] != cat:
            continue
        if q and q not in item["family"].lower():
            continue
        filtered.append(item)

    return {
        "count": len(filtered),
        "languages": FONT_LANGUAGES,
        "categories": FONT_CATEGORIES,
        "fonts": filtered,
    }

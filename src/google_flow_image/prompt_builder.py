"""Guided Prompt Builder catalog (Categories, Art Styles, Lighting, Camera, Mood, Presets)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class CategorySpec:
    id: str
    label: str
    icon: str
    description: str
    suggested_aspect: str
    placeholder: str
    prompt_prefix: str
    composition_cue: str


@dataclass(frozen=True)
class StyleSpec:
    id: str
    label: str
    icon: str
    tagline: str
    accent: str
    prompt_clause: str


@dataclass(frozen=True)
class ModifierSpec:
    id: str
    label: str
    prompt_clause: str


@dataclass(frozen=True)
class PresetSpec:
    id: str
    title: str
    icon: str
    subtitle: str
    category: str
    style: str
    lighting: str
    camera: str
    mood: str
    aspect: str
    subject: str


CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec(
        id="product",
        label="Sản phẩm",
        icon="📸",
        description="Mỹ phẩm, đồ ăn, công nghệ, quảng cáo bán hàng",
        suggested_aspect="3:4",
        placeholder="VD: Ly cà phê sữa đá đặt trên bàn đá cẩm thạch trắng...",
        prompt_prefix="Commercial product photography of",
        composition_cue="clean uncluttered surface, hero product centered with crisp commercial framing",
    ),
    CategorySpec(
        id="portrait",
        label="Chân dung",
        icon="👤",
        description="Người mẫu, thời trang, nhân vật, avatar chuyên nghiệp",
        suggested_aspect="3:4",
        placeholder="VD: Cô gái mặc áo dài trắng đi dưới nắng sớm Hà Nội...",
        prompt_prefix="Expressive portrait of",
        composition_cue="natural facial detail, balanced portrait framing with soft background separation",
    ),
    CategorySpec(
        id="architecture",
        label="Nội thất & Kiến trúc",
        icon="🏠",
        description="Phòng khách, quán cafe, nhà ở, thiết kế không gian",
        suggested_aspect="16:9",
        placeholder="VD: Phòng khách tối giản phong cách Nhật Bản nhiều ánh sáng tự nhiên...",
        prompt_prefix="Architectural interior design photograph of",
        composition_cue="balanced vertical lines, harmonious materials, inviting spatial depth",
    ),
    CategorySpec(
        id="landscape",
        label="Phong cảnh",
        icon="🏞️",
        description="Thiên nhiên, du lịch, thành phố, hình nền 2K",
        suggested_aspect="16:9",
        placeholder="VD: Ruộng bậc thang Mù Cang Chải mùa lúa chín trong sương sớm...",
        prompt_prefix="Breathtaking scenic view of",
        composition_cue="expansive depth, rich atmospheric perspective, layered foreground and horizon",
    ),
    CategorySpec(
        id="poster",
        label="Poster & Social",
        icon="📱",
        description="Banner, ảnh bìa, TikTok, Instagram, ấn phẩm truyền thông",
        suggested_aspect="9:16",
        placeholder="VD: Không gian lễ hội âm nhạc mùa hè rực rỡ với sân khấu ánh sáng...",
        prompt_prefix="Eye-catching editorial visual poster featuring",
        composition_cue="bold focal point, clean negative space for typography, high visual impact",
    ),
    CategorySpec(
        id="logo",
        label="Logo & Icon",
        icon="✨",
        description="Biểu tượng app, sticker, mascot, nhận diện thương hiệu",
        suggested_aspect="1:1",
        placeholder="VD: Chú mèo phi hành gia dễ thương làm biểu tượng thương hiệu...",
        prompt_prefix="Clean standalone emblem icon design of",
        composition_cue="centered silhouette, crisp edges, isolated on a clean neutral backdrop",
    ),
)

STYLES: tuple[StyleSpec, ...] = (
    StyleSpec(
        id="realistic",
        label="Ảnh chụp thật",
        icon="📷",
        tagline="Realistic · Máy ảnh 35mm",
        accent="#10b981",
        prompt_clause="photorealistic, shot on full-frame 35mm camera, authentic textures, natural optics, tack sharp focus",
    ),
    StyleSpec(
        id="3d",
        label="3D Render",
        icon="🧊",
        tagline="Blender · Pixar · Mịn đẹp",
        accent="#6366f1",
        prompt_clause="stylized 3D render, Octane and Blender Cycles quality, smooth subsurface scattering, tactile matte and glossy materials, studio global illumination",
    ),
    StyleSpec(
        id="sketch",
        label="Phác thảo",
        icon="✏️",
        tagline="Sketch · Chì & Mực tay",
        accent="#f59e0b",
        prompt_clause="hand-drawn architectural pencil and ink sketch on textured cotton paper, expressive linework, delicate cross-hatching, subtle watercolor wash accents",
    ),
    StyleSpec(
        id="anime",
        label="Anime",
        icon="🌸",
        tagline="Ghibli · Hoạt hình Nhật",
        accent="#ec4899",
        prompt_clause="high-craft Japanese anime illustration, luminous hand-painted backgrounds, expressive cel shading, Makoto Shinkai and Studio Ghibli inspired atmosphere",
    ),
    StyleSpec(
        id="painting",
        label="Tranh nghệ thuật",
        icon="🎨",
        tagline="Màu nước · Sơn dầu",
        accent="#8b5cf6",
        prompt_clause="fine art painterly illustration, rich visible brushstrokes, delicate watercolor and oil pigment transitions, gallery-grade artistry",
    ),
    StyleSpec(
        id="vector",
        label="Vector tối giản",
        icon="📐",
        tagline="Flat · Hiện đại sạch sẽ",
        accent="#06b6d4",
        prompt_clause="modern minimalist flat vector illustration, clean geometric shapes, refined color harmony, crisp editorial graphic design",
    ),
    StyleSpec(
        id="cinematic",
        label="Điện ảnh",
        icon="🎬",
        tagline="Cinematic · Như cảnh phim",
        accent="#ef4444",
        prompt_clause="cinematic movie still, anamorphic lens, atmospheric depth, dramatic color grading, rich filmic contrast",
    ),
    StyleSpec(
        id="vintage",
        label="Màu phim cổ điển",
        icon="🎞️",
        tagline="Kodak · Hoài cổ",
        accent="#d97706",
        prompt_clause="authentic analog 35mm film photography on Kodak Portra 400, warm nostalgic tones, subtle organic film grain, gentle highlight roll-off",
    ),
)

LIGHTING_OPTIONS: tuple[ModifierSpec, ...] = (
    ModifierSpec("auto", "Tự động", ""),
    ModifierSpec("morning", "Nắng sớm", "soft natural morning sunlight streaming from the side, gentle shadows"),
    ModifierSpec("studio", "Studio sạch", "softbox studio lighting, crisp specular highlights, clean soft shadows"),
    ModifierSpec("golden", "Hoàng hôn", "warm golden hour rim lighting, glowing amber atmosphere"),
    ModifierSpec("neon", "Neon đêm", "vibrant nighttime neon glow, luminous reflections on dark surfaces"),
    ModifierSpec("dramatic", "Kịch tính", "dramatic chiaroscuro lighting, sculpted highlights and deep shadows"),
)

CAMERA_OPTIONS: tuple[ModifierSpec, ...] = (
    ModifierSpec("auto", "Tự động", ""),
    ModifierSpec("macro", "Cận cảnh", "close-up macro shot, shallow depth of field, exquisite surface detail"),
    ModifierSpec("wide", "Góc rộng", "wide-angle perspective, expansive scene composition"),
    ModifierSpec("flatlay", "Từ trên xuống", "overhead top-down flat-lay composition, neatly arranged layout"),
    ModifierSpec("lowangle", "Góc thấp", "low-angle hero perspective looking slightly upward, commanding presence"),
)

MOOD_OPTIONS: tuple[ModifierSpec, ...] = (
    ModifierSpec("auto", "Tự động", ""),
    ModifierSpec("minimal", "Tối giản", "refined luxury minimalist aesthetic, calm neutral palette"),
    ModifierSpec("warm", "Ấm áp", "cozy inviting warm color palette, comforting atmosphere"),
    ModifierSpec("vibrant", "Tươi sáng", "fresh vibrant harmonious colors, energetic upbeat mood"),
    ModifierSpec("moody", "Trầm sâu", "moody atmospheric color grading, deep rich shadows"),
)

PRESETS: tuple[PresetSpec, ...] = (
    PresetSpec(
        id="luxury-product",
        title="Sản phẩm nền đá sang trọng",
        icon="☕",
        subtitle="Realistic · 3:4 · Studio",
        category="product",
        style="realistic",
        lighting="morning",
        camera="macro",
        mood="minimal",
        aspect="3:4",
        subject="Ly cà phê sữa đá thủy tinh cao đặt trên khối đá travertine tự nhiên cùng vài hạt cà phê rang",
    ),
    PresetSpec(
        id="cute-3d-mascot",
        title="Nhân vật 3D dễ thương",
        icon="🧸",
        subtitle="3D Render · 1:1 · Studio",
        category="logo",
        style="3d",
        lighting="studio",
        camera="auto",
        mood="vibrant",
        aspect="1:1",
        subject="Chú mèo mập dễ thương mặc áo phi hành gia cầm ly trà sữa, phong cách đồ chơi 3D mịn màng",
    ),
    PresetSpec(
        id="japandi-interior",
        title="Nội thất tối giản Nhật Bản",
        icon="🪴",
        subtitle="Realistic · 16:9 · Nắng sớm",
        category="architecture",
        style="realistic",
        lighting="morning",
        camera="wide",
        mood="warm",
        aspect="16:9",
        subject="Phòng khách phong cách Japandi với gỗ sồi ấm, ghế sofa vải linen kem và cửa kính nhìn ra vườn cây xanh",
    ),
    PresetSpec(
        id="arch-sketch",
        title="Phác thảo kiến trúc chì & mực",
        icon="🏛️",
        subtitle="Sketch · 16:9 · Nét tay",
        category="architecture",
        style="sketch",
        lighting="auto",
        camera="wide",
        mood="warm",
        aspect="16:9",
        subject="Quán cà phê góc phố cổ Hội An với mái ngói rêu phong, giàn hoa giấy và bàn gỗ ngoài trời",
    ),
    PresetSpec(
        id="food-flatlay",
        title="Đồ ăn chụp từ trên xuống",
        icon="🥐",
        subtitle="Realistic · 1:1 · Flat-lay",
        category="product",
        style="realistic",
        lighting="morning",
        camera="flatlay",
        mood="warm",
        aspect="1:1",
        subject="Bàn ăn sáng kiểu Pháp gồm bánh croissant giòn rụm, tách cappuccino bọt mịn và dâu tây tươi trên khăn linen",
    ),
    PresetSpec(
        id="anime-sunset",
        title="Phong cảnh Anime hoàng hôn",
        icon="🌅",
        subtitle="Anime · 16:9 · Giờ vàng",
        category="landscape",
        style="anime",
        lighting="golden",
        camera="wide",
        mood="warm",
        aspect="16:9",
        subject="Con đường ven biển Đà Lạt lúc hoàng hôn với mây hồng rực rỡ, hàng thông cao và ánh đèn vàng ấm",
    ),
)

_CATEGORIES_BY_ID = {c.id: c for c in CATEGORIES}
_STYLES_BY_ID = {s.id: s for s in STYLES}
_LIGHTING_BY_ID = {m.id: m for m in LIGHTING_OPTIONS}
_CAMERA_BY_ID = {m.id: m for m in CAMERA_OPTIONS}
_MOOD_BY_ID = {m.id: m for m in MOOD_OPTIONS}


def compose_prompt(
    subject: str,
    *,
    category: str | None = None,
    style: str | None = None,
    lighting: str | None = None,
    camera: str | None = None,
    mood: str | None = None,
) -> str:
    """Assemble a studio-grade prompt from a short user idea + visual builder selections."""
    cleaned_subject = subject.strip()
    if not cleaned_subject:
        return ""

    cat = _CATEGORIES_BY_ID.get(category or "")
    sty = _STYLES_BY_ID.get(style or "")
    lit = _LIGHTING_BY_ID.get(lighting or "")
    cam = _CAMERA_BY_ID.get(camera or "")
    md = _MOOD_BY_ID.get(mood or "")

    parts: list[str] = []
    if cat:
        parts.append(f"{cat.prompt_prefix} {cleaned_subject}")
    else:
        parts.append(cleaned_subject)

    if sty and sty.prompt_clause:
        parts.append(sty.prompt_clause)
    if cat and cat.composition_cue:
        parts.append(cat.composition_cue)
    if lit and lit.prompt_clause:
        parts.append(lit.prompt_clause)
    if cam and cam.prompt_clause:
        parts.append(cam.prompt_clause)
    if md and md.prompt_clause:
        parts.append(md.prompt_clause)

    if any((cat, sty, lit and lit.id != "auto", cam and cam.id != "auto", md and md.id != "auto")):
        parts.append("ultra high detail, clean composition, no watermarks")

    return ", ".join(p for p in parts if p)


def get_builder_catalog() -> dict[str, Any]:
    """Return serializable catalog metadata for /api/meta."""
    return {
        "categories": [asdict(c) for c in CATEGORIES],
        "styles": [asdict(s) for s in STYLES],
        "lighting": [asdict(m) for m in LIGHTING_OPTIONS],
        "camera": [asdict(m) for m in CAMERA_OPTIONS],
        "mood": [asdict(m) for m in MOOD_OPTIONS],
        "presets": [asdict(p) for p in PRESETS],
    }


def get_style_label(style_id: str | None) -> str | None:
    sty = _STYLES_BY_ID.get(style_id or "")
    return sty.label if sty else None


def get_category_label(category_id: str | None) -> str | None:
    cat = _CATEGORIES_BY_ID.get(category_id or "")
    return cat.label if cat else None

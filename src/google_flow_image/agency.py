"""Agency Edition data models & engines: Brand Kits, Creative Boards (Moodboard/KV/Treatment), and Layered SVG/Layers stores."""

from __future__ import annotations

import json
import math
import threading
import uuid
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from google_flow_image.prompt_builder import compose_prompt


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Brand Kit Store (Canva-style: Voice, Logos, Palettes, 5-Tier Type, Assets, Templates)
# ---------------------------------------------------------------------------

DEFAULT_TYPOGRAPHY_TIERS: dict[str, dict[str, Any]] = {
    "title": {"font": "Montserrat", "weight": 800, "size": 42},
    "heading": {"font": "Montserrat", "weight": 700, "size": 28},
    "subheading": {"font": "Be Vietnam Pro", "weight": 600, "size": 20},
    "body": {"font": "Be Vietnam Pro", "weight": 400, "size": 15},
    "caption": {"font": "Be Vietnam Pro", "weight": 500, "size": 12},
}


@dataclass
class ColorPalette:
    id: str
    name: str
    colors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "colors": list(self.colors)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ColorPalette":
        colors = [str(c).strip() for c in (data.get("colors") or []) if str(c).strip()]
        return cls(
            id=str(data.get("id") or f"pal-{uuid.uuid4().hex[:6]}"),
            name=str(data.get("name") or "Bảng màu"),
            colors=colors,
        )


@dataclass
class FontRole:
    font: str
    weight: int = 700
    size: int = 24

    def to_dict(self) -> dict[str, Any]:
        return {"font": self.font, "weight": int(self.weight), "size": int(self.size)}

    @classmethod
    def from_dict(cls, data: dict[str, Any], default_font: str = "Be Vietnam Pro") -> "FontRole":
        return cls(
            font=str(data.get("font") or default_font),
            weight=int(data.get("weight") or 500),
            size=int(data.get("size") or 16),
        )


@dataclass
class BrandVoice:
    mission: str = ""
    tone_tags: list[str] = field(default_factory=list)
    dos: str = ""
    donts: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "mission": self.mission,
            "tone_tags": list(self.tone_tags),
            "dos": self.dos,
            "donts": self.donts,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandVoice":
        tags = [str(t).strip() for t in (data.get("tone_tags") or []) if str(t).strip()]
        return cls(
            mission=str(data.get("mission") or ""),
            tone_tags=tags,
            dos=str(data.get("dos") or ""),
            donts=str(data.get("donts") or ""),
        )


@dataclass
class BrandTemplate:
    id: str
    name: str
    category: str = "product"
    style: str = "realistic"
    aspect: str = "4:3"
    lighting: str = "morning"
    prompt_hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandTemplate":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        if not filtered.get("id"):
            filtered["id"] = f"tpl-{uuid.uuid4().hex[:6]}"
        if not filtered.get("name"):
            filtered["name"] = "Mẫu chiến dịch"
        return cls(**filtered)


@dataclass
class BrandAsset:
    id: str
    name: str
    role: str  # "logo" | "product" | "character" | "photo" | "graphic" | "icon" | "texture"
    file_path: str  # relative to output_dir
    variant: str = ""  # for logos: "primary" | "light" | "dark" | "mark"
    created_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandAsset":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class BrandKit:
    id: str
    name: str
    client: str = ""
    tagline: str = ""
    primary_hex: str = "#6366F1"
    secondary_hex: str = "#10B981"
    accent_hex: str = "#F59E0B"
    headline_font: str = "Montserrat"
    body_font: str = "Be Vietnam Pro"
    tone: str = "Modern luxury, clean editorial craft"
    palettes: list[ColorPalette] = field(default_factory=list)
    typography: dict[str, FontRole] = field(default_factory=dict)
    brand_voice: BrandVoice = field(default_factory=BrandVoice)
    templates: list[BrandTemplate] = field(default_factory=list)
    assets: list[BrandAsset] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)

    def __post_init__(self) -> None:
        # Sync palettes <-> legacy primary/secondary/accent hex fields
        if not self.palettes:
            base_colors = [c for c in (self.primary_hex, self.secondary_hex, self.accent_hex) if c]
            self.palettes = [ColorPalette(id="primary-palette", name="Bảng màu chính", colors=base_colors or ["#6366F1", "#10B981", "#F59E0B"])]
        else:
            first_colors = self.palettes[0].colors
            if len(first_colors) >= 1:
                self.primary_hex = first_colors[0]
            if len(first_colors) >= 2:
                self.secondary_hex = first_colors[1]
            if len(first_colors) >= 3:
                self.accent_hex = first_colors[2]

        # Ensure all 5 Canva typography tiers exist and stay synced with headline_font / body_font
        if not self.typography:
            self.typography = {
                "title": FontRole(font=self.headline_font, weight=800, size=42),
                "heading": FontRole(font=self.headline_font, weight=700, size=28),
                "subheading": FontRole(font=self.body_font, weight=600, size=20),
                "body": FontRole(font=self.body_font, weight=400, size=15),
                "caption": FontRole(font=self.body_font, weight=500, size=12),
            }
        else:
            for tier, defaults in DEFAULT_TYPOGRAPHY_TIERS.items():
                if tier not in self.typography:
                    fallback_font = self.headline_font if tier in ("title", "heading") else self.body_font
                    self.typography[tier] = FontRole(
                        font=fallback_font, weight=defaults["weight"], size=defaults["size"]
                    )
            self.headline_font = self.typography["title"].font or self.headline_font
            self.body_font = self.typography["body"].font or self.body_font

        # Sync brand_voice <-> legacy tone string
        if not self.brand_voice.mission and self.tone:
            self.brand_voice.mission = self.tone
        elif self.brand_voice.mission and not self.tone:
            self.tone = self.brand_voice.mission

    def all_palette_colors(self, limit: int = 6) -> list[str]:
        seen: list[str] = []
        for pal in self.palettes:
            for c in pal.colors:
                cu = c.upper()
                if cu not in seen:
                    seen.append(cu)
                if len(seen) >= limit:
                    return seen
        return seen or [self.primary_hex, self.secondary_hex, self.accent_hex]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "client": self.client,
            "tagline": self.tagline,
            "primary_hex": self.primary_hex,
            "secondary_hex": self.secondary_hex,
            "accent_hex": self.accent_hex,
            "headline_font": self.headline_font,
            "body_font": self.body_font,
            "tone": self.tone,
            "palettes": [p.to_dict() if isinstance(p, ColorPalette) else p for p in self.palettes],
            "typography": {
                k: (v.to_dict() if isinstance(v, FontRole) else v) for k, v in self.typography.items()
            },
            "brand_voice": self.brand_voice.to_dict() if isinstance(self.brand_voice, BrandVoice) else self.brand_voice,
            "templates": [t.to_dict() if isinstance(t, BrandTemplate) else t for t in self.templates],
            "assets": [a.to_dict() if isinstance(a, BrandAsset) else a for a in self.assets],
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandKit":
        assets = [BrandAsset.from_dict(a) if isinstance(a, dict) else a for a in (data.get("assets") or [])]
        palettes = [ColorPalette.from_dict(p) if isinstance(p, dict) else p for p in (data.get("palettes") or [])]
        templates = [BrandTemplate.from_dict(t) if isinstance(t, dict) else t for t in (data.get("templates") or [])]

        typo_raw = data.get("typography") or {}
        typography: dict[str, FontRole] = {}
        if isinstance(typo_raw, dict):
            for k, v in typo_raw.items():
                if isinstance(v, FontRole):
                    typography[k] = v
                elif isinstance(v, dict):
                    typography[k] = FontRole.from_dict(v)

        voice_raw = data.get("brand_voice")
        if isinstance(voice_raw, BrandVoice):
            brand_voice = voice_raw
        elif isinstance(voice_raw, dict):
            brand_voice = BrandVoice.from_dict(voice_raw)
        else:
            brand_voice = BrandVoice(mission=str(data.get("tone") or ""))

        known = {f.name for f in cls.__dataclass_fields__.values()} - {
            "assets",
            "palettes",
            "typography",
            "brand_voice",
            "templates",
        }
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(
            **filtered,
            palettes=palettes,
            typography=typography,
            brand_voice=brand_voice,
            templates=templates,
            assets=assets,
        )

    def prompt_brand_clause(self) -> str:
        colors = self.all_palette_colors(limit=4)
        parts = [f"brand color palette strictly harmonizing {', '.join(colors)}"]
        if self.brand_voice.tone_tags:
            parts.append(f"brand personality: {', '.join(self.brand_voice.tone_tags)}")
        aesthetic = self.brand_voice.mission or self.tone
        if aesthetic:
            parts.append(f"brand aesthetic: {aesthetic}")
        if self.brand_voice.dos:
            parts.append(f"visual guidelines: {self.brand_voice.dos}")
        if self.brand_voice.donts:
            parts.append(f"avoid: {self.brand_voice.donts}")
        return ", ".join(parts)


class BrandKitStore:
    """Thread-safe JSON persistence for Canva-style client Brand Kits and reference assets."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir = self.output_dir / "brand_assets"
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = self.output_dir / "brand_kits.json"
        self._lock = threading.Lock()

    def _load_locked(self) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            # Seed 1 rich Canva-style example Brand Kit on first launch
            starter = BrandKit(
                id="starter-brand-kit",
                name="Saigon Craft Coffee",
                client="F&B Sample Brand",
                tagline="Hương cà phê thủ công giữa lòng Sài Gòn",
                primary_hex="#1B4332",
                secondary_hex="#D4A373",
                accent_hex="#FAEDCD",
                headline_font="Playfair Display",
                body_font="Be Vietnam Pro",
                tone="Warm artisanal Vietnamese coffee house, natural stone and warm sunlight",
                palettes=[
                    ColorPalette(
                        id="pal-core",
                        name="Core Brand Palette",
                        colors=["#1B4332", "#2D6A4F", "#D4A373", "#FAEDCD", "#261C15"],
                    ),
                    ColorPalette(
                        id="pal-campaign",
                        name="Summer Cold Brew Accent",
                        colors=["#E76F51", "#F4A261", "#E9C46A", "#264653"],
                    ),
                ],
                typography={
                    "title": FontRole(font="Playfair Display", weight=700, size=44),
                    "heading": FontRole(font="Playfair Display", weight=600, size=28),
                    "subheading": FontRole(font="Be Vietnam Pro", weight=600, size=19),
                    "body": FontRole(font="Be Vietnam Pro", weight=400, size=15),
                    "caption": FontRole(font="Be Vietnam Pro", weight=500, size=12),
                },
                brand_voice=BrandVoice(
                    mission="Warm artisanal Vietnamese coffee house, natural stone, hand-crafted ceramics and warm morning sunlight.",
                    tone_tags=["Thủ công", "Ấm áp", "Editorial", "Bản địa"],
                    dos="Ánh sáng tự nhiên ấm, bề mặt gốm thô & gỗ trầm, giọt sương lạnh chân thực.",
                    donts="Tránh màu neon gắt, nền nhựa bóng rẻ tiền hoặc bố cục rối mắt.",
                ),
                templates=[
                    BrandTemplate(
                        id="tpl-packshot",
                        name="Hero Packshot Cold Brew 2K",
                        category="product",
                        style="realistic",
                        aspect="3:4",
                        lighting="morning",
                        prompt_hint="Chai cold brew thủy tinh hổ phách đọng sương trên phiến đá tự nhiên, nắng sớm Sài Gòn xuyên qua lá",
                    ),
                    BrandTemplate(
                        id="tpl-social-kv",
                        name="Social Campaign KV 16:9",
                        category="poster",
                        style="editorial",
                        aspect="16:9",
                        lighting="golden",
                        prompt_hint="Ly cà phê sữa đá thủ công đặt trên bàn gỗ sồi tối, chừa không gian thoáng bên trái cho tiêu đề chiến dịch",
                    ),
                ],
            )
            self._save_locked([starter.to_dict()])
            return [starter.to_dict()]
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
        return []

    def _save_locked(self, items: list[dict[str, Any]]) -> None:
        tmp = self.file_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.file_path)

    def list_kits(self) -> list[BrandKit]:
        with self._lock:
            items = self._load_locked()
        return [BrandKit.from_dict(i) for i in items if isinstance(i, dict)]

    def get_kit(self, kit_id: str) -> BrandKit | None:
        for k in self.list_kits():
            if k.id == kit_id:
                return k
        return None

    def save_kit(self, kit: BrandKit) -> BrandKit:
        with self._lock:
            items = self._load_locked()
            replaced = False
            for idx, item in enumerate(items):
                if item.get("id") == kit.id:
                    items[idx] = kit.to_dict()
                    replaced = True
                    break
            if not replaced:
                items.insert(0, kit.to_dict())
            self._save_locked(items)
        return kit

    def delete_kit(self, kit_id: str) -> bool:
        with self._lock:
            items = self._load_locked()
            kept = [i for i in items if i.get("id") != kit_id]
            if len(kept) == len(items):
                return False
            self._save_locked(kept)
        return True

    def add_asset(
        self,
        kit_id: str,
        *,
        name: str,
        role: str,
        file_bytes: bytes,
        suffix: str,
        variant: str = "",
    ) -> BrandAsset | None:
        safe_ext = suffix.lower() if suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg") else ".png"
        asset_id = str(uuid.uuid4())
        rel_path = f"brand_assets/{kit_id}_{asset_id[:8]}{safe_ext}"
        dest = (self.output_dir / rel_path).resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(file_bytes)

        asset = BrandAsset(id=asset_id, name=name, role=role, file_path=rel_path, variant=variant)
        with self._lock:
            items = self._load_locked()
            for idx, item in enumerate(items):
                if item.get("id") == kit_id:
                    kit = BrandKit.from_dict(item)
                    kit.assets.append(asset)
                    items[idx] = kit.to_dict()
                    self._save_locked(items)
                    return asset
        return None

    def remove_asset(self, kit_id: str, asset_id: str) -> bool:
        rel_to_delete: str | None = None
        with self._lock:
            items = self._load_locked()
            for idx, item in enumerate(items):
                if item.get("id") == kit_id:
                    kit = BrandKit.from_dict(item)
                    new_assets: list[BrandAsset] = []
                    for a in kit.assets:
                        if a.id == asset_id:
                            rel_to_delete = a.file_path
                        else:
                            new_assets.append(a)
                    if rel_to_delete is None:
                        return False
                    kit.assets = new_assets
                    items[idx] = kit.to_dict()
                    self._save_locked(items)
                    break
        if rel_to_delete:
            p = (self.output_dir / rel_to_delete).resolve()
            if p.exists() and p.is_file():
                p.unlink(missing_ok=True)
            return True
        return False


# ---------------------------------------------------------------------------
# Agency Boards (Moodboard · Creative Board / KV · Director's Treatment)
# ---------------------------------------------------------------------------

BOARD_TEMPLATES: dict[str, dict[str, Any]] = {
    "moodboard": {
        "id": "moodboard",
        "label": "Moodboard",
        "icon": "🎨",
        "subtitle": "4 khung đồng bộ Visual DNA, bảng màu HEX, ánh sáng & chất liệu",
        "default_aspect": "4:3",
        "slots": [
            {
                "slot_id": "atmosphere",
                "title": "01 · Không gian & Bối cảnh",
                "role_cue": "wide atmospheric establishing mood photograph setting the emotional world and light direction",
                "camera_note": "Wide Atmosphere",
            },
            {
                "slot_id": "texture",
                "title": "02 · Chất liệu & Chi tiết (Macro)",
                "role_cue": "tactile macro close-up of signature materials, surface textures, droplets, and craftsmanship",
                "camera_note": "Macro Texture",
            },
            {
                "slot_id": "human",
                "title": "03 · Cảm xúc & Con người",
                "role_cue": "candid editorial human interaction capturing authentic emotion and lifestyle energy",
                "camera_note": "Editorial Lifestyle",
            },
            {
                "slot_id": "color_study",
                "title": "04 · Sắc thái & Ánh sáng thương hiệu",
                "role_cue": "artistic still-life light and shadow study highlighting the signature brand color harmony",
                "camera_note": "Color & Light Study",
            },
        ],
    },
    "creative_board": {
        "id": "creative_board",
        "label": "Creative Board (KV)",
        "icon": "🧩",
        "subtitle": "Khám phá Key Visual chiến dịch với vùng đặt chữ (Copy Safe-Zone)",
        "default_aspect": "3:4",
        "slots": [
            {
                "slot_id": "hero_kv",
                "title": "KV 01 · Hero Product Centerpiece",
                "role_cue": "iconic flagship campaign key visual, bold hero focal point, clean negative copy space in the upper third for headline typography",
                "camera_note": "Hero Studio KV",
            },
            {
                "slot_id": "lifestyle_kv",
                "title": "KV 02 · Lifestyle Campaign Visual",
                "role_cue": "aspirational campaign lifestyle key visual integrating product naturally in scene, generous clean margin on the left for ad copy and logo",
                "camera_note": "Editorial Campaign",
            },
            {
                "slot_id": "graphic_kv",
                "title": "KV 03 · Bold Art-Directed Concept",
                "role_cue": "high-impact conceptual advertising visual with sculptural props and geometric shadows, unobstructed space for campaign slogan",
                "camera_note": "Conceptual KV",
            },
            {
                "slot_id": "ooh_banner",
                "title": "KV 04 · Billboard / Social Hero",
                "role_cue": "dramatic high-contrast billboard-ready composition with immediate 2-second visual clarity and clean typography safe zone",
                "camera_note": "OOH / High Impact",
            },
        ],
    },
    "treatment": {
        "id": "treatment",
        "label": "Director's Treatment",
        "icon": "🎬",
        "subtitle": "Chuỗi 4–5 shot kể chuyện đồng bộ nhân vật, ánh sáng & màu phim",
        "default_aspect": "16:9",
        "slots": [
            {
                "slot_id": "shot_01",
                "title": "Shot 01 · Establishing Wide",
                "role_cue": "opening cinematic establishing wide shot introducing the location, atmosphere, and time of day",
                "camera_note": "Slow Drone / Crane In",
            },
            {
                "slot_id": "shot_02",
                "title": "Shot 02 · Talent / Character Intro",
                "role_cue": "cinematic medium shot introducing the main protagonist with consistent wardrobe, lighting, and natural expression",
                "camera_note": "35mm Handheld Track",
            },
            {
                "slot_id": "shot_03",
                "title": "Shot 03 · Emotional Peak / Action",
                "role_cue": "dynamic close-medium cinematic frame capturing the peak sensory moment and kinetic energy",
                "camera_note": "50mm Shallow DOF",
            },
            {
                "slot_id": "shot_04",
                "title": "Shot 04 · Product Hero & End-Frame",
                "role_cue": "signature commercial hero packshot end-frame bathed in matching cinematic grade with clean space for brand lockup",
                "camera_note": "Macro Slider Push-In",
            },
        ],
    },
}

SAFE_ZONE_CUES: dict[str, str] = {
    "auto": "",
    "top": "keep upper 30% clean negative space for headline typography",
    "left": "compose subject on right third, keep left 35% uncluttered negative space for copy and logo",
    "bottom": "keep lower 25% clean darker backdrop for tagline and CTA lockup",
    "center": "frame subtle breathing room around central focal area for overlaid display typography",
}


@dataclass
class BoardFrame:
    slot_id: str
    title: str
    camera_note: str
    prompt: str
    director_note: str = ""
    record_id: str | None = None
    image_url: str | None = None
    file_path: str | None = None
    status: str = "pending"  # pending | running | done | error


@dataclass
class CreativeBoard:
    id: str
    board_type: str  # moodboard | creative_board | treatment
    title: str
    brief: str
    brand_kit_id: str | None = None
    brand_name: str = ""
    palette_hexes: list[str] = field(default_factory=list)
    style: str = "realistic"
    lighting: str = "morning"
    aspect: str = "16:9"
    headline: str = ""
    safe_zone: str = "top"
    talent_desc: str = ""
    sheet_path: str | None = None
    frames: list[BoardFrame] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["frames"] = [asdict(f) if isinstance(f, BoardFrame) else f for f in self.frames]
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CreativeBoard":
        frames_raw = data.get("frames") or []
        frames = [BoardFrame(**f) if isinstance(f, dict) else f for f in frames_raw]
        known = {f.name for f in cls.__dataclass_fields__.values()} - {"frames"}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered, frames=frames)


class BoardStore:
    """Thread-safe JSON persistence for Agency Moodboards, Creative Boards, and Treatments."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.sheets_dir = self.output_dir / "boards"
        self.sheets_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = self.output_dir / "boards.json"
        self._lock = threading.Lock()

    def _load_locked(self) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            return []
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
        return []

    def _save_locked(self, items: list[dict[str, Any]]) -> None:
        tmp = self.file_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.file_path)

    def list_boards(self) -> list[CreativeBoard]:
        with self._lock:
            items = self._load_locked()
        return [CreativeBoard.from_dict(i) for i in items if isinstance(i, dict)]

    def get_board(self, board_id: str) -> CreativeBoard | None:
        for b in self.list_boards():
            if b.id == board_id:
                return b
        return None

    def save_board(self, board: CreativeBoard) -> CreativeBoard:
        with self._lock:
            items = self._load_locked()
            replaced = False
            for idx, item in enumerate(items):
                if item.get("id") == board.id:
                    items[idx] = board.to_dict()
                    replaced = True
                    break
            if not replaced:
                items.insert(0, board.to_dict())
            self._save_locked(items)
        return board

    def delete_board(self, board_id: str) -> bool:
        with self._lock:
            items = self._load_locked()
            kept = [i for i in items if i.get("id") != board_id]
            if len(kept) == len(items):
                return False
            self._save_locked(kept)
        return True


def build_board_frames(
    *,
    board_type: str,
    brief: str,
    style: str,
    lighting: str,
    palette_hexes: list[str],
    brand_kit: BrandKit | None = None,
    headline: str = "",
    safe_zone: str = "auto",
    talent_desc: str = "",
    custom_slots: list[dict[str, str]] | None = None,
) -> list[BoardFrame]:
    """Compose cohesive art-directed frame prompts locked to one Visual DNA."""
    tpl = BOARD_TEMPLATES.get(board_type, BOARD_TEMPLATES["moodboard"])
    slots = custom_slots if custom_slots else tpl["slots"]

    shared_clauses: list[str] = []
    if brand_kit:
        shared_clauses.append(brand_kit.prompt_brand_clause())
    elif palette_hexes:
        shared_clauses.append(f"cohesive color palette using {', '.join(palette_hexes)}")
    if talent_desc.strip():
        shared_clauses.append(f"consistent protagonist/talent: {talent_desc.strip()}")
    if board_type == "creative_board" and SAFE_ZONE_CUES.get(safe_zone):
        shared_clauses.append(SAFE_ZONE_CUES[safe_zone])
    if headline.strip() and board_type == "creative_board":
        shared_clauses.append(f"art direction tailored for campaign headline '{headline.strip()}'")

    def _infer_slot_category(slot_id: str, role_cue: str) -> str:
        low = f"{slot_id} {role_cue}".lower()
        if any(k in low for k in ("human", "talent", "character", "protagonist", "portrait", "emotion")):
            return "portrait"
        if any(k in low for k in ("billboard", "ooh", "poster", "conceptual", "slogan", "key visual")):
            return "poster"
        if any(k in low for k in ("wide", "establishing", "atmosphere", "location", "campus", "landscape")):
            return "landscape"
        return "product"

    frames: list[BoardFrame] = []
    for idx, slot in enumerate(slots):
        slot_id = slot.get("slot_id") or f"frame_{idx + 1}"
        role_cue = slot.get("role_cue") or slot.get("title") or f"Frame {idx + 1}"
        base_subject = f"{brief.strip()} — {role_cue}"
        composed = compose_prompt(
            base_subject,
            category=_infer_slot_category(slot_id, role_cue),
            style=style,
            lighting=lighting,
        )
        if shared_clauses:
            composed = f"{composed}, {', '.join(shared_clauses)}, consistent art direction across series"

        frames.append(
            BoardFrame(
                slot_id=slot_id,
                title=slot.get("title") or f"Frame {idx + 1}",
                camera_note=slot.get("camera_note") or "",
                prompt=composed,
                director_note=slot.get("director_note") or slot.get("camera_note") or "",
            )
        )
    return frames


def _hex_to_rgb(hex_code: str, fallback: tuple[int, int, int] = (99, 102, 241)) -> tuple[int, int, int]:
    cleaned = hex_code.strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
        except ValueError:
            pass
    return fallback


def _load_presentation_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp TrueType presentation font across macOS and Linux (avoiding tiny 10px bitmap default)."""
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def export_board_sheet_png(board: CreativeBoard, output_dir: Path) -> Path:
    """Render a presentation-ready 2K Board Sheet PNG (crisp TrueType header, Brand HEX swatches, adaptive grid, captions)."""
    output_dir = output_dir.resolve()
    sheet_w, sheet_h = 2400, 1680
    canvas = Image.new("RGB", (sheet_w, sheet_h), (13, 17, 26))
    draw = ImageDraw.Draw(canvas)

    f_kicker = _load_presentation_font(20, bold=True)
    f_title = _load_presentation_font(38, bold=True)
    f_brief = _load_presentation_font(20, bold=False)
    f_swatch = _load_presentation_font(17, bold=True)
    f_frame_title = _load_presentation_font(22, bold=True)
    f_frame_note = _load_presentation_font(18, bold=False)

    # Top editorial header bar
    draw.rectangle((0, 0, sheet_w, 184), fill=(20, 25, 38))
    tpl_label = BOARD_TEMPLATES.get(board.board_type, {}).get("label", board.board_type).upper()
    draw.text((64, 28), f"PFS · {tpl_label}", fill=(129, 140, 248), font=f_kicker)
    draw.text(
        (64, 62),
        f"{board.title}  —  {board.brand_name or 'Creative Direction'}"[:74],
        fill=(244, 247, 255),
        font=f_title,
    )
    draw.text((64, 122), board.brief[:110], fill=(148, 163, 184), font=f_brief)

    # Dynamic Brand HEX Swatches at top-right (up to 6 real swatches, zero fake defaults)
    swatches = [c for c in (board.palette_hexes or []) if c][:6]
    if swatches:
        swatch_w, swatch_gap = 104, 16
        sx = sheet_w - 64 - len(swatches) * (swatch_w + swatch_gap) + swatch_gap
        for hex_c in swatches:
            rgb = _hex_to_rgb(hex_c)
            draw.rounded_rectangle(
                (sx, 48, sx + swatch_w, 112),
                radius=12,
                fill=rgb,
                outline=(255, 255, 255),
                width=2,
            )
            draw.text((sx + 10, 124), hex_c.upper()[:7], fill=(203, 213, 225), font=f_swatch)
            sx += swatch_w + swatch_gap

    # Adaptive Grid of Frames
    margin = 64
    gap = 40
    cols = 2 if len(board.frames) <= 4 else 3
    rows = max(1, math.ceil(len(board.frames) / cols))
    cell_w = (sheet_w - 2 * margin - gap * (cols - 1)) // cols
    cell_h = (sheet_h - 184 - 2 * margin - gap * (rows - 1)) // rows
    img_area_h = cell_h - 92

    for idx, frame in enumerate(board.frames):
        r = idx // cols
        c = idx % cols
        x0 = margin + c * (cell_w + gap)
        y0 = 184 + margin + r * (cell_h + gap)

        draw.rounded_rectangle(
            (x0, y0, x0 + cell_w, y0 + cell_h),
            radius=18,
            fill=(22, 28, 42),
            outline=(48, 58, 82),
            width=2,
        )

        if frame.file_path:
            img_path = (output_dir / frame.file_path).resolve()
            if img_path.exists():
                with Image.open(img_path) as raw_img:
                    im = raw_img.convert("RGB")
                    im.thumbnail((cell_w - 24, img_area_h - 16), Image.Resampling.LANCZOS)
                    px = x0 + (cell_w - im.width) // 2
                    py = y0 + 12 + (img_area_h - 16 - im.height) // 2
                    canvas.paste(im, (px, py))

        # Caption bar at bottom of cell
        cy = y0 + img_area_h + 10
        draw.text((x0 + 22, cy), frame.title[:54], fill=(241, 245, 249), font=f_frame_title)
        note = frame.director_note or frame.camera_note
        if note:
            draw.text((x0 + 22, cy + 34), note[:84], fill=(148, 163, 184), font=f_frame_note)

    dest = output_dir / "boards" / f"{board.id}_sheet_2k.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest, format="PNG")
    return dest


# ---------------------------------------------------------------------------
# Typography & Layers Studio Store (Layered SVG + Decomposed RGBA PNGs)
# ---------------------------------------------------------------------------


@dataclass
class SvgDesignRecord:
    id: str
    title: str
    prompt: str
    aspect: str
    svg_path: str  # relative to output_dir
    layers: list[dict[str, Any]] = field(default_factory=list)
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    font_family: str = "Montserrat"
    palette_hexes: list[str] = field(default_factory=list)
    project_id: str = ""
    media_id: str = ""
    pptx_path: str | None = None
    demo: bool = False
    created_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SvgDesignRecord":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


class TypographyStore:
    """Thread-safe persistence for Layered SVG designs and decomposed RGBA Layer sets."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.svg_dir = self.output_dir / "svg_studio"
        self.layers_dir = self.output_dir / "layers_studio"
        self.svg_dir.mkdir(parents=True, exist_ok=True)
        self.layers_dir.mkdir(parents=True, exist_ok=True)
        self.svg_file = self.output_dir / "svg_designs.json"
        self.layers_file = self.output_dir / "layer_sets.json"
        self._lock = threading.Lock()

    def _load(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
        return []

    def _save(self, path: Path, items: list[dict[str, Any]]) -> None:
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    def list_svgs(self) -> list[SvgDesignRecord]:
        with self._lock:
            return [SvgDesignRecord.from_dict(x) for x in self._load(self.svg_file) if isinstance(x, dict)]

    def get_svg(self, design_id: str) -> SvgDesignRecord | None:
        for d in self.list_svgs():
            if d.id == design_id:
                return d
        return None

    def save_svg(self, rec: SvgDesignRecord) -> SvgDesignRecord:
        with self._lock:
            items = self._load(self.svg_file)
            replaced = False
            for idx, item in enumerate(items):
                if item.get("id") == rec.id:
                    items[idx] = rec.to_dict()
                    replaced = True
                    break
            if not replaced:
                items.insert(0, rec.to_dict())
            self._save(self.svg_file, items)
        return rec

    def delete_svg(self, design_id: str) -> bool:
        with self._lock:
            items = self._load(self.svg_file)
            kept = [i for i in items if i.get("id") != design_id]
            if len(kept) == len(items):
                return False
            self._save(self.svg_file, kept)
        return True

    def list_layer_sets(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._load(self.layers_file)

    def add_layer_set(self, entry: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            items = self._load(self.layers_file)
            items.insert(0, entry)
            self._save(self.layers_file, items)
        return entry


def build_zip_bundle(files: list[tuple[str, Path]], dest_zip: Path) -> Path:
    """Package multiple assets (SVGs, transparent PNG layers, previews) into a single ZIP download."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in files:
            if path.exists() and path.is_file():
                zf.write(path, arcname=arcname)
    return dest_zip

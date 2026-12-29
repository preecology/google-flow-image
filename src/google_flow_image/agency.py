"""Agency Edition data models & engines: Brand Kits, Creative Boards (Moodboard/KV/Treatment), and Layered SVG/Layers stores."""

from __future__ import annotations

import json
import math
import re
import uuid
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from google_flow_image.db import PfsDatabase
from google_flow_image.platform_os import find_system_truetype_font
from google_flow_image.prompt_builder import compose_prompt


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _resolve_safe_path(output_dir: Path, rel_path: str | None) -> Path | None:
    if not rel_path:
        return None
    root = output_dir.resolve()
    candidate = (root / rel_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _safe_unlink(output_dir: Path, rel_path: str | None) -> bool:
    root = output_dir.resolve()
    target = _resolve_safe_path(root, rel_path)
    if target is None or target == root:
        return False
    if target.exists() and target.is_file():
        target.unlink(missing_ok=True)
        return True
    return False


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
    """SQLite-backed persistence for Canva-style client Brand Kits and reference assets."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir = self.output_dir / "brand_assets"
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.db = PfsDatabase.for_dir(self.output_dir)
        self._ensure_starter_kit()

    @staticmethod
    def _build_starter_kit() -> BrandKit:
        return BrandKit(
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

    @staticmethod
    def _json_load(raw: Any, fallback: Any) -> Any:
        if not raw:
            return fallback
        try:
            return json.loads(raw)
        except Exception:
            return fallback

    @classmethod
    def _write_kit_row(cls, conn: Any, kit: BrandKit, *, updated_at: str) -> None:
        conn.execute(
            """
            INSERT INTO brand_kits (
                id, name, client, tagline, primary_hex, secondary_hex, accent_hex,
                headline_font, body_font, tone, palettes_json, typography_json,
                brand_voice_json, templates_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                client = excluded.client,
                tagline = excluded.tagline,
                primary_hex = excluded.primary_hex,
                secondary_hex = excluded.secondary_hex,
                accent_hex = excluded.accent_hex,
                headline_font = excluded.headline_font,
                body_font = excluded.body_font,
                tone = excluded.tone,
                palettes_json = excluded.palettes_json,
                typography_json = excluded.typography_json,
                brand_voice_json = excluded.brand_voice_json,
                templates_json = excluded.templates_json,
                updated_at = excluded.updated_at
            """,
            (
                kit.id,
                kit.name,
                kit.client,
                kit.tagline,
                kit.primary_hex,
                kit.secondary_hex,
                kit.accent_hex,
                kit.headline_font,
                kit.body_font,
                kit.tone,
                json.dumps([p.to_dict() if isinstance(p, ColorPalette) else p for p in kit.palettes], ensure_ascii=False),
                json.dumps(
                    {k: (v.to_dict() if isinstance(v, FontRole) else v) for k, v in kit.typography.items()},
                    ensure_ascii=False,
                ),
                json.dumps(
                    kit.brand_voice.to_dict() if isinstance(kit.brand_voice, BrandVoice) else kit.brand_voice,
                    ensure_ascii=False,
                ),
                json.dumps([t.to_dict() if isinstance(t, BrandTemplate) else t for t in kit.templates], ensure_ascii=False),
                kit.created_at,
                updated_at,
            ),
        )

    @classmethod
    def _row_to_kit(cls, row: Any, asset_rows: list[Any]) -> BrandKit:
        assets = [
            BrandAsset(
                id=a["id"],
                name=a["name"],
                role=a["role"],
                file_path=a["file_path"],
                variant=a["variant"] or "",
                created_at=a["created_at"],
            )
            for a in asset_rows
        ]
        return BrandKit.from_dict(
            {
                "id": row["id"],
                "name": row["name"],
                "client": row["client"],
                "tagline": row["tagline"],
                "primary_hex": row["primary_hex"],
                "secondary_hex": row["secondary_hex"],
                "accent_hex": row["accent_hex"],
                "headline_font": row["headline_font"],
                "body_font": row["body_font"],
                "tone": row["tone"],
                "palettes": cls._json_load(row["palettes_json"], []),
                "typography": cls._json_load(row["typography_json"], {}),
                "brand_voice": cls._json_load(row["brand_voice_json"], {}),
                "templates": cls._json_load(row["templates_json"], []),
                "assets": [a.to_dict() for a in assets],
                "created_at": row["created_at"],
            }
        )

    def _ensure_starter_kit(self) -> None:
        with self.db.transaction() as conn:
            seeded_row = conn.execute(
                "SELECT value_json FROM app_settings WHERE key = ?",
                ("starter_brand_seeded",),
            ).fetchone()
            seeded = bool(self._json_load(seeded_row["value_json"], False)) if seeded_row else False
            if seeded:
                return
            cnt_row = conn.execute("SELECT COUNT(*) AS c FROM brand_kits").fetchone()
            count = int(cnt_row["c"]) if cnt_row else 0
            now = _now_iso()
            if count == 0:
                self._write_kit_row(conn, self._build_starter_kit(), updated_at=now)
            conn.execute(
                "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                ("starter_brand_seeded", "true", now),
            )

    def list_kits(self) -> list[BrandKit]:
        with self.db.transaction() as conn:
            kit_rows = conn.execute(
                "SELECT * FROM brand_kits ORDER BY updated_at DESC, created_at DESC, rowid DESC"
            ).fetchall()
            asset_rows = conn.execute(
                "SELECT * FROM brand_assets ORDER BY created_at ASC, rowid ASC"
            ).fetchall()
        grouped: dict[str, list[Any]] = {}
        for a in asset_rows:
            grouped.setdefault(a["brand_kit_id"], []).append(a)
        return [self._row_to_kit(r, grouped.get(r["id"], [])) for r in kit_rows]

    def get_kit(self, kit_id: str) -> BrandKit | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM brand_kits WHERE id = ?", (kit_id,)).fetchone()
            if row is None:
                return None
            asset_rows = conn.execute(
                "SELECT * FROM brand_assets WHERE brand_kit_id = ? ORDER BY created_at ASC, rowid ASC",
                (kit_id,),
            ).fetchall()
        return self._row_to_kit(row, asset_rows)

    def upsert_kit(self, payload: BrandKit | dict[str, Any]) -> BrandKit:
        now = _now_iso()
        explicit_assets: list[BrandAsset] | None = None

        if isinstance(payload, BrandKit):
            kit = payload
        else:
            raw = dict(payload)
            kit_id = str(raw.get("id") or str(uuid.uuid4()))
            existing = self.get_kit(kit_id)
            if "assets" in raw and raw["assets"] is not None:
                explicit_assets = [
                    a if isinstance(a, BrandAsset) else BrandAsset.from_dict(a)
                    for a in raw["assets"]
                    if isinstance(a, (BrandAsset, dict))
                ]
            if existing is not None:
                merged = existing.to_dict()
                for k, v in raw.items():
                    if k == "assets":
                        continue
                    merged[k] = v
                merged["id"] = kit_id
                if "palettes" not in raw and any(k in raw for k in ("primary_hex", "secondary_hex", "accent_hex")):
                    colors = [
                        str(merged.get("primary_hex") or "").strip(),
                        str(merged.get("secondary_hex") or "").strip(),
                        str(merged.get("accent_hex") or "").strip(),
                    ]
                    colors = [c for c in colors if c]
                    if colors:
                        pals = list(merged.get("palettes") or [])
                        if pals and isinstance(pals[0], dict):
                            pals[0] = {**pals[0], "colors": colors}
                            merged["palettes"] = pals
                        else:
                            merged["palettes"] = [{"id": "primary-palette", "name": "Bảng màu chính", "colors": colors}]
                kit = BrandKit.from_dict(merged)
            else:
                raw["id"] = kit_id
                raw.setdefault("name", "New Brand Kit")
                raw.setdefault("created_at", now)
                raw.pop("assets", None)
                kit = BrandKit.from_dict(raw)

        with self.db.transaction() as conn:
            self._write_kit_row(conn, kit, updated_at=now)
            if explicit_assets is not None:
                conn.execute("DELETE FROM brand_assets WHERE brand_kit_id = ?", (kit.id,))
                for asset in explicit_assets:
                    conn.execute(
                        """
                        INSERT INTO brand_assets (
                            id, brand_kit_id, name, role, variant, file_path, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            asset.id,
                            kit.id,
                            asset.name,
                            asset.role,
                            asset.variant,
                            asset.file_path,
                            asset.created_at,
                        ),
                    )
        return self.get_kit(kit.id) or kit

    def save_kit(self, kit: BrandKit) -> BrandKit:
        return self.upsert_kit(kit)

    def delete_kit(self, kit_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT id FROM brand_kits WHERE id = ?", (kit_id,)).fetchone()
            if row is None:
                return False
            asset_rows = conn.execute(
                "SELECT file_path FROM brand_assets WHERE brand_kit_id = ?",
                (kit_id,),
            ).fetchall()
            for a in asset_rows:
                _safe_unlink(self.output_dir, a["file_path"])
            conn.execute("DELETE FROM brand_kits WHERE id = ?", (kit_id,))
        return True

    def add_asset(
        self,
        kit_id: str,
        name: str,
        role: str,
        rel_file_path: str | None = None,
        variant: str = "",
        *,
        file_bytes: bytes | None = None,
        suffix: str = ".png",
    ) -> BrandAsset | None:
        with self.db.transaction() as conn:
            exists = conn.execute("SELECT 1 FROM brand_kits WHERE id = ?", (kit_id,)).fetchone()
            if exists is None:
                return None

        asset_id = str(uuid.uuid4())
        if file_bytes is not None:
            safe_ext = suffix.lower() if suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg") else ".png"
            safe_kit = re.sub(r"[^a-zA-Z0-9_-]", "_", kit_id)[:40] or "kit"
            rel_path = f"brand_assets/{safe_kit}_{asset_id[:8]}{safe_ext}"
            dest = _resolve_safe_path(self.output_dir, rel_path)
            if dest is None:
                return None
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(file_bytes)
        elif rel_file_path:
            rel_path = str(rel_file_path).replace("\\", "/")
        else:
            raise ValueError("Cần cung cấp rel_file_path hoặc file_bytes khi thêm BrandAsset.")

        asset = BrandAsset(id=asset_id, name=name, role=role, file_path=rel_path, variant=variant)
        with self.db.transaction() as conn:
            exists = conn.execute("SELECT 1 FROM brand_kits WHERE id = ?", (kit_id,)).fetchone()
            if exists is None:
                if file_bytes is not None:
                    _safe_unlink(self.output_dir, rel_path)
                return None
            conn.execute(
                """
                INSERT INTO brand_assets (
                    id, brand_kit_id, name, role, variant, file_path, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (asset.id, kit_id, asset.name, asset.role, asset.variant, asset.file_path, asset.created_at),
            )
            conn.execute("UPDATE brand_kits SET updated_at = ? WHERE id = ?", (_now_iso(), kit_id))
        return asset

    def remove_asset(self, kit_id: str, asset_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT file_path FROM brand_assets WHERE id = ? AND brand_kit_id = ?",
                (asset_id, kit_id),
            ).fetchone()
            if row is None:
                return False
            rel_to_delete = row["file_path"]
            conn.execute(
                "DELETE FROM brand_assets WHERE id = ? AND brand_kit_id = ?",
                (asset_id, kit_id),
            )
            conn.execute("UPDATE brand_kits SET updated_at = ? WHERE id = ?", (_now_iso(), kit_id))
        _safe_unlink(self.output_dir, rel_to_delete)
        return True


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
    """SQLite-backed persistence for Agency Moodboards, Creative Boards, and Treatments."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.sheets_dir = self.output_dir / "boards"
        self.sheets_dir.mkdir(parents=True, exist_ok=True)
        self.db = PfsDatabase.for_dir(self.output_dir)

    @staticmethod
    def _json_load(raw: Any, fallback: Any) -> Any:
        if not raw:
            return fallback
        try:
            return json.loads(raw)
        except Exception:
            return fallback

    @classmethod
    def _row_to_board(cls, row: Any, frame_rows: list[Any]) -> CreativeBoard:
        frames = [
            BoardFrame(
                slot_id=f["slot_id"],
                title=f["title"],
                camera_note=f["camera_note"] or "",
                prompt=f["prompt"] or "",
                director_note=f["director_note"] or "",
                record_id=f["record_id"],
                image_url=f["image_url"],
                file_path=f["file_path"],
                status=f["status"] or "pending",
            )
            for f in frame_rows
        ]
        return CreativeBoard(
            id=row["id"],
            board_type=row["board_type"],
            title=row["title"],
            brief=row["brief"],
            brand_kit_id=row["brand_kit_id"],
            brand_name=row["brand_name"] or "",
            palette_hexes=cls._json_load(row["palette_json"], []),
            style=row["style"] or "realistic",
            lighting=row["lighting"] or "morning",
            aspect=row["aspect"] or "16:9",
            headline=row["headline"] or "",
            safe_zone=row["safe_zone"] or "top",
            talent_desc=row["talent_desc"] or "",
            sheet_path=row["sheet_path"],
            frames=frames,
            created_at=row["created_at"],
        )

    def list_boards(self) -> list[CreativeBoard]:
        with self.db.transaction() as conn:
            board_rows = conn.execute(
                "SELECT * FROM creative_boards ORDER BY updated_at DESC, created_at DESC, rowid DESC"
            ).fetchall()
            frame_rows = conn.execute(
                "SELECT * FROM board_frames ORDER BY board_id, sort_order ASC, id ASC"
            ).fetchall()
        grouped: dict[str, list[Any]] = {}
        for f in frame_rows:
            grouped.setdefault(f["board_id"], []).append(f)
        return [self._row_to_board(r, grouped.get(r["id"], [])) for r in board_rows]

    def get_board(self, board_id: str) -> CreativeBoard | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM creative_boards WHERE id = ?", (board_id,)).fetchone()
            if row is None:
                return None
            frame_rows = conn.execute(
                "SELECT * FROM board_frames WHERE board_id = ? ORDER BY sort_order ASC, id ASC",
                (board_id,),
            ).fetchall()
        return self._row_to_board(row, frame_rows)

    def save_board(self, board: CreativeBoard) -> CreativeBoard:
        now = _now_iso()
        with self.db.transaction() as conn:
            bk_id = board.brand_kit_id
            if bk_id:
                exists = conn.execute("SELECT 1 FROM brand_kits WHERE id = ?", (bk_id,)).fetchone()
                if exists is None:
                    bk_id = None
            conn.execute(
                """
                INSERT INTO creative_boards (
                    id, board_type, title, brief, brand_kit_id, brand_name,
                    palette_json, style, lighting, aspect, headline, safe_zone,
                    talent_desc, sheet_path, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    board_type = excluded.board_type,
                    title = excluded.title,
                    brief = excluded.brief,
                    brand_kit_id = excluded.brand_kit_id,
                    brand_name = excluded.brand_name,
                    palette_json = excluded.palette_json,
                    style = excluded.style,
                    lighting = excluded.lighting,
                    aspect = excluded.aspect,
                    headline = excluded.headline,
                    safe_zone = excluded.safe_zone,
                    talent_desc = excluded.talent_desc,
                    sheet_path = excluded.sheet_path,
                    updated_at = excluded.updated_at
                """,
                (
                    board.id,
                    board.board_type,
                    board.title,
                    board.brief,
                    bk_id,
                    board.brand_name,
                    json.dumps(list(board.palette_hexes or []), ensure_ascii=False),
                    board.style,
                    board.lighting,
                    board.aspect,
                    board.headline,
                    board.safe_zone,
                    board.talent_desc,
                    board.sheet_path,
                    board.created_at,
                    now,
                ),
            )
            conn.execute("DELETE FROM board_frames WHERE board_id = ?", (board.id,))
            for idx, frame in enumerate(board.frames):
                f = frame if isinstance(frame, BoardFrame) else BoardFrame(**frame)
                conn.execute(
                    """
                    INSERT INTO board_frames (
                        board_id, sort_order, slot_id, title, camera_note, prompt,
                        director_note, record_id, image_url, file_path, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        board.id,
                        idx,
                        f.slot_id,
                        f.title,
                        f.camera_note,
                        f.prompt,
                        f.director_note,
                        f.record_id,
                        f.image_url,
                        f.file_path,
                        f.status,
                    ),
                )
        return board

    def update_frame(self, board_id: str, slot_id: str, **updates: Any) -> CreativeBoard | None:
        allowed = {
            "title",
            "camera_note",
            "prompt",
            "director_note",
            "record_id",
            "image_url",
            "file_path",
            "status",
            "sort_order",
        }
        clean = {k: v for k, v in updates.items() if k in allowed}
        with self.db.transaction() as conn:
            exists = conn.execute(
                "SELECT 1 FROM board_frames WHERE board_id = ? AND slot_id = ?",
                (board_id, slot_id),
            ).fetchone()
            if exists is None:
                return None
            if clean:
                set_clause = ", ".join(f"{col} = ?" for col in clean)
                conn.execute(
                    f"UPDATE board_frames SET {set_clause} WHERE board_id = ? AND slot_id = ?",
                    [*clean.values(), board_id, slot_id],
                )
                conn.execute(
                    "UPDATE creative_boards SET updated_at = ? WHERE id = ?",
                    (_now_iso(), board_id),
                )
        return self.get_board(board_id)

    def delete_board(self, board_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT sheet_path FROM creative_boards WHERE id = ?",
                (board_id,),
            ).fetchone()
            if row is None:
                return False
            _safe_unlink(self.output_dir, row["sheet_path"])
            conn.execute("DELETE FROM creative_boards WHERE id = ?", (board_id,))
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
    """Load a crisp TrueType presentation font across macOS, Windows, and Linux."""
    font_path = find_system_truetype_font(bold=bold)
    if font_path is not None:
        try:
            return ImageFont.truetype(str(font_path), size=size)
        except Exception:
            pass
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


@dataclass
class LayerSetRecord:
    id: str
    label: str = ""
    source: str = ""
    source_file_path: str | None = None
    prompt: str = ""
    engine: str = "flow"
    project_id: str | None = None
    layers: list[dict[str, Any]] = field(default_factory=list)
    demo: bool = False
    created_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LayerSetRecord":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        if not filtered.get("id"):
            filtered["id"] = str(uuid.uuid4())
        filtered["demo"] = bool(filtered.get("demo", False))
        return cls(**filtered)


class TypographyStore:
    """SQLite-backed persistence for Layered SVG designs and decomposed RGBA Layer sets."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.svg_dir = self.output_dir / "svg_studio"
        self.layers_dir = self.output_dir / "layers_studio"
        self.svg_dir.mkdir(parents=True, exist_ok=True)
        self.layers_dir.mkdir(parents=True, exist_ok=True)
        self.db = PfsDatabase.for_dir(self.output_dir)

    @staticmethod
    def _json_load(raw: Any, fallback: Any) -> Any:
        if not raw:
            return fallback
        try:
            return json.loads(raw)
        except Exception:
            return fallback

    @classmethod
    def _row_to_svg(cls, row: Any) -> SvgDesignRecord:
        return SvgDesignRecord(
            id=row["id"],
            title=row["title"],
            prompt=row["prompt"],
            aspect=row["aspect"] or "3:4",
            svg_path=row["svg_path"],
            layers=cls._json_load(row["layers_json"], []),
            headline=row["headline"] or "",
            subheadline=row["subheadline"] or "",
            cta_text=row["cta_text"] or "",
            font_family=row["font_family"] or "Montserrat",
            palette_hexes=cls._json_load(row["palette_json"], []),
            project_id=row["project_id"] or "",
            media_id=row["media_id"] or "",
            pptx_path=row["pptx_path"],
            demo=bool(row["demo"]),
            created_at=row["created_at"],
        )

    @classmethod
    def _row_to_layer_set(cls, row: Any) -> dict[str, Any]:
        return LayerSetRecord(
            id=row["id"],
            label=row["label"] or "",
            source=row["source"] or "",
            source_file_path=row["source_file_path"],
            prompt=row["prompt"] or "",
            engine=row["engine"] or "flow",
            project_id=row["project_id"],
            layers=cls._json_load(row["layers_json"], []),
            demo=bool(row["demo"]),
            created_at=row["created_at"],
        ).to_dict()

    def list_svgs(self) -> list[SvgDesignRecord]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM svg_designs ORDER BY created_at DESC, rowid DESC").fetchall()
        return [self._row_to_svg(r) for r in rows]

    def get_svg(self, design_id: str) -> SvgDesignRecord | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM svg_designs WHERE id = ?", (design_id,)).fetchone()
        return self._row_to_svg(row) if row is not None else None

    def save_svg(self, rec: SvgDesignRecord) -> SvgDesignRecord:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO svg_designs (
                    id, title, prompt, aspect, svg_path, pptx_path, layers_json,
                    headline, subheadline, cta_text, font_family, palette_json,
                    project_id, media_id, demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    prompt = excluded.prompt,
                    aspect = excluded.aspect,
                    svg_path = excluded.svg_path,
                    pptx_path = excluded.pptx_path,
                    layers_json = excluded.layers_json,
                    headline = excluded.headline,
                    subheadline = excluded.subheadline,
                    cta_text = excluded.cta_text,
                    font_family = excluded.font_family,
                    palette_json = excluded.palette_json,
                    project_id = excluded.project_id,
                    media_id = excluded.media_id,
                    demo = excluded.demo
                """,
                (
                    rec.id,
                    rec.title,
                    rec.prompt,
                    rec.aspect,
                    rec.svg_path,
                    rec.pptx_path,
                    json.dumps(rec.layers or [], ensure_ascii=False),
                    rec.headline,
                    rec.subheadline,
                    rec.cta_text,
                    rec.font_family,
                    json.dumps(rec.palette_hexes or [], ensure_ascii=False),
                    rec.project_id,
                    rec.media_id,
                    1 if rec.demo else 0,
                    rec.created_at,
                ),
            )
        return rec

    def delete_svg(self, design_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT svg_path, pptx_path FROM svg_designs WHERE id = ?",
                (design_id,),
            ).fetchone()
            if row is None:
                return False
            _safe_unlink(self.output_dir, row["svg_path"])
            _safe_unlink(self.output_dir, row["pptx_path"])
            conn.execute("DELETE FROM svg_designs WHERE id = ?", (design_id,))
        return True

    def list_layer_sets(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM layer_sets ORDER BY created_at DESC, rowid DESC").fetchall()
        return [self._row_to_layer_set(r) for r in rows]

    def get_layer_set(self, set_id: str) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM layer_sets WHERE id = ?", (set_id,)).fetchone()
        return self._row_to_layer_set(row) if row is not None else None

    def save_layer_set(self, rec: LayerSetRecord | dict[str, Any]) -> dict[str, Any]:
        record = rec if isinstance(rec, LayerSetRecord) else LayerSetRecord.from_dict(rec)
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO layer_sets (
                    id, label, source, source_file_path, prompt, engine,
                    project_id, layers_json, demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    label = excluded.label,
                    source = excluded.source,
                    source_file_path = excluded.source_file_path,
                    prompt = excluded.prompt,
                    engine = excluded.engine,
                    project_id = excluded.project_id,
                    layers_json = excluded.layers_json,
                    demo = excluded.demo
                """,
                (
                    record.id,
                    record.label,
                    record.source,
                    record.source_file_path,
                    record.prompt,
                    record.engine,
                    record.project_id,
                    json.dumps(record.layers or [], ensure_ascii=False),
                    1 if record.demo else 0,
                    record.created_at,
                ),
            )
        return record.to_dict()

    def add_layer_set(self, entry: dict[str, Any]) -> dict[str, Any]:
        return self.save_layer_set(entry)

    def delete_layer_set(self, set_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT layers_json FROM layer_sets WHERE id = ?",
                (set_id,),
            ).fetchone()
            if row is None:
                return False
            layers = self._json_load(row["layers_json"], [])
            candidate_dirs: set[Path] = set()
            uploads_dir = (self.layers_dir / "uploads").resolve()
            layers_root = self.layers_dir.resolve()

            for layer in layers if isinstance(layers, list) else []:
                if not isinstance(layer, dict):
                    continue
                rel = layer.get("file_path")
                target = _resolve_safe_path(self.output_dir, rel)
                if target is not None and target.exists() and target.is_file():
                    target.unlink(missing_ok=True)
                    parent = target.parent.resolve()
                    try:
                        parent.relative_to(layers_root)
                        if parent != layers_root and parent != uploads_dir:
                            candidate_dirs.add(parent)
                    except ValueError:
                        pass

            # Remove cached ZIP archive for this set if present
            safe_id = bool(set_id) and set_id not in (".", "..", "uploads") and "/" not in set_id and "\\" not in set_id
            if safe_id:
                zip_candidate = _resolve_safe_path(self.output_dir, f"layers_studio/layers_{set_id[:8]}.zip")
                if zip_candidate and zip_candidate.exists() and zip_candidate.is_file():
                    zip_candidate.unlink(missing_ok=True)

            # Remove empty per-set subdirectories inside layers_studio/
            if safe_id:
                set_dir = _resolve_safe_path(self.output_dir, f"layers_studio/{set_id}")
                if set_dir is not None and set_dir.exists() and set_dir.is_dir():
                    try:
                        set_dir.relative_to(layers_root)
                        if set_dir != layers_root and set_dir != uploads_dir:
                            for child in set_dir.iterdir():
                                if child.is_file():
                                    child.unlink(missing_ok=True)
                            candidate_dirs.add(set_dir)
                    except ValueError:
                        pass

            for d in candidate_dirs:
                if d.exists() and d.is_dir() and not any(d.iterdir()):
                    d.rmdir()

            conn.execute("DELETE FROM layer_sets WHERE id = ?", (set_id,))
        return True


def build_zip_bundle(files: list[tuple[str, Path]], dest_zip: Path) -> Path:
    """Package multiple assets (SVGs, transparent PNG layers, previews) into a single ZIP download."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in files:
            if path.exists() and path.is_file():
                zf.write(path, arcname=arcname)
    return dest_zip

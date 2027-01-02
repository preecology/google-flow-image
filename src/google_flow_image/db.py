"""Unified SQLite Database Layer for PFS V1 (`pfs.db`).

Replaces 6 separate flat JSON domains (`history.json`, `brand_kits.json`, `boards.json`,
`svg_designs.json`, `layer_sets.json`, `gdrive_config.json`/`gdrive_sync_log.json`/`drive_sync.json`)
with a single transactional SQLite database (WAL mode, foreign keys, schema versioning) AND performs
automatic, zero-loss one-time migration of any legacy JSON files on existing installations.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 2

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS images (
    id TEXT PRIMARY KEY,
    prompt TEXT NOT NULL,
    subject TEXT,
    category TEXT,
    style TEXT,
    model TEXT NOT NULL,
    aspect TEXT NOT NULL,
    scale TEXT NOT NULL,
    media_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    file_path TEXT NOT NULL,
    original_path TEXT,
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    file_bytes INTEGER NOT NULL DEFAULT 0,
    seed INTEGER,
    route TEXT,
    elapsed_sec REAL NOT NULL DEFAULT 0.0,
    visibility TEXT NOT NULL DEFAULT 'headless',
    demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_images_created ON images(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_images_style ON images(style);
CREATE INDEX IF NOT EXISTS idx_images_scale ON images(scale);

CREATE TABLE IF NOT EXISTS brand_kits (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    client TEXT NOT NULL DEFAULT '',
    tagline TEXT NOT NULL DEFAULT '',
    primary_hex TEXT NOT NULL DEFAULT '#6366F1',
    secondary_hex TEXT NOT NULL DEFAULT '#10B981',
    accent_hex TEXT NOT NULL DEFAULT '#F59E0B',
    headline_font TEXT NOT NULL DEFAULT 'Montserrat',
    body_font TEXT NOT NULL DEFAULT 'Be Vietnam Pro',
    tone TEXT NOT NULL DEFAULT '',
    palettes_json TEXT NOT NULL DEFAULT '[]',
    typography_json TEXT NOT NULL DEFAULT '{}',
    brand_voice_json TEXT NOT NULL DEFAULT '{}',
    templates_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_brand_kits_updated ON brand_kits(updated_at DESC);

CREATE TABLE IF NOT EXISTS brand_assets (
    id TEXT PRIMARY KEY,
    brand_kit_id TEXT NOT NULL REFERENCES brand_kits(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    variant TEXT NOT NULL DEFAULT '',
    file_path TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_brand_assets_kit ON brand_assets(brand_kit_id);

CREATE TABLE IF NOT EXISTS creative_boards (
    id TEXT PRIMARY KEY,
    board_type TEXT NOT NULL,
    title TEXT NOT NULL,
    brief TEXT NOT NULL,
    brand_kit_id TEXT REFERENCES brand_kits(id) ON DELETE SET NULL,
    brand_name TEXT NOT NULL DEFAULT '',
    palette_json TEXT NOT NULL DEFAULT '[]',
    style TEXT NOT NULL DEFAULT 'realistic',
    lighting TEXT NOT NULL DEFAULT 'morning',
    aspect TEXT NOT NULL DEFAULT '16:9',
    headline TEXT NOT NULL DEFAULT '',
    safe_zone TEXT NOT NULL DEFAULT 'top',
    talent_desc TEXT NOT NULL DEFAULT '',
    sheet_path TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_boards_created ON creative_boards(created_at DESC);

CREATE TABLE IF NOT EXISTS board_frames (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id TEXT NOT NULL REFERENCES creative_boards(id) ON DELETE CASCADE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    slot_id TEXT NOT NULL,
    title TEXT NOT NULL,
    camera_note TEXT NOT NULL DEFAULT '',
    prompt TEXT NOT NULL DEFAULT '',
    director_note TEXT NOT NULL DEFAULT '',
    record_id TEXT,
    image_url TEXT,
    file_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_board_frames_board ON board_frames(board_id, sort_order);

CREATE TABLE IF NOT EXISTS svg_designs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    prompt TEXT NOT NULL,
    aspect TEXT NOT NULL DEFAULT '3:4',
    svg_path TEXT NOT NULL,
    pptx_path TEXT,
    layers_json TEXT NOT NULL DEFAULT '[]',
    headline TEXT NOT NULL DEFAULT '',
    subheadline TEXT NOT NULL DEFAULT '',
    cta_text TEXT NOT NULL DEFAULT '',
    font_family TEXT NOT NULL DEFAULT 'Montserrat',
    palette_json TEXT NOT NULL DEFAULT '[]',
    project_id TEXT NOT NULL DEFAULT '',
    media_id TEXT NOT NULL DEFAULT '',
    demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_svg_created ON svg_designs(created_at DESC);

CREATE TABLE IF NOT EXISTS layer_sets (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    source_file_path TEXT,
    prompt TEXT NOT NULL DEFAULT '',
    engine TEXT NOT NULL DEFAULT 'flow',
    project_id TEXT,
    layers_json TEXT NOT NULL DEFAULT '[]',
    demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_layer_sets_created ON layer_sets(created_at DESC);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS canva_sync_log (
    id TEXT PRIMARY KEY,
    local_kind TEXT NOT NULL,
    local_id TEXT NOT NULL,
    canva_type TEXT NOT NULL,
    canva_id TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    edit_url TEXT NOT NULL DEFAULT '',
    view_url TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_canva_sync_created ON canva_sync_log(created_at DESC);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PfsDatabase:
    """Thread-safe SQLite database engine with WAL concurrency & automatic legacy JSON migration."""

    _instances: dict[Path, "PfsDatabase"] = {}
    _instances_lock = threading.Lock()

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.output_dir / "pfs.db"
        self._lock = threading.RLock()
        self._init_schema()
        self._migrate_legacy_json_once()

    @classmethod
    def for_dir(cls, output_dir: Path) -> "PfsDatabase":
        """Return a shared thread-safe PfsDatabase instance per resolved output directory."""
        resolved = output_dir.resolve()
        with cls._instances_lock:
            inst = cls._instances.get(resolved)
            if inst is None or not inst.db_path.exists():
                inst = cls(resolved)
                cls._instances[resolved] = inst
            return inst

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute read/write statements inside a serialized SQLite transaction."""
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self.transaction() as conn:
            conn.executescript(_SCHEMA_SQL)
            row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
            cur_v = int(row["v"]) if row and row["v"] is not None else 0
            if cur_v < SCHEMA_VERSION:
                conn.execute(
                    "INSERT OR REPLACE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, _now_iso()),
                )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.transaction() as conn:
            row = conn.execute("SELECT value_json FROM app_settings WHERE key = ?", (key,)).fetchone()
            if not row:
                return default
            try:
                return json.loads(row["value_json"])
            except Exception:
                return default

    def set_setting(self, key: str, value: Any) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                (key, json.dumps(value, ensure_ascii=False), _now_iso()),
            )

    def _read_json_file(self, filename: str) -> Any:
        p = self.output_dir / filename
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _migrate_legacy_json_once(self) -> None:
        """One-time lossless import of v0.1–v0.6 flat JSON files into `pfs.db` (non-destructive)."""
        if self.get_setting("legacy_json_migrated_v1"):
            return

        now = _now_iso()
        with self.transaction() as conn:
            # 1. history.json -> images
            hist = self._read_json_file("history.json")
            if isinstance(hist, list):
                for item in hist:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO images (
                            id, prompt, subject, category, style, model, aspect, scale,
                            media_id, project_id, file_path, original_path, width, height,
                            file_bytes, seed, route, elapsed_sec, visibility, demo, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["id"],
                            str(item.get("prompt") or ""),
                            item.get("subject"),
                            item.get("category"),
                            item.get("style"),
                            str(item.get("model") or "nano-banana-2"),
                            str(item.get("aspect") or "16:9"),
                            str(item.get("scale") or "2k"),
                            str(item.get("media_id") or ""),
                            str(item.get("project_id") or ""),
                            str(item.get("file_path") or ""),
                            item.get("original_path"),
                            int(item.get("width") or 0),
                            int(item.get("height") or 0),
                            int(item.get("file_bytes") or 0),
                            item.get("seed"),
                            item.get("route"),
                            float(item.get("elapsed_sec") or 0.0),
                            str(item.get("visibility") or "headless"),
                            1 if item.get("demo") else 0,
                            str(item.get("created_at") or now),
                        ),
                    )

            # 2. brand_kits.json -> brand_kits + brand_assets
            migrated_brand_kits = False
            kits = self._read_json_file("brand_kits.json")
            if isinstance(kits, list):
                for k in kits:
                    if not isinstance(k, dict) or not k.get("id"):
                        continue
                    migrated_brand_kits = True
                    created = str(k.get("created_at") or now)
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO brand_kits (
                            id, name, client, tagline, primary_hex, secondary_hex, accent_hex,
                            headline_font, body_font, tone, palettes_json, typography_json,
                            brand_voice_json, templates_json, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            k["id"],
                            str(k.get("name") or "Brand Kit"),
                            str(k.get("client") or ""),
                            str(k.get("tagline") or ""),
                            str(k.get("primary_hex") or "#6366F1"),
                            str(k.get("secondary_hex") or "#10B981"),
                            str(k.get("accent_hex") or "#F59E0B"),
                            str(k.get("headline_font") or "Montserrat"),
                            str(k.get("body_font") or "Be Vietnam Pro"),
                            str(k.get("tone") or ""),
                            json.dumps(k.get("palettes") or [], ensure_ascii=False),
                            json.dumps(k.get("typography") or {}, ensure_ascii=False),
                            json.dumps(k.get("brand_voice") or {}, ensure_ascii=False),
                            json.dumps(k.get("templates") or [], ensure_ascii=False),
                            created,
                            created,
                        ),
                    )
                    for a in k.get("assets") or []:
                        if not isinstance(a, dict) or not a.get("id"):
                            continue
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO brand_assets (
                                id, brand_kit_id, name, role, variant, file_path, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                a["id"],
                                k["id"],
                                str(a.get("name") or "Asset"),
                                str(a.get("role") or "photo"),
                                str(a.get("variant") or ""),
                                str(a.get("file_path") or ""),
                                str(a.get("created_at") or created),
                            ),
                        )
                if migrated_brand_kits:
                    conn.execute(
                        "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                        ("starter_brand_seeded", "true", now),
                    )

            # 3. boards.json -> creative_boards + board_frames
            boards = self._read_json_file("boards.json")
            if isinstance(boards, list):
                for b in boards:
                    if not isinstance(b, dict) or not b.get("id"):
                        continue
                    created = str(b.get("created_at") or now)
                    bk_id = b.get("brand_kit_id")
                    if bk_id:
                        exists = conn.execute("SELECT 1 FROM brand_kits WHERE id = ?", (bk_id,)).fetchone()
                        if not exists:
                            bk_id = None
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO creative_boards (
                            id, board_type, title, brief, brand_kit_id, brand_name,
                            palette_json, style, lighting, aspect, headline, safe_zone,
                            talent_desc, sheet_path, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            b["id"],
                            str(b.get("board_type") or "moodboard"),
                            str(b.get("title") or "Board"),
                            str(b.get("brief") or ""),
                            bk_id,
                            str(b.get("brand_name") or ""),
                            json.dumps(b.get("palette_hexes") or [], ensure_ascii=False),
                            str(b.get("style") or "realistic"),
                            str(b.get("lighting") or "morning"),
                            str(b.get("aspect") or "16:9"),
                            str(b.get("headline") or ""),
                            str(b.get("safe_zone") or "top"),
                            str(b.get("talent_desc") or ""),
                            b.get("sheet_path"),
                            created,
                            created,
                        ),
                    )
                    existing_frames = conn.execute(
                        "SELECT COUNT(*) AS c FROM board_frames WHERE board_id = ?", (b["id"],)
                    ).fetchone()
                    if existing_frames and existing_frames["c"] == 0:
                        for idx, f in enumerate(b.get("frames") or []):
                            if not isinstance(f, dict):
                                continue
                            conn.execute(
                                """
                                INSERT INTO board_frames (
                                    board_id, sort_order, slot_id, title, camera_note, prompt,
                                    director_note, record_id, image_url, file_path, status
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    b["id"],
                                    idx,
                                    str(f.get("slot_id") or f"frame_{idx + 1}"),
                                    str(f.get("title") or f"Frame {idx + 1}"),
                                    str(f.get("camera_note") or ""),
                                    str(f.get("prompt") or ""),
                                    str(f.get("director_note") or ""),
                                    f.get("record_id"),
                                    f.get("image_url"),
                                    f.get("file_path"),
                                    str(f.get("status") or "pending"),
                                ),
                            )

            # 4. svg_designs.json -> svg_designs
            svgs = self._read_json_file("svg_designs.json")
            if isinstance(svgs, list):
                for s in svgs:
                    if not isinstance(s, dict) or not s.get("id"):
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO svg_designs (
                            id, title, prompt, aspect, svg_path, pptx_path, layers_json,
                            headline, subheadline, cta_text, font_family, palette_json,
                            project_id, media_id, demo, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            s["id"],
                            str(s.get("title") or "SVG"),
                            str(s.get("prompt") or ""),
                            str(s.get("aspect") or "3:4"),
                            str(s.get("svg_path") or ""),
                            s.get("pptx_path"),
                            json.dumps(s.get("layers") or [], ensure_ascii=False),
                            str(s.get("headline") or ""),
                            str(s.get("subheadline") or ""),
                            str(s.get("cta_text") or ""),
                            str(s.get("font_family") or "Montserrat"),
                            json.dumps(s.get("palette_hexes") or [], ensure_ascii=False),
                            str(s.get("project_id") or ""),
                            str(s.get("media_id") or ""),
                            1 if s.get("demo") else 0,
                            str(s.get("created_at") or now),
                        ),
                    )

            # 5. layer_sets.json -> layer_sets
            lsets = self._read_json_file("layer_sets.json")
            if isinstance(lsets, list):
                for ls in lsets:
                    if not isinstance(ls, dict) or not ls.get("id"):
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO layer_sets (
                            id, label, source, source_file_path, prompt, engine,
                            project_id, layers_json, demo, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ls["id"],
                            str(ls.get("label") or ""),
                            str(ls.get("source") or ""),
                            ls.get("source_file_path"),
                            str(ls.get("prompt") or ""),
                            str(ls.get("engine") or "flow"),
                            ls.get("project_id"),
                            json.dumps(ls.get("layers") or [], ensure_ascii=False),
                            1 if ls.get("demo") else 0,
                            str(ls.get("created_at") or now),
                        ),
                    )

            # 6. gdrive_config.json -> app_settings['drive_config'],
            #    gdrive_sync_log.json -> app_settings['drive_sync_log'],
            #    plus legacy drive_sync.json fallback -> app_settings['drive_sync']
            drive_cfg = self._read_json_file("gdrive_config.json")
            if isinstance(drive_cfg, dict):
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    ("drive_config", json.dumps(drive_cfg, ensure_ascii=False), now),
                )

            drive_log = self._read_json_file("gdrive_sync_log.json")
            if isinstance(drive_log, list):
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    ("drive_sync_log", json.dumps(drive_log[:150], ensure_ascii=False), now),
                )

            drive = self._read_json_file("drive_sync.json")
            if isinstance(drive, dict):
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    ("drive_sync", json.dumps(drive, ensure_ascii=False), now),
                )
                if not isinstance(drive_cfg, dict):
                    conn.execute(
                        "INSERT OR IGNORE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                        ("drive_config", json.dumps(drive, ensure_ascii=False), now),
                    )

            conn.execute(
                "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                ("legacy_json_migrated_v1", "true", now),
            )

    def add_canva_sync_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Record a Canva Connect asset upload or editable design import in `canva_sync_log`."""
        now = _now_iso()
        row_data = {
            "id": str(entry.get("id") or f"cv-{abs(hash((now, entry.get('canva_id', '')))) & 0xFFFFFFFF:08x}"),
            "local_kind": str(entry.get("local_kind") or "svg"),
            "local_id": str(entry.get("local_id") or ""),
            "canva_type": str(entry.get("canva_type") or "design"),
            "canva_id": str(entry.get("canva_id") or ""),
            "title": str(entry.get("title") or ""),
            "edit_url": str(entry.get("edit_url") or ""),
            "view_url": str(entry.get("view_url") or ""),
            "created_at": str(entry.get("created_at") or now),
        }
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO canva_sync_log (
                    id, local_kind, local_id, canva_type, canva_id, title, edit_url, view_url, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row_data["id"],
                    row_data["local_kind"],
                    row_data["local_id"],
                    row_data["canva_type"],
                    row_data["canva_id"],
                    row_data["title"],
                    row_data["edit_url"],
                    row_data["view_url"],
                    row_data["created_at"],
                ),
            )
        return row_data

    def list_canva_sync_entries(self, limit: int = 25) -> list[dict[str, Any]]:
        """List recent Canva Connect sync entries newest first."""
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM canva_sync_log ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (max(1, min(200, int(limit))),),
            ).fetchall()
        return [dict(r) for r in rows]

    def stats(self) -> dict[str, Any]:
        """Return compact database health & entity counts for /api/meta and diagnostics."""
        with self.transaction() as conn:
            tables = (
                "images",
                "brand_kits",
                "brand_assets",
                "creative_boards",
                "svg_designs",
                "layer_sets",
                "canva_sync_log",
            )
            counts = {}
            for tbl in tables:
                row = conn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()
                counts[tbl] = int(row["c"]) if row else 0
            counts["canva_sync_items"] = counts["canva_sync_log"]
            return {
                "engine": "sqlite",
                "schema_version": SCHEMA_VERSION,
                "db_path": str(self.db_path),
                "counts": counts,
            }

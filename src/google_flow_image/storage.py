"""Persistent gallery history, filename helpers, and image inspection."""

from __future__ import annotations

import json
import re
import threading
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image


def slugify_prompt(prompt: str, max_len: int = 42) -> str:
    """Turn a prompt into a clean ASCII filename slug."""
    normalized = unicodedata.normalize("NFKD", prompt).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", normalized.lower()).strip("-")
    if not cleaned:
        cleaned = "flow-image"
    return cleaned[:max_len].rstrip("-") or "flow-image"


def read_image_info(path: Path) -> tuple[int, int, int]:
    """Return (width, height, file_size_bytes) for an image on disk."""
    if not path.exists():
        return (0, 0, 0)
    size = path.stat().st_size
    try:
        with Image.open(path) as img:
            w, h = img.size
            return (int(w), int(h), int(size))
    except Exception:
        return (0, 0, int(size))


@dataclass
class ImageRecord:
    id: str
    media_id: str
    project_id: str
    prompt: str
    model: str
    aspect: str
    scale: str  # "1k", "2k", "4k", "8k"
    file_path: str  # path relative to output_dir
    original_path: str | None = None  # relative to output_dir if kept
    width: int = 0
    height: int = 0
    file_bytes: int = 0
    seed: int | None = None
    route: str | None = None
    visibility: str | None = None
    subject: str | None = None
    category: str | None = None
    style: str | None = None
    demo: bool = False
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ImageRecord":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)


class HistoryStore:
    """SQLite-backed gallery history repository inside output_dir (auto-migrates legacy history.json)."""

    def __init__(self, output_dir: Path) -> None:
        from google_flow_image.db import PfsDatabase

        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db = PfsDatabase.for_dir(self.output_dir)

    @staticmethod
    def _row_to_record(row: Any) -> ImageRecord:
        d = dict(row)
        d["demo"] = bool(d.get("demo"))
        return ImageRecord.from_dict(d)

    def list_records(self) -> list[ImageRecord]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM images ORDER BY created_at DESC, rowid DESC").fetchall()
        return [self._row_to_record(r) for r in rows]

    def add_record(self, record: ImageRecord) -> ImageRecord:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO images (
                    id, prompt, subject, category, style, model, aspect, scale,
                    media_id, project_id, file_path, original_path, width, height,
                    file_bytes, seed, route, visibility, demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.prompt,
                    record.subject,
                    record.category,
                    record.style,
                    record.model,
                    record.aspect,
                    record.scale,
                    record.media_id,
                    record.project_id,
                    record.file_path,
                    record.original_path,
                    int(record.width or 0),
                    int(record.height or 0),
                    int(record.file_bytes or 0),
                    record.seed,
                    record.route,
                    record.visibility or "headless",
                    1 if record.demo else 0,
                    record.created_at,
                ),
            )
        return record

    def get_record(self, record_id: str) -> ImageRecord | None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM images WHERE id = ? OR media_id = ? LIMIT 1",
                (record_id, record_id),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def update_record(self, record_id: str, **updates: Any) -> ImageRecord | None:
        existing = self.get_record(record_id)
        if existing is None:
            return None
        merged = existing.to_dict()
        merged.update(updates)
        updated = ImageRecord.from_dict(merged)
        self.add_record(updated)
        return updated

    def delete_record(self, record_id: str, delete_files: bool = True) -> bool:
        existing = self.get_record(record_id)
        if existing is None:
            return False
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM images WHERE id = ?", (existing.id,))

        if delete_files:
            for rel in (existing.file_path, existing.original_path):
                if rel:
                    p = self.resolve_safe_path(rel)
                    if p and p.exists() and p.is_file():
                        p.unlink(missing_ok=True)
        return True

    def resolve_safe_path(self, relative_path: str) -> Path | None:
        """Resolve a path relative to output_dir and guard against path traversal."""
        candidate = (self.output_dir / relative_path).resolve()
        try:
            candidate.relative_to(self.output_dir)
        except ValueError:
            return None
        return candidate

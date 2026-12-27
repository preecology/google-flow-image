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
    """Thread-safe JSON history store for generated images inside output_dir."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.output_dir / "history.json"
        self._lock = threading.Lock()

    def _load_locked(self) -> list[dict[str, Any]]:
        if not self.history_file.exists():
            return []
        try:
            raw = json.loads(self.history_file.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
        return []

    def _save_locked(self, items: list[dict[str, Any]]) -> None:
        tmp = self.history_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.history_file)

    def list_records(self) -> list[ImageRecord]:
        with self._lock:
            items = self._load_locked()
        records: list[ImageRecord] = []
        for item in items:
            try:
                rec = ImageRecord.from_dict(item)
                records.append(rec)
            except Exception:
                continue
        return records

    def add_record(self, record: ImageRecord) -> ImageRecord:
        with self._lock:
            items = self._load_locked()
            items.insert(0, record.to_dict())
            self._save_locked(items)
        return record

    def get_record(self, record_id: str) -> ImageRecord | None:
        for rec in self.list_records():
            if rec.id == record_id or rec.media_id == record_id:
                return rec
        return None

    def update_record(self, record_id: str, **updates: Any) -> ImageRecord | None:
        with self._lock:
            items = self._load_locked()
            updated_obj: ImageRecord | None = None
            for idx, item in enumerate(items):
                if item.get("id") == record_id or item.get("media_id") == record_id:
                    item.update(updates)
                    items[idx] = item
                    updated_obj = ImageRecord.from_dict(item)
                    break
            if updated_obj is not None:
                self._save_locked(items)
            return updated_obj

    def delete_record(self, record_id: str, delete_files: bool = True) -> bool:
        with self._lock:
            items = self._load_locked()
            removed: dict[str, Any] | None = None
            remaining: list[dict[str, Any]] = []
            for item in items:
                if removed is None and (item.get("id") == record_id or item.get("media_id") == record_id):
                    removed = item
                else:
                    remaining.append(item)
            if removed is None:
                return False
            self._save_locked(remaining)

        if delete_files:
            for key in ("file_path", "original_path"):
                rel = removed.get(key)
                if rel:
                    p = (self.output_dir / rel).resolve()
                    try:
                        p.relative_to(self.output_dir)
                        if p.exists() and p.is_file():
                            p.unlink()
                    except Exception:
                        pass
        return True

    def resolve_safe_path(self, relative_path: str) -> Path | None:
        """Resolve a path relative to output_dir and guard against path traversal."""
        candidate = (self.output_dir / relative_path).resolve()
        try:
            candidate.relative_to(self.output_dir)
        except ValueError:
            return None
        return candidate

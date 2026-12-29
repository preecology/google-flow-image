"""Personal Google Drive sync engine for PFS (macOS & Windows Drive for Desktop, gdrive CLI, or OAuth API)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google_flow_image.db import PfsDatabase
from google_flow_image.platform_os import (
    discover_windows_drive_mounts,
    get_os_family,
    windows_no_window_creationflags,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _no_window_kwargs() -> dict[str, Any]:
    flags = windows_no_window_creationflags()
    return {"creationflags": flags} if flags else {}


@dataclass
class DriveConfig:
    auto_sync: bool = False
    folder_name: str = "PFS"
    custom_mount_path: str = ""
    preferred_mode: str = "auto"  # auto | desktop_sync | gdrive_cli | oauth_api
    synced_count: int = 0
    last_sync_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DriveConfig":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


def discover_macos_drive_mounts(home: Path | None = None) -> list[dict[str, str]]:
    """Detect Google Drive for Desktop synced folders on macOS (CloudStorage or Volumes)."""
    home_dir = (home or Path.home()).expanduser()
    mounts: list[dict[str, str]] = []

    cloud_storage = home_dir / "Library" / "CloudStorage"
    if cloud_storage.exists() and cloud_storage.is_dir():
        for entry in sorted(cloud_storage.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name.startswith("GoogleDrive-"):
                email = entry.name.removeprefix("GoogleDrive-")
                my_drive = entry / "My Drive"
                target = my_drive if my_drive.exists() else entry
                mounts.append(
                    {
                        "label": f"Google Drive ({email})",
                        "email": email,
                        "path": str(target.resolve()),
                    }
                )

    # Legacy macOS /Volumes/GoogleDrive/My Drive
    legacy = Path("/Volumes/GoogleDrive/My Drive")
    if legacy.exists() and legacy.is_dir():
        mounts.append(
            {
                "label": "Google Drive (/Volumes/GoogleDrive)",
                "email": "",
                "path": str(legacy.resolve()),
            }
        )

    return mounts


def _check_gdrive_cli_logged_in() -> tuple[bool, str | None]:
    """Return (available, path) if the `gdrive` CLI is on PATH and authenticated."""
    gbin = shutil.which("gdrive")
    if not gbin:
        return (False, None)
    try:
        proc = subprocess.run(
            [gbin, "auth", "status"],
            capture_output=True,
            text=True,
            timeout=6,
            **_no_window_kwargs(),
        )
        out = (proc.stdout + proc.stderr).lower()
        if proc.returncode == 0 and "logged in" in out:
            return (True, gbin)
    except Exception:
        pass
    return (False, gbin)


class DriveSyncManager:
    """Manages configuration, auto-detection, and uploading/syncing assets to personal Google Drive."""

    _CONFIG_KEY = "drive_config"
    _LOG_KEY = "drive_sync_log"

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db = PfsDatabase.for_dir(self.output_dir)
        self._lock = threading.Lock()
        self._folder_cache: dict[str, str] = {}

    def get_config(self) -> DriveConfig:
        raw = self.db.get_setting(self._CONFIG_KEY)
        if isinstance(raw, dict):
            try:
                return DriveConfig.from_dict(raw)
            except Exception:
                return DriveConfig()
        return DriveConfig()

    def save_config(self, cfg: DriveConfig) -> DriveConfig:
        self.db.set_setting(self._CONFIG_KEY, cfg.to_dict())
        return cfg

    def _record_sync(self, entry: dict[str, Any]) -> None:
        now = _now_iso()
        with self._lock:
            with self.db.transaction() as conn:
                log_row = conn.execute(
                    "SELECT value_json FROM app_settings WHERE key = ?",
                    (self._LOG_KEY,),
                ).fetchone()
                items: list[dict[str, Any]] = []
                if log_row:
                    try:
                        raw_log = json.loads(log_row["value_json"])
                        if isinstance(raw_log, list):
                            items = raw_log
                    except Exception:
                        items = []
                items.insert(0, entry)
                items = items[:150]
                conn.execute(
                    "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (self._LOG_KEY, json.dumps(items, ensure_ascii=False), now),
                )

                cfg_row = conn.execute(
                    "SELECT value_json FROM app_settings WHERE key = ?",
                    (self._CONFIG_KEY,),
                ).fetchone()
                cfg_data: dict[str, Any] = {}
                if cfg_row:
                    try:
                        raw_cfg = json.loads(cfg_row["value_json"])
                        if isinstance(raw_cfg, dict):
                            cfg_data = raw_cfg
                    except Exception:
                        cfg_data = {}
                cfg = DriveConfig.from_dict(cfg_data)
                cfg.synced_count += 1
                cfg.last_sync_at = now
                conn.execute(
                    "INSERT OR REPLACE INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (self._CONFIG_KEY, json.dumps(cfg.to_dict(), ensure_ascii=False), now),
                )

    def recent_syncs(self, limit: int = 20) -> list[dict[str, Any]]:
        raw = self.db.get_setting(self._LOG_KEY, [])
        return raw[:limit] if isinstance(raw, list) else []

    def get_status(self) -> dict[str, Any]:
        cfg = self.get_config()
        os_family = get_os_family()
        mounts = list(discover_macos_drive_mounts())
        if os_family == "windows":
            seen_paths = {m.get("path") for m in mounts}
            for wm in discover_windows_drive_mounts():
                if wm.get("path") not in seen_paths:
                    mounts.append(wm)
                    seen_paths.add(wm.get("path"))

        # Resolve active desktop mount if custom path or discovered mount exists
        active_mount: dict[str, str] | None = None
        if cfg.custom_mount_path:
            p = Path(cfg.custom_mount_path).expanduser()
            if p.exists() and p.is_dir():
                active_mount = {"label": "Thư mục Google Drive tùy chọn", "email": "", "path": str(p.resolve())}
        if active_mount is None and mounts:
            active_mount = mounts[0]

        cli_ok, cli_path = _check_gdrive_cli_logged_in()

        mode = "not_configured"
        connected = False
        account = ""
        target_display = ""
        hint = ""

        if cfg.preferred_mode in ("auto", "desktop_sync") and active_mount is not None:
            mode = "desktop_sync"
            connected = True
            account = active_mount.get("email") or active_mount.get("label") or "Google Drive Desktop"
            target_display = str(Path(active_mount["path"]) / (cfg.folder_name or "PFS"))
        elif cfg.preferred_mode in ("auto", "gdrive_cli") and cli_ok:
            mode = "gdrive_cli"
            connected = True
            account = "Google Drive API (đã đăng nhập)"
            target_display = f"My Drive/{cfg.folder_name or 'PFS'}"
        elif active_mount is not None:
            mode = "desktop_sync"
            connected = True
            account = active_mount.get("email") or active_mount.get("label")
            target_display = str(Path(active_mount["path"]) / (cfg.folder_name or "PFS"))
        else:
            platform_hint = "trên Windows (ổ G:\\My Drive)" if os_family == "windows" else "trên Mac"
            hint = (
                f"Cài Google Drive for Desktop {platform_hint} (đăng nhập bằng tài khoản Google của bạn — ứng dụng sẽ tự nhận ngay thư mục My Drive), "
                "hoặc chọn một thư mục đồng bộ Google Drive thủ công bên dưới."
            )

        return {
            "connected": connected,
            "mode": mode,
            "account": account,
            "target_display": target_display,
            "available_mounts": mounts,
            "gdrive_cli_available": cli_ok,
            "gdrive_cli_path": cli_path,
            "config": cfg.to_dict(),
            "hint": hint,
            "recent_syncs": self.recent_syncs(limit=10),
        }

    def _ensure_cli_folder(self, gbin: str, parts: list[str]) -> str:
        """Ensure nested folder path exists in Google Drive via `gdrive` CLI and return leaf folder ID."""
        parent_id: str | None = None
        cache_key = ""
        for part in parts:
            cache_key = f"{cache_key}/{part}"
            if cache_key in self._folder_cache:
                parent_id = self._folder_cache[cache_key]
                continue
            search_cmd = [gbin, "readonly", "search", "--name-exact", part, "--type", "folder", "--json"]
            if parent_id:
                search_cmd.extend(["--parent-id", parent_id])
            found_id: str | None = None
            try:
                proc = subprocess.run(search_cmd, capture_output=True, text=True, timeout=20, **_no_window_kwargs())
                if proc.returncode == 0 and proc.stdout.strip():
                    data = json.loads(proc.stdout)
                    items = data.get("files", data) if isinstance(data, dict) else data
                    if isinstance(items, list) and items:
                        found_id = items[0].get("id")
            except Exception:
                pass

            if not found_id:
                mk_cmd = [gbin, "mutate", "mkdir", part, "--json"]
                if parent_id:
                    mk_cmd.extend(["--parent", parent_id])
                proc = subprocess.run(mk_cmd, capture_output=True, text=True, timeout=20, **_no_window_kwargs())
                if proc.returncode != 0:
                    raise RuntimeError(proc.stderr.strip() or f"Không tạo được thư mục Drive '{part}'.")
                mk_data = json.loads(proc.stdout)
                found_id = mk_data.get("id") or mk_data.get("fileId")

            if not found_id:
                raise RuntimeError(f"Không lấy được ID thư mục Drive cho '{part}'.")
            self._folder_cache[cache_key] = found_id
            parent_id = found_id

        assert parent_id is not None
        return parent_id

    def sync_file(self, local_path: Path, *, subfolder: str = "Images", filename: str | None = None) -> dict[str, Any]:
        """Save/sync a single local file into the user's personal Google Drive under `<folder_name>/<subfolder>`."""
        local_path = local_path.resolve()
        if not local_path.exists() or not local_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp cục bộ: {local_path}")

        status = self.get_status()
        if not status["connected"]:
            raise RuntimeError(
                "Chưa kết nối thư mục Google Drive cá nhân. "
                "Vào ⚙ Cài đặt → Google Drive cá nhân để chọn thư mục My Drive hoặc cài Google Drive for Desktop."
            )

        cfg = self.get_config()
        root_folder = (cfg.folder_name or "PFS").strip() or "PFS"
        dest_name = filename or local_path.name
        clean_sub = [p for p in subfolder.replace("\\", "/").split("/") if p and p not in (".", "..")]

        if status["mode"] == "desktop_sync":
            base = Path(status["target_display"])
            target_dir = base.joinpath(*clean_sub)
            target_dir.mkdir(parents=True, exist_ok=True)
            dest = target_dir / dest_name
            shutil.copy2(local_path, dest)
            entry = {
                "filename": dest_name,
                "subfolder": "/".join(clean_sub),
                "mode": "desktop_sync",
                "destination": str(dest),
                "synced_at": _now_iso(),
            }
            self._record_sync(entry)
            return entry

        if status["mode"] == "gdrive_cli":
            gbin = status["gdrive_cli_path"] or "gdrive"
            folder_id = self._ensure_cli_folder(gbin, [root_folder, *clean_sub])
            up_cmd = [gbin, "mutate", "upload", str(local_path), "--parent", folder_id, "--json"]
            proc = subprocess.run(up_cmd, capture_output=True, text=True, timeout=120, **_no_window_kwargs())
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or "Lỗi tải tệp lên Google Drive.")
            up_data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
            file_id = up_data.get("id") or up_data.get("fileId") or ""
            web_url = f"https://drive.google.com/file/d/{file_id}/view" if file_id else ""
            entry = {
                "filename": dest_name,
                "subfolder": "/".join(clean_sub),
                "mode": "gdrive_cli",
                "file_id": file_id,
                "web_url": web_url,
                "destination": f"My Drive/{root_folder}/{'/'.join(clean_sub)}/{dest_name}",
                "synced_at": _now_iso(),
            }
            self._record_sync(entry)
            return entry

        raise RuntimeError("Chế độ Google Drive không khả dụng.")

    def sync_brand_kit(self, kit_dict: dict[str, Any]) -> dict[str, Any]:
        """Export a complete Canva-style Brand Kit (JSON + logos + photos + graphics) to personal Google Drive."""
        safe_name = re.sub(r"[^a-zA-Z0-9\u00C0-\u024F\u1E00-\u1EFF _-]+", "", kit_dict.get("name") or "Brand Kit").strip() or "Brand Kit"
        base_sub = f"Brand Kits/{safe_name}"

        # Write clean portable brand-kit.json snapshot
        tmp_dir = self.output_dir / ".staging" / "drive_export"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        kit_json_path = tmp_dir / "brand-kit.json"
        kit_json_path.write_text(json.dumps(kit_dict, indent=2, ensure_ascii=False), encoding="utf-8")

        synced_files = [self.sync_file(kit_json_path, subfolder=base_sub, filename="brand-kit.json")]
        for asset in kit_dict.get("assets") or []:
            rel = asset.get("file_path")
            if not rel:
                continue
            p = (self.output_dir / rel).resolve()
            try:
                p.relative_to(self.output_dir)
            except ValueError:
                continue
            if p.exists() and p.is_file():
                role = asset.get("role") or "assets"
                bucket = "Logos" if role == "logo" else ("Graphics" if role in ("graphic", "icon", "texture") else "Photos")
                synced_files.append(self.sync_file(p, subfolder=f"{base_sub}/{bucket}", filename=p.name))

        return {
            "brand_name": safe_name,
            "files_synced": len(synced_files),
            "folder": base_sub,
            "items": synced_files,
        }

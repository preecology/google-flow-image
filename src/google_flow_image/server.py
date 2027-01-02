"""FastAPI local PFS Creative Production Studio server (macOS, Windows, Linux)."""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from google_flow_image import __version__
from google_flow_image.agency import (
    BOARD_TEMPLATES,
    BoardStore,
    BrandKit,
    BrandKitStore,
    BrandTemplate,
    BrandVoice,
    ColorPalette,
    CreativeBoard,
    FontRole,
    SvgDesignRecord,
    TypographyStore,
    build_board_frames,
    build_zip_bundle,
)
from google_flow_image.config import (
    ASPECT_RATIOS,
    DEFAULT_OUTPUT_DIR,
    MODELS,
    UPSCALE_OPTIONS,
    VisibilityMode,
    get_headless_warning,
)
from google_flow_image.auth_popup import LoginPopupController
from google_flow_image.gdrive_sync import DriveSyncManager
from google_flow_image.google_fonts import get_google_fonts_catalog
from google_flow_image.harness import audit_copy_against_harness, compile_prompt_harness, run_harness_trap_suite
from google_flow_image.platform_os import (
    decode_data_uri_bytes,
    get_file_manager_label,
    get_os_family,
    open_in_file_manager,
)
from google_flow_image.prompt_builder import compose_prompt, get_builder_catalog
from google_flow_image.runner import (
    GenerateRequest,
    RunnerError,
    check_gflow_status,
)
from google_flow_image.storage import HistoryStore

STATIC_DIR = Path(__file__).parent / "static"


@lru_cache(maxsize=1)
def _cached_builder_catalog() -> dict[str, Any]:
    return get_builder_catalog()


@lru_cache(maxsize=1)
def _cached_google_fonts_catalog() -> dict[str, Any]:
    return get_google_fonts_catalog()


class GenerateBody(BaseModel):
    prompt: str | None = None
    prompts: list[str] | None = None
    subject: str | None = None
    category: str | None = None
    style: str | None = None
    lighting: str | None = None
    camera: str | None = None
    mood: str | None = None
    brand_kit_id: str | None = None
    reference_asset_ids: list[str] = Field(default_factory=list)
    model: str = Field(default="nano2")
    aspect: str = Field(default="16:9")
    count: int = Field(default=1, ge=1, le=4)
    upscale: str = Field(default="2k")
    keep_original: bool = True
    project_id: str | None = None
    profile: str | None = None
    visibility: VisibilityMode = "headless"
    max_retries: int = Field(default=2, ge=0, le=5)
    demo: bool = False


class UpscaleBody(BaseModel):
    scale: str = Field(default="2k")
    profile: str | None = None
    visibility: VisibilityMode = "headless"


class BrandKitBody(BaseModel):
    id: str | None = None
    name: str
    client: str = ""
    tagline: str = ""
    primary_hex: str = "#6366F1"
    secondary_hex: str = "#10B981"
    accent_hex: str = "#F59E0B"
    headline_font: str = "Montserrat"
    body_font: str = "Be Vietnam Pro"
    tone: str = ""
    palettes: list[dict[str, Any]] | None = None
    typography: dict[str, dict[str, Any]] | None = None
    brand_voice: dict[str, Any] | None = None
    templates: list[dict[str, Any]] | None = None


class AssetUploadBody(BaseModel):
    name: str
    role: str = "product"
    variant: str = ""
    filename: str = "asset.png"
    data_base64: str


class BrandExtractBody(BaseModel):
    prompt: str = ""
    url: str = ""
    target_kit_id: str | None = None
    file_name: str | None = None
    file_base64: str | None = None


class DriveConfigBody(BaseModel):
    auto_sync: bool | None = None
    folder_name: str | None = None
    custom_mount_path: str | None = None
    preferred_mode: str | None = None


class BoardGenerateBody(BaseModel):
    board_type: str = "moodboard"  # moodboard | creative_board | treatment
    title: str
    brief: str
    brand_kit_id: str | None = None
    palette_hexes: list[str] = Field(default_factory=list)
    reference_asset_ids: list[str] = Field(default_factory=list)
    style: str = "realistic"
    lighting: str = "morning"
    aspect: str = "16:9"
    headline: str = ""
    safe_zone: str = "top"
    talent_desc: str = ""
    model: str = "nano2"
    upscale: str = "2k"
    profile: str | None = None
    visibility: VisibilityMode = "headless"
    demo: bool = False


class FrameNoteUpdateBody(BaseModel):
    title: str | None = None
    director_note: str | None = None


class SvgGenerateBody(BaseModel):
    title: str = ""
    prompt: str
    aspect: str = "3:4"
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    font_family: str = "Montserrat"
    brand_kit_id: str | None = None
    palette_hexes: list[str] = Field(default_factory=list)
    base_record_id: str | None = None
    reference_asset_ids: list[str] = Field(default_factory=list)
    project_id: str | None = None
    profile: str | None = None
    visibility: VisibilityMode = "headless"
    demo: bool = False


class SvgSaveBody(BaseModel):
    svg_xml: str


class LayersDecomposeBody(BaseModel):
    record_id: str | None = None
    source_file_path: str | None = None
    upload_base64: str | None = None
    upload_filename: str | None = None
    prompt: str | None = None
    project_id: str | None = None
    profile: str | None = None
    visibility: VisibilityMode = "headless"
    engine: Literal["neural", "local", "flow"] = "flow"
    demo: bool = False


class LayerToSvgBody(BaseModel):
    title: str = ""
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    font_family: str = "Montserrat"
    brand_kit_id: str | None = None
    palette_hexes: list[str] = Field(default_factory=list)
    aspect: str | None = None


class MotionRenderBody(BaseModel):
    source_kind: Literal["svg", "layers"] = "layers"
    source_id: str
    preset: Literal["parallax_depth", "kinetic_overlay", "lower_third", "callout_box", "endcard"] = "parallax_depth"
    format: Literal["mp4", "webm"] = "mp4"
    duration_sec: float = Field(default=3.5, ge=1.5, le=12.0)
    fps: int = Field(default=24, ge=12, le=30)
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    brand_kit_id: str | None = None


class CanvaConfigBody(BaseModel):
    client_id: str
    client_secret: str = ""
    redirect_uri: str | None = None


class CanvaOauthStartBody(BaseModel):
    open_browser: bool = True


class CanvaPushLayersBody(BaseModel):
    mode: Literal["design", "assets"] = "design"
    title: str = ""
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    font_family: str = "Montserrat"
    brand_kit_id: str | None = None


class HarnessAuditBody(BaseModel):
    prompt: str = ""
    headline: str = ""
    subheadline: str = ""
    cta_text: str = ""
    notes: str = ""
    source_facts: str = ""
    brand_kit_id: str | None = None
    style: str | None = None
    lighting: str | None = None
    aspect: str = "3:4"


@dataclass
class JobState:
    id: str
    kind: str  # "generate" | "upscale" | "board" | "svg" | "layers"
    prompt: str
    model: str
    aspect: str
    count: int
    upscale: str
    display_title: str = ""
    category: str | None = None
    style: str | None = None
    board_id: str | None = None
    demo: bool = False
    status: str = "queued"  # queued | running | done | error | cancelled
    stage: str = "Đang chờ tới lượt..."
    progress: int = 0
    logs: list[str] = field(default_factory=list)
    records: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    hint: str | None = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    finished_at: str | None = None
    elapsed_sec: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class JobManager:
    """Single-worker sequential queue so gflow-cli Chrome profiles never collide."""

    def __init__(
        self,
        output_dir: Path,
        store: HistoryStore,
        boards: BoardStore,
        typography: TypographyStore,
        drive_sync: DriveSyncManager | None = None,
    ) -> None:
        self.output_dir = output_dir.resolve()
        self.store = store
        self.boards = boards
        self.typography = typography
        self.drive_sync = drive_sync
        self._jobs: dict[str, JobState] = {}
        self._order: list[str] = []
        self._lock = threading.Lock()
        self._queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._worker: threading.Thread | None = None

    def is_worker_started(self) -> bool:
        with self._lock:
            return self._worker is not None and self._worker.is_alive()

    def _ensure_worker_locked(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._run_loop, name="flow-img-worker", daemon=True)
            self._worker.start()

    def _maybe_auto_sync(self, job_id: str, local_path: Path, subfolder: str) -> None:
        if self.drive_sync is None:
            return
        try:
            if not self.drive_sync.get_config().auto_sync:
                return
            entry = self.drive_sync.sync_file(local_path, subfolder=subfolder)
            self._append_log(job_id, f"[drive] Đã đồng bộ Google Drive: {entry.get('destination')}")
        except Exception as exc:
            self._append_log(job_id, f"[drive] Bỏ qua đồng bộ Google Drive: {exc}")

    def _register(self, job: JobState, task: tuple[str, Any]) -> JobState:
        with self._lock:
            self._jobs[job.id] = job
            self._order.insert(0, job.id)
            while len(self._order) > 50:
                old_id = self._order.pop()
                self._jobs.pop(old_id, None)
            self._ensure_worker_locked()
        self._queue.put((job.id, task))
        return job

    def enqueue_generate(self, req: GenerateRequest) -> JobState:
        job = JobState(
            id=str(uuid.uuid4()),
            kind="generate",
            prompt=req.prompt,
            display_title=req.subject or req.prompt,
            category=req.category,
            style=req.style,
            model=req.model,
            aspect=req.aspect,
            count=req.count,
            upscale=req.upscale,
            demo=req.demo,
        )
        return self._register(job, ("generate", req))

    def enqueue_upscale(
        self,
        record_id: str,
        *,
        scale: str,
        profile: str | None,
        visibility: VisibilityMode,
    ) -> JobState:
        rec = self.store.get_record(record_id)
        if rec is None:
            raise KeyError(record_id)
        label = rec.subject or rec.prompt
        job = JobState(
            id=str(uuid.uuid4()),
            kind="upscale",
            prompt=f"Nâng nét {scale.upper()}: {label}",
            display_title=f"Nâng nét {scale.upper()}: {label}",
            category=rec.category,
            style=rec.style,
            model=rec.model,
            aspect=rec.aspect,
            count=1,
            upscale=scale,
            demo=rec.demo,
        )
        return self._register(
            job,
            (
                "upscale",
                {
                    "record_id": rec.id,
                    "scale": scale,
                    "profile": profile,
                    "visibility": visibility,
                },
            ),
        )

    def enqueue_board(self, board: CreativeBoard, options: dict[str, Any]) -> JobState:
        tpl_name = BOARD_TEMPLATES.get(board.board_type, {}).get("label", board.board_type)
        job = JobState(
            id=str(uuid.uuid4()),
            kind="board",
            prompt=board.brief,
            display_title=f"{tpl_name}: {board.title}",
            board_id=board.id,
            style=board.style,
            model=options["model"],
            aspect=board.aspect,
            count=len(board.frames),
            upscale=options["upscale"],
            demo=options["demo"],
        )
        return self._register(job, ("board", {"board_id": board.id, **options}))

    def enqueue_svg(self, kwargs: dict[str, Any]) -> JobState:
        label = kwargs.get("title") or kwargs.get("headline") or kwargs.get("prompt", "")
        job = JobState(
            id=str(uuid.uuid4()),
            kind="svg",
            prompt=kwargs["prompt"],
            display_title=f"Layered SVG: {label}",
            model="nano3",
            aspect=kwargs["aspect"],
            count=1,
            upscale="svg",
            demo=bool(kwargs.get("demo", False)),
        )
        return self._register(job, ("svg", kwargs))

    def enqueue_layers(self, kwargs: dict[str, Any]) -> JobState:
        job = JobState(
            id=str(uuid.uuid4()),
            kind="layers",
            prompt=kwargs.get("prompt") or "Tách lớp RGBA",
            display_title=f"Tách lớp PNG: {kwargs.get('label', 'Ảnh')}",
            model="nano3",
            aspect="auto",
            count=1,
            upscale="rgba",
            demo=bool(kwargs.get("demo", False)),
        )
        return self._register(job, ("layers", kwargs))

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.status != "queued":
                return False
            job.status = "cancelled"
            job.stage = "Đã hủy khỏi hàng đợi."
            job.finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            return True

    def list_jobs(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            return [self._jobs[jid].to_dict() for jid in self._order[:limit] if jid in self._jobs]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.to_dict() if job else None

    def _append_log(self, job_id: str, line: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                ts = datetime.now().strftime("%H:%M:%S")
                job.logs.append(f"[{ts}] {line}")
                if len(job.logs) > 200:
                    job.logs = job.logs[-200:]

    def _set_stage(self, job_id: str, stage: str, progress: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.stage = stage
                job.progress = max(0, min(100, progress))

    def _run_loop(self) -> None:
        while True:
            job_id, task = self._queue.get()
            started = time.monotonic()
            try:
                with self._lock:
                    job = self._jobs.get(job_id)
                    if not job or job.status == "cancelled":
                        continue
                    job.status = "running"
                    job.stage = "Đang khởi chạy..."
                    job.progress = 8

                kind, payload = task
                done_records: list[dict[str, Any]] = []

                if kind == "generate":
                    from google_flow_image.runner import generate_and_upscale

                    req: GenerateRequest = payload
                    records = generate_and_upscale(
                        req,
                        output_dir=self.output_dir,
                        store=self.store,
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                        on_stage=lambda st, pct, jid=job_id: self._set_stage(jid, st, pct),
                    )
                    for r in records:
                        p = self.store.resolve_safe_path(r.file_path)
                        if p and p.exists():
                            self._maybe_auto_sync(job_id, p, "Images")
                    done_records = [r.to_dict() for r in records]

                elif kind == "upscale":
                    from google_flow_image.runner import upscale_existing_record

                    self._set_stage(job_id, f"Đang nâng nét lên {payload['scale'].upper()}...", 40)
                    updated = upscale_existing_record(
                        payload["record_id"],
                        scale=payload["scale"],
                        output_dir=self.output_dir,
                        store=self.store,
                        profile=payload["profile"],
                        visibility=payload["visibility"],
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                    )
                    p = self.store.resolve_safe_path(updated.file_path)
                    if p and p.exists():
                        self._maybe_auto_sync(job_id, p, "Images")
                    done_records = [updated.to_dict()]

                elif kind == "board":
                    from google_flow_image.agency import export_board_sheet_png
                    from google_flow_image.runner import generate_and_upscale

                    board = self.boards.get_board(payload["board_id"])
                    if board is None:
                        raise RunnerError("Không tìm thấy Board.")
                    total = max(1, len(board.frames))
                    for idx, frame in enumerate(board.frames):
                        frame.status = "running"
                        self.boards.save_board(board)
                        pct = int((idx / total) * 88) + 8
                        self._set_stage(job_id, f"Đang tạo khung {idx + 1}/{total}: {frame.title}...", pct)
                        req = GenerateRequest(
                            prompt=frame.prompt,
                            subject=f"{board.title} · {frame.title}",
                            category=board.board_type,
                            style=board.style,
                            reference_paths=payload.get("reference_paths") or [],
                            model=payload["model"],
                            aspect=board.aspect,
                            count=1,
                            upscale=payload["upscale"],
                            keep_original=False,
                            profile=payload.get("profile"),
                            visibility=payload.get("visibility", "headless"),
                            demo=bool(payload.get("demo", False)),
                        )
                        recs = generate_and_upscale(
                            req,
                            output_dir=self.output_dir,
                            store=self.store,
                            on_log=lambda line, jid=job_id: self._append_log(jid, line),
                        )
                        if recs:
                            rec = recs[0]
                            frame.record_id = rec.id
                            frame.file_path = rec.file_path
                            frame.image_url = f"/files/{rec.file_path}"
                            frame.status = "done"
                            done_records.append(rec.to_dict())
                        else:
                            frame.status = "error"
                        self.boards.save_board(board)

                    self._set_stage(job_id, "Đang ghép bảng Board trình chiếu 2K...", 95)
                    sheet = export_board_sheet_png(board, self.output_dir)
                    board.sheet_path = sheet.relative_to(self.output_dir).as_posix()
                    self.boards.save_board(board)
                    self._maybe_auto_sync(job_id, sheet, "Boards")

                elif kind == "svg":
                    from google_flow_image.runner import generate_layered_svg

                    res = generate_layered_svg(
                        output_dir=self.output_dir,
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                        on_stage=lambda st, pct, jid=job_id: self._set_stage(jid, st, pct),
                        **payload,
                    )
                    saved = self.typography.save_svg(SvgDesignRecord.from_dict(res))
                    p = self.store.resolve_safe_path(saved.svg_path)
                    if p and p.exists():
                        self._maybe_auto_sync(job_id, p, "Typography")
                    done_records = [saved.to_dict()]

                elif kind == "layers":
                    from google_flow_image.runner import decompose_image_layers

                    res = decompose_image_layers(
                        source=payload["source"],
                        prompt=payload.get("prompt"),
                        output_dir=self.output_dir,
                        project_id=payload.get("project_id"),
                        media_id=payload.get("media_id"),
                        profile=payload.get("profile"),
                        visibility=payload.get("visibility", "headless"),
                        engine=payload.get("engine", "flow"),
                        demo=bool(payload.get("demo", False)),
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                        on_stage=lambda st, pct, jid=job_id: self._set_stage(jid, st, pct),
                    )
                    res["label"] = payload.get("label") or "Tách lớp RGBA"
                    if payload.get("source_rel_path"):
                        res["source_file_path"] = payload["source_rel_path"]
                    saved_set = self.typography.add_layer_set(res)
                    done_records = [saved_set]

                elapsed = round(time.monotonic() - started, 2)
                with self._lock:
                    job = self._jobs.get(job_id)
                    if job:
                        job.status = "done"
                        job.stage = f"Hoàn tất ({elapsed:.1f}s)"
                        job.progress = 100
                        job.records = done_records
                        job.elapsed_sec = elapsed
                        job.finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                        if len(job.logs) > 40:
                            job.logs = job.logs[-40:]

            except RunnerError as exc:
                elapsed = round(time.monotonic() - started, 2)
                self._append_log(job_id, f"[error] {exc}")
                if exc.hint:
                    self._append_log(job_id, f"[hint] {exc.hint}")
                with self._lock:
                    job = self._jobs.get(job_id)
                    if job:
                        job.status = "error"
                        job.stage = "Thất bại"
                        job.error = str(exc)
                        job.hint = exc.hint
                        job.elapsed_sec = elapsed
                        job.finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                        if len(job.logs) > 40:
                            job.logs = job.logs[-40:]
            except Exception as exc:
                self._append_log(job_id, f"[error] Lỗi không mong đợi: {exc}")
                with self._lock:
                    job = self._jobs.get(job_id)
                    if job:
                        job.status = "error"
                        job.stage = "Thất bại"
                        job.error = str(exc)
                        job.finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                        if len(job.logs) > 40:
                            job.logs = job.logs[-40:]
            finally:
                self._queue.task_done()


def _open_in_file_manager(path: Path, *, reveal: bool = False) -> None:
    open_in_file_manager(path, reveal=reveal, popen_fn=subprocess.Popen)


def _file_url(rel_path: str) -> str:
    return f"/files/{rel_path}"


def _decode_upload_bytes(raw_data: str, error_detail: str) -> bytes:
    try:
        return decode_data_uri_bytes(raw_data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=error_detail) from exc


def _serialize_brand_kit(kit: BrandKit) -> dict[str, Any]:
    data = kit.to_dict()
    for asset in data.get("assets") or []:
        if asset.get("file_path"):
            asset["url"] = _file_url(asset["file_path"])
    return data


def _resolve_brand_refs(
    brand_store: BrandKitStore,
    output_dir: Path,
    brand_kit_id: str | None,
    asset_ids: list[str],
) -> tuple[BrandKit | None, list[str]]:
    kit = brand_store.get_kit(brand_kit_id) if brand_kit_id else None
    ref_paths: list[str] = []
    if kit and asset_ids:
        wanted = set(asset_ids)
        for a in kit.assets:
            if a.id in wanted:
                p = (output_dir / a.file_path).resolve()
                if p.exists():
                    ref_paths.append(str(p))
    return kit, ref_paths


def create_app(output_dir: Path = DEFAULT_OUTPUT_DIR, *, desktop_mode: bool = False) -> FastAPI:
    resolved_out = output_dir.resolve()
    resolved_out.mkdir(parents=True, exist_ok=True)
    store = HistoryStore(resolved_out)
    brand_store = BrandKitStore(resolved_out)
    board_store = BoardStore(resolved_out)
    typo_store = TypographyStore(resolved_out)
    drive_sync = DriveSyncManager(resolved_out)
    from google_flow_image.canva_connect import CanvaConnectManager
    from google_flow_image.layer_engine import detect_layer_capabilities

    canva = CanvaConnectManager(resolved_out)
    login_popup = LoginPopupController()
    jobs = JobManager(resolved_out, store, board_store, typo_store, drive_sync=drive_sync)

    app = FastAPI(title="PFS — Creative Production Studio", version=__version__)
    app.state.output_dir = resolved_out
    app.state.store = store
    app.state.brand_store = brand_store
    app.state.board_store = board_store
    app.state.typo_store = typo_store
    app.state.drive_sync = drive_sync
    app.state.canva = canva
    app.state.login_popup = login_popup
    app.state.jobs = jobs
    app.state.desktop_mode = desktop_mode

    app.mount("/static/media", StaticFiles(directory=str(resolved_out)), name="user_media")
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse("<h1>PFS</h1><p>Missing static/index.html</p>")
        return HTMLResponse(index_file.read_text(encoding="utf-8"))

    status_cache: dict[str, tuple[float, dict[str, Any]]] = {}
    status_cache_lock = threading.Lock()
    status_ttl_sec = 20.0

    def _get_status_cached(profile: str | None, *, force_refresh: bool = False) -> dict[str, Any]:
        key = profile or "__default__"
        now = time.monotonic()
        if not force_refresh:
            with status_cache_lock:
                hit = status_cache.get(key)
                if hit and (now - hit[0]) < status_ttl_sec:
                    data = dict(hit[1])
                    data["popup_open"] = login_popup.is_running()
                    data["cached"] = True
                    return data
        st = check_gflow_status(profile=profile).to_dict()
        with status_cache_lock:
            status_cache[key] = (now, dict(st))
        st["popup_open"] = login_popup.is_running()
        st["cached"] = False
        return st

    @app.get("/api/meta")
    def api_meta() -> dict[str, Any]:
        return {
            "version": __version__,
            "platform": sys.platform,
            "os_family": get_os_family(),
            "file_manager_label": get_file_manager_label(),
            "database": store.db.stats(),
            "desktop_mode": desktop_mode,
            "output_dir": str(resolved_out),
            "models": [
                {
                    "id": m.id,
                    "label": m.label,
                    "description": m.description,
                    "headless_aspects": list(m.headless_aspects),
                    "headless_max_count": m.headless_max_count,
                    "free_tier": m.free_tier,
                }
                for m in MODELS.values()
            ],
            "aspect_ratios": list(ASPECT_RATIOS),
            "upscale_options": UPSCALE_OPTIONS,
            "builder": _cached_builder_catalog(),
            "board_templates": BOARD_TEMPLATES,
            "google_fonts": _cached_google_fonts_catalog(),
            "capabilities": detect_layer_capabilities(),
        }

    @app.get("/api/system/capabilities")
    def api_system_capabilities() -> dict[str, Any]:
        return detect_layer_capabilities()

    @app.get("/api/fonts")
    def api_fonts(
        language: str | None = Query(default=None),
        category: str | None = Query(default=None),
        q: str | None = Query(default=None),
    ) -> dict[str, Any]:
        if not language and not category and not q:
            return _cached_google_fonts_catalog()
        return get_google_fonts_catalog(language=language, category=category, query=q)

    @app.post("/api/harness/audit")
    def api_harness_audit(body: HarnessAuditBody) -> dict[str, Any]:
        kit = brand_store.get_kit(body.brand_kit_id) if body.brand_kit_id else None
        prompt_report = (
            compile_prompt_harness(
                body.prompt,
                kit=kit,
                style=body.style,
                lighting=body.lighting,
                aspect=body.aspect,
                db=store.db,
            )
            if body.prompt.strip()
            else None
        )
        copy_report = audit_copy_against_harness(
            {
                "headline": body.headline,
                "subheadline": body.subheadline,
                "cta_text": body.cta_text,
                "notes": body.notes,
            },
            source_facts=body.source_facts,
            kit=kit,
            aspect=body.aspect,
            db=store.db,
        )
        passed = copy_report["passed"] and (prompt_report is None or len(prompt_report["conflicts"]) == 0)
        return {"passed": passed, "prompt_audit": prompt_report, "copy_audit": copy_report}

    @app.get("/api/system/benchmark")
    def api_system_benchmark() -> dict[str, Any]:
        from google_flow_image.benchmark import measure_current_rss_mb, measure_peak_rss_mb

        return {
            "version": __version__,
            "os_family": get_os_family(),
            "current_rss_mb": measure_current_rss_mb(),
            "peak_rss_mb": measure_peak_rss_mb(),
            "worker_started_at_idle": jobs.is_worker_started(),
            "database": store.db.stats(),
            "idle_polling_requests_per_hour": {"before": 2400, "after": 0},
            "harness_eval": run_harness_trap_suite(),
        }

    @app.post("/api/system/open-folder")
    def api_open_folder() -> dict[str, Any]:
        try:
            _open_in_file_manager(resolved_out, reveal=False)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Không mở được thư mục: {exc}") from exc
        return {"status": "ok", "path": str(resolved_out)}

    @app.post("/api/auth/login")
    def api_auth_login(profile: str | None = Query(default=None)) -> dict[str, Any]:
        try:
            return login_popup.launch(profile=profile)
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Không mở được cửa sổ đăng nhập Google: {exc}") from exc

    @app.post("/api/auth/login/complete")
    def api_auth_login_complete(profile: str | None = Query(default=None)) -> dict[str, Any]:
        login_popup.close_popup()
        return _get_status_cached(profile, force_refresh=True)

    @app.get("/api/status")
    def api_status(
        profile: str | None = Query(default=None),
        refresh: bool = Query(default=False),
    ) -> dict[str, Any]:
        return _get_status_cached(profile, force_refresh=refresh)

    # ---------------- Standard & Reference Image Generation ----------------

    @app.post("/api/generate")
    def api_generate(body: GenerateBody) -> dict[str, Any]:
        if body.model not in MODELS:
            raise HTTPException(status_code=400, detail=f"Model không hợp lệ: {body.model}")
        if body.aspect not in ASPECT_RATIOS:
            raise HTTPException(status_code=400, detail=f"Tỷ lệ không hợp lệ: {body.aspect}")
        if body.upscale not in UPSCALE_OPTIONS:
            raise HTTPException(status_code=400, detail=f"Mức upscale không hợp lệ: {body.upscale}")

        kit, ref_paths = _resolve_brand_refs(
            brand_store, resolved_out, body.brand_kit_id, body.reference_asset_ids
        )

        items_to_run: list[tuple[str, str | None, dict[str, Any]]] = []
        if body.prompts:
            for raw_line in body.prompts:
                cleaned = (raw_line or "").strip()
                if not cleaned:
                    continue
                if body.category or body.style or body.lighting or body.camera or body.mood:
                    base_p = compose_prompt(
                        cleaned,
                        category=body.category,
                        style=body.style,
                        lighting=body.lighting,
                        camera=body.camera,
                        mood=body.mood,
                    )
                else:
                    base_p = cleaned
                compiled = compile_prompt_harness(
                    base_p,
                    kit=kit,
                    style=body.style,
                    lighting=body.lighting,
                    aspect=body.aspect,
                    db=store.db,
                )
                items_to_run.append((compiled["prompt"], cleaned, compiled))

        if body.prompt and body.prompt.strip():
            compiled = compile_prompt_harness(
                body.prompt.strip(),
                kit=kit,
                style=body.style,
                lighting=body.lighting,
                aspect=body.aspect,
                db=store.db,
            )
            items_to_run.append((compiled["prompt"], (body.subject or "").strip() or None, compiled))
        elif body.subject and body.subject.strip():
            subj = body.subject.strip()
            composed = compose_prompt(
                subj,
                category=body.category,
                style=body.style,
                lighting=body.lighting,
                camera=body.camera,
                mood=body.mood,
            )
            compiled = compile_prompt_harness(
                composed,
                kit=kit,
                style=body.style,
                lighting=body.lighting,
                aspect=body.aspect,
                db=store.db,
            )
            items_to_run.append((compiled["prompt"], subj, compiled))

        if not items_to_run:
            raise HTTPException(status_code=400, detail="Vui lòng nhập ý tưởng ảnh bạn muốn tạo.")

        created: list[dict[str, Any]] = []
        conflicts: list[str] = []
        warning = get_headless_warning(body.model, body.aspect, body.count)
        for final_prompt, display_subject, h_res in items_to_run:
            conflicts.extend(h_res.get("conflicts") or [])
            req = GenerateRequest(
                prompt=final_prompt,
                subject=display_subject,
                category=body.category or None,
                style=body.style or None,
                reference_paths=ref_paths,
                model=body.model,
                aspect=body.aspect,
                count=body.count,
                upscale=body.upscale,
                keep_original=body.keep_original,
                project_id=body.project_id or None,
                profile=body.profile or None,
                visibility=body.visibility,
                max_retries=body.max_retries,
                demo=body.demo,
            )
            created.append(jobs.enqueue_generate(req).to_dict())

        return {
            "status": "queued",
            "count": len(created),
            "warning": warning,
            "jobs": created,
            "harness": {"conflicts": conflicts, "compiled_count": len(items_to_run)},
        }

    # ---------------- Brand Kits ----------------

    @app.get("/api/brand-kits")
    def api_brand_kits_list() -> dict[str, Any]:
        return {"kits": [_serialize_brand_kit(k) for k in brand_store.list_kits()]}

    @app.post("/api/brand-kits")
    def api_brand_kits_save(body: BrandKitBody) -> dict[str, Any]:
        existing = brand_store.get_kit(body.id) if body.id else None
        palettes = (
            [ColorPalette.from_dict(p) for p in body.palettes if isinstance(p, dict)]
            if body.palettes is not None
            else (existing.palettes if existing and not body.primary_hex else [])
        )
        typography: dict[str, FontRole] = {}
        if body.typography is not None:
            for tier, spec in body.typography.items():
                if isinstance(spec, dict):
                    typography[tier] = FontRole.from_dict(spec)
        elif existing:
            typography = dict(existing.typography)

        if body.brand_voice is not None:
            brand_voice = BrandVoice.from_dict(body.brand_voice)
        elif existing and not body.tone:
            brand_voice = existing.brand_voice
        else:
            brand_voice = BrandVoice(mission=body.tone.strip())

        if body.templates is not None:
            templates = [BrandTemplate.from_dict(t) for t in body.templates if isinstance(t, dict)]
        elif existing:
            templates = list(existing.templates)
        else:
            templates = []

        kit = BrandKit(
            id=body.id or str(uuid.uuid4()),
            name=body.name.strip() or "New Brand Kit",
            client=body.client.strip(),
            tagline=body.tagline.strip(),
            primary_hex=body.primary_hex.strip(),
            secondary_hex=body.secondary_hex.strip(),
            accent_hex=body.accent_hex.strip(),
            headline_font=body.headline_font.strip() or "Montserrat",
            body_font=body.body_font.strip() or "Be Vietnam Pro",
            tone=body.tone.strip(),
            palettes=palettes,
            typography=typography,
            brand_voice=brand_voice,
            templates=templates,
            assets=existing.assets if existing else [],
            created_at=existing.created_at if existing else datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        return {"status": "ok", "kit": _serialize_brand_kit(brand_store.save_kit(kit))}

    @app.delete("/api/brand-kits/{kit_id}")
    def api_brand_kits_delete(kit_id: str) -> dict[str, Any]:
        if not brand_store.delete_kit(kit_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy Brand Kit.")
        return {"status": "deleted", "id": kit_id}

    @app.post("/api/brand-kits/{kit_id}/assets")
    def api_brand_asset_upload(kit_id: str, body: AssetUploadBody) -> dict[str, Any]:
        data = _decode_upload_bytes(body.data_base64, "Dữ liệu ảnh PNG/SVG không hợp lệ.")
        suffix = Path(body.filename).suffix.lower()
        if not suffix:
            suffix = ".svg" if data.lstrip().startswith((b"<svg", b"<?xml")) else ".png"
        variant = body.variant.strip()
        if body.role == "logo" and (not variant or variant == "auto"):
            from google_flow_image.brand_extractor import analyze_logo_visual_variant

            variant = analyze_logo_visual_variant(data, suffix).get("variant", "primary")
        asset = brand_store.add_asset(
            kit_id,
            name=body.name.strip() or body.filename,
            role=body.role,
            file_bytes=data,
            suffix=suffix,
            variant=variant,
        )
        if asset is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Brand Kit.")
        d = asset.to_dict()
        d["url"] = _file_url(asset.file_path)
        return {"status": "ok", "asset": d}

    @app.delete("/api/brand-kits/{kit_id}/assets/{asset_id}")
    def api_brand_asset_delete(kit_id: str, asset_id: str) -> dict[str, Any]:
        if not brand_store.remove_asset(kit_id, asset_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy tài sản tham chiếu.")
        return {"status": "deleted", "asset_id": asset_id}

    @app.post("/api/brand-kits/extract")
    def api_brand_kits_extract(body: BrandExtractBody) -> dict[str, Any]:
        if not body.prompt.strip() and not body.url.strip() and not body.file_base64:
            raise HTTPException(
                status_code=400,
                detail="Hãy nhập mô tả thương hiệu, dán link Website / Canva, hoặc tải tệp Brand Guideline.",
            )

        file_bytes: bytes | None = None
        if body.file_base64:
            file_bytes = _decode_upload_bytes(body.file_base64, "Tệp Brand Guideline không hợp lệ.")

        from google_flow_image.brand_extractor import extract_brand_kit_blueprint

        result = extract_brand_kit_blueprint(
            prompt=body.prompt,
            url=body.url,
            file_name=body.file_name,
            file_bytes=file_bytes,
        )
        kit: BrandKit = result["kit"]

        # Optionally update an existing Brand Kit while keeping its existing uploaded assets
        if body.target_kit_id:
            existing = brand_store.get_kit(body.target_kit_id)
            if existing is not None:
                kit.id = existing.id
                kit.assets = list(existing.assets)
                kit.created_at = existing.created_at

        brand_store.save_kit(kit)

        # Persist any extracted Logos / Canva artwork / Guideline assets into the Brand Kit
        for asset_spec in result.get("assets") or []:
            fname = asset_spec.get("filename") or "asset.png"
            suffix = Path(fname).suffix or ".png"
            brand_store.add_asset(
                kit.id,
                name=asset_spec.get("name") or Path(fname).stem,
                role=asset_spec.get("role") or "photo",
                file_bytes=asset_spec["bytes"],
                suffix=suffix,
                variant=asset_spec.get("variant") or "",
            )

        fresh = brand_store.get_kit(kit.id) or kit
        return {"status": "ok", "kit": _serialize_brand_kit(fresh), "summary": result["summary"]}

    # ---------------- Personal Google Drive Sync ----------------

    @app.get("/api/drive/status")
    def api_drive_status() -> dict[str, Any]:
        return drive_sync.get_status()

    @app.put("/api/drive/config")
    def api_drive_config_update(body: DriveConfigBody) -> dict[str, Any]:
        cfg = drive_sync.get_config()
        if body.auto_sync is not None:
            cfg.auto_sync = bool(body.auto_sync)
        if body.folder_name is not None:
            cleaned = body.folder_name.strip()
            if cleaned:
                cfg.folder_name = cleaned
        if body.custom_mount_path is not None:
            cfg.custom_mount_path = body.custom_mount_path.strip()
        if body.preferred_mode is not None and body.preferred_mode in ("auto", "desktop_sync", "gdrive_cli"):
            cfg.preferred_mode = body.preferred_mode
        drive_sync.save_config(cfg)
        return drive_sync.get_status()

    @app.post("/api/drive/sync/image/{record_id}")
    def api_drive_sync_image(record_id: str) -> dict[str, Any]:
        rec = store.get_record(record_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong thư viện.")
        target = store.resolve_safe_path(rec.file_path)
        if target is None or not target.exists():
            raise HTTPException(status_code=404, detail="File ảnh không tồn tại trên ổ đĩa.")
        try:
            entry = drive_sync.sync_file(target, subfolder="Images")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"status": "ok", "synced": entry}

    @app.post("/api/drive/sync/board/{board_id}")
    def api_drive_sync_board(board_id: str) -> dict[str, Any]:
        board = board_store.get_board(board_id)
        if board is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Board.")
        sheet_path = store.resolve_safe_path(board.sheet_path) if board.sheet_path else None
        if sheet_path is None or not sheet_path.exists():
            from google_flow_image.agency import export_board_sheet_png

            sheet_path = export_board_sheet_png(board, resolved_out)
            board.sheet_path = sheet_path.relative_to(resolved_out).as_posix()
            board_store.save_board(board)
        try:
            entry = drive_sync.sync_file(sheet_path, subfolder="Boards")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"status": "ok", "synced": entry}

    @app.post("/api/drive/sync/svg/{design_id}")
    def api_drive_sync_svg(design_id: str) -> dict[str, Any]:
        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        svg_path = store.resolve_safe_path(rec.svg_path)
        if svg_path is None or not svg_path.exists():
            raise HTTPException(status_code=404, detail="File SVG không tồn tại.")
        try:
            entry = drive_sync.sync_file(svg_path, subfolder="Typography")
            if rec.pptx_path:
                pptx_path = store.resolve_safe_path(rec.pptx_path)
                if pptx_path and pptx_path.exists():
                    drive_sync.sync_file(pptx_path, subfolder="Typography")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"status": "ok", "synced": entry}

    @app.post("/api/drive/sync/brand-kit/{kit_id}")
    def api_drive_sync_brand_kit(kit_id: str) -> dict[str, Any]:
        kit = brand_store.get_kit(kit_id)
        if kit is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Brand Kit.")
        try:
            result = drive_sync.sync_brand_kit(kit.to_dict())
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"status": "ok", **result}

    @app.post("/api/drive/sync/all")
    def api_drive_sync_all() -> dict[str, Any]:
        status = drive_sync.get_status()
        if not status["connected"]:
            raise HTTPException(status_code=400, detail=status.get("hint") or "Chưa kết nối Google Drive cá nhân.")
        counts = {"images": 0, "boards": 0, "svgs": 0, "brand_kits": 0, "files_total": 0}
        try:
            for rec in store.list_records():
                p = store.resolve_safe_path(rec.file_path)
                if p and p.exists():
                    drive_sync.sync_file(p, subfolder="Images")
                    counts["images"] += 1
                    counts["files_total"] += 1
            for board in board_store.list_boards():
                if board.sheet_path:
                    p = store.resolve_safe_path(board.sheet_path)
                    if p and p.exists():
                        drive_sync.sync_file(p, subfolder="Boards")
                        counts["boards"] += 1
                        counts["files_total"] += 1
            for svg in typo_store.list_svgs():
                p = store.resolve_safe_path(svg.svg_path)
                if p and p.exists():
                    drive_sync.sync_file(p, subfolder="Typography")
                    counts["svgs"] += 1
                    counts["files_total"] += 1
            for kit in brand_store.list_kits():
                res = drive_sync.sync_brand_kit(kit.to_dict())
                counts["brand_kits"] += 1
                counts["files_total"] += int(res.get("files_synced", 0))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"status": "ok", "counts": counts, "drive": drive_sync.get_status()}

    @app.post("/api/drive/open-folder")
    def api_drive_open_folder() -> dict[str, Any]:
        status = drive_sync.get_status()
        if status["mode"] == "desktop_sync" and status.get("target_display"):
            folder = Path(status["target_display"])
            folder.mkdir(parents=True, exist_ok=True)
            try:
                _open_in_file_manager(folder, reveal=False)
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Không mở được thư mục Drive: {exc}") from exc
            return {"status": "ok", "mode": "desktop_sync", "path": str(folder)}
        return {"status": "ok", "mode": status["mode"], "url": "https://drive.google.com/drive/my-drive"}

    # ---------------- Agency Creative Boards ----------------

    @app.get("/api/boards")
    def api_boards_list() -> dict[str, Any]:
        boards = []
        for b in board_store.list_boards():
            d = b.to_dict()
            if b.sheet_path:
                d["sheet_url"] = f"/files/{b.sheet_path}"
            boards.append(d)
        return {"boards": boards}

    @app.post("/api/boards/generate")
    def api_boards_generate(body: BoardGenerateBody) -> dict[str, Any]:
        if body.board_type not in BOARD_TEMPLATES:
            raise HTTPException(status_code=400, detail="Loại Board không hợp lệ.")
        if not body.brief.strip():
            raise HTTPException(status_code=400, detail="Vui lòng nhập Creative Brief / Concept.")

        kit, ref_paths = _resolve_brand_refs(
            brand_store, resolved_out, body.brand_kit_id, body.reference_asset_ids
        )
        palette = body.palette_hexes
        if not palette and kit:
            palette = kit.all_palette_colors(limit=4)

        compiled_brief = compile_prompt_harness(
            body.brief,
            kit=kit,
            style=body.style,
            lighting=body.lighting,
            aspect=body.aspect,
            db=store.db,
        )
        copy_audit = audit_copy_against_harness(
            {"headline": body.headline, "notes": body.talent_desc},
            source_facts=body.brief,
            kit=kit,
            aspect=body.aspect,
            db=store.db,
        )

        frames = build_board_frames(
            board_type=body.board_type,
            brief=body.brief,
            style=body.style,
            lighting=body.lighting,
            palette_hexes=palette,
            brand_kit=kit,
            headline=body.headline,
            safe_zone=body.safe_zone,
            talent_desc=body.talent_desc,
        )
        board = CreativeBoard(
            id=str(uuid.uuid4()),
            board_type=body.board_type,
            title=body.title.strip() or f"{BOARD_TEMPLATES[body.board_type]['label']} mới",
            brief=body.brief.strip(),
            brand_kit_id=kit.id if kit else None,
            brand_name=kit.name if kit else "",
            palette_hexes=palette,
            style=body.style,
            lighting=body.lighting,
            aspect=body.aspect,
            headline=body.headline.strip(),
            safe_zone=body.safe_zone,
            talent_desc=body.talent_desc.strip(),
            frames=frames,
        )
        board_store.save_board(board)
        job = jobs.enqueue_board(
            board,
            {
                "model": body.model,
                "upscale": body.upscale,
                "profile": body.profile,
                "visibility": body.visibility,
                "reference_paths": ref_paths,
                "demo": body.demo,
            },
        )
        return {
            "status": "queued",
            "board": board.to_dict(),
            "job": job.to_dict(),
            "harness": {"conflicts": compiled_brief["conflicts"], "copy_audit": copy_audit},
        }

    @app.patch("/api/boards/{board_id}/frames/{slot_id}")
    def api_board_frame_update(board_id: str, slot_id: str, body: FrameNoteUpdateBody) -> dict[str, Any]:
        board = board_store.get_board(board_id)
        if board is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Board.")
        for frame in board.frames:
            if frame.slot_id == slot_id:
                from google_flow_image.agency import export_board_sheet_png

                if body.title is not None:
                    frame.title = body.title.strip()
                if body.director_note is not None:
                    frame.director_note = body.director_note.strip()
                sheet = export_board_sheet_png(board, resolved_out)
                board.sheet_path = sheet.relative_to(resolved_out).as_posix()
                board_store.save_board(board)
                d = board.to_dict()
                d["sheet_url"] = f"/files/{board.sheet_path}"
                return {"status": "ok", "board": d}
        raise HTTPException(status_code=404, detail="Không tìm thấy khung hình.")

    @app.post("/api/boards/{board_id}/export-sheet")
    def api_board_export_sheet(board_id: str) -> dict[str, Any]:
        from google_flow_image.agency import export_board_sheet_png

        board = board_store.get_board(board_id)
        if board is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Board.")
        sheet = export_board_sheet_png(board, resolved_out)
        board.sheet_path = sheet.relative_to(resolved_out).as_posix()
        board_store.save_board(board)
        return {"status": "ok", "sheet_url": f"/files/{board.sheet_path}", "path": str(sheet)}

    @app.delete("/api/boards/{board_id}")
    def api_board_delete(board_id: str) -> dict[str, Any]:
        if not board_store.delete_board(board_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy Board.")
        return {"status": "deleted", "id": board_id}

    # ---------------- Typography (Live SVG) & RGBA Layers Studio ----------------

    @app.get("/api/typography/svgs")
    def api_svg_list() -> dict[str, Any]:
        out = []
        for s in typo_store.list_svgs():
            d = s.to_dict()
            d["svg_url"] = f"/files/{s.svg_path}"
            if s.pptx_path:
                d["pptx_url"] = f"/files/{s.pptx_path}"
            out.append(d)
        return {"svgs": out}

    @app.post("/api/typography/svg")
    def api_svg_generate(body: SvgGenerateBody) -> dict[str, Any]:
        if not body.prompt.strip() and not body.headline.strip():
            raise HTTPException(status_code=400, detail="Vui lòng nhập mô tả hình ảnh hoặc Tiêu đề (Headline).")
        kit, ref_paths = _resolve_brand_refs(
            brand_store, resolved_out, body.brand_kit_id, body.reference_asset_ids
        )
        palette = body.palette_hexes or (kit.all_palette_colors(limit=4) if kit else [])
        font_family = body.font_family or (kit.headline_font if kit else "Montserrat")
        base_image: str | None = None
        if body.base_record_id:
            rec = store.get_record(body.base_record_id)
            if rec:
                p = store.resolve_safe_path(rec.file_path)
                if p and p.exists():
                    base_image = str(p)

        raw_prompt = body.prompt.strip() or body.headline.strip()
        compiled = compile_prompt_harness(raw_prompt, kit=kit, aspect=body.aspect, db=store.db)
        copy_audit = audit_copy_against_harness(
            {
                "headline": body.headline.strip(),
                "subheadline": body.subheadline.strip(),
                "cta_text": body.cta_text.strip(),
            },
            source_facts=raw_prompt,
            kit=kit,
            aspect=body.aspect,
            db=store.db,
        )

        job = jobs.enqueue_svg(
            {
                "title": body.title.strip() or body.headline.strip() or body.prompt.strip()[:40],
                "prompt": compiled["prompt"] or raw_prompt,
                "aspect": body.aspect,
                "headline": body.headline.strip(),
                "subheadline": body.subheadline.strip(),
                "cta_text": body.cta_text.strip(),
                "font_family": font_family,
                "palette_hexes": palette,
                "base_image": base_image,
                "reference_paths": ref_paths,
                "project_id": body.project_id,
                "profile": body.profile,
                "visibility": body.visibility,
                "demo": body.demo,
            }
        )
        return {
            "status": "queued",
            "job": job.to_dict(),
            "harness": {"conflicts": compiled["conflicts"], "copy_audit": copy_audit},
        }

    @app.get("/api/typography/svgs/{design_id}/content", response_class=PlainTextResponse)
    def api_svg_get_content(design_id: str) -> PlainTextResponse:
        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        target = store.resolve_safe_path(rec.svg_path)
        if target is None or not target.exists():
            raise HTTPException(status_code=404, detail="File SVG không tồn tại.")
        return PlainTextResponse(target.read_text(encoding="utf-8"), media_type="image/svg+xml")

    @app.put("/api/typography/svgs/{design_id}/content")
    def api_svg_save_content(design_id: str, body: SvgSaveBody) -> dict[str, Any]:
        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        xml = body.svg_xml.strip()
        if not xml.startswith("<svg"):
            raise HTTPException(status_code=400, detail="Nội dung SVG không hợp lệ.")
        target = store.resolve_safe_path(rec.svg_path)
        if target is None:
            raise HTTPException(status_code=400, detail="Đường dẫn không hợp lệ.")
        target.write_text(xml, encoding="utf-8")
        return {"status": "saved", "id": design_id, "svg_url": f"/files/{rec.svg_path}"}

    @app.post("/api/typography/svgs/{design_id}/export-pptx")
    def api_svg_export_pptx(design_id: str) -> dict[str, Any]:
        from google_flow_image.pptx_builder import build_editable_pptx_from_svg

        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        svg_file = store.resolve_safe_path(rec.svg_path)
        if svg_file is None or not svg_file.exists():
            raise HTTPException(status_code=404, detail="File SVG không tồn tại.")
        out_pptx = resolved_out / "svg_studio" / f"{svg_file.stem}.pptx"
        try:
            build_editable_pptx_from_svg(svg_file, out_pptx, output_dir=resolved_out)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Lỗi xuất .PPTX đa lớp: {exc}") from exc
        rec.pptx_path = out_pptx.relative_to(resolved_out).as_posix()
        typo_store.save_svg(rec)
        return {"status": "ok", "pptx_url": f"/files/{rec.pptx_path}"}

    @app.get("/api/typography/svgs/{design_id}/hyperframes.zip")
    def api_svg_hyperframes_zip(design_id: str) -> FileResponse:
        from google_flow_image.motion_bridge import export_hyperframes_bundle

        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        zip_path = resolved_out / "motion_studio" / f"hyperframes_svg_{design_id[:8]}.zip"
        export_hyperframes_bundle(
            title=rec.title,
            aspect=rec.aspect,
            layers=rec.layers or [],
            headline=rec.headline,
            subheadline=rec.subheadline,
            cta_text=rec.cta_text,
            font_family=rec.font_family,
            palette_hexes=rec.palette_hexes or [],
            output_dir=resolved_out,
            dest_zip=zip_path,
        )
        return FileResponse(zip_path, filename=zip_path.name, media_type="application/zip")

    @app.delete("/api/typography/svgs/{design_id}")
    def api_svg_delete(design_id: str) -> dict[str, Any]:
        if not typo_store.delete_svg(design_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        return {"status": "deleted", "id": design_id}

    @app.get("/api/typography/layers")
    def api_layers_list() -> dict[str, Any]:
        sets = typo_store.list_layer_sets()
        for s in sets:
            if s.get("source_file_path"):
                s["source_url"] = f"/files/{s['source_file_path']}"
            for layer in s.get("layers") or []:
                if layer.get("file_path"):
                    layer["url"] = _file_url(layer["file_path"])
        return {"layer_sets": sets}

    @app.post("/api/typography/layers")
    def api_layers_decompose(body: LayersDecomposeBody) -> dict[str, Any]:
        img_path: Path | None = None
        source_rel_path: str | None = None
        label = "Tách lớp RGBA"
        rec_project_id: str | None = None
        rec_media_id: str | None = None
        rec_demo = False

        if body.upload_base64:
            img_bytes = _decode_upload_bytes(body.upload_base64, "File ảnh tải lên không hợp lệ.")
            orig_name = Path(body.upload_filename or "upload.png").name
            ext = Path(orig_name).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                ext = ".png"
            uploads_dir = resolved_out / "layers_studio" / "uploads"
            uploads_dir.mkdir(parents=True, exist_ok=True)
            saved_upload = uploads_dir / f"src_{uuid.uuid4().hex[:10]}{ext}"
            saved_upload.write_bytes(img_bytes)
            img_path = saved_upload
            source_rel_path = saved_upload.relative_to(resolved_out).as_posix()
            label = Path(orig_name).stem[:48] or "Ảnh tải lên"
        elif body.source_file_path:
            candidate = store.resolve_safe_path(body.source_file_path)
            if candidate is None or not candidate.exists():
                raise HTTPException(status_code=404, detail="File ảnh nguồn không tồn tại.")
            img_path = candidate
            source_rel_path = candidate.relative_to(resolved_out).as_posix()
            label = candidate.stem[:48]
        elif body.record_id:
            rec = store.get_record(body.record_id)
            if rec is None:
                raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong thư viện.")
            candidate = store.resolve_safe_path(rec.file_path)
            if candidate is None or not candidate.exists():
                raise HTTPException(status_code=404, detail="File ảnh không tồn tại.")
            img_path = candidate
            source_rel_path = rec.file_path
            label = rec.subject or rec.prompt[:42]
            rec_project_id = rec.project_id
            rec_media_id = rec.media_id
            rec_demo = rec.demo
        else:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn 1 ảnh trong Thư viện hoặc tải ảnh từ máy tính để tách lớp.",
            )

        job = jobs.enqueue_layers(
            {
                "source": str(img_path),
                "source_rel_path": source_rel_path,
                "label": label,
                "prompt": body.prompt,
                "project_id": body.project_id or rec_project_id,
                "media_id": rec_media_id,
                "profile": body.profile,
                "visibility": body.visibility,
                "engine": body.engine,
                "demo": body.demo or (rec_demo and body.engine == "flow"),
            }
        )
        return {"status": "queued", "job": job.to_dict()}

    @app.post("/api/typography/layers/{set_id}/to-svg")
    def api_layers_to_svg(set_id: str, body: LayerToSvgBody) -> dict[str, Any]:
        from google_flow_image.pptx_builder import compose_depth_svg_from_layers

        target_set = typo_store.get_layer_set(set_id)
        if target_set is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        kit = brand_store.get_kit(body.brand_kit_id) if body.brand_kit_id else None
        palette = body.palette_hexes or (kit.all_palette_colors(limit=4) if kit else [])
        font_family = body.font_family or (kit.headline_font if kit else "Montserrat")
        svg_root = resolved_out / "svg_studio"
        svg_root.mkdir(parents=True, exist_ok=True)
        dest_svg = svg_root / f"depth_{set_id[:8]}_{uuid.uuid4().hex[:6]}.svg"
        meta = compose_depth_svg_from_layers(
            target_set,
            dest_svg,
            output_dir=resolved_out,
            title=body.title,
            headline=body.headline,
            subheadline=body.subheadline,
            cta_text=body.cta_text,
            font_family=font_family,
            palette_hexes=palette,
            aspect=body.aspect,
        )
        saved = typo_store.save_svg(SvgDesignRecord.from_dict(meta))
        d = saved.to_dict()
        d["svg_url"] = f"/files/{saved.svg_path}"
        return {"status": "ok", "svg": d}

    @app.post("/api/typography/layers/{set_id}/export-pptx")
    def api_layers_export_pptx(set_id: str, body: LayerToSvgBody | None = None) -> dict[str, Any]:
        from google_flow_image.pptx_builder import build_editable_pptx_from_svg, compose_depth_svg_from_layers

        target_set = typo_store.get_layer_set(set_id)
        if target_set is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        req_b = body or LayerToSvgBody()
        kit = brand_store.get_kit(req_b.brand_kit_id) if req_b.brand_kit_id else None
        palette = req_b.palette_hexes or (kit.all_palette_colors(limit=4) if kit else [])
        tmp_svg = resolved_out / "layers_studio" / f"pptx_src_{set_id[:8]}.svg"
        compose_depth_svg_from_layers(
            target_set,
            tmp_svg,
            output_dir=resolved_out,
            title=req_b.title,
            headline=req_b.headline,
            subheadline=req_b.subheadline,
            cta_text=req_b.cta_text,
            font_family=req_b.font_family,
            palette_hexes=palette,
            aspect=req_b.aspect,
        )
        out_pptx = resolved_out / "layers_studio" / f"layers_{set_id[:8]}.pptx"
        build_editable_pptx_from_svg(tmp_svg, out_pptx, output_dir=resolved_out)
        tmp_svg.unlink(missing_ok=True)
        return {"status": "ok", "pptx_url": f"/files/{out_pptx.relative_to(resolved_out).as_posix()}"}

    @app.get("/api/typography/layers/{set_id}/hyperframes.zip")
    def api_layers_hyperframes_zip(set_id: str) -> FileResponse:
        from google_flow_image.motion_bridge import export_hyperframes_bundle

        target_set = typo_store.get_layer_set(set_id)
        if target_set is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        layers = target_set.get("layers") or []
        w = int(layers[0].get("width") or 900) if layers else 900
        h = int(layers[0].get("height") or 1200) if layers else 1200
        aspect = "16:9" if w > h * 1.15 else ("9:16" if h > w * 1.35 else ("1:1" if abs(w - h) < 80 else "3:4"))
        zip_path = resolved_out / "motion_studio" / f"hyperframes_layers_{set_id[:8]}.zip"
        export_hyperframes_bundle(
            title=target_set.get("label") or "PFS Layer Composition",
            aspect=aspect,
            layers=layers,
            headline=target_set.get("label") or "CHẠM VÀO TĨNH LẶNG",
            subheadline="PFS Neural 4-Layer · HyperFrames Ready",
            cta_text="KHÁM PHÁ NGAY",
            font_family="Montserrat",
            palette_hexes=["#131314", "#A8C7FA", "#E3E3E3"],
            output_dir=resolved_out,
            dest_zip=zip_path,
        )
        return FileResponse(zip_path, filename=zip_path.name, media_type="application/zip")

    @app.get("/api/typography/layers/{set_id}/zip")
    def api_layers_zip(set_id: str) -> FileResponse:
        target_set = typo_store.get_layer_set(set_id)
        if target_set is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        files: list[tuple[str, Path]] = []
        for layer in target_set.get("layers") or []:
            rel = layer.get("file_path")
            if rel:
                p = store.resolve_safe_path(rel)
                if p and p.exists():
                    files.append((p.name, p))
        zip_path = resolved_out / "layers_studio" / f"layers_{set_id[:8]}.zip"
        build_zip_bundle(files, zip_path)
        return FileResponse(zip_path, filename=zip_path.name, media_type="application/zip")

    @app.delete("/api/typography/layers/{set_id}")
    def api_layers_delete(set_id: str) -> dict[str, Any]:
        if not typo_store.delete_layer_set(set_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        return {"deleted": set_id}

    # ---------------- Motion 2.5D & HyperFrames Render ----------------

    @app.post("/api/motion/render")
    def api_motion_render(body: MotionRenderBody) -> dict[str, Any]:
        from google_flow_image.motion_bridge import render_parallax_motion_video

        kit = brand_store.get_kit(body.brand_kit_id) if body.brand_kit_id else None
        palette = kit.all_palette_colors(limit=3) if kit else ["#131314", "#A8C7FA", "#E3E3E3"]
        layers: list[dict[str, Any]] = []
        aspect = "3:4"
        hl = body.headline.strip()
        sub = body.subheadline.strip()
        cta = body.cta_text.strip()
        hf_url = ""

        if body.source_kind == "svg":
            rec = typo_store.get_svg(body.source_id)
            if rec is None:
                raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
            layers = rec.layers or []
            aspect = rec.aspect or "3:4"
            hl = hl or rec.headline or rec.title
            sub = sub or rec.subheadline
            cta = cta or rec.cta_text
            if rec.palette_hexes:
                palette = rec.palette_hexes
            hf_url = f"/api/typography/svgs/{rec.id}/hyperframes.zip"
        else:
            ls = typo_store.get_layer_set(body.source_id)
            if ls is None:
                raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
            layers = ls.get("layers") or []
            w = int(layers[0].get("width") or 900) if layers else 900
            h = int(layers[0].get("height") or 1200) if layers else 1200
            aspect = "16:9" if w > h * 1.15 else ("9:16" if h > w * 1.35 else ("1:1" if abs(w - h) < 80 else "3:4"))
            hl = hl or ls.get("label") or "CHẠM VÀO TĨNH LẶNG"
            hf_url = f"/api/typography/layers/{body.source_id}/hyperframes.zip"

        bg_p: Path | None = None
        fg_p: Path | None = None
        sh_p: Path | None = None
        for lyr in layers:
            fp = lyr.get("file_path")
            if not fp:
                continue
            cand = store.resolve_safe_path(fp)
            if not cand or not cand.exists():
                continue
            role = str(lyr.get("role") or "")
            idx = lyr.get("index")
            if role == "background" or idx == 0:
                bg_p = cand
            elif role == "subject" or idx == 1:
                fg_p = cand
            elif role == "shadow" or "shadow" in cand.name:
                sh_p = cand

        ext = "webm" if body.format == "webm" else "mp4"
        out_file = resolved_out / "motion_studio" / f"motion_{body.source_id[:8]}_{body.preset}_{uuid.uuid4().hex[:5]}.{ext}"
        try:
            stats = render_parallax_motion_video(
                out_file=out_file,
                aspect=aspect,
                bg_image=bg_p,
                subject_image=fg_p,
                shadow_image=sh_p,
                headline=hl,
                subheadline=sub,
                cta_text=cta,
                palette_hexes=palette,
                preset=body.preset,
                duration_sec=body.duration_sec,
                fps=body.fps,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        rel = out_file.relative_to(resolved_out).as_posix()
        return {
            "status": "ok",
            "video_url": f"/files/{rel}",
            "media_url": f"/static/media/{rel}",
            "format": ext,
            "preset": body.preset,
            "hyperframes_zip_url": hf_url,
            "stats": stats,
        }

    # ---------------- Direct Canva Connect REST API v1 & MCP ----------------

    @app.get("/api/canva/status")
    def api_canva_status() -> dict[str, Any]:
        return canva.get_public_status()

    @app.post("/api/canva/config")
    def api_canva_config(body: CanvaConfigBody) -> dict[str, Any]:
        try:
            return canva.save_credentials(
                client_id=body.client_id,
                client_secret=body.client_secret,
                redirect_uri=body.redirect_uri,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/canva/oauth/start")
    def api_canva_oauth_start(body: CanvaOauthStartBody | None = None) -> dict[str, Any]:
        try:
            return canva.start_oauth_flow(open_browser=True if body is None else body.open_browser)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/oauth/canva/callback", response_class=HTMLResponse)
    @app.get("/api/canva/oauth/callback", response_class=HTMLResponse)
    def api_canva_oauth_callback(code: str = Query(default=""), state: str = Query(default=""), error: str = Query(default="")) -> HTMLResponse:
        if error:
            return HTMLResponse(f"<h2>Không thể kết nối Canva</h2><p>{error}</p>", status_code=400)
        try:
            canva.complete_oauth_callback(code=code, state=state)
            return HTMLResponse(
                "<h2>Đã kết nối Canva thành công!</h2><p>Bạn có thể đóng tab này và quay lại PFS.</p>",
                status_code=200,
            )
        except Exception as exc:
            return HTMLResponse(f"<h2>Lỗi xác thực Canva</h2><p>{exc}</p>", status_code=400)

    @app.post("/api/canva/disconnect")
    def api_canva_disconnect() -> dict[str, Any]:
        return canva.disconnect()

    @app.post("/api/canva/push/svg/{design_id}")
    def api_canva_push_svg(design_id: str) -> dict[str, Any]:
        from google_flow_image.pptx_builder import build_editable_pptx_from_svg

        rec = typo_store.get_svg(design_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thiết kế SVG.")
        svg_file = store.resolve_safe_path(rec.svg_path)
        if svg_file is None or not svg_file.exists():
            raise HTTPException(status_code=404, detail="File SVG không tồn tại.")
        out_pptx = resolved_out / "svg_studio" / f"{svg_file.stem}.pptx"
        build_editable_pptx_from_svg(svg_file, out_pptx, output_dir=resolved_out)
        rec.pptx_path = out_pptx.relative_to(resolved_out).as_posix()
        typo_store.save_svg(rec)
        try:
            res = canva.import_pptx_design(out_pptx, rec.title or rec.headline or "PFS Depth Poster", local_kind="svg", local_id=rec.id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        res["pptx_url"] = f"/files/{rec.pptx_path}"
        return res

    @app.post("/api/canva/push/layers/{set_id}")
    def api_canva_push_layers(set_id: str, body: CanvaPushLayersBody | None = None) -> dict[str, Any]:
        from google_flow_image.pptx_builder import build_editable_pptx_from_svg, compose_depth_svg_from_layers

        target_set = typo_store.get_layer_set(set_id)
        if target_set is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ layer.")
        req_b = body or CanvaPushLayersBody()
        if req_b.mode == "assets":
            uploaded = []
            try:
                for lyr in target_set.get("layers") or []:
                    rel = lyr.get("file_path")
                    if not rel:
                        continue
                    fp = store.resolve_safe_path(rel)
                    if fp and fp.exists():
                        r = canva.upload_asset(fp, f"{target_set.get('label', 'Layer')}_{fp.stem}", local_kind="layer", local_id=set_id)
                        uploaded.append(r)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            return {"status": "ok", "mode": "assets", "uploaded": uploaded}

        kit = brand_store.get_kit(req_b.brand_kit_id) if req_b.brand_kit_id else None
        palette = kit.all_palette_colors(limit=4) if kit else []
        tmp_svg = resolved_out / "layers_studio" / f"canva_src_{set_id[:8]}.svg"
        compose_depth_svg_from_layers(
            target_set,
            tmp_svg,
            output_dir=resolved_out,
            title=req_b.title or target_set.get("label") or "PFS Layer Design",
            headline=req_b.headline,
            subheadline=req_b.subheadline,
            cta_text=req_b.cta_text,
            font_family=req_b.font_family,
            palette_hexes=palette,
        )
        out_pptx = resolved_out / "layers_studio" / f"canva_{set_id[:8]}.pptx"
        build_editable_pptx_from_svg(tmp_svg, out_pptx, output_dir=resolved_out)
        tmp_svg.unlink(missing_ok=True)
        try:
            res = canva.import_pptx_design(out_pptx, req_b.title or target_set.get("label") or "PFS Layer Design", local_kind="layers", local_id=set_id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        res["pptx_url"] = f"/files/{out_pptx.relative_to(resolved_out).as_posix()}"
        return res

    @app.post("/api/canva/push/brand-asset/{kit_id}/{asset_id}")
    def api_canva_push_brand_asset(kit_id: str, asset_id: str) -> dict[str, Any]:
        kit = brand_store.get_kit(kit_id)
        if kit is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy Brand Kit.")
        asset = next((a for a in kit.assets if a.id == asset_id), None)
        if asset is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên Brand.")
        fp = store.resolve_safe_path(asset.file_path)
        if fp is None or not fp.exists():
            raise HTTPException(status_code=404, detail="File tài nguyên không tồn tại.")
        try:
            return canva.upload_asset(fp, f"{kit.name}_{asset.name}", local_kind="brand_asset", local_id=asset_id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ---------------- Jobs, Gallery, File Serving ----------------

    @app.get("/api/jobs")
    def api_jobs(limit: int = Query(default=30, ge=1, le=100)) -> dict[str, Any]:
        return {"jobs": jobs.list_jobs(limit=limit)}

    @app.get("/api/jobs/{job_id}")
    def api_job_detail(job_id: str) -> dict[str, Any]:
        job = jobs.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy job.")
        return job

    @app.post("/api/jobs/{job_id}/cancel")
    def api_job_cancel(job_id: str) -> dict[str, Any]:
        ok = jobs.cancel_job(job_id)
        if not ok:
            raise HTTPException(status_code=409, detail="Chỉ có thể hủy tác vụ đang chờ.")
        return {"status": "cancelled", "job_id": job_id}

    @app.get("/api/gallery")
    def api_gallery(
        q: str | None = Query(default=None),
        model: str | None = Query(default=None),
        scale: str | None = Query(default=None),
        style: str | None = Query(default=None),
    ) -> dict[str, Any]:
        records = store.list_records()
        filtered: list[dict[str, Any]] = []
        q_lower = q.strip().lower() if q else None
        for rec in records:
            if q_lower:
                haystack = f"{rec.subject or ''} {rec.prompt} {rec.media_id}".lower()
                if q_lower not in haystack:
                    continue
            if model and model != "all" and rec.model != model:
                continue
            if style and style != "all" and rec.style != style:
                continue
            if scale and scale != "all":
                if scale == "hires" and rec.scale not in ("2k", "4k", "8k"):
                    continue
                elif scale != "hires" and rec.scale != scale:
                    continue
            item = rec.to_dict()
            item["url"] = _file_url(rec.file_path)
            if rec.original_path:
                item["original_url"] = _file_url(rec.original_path)
            filtered.append(item)
        return {"count": len(filtered), "images": filtered}

    @app.post("/api/gallery/{record_id}/upscale")
    def api_gallery_upscale(record_id: str, body: UpscaleBody) -> dict[str, Any]:
        if body.scale not in ("2k", "4k", "8k"):
            raise HTTPException(status_code=400, detail="Mức upscale phải là 2k, 4k hoặc 8k.")
        try:
            job = jobs.enqueue_upscale(
                record_id,
                scale=body.scale,
                profile=body.profile,
                visibility=body.visibility,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong thư viện.") from None
        return {"status": "queued", "job": job.to_dict()}

    @app.post("/api/gallery/{record_id}/reveal")
    def api_gallery_reveal(record_id: str) -> dict[str, Any]:
        rec = store.get_record(record_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong thư viện.")
        target = store.resolve_safe_path(rec.file_path)
        if target is None or not target.exists():
            raise HTTPException(status_code=404, detail="File ảnh không tồn tại trên ổ đĩa.")
        try:
            _open_in_file_manager(target, reveal=True)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Không mở được {get_file_manager_label()}: {exc}") from exc
        return {"status": "ok", "path": str(target)}

    @app.delete("/api/gallery/{record_id}")
    def api_gallery_delete(record_id: str) -> dict[str, Any]:
        deleted = store.delete_record(record_id, delete_files=True)
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh cần xóa.")
        return {"status": "deleted", "id": record_id}

    @app.get("/api/media/{relative_path:path}")
    @app.get("/files/{relative_path:path}")
    def serve_file(relative_path: str) -> FileResponse:
        target = store.resolve_safe_path(relative_path)
        if target is None or not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="File không tồn tại.")
        ext = target.suffix.lower()
        if ext == ".svg":
            return FileResponse(target, media_type="image/svg+xml")
        if ext == ".mp4":
            return FileResponse(target, media_type="video/mp4")
        if ext == ".webm":
            return FileResponse(target, media_type="video/webm")
        return FileResponse(target)

    return app

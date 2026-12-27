"""FastAPI local Web Studio server wrapping the headless gflow-cli pipeline."""

from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from google_flow_image import __version__
from google_flow_image.config import (
    ASPECT_RATIOS,
    DEFAULT_OUTPUT_DIR,
    MODELS,
    UPSCALE_OPTIONS,
    VisibilityMode,
    get_headless_warning,
)
from google_flow_image.prompt_builder import compose_prompt, get_builder_catalog
from google_flow_image.runner import (
    GenerateRequest,
    RunnerError,
    check_gflow_status,
    generate_and_upscale,
    upscale_existing_record,
)
from google_flow_image.storage import HistoryStore

STATIC_DIR = Path(__file__).parent / "static"


class GenerateBody(BaseModel):
    prompt: str | None = None
    prompts: list[str] | None = None
    subject: str | None = None
    category: str | None = None
    style: str | None = None
    lighting: str | None = None
    camera: str | None = None
    mood: str | None = None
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


@dataclass
class JobState:
    id: str
    kind: str  # "generate" | "upscale"
    prompt: str
    model: str
    aspect: str
    count: int
    upscale: str
    display_title: str = ""
    category: str | None = None
    style: str | None = None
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

    def __init__(self, output_dir: Path, store: HistoryStore) -> None:
        self.output_dir = output_dir.resolve()
        self.store = store
        self._jobs: dict[str, JobState] = {}
        self._order: list[str] = []
        self._lock = threading.Lock()
        self._queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._worker = threading.Thread(target=self._run_loop, name="flow-img-worker", daemon=True)
        self._worker.start()

    def enqueue_generate(self, req: GenerateRequest) -> JobState:
        job_id = str(uuid.uuid4())
        job = JobState(
            id=job_id,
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
        with self._lock:
            self._jobs[job_id] = job
            self._order.insert(0, job_id)
            self._trim_locked()
        self._queue.put((job_id, ("generate", req)))
        return job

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
        job_id = str(uuid.uuid4())
        label = rec.subject or rec.prompt
        job = JobState(
            id=job_id,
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
        with self._lock:
            self._jobs[job_id] = job
            self._order.insert(0, job_id)
            self._trim_locked()
        self._queue.put(
            (
                job_id,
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
        )
        return job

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

    def _trim_locked(self, max_keep: int = 100) -> None:
        while len(self._order) > max_keep:
            old_id = self._order.pop()
            self._jobs.pop(old_id, None)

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
            try:
                with self._lock:
                    job = self._jobs.get(job_id)
                    if not job or job.status == "cancelled":
                        continue
                    job.status = "running"
                    job.stage = "Đang khởi chạy pipeline headless..."
                    job.progress = 8

                started = time.monotonic()
                kind, payload = task

                if kind == "generate":
                    req: GenerateRequest = payload
                    records = generate_and_upscale(
                        req,
                        output_dir=self.output_dir,
                        store=self.store,
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                        on_stage=lambda st, pct, jid=job_id: self._set_stage(jid, st, pct),
                    )
                    done_records = [r.to_dict() for r in records]
                else:
                    self._set_stage(job_id, f"Đang upscale ảnh lên {payload['scale'].upper()} (headless)...", 40)
                    updated = upscale_existing_record(
                        payload["record_id"],
                        scale=payload["scale"],
                        output_dir=self.output_dir,
                        store=self.store,
                        profile=payload["profile"],
                        visibility=payload["visibility"],
                        on_log=lambda line, jid=job_id: self._append_log(jid, line),
                    )
                    done_records = [updated.to_dict()]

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
            except Exception as exc:
                self._append_log(job_id, f"[error] Lỗi không mong đợi: {exc}")
                with self._lock:
                    job = self._jobs.get(job_id)
                    if job:
                        job.status = "error"
                        job.stage = "Thất bại"
                        job.error = str(exc)
                        job.finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            finally:
                self._queue.task_done()


def _open_in_file_manager(path: Path, *, reveal: bool = False) -> None:
    """Open a folder or reveal a file in macOS Finder / Windows Explorer / Linux file manager."""
    if sys.platform == "darwin":
        cmd = ["open", "-R", str(path)] if reveal else ["open", str(path)]
    elif sys.platform.startswith("win"):
        cmd = ["explorer", f"/select,{path}"] if reveal else ["explorer", str(path)]
    else:
        target = path.parent if reveal else path
        cmd = ["xdg-open", str(target)]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def create_app(output_dir: Path = DEFAULT_OUTPUT_DIR, *, desktop_mode: bool = False) -> FastAPI:
    resolved_out = output_dir.resolve()
    resolved_out.mkdir(parents=True, exist_ok=True)
    store = HistoryStore(resolved_out)
    jobs = JobManager(resolved_out, store)

    app = FastAPI(title="Google Flow Image Studio", version=__version__)
    app.state.output_dir = resolved_out
    app.state.store = store
    app.state.jobs = jobs
    app.state.desktop_mode = desktop_mode

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse("<h1>Google Flow Image Studio</h1><p>Missing static/index.html</p>")
        return HTMLResponse(index_file.read_text(encoding="utf-8"))

    @app.get("/api/meta")
    def api_meta() -> dict[str, Any]:
        return {
            "version": __version__,
            "platform": sys.platform,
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
            "builder": get_builder_catalog(),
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
        """Launch the one-time interactive `gflow auth login --browser chrome` from the Mac app."""
        gflow_bin = shutil.which("gflow")
        if not gflow_bin:
            raise HTTPException(
                status_code=400,
                detail="Chưa tìm thấy bộ kết nối Google Flow trên máy. Hãy chạy bộ cài đặt macOS trước.",
            )
        cmd = [gflow_bin, "auth", "login", "--browser", "chrome"]
        if profile:
            cmd.extend(["--profile", profile])
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Không mở được cửa sổ đăng nhập Google: {exc}") from exc
        return {
            "status": "launched",
            "message": "Đã mở cửa sổ đăng nhập Google. Sau khi đăng nhập xong, ứng dụng sẽ tự động sẵn sàng!",
        }

    @app.get("/api/status")
    def api_status(profile: str | None = Query(default=None)) -> dict[str, Any]:
        return check_gflow_status(profile=profile).to_dict()

    @app.post("/api/generate")
    def api_generate(body: GenerateBody) -> dict[str, Any]:
        if body.model not in MODELS:
            raise HTTPException(status_code=400, detail=f"Model không hợp lệ: {body.model}")
        if body.aspect not in ASPECT_RATIOS:
            raise HTTPException(status_code=400, detail=f"Tỷ lệ không hợp lệ: {body.aspect}")
        if body.upscale not in UPSCALE_OPTIONS:
            raise HTTPException(status_code=400, detail=f"Mức upscale không hợp lệ: {body.upscale}")

        items_to_run: list[tuple[str, str | None]] = []  # (final_prompt, display_subject)

        if body.prompts:
            for raw_line in body.prompts:
                cleaned = (raw_line or "").strip()
                if not cleaned:
                    continue
                if body.category or body.style or body.lighting or body.camera or body.mood:
                    composed = compose_prompt(
                        cleaned,
                        category=body.category,
                        style=body.style,
                        lighting=body.lighting,
                        camera=body.camera,
                        mood=body.mood,
                    )
                    items_to_run.append((composed, cleaned))
                else:
                    items_to_run.append((cleaned, cleaned))

        if body.prompt and body.prompt.strip():
            items_to_run.append((body.prompt.strip(), (body.subject or "").strip() or None))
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
            items_to_run.append((composed, subj))

        if not items_to_run:
            raise HTTPException(status_code=400, detail="Vui lòng nhập ý tưởng ảnh bạn muốn tạo.")

        created: list[dict[str, Any]] = []
        warning = get_headless_warning(body.model, body.aspect, body.count)
        for final_prompt, display_subject in items_to_run:
            req = GenerateRequest(
                prompt=final_prompt,
                subject=display_subject,
                category=body.category or None,
                style=body.style or None,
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
        }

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
            item["url"] = f"/files/{rec.file_path}"
            if rec.original_path:
                item["original_url"] = f"/files/{rec.original_path}"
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
            raise HTTPException(status_code=500, detail=f"Không mở được Finder: {exc}") from exc
        return {"status": "ok", "path": str(target)}

    @app.delete("/api/gallery/{record_id}")
    def api_gallery_delete(record_id: str) -> dict[str, Any]:
        deleted = store.delete_record(record_id, delete_files=True)
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh cần xóa.")
        return {"status": "deleted", "id": record_id}

    @app.get("/files/{relative_path:path}")
    def serve_file(relative_path: str) -> FileResponse:
        target = store.resolve_safe_path(relative_path)
        if target is None or not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="File không tồn tại.")
        return FileResponse(target)

    return app

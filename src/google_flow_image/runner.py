"""Core headless gflow-cli runner: auth check, generate (t2i), and automatic 2K upscale."""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from google_flow_image.config import (
    DEFAULT_OUTPUT_DIR,
    VisibilityMode,
    build_headless_env,
    get_headless_warning,
)
from google_flow_image.platform_os import windows_no_window_creationflags
from google_flow_image.storage import (
    HistoryStore,
    ImageRecord,
    read_image_info,
    slugify_prompt,
)

LogCallback = Callable[[str], None]
StageCallback = Callable[[str, int], None]  # (message, percent 0-100)


class RunnerError(RuntimeError):
    """Structured failure raised by the headless gflow pipeline."""

    def __init__(
        self,
        message: str,
        *,
        exit_code: int = 1,
        retryable: bool = False,
        retry_after: float | None = None,
        hint: str | None = None,
        raw_error: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.retryable = retryable
        self.retry_after = retry_after
        self.hint = hint
        self.raw_error = raw_error


@dataclass
class GenerateRequest:
    prompt: str
    model: str = "nano2"
    aspect: str = "16:9"
    count: int = 1
    upscale: str = "2k"  # "none", "2k", "4k", "8k"
    keep_original: bool = True
    project_id: str | None = None
    profile: str | None = None
    visibility: VisibilityMode = "headless"
    max_retries: int = 2
    retry_delay: float = 5.0
    demo: bool = False
    subject: str | None = None
    category: str | None = None
    style: str | None = None
    reference_paths: list[str] = field(default_factory=list)


@dataclass
class AuthStatus:
    gflow_installed: bool
    gflow_path: str | None = None
    gflow_version: str | None = None
    authenticated: bool = False
    profile: str | None = None
    details: dict[str, str] = field(default_factory=dict)
    message: str = ""
    raw_output: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "gflow_installed": self.gflow_installed,
            "gflow_path": self.gflow_path,
            "gflow_version": self.gflow_version,
            "authenticated": self.authenticated,
            "profile": self.profile,
            "details": self.details,
            "message": self.message,
            "raw_output": self.raw_output,
        }


def extract_json_payload(text: str) -> dict[str, Any] | None:
    """Extract the top-level JSON object emitted by `gflow ... --json`."""
    stripped = text.strip()
    if not stripped:
        return None
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: scan for the last valid JSON object in stdout (handles stray log lines)
    decoder = json.JSONDecoder()
    last_obj: dict[str, Any] | None = None
    idx = 0
    while idx < len(stripped):
        brace = stripped.find("{", idx)
        if brace == -1:
            break
        try:
            obj, end = decoder.raw_decode(stripped, brace)
            if isinstance(obj, dict):
                last_obj = obj
            idx = end
        except json.JSONDecodeError:
            idx = brace + 1
    return last_obj


def _parse_gflow_error(
    payload: dict[str, Any] | None,
    stderr: str,
    returncode: int,
) -> RunnerError:
    """Convert a gflow JSON error envelope or stderr text into a RunnerError."""
    if payload and payload.get("status") == "fail":
        err = payload.get("error") or {}
        title = err.get("title") or err.get("class") or "gflow error"
        detail = err.get("detail") or stderr.strip() or f"Exit code {returncode}"
        hint = err.get("remediation_hint")
        retryable = bool(err.get("retryable", False))
        retry_after = err.get("retry_after")
        exit_code = int(err.get("exit_code") or returncode or 1)
        if exit_code == 4:
            retryable = True
        combined_err = f"{title} {detail} {hint or ''}".lower()
        if any(tok in combined_err for tok in ("refused", "cooldown", "account_safety", "browser-visibility headed")):
            retryable = False
            hint = (
                "Google Flow tạm từ chối chế độ chạy ngầm (0 credit bị trừ). "
                "Bạn có thể bấm 'Thử lại (Mở trình duyệt)' (chế độ headed), dùng 'Tách nhanh Offline', "
                "hoặc chờ nghỉ một lúc rồi thử lại để bảo vệ tài khoản."
            )
        if exit_code == 22 and not hint:
            hint = "Tài khoản Free chỉ hỗ trợ upscale 2K (0 credit). 4K/8K yêu cầu gói Google AI Pro/Ultra."
        if err.get("next_action") == "reauth" and not hint:
            hint = "Phiên đăng nhập chưa có hoặc đã hết hạn. Hãy chạy: gflow auth login --browser chrome"
        return RunnerError(
            f"{title}: {detail}",
            exit_code=exit_code,
            retryable=retryable,
            retry_after=float(retry_after) if retry_after is not None else None,
            hint=hint,
            raw_error=err,
        )

    msg = stderr.strip() or f"gflow exited with code {returncode}"
    msg_low = msg.lower()
    is_refusal = any(tok in msg_low for tok in ("refused", "cooldown", "account_safety", "browser-visibility headed"))
    retryable = (not is_refusal) and (returncode == 4 or "429" in msg or "RESOURCE_EXHAUSTED" in msg)
    hint = None
    if is_refusal:
        hint = (
            "Google Flow tạm từ chối chế độ chạy ngầm (0 credit bị trừ). "
            "Hãy bấm 'Thử lại (Mở trình duyệt)' hoặc chọn 'Tách nhanh Offline', tránh bấm chạy ngầm liên tục khi tài khoản đang cooldown."
        )
    elif returncode == 3 or "auth login" in msg_low or "no profile" in msg_low:
        hint = "Chạy 1 lần trên máy cá nhân: gflow auth login --browser chrome"
    return RunnerError(msg, exit_code=returncode or 1, retryable=retryable, hint=hint)


def _find_gflow() -> str | None:
    return shutil.which("gflow")


def check_gflow_status(profile: str | None = None, timeout: int = 45) -> AuthStatus:
    """Check whether `gflow` is installed and has an active authenticated Flow session."""
    gflow_bin = _find_gflow()
    if not gflow_bin:
        return AuthStatus(
            gflow_installed=False,
            authenticated=False,
            message=(
                "Chưa cài đặt `gflow-cli` trên máy này. "
                "Cài nhanh bằng: uv tool install gflow-cli && "
                "uv tool run --from gflow-cli playwright install chromium"
            ),
        )

    version: str | None = None
    try:
        v_proc = subprocess.run(
            [gflow_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            env=build_headless_env(),
            **({"creationflags": flags} if (flags := windows_no_window_creationflags()) else {}),
        )
        if v_proc.returncode == 0:
            version = v_proc.stdout.strip().splitlines()[-1].strip()
    except Exception:
        pass

    cmd = [gflow_bin, "auth", "status"]
    if profile:
        cmd.extend(["--profile", profile])

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=build_headless_env(),
            **({"creationflags": flags} if (flags := windows_no_window_creationflags()) else {}),
        )
    except subprocess.TimeoutExpired:
        return AuthStatus(
            gflow_installed=True,
            gflow_path=gflow_bin,
            gflow_version=version,
            authenticated=False,
            profile=profile,
            message="Kiểm tra phiên Flow bị quá thời gian (timeout). Kiểm tra lại mạng và thử lại.",
        )

    combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
    details: dict[str, str] = {}
    for line in combined.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            key = k.strip().lower().replace(" ", "_")
            if key and len(key) < 40:
                details[key] = v.strip()

    authenticated = proc.returncode == 0
    resolved_profile = profile or details.get("profile") or details.get("name")
    if authenticated:
        msg = "Đã kết nối Google Flow (sẵn sàng chạy headless 0 credit)."
    else:
        msg = (
            "Chưa đăng nhập Google Flow hoặc phiên đã hết hạn. "
            "Mở terminal chạy 1 lần: gflow auth login --browser chrome"
        )

    return AuthStatus(
        gflow_installed=True,
        gflow_path=gflow_bin,
        gflow_version=version,
        authenticated=authenticated,
        profile=resolved_profile,
        details=details,
        message=msg,
        raw_output=combined,
    )


def _demo_dimensions(aspect: str, scale: str) -> tuple[int, int]:
    base_map = {
        "16:9": (1376, 768),
        "9:16": (768, 1376),
        "1:1": (1024, 1024),
        "4:3": (1200, 896),
        "3:4": (896, 1200),
    }
    w, h = base_map.get(aspect, (1376, 768))
    mult = {"1k": 1, "none": 1, "2k": 2, "4k": 3, "8k": 4}.get(scale, 2)
    return (w * mult, h * mult)


def _render_demo_image(dest: Path, prompt: str, aspect: str, scale: str, seed: int) -> None:
    """Create a rich high-res procedural PNG locally so users can test CLI & UI offline."""
    w, h = _demo_dimensions(aspect, scale)
    digest = hashlib.sha256(f"{prompt}:{seed}:{scale}".encode("utf-8")).digest()

    c1 = (24 + digest[0] % 80, 28 + digest[1] % 90, 58 + digest[2] % 120)
    c2 = (80 + digest[3] % 140, 40 + digest[4] % 120, 90 + digest[5] % 130)
    c3 = (170 + digest[6] % 80, 110 + digest[7] % 120, 70 + digest[8] % 140)

    # Render fast at a clean base canvas then LANCZOS upscale to exact target resolution
    small_w = max(320, w // 4)
    small_h = max(320, h // 4)
    img = Image.new("RGB", (small_w, small_h))
    px = img.load()
    for y in range(small_h):
        ty = y / max(1, small_h - 1)
        for x in range(small_w):
            tx = x / max(1, small_w - 1)
            wave = 0.5 + 0.5 * math.sin((tx * 3.1 + ty * 2.2) * math.pi + digest[9] / 40.0)
            r = int(c1[0] * (1 - tx) * (1 - ty) + c2[0] * tx * (1 - ty * 0.4) + c3[0] * wave * ty)
            g = int(c1[1] * (1 - tx) * (1 - ty) + c2[1] * tx * (1 - ty * 0.4) + c3[1] * wave * ty)
            b = int(c1[2] * (1 - tx) * (1 - ty) + c2[2] * tx * (1 - ty * 0.4) + c3[2] * wave * ty)
            px[x, y] = (min(255, r), min(255, g), min(255, b))

    img = img.resize((w, h), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(img, "RGBA")
    # Decorative subtle luminous circles
    for idx in range(3):
        cx = int(w * (0.2 + ((digest[10 + idx] % 60) / 100.0)))
        cy = int(h * (0.2 + ((digest[13 + idx] % 60) / 100.0)))
        rad = int(min(w, h) * (0.12 + (digest[16 + idx] % 16) / 100.0))
        draw.ellipse(
            (cx - rad, cy - rad, cx + rad, cy + rad),
            fill=(255, 255, 255, 22),
            outline=(255, 255, 255, 55),
            width=max(2, w // 700),
        )

    # Bottom translucent metadata ribbon
    bar_h = max(64, h // 16)
    draw.rectangle((0, h - bar_h, w, h), fill=(10, 12, 18, 175))
    label = f"DEMO · {scale.upper()} ({w}x{h}) · {prompt[:72]}"
    draw.text((max(24, w // 45), h - bar_h + max(18, bar_h // 3)), label, fill=(240, 244, 255, 235))

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="PNG", optimize=False)


def _run_subprocess_with_retries(
    cmd: list[str],
    *,
    env: dict[str, str],
    max_retries: int,
    retry_delay: float,
    on_log: LogCallback | None = None,
    timeout: int = 360,
) -> dict[str, Any]:
    """Execute a `gflow ... --json` command with structured retry/backoff."""
    attempt = 0
    while True:
        attempt += 1
        if on_log:
            on_log(f"$ {' '.join(cmd)}")
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=timeout,
                **({"creationflags": flags} if (flags := windows_no_window_creationflags()) else {}),
            )
        except subprocess.TimeoutExpired as exc:
            err = RunnerError(
                f"Lệnh gflow quá thời gian ({timeout}s).",
                exit_code=124,
                retryable=True,
            )
            if attempt <= max_retries:
                wait = retry_delay * (2 ** (attempt - 1))
                if on_log:
                    on_log(f"[retry {attempt}/{max_retries}] Timeout, thử lại sau {wait:.0f}s...")
                time.sleep(wait)
                continue
            raise err from exc

        payload = extract_json_payload(proc.stdout)
        if proc.returncode == 0 and payload and payload.get("status") != "fail":
            return payload

        err = _parse_gflow_error(payload, proc.stderr or proc.stdout, proc.returncode)
        if err.retryable and attempt <= max_retries:
            wait = err.retry_after if err.retry_after else retry_delay * (2 ** (attempt - 1))
            if on_log:
                on_log(f"[retry {attempt}/{max_retries}] {err} -> thử lại sau {wait:.1f}s...")
            time.sleep(wait)
            continue
        raise err


def _copy_final_asset(src: Path, dest_dir: Path, stem: str) -> Path:
    """Copy a generated or upscaled image into the organized date folder preserving extension."""
    ext = src.suffix.lower() or ".png"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{stem}{ext}"
    counter = 1
    while dest.exists():
        dest = dest_dir / f"{stem}_{counter}{ext}"
        counter += 1
    shutil.copy2(src, dest)
    return dest


def generate_and_upscale(
    req: GenerateRequest,
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    store: HistoryStore | None = None,
    on_log: LogCallback | None = None,
    on_stage: StageCallback | None = None,
) -> list[ImageRecord]:
    """Run headless image generation followed by automatic hi-res upscale (default 2K, 0 credit)."""
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if store is None:
        store = HistoryStore(output_dir)

    prompt = req.prompt.strip()
    if not prompt:
        raise RunnerError("Prompt không được để trống.", exit_code=2)

    advisory = get_headless_warning(req.model, req.aspect, req.count)
    if advisory and on_log:
        on_log(f"[info] {advisory}")

    today_dir = output_dir / date.today().isoformat()
    slug = slugify_prompt(prompt)

    # Demo mode: offline synthetic pipeline for testing UI & CLI without Flow auth
    if req.demo:
        if on_stage:
            on_stage("Đang vẽ ý tưởng của bạn...", 28)
        if on_log:
            on_log(f"[demo] Tạo {req.count} ảnh ({req.model}, {req.aspect}) ở chế độ xem thử...")
        time.sleep(0.35)

        records: list[ImageRecord] = []
        demo_project = req.project_id or str(uuid.uuid4())
        for idx in range(req.count):
            media_id = str(uuid.uuid4())
            short_id = media_id[:8]
            seed = int.from_bytes(uuid.uuid4().bytes[:4], "big") % 9999999

            raw_dest = today_dir / f"{slug}_{short_id}_1k.png"
            _render_demo_image(raw_dest, req.subject or prompt, req.aspect, "1k", seed)

            final_path = raw_dest
            final_scale = "1k"
            orig_rel: str | None = None

            if req.upscale != "none":
                if on_stage:
                    pct = 58 + int((idx + 1) / max(1, req.count) * 37)
                    on_stage(f"Đang nâng độ nét lên {req.upscale.upper()}...", pct)
                if on_log:
                    on_log(f"[demo] Upscale {media_id} -> {req.upscale.upper()} (direct · headless)...")
                time.sleep(0.3)
                up_dest = today_dir / f"{slug}_{short_id}_{req.upscale}.png"
                _render_demo_image(up_dest, req.subject or prompt, req.aspect, req.upscale, seed)
                final_path = up_dest
                final_scale = req.upscale
                if req.keep_original:
                    orig_rel = raw_dest.relative_to(output_dir).as_posix()
                else:
                    raw_dest.unlink(missing_ok=True)

            w, h, size = read_image_info(final_path)
            rec = ImageRecord(
                id=str(uuid.uuid4()),
                media_id=media_id,
                project_id=demo_project,
                prompt=prompt,
                model=req.model,
                aspect=req.aspect,
                scale=final_scale,
                file_path=final_path.relative_to(output_dir).as_posix(),
                original_path=orig_rel,
                width=w,
                height=h,
                file_bytes=size,
                seed=seed,
                route="direct",
                visibility="headless",
                subject=req.subject,
                category=req.category,
                style=req.style,
                demo=True,
            )
            store.add_record(rec)
            records.append(rec)
            if on_log:
                on_log(f"[done] Lưu {rec.file_path} ({w}x{h}, {size / 1024:.0f} KB)")

        if on_stage:
            on_stage("Hoàn tất!", 100)
        return records

    # Live gflow-cli headless pipeline
    gflow_bin = _find_gflow()
    if not gflow_bin:
        raise RunnerError(
            "Không tìm thấy lệnh `gflow` trong PATH.",
            exit_code=127,
            hint=(
                "Cài `gflow-cli` trước: uv tool install gflow-cli && "
                "uv tool run --from gflow-cli playwright install chromium && "
                "gflow auth login --browser chrome"
            ),
        )

    env = build_headless_env(visibility=req.visibility)
    staging_raw = output_dir / ".staging" / "raw"
    staging_up = output_dir / ".staging" / "upscaled"
    staging_raw.mkdir(parents=True, exist_ok=True)
    staging_up.mkdir(parents=True, exist_ok=True)

    refs = [r for r in req.reference_paths if r and str(r).strip()]
    subcommand = "i2i" if refs else "t2i"
    t2i_cmd = [
        gflow_bin,
        "image",
        subcommand,
        prompt,
    ]
    for ref in refs[:14]:
        t2i_cmd.extend(["--ref", str(ref)])
    t2i_cmd.extend(
        [
            "--model",
            req.model,
            "--aspect",
            req.aspect,
            "-n",
            str(req.count),
            "--browser-visibility",
            req.visibility,
            "--out",
            str(staging_raw),
            "--json",
        ]
    )
    if req.project_id:
        t2i_cmd.extend(["--project", req.project_id])
    if req.profile:
        t2i_cmd.extend(["--profile", req.profile])

    if on_stage:
        on_stage("Đang vẽ ý tưởng của bạn...", 24)

    t2i_payload = _run_subprocess_with_retries(
        t2i_cmd,
        env=env,
        max_retries=req.max_retries,
        retry_delay=req.retry_delay,
        on_log=on_log,
    )

    project_id = str(t2i_payload.get("project_id") or req.project_id or "")
    images = t2i_payload.get("images") or []
    if not images:
        raise RunnerError("gflow trả về danh sách ảnh rỗng.", exit_code=1)

    records = []
    total = len(images)
    for idx, img_item in enumerate(images):
        media_id = str(img_item.get("media_name") or "")
        short_id = media_id[:8] if media_id else uuid.uuid4().hex[:8]
        local_raw = Path(str(img_item.get("local_path") or ""))
        seed = img_item.get("seed")
        route = t2i_payload.get("route")
        vis = t2i_payload.get("visibility") or req.visibility

        saved_raw: Path | None = None
        if local_raw.exists():
            saved_raw = _copy_final_asset(local_raw, today_dir, f"{slug}_{short_id}_1k")
            local_raw.unlink(missing_ok=True)

        final_path = saved_raw
        final_scale = "1k"
        orig_rel: str | None = None

        if req.upscale != "none" and media_id:
            if on_stage:
                pct = 55 + int(((idx + 0.5) / total) * 40)
                suffix = f" ({idx + 1}/{total})" if total > 1 else ""
                on_stage(f"Đang nâng độ nét lên {req.upscale.upper()}{suffix}...", pct)
            up_cmd = [
                gflow_bin,
                "image",
                "upscale",
                media_id,
                "--scale",
                req.upscale,
                "--out",
                str(staging_up),
                "--json",
            ]
            if project_id:
                up_cmd.extend(["--project", project_id])
            if req.profile:
                up_cmd.extend(["--profile", req.profile])

            try:
                up_payload = _run_subprocess_with_retries(
                    up_cmd,
                    env=env,
                    max_retries=req.max_retries,
                    retry_delay=req.retry_delay,
                    on_log=on_log,
                )
                up_src = Path(str(up_payload.get("path") or ""))
                if up_src.exists():
                    final_path = _copy_final_asset(up_src, today_dir, f"{slug}_{short_id}_{req.upscale}")
                    up_src.unlink(missing_ok=True)
                    final_scale = req.upscale
                    route = up_payload.get("route") or route
                    vis = up_payload.get("visibility") or vis
                    if saved_raw and saved_raw.exists():
                        if req.keep_original:
                            orig_rel = saved_raw.relative_to(output_dir).as_posix()
                        else:
                            saved_raw.unlink(missing_ok=True)
            except RunnerError as up_err:
                # Keep the 1K original safely instead of losing generated work
                if on_log:
                    on_log(
                        f"[warn] Upscale {req.upscale.upper()} thất bại cho {media_id}: {up_err}. "
                        "Đã giữ lại ảnh 1K gốc."
                    )
                    if up_err.hint:
                        on_log(f"[hint] {up_err.hint}")
                if final_path is None:
                    raise

        if final_path is None or not final_path.exists():
            raise RunnerError(f"Không tìm thấy file ảnh đầu ra cho media_id={media_id}.", exit_code=1)

        w, h, size = read_image_info(final_path)
        rec = ImageRecord(
            id=str(uuid.uuid4()),
            media_id=media_id,
            project_id=project_id,
            prompt=prompt,
            model=req.model,
            aspect=req.aspect,
            scale=final_scale,
            file_path=final_path.relative_to(output_dir).as_posix(),
            original_path=orig_rel,
            width=w,
            height=h,
            file_bytes=size,
            seed=seed,
            route=route,
            visibility=vis,
            subject=req.subject,
            category=req.category,
            style=req.style,
            demo=False,
        )
        store.add_record(rec)
        records.append(rec)
        if on_log:
            on_log(
                f"[done] Lưu {rec.file_path} ({w}x{h}, {size / 1024:.0f} KB, "
                f"scale={final_scale}, route={route}/{vis})"
            )

    if on_stage:
        on_stage("Hoàn tất!", 100)
    return records


def upscale_existing_record(
    record_id: str,
    *,
    scale: str = "2k",
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    store: HistoryStore | None = None,
    profile: str | None = None,
    visibility: VisibilityMode = "headless",
    max_retries: int = 2,
    on_log: LogCallback | None = None,
) -> ImageRecord:
    """Upscale an existing gallery record to 2K/4K/8K headlessly."""
    output_dir = output_dir.resolve()
    if store is None:
        store = HistoryStore(output_dir)

    rec = store.get_record(record_id)
    if rec is None:
        raise RunnerError(f"Không tìm thấy ảnh với ID '{record_id}'.", exit_code=2)

    today_dir = output_dir / date.today().isoformat()
    slug = slugify_prompt(rec.prompt)
    short_id = rec.media_id[:8] if rec.media_id else rec.id[:8]

    if rec.demo:
        up_dest = today_dir / f"{slug}_{short_id}_{scale}.png"
        _render_demo_image(up_dest, rec.prompt, rec.aspect, scale, rec.seed or 42)
        w, h, size = read_image_info(up_dest)
        updated = store.update_record(
            rec.id,
            original_path=rec.original_path or rec.file_path,
            file_path=up_dest.relative_to(output_dir).as_posix(),
            scale=scale,
            width=w,
            height=h,
            file_bytes=size,
        )
        assert updated is not None
        return updated

    gflow_bin = _find_gflow()
    if not gflow_bin:
        raise RunnerError("Không tìm thấy `gflow` trong PATH.", exit_code=127)

    staging_up = output_dir / ".staging" / "upscaled"
    staging_up.mkdir(parents=True, exist_ok=True)
    cmd = [
        gflow_bin,
        "image",
        "upscale",
        rec.media_id,
        "--scale",
        scale,
        "--out",
        str(staging_up),
        "--json",
    ]
    if rec.project_id:
        cmd.extend(["--project", rec.project_id])
    if profile:
        cmd.extend(["--profile", profile])

    payload = _run_subprocess_with_retries(
        cmd,
        env=build_headless_env(visibility=visibility),
        max_retries=max_retries,
        retry_delay=5.0,
        on_log=on_log,
    )
    up_src = Path(str(payload.get("path") or ""))
    if not up_src.exists():
        raise RunnerError("Upscale thành công nhưng không tìm thấy file đầu ra.", exit_code=1)

    dest = _copy_final_asset(up_src, today_dir, f"{slug}_{short_id}_{scale}")
    up_src.unlink(missing_ok=True)
    w, h, size = read_image_info(dest)
    updated = store.update_record(
        rec.id,
        original_path=rec.original_path or rec.file_path,
        file_path=dest.relative_to(output_dir).as_posix(),
        scale=scale,
        width=w,
        height=h,
        file_bytes=size,
        route=payload.get("route") or rec.route,
        visibility=payload.get("visibility") or rec.visibility,
    )
    assert updated is not None
    return updated


def _svg_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _aspect_to_svg_viewbox(aspect: str) -> tuple[int, int]:
    return {
        "16:9": (1280, 720),
        "9:16": (720, 1280),
        "1:1": (1024, 1024),
        "3:4": (900, 1200),
        "4:3": (1200, 900),
    }.get(aspect, (900, 1200))


def _render_demo_layered_svg(
    dest_svg: Path,
    *,
    title: str,
    headline: str,
    subheadline: str,
    cta_text: str,
    font_family: str,
    palette_hexes: list[str],
    aspect: str,
) -> None:
    """Create a real multi-layer self-contained SVG with live editable <text> nodes & z-stackable groups."""
    w, h = _aspect_to_svg_viewbox(aspect)
    c1 = palette_hexes[0] if len(palette_hexes) > 0 else "#1B4332"
    c2 = palette_hexes[1] if len(palette_hexes) > 1 else "#D4A373"
    c3 = palette_hexes[2] if len(palette_hexes) > 2 else "#FAEDCD"
    hl = _svg_escape(headline or title or "CRAFTED FOR CREATORS")
    sub = _svg_escape(subheadline or "Campaign Key Visual · Live Editable Typography")
    cta = _svg_escape(cta_text or "EXPLORE COLLECTION →")
    ff = _svg_escape(font_family or "Montserrat")

    cx, cy = w // 2, int(h * 0.52)
    r_main = int(min(w, h) * 0.24)
    hl_size = max(44, int(w * 0.068))
    sub_size = max(20, int(w * 0.025))
    cta_size = max(16, int(w * 0.021))

    svg_xml = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d111a"/>
      <stop offset="52%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="#0b0e16"/>
    </linearGradient>
    <radialGradient id="haloGrad" cx="50%" cy="48%" r="48%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="heroObj" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
  </defs>

  <g id="layer-background" data-layer-name="Nền &amp; Ánh sáng (Layer 0)">
    <rect width="{w}" height="{h}" fill="url(#bgGrad)"/>
    <circle cx="{cx}" cy="{cy}" r="{int(min(w, h) * 0.44)}" fill="url(#haloGrad)"/>
    <rect x="{int(w * 0.05)}" y="{int(h * 0.05)}" width="{int(w * 0.90)}" height="{int(h * 0.90)}" rx="24" fill="none" stroke="{c3}" stroke-opacity="0.16" stroke-width="2"/>
  </g>

  <g id="layer-typography-headline" data-layer-name="Tiêu đề chính (Live Text)">
    <text id="text-headline" x="{int(w * 0.08)}" y="{int(h * 0.19)}" fill="#FFFFFF" font-family="{ff}, -apple-system, sans-serif" font-size="{hl_size}" font-weight="800" letter-spacing="-1">{hl}</text>
  </g>

  <g id="layer-subject-hero" data-layer-name="Chủ thể chính (Foreground)">
    <circle cx="{cx}" cy="{cy + int(h * 0.04)}" r="{r_main}" fill="url(#heroObj)" fill-opacity="0.88"/>
    <circle cx="{cx - int(r_main * 0.25)}" cy="{cy - int(r_main * 0.22)}" r="{int(r_main * 0.34)}" fill="#FFFFFF" fill-opacity="0.22"/>
    <ellipse cx="{cx}" cy="{cy + int(r_main * 1.15)}" rx="{int(r_main * 0.78)}" ry="{int(r_main * 0.12)}" fill="#000000" fill-opacity="0.38"/>
  </g>

  <g id="layer-typography-sub" data-layer-name="Mô tả phụ (Live Text)">
    <text id="text-subheadline" x="{int(w * 0.08)}" y="{int(h * 0.25)}" fill="{c3}" font-family="{ff}, -apple-system, sans-serif" font-size="{sub_size}" font-weight="500">{sub}</text>
  </g>

  <g id="layer-typography-cta" data-layer-name="Nút CTA / Brand Lockup (Live Text)">
    <rect x="{int(w * 0.08)}" y="{int(h * 0.84)}" width="{int(w * 0.34)}" height="{int(cta_size * 2.5)}" rx="14" fill="{c2}" fill-opacity="0.24" stroke="{c3}" stroke-opacity="0.45" stroke-width="1.5"/>
    <text id="text-cta" x="{int(w * 0.105)}" y="{int(h * 0.84 + cta_size * 1.62)}" fill="#FFFFFF" font-family="{ff}, -apple-system, sans-serif" font-size="{cta_size}" font-weight="700" letter-spacing="1">{cta}</text>
  </g>
</svg>
"""
    dest_svg.parent.mkdir(parents=True, exist_ok=True)
    dest_svg.write_text(svg_xml, encoding="utf-8")


def generate_layered_svg(
    *,
    prompt: str,
    title: str = "",
    aspect: str = "3:4",
    headline: str = "",
    subheadline: str = "",
    cta_text: str = "",
    font_family: str = "Montserrat",
    palette_hexes: list[str] | None = None,
    base_image: str | None = None,
    reference_paths: list[str] | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    project_id: str | None = None,
    profile: str | None = None,
    visibility: VisibilityMode = "headless",
    max_retries: int = 1,
    demo: bool = False,
    on_log: LogCallback | None = None,
    on_stage: StageCallback | None = None,
) -> dict[str, Any]:
    """Generate a Nano Banana 3 Layered SVG with live editable <text> via `gflow image svg --embed`."""
    output_dir = output_dir.resolve()
    svg_root = output_dir / "svg_studio"
    svg_root.mkdir(parents=True, exist_ok=True)
    design_id = str(uuid.uuid4())
    slug = slugify_prompt(title or headline or prompt)
    palette = palette_hexes or ["#1B4332", "#D4A373", "#FAEDCD"]

    # Build typography-enriched prompt for Nano Banana 3 layered SVG
    typo_clauses: list[str] = [prompt.strip()]
    if headline.strip():
        typo_clauses.append(f'include crisp editable display headline text "{headline.strip()}"')
    if subheadline.strip():
        typo_clauses.append(f'include clean subheadline text "{subheadline.strip()}"')
    if cta_text.strip():
        typo_clauses.append(f'include subtle brand tagline/CTA "{cta_text.strip()}"')
    if font_family.strip():
        typo_clauses.append(f"typography styled in {font_family.strip()} font")
    if palette:
        typo_clauses.append(f"brand HEX colors {', '.join(palette)}")
    full_prompt = ", ".join(p for p in typo_clauses if p)

    if demo:
        if on_stage:
            on_stage("Đang dựng thiết kế Layered SVG chữ sống...", 45)
        time.sleep(0.35)
        dest_svg = svg_root / f"{slug}_{design_id[:8]}.svg"
        _render_demo_layered_svg(
            dest_svg,
            title=title,
            headline=headline,
            subheadline=subheadline,
            cta_text=cta_text,
            font_family=font_family,
            palette_hexes=palette,
            aspect=aspect,
        )
        if on_stage:
            on_stage("Hoàn tất Layered SVG!", 100)
        return {
            "id": design_id,
            "title": title or headline or prompt[:48],
            "prompt": full_prompt,
            "aspect": aspect,
            "svg_path": dest_svg.relative_to(output_dir).as_posix(),
            "layers": [],
            "headline": headline,
            "subheadline": subheadline,
            "cta_text": cta_text,
            "font_family": font_family,
            "palette_hexes": palette,
            "project_id": project_id or str(uuid.uuid4()),
            "media_id": str(uuid.uuid4()),
            "demo": True,
        }

    gflow_bin = _find_gflow()
    if not gflow_bin:
        raise RunnerError("Không tìm thấy `gflow` trong PATH.", exit_code=127)

    run_dir = svg_root / f"{slug}_{design_id[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        gflow_bin,
        "image",
        "svg",
        full_prompt,
        "--aspect",
        aspect,
        "--embed",
        "--out-dir",
        str(run_dir),
        "--browser-visibility",
        visibility,
        "--json",
    ]
    if base_image:
        cmd.extend(["--image", base_image])
    for ref in (reference_paths or [])[:13]:
        cmd.extend(["--ref", ref])
    if project_id:
        cmd.extend(["--project", project_id])
    if profile:
        cmd.extend(["--profile", profile])

    if on_stage:
        on_stage("Đang tạo Layered SVG chữ sống (Nano Banana 3)...", 35)
    payload = _run_subprocess_with_retries(
        cmd,
        env=build_headless_env(visibility=visibility),
        max_retries=max_retries,
        retry_delay=5.0,
        on_log=on_log,
    )
    svg_src = Path(str(payload.get("svg_path") or ""))
    if not svg_src.exists():
        raise RunnerError("Không tìm thấy file SVG đầu ra từ gflow.", exit_code=1)

    rel_layers: list[dict[str, Any]] = []
    for item in payload.get("layers") or []:
        p = Path(str(item.get("path") or ""))
        rel_layers.append(
            {
                "filename": item.get("filename") or p.name,
                "media_id": item.get("media_id"),
                "file_path": p.relative_to(output_dir).as_posix() if p.exists() and str(p).startswith(str(output_dir)) else str(p),
            }
        )

    if on_stage:
        on_stage("Hoàn tất Layered SVG!", 100)

    return {
        "id": design_id,
        "title": title or headline or prompt[:48],
        "prompt": full_prompt,
        "aspect": aspect,
        "svg_path": svg_src.relative_to(output_dir).as_posix(),
        "layers": rel_layers,
        "headline": headline,
        "subheadline": subheadline,
        "cta_text": cta_text,
        "font_family": font_family,
        "palette_hexes": palette,
        "project_id": str(payload.get("project_id") or ""),
        "media_id": str(payload.get("media_id") or ""),
        "demo": False,
    }


def _decompose_local_offline(
    source_path: Path,
    run_dir: Path,
    output_dir: Path,
    *,
    set_id: str,
    prompt: str | None = None,
    on_stage: StageCallback | None = None,
) -> dict[str, Any]:
    """Fast local offline RGBA layer separation (Background fill + Foreground cutout + Highlights overlay).

    Runs 100% locally via PIL without touching Google Flow — ideal when Flow is on cooldown or offline.
    """
    if on_stage:
        on_stage("Đang phân tích chủ thể & nền cục bộ (Offline)...", 30)

    with Image.open(source_path) as raw:
        rgb = raw.convert("RGB")
        w, h = rgb.size

    # Work on an analysis-sized copy to build a clean foreground saliency & border-distance mask quickly
    an_w = min(w, 384)
    an_h = max(1, int(round(h * (an_w / max(1, w)))))
    small = rgb.resize((an_w, an_h), Image.Resampling.BILINEAR)
    px = small.load()

    # Sample border pixels to estimate dominant outer background color
    border_r, border_g, border_b = [], [], []
    for x in range(an_w):
        for y in (0, 1, an_h - 1, max(0, an_h - 2)):
            r, g, b = px[x, y]
            border_r.append(r)
            border_g.append(g)
            border_b.append(b)
    for y in range(an_h):
        for x in (0, 1, an_w - 1, max(0, an_w - 2)):
            r, g, b = px[x, y]
            border_r.append(r)
            border_g.append(g)
            border_b.append(b)
    bg_r = sorted(border_r)[len(border_r) // 2]
    bg_g = sorted(border_g)[len(border_g) // 2]
    bg_b = sorted(border_b)[len(border_b) // 2]

    # Combine border-color distance + high-frequency edge detail + gentle center prior
    edges = small.convert("L").filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(radius=3))
    epx = edges.load()
    fg_mask_small = Image.new("L", (an_w, an_h), 0)
    mpx = fg_mask_small.load()
    scores: list[int] = []
    cx, cy = an_w / 2.0, an_h / 2.0
    max_rad = math.hypot(cx, cy) or 1.0

    for y in range(an_h):
        for x in range(an_w):
            r, g, b = px[x, y]
            dist = math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2)
            edge_val = epx[x, y]
            rad_norm = math.hypot(x - cx, y - cy) / max_rad
            center_weight = max(0.35, 1.15 - 0.72 * rad_norm)
            val = min(255, int((dist * 0.82 + edge_val * 0.65) * center_weight))
            mpx[x, y] = val
            scores.append(val)

    # Adaptive threshold around 62nd percentile so foreground covers main subject cleanly
    scores.sort()
    thresh = max(32, min(170, scores[int(len(scores) * 0.60)]))
    span = max(24, int(thresh * 0.55))
    for y in range(an_h):
        for x in range(an_w):
            v = mpx[x, y]
            if v <= thresh - span // 2:
                mpx[x, y] = 0
            elif v >= thresh + span // 2:
                mpx[x, y] = 255
            else:
                mpx[x, y] = int(255 * (v - (thresh - span // 2)) / span)

    # Smooth matte & upscale to original full resolution
    fg_mask = (
        fg_mask_small.filter(ImageFilter.MaxFilter(5))
        .filter(ImageFilter.MinFilter(3))
        .filter(ImageFilter.GaussianBlur(radius=2.5))
        .resize((w, h), Image.Resampling.BICUBIC)
    )

    if on_stage:
        on_stage("Đang xuất 3 lớp PNG trong suốt (Nền · Chủ thể · Điểm nhấn)...", 72)

    # Layer 0: Clean background (softly fills foreground region with blurred ambient backdrop)
    blurred_bg = rgb.filter(ImageFilter.GaussianBlur(radius=max(12, min(42, min(w, h) // 24))))
    bg_layer = Image.composite(blurred_bg, rgb, fg_mask).convert("RGBA")
    bg_path = run_dir / "layer_0_background.png"
    bg_layer.save(bg_path, format="PNG")

    # Layer 1: Transparent RGBA Foreground Subject cutout
    fg_layer = rgb.convert("RGBA")
    fg_layer.putalpha(fg_mask)
    fg_path = run_dir / "layer_1_subject.png"
    fg_layer.save(fg_path, format="PNG")

    # Layer 2: Highlights & Crisp Graphics Overlay (brightest 12% luminous elements on transparent RGBA)
    lum = rgb.convert("L")
    hist = lum.histogram()
    total_px = max(1, sum(hist))
    cum = 0
    hi_thresh = 215
    for idx_v in range(255, -1, -1):
        cum += hist[idx_v]
        if cum >= total_px * 0.12:
            hi_thresh = max(185, idx_v)
            break
    hi_mask = lum.point(lambda v: 0 if v < hi_thresh else min(255, int((v - hi_thresh) * 255 / max(1, 255 - hi_thresh))))
    hi_mask = hi_mask.filter(ImageFilter.GaussianBlur(radius=1.2))
    hi_layer = rgb.convert("RGBA")
    hi_layer.putalpha(hi_mask)
    hi_path = run_dir / "layer_2_highlights.png"
    hi_layer.save(hi_path, format="PNG")

    for _buf in (small, edges, fg_mask_small, fg_mask, blurred_bg, bg_layer, fg_layer, lum, hi_mask, hi_layer, rgb):
        try:
            _buf.close()
        except Exception:
            pass
    import gc

    gc.collect()

    if on_stage:
        on_stage("Đã tách xong 3 lớp RGBA cục bộ!", 100)

    return {
        "id": set_id,
        "source": str(source_path),
        "prompt": prompt or "Local Offline Layer Split",
        "engine": "local",
        "demo": False,
        "layers": [
            {
                "index": 0,
                "label": "Layer 0 · Nền (Background Fill)",
                "file_path": bg_path.relative_to(output_dir).as_posix(),
                "width": w,
                "height": h,
            },
            {
                "index": 1,
                "label": "Layer 1 · Chủ thể tách nền (RGBA)",
                "file_path": fg_path.relative_to(output_dir).as_posix(),
                "width": w,
                "height": h,
            },
            {
                "index": 2,
                "label": "Layer 2 · Ánh sáng & Điểm nhấn nổi (RGBA)",
                "file_path": hi_path.relative_to(output_dir).as_posix(),
                "width": w,
                "height": h,
            },
        ],
    }


def decompose_image_layers(
    source: str,
    *,
    prompt: str | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    project_id: str | None = None,
    media_id: str | None = None,
    profile: str | None = None,
    visibility: VisibilityMode = "headless",
    engine: str = "flow",
    demo: bool = False,
    on_log: LogCallback | None = None,
    on_stage: StageCallback | None = None,
) -> dict[str, Any]:
    """Split a flat image into aligned clean background + de-haloed RGBA PNG layers via Neural AI, Local, or Flow AI."""
    output_dir = output_dir.resolve()
    set_id = str(uuid.uuid4())
    run_dir = output_dir / "layers_studio" / f"layers_{set_id[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)

    if engine in ("neural", "local"):
        from google_flow_image.layer_engine import decompose_neural_layers

        src_p = Path(source)
        if not src_p.exists():
            raise RunnerError(f"Không tìm thấy file ảnh nguồn: {source}", exit_code=2)
        return decompose_neural_layers(
            src_p,
            run_dir,
            output_dir,
            set_id=set_id,
            prompt=prompt,
            include_matte=(engine == "neural"),
            engine_name=engine,
            on_stage=on_stage,
        )

    if demo:
        if on_stage:
            on_stage("Đang tách ảnh thành các lớp PNG trong suốt...", 45)
        time.sleep(0.3)
        w, h = 1024, 1024
        # Layer 0: Clean gradient background (opaque)
        bg_path = run_dir / "layer_0_background.png"
        bg = Image.new("RGBA", (w, h), (18, 26, 40, 255))
        draw_bg = ImageDraw.Draw(bg)
        draw_bg.rectangle((0, 0, w, h // 2), fill=(26, 38, 62, 255))
        bg.save(bg_path, format="PNG")

        # Layer 1: Transparent foreground subject cutout
        fg_path = run_dir / "layer_1_subject.png"
        fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_fg = ImageDraw.Draw(fg)
        draw_fg.ellipse((270, 250, 754, 734), fill=(99, 102, 241, 240), outline=(255, 255, 255, 160), width=6)
        fg.save(fg_path, format="PNG")

        # Layer 2: Transparent lighting/graphic accent overlay
        ov_path = run_dir / "layer_2_overlay.png"
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_ov = ImageDraw.Draw(ov)
        draw_ov.rounded_rectangle((120, 790, 904, 920), radius=24, fill=(16, 185, 129, 210))
        draw_ov.text((160, 840), "TRANSPARENT OVERLAY LAYER (RGBA)", fill=(255, 255, 255, 255))
        ov.save(ov_path, format="PNG")

        if on_stage:
            on_stage("Đã tách xong 3 lớp RGBA!", 100)
        return {
            "id": set_id,
            "source": source,
            "prompt": prompt or "Auto layer split",
            "demo": True,
            "layers": [
                {"index": 0, "role": "background", "label": "Layer 0 · Nền (Background)", "file_path": bg_path.relative_to(output_dir).as_posix(), "width": w, "height": h},
                {"index": 1, "role": "subject", "label": "Layer 1 · Chủ thể (Transparent RGBA)", "file_path": fg_path.relative_to(output_dir).as_posix(), "width": w, "height": h},
                {"index": 2, "role": "overlay", "label": "Layer 2 · Đồ họa / Chữ nổi (RGBA)", "file_path": ov_path.relative_to(output_dir).as_posix(), "width": w, "height": h},
            ],
        }

    gflow_bin = _find_gflow()
    if not gflow_bin:
        raise RunnerError("Không tìm thấy `gflow` trong PATH.", exit_code=127)

    flow_input = media_id if (media_id and project_id) else source
    cmd = [
        gflow_bin,
        "image",
        "layers",
        flow_input,
        "--out-dir",
        str(run_dir),
        "--browser-visibility",
        visibility,
        "--json",
    ]
    if prompt and prompt.strip():
        cmd.extend(["--prompt", prompt.strip()])
    if project_id:
        cmd.extend(["--project", project_id])
    if profile:
        cmd.extend(["--profile", profile])

    if on_stage:
        mode_note = "mở trình duyệt (headed)" if visibility == "headed" else "chạy ngầm (headless)"
        on_stage(f"Đang tách ảnh thành các lớp RGBA qua Google Flow ({mode_note})...", 40)
    # Never auto-retry layers externally because gflow already retries once internally; protects against account cooldown
    payload = _run_subprocess_with_retries(
        cmd,
        env=build_headless_env(visibility=visibility),
        max_retries=0,
        retry_delay=5.0,
        on_log=on_log,
    )
    out_layers: list[dict[str, Any]] = []
    for layer in payload.get("layers") or []:
        p = Path(str(layer.get("path") or ""))
        w, h, _ = read_image_info(p)
        idx = layer.get("index", len(out_layers))
        out_layers.append(
            {
                "index": idx,
                "role": "background" if idx == 0 else ("subject" if idx == 1 else "overlay"),
                "label": f"Layer {idx} · {'Nền (Background)' if idx == 0 else 'Thành phần RGBA'}",
                "media_id": layer.get("media_id"),
                "file_path": p.relative_to(output_dir).as_posix() if p.exists() else str(p),
                "width": w,
                "height": h,
            }
        )
    if on_stage:
        on_stage(f"Đã tách xong {len(out_layers)} lớp RGBA!", 100)
    return {
        "id": set_id,
        "source": source,
        "prompt": prompt or "Auto layer split",
        "project_id": payload.get("project_id") or project_id,
        "engine": "flow",
        "demo": False,
        "layers": out_layers,
    }


def export_svgs_to_pptx(svg_paths: list[Path], out_file: Path) -> Path:
    """Convert one or more layered SVG files into an editable PowerPoint (.pptx) via `gflow image pptx`."""
    gflow_bin = _find_gflow()
    if not gflow_bin:
        raise RunnerError(
            "Chưa cài `gflow-cli` để xuất PowerPoint (.pptx).",
            exit_code=127,
            hint="Trên máy Mac, cài thêm gói pptx: uv tool install --with 'gflow-cli[pptx]' gflow-cli",
        )
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists():
        out_file.unlink()
    cmd = [
        gflow_bin,
        "image",
        "pptx",
        *[str(p) for p in svg_paths],
        "--out-file",
        str(out_file),
        "--json",
    ]
    _run_subprocess_with_retries(
        cmd,
        env=build_headless_env(),
        max_retries=0,
        retry_delay=1.0,
    )
    if not out_file.exists():
        raise RunnerError("Không tạo được file .pptx đầu ra.", exit_code=1)
    return out_file


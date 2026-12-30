"""Command-line interface (`flow-img`) for PFS (macOS & Windows) headless Google Flow 2K image generation."""

from __future__ import annotations

import json
import sys
import webbrowser
from pathlib import Path
from typing import Any

import click

from google_flow_image import __version__
from google_flow_image.config import ASPECT_RATIOS, DEFAULT_OUTPUT_DIR, MODELS, UPSCALE_OPTIONS
from google_flow_image.prompt_builder import CATEGORIES, STYLES, compose_prompt
from google_flow_image.runner import (
    GenerateRequest,
    RunnerError,
    check_gflow_status,
    generate_and_upscale,
    upscale_existing_record,
)
from google_flow_image.storage import HistoryStore


def _load_batch_items(
    prompts_file: Path,
    *,
    default_model: str,
    default_aspect: str,
    default_count: int,
    default_upscale: str,
) -> list[dict[str, Any]]:
    raw = prompts_file.read_text(encoding="utf-8")
    if prompts_file.suffix.lower() == ".json":
        data = json.loads(raw)
        if not isinstance(data, list):
            raise click.BadParameter("File JSON phải là danh sách mảng các prompt.")
        items: list[dict[str, Any]] = []
        for entry in data:
            if isinstance(entry, str) and entry.strip():
                items.append(
                    {
                        "prompt": entry.strip(),
                        "model": default_model,
                        "aspect": default_aspect,
                        "count": default_count,
                        "upscale": default_upscale,
                    }
                )
            elif isinstance(entry, dict) and str(entry.get("prompt") or "").strip():
                items.append(
                    {
                        "prompt": str(entry["prompt"]).strip(),
                        "model": str(entry.get("model") or default_model),
                        "aspect": str(entry.get("aspect") or default_aspect),
                        "count": int(entry.get("count") or default_count),
                        "upscale": str(entry.get("upscale") or default_upscale),
                    }
                )
        return items

    # Plain text: one prompt per non-empty, non-comment line
    items = []
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        items.append(
            {
                "prompt": text,
                "model": default_model,
                "aspect": default_aspect,
                "count": default_count,
                "upscale": default_upscale,
            }
        )
    return items


@click.group(
    help=f"PFS v{__version__} (macOS & Windows) — Tạo ảnh Nano Banana 2.1/3 & tự động upscale 2K headless (0 credit)."
)
@click.version_option(__version__, prog_name="flow-img")
def main() -> None:
    pass


@main.command("status")
@click.option("--profile", default=None, help="Tên profile gflow (mặc định dùng profile mặc định).")
@click.option("--json", "as_json", is_flag=True, help="Xuất kết quả dạng JSON.")
def cmd_status(profile: str | None, as_json: bool) -> None:
    """Kiểm tra cài đặt gflow-cli và trạng thái đăng nhập Google Flow."""
    st = check_gflow_status(profile=profile)
    if as_json:
        click.echo(json.dumps(st.to_dict(), indent=2, ensure_ascii=False))
        sys.exit(0 if st.authenticated else 1)

    click.echo(f"PFS       : v{__version__} (macOS & Windows)")
    click.echo(f"gflow-cli : {'OK (' + (st.gflow_version or st.gflow_path or '') + ')' if st.gflow_installed else 'CHƯA CÀI'}")
    click.echo(f"Flow auth : {'ĐÃ ĐĂNG NHẬP' if st.authenticated else 'CHƯA ĐĂNG NHẬP'}")
    if st.profile:
        click.echo(f"Profile   : {st.profile}")
    click.echo(f"Database  : {DEFAULT_OUTPUT_DIR / 'pfs.db'}")
    click.echo(f"Thông báo : {st.message}")
    sys.exit(0 if st.authenticated else 1)


@main.command("generate")
@click.argument("prompt")
@click.option("--category", type=click.Choice([c.id for c in CATEGORIES]), default=None, help="Danh mục ảnh (tự ghép prompt chuẩn studio).")
@click.option("--style", type=click.Choice([s.id for s in STYLES]), default=None, help="Phong cách hình ảnh (realistic, 3d, sketch, anime...).")
@click.option("--model", type=click.Choice(list(MODELS.keys())), default="nano2", show_default=True)
@click.option("--aspect", type=click.Choice(list(ASPECT_RATIOS)), default="16:9", show_default=True)
@click.option("-n", "--count", type=click.IntRange(1, 4), default=1, show_default=True, help="Số ảnh tạo (1-4).")
@click.option(
    "--upscale",
    type=click.Choice(list(UPSCALE_OPTIONS.keys())),
    default="2k",
    show_default=True,
    help="Tự động upscale sau khi tạo ảnh (2k = 0 credit).",
)
@click.option("--keep-original/--no-keep-original", default=True, show_default=True, help="Giữ bản 1K gốc kèm bản upscale.")
@click.option("--project", "project_id", default=None, help="Flow project UUID (tùy chọn).")
@click.option("--profile", default=None, help="Tên profile gflow.")
@click.option("--visibility", type=click.Choice(["headless", "auto"]), default="headless", show_default=True)
@click.option("--retries", type=click.IntRange(0, 5), default=2, show_default=True)
@click.option("--out", "output_dir", type=click.Path(path_type=Path), default=DEFAULT_OUTPUT_DIR, show_default=True)
@click.option("--demo", is_flag=True, help="Chạy mô phỏng offline không cần đăng nhập Google Flow.")
@click.option("--json", "as_json", is_flag=True, help="Xuất kết quả JSON ra stdout.")
def cmd_generate(
    prompt: str,
    category: str | None,
    style: str | None,
    model: str,
    aspect: str,
    count: int,
    upscale: str,
    keep_original: bool,
    project_id: str | None,
    profile: str | None,
    visibility: str,
    retries: int,
    output_dir: Path,
    demo: bool,
    as_json: bool,
) -> None:
    """Tạo ảnh headless và tự động upscale 2K chỉ trong 1 lệnh."""
    final_prompt = compose_prompt(prompt, category=category, style=style) if (category or style) else prompt
    req = GenerateRequest(
        prompt=final_prompt,
        subject=prompt if (category or style) else None,
        category=category,
        style=style,
        model=model,
        aspect=aspect,
        count=count,
        upscale=upscale,
        keep_original=keep_original,
        project_id=project_id,
        profile=profile,
        visibility=visibility,  # type: ignore[arg-type]
        max_retries=retries,
        demo=demo,
    )

    def _log(msg: str) -> None:
        click.echo(msg, err=as_json)

    try:
        records = generate_and_upscale(req, output_dir=output_dir, on_log=_log)
    except RunnerError as exc:
        if as_json:
            click.echo(
                json.dumps(
                    {"status": "fail", "error": str(exc), "hint": exc.hint, "exit_code": exc.exit_code},
                    indent=2,
                    ensure_ascii=False,
                )
            )
        else:
            click.secho(f"Lỗi: {exc}", fg="red", err=True)
            if exc.hint:
                click.secho(f"Gợi ý: {exc.hint}", fg="yellow", err=True)
        sys.exit(exc.exit_code or 1)

    if as_json:
        click.echo(
            json.dumps(
                {"status": "ok", "count": len(records), "images": [r.to_dict() for r in records]},
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        click.secho(f"\nHoàn tất {len(records)} ảnh:", fg="green")
        for r in records:
            click.echo(f"  • {output_dir / r.file_path}  ({r.width}x{r.height}, {r.scale.upper()}, media_id={r.media_id})")


@main.command("batch")
@click.argument("prompts_file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--model", type=click.Choice(list(MODELS.keys())), default="nano2", show_default=True)
@click.option("--aspect", type=click.Choice(list(ASPECT_RATIOS)), default="16:9", show_default=True)
@click.option("-n", "--count", type=click.IntRange(1, 4), default=1, show_default=True)
@click.option("--upscale", type=click.Choice(list(UPSCALE_OPTIONS.keys())), default="2k", show_default=True)
@click.option("--keep-original/--no-keep-original", default=True, show_default=True)
@click.option("--project", "project_id", default=None)
@click.option("--profile", default=None)
@click.option("--visibility", type=click.Choice(["headless", "auto"]), default="headless", show_default=True)
@click.option("--retries", type=click.IntRange(0, 5), default=2, show_default=True)
@click.option("--out", "output_dir", type=click.Path(path_type=Path), default=DEFAULT_OUTPUT_DIR, show_default=True)
@click.option("--resume", is_flag=True, help="Bỏ qua các prompt đã chạy thành công trong manifest trước đó.")
@click.option("--fail-fast", is_flag=True, help="Dừng ngay nếu có 1 prompt bị lỗi.")
@click.option("--demo", is_flag=True, help="Chạy mô phỏng offline.")
def cmd_batch(
    prompts_file: Path,
    model: str,
    aspect: str,
    count: int,
    upscale: str,
    keep_original: bool,
    project_id: str | None,
    profile: str | None,
    visibility: str,
    retries: int,
    output_dir: Path,
    resume: bool,
    fail_fast: bool,
    demo: bool,
) -> None:
    """Chạy hàng loạt prompt từ file .txt hoặc .json ở chế độ headless + auto 2K upscale."""
    items = _load_batch_items(
        prompts_file,
        default_model=model,
        default_aspect=aspect,
        default_count=count,
        default_upscale=upscale,
    )
    if not items:
        click.secho("Không tìm thấy prompt hợp lệ nào trong file.", fg="yellow", err=True)
        sys.exit(2)

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    store = HistoryStore(output_dir)
    manifest_path = output_dir / f"batch_{prompts_file.stem}_manifest.json"

    completed_prompts: set[str] = set()
    manifest_entries: list[dict[str, Any]] = []
    if resume and manifest_path.exists():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(prev, list):
                manifest_entries = prev
                for row in prev:
                    if row.get("status") == "ok" and row.get("prompt"):
                        completed_prompts.add(row["prompt"])
        except Exception:
            pass

    ok_count = 0
    fail_count = 0
    skipped = 0
    total = len(items)

    for idx, item in enumerate(items, start=1):
        prompt = item["prompt"]
        if resume and prompt in completed_prompts:
            skipped += 1
            click.echo(f"[{idx}/{total}] Bỏ qua (đã xong): {prompt[:70]}")
            continue

        click.echo(f"\n[{idx}/{total}] Đang chạy ({item['model']}, {item['aspect']}, upscale={item['upscale']}): {prompt[:80]}")
        req = GenerateRequest(
            prompt=prompt,
            model=item["model"],
            aspect=item["aspect"],
            count=item["count"],
            upscale=item["upscale"],
            keep_original=keep_original,
            project_id=project_id,
            profile=profile,
            visibility=visibility,  # type: ignore[arg-type]
            max_retries=retries,
            demo=demo,
        )
        try:
            recs = generate_and_upscale(req, output_dir=output_dir, store=store, on_log=click.echo)
            ok_count += 1
            manifest_entries.append(
                {
                    "index": idx,
                    "prompt": prompt,
                    "status": "ok",
                    "images": [r.to_dict() for r in recs],
                }
            )
        except RunnerError as exc:
            fail_count += 1
            click.secho(f"[{idx}/{total}] Lỗi: {exc}", fg="red", err=True)
            manifest_entries.append(
                {
                    "index": idx,
                    "prompt": prompt,
                    "status": "fail",
                    "error": str(exc),
                    "hint": exc.hint,
                }
            )
            manifest_path.write_text(json.dumps(manifest_entries, indent=2, ensure_ascii=False), encoding="utf-8")
            if fail_fast:
                sys.exit(exc.exit_code or 1)
        else:
            manifest_path.write_text(json.dumps(manifest_entries, indent=2, ensure_ascii=False), encoding="utf-8")

    click.secho(
        f"\nBatch hoàn tất: {ok_count} thành công, {fail_count} lỗi, {skipped} bỏ qua. Manifest: {manifest_path}",
        fg="green" if fail_count == 0 else "yellow",
    )
    sys.exit(0 if fail_count == 0 else 1)


@main.command("upscale")
@click.argument("record_or_media_id")
@click.option("--scale", type=click.Choice(["2k", "4k", "8k"]), default="2k", show_default=True)
@click.option("--profile", default=None)
@click.option("--out", "output_dir", type=click.Path(path_type=Path), default=DEFAULT_OUTPUT_DIR, show_default=True)
def cmd_upscale(record_or_media_id: str, scale: str, profile: str | None, output_dir: Path) -> None:
    """Upscale 1 ảnh đã lưu trong lịch sử lên 2K/4K/8K (headless)."""
    try:
        updated = upscale_existing_record(
            record_or_media_id,
            scale=scale,
            output_dir=output_dir,
            profile=profile,
            on_log=click.echo,
        )
    except RunnerError as exc:
        click.secho(f"Lỗi: {exc}", fg="red", err=True)
        if exc.hint:
            click.secho(f"Gợi ý: {exc.hint}", fg="yellow", err=True)
        sys.exit(exc.exit_code or 1)

    click.secho(
        f"Đã upscale lên {updated.scale.upper()}: {output_dir / updated.file_path} ({updated.width}x{updated.height})",
        fg="green",
    )


@main.command("ui")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", type=int, default=8765, show_default=True)
@click.option("--out", "output_dir", type=click.Path(path_type=Path), default=DEFAULT_OUTPUT_DIR, show_default=True)
@click.option("--open", "open_browser", is_flag=True, help="Tự mở trình duyệt tới giao diện Web Studio.")
def cmd_ui(host: str, port: int, output_dir: Path, open_browser: bool) -> None:
    """Khởi chạy Web Studio cục bộ gọi ngầm gflow-cli headless."""
    import uvicorn

    from google_flow_image.server import create_app

    app = create_app(output_dir=output_dir)
    url = f"http://{host}:{port}"
    click.secho(f"PFS v{__version__} Web Studio (macOS & Windows) đang chạy tại: {url}", fg="cyan")
    click.echo(f"Thư mục lưu ảnh: {output_dir.resolve()}")
    click.echo(f"Cơ sở dữ liệu : {app.state.store.db.db_path}")
    if open_browser:
        webbrowser.open(url)
    uvicorn.run(app, host=host, port=port, log_level="info")


@main.command("app")
@click.option("--port", type=int, default=8765, show_default=True)
@click.option(
    "--out",
    "output_dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Thư mục lưu ảnh (mặc định ~/Pictures/PFS trên macOS & Windows; giữ ~/Pictures/GoogleFlowImage nếu đã tồn tại).",
)
def cmd_app(port: int, output_dir: Path | None) -> None:
    """Mở cửa sổ ứng dụng Desktop PFS (macOS & Windows)."""
    from google_flow_image.desktop import launch_desktop

    click.secho(f"PFS v{__version__} Desktop (macOS & Windows)", fg="cyan")
    if output_dir is not None:
        click.echo(f"Cơ sở dữ liệu : {output_dir.resolve() / 'pfs.db'}")
    else:
        click.echo(f"Cơ sở dữ liệu : {DEFAULT_OUTPUT_DIR / 'pfs.db'}")
    launch_desktop(output_dir=output_dir, preferred_port=port)


@main.command("benchmark")
@click.option("--json", "as_json", is_flag=True, help="Xuất kết quả đo thực tế dạng JSON.")
def cmd_benchmark(as_json: bool) -> None:
    """Đo RAM rảnh thực tế, thời gian khởi động, SQLite, tách layer offline & self-test harness."""
    from google_flow_image.benchmark import run_system_benchmark

    report = run_system_benchmark()
    if as_json:
        click.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return
    he = report["harness_eval"]
    click.secho(f"PFS v{report['version']} — Benchmark thực tế ({report['os_family']})", fg="cyan")
    click.echo(f"  RAM hiện tại (RSS)   : {report['current_rss_mb']} MB (peak {report['peak_rss_mb']} MB)")
    click.echo(f"  Khởi động app        : {report['app_init_ms']} ms (worker ngủ lúc rảnh: {not report['worker_started_at_idle']})")
    click.echo(f"  /api/meta (cache)    : {report['meta_cached_ms']} ms")
    click.echo(f"  SQLite pfs.db read   : {report['sqlite_read_ms']} ms")
    click.echo(f"  Tách layer offline   : {report['offline_layers_ms']} ms")
    click.echo(f"  Polling lúc rảnh     : {report['idle_polling_requests_per_hour']['before']} -> {report['idle_polling_requests_per_hour']['after']} req/giờ")
    click.secho(
        f"  Harness self-test    : bẫy {he['traps_passed']} · bịa số {he['fabricated_numbers']} · báo sai oan {he['false_positives']}",
        fg="green" if he["passed"] else "red",
    )


if __name__ == "__main__":
    main()

"""Tests for core headless gflow-cli runner, JSON parsing, retry, and auto 2K upscale."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from google_flow_image.config import build_headless_env, get_headless_warning
from google_flow_image.runner import (
    GenerateRequest,
    RunnerError,
    check_gflow_status,
    extract_json_payload,
    generate_and_upscale,
    upscale_existing_record,
)
from google_flow_image.storage import HistoryStore


def _make_png(path: Path, size: tuple[int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color=(40, 90, 140)).save(path, format="PNG")


def test_extract_json_payload_handles_stray_log_lines() -> None:
    stdout = (
        "2026-12-23 INFO starting headless chrome\n"
        '{"status": "ok", "project_id": "proj-1", "images": [{"media_name": "abc"}]}\n'
    )
    parsed = extract_json_payload(stdout)
    assert parsed is not None
    assert parsed["status"] == "ok"
    assert parsed["project_id"] == "proj-1"


def test_build_headless_env_enforces_headless_and_exit_codes() -> None:
    env = build_headless_env("headless")
    assert env["GFLOW_CLI_BROWSER_VISIBILITY"] == "headless"
    assert env["GFLOW_CLI_EXIT_CODES"] == "2"


def test_headless_warning_for_nano3_non_portrait() -> None:
    assert get_headless_warning("nano2", "16:9", 4) is None
    warn = get_headless_warning("nano3", "16:9", 1)
    assert warn is not None
    assert "9:16" in warn


def test_demo_generate_and_upscale_2k(tmp_path: Path) -> None:
    store = HistoryStore(tmp_path)
    logs: list[str] = []
    stages: list[tuple[str, int]] = []

    req = GenerateRequest(
        prompt="Serene tea house in misty mountains",
        model="nano2",
        aspect="16:9",
        count=1,
        upscale="2k",
        keep_original=True,
        demo=True,
    )
    recs = generate_and_upscale(
        req,
        output_dir=tmp_path,
        store=store,
        on_log=logs.append,
        on_stage=lambda s, p: stages.append((s, p)),
    )

    assert len(recs) == 1
    rec = recs[0]
    assert rec.scale == "2k"
    assert rec.width == 2752
    assert rec.height == 1536
    assert (tmp_path / rec.file_path).exists()
    assert rec.original_path is not None
    assert (tmp_path / rec.original_path).exists()
    assert stages[-1][1] == 100
    assert len(store.list_records()) == 1


def test_live_pipeline_runs_headless_t2i_then_2k_upscale(tmp_path: Path) -> None:
    media_id = "11111111-2222-3333-4444-555555555555"
    project_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    raw_file = tmp_path / ".staging" / "raw" / f"{media_id}_0.png"
    up_file = tmp_path / ".staging" / "upscaled" / f"{media_id}_2k.png"

    calls: list[tuple[list[str], dict[str, str]]] = []

    def fake_run(cmd: list[str], capture_output: bool, text: bool, env: dict[str, str], timeout: int):
        calls.append((cmd, env))
        if cmd[1:3] == ["image", "t2i"]:
            _make_png(raw_file, (1376, 768))
            payload = {
                "status": "ok",
                "command": "image t2i",
                "project_id": project_id,
                "model": "nano2",
                "count": 1,
                "route": "direct",
                "visibility": "headless",
                "images": [
                    {
                        "media_name": media_id,
                        "seed": 4242,
                        "prompt": "test prompt",
                        "aspect_ratio": "16:9",
                        "dimensions": {"width": 1376, "height": 768},
                        "local_path": str(raw_file),
                    }
                ],
            }
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

        if cmd[1:3] == ["image", "upscale"]:
            assert "--browser-visibility" not in cmd  # upscale reads GFLOW_CLI_BROWSER_VISIBILITY env!
            assert env["GFLOW_CLI_BROWSER_VISIBILITY"] == "headless"
            _make_png(up_file, (2752, 1536))
            payload = {
                "status": "ok",
                "media_id": media_id,
                "project_id": project_id,
                "scale": "2k",
                "path": str(up_file),
                "bytes": up_file.stat().st_size,
                "route": "direct",
                "visibility": "headless",
            }
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

        raise AssertionError(f"Unexpected cmd: {cmd}")

    with patch("google_flow_image.runner._find_gflow", return_value="/usr/local/bin/gflow"), patch(
        "google_flow_image.runner.subprocess.run", side_effect=fake_run
    ):
        recs = generate_and_upscale(
            GenerateRequest(prompt="test prompt", model="nano2", aspect="16:9", upscale="2k"),
            output_dir=tmp_path,
        )

    assert len(calls) == 2
    assert "--browser-visibility" in calls[0][0]
    assert "headless" in calls[0][0]
    assert calls[1][0][1:4] == ["image", "upscale", media_id]
    assert "--project" in calls[1][0]
    assert len(recs) == 1
    assert recs[0].scale == "2k"
    assert recs[0].width == 2752
    assert recs[0].height == 1536
    assert (tmp_path / recs[0].file_path).exists()


def test_live_pipeline_keeps_1k_if_upscale_fails(tmp_path: Path) -> None:
    media_id = "11111111-2222-3333-4444-555555555556"
    raw_file = tmp_path / ".staging" / "raw" / f"{media_id}_0.png"

    def fake_run(cmd: list[str], capture_output: bool, text: bool, env: dict[str, str], timeout: int):
        if cmd[1:3] == ["image", "t2i"]:
            _make_png(raw_file, (1024, 1024))
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(
                    {
                        "status": "ok",
                        "project_id": "proj-1",
                        "images": [{"media_name": media_id, "local_path": str(raw_file)}],
                    }
                ),
                stderr="",
            )
        # Upscale returns exit 22 (non-retryable)
        return subprocess.CompletedProcess(
            cmd,
            22,
            stdout=json.dumps(
                {
                    "status": "fail",
                    "error": {"title": "Upscale unavailable", "detail": "4K requires Ultra", "exit_code": 22, "retryable": False},
                }
            ),
            stderr="",
        )

    logs: list[str] = []
    with patch("google_flow_image.runner._find_gflow", return_value="/usr/local/bin/gflow"), patch(
        "google_flow_image.runner.subprocess.run", side_effect=fake_run
    ):
        recs = generate_and_upscale(
            GenerateRequest(prompt="fallback test", model="nano2", aspect="1:1", upscale="4k", max_retries=0),
            output_dir=tmp_path,
            on_log=logs.append,
        )

    assert len(recs) == 1
    assert recs[0].scale == "1k"
    assert (tmp_path / recs[0].file_path).exists()
    assert any("1K" in line for line in logs)


def test_upscale_existing_demo_record(tmp_path: Path) -> None:
    store = HistoryStore(tmp_path)
    recs = generate_and_upscale(
        GenerateRequest(prompt="test 1k first", upscale="none", demo=True),
        output_dir=tmp_path,
        store=store,
    )
    assert recs[0].scale == "1k"
    updated = upscale_existing_record(recs[0].id, scale="2k", output_dir=tmp_path, store=store)
    assert updated.scale == "2k"
    assert updated.width == 2752


def test_check_gflow_status_when_missing() -> None:
    with patch("google_flow_image.runner._find_gflow", return_value=None):
        st = check_gflow_status()
    assert not st.gflow_installed
    assert not st.authenticated
    assert "uv tool install gflow-cli" in st.message


def test_empty_prompt_raises_runner_error(tmp_path: Path) -> None:
    with pytest.raises(RunnerError):
        generate_and_upscale(GenerateRequest(prompt="   ", demo=True), output_dir=tmp_path)

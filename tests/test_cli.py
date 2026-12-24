"""CLI tests for `flow-img` generate, batch, resume, and status commands."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from click.testing import CliRunner

from google_flow_image.cli import main


def test_cli_generate_demo_json(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(
        main,
        [
            "generate",
            "Minimalist ceramic cup on stone",
            "--model",
            "nano2",
            "--aspect",
            "1:1",
            "--upscale",
            "2k",
            "--out",
            str(tmp_path),
            "--demo",
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["status"] == "ok"
    assert data["count"] == 1
    assert data["images"][0]["scale"] == "2k"
    assert data["images"][0]["width"] == 2048


def test_cli_batch_txt_and_resume(tmp_path: Path) -> None:
    prompts = tmp_path / "prompts.txt"
    prompts.write_text("# comment\nFirst mountain view\n\nSecond neon alley\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    runner = CliRunner()
    res1 = runner.invoke(
        main,
        ["batch", str(prompts), "--out", str(out_dir), "--demo", "--upscale", "2k"],
    )
    assert res1.exit_code == 0, res1.output
    manifest = out_dir / "batch_prompts_manifest.json"
    assert manifest.exists()
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    assert len(entries) == 2

    # Second run with --resume skips both prompts cleanly
    res2 = runner.invoke(
        main,
        ["batch", str(prompts), "--out", str(out_dir), "--demo", "--resume"],
    )
    assert res2.exit_code == 0, res2.output
    assert "2 bỏ qua" in res2.output


def test_cli_status_json_when_missing() -> None:
    runner = CliRunner()
    with patch("google_flow_image.runner._find_gflow", return_value=None):
        res = runner.invoke(main, ["status", "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["gflow_installed"] is False
    assert data["authenticated"] is False

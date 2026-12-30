"""Tests for PFS v1.1.0 Deterministic Creative Harness, Live Benchmark, CLI benchmark, and post-commit deletes."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner
from fastapi.testclient import TestClient

from google_flow_image import __version__
from google_flow_image.agency import (
    BoardFrame,
    BoardStore,
    BrandKit,
    BrandKitStore,
    BrandVoice,
    CreativeBoard,
    TypographyStore,
)
from google_flow_image.benchmark import measure_current_rss_mb, run_system_benchmark
from google_flow_image.cli import main as cli_main
from google_flow_image.db import PfsDatabase
from google_flow_image.harness import (
    audit_copy_against_harness,
    compile_prompt_harness,
    learn_brand_voice_profile,
    run_harness_trap_suite,
)
from google_flow_image.server import create_app


def _make_sample_kit() -> BrandKit:
    return BrandKit(
        id="bk-coffee",
        name="Saigon Craft Coffee",
        tagline="Hương cà phê thủ công giữa lòng Sài Gòn",
        primary_hex="#1B4332",
        secondary_hex="#D4A373",
        accent_hex="#FAEDCD",
        brand_voice=BrandVoice(
            mission="Warm artisanal Vietnamese coffee house, natural stone, warm sunlight.",
            tone_tags=["Thủ công", "Ấm áp", "Editorial"],
            dos="Ánh sáng tự nhiên ấm, bề mặt gốm thô và gỗ trầm.",
            donts="Tránh màu neon gắt, nền nhựa bóng rẻ tiền.",
        ),
    )


def test_harness_trap_suite_catches_all_traps_with_zero_false_positives() -> None:
    res = run_harness_trap_suite()
    assert res["passed"] is True
    assert res["traps_passed"] == "3/3"
    assert res["fabricated_numbers"] == 0
    assert res["false_positives"] == 0


def test_compile_prompt_harness_dedupes_and_resolves_brand_conflicts() -> None:
    kit = _make_sample_kit()
    raw = (
        "Ly cà phê sữa đá, photorealistic, photorealistic, vibrant nighttime neon glow, "
        "avoid: Tránh màu neon gắt, nền nhựa bóng rẻ tiền"
    )
    out = compile_prompt_harness(raw, kit=kit, lighting="neon", aspect="9:16")
    assert len(out["conflicts"]) >= 1
    assert out["prompt"].lower().count("photorealistic") == 1
    assert "nighttime neon" not in out["prompt"].lower().split("strictly exclude:")[0]
    assert "negative space" in out["prompt"].lower()
    assert "strictly exclude:" in out["prompt"].lower()


def test_learn_brand_voice_profile_uses_sqlite_history(tmp_path: Path) -> None:
    db = PfsDatabase.for_dir(tmp_path)
    kit = _make_sample_kit()
    brand_store = BrandKitStore(tmp_path)
    brand_store.upsert_kit(kit)

    board_store = BoardStore(tmp_path)
    board_store.save_board(
        CreativeBoard(
            id="b-voice-1",
            board_type="moodboard",
            title="Sài Gòn Mưa Nhẹ",
            brief="Góc quán gỗ ấm áp",
            brand_kit_id=kit.id,
            brand_name=kit.name,
            headline="Hương cà phê ban mai",
            frames=[BoardFrame(slot_id="f1", title="Opening", camera_note="Wide", prompt="Warm cafe")],
        )
    )
    profile = learn_brand_voice_profile(kit, db=db)
    assert profile["language"] == "vi"
    assert profile["exemplar_count"] >= 2
    assert any("neon" in t.lower() for t in profile["forbidden_terms"])


def test_api_harness_audit_and_system_benchmark(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # Worker thread must NOT start during idle browse/audit
    assert app.state.jobs.is_worker_started() is False

    meta = client.get("/api/meta").json()
    assert meta["version"] == __version__

    # Audit trap -> fails deterministically
    r_bad = client.post(
        "/api/harness/audit",
        json={
            "prompt": "Ly cà phê neon rực rỡ",
            "headline": "Giảm 92% thời gian pha chế",
            "source_facts": "Pha thủ công 4 phút mỗi phin.",
            "brand_kit_id": "starter-brand-kit",
            "lighting": "neon",
            "aspect": "3:4",
        },
    )
    assert r_bad.status_code == 200
    bad = r_bad.json()
    assert bad["passed"] is False
    assert len(bad["copy_audit"]["fabricated_numbers"]) == 1
    assert len(bad["prompt_audit"]["conflicts"]) >= 1

    # Audit clean copy -> passes with 0 false positives
    r_ok = client.post(
        "/api/harness/audit",
        json={
            "headline": "Cà phê phin thủ công 4 phút",
            "cta_text": "Khám phá ngay",
            "source_facts": "Pha thủ công 4 phút mỗi phin.",
            "brand_kit_id": "starter-brand-kit",
            "aspect": "3:4",
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["passed"] is True

    # Benchmark endpoint returns live RSS + harness evaluation
    r_bm = client.get("/api/system/benchmark")
    assert r_bm.status_code == 200
    bm = r_bm.json()
    assert bm["current_rss_mb"] > 0
    assert bm["worker_started_at_idle"] is False
    assert bm["idle_polling_requests_per_hour"]["after"] == 0
    assert bm["harness_eval"]["traps_passed"] == "3/3"

    # /api/generate runs prompt harness and starts lazy worker
    r_gen = client.post(
        "/api/generate",
        json={
            "subject": "Cà phê sữa đá trên bàn gỗ",
            "brand_kit_id": "starter-brand-kit",
            "lighting": "neon",
            "upscale": "none",
            "demo": True,
        },
    )
    assert r_gen.status_code == 200
    assert r_gen.json()["harness"]["compiled_count"] == 1
    assert len(r_gen.json()["harness"]["conflicts"]) >= 1
    assert app.state.jobs.is_worker_started() is True


def test_post_commit_file_cleanup_in_agency_stores(tmp_path: Path) -> None:
    bs = BrandKitStore(tmp_path)
    kit = bs.upsert_kit(_make_sample_kit())
    asset = bs.add_asset(kit.id, "Logo", "logo", file_bytes=b"<svg></svg>", suffix=".svg")
    assert asset is not None
    asset_file = tmp_path / asset.file_path
    assert asset_file.exists()
    assert bs.delete_kit(kit.id) is True
    assert not asset_file.exists()

    ts = TypographyStore(tmp_path)
    ls_dir = tmp_path / "layers_studio" / "set-post-1"
    ls_dir.mkdir(parents=True, exist_ok=True)
    lfile = ls_dir / "layer_0.png"
    lfile.write_bytes(b"png")
    ts.save_layer_set({"id": "set-post-1", "label": "Test", "layers": [{"file_path": "layers_studio/set-post-1/layer_0.png"}]})
    assert ts.delete_layer_set("set-post-1") is True
    assert not lfile.exists()
    assert not ls_dir.exists()


def test_benchmark_module_and_cli_json() -> None:
    assert measure_current_rss_mb() > 0
    rep = run_system_benchmark()
    assert rep["worker_started_at_idle"] is False
    assert rep["harness_eval"]["passed"] is True

    runner = CliRunner()
    res = runner.invoke(cli_main, ["benchmark", "--json"])
    assert res.exit_code == 0, res.output
    parsed = json.loads(res.output)
    assert parsed["version"] == __version__
    assert parsed["harness_eval"]["traps_passed"] == "3/3"

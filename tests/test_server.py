"""API tests for the Local Web Studio FastAPI server."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from google_flow_image.server import create_app


def _wait_for_jobs_done(client: TestClient, timeout: float = 10.0) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        jobs = client.get("/api/jobs").json()["jobs"]
        if jobs and all(j["status"] in ("done", "error", "cancelled") for j in jobs):
            return jobs
        time.sleep(0.1)
    raise AssertionError("Timed out waiting for background job")


def test_server_meta_and_index(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "Flow Studio" in r_html.text

    r_meta = client.get("/api/meta")
    assert r_meta.status_code == 200
    meta = r_meta.json()
    assert any(m["id"] == "nano2" for m in meta["models"])
    assert "2k" in meta["upscale_options"]
    assert len(meta["builder"]["categories"]) >= 6
    assert len(meta["builder"]["styles"]) >= 8


def test_server_guided_builder_generate_and_style_filter(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    res = client.post(
        "/api/generate",
        json={
            "subject": "Chú mèo phi hành gia dễ thương",
            "category": "logo",
            "style": "3d",
            "lighting": "studio",
            "aspect": "1:1",
            "upscale": "2k",
            "demo": True,
        },
    )
    assert res.status_code == 200
    jobs = _wait_for_jobs_done(client)
    assert jobs[0]["status"] == "done"
    assert jobs[0]["display_title"] == "Chú mèo phi hành gia dễ thương"
    assert "3D render" in jobs[0]["prompt"]

    gal_3d = client.get("/api/gallery?style=3d").json()
    assert gal_3d["count"] == 1
    assert gal_3d["images"][0]["subject"] == "Chú mèo phi hành gia dễ thương"
    assert gal_3d["images"][0]["style"] == "3d"
    assert gal_3d["images"][0]["scale"] == "2k"

    gal_sketch = client.get("/api/gallery?style=sketch").json()
    assert gal_sketch["count"] == 0


def test_server_demo_generate_gallery_upscale_and_delete(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)

    # 1. Enqueue 1K demo image
    res = client.post(
        "/api/generate",
        json={
            "prompt": "Golden hour rice terraces in Vietnam",
            "model": "nano2",
            "aspect": "16:9",
            "count": 1,
            "upscale": "none",
            "demo": True,
        },
    )
    assert res.status_code == 200
    jobs = _wait_for_jobs_done(client)
    assert jobs[0]["status"] == "done"

    # 2. Verify gallery + file serving
    gal = client.get("/api/gallery").json()
    assert gal["count"] == 1
    img = gal["images"][0]
    assert img["scale"] == "1k"
    f_res = client.get(img["url"])
    assert f_res.status_code == 200
    assert len(f_res.content) > 1000

    # 3. Trigger 1-click 2K upscale from gallery
    up_res = client.post(f"/api/gallery/{img['id']}/upscale", json={"scale": "2k"})
    assert up_res.status_code == 200
    jobs = _wait_for_jobs_done(client)
    assert jobs[0]["status"] == "done"

    gal2 = client.get("/api/gallery?scale=2k").json()
    assert gal2["count"] == 1
    assert gal2["images"][0]["scale"] == "2k"
    assert gal2["images"][0]["width"] == 2752

    # 4. Delete image
    del_res = client.delete(f"/api/gallery/{img['id']}")
    assert del_res.status_code == 200
    assert client.get("/api/gallery").json()["count"] == 0


def test_server_path_traversal_blocked(tmp_path: Path) -> None:
    app = create_app(output_dir=tmp_path)
    client = TestClient(app)
    res = client.get("/files/../../etc/passwd")
    assert res.status_code in (400, 404)

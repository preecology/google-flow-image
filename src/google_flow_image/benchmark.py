"""Real system benchmark & live RAM telemetry for PFS v1.1.0."""

from __future__ import annotations

import gc
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image

from google_flow_image import __version__
from google_flow_image.harness import run_harness_trap_suite
from google_flow_image.platform_os import get_os_family


def measure_current_rss_mb() -> float:
    """Measure live current Resident Set Size (RSS) in MB across Linux, macOS, and Windows."""
    if sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    kb = float(line.split()[1])
                    return round(kb / 1024.0, 2)
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["ps", "-o", "rss=", "-p", str(os.getpid())],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return round(float(proc.stdout.strip()) / 1024.0, 2)
        except Exception:
            pass
    elif sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = _PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(pmc)
            handle = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):  # type: ignore[attr-defined]
                return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 2)
        except Exception:
            pass

    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 2)


def measure_peak_rss_mb() -> float:
    raw = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # macOS ru_maxrss is in bytes; Linux is in kilobytes
    divisor = (1024.0 * 1024.0) if sys.platform == "darwin" else 1024.0
    return round(raw / divisor, 2)


def run_system_benchmark(output_dir: Path | None = None) -> dict[str, Any]:
    """Run live wall-clock benchmarks on PFS initialization, SQLite reads, /api/meta, offline layers, and harness."""
    from fastapi.testclient import TestClient

    from google_flow_image.runner import _decompose_local_offline
    from google_flow_image.server import create_app

    gc.collect()
    rss_before_mb = measure_current_rss_mb()

    with tempfile.TemporaryDirectory() as td:
        bench_dir = (output_dir or Path(td)).resolve()
        use_temp = output_dir is None
        work_dir = Path(td) if use_temp else (Path(td) / "scratch")
        work_dir.mkdir(parents=True, exist_ok=True)

        # 1. App cold initialization (lazy worker thread — 0 idle thread!)
        t0 = time.perf_counter()
        app = create_app(output_dir=bench_dir if use_temp else (Path(td) / "app"))
        app_init_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # 2. Cached /api/meta response latency (avg over 5 calls)
        client = TestClient(app)
        client.get("/api/meta")  # warm cache
        tm0 = time.perf_counter()
        for _ in range(5):
            r = client.get("/api/meta")
            assert r.status_code == 200
        meta_cached_ms = round(((time.perf_counter() - tm0) / 5.0) * 1000.0, 2)

        # 3. SQLite pfs.db read latency (avg over 10 reads)
        store = app.state.store
        ts0 = time.perf_counter()
        for _ in range(10):
            store.list_records()
            store.db.stats()
        sqlite_read_ms = round(((time.perf_counter() - ts0) / 10.0) * 1000.0, 2)

        # 4. Offline RGBA layer decomposition speed on a 512x512 test image
        src_img = work_dir / "bench_hero.png"
        run_dir = work_dir / "layers_out" / "bench-set"
        run_dir.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (512, 512), (27, 67, 50)).save(src_img, format="PNG")
        tl0 = time.perf_counter()
        _decompose_local_offline(src_img, run_dir, work_dir, set_id="bench-set")
        offline_layers_ms = round((time.perf_counter() - tl0) * 1000.0, 2)

        # 5. Deterministic Harness 3-trap + 10 Vietnamese copy evaluation
        harness_eval = run_harness_trap_suite()

        worker_started_at_idle = bool(app.state.jobs.is_worker_started())

    gc.collect()
    current_rss_mb = measure_current_rss_mb()
    peak_rss_mb = measure_peak_rss_mb()

    return {
        "version": __version__,
        "os_family": get_os_family(),
        "current_rss_mb": current_rss_mb,
        "peak_rss_mb": peak_rss_mb,
        "rss_before_mb": rss_before_mb,
        "app_init_ms": app_init_ms,
        "meta_cached_ms": meta_cached_ms,
        "sqlite_read_ms": sqlite_read_ms,
        "offline_layers_ms": offline_layers_ms,
        "worker_started_at_idle": worker_started_at_idle,
        "idle_polling_requests_per_hour": {
            "before": 2400,  # unconditional setInterval(..., 1500ms)
            "after": 0,      # adaptive polling sleeps when idle / tab hidden
        },
        "harness_eval": harness_eval,
    }

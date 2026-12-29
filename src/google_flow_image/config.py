"""Configuration constants, model metadata, and headless environment helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from google_flow_image.platform_os import default_user_output_dir

ModelId = Literal["nano2", "nano3", "nano2-lite"]
AspectRatio = Literal["16:9", "9:16", "1:1", "4:3", "3:4"]
UpscaleLevel = Literal["none", "2k", "4k", "8k"]
VisibilityMode = Literal["headless", "auto"]


@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    description: str
    headless_aspects: tuple[str, ...]
    headless_max_count: int
    free_tier: bool = True


MODELS: dict[str, ModelSpec] = {
    "nano2": ModelSpec(
        id="nano2",
        label="Nano Banana 2.1 (nano2)",
        description="Khuyên dùng cho headless: hỗ trợ đầy đủ 5 tỷ lệ khung hình & tạo 1–4 ảnh/lần (0 credit).",
        headless_aspects=("16:9", "9:16", "1:1", "4:3", "3:4"),
        headless_max_count=4,
    ),
    "nano3": ModelSpec(
        id="nano3",
        label="Nano Banana 3 (nano3)",
        description="Chất lượng cao nhất với Thinking. Đường headless chuẩn nhất ở tỷ lệ 9:16, count=1 (0 credit).",
        headless_aspects=("9:16",),
        headless_max_count=1,
    ),
    "nano2-lite": ModelSpec(
        id="nano2-lite",
        label="Nano Banana 2 Lite (nano2-lite)",
        description="Nhanh và nhẹ. Đường headless chuẩn nhất ở tỷ lệ 9:16, count=1 (0 credit).",
        headless_aspects=("9:16",),
        headless_max_count=1,
    ),
}

ASPECT_RATIOS: tuple[str, ...] = ("16:9", "9:16", "1:1", "4:3", "3:4")

UPSCALE_OPTIONS: dict[str, dict[str, str | bool]] = {
    "2k": {
        "label": "2K Hi-Res (0 credit · Free)",
        "hint": "Tự động upscale bằng Flow SPrCad headless, 0 credit kể cả tài khoản miễn phí.",
        "free_tier": True,
    },
    "none": {
        "label": "1K Original (Nhanh nhất)",
        "hint": "Giữ nguyên ảnh gốc từ bước tạo ảnh, không chạy bước upscale.",
        "free_tier": True,
    },
    "4k": {
        "label": "4K Ultra (Cần gói Pro/Ultra)",
        "hint": "Yêu cầu tài khoản Google AI Pro/Ultra. Tài khoản Free sẽ báo lỗi exit 22.",
        "free_tier": False,
    },
    "8k": {
        "label": "8K Ultra (Nano Banana 3 · Ultra)",
        "hint": "Chỉ khả dụng cho Nano Banana 3 trên tài khoản Ultra.",
        "free_tier": False,
    },
}

DEFAULT_OUTPUT_DIR = default_user_output_dir()


def build_headless_env(
    visibility: VisibilityMode = "headless",
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build subprocess environment that enforces headless browser execution for gflow-cli."""
    env = os.environ.copy()
    env["GFLOW_CLI_BROWSER_VISIBILITY"] = visibility
    env["GFLOW_CLI_EXIT_CODES"] = "2"
    # Avoid ANSI noise in captured output
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    if not env.get("CHROME_BINARY"):
        from google_flow_image.auth_popup import get_saved_browser_binary

        saved_bin = get_saved_browser_binary()
        if saved_bin:
            env["CHROME_BINARY"] = saved_bin
    if extra:
        env.update(extra)
    return env


def get_headless_warning(model: str, aspect: str, count: int) -> str | None:
    """Return an advisory note when model/aspect/count falls outside gflow's measured headless shapes."""
    spec = MODELS.get(model)
    if spec is None:
        return None
    notes: list[str] = []
    if aspect not in spec.headless_aspects:
        allowed = ", ".join(spec.headless_aspects)
        notes.append(f"model '{model}' chạy headless direct ổn định nhất ở tỷ lệ {allowed}")
    if count > spec.headless_max_count:
        notes.append(f"count headless tối ưu của '{model}' là {spec.headless_max_count}")
    if not notes:
        return None
    return "Lưu ý headless: " + "; ".join(notes) + " (nên dùng 'nano2' nếu cần mọi tỷ lệ/nhiều ảnh)."

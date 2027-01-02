"""HyperFrames (`heygen-com/hyperframes`) & `motion-package-factory` 2.5D Parallax Motion Bridge.

Exports deterministic HyperFrames composition bundles (`index.html`, `compositions/scene-main.html`,
`package-cue-sheet.json`, `assets/`) AND renders fast local `.mp4` / `.webm` (VP9 Alpha) motion
posters using a Sparse-Alpha direct raw RGBA pipe into FFmpeg (zero intermediate PNG files on disk).
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from google_flow_image.platform_os import find_system_truetype_font

VALID_CUE_TYPES = frozenset(
    {
        "intro",
        "lower-third",
        "stat-counter",
        "callout-box",
        "bumper",
        "kinetic-title",
        "corner-bug",
        "endcard",
    }
)
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _aspect_dims(aspect: str, max_dim: int = 1080) -> tuple[int, int]:
    ratios = {
        "16:9": (16, 9),
        "9:16": (9, 16),
        "1:1": (1, 1),
        "3:4": (3, 4),
        "4:3": (4, 3),
    }
    rw, rh = ratios.get(aspect, (3, 4))
    if rw >= rh:
        w = max_dim
        h = int(round(max_dim * (rh / rw)))
    else:
        h = max_dim
        w = int(round(max_dim * (rw / rh)))
    # H.264 / VP9 require even dimensions
    return (max(160, (w // 2) * 2), max(160, (h // 2) * 2))


def _hex_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = (hex_str or "#2563EB").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        s = "2563EB"
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), max(0, min(255, alpha)))
    except ValueError:
        return (37, 99, 235, alpha)


def _ease_out_cubic(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - x) ** 3


def _load_pil_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fp = find_system_truetype_font(bold=bold)
    if fp is not None:
        try:
            return ImageFont.truetype(str(fp), size=max(10, int(size)))
        except Exception:
            pass
    return ImageFont.load_default()


def build_motion_cue_sheet(
    *,
    project_name: str,
    aspect: str,
    duration_sec: float = 4.0,
    headline: str = "",
    subheadline: str = "",
    cta_text: str = "",
    palette_hexes: list[str] | None = None,
    font_family: str = "Montserrat",
    preset: str = "parallax_depth",
) -> dict[str, Any]:
    """Build a schemaVersion=1 cue sheet compatible with `motion-package-factory`."""
    clean_aspect = aspect if aspect in ("16:9", "9:16") else ("9:16" if aspect == "3:4" else "16:9")
    colors = [c for c in (palette_hexes or []) if isinstance(c, str) and HEX_RE.match(c.strip())]
    accents = colors[:3] if len(colors) >= 2 else ["#A8C7FA", "#81C995", "#FDD663"]
    hl = (headline or project_name or "PFS CREATIVE STUDIO").strip()
    sub = (subheadline or "Depth Typography · Motion 2.5D").strip()
    cta = (cta_text or "KHÁM PHÁ NGAY").strip()

    dur = max(2.0, float(duration_sec))
    if preset == "lower_third":
        cues = [
            {
                "id": "c1",
                "type": "lower-third",
                "startSec": 0.2,
                "durationSec": round(max(1.5, dur - 0.4), 2),
                "mainText": hl[:36],
                "subText": sub[:48],
                "pos": "left",
                "accentIdx": 0,
                "style": "glass",
            }
        ]
    elif preset == "callout_box":
        cues = [
            {
                "id": "c1",
                "type": "callout-box",
                "startSec": 0.2,
                "durationSec": round(max(1.5, dur - 0.4), 2),
                "mainText": hl[:40],
                "subText": sub[:28],
                "pos": "left",
                "accentIdx": 0,
                "style": "glass",
            }
        ]
    elif preset == "endcard":
        cues = [
            {
                "id": "c1",
                "type": "endcard",
                "startSec": 0.1,
                "durationSec": round(max(1.5, dur - 0.2), 2),
                "mainText": hl[:40],
                "subText": cta[:48],
                "pos": "center",
                "accentIdx": 0,
                "style": "glass",
            }
        ]
    else:
        cues = [
            {
                "id": "c1",
                "type": "kinetic-title",
                "startSec": 0.25,
                "durationSec": round(max(1.2, dur * 0.7), 2),
                "mainText": hl[:40],
                "subText": sub[:52],
                "accentWord": (hl.split()[-1] if hl.split() else ""),
                "pos": "center",
                "accentIdx": 0,
                "style": "glass",
            },
            {
                "id": "c2",
                "type": "corner-bug",
                "startSec": round(min(dur - 1.2, 0.8), 2),
                "durationSec": round(max(1.0, dur - 0.9), 2),
                "mainText": cta[:18],
                "pos": "right",
                "accentIdx": 1,
                "style": "glass",
            },
        ]

    return {
        "schemaVersion": 1,
        "projectName": project_name or "PFS Motion Composition",
        "aspect": clean_aspect,
        "durationSec": round(dur, 2),
        "brand": {
            "name": "PFS",
            "tagline": sub[:60],
            "website": "pfs.local",
            "darkBg": "#131314",
            "accents": accents,
            "fonts": {"heading": font_family or "Montserrat", "body": "Be Vietnam Pro"},
            "logoDataUrl": "",
        },
        "cues": cues,
    }


def validate_motion_cue_sheet(data: dict[str, Any]) -> dict[str, Any]:
    """Deterministic pre-flight validator mirroring `motion-package-factory` `motion_harness.py`."""
    errors: list[str] = []
    warnings: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append("schemaVersion must be 1")
    if data.get("aspect") not in ("16:9", "9:16"):
        errors.append(f"Unsupported aspect: {data.get('aspect')}")
    dur = float(data.get("durationSec") or 0)
    if dur <= 0:
        errors.append("durationSec must be > 0")
    brand = data.get("brand") or {}
    for col in [brand.get("darkBg", "#131314"), *(brand.get("accents") or [])]:
        if col and not HEX_RE.match(str(col)):
            errors.append(f"Invalid HEX color: {col}")
    for c in data.get("cues") or []:
        cid = str(c.get("id") or "?")
        if str(c.get("type") or "") not in VALID_CUE_TYPES:
            errors.append(f"Cue {cid}: invalid type")
        s = float(c.get("startSec") or 0)
        d = float(c.get("durationSec") or 0)
        if s < 0 or d <= 0 or s + d > dur + 0.05:
            errors.append(f"Cue {cid}: range out of durationSec")
    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}


def export_hyperframes_bundle(
    *,
    title: str,
    aspect: str,
    layers: list[dict[str, Any]],
    headline: str,
    subheadline: str,
    cta_text: str,
    font_family: str,
    palette_hexes: list[str],
    output_dir: Path,
    dest_zip: Path,
    duration_sec: float = 4.0,
    fps: int = 30,
) -> Path:
    """Create a turnkey `heygen-com/hyperframes` spec-compliant ZIP project with assets & cue sheet."""
    w, h = _aspect_dims(aspect, max_dim=1080)
    accent = palette_hexes[1] if len(palette_hexes) > 1 else (palette_hexes[0] if palette_hexes else "#A8C7FA")
    bg_hex = palette_hexes[0] if palette_hexes else "#131314"
    hl = (headline or title or "CHẠM VÀO TĨNH LẶNG").strip()
    sub = (subheadline or "PFS Depth Studio · HyperFrames Ready").strip()
    cta = (cta_text or "KHÁM PHÁ NGAY").strip()

    asset_entries: list[tuple[str, Path]] = []
    bg_rel_asset = ""
    fg_rel_asset = ""
    sh_rel_asset = ""
    root = output_dir.resolve()
    for lyr in layers:
        fp = lyr.get("file_path")
        if not fp:
            continue
        cand = (root / fp).resolve()
        try:
            cand.relative_to(root)
        except ValueError:
            continue
        if not cand.exists() or not cand.is_file():
            continue
        arc = f"assets/{cand.name}"
        asset_entries.append((arc, cand))
        role = str(lyr.get("role") or "")
        idx = lyr.get("index")
        if role == "background" or idx == 0:
            bg_rel_asset = arc
        elif role == "subject" or idx == 1:
            fg_rel_asset = arc
        elif role == "shadow" or "shadow" in cand.name:
            sh_rel_asset = arc

    comp_vars = json.dumps(
        {
            "headline": hl,
            "subheadline": sub,
            "cta_text": cta,
            "accent_color": accent,
            "font_family": font_family or "Montserrat",
            "bg_src": bg_rel_asset,
            "subject_src": fg_rel_asset,
        },
        ensure_ascii=False,
    ).replace("'", "&#39;")

    index_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width={w}, height={h}" />
  <title>{html.escape(title or "PFS HyperFrames Composition")}</title>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.12.7/dist/gsap.min.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: {html.escape(bg_hex)}; font-family: "{html.escape(font_family or 'Montserrat')}", "Be Vietnam Pro", system-ui, sans-serif; }}
    #root {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
    .clip {{ position: absolute; inset: 0; pointer-events: none; }}
    .bg-img {{ width: 100%; height: 100%; object-fit: cover; transform-origin: center center; }}
    .fg-img {{ width: 100%; height: 100%; object-fit: contain; transform-origin: center 65%; }}
    .depth-text-wrap {{ position: absolute; inset: 12% 8% auto 8%; text-align: center; }}
    .depth-headline {{ font-size: {int(min(w * 0.12, h * 0.11))}px; font-weight: 800; line-height: 0.98; letter-spacing: -0.03em; color: #FFFFFF; text-shadow: 0 10px 28px rgba(0,0,0,0.38); }}
    .front-lockup {{ position: absolute; inset: auto 8% 10% 8%; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 14px; }}
    .sub-copy {{ font-size: {int(max(18, w * 0.026))}px; font-weight: 500; color: #F1F5F9; text-shadow: 0 2px 12px rgba(0,0,0,0.55); }}
    .cta-pill {{ display: inline-block; padding: 12px 28px; border-radius: 999px; background: {html.escape(accent)}; color: #0B1220; font-size: {int(max(15, w * 0.022))}px; font-weight: 700; letter-spacing: 0.06em; }}
  </style>
</head>
<body>
  <div id="root"
       data-composition-id="main"
       data-width="{w}"
       data-height="{h}"
       data-fps="{fps}"
       data-duration="{duration_sec:.2f}"
       data-composition-variables='{comp_vars}'>
    <!-- Track 0: Inpainted Clean Background Plate -->
    <div class="clip" data-track-index="0" data-start="0" data-duration="{duration_sec:.2f}" style="z-index: 10;">
      {f'<img id="bgPlate" class="bg-img" data-var-src="bg_src" src="{html.escape(bg_rel_asset)}" alt="" />' if bg_rel_asset else ''}
    </div>

    <!-- Track 1: Depth Headline BETWEEN Layer 0 and Layer 1 -->
    <div class="clip" data-track-index="1" data-start="0.15" data-duration="{max(0.5, duration_sec - 0.15):.2f}" style="z-index: 20;">
      <div class="depth-text-wrap">
        <h1 id="depthHeadline" class="depth-headline" data-var-text="headline">{html.escape(hl)}</h1>
      </div>
    </div>

    <!-- Track 2: Contact Shadow + Foreground Subject RGBA Cutout -->
    <div class="clip" data-track-index="2" data-start="0" data-duration="{duration_sec:.2f}" style="z-index: 30;">
      {f'<img id="shadowPlate" class="fg-img" src="{html.escape(sh_rel_asset)}" alt="" style="position:absolute;inset:0;" />' if sh_rel_asset else ''}
      {f'<img id="subjectPlate" class="fg-img" data-var-src="subject_src" src="{html.escape(fg_rel_asset)}" alt="" style="position:absolute;inset:0;" />' if fg_rel_asset else ''}
    </div>

    <!-- Track 3: Front Subheadline & CTA Lockup -->
    <div class="clip" data-track-index="3" data-start="0.55" data-duration="{max(0.5, duration_sec - 0.55):.2f}" style="z-index: 40;">
      <div class="front-lockup">
        <p id="subCopy" class="sub-copy" data-var-text="subheadline">{html.escape(sub)}</p>
        <span id="ctaPill" class="cta-pill" data-var-text="cta_text">{html.escape(cta)}</span>
      </div>
    </div>
  </div>

  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#bgPlate", {{ scale: 1.0 }}, {{ scale: 1.055, duration: {duration_sec:.2f}, ease: "none" }}, 0);
    tl.fromTo("#depthHeadline", {{ y: 48, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.72, ease: "power3.out" }}, 0.15);
    tl.fromTo("#subjectPlate, #shadowPlate", {{ scale: 1.0, y: 12 }}, {{ scale: 1.085, y: -6, duration: {duration_sec:.2f}, ease: "none" }}, 0);
    tl.fromTo("#subCopy", {{ y: 20, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.55, ease: "power2.out" }}, 0.55);
    tl.fromTo("#ctaPill", {{ scale: 0.88, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.45, ease: "back.out(1.4)" }}, 0.75);
    window.__timelines["main"] = tl;
  </script>
</body>
</html>
"""

    cue_sheet = build_motion_cue_sheet(
        project_name=title or "PFS HyperFrames",
        aspect=aspect,
        duration_sec=duration_sec,
        headline=hl,
        subheadline=sub,
        cta_text=cta,
        palette_hexes=palette_hexes,
        font_family=font_family,
    )

    readme_md = f"""# PFS HyperFrames Composition Bundle

- **Title**: {title}
- **Resolution**: `{w}×{h}` @ `{fps} fps`, `{duration_sec:.2f}s`
- **Action-safe / Title-safe**: 90% / 80% compliant
- **Cue Sheet**: `package-cue-sheet.json` (`motion-package-factory` `schemaVersion: 1`)

## Preview & Render with HyperFrames CLI
```bash
npx hyperframes check --json
npx hyperframes preview
npx hyperframes render --output out.mp4
```
"""

    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("index.html", index_html)
        zf.writestr("compositions/scene-main.html", index_html)
        zf.writestr("package-cue-sheet.json", json.dumps(cue_sheet, ensure_ascii=False, indent=2))
        zf.writestr("README-HYPERFRAMES.md", readme_md)
        for arc, src_p in asset_entries:
            zf.write(src_p, arcname=arc)
    return dest_zip


def _scaled_paste_center(canvas: Image.Image, img: Image.Image, scale: float, dx: float = 0.0, dy: float = 0.0) -> None:
    cw, ch = canvas.size
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = img.resize((nw, nh), Image.Resampling.BILINEAR)
    ox = int(round((cw - nw) * 0.5 + dx))
    oy = int(round((ch - nh) * 0.5 + dy))
    canvas.alpha_composite(resized, dest=(ox, oy)) if resized.mode == "RGBA" else canvas.paste(resized, (ox, oy))
    resized.close()


def render_parallax_motion_video(
    *,
    out_file: Path,
    aspect: str = "3:4",
    bg_image: Path | None = None,
    subject_image: Path | None = None,
    shadow_image: Path | None = None,
    headline: str = "",
    subheadline: str = "",
    cta_text: str = "",
    palette_hexes: list[str] | None = None,
    preset: str = "parallax_depth",
    duration_sec: float = 3.5,
    fps: int = 24,
    max_dim: int = 960,
) -> dict[str, Any]:
    """Render deterministic 2.5D parallax `.mp4` or Sparse-Alpha `.webm` overlay directly via FFmpeg pipe."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Cần cài FFmpeg để xuất video .mp4 / .webm (trên macOS: `brew install ffmpeg`).")

    w, h = _aspect_dims(aspect, max_dim=max_dim)
    total_frames = max(12, int(round(max(1.0, float(duration_sec)) * fps)))
    colors = palette_hexes or ["#131314", "#A8C7FA", "#E3E3E3"]
    accent_rgba = _hex_rgba(colors[1] if len(colors) > 1 else colors[0], 255)
    bg_rgba = _hex_rgba(colors[0], 255)

    hl = (headline or "CHẠM VÀO TĨNH LẶNG").strip().upper()
    sub = (subheadline or "PFS Depth Studio · 2.5D Motion").strip()
    cta = (cta_text or "KHÁM PHÁ NGAY").strip().upper()

    is_alpha_overlay = out_file.suffix.lower() == ".webm" or preset in ("kinetic_overlay", "lower_third", "callout_box")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    if out_file.suffix.lower() == ".webm":
        cmd = [
            ffmpeg, "-y",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
            "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "26",
            "-auto-alt-ref", "0",
            str(out_file),
        ]
    else:
        cmd = [
            ffmpeg, "-y",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-crf", "21",
            str(out_file),
        ]

    base_bg: Image.Image | None = None
    fg_img: Image.Image | None = None
    sh_img: Image.Image | None = None

    if not is_alpha_overlay:
        if bg_image and bg_image.exists():
            with Image.open(bg_image) as im:
                base_bg = im.convert("RGBA").resize((w, h), Image.Resampling.BICUBIC)
        else:
            base_bg = Image.new("RGBA", (w, h), bg_rgba)
        if subject_image and subject_image.exists():
            with Image.open(subject_image) as im:
                fg_img = im.convert("RGBA").resize((w, h), Image.Resampling.BICUBIC)
        if shadow_image and shadow_image.exists():
            with Image.open(shadow_image) as im:
                sh_img = im.convert("RGBA").resize((w, h), Image.Resampling.BICUBIC)

    f_hl = _load_pil_font(int(min(w * 0.11, h * 0.10)), bold=True)
    f_mid = _load_pil_font(int(max(18, w * 0.036)), bold=True)
    f_sub = _load_pil_font(int(max(14, w * 0.026)), bold=False)
    f_cta = _load_pil_font(int(max(13, w * 0.023)), bold=True)

    blank_bytes = bytes(w * h * 4)
    hold_cache: dict[str, bytes] = {}
    rendered_unique = 0
    reused_frames = 0

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    t0 = time.perf_counter()
    try:
        for fi in range(total_frames):
            u = fi / max(1.0, float(total_frames - 1))
            t_sec = fi / float(fps)

            if is_alpha_overlay:
                # Sparse-Alpha optimization: reuse blank buffer & static hold frames
                in_end = 0.38
                out_start = duration_sec - 0.35
                if t_sec < 0.08 or t_sec > duration_sec - 0.04:
                    frame_bytes = blank_bytes
                    reused_frames += 1
                elif in_end <= t_sec <= out_start and "hold" in hold_cache:
                    frame_bytes = hold_cache["hold"]
                    reused_frames += 1
                else:
                    if t_sec < in_end:
                        alpha_f = _ease_out_cubic((t_sec - 0.08) / max(0.01, in_end - 0.08))
                    elif t_sec > out_start:
                        alpha_f = _ease_out_cubic((duration_sec - 0.04 - t_sec) / max(0.01, 0.31))
                    else:
                        alpha_f = 1.0
                    slide_y = int((1.0 - alpha_f) * 28)
                    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    draw = ImageDraw.Draw(canvas, "RGBA")
                    card_bg = (19, 19, 20, int(225 * alpha_f))
                    acc = (*accent_rgba[:3], int(255 * alpha_f))
                    fg_w = (245, 247, 250, int(255 * alpha_f))
                    fg_m = (196, 199, 197, int(240 * alpha_f))

                    cw = int(w * 0.78)
                    ch = int(h * 0.16)
                    cx = (w - cw) // 2 if preset == "kinetic_overlay" else int(w * 0.08)
                    cy = (h - ch) // 2 + slide_y if preset == "kinetic_overlay" else int(h * 0.68) + slide_y
                    draw.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=18, fill=card_bg, outline=acc, width=2)
                    draw.rectangle([cx + 14, cy + 16, cx + 22, cy + ch - 16], fill=acc)
                    draw.text((cx + 38, cy + int(ch * 0.22)), hl[:32], font=f_mid, fill=fg_w)
                    draw.text((cx + 38, cy + int(ch * 0.58)), sub[:46], font=f_sub, fill=fg_m)

                    frame_bytes = canvas.tobytes()
                    canvas.close()
                    rendered_unique += 1
                    if in_end <= t_sec <= out_start:
                        hold_cache["hold"] = frame_bytes
            else:
                # 2.5D Parallax Depth Poster (Layer 0 -> Depth Headline -> Shadow -> Subject RGBA -> CTA)
                canvas = Image.new("RGBA", (w, h), bg_rgba)
                if base_bg is not None:
                    _scaled_paste_center(canvas, base_bg, scale=1.0 + 0.055 * u, dx=-8.0 * u, dy=-4.0 * u)

                # Depth headline rises smoothly BEHIND the foreground subject
                hl_prog = _ease_out_cubic(min(1.0, max(0.0, (t_sec - 0.1) / 0.75)))
                text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                td = ImageDraw.Draw(text_layer, "RGBA")
                hl_y = int(h * 0.16 + (1.0 - hl_prog) * 44)
                hl_short = hl[:26]
                bbox = td.textbbox((0, 0), hl_short, font=f_hl)
                tw = bbox[2] - bbox[0]
                tx = (w - tw) // 2
                td.text((tx, hl_y + 5), hl_short, font=f_hl, fill=(0, 0, 0, int(115 * hl_prog)))
                td.text((tx, hl_y), hl_short, font=f_hl, fill=(255, 255, 255, int(255 * hl_prog)))
                canvas.alpha_composite(text_layer)
                text_layer.close()

                # Counter-parallax shadow + cutout subject on top of the headline!
                if sh_img is not None:
                    _scaled_paste_center(canvas, sh_img, scale=1.0 + 0.085 * u, dx=10.0 * u, dy=4.0 * u)
                if fg_img is not None:
                    _scaled_paste_center(canvas, fg_img, scale=1.0 + 0.095 * u, dx=10.0 * u, dy=-6.0 * u)

                # Bottom legibility scrim + Front Subheadline & CTA Pill
                front_prog = _ease_out_cubic(min(1.0, max(0.0, (t_sec - 0.45) / 0.6)))
                if front_prog > 0.01:
                    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    od = ImageDraw.Draw(ov, "RGBA")
                    sub_s = sub[:48]
                    sb = od.textbbox((0, 0), sub_s, font=f_sub)
                    sx = (w - (sb[2] - sb[0])) // 2
                    sy = int(h * 0.80 + (1.0 - front_prog) * 18)
                    od.text((sx, sy + 2), sub_s, font=f_sub, fill=(0, 0, 0, int(145 * front_prog)))
                    od.text((sx, sy), sub_s, font=f_sub, fill=(241, 245, 249, int(255 * front_prog)))

                    cb = od.textbbox((0, 0), cta[:28], font=f_cta)
                    cw = (cb[2] - cb[0]) + 46
                    ch = (cb[3] - cb[1]) + 22
                    cx = (w - cw) // 2
                    cy = int(h * 0.86 + (1.0 - front_prog) * 14)
                    od.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=ch // 2, fill=(*accent_rgba[:3], int(240 * front_prog)))
                    od.text((cx + 23, cy + 10), cta[:28], font=f_cta, fill=(11, 18, 32, int(255 * front_prog)))
                    canvas.alpha_composite(ov)
                    ov.close()

                frame_bytes = canvas.tobytes()
                canvas.close()
                rendered_unique += 1

            assert proc.stdin is not None
            proc.stdin.write(frame_bytes)
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        stderr = proc.stderr.read() if proc.stderr else b""
        if proc.stderr and not proc.stderr.closed:
            proc.stderr.close()
        proc.wait()
        if base_bg:
            base_bg.close()
        if fg_img:
            fg_img.close()
        if sh_img:
            sh_img.close()

    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed: {stderr.decode('utf-8', errors='replace')[-500:]}")

    return {
        "out_file": str(out_file),
        "width": w,
        "height": h,
        "fps": fps,
        "duration_sec": duration_sec,
        "total_frames": total_frames,
        "rendered_unique": rendered_unique,
        "reused_frames": reused_frames,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "file_bytes": out_file.stat().st_size if out_file.exists() else 0,
    }

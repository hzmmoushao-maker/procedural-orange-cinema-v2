#!/usr/bin/env python3
"""editorial_kit.py — V2 Multi-Modal Assembly, Video Backdrop & Frosted Drawer Engine.

Visually neutral OpenCV + Pillow + FFmpeg production toolkit supporting native
``16:9`` (1920x1080 default), ``3:4`` (1080x1440), and ``9:16`` (1080x1920)
pipelines across heterogeneous segments (Web 2.5D, Three.js, Blender 4.5, AI
video clips, packaged screencasts, living video backdrops, and archival docs).

Public Python API
-----------------
- ``resolve_canvas_size(aspect, width, height)``: Native ``16:9 | 3:4 | 9:16`` resolver.
- ``package_footage_clip(...)``: Speed-ramped screen recording with matte bezel,
  Blaze Orange spotlight zoom, step pill, and optional ``drawer_overlay``
  (frosted white studio glass theory card with title, bullets, & curve diagram).
- ``render_video_backdrop_clip(...)``: Normalizes living commercial/keynote video
  to target aspect & fps with luminance dimming, subtle optical blur, calm slow
  push-in, and ``fg_overlay_fn`` hook for floating 2.5D cards & orange highlights.
- ``render_document_highlight_clip(...)``: Oblique 2.5D paper push-in with
  Blaze Orange multiply highlight sweep and EN->ZH translation card reveal.
- ``assemble_multimodal_timeline(...)``: Frame-rate/resolution/BT.709 normalizing
  concat pipeline + 48kHz stereo AAC audio mux.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
VALID_THEMES = ("darkroom", "daylight", "mixed")
ASPECT_DIMS: dict[str, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "3:4": (1080, 1440),
    "9:16": (1080, 1920),
}

AE_CURVES: dict[str, tuple[float, float, float, float]] = {
    "camera_relocate": (0.16, 1.0, 0.30, 1.0),
    "camera_snap": (0.10, 1.0, 0.22, 1.0),
    "slam": (0.12, 1.0, 0.20, 1.0),
    "smooth_io": (0.42, 0.0, 0.20, 1.0),
    "whip_out": (0.65, 0.0, 0.35, 1.0),
}


def _find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin" / name
    if local.exists():
        return str(local)
    return name


def resolve_canvas_size(
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
) -> tuple[int, int]:
    """Resolve output pixel dimensions from ``aspect`` (16:9, 3:4, 9:16) or explicit overrides."""
    if width is not None and height is not None:
        return int(width), int(height)
    key = str(aspect).strip()
    if key not in ASPECT_DIMS:
        raise ValueError(f"Unsupported aspect {aspect!r}; expected one of {tuple(ASPECT_DIMS.keys())}.")
    def_w, def_h = ASPECT_DIMS[key]
    return int(width or def_w), int(height or def_h)


def _validate_theme(theme: str) -> str:
    t = str(theme).strip().lower()
    if t not in VALID_THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected one of {VALID_THEMES}.")
    return "darkroom" if t == "mixed" else t


def _clamp01(u: float) -> float:
    return 0.0 if u <= 0.0 else (1.0 if u >= 1.0 else float(u))


def _lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def _hex_to_rgb_255(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.strip().lstrip("#")
    if len(h) != 6 or not re.fullmatch(r"[0-9A-Fa-f]{6}", h):
        raise ValueError(f"Expected #RRGGBB hex color, got {hex_str!r}")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _hex_to_bgr_f32(hex_str: str) -> np.ndarray:
    r, g, b = _hex_to_rgb_255(hex_str)
    return np.array([b / 255.0, g / 255.0, r / 255.0], dtype=np.float32)


def cubic_bezier_1d(x1: float, y1: float, x2: float, y2: float, u: float) -> float:
    """Evaluate a 1D cubic Bezier easing curve y(x=u) using Newton-Raphson + bisection."""
    u_c = _clamp01(u)
    if u_c <= 0.0:
        return 0.0
    if u_c >= 1.0:
        return 1.0
    if x1 == y1 and x2 == y2:
        return u_c

    cx = 3.0 * x1
    bx = 3.0 * (x2 - x1) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * y1
    by = 3.0 * (y2 - y1) - cy
    ay = 1.0 - cy - by

    lo, hi, s = 0.0, 1.0, u_c
    for _ in range(8):
        err = ((ax * s + bx) * s + cx) * s - u_c
        if abs(err) < 1e-7:
            return ((ay * s + by) * s + cy) * s
        if err < 0.0:
            lo = s
        else:
            hi = s
        dx = (3.0 * ax * s + 2.0 * bx) * s + cx
        if abs(dx) > 1e-6:
            nxt = s - err / dx
            s = nxt if lo < nxt < hi else 0.5 * (lo + hi)
        else:
            s = 0.5 * (lo + hi)

    for _ in range(14):
        err = ((ax * s + bx) * s + cx) * s - u_c
        if abs(err) < 1e-7 or (hi - lo) < 1e-7:
            break
        if err < 0.0:
            lo = s
        else:
            hi = s
        s = 0.5 * (lo + hi)
    return ((ay * s + by) * s + cy) * s


def ae_ease(u: float, curve_name: str = "smooth_io") -> float:
    """Evaluate a named After Effects speed-graph curve from AE_CURVES."""
    if curve_name not in AE_CURVES:
        raise ValueError(f"Unknown AE curve {curve_name!r}; expected one of {sorted(AE_CURVES.keys())}")
    x1, y1, x2, y2 = AE_CURVES[curve_name]
    return cubic_bezier_1d(x1, y1, x2, y2, u)


def _font_candidates(prefer: str = "display", bold: bool = True) -> list[tuple[Path, int]]:
    candidates: list[tuple[Path, int]] = []
    if prefer == "callout":
        order = ("DingTalkJinBuTi.ttf", "SmileySans.otf", "Inter.ttf")
    elif prefer == "latin":
        order = ("Inter.ttf", "Tinos-Bold.ttf", "RobotoSlab.ttf", "DingTalkJinBuTi.ttf")
    else:
        order = ("SmileySans.otf", "DingTalkJinBuTi.ttf", "Inter.ttf")

    for name in order:
        p = SKILL_FONTS_DIR / name
        if p.exists():
            candidates.append((p, 0))

    assets_v2 = Path("/System/Library/AssetsV2")
    if assets_v2.exists():
        candidates.extend((p, 11 if bold else 7) for p in sorted(assets_v2.glob("**/PingFang.ttc")))
    for p, idx in (
        (Path("/System/Library/Fonts/Hiragino Sans GB.ttc"), 2 if bold else 0),
        (Path("/System/Library/Fonts/STHeiti Medium.ttc"), 0),
    ):
        if p.exists():
            candidates.append((p, idx))
    return candidates


def _font_covers_text(font: ImageFont.FreeTypeFont, text: str) -> bool:
    try:
        notdef = bytes(font.getmask("\ufffe"))
    except Exception:
        return True
    for ch in text:
        if ch.isspace():
            continue
        try:
            if bytes(font.getmask(ch)) == notdef:
                return False
        except Exception:
            return False
    return True


def load_cjk_font(size: int, bold: bool = False, prefer: str = "display", sample_text: str = "") -> ImageFont.FreeTypeFont:
    """Load bundled skill CJK/editorial fonts or macOS system CJK fonts with zero tofu."""
    candidates = _font_candidates(prefer=prefer, bold=bold)
    fallback_font: ImageFont.FreeTypeFont | None = None
    for path, index in candidates:
        try:
            font = ImageFont.truetype(str(path), size=max(8, int(size)), index=index)
        except OSError:
            continue
        if fallback_font is None:
            fallback_font = font
        if not sample_text or _font_covers_text(font, sample_text):
            return font
    if fallback_font is not None:
        return fallback_font
    raise FileNotFoundError("No CJK or fallback TrueType font found in assets/fonts/ or system fonts.")


class FFmpegVideoPipe:
    """Stream contiguous raw ``bgr24`` numpy frames straight into BT.709 H.264 MP4."""

    def __init__(
        self,
        out_mp4: str | Path,
        width: int = 1920,
        height: int = 1080,
        fps: int = 30,
        audio_wav: str | Path | None = None,
        crf: int = 16,
    ) -> None:
        self.out_mp4 = Path(out_mp4)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.crf = int(crf)
        self.audio_wav = Path(audio_wav) if audio_wav is not None else None
        self._proc: subprocess.Popen[bytes] | None = None
        self.frame_count = 0

    def __enter__(self) -> "FFmpegVideoPipe":
        self.out_mp4.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = _find_bin("ffmpeg")
        cmd = [
            ffmpeg,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{self.width}x{self.height}",
            "-r",
            str(self.fps),
            "-i",
            "-",
        ]
        if self.audio_wav is not None:
            cmd.extend(["-i", str(self.audio_wav), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest"])
        cmd.extend([
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(self.crf),
            "-pix_fmt",
            "yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-movflags",
            "+faststart",
            str(self.out_mp4),
        ])
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return self

    def write(self, frame_bgr: np.ndarray) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise RuntimeError("FFmpegVideoPipe must be used inside a 'with' block.")
        if frame_bgr.shape[:2] != (self.height, self.width):
            raise ValueError(f"Expected frame {(self.height, self.width)}, got {frame_bgr.shape[:2]}")
        self._proc.stdin.write(np.ascontiguousarray(frame_bgr, dtype=np.uint8).tobytes())
        self.frame_count += 1

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._proc is None:
            return
        if self._proc.stdin is not None:
            self._proc.stdin.close()
            self._proc.stdin = None
        stderr = self._proc.stderr.read() if self._proc.stderr is not None else b""
        rc = self._proc.wait()
        if exc_type is None and rc != 0:
            raise RuntimeError(f"FFmpegVideoPipe failed (code {rc}):\n{stderr.decode('utf-8', 'replace')}")


def _rounded_mask(w: int, h: int, radius: int) -> np.ndarray:
    """Generate an antialiased [0..1] float32 mask of size (h, w, 1) with rounded corners."""
    ss = 2
    img = Image.new("L", (w * ss, h * ss), 0)
    draw = ImageDraw.Draw(img)
    r = max(2, int(radius * ss))
    draw.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=r, fill=255)
    resized = img.resize((w, h), Image.Resampling.LANCZOS)
    return (np.asarray(resized, dtype=np.float32) / 255.0)[:, :, None]


def _make_matte_stage(
    width: int,
    height: int,
    box_x: int,
    box_y: int,
    box_w: int,
    box_h: int,
    radius: int,
    theme: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Build zero-tint darkroom/daylight matte stage with subtle shadow and frame hairline."""
    eff_theme = _validate_theme(theme)
    bg_val = 14 if eff_theme == "darkroom" else 232  # #0E0E0E vs #E8E8E8 (strict R==G==B)
    canvas = Image.new("RGB", (width, height), (bg_val, bg_val, bg_val))

    shadow_alpha = 140 if eff_theme == "darkroom" else 65
    shadow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    dy = max(6, int(round(height * 0.012)))
    blur_r = max(10, int(round(min(width, height) * 0.022)))
    sd.rounded_rectangle(
        (box_x, box_y + dy, box_x + box_w, box_y + box_h + dy),
        radius=radius,
        fill=(0, 0, 0, shadow_alpha),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=blur_r))
    base_rgba = Image.alpha_composite(canvas.convert("RGBA"), shadow_layer)

    bd_col = (46, 46, 46, 255) if eff_theme == "darkroom" else (196, 196, 196, 255)
    bd = ImageDraw.Draw(base_rgba)
    bd.rounded_rectangle((box_x - 1, box_y - 1, box_x + box_w, box_y + box_h), radius=radius + 1, outline=bd_col, width=2)

    bg_rgb = np.asarray(base_rgba.convert("RGB"), dtype=np.uint8)
    bg_bgr = bg_rgb[:, :, ::-1].copy()
    mask = _rounded_mask(box_w, box_h, radius=radius)
    return bg_bgr, mask


def _render_step_tag_rgba(
    step_tag: str,
    canvas_w: int,
    canvas_h: int,
    theme: str,
    accent_hex: str,
) -> tuple[np.ndarray, int, int]:
    """Render a 2x-supersampled restrained CJK step pill badge in BGRA."""
    eff_theme = _validate_theme(theme)
    ss = 2
    font_px = max(20, int(round(min(canvas_w, canvas_h) * 0.025))) * ss
    font = load_cjk_font(font_px, bold=True, prefer="display", sample_text=step_tag)

    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    bb = probe.textbbox((0, 0), step_tag, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]

    pad_x = int(round(font_px * 0.72))
    pad_y = int(round(font_px * 0.44))
    dot_d = max(10, int(round(font_px * 0.36)))
    dot_gap = int(round(font_px * 0.44))

    pw = pad_x * 2 + dot_d + dot_gap + tw
    ph = pad_y * 2 + th

    ar, ag, ab = _hex_to_rgb_255(accent_hex)
    if eff_theme == "darkroom":
        pill_bg = (18, 18, 18, 228)
        pill_bd = (54, 54, 54, 240)
        text_rgb = (242, 242, 240, 255)
    else:
        pill_bg = (250, 250, 250, 238)
        pill_bd = (196, 196, 196, 245)
        text_rgb = (20, 20, 20, 255)

    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((1, 1, pw - 2, ph - 2), radius=ph // 2, fill=pill_bg, outline=pill_bd, width=2)

    dot_x = pad_x
    dot_y = (ph - dot_d) // 2
    draw.ellipse((dot_x, dot_y, dot_x + dot_d, dot_y + dot_d), fill=(ar, ag, ab, 255))

    tx = dot_x + dot_d + dot_gap - bb[0]
    ty = (ph - th) // 2 - bb[1]
    draw.text((tx, ty), step_tag, font=font, fill=text_rgb)

    out_w, out_h = max(2, pw // ss), max(2, ph // ss)
    final_pil = img.resize((out_w, out_h), Image.Resampling.LANCZOS)
    rgba = np.asarray(final_pil, dtype=np.uint8)
    bgra = rgba[:, :, [2, 1, 0, 3]].copy()
    return bgra, out_w, out_h


def composite_bgra(dst_bgr: np.ndarray, overlay_bgra: np.ndarray, x0: int, y0: int, alpha_scale: float = 1.0) -> None:
    """Alpha-composite ``overlay_bgra`` in-place onto ``dst_bgr`` at ``(x0, y0)``."""
    oh, ow = overlay_bgra.shape[:2]
    dh, dw = dst_bgr.shape[:2]
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(dw, x0 + ow), min(dh, y0 + oh)
    if x2 <= x1 or y2 <= y1:
        return
    ox1, oy1 = x1 - x0, y1 - y0
    ox2, oy2 = ox1 + (x2 - x1), oy1 + (y2 - y1)
    ov = overlay_bgra[oy1:oy2, ox1:ox2]
    a = (ov[:, :, 3:4].astype(np.float32) / 255.0) * float(alpha_scale)
    roi = dst_bgr[y1:y2, x1:x2].astype(np.float32)
    dst_bgr[y1:y2, x1:x2] = np.clip(roi * (1.0 - a) + ov[:, :, :3].astype(np.float32) * a, 0.0, 255.0).astype(np.uint8)


_composite_bgra = composite_bgra


def _probe_video_meta(video_path: Path) -> tuple[int, int, float, float]:
    """Return ``(width, height, fps, duration_s)`` using ffprobe + OpenCV fallback."""
    ffprobe = _find_bin("ffprobe")
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate,r_frame_rate,duration:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        try:
            payload = json.loads(res.stdout)
            st = (payload.get("streams") or [{}])[0]
            w = int(st.get("width") or 0)
            h = int(st.get("height") or 0)
            rate_str = st.get("avg_frame_rate") or st.get("r_frame_rate") or "30/1"
            num, den = (float(x) for x in rate_str.split("/")) if "/" in rate_str else (float(rate_str), 1.0)
            fps = num / den if den > 0 and num > 0 else 30.0
            dur = float(st.get("duration") or (payload.get("format") or {}).get("duration") or 0.0)
            if w > 0 and h > 0 and dur > 0:
                return w, h, fps, dur
        except (ValueError, KeyError, ZeroDivisionError):
            pass

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open source video: {video_path}")
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    dur = max(0.05, n_frames / max(1.0, fps))
    return w, h, fps, dur


def _apply_spotlight_overlay(
    viewport_bgr: np.ndarray,
    rel_rect: tuple[float, float, float, float],
    u_env: float,
    dim_alpha: float,
    accent_hex: str,
) -> np.ndarray:
    """Dim surrounding UI softly outside ``rel_rect`` and draw crisp accent focus border."""
    if u_env <= 1e-4:
        return viewport_bgr
    vh, vw = viewport_bgr.shape[:2]
    rx, ry, rw, rh = rel_rect
    x0 = int(round(max(0.0, min(1.0, rx)) * vw))
    y0 = int(round(max(0.0, min(1.0, ry)) * vh))
    x1 = int(round(max(0.0, min(1.0, rx + rw)) * vw))
    y1 = int(round(max(0.0, min(1.0, ry + rh)) * vh))
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return viewport_bgr

    out = viewport_bgr.astype(np.float32)
    eff_dim = float(dim_alpha) * float(u_env)
    cutout = np.zeros((vh, vw), dtype=np.float32)
    pad = max(2, int(round(min(vw, vh) * 0.004)))
    cx0, cy0 = max(0, x0 - pad), max(0, y0 - pad)
    cx1, cy1 = min(vw, x1 + pad), min(vh, y1 + pad)
    cutout[cy0:cy1, cx0:cx1] = 1.0
    cutout = cv2.GaussianBlur(cutout, (0, 0), sigmaX=3.0, sigmaY=3.0)

    dim_factor = (1.0 - eff_dim) + eff_dim * cutout
    out *= dim_factor[:, :, None]

    ar, ag, ab = _hex_to_rgb_255(accent_hex)
    accent_bgr = np.array([ab, ag, ar], dtype=np.float32)
    overlay_layer = np.zeros((vh, vw, 3), dtype=np.uint8)
    stroke_mask = np.zeros((vh, vw), dtype=np.uint8)
    thick = max(2, int(round(min(vw, vh) * 0.0026)))
    cv2.rectangle(stroke_mask, (cx0, cy0), (cx1, cy1), 255, thickness=thick, lineType=cv2.LINE_AA)

    tick = max(10, int(round(min(cx1 - cx0, cy1 - cy0) * 0.16)))
    t_thick = thick + 2
    for px, py, dx, dy in (
        (cx0, cy0, 1, 1),
        (cx1, cy0, -1, 1),
        (cx0, cy1, 1, -1),
        (cx1, cy1, -1, -1),
    ):
        cv2.line(stroke_mask, (px, py), (px + dx * tick, py), 255, thickness=t_thick, lineType=cv2.LINE_AA)
        cv2.line(stroke_mask, (px, py), (px, py + dy * tick), 255, thickness=t_thick, lineType=cv2.LINE_AA)

    alpha_s = (stroke_mask.astype(np.float32) / 255.0) * float(u_env)
    overlay_layer[:, :] = accent_bgr.astype(np.uint8)
    out = out * (1.0 - alpha_s[:, :, None]) + overlay_layer.astype(np.float32) * alpha_s[:, :, None]
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def _wrap_text_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Wrap mixed CJK/Latin text cleanly within ``max_w`` pixels without truncation."""
    lines: list[str] = []
    for para in text.splitlines() or [text]:
        cur = ""
        i = 0
        while i < len(para):
            ch = para[i]
            if ch.isascii() and ch.isalnum():
                j = i
                while j < len(para) and para[j].isascii() and (para[j].isalnum() or para[j] in ".-_/"):
                    j += 1
                token = para[i:j]
                i = j
            else:
                token = ch
                i += 1
            cand = token if not cur else (cur + token)
            bb = draw.textbbox((0, 0), cand, font=font)
            if (bb[2] - bb[0]) <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur.strip())
                cur = token.lstrip()
        if cur:
            lines.append(cur.strip())
    return lines or [text]


def _render_drawer_content_bgra(
    drawer_cfg: dict,
    card_w: int,
    card_h: int,
    accent_hex: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Render 2x-supersampled frosted white glass theory card foreground (BGRA + rounded mask)."""
    ss = 2
    cw, ch = max(120, int(card_w)) * ss, max(120, int(card_h)) * ss
    ar, ag, ab = _hex_to_rgb_255(accent_hex)
    radius = max(18, int(round(min(cw, ch) * 0.036)))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    draw = ImageDraw.Draw(fg)

    # Crisp specular glass edge border & inner top highlight sheen
    draw.rounded_rectangle(
        (2, 2, cw - 3, ch - 3),
        radius=radius,
        outline=(255, 255, 255, 235),
        width=max(2, int(round(1.5 * ss))),
    )
    draw.rounded_rectangle(
        (5, 5, cw - 6, ch - 6),
        radius=max(6, radius - 3),
        outline=(20, 20, 20, 28),
        width=max(1, ss),
    )

    pad_x = int(round(cw * 0.08))
    cur_y = int(round(ch * 0.075))
    inner_w = max(80, cw - 2 * pad_x)

    # Optional subtitle pill + Blaze Orange accent bar
    subtitle = str(drawer_cfg.get("subtitle") or "").strip()
    bar_w = int(round(cw * 0.14))
    bar_h = max(6, int(round(ch * 0.008)))
    draw.rounded_rectangle((pad_x, cur_y, pad_x + bar_w, cur_y + bar_h), radius=bar_h // 2, fill=(ar, ag, ab, 255))
    if subtitle:
        sub_sz = max(16, int(round(min(cw, ch) * 0.028)))
        sub_font = load_cjk_font(sub_sz, bold=True, prefer="latin", sample_text=subtitle)
        sbb = draw.textbbox((0, 0), subtitle, font=sub_font)
        draw.text((pad_x + bar_w + int(round(cw * 0.035)) - sbb[0], cur_y - int(round(sub_sz * 0.35)) - sbb[1]), subtitle, font=sub_font, fill=(ar, ag, ab, 240))
    cur_y += bar_h + int(round(ch * 0.036))

    # Title
    title = str(drawer_cfg.get("title") or "").strip()
    if title:
        title_sz = max(26, int(round(min(cw, ch) * 0.062)))
        t_font = load_cjk_font(title_sz, bold=True, prefer="display", sample_text=title)
        t_lines = _wrap_text_lines(draw, title, t_font, inner_w)
        line_h = int(round(title_sz * 1.24))
        for ln in t_lines[:3]:
            bb = draw.textbbox((0, 0), ln, font=t_font)
            draw.text((pad_x - bb[0], cur_y - bb[1]), ln, font=t_font, fill=(16, 16, 18, 255))
            cur_y += line_h
        cur_y += int(round(ch * 0.025))

    # Divider hairline
    draw.line((pad_x, cur_y, cw - pad_x, cur_y), fill=(20, 20, 20, 32), width=max(1, ss))
    cur_y += int(round(ch * 0.032))

    # Optional bullets
    bullets = [str(b).strip() for b in (drawer_cfg.get("bullets") or []) if str(b).strip()]
    has_curve = drawer_cfg.get("curve") is not None and drawer_cfg.get("curve") is not False
    curve_reserve = int(round(ch * 0.34)) if has_curve else 0
    avail_bullet_bottom = ch - int(round(ch * 0.07)) - curve_reserve

    if bullets:
        b_sz = max(20, int(round(min(cw, ch) * 0.040)))
        b_font = load_cjk_font(b_sz, bold=False, prefer="callout", sample_text="".join(bullets))
        dot_r = max(5, int(round(b_sz * 0.16)))
        text_indent = dot_r * 2 + int(round(b_sz * 0.55))
        b_line_h = int(round(b_sz * 1.32))
        for b_text in bullets:
            if cur_y + b_line_h > avail_bullet_bottom:
                break
            b_lines = _wrap_text_lines(draw, b_text, b_font, max(40, inner_w - text_indent))
            dot_cy = cur_y + int(round(b_sz * 0.54))
            draw.ellipse(
                (pad_x, dot_cy - dot_r, pad_x + 2 * dot_r, dot_cy + dot_r),
                fill=(ar, ag, ab, 255),
            )
            for ln in b_lines:
                if cur_y + b_line_h > avail_bullet_bottom:
                    break
                bb = draw.textbbox((0, 0), ln, font=b_font)
                draw.text((pad_x + text_indent - bb[0], cur_y - bb[1]), ln, font=b_font, fill=(32, 32, 36, 248))
                cur_y += b_line_h
            cur_y += int(round(ch * 0.014))

    # Optional Curve Diagram
    if has_curve:
        curve_spec = drawer_cfg["curve"]
        box_top = max(cur_y + int(round(ch * 0.015)), ch - int(round(ch * 0.36)))
        box_bot = ch - int(round(ch * 0.065))
        box_l = pad_x
        box_r = cw - pad_x
        if box_bot > box_top + 60:
            c_rad = max(10, int(round(min(cw, ch) * 0.022)))
            draw.rounded_rectangle(
                (box_l, box_top, box_r, box_bot),
                radius=c_rad,
                fill=(255, 255, 255, 165),
                outline=(20, 20, 20, 36),
                width=max(1, ss),
            )
            c_pad = int(round((box_r - box_l) * 0.08))
            gx0, gy0 = box_l + c_pad, box_top + int(round((box_bot - box_top) * 0.22))
            gx1, gy1 = box_r - c_pad, box_bot - int(round((box_bot - box_top) * 0.14))

            c_label = ""
            c_type = "sigmoid"
            pts_norm: list[tuple[float, float]] = []
            if isinstance(curve_spec, dict):
                c_label = str(curve_spec.get("label") or "").strip()
                c_type = str(curve_spec.get("type") or "sigmoid").strip().lower()
                if curve_spec.get("points"):
                    pts_norm = [(float(p[0]), float(p[1])) for p in curve_spec["points"]]
            elif isinstance(curve_spec, list):
                pts_norm = [(float(p[0]), float(p[1])) for p in curve_spec]
            elif isinstance(curve_spec, str):
                c_type = curve_spec.strip().lower()

            if c_label:
                lbl_sz = max(16, int(round(min(cw, ch) * 0.028)))
                lbl_font = load_cjk_font(lbl_sz, bold=True, prefer="latin", sample_text=c_label)
                lbb = draw.textbbox((0, 0), c_label, font=lbl_font)
                draw.text((gx0 - lbb[0], box_top + int(round((box_bot - box_top) * 0.06)) - lbb[1]), c_label, font=lbl_font, fill=(50, 50, 56, 220))

            # Gridlines & axes
            for k in range(1, 4):
                yk = int(round(_lerp(gy0, gy1, k / 4.0)))
                draw.line((gx0, yk, gx1, yk), fill=(20, 20, 20, 20), width=max(1, ss))
            draw.line((gx0, gy0, gx0, gy1), fill=(24, 24, 24, 120), width=max(2, ss))
            draw.line((gx0, gy1, gx1, gy1), fill=(24, 24, 24, 120), width=max(2, ss))

            if not pts_norm:
                n_pts = 48
                for k in range(n_pts + 1):
                    u = k / float(n_pts)
                    if c_type == "ease_out":
                        y_val = 1.0 - (1.0 - u) ** 2.6
                    elif c_type == "linear":
                        y_val = u
                    else:  # sigmoid / S-curve
                        s = 1.0 / (1.0 + math.exp(-8.0 * (u - 0.5)))
                        s0 = 1.0 / (1.0 + math.exp(4.0))
                        y_val = (s - s0) / (1.0 - 2.0 * s0)
                    pts_norm.append((u, _clamp01(y_val)))

            px_pts = [(int(round(_lerp(gx0, gx1, _clamp01(px)))), int(round(_lerp(gy1, gy0, _clamp01(py))))) for px, py in pts_norm]
            if len(px_pts) >= 2:
                poly_fill = [(px_pts[0][0], gy1)] + px_pts + [(px_pts[-1][0], gy1)]
                draw.polygon(poly_fill, fill=(ar, ag, ab, 32))
                draw.line(px_pts, fill=(ar, ag, ab, 255), width=max(4, int(round(3.0 * ss))), joint="curve")
                mid_pt = px_pts[len(px_pts) // 2]
                r_dot = max(6, int(round(4.5 * ss)))
                draw.ellipse((mid_pt[0] - r_dot, mid_pt[1] - r_dot, mid_pt[0] + r_dot, mid_pt[1] + r_dot), fill=(ar, ag, ab, 255), outline=(255, 255, 255, 255), width=max(2, ss))

    out_w, out_h = max(60, int(card_w)), max(60, int(card_h))
    fg_out = fg.resize((out_w, out_h), Image.Resampling.LANCZOS)
    rgba = np.asarray(fg_out, dtype=np.uint8)
    bgra = rgba[:, :, [2, 1, 0, 3]].copy()
    mask = _rounded_mask(out_w, out_h, radius=max(9, radius // ss))
    return bgra, mask


def _composite_frosted_drawer(
    frame_bgr: np.ndarray,
    drawer_bgra: np.ndarray,
    drawer_mask: np.ndarray,
    x_pos: int,
    y_pos: int,
    blur_sigma: float = 18.0,
    glass_opacity: float = 0.80,
) -> None:
    """Apply real optical backdrop blur + frosted white glass panel + foreground theory card."""
    fh, fw = frame_bgr.shape[:2]
    ch, cw = drawer_bgra.shape[:2]

    x1, y1 = max(0, x_pos), max(0, y_pos)
    x2, y2 = min(fw, x_pos + cw), min(fh, y_pos + ch)
    if x2 <= x1 or y2 <= y1:
        return

    ox1, oy1 = x1 - x_pos, y1 - y_pos
    ox2, oy2 = ox1 + (x2 - x1), oy1 + (y2 - y1)

    # Expand blur sampling pad slightly to avoid edge darkening
    pad = max(12, int(round(blur_sigma * 2.0)))
    bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
    bx2, by2 = min(fw, x2 + pad), min(fh, y2 + pad)
    patch = frame_bgr[by1:by2, bx1:bx2]
    blurred_patch = cv2.GaussianBlur(patch, (0, 0), sigmaX=float(blur_sigma), sigmaY=float(blur_sigma))
    blurred_roi = blurred_patch[y1 - by1 : y2 - by1, x1 - bx1 : x2 - bx1].astype(np.float32)

    # Subtle drop shadow around visible card edge on frame_bgr
    m_crop = drawer_mask[oy1:oy2, ox1:ox2]
    glass_rgb = np.full_like(blurred_roi, 248.0, dtype=np.float32)
    frosted = blurred_roi * (1.0 - float(glass_opacity)) + glass_rgb * float(glass_opacity)

    roi_orig = frame_bgr[y1:y2, x1:x2].astype(np.float32)
    blended = roi_orig * (1.0 - m_crop) + frosted * m_crop
    frame_bgr[y1:y2, x1:x2] = np.clip(blended, 0.0, 255.0).astype(np.uint8)

    # Composite crisp 2x-supersampled borders, title, bullets & curve on top
    composite_bgra(frame_bgr, drawer_bgra[oy1:oy2, ox1:ox2], x1, y1, alpha_scale=1.0)


def package_footage_clip(
    src_mp4: str | Path,
    out_mp4: str | Path,
    start_s: float = 0.0,
    end_s: float | None = None,
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
    fps: int = 30,
    speed: float = 1.0,
    spotlight_rect: tuple[float, float, float, float] | None = None,
    zoom_to_spotlight: bool = False,
    dim_alpha: float = 0.58,
    accent_hex: str = "#F25114",
    step_tag: str | None = None,
    drawer_overlay: dict | None = None,
    theme: str = "darkroom",
    crf: int = 16,
) -> Path:
    """Package real footage / screen capture with speed ramp, matte bezel, UI spotlight, step pill & frosted drawer."""
    src_path = Path(src_mp4)
    if not src_path.exists():
        raise FileNotFoundError(f"Source footage not found: {src_path}")
    if float(speed) <= 0.0:
        raise ValueError(f"speed must be > 0, got {speed}")
    eff_theme = _validate_theme(theme)
    _hex_to_rgb_255(accent_hex)
    out_w, out_h = resolve_canvas_size(aspect, width, height)

    src_w, src_h, src_fps, src_dur = _probe_video_meta(src_path)
    t0 = max(0.0, float(start_s))
    t1 = src_dur if end_s is None else min(src_dur, float(end_s))
    if t1 <= t0 + 1e-3:
        raise ValueError(f"Invalid clip range [{t0:.3f}, {t1:.3f}] for source duration {src_dur:.3f}s")

    out_dur = (t1 - t0) / float(speed)
    n_out = max(1, int(round(out_dur * int(fps))))

    pad_x = max(16, int(round(out_w * 0.032)))
    pad_y = max(16, int(round(out_h * 0.036)))
    avail_w = max(64, out_w - 2 * pad_x)
    avail_h = max(64, out_h - 2 * pad_y)
    fit_scale = min(avail_w / src_w, avail_h / src_h)
    box_w = max(16, int(round(src_w * fit_scale)))
    box_h = max(16, int(round(src_h * fit_scale)))
    box_x = (out_w - box_w) // 2
    box_y = (out_h - box_h) // 2
    radius = max(8, int(round(min(box_w, box_h) * 0.014)))

    bg_canvas, box_mask = _make_matte_stage(out_w, out_h, box_x, box_y, box_w, box_h, radius, eff_theme)
    bg_roi_f = bg_canvas[box_y : box_y + box_h, box_x : box_x + box_w].astype(np.float32) * (1.0 - box_mask)

    tag_bgra: np.ndarray | None = None
    if step_tag and step_tag.strip():
        tag_bgra, _, _ = _render_step_tag_rgba(step_tag.strip(), out_w, out_h, eff_theme, accent_hex)

    # Pre-render optional frosted white studio glass theory drawer
    drawer_bgra: np.ndarray | None = None
    drawer_mask: np.ndarray | None = None
    drawer_side = "right"
    drawer_start_s = min(0.40, out_dur * 0.22)
    drawer_end_s: float | None = None
    drawer_blur = 18.0
    drawer_opacity = 0.82
    drawer_y = 0
    drawer_target_x = 0
    drawer_off_x = 0

    if drawer_overlay:
        drawer_side = str(drawer_overlay.get("side") or "right").strip().lower()
        def_w_frac = 0.40 if out_w >= out_h else 0.52
        w_frac = float(drawer_overlay.get("width_frac") or def_w_frac)
        margin_d = max(16, int(round(min(out_w, out_h) * 0.026)))
        card_w = max(240, int(round(out_w * w_frac)))
        card_h = max(240, out_h - 2 * margin_d)
        drawer_y = margin_d
        drawer_bgra, drawer_mask = _render_drawer_content_bgra(drawer_overlay, card_w, card_h, accent_hex=accent_hex)
        if drawer_side == "left":
            drawer_target_x = margin_d
            drawer_off_x = -card_w - 24
        else:
            drawer_target_x = out_w - card_w - margin_d
            drawer_off_x = out_w + 24
        if drawer_overlay.get("start_s") is not None:
            drawer_start_s = float(drawer_overlay["start_s"])
        if drawer_overlay.get("end_s") is not None:
            drawer_end_s = float(drawer_overlay["end_s"])
        if drawer_overlay.get("blur_sigma") is not None:
            drawer_blur = float(drawer_overlay["blur_sigma"])
        if drawer_overlay.get("opacity") is not None:
            drawer_opacity = float(drawer_overlay["opacity"])

    target_crop: tuple[float, float, float, float] | None = None
    if spotlight_rect is not None and zoom_to_spotlight:
        sx_n, sy_n, sw_n, sh_n = (float(v) for v in spotlight_rect)
        sx0, sy0 = sx_n * src_w, sy_n * src_h
        sw0, sh0 = max(8.0, sw_n * src_w), max(8.0, sh_n * src_h)
        margin = 2.25
        req_frac = max((sw0 * margin) / src_w, (sh0 * margin) / src_h)
        crop_frac = min(0.84, max(0.45, req_frac))
        cw = src_w * crop_frac
        ch = src_h * crop_frac
        cx0 = max(0.0, min(src_w - cw, (sx0 + sw0 * 0.5) - cw * 0.5))
        cy0 = max(0.0, min(src_h - ch, (sy0 + sh0 * 0.5) - ch * 0.5))
        target_crop = (cx0, cy0, cw, ch)

    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video stream: {src_path}")

    fade_in = min(0.35, out_dur * 0.30)
    fade_out = min(0.35, out_dur * 0.30)
    out_path = Path(out_mp4)

    try:
        if t0 > 0.05:
            cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000.0)
        cur_src_idx = max(0, int(round(cap.get(cv2.CAP_PROP_POS_FRAMES))) - 1)
        last_frame: np.ndarray | None = None

        with FFmpegVideoPipe(out_path, width=out_w, height=out_h, fps=int(fps), crf=int(crf)) as pipe:
            for i in range(n_out):
                t_out = i / float(fps)
                t_src = min(t1, t0 + t_out * float(speed))
                target_idx = max(0, int(round(t_src * src_fps)))

                while cur_src_idx < target_idx or last_frame is None:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    cur_src_idx += 1
                    last_frame = frame

                if last_frame is None:
                    raise RuntimeError(f"Could not decode any frame from {src_path}")

                u_env = 0.0
                if spotlight_rect is not None:
                    if fade_in > 1e-5 and t_out < fade_in:
                        u_env = ae_ease(t_out / fade_in, "smooth_io")
                    elif fade_out > 1e-5 and t_out > (out_dur - fade_out):
                        u_env = ae_ease((out_dur - t_out) / fade_out, "smooth_io")
                    else:
                        u_env = 1.0

                if target_crop is not None and u_env > 1e-4:
                    cx0 = _lerp(0.0, target_crop[0], u_env)
                    cy0 = _lerp(0.0, target_crop[1], u_env)
                    cw = _lerp(float(src_w), target_crop[2], u_env)
                    ch = _lerp(float(src_h), target_crop[3], u_env)
                    sx_scale = box_w / cw
                    sy_scale = box_h / ch
                    m_crop = np.array([[sx_scale, 0.0, -cx0 * sx_scale], [0.0, sy_scale, -cy0 * sy_scale]], dtype=np.float32)
                    interp = cv2.INTER_AREA if box_w < cw else cv2.INTER_LANCZOS4
                    viewport = cv2.warpAffine(last_frame, m_crop, (box_w, box_h), flags=interp, borderMode=cv2.BORDER_REPLICATE)
                    assert spotlight_rect is not None
                    rel_rect = (
                        (spotlight_rect[0] * src_w - cx0) / cw,
                        (spotlight_rect[1] * src_h - cy0) / ch,
                        (spotlight_rect[2] * src_w) / cw,
                        (spotlight_rect[3] * src_h) / ch,
                    )
                else:
                    interp = cv2.INTER_AREA if box_w < src_w else cv2.INTER_LANCZOS4
                    viewport = cv2.resize(last_frame, (box_w, box_h), interpolation=interp)
                    rel_rect = spotlight_rect if spotlight_rect is not None else (0.0, 0.0, 1.0, 1.0)

                if spotlight_rect is not None:
                    viewport = _apply_spotlight_overlay(viewport, rel_rect, u_env, dim_alpha=dim_alpha, accent_hex=accent_hex)

                frame_out = bg_canvas.copy()
                frame_out[box_y : box_y + box_h, box_x : box_x + box_w] = np.clip(
                    bg_roi_f + viewport.astype(np.float32) * box_mask,
                    0.0,
                    255.0,
                ).astype(np.uint8)

                if tag_bgra is not None:
                    tag_x = max(20, box_x + int(round(box_w * 0.022)))
                    tag_y = max(20, box_y + int(round(box_h * 0.028)))
                    composite_bgra(frame_out, tag_bgra, tag_x, tag_y, alpha_scale=1.0)

                if drawer_bgra is not None and drawer_mask is not None and t_out >= drawer_start_s:
                    slide_dur = 0.45
                    u_in = ae_ease(_clamp01((t_out - drawer_start_s) / slide_dur), "camera_relocate")
                    if drawer_end_s is not None and t_out > drawer_end_s - slide_dur:
                        u_out = ae_ease(_clamp01((drawer_end_s - t_out) / slide_dur), "camera_relocate")
                        u_slide = min(u_in, u_out)
                    else:
                        u_slide = u_in
                    if u_slide > 1e-3:
                        cur_x = int(round(_lerp(drawer_off_x, drawer_target_x, u_slide)))
                        _composite_frosted_drawer(
                            frame_out,
                            drawer_bgra,
                            drawer_mask,
                            cur_x,
                            drawer_y,
                            blur_sigma=drawer_blur,
                            glass_opacity=drawer_opacity,
                        )

                pipe.write(frame_out)
    finally:
        cap.release()

    return out_path


def _invoke_fg_overlay(fg_overlay_fn: Callable, frame_bgr: np.ndarray, t: float, u: float, dur: float, w: int, h: int) -> np.ndarray:
    try:
        sig = inspect.signature(fg_overlay_fn)
        params = [p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        has_var = any(p.kind == p.VAR_POSITIONAL for p in sig.parameters.values())
        n_args = 5 if has_var else len(params)
    except (ValueError, TypeError):
        n_args = 5

    if n_args >= 5:
        res = fg_overlay_fn(frame_bgr, t, u, w, h)
    elif n_args == 4:
        res = fg_overlay_fn(frame_bgr, t, u, dur)
    elif n_args == 3:
        res = fg_overlay_fn(frame_bgr, t, u)
    elif n_args == 2:
        res = fg_overlay_fn(frame_bgr, t)
    else:
        res = fg_overlay_fn(frame_bgr)
    return res if isinstance(res, np.ndarray) else frame_bgr


def render_video_backdrop_clip(
    video_path: str | Path,
    out_mp4: str | Path,
    duration_s: float | None = None,
    aspect: str = "16:9",
    dim: float = 0.52,
    blur_sigma: float = 3.5,
    push_zoom: float = 1.06,
    fg_overlay_fn: Callable | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int = 30,
    start_s: float = 0.0,
    accent_hex: str = "#F25114",
    crf: int = 16,
) -> Path:
    """Normalize living commercial/keynote footage as a dimmed, blurred, slow-push backdrop for crisp 2.5D overlays."""
    src_path = Path(video_path)
    if not src_path.exists():
        raise FileNotFoundError(f"Source backdrop video not found: {src_path}")
    _hex_to_rgb_255(accent_hex)
    out_w, out_h = resolve_canvas_size(aspect, width, height)

    src_w, src_h, src_fps, src_dur = _probe_video_meta(src_path)
    t0 = max(0.0, float(start_s))
    avail_src = max(0.05, src_dur - t0)
    eff_dur = avail_src if duration_s is None else max(0.1, float(duration_s))
    n_out = max(1, int(round(eff_dur * int(fps))))

    # Cover-fit geometry so source fills 100% of target aspect with zero black bars
    cover_scale = max(out_w / float(src_w), out_h / float(src_h))
    base_cw = out_w / cover_scale
    base_ch = out_h / cover_scale

    # Precompute subtle cinematic radial vignette to keep foreground cards/type clean
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    nx = (xx / max(1.0, out_w - 1.0)) * 2.0 - 1.0
    ny = (yy / max(1.0, out_h - 1.0)) * 2.0 - 1.0
    vignette = np.clip(1.0 - 0.14 * (nx * nx + ny * ny), 0.72, 1.0)[:, :, None]
    dim_mult = (1.0 - max(0.0, min(0.95, float(dim)))) * vignette

    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open backdrop video: {src_path}")

    out_path = Path(out_mp4)
    try:
        if t0 > 0.05:
            cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000.0)
        cur_src_idx = max(0, int(round(cap.get(cv2.CAP_PROP_POS_FRAMES))) - 1)
        last_frame: np.ndarray | None = None

        with FFmpegVideoPipe(out_path, width=out_w, height=out_h, fps=int(fps), crf=int(crf)) as pipe:
            for i in range(n_out):
                t = i / float(fps)
                u_lin = i / max(1, n_out - 1)
                # Loop seamlessly if requested duration exceeds source clip length
                t_loop = t0 + (t % avail_src)
                target_idx = max(0, int(round(t_loop * src_fps)))

                if target_idx < cur_src_idx:
                    cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000.0)
                    cur_src_idx = max(0, int(round(cap.get(cv2.CAP_PROP_POS_FRAMES))) - 1)
                    last_frame = None

                while cur_src_idx < target_idx or last_frame is None:
                    ok, frame = cap.read()
                    if not ok:
                        if last_frame is not None:
                            break
                        cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000.0)
                        ok2, frame2 = cap.read()
                        if not ok2:
                            raise RuntimeError(f"Could not decode frame from {src_path}")
                        cur_src_idx = 1
                        last_frame = frame2
                        break
                    cur_src_idx += 1
                    last_frame = frame

                assert last_frame is not None
                u_cam = 0.75 * ae_ease(u_lin, "smooth_io") + 0.25 * u_lin
                zoom = _lerp(1.0, max(1.0, float(push_zoom)), u_cam)
                cw = base_cw / zoom
                ch = base_ch / zoom
                cx0 = (src_w - cw) * 0.5
                cy0 = (src_h - ch) * 0.5
                sx = out_w / cw
                sy = out_h / ch
                m_crop = np.array([[sx, 0.0, -cx0 * sx], [0.0, sy, -cy0 * sy]], dtype=np.float32)
                interp = cv2.INTER_AREA if out_w < cw else cv2.INTER_LANCZOS4
                bg = cv2.warpAffine(last_frame, m_crop, (out_w, out_h), flags=interp, borderMode=cv2.BORDER_REPLICATE)

                if float(blur_sigma) > 0.05:
                    bg = cv2.GaussianBlur(bg, (0, 0), sigmaX=float(blur_sigma), sigmaY=float(blur_sigma))

                frame_bgr = np.clip(bg.astype(np.float32) * dim_mult, 0.0, 255.0).astype(np.uint8)
                if fg_overlay_fn is not None:
                    frame_bgr = _invoke_fg_overlay(fg_overlay_fn, frame_bgr, t, u_lin, eff_dur, out_w, out_h)

                pipe.write(frame_bgr)
    finally:
        cap.release()

    return out_path


def _apply_multiply_highlight_band(
    img_bgr: np.ndarray,
    rect_px: tuple[int, int, int, int],
    progress: float,
    hex_color: str = "#F25114",
    alpha: float = 0.84,
) -> np.ndarray:
    """Apply left-to-right chisel-style multiply highlighter sweep across ``rect_px``."""
    p = _clamp01(progress)
    if p <= 1e-4:
        return img_bgr
    rx, ry, rw, rh = rect_px
    h, w = img_bgr.shape[:2]
    x0 = max(0, rx)
    x1_full = min(w, rx + rw)
    y0 = max(0, ry)
    y1 = min(h, ry + rh)
    if x1_full <= x0 or y1 <= y0:
        return img_bgr

    sweep_w = max(2.0, (x1_full - x0) * p)
    x1 = min(w, int(math.ceil(x0 + sweep_w + 4)))

    roi = img_bgr[y0:y1, x0:x1].astype(np.float32) / 255.0
    rh_local, rw_local = roi.shape[:2]
    yy, xx = np.mgrid[0:rh_local, 0:rw_local].astype(np.float32)

    v_norm = np.abs((yy + 0.5) / max(1.0, rh_local) - 0.5) * 2.0
    edge_v = np.clip((1.0 - v_norm) / 0.14, 0.0, 1.0)
    edge_pool = 1.0 + 0.10 * np.exp(-((v_norm - 0.86) ** 2) / 0.012)

    chisel_shift = (yy - rh_local * 0.5) * 0.18
    left_edge = np.clip((xx - chisel_shift) / 3.0, 0.0, 1.0)
    right_edge = np.clip(((sweep_w - xx) + chisel_shift) / 3.0, 0.0, 1.0)
    eff_alpha = np.clip(edge_v * left_edge * right_edge * float(alpha), 0.0, 0.94)

    ink_bgr = np.clip(_hex_to_bgr_f32(hex_color) * 1.16, 0.0, 1.0)[None, None, :] * edge_pool[:, :, None]
    blended = roi * (1.0 - eff_alpha[:, :, None]) + (roi * ink_bgr) * eff_alpha[:, :, None]

    out = img_bgr.copy()
    out[y0:y1, x0:x1] = (np.clip(blended, 0.0, 1.0) * 255.0).astype(np.uint8)
    return out


def _render_translation_card_bgra(
    translate_zh: str,
    card_w: int,
    card_h: int,
    accent_hex: str,
) -> tuple[np.ndarray, int, int]:
    """Render a 2x-supersampled Blaze-Orange EN->ZH translation card with crisp white CJK text."""
    ss = 2
    cw, ch = max(40, int(card_w)) * ss, max(24, int(card_h)) * ss
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))

    pad_x = int(round(cw * 0.05))
    pad_y = int(round(ch * 0.14))
    max_tw = max(40, cw - 2 * pad_x)
    max_th = max(20, ch - 2 * pad_y)

    font_size = max(24, int(round(ch * 0.56)))
    font = load_cjk_font(font_size, bold=True, prefer="callout", sample_text=translate_zh)
    lines = [translate_zh]
    while font_size >= 22:
        font = load_cjk_font(font_size, bold=True, prefer="callout", sample_text=translate_zh)
        lines = _wrap_text_lines(probe, translate_zh, font, max_tw)
        line_h = int(round(font_size * 1.24))
        total_h = line_h * len(lines)
        max_line_w = max((probe.textbbox((0, 0), ln, font=font)[2] - probe.textbbox((0, 0), ln, font=font)[0]) for ln in lines)
        if total_h <= max_th and max_line_w <= max_tw:
            break
        font_size = int(font_size * 0.88)

    line_h = int(round(font_size * 1.22))
    total_text_h = line_h * len(lines)
    if total_text_h + 2 * pad_y > ch:
        ch = total_text_h + 2 * pad_y

    shadow_pad = 18 * ss
    full_w, full_h = cw + shadow_pad * 2, ch + shadow_pad * 2
    shadow = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    radius = max(12, int(round(min(cw, ch) * 0.14)))
    sd.rounded_rectangle(
        (shadow_pad, shadow_pad + 6 * ss, shadow_pad + cw, shadow_pad + ch + 6 * ss),
        radius=radius,
        fill=(0, 0, 0, 145),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=8 * ss))

    fg = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    ar, ag, ab = _hex_to_rgb_255(accent_hex)
    fd.rounded_rectangle(
        (shadow_pad, shadow_pad, shadow_pad + cw, shadow_pad + ch),
        radius=radius,
        fill=(ar, ag, ab, 252),
        outline=(255, 255, 255, 85),
        width=max(2, ss),
    )

    y_cur = shadow_pad + (ch - total_text_h) // 2
    for ln in lines:
        bb = fd.textbbox((0, 0), ln, font=font)
        lw = bb[2] - bb[0]
        lh = bb[3] - bb[1]
        tx = shadow_pad + (cw - lw) // 2 - bb[0]
        ty = y_cur + (line_h - lh) // 2 - bb[1]
        fd.text((tx, ty), ln, font=font, fill=(255, 255, 255, 255))
        y_cur += line_h

    composed = Image.alpha_composite(shadow, fg)
    out_w, out_h = max(4, full_w // ss), max(4, full_h // ss)
    final_pil = composed.resize((out_w, out_h), Image.Resampling.LANCZOS)
    rgba = np.asarray(final_pil, dtype=np.uint8)
    bgra = rgba[:, :, [2, 1, 0, 3]].copy()
    return bgra, out_w, out_h


def _load_doc_image_bgr(src_image: Path) -> np.ndarray:
    img = cv2.imread(str(src_image), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"Failed to read source document image: {src_image}")
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        alpha = img[:, :, 3:4].astype(np.float32) / 255.0
        paper_bg = np.full_like(img[:, :, :3], 245, dtype=np.float32)
        comp = paper_bg * (1.0 - alpha) + img[:, :, :3].astype(np.float32) * alpha
        return np.clip(comp, 0.0, 255.0).astype(np.uint8)
    return img[:, :, :3]


def _apply_oblique_25d_warp(
    stage_frame: np.ndarray,
    cx: float,
    cy: float,
    vw: float,
    vh: float,
    out_w: int,
    out_h: int,
    oblique_tilt: float = 0.035,
) -> np.ndarray:
    """Sample 2x virtual stage onto output frame with subtle 0-deg-roll 2.5D oblique depth pitch."""
    x0_v = cx - vw * 0.5
    y0_v = cy - vh * 0.5
    src_pts = np.array(
        [
            [x0_v, y0_v],
            [x0_v + vw, y0_v],
            [x0_v + vw, y0_v + vh],
            [x0_v, y0_v + vh],
        ],
        dtype=np.float32,
    )
    dx = out_w * max(0.0, min(0.10, float(oblique_tilt)))
    dst_pts = np.array(
        [
            [dx, 0.0],
            [out_w - dx, 0.0],
            [out_w + dx * 0.35, float(out_h)],
            [-dx * 0.35, float(out_h)],
        ],
        dtype=np.float32,
    )
    if abs(oblique_tilt) <= 1e-5:
        sx = out_w / vw
        sy = out_h / vh
        m_cam = np.array([[sx, 0.0, -x0_v * sx], [0.0, sy, -y0_v * sy]], dtype=np.float32)
        interp_cam = cv2.INTER_AREA if out_w < vw else cv2.INTER_LANCZOS4
        return cv2.warpAffine(stage_frame, m_cam, (out_w, out_h), flags=interp_cam, borderMode=cv2.BORDER_REPLICATE)

    h_mat = cv2.getPerspectiveTransform(src_pts, dst_pts)
    interp_cam = cv2.INTER_AREA if out_w < vw else cv2.INTER_LANCZOS4
    return cv2.warpPerspective(stage_frame, h_mat, (out_w, out_h), flags=interp_cam, borderMode=cv2.BORDER_REPLICATE)


def render_document_highlight_clip(
    src_image: str | Path,
    out_mp4: str | Path,
    duration_s: float = 4.0,
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
    fps: int = 30,
    focus_rect: tuple[float, float, float, float] = (0.12, 0.25, 0.76, 0.35),
    highlight_rect: tuple[float, float, float, float] = (0.18, 0.36, 0.64, 0.08),
    translate_zh: str | None = None,
    highlight_start_s: float = 0.6,
    highlight_dur_s: float = 0.75,
    translate_start_s: float = 1.8,
    oblique_tilt: float = 0.032,
    theme: str = "darkroom",
    accent_hex: str = "#F25114",
    crf: int = 16,
) -> Path:
    """Render calm 0-deg-roll oblique 2.5D documentary push-in with multiply highlight sweep & EN->ZH flip."""
    img_path = Path(src_image)
    if not img_path.exists():
        raise FileNotFoundError(f"Source document image not found: {img_path}")
    eff_theme = _validate_theme(theme)
    _hex_to_rgb_255(accent_hex)
    out_w, out_h = resolve_canvas_size(aspect, width, height)

    dur = max(0.3, float(duration_s))
    n_frames = max(1, int(round(dur * int(fps))))

    doc_bgr = _load_doc_image_bgr(img_path)
    doc_h, doc_w = doc_bgr.shape[:2]

    ss = 2
    stage_w, stage_h = out_w * ss, out_h * ss
    margin_w, margin_h = stage_w * 0.84, stage_h * 0.84
    fit = min(margin_w / doc_w, margin_h / doc_h)
    pw, ph = max(32, int(round(doc_w * fit))), max(32, int(round(doc_h * fit)))
    px, py = (stage_w - pw) // 2, (stage_h - ph) // 2

    stage_base, doc_mask = _make_matte_stage(stage_w, stage_h, px, py, pw, ph, radius=max(8, int(min(pw, ph) * 0.008)), theme=eff_theme)
    interp_doc = cv2.INTER_AREA if pw < doc_w else cv2.INTER_LANCZOS4
    doc_scaled = cv2.resize(doc_bgr, (pw, ph), interpolation=interp_doc)
    roi_bg = stage_base[py : py + ph, px : px + pw].astype(np.float32) * (1.0 - doc_mask)
    stage_base[py : py + ph, px : px + pw] = np.clip(roi_bg + doc_scaled.astype(np.float32) * doc_mask, 0.0, 255.0).astype(np.uint8)

    fx, fy, fw_n, fh_n = (float(v) for v in focus_rect)
    hx, hy, hw_n, hh_n = (float(v) for v in highlight_rect)
    fx0, fy0, fw, fh = px + fx * pw, py + fy * ph, max(32.0, fw_n * pw), max(32.0, fh_n * ph)
    hx0 = int(round(px + hx * pw))
    hy0 = int(round(py + hy * ph))
    hw = max(24, int(round(hw_n * pw)))
    hh = max(16, int(round(hh_n * ph)))

    card_bgra: np.ndarray | None = None
    card_x0, card_y0 = 0, 0
    if translate_zh and translate_zh.strip():
        card_inner_w = int(min(pw * 0.92, max(hw * 1.04, pw * 0.48)))
        card_inner_h = max(int(round(hh * 1.28)), int(round(stage_h * 0.072)))
        card_bgra, full_cw, full_ch = _render_translation_card_bgra(
            translate_zh.strip(), card_inner_w, card_inner_h, accent_hex=accent_hex
        )
        cx_card = max(px + full_cw * 0.5, min(px + pw - full_cw * 0.5, hx0 + hw * 0.5))
        cy_card = max(py + full_ch * 0.5, min(py + ph - full_ch * 0.5, hy0 + hh * 0.5))
        card_x0 = int(round(cx_card - full_cw * 0.5))
        card_y0 = int(round(cy_card - full_ch * 0.5))

    zoom_fit = min(stage_w / (fw * 1.22), stage_h / (fh * 1.28))
    zoom_end = min(2.40, max(1.32, zoom_fit))
    vw_end, vh_end = stage_w / zoom_end, stage_h / zoom_end
    cx_end = max(vw_end * 0.5, min(stage_w - vw_end * 0.5, fx0 + fw * 0.5))
    cy_end = max(vh_end * 0.5, min(stage_h - vh_end * 0.5, fy0 + fh * 0.5))

    out_path = Path(out_mp4)
    with FFmpegVideoPipe(out_path, width=out_w, height=out_h, fps=int(fps), crf=int(crf)) as pipe:
        for i in range(n_frames):
            t = i / float(fps)
            u_lin = i / max(1, n_frames - 1)
            u_cam = 0.80 * ae_ease(u_lin, "smooth_io") + 0.20 * u_lin

            zoom = _lerp(1.0, zoom_end, u_cam)
            vw = stage_w / zoom
            vh = stage_h / zoom
            cx = max(vw * 0.5, min(stage_w - vw * 0.5, _lerp(stage_w * 0.5, cx_end, u_cam)))
            cy = max(vh * 0.5, min(stage_h - vh * 0.5, _lerp(stage_h * 0.5, cy_end, u_cam)))

            stage_frame = stage_base
            if t >= float(highlight_start_s):
                hl_u = _clamp01((t - float(highlight_start_s)) / max(1e-3, float(highlight_dur_s)))
                hl_prog = ae_ease(hl_u, "smooth_io")
                stage_frame = _apply_multiply_highlight_band(
                    stage_frame, (hx0, hy0, hw, hh), progress=hl_prog, hex_color=accent_hex
                )

            if card_bgra is not None and t >= float(translate_start_s):
                if stage_frame is stage_base:
                    stage_frame = stage_base.copy()
                tr_u = _clamp01((t - float(translate_start_s)) / 0.40)
                tr_p = ae_ease(tr_u, "camera_relocate")
                full_ch, full_cw = card_bgra.shape[:2]
                vis_w = max(2, int(round(full_cw * tr_p)))
                partial = card_bgra[:, :vis_w, :]
                composite_bgra(stage_frame, partial, card_x0, card_y0, alpha_scale=1.0)
                if 0.04 < tr_p < 0.97:
                    lead_x = min(stage_w - 4, card_x0 + vis_w)
                    cv2.line(
                        stage_frame,
                        (lead_x, card_y0 + 18),
                        (lead_x, card_y0 + full_ch - 18),
                        (255, 255, 255),
                        thickness=3,
                        lineType=cv2.LINE_AA,
                    )

            tilt_cur = _lerp(0.0, float(oblique_tilt), u_cam)
            frame_out = _apply_oblique_25d_warp(stage_frame, cx, cy, vw, vh, out_w, out_h, oblique_tilt=tilt_cur)
            pipe.write(frame_out)

    return out_path


def assemble_multimodal_timeline(
    segment_paths: Sequence[str | Path],
    out_mp4: str | Path,
    audio_wav: str | Path | None = None,
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
    fps: int = 30,
    crf: int = 16,
) -> Path:
    """Normalize mixed-modality MP4 clips to identical specs, concat, and optionally mux 48kHz stereo AAC."""
    segs = [Path(p) for p in segment_paths]
    if not segs:
        raise ValueError("segment_paths must contain at least one video clip.")
    for p in segs:
        if not p.exists():
            raise FileNotFoundError(f"Timeline segment missing: {p}")

    out_w, out_h = resolve_canvas_size(aspect, width, height)
    out_path = Path(out_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _find_bin("ffmpeg")

    cmd = [ffmpeg, "-y"]
    filter_parts: list[str] = []
    concat_inputs: list[str] = []
    for idx, p in enumerate(segs):
        cmd.extend(["-i", str(p)])
        filter_parts.append(
            f"[{idx}:v]setpts=PTS-STARTPTS,fps={int(fps)},"
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=#0D0D0D,"
            f"setsar=1,format=yuv420p[v{idx}]"
        )
        concat_inputs.append(f"[v{idx}]")

    if audio_wav is not None:
        audio_p = Path(audio_wav)
        if not audio_p.exists():
            raise FileNotFoundError(f"Audio track missing: {audio_p}")
        cmd.extend(["-i", str(audio_p)])

    filter_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=0[vcat]")
    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[vcat]"])

    if audio_wav is not None:
        audio_idx = len(segs)
        cmd.extend(["-map", f"{audio_idx}:a", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest"])

    cmd.extend([
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(int(crf)),
        "-pix_fmt",
        "yuv420p",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-movflags",
        "+faststart",
        str(out_path),
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"assemble_multimodal_timeline failed:\n{res.stderr}")
    return out_path


def _parse_rect_arg(raw: str | None) -> tuple[float, float, float, float] | None:
    if not raw:
        return None
    parts = [float(x.strip()) for x in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Expected 4 comma-separated floats x,y,w,h, got {raw!r}")
    return (parts[0], parts[1], parts[2], parts[3])


def _probe_mp4_summary(mp4_path: Path) -> dict[str, object]:
    ffprobe = _find_bin("ffprobe")
    probe = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,avg_frame_rate,color_primaries:format=duration",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {mp4_path}:\n{probe.stderr}")
    meta = json.loads(probe.stdout)
    st = meta["streams"][0]
    dur_out = float(meta["format"]["duration"])
    num, den = (float(x) for x in st["avg_frame_rate"].split("/"))
    fps_out = num / den
    return {
        "width": int(st["width"]),
        "height": int(st["height"]),
        "fps": round(fps_out, 3),
        "duration_s": round(dur_out, 3),
        "color_primaries": st.get("color_primaries"),
        "mp4_bytes": mp4_path.stat().st_size,
    }


def _run_self_test() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="editorial_kit_v2_selftest_"))
    try:
        ffmpeg = _find_bin("ffmpeg")

        # 1. Generate synthetic 4s screen-recording MP4 & 2s commercial backdrop MP4 & 48kHz audio WAV
        raw_footage = tmp_dir / "raw_footage.mp4"
        res_f = subprocess.run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=#1A1A1A:s=1280x720:r=30:d=4.0",
                "-vf", "drawbox=x=260:y=160:w=420:h=240:color=#EAEAEA@0.9:t=fill,"
                       "drawbox=x=280:y=180:w=380:h=50:color=#F25114@0.95:t=fill",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw_footage),
            ],
            capture_output=True, text=True,
        )
        if res_f.returncode != 0:
            raise RuntimeError(f"Synthetic footage failed:\n{res_f.stderr}")

        backdrop_src = tmp_dir / "commercial_src.mp4"
        res_b = subprocess.run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=2.0",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(backdrop_src),
            ],
            capture_output=True, text=True,
        )
        if res_b.returncode != 0:
            raise RuntimeError(f"Synthetic backdrop src failed:\n{res_b.stderr}")

        test_wav = tmp_dir / "silence_48k.wav"
        res_a = subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "8.0", str(test_wav)],
            capture_output=True, text=True,
        )
        if res_a.returncode != 0:
            raise RuntimeError(f"Synthetic audio failed:\n{res_a.stderr}")

        # 2. Generate synthetic English paper PNG
        paper_png = tmp_dir / "doc_en.png"
        doc_img = Image.new("RGB", (1200, 900), (240, 240, 238))
        dd = ImageDraw.Draw(doc_img)
        font_en = load_cjk_font(34, bold=True, prefer="latin")
        dd.text((140, 140), "SYSTEM ARCHITECTURE REPORT", font=font_en, fill=(24, 24, 24))
        dd.text((140, 320), "Separate intent understanding from heavy execution.", font=font_en, fill=(32, 32, 32))
        dd.text((140, 410), "Maintain strict neutral tone and deterministic output.", font=font_en, fill=(75, 75, 75))
        doc_img.save(paper_png)

        # Pre-render a crisp floating foreground badge for fg_overlay_fn
        fg_pill_bgra, pw, ph = _render_step_tag_rgba("02 · 实拍叠字卡片", 1920, 1080, "darkroom", "#F25114")

        def _fg_overlay(frame_bgr: np.ndarray, t: float, u: float, w: int, h: int) -> np.ndarray:
            cx = (w - pw) // 2
            cy = int(round(h * 0.42 - 14.0 * ae_ease(u, "smooth_io")))
            composite_bgra(frame_bgr, fg_pill_bgra, cx, cy, alpha_scale=min(1.0, u * 4.0 + 0.2))
            cv2.line(frame_bgr, (int(w * 0.35), int(h * 0.56)), (int(w * (0.35 + 0.30 * u)), int(h * 0.56)), (20, 81, 242), thickness=4, lineType=cv2.LINE_AA)
            return frame_bgr

        drawer_cfg = {
            "side": "right",
            "subtitle": "THEORY DRAWER",
            "title": "原理拆解 · 为什么需要反推保护",
            "bullets": [
                "保留高光细节与纯正橙色色相",
                "侧边实时光学模糊不遮挡主体",
                "支持曲线图与中英双排要点",
            ],
            "curve": {"type": "sigmoid", "label": "AgX Tone Response"},
            "start_s": 0.25,
        }

        # 3. Verify all 4 functions in 16:9 (1920x1080)
        pkg_16x9 = package_footage_clip(
            raw_footage,
            tmp_dir / "seg_footage_16x9.mp4",
            start_s=0.0,
            end_s=4.0,
            aspect="16:9",
            fps=30,
            speed=2.0,
            spotlight_rect=(0.20, 0.22, 0.34, 0.34),
            zoom_to_spotlight=True,
            step_tag="01 · 点击运行",
            drawer_overlay=drawer_cfg,
            theme="darkroom",
        )
        bd_16x9 = render_video_backdrop_clip(
            backdrop_src,
            tmp_dir / "seg_backdrop_16x9.mp4",
            duration_s=2.0,
            aspect="16:9",
            dim=0.52,
            blur_sigma=3.5,
            push_zoom=1.06,
            fg_overlay_fn=_fg_overlay,
        )
        doc_16x9 = render_document_highlight_clip(
            paper_png,
            tmp_dir / "seg_doc_16x9.mp4",
            duration_s=3.0,
            aspect="16:9",
            fps=30,
            focus_rect=(0.08, 0.20, 0.84, 0.45),
            highlight_rect=(0.11, 0.35, 0.72, 0.08),
            translate_zh="把听人话和干脏活彻底分开",
            theme="darkroom",
        )
        final_16x9 = assemble_multimodal_timeline(
            [pkg_16x9, bd_16x9, doc_16x9],
            tmp_dir / "assembled_16x9.mp4",
            audio_wav=test_wav,
            aspect="16:9",
            fps=30,
        )
        meta_16x9 = _probe_mp4_summary(final_16x9)
        assert (meta_16x9["width"], meta_16x9["height"]) == (1920, 1080), f"16:9 dims mismatch: {meta_16x9}"
        assert abs(float(meta_16x9["fps"]) - 30.0) < 0.05
        assert abs(float(meta_16x9["duration_s"]) - 7.0) < 0.20, f"Expected ~7.0s, got {meta_16x9}"
        assert meta_16x9["color_primaries"] == "bt709"

        # 4. Verify all 4 functions in 3:4 (1080x1440)
        pkg_3x4 = package_footage_clip(
            raw_footage,
            tmp_dir / "seg_footage_3x4.mp4",
            start_s=0.0,
            end_s=3.0,
            aspect="3:4",
            fps=30,
            speed=2.0,
            spotlight_rect=(0.20, 0.22, 0.34, 0.34),
            drawer_overlay=drawer_cfg,
            theme="daylight",
        )
        bd_3x4 = render_video_backdrop_clip(
            backdrop_src,
            tmp_dir / "seg_backdrop_3x4.mp4",
            duration_s=1.5,
            aspect="3:4",
            dim=0.52,
            blur_sigma=3.5,
            push_zoom=1.06,
            fg_overlay_fn=_fg_overlay,
        )
        doc_3x4 = render_document_highlight_clip(
            paper_png,
            tmp_dir / "seg_doc_3x4.mp4",
            duration_s=2.0,
            aspect="3:4",
            fps=30,
            translate_zh="原生支持竖屏三比四画幅",
            theme="daylight",
        )
        final_3x4 = assemble_multimodal_timeline(
            [pkg_3x4, bd_3x4, doc_3x4],
            tmp_dir / "assembled_3x4.mp4",
            audio_wav=test_wav,
            aspect="3:4",
            fps=30,
        )
        meta_3x4 = _probe_mp4_summary(final_3x4)
        assert (meta_3x4["width"], meta_3x4["height"]) == (1080, 1440), f"3:4 dims mismatch: {meta_3x4}"
        assert abs(float(meta_3x4["fps"]) - 30.0) < 0.05
        assert abs(float(meta_3x4["duration_s"]) - 5.0) < 0.20, f"Expected ~5.0s, got {meta_3x4}"
        assert meta_3x4["color_primaries"] == "bt709"

        print(
            json.dumps(
                {
                    "status": "ok",
                    "16:9": meta_16x9,
                    "3:4": meta_3x4,
                },
                ensure_ascii=False,
            )
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="V2 Multi-Modal Assembly, Video Backdrop & Frosted Drawer CLI.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in end-to-end self-test across 16:9 & 3:4")
    sub = parser.add_subparsers(dest="cmd")

    p_f = sub.add_parser("footage", help="Package a raw footage / screen capture clip")
    p_f.add_argument("--src", required=True)
    p_f.add_argument("--out", required=True)
    p_f.add_argument("--start", type=float, default=0.0)
    p_f.add_argument("--end", type=float, default=None)
    p_f.add_argument("--aspect", default="16:9", choices=tuple(ASPECT_DIMS.keys()))
    p_f.add_argument("--width", type=int, default=None)
    p_f.add_argument("--height", type=int, default=None)
    p_f.add_argument("--fps", type=int, default=30)
    p_f.add_argument("--speed", type=float, default=1.0)
    p_f.add_argument("--spotlight", default=None, help="Normalized x,y,w,h")
    p_f.add_argument("--zoom", action="store_true")
    p_f.add_argument("--step-tag", default=None)
    p_f.add_argument("--drawer-json", default=None, help="JSON config string or file path for frosted glass theory drawer")
    p_f.add_argument("--theme", default="darkroom")
    p_f.add_argument("--accent-hex", default="#F25114")

    p_b = sub.add_parser("backdrop", help="Render living video backdrop clip (dim + blur + slow push-in)")
    p_b.add_argument("--src", required=True)
    p_b.add_argument("--out", required=True)
    p_b.add_argument("--duration", type=float, default=None)
    p_b.add_argument("--aspect", default="16:9", choices=tuple(ASPECT_DIMS.keys()))
    p_b.add_argument("--width", type=int, default=None)
    p_b.add_argument("--height", type=int, default=None)
    p_b.add_argument("--fps", type=int, default=30)
    p_b.add_argument("--dim", type=float, default=0.52)
    p_b.add_argument("--blur", type=float, default=3.5)
    p_b.add_argument("--push-zoom", type=float, default=1.06)

    p_d = sub.add_parser("doc", help="Render animated document highlight & EN->ZH translation clip")
    p_d.add_argument("--src", required=True)
    p_d.add_argument("--out", required=True)
    p_d.add_argument("--duration", type=float, default=4.0)
    p_d.add_argument("--aspect", default="16:9", choices=tuple(ASPECT_DIMS.keys()))
    p_d.add_argument("--width", type=int, default=None)
    p_d.add_argument("--height", type=int, default=None)
    p_d.add_argument("--fps", type=int, default=30)
    p_d.add_argument("--focus", default="0.12,0.25,0.76,0.35")
    p_d.add_argument("--highlight", default="0.18,0.36,0.64,0.08")
    p_d.add_argument("--translate-zh", default=None)
    p_d.add_argument("--theme", default="darkroom")
    p_d.add_argument("--accent-hex", default="#F25114")

    p_a = sub.add_parser("assemble", help="Concatenate normalized multi-modal segments with optional audio")
    p_a.add_argument("--inputs", nargs="+", required=True)
    p_a.add_argument("--out", required=True)
    p_a.add_argument("--audio", default=None)
    p_a.add_argument("--aspect", default="16:9", choices=tuple(ASPECT_DIMS.keys()))
    p_a.add_argument("--width", type=int, default=None)
    p_a.add_argument("--height", type=int, default=None)
    p_a.add_argument("--fps", type=int, default=30)

    args = parser.parse_args(argv)
    if args.self_test:
        _run_self_test()
        return 0

    if args.cmd == "footage":
        drawer_cfg = None
        if args.drawer_json:
            cand_p = Path(args.drawer_json)
            drawer_cfg = json.loads(cand_p.read_text("utf-8")) if cand_p.exists() else json.loads(args.drawer_json)
        out = package_footage_clip(
            args.src,
            args.out,
            start_s=args.start,
            end_s=args.end,
            aspect=args.aspect,
            width=args.width,
            height=args.height,
            fps=args.fps,
            speed=args.speed,
            spotlight_rect=_parse_rect_arg(args.spotlight),
            zoom_to_spotlight=args.zoom,
            accent_hex=args.accent_hex,
            step_tag=args.step_tag,
            drawer_overlay=drawer_cfg,
            theme=args.theme,
        )
        print(json.dumps({"status": "ok", "out_mp4": str(out)}))
        return 0

    if args.cmd == "backdrop":
        out = render_video_backdrop_clip(
            args.src,
            args.out,
            duration_s=args.duration,
            aspect=args.aspect,
            dim=args.dim,
            blur_sigma=args.blur,
            push_zoom=args.push_zoom,
            width=args.width,
            height=args.height,
            fps=args.fps,
        )
        print(json.dumps({"status": "ok", "out_mp4": str(out)}))
        return 0

    if args.cmd == "doc":
        out = render_document_highlight_clip(
            args.src,
            args.out,
            duration_s=args.duration,
            aspect=args.aspect,
            width=args.width,
            height=args.height,
            fps=args.fps,
            focus_rect=_parse_rect_arg(args.focus) or (0.12, 0.25, 0.76, 0.35),
            highlight_rect=_parse_rect_arg(args.highlight) or (0.18, 0.36, 0.64, 0.08),
            translate_zh=args.translate_zh,
            theme=args.theme,
            accent_hex=args.accent_hex,
        )
        print(json.dumps({"status": "ok", "out_mp4": str(out)}))
        return 0

    if args.cmd == "assemble":
        out = assemble_multimodal_timeline(
            args.inputs,
            args.out,
            audio_wav=args.audio,
            aspect=args.aspect,
            width=args.width,
            height=args.height,
            fps=args.fps,
        )
        print(json.dumps({"status": "ok", "out_mp4": str(out)}))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())

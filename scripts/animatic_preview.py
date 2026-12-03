#!/usr/bin/env python3
"""animatic_preview.py — Fast Low-Res Full-Film Animatic MP4 Generator with Real VO Audio.

Solves "怕文字画大饼、开工前先看整片节奏与运镜" by turning ``board.json`` (+ optional
real ``--vo`` audio) into a schematic 2.5D camera-trajectory animatic MP4 in seconds.

CLI Usage
---------
  python3 animatic_preview.py --board board.json [--vo audio.wav] --out animatic_preview.mp4 [--aspect 16:9|3:4|9:16] [--fps 15] [--width 960]
  python3 animatic_preview.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASPECT_RATIOS: dict[str, tuple[int, int]] = {
    "16:9": (16, 9),
    "3:4": (3, 4),
    "9:16": (9, 16),
    "4:5": (4, 5),
    "1:1": (1, 1),
}

BACKDROP_ALIASES: dict[str, str] = {
    "daylight_paper": "daylight_paper",
    "daylight": "daylight_paper",
    "paper": "daylight_paper",
    "light": "daylight_paper",
    "亮纸": "daylight_paper",
    "亮色纸面": "daylight_paper",
    "dark_studio": "dark_studio",
    "darkroom": "dark_studio",
    "dark": "dark_studio",
    "studio": "dark_studio",
    "暗棚": "dark_studio",
    "暗色演播室": "dark_studio",
    "video_backdrop": "video_backdrop",
    "video": "video_backdrop",
    "footage_backdrop": "video_backdrop",
    "keynote": "video_backdrop",
    "视频底幕": "video_backdrop",
}

IP_FORM_ALIASES: dict[str, tuple[str, str]] = {
    "2d_interact": ("2d_interact", "2D交互"),
    "2d_interactive": ("2d_interact", "2D交互"),
    "2d_actor": ("2d_interact", "2D交互"),
    "2d": ("2d_interact", "2D交互"),
    "2d交互": ("2d_interact", "2D交互"),
    "pixel_2d": ("pixel_2d", "像素小人"),
    "pixel": ("pixel_2d", "像素小人"),
    "pixel_actor": ("pixel_2d", "像素小人"),
    "ip_pixel_actor": ("pixel_2d", "像素小人"),
    "像素小人": ("pixel_2d", "像素小人"),
    "2d像素": ("pixel_2d", "像素小人"),
    "2d像素小人": ("pixel_2d", "像素小人"),
    "head_hand": ("pixel_2d", "像素小人"),
    "big_head_small_hand": ("pixel_2d", "像素小人"),
    "大头小手": ("pixel_2d", "像素小人"),
    "voxel_3d": ("voxel_3d", "3D体素"),
    "3d_voxel": ("voxel_3d", "3D体素"),
    "voxel": ("voxel_3d", "3D体素"),
    "3d体素": ("voxel_3d", "3D体素"),
    "corner_pip": ("corner_pip", "角落PIP"),
    "pip": ("corner_pip", "角落PIP"),
    "pip_badge": ("corner_pip", "角落PIP"),
    "角落pip": ("corner_pip", "角落PIP"),
    "exit": ("exit", "退场"),
    "offstage": ("exit", "退场"),
    "none": ("exit", "退场"),
    "退场": ("exit", "退场"),
}

BLAZE_ORANGE_BGR = (20, 81, 242)   # #F25114 in BGR
BLAZE_ORANGE_RGB = (242, 81, 20)


def _find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin" / name
    if local.exists():
        return str(local)
    return name


def _find_font_path(prefer_mono: bool = False) -> str | None:
    skill_fonts = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    candidates = (
        [
            skill_fonts / "Inter.ttf",
            skill_fonts / "DingTalkJinBuTi.ttf",
            skill_fonts / "SmileySans.otf",
        ]
        if prefer_mono
        else [
            skill_fonts / "DingTalkJinBuTi.ttf",
            skill_fonts / "SmileySans.otf",
            skill_fonts / "Inter.ttf",
        ]
    )
    candidates.extend([
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/System/Library/Fonts/Helvetica.ttc"),
    ])
    for p in candidates:
        if p.exists():
            return str(p)
    return None


def _load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _resolve_media(raw: str | None, roots: list[Path]) -> Path | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or s.startswith(("http://", "https://", "data:")):
        return None
    p = Path(s).expanduser()
    if p.is_absolute():
        return p if p.exists() else None
    for r in roots:
        cand = (r / p).resolve()
        if cand.exists():
            return cand
    return None


def _sample_backdrop_image(beat: dict[str, Any], roots: list[Path], w: int, h: int) -> np.ndarray | None:
    img_path = _resolve_media(beat.get("previewImage"), roots)
    if img_path is not None:
        img = cv2.imread(str(img_path))
        if img is not None:
            return cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)

    vid_path = _resolve_media(beat.get("sourceVideo"), roots)
    if vid_path is not None:
        cap = cv2.VideoCapture(str(vid_path))
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            t_s = float(beat.get("videoTimeS") or 0.3)
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(round(t_s * fps))))
            ok, frame = cap.read()
            cap.release()
            if ok and frame is not None:
                return cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    return None


def _build_world_canvas(
    backdrop: str,
    camera_move: str,
    w: int,
    h: int,
    sample_img: np.ndarray | None,
) -> np.ndarray:
    """Create a 1.6x overscanned schematic studio world canvas in BGR for smooth 2.5D camera motion."""
    ww, hh = int(round(w * 1.6)), int(round(h * 1.6))
    if backdrop == "daylight_paper":
        base_col = (234, 240, 244)  # warm ivory #F4F0EA in BGR
        grid_col = (212, 218, 222)
        card_fill = (250, 250, 248)
        card_edge = (54, 54, 54)
        ink_col = (34, 34, 34)
    elif backdrop == "video_backdrop":
        base_col = (34, 30, 28)
        grid_col = (58, 54, 50)
        card_fill = (48, 44, 42)
        card_edge = (210, 210, 210)
        ink_col = (235, 235, 235)
    else:  # dark_studio
        base_col = (18, 18, 18)
        grid_col = (36, 36, 36)
        card_fill = (30, 30, 30)
        card_edge = (215, 215, 215)
        ink_col = (235, 235, 235)

    canvas = np.full((hh, ww, 3), base_col, dtype=np.uint8)
    if sample_img is not None:
        resized = cv2.resize(sample_img, (ww, hh), interpolation=cv2.INTER_LINEAR)
        alpha = 0.48 if backdrop == "video_backdrop" else 0.35
        canvas = cv2.addWeighted(resized, alpha, canvas, 1.0 - alpha, 0)

    # Studio architectural grid
    step = max(36, int(round(min(w, h) * 0.09)))
    for gx in range(0, ww, step):
        cv2.line(canvas, (gx, 0), (gx, hh), grid_col, 1)
    for gy in range(0, hh, step):
        cv2.line(canvas, (0, gy), (ww, gy), grid_col, 1)

    cx, cy = ww // 2, hh // 2
    cam_u = camera_move.upper()

    if "MACRO" in cam_u or "DOC" in cam_u:
        # Schematic paper/document sheet with Blaze Orange highlight stripe
        doc_w, doc_h = int(ww * 0.44), int(hh * 0.62)
        x0, y0 = cx - doc_w // 2, cy - doc_h // 2
        cv2.rectangle(canvas, (x0, y0), (x0 + doc_w, y0 + doc_h), card_fill, -1)
        cv2.rectangle(canvas, (x0, y0), (x0 + doc_w, y0 + doc_h), card_edge, 2)
        cv2.rectangle(canvas, (x0 + 28, y0 + 28), (x0 + int(doc_w * 0.68), y0 + 52), ink_col, -1)
        for row in range(8):
            ry = y0 + 84 + row * max(24, doc_h // 11)
            if row == 3:
                cv2.rectangle(canvas, (x0 + 24, ry - 6), (x0 + doc_w - 24, ry + 18), BLAZE_ORANGE_BGR, -1)
            else:
                lw = int(doc_w * (0.80 if row % 2 == 0 else 0.62))
                cv2.rectangle(canvas, (x0 + 28, ry), (x0 + lw, ry + 10), card_edge, -1)
    elif "HORIZON" in cam_u or "SCROLL" in cam_u:
        # Horizon timeline line + 4 milestone nodes across horizontal world
        hy = cy + int(hh * 0.06)
        cv2.line(canvas, (int(ww * 0.06), hy), (int(ww * 0.94), hy), BLAZE_ORANGE_BGR, 4)
        for idx, frac in enumerate((0.18, 0.39, 0.61, 0.82)):
            nx = int(ww * frac)
            nw, nh = int(ww * 0.14), int(hh * 0.22)
            ny = hy - nh - 24 if idx % 2 == 0 else hy + 24
            cv2.rectangle(canvas, (nx - nw // 2, ny), (nx + nw // 2, ny + nh), card_fill, -1)
            cv2.rectangle(canvas, (nx - nw // 2, ny), (nx + nw // 2, ny + nh), BLAZE_ORANGE_BGR if idx == 2 else card_edge, 3)
            cv2.circle(canvas, (nx, hy), 10, BLAZE_ORANGE_BGR, -1)
    elif "CRASH" in cam_u or "PORTAL" in cam_u:
        # Concentric portal rings + central hero block
        for r_scale, col, thick in ((0.28, card_edge, 2), (0.19, BLAZE_ORANGE_BGR, 4), (0.10, BLAZE_ORANGE_BGR, 2)):
            rad = int(min(ww, hh) * r_scale)
            cv2.circle(canvas, (cx, cy), rad, col, thick)
        bw, bh = int(ww * 0.12), int(hh * 0.14)
        cv2.rectangle(canvas, (cx - bw // 2, cy - bh // 2), (cx + bw // 2, cy + bh // 2), BLAZE_ORANGE_BGR, -1)
    else:
        # Dual-card / whip-pan / screen-drawer world layout
        cw, ch = int(ww * 0.22), int(hh * 0.30)
        c1_x, c1_y = cx - int(ww * 0.17) - cw // 2, cy - ch // 2
        c2_x, c2_y = cx + int(ww * 0.17) - cw // 2, cy - ch // 2
        for (rx, ry, accent_card) in ((c1_x, c1_y, True), (c2_x, c2_y, False)):
            cv2.rectangle(canvas, (rx, ry), (rx + cw, ry + ch), card_fill, -1)
            cv2.rectangle(canvas, (rx, ry), (rx + cw, ry + ch), BLAZE_ORANGE_BGR if accent_card else card_edge, 3)
            cv2.rectangle(canvas, (rx + 18, ry + 20), (rx + int(cw * 0.72), ry + 42), BLAZE_ORANGE_BGR if accent_card else ink_col, -1)
            cv2.rectangle(canvas, (rx + 18, ry + 58), (rx + int(cw * 0.84), ry + 70), card_edge, -1)
            cv2.rectangle(canvas, (rx + 18, ry + 84), (rx + int(cw * 0.60), ry + 96), card_edge, -1)
        # Connecting schematic vector
        cv2.arrowedLine(canvas, (c1_x + cw + 12, cy), (c2_x - 12, cy), BLAZE_ORANGE_BGR, 3, tipLength=0.18)

    return canvas


def _camera_pose(camera_move: str, p: float) -> tuple[float, float, float, float, float]:
    """Return (pan_x_norm, pan_y_norm, zoom, tilt_x, blur_amt) for beat progress p in [0, 1]."""
    cam_u = camera_move.upper()
    if "CARD_TOUR" in cam_u:
        if p < 0.25:
            e = _ease_in_out(p / 0.25)
            return (-0.17 * e, 0.0, 1.0 + 0.78 * e, 0.0, 0.0)
        if p < 0.65:
            e = _ease_in_out((p - 0.25) / 0.40)
            return (-0.17 + 0.34 * e, 0.0, 1.78 + 0.12 * math.sin(e * math.pi), 0.0, 0.0)
        e = _ease_in_out((p - 0.65) / 0.35)
        return (0.17 * (1.0 - 0.35 * e), 0.0, 1.78 - 0.28 * e, 0.0, 0.0)
    if "MACRO" in cam_u or "DOC" in cam_u:
        e = _ease_in_out(p)
        return (-0.04 + 0.08 * e, 0.08 - 0.16 * e, 1.08 + 0.62 * e, 0.14, 0.0)
    if "WHIP" in cam_u:
        if p < 0.32:
            return (-0.18, 0.0, 1.45, 0.0, 0.0)
        if p < 0.56:
            e = _ease_in_out((p - 0.32) / 0.24)
            blur = math.sin(e * math.pi)
            return (-0.18 + 0.36 * e, 0.0, 1.45 - 0.10 * blur, 0.0, blur)
        e = _ease_out_cubic((p - 0.56) / 0.44)
        return (0.18, 0.0, 1.45 + 0.15 * e, 0.0, 0.0)
    if "CRASH" in cam_u or "PORTAL" in cam_u:
        e = p ** 1.7
        return (0.0, 0.0, 1.0 + 1.45 * e, 0.0, 0.18 * e)
    if "DRAWER" in cam_u or "SCREEN" in cam_u:
        e = _ease_in_out(p)
        return (-0.08 * e, 0.0, 1.04 + 0.24 * e, 0.0, 0.0)
    if "HORIZON" in cam_u or "SCROLL" in cam_u:
        e = _ease_in_out(p)
        return (-0.26 + 0.52 * e, 0.0, 1.18, 0.0, 0.0)
    e = _ease_in_out(p)
    return (-0.08 + 0.16 * e, 0.0, 1.05 + 0.35 * e, 0.0, 0.0)


def _render_beat_hud_overlay(
    w: int,
    h: int,
    beat: dict[str, Any],
    font_bold: ImageFont.ImageFont,
    font_reg: ImageFont.ImageFont,
    font_mono: ImageFont.ImageFont,
) -> tuple[np.ndarray, np.ndarray]:
    """Pre-render static per-beat HUD header & bottom VO subtitle RGBA -> (bgr, alpha_float)."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    pad = max(12, int(round(w * 0.02)))
    bar_h = max(34, int(round(h * 0.085)))
    draw.rectangle((0, 0, w, bar_h), fill=(12, 12, 12, 205))
    draw.line((0, bar_h, w, bar_h), fill=(*BLAZE_ORANGE_RGB, 230), width=2)

    badge_text = f'{beat["id"]}  {beat["cameraMove"]}  |  {beat["backdrop_label"]} × {beat["ip_label"]}'
    draw.text((pad, max(6, (bar_h - 18) // 2)), badge_text, font=font_bold, fill=(255, 255, 255, 255))

    vo = (beat.get("vo") or "").strip()
    if vo:
        sub_h = max(42, int(round(h * 0.11)))
        sy0 = h - sub_h
        draw.rectangle((0, sy0, w, h), fill=(12, 12, 12, 212))
        max_chars = max(18, int(w / 22))
        line = vo if len(vo) <= max_chars else (vo[: max_chars - 1] + "…")
        draw.text((pad, sy0 + max(8, (sub_h - 22) // 2)), f"「{line}」", font=font_reg, fill=(248, 248, 246, 255))

    ip_act = (beat.get("ipInteraction") or "").strip()
    if ip_act:
        pill_w = min(w - pad * 2, max(160, len(ip_act) * 18 + 30))
        px0 = pad
        py0 = bar_h + 10
        draw.rounded_rectangle((px0, py0, px0 + pill_w, py0 + 28), radius=6, fill=(242, 81, 20, 220))
        draw.text((px0 + 10, py0 + 5), f"IP: {ip_act}", font=font_mono, fill=(255, 255, 255, 255))

    arr = np.array(ov)
    bgr = arr[..., :3][..., ::-1].astype(np.float32)
    alpha = (arr[..., 3:4].astype(np.float32)) / 255.0
    return bgr, alpha


def _draw_dynamic_reticle_and_ip(
    frame: np.ndarray,
    w: int,
    h: int,
    p: float,
    zoom: float,
    vx: float,
    vy: float,
    ip_form: str,
    camera_move: str,
    t_cur: float,
    t_total: float,
) -> None:
    """Draw live camera viewfinder reticle, zoom readout, pan vector arrow, frosted drawer & IP proxy."""
    # Optional frosted drawer simulation for CAM_SCREEN_DRAWER
    if "DRAWER" in camera_move.upper() or "SCREEN" in camera_move.upper():
        slide = _ease_out_cubic(min(1.0, max(0.0, (p - 0.15) / 0.45)))
        dw = int(w * 0.36)
        dx0 = int(round(w - dw * slide))
        if dx0 < w:
            roi = frame[int(h * 0.14) : int(h * 0.84), max(0, dx0) : w]
            if roi.size > 0:
                blurred = cv2.GaussianBlur(roi, (21, 21), 8)
                tinted = np.clip(blurred.astype(np.int16) * 0.65 + 24, 0, 255).astype(np.uint8)
                frame[int(h * 0.14) : int(h * 0.84), max(0, dx0) : w] = tinted
                cv2.rectangle(frame, (max(0, dx0), int(h * 0.14)), (w - 1, int(h * 0.84)), BLAZE_ORANGE_BGR, 2)

    # IP interaction silhouette marker
    if ip_form != "exit":
        if ip_form == "corner_pip":
            ix, iy = int(w * 0.86), int(h * 0.72)
            rad = max(20, int(min(w, h) * 0.055))
            cv2.circle(frame, (ix, iy), rad, (22, 22, 22), -1)
            cv2.circle(frame, (ix, iy), rad, BLAZE_ORANGE_BGR, 3)
            cv2.putText(frame, "PIP", (ix - 18, iy + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2)
        elif ip_form == "pixel_2d":
            ix = int(w * (0.24 + 0.14 * math.sin(p * math.pi)))
            iy = int(h * 0.64)
            # Crisp blocky pixel-art character proxy
            cv2.rectangle(frame, (ix - 18, iy - 28), (ix + 18, iy + 2), (236, 239, 244), -1)
            cv2.rectangle(frame, (ix - 18, iy - 28), (ix + 18, iy + 2), BLAZE_ORANGE_BGR, 2)
            cv2.rectangle(frame, (ix - 14, iy + 2), (ix + 14, iy + 26), BLAZE_ORANGE_BGR, -1)
            cv2.putText(frame, "PX", (ix - 12, iy - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (22, 21, 20), 2)
        elif ip_form == "voxel_3d":
            ix = int(w * 0.50)
            iy = int(h * (0.54 - 0.04 * math.sin(p * math.pi)))
            s = max(22, int(min(w, h) * 0.05))
            pts = np.array([[ix, iy - s], [ix + s, iy], [ix, iy + s], [ix - s, iy]], dtype=np.int32)
            cv2.fillPoly(frame, [pts], BLAZE_ORANGE_BGR)
            cv2.polylines(frame, [pts], True, (255, 255, 255), 2)
        else:  # 2d_interact
            ix = int(w * (0.22 + 0.18 * _ease_in_out(p)))
            iy = int(h * (0.68 - 0.08 * math.sin(p * math.pi)))
            cv2.circle(frame, (ix, iy - 16), 14, BLAZE_ORANGE_BGR, -1)
            cv2.rectangle(frame, (ix - 14, iy), (ix + 14, iy + 32), BLAZE_ORANGE_BGR, -1)
            cv2.circle(frame, (ix, iy - 16), 14, (255, 255, 255), 2)

    # Viewfinder corner brackets
    mx, my = int(w * 0.08), int(h * 0.14)
    rx0, ry0, rx1, ry1 = mx, my, w - mx, h - int(h * 0.15)
    arm = max(14, int(min(w, h) * 0.038))
    for cx0, cy0, sx, sy in ((rx0, ry0, 1, 1), (rx1, ry0, -1, 1), (rx0, ry1, 1, -1), (rx1, ry1, -1, -1)):
        cv2.line(frame, (cx0, cy0), (cx0 + sx * arm, cy0), BLAZE_ORANGE_BGR, 2)
        cv2.line(frame, (cx0, cy0), (cx0, cy0 + sy * arm), BLAZE_ORANGE_BGR, 2)

    # Center crosshair + pan velocity vector arrow
    ccx, ccy = w // 2, h // 2
    cv2.line(frame, (ccx - 10, ccy), (ccx + 10, ccy), (245, 245, 245), 1)
    cv2.line(frame, (ccx, ccy - 10), (ccx, ccy + 10), (245, 245, 245), 1)
    if math.hypot(vx, vy) > 0.01:
        ax = int(ccx + max(-90, min(90, vx * 160)))
        ay = int(ccy + max(-90, min(90, vy * 160)))
        cv2.arrowedLine(frame, (ccx, ccy), (ax, ay), BLAZE_ORANGE_BGR, 2, tipLength=0.28)

    # Live zoom & timecode readout in top-right HUD
    tc_text = f"ZOOM {zoom:.2f}x | {t_cur:05.2f}s / {t_total:05.2f}s"
    (tw, _), _ = cv2.getTextSize(tc_text, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
    cv2.putText(frame, tc_text, (max(12, w - tw - 14), max(22, int(h * 0.052))), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1)


def generate_animatic(
    board_path: str | Path,
    out_path: str | Path,
    vo_path: str | Path | None = None,
    aspect: str | None = None,
    fps: int = 15,
    width: int = 960,
) -> dict[str, Any]:
    """Generate a schematic 2.5D camera-trajectory animatic MP4 from ``board.json``."""
    t0_wall = time.monotonic()
    board_p = Path(board_path).resolve()
    out_p = Path(out_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    spec = json.loads(board_p.read_text(encoding="utf-8"))
    meta = spec.get("meta") if isinstance(spec.get("meta"), dict) else {}

    asp_str = str(aspect or spec.get("aspect") or meta.get("aspect") or "16:9").strip()
    if asp_str in ASPECT_RATIOS:
        aw, ah = ASPECT_RATIOS[asp_str]
    elif ":" in asp_str:
        parts = asp_str.split(":", 1)
        aw, ah = int(parts[0]), int(parts[1])
    else:
        aw, ah = 16, 9

    w = max(320, int(width) & ~1)
    h = max(240, int(round(w * ah / float(aw))) & ~1)
    fps = max(5, int(fps))

    raw_beats = spec.get("beats") or []
    if not raw_beats:
        raise ValueError("board.json contains no beats")

    roots = [board_p.parent, Path.cwd()]
    font_main_path = _find_font_path(prefer_mono=False)
    font_mono_path = _find_font_path(prefer_mono=True)
    sz_head = max(14, int(round(min(w, h) * 0.032)))
    sz_sub = max(16, int(round(min(w, h) * 0.038)))
    sz_pill = max(13, int(round(min(w, h) * 0.026)))
    f_bold = _load_font(font_main_path, sz_head)
    f_reg = _load_font(font_main_path, sz_sub)
    f_mono = _load_font(font_mono_path, sz_pill)

    beats: list[dict[str, Any]] = []
    max_end = 0.0
    for idx, rb in enumerate(raw_beats):
        start_s = float(rb.get("start_s", 0.0))
        end_s = float(rb.get("end_s", start_s + 2.0))
        if end_s <= start_s:
            end_s = start_s + 1.0
        max_end = max(max_end, end_s)
        bd_key = BACKDROP_ALIASES.get(str(rb.get("backdrop") or "").strip().lower(), "dark_studio")
        bd_label = {"daylight_paper": "亮纸", "dark_studio": "暗棚", "video_backdrop": "视频底幕"}[bd_key]
        ip_raw = str(rb.get("ipForm") or rb.get("ip_form") or "2d_interact").strip().lower()
        ip_key, ip_label = IP_FORM_ALIASES.get(ip_raw, ("2d_interact", "2D交互"))
        raw_cam = rb.get("cameraMove") or rb.get("camera_move")
        if isinstance(raw_cam, dict):
            ctype = str(raw_cam.get("type") or raw_cam.get("preset") or "").strip().lower()
            cam_map = {
                "whip_pan": "CAM_WHIP_PAN",
                "crash_zoom": "CAM_CRASH_PORTAL",
                "orbit_fold": "CAM_CRASH_PORTAL",
                "tilt": "CAM_MACRO_DOC",
                "pan": "CAM_HORIZON_SCROLL",
                "push": "CAM_CARD_TOUR",
                "pull": "CAM_CARD_TOUR",
            }
            cam_move = cam_map.get(ctype, ctype.upper() or "CAM_CARD_TOUR")
        else:
            cam_move = str(raw_cam or "CAM_CARD_TOUR").strip().upper()

        b_info = {
            "id": str(rb.get("id") or f"B{idx + 1:02d}"),
            "start_s": start_s,
            "end_s": end_s,
            "backdrop": bd_key,
            "backdrop_label": bd_label,
            "ipForm": ip_key,
            "ip_label": ip_label,
            "cameraMove": cam_move,
            "ipInteraction": str(
                rb.get("ipInteraction")
                or rb.get("ipInteractionPlan")
                or rb.get("interactionPlan")
                or ""
            ).strip(),
            "vo": str(rb.get("vo") or ""),
        }
        sample_img = _sample_backdrop_image(rb, roots, w, h)
        b_info["world"] = _build_world_canvas(bd_key, cam_move, w, h, sample_img)
        b_info["hud_bgr"], b_info["hud_alpha"] = _render_beat_hud_overlay(w, h, b_info, f_bold, f_reg, f_mono)
        beats.append(b_info)

    duration_s = max(float(spec.get("duration_s") or meta.get("duration_s") or 0.0), max_end)
    total_frames = max(1, int(round(duration_s * fps)))

    ffmpeg = _find_bin("ffmpeg")
    vo_file = Path(vo_path).resolve() if vo_path else None
    has_vo = bool(vo_file and vo_file.exists())

    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
    ]
    if has_vo:
        cmd.extend(["-i", str(vo_file), "-af", "apad", "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k"])
    else:
        cmd.extend([
            "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=44100",
            "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "96k",
        ])

    cmd.extend([
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-t", f"{duration_s:.3f}", str(out_p),
    ])

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    prev_px, prev_py = 0.0, 0.0
    for f_idx in range(total_frames):
        t_cur = min(duration_s, f_idx / float(fps))
        beat = beats[-1]
        for b in beats:
            if b["start_s"] <= t_cur < b["end_s"]:
                beat = b
                break
        dur_b = max(0.1, beat["end_s"] - beat["start_s"])
        p = max(0.0, min(1.0, (t_cur - beat["start_s"]) / dur_b))

        pan_x, pan_y, zoom, tilt_x, blur_amt = _camera_pose(beat["cameraMove"], p)
        vx = (pan_x - prev_px) * fps
        vy = (pan_y - prev_py) * fps
        prev_px, prev_py = pan_x, pan_y

        world = beat["world"]
        wh, ww = world.shape[:2]

        # Affine transform mapping world center + pan/zoom onto (w, h) output viewport
        tx = ww * (0.5 + pan_x)
        ty = wh * (0.5 + pan_y)
        scale = zoom * (w / float(ww)) * 1.6
        if tilt_x > 0.01:
            # Subtle 2.5D oblique perspective warp for CAM_MACRO_DOC
            src = np.float32([
                [tx - w / (2 * scale) * 0.92, ty - h / (2 * scale)],
                [tx + w / (2 * scale) * 0.92, ty - h / (2 * scale)],
                [tx + w / (2 * scale) * 1.05, ty + h / (2 * scale)],
                [tx - w / (2 * scale) * 1.05, ty + h / (2 * scale)],
            ])
            dst = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
            mat_p = cv2.getPerspectiveTransform(src, dst)
            frame = cv2.warpPerspective(world, mat_p, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        else:
            mat = np.float32([[scale, 0.0, w * 0.5 - tx * scale], [0.0, scale, h * 0.5 - ty * scale]])
            frame = cv2.warpAffine(world, mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        if blur_amt > 0.12:
            k = max(3, int(round(blur_amt * 24)) | 1)
            kernel = np.zeros((1, k), dtype=np.float32)
            kernel[0, :] = 1.0 / k
            frame = cv2.filter2D(frame, -1, kernel)

        # Composite pre-rendered Chinese HUD & subtitle strip
        ha = beat["hud_alpha"]
        hb = beat["hud_bgr"]
        frame = np.clip(frame.astype(np.float32) * (1.0 - ha) + hb * ha, 0, 255).astype(np.uint8)

        _draw_dynamic_reticle_and_ip(
            frame, w, h, p, zoom, vx, vy,
            beat["ipForm"], beat["cameraMove"], t_cur, duration_s,
        )
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg animatic encode failed (rc={rc}):\n{stderr_bytes.decode('utf-8', 'replace')}")

    elapsed = round(time.monotonic() - t0_wall, 2)
    return {
        "out": str(out_p),
        "width": w,
        "height": h,
        "fps": fps,
        "duration_s": round(duration_s, 2),
        "frames": total_frames,
        "has_vo_audio": has_vo,
        "render_elapsed_s": elapsed,
    }


def _probe_video(mp4_path: Path) -> dict[str, Any]:
    ffprobe = _find_bin("ffprobe")
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4_path)],
        capture_output=True, text=True, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {mp4_path}: {res.stderr}")
    return json.loads(res.stdout)


def _run_self_test() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="animatic_v2_selftest_"))
    try:
        # Build synthetic 6-second WAV VO
        vo_wav = tmp_dir / "vo_test.wav"
        sr = 44100
        dur_s = 6.0
        t_arr = np.arange(int(sr * dur_s), dtype=np.float32) / sr
        tone = (0.18 * np.sin(2.0 * np.pi * 260.0 * t_arr)).astype(np.float32)
        pcm = np.clip(np.round(tone * 32767.0), -32768, 32767).astype(np.int16)
        with wave.open(str(vo_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())

        spec = {
            "title": "6s Animatic Self-Test",
            "aspect": "16:9",
            "duration_s": 6.0,
            "beats": [
                {"id": "B01", "start_s": 0.0, "end_s": 1.2, "backdrop": "daylight_paper", "ipForm": "2d_interact", "cameraMove": "CAM_CARD_TOUR", "ipInteraction": "锚点道具推近", "vo": "开篇亮纸双卡推拉。"},
                {"id": "B02", "start_s": 1.2, "end_s": 2.4, "backdrop": "daylight_paper", "ipForm": "pixel_2d", "cameraMove": "CAM_MACRO_DOC", "ipInteraction": "像素小人指点高亮", "vo": "微距斜角高亮核心结论。"},
                {"id": "B03", "start_s": 2.4, "end_s": 3.6, "backdrop": "dark_studio", "ipForm": "2d_interact", "cameraMove": "CAM_WHIP_PAN", "ipInteraction": "Z3前景遮挡甩镜", "vo": "甩镜切入暗色演播室。"},
                {"id": "B04", "start_s": 3.6, "end_s": 4.8, "backdrop": "video_backdrop", "ipForm": "corner_pip", "cameraMove": "CAM_SCREEN_DRAWER", "ipInteraction": "角落PIP指出抽屉", "vo": "视频底幕滑出磨砂原理抽屉。"},
                {"id": "B05", "start_s": 4.8, "end_s": 6.0, "backdrop": "dark_studio", "ipForm": "voxel_3d", "cameraMove": "CAM_CRASH_PORTAL", "ipInteraction": "3D体素穿门", "vo": "穿门直达核心层级收束。"},
            ],
        }
        board_p = tmp_dir / "board.json"
        board_p.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

        out_169 = tmp_dir / "animatic_16x9.mp4"
        res_169 = generate_animatic(board_p, out_169, vo_path=vo_wav, aspect="16:9", fps=15, width=960)
        p169 = _probe_video(out_169)
        v169 = [s for s in p169["streams"] if s["codec_type"] == "video"][0]
        a169 = [s for s in p169["streams"] if s["codec_type"] == "audio"]
        assert v169["width"] == 960 and v169["height"] == 540, v169
        assert len(a169) == 1, "Expected audio stream in 16:9 animatic"
        dur_169 = float(p169["format"]["duration"])
        assert 5.7 <= dur_169 <= 6.3, f"Unexpected 16:9 duration: {dur_169}"

        out_34 = tmp_dir / "animatic_3x4.mp4"
        res_34 = generate_animatic(board_p, out_34, vo_path=None, aspect="3:4", fps=15, width=720)
        p34 = _probe_video(out_34)
        v34 = [s for s in p34["streams"] if s["codec_type"] == "video"][0]
        assert v34["width"] == 720 and v34["height"] == 960, v34
        dur_34 = float(p34["format"]["duration"])
        assert 5.7 <= dur_34 <= 6.3, f"Unexpected 3:4 duration: {dur_34}"

        print(json.dumps({
            "status": "ok",
            "animatic_16x9": {**res_169, "probed_duration_s": round(dur_169, 2)},
            "animatic_3x4": {**res_34, "probed_duration_s": round(dur_34, 2)},
        }, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fast 2.5D Animatic MP4 Preview Generator from board.json.")
    parser.add_argument("--board", "--storyboard", "--spec", dest="board", help="Path to board.json or storyboard.json")
    parser.add_argument("--vo", "--audio", dest="vo", default=None, help="Optional real voice-over audio (.wav/.mp3/.m4a)")
    parser.add_argument("--out", help="Output animatic MP4 path")
    parser.add_argument("--aspect", default=None, help="Override aspect ratio: 16:9, 3:4, 9:16, 4:5, 1:1")
    parser.add_argument("--fps", type=int, default=15, help="Animatic frame rate (default: 15)")
    parser.add_argument("--width", type=int, default=960, help="Animatic output width in pixels (default: 960)")
    parser.add_argument("--self-test", action="store_true", help="Run built-in 16:9 + 3:4 self-test")
    args = parser.parse_args(argv)

    if args.self_test:
        _run_self_test()
        return 0

    if not args.board or not args.out:
        parser.error("--board and --out are required unless --self-test is passed.")

    res = generate_animatic(
        board_path=args.board,
        out_path=args.out,
        vo_path=args.vo,
        aspect=args.aspect,
        fps=args.fps,
        width=args.width,
    )
    print(json.dumps({"status": "ok", **res}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

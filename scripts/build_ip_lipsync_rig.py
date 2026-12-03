#!/usr/bin/env python3
"""
Build & calibrate the White Hair Boy Lip-Sync + Eye-Blink Rig for procedural-orange-cinema-v2.

Generates:
  1. 4 White-Hair-Boy-matched mouth sprites (256x192 RGBA) in `assets/ip/mouths/`:
       mouth_closed.png, mouth_small.png, mouth_open.png, mouth_wide_o.png
     Each includes a radially-feathered skin-tone backing patch (#F4CFBF) so compositing
     cleanly replaces the resting painted mouth with zero double-mouth ghosting.
  2. Pixel-exact closed-eye blink layers (`*_blink.png`) for all 8 `pip_badge` sprites and
     all 9 speaking `2d_actor` sprites.
  3. Calibrated `mouthAnchor: { x, y, widthRatio, rotateDeg }` + `blinkPath` entries in
     `assets/ip/ip_manifest.json` while preserving all existing fields.
  4. Optional visual verification contact sheet (`--qa-sheet /tmp/ip_lipsync_qa.png`).

Usage:
  python3 scripts/build_ip_lipsync_rig.py --build --qa-sheet /tmp/ip_lipsync_qa.png
  python3 scripts/build_ip_lipsync_rig.py --self-test
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_IP_DIR = REPO_ROOT / "assets" / "ip"
MOUTHS_DIR = ASSETS_IP_DIR / "mouths"
PIP_DIR = ASSETS_IP_DIR / "pip_badge"
ACTOR_DIR = ASSETS_IP_DIR / "2d_actor"
MANIFEST_PATH = ASSETS_IP_DIR / "ip_manifest.json"

MOUTH_NAMES: Tuple[str, ...] = ("mouth_closed", "mouth_small", "mouth_open", "mouth_wide_o")
MOUTH_W, MOUTH_H = 256, 192

# Exact measured cheek/chin skin tone of White Hair Boy sprites (#F4CFBF)
SKIN_RGB = (244, 207, 191)
INK_HEX = "#2A1A17"
INK_RGB = (42, 26, 23)

# Deadpan anime mouth SVGs (drawn on 256x192 with upper lip anchored at y=60 = 31.25%).
# Inner drawings are kept compact/restrained so the surrounding feathered skin patch
# cleanly covers wider static expressions (smiles, scowls, squiggles) without double-mouth ghosting.
MOUTHS_SVG: Dict[str, str] = {
    "mouth_closed": f"""
      <svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" viewBox="0 0 256 192">
        <path d="M 105 67 Q 128 71 151 67 Q 128 69 105 67 Z" fill="#D5A695" opacity="0.52"/>
        <path d="M 88 60 Q 128 63 168 58"
              fill="none" stroke="{INK_HEX}" stroke-width="5.8" stroke-linecap="round"/>
      </svg>
    """,
    "mouth_small": f"""
      <svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" viewBox="0 0 256 192">
        <defs>
          <clipPath id="clipSmall">
            <path d="M 100 58 Q 128 55 156 58 C 158 75, 146 90, 128 90 C 110 90, 98 75, 100 58 Z"/>
          </clipPath>
        </defs>
        <path d="M 108 93 Q 128 99 148 93 Q 128 96 108 93 Z" fill="#D5A695" opacity="0.52"/>
        <g clip-path="url(#clipSmall)">
          <rect x="90" y="50" width="76" height="48" fill="#A84244"/>
          <path d="M 94 53 L 162 53 L 162 69 Q 128 63 94 69 Z" fill="#7E2E30"/>
          <ellipse cx="128" cy="84" rx="18" ry="9" fill="#E38984" stroke="{INK_HEX}" stroke-width="2.6"/>
          <ellipse cx="125" cy="81" rx="7" ry="2.8" fill="#F0A5A0" opacity="0.75"/>
        </g>
        <path d="M 100 58 Q 128 55 156 58 C 158 75, 146 90, 128 90 C 110 90, 98 75, 100 58 Z"
              fill="none" stroke="{INK_HEX}" stroke-width="5.6" stroke-linejoin="round" stroke-linecap="round"/>
      </svg>
    """,
    "mouth_open": f"""
      <svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" viewBox="0 0 256 192">
        <defs>
          <clipPath id="clipOpen">
            <path d="M 84 56 Q 128 52 172 56 C 174 88, 155 114, 128 114 C 101 114, 82 88, 84 56 Z"/>
          </clipPath>
        </defs>
        <path d="M 100 117 Q 128 125 156 117 Q 128 121 100 117 Z" fill="#D5A695" opacity="0.55"/>
        <g clip-path="url(#clipOpen)">
          <rect x="74" y="46" width="108" height="76" fill="#A84244"/>
          <path d="M 78 51 L 178 51 L 178 75 Q 128 67 78 75 Z" fill="#7E2E30"/>
          <path d="M 94 55 Q 128 53 162 55 L 160 62 Q 128 60 96 62 Z" fill="#FAF5F0" opacity="0.92"/>
          <path d="M 94 107 C 98 86, 117 82, 128 89 C 139 82, 158 86, 162 107 L 162 124 L 94 124 Z"
                fill="#E38984" stroke="{INK_HEX}" stroke-width="3" stroke-linejoin="round"/>
          <ellipse cx="118" cy="95" rx="11" ry="4" transform="rotate(-10 118 95)" fill="#F1A7A2" opacity="0.78"/>
        </g>
        <path d="M 84 56 Q 128 52 172 56 C 174 88, 155 114, 128 114 C 101 114, 82 88, 84 56 Z"
              fill="none" stroke="{INK_HEX}" stroke-width="5.8" stroke-linejoin="round" stroke-linecap="round"/>
        <path d="M 80 54 Q 83 56 87 57" fill="none" stroke="{INK_HEX}" stroke-width="3.5" stroke-linecap="round"/>
        <path d="M 176 54 Q 173 56 169 57" fill="none" stroke="{INK_HEX}" stroke-width="3.5" stroke-linecap="round"/>
      </svg>
    """,
    "mouth_wide_o": f"""
      <svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" viewBox="0 0 256 192">
        <defs>
          <clipPath id="clipWideO">
            <path d="M 128 51 C 154 51, 164 74, 161 99 C 158 124, 145 136, 128 136 C 111 136, 98 124, 95 99 C 92 74, 102 51, 128 51 Z"/>
          </clipPath>
        </defs>
        <path d="M 105 139 Q 128 146 151 139 Q 128 143 105 139 Z" fill="#D5A695" opacity="0.55"/>
        <g clip-path="url(#clipWideO)">
          <rect x="84" y="42" width="88" height="104" fill="#A84244"/>
          <ellipse cx="128" cy="83" rx="30" ry="29" fill="#7E2E30"/>
          <path d="M 103 54 Q 128 52 153 54 L 151 60 Q 128 58 105 60 Z" fill="#FAF5F0" opacity="0.9"/>
          <path d="M 100 126 C 105 108, 118 105, 128 110 C 138 105, 151 108, 156 126 L 156 144 L 100 144 Z"
                fill="#E38984" stroke="{INK_HEX}" stroke-width="3"/>
          <ellipse cx="122" cy="117" rx="9" ry="3.2" fill="#F1A7A2" opacity="0.8"/>
        </g>
        <path d="M 128 51 C 154 51, 164 74, 161 99 C 158 124, 145 136, 128 136 C 111 136, 98 124, 95 99 C 92 74, 102 51, 128 51 Z"
              fill="none" stroke="{INK_HEX}" stroke-width="5.8" stroke-linejoin="round"/>
      </svg>
    """,
}


def find_chrome_executable() -> Optional[str]:
    candidates = [
        os.environ.get("CHROME_EXECUTABLE", ""),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        *sorted(glob.glob(os.path.expanduser(
            "~/Library/Caches/ms-playwright/chromium*/chrome-headless-shell*/chrome-headless-shell"
        ))),
        *sorted(glob.glob(os.path.expanduser(
            "~/Library/Caches/ms-playwright/chromium*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
        ))),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def make_feathered_skin_patch(width: int = MOUTH_W, height: int = MOUTH_H) -> Image.Image:
    """
    Create a soft-feathered elliptical skin-tone backing patch (#F4CFBF) centered over the
    mouth zone so compositing over any resting mouth cleanly hides the static mouth line
    with zero double-mouth ghosting and zero hard edge.
    """
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    cx = width * 0.5
    cy = 76.0
    rx = 122.0
    ry = 64.0
    dist = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)

    # Generous opaque core (dist <= 0.72) guarantees static smiles/frowns are 100% occluded
    inner = 0.72
    outer = 1.00
    t = np.clip((dist - inner) / (outer - inner), 0.0, 1.0)
    alpha = (0.5 * (1.0 + np.cos(math.pi * t))) * 255.0
    alpha = np.where(dist <= inner, 255.0, np.where(dist >= outer, 0.0, alpha))

    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = SKIN_RGB[0]
    arr[:, :, 1] = SKIN_RGB[1]
    arr[:, :, 2] = SKIN_RGB[2]
    arr[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def generate_mouth_sprites(out_dir: Path = MOUTHS_DIR) -> List[Path]:
    """Render the 4 razor-smooth anime mouth sprites via Playwright Chrome + feathered skin patch."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is required to render SVG mouth sprites") from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    patch_img = make_feathered_skin_patch(MOUTH_W, MOUTH_H)
    chrome_exe = find_chrome_executable()
    written: List[Path] = []

    with sync_playwright() as p:
        launch_kwargs = {"executable_path": chrome_exe} if chrome_exe else {}
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": MOUTH_W, "height": MOUTH_H}, device_scale_factor=1)
        for name in MOUTH_NAMES:
            svg = MOUTHS_SVG[name]
            html = (
                "<!doctype html><html><body "
                "style='margin:0;padding:0;background:transparent;overflow:hidden;'>"
                f"{svg}</body></html>"
            )
            page.set_content(html, wait_until="load")
            out_path = out_dir / f"{name}.png"
            tmp_fg = out_dir / f"._tmp_{name}.png"
            page.screenshot(path=str(tmp_fg), omit_background=True)
            fg_img = Image.open(tmp_fg).convert("RGBA")
            tmp_fg.unlink(missing_ok=True)

            composed = patch_img.copy()
            composed.alpha_composite(fg_img, (0, 0))
            composed.save(out_path)
            written.append(out_path)
        browser.close()

    return written


# ---------------------------------------------------------------------------
# Calibrated Eye & Mouth Rig Specs (verified pixel-by-pixel against QA sheet)
# ---------------------------------------------------------------------------

PIP_RIG_SPECS: Dict[str, dict] = {
    "neutral": {
        "alreadyClosedEyes": False,
        "eyes": [(0.268, 0.518, 0.415, 0.602), (0.508, 0.512, 0.688, 0.598)],
        "mouthAnchor": {"x": 0.461, "y": 0.750, "widthRatio": 0.23, "rotateDeg": -2.0},
    },
    "drowsy": {
        "alreadyClosedEyes": False,
        "eyes": [(0.268, 0.518, 0.415, 0.602), (0.508, 0.512, 0.688, 0.598)],
        "mouthAnchor": {"x": 0.461, "y": 0.744, "widthRatio": 0.24, "rotateDeg": -2.0},
    },
    "embarrassed": {
        "alreadyClosedEyes": False,
        "eyes": [(0.268, 0.518, 0.415, 0.602), (0.508, 0.512, 0.688, 0.598)],
        "mouthAnchor": {"x": 0.466, "y": 0.738, "widthRatio": 0.26, "rotateDeg": -2.0},
    },
    "annoyed": {
        "alreadyClosedEyes": False,
        "eyes": [(0.268, 0.515, 0.415, 0.602), (0.508, 0.510, 0.688, 0.598)],
        "mouthAnchor": {"x": 0.480, "y": 0.722, "widthRatio": 0.28, "rotateDeg": -3.0},
    },
    "surprised": {
        "alreadyClosedEyes": False,
        "eyes": [(0.262, 0.472, 0.422, 0.625), (0.522, 0.468, 0.696, 0.625)],
        "mouthAnchor": {"x": 0.472, "y": 0.736, "widthRatio": 0.23, "rotateDeg": -2.0},
    },
    "skeptical": {
        "alreadyClosedEyes": False,
        "eyes": [(0.264, 0.516, 0.415, 0.602), (0.508, 0.512, 0.692, 0.598)],
        "mouthAnchor": {"x": 0.464, "y": 0.732, "widthRatio": 0.23, "rotateDeg": -2.0},
    },
    "yawning": {
        "alreadyClosedEyes": True,
        "eyes": [],
        "mouthAnchor": {"x": 0.476, "y": 0.708, "widthRatio": 0.29, "rotateDeg": -2.0},
    },
    "faint_smile": {
        "alreadyClosedEyes": True,
        "eyes": [],
        "mouthAnchor": {"x": 0.480, "y": 0.706, "widthRatio": 0.30, "rotateDeg": -2.0},
    },
}

ACTOR_RIG_SPECS: Dict[str, dict] = {
    "front": {
        "eyes": [(0.258, 0.160, 0.372, 0.193), (0.466, 0.158, 0.618, 0.192)],
        "mouthAnchor": {"x": 0.422, "y": 0.231, "widthRatio": 0.155, "rotateDeg": -3.5},
    },
    "acc_headphones": {
        "eyes": [(0.270, 0.249, 0.378, 0.289), (0.478, 0.247, 0.620, 0.288)],
        "mouthAnchor": {"x": 0.436, "y": 0.355, "widthRatio": 0.150, "rotateDeg": -3.5},
    },
    "acc_glasses_coffee": {
        "preserveDarkGlasses": True,
        "eyes": [(0.295, 0.249, 0.418, 0.290), (0.504, 0.249, 0.638, 0.290)],
        "mouthAnchor": {"x": 0.452, "y": 0.356, "widthRatio": 0.155, "rotateDeg": -3.5},
    },
    "acc_hoodie": {
        "eyes": [(0.232, 0.260, 0.366, 0.302), (0.462, 0.258, 0.630, 0.302)],
        "mouthAnchor": {"x": 0.454, "y": 0.358, "widthRatio": 0.195, "rotateDeg": -3.0},
    },
    "acc_lanyard_tablet": {
        "eyes": [(0.228, 0.259, 0.364, 0.301), (0.458, 0.257, 0.628, 0.301)],
        "mouthAnchor": {"x": 0.412, "y": 0.372, "widthRatio": 0.155, "rotateDeg": -3.5},
    },
    "act_card_toss": {
        # Measured directly from dark scan: brows at y=0.22..0.24, eyes at y=0.250..0.300
        "eyes": [(0.258, 0.250, 0.356, 0.300), (0.388, 0.240, 0.502, 0.292)],
        "mouthAnchor": {"x": 0.395, "y": 0.302, "widthRatio": 0.158, "rotateDeg": -8.0},
    },
    "act_drag_pull": {
        # Covered fully across tilted left & right eyes without clipping outer left cheek
        "eyes": [(0.238, 0.224, 0.304, 0.262), (0.330, 0.205, 0.410, 0.250)],
        "mouthAnchor": {"x": 0.332, "y": 0.302, "widthRatio": 0.160, "rotateDeg": -10.0},
    },
    "act_magnifier": {
        # Left eye is behind magnifier lens; ONLY blink visible right eye!
        "eyes": [(0.434, 0.330, 0.568, 0.396)],
        "mouthAnchor": {"x": 0.415, "y": 0.478, "widthRatio": 0.140, "rotateDeg": -2.0},
    },
    "act_window_peek": {
        "eyes": [(0.354, 0.572, 0.436, 0.646), (0.526, 0.568, 0.648, 0.644)],
        "mouthAnchor": {"x": 0.470, "y": 0.831, "widthRatio": 0.118, "rotateDeg": -2.0},
    },
}


def paint_blink_sprite(src_path: Path, dst_path: Path, spec: dict) -> None:
    """
    Generate pixel-exact *_blink.png matching `src_path`.
    Uses a super-elliptical eyelid fill so the upper lash, sclera, and iris are cleanly
    replaced by warm matched eyelid skin, then draws a crisp sepia closed-lash arc.
    """
    if spec.get("alreadyClosedEyes"):
        shutil.copyfile(src_path, dst_path)
        return

    pil = Image.open(src_path).convert("RGBA")
    arr = np.array(pil, dtype=np.uint8)
    H, W = arr.shape[:2]
    rgb = arr[:, :, :3].copy()
    alpha = arr[:, :, 3]
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    eyes = spec.get("eyes", [])
    preserve_glasses = bool(spec.get("preserveDarkGlasses", False))

    eye_tilt = 0.0
    if len(eyes) == 2:
        c0x = 0.5 * (eyes[0][0] + eyes[0][2]) * W
        c0y = 0.5 * (eyes[0][1] + eyes[0][3]) * H
        c1x = 0.5 * (eyes[1][0] + eyes[1][2]) * W
        c1y = 0.5 * (eyes[1][1] + eyes[1][3]) * H
        eye_tilt = max(-0.18, min(0.18, math.atan2(c1y - c0y, c1x - c0x)))

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    for e_idx, (nx0, ny0, nx1, ny1) in enumerate(eyes):
        x0 = max(1, int(round(nx0 * W)))
        y0 = max(1, int(round(ny0 * H)))
        x1 = min(W - 1, int(round(nx1 * W)))
        y1 = min(H - 1, int(round(ny1 * H)))
        ew = max(4, x1 - x0)
        eh = max(4, y1 - y0)

        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)
        rx = ew * 0.52
        ry = eh * 0.54

        # Super-ellipse (exponent 2.8) gives fuller vertical coverage of the upper lash corners
        dist = (np.abs((xx - cx) / max(1.0, rx)) ** 2.6 + np.abs((yy - cy) / max(1.0, ry)) ** 2.8) ** (1.0 / 2.7)
        inside = (dist <= 1.0) & (alpha > 128)

        # Sample local skin tone right above the eye box
        sample_y0 = max(0, y0 - max(4, eh // 2))
        sample_y1 = max(sample_y0 + 1, y0)
        s_patch = rgb[sample_y0:sample_y1, x0:x1]
        s_luma = 0.299 * s_patch[:, :, 0] + 0.587 * s_patch[:, :, 1] + 0.114 * s_patch[:, :, 2]
        s_rb = s_patch[:, :, 0].astype(int) - s_patch[:, :, 2].astype(int)
        skin_mask = (s_luma > 180) & (s_rb > 10) & (s_rb < 60)
        if np.any(skin_mask):
            lid_base = np.median(s_patch[skin_mask], axis=0).astype(np.float32)
        else:
            lid_base = np.array(SKIN_RGB, dtype=np.float32)
        lid_shadow = np.clip(lid_base * np.array([0.93, 0.85, 0.81]), 0, 255)

        if preserve_glasses:
            rim_band = ((yy - y0) < eh * 0.14) | ((y1 - yy) < eh * 0.12)
            inside &= ~(rim_band & (luma < 85))

        # Protect stray hair strands crossing outer edge
        is_hair_strand = (
            (luma > 225)
            & ((rgb[:, :, 0].astype(int) - rgb[:, :, 2].astype(int)) <= 12)
            & ((dist > 0.72) | (xx < x0 + ew * 0.10))
        )
        paint_mask = inside & (~is_hair_strand)

        # 82% core is 100% opaque skin so dark upper lash is completely healed, outer 18% feathers smoothly
        blend_w = np.clip((1.0 - dist) / 0.18, 0.0, 1.0)
        blend_w = np.where(paint_mask, blend_w, 0.0)

        v_frac = np.clip((yy - y0) / float(eh), 0.0, 1.0)
        for c in range(3):
            lid_grad = lid_base[c] * (1.0 - 0.30 * (v_frac ** 1.3)) + lid_shadow[c] * (0.30 * (v_frac ** 1.3))
            rgb[:, :, c] = np.clip(
                rgb[:, :, c].astype(np.float32) * (1.0 - blend_w) + lid_grad * blend_w,
                0,
                255,
            ).astype(np.uint8)

        # Draw crisp dark sepia closed-eye lash curve + subtle upper crease line
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)

        lash_cy = y0 + eh * 0.64
        arc_rx = ew * 0.43
        arc_ry = eh * 0.16
        steps = 24
        pts = []
        for s in range(steps + 1):
            u = -1.0 + 2.0 * (s / steps)
            lx = u * arc_rx
            ly = (1.0 - u * u) * arc_ry
            rx_p = cx + lx * math.cos(eye_tilt) - ly * math.sin(eye_tilt)
            ry_p = lash_cy + lx * math.sin(eye_tilt) + ly * math.cos(eye_tilt)
            pts.append((rx_p, ry_p))

        stroke_w = max(2, int(round(ew * 0.085)))
        for s in range(steps):
            u_mid = -1.0 + 2.0 * ((s + 0.5) / steps)
            taper = 0.55 + 0.45 * math.cos(u_mid * math.pi * 0.5)
            w_seg = max(2, int(round(stroke_w * taper)))
            odraw.line([pts[s], pts[s + 1]], fill=(*INK_RGB, 245), width=w_seg)

        is_right_eye = (len(eyes) == 1) or (e_idx == 1)
        wing_dir = 1.0 if is_right_eye else -1.0
        end_pt = pts[-1] if is_right_eye else pts[0]
        odraw.line(
            [end_pt, (end_pt[0] + wing_dir * ew * 0.06, end_pt[1] - eh * 0.06)],
            fill=(*INK_RGB, 220),
            width=max(1, stroke_w - 1),
        )

        crease_pts = [(p[0], p[1] - eh * 0.28) for p in pts[4:-4]]
        if len(crease_pts) >= 2:
            odraw.line(crease_pts, fill=(148, 102, 92, 125), width=max(1, stroke_w // 3))

        ov_arr = np.array(overlay, dtype=np.float32)
        oa = (ov_arr[:, :, 3:4] / 255.0) * (inside[:, :, None].astype(np.float32))
        rgb = np.clip(rgb.astype(np.float32) * (1.0 - oa) + ov_arr[:, :, :3] * oa, 0, 255).astype(np.uint8)

    out_arr = np.dstack([rgb, alpha])
    Image.fromarray(out_arr, "RGBA").save(dst_path)


def composite_mouth(
    base_pil: Image.Image,
    mouth_pil: Image.Image,
    anchor: dict,
    blink_pil: Optional[Image.Image] = None,
) -> Image.Image:
    """Composite a 256x192 mouth sprite onto a sprite using the exact 31.25% upper-lip anchor."""
    canvas = (blink_pil if blink_pil is not None else base_pil).copy()
    W, H = canvas.size
    mw_px = anchor["widthRatio"] * W
    mh_px = mw_px * (mouth_pil.height / float(mouth_pil.width))
    mouth_scaled = mouth_pil.resize(
        (max(4, int(round(mw_px))), max(4, int(round(mh_px)))),
        Image.Resampling.LANCZOS,
    )
    rot_deg = float(anchor.get("rotateDeg", 0.0))
    if abs(rot_deg) > 0.15:
        mouth_scaled = mouth_scaled.rotate(-rot_deg, resample=Image.Resampling.BICUBIC, expand=True)

    cx = anchor["x"] * W
    cy = anchor["y"] * H
    dy_lip = (0.3125 - 0.5) * mh_px
    ang = math.radians(rot_deg)
    center_x = cx - dy_lip * math.sin(ang)
    center_y = cy - dy_lip * math.cos(ang)
    paste_x = int(round(center_x - mouth_scaled.width * 0.5))
    paste_y = int(round(center_y - mouth_scaled.height * 0.5))
    canvas.alpha_composite(mouth_scaled, (paste_x, paste_y))
    return canvas


def update_manifest() -> dict:
    """Update assets/ip/ip_manifest.json cleanly while preserving all existing fields."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest["$schema_version"] = "2.1"

    manifest["mouths"] = {
        "aspect": [MOUTH_W, MOUTH_H],
        "upperLipAnchorY": 0.3125,
        "states": {
            "closed": "assets/ip/mouths/mouth_closed.png",
            "small": "assets/ip/mouths/mouth_small.png",
            "open": "assets/ip/mouths/mouth_open.png",
            "wide_o": "assets/ip/mouths/mouth_wide_o.png",
        },
    }

    pip_section = manifest["forms"]["pip_badge"]
    pip_anchors: Dict[str, dict] = {}
    for expr_name, spec in PIP_RIG_SPECS.items():
        pip_anchors[expr_name] = {
            "path": f"assets/ip/pip_badge/{expr_name}_avatar.png",
            "blinkPath": f"assets/ip/pip_badge/{expr_name}_avatar_blink.png",
            "mouthAnchor": spec["mouthAnchor"],
        }
    pip_section["rigSpecs"] = pip_anchors

    actor_section = manifest["forms"]["2d_interactive"]
    actor_anchors: Dict[str, dict] = {}
    for sprite_key, spec in ACTOR_RIG_SPECS.items():
        actor_anchors[sprite_key] = {
            "path": f"assets/ip/2d_actor/{sprite_key}.png",
            "blinkPath": f"assets/ip/2d_actor/{sprite_key}_blink.png",
            "mouthAnchor": spec["mouthAnchor"],
        }
    actor_section["rigSpecs"] = actor_anchors

    for pose_key, pose_obj in actor_section.get("interactivePoses", {}).items():
        if pose_key in ACTOR_RIG_SPECS:
            pose_obj["blinkPath"] = f"assets/ip/2d_actor/{pose_key}_blink.png"
            pose_obj["mouthAnchor"] = ACTOR_RIG_SPECS[pose_key]["mouthAnchor"]

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def _load_font(size: int = 16):
    for p in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_qa_contact_sheet(out_path: Path) -> None:
    """
    Generate a zoomed-in visual QA sheet comparing:
      col 1: original
      col 2: *_blink.png
      col 3: mouth_small
      col 4: mouth_open
      col 5: mouth_wide_o
    for ALL 8 pip_badge sprites AND ALL 9 speaking 2d_actor sprites!
    """
    mouths = {
        k: Image.open(MOUTHS_DIR / f"mouth_{k}.png").convert("RGBA")
        for k in ("closed", "small", "open", "wide_o")
    }

    rows: List[Tuple[str, Path, Path, dict, Tuple[float, float, float, float]]] = []
    for expr_name, spec in PIP_RIG_SPECS.items():
        rows.append((
            f"pip/{expr_name}",
            PIP_DIR / f"{expr_name}_avatar.png",
            PIP_DIR / f"{expr_name}_avatar_blink.png",
            spec["mouthAnchor"],
            (0.12, 0.25, 0.88, 0.95),
        ))

    actor_crops = {
        "front": (0.14, 0.05, 0.78, 0.30),
        "acc_headphones": (0.12, 0.12, 0.76, 0.43),
        "acc_glasses_coffee": (0.14, 0.12, 0.76, 0.43),
        "acc_hoodie": (0.12, 0.12, 0.76, 0.44),
        "acc_lanyard_tablet": (0.12, 0.12, 0.76, 0.44),
        "act_card_toss": (0.14, 0.10, 0.56, 0.36),
        "act_drag_pull": (0.12, 0.10, 0.48, 0.36),
        "act_magnifier": (0.18, 0.20, 0.68, 0.50),
        "act_window_peek": (0.28, 0.28, 0.72, 0.94),
    }
    for sprite_key, spec in ACTOR_RIG_SPECS.items():
        rows.append((
            f"2d/{sprite_key}",
            ACTOR_DIR / f"{sprite_key}.png",
            ACTOR_DIR / f"{sprite_key}_blink.png",
            spec["mouthAnchor"],
            actor_crops[sprite_key],
        ))

    cell_w, cell_h = 220, 210
    label_w = 210
    header_h = 44
    cols = ["Original", "Blink", "mouth_small", "mouth_open", "mouth_wide_o"]
    sheet_w = label_w + len(cols) * cell_w
    sheet_h = header_h + len(rows) * cell_h
    sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    font = _load_font(15)

    for ci, cname in enumerate(cols):
        draw.text((label_w + ci * cell_w + 55, 13), cname, fill=(242, 81, 20), font=font)

    for ri, (title, base_p, blink_p, anchor, crop_norm) in enumerate(rows):
        ry = header_h + ri * cell_h
        draw.line([(0, ry), (sheet_w, ry)], fill=(50, 50, 56), width=1)
        draw.text((12, ry + cell_h // 2 - 10), title, fill=(238, 236, 230), font=font)

        base_im = Image.open(base_p).convert("RGBA")
        blink_im = Image.open(blink_p).convert("RGBA")
        variants = [
            base_im,
            blink_im,
            composite_mouth(base_im, mouths["small"], anchor),
            composite_mouth(base_im, mouths["open"], anchor),
            composite_mouth(base_im, mouths["wide_o"], anchor),
        ]

        W, H = base_im.size
        cx0 = int(crop_norm[0] * W)
        cy0 = int(crop_norm[1] * H)
        cx1 = int(crop_norm[2] * W)
        cy1 = int(crop_norm[3] * H)

        for ci, var_im in enumerate(variants):
            crop = var_im.crop((cx0, cy0, cx1, cy1))
            s = min((cell_w - 14) / crop.width, (cell_h - 14) / crop.height)
            rw, rh = max(1, int(crop.width * s)), max(1, int(crop.height * s))
            resized = crop.resize((rw, rh), Image.Resampling.LANCZOS)
            bg = Image.new("RGBA", (rw, rh), (244, 240, 234, 255))
            bg.alpha_composite(resized)
            px = label_w + ci * cell_w + (cell_w - rw) // 2
            py = ry + (cell_h - rh) // 2
            sheet.paste(bg.convert("RGB"), (px, py))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    print(f"[qa] Wrote contact sheet {out_path} ({sheet_w}x{sheet_h}, {len(rows)} rows)")


def build_all(qa_sheet: Optional[Path] = None) -> None:
    mouth_paths = generate_mouth_sprites(MOUTHS_DIR)
    print(f"[mouths] Generated {len(mouth_paths)} mouth sprites in {MOUTHS_DIR}")

    pip_count = 0
    for expr_name, spec in PIP_RIG_SPECS.items():
        src = PIP_DIR / f"{expr_name}_avatar.png"
        dst = PIP_DIR / f"{expr_name}_avatar_blink.png"
        paint_blink_sprite(src, dst, spec)
        pip_count += 1
    print(f"[blink] Generated {pip_count} pip_badge *_blink.png sprites")

    actor_count = 0
    for sprite_key, spec in ACTOR_RIG_SPECS.items():
        src = ACTOR_DIR / f"{sprite_key}.png"
        dst = ACTOR_DIR / f"{sprite_key}_blink.png"
        paint_blink_sprite(src, dst, spec)
        actor_count += 1
    print(f"[blink] Generated {actor_count} 2d_actor *_blink.png sprites")

    update_manifest()
    print(f"[manifest] Updated {MANIFEST_PATH}")

    if qa_sheet is not None:
        build_qa_contact_sheet(qa_sheet)


def run_self_test() -> int:
    errors: List[str] = []

    for name in MOUTH_NAMES:
        p = MOUTHS_DIR / f"{name}.png"
        if not p.is_file():
            errors.append(f"Missing mouth sprite: {p}")
            continue
        with Image.open(p) as im:
            if im.size != (MOUTH_W, MOUTH_H) or im.mode != "RGBA":
                errors.append(f"{p.name} expected {(MOUTH_W, MOUTH_H)} RGBA, got {im.size} {im.mode}")
            a = np.array(im.getchannel("A"))
            if int(a.max()) < 250 or int(a.min()) > 0:
                errors.append(f"{p.name} alpha range invalid: {a.min()}..{a.max()}")

    for expr_name in PIP_RIG_SPECS:
        src = PIP_DIR / f"{expr_name}_avatar.png"
        blk = PIP_DIR / f"{expr_name}_avatar_blink.png"
        if not blk.is_file():
            errors.append(f"Missing pip blink sprite: {blk}")
            continue
        with Image.open(src) as im_s, Image.open(blk) as im_b:
            if im_s.size != im_b.size or im_b.mode != "RGBA":
                errors.append(f"{blk.name} size/mode mismatch: {im_b.size} {im_b.mode} vs {im_s.size}")

    for sprite_key in ACTOR_RIG_SPECS:
        src = ACTOR_DIR / f"{sprite_key}.png"
        blk = ACTOR_DIR / f"{sprite_key}_blink.png"
        if not blk.is_file():
            errors.append(f"Missing 2d_actor blink sprite: {blk}")
            continue
        with Image.open(src) as im_s, Image.open(blk) as im_b:
            if im_s.size != im_b.size or im_b.mode != "RGBA":
                errors.append(f"{blk.name} size/mode mismatch: {im_b.size} {im_b.mode} vs {im_s.size}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if "mouths" not in manifest or len(manifest["mouths"].get("states", {})) != 4:
        errors.append("ip_manifest.json missing 4 mouth states")
    pip_specs = manifest.get("forms", {}).get("pip_badge", {}).get("rigSpecs", {})
    for expr_name in PIP_RIG_SPECS:
        entry = pip_specs.get(expr_name, {})
        if not entry.get("blinkPath") or not entry.get("mouthAnchor"):
            errors.append(f"ip_manifest.json pip_badge.rigSpecs.{expr_name} incomplete")
    actor_specs = manifest.get("forms", {}).get("2d_interactive", {}).get("rigSpecs", {})
    for sprite_key in ACTOR_RIG_SPECS:
        entry = actor_specs.get(sprite_key, {})
        if not entry.get("blinkPath") or not entry.get("mouthAnchor"):
            errors.append(f"ip_manifest.json 2d_interactive.rigSpecs.{sprite_key} incomplete")

    if errors:
        for e in errors:
            print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    print(
        f"[PASS] build_ip_lipsync_rig.py self-test: 4 mouths (256x192 RGBA) + "
        f"{len(PIP_RIG_SPECS)} pip_badge *_blink.png + {len(ACTOR_RIG_SPECS)} 2d_actor *_blink.png + "
        f"ip_manifest.json verified."
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build & calibrate White Hair Boy lip-sync + blink rig.")
    parser.add_argument("--build", action="store_true", help="Generate mouths, blink PNGs, and update manifest")
    parser.add_argument("--qa-sheet", default="", help="Optional path to save visual QA contact sheet PNG")
    parser.add_argument("--self-test", action="store_true", help="Validate all generated rig assets & manifest")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.build:
        qa_path = Path(args.qa_sheet) if args.qa_sheet else None
        build_all(qa_sheet=qa_path)
    if args.self_test:
        sys.exit(run_self_test())
    if not args.build and not args.self_test:
        print("Pass --build and/or --self-test", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()

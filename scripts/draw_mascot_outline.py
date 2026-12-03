#!/usr/bin/env python3
"""
procedural-orange-cinema-v2 — Python Procedural Outline Twin Renderer ("白发团子 · 一体轮廓弹性体")

Pure Python (Pillow + NumPy, zero browser required) twin of `engine/head_hand_rig.js`:
  - Renders at 4x supersampling + LANCZOS downscale for print-grade anti-aliased editorial inkwork
  - Deterministic `sketch_polyline(...)` sine-harmonic hand-wobbled sepia-ink contours (#2A1E1A)
  - Single cohesive White Hair Boy chibi dumpling silhouette (no severed neck, no stickman shirt torso)
  - Reusable API: `render_mascot_rgba(...) -> PIL.Image.Image`
  - CLI `--self-test` generating a 6-panel daylight paper (#EFECE5) visual showcase

Usage:
  python3 scripts/draw_mascot_outline.py --out /tmp/mascot.png --expression deadpan --mouth open --prop pencil
  python3 scripts/draw_mascot_outline.py --self-test --out-sheet /tmp/mascot_outline_selftest.png
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Iterable, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Shared Editorial Color Palette (matched 1:1 with engine/head_hand_rig.js)
INK = (42, 30, 26, 255)             # #2A1E1A
INK_SOFT = (110, 85, 77, 170)       # #6E554D
SKIN = (246, 226, 216, 255)         # #F6E2D8
SKIN_SHADE = (228, 195, 180, 140)   # #E4C3B4
EAR_SHADE = (185, 133, 123, 255)    # #B9857B
HAIR_LIGHT = (242, 240, 235, 255)   # #F2F0EB
HAIR_SHADE = (224, 220, 211, 255)   # #E0DCD3
EYE_BLUE = (121, 176, 223, 255)     # #79B0DF
EYE_BLUE_DARK = (82, 135, 186, 255) # #5287BA
TIRED_BAG = (200, 165, 160, 255)    # #C8A5A0
BROW_TAUPE = (139, 124, 115, 255)   # #8B7C73
BLUSH = (236, 139, 126, 194)        # #EC8B7E
BLUSH_HATCH = (181, 78, 64, 185)    # #B54E40
MOUTH_DARK = (140, 53, 56, 255)     # #8C3538
TONGUE_PINK = (230, 140, 134, 255)  # #E68C86
COLLAR_BLACK = (26, 24, 22, 255)    # #1A1816
TEE_WHITE = (247, 246, 243, 255)    # #F7F6F3
SHOE_DARK = (37, 33, 31, 255)       # #25211F
BLAZE_ORANGE = (242, 81, 20, 255)   # #F25114
PAPER_BG = (239, 236, 229, 255)     # #EFECE5
SCLERA_WHITE = (250, 248, 246, 255) # #FAF8F6

SKILL_ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = SKILL_ROOT / "assets" / "fonts"

Pt = Tuple[float, float]


def _lerp_pt(a: Pt, b: Pt, t: float) -> Pt:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _eval_quad(p0: Pt, p1: Pt, p2: Pt, t: float) -> Pt:
    mt = 1.0 - t
    return (
        mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0],
        mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1],
    )


def _eval_cubic(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: float) -> Pt:
    mt = 1.0 - t
    mt2 = mt * mt
    t2 = t * t
    return (
        mt2 * mt * p0[0] + 3.0 * mt2 * t * p1[0] + 3.0 * mt * t2 * p2[0] + t2 * t * p3[0],
        mt2 * mt * p0[1] + 3.0 * mt2 * t * p1[1] + 3.0 * mt * t2 * p2[1] + t2 * t * p3[1],
    )


def sketch_polyline(
    points: Sequence[Pt],
    seed: float = 1.0,
    amp: float = 0.65,
    step: float = 4.2,
    closed: bool = False,
    taper_ends: bool = True,
) -> list[Pt]:
    """Perturb a polyline deterministically with smooth sine harmonics along its normal."""
    if len(points) < 2:
        return list(points)

    dense: list[Pt] = [points[0]]
    for i in range(1, len(points)):
        a = points[i - 1]
        b = points[i]
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, math.ceil(dist / max(1.5, step)))
        for k in range(1, n + 1):
            dense.append(_lerp_pt(a, b, k / n))

    if closed and len(dense) > 2:
        if math.hypot(dense[0][0] - dense[-1][0], dense[0][1] - dense[-1][1]) < 0.8:
            dense.pop()

    m = len(dense)
    if m < 3 or amp <= 0:
        return dense

    arc = [0.0] * m
    for i in range(1, m):
        arc[i] = arc[i - 1] + math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1])

    out: list[Pt] = []
    for i in range(m):
        prev_p = dense[(i - 1 + m) % m]
        next_p = dense[(i + 1) % m]
        if not closed and i == 0:
            tx = dense[1][0] - dense[0][0]
            ty = dense[1][1] - dense[0][1]
        elif not closed and i == m - 1:
            tx = dense[m - 1][0] - dense[m - 2][0]
            ty = dense[m - 1][1] - dense[m - 2][1]
        else:
            tx = next_p[0] - prev_p[0]
            ty = next_p[1] - prev_p[1]

        t_len = math.hypot(tx, ty) or 1.0
        nx = -ty / t_len
        ny = tx / t_len

        u = i / max(1, m - 1)
        taper = math.sqrt(max(0.0, math.sin(math.pi * u))) if (not closed and taper_ends) else 1.0
        s = arc[i]
        wave = (
            0.62 * math.sin(s * 0.21 + seed * 2.17)
            + 0.38 * math.sin(s * 0.47 + seed * 5.31 + 1.08)
        )
        off = amp * taper * wave
        out.append((dense[i][0] + nx * off, dense[i][1] + ny * off))
    return out


def _sample_segments(
    start: Pt,
    segments: Sequence[tuple],
    seed: float = 1.0,
    amp: float = 0.62,
    step: float = 4.2,
    closed: bool = False,
    preserve_corners: bool = False,
) -> list[Pt]:
    cur = start
    if preserve_corners:
        pts: list[Pt] = []
        for idx, seg in enumerate(segments):
            kind = seg[0]
            seg_pts: list[Pt] = [cur]
            if kind == "L":
                seg_pts.append(seg[1])
                cur = seg[1]
            elif kind == "Q":
                for k in range(1, 11):
                    seg_pts.append(_eval_quad(cur, seg[1], seg[2], k / 10.0))
                cur = seg[2]
            elif kind == "C":
                for k in range(1, 15):
                    seg_pts.append(_eval_cubic(cur, seg[1], seg[2], seg[3], k / 14.0))
                cur = seg[3]
            wobbled = sketch_polyline(seg_pts, seed=seed + idx * 1.37, amp=amp, step=step, closed=False, taper_ends=True)
            pts.extend(wobbled if idx == 0 else wobbled[1:])
        return pts

    all_pts: list[Pt] = [cur]
    for seg in segments:
        kind = seg[0]
        if kind == "L":
            all_pts.append(seg[1])
            cur = seg[1]
        elif kind == "Q":
            for k in range(1, 11):
                all_pts.append(_eval_quad(cur, seg[1], seg[2], k / 10.0))
            cur = seg[2]
        elif kind == "C":
            for k in range(1, 15):
                all_pts.append(_eval_cubic(cur, seg[1], seg[2], seg[3], k / 14.0))
            cur = seg[3]
    return sketch_polyline(all_pts, seed=seed, amp=amp, step=step, closed=closed, taper_ends=not closed)


def _ellipse_pts(cx: float, cy: float, rx: float, ry: float, seed: float = 1.0, amp: float = 0.40, count: int = 28) -> list[Pt]:
    pts = [(cx + math.cos(2 * math.pi * i / count) * rx, cy + math.sin(2 * math.pi * i / count) * ry) for i in range(count)]
    return sketch_polyline(pts, seed=seed, amp=amp, step=4.0, closed=True)


def _solve_elastic_arm_ik(
    shoulder: Pt,
    target: Pt,
    max_natural_reach: float = 135.0,
    side_sign: float = 1.0,
    scale: float = 1.0,
) -> tuple[Pt, Pt, Pt, float]:
    dx = target[0] - shoulder[0]
    dy = target[1] - shoulder[1]
    dist = math.hypot(dx, dy)
    safe_dist = max(1e-3, dist)
    ux = dx / safe_dist
    uy = dy / safe_dist

    nx = -uy * side_sign
    ny = ux * side_sign
    if ny < 0.25 and abs(ux) > 0.35:
        nx = side_sign * 0.24
        ny = 0.95

    slack = max(0.0, max_natural_reach * max_natural_reach - dist * dist)
    bend = (
        max(15.0 * scale, min(68.0 * scale, 0.46 * math.sqrt(slack)))
        if dist < max_natural_reach
        else max(8.0 * scale, 22.0 * scale * (max_natural_reach / safe_dist))
    )
    mid = ((shoulder[0] + target[0]) * 0.5, (shoulder[1] + target[1]) * 0.5)
    ctrl = (mid[0] + nx * bend, mid[1] + ny * bend)
    angle_deg = math.degrees(math.atan2(target[1] - ctrl[1], target[0] - ctrl[0]))
    return shoulder, ctrl, target, angle_deg


class Canvas2D:
    """High-DPI 4x supersampled vector-style canvas mapped from local mascot space."""

    def __init__(self, width_px: int, height_px: int, origin: Pt, scale: float, ss: int = 4):
        self.ss = ss
        self.w = width_px * ss
        self.h = height_px * ss
        self.ox = origin[0] * ss
        self.oy = origin[1] * ss
        self.scale = scale * ss
        self.img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def map_pt(self, p: Pt) -> Pt:
        return (self.ox + p[0] * self.scale, self.oy + p[1] * self.scale)

    def map_pts(self, pts: Iterable[Pt]) -> list[Pt]:
        return [self.map_pt(p) for p in pts]

    def stroke_pts(self, pts: Sequence[Pt], color: tuple, width: float, closed: bool = False):
        if len(pts) < 2:
            return
        mpts = self.map_pts(pts)
        if closed:
            mpts = mpts + [mpts[0]]
        w_px = max(1, int(round(width * self.scale)))
        self.draw.line(mpts, fill=color, width=w_px, joint="curve")
        r = w_px * 0.5
        if not closed and r >= 0.8:
            for ep in (mpts[0], mpts[-1]):
                self.draw.ellipse((ep[0] - r, ep[1] - r, ep[0] + r, ep[1] + r), fill=color)

    def fill_poly(self, pts: Sequence[Pt], fill: tuple, stroke: tuple | None = None, width: float = 3.0):
        if len(pts) < 3:
            return
        mpts = self.map_pts(pts)
        self.draw.polygon(mpts, fill=fill)
        if stroke is not None:
            self.stroke_pts(pts, stroke, width, closed=True)

    def circle(self, cx: float, cy: float, r: float, fill: tuple | None = None, stroke: tuple | None = None, width: float = 2.5):
        p0 = self.map_pt((cx - r, cy - r))
        p1 = self.map_pt((cx + r, cy + r))
        if fill is not None:
            self.draw.ellipse((p0[0], p0[1], p1[0], p1[1]), fill=fill)
        if stroke is not None:
            w_px = max(1, int(round(width * self.scale)))
            self.draw.ellipse((p0[0], p0[1], p1[0], p1[1]), outline=stroke, width=w_px)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, fill: tuple | None = None, stroke: tuple | None = None, width: float = 2.5):
        p0 = self.map_pt((cx - rx, cy - ry))
        p1 = self.map_pt((cx + rx, cy + ry))
        if fill is not None:
            self.draw.ellipse((p0[0], p0[1], p1[0], p1[1]), fill=fill)
        if stroke is not None:
            w_px = max(1, int(round(width * self.scale)))
            self.draw.ellipse((p0[0], p0[1], p1[0], p1[1]), outline=stroke, width=w_px)

    def draw_clipped(self, clip_pts: Sequence[Pt], render_fn):
        """Render sub-shapes clipped strictly inside `clip_pts` polygon."""
        mask = Image.new("L", (self.w, self.h), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.polygon(self.map_pts(clip_pts), fill=255)

        sub = Canvas2D(self.w // self.ss, self.h // self.ss, (self.ox / self.ss, self.oy / self.ss), self.scale / self.ss, ss=self.ss)
        render_fn(sub)
        masked_sub = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        masked_sub.paste(sub.img, (0, 0), mask)
        self.img = Image.alpha_composite(self.img, masked_sub)
        self.draw = ImageDraw.Draw(self.img, "RGBA")


def _rot_pt(p: Pt, deg: float, origin: Pt = (0.0, 0.0)) -> Pt:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = p[0] - origin[0], p[1] - origin[1]
    return (origin[0] + dx * c - dy * s, origin[1] + dx * s + dy * c)


def _xform_pts(pts: Sequence[Pt], offset: Pt = (0.0, 0.0), deg: float = 0.0, scale: float = 1.0) -> list[Pt]:
    out = []
    for p in pts:
        sp = (p[0] * scale, p[1] * scale)
        rp = _rot_pt(sp, deg) if deg else sp
        out.append((rp[0] + offset[0], rp[1] + offset[1]))
    return out


def _draw_hand(c: Canvas2D, target: Pt, mode: str, angle_deg: float, seed: float):
    hs = 0.88
    if mode == "point":
        pts = _sample_segments(
            (-6, -6),
            [
                ("C", (-1, -9), (7, -7), (17, -3.5)),
                ("C", (20, -2.5), (20, 2), (15, 2.5)),
                ("L", (6, 3.5)),
                ("C", (8, 9), (2.5, 11.5), (-3.5, 9)),
                ("C", (-10, 7), (-11, -1.5), (-6, -6)),
            ],
            seed=seed + 60,
            amp=0.30,
            closed=True,
        )
    elif mode in ("grip", "fist"):
        pts = _ellipse_pts(1.5, 0, 8.6, 7.6, seed=seed + 61, amp=0.30)
    elif mode == "wave":
        pts = _sample_segments(
            (-6, 4.5),
            [
                ("C", (-9, -1.5), (-6, -11), (-1.5, -12)),
                ("C", (1, -13), (2.5, -6.5), (2.5, -6.5)),
                ("C", (4.5, -14), (9, -14), (9.5, -5.5)),
                ("C", (12, -12), (15.5, -9), (13.5, -2)),
                ("C", (16.5, -5.5), (18, -1.5), (14, 3.5)),
                ("C", (10, 9), (-1.5, 10), (-6, 4.5)),
            ],
            seed=seed + 62,
            amp=0.28,
            closed=True,
        )
    else:
        pts = _sample_segments(
            (-7, -3.5),
            [
                ("C", (-5, -9), (1, -10), (6.5, -7)),
                ("L", (14, -8)),
                ("C", (16.5, -8), (16.5, -3.5), (12, -2.5)),
                ("L", (15.5, 0)),
                ("C", (17.5, 2), (15.5, 5.5), (11, 4)),
                ("C", (12.5, 7), (10, 9), (5.5, 6.8)),
                ("C", (0, 9.5), (-7, 7), (-7, -3.5)),
            ],
            seed=seed + 63,
            amp=0.28,
            closed=True,
        )

    c.fill_poly(_xform_pts(pts, offset=target, deg=angle_deg, scale=hs), fill=SKIN, stroke=INK, width=2.9)
    if mode in ("grip", "fist"):
        crease = _sample_segments((-2, -3.5), [("Q", (3.5, -1), (1.5, 4))], seed=seed + 64, amp=0.18)
        c.stroke_pts(_xform_pts(crease, offset=target, deg=angle_deg, scale=hs), INK, width=2.0)


def _draw_prop(c: Canvas2D, target: Pt, prop: str, angle_deg: float, seed: float):
    if not prop or prop == "none":
        return

    if prop == "umbrella":
        deg = -18.0
        shaft = _sample_segments((0, 12), [("L", (0, -84)), ("C", (0, -93), (-11, -93), (-11, -84))], seed=seed + 90, amp=0.40)
        canopy = _sample_segments(
            (-64, -52),
            [
                ("Q", (0, -114), (64, -52)),
                ("Q", (42, -59), (21, -50)),
                ("Q", (0, -60), (-21, -50)),
                ("Q", (-42, -59), (-64, -52)),
            ],
            seed=seed + 91,
            amp=0.50,
            closed=True,
        )
        c.stroke_pts(_xform_pts(shaft, target, deg), INK, width=4.2)
        c.fill_poly(_xform_pts(canopy, target, deg), fill=BLAZE_ORANGE, stroke=INK, width=3.6)
        c.stroke_pts(_xform_pts([(0, -86), (-21, -50)], target, deg), INK, width=2.2)
        c.stroke_pts(_xform_pts([(0, -86), (21, -50)], target, deg), INK, width=2.2)
        tip = _xform_pts([(0, -91)], target, deg)[0]
        c.circle(tip[0], tip[1], 3.8, fill=COLLAR_BLACK)

    elif prop == "pencil":
        deg = angle_deg * 0.45 + 14.0
        eraser = _xform_pts([(-22, -6), (-12, -6), (-12, 6.5), (-22, 6.5)], target, deg)
        body = _sample_segments((-14, -6), [("L", (68, -6)), ("L", (68, 6.5)), ("L", (-14, 6.5))], seed=seed + 96, amp=0.32, closed=True, preserve_corners=True)
        cone = _xform_pts([(68, -6), (88, 0.2), (68, 6.5)], target, deg)
        lead = _xform_pts([(80, -2.2), (88, 0.2), (80, 2.6)], target, deg)
        c.fill_poly(eraser, fill=(232, 162, 152, 255), stroke=INK, width=2.6)
        c.fill_poly(_xform_pts(body, target, deg), fill=BLAZE_ORANGE, stroke=INK, width=2.8)
        c.fill_poly(cone, fill=(242, 222, 196, 255), stroke=INK, width=2.6)
        c.fill_poly(lead, fill=INK)

    elif prop == "paintbrush":
        deg = angle_deg * 0.45 + 10.0
        shaft = _sample_segments((-14, -4.2), [("L", (52, -4.2)), ("L", (52, 4.2)), ("L", (-14, 4.2))], seed=seed + 99, amp=0.30, closed=True, preserve_corners=True)
        ferrule = _xform_pts([(52, -5), (64, -5), (64, 5), (52, 5)], target, deg)
        bristles = _sample_segments(
            (64, -5.2),
            [("C", (76, -8), (86, -2), (90, 0)), ("C", (86, 5), (74, 8), (64, 5.2))],
            seed=seed + 100,
            amp=0.32,
            closed=True,
        )
        c.fill_poly(_xform_pts(shaft, target, deg), fill=(201, 141, 89, 255), stroke=INK, width=2.7)
        c.fill_poly(ferrule, fill=HAIR_SHADE, stroke=INK, width=2.5)
        c.fill_poly(_xform_pts(bristles, target, deg), fill=BLAZE_ORANGE, stroke=INK, width=2.7)

    elif prop == "flag":
        deg = 8.0
        pole = sketch_polyline([(0, 18), (0, -96)], seed=seed + 97, amp=0.42)
        pennant = _sample_segments((0, -94), [("Q", (26, -88), (56, -78)), ("Q", (26, -68), (0, -60))], seed=seed + 98, amp=0.42, closed=True)
        c.fill_poly(_xform_pts(pennant, target, deg), fill=BLAZE_ORANGE, stroke=INK, width=3.0)
        c.stroke_pts(_xform_pts(pole, target, deg), INK, width=5.6)
        c.stroke_pts(_xform_pts(pole, target, deg), (229, 224, 214, 255), width=2.4)
        finial = _xform_pts([(0, -98)], target, deg)[0]
        c.circle(finial[0], finial[1], 4.2, fill=BLAZE_ORANGE, stroke=INK, width=2.4)

    elif prop == "magnifier":
        deg = -18.0
        off = (target[0] + 14.0, target[1] - 14.0)
        handle = sketch_polyline([(0, 0), (0, 34)], seed=seed + 95, amp=0.38)
        rim = _ellipse_pts(0, -24, 24, 24, seed=seed + 94, amp=0.44)
        glare = _sample_segments((-12, -32), [("Q", (-4, -40), (8, -36))], seed=seed + 95.5, amp=0.2)
        c.stroke_pts(_xform_pts(handle, off, deg), BLAZE_ORANGE, width=7.8)
        c.stroke_pts(_xform_pts(handle, off, deg), (42, 30, 26, 110), width=2.2)
        c.fill_poly(_xform_pts(rim, off, deg), fill=(182, 224, 248, 96), stroke=INK, width=4.8)
        c.stroke_pts(_xform_pts(glare, off, deg), (255, 255, 255, 225), width=3.0)

    elif prop == "pointer":
        deg = angle_deg * 0.55 - 10.0
        rod = sketch_polyline([(-10, 0), (126, -26)], seed=seed + 93, amp=0.45)
        handle = sketch_polyline([(-12, 0), (14, -5.2)], seed=seed + 93.5, amp=0.25)
        c.stroke_pts(_xform_pts(rod, target, deg), INK, width=6.8)
        c.stroke_pts(_xform_pts(rod, target, deg), (229, 224, 214, 255), width=3.4)
        c.stroke_pts(_xform_pts(handle, target, deg), BLAZE_ORANGE, width=5.6)
        tip = _xform_pts([(128, -26.5)], target, deg)[0]
        c.circle(tip[0], tip[1], 7.5, fill=BLAZE_ORANGE, stroke=INK, width=2.6)

    elif prop == "card":
        deg = -10.0
        off = (target[0] + 8.0, target[1] - 26.0)
        card = _sample_segments((-28, -34), [("L", (36, -34)), ("L", (36, 12)), ("L", (-28, 12))], seed=seed + 92, amp=0.42, closed=True, preserve_corners=True)
        bar = [(-22, -27), (30, -27), (30, -17), (-22, -17)]
        c.fill_poly(_xform_pts(card, off, deg), fill=(250, 248, 244, 255), stroke=INK, width=3.2)
        c.fill_poly(_xform_pts(bar, off, deg), fill=BLAZE_ORANGE)
        c.stroke_pts(_xform_pts([(-22, -8), (20, -8)], off, deg), INK, width=2.6)
        c.stroke_pts(_xform_pts([(-22, 1), (10, 1)], off, deg), (140, 131, 121, 255), width=2.4)

    elif prop == "medal":
        off = (target[0] + 6.0, target[1] + 12.0)
        ribbon = _xform_pts([(-12, -20), (0, 0), (12, -20)], off, 0.0)
        disc = _ellipse_pts(0, 14, 16.5, 16.5, seed=seed + 101, amp=0.35)
        c.fill_poly(ribbon, fill=BLAZE_ORANGE, stroke=INK, width=2.8)
        c.fill_poly(_xform_pts(disc, off, 0.0), fill=(246, 184, 78, 255), stroke=INK, width=3.0)
        c.circle(off[0], off[1] + 14, 9.5, fill=BLAZE_ORANGE, stroke=INK, width=2.0)


def _draw_headgear(c: Canvas2D, hat: str, body_offset: Pt, body_scale: float, seed: float):
    if not hat or hat == "none":
        return

    def xf(pts: Sequence[Pt], extra_deg: float = 0.0, extra_off: Pt = (0.0, 0.0)) -> list[Pt]:
        loc = _xform_pts(pts, offset=extra_off, deg=extra_deg)
        return [(body_offset[0] + p[0] * body_scale, body_offset[1] + p[1] * body_scale) for p in loc]

    if hat == "glasses":
        l_lens = _ellipse_pts(-21.5, -3.0, 13.5, 13.5, seed=seed + 80, amp=0.35)
        r_lens = _ellipse_pts(21.5, -3.0, 13.5, 13.5, seed=seed + 81, amp=0.35)
        bridge = _sample_segments((-8.0, -4.0), [("Q", (0, -6.0), (8.0, -4.0))], seed=seed + 82, amp=0.24)
        c.fill_poly(xf(l_lens), fill=(255, 255, 255, 36), stroke=INK, width=2.3 * body_scale)
        c.fill_poly(xf(r_lens), fill=(255, 255, 255, 36), stroke=INK, width=2.3 * body_scale)
        c.stroke_pts(xf(bridge), INK, width=2.2 * body_scale)
        c.stroke_pts(xf([(-35.0, -3.5), (-46.5, -6.5)]), INK, width=2.1 * body_scale)
        c.stroke_pts(xf([(35.0, -3.5), (46.5, -6.5)]), INK, width=2.1 * body_scale)

    elif hat == "headphones":
        band = _sample_segments(
            (-56, -8),
            [("C", (-60, -70), (-34, -90), (0, -90)), ("C", (34, -90), (60, -70), (56, -8))],
            seed=seed + 83,
            amp=0.42,
        )
        l_cup = _sample_segments(
            (-64, -14),
            [("Q", (-54, -16), (-52, -8)), ("L", (-52, 16)), ("Q", (-54, 24), (-64, 22)), ("Q", (-73, 18), (-73, 4)), ("Q", (-73, -10), (-64, -14))],
            seed=seed + 84,
            amp=0.38,
            closed=True,
        )
        r_cup = _sample_segments(
            (64, -14),
            [("Q", (73, -10), (73, 4)), ("Q", (73, 18), (64, 22)), ("Q", (54, 24), (52, 16)), ("L", (52, -8)), ("Q", (54, -16), (64, -14))],
            seed=seed + 85,
            amp=0.38,
            closed=True,
        )
        c.stroke_pts(xf(band), INK, width=9.5 * body_scale)
        c.stroke_pts(xf(band), (45, 42, 41, 255), width=5.0 * body_scale)
        c.fill_poly(xf(l_cup), fill=(36, 33, 32, 255), stroke=INK, width=3.0 * body_scale)
        c.fill_poly(xf(r_cup), fill=(36, 33, 32, 255), stroke=INK, width=3.0 * body_scale)
        l_ring = _ellipse_pts(-63, 4, 5.2, 10.2, seed=seed + 85.1, amp=0.15)
        r_ring = _ellipse_pts(63, 4, 5.2, 10.2, seed=seed + 85.2, amp=0.15)
        c.stroke_pts(xf(l_ring), BLAZE_ORANGE, width=2.8 * body_scale, closed=True)
        c.stroke_pts(xf(r_ring), BLAZE_ORANGE, width=2.8 * body_scale, closed=True)

    elif hat == "beret":
        beret = _sample_segments(
            (-28, -56),
            [("C", (-40, -76), (-14, -92), (12, -86)), ("C", (34, -82), (38, -64), (22, -56)), ("Q", (-2, -52), (-28, -56))],
            seed=seed + 86,
            amp=0.44,
            closed=True,
        )
        stem = _sample_segments((1, -86), [("Q", (3, -95), (7, -94))], seed=seed + 87, amp=0.28)
        band = _sample_segments((-24, -57), [("Q", (-2, -53), (20, -57))], seed=seed + 87.5, amp=0.2)
        c.stroke_pts(xf(stem, extra_deg=-14.0, extra_off=(-4, 0)), BLAZE_ORANGE, width=3.4 * body_scale)
        c.fill_poly(xf(beret, extra_deg=-14.0, extra_off=(-4, 0)), fill=(40, 36, 35, 255), stroke=INK, width=3.0 * body_scale)
        c.stroke_pts(xf(band, extra_deg=-14.0, extra_off=(-4, 0)), BLAZE_ORANGE, width=2.4 * body_scale)

    elif hat == "top_hat":
        body = _sample_segments(
            (-20, -64),
            [("L", (-22, -98)), ("Q", (0, -101), (22, -98)), ("L", (20, -64))],
            seed=seed + 88,
            amp=0.40,
            closed=True,
        )
        ribbon = [(-20.5, -72), (20.5, -72), (20.2, -65), (-20.2, -65)]
        brim = _sample_segments((-34, -63), [("Q", (0, -60), (34, -63))], seed=seed + 89, amp=0.36)
        c.fill_poly(xf(body, extra_deg=5.0, extra_off=(2, -2)), fill=(34, 32, 31, 255), stroke=INK, width=3.0 * body_scale)
        c.fill_poly(xf(ribbon, extra_deg=5.0, extra_off=(2, -2)), fill=BLAZE_ORANGE, stroke=INK, width=2.0 * body_scale)
        c.stroke_pts(xf(brim, extra_deg=5.0, extra_off=(2, -2)), INK, width=5.2 * body_scale)


def render_mascot_rgba(
    size: tuple[int, int] = (640, 640),
    expression: str = "deadpan",
    mouth: str = "closed",
    blink: bool = False,
    hat: str = "none",
    prop: str = "none",
    right_hand_rel: Pt | None = None,
    left_hand_rel: Pt | None = None,
    gaze: Pt = (0.0, 0.0),
    walk_phase: float = 0.0,
    boil_seed: int = 0,
    background: tuple[int, int, int, int] | None = None,
) -> Image.Image:
    """
    Render the unified ink-outline White Hair Boy chibi mascot ("白发团子") to an RGBA Pillow image.
    Uses 4x supersampling + LANCZOS downscale for crisp editorial linework.
    """
    w_px, h_px = size
    scale = min(w_px, h_px) / 360.0
    x = 0.0
    y = 112.0
    seed = 11.0 + (boil_seed % 4) * 1.9

    c = Canvas2D(w_px, h_px, origin=(w_px * 0.48, h_px * 0.56), scale=scale, ss=4)
    if background is not None:
        c.draw.rectangle((0, 0, c.w, c.h), fill=background)

    walk_bounce = -abs(math.sin(walk_phase)) * 9.5 if walk_phase else 0.0
    leg_swing_a = math.sin(walk_phase) * 16.0
    leg_swing_b = -math.sin(walk_phase) * 16.0
    foot_lift_a = max(0.0, math.cos(walk_phase)) * 10.0
    foot_lift_b = max(0.0, -math.cos(walk_phase)) * 10.0

    body_scale = 1.24
    body_center_y = y - 94.0 + walk_bounce
    hip_y = y - 32.0 + walk_bounce * 0.75

    left_shoulder = (x - 63.0, body_center_y + 14.0)
    right_shoulder = (x + 63.0, body_center_y + 14.0)

    default_left = (x - 90.0, y - 54.0 + walk_bounce * 0.5)
    default_right = (x + 90.0, y - 56.0 + walk_bounce * 0.5)
    left_target = (x + left_hand_rel[0], body_center_y + left_hand_rel[1]) if left_hand_rel is not None else default_left
    right_target = (x + right_hand_rel[0], body_center_y + right_hand_rel[1]) if right_hand_rel is not None else default_right

    # Soft ground shadow
    c.ellipse(x, y + 4.0, 56.0, 12.0, fill=(26, 22, 18, 52))

    # Draw BOTH elastic arm curves BEFORE the silhouette so shoulder roots tuck seamlessly behind cheek!
    ls, lc, lt, l_ang = _solve_elastic_arm_ik(left_shoulder, left_target, 128.0, -1.0, 1.0)
    l_arm_pts = _sample_segments(ls, [("Q", lc, lt)], seed=seed + 20, amp=0.65, step=7.0)
    c.stroke_pts(l_arm_pts, INK, width=4.6)

    rs, rc, rt, r_ang = _solve_elastic_arm_ik(right_shoulder, right_target, 128.0, 1.0, 1.0)
    r_arm_pts = _sample_segments(rs, [("Q", rc, rt)], seed=seed + 40, amp=0.65, step=7.0)
    c.stroke_pts(r_arm_pts, INK, width=4.6)

    # Stubby legs + rounded dark shoes directly under compact silhouette
    leg_l = _sample_segments((x - 18.0, hip_y), [("Q", (x - 21.0 + leg_swing_a * 0.45, y - 16.0), (x - 20.0 + leg_swing_a, y - 4.0 - foot_lift_a))], seed=seed + 50, amp=0.42)
    leg_r = _sample_segments((x + 18.0, hip_y), [("Q", (x + 21.0 + leg_swing_b * 0.45, y - 16.0), (x + 20.0 + leg_swing_b, y - 4.0 - foot_lift_b))], seed=seed + 53, amp=0.42)
    c.stroke_pts(leg_l, INK, width=4.8)
    c.ellipse(x - 24.0 + leg_swing_a, y - 3.0 - foot_lift_a, 12.5, 6.2, fill=SHOE_DARK, stroke=INK, width=3.0)
    c.stroke_pts(leg_r, INK, width=4.8)
    c.ellipse(x + 24.0 + leg_swing_b, y - 3.0 - foot_lift_b, 12.5, 6.2, fill=SHOE_DARK, stroke=INK, width=3.0)

    body_off = (x, body_center_y)
    def bx(pts: Sequence[Pt]) -> list[Pt]:
        return [(body_off[0] + p[0] * body_scale, body_off[1] + p[1] * body_scale) for p in pts]

    # 1. Back nape messy hair tufts
    nape = _sample_segments(
        (-48, 12),
        [
            ("Q", (-62, 18), (-66, 26)), ("Q", (-55, 29), (-50, 29)), ("Q", (-57, 37), (-58, 43)),
            ("Q", (-46, 40), (-39, 37)), ("L", (-32, 47)), ("L", (-18, 41)),
            ("L", (18, 41)), ("L", (32, 47)), ("Q", (46, 40), (39, 37)),
            ("Q", (57, 37), (58, 43)), ("Q", (55, 29), (50, 29)), ("Q", (62, 18), (66, 26)), ("L", (48, 12)),
        ],
        seed=seed + 1,
        amp=0.45,
        closed=True,
        preserve_corners=True,
    )
    c.fill_poly(bx(nape), fill=HAIR_SHADE, stroke=INK, width=3.0 * body_scale)

    # 2. Ears + jet-black circular stud earrings
    l_ear = _sample_segments((-49, -6), [("C", (-64, -9), (-66, 13), (-50, 17))], seed=seed + 2, amp=0.38, closed=True)
    r_ear = _sample_segments((49, -6), [("C", (64, -9), (66, 13), (50, 17))], seed=seed + 3, amp=0.38, closed=True)
    c.fill_poly(bx(l_ear), fill=SKIN, stroke=INK, width=3.0 * body_scale)
    c.stroke_pts(bx([(-57, 2), (-53, 5), (-52, 10)]), EAR_SHADE, width=1.8 * body_scale)
    c.circle(body_off[0] - 55.5 * body_scale, body_off[1] + 17.0 * body_scale, 4.6 * body_scale, fill=COLLAR_BLACK)
    c.circle(body_off[0] - 55.5 * body_scale, body_off[1] + 17.0 * body_scale, 1.3 * body_scale, fill=SKIN)

    c.fill_poly(bx(r_ear), fill=SKIN, stroke=INK, width=3.0 * body_scale)
    c.stroke_pts(bx([(57, 2), (53, 5), (52, 10)]), EAR_SHADE, width=1.8 * body_scale)
    c.circle(body_off[0] + 55.5 * body_scale, body_off[1] + 17.0 * body_scale, 4.6 * body_scale, fill=COLLAR_BLACK)
    c.circle(body_off[0] + 55.5 * body_scale, body_off[1] + 17.0 * body_scale, 1.3 * body_scale, fill=SKIN)

    # 3. Single cohesive dumpling face-body silhouette + integrated white tee & ringer collar
    silhouette = _sample_segments(
        (-51, -20),
        [
            ("C", (-50, -52), (50, -52), (51, -20)),
            ("C", (55, 10), (52, 40), (36, 50)),
            ("C", (18, 59), (-18, 59), (-36, 50)),
            ("C", (-52, 40), (-55, 10), (-51, -20)),
        ],
        seed=seed + 4,
        amp=0.56,
        closed=True,
    )
    c.fill_poly(bx(silhouette), fill=SKIN)

    def _render_collar_and_shade(sub: Canvas2D):
        cheek_sh = _sample_segments((-42, 29), [("Q", (0, 42), (42, 29)), ("L", (44, 41)), ("Q", (0, 46), (-44, 41))], seed=seed + 4.1, amp=0.18, closed=True)
        sub.fill_poly(bx(cheek_sh), fill=SKIN_SHADE)
        tee_hem = _sample_segments(
            (-52, 46),
            [("Q", (-28, 39), (-15, 39)), ("Q", (0, 46), (15, 39)), ("Q", (28, 39), (52, 46)), ("L", (54, 64)), ("L", (-54, 64))],
            seed=seed + 4.2,
            amp=0.18,
            closed=True,
        )
        sub.fill_poly(bx(tee_hem), fill=TEE_WHITE)
        sub.stroke_pts(bx(_sample_segments((-50, 45), [("Q", (-28, 39), (-15, 39))], seed=seed + 4.25, amp=0.15)), INK, width=2.1 * body_scale)
        sub.stroke_pts(bx(_sample_segments((15, 39), [("Q", (28, 39), (50, 45))], seed=seed + 4.26, amp=0.15)), INK, width=2.1 * body_scale)
        collar_arc = _sample_segments((-15, 39), [("Q", (0, 47), (15, 39))], seed=seed + 4.3, amp=0.18)
        sub.stroke_pts(bx(collar_arc), COLLAR_BLACK, width=4.0 * body_scale)

    c.draw_clipped(bx(silhouette), _render_collar_and_shade)
    c.stroke_pts(bx(silhouette), INK, width=3.2 * body_scale, closed=True)

    # 4. Coral blush band + ink hatches
    blush = _sample_segments(
        (-39, 5),
        [("Q", (-20, 1), (0, 4)), ("Q", (20, 1), (39, 5)), ("Q", (41, 14), (29, 16)), ("Q", (12, 13), (0, 13.5)), ("Q", (-12, 13), (-29, 16)), ("Q", (-41, 14), (-39, 5))],
        seed=seed + 5,
        amp=0.42,
        closed=True,
    )
    blush_col = (236, 139, 126, 228 if expression == "embarrassed" else 194)
    c.fill_poly(bx(blush), fill=blush_col)
    for hx1, hy1, hx2, hy2 in [(-32, 7.5, -27, 13), (-26, 7.5, -21, 13), (21, 7.5, 26, 13), (27, 7.5, 32, 13), (-2, 6.5, 2, 11.5)]:
        c.stroke_pts(bx([(hx1, hy1), (hx2, hy2)]), BLUSH_HATCH, width=1.5 * body_scale)

    # 5. Brows & Eyes (with gaze tracking + blink)
    gx = max(-4.0, min(4.0, gaze[0] * 3.5))
    gy = max(-2.6, min(2.6, gaze[1] * 2.4))
    if gaze == (0.0, 0.0) and right_hand_rel is not None:
        r_len = math.hypot(right_hand_rel[0], right_hand_rel[1])
        if r_len > 65:
            gx = (right_hand_rel[0] / r_len) * 3.2
            gy = (right_hand_rel[1] / r_len) * 2.0

    if expression == "surprised":
        lb = _sample_segments((-34, -22), [("Q", (-22, -29), (-11, -24))], seed=seed + 30, amp=0.32)
        rb = _sample_segments((11, -24), [("Q", (22, -29), (34, -22))], seed=seed + 31, amp=0.32)
        c.stroke_pts(bx(lb), INK, width=2.9 * body_scale)
        c.stroke_pts(bx(rb), INK, width=2.9 * body_scale)
    else:
        if expression == "skeptical":
            lb = [(-34, -21), (-11, -26), (-12, -21), (-33, -16)]
            rb = [(11, -18), (34, -16), (33, -11), (11, -13)]
        elif expression == "annoyed":
            lb = [(-34, -23), (-10, -16), (-11, -11), (-34, -18)]
            rb = [(10, -16), (34, -23), (34, -18), (11, -11)]
        elif expression in ("embarrassed", "yawning"):
            lb = [(-34, -18), (-11, -23), (-11, -18), (-33, -13)]
            rb = [(11, -23), (34, -18), (33, -13), (11, -18)]
        else:
            lb = [(-34, -20.5), (-11, -18.5), (-11.5, -13.5), (-34, -15.5)]
            rb = [(11, -18.5), (34, -20.5), (34, -15.5), (11.5, -13.5)]
        c.fill_poly(bx(lb), fill=BROW_TAUPE, stroke=INK, width=2.0 * body_scale)
        c.fill_poly(bx(rb), fill=BROW_TAUPE, stroke=INK, width=2.0 * body_scale)

    if blink or expression == "yawning":
        ll = _sample_segments((-32, -3.5), [("Q", (-21.5, 1.0), (-11, -3.5))], seed=seed + 40, amp=0.28)
        rl = _sample_segments((11, -3.5), [("Q", (21.5, 1.0), (32, -3.5))], seed=seed + 41, amp=0.28)
        c.stroke_pts(bx(ll), INK, width=3.3 * body_scale)
        c.stroke_pts(bx(rl), INK, width=3.3 * body_scale)
        c.stroke_pts(bx(_sample_segments((-30, 4.5), [("Q", (-21.5, 8.5), (-13, 4.5))], seed=seed + 41.2, amp=0.2)), TIRED_BAG, width=1.9 * body_scale)
        c.stroke_pts(bx(_sample_segments((13, 4.5), [("Q", (21.5, 8.5), (30, 4.5))], seed=seed + 41.3, amp=0.2)), TIRED_BAG, width=1.9 * body_scale)
    elif expression == "surprised":
        for ecx, s_off in ((-21.5, 42), (21.5, 43)):
            sc = _ellipse_pts(ecx, -3.5, 10.6, 11.2, seed=seed + s_off, amp=0.38)
            c.fill_poly(bx(sc), fill=SCLERA_WHITE, stroke=INK, width=2.9 * body_scale)
            ix = body_off[0] + (ecx + gx * 0.85) * body_scale
            iy = body_off[1] + (-3.5 + gy * 0.85) * body_scale
            c.circle(ix, iy, 5.6 * body_scale, fill=EYE_BLUE, stroke=INK, width=1.8 * body_scale)
            c.circle(ix, iy, 2.4 * body_scale, fill=INK)
            c.circle(ix - 1.8 * body_scale, iy - 2.0 * body_scale, 1.7 * body_scale, fill=(255, 255, 255, 255))
    else:
        lid_drop = 2.6 if expression == "drowsy" else (-0.6 if expression in ("smirk", "faint_smile") else 0.0)
        lid_y = -7.5 + lid_drop
        bot_y = 2.2
        for ecx, is_left, e_seed in ((-21.5, True, seed + 44), (21.5, False, seed + 48)):
            sclera = _sample_segments(
                (ecx - 11.5, lid_y),
                [("Q", (ecx, lid_y - 1.8), (ecx + 11.5, lid_y)), ("L", (ecx + 10.6, bot_y)), ("Q", (ecx, bot_y + 3.4), (ecx - 10.6, bot_y))],
                seed=e_seed,
                amp=0.32,
                closed=True,
            )
            c.fill_poly(bx(sclera), fill=SCLERA_WHITE)

            def _render_iris(sub: Canvas2D, ecx=ecx, gx=gx, gy=gy, lid_drop=lid_drop):
                ix = body_off[0] + (ecx + gx) * body_scale
                iy = body_off[1] + (-2.6 + gy * 0.7 + lid_drop * 0.4) * body_scale
                sub.circle(ix, iy, 5.6 * body_scale, fill=EYE_BLUE)
                sub.fill_poly(
                    [(ix - 6 * body_scale, iy - 5.5 * body_scale), (ix + 6 * body_scale, iy - 5.5 * body_scale), (ix + 6 * body_scale, iy - 0.8 * body_scale), (ix - 6 * body_scale, iy - 0.8 * body_scale)],
                    fill=EYE_BLUE_DARK,
                )
                sub.circle(ix, iy, 2.3 * body_scale, fill=INK)
                sub.circle(ix - 1.8 * body_scale, iy - 1.5 * body_scale, 1.4 * body_scale, fill=(255, 255, 255, 255))

            c.draw_clipped(bx(sclera), _render_iris)
            c.stroke_pts(bx(sclera), INK, width=2.4 * body_scale, closed=True)
            tilt = (2.2 if is_left else -2.2) if expression == "annoyed" else 0.0
            upper_lid = _sample_segments((ecx - 13, lid_y), [("Q", (ecx, lid_y - 2.0), (ecx + 13, lid_y + tilt))], seed=e_seed + 1, amp=0.30)
            c.stroke_pts(bx(upper_lid), INK, width=4.1 * body_scale)
            bag = _sample_segments((ecx - 9, 5.6), [("Q", (ecx, 9.6), (ecx + 9, 5.6))], seed=e_seed + 2, amp=0.2)
            c.stroke_pts(bx(bag), TIRED_BAG, width=2.1 * body_scale)

    # 6. Mouth (4 audio-driven states + expressions)
    my = 21.0
    if mouth == "small":
        mp = _ellipse_pts(0, my + 1, 5.0, 4.0, seed=seed + 12, amp=0.32)
        c.fill_poly(bx(mp), fill=MOUTH_DARK, stroke=INK, width=2.5 * body_scale)
    elif mouth == "open":
        mp = _sample_segments((-8.0, my - 2.2), [("Q", (0, my - 3.2), (8.0, my - 2.2)), ("C", (8.8, my + 7.5), (-8.8, my + 7.5), (-8.0, my - 2.2))], seed=seed + 13, amp=0.32, closed=True)
        tongue = _sample_segments((-4.8, my + 3.0), [("Q", (0, my + 0.2), (4.8, my + 3.0)), ("Q", (0, my + 6.2), (-4.8, my + 3.0))], seed=seed + 13.5, amp=0.1, closed=True)
        c.fill_poly(bx(mp), fill=MOUTH_DARK)
        c.fill_poly(bx(tongue), fill=TONGUE_PINK)
        c.stroke_pts(bx(mp), INK, width=2.6 * body_scale, closed=True)
    elif mouth == "wide_o":
        mp = _ellipse_pts(0, my + 1.4, 5.8, 7.6, seed=seed + 14, amp=0.35)
        tongue = _sample_segments((-3.5, my + 5.0), [("Q", (0, my + 2.5), (3.5, my + 5.0)), ("Q", (0, my + 8.0), (-3.5, my + 5.0))], seed=seed + 14.5, amp=0.1, closed=True)
        c.fill_poly(bx(mp), fill=MOUTH_DARK)
        c.fill_poly(bx(tongue), fill=TONGUE_PINK)
        c.stroke_pts(bx(mp), INK, width=2.6 * body_scale, closed=True)
    else:
        if expression == "surprised":
            mp = _ellipse_pts(0, my + 1.2, 4.6, 5.6, seed=seed + 15, amp=0.30)
            c.fill_poly(bx(mp), fill=MOUTH_DARK, stroke=INK, width=2.5 * body_scale)
        elif expression in ("smirk", "faint_smile"):
            mp = _sample_segments((-9.0, my), [("Q", (0.5, my + 4.8), (10.8, my - 2.4))], seed=seed + 17, amp=0.30)
            c.stroke_pts(bx(mp), INK, width=2.7 * body_scale)
        elif expression == "skeptical":
            mp = _sample_segments((-7.5, my + 1.0), [("Q", (0, my + 0.1), (8.5, my - 2.0))], seed=seed + 18, amp=0.30)
            c.stroke_pts(bx(mp), INK, width=2.7 * body_scale)
        elif expression == "annoyed":
            mp = _sample_segments((-8.0, my + 2.2), [("Q", (-2.4, my - 2.0), (1.5, my + 0.9)), ("Q", (5.2, my + 3.0), (9.0, my - 1.1))], seed=seed + 19, amp=0.28)
            c.stroke_pts(bx(mp), INK, width=2.6 * body_scale)
        else:
            mp = _sample_segments((-6.2, my + 0.4), [("Q", (0, my + 1.3), (6.6, my - 0.3))], seed=seed + 21, amp=0.26)
            c.stroke_pts(bx(mp), INK, width=2.6 * body_scale)

    # 7. Iconic messy silver-white hair crown + organic swooping middle-parted bangs
    hair_crown = _sample_segments(
        (-51, 3),
        [
            ("Q", (-64, 4), (-70, -6)),
            ("Q", (-63, -15), (-75, -28)),
            ("Q", (-62, -35), (-66, -54)),
            ("Q", (-51, -55), (-42, -73)),
            ("Q", (-27, -69), (-12, -82)),
            ("Q", (0, -72), (18, -81)),
            ("Q", (32, -68), (46, -71)),
            ("Q", (52, -53), (67, -50)),
            ("Q", (62, -33), (75, -25)),
            ("Q", (63, -13), (69, -4)),
            ("Q", (61, 3), (51, 3)),
            ("C", (49, -15), (46, -28), (38, -36)),
            ("C", (42, -25), (38, -16), (32, -13)),
            ("C", (33, -24), (27, -33), (19, -37)),
            ("C", (20, -26), (14, -17), (7, -14)),
            ("C", (7, -25), (3, -34), (0, -42)),
            ("C", (-3, -34), (-6, -24), (-9, -15)),
            ("C", (-15, -20), (-19, -29), (-20, -37)),
            ("C", (-28, -32), (-33, -22), (-33, -13)),
            ("C", (-39, -17), (-42, -26), (-39, -36)),
            ("C", (-47, -27), (-49, -15), (-51, 3)),
        ],
        seed=seed + 6,
        amp=0.42,
        closed=True,
        preserve_corners=True,
    )
    c.fill_poly(bx(hair_crown), fill=HAIR_LIGHT, stroke=INK, width=3.1 * body_scale)
    for strand in (
        _sample_segments((-36, -50), [("Q", (-22, -62), (-9, -48))], seed=seed + 7, amp=0.30),
        _sample_segments((10, -48), [("Q", (24, -62), (38, -50))], seed=seed + 8, amp=0.30),
        _sample_segments((-56, -35), [("Q", (-45, -42), (-37, -36))], seed=seed + 9, amp=0.28),
        _sample_segments((56, -35), [("Q", (45, -42), (37, -36))], seed=seed + 10, amp=0.28),
    ):
        c.stroke_pts(bx(strand), (42, 30, 26, 145), width=1.9 * body_scale)

    # 8. Headgear / glasses
    _draw_headgear(c, hat, body_off, body_scale, seed)

    # 9. Hands & Props drawn cleanly in front of silhouette edges when extended
    _draw_hand(c, lt, "open", l_ang, seed + 21)
    _draw_prop(c, rt, prop, r_ang, seed + 42)
    hand_mode = "grip" if prop != "none" else "point"
    _draw_hand(c, rt, hand_mode, r_ang, seed + 44)

    return c.img.resize((w_px, h_px), Image.Resampling.LANCZOS)


def _load_font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = FONT_DIR / name
    if path.exists():
        return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def build_self_test_sheet(out_sheet: Path) -> Path:
    """Render a 6-panel daylight studio paper (#EFECE5) showcase contact sheet."""
    panels = [
        dict(title="01 / DEADPAN IDLE", subtitle="Single Silhouette · White Hair Boy DNA", expression="deadpan", mouth="closed", blink=False, hat="none", prop="none", right_hand_rel=(90, 34), left_hand_rel=(-90, 34), gaze=(0.0, 0.0), walk_phase=0.0),
        dict(title="02 / TALKING + PENCIL", subtitle="Mouth OPEN · Elastic IK + Gaze Track", expression="deadpan", mouth="open", blink=False, hat="none", prop="pencil", right_hand_rel=(124, -14), left_hand_rel=(-90, 32), gaze=(1.0, -0.2), walk_phase=0.0),
        dict(title="03 / SURPRISED + UMBRELLA", subtitle="Wide-O Peak · Blaze Orange Umbrella", expression="surprised", mouth="wide_o", blink=False, hat="none", prop="umbrella", right_hand_rel=(96, -24), left_hand_rel=(-88, 30), gaze=(0.6, -0.3), walk_phase=0.0),
        dict(title="04 / BLINK + BERET + BRUSH", subtitle="Natural Blink · Painter Beret & Brush", expression="smirk", mouth="closed", blink=True, hat="beret", prop="paintbrush", right_hand_rel=(112, -22), left_hand_rel=(-86, 30), gaze=(0.0, 0.0), walk_phase=0.0),
        dict(title="05 / HEADPHONES + MAGNIFIER", subtitle="Skeptical · Small Mouth · Glass Lens", expression="skeptical", mouth="small", blink=False, hat="headphones", prop="magnifier", right_hand_rel=(98, -14), left_hand_rel=(-88, 30), gaze=(0.9, -0.1), walk_phase=0.0),
        dict(title="06 / WALKING + TOP HAT + FLAG", subtitle="Annoyed · Mid-Stride · Blaze Pennant", expression="annoyed", mouth="closed", blink=False, hat="top_hat", prop="flag", right_hand_rel=(100, -22), left_hand_rel=(-90, 22), gaze=(0.8, -0.3), walk_phase=0.95),
    ]

    cols, rows = 3, 2
    pw, ph = 520, 480
    pad = 28
    header_h = 84
    sheet_w = cols * pw + (cols + 1) * pad
    sheet_h = header_h + rows * ph + (rows + 1) * pad

    sheet = Image.new("RGBA", (sheet_w, sheet_h), PAPER_BG)
    sdraw = ImageDraw.Draw(sheet)

    title_font = _load_font("Inter.ttf", 28)
    sub_font = _load_font("Inter.ttf", 16)
    card_title_font = _load_font("Inter.ttf", 18)
    card_sub_font = _load_font("Inter.ttf", 14)

    sdraw.rounded_rectangle((pad, 22, pad + 14, 62), radius=4, fill=BLAZE_ORANGE)
    sdraw.text((pad + 26, 20), "PROCEDURAL-ORANGE-CINEMA-V2 // UNIFIED MASCOT OUTLINE SELF-TEST", fill=(23, 22, 21, 255), font=title_font)
    sdraw.text((pad + 26, 54), "Python Pillow 4x Supersampled Ink Twin  ·  #2A1E1A Hand-Wobbled Contours  ·  Blaze Orange #F25114", fill=(108, 100, 91, 255), font=sub_font)

    for idx, cfg in enumerate(panels):
        col = idx % cols
        row = idx // cols
        x0 = pad + col * (pw + pad)
        y0 = header_h + pad + row * (ph + pad)

        sdraw.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=20, fill=(247, 244, 237, 255), outline=(205, 198, 187, 255), width=2)
        sdraw.rounded_rectangle((x0 + 18, y0 + 16, x0 + 18 + 8, y0 + 54), radius=3, fill=BLAZE_ORANGE)
        sdraw.text((x0 + 36, y0 + 15), cfg["title"], fill=(23, 22, 21, 255), font=card_title_font)
        sdraw.text((x0 + 36, y0 + 38), cfg["subtitle"], fill=(116, 108, 99, 255), font=card_sub_font)

        sdraw.line((x0 + 38, y0 + ph - 68, x0 + pw - 38, y0 + ph - 68), fill=(216, 210, 200, 255), width=2)

        mascot_img = render_mascot_rgba(
            size=(440, 390),
            expression=cfg["expression"],
            mouth=cfg["mouth"],
            blink=cfg["blink"],
            hat=cfg["hat"],
            prop=cfg["prop"],
            right_hand_rel=cfg["right_hand_rel"],
            left_hand_rel=cfg["left_hand_rel"],
            gaze=cfg["gaze"],
            walk_phase=cfg["walk_phase"],
            boil_seed=idx,
        )
        sheet.alpha_composite(mascot_img, (x0 + 40, y0 + 68))

        if cfg["prop"] == "pencil":
            pts = sketch_polyline([(x0 + 394, y0 + 298), (x0 + 448, y0 + 286), (x0 + 480, y0 + 294)], seed=9, amp=1.5)
            sdraw.line(pts, fill=BLAZE_ORANGE, width=4)

    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_sheet, format="PNG")
    return out_sheet


def main():
    parser = argparse.ArgumentParser(description="Render Unified Ink-Outline White Hair Boy Mascot (Python Twin)")
    parser.add_argument("--out", type=Path, help="Output RGBA PNG path for single mascot render")
    parser.add_argument("--expression", default="deadpan")
    parser.add_argument("--mouth", default="closed", choices=["closed", "small", "open", "wide_o"])
    parser.add_argument("--blink", action="store_true")
    parser.add_argument("--hat", default="none", choices=["none", "headphones", "beret", "top_hat", "glasses"])
    parser.add_argument("--prop", default="none", choices=["none", "pencil", "umbrella", "flag", "magnifier", "pointer", "card", "paintbrush", "medal"])
    parser.add_argument("--walk-phase", type=float, default=0.0)
    parser.add_argument("--size", type=int, default=640)
    parser.add_argument("--self-test", action="store_true", help="Render 6-panel daylight studio showcase contact sheet")
    parser.add_argument("--out-sheet", type=Path, default=Path("/tmp/mascot_outline_selftest.png"))
    args = parser.parse_args()

    if args.self_test:
        res = build_self_test_sheet(args.out_sheet)
        print(f"Saved 6-panel self-test sheet: {res}")
        return

    if not args.out:
        parser.error("Provide either --out <file.png> or --self-test")

    img = render_mascot_rgba(
        size=(args.size, args.size),
        expression=args.expression,
        mouth=args.mouth,
        blink=args.blink,
        hat=args.hat,
        prop=args.prop,
        walk_phase=args.walk_phase,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out, format="PNG")
    print(f"Saved mascot RGBA render: {args.out}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""key_sprite.py — Pro Chroma-Key, Despill & Grid-Slicer for 2D IP Interaction Sprites.

Features:
- HSV + CIE Lab Euclidean distance chroma keying with border flood-fill and
  selective interior hole checking (protects muted interior accents while
  keying pure chroma-bright enclosed gaps).
- True Green/Magenta spill suppression (``g = min(g, 0.5*(r+b) + margin)``)
  plus opaque-foreground edge color extension for zero neon fringe on white hair.
- Tight alpha bounding-box crop with configurable padding and aspect-preserving
  LANCZOS height resize.
- Grid slicing (e.g. ``--grid 4x2``, ``2x2``, ``3x1``) with named outputs.
- Centered circular PIP head avatar export (``--circular-avatar-out``).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

VALID_BG_MODES = ("auto", "green", "magenta", "white")


def _bgr_color_to_lab(bgr_u8: tuple[int, int, int]) -> np.ndarray:
    patch = np.uint8([[list(bgr_u8)]])
    return cv2.cvtColor(patch, cv2.COLOR_BGR2Lab)[0, 0].astype(np.float32)


def _sample_border_bgr(bgr: np.ndarray, strip_px: int = 4) -> np.ndarray:
    h, w = bgr.shape[:2]
    s = max(1, min(int(strip_px), h // 6, w // 6))
    strips = [
        bgr[:s, :, :].reshape(-1, 3),
        bgr[-s:, :, :].reshape(-1, 3),
        bgr[s:-s, :s, :].reshape(-1, 3) if h > 2 * s else np.empty((0, 3), dtype=np.uint8),
        bgr[s:-s, -s:, :].reshape(-1, 3) if h > 2 * s else np.empty((0, 3), dtype=np.uint8),
    ]
    return np.concatenate([x for x in strips if x.size > 0], axis=0)


def detect_bg_mode(bgr: np.ndarray) -> str:
    """Detect background chroma mode ('green', 'magenta', or 'white') from border strip."""
    border = _sample_border_bgr(bgr).astype(np.float32)
    b, g, r = border[:, 0], border[:, 1], border[:, 2]

    green_frac = float(np.mean((g - np.maximum(r, b) > 28.0) & (g > 75.0)))
    if green_frac > 0.35:
        return "green"

    magenta_frac = float(np.mean((r - g > 28.0) & (b - g > 28.0) & (np.minimum(r, b) > 75.0)))
    if magenta_frac > 0.35:
        return "magenta"

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    white_frac = float(np.mean((cmin > 205.0) & ((cmax - cmin) < 32.0)))
    if white_frac > 0.35:
        return "white"

    med_b, med_g, med_r = np.median(border, axis=0)
    if med_g > max(med_r, med_b) + 18.0:
        return "green"
    if min(med_r, med_b) > med_g + 18.0:
        return "magenta"
    return "white"


def _border_connected_mask(candidate: np.ndarray) -> np.ndarray:
    """Keep only connected components of ``candidate`` that touch any outer image edge."""
    h, w = candidate.shape
    mask_u8 = (candidate.astype(np.uint8)) * 255
    num_labels, labels = cv2.connectedComponents(mask_u8, connectivity=8)
    if num_labels <= 1:
        return np.zeros((h, w), dtype=bool)
    edge_labels = np.unique(
        np.concatenate([
            labels[0, :],
            labels[-1, :],
            labels[:, 0],
            labels[:, -1],
        ])
    )
    edge_labels = edge_labels[edge_labels > 0]
    if edge_labels.size == 0:
        return np.zeros((h, w), dtype=bool)
    return np.isin(labels, edge_labels)


def _extend_fg_colors_to_edge(
    bgr: np.ndarray,
    alpha_f: np.ndarray,
    opaque_thresh: float = 0.96,
    iters: int = 4,
) -> np.ndarray:
    """Propagate nearby opaque foreground colors outward into semi-transparent edge pixels."""
    h, w = alpha_f.shape
    known = alpha_f >= opaque_thresh
    if not np.any(known):
        return bgr.copy()

    cur_bgr = bgr.astype(np.float32).copy()
    cur_known = known.copy()
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    for _ in range(max(1, int(iters))):
        need = (~cur_known) & (alpha_f > 0.0)
        if not np.any(need):
            break
        sum_c = cv2.blur(cur_bgr * cur_known[:, :, None].astype(np.float32), (3, 3), borderType=cv2.BORDER_REPLICATE)
        cnt = cv2.blur(cur_known.astype(np.float32), (3, 3), borderType=cv2.BORDER_REPLICATE)
        can_fill = need & (cnt > 1e-4)
        if not np.any(can_fill):
            break
        filled = sum_c / np.maximum(cnt[:, :, None], 1e-4)
        cur_bgr[can_fill] = filled[can_fill]
        cur_known = cur_known | can_fill
        _ = kernel  # keep clean structure

    out = bgr.astype(np.float32).copy()
    # Blend semi-transparent pixels toward extended clean foreground color based on transparency
    blend_mask = (alpha_f > 0.0) & (alpha_f < opaque_thresh)
    if np.any(blend_mask):
        w_ext = np.clip((opaque_thresh - alpha_f) / max(1e-4, opaque_thresh), 0.0, 1.0)
        # Strong replacement on thin fringes so dark/green bg mix never tints edges
        w_ext = np.power(w_ext, 0.55)[:, :, None]
        out[blend_mask] = out[blend_mask] * (1.0 - w_ext[blend_mask]) + cur_bgr[blend_mask] * w_ext[blend_mask]
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def key_image_rgba(
    bgr_or_bgra: np.ndarray,
    bg_mode: str = "auto",
    despill_margin: float = 0.0,
    feather_px: float = 0.5,
    min_hole_area: int = 9,
) -> tuple[np.ndarray, dict[str, object]]:
    """Key a single BGR/BGRA image to straight RGBA (returned as PIL-friendly RGBA uint8).

    Returns ``(rgba_uint8, stats_dict)``.
    """
    mode_req = str(bg_mode).strip().lower()
    if mode_req not in VALID_BG_MODES:
        raise ValueError(f"Unsupported bg_mode {bg_mode!r}; expected one of {VALID_BG_MODES}.")

    if bgr_or_bgra.ndim != 3 or bgr_or_bgra.shape[2] not in (3, 4):
        raise ValueError(f"Expected HxWx3 or HxWx4 image, got {bgr_or_bgra.shape!r}")

    has_existing_alpha = bgr_or_bgra.shape[2] == 4 and int(np.min(bgr_or_bgra[:, :, 3])) < 245
    if bgr_or_bgra.shape[2] == 4:
        bgr = bgr_or_bgra[:, :, :3].copy()
        existing_alpha = bgr_or_bgra[:, :, 3].astype(np.float32) / 255.0
    else:
        bgr = bgr_or_bgra.copy()
        existing_alpha = None

    eff_mode = detect_bg_mode(bgr) if mode_req == "auto" else mode_req

    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab).astype(np.float32)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    bgr_f = bgr.astype(np.float32)
    b, g, r = bgr_f[:, :, 0], bgr_f[:, :, 1], bgr_f[:, :, 2]
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    border_bgr = _sample_border_bgr(bgr)
    border_lab = cv2.cvtColor(border_bgr.reshape(-1, 1, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3).astype(np.float32)

    if eff_mode == "green":
        pure_lab = _bgr_color_to_lab((0, 255, 0))
        bb, bg_c, br = border_bgr[:, 0].astype(np.float32), border_bgr[:, 1].astype(np.float32), border_bgr[:, 2].astype(np.float32)
        g_mask_b = (bg_c - np.maximum(br, bb) > 25.0) & (bg_c > 70.0)
        ref_lab = np.median(border_lab[g_mask_b], axis=0) if np.any(g_mask_b) else pure_lab

        d_lab_pure = np.sqrt(0.32 * (lab[:, :, 0] - pure_lab[0]) ** 2 + (lab[:, :, 1] - pure_lab[1]) ** 2 + (lab[:, :, 2] - pure_lab[2]) ** 2)
        d_lab_ref = np.sqrt(0.38 * (lab[:, :, 0] - ref_lab[0]) ** 2 + (lab[:, :, 1] - ref_lab[1]) ** 2 + (lab[:, :, 2] - ref_lab[2]) ** 2)
        g_ex = g - np.maximum(r, b)
        h_dist = np.minimum(np.abs(H - 60.0), 180.0 - np.abs(H - 60.0))

        # Exterior flood-fill candidate (allows slight studio screen gradient/shadow)
        bg_cand_ext = ((d_lab_ref < 38.0) | (d_lab_pure < 56.0)) & (g_ex > 32.0) & (h_dist < 26.0) & (S > 58.0)
        ext_bg = _border_connected_mask(bg_cand_ext)

        # Interior hole check: ONLY chroma-bright screen green (protects muted interior green accents!)
        chroma_bright_holes = (
            (~ext_bg)
            & (d_lab_pure < 44.0)
            & (g_ex > 95.0)
            & (h_dist < 16.0)
            & (S > 175.0)
            & (V > 170.0)
        )
        n_holes, hole_labels, hole_stats, _ = cv2.connectedComponentsWithStats(chroma_bright_holes.astype(np.uint8), connectivity=8)
        int_holes = np.zeros_like(ext_bg)
        for lbl in range(1, n_holes):
            if int(hole_stats[lbl, cv2.CC_STAT_AREA]) >= int(min_hole_area):
                int_holes |= (hole_labels == lbl)

        bg_region = ext_bg | int_holes

        # Build soft alpha in 3px band around bg_region
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        bg_definite = cv2.erode(bg_region.astype(np.uint8), k3, iterations=1) > 0
        bg_band_outer = cv2.dilate(bg_region.astype(np.uint8), k7, iterations=1) > 0
        trans_band = bg_band_outer & (~bg_definite)

        alpha_f = np.ones(bgr.shape[:2], dtype=np.float32)
        alpha_f[bg_definite] = 0.0

        screen_g_ex = float(np.median(g_ex[bg_region])) if np.any(bg_region) else 250.0
        screen_g_ex = max(80.0, screen_g_ex)
        # Transition alpha from green excess inside the narrow boundary band
        bg_ratio = np.clip((g_ex - 8.0) / (screen_g_ex * 0.86), 0.0, 1.0)
        alpha_f[trans_band] = 1.0 - bg_ratio[trans_band]
        # Pure bg_region pixels inside boundary stay 0 unless partially foreground
        alpha_f[bg_region & (g_ex > screen_g_ex * 0.72)] = 0.0

    elif eff_mode == "magenta":
        pure_lab = _bgr_color_to_lab((255, 0, 255))
        bb, bg_c, br = border_bgr[:, 0].astype(np.float32), border_bgr[:, 1].astype(np.float32), border_bgr[:, 2].astype(np.float32)
        m_mask_b = (br - bg_c > 25.0) & (bb - bg_c > 25.0)
        ref_lab = np.median(border_lab[m_mask_b], axis=0) if np.any(m_mask_b) else pure_lab

        d_lab_pure = np.sqrt(0.32 * (lab[:, :, 0] - pure_lab[0]) ** 2 + (lab[:, :, 1] - pure_lab[1]) ** 2 + (lab[:, :, 2] - pure_lab[2]) ** 2)
        d_lab_ref = np.sqrt(0.38 * (lab[:, :, 0] - ref_lab[0]) ** 2 + (lab[:, :, 1] - ref_lab[1]) ** 2 + (lab[:, :, 2] - ref_lab[2]) ** 2)
        m_ex = np.minimum(r, b) - g
        h_dist = np.minimum(np.abs(H - 150.0), 180.0 - np.abs(H - 150.0))

        bg_cand_ext = ((d_lab_ref < 38.0) | (d_lab_pure < 56.0)) & (m_ex > 30.0) & (h_dist < 26.0) & (S > 58.0)
        ext_bg = _border_connected_mask(bg_cand_ext)

        chroma_bright_holes = (
            (~ext_bg)
            & (d_lab_pure < 44.0)
            & (m_ex > 95.0)
            & (h_dist < 16.0)
            & (S > 175.0)
            & (V > 170.0)
        )
        n_holes, hole_labels, hole_stats, _ = cv2.connectedComponentsWithStats(chroma_bright_holes.astype(np.uint8), connectivity=8)
        int_holes = np.zeros_like(ext_bg)
        for lbl in range(1, n_holes):
            if int(hole_stats[lbl, cv2.CC_STAT_AREA]) >= int(min_hole_area):
                int_holes |= (hole_labels == lbl)

        bg_region = ext_bg | int_holes
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        bg_definite = cv2.erode(bg_region.astype(np.uint8), k3, iterations=1) > 0
        bg_band_outer = cv2.dilate(bg_region.astype(np.uint8), k7, iterations=1) > 0
        trans_band = bg_band_outer & (~bg_definite)

        alpha_f = np.ones(bgr.shape[:2], dtype=np.float32)
        alpha_f[bg_definite] = 0.0
        screen_m_ex = float(np.median(m_ex[bg_region])) if np.any(bg_region) else 250.0
        screen_m_ex = max(80.0, screen_m_ex)
        bg_ratio = np.clip((m_ex - 8.0) / (screen_m_ex * 0.86), 0.0, 1.0)
        alpha_f[trans_band] = 1.0 - bg_ratio[trans_band]
        alpha_f[bg_region & (m_ex > screen_m_ex * 0.72)] = 0.0

    else:  # eff_mode == "white"
        pure_lab = _bgr_color_to_lab((255, 255, 255))
        ref_lab = np.median(border_lab, axis=0) if border_lab.size > 0 else pure_lab
        d_lab = np.sqrt(0.65 * (lab[:, :, 0] - ref_lab[0]) ** 2 + (lab[:, :, 1] - ref_lab[1]) ** 2 + (lab[:, :, 2] - ref_lab[2]) ** 2)
        cmax = np.maximum(np.maximum(r, g), b)
        cmin = np.minimum(np.minimum(r, g), b)
        bg_cand_ext = (d_lab < 18.0) & (cmin > 205.0) & ((cmax - cmin) < 28.0)
        # Protect interior whites (white hair / white T-shirt) using border flood-fill only
        bg_region = _border_connected_mask(bg_cand_ext)

        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        bg_definite = cv2.erode(bg_region.astype(np.uint8), k3, iterations=1) > 0
        bg_band_outer = cv2.dilate(bg_region.astype(np.uint8), k5, iterations=1) > 0
        trans_band = bg_band_outer & (~bg_definite)

        alpha_f = np.ones(bgr.shape[:2], dtype=np.float32)
        alpha_f[bg_definite] = 0.0
        alpha_f[bg_region] = 0.0
        # Soft fringe around white border
        white_score = np.clip((18.0 - d_lab) / 14.0, 0.0, 1.0) * np.clip((cmin - 180.0) / 70.0, 0.0, 1.0)
        alpha_f[trans_band] = np.minimum(alpha_f[trans_band], 1.0 - white_score[trans_band])

    if has_existing_alpha and existing_alpha is not None:
        alpha_f = np.minimum(alpha_f, existing_alpha)

    # Subtle anti-aliased edge feathering confined to boundary pixels
    if feather_px > 0.0:
        alpha_blur = cv2.GaussianBlur(alpha_f, (0, 0), sigmaX=float(feather_px), sigmaY=float(feather_px))
        # Preserve completely transparent exterior and deep opaque interior
        k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        edge_zone = (cv2.dilate((alpha_f > 0.02).astype(np.uint8), k5) > 0) & (
            cv2.erode((alpha_f > 0.98).astype(np.uint8), k5) == 0
        )
        alpha_f[edge_zone] = alpha_blur[edge_zone]
        alpha_f[alpha_f < 0.02] = 0.0

    # Foreground color decontamination / edge color extension
    clean_bgr = _extend_fg_colors_to_edge(bgr, alpha_f, opaque_thresh=0.96, iters=4)

    # True spill despill weighted by edge matte (zero neon-green halo on white hair & white shirt)
    k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    deep_opaque = cv2.erode((alpha_f >= 0.98).astype(np.uint8), k7, iterations=1) > 0
    edge_weight = np.where(deep_opaque, 0.0, 1.0).astype(np.float32)
    edge_weight = cv2.GaussianBlur(edge_weight, (0, 0), sigmaX=1.0, sigmaY=1.0)
    # Keep full despill strength on all non-fully-opaque or boundary pixels
    edge_weight = np.where((alpha_f > 0.0) & (alpha_f < 0.995), 1.0, edge_weight)

    cb, cg, cr = (clean_bgr[:, :, i].astype(np.float32) for i in range(3))
    if eff_mode == "green":
        g_limit = 0.5 * (cr + cb) + float(despill_margin)
        cg_despilled = np.minimum(cg, g_limit)
        cg = cg * (1.0 - edge_weight) + cg_despilled * edge_weight
    elif eff_mode == "magenta":
        rb_limit = cg + float(despill_margin)
        cr = cr * (1.0 - edge_weight) + np.minimum(cr, rb_limit) * edge_weight
        cb = cb * (1.0 - edge_weight) + np.minimum(cb, rb_limit) * edge_weight

    # Measure edge green excess on visible boundary pixels (0 < alpha < 255 or 2px boundary)
    alpha_u8 = np.clip(np.round(alpha_f * 255.0), 0, 255).astype(np.uint8)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    vis_mask = alpha_u8 > 0
    edge_eval = vis_mask & ((alpha_u8 < 255) | (cv2.erode(vis_mask.astype(np.uint8), k3) == 0))
    if np.any(edge_eval):
        g_excess = np.maximum(0.0, cg - 0.5 * (cr + cb))
        mean_green_excess = float(np.mean(g_excess[edge_eval]))
    else:
        mean_green_excess = 0.0

    # Zero out RGB in fully transparent pixels to keep PNGs clean & compact
    cr[alpha_u8 == 0] = 0.0
    cg[alpha_u8 == 0] = 0.0
    cb[alpha_u8 == 0] = 0.0

    rgba = np.stack(
        [
            np.clip(np.round(cr), 0, 255).astype(np.uint8),
            np.clip(np.round(cg), 0, 255).astype(np.uint8),
            np.clip(np.round(cb), 0, 255).astype(np.uint8),
            alpha_u8,
        ],
        axis=-1,
    )
    stats = {
        "effective_bg_mode": eff_mode,
        "mean_green_excess_edge": round(mean_green_excess, 4),
        "transparent_ratio": round(float(np.mean(alpha_u8 == 0)), 4),
    }
    return rgba, stats


def crop_pad_resize_rgba(
    rgba: np.ndarray,
    target_height: int | None = 1024,
    pad: int = 16,
) -> Image.Image:
    """Tight alpha bounding-box crop with configurable output padding and LANCZOS height resize."""
    alpha = rgba[:, :, 3]
    ys, xs = np.where(alpha > 4)
    pil_full = Image.fromarray(rgba, mode="RGBA")
    if ys.size == 0 or xs.size == 0:
        if target_height and target_height > 0:
            w_out = max(1, int(round(pil_full.width * (target_height / max(1, pil_full.height)))))
            return pil_full.resize((w_out, int(target_height)), Image.Resampling.LANCZOS)
        return pil_full

    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = pil_full.crop((x0, y0, x1, y1))

    pad_px = max(0, int(pad))
    if target_height is not None and int(target_height) > 0:
        th = int(target_height)
        inner_h = max(8, th - 2 * pad_px)
        scale = inner_h / max(1, cropped.height)
        inner_w = max(8, int(round(cropped.width * scale)))
        resized = cropped.resize((inner_w, inner_h), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (inner_w + 2 * pad_px, th), (0, 0, 0, 0))
        canvas.paste(resized, (pad_px, pad_px))
        return canvas

    canvas = Image.new("RGBA", (cropped.width + 2 * pad_px, cropped.height + 2 * pad_px), (0, 0, 0, 0))
    canvas.paste(cropped, (pad_px, pad_px))
    return canvas


def make_circular_avatar(
    rgba_img: Image.Image | np.ndarray,
    size: int = 256,
    out_path: str | Path | None = None,
) -> Image.Image:
    """Create a crisp centered circular PIP head crop from a keyed RGBA sprite."""
    pil_in = Image.fromarray(rgba_img, mode="RGBA") if isinstance(rgba_img, np.ndarray) else rgba_img.convert("RGBA")
    arr = np.asarray(pil_in)
    ys, xs = np.where(arr[:, :, 3] > 16)
    if ys.size > 0 and xs.size > 0:
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        bw, bh = x1 - x0, y1 - y0
        # If sprite is taller than bust (full/half body), focus on upper head portion
        if bh > bw * 1.15:
            head_h = int(round(min(bh * 0.44, bw * 0.92)))
            upper_mask = (arr[y0 : y0 + head_h, x0:x1, 3] > 16)
            u_ys, u_xs = np.where(upper_mask)
            if u_xs.size > 0:
                ux0, ux1 = x0 + int(u_xs.min()), x0 + int(u_xs.max()) + 1
                uy0, uy1 = y0 + int(u_ys.min()), y0 + int(u_ys.max()) + 1
                cx = 0.5 * (ux0 + ux1)
                cy = 0.5 * (uy0 + uy1)
                side = int(round(max(ux1 - ux0, uy1 - uy0) * 1.14))
            else:
                cx, cy = 0.5 * (x0 + x1), y0 + bw * 0.48
                side = int(round(bw * 1.05))
        else:
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            side = int(round(max(bw, bh) * 1.08))
    else:
        cx, cy = pil_in.width * 0.5, pil_in.height * 0.5
        side = min(pil_in.width, pil_in.height)

    side = max(16, side)
    half = side * 0.5
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    src_x0 = int(round(cx - half))
    src_y0 = int(round(cy - half))
    # Crop with transparent pad when near canvas edge
    ix0, iy0 = max(0, src_x0), max(0, src_y0)
    ix1, iy1 = min(pil_in.width, src_x0 + side), min(pil_in.height, src_y0 + side)
    if ix1 > ix0 and iy1 > iy0:
        patch = pil_in.crop((ix0, iy0, ix1, iy1))
        sq.paste(patch, (ix0 - src_x0, iy0 - src_y0))

    ss = 4
    s_out = max(16, int(size))
    sq_hi = sq.resize((s_out * ss, s_out * ss), Image.Resampling.LANCZOS)
    mask_hi = Image.new("L", (s_out * ss, s_out * ss), 0)
    md = ImageDraw.Draw(mask_hi)
    md.ellipse((2, 2, s_out * ss - 3, s_out * ss - 3), fill=255)

    r, g, b, a = sq_hi.split()
    a_np = np.minimum(np.asarray(a, dtype=np.uint8), np.asarray(mask_hi, dtype=np.uint8))
    sq_masked = Image.merge("RGBA", (r, g, b, Image.fromarray(a_np, mode="L")))
    final = sq_masked.resize((s_out, s_out), Image.Resampling.LANCZOS)

    if out_path is not None:
        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        final.save(str(out_p), format="PNG")
    return final


def process_single_sprite(
    input_path: str | Path,
    output_path: str | Path,
    bg_mode: str = "auto",
    target_height: int | None = 1024,
    pad: int = 16,
    circular_avatar_out: str | Path | None = None,
    avatar_size: int = 256,
) -> dict[str, object]:
    """Key, despill, tight-crop, pad, and resize a single sprite image."""
    in_p = Path(input_path)
    raw = cv2.imread(str(in_p), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(f"Failed to read input image: {in_p}")

    rgba, stats = key_image_rgba(raw, bg_mode=bg_mode)
    out_pil = crop_pad_resize_rgba(rgba, target_height=target_height, pad=pad)

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_pil.save(str(out_p), format="PNG")

    res: dict[str, object] = {
        "output": str(out_p),
        "width": out_pil.width,
        "height": out_pil.height,
        **stats,
    }
    if circular_avatar_out is not None:
        av_p = Path(circular_avatar_out)
        make_circular_avatar(out_pil, size=avatar_size, out_path=av_p)
        res["circular_avatar"] = str(av_p)
        res["avatar_size"] = int(avatar_size)
    return res


def parse_grid_spec(grid_str: str) -> tuple[int, int]:
    parts = grid_str.lower().strip().split("x")
    if len(parts) != 2:
        raise ValueError(f"Expected COLSxROWS (e.g. 4x2), got {grid_str!r}")
    cols, rows = int(parts[0]), int(parts[1])
    if cols <= 0 or rows <= 0:
        raise ValueError(f"Grid dimensions must be positive, got {grid_str!r}")
    return cols, rows


def process_grid_sheet(
    input_path: str | Path,
    grid: str,
    out_dir: str | Path,
    names: list[str] | None = None,
    bg_mode: str = "auto",
    target_height: int | None = 768,
    pad: int = 16,
    circular_avatar_out: str | Path | None = None,
    avatar_size: int = 256,
) -> list[dict[str, object]]:
    """Slice a sprite grid sheet (COLSxROWS) and key/despill/resize each cell."""
    in_p = Path(input_path)
    raw = cv2.imread(str(in_p), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(f"Failed to read grid sheet: {in_p}")

    cols, rows = parse_grid_spec(grid)
    total = cols * rows
    if names and len(names) > total:
        raise ValueError(f"Got {len(names)} names for a {cols}x{rows} ({total}-cell) grid.")

    h, w = raw.shape[:2]
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, object]] = []
    idx = 0
    for r_idx in range(rows):
        y0 = int(round(r_idx * h / rows))
        y1 = int(round((r_idx + 1) * h / rows))
        for c_idx in range(cols):
            x0 = int(round(c_idx * w / cols))
            x1 = int(round((c_idx + 1) * w / cols))
            cell = raw[y0:y1, x0:x1]
            cell_name = names[idx].strip() if (names and idx < len(names) and names[idx].strip()) else f"sprite_{idx:02d}"
            out_file = out_root / f"{cell_name}.png"

            rgba, stats = key_image_rgba(cell, bg_mode=bg_mode)
            out_pil = crop_pad_resize_rgba(rgba, target_height=target_height, pad=pad)
            out_pil.save(str(out_file), format="PNG")

            entry: dict[str, object] = {
                "name": cell_name,
                "output": str(out_file),
                "width": out_pil.width,
                "height": out_pil.height,
                **stats,
            }
            if circular_avatar_out is not None:
                av_target = Path(circular_avatar_out)
                if av_target.suffix.lower() == ".png":
                    if idx == 0:
                        make_circular_avatar(out_pil, size=avatar_size, out_path=av_target)
                        entry["circular_avatar"] = str(av_target)
                else:
                    av_target.mkdir(parents=True, exist_ok=True)
                    av_file = av_target / f"{cell_name}_avatar.png"
                    make_circular_avatar(out_pil, size=avatar_size, out_path=av_file)
                    entry["circular_avatar"] = str(av_file)
            results.append(entry)
            idx += 1
    return results


def _build_synthetic_white_hair_sprite(w: int = 360, h: int = 480) -> np.ndarray:
    """Create a synthetic green-screen white-haired character with AA fringe + interior gem + hole."""
    # Foreground character on RGBA
    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(fg)
    # White oversized T-shirt
    d.rounded_rectangle((110, 235, 250, 420), radius=24, fill=(246, 246, 246, 255), outline=(24, 24, 24, 255), width=5)
    # Black sleeves
    d.polygon([(115, 245), (72, 325), (105, 340), (130, 280)], fill=(22, 22, 22, 255))
    d.polygon([(245, 245), (288, 325), (255, 340), (230, 280)], fill=(22, 22, 22, 255))
    # Face & messy off-white hair
    d.ellipse((128, 108, 232, 224), fill=(244, 214, 200, 255), outline=(28, 28, 28, 255), width=4)
    d.ellipse((116, 64, 244, 160), fill=(244, 244, 242, 255), outline=(28, 28, 28, 255), width=4)
    d.polygon([(115, 118), (94, 148), (126, 152)], fill=(244, 244, 242, 255))
    d.polygon([(245, 118), (266, 148), (234, 152)], fill=(244, 244, 242, 255))
    # Protected muted interior green accent badge on shirt
    d.rectangle((162, 290, 198, 326), fill=(62, 132, 82, 255), outline=(20, 20, 20, 255), width=3)

    # Composite onto pure neon green screen (#00FF00) with genuine anti-aliased blending
    fg_np = np.asarray(fg, dtype=np.float32)
    alpha = fg_np[:, :, 3:4] / 255.0
    bg_rgb = np.zeros((h, w, 3), dtype=np.float32)
    bg_rgb[:, :, 1] = 255.0  # #00FF00
    comp_rgb = bg_rgb * (1.0 - alpha) + fg_np[:, :, :3] * alpha
    comp_bgr = np.clip(np.round(comp_rgb[:, :, ::-1]), 0, 255).astype(np.uint8)

    # Add an enclosed chroma-bright #00FF00 hole (like a magnifying glass / arm loop)
    cv2.circle(comp_bgr, (275, 215), 24, (0, 255, 0), thickness=-1)
    cv2.circle(comp_bgr, (275, 215), 26, (28, 28, 28), thickness=4, lineType=cv2.LINE_AA)
    return comp_bgr


def _run_self_test() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="key_sprite_selftest_"))
    try:
        # 1. Single synthetic green-screen sprite + interior muted accent + enclosed chroma hole
        src_bgr = _build_synthetic_white_hair_sprite()
        src_path = tmp_dir / "hero_green.png"
        out_path = tmp_dir / "hero_keyed.png"
        av_88 = tmp_dir / "avatar_88.png"
        av_256 = tmp_dir / "avatar_256.png"
        cv2.imwrite(str(src_path), src_bgr)

        info = process_single_sprite(
            src_path,
            out_path,
            bg_mode="auto",
            target_height=512,
            pad=16,
            circular_avatar_out=av_256,
            avatar_size=256,
        )
        assert info["effective_bg_mode"] == "green"
        assert info["height"] == 512
        assert float(info["mean_green_excess_edge"]) < 3.0, f"Spill too high: {info}"

        keyed_rgba = np.asarray(Image.open(out_path).convert("RGBA"))
        assert keyed_rgba[0, 0, 3] == 0, "Top-left corner not transparent"
        assert keyed_rgba[-1, -1, 3] == 0, "Bottom-right corner not transparent"

        # Verify enclosed pure #00FF00 hole was keyed out while muted green accent stayed opaque
        raw_rgba, raw_stats = key_image_rgba(src_bgr, bg_mode="green")
        assert float(raw_stats["mean_green_excess_edge"]) < 3.0
        assert raw_rgba[215, 275, 3] == 0, f"Enclosed chroma hole not keyed: alpha={raw_rgba[215, 275, 3]}"
        assert raw_rgba[308, 180, 3] == 255, f"Muted interior green accent damaged: alpha={raw_rgba[308, 180, 3]}"

        # Verify edge pixels on keyed sprite have zero green spill
        a_ch = keyed_rgba[:, :, 3]
        vis = a_ch > 0
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        edge_px = vis & ((a_ch < 255) | (cv2.erode(vis.astype(np.uint8), k3) == 0))
        r_e = keyed_rgba[:, :, 0].astype(np.float32)
        g_e = keyed_rgba[:, :, 1].astype(np.float32)
        b_e = keyed_rgba[:, :, 2].astype(np.float32)
        g_ex_edge = float(np.mean(np.maximum(0.0, g_e - 0.5 * (r_e + b_e))[edge_px]))
        assert g_ex_edge < 3.0, f"Final PNG edge green excess {g_ex_edge:.3f} >= 3.0"

        # Verify 88x88 circular avatar
        av88_img = make_circular_avatar(keyed_rgba, size=88, out_path=av_88)
        assert av88_img.size == (88, 88)
        av88_np = np.asarray(av88_img)
        assert av88_np[0, 0, 3] == 0 and av88_np[44, 44, 3] > 200

        # 2. Synthetic 2x2 grid slicing + keying
        cell = _build_synthetic_white_hair_sprite(240, 320)
        sheet = np.vstack([np.hstack([cell, cell]), np.hstack([cell, cell])])
        sheet_path = tmp_dir / "sheet_2x2.png"
        grid_dir = tmp_dir / "grid_out"
        cv2.imwrite(str(sheet_path), sheet)

        names = ["neutral", "yawning", "surprised", "faint_smile"]
        grid_res = process_grid_sheet(
            sheet_path,
            grid="2x2",
            out_dir=grid_dir,
            names=names,
            bg_mode="green",
            target_height=384,
            pad=12,
        )
        assert len(grid_res) == 4
        for item in grid_res:
            p = Path(str(item["output"]))
            assert p.exists() and item["height"] == 384
            assert float(item["mean_green_excess_edge"]) < 3.0
            im = np.asarray(Image.open(p).convert("RGBA"))
            assert im[0, 0, 3] == 0 and np.any(im[:, :, 3] == 255)

        print(
            json.dumps(
                {
                    "status": "ok",
                    "single_height": info["height"],
                    "single_edge_spill": round(g_ex_edge, 4),
                    "hole_alpha": int(raw_rgba[215, 275, 3]),
                    "accent_alpha": int(raw_rgba[308, 180, 3]),
                    "grid_count": len(grid_res),
                    "grid_max_edge_spill": max(float(x["mean_green_excess_edge"]) for x in grid_res),
                    "avatar_sizes": [88, 256],
                },
                ensure_ascii=False,
            )
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pro Chroma-Key, Despill & Grid-Slicer for 2D IP Sprites.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in chroma-key, despill, and 2x2 grid self-test")
    parser.add_argument("--input", help="Input sprite image or grid sheet")
    parser.add_argument("--output", help="Output PNG path (single sprite mode)")
    parser.add_argument("--grid", help="Grid dimensions COLSxROWS (e.g. 4x2, 2x2, 3x1)")
    parser.add_argument("--out-dir", help="Output directory (grid mode)")
    parser.add_argument("--names", help="Comma-separated output names for grid cells")
    parser.add_argument("--bg-mode", default="auto", choices=VALID_BG_MODES, help="Background mode (default: auto)")
    parser.add_argument("--target-height", type=int, default=None, help="Output height in px after crop+pad (default: 1024 single, 768 grid; 0 = keep cropped)")
    parser.add_argument("--pad", type=int, default=16, help="Transparent padding around cropped sprite in px")
    parser.add_argument("--circular-avatar-out", default=None, help="Optional PNG path (or dir in grid mode) for circular PIP head crop")
    parser.add_argument("--avatar-size", type=int, default=256, help="Circular PIP avatar square size in px (e.g. 88 or 256)")

    args = parser.parse_args(argv)
    if args.self_test:
        _run_self_test()
        return 0

    if not args.input:
        parser.print_help()
        return 1

    if args.grid:
        if not args.out_dir:
            parser.error("--out-dir is required when using --grid")
        t_height = 768 if args.target_height is None else (args.target_height if args.target_height > 0 else None)
        names = [s.strip() for s in args.names.split(",")] if args.names else None
        res = process_grid_sheet(
            args.input,
            grid=args.grid,
            out_dir=args.out_dir,
            names=names,
            bg_mode=args.bg_mode,
            target_height=t_height,
            pad=args.pad,
            circular_avatar_out=args.circular_avatar_out,
            avatar_size=args.avatar_size,
        )
        print(json.dumps({"status": "ok", "count": len(res), "sprites": res}, ensure_ascii=False))
        return 0

    if not args.output:
        parser.error("--output is required in single-sprite mode (or pass --grid)")
    t_height = 1024 if args.target_height is None else (args.target_height if args.target_height > 0 else None)
    res = process_single_sprite(
        args.input,
        args.output,
        bg_mode=args.bg_mode,
        target_height=t_height,
        pad=args.pad,
        circular_avatar_out=args.circular_avatar_out,
        avatar_size=args.avatar_size,
    )
    print(json.dumps({"status": "ok", **res}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

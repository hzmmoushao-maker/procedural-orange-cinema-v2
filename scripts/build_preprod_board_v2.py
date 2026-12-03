#!/usr/bin/env python3
"""build_preprod_board_v2.py — V2 Playable Interactive Pre-Production Director Board.

Generates two HTML targets from a declarative ``board.json`` specification:
  1. Standalone browser HTML (``--out``): zero-tint dark/light studio UI,
     interactive modality/backdrop/IP-form filters, base64-embedded thumbnails,
     AND per-card ``▶ 预演运镜`` toggle playing a live 60fps CSS-3D miniature
     animation simulating each beat's exact ``cameraMove`` + IP interaction indicator.
  2. T3 inline ``html_render`` HTML (``--inline-out``): uses T3 theme CSS vars
     (``--card``, ``--border``, ``--foreground``, ``--muted-foreground``, ``--radius``,
     ``--font-sans``, ``--font-mono``), ZERO outer background/border/padding/``vh``/``height:100%``,
     absolute local image paths, AND a crisp 3-Key-State SVG Camera Path Diagram
     (``起镜 → 推拉/摇移路径箭头 → 落镜``) on every 2D/2.5D beat card.

CLI Usage
---------
  python3 build_preprod_board_v2.py --board board.json --out preprod_board.html [--inline-out inline_board.html]
  python3 build_preprod_board_v2.py --self-test
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

ASPECT_CSS_MAP: dict[str, str] = {
    "16:9": "16 / 9",
    "3:4": "3 / 4",
    "9:16": "9 / 16",
    "4:5": "4 / 5",
    "1:1": "1 / 1",
}

BACKDROPS: dict[str, dict[str, str]] = {
    "daylight_paper": {
        "short": "亮纸",
        "label": "亮色纸面",
        "bg": "#F4F3EF",
        "fg": "#141414",
        "border": "#C9C8C2",
        "swatch": "#EFECE4",
    },
    "dark_studio": {
        "short": "暗棚",
        "label": "暗色演播室",
        "bg": "#141414",
        "fg": "#EDEDEC",
        "border": "#3A3A3A",
        "swatch": "#161616",
    },
    "video_backdrop": {
        "short": "视频底幕",
        "label": "视频底幕",
        "bg": "#272A2E",
        "fg": "#F2F2F2",
        "border": "#525860",
        "swatch": "#383D44",
    },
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

IP_FORMS: dict[str, dict[str, str]] = {
    "2d_interact": {
        "label": "2D交互",
        "badge_bg": "#F25114",
        "badge_fg": "#FFFFFF",
        "icon": "2D",
    },
    "pixel_2d": {
        "label": "像素小人",
        "badge_bg": "#EAEAEA",
        "badge_fg": "#141414",
        "icon": "PX",
    },
    "voxel_3d": {
        "label": "3D体素",
        "badge_bg": "#2B2B2B",
        "badge_fg": "#FFFFFF",
        "icon": "3D",
    },
    "corner_pip": {
        "label": "角落PIP",
        "badge_bg": "#525252",
        "badge_fg": "#FFFFFF",
        "icon": "PIP",
    },
    "exit": {
        "label": "退场",
        "badge_bg": "#1F1F1F",
        "badge_fg": "#A3A3A3",
        "icon": "OUT",
    },
}

IP_FORM_ALIASES: dict[str, str] = {
    "2d_interact": "2d_interact",
    "2d_interactive": "2d_interact",
    "2d_actor": "2d_interact",
    "2d": "2d_interact",
    "2d交互": "2d_interact",
    "pixel_2d": "pixel_2d",
    "pixel": "pixel_2d",
    "pixel_actor": "pixel_2d",
    "ip_pixel_actor": "pixel_2d",
    "像素小人": "pixel_2d",
    "2d像素": "pixel_2d",
    "2d像素小人": "pixel_2d",
    "head_hand": "pixel_2d",
    "big_head_small_hand": "pixel_2d",
    "大头小手": "pixel_2d",
    "voxel_3d": "voxel_3d",
    "3d_voxel": "voxel_3d",
    "voxel": "voxel_3d",
    "3d体素": "voxel_3d",
    "corner_pip": "corner_pip",
    "pip": "corner_pip",
    "pip_badge": "corner_pip",
    "角落pip": "corner_pip",
    "exit": "exit",
    "offstage": "exit",
    "none": "exit",
    "退场": "exit",
}

CAMERA_MOVE_PROFILES: dict[str, dict[str, str]] = {
    "CAM_CARD_TOUR": {
        "anim_class": "cam-card-tour",
        "zh": "全景推近卡1 → 横摇至卡2",
        "s1_label": "起镜 1.0x",
        "s2_label": "推入+横移",
        "s3_label": "落镜 1.85x",
        "arrow": "push-pan",
    },
    "CAM_MACRO_DOC": {
        "anim_class": "cam-macro-doc",
        "zh": "斜角透视俯仰 + 文献缓推高亮",
        "s1_label": "起镜 斜角",
        "s2_label": "微距推扫",
        "s3_label": "高亮悬浮",
        "arrow": "tilt-zoom",
    },
    "CAM_WHIP_PAN": {
        "anim_class": "cam-whip-pan",
        "zh": "定格 → 高速甩镜残影 → 急停落位",
        "s1_label": "起镜 锚定",
        "s2_label": "高速甩镜",
        "s3_label": "落镜 急停",
        "arrow": "whip",
    },
    "CAM_CRASH_PORTAL": {
        "anim_class": "cam-crash-portal",
        "zh": "急速纵深穿门推镜 (1.0x → 2.3x)",
        "s1_label": "起镜 1.0x",
        "s2_label": "穿门急推",
        "s3_label": "落镜 2.3x",
        "arrow": "crash",
    },
    "CAM_SCREEN_DRAWER": {
        "anim_class": "cam-screen-drawer",
        "zh": "录屏微推 + 磨砂原理抽屉滑入",
        "s1_label": "起镜 实操",
        "s2_label": "抽屉滑出",
        "s3_label": "落镜 拆解",
        "arrow": "drawer",
    },
    "CAM_HORIZON_SCROLL": {
        "anim_class": "cam-horizon-scroll",
        "zh": "地平线多层视差横移推轨",
        "s1_label": "起镜 左端",
        "s2_label": "视差横轨",
        "s3_label": "落镜 右端",
        "arrow": "horizon",
    },
}


def _find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin" / name
    if local.exists():
        return str(local)
    return name


def _normalize_hex(hex_str: str | None, default: str = "#F25114") -> str:
    raw = (hex_str or default).strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", raw):
        return raw.upper()
    if re.fullmatch(r"[0-9A-Fa-f]{6}", raw):
        return f"#{raw.upper()}"
    return default


def _safe_slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", text.strip())
    return cleaned.strip("_") or "item"


def _probe_video_duration(video_path: Path) -> float | None:
    ffprobe = _find_bin("ffprobe")
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return None
    try:
        val = float(res.stdout.strip())
        return val if val > 0 else None
    except ValueError:
        return None


def _extract_video_thumb(video_path: Path, thumb_path: Path, time_s: float | None = None) -> Path:
    ffmpeg = _find_bin("ffmpeg")
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    dur = _probe_video_duration(video_path)
    seek_s = 0.0 if time_s is None else max(0.0, float(time_s))
    if time_s is None and dur is not None:
        seek_s = min(0.5, max(0.0, dur * 0.35))
    elif dur is not None and seek_s >= dur:
        seek_s = max(0.0, dur - 0.08)

    cmd = [ffmpeg, "-y", "-ss", f"{seek_s:.3f}", "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(thumb_path)]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not thumb_path.exists() or thumb_path.stat().st_size == 0:
        cmd_fb = [ffmpeg, "-y", "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(thumb_path)]
        res_fb = subprocess.run(cmd_fb, capture_output=True, text=True, check=False)
        if res_fb.returncode != 0 or not thumb_path.exists() or thumb_path.stat().st_size == 0:
            raise RuntimeError(f"Failed to extract thumbnail from {video_path}:\n{res.stderr or res_fb.stderr}")
    return thumb_path


def _resolve_local_path(raw: str | None, search_roots: list[Path]) -> Path | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or s.startswith(("http://", "https://", "data:")):
        return None
    p = Path(s).expanduser()
    if p.is_absolute():
        return p
    for root in search_roots:
        cand = (root / p).resolve()
        if cand.exists():
            return cand
    return (search_roots[0] / p).resolve() if search_roots else p.resolve()


def _parse_norm_rect(raw: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return None
    try:
        x, y, w, h = (float(v) for v in raw)
    except (TypeError, ValueError):
        return None
    x = max(0.0, min(1.0, x))
    y = max(0.0, min(1.0, y))
    w = max(0.01, min(1.0 - x, w))
    h = max(0.01, min(1.0 - y, h))
    return (x, y, w, h)


def _format_speed_badge(speed: Any) -> str | None:
    if speed is None:
        return None
    try:
        val = float(speed)
    except (TypeError, ValueError):
        return None
    if val <= 0 or abs(val - 1.0) < 1e-3:
        return None
    num = f"{int(round(val))}" if abs(val - round(val)) < 1e-3 else f"{val:.1f}".rstrip("0").rstrip(".")
    return f"{num}× 加速"


def _encode_image_src(resolved: Path | None, raw_ref: str | None, standalone: bool) -> str | None:
    if raw_ref and raw_ref.strip().startswith(("http://", "https://", "data:")):
        return raw_ref.strip()
    if resolved is None or not resolved.exists() or not resolved.is_file():
        return None
    if not standalone:
        return str(resolved.resolve())
    mime, _ = mimetypes.guess_type(str(resolved))
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    b64 = base64.b64encode(resolved.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _norm_backdrop(raw: Any, fallback_theme: str, modality: str) -> str:
    if raw:
        key = BACKDROP_ALIASES.get(str(raw).strip().lower())
        if key:
            return key
    if modality == "footage":
        return "video_backdrop"
    if fallback_theme == "daylight":
        return "daylight_paper"
    return "dark_studio"


def _norm_ip_form(raw: Any, modality: str) -> str:
    if raw:
        key = IP_FORM_ALIASES.get(str(raw).strip().lower())
        if key:
            return key
    if modality == "3d_drama":
        return "voxel_3d"
    if modality == "footage":
        return "corner_pip"
    return "2d_interact"


def _infer_camera_move(raw_cam: Any, modality: str, ip_form: str) -> str:
    if isinstance(raw_cam, dict):
        ctype = str(raw_cam.get("type") or raw_cam.get("preset") or "").strip().lower()
        mapping = {
            "whip_pan": "CAM_WHIP_PAN",
            "crash_zoom": "CAM_CRASH_PORTAL",
            "orbit_fold": "CAM_CRASH_PORTAL",
            "tilt": "CAM_MACRO_DOC",
            "pan": "CAM_HORIZON_SCROLL",
            "push": "CAM_CARD_TOUR",
            "pull": "CAM_CARD_TOUR",
        }
        if ctype in mapping:
            return mapping[ctype]
        if ctype:
            return ctype.upper()
    if raw_cam and str(raw_cam).strip():
        return str(raw_cam).strip().upper()
    if modality == "source_doc":
        return "CAM_MACRO_DOC"
    if modality == "footage":
        return "CAM_SCREEN_DRAWER"
    if ip_form == "voxel_3d":
        return "CAM_CRASH_PORTAL"
    return "CAM_CARD_TOUR"


def _camera_profile(camera_move: str) -> dict[str, str]:
    if camera_move in CAMERA_MOVE_PROFILES:
        return CAMERA_MOVE_PROFILES[camera_move]
    upper = camera_move.upper()
    if "DOC" in upper or "MACRO" in upper:
        return CAMERA_MOVE_PROFILES["CAM_MACRO_DOC"]
    if "WHIP" in upper:
        return CAMERA_MOVE_PROFILES["CAM_WHIP_PAN"]
    if "CRASH" in upper or "PORTAL" in upper:
        return CAMERA_MOVE_PROFILES["CAM_CRASH_PORTAL"]
    if "DRAWER" in upper or "SCREEN" in upper:
        return CAMERA_MOVE_PROFILES["CAM_SCREEN_DRAWER"]
    if "HORIZON" in upper or "SCROLL" in upper:
        return CAMERA_MOVE_PROFILES["CAM_HORIZON_SCROLL"]
    return CAMERA_MOVE_PROFILES["CAM_CARD_TOUR"]


def _prepare_board_data(spec: dict[str, Any], spec_dir: Path, thumbs_dir: Path) -> dict[str, Any]:
    search_roots = [spec_dir, Path.cwd()]
    meta = spec.get("meta") if isinstance(spec.get("meta"), dict) else {}
    look = spec.get("look") if isinstance(spec.get("look"), dict) else {}
    treatment = spec.get("treatment") if isinstance(spec.get("treatment"), dict) else {}

    accent_hex = _normalize_hex(spec.get("accent_hex") or look.get("accentHex"), "#F25114")
    theme = str(spec.get("theme") or look.get("backdrop") or meta.get("defaultBackdrop") or "dark_studio").strip().lower()
    if theme not in ("darkroom", "dark_studio", "dark", "daylight", "daylight_paper", "mixed", "video_backdrop"):
        theme = "dark_studio"
    aspect = str(spec.get("aspect") or meta.get("aspect") or "16:9").strip()
    aspect_css = ASPECT_CSS_MAP.get(aspect, "16 / 9")

    raw_beats = spec.get("beats") or []
    beats_out: list[dict[str, Any]] = []
    max_end = 0.0
    for idx, raw_b in enumerate(raw_beats):
        b = dict(raw_b)
        bid = str(b.get("id") or f"B{idx + 1:02d}")
        start_s = float(b.get("start_s", 0.0))
        end_s = float(b.get("end_s", start_s))
        if end_s < start_s:
            end_s = start_s
        max_end = max(max_end, end_s)

        modality = str(b.get("modality") or "").strip().lower()
        backdrop = _norm_backdrop(b.get("backdrop"), theme, modality)
        ip_form = _norm_ip_form(b.get("ipForm") or b.get("ip_form"), modality)
        if not modality:
            modality = "footage" if backdrop == "video_backdrop" else ("3d_drama" if ip_form == "voxel_3d" else "motion_2d")

        camera_move = _infer_camera_move(b.get("cameraMove") or b.get("camera_move"), modality, ip_form)
        ip_interaction = str(
            b.get("ipInteraction")
            or b.get("ipInteractionPlan")
            or b.get("interactionPlan")
            or b.get("ip_interaction")
            or ""
        ).strip()

        is_2d_25d = (
            modality in ("motion_2d", "source_doc", "footage")
            or ip_form in ("2d_interact", "pixel_2d", "corner_pip")
            or bool(b.get("cameraMove") or b.get("camera_move"))
        )

        preview_raw = b.get("previewImage")
        resolved_preview = _resolve_local_path(preview_raw, search_roots)
        auto_thumb: Path | None = None

        if (resolved_preview is None or not resolved_preview.exists()) and b.get("sourceVideo"):
            src_vid = _resolve_local_path(str(b["sourceVideo"]), search_roots)
            if src_vid is not None and src_vid.exists():
                thumb_out = thumbs_dir / f"{_safe_slug(bid)}_{idx:02d}_thumb.png"
                auto_thumb = _extract_video_thumb(src_vid, thumb_out, b.get("videoTimeS"))
                resolved_preview = auto_thumb

        todo_raw = b.get("recordingTodo")
        todo_items: list[str] = []
        if isinstance(todo_raw, str) and todo_raw.strip():
            todo_items = [todo_raw.strip()]
        elif isinstance(todo_raw, list):
            todo_items = [str(item).strip() for item in todo_raw if str(item).strip()]

        beats_out.append({
            "id": bid,
            "start_s": start_s,
            "end_s": end_s,
            "dur_s": max(0.0, end_s - start_s),
            "modality": modality,
            "backdrop": backdrop,
            "ipForm": ip_form,
            "cameraMove": camera_move,
            "ipInteraction": ip_interaction,
            "is_2d_25d": is_2d_25d,
            "title": str(b.get("title") or bid),
            "vo": str(b.get("vo") or ""),
            "visualNote": str(b.get("visualNote") or ""),
            "preview_raw": str(preview_raw) if preview_raw else None,
            "preview_path": resolved_preview,
            "auto_thumb_path": auto_thumb,
            "spotlightRect": _parse_norm_rect(b.get("spotlightRect")),
            "highlightRect": _parse_norm_rect(b.get("highlightRect")),
            "translateZh": str(b.get("translateZh")).strip() if b.get("translateZh") else None,
            "recordingTodo": todo_items,
            "speedBadge": _format_speed_badge(b.get("speed")),
        })

    duration_s = float(spec.get("duration_s") or meta.get("duration_s") or 0.0)
    if duration_s <= 0.0:
        duration_s = max(max_end, 1.0)

    raw_assets = spec.get("assets") or {}
    if isinstance(raw_assets, list):
        bucketed: dict[str, list[dict[str, Any]]] = {
            "ready_user": [],
            "collected_web": [],
            "pending_ip_cutouts": [],
            "voxel_and_ai_slots": [],
        }
        for item in raw_assets:
            if not isinstance(item, dict):
                continue
            row = dict(item)
            if "name" not in row and "id" in row:
                row["name"] = row["id"]
            if "path" not in row and "localPath" in row:
                row["path"] = row["localPath"]
            if "note" not in row and "purpose" in row:
                row["note"] = row["purpose"]
            kind_l = str(row.get("kind") or "").lower()
            stat_l = str(row.get("status") or "").lower()
            if kind_l in ("ip_2d_bespoke", "ip_pixel_actor", "ip_head_hand", "ip_pip_badge") or stat_l == "needs_keying":
                bucketed["pending_ip_cutouts"].append(row)
            elif kind_l in ("ip_voxel_rig", "ai_clip_slot"):
                bucketed["voxel_and_ai_slots"].append(row)
            elif stat_l == "web_collected" or kind_l in ("source_doc", "video_backdrop"):
                bucketed["collected_web"].append(row)
            else:
                bucketed["ready_user"].append(row)
        raw_assets = bucketed

    def _normalize_asset_list(raw_list: list[Any], bucket: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for a_idx, raw_a in enumerate(raw_list):
            a = dict(raw_a)
            p_raw = a.get("previewImage")
            resolved_p = _resolve_local_path(p_raw, search_roots)
            path_str = str(a.get("path") or "").strip()
            if (resolved_p is None or not resolved_p.exists()) and path_str:
                cand = _resolve_local_path(path_str, search_roots)
                if cand is not None and cand.exists():
                    if cand.suffix.lower() in IMAGE_SUFFIXES:
                        resolved_p = cand
                    elif cand.suffix.lower() in VIDEO_SUFFIXES:
                        thumb_out = thumbs_dir / f"asset_{bucket}_{a_idx:02d}_thumb.png"
                        resolved_p = _extract_video_thumb(cand, thumb_out, None)
            out.append({
                "name": str(a.get("name") or f"Asset {a_idx + 1}"),
                "kind": str(a.get("kind") or ""),
                "path": path_str,
                "sourceUrl": str(a.get("sourceUrl") or "").strip(),
                "targetBeat": str(a.get("targetBeat") or a.get("beat") or "").strip(),
                "status": str(a.get("status") or "").strip(),
                "note": str(a.get("note") or "").strip(),
                "pose": str(a.get("pose") or "").strip(),
                "keyTarget": str(a.get("keyTarget") or a.get("greenscreen") or "").strip(),
                "anchorProp": str(a.get("anchorProp") or a.get("handoffProp") or "").strip(),
                "engineSlot": str(a.get("engine") or a.get("slotType") or "").strip(),
                "prompt": str(a.get("prompt") or "").strip(),
                "targetDurS": a.get("duration_s") or a.get("targetDurS"),
                "preview_raw": str(p_raw) if p_raw else None,
                "preview_path": resolved_p,
            })
        return out

    ready_list = _normalize_asset_list(list(raw_assets.get("ready_user") or []), "ready_user")
    web_list = _normalize_asset_list(list(raw_assets.get("collected_web") or []), "collected_web")
    cutout_raw = list(raw_assets.get("pending_ip_cutouts") or [])
    slot_raw = list(raw_assets.get("voxel_and_ai_slots") or [])

    # Backwards-compat: route legacy pending_gen items cleanly if v2 keys were omitted
    for item in raw_assets.get("pending_gen") or []:
        kind_l = str(item.get("kind") or "").lower()
        if any(tok in kind_l for tok in ("2d", "cutout", "ip", "sprite", "hand", "pixel")):
            cutout_raw.append(item)
        else:
            slot_raw.append(item)

    assets_out = {
        "ready_user": ready_list,
        "collected_web": web_list,
        "pending_ip_cutouts": _normalize_asset_list(cutout_raw, "pending_ip_cutouts"),
        "voxel_and_ai_slots": _normalize_asset_list(slot_raw, "voxel_and_ai_slots"),
    }

    return {
        "title": str(spec.get("title") or meta.get("title") or "V2 导演视觉预演板"),
        "aspect": aspect,
        "aspect_css": aspect_css,
        "duration_s": duration_s,
        "theme": theme,
        "accent_hex": accent_hex,
        "creativeThesis": str(spec.get("creativeThesis") or treatment.get("coreConflict") or ""),
        "beats": beats_out,
        "assets": assets_out,
    }


def _render_svg_overlay(beat: dict[str, Any], accent_hex: str) -> str:
    layers: list[str] = []
    spot = beat.get("spotlightRect")
    hl = beat.get("highlightRect")
    if spot:
        x, y, w, h = (v * 100.0 for v in spot)
        uid = _safe_slug(beat["id"])
        layers.append(
            f'<defs><mask id="spot-mask-{uid}">'
            f'<rect x="0" y="0" width="100" height="100" fill="white"/>'
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="1.4" fill="black"/>'
            f"</mask></defs>"
            f'<rect x="0" y="0" width="100" height="100" fill="rgba(0,0,0,0.44)" mask="url(#spot-mask-{uid})"/>'
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="1.4" '
            f'fill="none" stroke="{accent_hex}" stroke-width="1.4" stroke-dasharray="3.2 2"/>'
        )
    if hl:
        x, y, w, h = (v * 100.0 for v in hl)
        layers.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="0.8" '
            f'fill="{accent_hex}" fill-opacity="0.34" stroke="{accent_hex}" stroke-width="1.1"/>'
        )
    if not layers:
        return ""
    return f'<svg class="thumb-overlay" viewBox="0 0 100 100" preserveAspectRatio="none">{"".join(layers)}</svg>'


def _render_camera_path_svg(beat: dict[str, Any], accent_hex: str) -> str:
    """Render a crisp 3-Key-State SVG Camera Path Diagram (起镜 → 路径箭头 → 落镜)."""
    prof = _camera_profile(beat["cameraMove"])
    arrow_kind = prof["arrow"]
    s1 = html.escape(prof["s1_label"])
    s2 = html.escape(prof["s2_label"])
    s3 = html.escape(prof["s3_label"])
    cam_name = html.escape(beat["cameraMove"])
    ip_tag = html.escape(IP_FORMS[beat["ipForm"]]["icon"])

    # Trajectory primitives in panel 2 (middle 100..200)
    if arrow_kind == "whip":
        mid_svg = (
            f'<line x1="114" y1="31" x2="184" y2="31" stroke="{accent_hex}" stroke-width="2.4"/>'
            f'<line x1="118" y1="25" x2="170" y2="25" stroke="{accent_hex}" stroke-width="1" opacity="0.5"/>'
            f'<line x1="118" y1="37" x2="170" y2="37" stroke="{accent_hex}" stroke-width="1" opacity="0.5"/>'
            f'<polygon points="184,31 175,26 175,36" fill="{accent_hex}"/>'
        )
    elif arrow_kind == "crash":
        mid_svg = (
            f'<rect x="122" y="15" width="56" height="32" rx="2" fill="none" stroke="currentColor" stroke-opacity="0.45" stroke-dasharray="2 2"/>'
            f'<rect x="137" y="22" width="26" height="18" rx="2" fill="none" stroke="{accent_hex}" stroke-width="1.6"/>'
            f'<line x1="124" y1="17" x2="137" y2="22" stroke="{accent_hex}" stroke-width="1.3"/>'
            f'<line x1="176" y1="45" x2="163" y2="40" stroke="{accent_hex}" stroke-width="1.3"/>'
        )
    elif arrow_kind == "tilt-zoom":
        mid_svg = (
            f'<polygon points="122,43 134,19 178,19 166,43" fill="none" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>'
            f'<rect x="134" y="27" width="32" height="6" rx="1" fill="{accent_hex}" fill-opacity="0.65"/>'
            f'<path d="M126 39 Q150 28 173 23" fill="none" stroke="{accent_hex}" stroke-width="1.8"/>'
            f'<polygon points="175,22 167,21 170,27" fill="{accent_hex}"/>'
        )
    elif arrow_kind == "drawer":
        mid_svg = (
            f'<rect x="116" y="17" width="44" height="28" rx="2" fill="none" stroke="currentColor" stroke-opacity="0.45"/>'
            f'<rect x="150" y="15" width="34" height="32" rx="2" fill="{accent_hex}" fill-opacity="0.22" stroke="{accent_hex}" stroke-width="1.4"/>'
            f'<line x1="184" y1="31" x2="156" y2="31" stroke="{accent_hex}" stroke-width="1.8"/>'
            f'<polygon points="154,31 162,27 162,35" fill="{accent_hex}"/>'
        )
    elif arrow_kind == "horizon":
        mid_svg = (
            f'<line x1="112" y1="36" x2="188" y2="36" stroke="currentColor" stroke-opacity="0.45" stroke-width="1"/>'
            f'<rect x="122" y="21" width="16" height="13" rx="1" fill="none" stroke="currentColor" stroke-opacity="0.5"/>'
            f'<rect x="160" y="19" width="18" height="15" rx="1" fill="none" stroke="{accent_hex}" stroke-width="1.4"/>'
            f'<line x1="128" y1="42" x2="174" y2="42" stroke="{accent_hex}" stroke-width="1.8"/>'
            f'<polygon points="176,42 168,38 168,46" fill="{accent_hex}"/>'
        )
    else:  # push-pan
        mid_svg = (
            f'<rect x="118" y="18" width="22" height="16" rx="1.5" fill="none" stroke="currentColor" stroke-opacity="0.55"/>'
            f'<rect x="158" y="20" width="26" height="20" rx="1.5" fill="none" stroke="{accent_hex}" stroke-width="1.5"/>'
            f'<path d="M140 26 C148 26, 150 30, 156 30" fill="none" stroke="{accent_hex}" stroke-width="1.8"/>'
            f'<polygon points="158,30 151,26 151,34" fill="{accent_hex}"/>'
        )

    return (
        f'<div class="cam-diagram" aria-label="3-Key-State Camera Path {cam_name}">'
        f'<div class="cam-diag-head"><span>起镜 → 路径 → 落镜</span><code>{cam_name}</code></div>'
        f'<svg class="cam-svg" viewBox="0 0 300 66" width="100%" height="66">'
        # Panel 1: Start state
        f'<rect x="4" y="6" width="88" height="44" rx="4" fill="none" stroke="currentColor" stroke-opacity="0.32"/>'
        f'<rect x="14" y="13" width="68" height="30" rx="2" fill="none" stroke="currentColor" stroke-opacity="0.55" stroke-dasharray="2.5 2"/>'
        f'<circle cx="24" cy="36" r="4.5" fill="{accent_hex}"/>'
        f'<text x="48" y="61" text-anchor="middle" font-size="9" fill="currentColor" opacity="0.82">{s1}</text>'
        # Connector 1->2
        f'<line x1="94" y1="28" x2="104" y2="28" stroke="{accent_hex}" stroke-width="1.4"/>'
        # Panel 2: Motion trajectory
        f'<rect x="106" y="6" width="88" height="44" rx="4" fill="{accent_hex}" fill-opacity="0.06" stroke="{accent_hex}" stroke-opacity="0.5"/>'
        f'{mid_svg}'
        f'<text x="150" y="61" text-anchor="middle" font-size="9" font-weight="700" fill="{accent_hex}">{s2}</text>'
        # Connector 2->3
        f'<line x1="196" y1="28" x2="206" y2="28" stroke="{accent_hex}" stroke-width="1.4"/>'
        # Panel 3: End state
        f'<rect x="208" y="6" width="88" height="44" rx="4" fill="none" stroke="{accent_hex}" stroke-width="1.2"/>'
        f'<rect x="223" y="14" width="58" height="28" rx="2" fill="{accent_hex}" fill-opacity="0.16" stroke="{accent_hex}" stroke-width="1.4"/>'
        f'<text x="252" y="31" text-anchor="middle" font-size="9" font-weight="700" fill="currentColor">{ip_tag}</text>'
        f'<text x="252" y="61" text-anchor="middle" font-size="9" fill="currentColor" opacity="0.82">{s3}</text>'
        f'</svg></div>'
    )


def _render_live_preview_stage(beat: dict[str, Any], accent_hex: str) -> str:
    """Render CSS-3D miniature stage inside standalone thumbnail box for ▶ 预演运镜."""
    prof = _camera_profile(beat["cameraMove"])
    bd = BACKDROPS[beat["backdrop"]]
    ip = IP_FORMS[beat["ipForm"]]
    cam_label = html.escape(beat["cameraMove"])
    ip_act = html.escape(beat["ipInteraction"] or ip["label"])
    return (
        f'<div class="cam-stage {prof["anim_class"]}" data-backdrop="{beat["backdrop"]}" '
        f'style="--stage-bg:{bd["bg"]};--stage-fg:{bd["fg"]};--stage-accent:{accent_hex};">'
        f'<div class="cam-world">'
        f'<div class="mini-grid"></div>'
        f'<div class="mini-card card-a"><span class="mc-tag">CARD 1</span><span class="mc-bar"></span><span class="mc-bar short"></span></div>'
        f'<div class="mini-card card-b"><span class="mc-tag">CARD 2</span><span class="mc-accent"></span><span class="mc-bar"></span></div>'
        f'<div class="mini-drawer"><span>FROSTED DRAWER</span></div>'
        f'<div class="mini-portal"></div>'
        f'</div>'
        f'<div class="mini-ip-actor ip-{beat["ipForm"]}" title="{ip_act}">'
        f'<span class="ip-dot"></span><span class="ip-tag">{html.escape(ip["label"])}</span>'
        f'</div>'
        f'<div class="stage-hud">'
        f'<span class="hud-cam">{cam_label}</span>'
        f'<span class="hud-hint">{html.escape(prof["zh"])}</span>'
        f'</div>'
        f'</div>'
    )


def _render_recording_todo_block(beat: dict[str, Any], accent_hex: str, compact: bool = False) -> str:
    items = beat.get("recordingTodo") or []
    dur_s = beat.get("dur_s", 0.0)
    lis = "".join(f"<li>{html.escape(item)}</li>" for item in items) or "<li>待补充录屏操作步骤</li>"
    cls = "todo-box todo-inline" if compact else "todo-box"
    return (
        f'<div class="{cls}" style="border-color:{accent_hex};">'
        f'<div class="todo-head"><span class="todo-badge" style="background:{accent_hex};color:#fff;">待录屏动作清单</span>'
        f'<span class="todo-dur">目标时长 {dur_s:.1f}s</span></div>'
        f'<ul class="todo-list">{lis}</ul></div>'
    )


def _render_board_html(data: dict[str, Any], standalone: bool) -> str:
    accent = data["accent_hex"]
    theme = data["theme"]
    dur_total = data["duration_s"]
    beats = data["beats"]
    assets = data["assets"]

    backdrop_stats: dict[str, dict[str, float]] = {k: {"count": 0.0, "sec": 0.0} for k in BACKDROPS}
    ip_stats: dict[str, dict[str, float]] = {k: {"count": 0.0, "sec": 0.0} for k in IP_FORMS}
    for b in beats:
        backdrop_stats[b["backdrop"]]["count"] += 1
        backdrop_stats[b["backdrop"]]["sec"] += b["dur_s"]
        ip_stats[b["ipForm"]]["count"] += 1
        ip_stats[b["ipForm"]]["sec"] += b["dur_s"]

    # 01 Pacing & Modality Ribbon
    ribbon_segs: list[str] = []
    for b in beats:
        bd = BACKDROPS[b["backdrop"]]
        ip = IP_FORMS[b["ipForm"]]
        left_pct = max(0.0, min(100.0, (b["start_s"] / dur_total) * 100.0))
        width_pct = max(0.8, min(100.0 - left_pct, (b["dur_s"] / dur_total) * 100.0))
        seg_bg = accent if b["ipForm"] == "2d_interact" else ("#3A3A3A" if b["backdrop"] == "dark_studio" else ("#E4E2DC" if b["backdrop"] == "daylight_paper" else "#525860"))
        seg_fg = "#FFFFFF" if seg_bg != "#E4E2DC" else "#141414"
        tip = html.escape(
            f'{b["id"]} · {b["title"]} [{bd["label"]} × {ip["label"]} × {b["cameraMove"]}] ({b["start_s"]:.1f}s–{b["end_s"]:.1f}s)'
        )
        short_id = html.escape(b["id"]) if width_pct >= 4.2 else ""
        ribbon_segs.append(
            f'<button type="button" class="ribbon-seg" data-beat-id="{html.escape(b["id"])}" '
            f'data-backdrop="{b["backdrop"]}" data-ip-form="{b["ipForm"]}" title="{tip}" '
            f'style="left:{left_pct:.3f}%;width:{width_pct:.3f}%;background:{seg_bg};'
            f'color:{seg_fg};border-color:{bd["border"]};">{short_id}</button>'
        )

    # Backdrop & IP Form filter/distribution badges (ZERO rigid quota warnings)
    backdrop_chips: list[str] = []
    for bk, bm in BACKDROPS.items():
        cnt = int(backdrop_stats[bk]["count"])
        sec = backdrop_stats[bk]["sec"]
        sw = f'<span class="mod-swatch" style="background:{bm["swatch"]};border-color:{bm["border"]};"></span>'
        if standalone:
            backdrop_chips.append(
                f'<button type="button" class="filter-btn" data-filter-group="backdrop" data-filter-val="{bk}">'
                f'{sw}{html.escape(bm["label"])} ({cnt}拍 · {sec:.1f}s)</button>'
            )
        else:
            backdrop_chips.append(
                f'<span class="legend-chip">{sw}{html.escape(bm["label"])} · {cnt}拍 ({sec:.1f}s)</span>'
            )

    ip_chips: list[str] = []
    for ik, im in IP_FORMS.items():
        cnt = int(ip_stats[ik]["count"])
        sec = ip_stats[ik]["sec"]
        if ik == "exit" and cnt == 0:
            continue
        pill = f'<span class="ip-mini-dot" style="background:{im["badge_bg"]};color:{im["badge_fg"]};">{html.escape(im["icon"])}</span>'
        if standalone:
            ip_chips.append(
                f'<button type="button" class="filter-btn" data-filter-group="ip" data-filter-val="{ik}">'
                f'{pill}{html.escape(im["label"])} ({cnt}拍 · {sec:.1f}s)</button>'
            )
        else:
            ip_chips.append(
                f'<span class="legend-chip">{pill}{html.escape(im["label"])} · {cnt}拍 ({sec:.1f}s)</span>'
            )

    all_btn = (
        f'<button type="button" class="filter-btn active" data-filter-group="all" data-filter-val="all">'
        f'全部 ({len(beats)} 拍 · {dur_total:.1f}s)</button>'
        if standalone
        else ""
    )

    # 02 Interactive Beat Cards Grid
    beat_cards: list[str] = []
    for b in beats:
        bd = BACKDROPS[b["backdrop"]]
        ip = IP_FORMS[b["ipForm"]]
        img_src = _encode_image_src(b["preview_path"], b["preview_raw"], standalone=standalone)
        overlay_svg = _render_svg_overlay(b, accent)
        todo_items = b["recordingTodo"]

        preview_btn = ""
        stage_html = ""
        if standalone and b["is_2d_25d"]:
            preview_btn = (
                f'<button type="button" class="preview-toggle-btn" aria-pressed="false" '
                f'data-beat-id="{html.escape(b["id"])}">▶ 预演运镜</button>'
            )
            stage_html = _render_live_preview_stage(b, accent)

        if img_src:
            media_inner = f'<img src="{html.escape(img_src)}" alt="{html.escape(b["title"])}" loading="lazy"/>{overlay_svg}'
        elif b["modality"] == "footage" and todo_items:
            media_inner = _render_recording_todo_block(b, accent, compact=False)
        else:
            media_inner = (
                f'<div class="thumb-placeholder" style="background:{bd["bg"]};color:{bd["fg"]};">'
                f'<span class="ph-cam">{html.escape(b["cameraMove"])}</span>'
                f'<span class="ph-sub">{html.escape(bd["label"])} × {html.escape(ip["label"])}</span>'
                f'</div>{overlay_svg}'
            )

        thumb_cls = "thumb-wrap thumb-todo-slot" if (not img_src and b["modality"] == "footage" and todo_items) else "thumb-wrap"
        media_html = (
            f'<div class="{thumb_cls}" style="aspect-ratio:{data["aspect_css"]};">'
            f'{media_inner}{stage_html}{preview_btn}</div>'
        )
        todo_extra = _render_recording_todo_block(b, accent, compact=True) if (img_src and todo_items) else ""

        speed_chip = (
            f'<span class="meta-chip speed-chip">{html.escape(b["speedBadge"])}</span>'
            if b["speedBadge"]
            else ""
        )
        zh_chip = (
            f'<div class="zh-chip" style="border-left:3px solid {accent};">'
            f'<span class="zh-tag" style="background:{accent};color:#fff;">EN→ZH</span>'
            f'<span>{html.escape(b["translateZh"])}</span></div>'
            if b["translateZh"]
            else ""
        )
        ip_plan_html = (
            f'<div class="ip-plan-box"><span class="ip-plan-label">IP 交互</span>'
            f'<span>{html.escape(b["ipInteraction"])}</span></div>'
            if b["ipInteraction"]
            else ""
        )
        cam_diag_html = _render_camera_path_svg(b, accent) if (not standalone and b["is_2d_25d"]) else ""
        vo_html = f'<p class="beat-vo">“{html.escape(b["vo"])}”</p>' if b["vo"] else ""
        note_html = f'<p class="beat-note">{html.escape(b["visualNote"])}</p>' if b["visualNote"] else ""

        beat_cards.append(
            f'<article class="beat-card" id="beat-{html.escape(_safe_slug(b["id"]))}" '
            f'data-beat-id="{html.escape(b["id"])}" data-backdrop="{b["backdrop"]}" data-ip-form="{b["ipForm"]}">'
            f"{media_html}"
            f'<div class="card-body">'
            f'<div class="card-badges">'
            f'<span class="bd-pill" style="background:{bd["bg"]};color:{bd["fg"]};border:1px solid {bd["border"]};">{html.escape(bd["short"])}</span>'
            f'<span class="ip-pill" style="background:{ip["badge_bg"]};color:{ip["badge_fg"]};">{html.escape(ip["label"])}</span>'
            f'<span class="cam-pill">{html.escape(b["cameraMove"])}</span>'
            f'<span class="time-pill">{b["start_s"]:.1f}s–{b["end_s"]:.1f}s</span>'
            f"{speed_chip}"
            f"</div>"
            f'<h3 class="beat-title"><span class="beat-id">{html.escape(b["id"])}</span> {html.escape(b["title"])}</h3>'
            f"{cam_diag_html}{ip_plan_html}{zh_chip}{todo_extra}{vo_html}{note_html}"
            f"</div></article>"
        )

    # 03 Four-Column Asset Readiness Matrix
    asset_cols_spec = [
        ("ready_user", "✅ 已就绪素材", "IP Master / 用户 VO 配音 / 实操录屏"),
        ("collected_web", "🌐 已搜集图文与视频底幕", "论文网页截图 / 发布会与商业视频底幕（带来源 URL）"),
        ("pending_ip_cutouts", "✂️ 待生成 2D IP 交互抠图清单", "按拍列出：三视图交互姿势 / 绿幕抠像目标 / 接物锚点"),
        ("voxel_and_ai_slots", "🧊 3D 体素 & AI 短演绎槽位", "Three.js / Blender 体素镜头 + Flow / Omni Flash 1.2 首帧槽位"),
    ]
    asset_cols_html: list[str] = []
    for key, col_title, col_desc in asset_cols_spec:
        items = assets[key]
        cards: list[str] = []
        for item in items:
            a_src = _encode_image_src(item["preview_path"], item["preview_raw"], standalone=standalone)
            thumb = (
                f'<div class="asset-thumb"><img src="{html.escape(a_src)}" alt="{html.escape(item["name"])}" loading="lazy"/></div>'
                if a_src
                else ""
            )
            sub_tags: list[str] = []
            if item["targetBeat"]:
                sub_tags.append(f'<span class="asset-tag asset-beat">Beat {html.escape(item["targetBeat"])}</span>')
            if item["kind"]:
                sub_tags.append(f'<span class="asset-tag">{html.escape(item["kind"])}</span>')
            if item["engineSlot"]:
                sub_tags.append(f'<span class="asset-tag">{html.escape(item["engineSlot"])}</span>')
            if item["targetDurS"] is not None:
                sub_tags.append(f'<span class="asset-tag">{float(item["targetDurS"]):.1f}s</span>')
            if item["status"]:
                sub_tags.append(f'<span class="asset-tag asset-status">{html.escape(item["status"])}</span>')

            extra_rows: list[str] = []
            if item["pose"]:
                extra_rows.append(f'<div class="asset-spec"><b>交互姿势:</b> {html.escape(item["pose"])}</div>')
            if item["keyTarget"]:
                extra_rows.append(f'<div class="asset-spec"><b>抠像目标:</b> {html.escape(item["keyTarget"])}</div>')
            if item["anchorProp"]:
                extra_rows.append(f'<div class="asset-spec"><b>道具锚点:</b> {html.escape(item["anchorProp"])}</div>')
            if item["prompt"]:
                extra_rows.append(f'<div class="asset-spec"><b>生成提示词:</b> {html.escape(item["prompt"])}</div>')

            url_html = ""
            src_url = item["sourceUrl"]
            if src_url.startswith(("http://", "https://")):
                url_html = (
                    f'<div class="asset-meta"><a href="{html.escape(src_url)}" target="_blank" '
                    f'rel="noopener noreferrer">{html.escape(src_url)}</a></div>'
                )
            elif src_url:
                url_html = f'<div class="asset-meta">来源: {html.escape(src_url)}</div>'

            path_html = f'<div class="asset-path">{html.escape(item["path"])}</div>' if item["path"] else ""
            note_html = f'<p class="asset-note">{html.escape(item["note"])}</p>' if item["note"] else ""
            cards.append(
                f'<div class="asset-item">{thumb}'
                f'<div class="asset-head"><strong>{html.escape(item["name"])}</strong>'
                f'<div class="asset-tags">{"".join(sub_tags)}</div></div>'
                f'{"".join(extra_rows)}{url_html}{path_html}{note_html}</div>'
            )
        empty_msg = '<div class="asset-empty">暂无条目</div>' if not cards else "".join(cards)
        asset_cols_html.append(
            f'<section class="asset-col">'
            f'<header class="asset-col-head"><h3>{html.escape(col_title)} <span class="count-num">{len(items)}</span></h3>'
            f'<p>{html.escape(col_desc)}</p></header>'
            f'<div class="asset-list">{empty_msg}</div></section>'
        )

    thesis_html = f'<p class="thesis">{html.escape(data["creativeThesis"])}</p>' if data["creativeThesis"] else ""
    ticks_html = (
        f'<div class="ribbon-ticks"><span>0.0s</span><span>{dur_total * 0.25:.1f}s</span>'
        f'<span>{dur_total * 0.5:.1f}s</span><span>{dur_total * 0.75:.1f}s</span>'
        f'<span>{dur_total:.1f}s</span></div>'
    )

    if standalone:
        is_day = theme in ("daylight", "daylight_paper")
        bg_page = "#EFEFED" if is_day else "#0D0D0D"
        bg_card = "#FFFFFF" if is_day else "#151515"
        bg_sub = "#F6F6F4" if is_day else "#1C1C1C"
        fg_main = "#141414" if is_day else "#EDEDEC"
        fg_muted = "#5A5A5A" if is_day else "#9E9E9E"
        bd_col = "#D4D4D0" if is_day else "#2B2B2B"
        css = f"""
:root {{
  --bg: {bg_page};
  --card: {bg_card};
  --sub: {bg_sub};
  --fg: {fg_main};
  --muted: {fg_muted};
  --border: {bd_col};
  --accent: {accent};
  --font-sans: "Inter", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 26px 24px 48px;
  background: var(--bg); color: var(--fg); font-family: var(--font-sans); line-height: 1.5;
}}
.board-shell {{ max-width: 1360px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }}
.board-head, .module-card, .asset-col {{
  background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px;
}}
.head-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; align-items: flex-start; }}
.board-title {{ margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }}
.meta-pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.meta-pill {{
  font-family: var(--font-mono); font-size: 12px; padding: 4px 10px;
  border-radius: 999px; background: var(--sub); border: 1px solid var(--border); color: var(--fg);
}}
.thesis {{ margin: 10px 0 0; color: var(--muted); font-size: 13.5px; max-width: 96ch; }}
.sec-title {{ margin: 0 0 12px; font-size: 15px; font-weight: 700; display: flex; align-items: center; gap: 8px; }}
.sec-tag {{
  font-family: var(--font-mono); font-size: 11px; padding: 2px 7px; border-radius: 4px;
  background: var(--accent); color: #fff; font-weight: 700;
}}
.ribbon-track {{
  position: relative; height: 34px; background: var(--sub); border: 1px solid var(--border);
  border-radius: 8px; overflow: hidden;
}}
.ribbon-seg {{
  position: absolute; top: 2px; bottom: 2px; border: 1px solid transparent; border-radius: 5px;
  font-family: var(--font-mono); font-size: 11px; font-weight: 700; cursor: pointer;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 4px;
  transition: opacity 0.16s ease, transform 0.16s ease;
}}
.ribbon-seg:hover {{ transform: translateY(-1px); filter: brightness(1.08); }}
.ribbon-seg.dimmed {{ opacity: 0.2; }}
.ribbon-ticks {{
  display: flex; justify-content: space-between; margin-top: 6px;
  font-family: var(--font-mono); font-size: 11px; color: var(--muted);
}}
.filter-groups {{ display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }}
.filter-row {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
.filter-label {{ font-size: 11.5px; font-weight: 700; color: var(--muted); min-width: 58px; }}
.filter-btn {{
  display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--sub); color: var(--fg);
  font-size: 12px; font-weight: 600; cursor: pointer;
}}
.filter-btn.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }}
.mod-swatch {{ width: 10px; height: 10px; border-radius: 3px; border: 1px solid transparent; display: inline-block; }}
.ip-mini-dot {{
  font-family: var(--font-mono); font-size: 9.5px; font-weight: 700; padding: 1px 5px; border-radius: 4px;
}}
.beats-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(335px, 1fr)); gap: 16px; }}
.beat-card {{
  background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden;
  display: flex; flex-direction: column; transition: border-color 0.2s ease;
}}
.beat-card.is-hidden {{ display: none; }}
.beat-card.pulse {{ border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }}
.thumb-wrap {{ position: relative; width: 100%; background: var(--sub); border-bottom: 1px solid var(--border); overflow: hidden; }}
.thumb-wrap img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.thumb-overlay {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }}
.thumb-placeholder {{
  width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center;
  justify-content: center; gap: 6px; padding: 16px; text-align: center;
}}
.ph-cam {{ font-family: var(--font-mono); font-size: 13px; font-weight: 700; color: var(--accent); }}
.ph-sub {{ font-size: 12px; opacity: 0.78; }}
.thumb-todo-slot {{ padding: 14px; display: flex; align-items: stretch; }}
.preview-toggle-btn {{
  position: absolute; right: 10px; bottom: 10px; z-index: 6;
  border: 1px solid rgba(255,255,255,0.22); background: rgba(15,15,15,0.86); color: #fff;
  font-family: var(--font-sans); font-size: 11.5px; font-weight: 700; padding: 5px 10px;
  border-radius: 999px; cursor: pointer; backdrop-filter: blur(6px);
  transition: background 0.15s ease, transform 0.15s ease;
}}
.preview-toggle-btn:hover {{ background: var(--accent); transform: translateY(-1px); }}
.preview-toggle-btn[aria-pressed="true"] {{ background: var(--accent); border-color: #fff; }}

/* CSS-3D Live Miniature Camera Preview Stage */
.cam-stage {{
  position: absolute; inset: 0; z-index: 4; display: none; overflow: hidden;
  background: var(--stage-bg); color: var(--stage-fg); perspective: 540px;
}}
.beat-card.is-previewing .cam-stage {{ display: block; }}
.cam-world {{
  position: absolute; inset: -18%; transform-style: preserve-3d;
  display: flex; align-items: center; justify-content: center; gap: 16px;
}}
.mini-grid {{
  position: absolute; inset: 0;
  background-image: linear-gradient(to right, rgba(128,128,128,0.16) 1px, transparent 1px),
                    linear-gradient(to bottom, rgba(128,128,128,0.16) 1px, transparent 1px);
  background-size: 28px 28px;
}}
.mini-card {{
  position: relative; width: 34%; height: 48%; border-radius: 8px; padding: 8px;
  border: 1.5px solid rgba(128,128,128,0.45); background: rgba(128,128,128,0.12);
  display: flex; flex-direction: column; gap: 6px; box-shadow: 0 10px 24px rgba(0,0,0,0.22);
}}
.mc-tag {{ font-family: var(--font-mono); font-size: 9px; font-weight: 700; opacity: 0.8; }}
.mc-bar {{ height: 6px; border-radius: 3px; background: currentColor; opacity: 0.35; width: 82%; }}
.mc-bar.short {{ width: 52%; }}
.mc-accent {{ height: 14px; border-radius: 3px; background: var(--stage-accent); width: 78%; }}
.mini-drawer {{
  position: absolute; right: 12%; top: 18%; bottom: 18%; width: 34%; border-radius: 8px;
  border: 1.5px solid var(--stage-accent); background: rgba(24,24,24,0.72); color: #fff;
  backdrop-filter: blur(8px); display: flex; align-items: center; justify-content: center;
  font-family: var(--font-mono); font-size: 9px; font-weight: 700; opacity: 0;
  transform: translateX(110%);
}}
.mini-portal {{
  position: absolute; width: 92px; height: 92px; border-radius: 50%;
  border: 3px solid var(--stage-accent); opacity: 0; pointer-events: none;
}}
.mini-ip-actor {{
  position: absolute; left: 14%; bottom: 16%; z-index: 5;
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 999px;
  background: var(--stage-accent); color: #fff; font-size: 10px; font-weight: 700;
  box-shadow: 0 4px 12px rgba(0,0,0,0.3);
}}
.ip-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #fff; }}
.stage-hud {{
  position: absolute; left: 10px; top: 10px; right: 10px; z-index: 5;
  display: flex; justify-content: space-between; gap: 8px; align-items: center; pointer-events: none;
}}
.hud-cam {{
  font-family: var(--font-mono); font-size: 10px; font-weight: 700;
  padding: 2px 7px; border-radius: 4px; background: var(--stage-accent); color: #fff;
}}
.hud-hint {{
  font-size: 10.5px; padding: 2px 7px; border-radius: 4px;
  background: rgba(0,0,0,0.64); color: #fff;
}}

/* 60fps Keyframes per cameraMove */
@keyframes kfCardTour {{
  0%   {{ transform: translate3d(0,0,0) scale(0.88) rotateY(0deg); }}
  28%  {{ transform: translate3d(16%, 2%, 35px) scale(1.28) rotateY(-8deg); }}
  68%  {{ transform: translate3d(-16%, -2%, 40px) scale(1.32) rotateY(8deg); }}
  100% {{ transform: translate3d(0,0,0) scale(0.88) rotateY(0deg); }}
}}
@keyframes kfMacroDoc {{
  0%   {{ transform: rotateX(18deg) rotateY(-10deg) translate3d(6%, 8%, 0) scale(1.05); }}
  50%  {{ transform: rotateX(22deg) rotateY(6deg) translate3d(-6%, -10%, 40px) scale(1.36); }}
  100% {{ transform: rotateX(18deg) rotateY(-10deg) translate3d(6%, 8%, 0) scale(1.05); }}
}}
@keyframes kfWhipPan {{
  0%, 28%  {{ transform: translateX(18%) scale(1.15); filter: blur(0px); }}
  44%      {{ transform: translateX(0%) scale(1.15) skewX(-12deg); filter: blur(4px); }}
  58%, 85% {{ transform: translateX(-18%) scale(1.18); filter: blur(0px); }}
  100%     {{ transform: translateX(18%) scale(1.15); filter: blur(0px); }}
}}
@keyframes kfCrashPortal {{
  0%   {{ transform: scale(0.84) rotateZ(0deg); }}
  65%  {{ transform: scale(1.88) rotateZ(-2deg); }}
  100% {{ transform: scale(0.84) rotateZ(0deg); }}
}}
@keyframes kfPortalRing {{
  0%, 20% {{ opacity: 0.25; transform: scale(0.8); }}
  65%     {{ opacity: 0.95; transform: scale(2.1); }}
  100%    {{ opacity: 0.25; transform: scale(0.8); }}
}}
@keyframes kfScreenPush {{
  0%   {{ transform: translateX(0%) scale(1.0); }}
  55%  {{ transform: translateX(-8%) scale(1.14); }}
  100% {{ transform: translateX(0%) scale(1.0); }}
}}
@keyframes kfDrawerSlide {{
  0%, 15%  {{ opacity: 0; transform: translateX(110%); }}
  35%, 80% {{ opacity: 1; transform: translateX(0%); }}
  100%     {{ opacity: 0; transform: translateX(110%); }}
}}
@keyframes kfHorizonScroll {{
  0%   {{ transform: translateX(22%) scale(1.1); }}
  50%  {{ transform: translateX(-22%) scale(1.1); }}
  100% {{ transform: translateX(22%) scale(1.1); }}
}}
@keyframes kfIpReact {{
  0%, 100% {{ transform: translate3d(0, 0, 0) scale(1.0); }}
  35%      {{ transform: translate3d(18px, -12px, 0) scale(1.08); }}
  70%      {{ transform: translate3d(32px, -4px, 0) scale(1.04); }}
}}
.beat-card.is-previewing .cam-card-tour .cam-world {{ animation: kfCardTour 3.4s cubic-bezier(0.22,1,0.36,1) infinite; }}
.beat-card.is-previewing .cam-macro-doc .cam-world {{ animation: kfMacroDoc 3.6s ease-in-out infinite; }}
.beat-card.is-previewing .cam-whip-pan .cam-world {{ animation: kfWhipPan 2.6s ease-in-out infinite; }}
.beat-card.is-previewing .cam-crash-portal .cam-world {{ animation: kfCrashPortal 2.8s cubic-bezier(0.16,1,0.3,1) infinite; }}
.beat-card.is-previewing .cam-crash-portal .mini-portal {{ animation: kfPortalRing 2.8s cubic-bezier(0.16,1,0.3,1) infinite; }}
.beat-card.is-previewing .cam-screen-drawer .cam-world {{ animation: kfScreenPush 3.4s ease-in-out infinite; }}
.beat-card.is-previewing .cam-screen-drawer .mini-drawer {{ animation: kfDrawerSlide 3.4s cubic-bezier(0.22,1,0.36,1) infinite; }}
.beat-card.is-previewing .cam-horizon-scroll .cam-world {{ animation: kfHorizonScroll 4.0s linear infinite; }}
.beat-card.is-previewing .mini-ip-actor {{ animation: kfIpReact 2.6s ease-in-out infinite; }}

.card-body {{ padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 8px; }}
.card-badges {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
.bd-pill, .ip-pill, .cam-pill, .time-pill, .meta-chip {{ font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; }}
.cam-pill {{ font-family: var(--font-mono); background: var(--sub); border: 1px solid var(--accent); color: var(--accent); }}
.time-pill {{ font-family: var(--font-mono); background: var(--sub); border: 1px solid var(--border); color: var(--muted); }}
.speed-chip {{ font-family: var(--font-mono); background: var(--accent); color: #fff; }}
.beat-title {{ margin: 2px 0 0; font-size: 15px; font-weight: 700; }}
.beat-id {{ font-family: var(--font-mono); color: var(--accent); margin-right: 4px; }}
.ip-plan-box {{
  display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 6px;
  background: var(--sub); border: 1px solid var(--border); font-size: 12px;
}}
.ip-plan-label {{
  font-family: var(--font-mono); font-size: 10px; font-weight: 700; padding: 1px 6px;
  border-radius: 4px; background: var(--accent); color: #fff; flex-shrink: 0;
}}
.zh-chip {{
  display: flex; align-items: center; gap: 8px; padding: 7px 10px; border-radius: 6px;
  background: var(--sub); font-size: 12.5px; font-weight: 600;
}}
.zh-tag {{ font-family: var(--font-mono); font-size: 10px; padding: 2px 6px; border-radius: 4px; flex-shrink: 0; }}
.todo-box {{
  width: 100%; border: 1.5px dashed var(--accent); border-radius: 8px; padding: 11px;
  background: var(--sub); display: flex; flex-direction: column; gap: 6px; justify-content: center;
}}
.todo-inline {{ padding: 9px 10px; }}
.todo-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
.todo-badge {{ font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px; }}
.todo-dur {{ font-family: var(--font-mono); font-size: 11px; color: var(--muted); }}
.todo-list {{ margin: 0; padding-left: 18px; font-size: 12px; color: var(--fg); }}
.beat-vo {{ margin: 0; font-size: 13px; color: var(--fg); }}
.beat-note {{ margin: 0; font-size: 12px; color: var(--muted); }}

.assets-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }}
@media (max-width: 1140px) {{ .assets-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 680px) {{ .assets-grid {{ grid-template-columns: 1fr; }} }}
.asset-col {{ padding: 15px; display: flex; flex-direction: column; gap: 11px; }}
.asset-col-head h3 {{ margin: 0; font-size: 13.5px; font-weight: 700; display: flex; align-items: center; gap: 6px; }}
.count-num {{
  font-family: var(--font-mono); font-size: 11px; padding: 1px 7px; border-radius: 999px;
  background: var(--sub); border: 1px solid var(--border); color: var(--muted);
}}
.asset-col-head p {{ margin: 4px 0 0; font-size: 11.5px; color: var(--muted); }}
.asset-list {{ display: flex; flex-direction: column; gap: 9px; }}
.asset-item {{ background: var(--sub); border: 1px solid var(--border); border-radius: 8px; padding: 10px; display: flex; flex-direction: column; gap: 5px; }}
.asset-thumb {{ width: 100%; aspect-ratio: 16 / 9; border-radius: 6px; overflow: hidden; border: 1px solid var(--border); }}
.asset-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.asset-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 5px; align-items: center; font-size: 12.5px; }}
.asset-tags {{ display: flex; flex-wrap: wrap; gap: 4px; }}
.asset-tag {{ font-family: var(--font-mono); font-size: 10px; padding: 1px 5px; border-radius: 4px; border: 1px solid var(--border); color: var(--muted); }}
.asset-beat {{ border-color: var(--accent); color: var(--accent); font-weight: 700; }}
.asset-status {{ border-color: var(--accent); color: var(--accent); }}
.asset-spec {{ font-size: 11.5px; color: var(--fg); line-height: 1.4; }}
.asset-meta, .asset-path {{ font-family: var(--font-mono); font-size: 10.5px; color: var(--muted); word-break: break-all; }}
.asset-meta a {{ color: var(--accent); text-decoration: none; }}
.asset-meta a:hover {{ text-decoration: underline; }}
.asset-note {{ margin: 0; font-size: 11.5px; color: var(--muted); }}
.asset-empty {{ font-size: 12px; color: var(--muted); padding: 12px; text-align: center; border: 1px dashed var(--border); border-radius: 8px; }}
"""
        script = """
<script>
(() => {
  const filterBtns = Array.from(document.querySelectorAll('.filter-btn'));
  const cards = Array.from(document.querySelectorAll('.beat-card'));
  const segs = Array.from(document.querySelectorAll('.ribbon-seg'));
  let activeGroup = 'all';
  let activeVal = 'all';

  function applyFilter(group, val) {
    activeGroup = group;
    activeVal = val;
    filterBtns.forEach(b => b.classList.toggle('active', b.dataset.filterGroup === group && b.dataset.filterVal === val));
    cards.forEach(c => {
      const show = group === 'all' || (group === 'backdrop' ? c.dataset.backdrop === val : c.dataset.ipForm === val);
      c.classList.toggle('is-hidden', !show);
    });
    segs.forEach(s => {
      const show = group === 'all' || (group === 'backdrop' ? s.dataset.backdrop === val : s.dataset.ipForm === val);
      s.classList.toggle('dimmed', !show);
    });
  }

  filterBtns.forEach(b => b.addEventListener('click', () => applyFilter(b.dataset.filterGroup || 'all', b.dataset.filterVal || 'all')));
  segs.forEach(s => s.addEventListener('click', () => {
    const id = s.dataset.beatId;
    applyFilter('all', 'all');
    const target = cards.find(c => c.dataset.beatId === id);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      target.classList.add('pulse');
      setTimeout(() => target.classList.remove('pulse'), 1100);
    }
  }));

  document.querySelectorAll('.preview-toggle-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const card = btn.closest('.beat-card');
      if (!card) return;
      const next = !card.classList.contains('is-previewing');
      card.classList.toggle('is-previewing', next);
      btn.setAttribute('aria-pressed', next ? 'true' : 'false');
      btn.textContent = next ? '⏹ 停止预演' : '▶ 预演运镜';
    });
  });
})();
</script>
"""
    else:
        # T3 html_render-safe layout: NO outer background, NO outer padding/border, NO vh units, NO height:100% on html/body
        css = f"""
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0; padding: 0;
  font-family: var(--font-sans, "Inter", "PingFang SC", "Hiragino Sans GB", sans-serif);
  color: var(--foreground); line-height: 1.48;
}}
.board-shell {{ width: 100%; display: flex; flex-direction: column; gap: 14px; margin: 0; padding: 0; }}
.inline-intro {{ margin: 0; padding: 0; }}
.module-card, .asset-col {{
  background: var(--card); color: var(--card-foreground, var(--foreground));
  border: 1px solid var(--border); border-radius: var(--radius, 10px); padding: 16px;
}}
.head-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; align-items: flex-start; }}
.board-title {{ margin: 0; font-size: 18px; font-weight: 700; color: var(--foreground); }}
.meta-pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.meta-pill {{
  font-family: var(--font-mono, monospace); font-size: 11px; padding: 3px 8px;
  border-radius: 999px; background: var(--secondary); border: 1px solid var(--border); color: var(--foreground);
}}
.thesis {{ margin: 8px 0 0; color: var(--muted-foreground); font-size: 12.5px; }}
.sec-title {{ margin: 0 0 10px; font-size: 14px; font-weight: 700; color: var(--foreground); display: flex; align-items: center; gap: 8px; }}
.sec-tag {{
  font-family: var(--font-mono, monospace); font-size: 10.5px; padding: 2px 6px; border-radius: 4px;
  background: {accent}; color: #fff; font-weight: 700;
}}
.ribbon-track {{
  position: relative; height: 28px; background: var(--secondary); border: 1px solid var(--border);
  border-radius: 6px; overflow: hidden;
}}
.ribbon-seg {{
  position: absolute; top: 2px; bottom: 2px; border: 1px solid transparent; border-radius: 4px;
  font-family: var(--font-mono, monospace); font-size: 10px; font-weight: 700;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 3px;
}}
.ribbon-ticks {{
  display: flex; justify-content: space-between; margin-top: 5px;
  font-family: var(--font-mono, monospace); font-size: 10.5px; color: var(--muted-foreground);
}}
.filter-groups {{ display: flex; flex-direction: column; gap: 6px; margin-top: 10px; }}
.filter-row {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
.filter-label {{ font-size: 11px; font-weight: 700; color: var(--muted-foreground); min-width: 52px; }}
.legend-chip {{
  display: inline-flex; align-items: center; gap: 5px; font-size: 11px; color: var(--muted-foreground);
  padding: 2px 8px; border-radius: 999px; border: 1px solid var(--border); background: var(--secondary);
}}
.mod-swatch {{ width: 8px; height: 8px; border-radius: 2px; border: 1px solid transparent; display: inline-block; }}
.ip-mini-dot {{
  font-family: var(--font-mono, monospace); font-size: 9px; font-weight: 700; padding: 1px 4px; border-radius: 3px;
}}
.beats-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }}
.beat-card {{
  background: var(--card); color: var(--card-foreground, var(--foreground));
  border: 1px solid var(--border); border-radius: var(--radius, 10px);
  overflow: hidden; display: flex; flex-direction: column;
}}
.thumb-wrap {{ position: relative; width: 100%; background: var(--secondary); border-bottom: 1px solid var(--border); overflow: hidden; }}
.thumb-wrap img {{ width: 100%; aspect-ratio: {data["aspect_css"]}; object-fit: cover; display: block; }}
.thumb-overlay {{ position: absolute; top: 0; left: 0; width: 100%; aspect-ratio: {data["aspect_css"]}; pointer-events: none; }}
.thumb-placeholder {{
  width: 100%; aspect-ratio: {data["aspect_css"]}; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 4px; padding: 14px; text-align: center;
}}
.ph-cam {{ font-family: var(--font-mono, monospace); font-size: 11.5px; font-weight: 700; color: {accent}; }}
.ph-sub {{ font-size: 11px; opacity: 0.78; }}
.thumb-todo-slot {{ padding: 10px; display: flex; align-items: stretch; aspect-ratio: auto !important; min-height: 120px; }}
.card-body {{ padding: 14px; display: flex; flex-direction: column; gap: 7px; }}
.card-badges {{ display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }}
.bd-pill, .ip-pill, .cam-pill, .time-pill, .meta-chip {{ font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 999px; }}
.cam-pill {{ font-family: var(--font-mono, monospace); background: var(--secondary); border: 1px solid {accent}; color: {accent}; }}
.time-pill {{ font-family: var(--font-mono, monospace); background: var(--secondary); border: 1px solid var(--border); color: var(--muted-foreground); }}
.speed-chip {{ font-family: var(--font-mono, monospace); background: {accent}; color: #fff; }}
.beat-title {{ margin: 2px 0 0; font-size: 13.5px; font-weight: 700; color: var(--foreground); }}
.beat-id {{ font-family: var(--font-mono, monospace); color: {accent}; margin-right: 4px; }}
.cam-diagram {{
  background: var(--secondary); border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px;
}}
.cam-diag-head {{
  display: flex; justify-content: space-between; align-items: center; font-size: 10px;
  color: var(--muted-foreground); margin-bottom: 3px;
}}
.cam-diag-head code {{ font-family: var(--font-mono, monospace); color: {accent}; font-weight: 700; }}
.cam-svg {{ display: block; width: 100%; color: var(--foreground); }}
.ip-plan-box {{
  display: flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 6px;
  background: var(--secondary); border: 1px solid var(--border); font-size: 11px; color: var(--foreground);
}}
.ip-plan-label {{
  font-family: var(--font-mono, monospace); font-size: 9.5px; font-weight: 700; padding: 1px 5px;
  border-radius: 4px; background: {accent}; color: #fff; flex-shrink: 0;
}}
.zh-chip {{
  display: flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 6px;
  background: var(--secondary); font-size: 11.5px; font-weight: 600; color: var(--foreground);
}}
.zh-tag {{ font-family: var(--font-mono, monospace); font-size: 9.5px; padding: 2px 5px; border-radius: 4px; flex-shrink: 0; }}
.todo-box {{
  width: 100%; border: 1.5px dashed {accent}; border-radius: 8px; padding: 8px 10px;
  background: var(--secondary); display: flex; flex-direction: column; gap: 4px; justify-content: center;
}}
.todo-inline {{ padding: 7px; }}
.todo-head {{ display: flex; justify-content: space-between; align-items: center; gap: 6px; }}
.todo-badge {{ font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; }}
.todo-dur {{ font-family: var(--font-mono, monospace); font-size: 10px; color: var(--muted-foreground); }}
.todo-list {{ margin: 0; padding-left: 15px; font-size: 11px; line-height: 1.38; color: var(--foreground); }}
.beat-vo {{ margin: 0; font-size: 12px; color: var(--foreground); }}
.beat-note {{ margin: 0; font-size: 11.5px; color: var(--muted-foreground); }}

.assets-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
.asset-col {{ padding: 14px; display: flex; flex-direction: column; gap: 9px; }}
.asset-col-head h3 {{ margin: 0; font-size: 13px; font-weight: 700; color: var(--foreground); display: flex; align-items: center; gap: 6px; }}
.count-num {{
  font-family: var(--font-mono, monospace); font-size: 10px; padding: 1px 6px; border-radius: 999px;
  background: var(--secondary); border: 1px solid var(--border); color: var(--muted-foreground);
}}
.asset-col-head p {{ margin: 3px 0 0; font-size: 11px; color: var(--muted-foreground); }}
.asset-list {{ display: flex; flex-direction: column; gap: 8px; }}
.asset-item {{ background: var(--secondary); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 10px; display: flex; flex-direction: column; gap: 5px; }}
.asset-thumb {{ width: 100%; border-radius: 4px; overflow: hidden; border: 1px solid var(--border); }}
.asset-thumb img {{ width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }}
.asset-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 5px; align-items: center; font-size: 12px; color: var(--foreground); }}
.asset-tags {{ display: flex; flex-wrap: wrap; gap: 4px; }}
.asset-tag {{ font-family: var(--font-mono, monospace); font-size: 9.5px; padding: 1px 5px; border-radius: 4px; border: 1px solid var(--border); color: var(--muted-foreground); }}
.asset-beat {{ border-color: {accent}; color: {accent}; font-weight: 700; }}
.asset-status {{ border-color: {accent}; color: {accent}; }}
.asset-spec {{ font-size: 11px; color: var(--foreground); line-height: 1.38; }}
.asset-meta, .asset-path {{ font-family: var(--font-mono, monospace); font-size: 10px; color: var(--muted-foreground); word-break: break-all; }}
.asset-meta a {{ color: {accent}; text-decoration: none; }}
.asset-note {{ margin: 0; font-size: 11px; color: var(--muted-foreground); }}
.asset-empty {{ font-size: 11px; color: var(--muted-foreground); padding: 10px; text-align: center; border: 1px dashed var(--border); border-radius: 6px; }}
"""
        script = ""

    head_cls = "board-head" if standalone else "inline-intro"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{html.escape(data["title"])} — V2 导演视觉预演板</title>
<style>{css}</style>
</head>
<body>
<div class="board-shell">
  <section class="{head_cls}">
    <div class="head-top">
      <h1 class="board-title">{html.escape(data["title"])}</h1>
      <div class="meta-pills">
        <span class="meta-pill">画幅 {html.escape(data["aspect"])}</span>
        <span class="meta-pill">总时长 {dur_total:.1f}s</span>
        <span class="meta-pill">主题 {html.escape(theme)}</span>
        <span class="meta-pill">{len(beats)} Beats</span>
      </div>
    </div>
    {thesis_html}
  </section>

  <section class="module-card" aria-label="Pacing and Modality Ribbon">
    <h2 class="sec-title"><span class="sec-tag">01</span> 节奏与三底幕 × 四形态呼吸带 (Pacing &amp; Modality Ribbon)</h2>
    <div class="ribbon-track">{"".join(ribbon_segs)}</div>
    {ticks_html}
    <div class="filter-groups">
      <div class="filter-row"><span class="filter-label">三底幕</span>{all_btn}{"".join(backdrop_chips)}</div>
      <div class="filter-row"><span class="filter-label">IP形态</span>{"".join(ip_chips)}</div>
    </div>
  </section>

  <section aria-label="Interactive Beat Cards Grid">
    <h2 class="sec-title"><span class="sec-tag">02</span> 交互式分镜预演卡片墙 (Interactive Beat Cards)</h2>
    <div class="beats-grid">{"".join(beat_cards)}</div>
  </section>

  <section aria-label="Four-Column Asset Readiness Matrix">
    <h2 class="sec-title"><span class="sec-tag">03</span> 四栏资产与交互抠图就绪矩阵 (4-Column Asset Readiness Matrix)</h2>
    <div class="assets-grid">{"".join(asset_cols_html)}</div>
  </section>
</div>
{script}
</body>
</html>
"""


def build_preprod_board_v2(
    board_path: str | Path,
    out_html: str | Path,
    inline_out_html: str | Path | None = None,
) -> dict[str, Any]:
    """Build V2 standalone (playable CSS-3D camera preview) and optional T3 inline HTML board."""
    board_p = Path(board_path).resolve()
    out_p = Path(out_html).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    thumbs_dir = out_p.parent / "_board_thumbs_v2"

    spec = json.loads(board_p.read_text(encoding="utf-8"))
    data = _prepare_board_data(spec, spec_dir=board_p.parent, thumbs_dir=thumbs_dir)

    standalone_html = _render_board_html(data, standalone=True)
    out_p.write_text(standalone_html, encoding="utf-8")

    inline_p: Path | None = None
    if inline_out_html is not None:
        inline_p = Path(inline_out_html).resolve()
        inline_p.parent.mkdir(parents=True, exist_ok=True)
        inline_html = _render_board_html(data, standalone=False)
        inline_p.write_text(inline_html, encoding="utf-8")

    auto_thumbs = [str(b["auto_thumb_path"]) for b in data["beats"] if b["auto_thumb_path"] is not None]
    return {
        "out_html": str(out_p),
        "inline_out_html": str(inline_p) if inline_p else None,
        "auto_extracted_thumbs": auto_thumbs,
        "beat_count": len(data["beats"]),
        "duration_s": data["duration_s"],
    }


def _run_self_test() -> None:
    from PIL import Image, ImageDraw

    tmp_dir = Path(tempfile.mkdtemp(prefix="preprod_v2_selftest_"))
    try:
        card_png = tmp_dir / "card_2d.png"
        img_c = Image.new("RGB", (640, 360), (244, 243, 239))
        dc = ImageDraw.Draw(img_c)
        dc.rounded_rectangle((60, 50, 580, 310), radius=14, fill=(255, 255, 255), outline=(242, 81, 20), width=4)
        img_c.save(card_png)

        paper_png = tmp_dir / "paper_doc.png"
        img_p = Image.new("RGB", (640, 360), (242, 241, 236))
        dp = ImageDraw.Draw(img_p)
        dp.rectangle((70, 60, 570, 96), fill=(32, 32, 32))
        dp.rectangle((70, 140, 520, 168), fill=(80, 80, 80))
        img_p.save(paper_png)

        footage_mp4 = tmp_dir / "keynote_demo.mp4"
        ffmpeg = _find_bin("ffmpeg")
        res = subprocess.run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=#1C1E22:s=640x360:r=30:d=2.0",
                "-vf", "drawbox=x=110:y=70:w=260:h=140:color=#F25114@0.9:t=4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(footage_mp4),
            ],
            capture_output=True, text=True, check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Failed creating synthetic mp4:\n{res.stderr}")

        spec = {
            "title": "V2 导演预演板自检片 (6 Beats × 3 底幕 × 4 IP形态)",
            "aspect": "16:9",
            "duration_s": 24.0,
            "theme": "dark_studio",
            "accent_hex": "#F25114",
            "creativeThesis": "亮纸与暗棚交替，视频底幕穿插磨砂抽屉，2D/像素小人/3D体素/PIP 协同演绎。",
            "beats": [
                {
                    "id": "B01", "start_s": 0.0, "end_s": 4.0,
                    "backdrop": "daylight_paper", "ipForm": "2d_interact", "modality": "motion_2d",
                    "cameraMove": "CAM_CARD_TOUR", "ipInteraction": "锚点道具递送飞屏",
                    "title": "开篇双卡推拉", "vo": "先把两张核心机制卡推到眼前。",
                    "visualNote": "亮纸世界全景推近卡1再横摇至卡2。", "previewImage": str(card_png),
                },
                {
                    "id": "B02", "start_s": 4.0, "end_s": 8.0,
                    "backdrop": "daylight_paper", "ipForm": "pixel_2d", "modality": "source_doc",
                    "cameraMove": "CAM_MACRO_DOC", "ipInteraction": "像素小人指点高亮条",
                    "title": "文献微距画线", "vo": "原文这一句其实藏着关键限制。",
                    "visualNote": "斜角透视俯仰扫描页面并正片叠底橙色高亮。",
                    "previewImage": str(paper_png), "highlightRect": [0.11, 0.38, 0.70, 0.08],
                    "translateZh": "斜角画线高亮后原地翻转为中文结论",
                },
                {
                    "id": "B03", "start_s": 8.0, "end_s": 12.0,
                    "backdrop": "dark_studio", "ipForm": "2d_interact", "modality": "motion_2d",
                    "cameraMove": "CAM_WHIP_PAN", "ipInteraction": "Z3前景遮挡甩镜入场",
                    "title": "暗棚甩镜转场", "vo": "切进暗色演播室拆解底层结构。",
                    "visualNote": "高速甩镜带残影切入暗棚结构面板。",
                },
                {
                    "id": "B04", "start_s": 12.0, "end_s": 16.0,
                    "backdrop": "dark_studio", "ipForm": "voxel_3d", "modality": "3d_drama",
                    "cameraMove": "CAM_CRASH_PORTAL", "ipInteraction": "体素角色穿过橙色传送门",
                    "title": "3D 体素穿门急推", "vo": "直接钻进核心结构层级。",
                    "visualNote": "1.0x 急速穿门推入 2.3x 体素舞台。",
                },
                {
                    "id": "B05", "start_s": 16.0, "end_s": 20.0,
                    "backdrop": "video_backdrop", "ipForm": "corner_pip", "modality": "footage",
                    "cameraMove": "CAM_SCREEN_DRAWER", "ipInteraction": "右下角 PIP 点头 + 指出抽屉",
                    "title": "演示底幕 + 原理抽屉", "vo": "看实操演示，同时右侧滑出原理抽屉。",
                    "visualNote": "视频底幕聚光压暗周围，右侧滑出磨砂原理抽屉。",
                    "sourceVideo": str(footage_mp4), "videoTimeS": 0.6,
                    "spotlightRect": [0.16, 0.19, 0.42, 0.39], "speed": 2.0,
                },
                {
                    "id": "B06", "start_s": 20.0, "end_s": 24.0,
                    "backdrop": "daylight_paper", "ipForm": "exit", "modality": "motion_2d",
                    "cameraMove": "CAM_HORIZON_SCROLL", "ipInteraction": "IP 退场留白，地平线视差收尾",
                    "title": "地平线视差收束", "vo": "最终所有线索收敛成一条简洁结论线。",
                    "visualNote": "IP 退场，纯文字与地平线视差横轨收尾。",
                },
            ],
            "assets": {
                "ready_user": [
                    {"name": "IP Master Turnaround", "kind": "ip_master", "path": "assets/ip/master/turnaround_sheet.jpg", "note": "已锁定的角色三视图主母版"},
                    {"name": "Demo Clip", "kind": "video_backdrop", "path": str(footage_mp4), "note": "用户提供实录切片"},
                ],
                "collected_web": [
                    {"name": "Primary Source Page", "sourceUrl": "https://example.org/source", "path": str(paper_png), "note": "待确认页眉裁切"},
                    {"name": "Reference Video Backdrop", "sourceUrl": "https://example.org/video", "note": "参考实录片段"},
                ],
                "pending_ip_cutouts": [
                    {"name": "B01 交互递送姿势", "targetBeat": "B01", "pose": "双手托举交互卡并衔接锚点", "keyTarget": "#00FF00 纯绿幕抠像", "anchorProp": "CARD 1 右上角锚点", "status": "待生图"},
                    {"name": "B02 像素小人指点动作", "targetBeat": "B02", "kind": "ip_pixel_actor", "pose": "pixel_2d point/reach 贴近高亮区域", "keyTarget": "engine/pixel_ip_rig.js", "anchorProp": "highlightRect 左缘", "status": "就绪"},
                    {"name": "B03 前景遮挡入场", "targetBeat": "B03", "pose": "单手搭住面板边缘并构成 Z3 遮挡", "keyTarget": "#00FF00 绿幕抠像", "anchorProp": "面板左侧竖边", "status": "待生图"},
                ],
                "voxel_and_ai_slots": [
                    {"name": "B04 体素穿门舞台", "targetBeat": "B04", "engine": "Three.js / Blender Voxel", "duration_s": 4.0, "prompt": "体素角色在橙色传送门前穿门推进", "status": "待搭建"},
                    {"name": "B05 AI 短演绎备用槽", "targetBeat": "B05", "engine": "Flow / Omni Flash 1.2", "duration_s": 3.0, "prompt": "首帧对齐暗棚桌面，橙光扫过玻璃棱镜", "status": "可选槽位"},
                ],
            },
        }
        board_path = tmp_dir / "board.json"
        board_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

        out_html = tmp_dir / "preprod_board.html"
        inline_html = tmp_dir / "inline_board.html"
        summary = build_preprod_board_v2(board_path, out_html, inline_html)

        standalone_text = out_html.read_text(encoding="utf-8")
        inline_text = inline_html.read_text(encoding="utf-8")

        assert summary["beat_count"] == 6
        assert len(summary["auto_extracted_thumbs"]) == 1
        assert IP_FORM_ALIASES["head_hand"] == "pixel_2d"
        assert IP_FORM_ALIASES["大头小手"] == "pixel_2d"

        # Verify standalone interactive CSS-3D preview controls + keyframes + 4 asset columns
        for needle in (
            "▶ 预演运镜",
            "cam-card-tour",
            "cam-macro-doc",
            "cam-whip-pan",
            "cam-crash-portal",
            "cam-screen-drawer",
            "cam-horizon-scroll",
            "亮纸", "暗棚", "视频底幕",
            "2D交互", "像素小人", "3D体素", "角落PIP", "退场",
            "锚点道具递送飞屏", "像素小人指点高亮条",
            "✅ 已就绪素材",
            "🌐 已搜集图文与视频底幕",
            "✂️ 待生成 2D IP 交互抠图清单",
            "🧊 3D 体素 &amp; AI 短演绎槽位",
            "data:image/png;base64,",
        ):
            assert needle in standalone_text, f"Standalone missing marker: {needle!r}"

        # Verify inline HTML compliance + 3-Key-State SVG Camera Path Diagram
        for needle in (
            "起镜 → 路径 → 落镜",
            "CAM_CARD_TOUR",
            "CAM_MACRO_DOC",
            "CAM_WHIP_PAN",
            "CAM_SCREEN_DRAWER",
            "CAM_HORIZON_SCROLL",
            "var(--card)",
            "var(--foreground)",
            "var(--muted-foreground)",
            str(paper_png.resolve()),
        ):
            assert needle in inline_text, f"Inline missing marker: {needle!r}"

        assert "vh;" not in inline_text and "height:100%" not in inline_text.replace(" ", "")

        print(json.dumps({
            "status": "ok",
            "beat_count": summary["beat_count"],
            "auto_thumbs": len(summary["auto_extracted_thumbs"]),
            "standalone_bytes": len(standalone_text.encode("utf-8")),
            "inline_bytes": len(inline_text.encode("utf-8")),
        }, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="V2 Playable Interactive Pre-Production Director Board Generator.")
    parser.add_argument("--board", "--storyboard", "--spec", dest="board", help="Path to board.json or storyboard.json specification")
    parser.add_argument("--out", help="Output standalone interactive HTML path")
    parser.add_argument("--inline-out", help="Optional T3 html_render-safe inline HTML path")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test suite")
    args = parser.parse_args(argv)

    if args.self_test:
        _run_self_test()
        return 0

    if not args.board or not args.out:
        parser.error("--board and --out are required unless --self-test is passed.")

    summary = build_preprod_board_v2(args.board, args.out, args.inline_out)
    print(json.dumps({"status": "ok", **summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

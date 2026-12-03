#!/usr/bin/env python3
"""
V2 Pipeline-Aware Technical QA Verifier for Procedural Orange Cinema renders.

V2 Upgrades over v1:
  1. NEVER truncates ``static_stall_events``, ``wobble_suspected_events``,
     ``empty_void_events``, ``black_flash_events``, or ``tripod_lock_events``.
  2. ``--promote-to final.mp4`` safe gate: copies the audited video to ``final.mp4``
     if and ONLY if exit code == 0; refuses promotion on ANY failure (exit 2).
  3. ``camera_vitality`` check: detects "locked tripod PPT" spans (>= 3.0s where
     >82% of outer 12% frame-border pixels have near-zero optical shift while only
     a small inner box changes), hard check under ``--pipeline web_25d``,
     non-blocking info under ``--pipeline multimodal`` and other pipelines.
  4. Full support for ``16:9`` (default), ``3:4``, ``9:16``, ``--pipeline
     multimodal | web_25d | threejs_3d | blender_3d`` (+ v1 profiles),
     ``--theme daylight | dark | mixed | video_backdrop`` (+ ``darkroom`` alias),
     Blaze Orange ``#F25114`` locks, and clean studio audio anti-hiss gate
     (``sfx_silence_p10_db <= -38.0 dB``).

Usage:
  python3 audit_render.py <video.mp4> [--pipeline multimodal] [--theme daylight] [--aspect 16:9] [--promote-to final.mp4]
  python3 audit_render.py --self-test
"""

from __future__ import annotations

import argparse
import colorsys
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ASPECT_RATIOS = {
    "16:9": 16.0 / 9.0,
    "3:4": 0.75,
    "9:16": 9.0 / 16.0,
    "4:5": 0.8,
    "1:1": 1.0,
}

THEMES = ("daylight", "dark", "darkroom", "mixed", "video_backdrop")

PIPELINE_CONFIGS: dict[str, dict[str, Any]] = {
    "multimodal": {
        "allowed_fps": (30.0, 60.0),
        "p10_max": 105.0,
        "p95_median_max": 246.0,
        "p95_max_max": 253.0,
        "chroma_required": False,
        "hook_vivid_min": 0.5,
        "vivid_mean_min": 0.5,
        "vivid_median_max": 45.0,
        "zero_vivid_max": 75.0,
        "zero_vivid_floor": 0.5,
        "black_flash_min_dur": 0.25,
        "dof_required": False,
        "dof_min": 1.2,
        "hold_drift_min": 0.35,
        "dead_frame_max": 22.0,
        "full_bleed_min": None,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": False,
    },
    "web_25d": {
        "allowed_fps": (30.0, 60.0),
        "p10_max": 95.0,
        "p95_median_max": 246.0,
        "p95_max_max": 253.0,
        "chroma_required": True,
        "hook_vivid_min": 0.8,
        "vivid_mean_min": 0.8,
        "vivid_median_max": 35.0,
        "zero_vivid_max": 45.0,
        "zero_vivid_floor": 0.5,
        "black_flash_min_dur": 0.25,
        "dof_required": False,
        "dof_min": 1.0,
        "hold_drift_min": 0.35,
        "dead_frame_max": 22.0,
        "full_bleed_min": None,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": True,
    },
    "threejs_3d": {
        "allowed_fps": (30.0, 60.0),
        "p10_max": 40.0,
        "p95_median_max": 238.0,
        "p95_max_max": 250.0,
        "chroma_required": True,
        "hook_vivid_min": 1.5,
        "vivid_mean_min": 2.0,
        "vivid_median_max": 35.0,
        "zero_vivid_max": 35.0,
        "zero_vivid_floor": 1.0,
        "black_flash_min_dur": 0.04,
        "dof_required": True,
        "dof_min": 2.2,
        "hold_drift_min": 0.8,
        "dead_frame_max": 18.0,
        "full_bleed_min": None,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": False,
    },
    "threejs_darkroom": {
        "allowed_fps": (60.0,),
        "p10_max": 40.0,
        "p95_median_max": 238.0,
        "p95_max_max": 250.0,
        "chroma_required": True,
        "hook_vivid_min": 1.5,
        "vivid_mean_min": 2.0,
        "vivid_median_max": 35.0,
        "zero_vivid_max": 35.0,
        "zero_vivid_floor": 1.0,
        "black_flash_min_dur": 0.04,
        "dof_required": True,
        "dof_min": 2.2,
        "hold_drift_min": 0.8,
        "dead_frame_max": 18.0,
        "full_bleed_min": None,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": False,
    },
    "blender_3d": {
        "allowed_fps": (30.0, 60.0),
        "p10_max": 95.0,
        "p95_median_max": 242.0,
        "p95_max_max": 252.0,
        "chroma_required": True,
        "hook_vivid_min": 1.2,
        "vivid_mean_min": 1.2,
        "vivid_median_max": 35.0,
        "zero_vivid_max": 40.0,
        "zero_vivid_floor": 1.0,
        "black_flash_min_dur": 0.25,
        "dof_required": False,
        "dof_min": 1.6,
        "hold_drift_min": 0.6,
        "dead_frame_max": 20.0,
        "full_bleed_min": None,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": False,
    },
    "ai_cinema": {
        "allowed_fps": (60.0,),
        "p10_max": 55.0,
        "p95_median_max": 240.0,
        "p95_max_max": 252.0,
        "chroma_required": True,
        "hook_vivid_min": 1.2,
        "vivid_mean_min": 1.5,
        "vivid_median_max": 35.0,
        "zero_vivid_max": 35.0,
        "zero_vivid_floor": 1.0,
        "black_flash_min_dur": 0.04,
        "dof_required": True,
        "dof_min": 1.6,
        "hold_drift_min": 0.6,
        "dead_frame_max": 20.0,
        "full_bleed_min": 65.0,
        "center_sharpness_min": None,
        "p50_max": None,
        "camera_vitality_required": False,
    },
    "native_2d": {
        "allowed_fps": (60.0,),
        "p10_max": 45.0,
        "p95_median_max": 240.0,
        "p95_max_max": 252.0,
        "chroma_required": True,
        "hook_vivid_min": 0.8,
        "vivid_mean_min": 1.0,
        "vivid_median_max": 25.0,
        "zero_vivid_max": 30.0,
        "zero_vivid_floor": 0.5,
        "black_flash_min_dur": 0.04,
        "dof_required": False,
        "dof_min": 1.0,
        "hold_drift_min": 0.35,
        "dead_frame_max": 22.0,
        "full_bleed_min": None,
        "center_sharpness_min": 18.0,
        "p50_max": 95.0,
        "camera_vitality_required": False,
    },
}


def _parse_accent_hex(accent_hex: str) -> tuple[str, float]:
    cleaned = accent_hex.strip()
    if cleaned.startswith("#"):
        cleaned = cleaned[1:]
    elif cleaned.lower().startswith("0x"):
        cleaned = cleaned[2:]
    if re.fullmatch(r"[0-9a-fA-F]{3}", cleaned):
        cleaned = "".join(ch * 2 for ch in cleaned)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError(f"Invalid accent hex '{accent_hex}': expected #RRGGBB")
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    h, _, _ = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return f"#{cleaned.upper()}", (h * 360.0) % 360.0


def _resolve_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local_bin = Path.home() / ".local" / "bin" / name
    if local_bin.exists():
        return str(local_bin)
    return name


def _parse_db_token(token: str) -> float:
    return -120.0 if token.strip().lower() == "-inf" else round(float(token), 2)


def _probe_audio_loudness(media_path: str) -> dict[str, Any]:
    if not Path(media_path).exists():
        return {"has_audio": False, "audio_lufs": None, "audio_true_peak_db": None, "audio_max_db": None}
    ffprobe = _resolve_bin("ffprobe")
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", media_path],
        capture_output=True, text=True, check=False,
    )
    if probe.returncode != 0 or not probe.stdout.strip():
        return {"has_audio": False, "audio_lufs": None, "audio_true_peak_db": None, "audio_max_db": None}

    ffmpeg = _resolve_bin("ffmpeg")
    res = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", media_path, "-vn", "-af", "ebur128=peak=true,volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    log = res.stderr or ""
    summary_text = log.split("Summary:", 1)[-1] if "Summary:" in log else log
    m_lufs = re.search(r"\bI:\s*([+-]?\d+(?:\.\d+)?|-inf)\s+LUFS", summary_text)
    m_tpk = re.search(r"\bPeak:\s*([+-]?\d+(?:\.\d+)?|-inf)\s+dBFS", summary_text)
    m_max = re.search(r"\bmax_volume:\s*([+-]?\d+(?:\.\d+)?|-inf)\s+dB", log)

    lufs = _parse_db_token(m_lufs.group(1)) if m_lufs else None
    tpk = _parse_db_token(m_tpk.group(1)) if m_tpk else None
    max_db = _parse_db_token(m_max.group(1)) if m_max else tpk
    return {
        "has_audio": True,
        "audio_lufs": lufs,
        "audio_true_peak_db": tpk,
        "audio_max_db": max_db,
    }


def _load_audio_frames(media_path: str) -> tuple[np.ndarray, int] | None:
    if not Path(media_path).exists():
        return None
    try:
        with wave.open(media_path, "rb") as wf:
            if wf.getcomptype() == "NONE" and wf.getsampwidth() in (1, 2, 4):
                nch = wf.getnchannels()
                sw = wf.getsampwidth()
                sr = wf.getframerate()
                raw = wf.readframes(wf.getnframes())
                if not raw or nch <= 0 or sr <= 0:
                    return None
                if sw == 1:
                    arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
                elif sw == 2:
                    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                else:
                    arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
                return arr.reshape(-1, nch), sr
    except (wave.Error, EOFError):
        pass

    ffmpeg = _resolve_bin("ffmpeg")
    res = subprocess.run(
        [ffmpeg, "-v", "error", "-i", media_path, "-vn", "-ac", "1", "-ar", "48000", "-f", "f32le", "pipe:1"],
        capture_output=True, check=False,
    )
    if res.returncode != 0 or not res.stdout:
        return None
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    return arr.reshape(-1, 1), 48000


def _probe_sfx_silence_p10_db(sfx_bed_path: str) -> float | None:
    loaded = _load_audio_frames(sfx_bed_path)
    if loaded is None:
        return None
    samples, sr = loaded
    if len(samples) == 0:
        return None
    win = max(1, int(round(sr * 0.050)))
    n_win = len(samples) // win
    if n_win == 0:
        rms = np.array([float(np.sqrt(np.mean(samples * samples)))], dtype=np.float32)
    else:
        chunks = samples[: n_win * win].reshape(n_win, win, samples.shape[1])
        rms = np.sqrt(np.mean(chunks * chunks, axis=(1, 2)))
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-12))
    return round(float(np.percentile(rms_db, 10)), 2)


def _detect_black_flashes(
    times: list[float], lumas: list[float], sample_fps: float, min_dur: float = 0.04
) -> list[dict]:
    n = len(lumas)
    if n < 5:
        return []
    win = max(3, int(round(sample_fps * 2.0)))
    arr = np.array(lumas, dtype=np.float32)
    is_dip = np.zeros(n, dtype=bool)
    for i in range(n):
        lo = max(0, i - win)
        hi = min(n, i + win + 1)
        ref = float(np.percentile(arr[lo:hi], 75))
        if ref >= 18.0 and arr[i] < min(14.0, ref * 0.45):
            is_dip[i] = True

    flashes = []
    start = None
    for i, dipped in enumerate(is_dip):
        if dipped and start is None:
            start = i
        elif not dipped and start is not None:
            t0 = times[start]
            t1 = times[i]
            dur = t1 - t0
            if min_dur <= dur <= 1.2:
                flashes.append({
                    "start_s": round(t0, 2),
                    "end_s": round(t1, 2),
                    "dur_s": round(dur, 2),
                    "min_luma": round(float(np.min(arr[start:i])), 1),
                })
            start = None
    return flashes


def _detect_empty_void_frames(
    times: list[float], p99_lumas: list[float], duration: float
) -> list[dict]:
    voids: list[dict] = []
    start = None
    for i, (t, p99) in enumerate(zip(times, p99_lumas)):
        in_body = 0.20 <= t <= max(0.20, duration - 0.20)
        is_void = in_body and p99 < 32.0
        if is_void and start is None:
            start = i
        elif not is_void and start is not None:
            voids.append({
                "start_s": round(times[start], 2),
                "end_s": round(times[i - 1], 2),
                "min_p99": round(float(min(p99_lumas[start:i])), 1),
            })
            start = None
    if start is not None:
        voids.append({
            "start_s": round(times[start], 2),
            "end_s": round(times[-1], 2),
            "min_p99": round(float(min(p99_lumas[start:])), 1),
        })
    return voids


def _detect_static_stalls(
    times: list[float], blurs: list[np.ndarray], sample_fps: float
) -> list[dict]:
    """Detect ALL >=2.0s visual stalls across the full runtime via sliding 1.5s progression."""
    n = len(blurs)
    lag = max(1, int(round(sample_fps * 1.5)))
    if n <= lag + 5:
        return []

    stalled = np.zeros(n, dtype=bool)
    maes = np.zeros(n, dtype=np.float32)
    corrs = np.zeros(n, dtype=np.float32)
    for i in range(lag, n):
        a = blurs[i - lag].ravel()
        b = blurs[i].ravel()
        diff = np.abs(b - a)
        mae = float(np.mean(diff))
        pct8 = float(np.mean(diff > 8.0) * 100.0)
        fg_energy = max(8.0, float(np.mean(np.maximum(0.0, b - 18.0))))
        norm_mae = mae / fg_energy
        am = a - a.mean()
        bm = b - b.mean()
        corr = float(np.dot(am, bm) / (np.sqrt(np.dot(am, am) * np.dot(bm, bm)) + 1e-6))
        maes[i] = mae
        corrs[i] = corr
        if (corr >= 0.93 and norm_mae < 0.35) or (mae < 4.5 and pct8 < 16.0):
            stalled[i] = True

    runs: list[tuple[int, int]] = []
    start = None
    for i, flag in enumerate(stalled):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, n - 1))

    gap_max = max(1, int(round(sample_fps * 0.3)))
    merged: list[tuple[int, int]] = []
    for a, b in runs:
        if merged and (a - merged[-1][1]) <= gap_max:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))

    min_run = max(2, int(round(sample_fps * 0.5)))
    events: list[dict] = []
    for a, b in merged:
        if (b - a + 1) < min_run:
            continue
        t0 = times[max(0, a - lag)]
        t1 = times[b]
        dur = t1 - t0
        if dur < 2.0:
            continue
        med_mae = float(np.median(maes[a : b + 1]))
        med_corr = float(np.median(corrs[a : b + 1]))
        if events and t0 <= events[-1]["end_s"]:
            events[-1]["end_s"] = round(max(events[-1]["end_s"], t1), 2)
            events[-1]["dur_s"] = round(events[-1]["end_s"] - events[-1]["start_s"], 2)
            events[-1]["net_mae"] = round(min(events[-1]["net_mae"], med_mae), 2)
        else:
            events.append({
                "start_s": round(t0, 2),
                "end_s": round(t1, 2),
                "dur_s": round(dur, 2),
                "net_mae": round(med_mae, 2),
                "corr": round(med_corr, 3),
            })
    return events


def _detect_wobble_stalls(
    times: list[float],
    blurs: list[np.ndarray],
    mean_flows: list[tuple[float, float]],
    scale_x: float,
    sample_fps: float,
) -> list[dict]:
    n = len(mean_flows)
    lag = max(2, int(round(sample_fps * 1.5)))
    if n <= lag or len(blurs) <= lag:
        return []

    flagged = np.zeros(len(times), dtype=bool)
    effs = np.ones(len(times), dtype=np.float32)
    for i in range(lag, min(len(times), n + 1)):
        seg = mean_flows[i - lag : i]
        path_len = float(sum(np.hypot(fx, fy) for fx, fy in seg)) * scale_x
        net_disp = float(np.hypot(sum(fx for fx, _ in seg), sum(fy for _, fy in seg))) * scale_x
        eff = net_disp / (path_len + 1e-6)
        net_mae = float(np.mean(np.abs(blurs[i] - blurs[i - lag])))
        effs[i] = eff
        if path_len >= 12.0 and eff < 0.35 and net_mae < 3.5:
            flagged[i] = True

    events: list[dict] = []
    start = None
    min_run = max(2, int(round(sample_fps * 0.5)))
    for i, flag in enumerate(flagged):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if (i - start) >= min_run:
                t0 = times[max(0, start - lag)]
                t1 = times[i - 1]
                events.append({
                    "start_s": round(t0, 2),
                    "end_s": round(t1, 2),
                    "dur_s": round(t1 - t0, 2),
                    "net_to_path": round(float(np.median(effs[start:i])), 2),
                })
            start = None
    if start is not None and (len(flagged) - start) >= min_run:
        t0 = times[max(0, start - lag)]
        t1 = times[len(flagged) - 1]
        events.append({
            "start_s": round(t0, 2),
            "end_s": round(t1, 2),
            "dur_s": round(t1 - t0, 2),
            "net_to_path": round(float(np.median(effs[start:])), 2),
        })
    return events


def _detect_tripod_locks(
    transitions: list[tuple[float, float, float, float]],
    sample_fps: float,
) -> list[dict]:
    """Detect >=3.0s 'locked tripod PPT' spans where >82% of outer border is static while an inner box changes."""
    if not transitions:
        return []
    flags = [
        (b_static > 82.0 and 0.05 <= inner_chg <= 45.0)
        for (_, _, b_static, inner_chg) in transitions
    ]
    runs: list[tuple[int, int]] = []
    start = None
    for i, f in enumerate(flags):
        if f and start is None:
            start = i
        elif not f and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(flags) - 1))

    gap_max = max(1, int(round(sample_fps * 0.25)))
    merged: list[tuple[int, int]] = []
    for a, b in runs:
        if merged and (a - merged[-1][1]) <= gap_max:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))

    events: list[dict] = []
    for a, b in merged:
        t0 = transitions[a][0]
        t1 = transitions[b][1]
        dur = t1 - t0
        if dur >= 3.0:
            seg = transitions[a : b + 1]
            events.append({
                "start_s": round(t0, 2),
                "end_s": round(t1, 2),
                "dur_s": round(dur, 2),
                "border_static_pct": round(float(np.median([x[2] for x in seg])), 1),
                "inner_moving_pct": round(float(np.median([x[3] for x in seg])), 1),
            })
    return events


def _evaluate_video(
    video_path: str,
    words_path: str | None = None,
    sample_fps: float = 10.0,
    aspect_arg: str | None = None,
    accent_hex: str = "#F25114",
    pipeline: str = "multimodal",
    theme: str = "daylight",
    target_fps: float | None = None,
    require_audio: bool = False,
    sfx_bed_path: str | None = None,
) -> tuple[int, dict]:
    if pipeline not in PIPELINE_CONFIGS:
        raise ValueError(f"Unknown pipeline '{pipeline}': expected one of {tuple(PIPELINE_CONFIGS)}")
    if theme not in THEMES:
        raise ValueError(f"Unknown theme '{theme}': expected one of {THEMES}")
    cfg = PIPELINE_CONFIGS[pipeline]
    norm_accent_hex, target_h_deg = _parse_accent_hex(accent_hex)
    is_orange_family = (target_h_deg <= 45.0) or (target_h_deg >= 345.0)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise SystemExit(f"ERROR: cannot open video {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = total_frames / fps if fps > 0 else 0.0
    actual_ratio = width / float(height) if height > 0 else 0.0

    step = max(1, int(round(fps / sample_fps)))
    sw, sh = 180, max(2, int(round(180 * height / width))) if width > 0 else 102
    scale_x = width / float(sw)

    # Outer 6% border for full-bleed coverage
    bh, bw = max(1, int(round(sh * 0.06))), max(1, int(round(sw * 0.06)))
    border_mask = np.zeros((sh, sw), dtype=bool)
    border_mask[:bh, :] = True
    border_mask[-bh:, :] = True
    border_mask[:, :bw] = True
    border_mask[:, -bw:] = True

    # Outer 12% border for tripod-lock camera vitality detection
    obh, obw = max(2, int(round(sh * 0.12))), max(2, int(round(sw * 0.12)))
    outer_border_mask = np.zeros((sh, sw), dtype=bool)
    outer_border_mask[:obh, :] = True
    outer_border_mask[-obh:, :] = True
    outer_border_mask[:, :obw] = True
    outer_border_mask[:, -obw:] = True

    prev_gray = None
    prev_t = 0.0
    first_small = None
    last_small = None

    times: list[float] = []
    lumas: list[float] = []
    p02_lumas: list[float] = []
    p10_lumas: list[float] = []
    p50_lumas: list[float] = []
    p95_lumas: list[float] = []
    p99_lumas: list[float] = []
    blurs: list[np.ndarray] = []
    accent_ratios: list[float] = []
    vivid_pcts: list[float] = []
    mud_pcts: list[float] = []
    off_hue_pcts: list[float] = []
    non_accent_sats: list[float] = []
    accent_frame_sats: list[float] = []
    accent_frame_hue_offsets: list[float] = []
    dof_ratios: list[float] = []
    center_sharps: list[float] = []
    non_void_borders: list[bool] = []
    flow_mags: list[float] = []
    mean_flows: list[tuple[float, float]] = []
    frame_diffs: list[float] = []
    event_times: list[float] = []
    tripod_transitions: list[tuple[float, float, float, float]] = []

    idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx == 0:
            first_small = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)
        last_small = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)

        if idx % step == 0:
            t = idx / fps
            small = last_small
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

            times.append(t)
            lumas.append(float(np.mean(gray)))
            p02_lumas.append(float(np.percentile(gray, 2)))
            p10_lumas.append(float(np.percentile(gray, 10)))
            p50_lumas.append(float(np.percentile(gray, 50)))
            p95_lumas.append(float(np.percentile(gray, 95)))
            p99_lumas.append(float(np.percentile(gray, 99)))
            blurs.append(cv2.GaussianBlur(gray, (7, 7), 1.6).astype(np.float32))

            border_px = gray[border_mask]
            non_void_borders.append(bool(float(np.mean(border_px)) >= 10.0 or float(np.std(border_px)) >= 4.0))

            sat_mask = (hsv[..., 1] >= 100) & (hsv[..., 2] >= 75)
            accent_ratios.append(float(np.mean(sat_mask)) * 100.0)

            h_deg = hsv[..., 0].astype(np.float32) * 2.0
            s = hsv[..., 1].astype(np.float32) / 255.0
            v = hsv[..., 2].astype(np.float32) / 255.0

            abs_dh = np.abs(h_deg - target_h_deg)
            dh = np.minimum(abs_dh, 360.0 - abs_dh)
            is_accent_hue = dh <= 24.0
            vivid_accent_mask = is_accent_hue & (s >= 0.60) & (v >= 0.45)
            broad_accent_mask = is_accent_hue & (s >= 0.40) & (v >= 0.30)

            if is_orange_family:
                mud_warm_mask = (
                    (h_deg >= 10.0) & (h_deg <= 55.0)
                    & (s >= 0.14) & (s < 0.50) & (v >= 0.10) & (v <= 0.60)
                    & (~vivid_accent_mask)
                )
            else:
                mud_warm_mask = (
                    (dh <= 35.0) & (s >= 0.14) & (s < 0.45)
                    & (v >= 0.10) & (v <= 0.60) & (~vivid_accent_mask)
                )

            off_hue_tint_mask = (dh > 28.0) & (s >= 0.14) & (v >= 0.10)
            non_accent_visible = (~broad_accent_mask) & (v >= 0.10)
            signed_dh = ((h_deg - target_h_deg + 180.0) % 360.0) - 180.0
            # In V2 web_25d/multimodal scenes, illustrated IP skin/blush sits at 15%-46% sat in the warm hue band;
            # keep a 50% sat floor for web_25d/multimodal so Blaze Orange chroma stability is never skewed by character blush.
            accent_s_min = 128 if pipeline in ("web_25d", "multimodal") else 50
            accent_chroma_mask = is_accent_hue & (hsv[..., 2] >= 45) & (hsv[..., 1] >= accent_s_min)
            if float(np.mean(accent_chroma_mask)) * 100.0 >= 0.4:
                accent_frame_sats.append(float(np.median(s[accent_chroma_mask])) * 100.0)
                accent_frame_hue_offsets.append(float(np.median(signed_dh[accent_chroma_mask])))

            vivid_pcts.append(float(np.mean(vivid_accent_mask)) * 100.0)
            mud_pcts.append(float(np.mean(mud_warm_mask)) * 100.0)
            off_hue_pcts.append(float(np.mean(off_hue_tint_mask)) * 100.0)
            non_accent_sats.append(float(np.median(s[non_accent_visible])) * 100.0 if np.any(non_accent_visible) else 0.0)

            lap = cv2.Laplacian(gray, cv2.CV_32F)
            lap_sq = lap * lap
            h3, w4 = max(1, sh // 3), max(1, sw // 4)
            center_lap = lap[h3 : 2 * h3, w4 : 3 * w4]
            c_sharp = float(np.mean(lap_sq[h3 : 2 * h3, w4 : 3 * w4]))
            e_sharp = float((np.mean(lap_sq[:h3, :]) + np.mean(lap_sq[2 * h3 :, :])) / 2.0)
            center_sharps.append(float(np.var(center_lap)))
            dof_ratios.append(c_sharp / (e_sharp + 1.0))

            if prev_gray is not None:
                abs_diff = cv2.absdiff(gray, prev_gray)
                frame_diffs.append(float(np.mean(abs_diff)))
                flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 13, 2, 5, 1.1, 0)
                mag = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
                flow_px = mag * scale_x
                fm = float(np.percentile(mag, 75)) * scale_x
                flow_mags.append(fm)
                mean_flows.append((float(np.mean(flow[..., 0])), float(np.mean(flow[..., 1]))))
                if fm >= 20.0 and (not event_times or (t - event_times[-1]) >= 0.35):
                    event_times.append(t)

                # Tripod lock metrics: outer 12% border near-zero shift vs inner moving area (% of total frame)
                b_static = float(np.mean(flow_px[outer_border_mask] < 0.45) * 100.0)
                inner_chg_mask = (flow_px[~outer_border_mask] >= 0.55) | (abs_diff[~outer_border_mask] >= 4)
                inner_chg = float(np.sum(inner_chg_mask) / float(sh * sw) * 100.0)
                tripod_transitions.append((prev_t, t, b_static, inner_chg))

            prev_gray = gray
            prev_t = t
        idx += 1
    cap.release()

    black_flashes = _detect_black_flashes(times, lumas, sample_fps, min_dur=cfg["black_flash_min_dur"])
    empty_voids = _detect_empty_void_frames(times, p99_lumas, duration)
    static_stalls = _detect_static_stalls(times, blurs, sample_fps)
    wobble_stalls = _detect_wobble_stalls(times, blurs, mean_flows, scale_x, sample_fps)
    tripod_locks = _detect_tripod_locks(tripod_transitions, sample_fps)

    loop_diff = (
        float(np.mean(cv2.absdiff(first_small, last_small)))
        if first_small is not None and last_small is not None
        else 999.0
    )

    calm_flows = sorted(flow_mags)[: max(1, int(len(flow_mags) * 0.6))]
    hold_drift = float(np.mean(calm_flows)) if calm_flows else 0.0
    dead_frame_pct = float(np.mean([d < 0.12 for d in frame_diffs]) * 100.0) if frame_diffs else 100.0

    clean_events = [
        et for et in event_times
        if not any(f["start_s"] - 0.15 <= et <= f["end_s"] + 0.15 for f in black_flashes)
    ]

    sync_abs_median = None
    if words_path and Path(words_path).exists():
        wdata = json.loads(Path(words_path).read_text(encoding="utf-8"))
        words = []
        if isinstance(wdata, dict) and "segments" in wdata:
            for seg in wdata["segments"]:
                for w in seg.get("words", []):
                    words.append(w.get("start_s", w.get("start", 0.0)))
        elif isinstance(wdata, list):
            words = [w.get("start_s", w.get("start", 0.0)) for w in wdata]
        if words and clean_events:
            warr = np.array(words, dtype=np.float32)
            offs = []
            for et in clean_events:
                d = (et - warr) * 1000.0
                k = int(np.argmin(np.abs(d)))
                if abs(d[k]) <= 500:
                    offs.append(abs(float(d[k])))
            if offs:
                sync_abs_median = round(float(np.median(offs)), 1)

    if vivid_pcts:
        hook_vals = vivid_pcts[:3] if duration < 0.5 else ([vp for tv, vp in zip(times, vivid_pcts) if 0.0 <= tv <= 3.0] or vivid_pcts[:3])
        hook_0_3s_vivid_pct = round(float(np.mean(hook_vals)), 2)
    else:
        hook_0_3s_vivid_pct = 0.0

    vivid_accent_mean_pct = round(float(np.mean(vivid_pcts)), 2) if vivid_pcts else 0.0
    vivid_accent_median_pct = round(float(np.median(vivid_pcts)), 2) if vivid_pcts else 0.0
    zero_vivid_floor = cfg["zero_vivid_floor"]
    zero_vivid_frames_pct = (
        round(float(np.mean([p < zero_vivid_floor for p in vivid_pcts]) * 100.0), 2)
        if vivid_pcts
        else 100.0
    )
    mud_tint_pct = round(float(np.mean(mud_pcts)), 2) if mud_pcts else 0.0
    off_hue_tint_pct = round(float(np.mean(off_hue_pcts)), 2) if off_hue_pcts else 0.0
    total_tint_leak_pct = round(mud_tint_pct + off_hue_tint_pct, 2)
    non_accent_sat_median_pct = round(float(np.median(non_accent_sats)), 2) if non_accent_sats else 0.0
    accent_sat_frame_count = len(accent_frame_sats)
    if accent_frame_sats:
        accent_sat_median_pct = round(float(np.median(accent_frame_sats)), 2)
        accent_sat_p10_pct = round(float(np.percentile(accent_frame_sats, 10)), 2)
        accent_sat_iqr_pct = round(float(np.percentile(accent_frame_sats, 75) - np.percentile(accent_frame_sats, 25)), 2)
    else:
        accent_sat_median_pct = 0.0
        accent_sat_p10_pct = 0.0
        accent_sat_iqr_pct = 0.0

    if accent_frame_hue_offsets:
        med_hue_offset = float(np.median(accent_frame_hue_offsets))
        accent_hue_median_deg = round((target_h_deg + med_hue_offset) % 360.0, 2)
        accent_hue_err_deg = round(abs(med_hue_offset), 2)
    else:
        accent_hue_median_deg = None
        accent_hue_err_deg = None

    audio_info = _probe_audio_loudness(video_path)
    sfx_max_db = None
    sfx_silence_p10_db = None
    if sfx_bed_path:
        sfx_probe = _probe_audio_loudness(sfx_bed_path)
        sfx_max_db = sfx_probe["audio_max_db"]
        sfx_silence_p10_db = _probe_sfx_silence_p10_db(sfx_bed_path)

    # IMPORTANT V2 FIX #1: NEVER truncate static_stall_events, wobble_suspected_events, or empty_void_events!
    metrics = {
        "pipeline": pipeline,
        "theme": theme,
        "file": video_path,
        "resolution": f"{width}x{height}",
        "aspect_ratio": round(actual_ratio, 4),
        "fps": round(fps, 2),
        "duration_s": round(duration, 2),
        "accent_hex": norm_accent_hex,
        "p02_luma_median": round(float(np.median(p02_lumas)), 1) if p02_lumas else 0.0,
        "p10_luma_median": round(float(np.median(p10_lumas)), 1) if p10_lumas else 0.0,
        "p50_luma_median": round(float(np.median(p50_lumas)), 1) if p50_lumas else 0.0,
        "p95_luma_median": round(float(np.median(p95_lumas)), 1) if p95_lumas else 0.0,
        "p95_luma_max": round(float(np.max(p95_lumas)), 1) if p95_lumas else 0.0,
        "mean_luma": round(float(np.mean(lumas)), 1) if lumas else 0.0,
        "accent_pct_median": round(float(np.median(accent_ratios)), 2) if accent_ratios else 0.0,
        "accent_pct_max": round(float(np.max(accent_ratios)), 2) if accent_ratios else 0.0,
        "hook_0_3s_vivid_pct": hook_0_3s_vivid_pct,
        "vivid_accent_mean_pct": vivid_accent_mean_pct,
        "vivid_accent_median_pct": vivid_accent_median_pct,
        "zero_vivid_frames_pct": zero_vivid_frames_pct,
        "mud_tint_pct": mud_tint_pct,
        "off_hue_tint_pct": off_hue_tint_pct,
        "total_tint_leak_pct": total_tint_leak_pct,
        "non_accent_sat_median_pct": non_accent_sat_median_pct,
        "accent_sat_frame_count": accent_sat_frame_count,
        "accent_sat_median_pct": accent_sat_median_pct,
        "accent_sat_p10_pct": accent_sat_p10_pct,
        "accent_sat_iqr_pct": accent_sat_iqr_pct,
        "accent_hue_median_deg": accent_hue_median_deg,
        "accent_hue_err_deg": accent_hue_err_deg,
        "has_audio": audio_info["has_audio"],
        "audio_lufs": audio_info["audio_lufs"],
        "audio_true_peak_db": audio_info["audio_true_peak_db"],
        "audio_max_db": audio_info["audio_max_db"],
        "sfx_max_db": sfx_max_db,
        "sfx_silence_p10_db": sfx_silence_p10_db,
        "mean_dof_ratio": round(float(np.mean(dof_ratios)), 2) if dof_ratios else 0.0,
        "center_sharpness": round(float(np.mean(center_sharps)), 2) if center_sharps else 0.0,
        "pct_frames_non_void_border": round(float(np.mean(non_void_borders) * 100.0), 2) if non_void_borders else 0.0,
        "hold_drift_px": round(hold_drift, 2),
        "dead_frame_pct": round(dead_frame_pct, 1),
        "static_stall_count": len(static_stalls),
        "static_stall_events": static_stalls,
        "wobble_suspected_count": len(wobble_stalls),
        "wobble_suspected_events": wobble_stalls,
        "tripod_lock_count": len(tripod_locks),
        "tripod_lock_events": tripod_locks,
        "black_flash_count": len(black_flashes),
        "black_flash_events": black_flashes,
        "empty_void_count": len(empty_voids),
        "empty_void_events": empty_voids,
        "loop_frame_diff": round(loop_diff, 2),
        "sync_abs_median_ms": sync_abs_median,
    }

    allowed_fps = (float(target_fps),) if target_fps is not None else cfg["allowed_fps"]
    fps_ok = any(abs(fps - exp_fps) <= 0.5 for exp_fps in allowed_fps)
    fps_targets = " or ".join(f"{f:.1f}" for f in allowed_fps)
    checks: list[tuple[str, bool, str]] = [
        ("fps_match", fps_ok, f"{fps:.2f} fps (target: {fps_targets})"),
    ]
    if aspect_arg:
        expected = ASPECT_RATIOS.get(aspect_arg)
        if expected is None and ":" in aspect_arg:
            aw, ah = aspect_arg.split(":", 1)
            expected = float(aw) / float(ah)
        if expected is not None:
            checks.append((
                "aspect_match",
                abs(actual_ratio - expected) <= 0.02,
                f"{width}x{height} ({actual_ratio:.4f}) vs {aspect_arg} ({expected:.4f})",
            ))

    if theme in ("dark", "darkroom"):
        polarity_check = (
            "darkroom_floor",
            metrics["p10_luma_median"] <= cfg["p10_max"],
            f"P10 Luma={metrics['p10_luma_median']} (target <= {cfg['p10_max']})",
        )
        p95_med_cap = cfg["p95_median_max"]
        p95_max_cap = cfg["p95_max_max"]
    elif theme == "daylight":
        polarity_check = (
            "daylight_polarity",
            (
                metrics["mean_luma"] >= 120.0
                and metrics["p10_luma_median"] >= 50.0
                and metrics["p02_luma_median"] <= 125.0
                and metrics["p95_luma_max"] <= 253.0
            ),
            (
                f"mean_luma={metrics['mean_luma']} (>=120.0), P10={metrics['p10_luma_median']} (>=50.0), "
                f"P02={metrics['p02_luma_median']} (<=125.0), P95_max={metrics['p95_luma_max']} (<=253.0)"
            ),
        )
        p95_med_cap = max(cfg["p95_median_max"], 246.0)
        p95_max_cap = max(cfg["p95_max_max"], 253.0)
    elif theme == "video_backdrop":
        polarity_check = (
            "video_backdrop_polarity",
            metrics["p95_luma_median"] >= 55.0 and metrics["p02_luma_median"] <= 135.0 and metrics["p95_luma_max"] <= 254.0,
            f"P95_med={metrics['p95_luma_median']} (>=55.0), P02={metrics['p02_luma_median']} (<=135.0), P95_max={metrics['p95_luma_max']} (<=254.0)",
        )
        p95_med_cap = max(cfg["p95_median_max"], 248.0)
        p95_max_cap = max(cfg["p95_max_max"], 254.0)
    else:  # mixed
        polarity_check = (
            "mixed_polarity",
            metrics["p02_luma_median"] <= 115.0 and metrics["p95_luma_max"] <= 253.0,
            f"P02={metrics['p02_luma_median']} (<=115.0), P95_max={metrics['p95_luma_max']} (<=253.0)",
        )
        p95_med_cap = max(cfg["p95_median_max"], 246.0)
        p95_max_cap = max(cfg["p95_max_max"], 253.0)

    chroma_strict = bool(cfg["chroma_required"]) and theme != "video_backdrop"
    orange_strict = bool(cfg["chroma_required"])

    checks.extend([
        polarity_check,
        (
            "paper_no_clip",
            metrics["p95_luma_median"] <= p95_med_cap and metrics["p95_luma_max"] <= p95_max_cap,
            f"P95 median={metrics['p95_luma_median']}, max={metrics['p95_luma_max']} (target median<={p95_med_cap}, max<={p95_max_cap})",
        ),
        (
            "chromatic_purity" if chroma_strict else "chromatic_purity_info",
            metrics["total_tint_leak_pct"] <= 8.0 and metrics["non_accent_sat_median_pct"] <= 8.0,
            f"Tint leak={metrics['total_tint_leak_pct']}% (mud={metrics['mud_tint_pct']}%, off_hue={metrics['off_hue_tint_pct']}%), non-accent median sat={metrics['non_accent_sat_median_pct']}% ({'target' if chroma_strict else 'ref'} <= 8.0%)",
        ),
        (
            "orange_chroma_stability" if orange_strict else "orange_chroma_stability_info",
            (
                accent_sat_frame_count >= 3
                and accent_sat_median_pct >= 76.0
                and accent_sat_p10_pct >= 58.0
                and accent_sat_iqr_pct <= 22.0
                and accent_hue_err_deg is not None
                and accent_hue_err_deg <= 12.0
            ),
            f"Median sat={accent_sat_median_pct}% ({'target' if orange_strict else 'ref'} >=76.0), P10={accent_sat_p10_pct}% (>=58.0), IQR={accent_sat_iqr_pct}% (<=22.0), hue_err={accent_hue_err_deg}deg (<=12.0), accent frames={accent_sat_frame_count} (>=3)",
        ),
        (
            "vivid_accent_presence" if orange_strict else "vivid_accent_presence_info",
            (
                metrics["hook_0_3s_vivid_pct"] >= cfg["hook_vivid_min"]
                and metrics["vivid_accent_mean_pct"] >= cfg["vivid_mean_min"]
                and metrics["vivid_accent_median_pct"] <= cfg["vivid_median_max"]
                and metrics["zero_vivid_frames_pct"] <= cfg["zero_vivid_max"]
            ),
            f"Hook 0-3s vivid={metrics['hook_0_3s_vivid_pct']}% (>={cfg['hook_vivid_min']}), mean={metrics['vivid_accent_mean_pct']}% (>={cfg['vivid_mean_min']}), median={metrics['vivid_accent_median_pct']}% (<={cfg['vivid_median_max']}), zero-vivid frames={metrics['zero_vivid_frames_pct']}% (<={cfg['zero_vivid_max']})",
        ),
        (
            "accent_discipline_info",
            1.5 <= metrics["accent_pct_median"] <= 18.0,
            f"Legacy Median Accent={metrics['accent_pct_median']}% (ref 1.5-18%)",
        ),
        (
            "dof_separation" if cfg["dof_required"] else "dof_separation_info",
            metrics["mean_dof_ratio"] >= cfg["dof_min"],
            f"DOF Ratio={metrics['mean_dof_ratio']} ({'target' if cfg['dof_required'] else 'ref'} >= {cfg['dof_min']})",
        ),
    ])

    if cfg["full_bleed_min"] is not None:
        checks.append((
            "full_bleed_coverage",
            metrics["pct_frames_non_void_border"] >= cfg["full_bleed_min"],
            f"Non-void outer 6% border frames={metrics['pct_frames_non_void_border']}% (target >= {cfg['full_bleed_min']}%)",
        ))

    if cfg["center_sharpness_min"] is not None and cfg["p50_max"] is not None:
        checks.append((
            "native_2d_crispness",
            metrics["center_sharpness"] >= cfg["center_sharpness_min"] and metrics["p50_luma_median"] <= cfg["p50_max"],
            f"Center sharpness={metrics['center_sharpness']} (>={cfg['center_sharpness_min']}), P50 luma={metrics['p50_luma_median']} (<={cfg['p50_max']})",
        ))

    cam_vit_name = "camera_vitality" if cfg["camera_vitality_required"] else "camera_vitality_info"
    checks.extend([
        (
            cam_vit_name,
            metrics["tripod_lock_count"] == 0,
            f"{metrics['tripod_lock_count']} locked-tripod PPT spans >=3.0s (>82% outer border static) detected ({'target: 0' if cfg['camera_vitality_required'] else 'info only'})",
        ),
        (
            "no_dead_frames",
            metrics["hold_drift_px"] >= cfg["hold_drift_min"] and metrics["dead_frame_pct"] <= cfg["dead_frame_max"],
            f"Hold drift={metrics['hold_drift_px']}px (>={cfg['hold_drift_min']}), frozen={metrics['dead_frame_pct']}% (<={cfg['dead_frame_max']}%)",
        ),
        ("no_static_stalls", metrics["static_stall_count"] == 0, f"{metrics['static_stall_count']} visual stall spans >=2.0s detected (target: 0)"),
        ("wobble_suspected_info", metrics["wobble_suspected_count"] == 0, f"{metrics['wobble_suspected_count']} oscillating/low-net-progress spans flagged"),
        ("no_black_flashes", metrics["black_flash_count"] == 0 and metrics["empty_void_count"] == 0, f"{metrics['black_flash_count']} black-flash dips + {metrics['empty_void_count']} empty-void spans (p99<32) detected (target: 0)"),
        ("loop_alignment_info", metrics["loop_frame_diff"] <= 18.0, f"End-to-start mean pixel diff={metrics['loop_frame_diff']} (<=18 strong seamless loop)"),
    ])

    if sync_abs_median is not None:
        checks.append(("av_sync", sync_abs_median <= 110.0, f"Median |offset|={sync_abs_median}ms (target <= 110ms)"))

    sfx_ok = (
        True
        if not sfx_bed_path
        else (sfx_max_db is not None and sfx_max_db >= -18.0 and sfx_silence_p10_db is not None and sfx_silence_p10_db <= -38.0)
    )
    sfx_note = (
        f"; sfx_max_db={sfx_max_db}dB (target >= -18.0), sfx_silence_p10_db={sfx_silence_p10_db}dB (target <= -38.0)"
        if sfx_bed_path
        else ""
    )
    if audio_info["has_audio"]:
        lufs_val = audio_info["audio_lufs"]
        max_db_val = audio_info["audio_max_db"]
        audio_ok = lufs_val is not None and -16.5 <= lufs_val <= -12.0 and max_db_val is not None and max_db_val <= -0.3 and sfx_ok
        checks.append((
            "audio_master",
            audio_ok,
            f"LUFS={lufs_val} (target -16.5..-12.0), max_db={max_db_val}dB (<=-0.3), true_peak={audio_info['audio_true_peak_db']}dBFS{sfx_note}",
        ))
    elif require_audio or sfx_bed_path:
        audio_ok = (not require_audio) and sfx_ok
        detail = (
            f"No audio stream found in video (--require-audio enforced){sfx_note}"
            if require_audio
            else f"No video audio stream; sfx_max_db={sfx_max_db}dB (target >= -18.0), sfx_silence_p10_db={sfx_silence_p10_db}dB (target <= -38.0)"
        )
        checks.append(("audio_master", audio_ok, detail))
    else:
        checks.append(("audio_master_info", True, "No audio stream in video (silent render; pass --require-audio to enforce)"))

    report = {
        "metrics": metrics,
        "checks": [{"name": n, "pass": bool(ok), "detail": d} for n, ok, d in checks],
    }
    failed = [n for n, ok, _ in checks if not ok and not n.endswith("_info")]
    return (0 if not failed else 2), report


def _safe_promote(src_path: Path, dst_path: Path) -> None:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst_path.with_name(f".{dst_path.name}.promoting.tmp")
    shutil.copy2(src_path, tmp_dst)
    os.replace(tmp_dst, dst_path)


def audit_video(
    video_path: str,
    words_path: str | None = None,
    sample_fps: float = 10.0,
    aspect_arg: str | None = "16:9",
    accent_hex: str = "#F25114",
    pipeline: str = "multimodal",
    theme: str = "daylight",
    target_fps: float | None = None,
    require_audio: bool = False,
    sfx_bed_path: str | None = None,
    promote_to: str | None = None,
) -> int:
    exit_code, report = _evaluate_video(
        video_path=video_path,
        words_path=words_path,
        sample_fps=sample_fps,
        aspect_arg=aspect_arg,
        accent_hex=accent_hex,
        pipeline=pipeline,
        theme=theme,
        target_fps=target_fps,
        require_audio=require_audio,
        sfx_bed_path=sfx_bed_path,
    )
    if promote_to:
        dst = Path(promote_to).resolve()
        if exit_code == 0:
            _safe_promote(Path(video_path).resolve(), dst)
            report["promotion"] = {
                "requested_to": str(dst),
                "promoted": True,
                "reason": "QA exit_code == 0; safely promoted draft to final.",
            }
        else:
            report["promotion"] = {
                "requested_to": str(dst),
                "promoted": False,
                "reason": f"REFUSED promotion because QA failed with exit_code={exit_code}.",
            }
    print(json.dumps(report, indent=2))
    return exit_code


def _open_mp4_writer(path: str, width: int, height: int, fps: float) -> cv2.VideoWriter:
    for codec in ("mp4v", "avc1"):
        writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*codec), fps, (width, height))
        if writer.isOpened():
            return writer
    raise RuntimeError(f"Failed to open cv2.VideoWriter for {path}")


def _write_self_test_clips(tmp_dir: Path) -> dict[str, Path]:
    w, h, fps60, n150 = 360, 480, 60.0, 150
    bg_bgr = (13, 13, 13)
    paper_bgr = (233, 235, 235)
    orange_bgr = (20, 81, 242)

    # Case A: Three.js Darkroom Spatial 3D-like PASS (60fps, 3:4)
    case_a_path = tmp_dir / "case_a_pass.mp4"
    wa = _open_mp4_writer(str(case_a_path), w, h, fps60)
    for f in range(n150):
        p = f / float(n150 - 1)
        periphery = np.full((h, w, 3), bg_bgr, dtype=np.uint8)
        for bx0, dx_b, by, rad, lum in [(-20, 260, 74, 58, 138), (360, -240, 406, 62, 134), (110, 140, 108, 44, 118), (60, 190, 372, 46, 122)]:
            cv2.circle(periphery, (int(round(bx0 + p * dx_b)), by), rad, (lum, lum, lum), -1)
        frame = cv2.GaussianBlur(periphery, (45, 45), 14.0)
        ox = int(round(70 + p * 80))
        cv2.rectangle(frame, (ox, 180), (ox + 140, 300), orange_bgr, -1)
        cx = int(round(98 + p * 64))
        cv2.rectangle(frame, (cx, 174), (cx + 108, 306), paper_bgr, 4)
        for k in range(4):
            cv2.line(frame, (cx + 10, 192 + k * 28), (cx + 98, 192 + k * 28), paper_bgr, 4)
        cv2.line(frame, (cx + 54, 174), (cx + 54, 306), paper_bgr, 3)
        wa.write(frame)
    wa.release()

    # Case B: Muddy Brown + Blue Tint + Weak Orange FAIL (60fps)
    case_b_path = tmp_dir / "case_b_muddy_fail.mp4"
    wb = _open_mp4_writer(str(case_b_path), w, h, fps60)
    wall_top = np.array([33.0, 58.0, 92.0], dtype=np.float32)
    wall_mid = np.array([20.0, 25.0, 31.0], dtype=np.float32)
    wall_grad = np.zeros((320, w, 3), dtype=np.uint8)
    for y in range(320):
        t_y = y / 319.0
        wall_grad[y, :, :] = np.clip(wall_top * (1.0 - t_y) + wall_mid * t_y, 0, 255).astype(np.uint8)
    for f in range(n150):
        p = f / float(n150 - 1)
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        split_y = int(round(256 + p * 48))
        frame[:split_y, :, :] = wall_grad[:split_y, :, :]
        frame[split_y:, :, :] = (56, 34, 22)
        cv2.rectangle(frame, (int(round(30 + p * 180)), 70), (int(round(120 + p * 180)), 150), (24, 32, 42), -1)
        dx = int(round(40 + p * 250))
        cv2.rectangle(frame, (dx, 200), (dx + 26, 226), orange_bgr, -1)
        wb.write(frame)
    wb.release()

    # Case C: Flat 2D PPT Grid-Card Deck FAIL in threejs_darkroom (60fps)
    case_c_path = tmp_dir / "case_c_flat_2d_fail.mp4"
    wc = _open_mp4_writer(str(case_c_path), w, h, fps60)
    for f in range(n150):
        p = f / float(n150 - 1)
        frame = np.full((h, w, 3), bg_bgr, dtype=np.uint8)
        shift_y = int(round(p * 120))
        for gx in range(24, w, 56):
            cv2.line(frame, (gx, 0), (gx, h - 1), paper_bgr, 1)
        for base_y in range(-120, h + 120, 48):
            gy = base_y + shift_y
            if 0 <= gy < h:
                cv2.line(frame, (0, gy), (w - 1, gy), paper_bgr, 1)
        cards = [
            (20, (24 + shift_y) % (h - 90), 150, 72, False),
            (190, (24 + shift_y) % (h - 90), 150, 72, True),
            (20, 344 + (shift_y % 48), 150, 72, True),
            (190, 344 + (shift_y % 48), 150, 72, False),
            (24, 188, 312, 88, False),
        ]
        cv2.rectangle(frame, (16, 12), (344, 148), paper_bgr, 2)
        cv2.rectangle(frame, (16, 332), (344, 468), paper_bgr, 2)
        for bar_y in (28, 48, 68, 88, 108, 128, 348, 368, 388, 408, 428, 448):
            x_off = int(round(28 + p * 100))
            cv2.line(frame, (x_off, bar_y), (x_off + 190, bar_y), paper_bgr, 2)
        for cx0, cy0, cw0, ch0, is_accent in cards:
            cv2.rectangle(frame, (cx0, cy0), (cx0 + cw0, cy0 + ch0), paper_bgr, 2)
            if is_accent:
                cv2.rectangle(frame, (cx0 + 8, cy0 + 8), (cx0 + cw0 - 8, cy0 + 44), orange_bgr, -1)
        bx = int(round(32 + p * 80))
        cv2.rectangle(frame, (bx, 204), (bx + 150, 260), orange_bgr, -1)
        wc.write(frame)
    wc.release()

    # Case D: Blender 3D Bright Architectural Cutaway PASS (30fps, 75 frames)
    case_d_path = tmp_dir / "case_d_blender3d_pass.mp4"
    wd = _open_mp4_writer(str(case_d_path), w, h, 30.0)
    n75 = 75
    for f in range(n75):
        p = f / float(n75 - 1)
        frame = np.full((h, w, 3), (58, 58, 58), dtype=np.uint8)
        frame[:240, :, :] = paper_bgr
        pan = int(round(p * 110))
        for gx in range(-120, w + 120, 84):
            cx_col = gx + pan
            cv2.rectangle(frame, (cx_col, 16), (cx_col + 26, 232), (188, 188, 188), -1)
            cv2.rectangle(frame, (cx_col, 248), (cx_col + 26, 464), (32, 32, 32), -1)
        cv2.rectangle(frame, (0, 232), (w, 248), (28, 28, 28), -1)
        ex = int(round(50 + p * 120))
        ey = int(round(120 + p * 160))
        cv2.rectangle(frame, (ex, ey), (ex + 110, ey + 78), orange_bgr, -1)
        cv2.rectangle(frame, (ex + 8, ey + 8), (ex + 102, ey + 70), (22, 22, 22), 3)
        wd.write(frame)
    wd.release()

    # Case F: Native 2D Terminal PASS (60fps)
    case_f_path = tmp_dir / "case_f_native2d_pass.mp4"
    wf = _open_mp4_writer(str(case_f_path), w, h, fps60)
    for f in range(n150):
        p = f / float(n150 - 1)
        frame = np.full((h, w, 3), (8, 8, 8), dtype=np.uint8)
        cv2.rectangle(frame, (6, 6), (w - 7, h - 7), (140, 140, 140), 1)
        cv2.line(frame, (6, 96), (w - 7, 96), (140, 140, 140), 1)
        cv2.line(frame, (180, 96), (180, h - 7), (140, 140, 140), 1)
        scroll_y = int(round(p * 180))
        for r in range(-6, 18):
            ry = 112 + (r * 26 - scroll_y) % 360
            if 104 <= ry <= h - 18:
                bar_w = 110 + ((r * 37) % 52)
                cv2.rectangle(frame, (18, ry), (18 + bar_w, ry + 7), paper_bgr, -1)
                cv2.rectangle(frame, (194, ry), (194 + min(140, bar_w), ry + 7), (196, 196, 196), -1)
        cv2.line(frame, (18, 48), (int(round(18 + p * 220)) + 18, 48), paper_bgr, 2)
        ox = int(round(18 + p * 120))
        cv2.rectangle(frame, (ox, 208), (ox + 150, 230), orange_bgr, -1)
        wf.write(frame)
    wf.release()

    # Case I: Bright Architectural Daylight Clean PASS under --theme daylight (30fps)
    case_i_path = tmp_dir / "case_i_daylight_clean.mp4"
    wi = _open_mp4_writer(str(case_i_path), w, h, 30.0)
    for f in range(n75):
        p = f / float(n75 - 1)
        frame = np.full((h, w, 3), (196, 196, 196), dtype=np.uint8)
        pan = int(round(p * 110))
        for gx in range(-120, w + 120, 84):
            cx_col = gx + pan
            cv2.rectangle(frame, (cx_col, 16), (cx_col + 26, h - 16), (174, 174, 174), -1)
            cv2.rectangle(frame, (cx_col + 26, 28), (cx_col + 36, h - 28), (228, 228, 228), -1)
        sx = int(round(36 + p * 140))
        sy = int(round(290 - p * 90))
        cv2.rectangle(frame, (sx, sy), (sx + 100, sy + 92), (16, 16, 16), -1)
        ex = int(round(60 + p * 120))
        ey = int(round(90 + p * 120))
        cv2.rectangle(frame, (ex, ey), (ex + 100, ey + 74), orange_bgr, -1)
        cv2.rectangle(frame, (ex + 8, ey + 8), (ex + 92, ey + 66), (22, 22, 22), 2)
        wi.write(frame)
    wi.release()

    # Case K: Multimodal Mixed Footage PASS (30fps, 16:9, 3.0s)
    case_k_path = tmp_dir / "case_k_multimodal_pass.mp4"
    w16, h16, n90 = 640, 360, 90
    wk = _open_mp4_writer(str(case_k_path), w16, h16, 30.0)
    for f in range(n90):
        if f < 45:
            p = f / 44.0
            periphery = np.full((h16, w16, 3), bg_bgr, dtype=np.uint8)
            for bx0, dx_b, by, rad, lum in [(-20, 280, 66, 56, 134), (520, -260, 294, 58, 128)]:
                cv2.circle(periphery, (int(round(bx0 + p * dx_b)), by), rad, (lum, lum, lum), -1)
            frame = cv2.GaussianBlur(periphery, (41, 41), 12.0)
            ox = int(round(120 + p * 180))
            cv2.rectangle(frame, (ox, 110), (ox + 150, 240), orange_bgr, -1)
            cx = int(round(190 + p * 140))
            cv2.rectangle(frame, (cx, 92), (cx + 180, 268), paper_bgr, 4)
        else:
            p = (f - 45) / 44.0
            frame = np.full((h16, w16, 3), (250, 247, 245), dtype=np.uint8)
            cv2.rectangle(frame, (0, 0), (144, h16), (235, 99, 37), -1)
            cv2.rectangle(frame, (164, 18), (620, 62), (42, 32, 24), -1)
            scroll = int(round(p * 130))
            for r in range(6):
                ry = 172 + ((r * 34 - scroll) % 180)
                if 164 <= ry <= 332:
                    cv2.rectangle(frame, (172, ry), (590, ry + 18), (218, 212, 206), -1)
            mx, my = int(round(200 + p * 340)), int(round(110 + p * 180))
            cv2.circle(frame, (mx, my), 9, (20, 20, 20), -1)
        wk.write(frame)
    wk.release()

    # Case L (Noisy SFX bed) + Case R (Clean SFX bed)
    sr = 48000
    n_samples = int(sr * 2.5)
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, size=n_samples).astype(np.float32)
    noise *= (10.0 ** (-24.0 / 20.0)) / float(np.sqrt(np.mean(noise * noise)))
    hit_len = int(sr * 0.08)
    t_hit = np.arange(hit_len, dtype=np.float32) / sr
    hit = (10.0 ** (-10.0 / 20.0)) * np.sin(2.0 * np.pi * 600.0 * t_hit) * np.hanning(hit_len)
    for start_idx in (int(sr * 0.5), int(sr * 1.5)):
        noise[start_idx : start_idx + hit_len] += hit
    case_l_sfx_path = tmp_dir / "case_l_noisy_sfx.wav"
    with wave.open(str(case_l_sfx_path), "wb") as wf_l:
        wf_l.setnchannels(1); wf_l.setsampwidth(2); wf_l.setframerate(sr)
        wf_l.writeframes(np.clip(np.round(noise * 32767.0), -32768, 32767).astype(np.int16).tobytes())

    clean_sfx = np.zeros(n_samples, dtype=np.float32)
    for start_idx in (int(sr * 0.5), int(sr * 1.5)):
        clean_sfx[start_idx : start_idx + hit_len] += hit
    case_r_sfx_path = tmp_dir / "case_r_clean_sfx.wav"
    with wave.open(str(case_r_sfx_path), "wb") as wf_r:
        wf_r.setnchannels(1); wf_r.setsampwidth(2); wf_r.setframerate(sr)
        wf_r.writeframes(np.clip(np.round(clean_sfx * 32767.0), -32768, 32767).astype(np.int16).tobytes())

    clean_vo_path = tmp_dir / "clean_vo.wav"
    t_vo = np.arange(n_samples, dtype=np.float32) / sr
    clean_vo = (10.0 ** (-11.0 / 20.0)) * np.sin(2.0 * np.pi * 220.0 * t_vo)
    with wave.open(str(clean_vo_path), "wb") as wf_vo:
        wf_vo.setnchannels(1); wf_vo.setsampwidth(2); wf_vo.setframerate(sr)
        wf_vo.writeframes(np.clip(np.round(clean_vo * 32767.0), -32768, 32767).astype(np.int16).tobytes())

    case_l_video_path = tmp_dir / "case_l_clean_video_with_audio.mp4"
    ffmpeg = _resolve_bin("ffmpeg")
    mux_res = subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(case_d_path), "-i", str(clean_vo_path), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(case_l_video_path)],
        capture_output=True, check=False,
    )
    if mux_res.returncode != 0 or not case_l_video_path.exists():
        case_l_video_path = case_d_path

    # Case M (V2): Long video with 18 DISTINCT static stalls to verify ZERO truncation!
    case_m_path = tmp_dir / "case_m_18_stalls_fail.mp4"
    wm = _open_mp4_writer(str(case_m_path), 320, 180, 10.0)
    slide_a = np.full((180, 320, 3), (236, 236, 236), dtype=np.uint8)
    cv2.rectangle(slide_a, (24, 24), (296, 156), (40, 40, 40), 2)
    cv2.rectangle(slide_a, (48, 60), (190, 110), orange_bgr, -1)
    for k in range(18):
        # 2.3s pure static hold
        for _ in range(23):
            wm.write(slide_a)
        # 1.8s strong motion burst (18 frames) so lag=1.5s breaks cleanly between every stall
        for bf in range(18):
            bp = bf / 17.0
            burst = np.full((180, 320, 3), (236, 236, 236), dtype=np.uint8)
            bx = int(round(-40 + bp * 320))
            cv2.rectangle(burst, (bx, 20), (bx + 120, 160), (24, 24, 24), -1)
            cv2.rectangle(burst, (320 - bx - 90, 40), (320 - bx, 140), orange_bgr, -1)
            wm.write(burst)
    wm.release()

    # Case O1 (V2): Locked-tripod PPT / inner-window-only (16:9, 30fps, 4.0s)
    # Outer 12% border is 100% frozen while a ~32% inner viewport box scrolls continuously
    # (so static_stalls & hold_drift pass, while camera_vitality catches the locked tripod!)
    case_o1_path = tmp_dir / "case_o1_tripod_lock.mp4"
    wo1 = _open_mp4_writer(str(case_o1_path), 640, 360, 30.0)
    base_ppt = np.full((360, 640, 3), (238, 238, 234), dtype=np.uint8)
    cv2.rectangle(base_ppt, (16, 14), (624, 346), (52, 52, 52), 3)
    cv2.rectangle(base_ppt, (32, 24), (240, 52), orange_bgr, -1)
    cv2.rectangle(base_ppt, (32, 304), (608, 332), (80, 80, 80), -1)
    for f in range(120):
        p = f / 119.0
        fr = base_ppt.copy()
        # Inner viewport window inside [130..510, 84..276] (~31.7% of frame, completely inside 12% border)
        cv2.rectangle(fr, (130, 84), (510, 276), (214, 214, 210), -1)
        cv2.rectangle(fr, (130, 84), (510, 276), (80, 80, 80), 2)
        scroll = int(round(p * 320))
        for r in range(6):
            ry = 94 + ((r * 34 - scroll) % 170)
            if 92 <= ry <= 254:
                col = orange_bgr if r % 3 == 0 else (48, 48, 48)
                bx = 148 + ((r * 53 + scroll) % 140)
                cv2.rectangle(fr, (bx, ry), (min(495, bx + 160), ry + 18), col, -1)
        wo1.write(fr)
    wo1.release()

    # Case O2 (V2): True kinetic web_25d camera move (16:9, 30fps, 3.5s)
    case_o2_path = tmp_dir / "case_o2_web25d_kinetic_pass.mp4"
    wo2 = _open_mp4_writer(str(case_o2_path), 640, 360, 30.0)
    for f in range(105):
        p = f / 104.0
        fr = np.full((360, 640, 3), (236, 236, 232), dtype=np.uint8)
        pan_x = int(round(p * 180))
        for gx in range(-180, 820, 90):
            cv2.line(fr, (gx - pan_x, 0), (gx - pan_x, 359), (204, 204, 200), 2)
        for gy in range(0, 360, 90):
            cv2.line(fr, (0, gy), (639, gy), (204, 204, 200), 2)
        # Moving cards & dark ink prop + Blaze Orange highlight across whole frame including borders
        cx = int(round(20 + p * 240))
        cv2.rectangle(fr, (cx, 30), (cx + 210, 320), (242, 242, 240), -1)
        cv2.rectangle(fr, (cx, 30), (cx + 210, 320), (24, 24, 24), 3)
        cv2.rectangle(fr, (cx + 18, 64), (cx + 186, 128), orange_bgr, -1)
        cv2.rectangle(fr, (cx + 18, 150), (cx + 160, 280), (20, 20, 20), -1)
        wo2.write(fr)
    wo2.release()

    # Case P (V2): 9:16 vertical kinetic clip PASS (30fps, 360x640)
    case_p_path = tmp_dir / "case_p_9_16_pass.mp4"
    wp = _open_mp4_writer(str(case_p_path), 360, 640, 30.0)
    for f in range(90):
        p = f / 89.0
        fr = np.full((640, 360, 3), (206, 206, 202), dtype=np.uint8)
        shift_y = int(round(p * 320))
        for gy in range(-320, 960, 64):
            cv2.rectangle(fr, (16, gy + shift_y), (344, gy + shift_y + 26), (174, 174, 170), -1)
            cv2.rectangle(fr, (24, gy + shift_y + 26), (336, gy + shift_y + 38), (232, 232, 228), -1)
        cy = int(round(60 + p * 220))
        cv2.rectangle(fr, (60, cy), (180, cy + 96), (20, 20, 20), -1)
        cv2.rectangle(fr, (190, cy + 12), (310, cy + 88), orange_bgr, -1)
        wp.write(fr)
    wp.release()

    # Case Q (V2): video_backdrop theme PASS (16:9, 30fps)
    case_q_path = tmp_dir / "case_q_video_backdrop_pass.mp4"
    wq = _open_mp4_writer(str(case_q_path), 640, 360, 30.0)
    for f in range(90):
        p = f / 89.0
        # Simulated real product keynote video backdrop (bluish keynote stage) + Blaze Orange overlay
        fr = np.full((360, 640, 3), (128, 72, 34), dtype=np.uint8)
        pan_x = int(round(p * 180))
        cv2.rectangle(fr, (60 + pan_x, 40), (320 + pan_x, 310), (190, 140, 80), -1)
        cv2.rectangle(fr, (40 + pan_x, 120), (210 + pan_x, 220), orange_bgr, -1)
        cv2.rectangle(fr, (360 - pan_x // 2, 220), (580 - pan_x // 2, 320), (230, 230, 230), 3)
        wq.write(fr)
    wq.release()

    return {
        "case_a": case_a_path,
        "case_b": case_b_path,
        "case_c": case_c_path,
        "case_d": case_d_path,
        "case_f": case_f_path,
        "case_i": case_i_path,
        "case_k": case_k_path,
        "case_l_video": case_l_video_path,
        "case_l_sfx": case_l_sfx_path,
        "case_r_sfx": case_r_sfx_path,
        "case_m": case_m_path,
        "case_o1": case_o1_path,
        "case_o2": case_o2_path,
        "case_p": case_p_path,
        "case_q": case_q_path,
    }


def _run_self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        clips = _write_self_test_clips(tmp_dir)

        def _run_case(path: Path, pipeline: str, theme: str, aspect: str, sfx_bed: str | None = None, promote_to: str | None = None) -> dict:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = audit_video(
                    str(path),
                    aspect_arg=aspect,
                    accent_hex="#F25114",
                    pipeline=pipeline,
                    theme=theme,
                    sfx_bed_path=sfx_bed,
                    promote_to=promote_to,
                )
            rep = json.loads(buf.getvalue())
            return {
                "exit_code": code,
                "checks": {c["name"]: c["pass"] for c in rep["checks"]},
                "metrics": rep["metrics"],
                "promotion": rep.get("promotion"),
            }

        # Regression cases
        a = _run_case(clips["case_a"], "threejs_darkroom", "darkroom", "3:4")
        assert a["exit_code"] == 0 and a["checks"]["chromatic_purity"] and a["checks"]["dof_separation"], a

        b = _run_case(clips["case_b"], "threejs_darkroom", "darkroom", "3:4")
        assert b["exit_code"] == 2 and not b["checks"]["chromatic_purity"] and not b["checks"]["vivid_accent_presence"], b

        c = _run_case(clips["case_c"], "threejs_darkroom", "darkroom", "3:4")
        assert c["exit_code"] == 2 and not c["checks"]["dof_separation"], c

        d = _run_case(clips["case_d"], "blender_3d", "darkroom", "3:4")
        assert d["exit_code"] == 0 and d["checks"]["darkroom_floor"], d

        f_res = _run_case(clips["case_f"], "native_2d", "darkroom", "3:4")
        assert f_res["exit_code"] == 0 and f_res["checks"]["native_2d_crispness"], f_res

        i_day = _run_case(clips["case_i"], "blender_3d", "daylight", "3:4")
        assert i_day["exit_code"] == 0 and i_day["checks"]["daylight_polarity"], i_day

        i_dark = _run_case(clips["case_i"], "blender_3d", "dark", "3:4")
        assert i_dark["exit_code"] == 2 and not i_dark["checks"]["darkroom_floor"], i_dark

        k_mm = _run_case(clips["case_k"], "multimodal", "mixed", "16:9")
        assert k_mm["exit_code"] == 0 and k_mm["checks"]["aspect_match"] and "camera_vitality_info" in k_mm["checks"], k_mm

        l_sfx = _run_case(clips["case_l_video"], "blender_3d", "dark", "3:4", sfx_bed=str(clips["case_l_sfx"]))
        assert l_sfx["exit_code"] == 2 and not l_sfx["checks"]["audio_master"], l_sfx

        r_sfx = _run_case(clips["case_l_video"], "blender_3d", "dark", "3:4", sfx_bed=str(clips["case_r_sfx"]))
        assert r_sfx["exit_code"] == 0 and r_sfx["checks"]["audio_master"], r_sfx

        # V2 New Case M: 18 stalls, NO truncation
        m_stalls = _run_case(clips["case_m"], "web_25d", "daylight", "16:9")
        assert m_stalls["exit_code"] == 2, m_stalls
        assert m_stalls["metrics"]["static_stall_count"] == 18, f"Expected 18 stalls, got {m_stalls['metrics']['static_stall_count']}"
        assert len(m_stalls["metrics"]["static_stall_events"]) == 18, "static_stall_events was truncated!"

        # V2 New Case N: --promote-to safe gate (blocked on fail, succeeds on pass)
        promo_fail_dst = tmp_dir / "should_not_exist_final.mp4"
        n_fail = _run_case(clips["case_b"], "threejs_darkroom", "dark", "3:4", promote_to=str(promo_fail_dst))
        assert n_fail["exit_code"] == 2 and not promo_fail_dst.exists(), "Failed audit must NEVER create --promote-to target!"
        assert n_fail["promotion"]["promoted"] is False

        promo_pass_dst = tmp_dir / "promoted_final.mp4"
        n_pass = _run_case(clips["case_d"], "blender_3d", "dark", "3:4", promote_to=str(promo_pass_dst))
        assert n_pass["exit_code"] == 0 and promo_pass_dst.exists(), "Passing audit must create --promote-to target!"
        assert n_pass["promotion"]["promoted"] is True

        # V2 New Case O: camera_vitality tripod lock (fail in web_25d, info in multimodal, pass on kinetic web_25d)
        o1_web = _run_case(clips["case_o1"], "web_25d", "daylight", "16:9")
        assert o1_web["exit_code"] == 2 and o1_web["checks"]["camera_vitality"] is False, o1_web
        assert len(o1_web["metrics"]["tripod_lock_events"]) >= 1, o1_web["metrics"]

        o1_mm = _run_case(clips["case_o1"], "multimodal", "daylight", "16:9")
        assert o1_mm["exit_code"] == 0 and "camera_vitality_info" in o1_mm["checks"], o1_mm
        assert len(o1_mm["metrics"]["tripod_lock_events"]) >= 1

        o2_kin = _run_case(clips["case_o2"], "web_25d", "daylight", "16:9")
        assert o2_kin["exit_code"] == 0 and o2_kin["checks"]["camera_vitality"] is True, o2_kin
        assert o2_kin["metrics"]["tripod_lock_count"] == 0

        # V2 New Case P: 9:16 vertical pass
        p_916 = _run_case(clips["case_p"], "web_25d", "daylight", "9:16")
        assert p_916["exit_code"] == 0 and p_916["checks"]["aspect_match"] is True, p_916

        # V2 New Case Q: video_backdrop theme pass
        q_vb = _run_case(clips["case_q"], "web_25d", "video_backdrop", "16:9")
        assert q_vb["exit_code"] == 0 and q_vb["checks"]["video_backdrop_polarity"] is True, q_vb

        print(json.dumps({
            "status": "ok",
            "cases_verified": 18,
            "v2_non_truncated_stalls": len(m_stalls["metrics"]["static_stall_events"]),
            "promote_blocked_on_fail": not promo_fail_dst.exists(),
            "promote_succeeded_on_pass": promo_pass_dst.exists(),
            "tripod_lock_detected_web25d_fail": o1_web["metrics"]["tripod_lock_count"],
            "kinetic_web25d_pass": o2_kin["exit_code"] == 0,
            "aspect_9_16_pass": p_916["exit_code"] == 0,
            "video_backdrop_pass": q_vb["exit_code"] == 0,
            "sfx_clean_pass": r_sfx["exit_code"] == 0,
            "sfx_noisy_fail": l_sfx["exit_code"] == 2,
        }, indent=2))
        return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="V2 Pipeline-Aware Technical QA Verifier for Procedural Orange Cinema renders.")
    p.add_argument("video", nargs="?", help="Path to rendered video file")
    p.add_argument("--pipeline", choices=tuple(PIPELINE_CONFIGS.keys()), default="multimodal", help="Target rendering pipeline threshold profile (default: multimodal)")
    p.add_argument("--theme", choices=THEMES, default="daylight", help="Scene luminance polarity profile (default: daylight)")
    p.add_argument("--fps", type=float, default=None, help="Optional exact FPS target override")
    p.add_argument("--words", default=None, help="Optional words.json for A/V sync verification")
    p.add_argument("--aspect", default="16:9", help="Expected aspect ratio e.g. 16:9 (default), 3:4, 9:16, 4:5, 1:1")
    p.add_argument("--fps-sample", type=float, default=10.0, help="Frame sampling rate in Hz (default: 10.0)")
    p.add_argument("--accent-hex", default="#F25114", help="Target accent hex color (default: #F25114)")
    p.add_argument("--require-audio", action="store_true", help="Fail if video has no audio stream")
    p.add_argument("--sfx-bed", default=None, help="Optional SFX foley bed WAV to verify max peak >= -18.0 dB and silence p10 <= -38.0 dB")
    p.add_argument("--promote-to", default=None, help="Safely copy audited video to final destination ONLY if exit code == 0")
    p.add_argument("--self-test", action="store_true", help="Run built-in synthetic self-test suite and exit")
    args = p.parse_args()

    if args.self_test:
        sys.exit(_run_self_test())
    if not args.video:
        p.error("the following arguments are required: video (unless --self-test is passed)")
    try:
        _parse_accent_hex(args.accent_hex)
    except ValueError as exc:
        p.error(str(exc))

    sys.exit(
        audit_video(
            args.video,
            words_path=args.words,
            sample_fps=args.fps_sample,
            aspect_arg=args.aspect,
            accent_hex=args.accent_hex,
            pipeline=args.pipeline,
            theme=args.theme,
            target_fps=args.fps,
            require_audio=args.require_audio,
            sfx_bed_path=args.sfx_bed,
            promote_to=args.promote_to,
        )
    )

#!/usr/bin/env python3
"""
Extract frame-accurate RMS envelope and syllable-stepped 4-state lip-sync codes
for procedural-orange-cinema-v2.

Usage:
  python3 scripts/extract_lipsync.py --audio vo.mp3 --fps 30 --out-json lipSync.json --out-js lipSync.js
  python3 scripts/extract_lipsync.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

SR = 48000
MOUTH_LUT = ("closed", "small", "open", "wide_o")


def decode_audio_mono(audio_path: str, sr: int = SR) -> np.ndarray:
    """Decode any audio file via ffmpeg into mono float64 samples at `sr` Hz."""
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        audio_path,
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-ar",
        str(sr),
        "-ac",
        "1",
        "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    samples = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    if samples.size == 0:
        raise ValueError(f"Decoded zero samples from {audio_path}")
    return samples


def compute_rms_and_lipsync(
    samples: np.ndarray,
    sr: int = SR,
    fps: int = 30,
    silence_thresh: float = 0.045,
) -> Tuple[List[float], List[int]]:
    """
    Compute normalized per-frame RMS (0..1) and syllable-stepped 4-state mouth codes:
      0 = 'closed'  (block_peak < 0.045)
      1 = 'small'   (soft/consonant OR 1-frame flap dip between repeated open/wide_o blocks)
      2 = 'open'    (block_rms >= 0.28)
      3 = 'wide_o'  (block_rms >= 0.72 and block_zcr < 0.14)
    """
    hop = max(1, int(round(sr / float(fps))))
    n_frames = max(1, int(math.ceil(len(samples) / float(hop))))

    raw_rms = np.zeros(n_frames, dtype=np.float64)
    zcr = np.zeros(n_frames, dtype=np.float64)

    for i in range(n_frames):
        s0 = i * hop
        s1 = min(len(samples), s0 + hop)
        seg = samples[s0:s1]
        if seg.size == 0:
            continue
        raw_rms[i] = float(np.sqrt(np.mean(seg * seg)))
        if seg.size > 1:
            crossings = np.sum(np.abs(np.diff(np.signbit(seg))))
            zcr[i] = float(crossings) / float(seg.size)

    p98 = float(np.percentile(raw_rms, 98)) if n_frames > 10 else float(np.max(raw_rms))
    scale = max(p98, 1e-6)
    norm_rms = np.clip(raw_rms / scale, 0.0, 1.0)

    step = max(1, int(round(fps / 10.0)))
    mouth_codes: List[int] = [0] * n_frames

    for idx in range(0, n_frames, step):
        end_idx = min(n_frames, idx + step)
        block_rms = float(np.mean(norm_rms[idx:end_idx]))
        block_peak = float(np.max(norm_rms[idx:end_idx]))
        block_zcr = float(np.mean(zcr[idx:end_idx]))

        if block_peak < silence_thresh:
            code = 0
        elif block_rms >= 0.72 and block_zcr < 0.14:
            code = 3
        elif block_rms >= 0.28:
            code = 2
        else:
            code = 1

        for k in range(idx, end_idx):
            # Insert a 1-frame 'small' dip between repeated open/wide_o blocks so the jaw flaps naturally
            if k > 0 and k == idx and code in (2, 3) and mouth_codes[k - 1] == code:
                mouth_codes[k] = 1
            else:
                mouth_codes[k] = code

    rms_list = [round(float(v), 3) for v in norm_rms]
    return rms_list, mouth_codes


def build_json_payload(
    rms_values: List[float],
    mouth_codes: List[int],
    fps: int,
    duration_s: float,
) -> Dict[str, object]:
    return {
        "fps": int(fps),
        "duration_s": round(float(duration_s), 4),
        "frameCount": len(rms_values),
        "rms": rms_values,
        "mouthCodes": mouth_codes,
    }


def emit_lipsync_json(payload: Dict[str, object], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def emit_lipsync_js(
    rms_values: List[float],
    mouth_codes: List[int],
    fps: int,
    duration_s: float,
    out_path: Path,
) -> None:
    lines = [
        f"// Auto-generated syllable-stepped Lip-Sync & RMS envelope ({len(rms_values)} frames @ {fps}fps)",
        f"export const FPS = {int(fps)};",
        f"export const DURATION_S = {round(float(duration_s), 4)};",
        "export const MOUTH_LUT = ['closed', 'small', 'open', 'wide_o'];",
        f"export const MOUTH_CODES = [{', '.join(str(c) for c in mouth_codes)}];",
        f"export const RMS_VALUES = [{', '.join(str(v) for v in rms_values)}];",
        "",
        "export function getMouthState(frame) {",
        "  if (MOUTH_CODES.length === 0) return 'closed';",
        "  const idx = Math.max(0, Math.min(MOUTH_CODES.length - 1, Math.floor(frame)));",
        "  return MOUTH_LUT[MOUTH_CODES[idx] ?? 0] ?? 'closed';",
        "}",
        "",
        "export function getRmsAt(frame) {",
        "  if (RMS_VALUES.length === 0) return 0;",
        "  const idx = Math.max(0, Math.min(RMS_VALUES.length - 1, Math.floor(frame)));",
        "  return RMS_VALUES[idx] ?? 0;",
        "}",
        "",
        "export function getMouthStateAtTime(t) {",
        "  return getMouthState((t ?? 0) * FPS);",
        "}",
        "",
        "export function getRmsAtTime(t) {",
        "  return getRmsAt((t ?? 0) * FPS);",
        "}",
        "",
        "export function isBlinkingAtTime(t, periodSec = 3.2, blinkDurSec = 0.13) {",
        "  const sec = Math.max(0, Number(t) || 0);",
        "  if (sec < 0.4) return false;",
        "  const phase = sec % periodSec;",
        "  return phase >= (periodSec - blinkDurSec);",
        "}",
        "",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def extract_lipsync(
    audio_path: str,
    fps: int = 30,
    out_json: str | None = None,
    out_js: str | None = None,
    silence_thresh: float = 0.045,
) -> Dict[str, object]:
    samples = decode_audio_mono(audio_path, sr=SR)
    duration_s = len(samples) / float(SR)
    rms_values, mouth_codes = compute_rms_and_lipsync(
        samples=samples,
        sr=SR,
        fps=fps,
        silence_thresh=silence_thresh,
    )
    payload = build_json_payload(rms_values, mouth_codes, fps=fps, duration_s=duration_s)
    if out_json:
        emit_lipsync_json(payload, Path(out_json))
    if out_js:
        emit_lipsync_js(rms_values, mouth_codes, fps=fps, duration_s=duration_s, out_path=Path(out_js))
    return payload


def _write_synthetic_speech_wav(path: str, duration_s: float = 3.0, sr: int = SR) -> None:
    """
    Synthesize a 3.0s speech-like modulated WAV containing:
      - 0.00..0.45s: silence (triggers code 0 = 'closed')
      - 0.45..1.05s: high-ZCR soft fricative/consonant burst (triggers code 1 = 'small')
      - 1.05..1.85s: mid-level harmonic + breathy vowel (triggers code 2 = 'open')
      - 1.85..2.65s: loud low-frequency pure vowel burst (triggers code 3 = 'wide_o' + flap dips)
      - 2.65..3.00s: trailing silence (triggers code 0 = 'closed')
    """
    n = int(round(duration_s * sr))
    t = np.arange(n, dtype=np.float64) / float(sr)
    sig = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(42)

    # Soft high-frequency consonant bursts (high ZCR, low amplitude -> code 1)
    m1 = (t >= 0.45) & (t < 1.05)
    sig[m1] = 0.14 * np.sin(2 * np.pi * 4200 * t[m1]) + 0.08 * rng.standard_normal(np.sum(m1))

    # Mid-level bright speech vowel (RMS ~0.45, ZCR >= 0.14 -> code 2)
    m2 = (t >= 1.05) & (t < 1.85)
    env2 = 0.5 + 0.5 * np.sin(2 * np.pi * 4.0 * (t[m2] - 1.05))
    sig[m2] = (0.36 + 0.12 * env2) * (
        0.55 * np.sin(2 * np.pi * 440 * t[m2])
        + 0.45 * np.sin(2 * np.pi * 3800 * t[m2])
    )

    # Loud low-frequency open 'O' vowel (RMS >= 0.72, low ZCR < 0.14 -> code 3)
    m3 = (t >= 1.85) & (t < 2.65)
    sig[m3] = 0.85 * np.sin(2 * np.pi * 165 * t[m3]) + 0.25 * np.sin(2 * np.pi * 330 * t[m3])

    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="poc_lipsync_test_") as tmp:
        wav_path = os.path.join(tmp, "speech_test.wav")
        json_path = os.path.join(tmp, "lipSync.json")
        js_path = os.path.join(tmp, "lipSync.js")

        _write_synthetic_speech_wav(wav_path, duration_s=3.0, sr=SR)
        payload = extract_lipsync(wav_path, fps=30, out_json=json_path, out_js=js_path)

        codes = payload["mouthCodes"]
        rms = payload["rms"]
        present_codes = sorted(set(codes))
        assert payload["fps"] == 30, f"Unexpected fps: {payload['fps']}"
        assert payload["frameCount"] == len(codes) == len(rms) == 90, (
            f"Expected 90 frames, got {payload['frameCount']}"
        )
        assert present_codes == [0, 1, 2, 3], (
            f"Expected all 4 mouth codes [0,1,2,3], got {present_codes}"
        )

        loaded = json.loads(Path(json_path).read_text(encoding="utf-8"))
        assert loaded["mouthCodes"] == codes
        assert loaded["rms"] == rms

        # Verify ES module syntax and exported runtime helpers via Node
        subprocess.check_call(["node", "--check", js_path])
        node_probe = (
            f"import * as m from '{js_path}'; "
            "if (m.MOUTH_LUT.length !== 4) throw new Error('LUT'); "
            "if (m.getMouthStateAtTime(0.1) !== 'closed') throw new Error('start not closed'); "
            "if (typeof m.getRmsAtTime(2.1) !== 'number') throw new Error('rms'); "
            "if (m.isBlinkingAtTime(3.15) !== true || m.isBlinkingAtTime(1.0) !== false) throw new Error('blink'); "
            "console.log('JS_EXPORTS_OK');"
        )
        out = subprocess.check_output(["node", "--input-type=module", "-e", node_probe], text=True)
        assert "JS_EXPORTS_OK" in out, f"Unexpected node output: {out}"

        print(
            f"[PASS] extract_lipsync.py self-test: {payload['frameCount']} frames @ {payload['fps']}fps, "
            f"codes={present_codes}, JS & JSON verified."
        )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract frame-accurate RMS envelope and 4-state lip-sync codes."
    )
    parser.add_argument("--audio", help="Input voiceover audio path (.wav/.mp3/.m4a)")
    parser.add_argument("--fps", type=int, default=30, help="Target frame rate (default: 30)")
    parser.add_argument("--out-json", help="Output JSON path (e.g. lipSync.json)")
    parser.add_argument("--out-js", default="", help="Optional output ES module path (e.g. lipSync.js)")
    parser.add_argument(
        "--silence-thresh",
        type=float,
        default=0.045,
        help="Normalized peak silence threshold (default: 0.045)",
    )
    parser.add_argument("--self-test", action="store_true", help="Run synthetic speech self-test")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.self_test:
        sys.exit(run_self_test())

    if not args.audio or not args.out_json:
        print("Error: --audio and --out-json are required unless --self-test is set.", file=sys.stderr)
        sys.exit(2)

    payload = extract_lipsync(
        audio_path=args.audio,
        fps=args.fps,
        out_json=args.out_json,
        out_js=args.out_js or None,
        silence_thresh=args.silence_thresh,
    )
    print(
        f"[lipsync] Wrote {args.out_json}"
        + (f" and {args.out_js}" if args.out_js else "")
        + f" ({payload['frameCount']} frames @ {payload['fps']}fps, {payload['duration_s']:.2f}s)"
    )


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Silence-Chunked Word-Level Audio Alignment for Procedural Orange Cinema (v2.0, L-003).

Implements empirical lesson L-003:
  - Decodes audio cleanly via Python stdlib `wave` (converting non-16kHz-mono-PCM16 via ffmpeg
    to a temp WAV — never relying on PyAV av.open).
  - Detects natural silence pauses via short-time RMS energy (20ms frames) and splits long audio
    (>18s) into 10-18s chunks at silence midpoints to avoid faster-whisper hallucination loops.
  - Runs faster_whisper with condition_on_previous_text=False, vad_filter=False, word_timestamps=True.
  - Outputs global-aligned words.json with segment pauses and >=0.42s silence cliffs.

Usage:
  python3 transcribe_align.py --audio <vo.wav> --out <words.json> \
    [--language zh] [--model large-v3-turbo] [--min-silence-s 0.28] \
    [--target-chunk-s 14.0] [--script <script.txt>]
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np


def resolve_bin(name: str) -> str:
    """Resolve CLI executable from PATH or ~/.local/bin fallback."""
    found = shutil.which(name)
    if found:
        return found
    for candidate in (
        Path.home() / ".local" / "bin" / name,
        Path("/opt/homebrew/bin") / name,
        Path("/usr/local/bin") / name,
    ):
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError(f"Required CLI tool not found in PATH or ~/.local/bin: {name}")


def load_audio_16k_mono(audio_path: Path) -> tuple[np.ndarray, float]:
    """Load audio as 16kHz mono float32 [-1, 1] using stdlib wave (with ffmpeg conversion if needed)."""
    if not audio_path.exists():
        raise SystemExit(f"ERROR: audio file not found: {audio_path}")

    def _read_wave_pcm16(wav_file: Path) -> tuple[bytes, int, int, int]:
        with wave.open(str(wav_file), "rb") as wf:
            nch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
        return raw, nch, sw, sr

    needs_convert = True
    samples: np.ndarray | None = None
    try:
        raw, nch, sw, sr = _read_wave_pcm16(audio_path)
        if nch == 1 and sw == 2 and sr == 16000:
            needs_convert = False
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    except (wave.Error, EOFError):
        needs_convert = True

    if needs_convert:
        ffmpeg = resolve_bin("ffmpeg")
        with tempfile.TemporaryDirectory(prefix="ta_wav_") as td:
            tmp_wav = Path(td) / "mono16k.wav"
            cmd = [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(audio_path),
                "-ar",
                "16000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(tmp_wav),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0 or not tmp_wav.exists():
                raise SystemExit(f"ERROR: ffmpeg conversion to 16kHz mono WAV failed: {proc.stderr.strip()}")
            raw, nch, sw, sr = _read_wave_pcm16(tmp_wav)
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

    assert samples is not None
    duration_s = len(samples) / 16000.0
    return samples, duration_s


def detect_silences(
    samples: np.ndarray,
    sr: int = 16000,
    frame_ms: float = 20.0,
    min_silence_s: float = 0.28,
) -> tuple[list[dict], np.ndarray, float]:
    """Compute 20ms short-time RMS and extract silent intervals >= min_silence_s."""
    frame_len = max(1, int(round(sr * (frame_ms / 1000.0))))
    n_frames = len(samples) // frame_len
    if n_frames == 0:
        return [], np.zeros(1, dtype=np.float32), frame_ms / 1000.0

    trimmed = samples[: n_frames * frame_len].reshape(n_frames, frame_len)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)

    noise_floor = float(np.percentile(rms, 8))
    speech_lvl = float(np.percentile(rms, 85))
    thresh = max(noise_floor * 2.4, speech_lvl * 0.08, 1e-4)
    if speech_lvl > 0:
        thresh = min(thresh, speech_lvl * 0.28)

    frame_dt = frame_len / float(sr)
    min_frames = max(1, int(round(min_silence_s / frame_dt)))
    is_silent = rms < thresh

    silences: list[dict] = []
    start_idx: int | None = None
    for idx, val in enumerate(is_silent):
        if val and start_idx is None:
            start_idx = idx
        elif not val and start_idx is not None:
            if (idx - start_idx) >= min_frames:
                s0 = start_idx * frame_dt
                s1 = idx * frame_dt
                silences.append(
                    {
                        "start_s": round(s0, 3),
                        "end_s": round(s1, 3),
                        "dur_s": round(s1 - s0, 3),
                        "mid_s": round((s0 + s1) * 0.5, 3),
                    }
                )
            start_idx = None

    if start_idx is not None and (n_frames - start_idx) >= min_frames:
        s0 = start_idx * frame_dt
        s1 = n_frames * frame_dt
        silences.append(
            {
                "start_s": round(s0, 3),
                "end_s": round(s1, 3),
                "dur_s": round(s1 - s0, 3),
                "mid_s": round((s0 + s1) * 0.5, 3),
            }
        )

    return silences, rms, frame_dt


def plan_chunks(
    duration_s: float,
    silences: list[dict],
    rms: np.ndarray,
    frame_dt: float,
    target_chunk_s: float = 14.0,
) -> list[tuple[float, float]]:
    """Split audio >18s into 10-18s chunks at natural silence midpoints."""
    if duration_s <= 18.0:
        return [(0.0, duration_s)]

    min_len = 10.0
    max_len = 18.0
    chunks: list[tuple[float, float]] = []
    cur = 0.0

    while (duration_s - cur) > max_len:
        win_lo = cur + min_len
        win_hi = cur + max_len
        # Avoid leaving a tiny tail < 3s when possible
        if (duration_s - win_hi) < 3.0 and (duration_s - cur) <= 20.0:
            break

        ideal = cur + target_chunk_s
        candidates = [s for s in silences if win_lo <= s["mid_s"] <= win_hi]
        if not candidates:
            # Relax lower bound to 6s before falling back to minimum-energy frame
            candidates = [s for s in silences if (cur + 6.0) <= s["mid_s"] <= win_hi]

        if candidates:
            best = min(
                candidates,
                key=lambda s: abs(s["mid_s"] - ideal) - min(s["dur_s"], 1.0) * 1.5,
            )
            split_s = float(best["mid_s"])
        else:
            f_lo = max(0, int(round(win_lo / frame_dt)))
            f_hi = min(len(rms) - 1, int(round(win_hi / frame_dt)))
            if f_hi > f_lo:
                min_f = f_lo + int(np.argmin(rms[f_lo : f_hi + 1]))
                split_s = (min_f + 0.5) * frame_dt
            else:
                split_s = min(duration_s, ideal)

        split_s = max(cur + 4.0, min(split_s, duration_s - 1.0))
        chunks.append((cur, split_s))
        cur = split_s

    if cur < duration_s:
        chunks.append((cur, duration_s))
    return chunks


def _normalize_text(text: str) -> str:
    return re.sub(r"[\s\W_]+", "", text, flags=re.UNICODE).lower()


def _check_script_alignment(script_path: Path, segments: list[dict]) -> None:
    if not script_path.exists():
        print(f"WARNING: --script file not found: {script_path}", file=sys.stderr)
        return

    ref_raw = script_path.read_text(encoding="utf-8")
    asr_raw = " ".join(seg["text"] for seg in segments)
    ref_norm = _normalize_text(ref_raw)
    asr_norm = _normalize_text(asr_raw)

    ratio = difflib.SequenceMatcher(None, ref_norm, asr_norm).ratio() if ref_norm else 0.0
    ref_latin = set(re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]*", ref_raw))
    asr_latin_lower = {t.lower() for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]*", asr_raw)}
    missing_tokens = sorted(tok for tok in ref_latin if tok.lower() not in asr_latin_lower)

    print(
        f"[script-check] char similarity={ratio * 100:.1f}% "
        f"(ref_chars={len(ref_norm)}, asr_chars={len(asr_norm)})"
    )
    if missing_tokens:
        print(
            "[script-check] Verify proper nouns/numbers against script.txt "
            f"(not matched verbatim in ASR): {', '.join(missing_tokens)}"
        )
    else:
        print("[script-check] All Latin/numeric tokens from script.txt matched; spot-check Chinese homophones.")


def transcribe_and_align(
    audio_path: Path,
    out_path: Path,
    language: str = "zh",
    model_name: str = "large-v3-turbo",
    min_silence_s: float = 0.28,
    target_chunk_s: float = 14.0,
    fps: int = 60,
    script_path: Path | None = None,
) -> dict:
    from faster_whisper import WhisperModel  # type: ignore

    samples, duration_s = load_audio_16k_mono(audio_path)
    silences, rms, frame_dt = detect_silences(samples, sr=16000, min_silence_s=min_silence_s)
    chunks = plan_chunks(duration_s, silences, rms, frame_dt, target_chunk_s=target_chunk_s)

    print(
        f"[transcribe_align] audio={audio_path.name}, duration={duration_s:.2f}s, "
        f"silences={len(silences)}, chunks={len(chunks)}, model={model_name}"
    )

    model = WhisperModel(model_name, device="cpu", compute_type="int8")

    segments_out: list[dict] = []
    word_count = 0

    for c_idx, (c_start, c_end) in enumerate(chunks, start=1):
        i0 = max(0, int(round(c_start * 16000)))
        i1 = min(len(samples), int(round(c_end * 16000)))
        chunk_audio = samples[i0:i1]
        if len(chunk_audio) < 160:
            continue

        seg_iter, _info = model.transcribe(
            chunk_audio,
            language=language,
            word_timestamps=True,
            condition_on_previous_text=False,
            vad_filter=False,
        )

        for raw_seg in seg_iter:
            seg_text = (raw_seg.text or "").strip()
            if not seg_text:
                continue
            s_start = max(0.0, min(duration_s, c_start + float(raw_seg.start)))
            s_end = max(s_start, min(duration_s, c_start + float(raw_seg.end)))

            words_list = []
            for w in (raw_seg.words or []):
                w_text = (w.word or "").strip()
                if not w_text:
                    continue
                ws = max(0.0, min(duration_s, c_start + float(w.start)))
                we = max(ws, min(duration_s, c_start + float(w.end)))
                words_list.append(
                    {
                        "word": w_text,
                        "start_s": round(ws, 3),
                        "end_s": round(we, 3),
                        "start_f": int(round(ws * fps)),
                        "end_f": int(round(we * fps)),
                    }
                )
            word_count += len(words_list)

            segments_out.append(
                {
                    "id": f"seg_{len(segments_out) + 1:02d}",
                    "speaker": "narrator",
                    "start_s": round(s_start, 3),
                    "end_s": round(s_end, 3),
                    "pause_after_s": 0.0,
                    "text": seg_text,
                    "words": words_list,
                }
            )
        print(f"  chunk {c_idx}/{len(chunks)} [{c_start:.2f}s - {c_end:.2f}s] -> {len(segments_out)} segments total")

    for idx, seg in enumerate(segments_out):
        if idx + 1 < len(segments_out):
            gap = max(0.0, segments_out[idx + 1]["start_s"] - seg["end_s"])
        else:
            gap = max(0.0, duration_s - seg["end_s"])
        seg["pause_after_s"] = round(gap, 3)

    silence_cliffs = []
    for sil in silences:
        if sil["dur_s"] >= 0.42:
            preceding = None
            for seg in segments_out:
                if seg["end_s"] <= sil["end_s"] + 0.1:
                    preceding = seg["id"]
            silence_cliffs.append(
                {
                    "start_s": sil["start_s"],
                    "end_s": sil["end_s"],
                    "dur_s": sil["dur_s"],
                    "after_segment_id": preceding,
                }
            )

    payload = {
        "fps": fps,
        "duration_s": round(duration_s, 3),
        "language": language,
        "segment_count": len(segments_out),
        "word_count": word_count,
        "silence_cliffs": silence_cliffs,
        "segments": segments_out,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[transcribe_align] wrote {out_path} ({len(segments_out)} segments, {word_count} words, {len(silence_cliffs)} silence cliffs >=0.42s)")

    if script_path is not None:
        _check_script_alignment(script_path, segments_out)

    return payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Silence-chunked word-level transcription & alignment (L-003)."
    )
    p.add_argument("--audio", required=True, help="Input voiceover audio file (.wav or media).")
    p.add_argument("--out", required=True, help="Output words.json path.")
    p.add_argument("--language", default="zh", help="Language code (default: zh).")
    p.add_argument("--model", default="large-v3-turbo", help="faster-whisper model name (default: large-v3-turbo).")
    p.add_argument("--min-silence-s", type=float, default=0.28, help="Min silence duration to split (default: 0.28s).")
    p.add_argument("--target-chunk-s", type=float, default=14.0, help="Target chunk duration in seconds (default: 14.0).")
    p.add_argument("--fps", type=int, default=60, help="Video FPS for start_f/end_f frame indices (default: 60).")
    p.add_argument("--script", default=None, help="Optional script.txt path for homophone/coverage check.")
    return p


def main() -> int:
    args = build_parser().parse_args()
    transcribe_and_align(
        audio_path=Path(args.audio),
        out_path=Path(args.out),
        language=args.language,
        model_name=args.model,
        min_silence_s=args.min_silence_s,
        target_chunk_s=args.target_chunk_s,
        fps=args.fps,
        script_path=Path(args.script) if args.script else None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

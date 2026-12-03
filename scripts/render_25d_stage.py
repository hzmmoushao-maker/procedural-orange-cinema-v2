#!/usr/bin/env python3
"""
procedural-orange-cinema-v2 — Deterministic Playwright + Chrome 2.5D & Three.js Voxel Renderer
Supports:
  - Still capture (--mode still) & full MP4 capture (--mode video) piped to ffmpeg BT.709 yuv420p
  - Multi-subframe directional shutter motion blur (--shutter-samples 4 across 180 deg shutter)
    activated dynamically whenever camera velocity exceeds threshold (1 sample when calm)
  - Responsive aspect ratios: 16:9 (1920x1080), 3:4 (1080x1440), 9:16 (1080x1920)
  - --self-test mode verifying all aspects, 2.5D/Head-Hand/Frosted Drawer/Three.js Voxel stills,
    and a 2.0s 16:9 @ 30fps motion-blur MP4 clip.
"""

import argparse
import functools
import http.server
import io
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ASPECT_DIMENSIONS = {
    "16:9": (1920, 1080),
    "3:4": (1080, 1440),
    "9:16": (1080, 1920),
}

CHROME_EXECUTABLE = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SKILL_ROOT = Path(__file__).resolve().parent.parent


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class _ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_static_server(root_dir: Path):
    handler = functools.partial(_QuietHTTPHandler, directory=str(root_dir))
    httpd = _ThreadedTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def launch_browser(playwright):
    chrome_path = CHROME_EXECUTABLE if os.path.exists(CHROME_EXECUTABLE) else None
    arg_profiles = [
        ["--headless=new", "--enable-webgl", "--use-gl=angle", "--use-angle=metal", "--ignore-gpu-blocklist"],
        ["--headless=new", "--enable-webgl", "--enable-unsafe-swiftshader"],
    ]
    last_err = None
    for args in arg_profiles:
        try:
            kwargs = {"headless": True, "args": args}
            if chrome_path:
                kwargs["executable_path"] = chrome_path
            return playwright.chromium.launch(**kwargs)
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed to launch Chrome/Chromium: {last_err}")


def setup_stage_page(browser, base_url: str, html_rel: str, aspect: str, scene: str | None = None):
    width, height = ASPECT_DIMENSIONS[aspect]
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=1,
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    query = {"aspect": aspect, "t": "0"}
    if scene:
        query["scene"] = scene
    url = f"{base_url}/{html_rel}?{urllib.parse.urlencode(query)}"
    page.goto(url, wait_until="networkidle")

    has_stage = page.evaluate("() => Boolean(window.__STAGE__)")
    if has_stage:
        page.evaluate("async () => { await window.__STAGE__.ready; }")
    else:
        page.evaluate("async () => { if (document.fonts) await document.fonts.ready; }")

    return context, page, errors


def capture_rgb_array(page, clip_w: int, clip_h: int) -> np.ndarray:
    png_bytes = page.screenshot(type="png")
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if img.size != (clip_w, clip_h):
        img = img.resize((clip_w, clip_h), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.uint8)


def set_stage_time(page, t: float) -> dict:
    return page.evaluate(
        """(t) => {
            if (window.__STAGE__ && typeof window.__STAGE__.setTime === 'function') {
                return window.__STAGE__.setTime(t);
            }
            if (typeof window.setTime === 'function') {
                return window.setTime(t);
            }
            return { timeS: t, motionSpeed: 0, recommendedSamples: 1 };
        }""",
        float(t),
    )


def capture_frame_with_shutter(
    page,
    t_center: float,
    fps: float,
    width: int,
    height: int,
    shutter_samples: int = 4,
    shutter_angle: float = 180.0,
    motion_threshold: float = 420.0,
):
    info = set_stage_time(page, t_center)
    motion_speed = float(info.get("motionSpeed", 0.0) or 0.0)
    use_multi = shutter_samples > 1 and motion_speed >= motion_threshold

    if not use_multi:
        arr = capture_rgb_array(page, width, height)
        return arr, 1, motion_speed

    shutter_dur = (shutter_angle / 360.0) / max(1.0, fps)
    half_win = 0.5 * shutter_dur
    acc = np.zeros((height, width, 3), dtype=np.float32)

    for s_idx in range(shutter_samples):
        frac = (s_idx + 0.5) / shutter_samples - 0.5
        t_sub = max(0.0, t_center + frac * (2.0 * half_win))
        set_stage_time(page, t_sub)
        sub_arr = capture_rgb_array(page, width, height)
        acc += sub_arr.astype(np.float32)

    averaged = np.clip(np.rint(acc / float(shutter_samples)), 0, 255).astype(np.uint8)
    return averaged, shutter_samples, motion_speed


def render_still(
    html_path: Path,
    output_path: Path,
    aspect: str = "16:9",
    time_s: float = 0.5,
    scene: str | None = None,
    shutter_samples: int = 1,
    fps: float = 30.0,
):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = ASPECT_DIMENSIONS[aspect]
    rel = html_path.resolve().relative_to(SKILL_ROOT.resolve()).as_posix()

    httpd, port = start_static_server(SKILL_ROOT)
    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            try:
                context, page, errors = setup_stage_page(browser, base_url, rel, aspect, scene)
                frame, used_samples, speed = capture_frame_with_shutter(
                    page, time_s, fps, width, height, shutter_samples=shutter_samples
                )
                Image.fromarray(frame, mode="RGB").save(output_path, format="PNG")
                context.close()
                if errors:
                    raise RuntimeError(f"Page errors during still capture: {errors}")
                return {
                    "output": str(output_path),
                    "aspect": aspect,
                    "width": width,
                    "height": height,
                    "timeS": time_s,
                    "samplesUsed": used_samples,
                    "motionSpeed": round(speed, 2),
                }
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()


def render_video(
    html_path: Path,
    output_path: Path,
    aspect: str = "16:9",
    fps: float = 30.0,
    start_s: float = 0.0,
    duration_s: float = 2.0,
    scene: str | None = None,
    shutter_samples: int = 4,
    shutter_angle: float = 180.0,
):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = ASPECT_DIMENSIONS[aspect]
    total_frames = max(1, int(round(duration_s * fps)))
    rel = html_path.resolve().relative_to(SKILL_ROOT.resolve()).as_posix()

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found in PATH")

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}",
        "-r", f"{fps:g}",
        "-i", "-",
        "-vf", "scale=in_color_matrix=rgb:out_color_matrix=bt709,format=yuv420p",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-movflags", "+faststart",
        str(output_path),
    ]

    httpd, port = start_static_server(SKILL_ROOT)
    base_url = f"http://127.0.0.1:{port}"
    multi_sample_frames = 0
    peak_speed = 0.0

    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                context, page, errors = setup_stage_page(browser, base_url, rel, aspect, scene)
                for idx in range(total_frames):
                    t_center = start_s + idx / fps
                    frame, used_samples, speed = capture_frame_with_shutter(
                        page,
                        t_center,
                        fps,
                        width,
                        height,
                        shutter_samples=shutter_samples,
                        shutter_angle=shutter_angle,
                    )
                    if used_samples > 1:
                        multi_sample_frames += 1
                    peak_speed = max(peak_speed, speed)
                    proc.stdin.write(frame.tobytes())

                proc.stdin.close()
                stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
                rc = proc.wait()
                context.close()
                if rc != 0:
                    raise RuntimeError(f"ffmpeg exited with code {rc}: {stderr_out}")
                if errors:
                    raise RuntimeError(f"Page errors during video capture: {errors}")
            finally:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    return {
        "output": str(output_path),
        "aspect": aspect,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": total_frames,
        "durationS": duration_s,
        "shutterSamples": shutter_samples,
        "multiSampleFrames": multi_sample_frames,
        "peakMotionSpeedPxPerS": round(peak_speed, 2),
    }


def validate_png(path: Path, expected_w: int, expected_h: int) -> dict:
    with Image.open(path) as img:
        w, h = img.size
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    mean_luma = float(np.mean(luma))
    std_luma = float(np.std(luma))
    # Count Blaze Orange pixels (#F25114 vicinity: high R, mid-low G, low B)
    orange_mask = (arr[:, :, 0] > 190) & (arr[:, :, 1] > 45) & (arr[:, :, 1] < 130) & (arr[:, :, 2] < 70)
    orange_pct = float(np.mean(orange_mask) * 100.0)

    ok = (w == expected_w) and (h == expected_h) and (mean_luma > 8.0) and (std_luma > 6.0)
    if not ok:
        raise AssertionError(
            f"PNG validation failed for {path}: size=({w},{h}) expected=({expected_w},{expected_h}), "
            f"mean_luma={mean_luma:.2f}, std_luma={std_luma:.2f}"
        )
    return {
        "path": str(path),
        "width": w,
        "height": h,
        "meanLuma": round(mean_luma, 2),
        "stdLuma": round(std_luma, 2),
        "blazeOrangePct": round(orange_pct, 3),
        "valid": True,
    }


def validate_mp4(path: Path, expected_w: int, expected_h: int, expected_fps: float, min_dur: float) -> dict:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError("ffprobe binary not found")
    probe = subprocess.run(
        [
            ffprobe_bin, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,pix_fmt,color_space,r_frame_rate,nb_frames,duration",
            "-of", "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)["streams"][0]
    w = int(info["width"])
    h = int(info["height"])
    dur = float(info["duration"])
    pix_fmt = info["pix_fmt"]
    color_space = info.get("color_space", "")
    assert w == expected_w and h == expected_h, f"Unexpected video dimensions: {w}x{h}"
    assert pix_fmt == "yuv420p", f"Expected yuv420p, got {pix_fmt}"
    assert color_space == "bt709", f"Expected bt709 color_space, got {color_space}"
    assert dur >= min_dur, f"Unexpected short duration: {dur}"
    return {
        "path": str(path),
        "width": w,
        "height": h,
        "pixFmt": pix_fmt,
        "colorSpace": color_space,
        "duration": round(dur, 3),
        "nbFrames": int(info.get("nb_frames", 0)),
        "valid": True,
    }


def run_self_test(html_path: Path, out_dir: Path | None = None):
    target_dir = out_dir or Path(tempfile.mkdtemp(prefix="poc_v2_selftest_"))
    target_dir.mkdir(parents=True, exist_ok=True)
    rel = html_path.resolve().relative_to(SKILL_ROOT.resolve()).as_posix()

    still_specs = [
        ("daylight_card_16x9.png", "16:9", "daylight_card", 0.65),
        ("daylight_card_3x4.png", "3:4", "daylight_card", 0.65),
        ("daylight_card_9x16.png", "9:16", "daylight_card", 0.65),
        ("macro_doc_16x9.png", "16:9", "macro_doc", 2.95),
        ("frosted_drawer_16x9.png", "16:9", "frosted_drawer", 4.95),
        ("voxel_dark_16x9.png", "16:9", "voxel_3d", 6.75),
        ("voxel_daylight_3x4.png", "3:4", "voxel_daylight", 6.75),
        ("voxel_dark_9x16.png", "9:16", "voxel_3d", 6.75),
    ]

    httpd, port = start_static_server(SKILL_ROOT)
    base_url = f"http://127.0.0.1:{port}"
    stills_report = []

    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            try:
                for fname, aspect, scene, time_s in still_specs:
                    w, h = ASPECT_DIMENSIONS[aspect]
                    out_png = target_dir / fname
                    context, page, errors = setup_stage_page(browser, base_url, rel, aspect, scene)
                    frame, samples_used, speed = capture_frame_with_shutter(
                        page, time_s, 30.0, w, h, shutter_samples=1
                    )
                    Image.fromarray(frame, mode="RGB").save(out_png, format="PNG")
                    context.close()
                    if errors:
                        raise RuntimeError(f"Page errors on {fname}: {errors}")
                    stills_report.append(validate_png(out_png, w, h))
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    # Render 2.0s 16:9 @ 30fps motion-blur MP4 covering Beat 1 whip-pan + card handoff
    mp4_path = target_dir / "stage_motion_blur_2s_16x9.mp4"
    video_meta = render_video(
        html_path=html_path,
        output_path=mp4_path,
        aspect="16:9",
        fps=30.0,
        start_s=0.0,
        duration_s=2.0,
        scene="all",
        shutter_samples=4,
        shutter_angle=180.0,
    )
    video_check = validate_mp4(mp4_path, 1920, 1080, 30.0, 1.95)
    assert video_meta["multiSampleFrames"] > 0, "Expected >=1 high-velocity motion-blur frames during 2.0s whip-pan!"

    summary = {
        "status": "ok",
        "outDir": str(target_dir),
        "stills": stills_report,
        "video": {**video_meta, **video_check},
    }
    print(json.dumps(summary, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Deterministic 2.5D & Three.js Voxel Stage Renderer")
    parser.add_argument("--html", default="engine/stage_demo.html", help="HTML stage path relative to skill root or absolute")
    parser.add_argument("--mode", choices=["still", "video"], default="still")
    parser.add_argument("--output", help="Output PNG or MP4 path")
    parser.add_argument("--aspect", choices=["16:9", "3:4", "9:16"], default="16:9")
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--time", type=float, default=0.65, help="Timestamp in seconds for --mode still")
    parser.add_argument("--start", type=float, default=0.0, help="Start time in seconds for --mode video")
    parser.add_argument("--duration", type=float, default=2.0, help="Duration in seconds for --mode video")
    parser.add_argument("--scene", default=None, help="Optional scene query param")
    parser.add_argument("--shutter-samples", type=int, default=4, help="Subframe samples for shutter motion blur")
    parser.add_argument("--shutter-angle", type=float, default=180.0, help="Shutter angle in degrees (default 180)")
    parser.add_argument("--self-test", action="store_true", help="Run full multi-aspect still & MP4 self-test")
    parser.add_argument("--out-dir", default=None, help="Optional output directory for --self-test")

    args = parser.parse_args()
    html_path = Path(args.html)
    if not html_path.is_absolute():
        html_path = (SKILL_ROOT / html_path).resolve()

    if args.self_test:
        out_dir = Path(args.out_dir).resolve() if args.out_dir else None
        sys.exit(run_self_test(html_path, out_dir))

    if not args.output:
        parser.error("--output is required unless --self-test is specified")
    out_path = Path(args.output).resolve()

    if args.mode == "still":
        res = render_still(
            html_path=html_path,
            output_path=out_path,
            aspect=args.aspect,
            time_s=args.time,
            scene=args.scene,
            shutter_samples=args.shutter_samples,
            fps=args.fps,
        )
        print(json.dumps(res, indent=2))
    else:
        res = render_video(
            html_path=html_path,
            output_path=out_path,
            aspect=args.aspect,
            fps=args.fps,
            start_s=args.start,
            duration_s=args.duration,
            scene=args.scene,
            shutter_samples=args.shutter_samples,
            shutter_angle=args.shutter_angle,
        )
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()

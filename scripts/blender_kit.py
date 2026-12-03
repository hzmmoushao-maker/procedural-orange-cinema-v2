#!/usr/bin/env python3
"""blender_kit.py — v7.1 Visually-neutral Blender 4.5+ infrastructure for procedural 3D cinema.

v7.1 (Zero-Wobble × Pure-Chroma DI × Instant Dark/Light Theme Switch):
- Pure zero-tint R == G == B neutrals & matte zero-coat materials under AgX
- EEVEE Next crystal-clear Fresnel architectural/vitrine glass + shadow flag helper
- Instant 4-layer theme switch (theme: "darkroom" | "daylight") across world, materials & lighting
- Shot-boundary subframe clamp helpers (anti-teleport motion blur)
- Reference-matched inverse-AgX DI finishing grade & graded BT.709 H.264 encoder
- AE Speed-Graph easing curves, inertial bounce, decoupled 3D camera rig, and 2x RGBA keyword plates
"""

from __future__ import annotations

import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

try:
    import bmesh
    import bpy
    from mathutils import Quaternion, Vector
    HAS_BPY = True
except ImportError:
    bmesh = bpy = Quaternion = Vector = None  # type: ignore[assignment]
    HAS_BPY = False

BLENDER_BIN = "/Applications/Blender.app/Contents/MacOS/Blender"
SKILL_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
VALID_THEMES = ("darkroom", "daylight")

AE_CURVES: dict[str, tuple[float, float, float, float]] = {
    "camera_relocate": (0.16, 1.0, 0.30, 1.0),
    "camera_snap": (0.10, 1.0, 0.22, 1.0),
    "slam": (0.12, 1.0, 0.20, 1.0),
    "smooth_io": (0.42, 0.0, 0.20, 1.0),
    "whip_out": (0.65, 0.0, 0.35, 1.0),
}


def _require_bpy() -> None:
    if not HAS_BPY:
        raise RuntimeError("bpy is unavailable in this Python interpreter; run inside Blender 4.5+.")


def _validate_theme(theme: str) -> str:
    if theme not in VALID_THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected one of {VALID_THEMES}.")
    return theme


def _clamp01(u: float) -> float:
    return 0.0 if u <= 0.0 else (1.0 if u >= 1.0 else float(u))


def _lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def _lerp_vec3(a: tuple[float, float, float], b: tuple[float, float, float], u: float) -> list[float]:
    return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u]


def _dist_vec3(a: tuple[float, float, float] | list[float], b: tuple[float, float, float] | list[float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def cubic_bezier_1d(x1: float, y1: float, x2: float, y2: float, u: float) -> float:
    """Evaluate a 1D cubic Bezier easing curve y(x=u) using Newton-Raphson + bisection fallback."""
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


def ae_ease(u: float, curve_name: str = "camera_relocate") -> float:
    """Evaluate a named After Effects speed-graph curve from AE_CURVES."""
    if curve_name not in AE_CURVES:
        raise ValueError(f"Unknown AE curve {curve_name!r}; expected one of {sorted(AE_CURVES.keys())}")
    x1, y1, x2, y2 = AE_CURVES[curve_name]
    return cubic_bezier_1d(x1, y1, x2, y2, u)


def ae_inertial_bounce(u: float, amp: float = 0.08, freq: float = 2.4, decay: float = 4.2) -> float:
    """Snappy After Effects damped overshoot on [0, 1], settling cleanly to 1.0.

    Ideal for 3D keyword plates, props slamming onto desks, and lock-bolt snaps.
    """
    if u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    u_hit = 0.28
    if u <= u_hit:
        q = u / u_hit
        return cubic_bezier_1d(0.42, 0.0, 0.85, 0.75, q)
    dt = u - u_hit
    rem_norm = dt / (1.0 - u_hit)
    taper = 1.0 - rem_norm ** 4
    osc = float(amp) * math.exp(-float(decay) * dt) * math.sin(2.0 * math.pi * float(freq) * dt) * taper
    return 1.0 + osc


def ae_camera_rig_pose(
    t: float,
    shots: list[dict],
) -> tuple[tuple[float, float, float], tuple[float, float, float], float, float, float, float]:
    """Compute decoupled AE speed-graph 3D camera rig pose across a timeline of shots.

    Each shot dict expects:
      start_s, end_s, pos_start, pos_end, tgt_start, tgt_end,
      and optional trans_s (0.48), lens (42.0), fstop (2.6), focus_dist (None -> ||pos-tgt||),
      arc_lift (0.18), bank_roll_deg (4.5), fov_boost_deg (4.0), curve ("camera_relocate").

    Returns (pos_tuple, tgt_tuple, roll_rad, lens_mm, focus_dist, fstop).
    """
    if not shots:
        raise ValueError("shots must be a non-empty list of shot dicts.")
    ordered = sorted(shots, key=lambda s: float(s["start_s"]))

    def _shot_val(shot: dict, key: str, default):
        val = shot.get(key, default)
        return default if val is None else val

    if t <= float(ordered[0]["start_s"]):
        s0 = ordered[0]
        pos = tuple(float(v) for v in s0["pos_start"])
        tgt = tuple(float(v) for v in s0["tgt_start"])
        lens = float(_shot_val(s0, "lens", 42.0))
        fstop = float(_shot_val(s0, "fstop", 2.6))
        fdist = s0.get("focus_dist")
        focus_dist = max(0.05, float(fdist)) if fdist is not None else max(0.05, _dist_vec3(pos, tgt))
        return (pos, tgt, 0.0, lens, focus_dist, fstop)  # type: ignore[return-value]

    idx = 0
    for i, s in enumerate(ordered):
        if float(s["start_s"]) <= t:
            idx = i
        else:
            break

    cur = ordered[idx]
    start_s = float(cur["start_s"])
    end_s = float(cur["end_s"])
    trans_s = float(_shot_val(cur, "trans_s", 0.48))
    pos_start = tuple(float(v) for v in cur["pos_start"])
    pos_end = tuple(float(v) for v in _shot_val(cur, "pos_end", pos_start))
    tgt_start = tuple(float(v) for v in cur["tgt_start"])
    tgt_end = tuple(float(v) for v in _shot_val(cur, "tgt_end", tgt_start))
    cur_lens = float(_shot_val(cur, "lens", 42.0))
    cur_fstop = float(_shot_val(cur, "fstop", 2.6))
    cur_fdist = cur.get("focus_dist")

    if idx > 0 and trans_s > 1e-6 and t < start_s + trans_s:
        prev = ordered[idx - 1]
        prev_pos_end = tuple(float(v) for v in _shot_val(prev, "pos_end", prev["pos_start"]))
        prev_tgt_end = tuple(float(v) for v in _shot_val(prev, "tgt_end", prev["tgt_start"]))
        prev_lens = float(_shot_val(prev, "lens", 42.0))
        prev_fstop = float(_shot_val(prev, "fstop", 2.6))

        u = _clamp01((t - start_s) / trans_s)
        curve = str(_shot_val(cur, "curve", "camera_relocate"))
        pos_u = ae_ease(u, curve)
        tgt_u = ae_ease(min(1.0, u * 1.18), curve)
        bell = math.sin(math.pi * u)

        arc_lift = float(_shot_val(cur, "arc_lift", 0.18))
        bank_roll_deg = float(_shot_val(cur, "bank_roll_deg", 4.5))
        fov_boost_deg = float(_shot_val(cur, "fov_boost_deg", 4.0))

        pos_l = _lerp_vec3(prev_pos_end, pos_start, pos_u)
        pos_l[2] += arc_lift * bell
        tgt_l = _lerp_vec3(prev_tgt_end, tgt_start, tgt_u)

        roll_rad = math.radians(bank_roll_deg * bell)
        lens_mm = max(10.0, _lerp(prev_lens, cur_lens, pos_u) - fov_boost_deg * bell)
        fstop = _lerp(prev_fstop, cur_fstop, pos_u)
        pos = (pos_l[0], pos_l[1], pos_l[2])
        tgt = (tgt_l[0], tgt_l[1], tgt_l[2])
        if cur_fdist is not None and prev.get("focus_dist") is not None:
            focus_dist = max(0.05, _lerp(float(prev["focus_dist"]), float(cur_fdist), pos_u))
        elif cur_fdist is not None:
            focus_dist = max(0.05, float(cur_fdist))
        else:
            focus_dist = max(0.05, _dist_vec3(pos, tgt))
        return (pos, tgt, roll_rad, lens_mm, focus_dist, fstop)

    hold_start = start_s + (trans_s if (idx > 0 and trans_s > 1e-6) else 0.0)
    hold_dur = end_s - hold_start
    hold_u = 1.0 if hold_dur <= 1e-6 else _clamp01((t - hold_start) / hold_dur)
    pos_l = _lerp_vec3(pos_start, pos_end, hold_u)
    tgt_l = _lerp_vec3(tgt_start, tgt_end, hold_u)
    pos = (pos_l[0], pos_l[1], pos_l[2])
    tgt = (tgt_l[0], tgt_l[1], tgt_l[2])
    focus_dist = max(0.05, float(cur_fdist)) if cur_fdist is not None else max(0.05, _dist_vec3(pos, tgt))
    return (pos, tgt, 0.0, cur_lens, focus_dist, cur_fstop)


def apply_camera_pose(
    cam_obj,
    pos: tuple[float, float, float],
    tgt: tuple[float, float, float],
    roll_rad: float = 0.0,
    lens: float = 42.0,
    focus_dist: float | None = None,
    fstop: float = 2.6,
):
    """Apply look-at quaternion + local Z roll without gimbal lock and configure camera optics."""
    _require_bpy()
    v_pos = Vector(pos)
    v_tgt = Vector(tgt)
    direction = v_tgt - v_pos
    dist = direction.length
    if dist < 1e-6:
        direction = Vector((0.0, 1.0, 0.0))
        dist = 1.0
    look_quat = direction.to_track_quat("-Z", "Y")
    if abs(roll_rad) > 1e-9:
        final_quat = look_quat @ Quaternion((0.0, 0.0, 1.0), float(roll_rad))
    else:
        final_quat = look_quat

    cam_obj.location = v_pos
    euler_mode = cam_obj.rotation_mode if cam_obj.rotation_mode in {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"} else "XYZ"
    cam_obj.rotation_mode = euler_mode
    cam_obj.rotation_euler = final_quat.to_euler(euler_mode)

    cam_obj.data.lens = float(lens)
    cam_obj.data.dof.use_dof = True
    cam_obj.data.dof.focus_distance = max(0.05, float(focus_dist) if focus_dist is not None else dist)
    cam_obj.data.dof.aperture_fstop = float(fstop)
    return cam_obj


def clear_scene() -> None:
    """Reset Blender to an empty scene and purge orphan meshes, materials, and images."""
    _require_bpy()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for pool in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
        for item in list(pool):
            if item.users == 0:
                pool.remove(item)


def setup_agx_render(scene, width: int = 1080, height: int = 1440, fps: int = 30, look: str = "AgX - Medium High Contrast", exposure: float = 0.0) -> None:
    """Configure AgX color management, resolution, fps, and 8-bit RGB PNG output."""
    _require_bpy()
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = int(width), int(height), 100
    scene.render.fps, scene.render.fps_base = int(fps), 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = look
    scene.view_settings.exposure = float(exposure)
    scene.view_settings.gamma = 1.0


def setup_studio_world(
    scene,
    theme: str = "darkroom",
    bg_hex: str | None = None,
    strength: float | None = None,
    exposure: float | None = None,
):
    """Configure a pure zero-tint studio world and exposure for 'darkroom' or 'daylight'."""
    _require_bpy()
    _validate_theme(theme)
    if theme == "darkroom":
        eff_hex = "#0C0C0C" if bg_hex is None else bg_hex
        eff_strength = 0.26 if strength is None else float(strength)
        eff_exposure = 0.18 if exposure is None else float(exposure)
        default_world_name = "Unified_Darkroom_World"
    else:
        eff_hex = "#E8E8E8" if bg_hex is None else bg_hex
        eff_strength = 1.05 if strength is None else float(strength)
        eff_exposure = 0.0 if exposure is None else float(exposure)
        default_world_name = "Unified_Daylight_World"

    world = scene.world
    if world is None:
        world = bpy.data.worlds.new(default_world_name)
        scene.world = world
    elif world.name in ("World", "Unified_Darkroom_World", "Unified_Daylight_World"):
        world.name = default_world_name
    world.use_nodes = True
    nt = world.node_tree
    bg_node = nt.nodes.get("Background")
    if bg_node is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg_node = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(bg_node.outputs["Background"], out.inputs["Surface"])
    bg_node.inputs["Color"].default_value = hex_to_linear_rgba(eff_hex)
    bg_node.inputs["Strength"].default_value = eff_strength
    scene.view_settings.exposure = eff_exposure
    return world


def setup_unified_darkroom_world(scene, bg_hex: str = "#0C0C0C", strength: float = 0.26):
    """Lock a consistent pure-neutral darkroom world (delegates to setup_studio_world)."""
    return setup_studio_world(scene, theme="darkroom", bg_hex=bg_hex, strength=strength)


def theme_light_energy(base_energy: float, theme: str = "darkroom") -> float:
    """Scale studio light energy for the active theme (1.0x darkroom, 0.52x daylight)."""
    _validate_theme(theme)
    return float(base_energy) * (1.0 if theme == "darkroom" else 0.52)


def configure_eevee_next(scene, samples: int = 16, resolution_scale: str = "2", gi_bounces: int = 2, motion_blur: bool = True, shutter: float = 0.45) -> None:
    """Configure BLENDER_EEVEE_NEXT with screen raytracing, denoising, and native motion blur."""
    _require_bpy()
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    eevee = scene.eevee
    eevee.taa_render_samples = int(samples)
    eevee.use_raytracing = True
    eevee.ray_tracing_method = "SCREEN"
    eevee.gi_diffuse_bounces = int(gi_bounces)
    eevee.ray_tracing_options.resolution_scale = str(resolution_scale)
    eevee.ray_tracing_options.use_denoise = True
    eevee.ray_tracing_options.trace_max_roughness = 0.85
    eevee.ray_tracing_options.screen_trace_quality = 0.35
    scene.render.use_motion_blur = bool(motion_blur)
    scene.render.motion_blur_shutter = float(shutter)


def configure_cycles_metal(scene, samples: int = 32, adaptive_threshold: float = 0.02, denoiser: str = "OPENIMAGEDENOISE") -> str:
    """Configure Cycles on Apple Silicon Metal GPU with OIDN denoising and bounce caps."""
    _require_bpy()
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    gpu_name = "CPU"
    for dev in prefs.devices:
        dev.use = dev.type == "METAL"
        if dev.use:
            gpu_name = dev.name
    scene.cycles.device = "GPU" if gpu_name != "CPU" else "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = float(adaptive_threshold)
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = denoiser
    scene.cycles.denoising_use_gpu = True
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces, scene.cycles.transmission_bounces = 8, 3, 4, 6
    return gpu_name


def _hex_to_rgb_255(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected #RRGGBB hex color, got: {hex_str!r}")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def hex_to_linear_rgba(hex_str: str) -> tuple[float, float, float, float]:
    """Convert #RRGGBB sRGB hex color to linear-space RGBA tuple."""
    rgb = [c / 255.0 for c in _hex_to_rgb_255(hex_str)]
    return tuple((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in rgb) + (1.0,)  # type: ignore[return-value]


def _make_bsdf(
    name: str,
    rgba,
    roughness: float = 0.5,
    metallic: float = 0.0,
    specular: float = 0.5,
    coat: float = 0.0,
    sheen: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    emission: float = 0.0,
    emission_rgba=None,
    coat_roughness: float = 0.50,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = float(coat_roughness)
    bsdf.inputs["Sheen Weight"].default_value = sheen
    bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["IOR"].default_value = ior
    if emission > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission_rgba if emission_rgba is not None else rgba
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def _make_vitrine_glass_mat(name: str, theme: str = "darkroom"):
    """Build EEVEE Next crystal-clear architectural/vitrine glass (Fresnel Transparent + Glossy, BLENDED)."""
    _require_bpy()
    _validate_theme(theme)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs["Color"].default_value = (0.98, 0.98, 0.98, 1.0)
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Color"].default_value = (0.90, 0.90, 0.90, 1.0) if theme == "daylight" else (0.96, 0.96, 0.96, 1.0)
    gloss.inputs["Roughness"].default_value = 0.03
    fresnel = nt.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.32
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.use_clamp = True
    mul.inputs[1].default_value = 0.16
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    add.use_clamp = True
    add.inputs[1].default_value = 0.06

    nt.links.new(fresnel.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], add.inputs[0])
    nt.links.new(add.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(gloss.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def apply_vitrine_glass_flags(obj):
    """Disable shadow casting on vitrine/architectural glass objects in Blender 4.5+."""
    _require_bpy()
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    return obj


def _add_noise_bump(mat, scale: float, detail: float, bump_strength: float, hex_a: str, hex_b: str) -> None:
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord, noise = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, detail
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.25, hex_to_linear_rgba(hex_a)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.78, hex_to_linear_rgba(hex_b)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = bump_strength, 0.01
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def create_pbr_material_library(accent_hex: str = "#F25114", theme: str = "darkroom") -> dict[str, object]:
    """Build pure zero-tint R==G==B procedural PBR materials with theme switch & AgX chroma lock."""
    _require_bpy()
    _validate_theme(theme)
    is_blaze = accent_hex.strip().upper() == "#F25114"
    accent = hex_to_linear_rgba(accent_hex)

    if theme == "darkroom":
        solid_base = (0.22, 0.004, 0.0, 1.0) if is_blaze else (accent[0] * 0.35, accent[1] * 0.35, accent[2] * 0.35, 1.0)
        solid_em = (1.0, 0.026, 0.0004, 1.0) if is_blaze else accent
        emis_base = (0.06, 0.001, 0.0, 1.0) if is_blaze else (accent[0] * 0.15, accent[1] * 0.15, accent[2] * 0.15, 1.0)
        emis_col = (1.0, 0.023, 0.0003, 1.0) if is_blaze else accent

        stage_bg = _make_bsdf("Mat_StageBg", hex_to_linear_rgba("#0E0E0E"), roughness=0.88, specular=0.12, coat=0.0)
        stage_floor = _make_bsdf("Mat_StageFloor", hex_to_linear_rgba("#1D1D1D"), roughness=0.76, specular=0.18, coat=0.0)
        _add_noise_bump(stage_floor, 32.0, 8.0, 0.08, "#181818", "#232323")
        hero_body = _make_bsdf("Mat_HeroBody", hex_to_linear_rgba("#2E2E2E"), roughness=0.52, specular=0.28, coat=0.0)
        hero_body_alt = _make_bsdf("Mat_HeroBodyAlt", hex_to_linear_rgba("#4A4A4A"), roughness=0.58, specular=0.24, coat=0.0)
        hero_trim = _make_bsdf("Mat_HeroTrim", hex_to_linear_rgba("#8E8E8E"), roughness=0.24, metallic=0.88, specular=0.52, coat=0.0)
        accent_solid = _make_bsdf(
            "Mat_AccentSolid",
            solid_base,
            roughness=0.42,
            metallic=0.0,
            specular=0.14,
            coat=0.0,
            emission=1.08,
            emission_rgba=solid_em,
        )
        accent_emissive = _make_bsdf(
            "Mat_AccentEmissive",
            emis_base,
            roughness=0.34,
            specular=0.10,
            coat=0.0,
            emission=1.32,
            emission_rgba=emis_col,
        )
    else:
        solid_em = (1.0, 0.026, 0.0004, 1.0) if is_blaze else accent
        emis_col = (1.0, 0.023, 0.0003, 1.0) if is_blaze else accent

        stage_bg = _make_bsdf("Mat_StageBg", hex_to_linear_rgba("#EAEAEA"), roughness=0.82, specular=0.16, coat=0.0)
        stage_floor = _make_bsdf("Mat_StageFloor", hex_to_linear_rgba("#DCDCDC"), roughness=0.72, specular=0.18, coat=0.0)
        _add_noise_bump(stage_floor, 36.0, 6.0, 0.04, "#D2D2D2", "#E4E4E4")
        hero_body = _make_bsdf("Mat_HeroBody", hex_to_linear_rgba("#242424"), roughness=0.46, specular=0.28, coat=0.0)
        hero_body_alt = _make_bsdf("Mat_HeroBodyAlt", hex_to_linear_rgba("#F0F0F0"), roughness=0.44, specular=0.24, coat=0.0)
        hero_trim = _make_bsdf("Mat_HeroTrim", hex_to_linear_rgba("#525252"), roughness=0.26, metallic=0.82, specular=0.48, coat=0.0)
        accent_solid = _make_bsdf(
            "Mat_AccentSolid",
            accent,
            roughness=0.28,
            metallic=0.02,
            specular=0.35,
            coat=0.25,
            coat_roughness=0.18,
            emission=0.08,
            emission_rgba=solid_em,
        )
        accent_emissive = _make_bsdf(
            "Mat_AccentEmissive",
            accent,
            roughness=0.30,
            specular=0.20,
            coat=0.0,
            emission=0.55,
            emission_rgba=emis_col,
        )

    mats = {
        "plaster_white": _make_bsdf("Mat_PlasterWhite", hex_to_linear_rgba("#EAEAEA"), roughness=0.75, specular=0.25, coat=0.0),
        "terrazzo_light": _make_bsdf("Mat_TerrazzoLight", hex_to_linear_rgba("#C8C8C8"), roughness=0.35, specular=0.24, coat=0.0),
        "concrete_dark": _make_bsdf("Mat_ConcreteDark", hex_to_linear_rgba("#222222"), roughness=0.72, specular=0.22, coat=0.0),
        "slab_cutaway": _make_bsdf("Mat_SlabCutaway", hex_to_linear_rgba("#282828"), roughness=0.76, specular=0.20, coat=0.0),
        "dark_steel": _make_bsdf("Mat_DarkSteel", hex_to_linear_rgba("#141414"), roughness=0.34, metallic=0.85, coat=0.0),
        "brushed_chrome": _make_bsdf("Mat_BrushedChrome", hex_to_linear_rgba("#A8A8A8"), roughness=0.24, metallic=0.94, coat=0.0),
        "velvet_dark": _make_bsdf("Mat_VelvetDark", hex_to_linear_rgba("#141414"), roughness=0.76, sheen=0.65, coat=0.0),
        "ceramic_matte": _make_bsdf("Mat_CeramicMatte", hex_to_linear_rgba("#E8E8E8"), roughness=0.38, metallic=0.05, coat=0.0),
        "paper_archival": _make_bsdf("Mat_PaperArchival", hex_to_linear_rgba("#E6E6E6"), roughness=0.80, specular=0.18, coat=0.0),
        "felt_charcoal": _make_bsdf("Mat_FeltCharcoal", hex_to_linear_rgba("#1E1E1E"), roughness=0.88, sheen=0.50, coat=0.0),
        "mahogany_dark": _make_bsdf("Mat_MahoganyDark", hex_to_linear_rgba("#141414"), roughness=0.42, coat=0.0, specular=0.28),
        "slate_dark": _make_bsdf("Mat_SlateDark", hex_to_linear_rgba("#1A1A1A"), roughness=0.62, specular=0.24, coat=0.0),
        "matte_keycap": _make_bsdf("Mat_MatteKeycap", hex_to_linear_rgba("#141414"), roughness=0.52, specular=0.28, coat=0.0),
        "glass_clear": _make_vitrine_glass_mat("Mat_GlassClear", theme=theme),
        "glass_vitrine": _make_vitrine_glass_mat("Mat_GlassVitrine", theme=theme),
        "stage_bg": stage_bg,
        "stage_floor": stage_floor,
        "hero_body": hero_body,
        "hero_body_alt": hero_body_alt,
        "hero_trim": hero_trim,
        "accent_solid": accent_solid,
        "accent_emissive": accent_emissive,
    }
    _add_noise_bump(mats["plaster_white"], 48.0, 6.0, 0.03, "#E2E2E2", "#F0F0F0")
    _add_noise_bump(mats["terrazzo_light"], 38.0, 4.0, 0.04, "#B4B4B4", "#D4D4D4")
    _add_noise_bump(mats["concrete_dark"], 24.0, 10.0, 0.22, "#1C1C1C", "#2E2E2E")
    _add_noise_bump(mats["slab_cutaway"], 22.0, 9.0, 0.18, "#202020", "#323232")
    _add_noise_bump(mats["slate_dark"], 30.0, 7.0, 0.08, "#161616", "#222222")
    return mats


def shot_bounds_for_frame(
    anchor_frame: int,
    hard_cut_starts: Sequence[int],
    total_frames: int,
) -> tuple[float, float]:
    """Return [lo, hi] subframe evaluation bounds keeping motion blur inside anchor_frame's shot."""
    n_total = int(total_frames)
    if n_total <= 1:
        return 0.0, 0.0
    cuts = sorted({int(c) for c in hard_cut_starts if 0 < int(c) < n_total})
    cuts.append(n_total)
    f_int = max(0, min(int(anchor_frame), n_total - 1))
    prev = 0
    for c in cuts:
        if f_int < c:
            return float(prev), float(c) - 1e-4
        prev = c
    return 0.0, float(n_total) - 1e-4


def clamp_subframe_to_shot(
    f_eval: float,
    anchor_frame: int,
    hard_cut_starts: Sequence[int],
    total_frames: int,
) -> float:
    """Clamp subframe evaluation time f_eval to the shot containing anchor_frame."""
    lo, hi = shot_bounds_for_frame(anchor_frame, hard_cut_starts, total_frames)
    val = float(f_eval)
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def load_cjk_font(size: int, bold: bool = False):
    """Resolve macOS CJK system fonts or bundled skill fonts with zero tofu."""
    from PIL import ImageFont

    candidates: list[tuple[Path, int]] = []
    assets_v2 = Path("/System/Library/AssetsV2")
    if assets_v2.exists():
        candidates.extend((p, 11 if bold else 7) for p in sorted(assets_v2.glob("**/PingFang.ttc")))
    for p, idx in [(Path("/System/Library/Fonts/Hiragino Sans GB.ttc"), 2 if bold else 0), (Path("/System/Library/Fonts/STHeiti Medium.ttc"), 0)]:
        if p.exists():
            candidates.append((p, idx))
    for name in ("DingTalkJinBuTi.ttf", "SmileySans.otf", "Inter.ttf"):
        p = SKILL_FONTS_DIR / name
        if p.exists():
            candidates.append((p, 0))
    for path, index in candidates:
        try:
            return ImageFont.truetype(str(path), size=int(size), index=index)
        except OSError:
            continue
    raise FileNotFoundError("No CJK or fallback TrueType font found on system or in assets/fonts/.")


def _load_plate_font(size: int, is_cjk: bool = True):
    """Load bundled display CJK (SmileySans / DingTalkJinBuTi / PingFang) or Inter font."""
    from PIL import ImageFont

    candidates: list[tuple[Path, int]] = []
    if is_cjk:
        for name in ("SmileySans.otf", "DingTalkJinBuTi.ttf"):
            p = SKILL_FONTS_DIR / name
            if p.exists():
                candidates.append((p, 0))
        assets_v2 = Path("/System/Library/AssetsV2")
        if assets_v2.exists():
            candidates.extend((p, 11) for p in sorted(assets_v2.glob("**/PingFang.ttc")))
        for p, idx in [(Path("/System/Library/Fonts/Hiragino Sans GB.ttc"), 2), (Path("/System/Library/Fonts/STHeiti Medium.ttc"), 0)]:
            if p.exists():
                candidates.append((p, idx))
    else:
        for name in ("Inter.ttf", "Tinos-Bold.ttf", "RobotoSlab.ttf"):
            p = SKILL_FONTS_DIR / name
            if p.exists():
                candidates.append((p, 0))
    for path, index in candidates:
        try:
            return ImageFont.truetype(str(path), size=int(size), index=index)
        except OSError:
            continue
    return load_cjk_font(size, bold=True)


def render_keyword_png(
    out_path: str | Path,
    text_zh: str,
    text_en_aux: str = "",
    accent_hex: str = "#F25114",
    fg_hex: str = "#EAEAEA",
    style: str = "solid_accent",
    width: int = 1024,
    height: int = 320,
) -> Path:
    """Render a 2x-supersampled transparent RGBA PNG verbatim keyword plate.

    Supports style='solid_accent' or style='white_with_bar' with subtle dark halo
    for darkroom legibility (zero boxy card frames). Automatically delegates to system
    python3 if invoked inside Blender's embedded Python lacking Pillow.
    """
    if style not in ("solid_accent", "white_with_bar"):
        raise ValueError(f"Unsupported keyword plate style {style!r}; expected 'solid_accent' or 'white_with_bar'.")
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        py_bin = shutil.which("python3") or "/usr/bin/python3"
        payload = json.dumps({
            "out_path": str(out_p),
            "text_zh": text_zh,
            "text_en_aux": text_en_aux,
            "accent_hex": accent_hex,
            "fg_hex": fg_hex,
            "style": style,
            "width": int(width),
            "height": int(height),
        })
        res = subprocess.run([py_bin, str(Path(__file__).resolve()), "--render-keyword-json", payload], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"render_keyword_png subprocess failed:\n{res.stderr or res.stdout}")
        return out_p

    ss = 2
    cw, ch = int(width) * ss, int(height) * ss
    accent_rgb = _hex_to_rgb_255(accent_hex)
    fg_rgb = _hex_to_rgb_255(fg_hex)
    has_en = bool(text_en_aux.strip())

    # Fit primary Chinese text inside safe 84% width (reserving bar space for white_with_bar)
    bar_pad = int(0.06 * cw) if style == "white_with_bar" else 0
    max_text_w = int(0.84 * cw) - bar_pad
    zh_size = int(ch * (0.44 if has_en else 0.56))
    font_zh = _load_plate_font(zh_size, is_cjk=True)
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    while zh_size > 28:
        bb = probe.textbbox((0, 0), text_zh, font=font_zh)
        if (bb[2] - bb[0]) <= max_text_w:
            break
        zh_size = int(zh_size * 0.90)
        font_zh = _load_plate_font(zh_size, is_cjk=True)

    zh_bb = probe.textbbox((0, 0), text_zh, font=font_zh)
    zh_w, zh_h = zh_bb[2] - zh_bb[0], zh_bb[3] - zh_bb[1]

    en_size = max(18, int(zh_size * 0.28))
    font_en = _load_plate_font(en_size, is_cjk=False) if has_en else None
    en_w, en_h, gap_y = 0, 0, 0
    if has_en and font_en is not None:
        while en_size > 16:
            ebb = probe.textbbox((0, 0), text_en_aux, font=font_en)
            if (ebb[2] - ebb[0]) <= max_text_w:
                break
            en_size = int(en_size * 0.90)
            font_en = _load_plate_font(en_size, is_cjk=False)
        ebb = probe.textbbox((0, 0), text_en_aux, font=font_en)
        en_w, en_h = ebb[2] - ebb[0], ebb[3] - ebb[1]
        gap_y = int(ch * 0.07)

    block_w = max(zh_w, en_w) + bar_pad
    block_h = zh_h + (gap_y + en_h if has_en else 0)
    block_x = (cw - block_w) // 2
    block_y = (ch - block_h) // 2

    text_x = block_x + bar_pad
    zh_x = text_x + ((max(zh_w, en_w) - zh_w) // 2 if style == "solid_accent" else 0)
    zh_y = block_y
    en_x = text_x + ((max(zh_w, en_w) - en_w) // 2 if style == "solid_accent" else 0)
    en_y = zh_y + zh_h + gap_y

    # Subtle dark drop-shadow halo layer (no boxy card frame)
    halo = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    shadow_col = (6, 6, 6, 225)
    if style == "white_with_bar":
        bar_w = max(10, int(cw * 0.012))
        bar_x = block_x
        hd.rounded_rectangle((bar_x, block_y, bar_x + bar_w, block_y + block_h), radius=bar_w // 2, fill=shadow_col)
    hd.text((zh_x - zh_bb[0], zh_y - zh_bb[1]), text_zh, font=font_zh, fill=shadow_col)
    if has_en and font_en is not None:
        ebb = probe.textbbox((0, 0), text_en_aux, font=font_en)
        hd.text((en_x - ebb[0], en_y - ebb[1]), text_en_aux, font=font_en, fill=shadow_col)
    halo = halo.filter(ImageFilter.GaussianBlur(radius=max(6, int(ch * 0.022))))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    if style == "solid_accent":
        fd.text((zh_x - zh_bb[0], zh_y - zh_bb[1]), text_zh, font=font_zh, fill=accent_rgb + (255,))
        if has_en and font_en is not None:
            ebb = probe.textbbox((0, 0), text_en_aux, font=font_en)
            fd.text((en_x - ebb[0], en_y - ebb[1]), text_en_aux, font=font_en, fill=fg_rgb + (230,))
    else:
        bar_w = max(10, int(cw * 0.012))
        bar_x = block_x
        fd.rounded_rectangle((bar_x, block_y, bar_x + bar_w, block_y + block_h), radius=bar_w // 2, fill=accent_rgb + (255,))
        fd.text((zh_x - zh_bb[0], zh_y - zh_bb[1]), text_zh, font=font_zh, fill=fg_rgb + (255,))
        if has_en and font_en is not None:
            ebb = probe.textbbox((0, 0), text_en_aux, font=font_en)
            fd.text((en_x - ebb[0], en_y - ebb[1]), text_en_aux, font=font_en, fill=accent_rgb + (235,))

    composed = Image.alpha_composite(halo, fg)
    final_img = composed.resize((int(width), int(height)), Image.Resampling.LANCZOS)
    final_img.save(str(out_p), format="PNG")
    return out_p


def create_texture_material(
    name: str,
    img_path: str | Path,
    roughness: float = 0.35,
    emission_strength: float = 0.0,
    specular: float = 0.25,
    clamp_emission: float | bool | None = 1.5,
):
    """Create a Principled BSDF image texture material with sRGB colorspace and CLIP extension.

    WARNING: Never exceed emission_strength=1.5 for orange text/graphics under AgX
    (higher values desaturate Blaze Orange #F25114 into washed-out peach/salmon).
    """
    _require_bpy()
    eff_emission = float(emission_strength)
    if isinstance(clamp_emission, bool):
        if clamp_emission:
            eff_emission = min(eff_emission, 1.5)
    elif clamp_emission is not None:
        eff_emission = min(eff_emission, float(clamp_emission))

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, bsdf, tex = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(img_path), check_existing=True)
    img.colorspace_settings.name = "sRGB"
    tex.image, tex.extension = img, "CLIP"
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Specular IOR Level"].default_value = float(specular)
    bsdf.inputs["Emission Strength"].default_value = eff_emission
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if eff_emission > 0.0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_alpha_plane(
    name: str,
    width: float,
    height: float,
    loc: tuple[float, float, float],
    img_path: str | Path,
    col=None,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    emission_strength: float = 1.15,
    roughness: float = 0.85,
):
    """Mount an RGBA PNG (keyword plate or rembg cutout) on an upright UV quad with clean Alpha.

    Uses STRAIGHT alpha + DITHERED EEVEE Next surface transparency for zero white halo
    and true optical depth-of-field. Keep emission_strength <= 1.5 under AgX.
    """
    _require_bpy()
    mat = bpy.data.materials.new(f"Mat_{name}_Alpha")
    mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")

    img = bpy.data.images.load(str(img_path), check_existing=True)
    img.colorspace_settings.name = "sRGB"
    img.alpha_mode = "STRAIGHT"
    tex.image = img
    tex.extension = "CLIP"

    eff_emission = min(float(emission_strength), 1.5)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bsdf.inputs["Emission Strength"].default_value = max(0.0, eff_emission)

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if eff_emission > 0.0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return make_uv_quad(name, width, height, loc, mat, col=col, rot=rot)


def make_uv_quad(name: str, width: float, height: float, loc: tuple[float, float, float], mat, col=None, rot: tuple[float, float, float] = (0.0, 0.0, 0.0)):
    """Create a front-facing (-Y) quad with guaranteed upright, unmirrored UVs."""
    _require_bpy()
    mesh, bm = bpy.data.meshes.new(name), bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    face = bm.faces.new([bm.verts.new(c) for c in ((-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh))])
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location, obj.rotation_euler = loc, rot
    if mat is not None:
        obj.data.materials.append(mat)
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def make_beveled_box(name: str, size: tuple[float, float, float], loc: tuple[float, float, float], mat, col=None, bevel: float = 0.01, rot: tuple[float, float, float] = (0.0, 0.0, 0.0)):
    """Create a bmesh box with optional clamped edge bevel and smooth normals."""
    _require_bpy()
    mesh, bm = bpy.data.meshes.new(name), bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=float(bevel), segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location, obj.rotation_euler = loc, rot
    if mat is not None:
        obj.data.materials.append(mat)
    if bevel > 0.0:
        for p in obj.data.polygons:
            p.use_smooth = True
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def make_catenary_curve(name: str, p0: tuple[float, float, float], p1: tuple[float, float, float], sag: float, radius: float, mat, col=None):
    """Create a 3D beveled catenary-like parabolic curve between p0 and p1."""
    _require_bpy()
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = "3D", float(radius), 5, 24
    spline = curve.splines.new("POLY")
    steps = 28
    spline.points.add(steps)
    v0, v1 = Vector(p0), Vector(p1)
    for i in range(steps + 1):
        t = i / steps
        pt = v0.lerp(v1, t)
        pt.z -= sag * 4.0 * t * (1.0 - t)
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
    obj = bpy.data.objects.new(name, curve)
    if mat is not None:
        obj.data.materials.append(mat)
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def add_area_light(name: str, loc: tuple[float, float, float], rot: tuple[float, float, float], energy: float, size_x: float, size_y: float, col=None, color: tuple[float, float, float] = (1.0, 1.0, 1.0), spread_deg: float = 110.0):
    """Add a rectangular area light with optional beam spread."""
    _require_bpy()
    ldata = bpy.data.lights.new(name, type="AREA")
    ldata.shape, ldata.size, ldata.size_y, ldata.energy, ldata.color = "RECTANGLE", float(size_x), float(size_y), float(energy), color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    obj = bpy.data.objects.new(name, ldata)
    obj.location, obj.rotation_euler = loc, rot
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def setup_camera(name: str, loc: tuple[float, float, float], rot: tuple[float, float, float], col=None, lens: float = 42.0, focus_distance: float | None = None, fstop: float = 4.0, shift_y: float = 0.0):
    """Create and activate a physical camera with optional optical depth-of-field."""
    _require_bpy()
    cdata = bpy.data.cameras.new(name)
    cdata.lens, cdata.sensor_fit, cdata.sensor_width, cdata.shift_y = float(lens), "HORIZONTAL", 36.0, float(shift_y)
    cdata.clip_start, cdata.clip_end = 0.05, 150.0
    if focus_distance is not None:
        cdata.dof.use_dof, cdata.dof.focus_distance, cdata.dof.aperture_fstop = True, float(focus_distance), float(fstop)
    cam = bpy.data.objects.new(name, cdata)
    cam.location, cam.rotation_euler = loc, rot
    (col or bpy.context.scene.collection).objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def grade_cinema_frame(
    bgr: np.ndarray,
    theme: str = "darkroom",
    accent_hex: str = "#F25114",
) -> np.ndarray:
    """Apply reference-matched inverse-AgX DI finishing grade with zero neutral tint.

    Preserves neutral R == G == B surfaces at strictly 0.00% saturation while restoring
    AgX-desaturated accent chroma (default Blaze Orange #F25114 -> H~16deg, S~91%).
    """
    if np is None:
        raise RuntimeError("numpy is required for grade_cinema_frame.")
    _validate_theme(theme)
    ar_u8, ag_u8, ab_u8 = _hex_to_rgb_255(accent_hex)

    arr = np.asarray(bgr)
    if arr.ndim != 3 or arr.shape[2] not in (3, 4):
        raise ValueError(f"Expected HxWx3 or HxWx4 BGR image, got shape {arr.shape!r}")
    alpha = arr[..., 3:4] if arr.shape[2] == 4 else None
    rgb = arr[..., 2::-1].astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]

    # 1. Theme-aware editorial tone curve (strictly uniform gain per pixel -> R==G==B stays R==G==B)
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    luma_s = np.clip(luma, 0.0, 1.0)
    if theme == "darkroom":
        pivot = 0.30
        luma_new = np.where(
            luma_s < pivot,
            pivot * np.power(luma_s / pivot, 1.24),
            pivot + (1.0 - pivot) * (1.0 - np.power((1.0 - luma_s) / (1.0 - pivot), 1.48)),
        )
        gain = np.where(luma > 1e-4, luma_new / (luma + 1e-6), 1.0)
        gain = np.clip(gain, 0.55, 1.55)
    else:
        pivot = 0.35
        cap = 0.960
        luma_new = np.where(
            luma_s < pivot,
            pivot * np.power(luma_s / pivot, 1.12),
            pivot + (cap - pivot) * (1.0 - np.power((1.0 - luma_s) / (1.0 - pivot), 1.24)),
        )
        gain = np.where(luma > 1e-4, luma_new / (luma + 1e-6), 1.0)
        gain = np.clip(gain, 0.65, 1.25)

    r2 = np.clip(r * gain, 0.0, 1.0)
    g2 = np.clip(g * gain, 0.0, 1.0)
    b2 = np.clip(b * gain, 0.0, 1.0)

    # 2. Inverse-AgX accent chroma restore (strictly zero effect on neutral R==G==B!)
    cmax = np.maximum(np.maximum(r2, g2), b2)
    cmin = np.minimum(np.minimum(r2, g2), b2)
    sat = np.where(cmax > 1e-5, (cmax - cmin) / (cmax + 1e-6), 0.0)

    if accent_hex.strip().upper() == "#F25114":
        warm_strength = np.clip((r2 - np.maximum(g2, b2)) / (cmax + 1e-5), 0.0, 1.0)
        w = np.clip((sat - 0.04) / 0.28, 0.0, 1.0) * np.clip(warm_strength / 0.10, 0.0, 1.0)

        r_target = np.clip(r2 * 0.99, 0.0, 1.0)
        g_ratio = 0.285 + 0.025 * np.clip((r2 - 0.85) / 0.15, 0.0, 1.0)
        g_target = r_target * g_ratio
        b_target = r_target * 0.068

        r_out = r2 + (r_target - r2) * (0.85 * w)
        g_out = g2 + (g_target - g2) * (0.85 * w)
        b_out = b2 + (b_target - b2) * (0.93 * w)
    else:
        ar, ag, ab = ar_u8 / 255.0, ag_u8 / 255.0, ab_u8 / 255.0
        a_max = max(ar, ag, ab)
        a_min = min(ar, ag, ab)
        da_r, da_g, da_b = ar - a_min, ag - a_min, ab - a_min
        da_norm = math.sqrt(da_r * da_r + da_g * da_g + da_b * da_b)
        if a_max > 1e-5 and da_norm > 1e-5:
            u_r, u_g, u_b = da_r / da_norm, da_g / da_norm, da_b / da_norm
            kr, kg, kb = ar / a_max, ag / a_max, ab / a_max
            dr, dg, db = r2 - cmin, g2 - cmin, b2 - cmin
            dp_norm = np.sqrt(dr * dr + dg * dg + db * db) + 1e-6
            align = np.clip((dr * u_r + dg * u_g + db * u_b) / dp_norm, 0.0, 1.0)
            w = np.clip((sat - 0.04) / 0.28, 0.0, 1.0) * np.clip((align - 0.72) / 0.24, 0.0, 1.0)
            scale = np.clip(cmax * 0.99, 0.0, 1.0)
            r_target, g_target, b_target = scale * kr, scale * kg, scale * kb
            wr = 0.92 if ar == a_min else 0.85
            wg = 0.92 if ag == a_min else 0.85
            wb = 0.92 if ab == a_min else 0.85
            r_out = r2 + (r_target - r2) * (wr * w)
            g_out = g2 + (g_target - g2) * (wg * w)
            b_out = b2 + (b_target - b2) * (wb * w)
        else:
            r_out, g_out, b_out = r2, g2, b2

    out_rgb = np.stack([np.clip(r_out, 0.0, 1.0), np.clip(g_out, 0.0, 1.0), np.clip(b_out, 0.0, 1.0)], axis=-1)
    out_bgr = (out_rgb[..., ::-1] * 255.0 + 0.5).astype(np.uint8)
    if alpha is not None:
        return np.concatenate([out_bgr, alpha.astype(np.uint8)], axis=-1)
    return out_bgr


def _grade_frame_file(job: tuple[str, str, str, str]) -> str:
    import cv2

    src_str, dst_str, theme, accent_hex = job
    img = cv2.imread(src_str, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Failed to read frame PNG: {src_str}")
    graded = grade_cinema_frame(img, theme=theme, accent_hex=accent_hex)
    if not cv2.imwrite(dst_str, graded, [cv2.IMWRITE_PNG_COMPRESSION, 3]):
        raise RuntimeError(f"Failed to write graded frame PNG: {dst_str}")
    return dst_str


def grade_frames_dir(
    src_dir: str | Path,
    dst_dir: str | Path,
    theme: str = "darkroom",
    accent_hex: str = "#F25114",
    pattern: str = "frame_*.png",
    workers: int = 8,
) -> Path:
    """Batch-grade a directory of PNG frames with grade_cinema_frame across process workers.

    Automatically delegates to system python3 if invoked inside Blender's Python lacking cv2.
    """
    _validate_theme(theme)
    _hex_to_rgb_255(accent_hex)
    src_path = Path(src_dir)
    dst_path = Path(dst_dir)
    files = sorted(src_path.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No frames matching {pattern!r} in {src_path}")

    try:
        import cv2  # noqa: F401
    except ImportError:
        py_bin = shutil.which("python3") or "/usr/bin/python3"
        payload = json.dumps({
            "src_dir": str(src_path),
            "dst_dir": str(dst_path),
            "theme": theme,
            "accent_hex": accent_hex,
            "pattern": pattern,
            "workers": int(workers),
        })
        res = subprocess.run([py_bin, str(Path(__file__).resolve()), "--grade-frames-json", payload], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"grade_frames_dir subprocess failed:\n{res.stderr or res.stdout}")
        return dst_path

    dst_path.mkdir(parents=True, exist_ok=True)
    jobs = [(str(f), str(dst_path / f.name), theme, accent_hex) for f in files]
    max_workers = max(1, min(int(workers), len(jobs)))
    if max_workers == 1 or len(jobs) == 1:
        for job in jobs:
            _grade_frame_file(job)
    else:
        with ProcessPoolExecutor(max_workers=max_workers) as ex:
            list(ex.map(_grade_frame_file, jobs, chunksize=8))
    return dst_path


def _printf_pattern_to_glob(pattern: str) -> str:
    return re.sub(r"%(?:0?\d+)?[diu]", "*", pattern)


def encode_frames_to_mp4(
    frames_dir: str | Path,
    out_mp4: str | Path,
    fps: int = 30,
    audio_wav: str | Path | None = None,
    pattern: str = "frame_%05d.png",
    grade_theme: str | None = None,
    accent_hex: str = "#F25114",
    crf: int = 16,
) -> Path:
    """Encode a rendered PNG sequence to BT.709 H.264 MP4, optionally applying DI grade."""
    src_dir = Path(frames_dir)
    encode_dir = src_dir
    if grade_theme is not None:
        _validate_theme(grade_theme)
        graded_dir = src_dir.parent / f"{src_dir.name}_graded"
        encode_dir = grade_frames_dir(
            src_dir,
            graded_dir,
            theme=grade_theme,
            accent_hex=accent_hex,
            pattern=_printf_pattern_to_glob(pattern),
        )

    out_path = Path(out_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg") or str(Path.home() / ".local" / "bin" / "ffmpeg")
    if not Path(ffmpeg_bin).exists():
        ffmpeg_bin = "ffmpeg"
    cmd = [ffmpeg_bin, "-y", "-framerate", str(int(fps)), "-i", str(encode_dir / pattern)]
    if audio_wav is not None:
        cmd.extend(["-i", str(audio_wav), "-c:a", "aac", "-b:a", "192k", "-shortest"])
    cmd.extend([
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", str(int(crf)),
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-colorspace", "bt709",
        "-movflags", "+faststart",
        str(out_path),
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg encode failed:\n{res.stderr}")
    return out_path


def _write_tiny_png(path: Path, width: int = 8, height: int = 8) -> None:
    raw = b"".join(b"\x00" + b"\xf2\x51\x14" * width for _ in range(height))
    chunk = lambda tag, data: struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _rgb_to_hsv_deg_pct(rgb_u8: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    arr = rgb_u8.astype(np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0) * 100.0
    h = np.zeros_like(cmax)
    mask = delta > 1e-6
    mr = mask & (cmax == r)
    mg = mask & (cmax == g) & (~mr)
    mb = mask & (~mr) & (~mg)
    h[mr] = 60.0 * (((g[mr] - b[mr]) / delta[mr]) % 6.0)
    h[mg] = 60.0 * (((b[mg] - r[mg]) / delta[mg]) + 2.0)
    h[mb] = 60.0 * (((r[mb] - g[mb]) / delta[mb]) + 4.0)
    return h % 360.0, s, cmax * 100.0


def _verify_grade_and_v71_helpers() -> dict[str, object]:
    if np is None:
        raise RuntimeError("numpy is unavailable for v7.1 self-test.")

    # Verify shot boundary & subframe clamping across multi-cut timeline
    cuts = [90, 180]
    assert shot_bounds_for_frame(0, cuts, 300) == (0.0, 89.9999)
    assert shot_bounds_for_frame(89, cuts, 300) == (0.0, 89.9999)
    assert shot_bounds_for_frame(90, cuts, 300) == (90.0, 179.9999)
    assert shot_bounds_for_frame(299, cuts, 300) == (180.0, 299.9999)
    assert shot_bounds_for_frame(10, [0, 90, 180], 300) == (0.0, 89.9999)
    assert clamp_subframe_to_shot(90.25, 89, cuts, 300) == 89.9999
    assert clamp_subframe_to_shot(89.75, 90, cuts, 300) == 90.0
    assert clamp_subframe_to_shot(95.3, 95, cuts, 300) == 95.3

    # Verify theme light energy scaling
    assert abs(theme_light_energy(300.0, "darkroom") - 300.0) < 1e-6
    assert abs(theme_light_energy(300.0, "daylight") - 156.0) < 1e-6

    # Verify synthetic darkroom & daylight AgX salmon-orange + neutral grey grading
    summary: dict[str, object] = {}
    for th in VALID_THEMES:
        neutrals_rgb = [(12, 12, 12), (48, 48, 48), (128, 128, 128), (220, 220, 220), (245, 245, 245)]
        salmon_rgb = [(250, 116, 94), (241, 136, 103), (200, 86, 68)]
        row_rgb = np.array([neutrals_rgb + salmon_rgb], dtype=np.uint8)
        bgr_in = row_rgb[..., ::-1].copy()
        bgr_out = grade_cinema_frame(bgr_in, theme=th, accent_hex="#F25114")
        rgb_out = bgr_out[..., ::-1]

        neu_out = rgb_out[:, : len(neutrals_rgb), :]
        assert np.all(neu_out[..., 0] == neu_out[..., 1]) and np.all(neu_out[..., 1] == neu_out[..., 2]), f"{th}: neutral R==G==B violated"
        _, neu_s, _ = _rgb_to_hsv_deg_pct(neu_out)
        non_acc_s = float(np.max(neu_s))
        assert non_acc_s == 0.0, f"{th}: expected non_acc_S == 0.0%, got {non_acc_s}"

        if th == "daylight":
            # Bright gallery plaster (220) stays bright and white highlights (245) stay <= 245 without clipping
            assert int(neu_out[0, 3, 0]) >= 218, f"daylight darkened bright plaster 220 -> {int(neu_out[0, 3, 0])}"
            assert 232 <= int(neu_out[0, 4, 0]) <= 245, f"daylight white 245 out of [232,245]: {int(neu_out[0, 4, 0])}"

        acc_out = rgb_out[:, len(neutrals_rgb) :, :]
        acc_h, acc_s, _ = _rgb_to_hsv_deg_pct(acc_out)
        assert float(np.min(acc_s)) >= 87.0, f"{th}: orange_S < 87%: {acc_s.tolist()}"
        assert float(np.min(acc_h)) >= 14.0 and float(np.max(acc_h)) <= 18.5, f"{th}: orange_H out of [14.0, 18.5]: {acc_h.tolist()}"
        summary[th] = {
            "non_acc_S": round(non_acc_s, 3),
            "orange_H": [round(float(x), 2) for x in acc_h[0]],
            "orange_S": [round(float(x), 2) for x in acc_s[0]],
        }

    # Verify non-default accent_hex chroma restore preserves neutral 0.0% saturation
    blue_test_rgb = np.array([[[128, 128, 128], [80, 140, 240]]], dtype=np.uint8)
    blue_graded_rgb = grade_cinema_frame(blue_test_rgb[..., ::-1], theme="daylight", accent_hex="#0066FF")[..., ::-1]
    bh, bs, _ = _rgb_to_hsv_deg_pct(blue_graded_rgb)
    assert float(bs[0, 0]) == 0.0, "non-default accent_hex tinted neutral grey"
    assert float(bs[0, 1]) >= 85.0 and 210.0 <= float(bh[0, 1]) <= 222.0, f"blue restore unexpected: H={bh[0,1]}, S={bs[0,1]}"
    summary["custom_accent_blue"] = {"H": round(float(bh[0, 1]), 2), "S": round(float(bs[0, 1]), 2)}
    return summary


def _verify_math_and_rig() -> dict[str, object]:
    for name in AE_CURVES:
        assert abs(ae_ease(0.0, name)) < 1e-6, f"{name}(0) != 0"
        assert abs(ae_ease(1.0, name) - 1.0) < 1e-6, f"{name}(1) != 1"
        mid = ae_ease(0.5, name)
        assert 0.0 <= mid <= 1.0, f"{name}(0.5) out of range: {mid}"

    assert ae_inertial_bounce(0.0) == 0.0
    assert ae_inertial_bounce(1.0) == 1.0
    bounce_samples = [ae_inertial_bounce(i / 40.0) for i in range(41)]
    bounce_peak = max(bounce_samples)
    assert bounce_peak > 1.03, f"expected overshoot > 1.03, got {bounce_peak}"

    shots = [
        {
            "start_s": 0.0,
            "end_s": 2.0,
            "trans_s": 0.45,
            "pos_start": (0.0, -3.5, 0.4),
            "pos_end": (0.2, -3.2, 0.45),
            "tgt_start": (0.0, 0.0, 0.1),
            "tgt_end": (0.0, 0.0, 0.15),
            "lens": 42.0,
            "fstop": 2.6,
            "curve": "camera_relocate",
        },
        {
            "start_s": 2.0,
            "end_s": 4.5,
            "trans_s": 0.48,
            "pos_start": (1.6, -2.6, 0.8),
            "pos_end": (1.8, -2.4, 0.82),
            "tgt_start": (0.1, 0.0, 0.2),
            "tgt_end": (0.15, 0.0, 0.22),
            "lens": 48.0,
            "fstop": 2.4,
            "arc_lift": 0.18,
            "bank_roll_deg": 4.5,
            "fov_boost_deg": 4.0,
            "curve": "camera_relocate",
        },
    ]
    p_end_s0 = ae_camera_rig_pose(2.0 - 1e-6, shots)
    p_start_s1 = ae_camera_rig_pose(2.0, shots)
    assert _dist_vec3(p_end_s0[0], p_start_s1[0]) < 1e-4, "shot boundary pos discontinuity"

    p_trans = ae_camera_rig_pose(2.24, shots)
    assert abs(p_trans[2]) > 0.04, f"expected active bank roll during transition, got {p_trans[2]}"
    assert p_trans[3] < 48.0, f"expected FOV wide breath during transition, got {p_trans[3]}"

    p_hold = ae_camera_rig_pose(3.2, shots)
    assert abs(p_hold[2]) < 1e-9 and p_hold[4] > 0.5
    grade_stats = _verify_grade_and_v71_helpers()
    return {
        "ae_curves": sorted(AE_CURVES.keys()),
        "bounce_peak": round(bounce_peak, 4),
        "trans_roll_deg": round(math.degrees(p_trans[2]), 3),
        "trans_lens_mm": round(p_trans[3], 3),
        "v71_checks": grade_stats,
    }


def _run_self_test() -> None:
    if not HAS_BPY:
        _verify_math_and_rig()
        # Verify batch grade_frames_dir in native python3 with cv2
        import cv2

        batch_tmp = Path(tempfile.mkdtemp(prefix="bk_batch_selftest_"))
        try:
            src_d = batch_tmp / "frames"
            dst_d = batch_tmp / "frames_graded"
            src_d.mkdir(parents=True, exist_ok=True)
            sample = np.full((16, 16, 3), 128, dtype=np.uint8)
            sample[:, 8:, :] = (94, 116, 250)  # BGR salmon #FA745E
            for i in range(3):
                cv2.imwrite(str(src_d / f"frame_{i:05d}.png"), sample)
            out_dir = grade_frames_dir(src_d, dst_d, theme="daylight", accent_hex="#F25114", workers=2)
            assert len(list(out_dir.glob("frame_*.png"))) == 3
        finally:
            shutil.rmtree(batch_tmp, ignore_errors=True)

        if not Path(BLENDER_BIN).exists():
            raise FileNotFoundError(f"Blender binary not found: {BLENDER_BIN}")
        cmd = [BLENDER_BIN, "--background", "--factory-startup", "--python", str(Path(__file__).resolve()), "--", "--self-test"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        for line in res.stdout.splitlines():
            if line.strip().startswith("{"):
                print(line.strip())
                sys.exit(res.returncode)
        sys.stdout.write(res.stdout)
        sys.stderr.write(res.stderr)
        sys.exit(res.returncode)

    rig_stats = _verify_math_and_rig()
    tmp_dir = Path(tempfile.mkdtemp(prefix="blender_kit_selftest_"))
    graded_dir = tmp_dir.parent / f"{tmp_dir.name}_graded"
    try:
        clear_scene()
        scene = bpy.context.scene
        setup_agx_render(scene, width=360, height=480, fps=30)
        configure_eevee_next(scene, samples=8, resolution_scale="2", gi_bounces=1, motion_blur=True)

        # Verify daylight theme world & materials first
        day_world = setup_studio_world(scene, theme="daylight")
        assert day_world is not None
        assert abs(scene.view_settings.exposure - 0.0) < 1e-6
        mats_day = create_pbr_material_library("#F25114", theme="daylight")
        day_acc_bsdf = mats_day["accent_solid"].node_tree.nodes["Principled BSDF"]
        assert abs(day_acc_bsdf.inputs["Emission Strength"].default_value - 0.08) < 1e-4
        assert abs(day_acc_bsdf.inputs["Coat Weight"].default_value - 0.25) < 1e-4

        # Switch to darkroom theme via backward-compatible setup_unified_darkroom_world
        world = setup_unified_darkroom_world(scene)
        assert world is not None
        assert abs(scene.view_settings.exposure - 0.18) < 1e-6

        mats = create_pbr_material_library("#F25114", theme="darkroom")
        expected_keys = (
            "plaster_white", "terrazzo_light", "concrete_dark", "slab_cutaway",
            "dark_steel", "brushed_chrome", "velvet_dark", "ceramic_matte",
            "paper_archival", "felt_charcoal", "mahogany_dark", "slate_dark",
            "matte_keycap", "glass_clear", "glass_vitrine",
            "stage_bg", "stage_floor", "hero_body", "hero_body_alt", "hero_trim",
            "accent_solid", "accent_emissive",
        )
        for req_mat in expected_keys:
            assert req_mat in mats, f"Missing darkroom material: {req_mat}"
            assert req_mat in mats_day, f"Missing daylight material: {req_mat}"
        for matte_key in ("stage_bg", "stage_floor", "plaster_white", "terrazzo_light", "concrete_dark", "paper_archival", "felt_charcoal", "slate_dark"):
            assert mats[matte_key].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value == 0.0, f"darkroom {matte_key} coat != 0"
            assert mats_day[matte_key].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value == 0.0, f"daylight {matte_key} coat != 0"
        for glass_key in ("glass_clear", "glass_vitrine"):
            if hasattr(mats[glass_key], "surface_render_method"):
                assert mats[glass_key].surface_render_method == "BLENDED"
                assert mats_day[glass_key].surface_render_method == "BLENDED"

        acc_bsdf = mats["accent_emissive"].node_tree.nodes["Principled BSDF"]
        assert acc_bsdf.inputs["Emission Strength"].default_value <= 1.65

        tex_png = tmp_dir / "tex.png"
        _write_tiny_png(tex_png)
        tex_mat = create_texture_material("Mat_SelfTestTex", tex_png, emission_strength=2.4, clamp_emission=1.5)
        assert tex_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value <= 1.5

        kw_accent_png = render_keyword_png(
            tmp_dir / "kw_accent.png",
            "核心锁定",
            "AGX SATURATION LOCK",
            style="solid_accent",
        )
        kw_bar_png = render_keyword_png(
            tmp_dir / "kw_bar.png",
            "物理纵深",
            "3D SPATIAL PLATE",
            style="white_with_bar",
        )
        assert kw_accent_png.exists() and kw_accent_png.stat().st_size > 1000
        assert kw_bar_png.exists() and kw_bar_png.stat().st_size > 1000

        make_beveled_box("Test_Desk", (3.2, 1.8, 0.12), (0.0, 0.0, -0.55), mats["stage_floor"], bevel=0.015)
        make_beveled_box("Test_Box", (0.75, 0.75, 0.75), (-0.45, 0.0, -0.1), mats["hero_body"], bevel=0.02)
        vit_box = make_beveled_box("Test_Vitrine", (0.95, 0.95, 0.95), (-0.45, 0.0, -0.1), mats["glass_vitrine"], bevel=0.0)
        apply_vitrine_glass_flags(vit_box)
        if hasattr(vit_box, "visible_shadow"):
            assert vit_box.visible_shadow is False
        make_beveled_box("Test_Keycap", (0.35, 0.35, 0.14), (0.45, -0.1, -0.42), mats["accent_solid"], bevel=0.012)
        make_uv_quad("Test_Quad", 0.55, 0.55, (0.45, -0.1, 0.12), tex_mat)
        make_alpha_plane("Test_PlateAccent", 1.35, 0.42, (0.0, -0.45, 0.62), kw_accent_png, emission_strength=1.15)
        make_alpha_plane("Test_PlateBar", 1.35, 0.42, (0.0, -0.45, 0.18), kw_bar_png, emission_strength=1.15)

        add_area_light("Test_Key", (0.0, -3.0, 2.5), (math.radians(55.0), 0.0, 0.0), theme_light_energy(300.0, "darkroom"), 2.0, 2.0)
        cam = setup_camera("Test_Cam", (0.0, -3.2, 0.2), (math.radians(90.0), 0.0, 0.0), lens=38.0, focus_distance=3.2)

        pose = ae_camera_rig_pose(
            0.25,
            [
                {
                    "start_s": 0.0,
                    "end_s": 2.0,
                    "pos_start": (0.0, -3.3, 0.35),
                    "pos_end": (0.25, -3.0, 0.40),
                    "tgt_start": (0.0, -0.1, 0.12),
                    "tgt_end": (0.0, -0.1, 0.15),
                    "lens": 40.0,
                    "fstop": 2.8,
                },
            ],
        )
        apply_camera_pose(cam, pose[0], pose[1], roll_rad=pose[2], lens=pose[3], focus_dist=pose[4], fstop=pose[5])

        frame_path = tmp_dir / "frame_00001.png"
        scene.render.filepath = str(frame_path)
        bpy.ops.render.render(write_still=True)
        assert frame_path.exists() and frame_path.stat().st_size > 1000
        mp4_path = encode_frames_to_mp4(tmp_dir, tmp_dir / "test.mp4", fps=30, pattern="frame_%05d.png", grade_theme="darkroom")
        assert mp4_path.exists() and mp4_path.stat().st_size > 500
        assert (graded_dir / "frame_00001.png").exists()
        print(json.dumps({
            "status": "ok",
            "blender_version": bpy.app.version_string,
            "view_transform": scene.view_settings.view_transform,
            "darkroom_world": world.name,
            "materials": sorted(mats.keys()),
            "rig": rig_stats,
            "kw_accent_bytes": kw_accent_png.stat().st_size,
            "kw_bar_bytes": kw_bar_png.stat().st_size,
            "render_bytes": frame_path.stat().st_size,
            "graded_frame_bytes": (graded_dir / "frame_00001.png").stat().st_size,
            "mp4_bytes": mp4_path.stat().st_size,
        }))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        shutil.rmtree(graded_dir, ignore_errors=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    if "--render-keyword-json" in argv:
        idx = argv.index("--render-keyword-json")
        params = json.loads(argv[idx + 1])
        render_keyword_png(**params)
    elif "--grade-frames-json" in argv:
        idx = argv.index("--grade-frames-json")
        params = json.loads(argv[idx + 1])
        grade_frames_dir(**params)
    elif "--self-test" in argv:
        _run_self_test()

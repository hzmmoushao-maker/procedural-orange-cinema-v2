#!/usr/bin/env python3
"""voxel_blender.py — Blender 4.5 Flagship Voxel White Hair Boy Studio Renderer.

Provides a faithful 3D Minecraft-style Voxel White Hair Boy character rig and
cinematic studio stage built on ``blender_kit.py`` (AgX + zero-tint neutrals +
inverse-AgX ``grade_cinema_frame`` locking Blaze Orange ``#F25114``).

Can be invoked either:
  1. Directly via Blender 4.5:
     /Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/voxel_blender.py -- --self-test
  2. Via normal system ``python3`` (automatically spawns Blender 4.5):
     python3 scripts/voxel_blender.py --self-test
     python3 scripts/voxel_blender.py --out frame.png --theme darkroom --aspect 16:9 --accessory headphones
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import blender_kit as bk  # noqa: E402

try:
    import bmesh
    import bpy
    from mathutils import Euler, Vector
    HAS_BPY = True
except ImportError:
    bmesh = bpy = Euler = Vector = None  # type: ignore[assignment]
    HAS_BPY = False

ASPECT_PRESETS: dict[str, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "3:4": (1080, 1440),
    "9:16": (1080, 1920),
}
VALID_THEMES = ("darkroom", "daylight")
VALID_ACCESSORIES = ("none", "headphones", "glasses")
VALID_EXPRESSIONS = ("neutral", "tired", "surprised", "faint_smile")
VALID_POSES = ("neutral", "presenting", "thinking")


def _require_bpy() -> None:
    if not HAS_BPY:
        raise RuntimeError("This function must run inside Blender 4.5+ (bpy unavailable).")


def _make_empty(name: str, loc: tuple[float, float, float], parent=None, col=None, rot: tuple[float, float, float] = (0.0, 0.0, 0.0)):
    _require_bpy()
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.08
    obj.location = loc
    obj.rotation_euler = rot
    (col or bpy.context.scene.collection).objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _vblock(
    name: str,
    size: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat,
    parent=None,
    col=None,
    bevel: float = 0.008,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
):
    obj = bk.make_beveled_box(name, size=size, loc=loc, mat=mat, col=col, bevel=bevel, rot=rot)
    if parent is not None:
        obj.parent = parent
    return obj


def _make_ring_mesh(name: str, major_r: float, minor_r: float, loc: tuple[float, float, float], mat, col=None, rot: tuple[float, float, float] = (0.0, 0.0, 0.0), segments: int = 48):
    _require_bpy()
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    ring_segs = 14
    verts_grid = []
    for i in range(segments):
        theta = 2.0 * math.pi * i / segments
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(ring_segs):
            phi = 2.0 * math.pi * j / ring_segs
            r = major_r + minor_r * math.cos(phi)
            x = r * ct
            y = minor_r * math.sin(phi)
            z = r * st
            ring.append(bm.verts.new((x, y, z)))
        verts_grid.append(ring)
    for i in range(segments):
        ni = (i + 1) % segments
        for j in range(ring_segs):
            nj = (j + 1) % ring_segs
            bm.faces.new((verts_grid[i][j], verts_grid[ni][j], verts_grid[ni][nj], verts_grid[i][nj]))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def _make_cylinder(name: str, radius: float, depth: float, loc: tuple[float, float, float], mat, parent=None, col=None, rot: tuple[float, float, float] = (0.0, 0.0, 0.0), segs: int = 24):
    _require_bpy()
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    (col or bpy.context.scene.collection).objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def create_character_materials(theme: str = "darkroom", accent_hex: str = "#F25114") -> dict[str, object]:
    """Create crisp zero-tint & character-matched PBR materials for the Voxel White Hair Boy."""
    _require_bpy()
    mats = dict(bk.create_pbr_material_library(accent_hex=accent_hex, theme=theme))

    # Hair layers: off-white neutral shades with clear bevel tonal separation (zero clipping)
    mats["hair_main"] = bk._make_bsdf("Mat_WHB_HairMain", bk.hex_to_linear_rgba("#EAEAEA"), roughness=0.66, specular=0.20, coat=0.0)
    mats["hair_hi"] = bk._make_bsdf("Mat_WHB_HairHi", bk.hex_to_linear_rgba("#F3F3F3"), roughness=0.62, specular=0.22, coat=0.0)
    mats["hair_lo"] = bk._make_bsdf("Mat_WHB_HairLo", bk.hex_to_linear_rgba("#D4D4D4"), roughness=0.70, specular=0.18, coat=0.0)

    # Pale neutral-warm skin (calibrated so inverse-AgX DI grade keeps skin natural, never orange)
    mats["skin"] = bk._make_bsdf("Mat_WHB_Skin", bk.hex_to_linear_rgba("#EEDBD4"), roughness=0.72, specular=0.16, coat=0.0)
    mats["skin_shadow"] = bk._make_bsdf("Mat_WHB_SkinShadow", bk.hex_to_linear_rgba("#D8BEB5"), roughness=0.75, specular=0.14, coat=0.0)

    # Soft dusty coral-rose pixel blush (kept low-sat/rosy so DI grade doesn't snap it to neon orange)
    mats["blush"] = bk._make_bsdf("Mat_WHB_Blush", bk.hex_to_linear_rgba("#E0A8AA"), roughness=0.82, specular=0.06, coat=0.0)
    mats["blush_deep"] = bk._make_bsdf("Mat_WHB_BlushDeep", bk.hex_to_linear_rgba("#C88A8E"), roughness=0.82, specular=0.06, coat=0.0)
    mats["eye_bag"] = bk._make_bsdf("Mat_WHB_EyeBag", bk.hex_to_linear_rgba("#523C40"), roughness=0.78, specular=0.08, coat=0.0)

    # Tired half-lidded icy-blue pixel eyes
    mats["eye_lid"] = bk._make_bsdf("Mat_WHB_EyeLid", bk.hex_to_linear_rgba("#161618"), roughness=0.45, specular=0.20, coat=0.0)
    mats["eye_sclera"] = bk._make_bsdf("Mat_WHB_EyeSclera", bk.hex_to_linear_rgba("#F4F4F4"), roughness=0.35, specular=0.28, coat=0.0, emission=0.06, emission_rgba=bk.hex_to_linear_rgba("#FFFFFF"))
    mats["eye_iris"] = bk._make_bsdf("Mat_WHB_EyeIris", bk.hex_to_linear_rgba("#6EB4EC"), roughness=0.22, specular=0.40, coat=0.15, emission=0.22, emission_rgba=bk.hex_to_linear_rgba("#76BEF5"))
    mats["eye_pupil"] = bk._make_bsdf("Mat_WHB_EyePupil", bk.hex_to_linear_rgba("#142234"), roughness=0.20, specular=0.35, coat=0.10)
    mats["eye_catch"] = bk._make_bsdf("Mat_WHB_EyeCatch", bk.hex_to_linear_rgba("#FFFFFF"), roughness=0.15, emission=1.10, emission_rgba=bk.hex_to_linear_rgba("#FFFFFF"))
    mats["brow"] = bk._make_bsdf("Mat_WHB_Brow", bk.hex_to_linear_rgba("#8A8582"), roughness=0.72, specular=0.14, coat=0.0)
    mats["mouth"] = bk._make_bsdf("Mat_WHB_Mouth", bk.hex_to_linear_rgba("#4A2E2C"), roughness=0.65, specular=0.12, coat=0.0)

    # Outfit: oversized white voxel tee + black sleeves & collar + dark pants + shoes + black hoop earrings
    mats["tee_white"] = bk._make_bsdf("Mat_WHB_TeeWhite", bk.hex_to_linear_rgba("#E3E3E3"), roughness=0.76, specular=0.14, sheen=0.25, coat=0.0)
    mats["tee_fold"] = bk._make_bsdf("Mat_WHB_TeeFold", bk.hex_to_linear_rgba("#CECECE"), roughness=0.78, specular=0.12, sheen=0.25, coat=0.0)
    mats["sleeve_black"] = bk._make_bsdf("Mat_WHB_SleeveBlack", bk.hex_to_linear_rgba("#151515"), roughness=0.68, specular=0.18, sheen=0.20, coat=0.0)
    mats["pants_dark"] = bk._make_bsdf("Mat_WHB_PantsDark", bk.hex_to_linear_rgba("#1E1E1E"), roughness=0.74, specular=0.16, sheen=0.15, coat=0.0)
    mats["pants_trim"] = bk._make_bsdf("Mat_WHB_PantsTrim", bk.hex_to_linear_rgba("#2B2B2B"), roughness=0.70, specular=0.18, coat=0.0)
    mats["shoe_dark"] = bk._make_bsdf("Mat_WHB_ShoeDark", bk.hex_to_linear_rgba("#221B19"), roughness=0.52, specular=0.28, coat=0.0)
    mats["earring_black"] = bk._make_bsdf("Mat_WHB_EarringBlack", bk.hex_to_linear_rgba("#262626"), roughness=0.18, metallic=0.92, specular=0.65, coat=0.0)
    mats["earring_stud"] = bk._make_bsdf("Mat_WHB_EarringStud", bk.hex_to_linear_rgba("#9E9E9E"), roughness=0.20, metallic=0.95, specular=0.60, coat=0.0)
    mats["ring_emissive"] = bk._make_bsdf("Mat_WHB_RingEmissive", bk.hex_to_linear_rgba("#FFFFFF"), roughness=0.25, emission=2.2, emission_rgba=bk.hex_to_linear_rgba("#FAFAFA"))
    return mats


def build_voxel_white_hair_boy(
    mats: dict[str, object],
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_z_deg: float = 12.0,
    accessory: str = "none",
    expression: str = "neutral",
    pose: str = "presenting",
    col=None,
) -> dict[str, object]:
    """Build the articulated Minecraft-style Voxel White Hair Boy character rig."""
    _require_bpy()
    if accessory not in VALID_ACCESSORIES:
        raise ValueError(f"Unsupported accessory {accessory!r}; expected {VALID_ACCESSORIES}")
    if expression not in VALID_EXPRESSIONS:
        raise ValueError(f"Unsupported expression {expression!r}; expected {VALID_EXPRESSIONS}")
    if pose not in VALID_POSES:
        raise ValueError(f"Unsupported pose {pose!r}; expected {VALID_POSES}")

    root = _make_empty("WHB_Root", loc, col=col, rot=(0.0, 0.0, math.radians(rot_z_deg)))
    rig: dict[str, object] = {"root": root}

    # --- Legs & Shoes (standing on z = 0.0) ---
    hip_piv = _make_empty("WHB_Hips", (0.0, 0.0, 0.72), parent=root, col=col)
    rig["hips"] = hip_piv
    _vblock("WHB_Pelvis", (0.44, 0.24, 0.14), (0.0, 0.0, -0.02), mats["pants_dark"], parent=hip_piv, col=col, bevel=0.008)

    for side, sx in (("L", -1.0), ("R", 1.0)):
        leg_piv = _make_empty(f"WHB_Leg_{side}", (sx * 0.115, 0.0, 0.68), parent=root, col=col, rot=(0.0, 0.0, math.radians(sx * -4.0)))
        rig[f"leg_{side}"] = leg_piv
        # Loose dark pants leg
        _vblock(f"WHB_Pants_{side}", (0.20, 0.22, 0.58), (0.0, 0.0, -0.30), mats["pants_dark"], parent=leg_piv, col=col, bevel=0.010)
        # Subtle pocket & cuff fold voxels
        _vblock(f"WHB_PantsPocket_{side}", (0.03, 0.14, 0.16), (sx * 0.095, -0.02, -0.10), mats["pants_trim"], parent=leg_piv, col=col, bevel=0.005)
        _vblock(f"WHB_PantsCuff_{side}", (0.21, 0.23, 0.06), (0.0, 0.0, -0.56), mats["pants_trim"], parent=leg_piv, col=col, bevel=0.006)
        # Shoe
        _vblock(f"WHB_Shoe_{side}", (0.19, 0.27, 0.09), (0.0, -0.025, -0.635), mats["shoe_dark"], parent=leg_piv, col=col, bevel=0.009)
        _vblock(f"WHB_ShoeSole_{side}", (0.20, 0.28, 0.025), (0.0, -0.025, -0.668), mats["sleeve_black"], parent=leg_piv, col=col, bevel=0.004)

    # --- Torso: Oversized White Voxel Tee + Black Collar ---
    torso_piv = _make_empty("WHB_Torso", (0.0, 0.0, 0.72), parent=root, col=col, rot=(math.radians(2.5), 0.0, 0.0))
    rig["torso"] = torso_piv
    _vblock("WHB_TeeBody", (0.48, 0.27, 0.50), (0.0, 0.0, 0.26), mats["tee_white"], parent=torso_piv, col=col, bevel=0.012)
    # Oversized tee hem & drape folds around hips
    _vblock("WHB_TeeHemFront", (0.49, 0.04, 0.075), (0.0, -0.125, 0.02), mats["tee_fold"], parent=torso_piv, col=col, bevel=0.008)
    _vblock("WHB_TeeHemBack", (0.49, 0.04, 0.075), (0.0, 0.125, 0.02), mats["tee_fold"], parent=torso_piv, col=col, bevel=0.008)
    _vblock("WHB_TeeHemSideL", (0.04, 0.28, 0.085), (-0.23, 0.0, 0.03), mats["tee_fold"], parent=torso_piv, col=col, bevel=0.007)
    _vblock("WHB_TeeHemSideR", (0.04, 0.28, 0.085), (0.23, 0.0, 0.03), mats["tee_fold"], parent=torso_piv, col=col, bevel=0.007)
    # Chunky Black Collar Ring & Neck
    _vblock("WHB_Collar", (0.28, 0.23, 0.055), (0.0, 0.0, 0.52), mats["sleeve_black"], parent=torso_piv, col=col, bevel=0.008)
    _vblock("WHB_Neck", (0.14, 0.14, 0.10), (0.0, 0.0, 0.56), mats["skin_shadow"], parent=torso_piv, col=col, bevel=0.008)

    # --- Articulated Arms (Black Sleeves + Pale Forearms + Voxel Hands) ---
    # Note: In Blender Z-down arm space, +Y rot pulls +X arm inward; -Y rot spreads +X arm outward.
    arm_angles = {
        "neutral": ((math.radians(6.0), math.radians(-8.0), 0.0), (math.radians(-6.0), math.radians(-8.0), 0.0)),
        "presenting": ((math.radians(8.0), math.radians(-8.0), 0.0), (math.radians(-26.0), math.radians(-16.0), math.radians(10.0))),
        "thinking": ((math.radians(6.0), math.radians(-8.0), 0.0), (math.radians(-58.0), math.radians(16.0), math.radians(-16.0))),
    }[pose]

    for idx, (side, sx) in enumerate((("L", -1.0), ("R", 1.0))):
        sh_rot = arm_angles[idx]
        arm_piv = _make_empty(f"WHB_Arm_{side}", (sx * 0.335, 0.0, 0.46), parent=torso_piv, col=col, rot=sh_rot)
        rig[f"arm_{side}"] = arm_piv
        # Boxy oversized black sleeve
        _vblock(f"WHB_Sleeve_{side}", (0.165, 0.185, 0.26), (0.0, 0.0, -0.11), mats["sleeve_black"], parent=arm_piv, col=col, bevel=0.010)
        # Forearm & hand pivot
        fa_rot = (math.radians(-18.0), 0.0, 0.0) if (side == "R" and pose == "presenting") else (math.radians(-6.0), 0.0, 0.0)
        if side == "R" and pose == "thinking":
            fa_rot = (math.radians(-45.0), math.radians(20.0), 0.0)
        fa_piv = _make_empty(f"WHB_Forearm_{side}", (0.0, 0.0, -0.24), parent=arm_piv, col=col, rot=fa_rot)
        rig[f"forearm_{side}"] = fa_piv
        _vblock(f"WHB_ForearmMesh_{side}", (0.115, 0.115, 0.22), (0.0, 0.0, -0.10), mats["skin"], parent=fa_piv, col=col, bevel=0.008)
        _vblock(f"WHB_Hand_{side}", (0.125, 0.125, 0.10), (0.0, 0.0, -0.24), mats["skin_shadow"], parent=fa_piv, col=col, bevel=0.009)

    # --- Head Pivot ---
    head_rot = (math.radians(3.0), math.radians(-2.0), math.radians(-4.0))
    head_piv = _make_empty("WHB_Head", (0.0, 0.0, 0.59), parent=torso_piv, col=col, rot=head_rot)
    rig["head"] = head_piv

    # Core Voxel Head Cube (centered at z=+0.22 above neck pivot)
    hz = 0.22
    _vblock("WHB_HeadCore", (0.46, 0.44, 0.44), (0.0, 0.0, hz), mats["skin"], parent=head_piv, col=col, bevel=0.012)

    # Ears + Black Voxel Hoop Earrings (positioned slightly forward so hoops read clearly in front/3-4)
    for side, sx in (("L", -1.0), ("R", 1.0)):
        _vblock(f"WHB_Ear_{side}", (0.055, 0.085, 0.115), (sx * 0.250, -0.025, hz - 0.035), mats["skin_shadow"], parent=head_piv, col=col, bevel=0.006)
        _vblock(f"WHB_EarInner_{side}", (0.015, 0.045, 0.065), (sx * 0.272, -0.030, hz - 0.035), mats["blush_deep"], parent=head_piv, col=col, bevel=0.003)
        # Black Voxel Hoop Earring dangling clearly below earlobe (metallic graphite + stud glint)
        ez = hz - 0.126
        ex = sx * 0.264
        _vblock(f"WHB_HoopTop_{side}", (0.028, 0.056, 0.018), (ex, -0.028, ez + 0.022), mats["earring_black"], parent=head_piv, col=col, bevel=0.003)
        _vblock(f"WHB_HoopBot_{side}", (0.028, 0.056, 0.018), (ex, -0.028, ez - 0.022), mats["earring_black"], parent=head_piv, col=col, bevel=0.003)
        _vblock(f"WHB_HoopFrt_{side}", (0.028, 0.018, 0.056), (ex, -0.048, ez), mats["earring_black"], parent=head_piv, col=col, bevel=0.003)
        _vblock(f"WHB_HoopBak_{side}", (0.028, 0.018, 0.056), (ex, -0.008, ez), mats["earring_black"], parent=head_piv, col=col, bevel=0.003)
        _vblock(f"WHB_HoopStud_{side}", (0.016, 0.014, 0.014), (ex + sx * 0.012, -0.048, ez + 0.016), mats["earring_stud"], parent=head_piv, col=col, bevel=0.002)

    # --- Facial Pixel Features (flush low-relief pixel tiles on front face y = -0.221) ---
    fy = -0.2205
    eye_h = 0.042 if expression != "surprised" else 0.068
    lid_z = hz + (0.015 if expression != "surprised" else 0.046)
    for side, sx in (("L", -1.0), ("R", 1.0)):
        ex = sx * 0.105
        # Tired dark under-eye bag line
        _vblock(f"WHB_EyeBag_{side}", (0.108, 0.004, 0.014), (ex, fy - 0.001, hz - 0.036), mats["eye_bag"], parent=head_piv, col=col, bevel=0.0008)
        # Sclera white
        _vblock(f"WHB_Sclera_{side}", (0.102, 0.004, eye_h), (ex, fy - 0.002, hz - 0.006), mats["eye_sclera"], parent=head_piv, col=col, bevel=0.0008)
        # Icy-blue pixel iris
        _vblock(f"WHB_Iris_{side}", (0.054, 0.005, min(0.038, eye_h - 0.004)), (ex - sx * 0.003, fy - 0.003, hz - 0.008), mats["eye_iris"], parent=head_piv, col=col, bevel=0.0008)
        # Dark pupil pixel + bright catchlight
        _vblock(f"WHB_Pupil_{side}", (0.024, 0.006, 0.020), (ex - sx * 0.003, fy - 0.004, hz - 0.008), mats["eye_pupil"], parent=head_piv, col=col, bevel=0.0005)
        _vblock(f"WHB_Catch_{side}", (0.013, 0.007, 0.013), (ex - sx * 0.018, fy - 0.005, hz + 0.002), mats["eye_catch"], parent=head_piv, col=col, bevel=0.0005)
        # Thick half-lidded upper eyelid bar
        lid_tilt = math.radians(sx * -4.0) if expression in ("neutral", "tired") else 0.0
        _vblock(f"WHB_UpperLid_{side}", (0.112, 0.006, 0.025), (ex, fy - 0.004, lid_z), mats["eye_lid"], parent=head_piv, col=col, bevel=0.001, rot=(0.0, lid_tilt, 0.0))
        # Eyebrow
        brow_z = hz + (0.068 if expression != "surprised" else 0.095)
        brow_tilt = math.radians(sx * -5.0) if expression == "tired" else math.radians(sx * 3.0)
        _vblock(f"WHB_Brow_{side}", (0.106, 0.006, 0.020), (ex, fy - 0.003, brow_z), mats["brow"], parent=head_piv, col=col, bevel=0.001, rot=(0.0, brow_tilt, 0.0))

    # Signature Soft Pixel Blush across nose bridge & cheeks (ultra-flush so zero boxy shadow)
    _vblock("WHB_BlushNose", (0.13, 0.003, 0.026), (0.0, fy - 0.001, hz - 0.066), mats["blush"], parent=head_piv, col=col, bevel=0.0005)
    _vblock("WHB_BlushCheekL", (0.112, 0.003, 0.034), (-0.112, fy - 0.001, hz - 0.070), mats["blush"], parent=head_piv, col=col, bevel=0.0005)
    _vblock("WHB_BlushCheekR", (0.112, 0.003, 0.034), (0.112, fy - 0.001, hz - 0.070), mats["blush"], parent=head_piv, col=col, bevel=0.0005)
    _vblock("WHB_BlushHatchL", (0.018, 0.004, 0.020), (-0.132, fy - 0.002, hz - 0.068), mats["blush_deep"], parent=head_piv, col=col, bevel=0.0005)
    _vblock("WHB_BlushHatchR", (0.018, 0.004, 0.020), (0.132, fy - 0.002, hz - 0.068), mats["blush_deep"], parent=head_piv, col=col, bevel=0.0005)

    # Mouth
    if expression == "surprised":
        _vblock("WHB_Mouth", (0.046, 0.005, 0.042), (0.0, fy - 0.002, hz - 0.136), mats["mouth"], parent=head_piv, col=col, bevel=0.001)
    elif expression == "faint_smile":
        _vblock("WHB_MouthMid", (0.060, 0.005, 0.014), (0.0, fy - 0.002, hz - 0.138), mats["mouth"], parent=head_piv, col=col, bevel=0.001)
        _vblock("WHB_MouthTipL", (0.018, 0.005, 0.014), (-0.036, fy - 0.002, hz - 0.130), mats["mouth"], parent=head_piv, col=col, bevel=0.001)
        _vblock("WHB_MouthTipR", (0.018, 0.005, 0.014), (0.036, fy - 0.002, hz - 0.130), mats["mouth"], parent=head_piv, col=col, bevel=0.001)
    else:
        _vblock("WHB_Mouth", (0.056, 0.005, 0.013), (0.0, fy - 0.002, hz - 0.136), mats["mouth"], parent=head_piv, col=col, bevel=0.001)

    # --- Messy Multi-Layer Off-White Voxel Hair ---
    # Base crown cap, back hair & side coverage (leaving front face & ears clear)
    _vblock("WHB_HairTopCap", (0.51, 0.49, 0.10), (0.0, 0.01, hz + 0.225), mats["hair_main"], parent=head_piv, col=col, bevel=0.010)
    _vblock("WHB_HairBackMass", (0.51, 0.10, 0.45), (0.0, 0.23, hz + 0.02), mats["hair_lo"], parent=head_piv, col=col, bevel=0.010)
    _vblock("WHB_HairSideL", (0.085, 0.34, 0.32), (-0.245, 0.06, hz + 0.08), mats["hair_main"], parent=head_piv, col=col, bevel=0.009)
    _vblock("WHB_HairSideR", (0.085, 0.34, 0.32), (0.245, 0.06, hz + 0.08), mats["hair_main"], parent=head_piv, col=col, bevel=0.009)

    # Center-parted messy front bangs (two stepped curtain locks framing forehead V-part)
    bang_specs = [
        ("BangL1", (0.14, 0.09, 0.11), (-0.115, -0.225, hz + 0.185), mats["hair_hi"], (0.0, 0.18, -0.10)),
        ("BangL2", (0.11, 0.08, 0.14), (-0.195, -0.210, hz + 0.125), mats["hair_main"], (0.0, 0.22, -0.15)),
        ("BangL3", (0.08, 0.07, 0.12), (-0.235, -0.155, hz + 0.035), mats["hair_lo"], (0.0, 0.12, -0.18)),
        ("BangR1", (0.14, 0.09, 0.11), (0.115, -0.225, hz + 0.185), mats["hair_hi"], (0.0, -0.18, 0.10)),
        ("BangR2", (0.11, 0.08, 0.14), (0.195, -0.210, hz + 0.125), mats["hair_main"], (0.0, -0.22, 0.15)),
        ("BangR3", (0.08, 0.07, 0.12), (0.235, -0.155, hz + 0.035), mats["hair_lo"], (0.0, -0.12, 0.18)),
        # Center forehead micro-strand curl
        ("BangMidL", (0.065, 0.065, 0.09), (-0.042, -0.245, hz + 0.165), mats["hair_hi"], (0.08, 0.32, 0.0)),
        ("BangMidR", (0.060, 0.065, 0.085), (0.045, -0.245, hz + 0.160), mats["hair_main"], (0.08, -0.30, 0.0)),
    ]
    # Tousled crown, cowlick, lateral flare & nape voxel tufts
    tuft_specs = [
        ("TuftTop1", (0.18, 0.18, 0.09), (-0.11, -0.05, hz + 0.28), mats["hair_hi"], (0.08, -0.18, 0.10)),
        ("TuftTop2", (0.20, 0.18, 0.10), (0.10, 0.02, hz + 0.29), mats["hair_hi"], (-0.06, 0.20, -0.08)),
        ("TuftTop3", (0.16, 0.16, 0.09), (0.00, 0.14, hz + 0.28), mats["hair_main"], (-0.14, 0.04, 0.12)),
        ("Cowlick", (0.10, 0.08, 0.11), (-0.04, -0.02, hz + 0.34), mats["hair_hi"], (0.12, -0.35, 0.20)),
        ("FlareL1", (0.11, 0.12, 0.10), (-0.28, -0.06, hz + 0.16), mats["hair_hi"], (0.0, -0.38, -0.15)),
        ("FlareL2", (0.12, 0.14, 0.09), (-0.30, 0.08, hz + 0.06), mats["hair_main"], (0.0, -0.45, 0.18)),
        ("FlareL3", (0.10, 0.11, 0.09), (-0.27, 0.16, hz - 0.07), mats["hair_lo"], (0.0, -0.35, 0.25)),
        ("FlareR1", (0.11, 0.12, 0.10), (0.28, -0.06, hz + 0.16), mats["hair_hi"], (0.0, 0.38, 0.15)),
        ("FlareR2", (0.12, 0.14, 0.09), (0.30, 0.08, hz + 0.06), mats["hair_main"], (0.0, 0.45, -0.18)),
        ("FlareR3", (0.10, 0.11, 0.09), (0.27, 0.16, hz - 0.07), mats["hair_lo"], (0.0, 0.35, -0.25)),
        ("NapeL", (0.14, 0.11, 0.12), (-0.15, 0.25, hz - 0.17), mats["hair_lo"], (-0.28, -0.18, 0.0)),
        ("NapeR", (0.14, 0.11, 0.12), (0.15, 0.25, hz - 0.17), mats["hair_lo"], (-0.28, 0.18, 0.0)),
        ("NapeMid", (0.18, 0.10, 0.11), (0.0, 0.27, hz - 0.16), mats["hair_main"], (-0.25, 0.0, 0.0)),
    ]
    for hname, hsize, hloc, hmat, hrot in bang_specs + tuft_specs:
        _vblock(f"WHB_{hname}", hsize, hloc, hmat, parent=head_piv, col=col, bevel=0.008, rot=hrot)

    # --- Optional Accessories ---
    if accessory == "headphones":
        # Studio over-ear headphones with Blaze Orange #F25114 ring accent
        _vblock("WHB_HP_BandTop", (0.56, 0.07, 0.045), (0.0, 0.01, hz + 0.335), mats["dark_steel"], parent=head_piv, col=col, bevel=0.008)
        for side, sx in (("L", -1.0), ("R", 1.0)):
            _vblock(f"WHB_HP_Arm_{side}", (0.04, 0.06, 0.26), (sx * 0.295, 0.01, hz + 0.20), mats["dark_steel"], parent=head_piv, col=col, bevel=0.005)
            _vblock(f"WHB_HP_Cup_{side}", (0.075, 0.155, 0.175), (sx * 0.315, 0.01, hz + 0.01), mats["matte_keycap"], parent=head_piv, col=col, bevel=0.012)
            _vblock(f"WHB_HP_Orange_{side}", (0.020, 0.095, 0.115), (sx * 0.352, 0.01, hz + 0.01), mats["accent_solid"], parent=head_piv, col=col, bevel=0.005)
    elif accessory == "glasses":
        # Thin dark rectangular voxel frames perched slightly low so tired eyes read clearly
        gz = hz - 0.012
        gy = fy - 0.020
        _vblock("WHB_GL_Bridge", (0.06, 0.012, 0.014), (0.0, gy, gz + 0.015), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)
        for side, sx in (("L", -1.0), ("R", 1.0)):
            ex = sx * 0.105
            _vblock(f"WHB_GL_Top_{side}", (0.140, 0.014, 0.013), (ex, gy, gz + 0.032), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)
            _vblock(f"WHB_GL_Bot_{side}", (0.140, 0.014, 0.013), (ex, gy, gz - 0.032), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)
            _vblock(f"WHB_GL_In_{side}", (0.013, 0.014, 0.072), (ex - sx * 0.064, gy, gz), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)
            _vblock(f"WHB_GL_Out_{side}", (0.013, 0.014, 0.072), (ex + sx * 0.064, gy, gz), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)
            _vblock(f"WHB_GL_Temple_{side}", (0.012, 0.24, 0.012), (sx * 0.238, gy + 0.12, gz + 0.025), mats["dark_steel"], parent=head_piv, col=col, bevel=0.002)

    return rig


def build_studio_desk_and_props(
    mats: dict[str, object],
    theme: str = "darkroom",
    col=None,
) -> dict[str, object]:
    """Build minimalist architectural studio desk, ring light, and Blaze Orange #F25114 prop card."""
    _require_bpy()
    desk_piv = _make_empty("Studio_DeskGroup", (0.68, 0.14, 0.0), col=col, rot=(0.0, 0.0, math.radians(-18.0)))

    # Desk slab (top at z = 0.74)
    desk_mat = mats["slate_dark"] if theme == "darkroom" else mats["plaster_white"]
    leg_mat = mats["dark_steel"]
    _vblock("Studio_DeskTop", (0.96, 0.62, 0.055), (0.0, 0.0, 0.712), desk_mat, parent=desk_piv, col=col, bevel=0.010)
    # 4 minimalist dark-steel legs
    for lx in (-0.42, 0.42):
        for ly in (-0.25, 0.25):
            _vblock(f"Studio_DeskLeg_{lx:.2f}_{ly:.2f}", (0.042, 0.042, 0.69), (lx, ly, 0.345), leg_mat, parent=desk_piv, col=col, bevel=0.004)

    # Blaze Orange #F25114 Hero Prop Card on dark-steel easel stand on desk
    card_piv = _make_empty("Studio_OrangeCardGroup", (-0.14, -0.08, 0.74), parent=desk_piv, col=col, rot=(math.radians(-14.0), 0.0, math.radians(10.0)))
    _vblock("Studio_CardStandBase", (0.20, 0.14, 0.022), (0.0, 0.02, 0.011), leg_mat, parent=card_piv, col=col, bevel=0.004)
    _vblock("Studio_OrangeCard", (0.28, 0.028, 0.38), (0.0, 0.0, 0.20), mats["accent_solid"], parent=card_piv, col=col, bevel=0.008)
    # Subtle matte dark inner accent notch on the orange card for graphic crispness
    _vblock("Studio_OrangeCardNotch", (0.14, 0.032, 0.032), (-0.04, -0.002, 0.28), mats["matte_keycap"], parent=card_piv, col=col, bevel=0.003)

    # Minimalist Studio Ring Light behind/right of desk (pole terminates cleanly at bottom of ring housing)
    ring_piv = _make_empty("Studio_RingLightGroup", (0.34, 0.34, 0.0), parent=desk_piv, col=col, rot=(0.0, 0.0, math.radians(-14.0)))
    _make_cylinder("Studio_RingBase", 0.16, 0.025, (0.0, 0.0, 0.0125), leg_mat, parent=ring_piv, col=col)
    _make_cylinder("Studio_RingPole", 0.018, 1.24, (0.0, 0.0, 0.63), leg_mat, parent=ring_piv, col=col)
    ring_housing = _make_ring_mesh("Studio_RingHousing", 0.24, 0.026, (0.0, 0.02, 1.48), leg_mat, col=col)
    ring_housing.parent = ring_piv
    ring_glow = _make_ring_mesh("Studio_RingGlow", 0.24, 0.018, (0.0, 0.004, 1.48), mats["ring_emissive"], col=col)
    ring_glow.parent = ring_piv

    return {"desk": desk_piv, "orange_card": card_piv, "ring_light": ring_piv}


def setup_studio_environment_and_lights(
    mats: dict[str, object],
    theme: str = "darkroom",
    col=None,
) -> None:
    """Create infinite zero-tint floor, backdrop wall, and 3-point studio area lighting."""
    _require_bpy()
    scene = bpy.context.scene
    bk.setup_studio_world(scene, theme=theme)

    # Studio floor & cyclorama backdrop wall
    _vblock("Studio_Floor", (18.0, 14.0, 0.20), (0.0, 1.5, -0.10), mats["stage_floor"], col=col, bevel=0.0)
    _vblock("Studio_BackWall", (18.0, 0.25, 10.0), (0.0, 3.2, 4.8), mats["stage_bg"], col=col, bevel=0.0)

    # Key light (soft large top-left studio softbox, calibrated to preserve white tee/hair bevels)
    bk.add_area_light(
        "Studio_KeyLight",
        (-2.2, -2.8, 2.7),
        (math.radians(58.0), 0.0, math.radians(-36.0)),
        bk.theme_light_energy(255.0, theme),
        2.5,
        2.2,
        col=col,
        color=(1.0, 1.0, 1.0),
        spread_deg=95.0,
    )
    # Neutral soft fill light on right
    bk.add_area_light(
        "Studio_FillLight",
        (2.4, -2.4, 1.6),
        (math.radians(74.0), 0.0, math.radians(42.0)),
        bk.theme_light_energy(105.0, theme),
        2.6,
        2.0,
        col=col,
        color=(1.0, 1.0, 1.0),
        spread_deg=115.0,
    )
    # Crisp overhead/back rim light to pop messy white hair silhouette off darkroom/daylight wall
    bk.add_area_light(
        "Studio_RimLight",
        (-0.3, 1.75, 2.75),
        (math.radians(-58.0), 0.0, 0.0),
        bk.theme_light_energy(240.0, theme),
        2.8,
        1.1,
        col=col,
        color=(1.0, 1.0, 1.0),
        spread_deg=80.0,
    )


def render_voxel_hero_frame(
    out_png: str | Path,
    theme: str = "darkroom",
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
    accessory: str = "none",
    expression: str = "neutral",
    pose: str = "presenting",
    engine: str = "eevee",
    samples: int = 24,
    accent_hex: str = "#F25114",
    include_desk: bool = True,
) -> Path:
    """Build and render the Blender 4.5 Voxel White Hair Boy hero frame with inverse-AgX DI grade."""
    _require_bpy()
    if theme not in VALID_THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected {VALID_THEMES}")
    if aspect not in ASPECT_PRESETS:
        raise ValueError(f"Unsupported aspect {aspect!r}; expected {tuple(ASPECT_PRESETS.keys())}")

    def_w, def_h = ASPECT_PRESETS[aspect]
    out_w = int(width) if width else def_w
    out_h = int(height) if height else def_h

    bk.clear_scene()
    scene = bpy.context.scene
    bk.setup_agx_render(scene, width=out_w, height=out_h, fps=30)
    if engine == "cycles":
        bk.configure_cycles_metal(scene, samples=max(16, int(samples)))
    else:
        bk.configure_eevee_next(scene, samples=max(8, int(samples)), resolution_scale="2", gi_bounces=2, motion_blur=False)

    mats = create_character_materials(theme=theme, accent_hex=accent_hex)
    setup_studio_environment_and_lights(mats, theme=theme)

    # Character placed slightly left of center when desk is present so both read cleanly
    char_loc = (-0.30, 0.0, 0.0) if include_desk else (0.0, 0.0, 0.0)
    build_voxel_white_hair_boy(
        mats,
        loc=char_loc,
        rot_z_deg=14.0,
        accessory=accessory,
        expression=expression,
        pose=pose,
    )
    if include_desk:
        build_studio_desk_and_props(mats, theme=theme)

    # Aspect-tailored full-character + desk hero studio framing with generous headroom & floor contact
    if aspect == "16:9":
        cam_pos = (0.12, -4.02, 1.06)
        cam_tgt = (0.10, 0.08, 0.96)
        lens = 38.0
        fstop = 3.6
    elif aspect == "3:4":
        cam_pos = (0.08, -3.55, 1.12)
        cam_tgt = (0.04, 0.08, 0.96)
        lens = 42.0
        fstop = 3.4
    else:  # 9:16
        cam_pos = (0.04, -4.35, 1.14)
        cam_tgt = (0.02, 0.08, 0.96)
        lens = 44.0
        fstop = 3.4

    cam = bk.setup_camera("Hero_Camera", cam_pos, (math.radians(90.0), 0.0, 0.0), lens=lens, focus_distance=2.8, fstop=fstop)
    bk.apply_camera_pose(cam, cam_pos, cam_tgt, roll_rad=0.0, lens=lens, focus_dist=None, fstop=fstop)

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="voxel_blender_raw_"))
    try:
        raw_png = tmp_dir / "frame_00001.png"
        graded_dir = tmp_dir / "graded"
        scene.render.filepath = str(raw_png)
        bpy.ops.render.render(write_still=True)
        if not raw_png.exists():
            raise RuntimeError(f"Blender failed to write render output: {raw_png}")

        bk.grade_frames_dir(tmp_dir, graded_dir, theme=theme, accent_hex=accent_hex, pattern="frame_*.png", workers=1)
        graded_png = graded_dir / "frame_00001.png"
        if not graded_png.exists():
            raise RuntimeError(f"DI grading failed to produce: {graded_png}")
        shutil.copyfile(graded_png, out_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return out_path


def _verify_rendered_png(png_path: Path, expected_w: int, expected_h: int) -> dict[str, object]:
    """Verify via python3/PIL or Blender image API that rendered proof frame is crisp and non-black."""
    py_bin = shutil.which("python3") or "/usr/bin/python3"
    code = (
        "import json, sys; from PIL import Image; import numpy as np; "
        "im = Image.open(sys.argv[1]).convert('RGB'); "
        "arr = np.asarray(im, dtype=np.float32); "
        "luma = 0.2126*arr[...,0] + 0.7152*arr[...,1] + 0.0722*arr[...,2]; "
        "orange = (arr[...,0] > 180) & (arr[...,1] < 130) & (arr[...,2] < 70); "
        "print(json.dumps({'w': im.width, 'h': im.height, 'mean_luma': round(float(luma.mean()), 2), "
        "'std_luma': round(float(luma.std()), 2), 'nonblack_pct': round(float(np.mean(luma > 20.0)*100), 2), "
        "'orange_px': int(np.sum(orange))}))"
    )
    res = subprocess.run([py_bin, "-c", code, str(png_path)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Image verification failed:\n{res.stderr or res.stdout}")
    stats = json.loads(res.stdout.strip())
    assert (stats["w"], stats["h"]) == (expected_w, expected_h), f"Unexpected dimensions: {stats}"
    assert stats["mean_luma"] > 8.0, f"Image too dark: {stats}"
    assert stats["std_luma"] > 12.0, f"Image lacks contrast: {stats}"
    assert stats["nonblack_pct"] > 5.0, f"Image mostly black: {stats}"
    assert stats["orange_px"] > 50, f"Blaze Orange prop card missing/dim: {stats}"
    return stats


def _run_blender_self_test() -> int:
    out_png = Path("/tmp/voxel_blender_selftest.png")
    render_voxel_hero_frame(
        out_png,
        theme="darkroom",
        aspect="16:9",
        width=1280,
        height=720,
        accessory="none",
        expression="neutral",
        pose="presenting",
        engine="eevee",
        samples=20,
        include_desk=True,
    )
    stats = _verify_rendered_png(out_png, 1280, 720)
    print(
        json.dumps(
            {
                "status": "ok",
                "blender_version": bpy.app.version_string,
                "out_png": str(out_png),
                "bytes": out_png.stat().st_size,
                **stats,
            },
            ensure_ascii=False,
        )
    )
    return 0


def _spawn_blender_process(forward_argv: list[str]) -> int:
    blender_bin = bk.BLENDER_BIN
    if not Path(blender_bin).exists():
        raise FileNotFoundError(f"Blender 4.5 binary not found at {blender_bin}")
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python",
        str(Path(__file__).resolve()),
        "--",
        *forward_argv,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    for line in res.stdout.splitlines():
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            print(s)
    if res.returncode != 0:
        sys.stderr.write(res.stdout)
        sys.stderr.write(res.stderr)
    return res.returncode


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        raw_argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    else:
        raw_argv = argv

    if not HAS_BPY:
        return _spawn_blender_process(raw_argv)

    parser = argparse.ArgumentParser(description="Blender 4.5 Flagship Voxel White Hair Boy Studio Renderer.")
    parser.add_argument("--self-test", action="store_true", help="Render 1280x720 proof frame to /tmp/voxel_blender_selftest.png and verify")
    parser.add_argument("--out", default="/tmp/voxel_blender_hero.png", help="Output PNG path")
    parser.add_argument("--theme", default="darkroom", choices=VALID_THEMES)
    parser.add_argument("--aspect", default="16:9", choices=tuple(ASPECT_PRESETS.keys()))
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    parser.add_argument("--accessory", default="none", choices=VALID_ACCESSORIES)
    parser.add_argument("--expression", default="neutral", choices=VALID_EXPRESSIONS)
    parser.add_argument("--pose", default="presenting", choices=VALID_POSES)
    parser.add_argument("--engine", default="eevee", choices=("eevee", "cycles"))
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--accent-hex", default="#F25114")
    parser.add_argument("--no-desk", action="store_true", help="Render character without studio desk & ring light")

    args = parser.parse_args(raw_argv)
    if args.self_test:
        return _run_blender_self_test()

    def_w, def_h = ASPECT_PRESETS[args.aspect]
    exp_w = int(args.width) if args.width else def_w
    exp_h = int(args.height) if args.height else def_h
    out = render_voxel_hero_frame(
        args.out,
        theme=args.theme,
        aspect=args.aspect,
        width=args.width,
        height=args.height,
        accessory=args.accessory,
        expression=args.expression,
        pose=args.pose,
        engine=args.engine,
        samples=args.samples,
        accent_hex=args.accent_hex,
        include_desk=not args.no_desk,
    )
    stats = _verify_rendered_png(out, exp_w, exp_h)
    print(json.dumps({"status": "ok", "out_png": str(out), "bytes": out.stat().st_size, **stats}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

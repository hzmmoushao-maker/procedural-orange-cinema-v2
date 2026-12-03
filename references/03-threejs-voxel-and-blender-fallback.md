# 03 · Dual 3D Engine Strategy: Three.js Voxel & Blender 4.5 Fallback

V2 keeps 3D fast and frictionless by default, while keeping cinema-grade raytraced Blender one switch away.

## Primary 3D Engine: Three.js (`engine3d: "threejs"`)

- **Runtime**: Local `assets/vendor/three.module.min.js` + `engine/voxel_character.js`.
- **When to Use**:
  - Minecraft-style blocky **3D Voxel White Hair Boy** (`ipForm: "voxel_3d"`), with procedural walk/idle/point/jump cycles and held Blaze Orange props.
  - **Seamless `pixel_2d ↔ voxel_3d` & `3D ↔ 2D` Spatial Folding**: `pixel_2d` and `voxel_3d` share identical White Hair Boy visual DNA, and the camera can orbit a 3D stage prop or voxel rig before flattening smoothly (`orbit_fold`) into the `6000×4000` 2.5D tabletop without a jarring hard cut.
  - Fast iteration: renders directly in Chromium/headless WebGL at `60fps` with zero Blender scene-build overhead.

## Flagship Fallback: Blender 4.5 (`engine3d: "blender"`)

- **Runtime**: `scripts/blender_kit.py` + `scripts/voxel_blender.py`.
- **When to Switch**:
  - Whenever Three.js shading isn't rich enough for a hero shot (e.g., physically simulated falling props, true softbox global illumination, glass refraction, or macro shallow-DOF `f/1.8` hero close-ups).
  - Set `"engine3d": "blender"` on the specific beat in `storyboard.json`—no need to convert the entire film.
- **Color & Material Lock**:
  - Uses `blender_kit.py` studio world matching `daylight_paper` or `dark_studio` with **inverse-AgX `#F25114` DI grade** so Blaze Orange never washes out to pastel salmon or neon yellow under AgX tone mapping.
  - Render at `30fps` with native shutter motion blur (`shutter = 0.45`), then composite cleanly into the V2 timeline.

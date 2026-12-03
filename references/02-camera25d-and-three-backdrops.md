# 02 · Virtual 2.5D Optical Camera & Three Studio Worlds

## Ban Static `1.0x` Tripod 2D PPTs

Flat `1.0x` static-frame slideshows kill visual momentum. Every beat runs inside **`engine/camera25d.js`** on a **`6000×4000` world tabletop** with continuous optical depth and physical camera energy:
- **Supported Moves (`cameraMove.type`)**: `push`, `pull`, `pan`, `tilt`, `whip_pan`, `crash_zoom`, `orbit_fold`.
- **Optical Realism**: Real perspective focal length, depth-of-field (`dofAperture`), spring-overshoot settling (`easing: "spring_overshoot"`), and **multi-subframe shutter motion blur** via `scripts/render_25d_stage.py` (`shutterBlur: true`).
- **Responsive Framing**: Author coordinates on the `6000×4000` world canvas; `camera25d.js` adapts safe framing natively across:
  - **`16:9` (`1920×1080`)** — Default widescreen essay canvas
  - **`3:4` (`1080×1440`)** — Vertical feed layout
  - **`9:16` (`1080×1920`)** — Full-height vertical short layout

## Three Switchable Studio Worlds (`resources/palette.tokens.json`)

Signature accent is **Blaze Orange (`#F25114`)** (optional `terracotta #D8481D`). Switch studio worlds naturally per beat based on storytelling mood—**zero rigid percentage quotas** and **zero flat-black `#000000` voids**:

1. **`daylight_paper`** — Warm Studio Macro Paper
   - Background `#EFECE5`, elevated card `#F7F5F0`, subtle grid `rgba(22, 21, 20, 0.06)`, ink `#161514`.
   - Best for: editorial explainers, paper/document breakdowns, `pixel_2d` playful diagrams, crisp daytime clarity.
2. **`dark_studio`** — Warm Charcoal Studio
   - Background `#161514`, elevated surface `#211F1D`, bevel `#2B2825`, ink `#EFECE5`.
   - Best for: high-contrast code/terminal moments, dramatic reveals, glowing Blaze Orange `#F25114` telemetry, `voxel_3d` studio stages.
3. **`video_backdrop`** — Dimmed & Softened Real Product / Keynote Video
   - Real footage running full-bleed behind a warm charcoal scrim (`rgba(22, 21, 20, 0.56)` + `6px` Gaussian blur), keeping foreground cards (`#F7F5F0` or `#211F1D`) and Blaze Orange highlights razor-sharp.
   - Best for: live demos, real-world footage context, grounded transitions.

## Camera Choreography Guidelines

- **Transition vs. Hold**: Use crisp `0.30s–0.55s` whip-pans or crash-zooms between stations, then let the camera breathe (`push` or subtle `orbit_fold` drift) while the IP interacts with the card.
- **Zero Dead Holds**: Avoid freezing both camera and UI for `>= 1.5s`; either the camera is gliding/focusing, the IP is gesturing/handing off a prop, or a verbatim keyword/highlight is animating on beat.

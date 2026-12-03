# 01 · One IP DNA → Four Unified Forms & Physical UI Interaction

## Master IP Anchor (`assets/ip/master/`)

All character appearances derive from **White Hair Boy** (`assets/ip/master/hero_keyart.jpg` & `assets/ip/master/turnaround_sheet.jpg`):
- **Locked 1:1 Identity**: Messy silver-white hair (`#ECEFF4`), deadpan tired icy-blue eyes (`#8BBCE8`), subtle coral blush (`#F4978E`), black hoop earrings (`#161514`), oversized white tee (`#FAFAFA`) with black collar & sleeve trim.
- **Free Variation**: Accessories, held props, micro-expressions, and physical posture adapt freely to each scene's narrative role.

## Four Derived Forms (`assets/ip/`)

Choose the form that best serves the beat—never force a form where it doesn't add clarity or charm:

1. **`2d_interactive` (`assets/ip/2d_actor/`)**
   - HD transparent poses **plus scene-specific bespoke UI-interactive poses** generated from `turnaround_sheet.jpg`, paired with **VO-driven 4-state talking mouth layers (`assets/ip/mouths/mouth_{closed,small,open,wide_o}.png`) and pixel-exact `*_blink.png` closed-eye layers** calibrated in `assets/ip/ip_manifest.json`.
   - **Generation, Keying & Lip-Sync Pipeline**: `垫图 (turnaround_sheet.jpg) → 绿幕生图 → scripts/key_sprite.py 精准抠图 → scripts/build_ip_lipsync_rig.py 标定嘴型锚点与眨眼层`. Extract per-frame VO mouth codes via `scripts/extract_lipsync.py` and render via `createSpeaking2DActor`.
   - **Rule**: Never leave a 2D sprite stiffly standing in a corner ("站桩") or frozen mute while VO speaks.
2. **`pip_badge` (`assets/ip/pip_badge/`)**
   - 8-expression circular voice-reactive corner avatar (`createAvatarBadgePIP`) with **live 4-state talking mouth overlay + jaw squash-stretch + natural ~3.2s blinking (`*_blink.png`) + 4 RMS audio bars**.
   - Use **only when helpful** (e.g., dense multi-window layouts or screencasts where a full actor would occlude UI); **exit cleanly** when full-bleed evidence or 3D takes over.
3. **`pixel_2d` (`engine/pixel_ip_rig.js`)**
   - **Crisp Nearest-Neighbor 2D Pixel-Art White Hair Boy**: Balanced retro-indie chibi pixel proportions with White Hair Boy's messy silver-white hair silhouette, deadpan icy-blue gaze-tracking eyes, natural pixel blinking, coral blush, black stud earrings, **live 4-state talking mouth**, walk/point/hold/reach animations, swappable accessories, and Blaze Orange `#F25114` pixel props.
   - **Visual Continuity & Plane-4 Z-Sandwich**: Shares the exact voxel color/feature grammar with `voxel_3d`, allowing effortless transitions between `pixel_2d` tabletop explanations and `voxel_3d` spatial stages while interacting physically across `Z0–Z3`.
   - **Cohesion Rule**: Keep crisp pixel-grid scaling (`image-rendering: pixelated`) across character, accessories, and held pixel props—never mix blurry anti-aliased raster fragments onto a pixel body.
4. **`voxel_3d` (`assets/ip/voxel_3d/`)**
   - Minecraft-style blocky 3D voxel White Hair Boy (`engine/voxel_character.js` in Three.js with live pixel lip-sync `mouthState` & `blink`, or one-switch upgrade to `scripts/voxel_blender.py` in Blender 4.5 for flagship lighting/physics).

## First-Principles Physical UI Interaction

Do **not** fall back on stock cliché gestures. Invent original, beat-specific physical interactions derived directly from the narration's own verbs, objects, and causal relationships—the IP should act as a physical agent inside the scene, manipulating evidence rather than merely standing beside it.

### Anchor Prop Handoff + 4-Layer Z-Sandwich

Whenever `2d_interactive` or `pixel_2d` physically manipulates a UI element or prop:
1. **Anchor Prop Handoff (`engine/ip_interaction.js`)**: Couple the prop's world-space transform directly to the character's hand/shoulder anchor coordinate during contact (`animatePropHandoff`), then release cleanly with velocity/spring carry-over into its resting tabletop station so prop and limb move as one physical system.
2. **4-Layer Z-Sandwich**:
   - `Z0`: Studio backdrop (`daylight_paper` / `dark_studio` / `video_backdrop`)
   - `Z1`: Rear context, tabletop grid, and background cards/sheets
   - `Z2`: **White Hair Boy** (`2d_interactive` sprite or `pixel_2d` rig)
   - `Z3`: Foreground occluding card edges, Blaze Orange highlights, or foreground hands/props overlapping `Z2`

## Per-Beat Planning Checklist

For every beat in `storyboard.json`, explicitly decide:
1. **Which form fits** (`2d_interactive`, `pixel_2d`, `voxel_3d`, `pip_badge`, or `none`);
2. **What original physical action** connects the IP to the beat's UI/props (`ipInteractionPlan`);
3. **Which bespoke interactive sprites** (if using new `2d_interactive` poses) need generation + `key_sprite.py` keying (`bespokeSpriteSpec`).

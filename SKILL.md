---
name: procedural-orange-cinema-v2
description: >-
  Direct, choreograph, and render 16:9 (1920x1080 default; responsive 3:4 & 9:16) visual
  explainers driven by One IP DNA -> Four Unified Forms (2D interactive actor, voice-reactive
  PiP badge, 2D pixel-art actor, Minecraft-style 3D voxel), Virtual 2.5D Optical Camera on a
  6000x4000 tabletop, Blaze Orange #F25114 across 3 switchable studio worlds (daylight_paper,
  dark_studio, video_backdrop), Playable Pre-Prod Board + 20s Animatic Gate, and strict
  *_draft.mp4 -> audit_render.py --promote-to *_final.mp4 QA.
---

# Procedural Orange Cinema V2

Build deterministic visual essays (`Frame(n) = render(t = n / fps)`) where **one recognizable IP** physically interacts with **2.5D UI, real documents, and 3D stages** under a **living optical camera** — never static `1.0x` tripod PPTs, stiff standing-around sprites ("站桩"), flat-black voids, or rigid percentage quotas.

## Core V2 Constitution (Zero Rigid Quotas)

- **Aspect & Responsive Framing**: Default **`16:9` (`1920×1080` @ `60fps`/`30fps`)**; native responsive adaptation for **`3:4` (`1080×1440`)** and **`9:16` (`1080×1920`)** without breaking layout or interaction design.
- **Signature Accent × 3 Switchable Studio Worlds** ([palette.tokens.json](./resources/palette.tokens.json) & [02](./references/02-camera25d-and-three-backdrops.md)):
  - **Blaze Orange `#F25114`** (`terracotta #D8481D` opt-in) across **`daylight_paper`** (warm macro paper `#EFECE5`), **`dark_studio`** (warm charcoal `#161514`, zero flat-black void), and **`video_backdrop`** (dimmed/softened real product or keynote video). Switch naturally per beat; **zero rigid ratio quotas**.
- **One IP DNA → Four Unified Forms** ([01](./references/01-ip-four-forms-and-interaction.md)):
  - Master anchor in `assets/ip/master/` (`White Hair Boy`: messy silver-white hair, deadpan tired icy-blue eyes, coral blush, black hoop earrings, oversized white tee with black collar/sleeves; face & hair locked `1:1`).
  - **`2d_actor/` (`2d_interactive`)**: Bespoke UI-interactive poses (`垫图 → 绿幕生图 → key_sprite.py`) + **real VO 4-state lip-sync (`mouth_{closed,small,open,wide_o}.png`) & pixel-exact natural blinking (`*_blink.png`)** via `scripts/extract_lipsync.py`, `scripts/build_ip_lipsync_rig.py`, and `createSpeaking2DActor` (never stiff standing-around or frozen silent mouths).
  - **`pip_badge/` (`pip_badge`)**: 8-expression circular voice-reactive corner avatar with **live talking mouth overlay + jaw squash-stretch + natural blinking + 4 audio bars** (only when helpful for dense screencasts; exits cleanly when not needed).
  - **`pixel_2d` (`engine/pixel_ip_rig.js`)**: **Crisp nearest-neighbor 2D Pixel-Art White Hair Boy** with balanced retro-indie chibi pixel proportions, live 4-state talking mouth, natural pixel blinking, gaze tracking, walk/point/hold/reach animations, swappable accessories & Blaze Orange pixel props — visually bridging cleanly into `voxel_3d`.
  - **`voxel_3d/` (`voxel_3d`)**: Minecraft-style blocky 3D voxel White Hair Boy (`engine/voxel_character.js` in Three.js with live pixel lip-sync & blinking, or one-switch upgrade to `scripts/voxel_blender.py` in Blender 4.5).
- **Virtual 2.5D Optical Camera** ([02](./references/02-camera25d-and-three-backdrops.md)): `engine/camera25d.js` on a `6000×4000` world tabletop with real push/pull/pan/tilt/whip-pan/crash-zoom/DOF + multi-subframe shutter blur (`scripts/render_25d_stage.py`) + spring overshoot. **Ban `1.0x` static tripod slideshows.**
- **Dual 3D Engine Strategy** ([03](./references/03-threejs-voxel-and-blender-fallback.md)): Fast Three.js (`assets/vendor/three.module.min.js` + `engine/voxel_character.js`) for stylized 3D & `3D ↔ 2D` spatial folding; Blender 4.5 (`scripts/blender_kit.py` + `scripts/voxel_blender.py` with inverse-AgX `#F25114` grade) on demand for flagship lighting/physics.
- **Real Assets, Drawer & AI Clips** ([05](./references/05-real-assets-drawer-and-ai-clips.md)): Screencast packaging with `<FrostedTheoryDrawer>`, searched doc oblique highlight + EN→ZH morph, and bounded 2–4s **Google Flow / Omni Flash 1.2** clips (expressive drama/natural motion only — **never** exact Chinese text, charts, or code).
- **Clean Audio & Strict QA Promotion** ([06](./references/06-qa-gate-and-audio-master.md)): `-14.0 LUFS`, `-10 to -15 dB` foreground foley synced `0 ± 33ms`, zero broadband room-tone hiss (`sfx_silence_p10_db <= -38 dB`). Always render `*_draft.mp4` and promote via `audit_render.py --promote-to *_final.mp4`.

## Production Workflow (Zero-Bluff Gates)

1. **Stage 0 — Intake & Source Collection**: Confirm aspect (`16:9` default), studio world mix, language, and subtitles (`none` default). Audit user files, proactively search missing primary sources/videos, and align `words.json` via [transcribe_align.py](./scripts/transcribe_align.py).
2. **Stage 1A — Creative Interrogation (STOP)**: Answer the 4 Creative Questions + per-beat IP Interaction & Camera Plan ([04](./references/04-preprod-board-and-animatic.md)). Pause for user sign-off.
3. **Stage 1B — Playable Pre-Prod Board (STOP)**: Author `storyboard.json` ([storyboard.schema.json](./resources/storyboard.schema.json)), run `scripts/build_preprod_board_v2.py` (live playable 2.5D camera previews + 4-column asset/keying/AI-slot matrix), show via `html_render`.
4. **Stage 1C — 20s Low-Res Animatic Gate (STOP)**: Run `scripts/animatic_preview.py` to prove full-film camera vitality and VO rhythm before HD rendering.
5. **Stage 2–4 — Render, Mix & Promote**: Render `*_draft.mp4`, mix clean foley, and run `audit_render.py --promote-to *_final.mp4` (never name an unaudited render `_final.mp4`).

## Reference Map

- [01-ip-four-forms-and-interaction.md](./references/01-ip-four-forms-and-interaction.md) — One IP DNA, 4 derived forms, Anchor Prop Handoff & 4-Layer Z-Sandwich
- [02-camera25d-and-three-backdrops.md](./references/02-camera25d-and-three-backdrops.md) — `6000×4000` 2.5D optical camera, shutter blur & 3 studio worlds
- [03-threejs-voxel-and-blender-fallback.md](./references/03-threejs-voxel-and-blender-fallback.md) — Three.js voxel/folding vs. Blender 4.5 fallback
- [04-preprod-board-and-animatic.md](./references/04-preprod-board-and-animatic.md) — Stage 0–1C interrogation, playable board & animatic gate
- [05-real-assets-drawer-and-ai-clips.md](./references/05-real-assets-drawer-and-ai-clips.md) — Screencast drawer, source docs, video backdrops & Flow/Omni Flash bounds
- [06-qa-gate-and-audio-master.md](./references/06-qa-gate-and-audio-master.md) — `audit_render.py` promotion gate, vitality/stall checks & `-14 LUFS` audio

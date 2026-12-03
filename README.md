# Procedural Orange Cinema V2

V2 is a **creator-first, IP-driven 2.5D/3D visual essay system** built around **White Hair Boy** (one IP DNA across four unified forms), a **Virtual 2.5D Optical Camera** on a `6000×4000` tabletop, **Blaze Orange (`#F25114`)** across three switchable studio worlds (`daylight_paper`, `dark_studio`, `video_backdrop`), and a **zero-bluff pre-production pipeline** (Playable Board → 20s Animatic → Draft → Audited Final).

## Directory Layout

- `SKILL.md` — Core V2 constitution & 4-stage production workflow
- `resources/palette.tokens.json` — Blaze Orange & 3 studio world color tokens, IP anchor hexes, aspect presets, audio guardrails
- `resources/storyboard.schema.json` — V2 blueprint schema (`aspect`, `backdrop`, `ipForm`, `cameraMove`, `ipInteractionPlan`, `bespokeSpriteSpec`, `aiClipSlot`, `engine3d`)
- `references/01-ip-four-forms-and-interaction.md` — Master IP DNA + 4 forms (`2d_interactive`, `pip_badge`, `pixel_2d`, `voxel_3d`) & physical UI interaction
- `references/02-camera25d-and-three-backdrops.md` — `engine/camera25d.js`, shutter blur (`scripts/render_25d_stage.py`) & 3 studio worlds
- `references/03-threejs-voxel-and-blender-fallback.md` — Three.js stylized 3D/voxel & Blender 4.5 inverse-AgX fallback
- `references/04-preprod-board-and-animatic.md` — Stage 0–1C workflow, `build_preprod_board_v2.py` & `animatic_preview.py`
- `references/05-real-assets-drawer-and-ai-clips.md` — `<FrostedTheoryDrawer>`, oblique doc highlight, video backdrop & Google Flow / Omni Flash 1.2 boundaries
- `references/06-qa-gate-and-audio-master.md` — `*_draft.mp4` → `audit_render.py --promote-to *_final.mp4`, stall/vitality gates & `-14 LUFS` clean studio audio
- `assets/ip/master/` — `hero_keyart.jpg` & `turnaround_sheet.jpg` (immutable IP anchor)
- `assets/fonts/` — Bundled typography (`SmileySans.otf`, `DingTalkJinBuTi.ttf`, `Inter.ttf`, `Tinos-*.ttf`, `RobotoSlab.ttf`)
- `assets/vendor/` — Local `three.module.min.js`

## Quick Start

1. Align voiceover timing:
   ```bash
   python3 .agents/skills/procedural-orange-cinema-v2/scripts/transcribe_align.py \
     --audio <vo.wav> --out <project>/data/words.json --language zh --script <script.txt>
   ```
2. Complete **Stage 1A** interrogation & beat-by-beat IP interaction plan, then build **Stage 1B** playable pre-production board:
   ```bash
   python3 .agents/skills/procedural-orange-cinema-v2/scripts/build_preprod_board_v2.py \
     --storyboard <project>/storyboard.json --out <project>/preprod_board.html
   ```
3. Render **Stage 1C** ~20s low-res animatic synced to real VO audio before HD production:
   ```bash
   python3 .agents/skills/procedural-orange-cinema-v2/scripts/animatic_preview.py \
     --storyboard <project>/storyboard.json --audio <vo.wav> --out <project>/animatic_preview.mp4
   ```
4. Render `*_draft.mp4`, then audit and promote to `*_final.mp4`:
   ```bash
   python3 .agents/skills/procedural-orange-cinema-v2/scripts/audit_render.py \
     <project>/render_draft.mp4 --words <project>/data/words.json --promote-to <project>/render_final.mp4
   ```

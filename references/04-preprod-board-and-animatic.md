# 04 · Zero-Bluff Pre-Production Workflow (Stages 0 – 1C)

Never jump straight into HD rendering on guesswork. V2 enforces three lightweight checkpoints so every creative and timing decision is proven before full-resolution rendering.

## Stage 0 — Audit Inputs & Proactive Source Collection

1. Lock **aspect** (`16:9` default, or `3:4` / `9:16`), **studio world mix** (`daylight_paper` / `dark_studio` / `video_backdrop`), **language**, and **subtitles** (`none` default).
2. Inventory user-provided VO, script, screencasts, and screenshots.
3. **Proactively search & collect missing real-world sources**: primary documents, repositories, articles, and reference videos for `video_backdrop` beats.
4. Align word-level timestamps from the real VO:
   ```bash
   python3 .agents/skills/procedural-orange-cinema-v2/scripts/transcribe_align.py \
     --audio <vo.wav> --out <project>/data/words.json --language zh --script <script.txt>
   ```

## Stage 1A — Creative-First 4-Question Interrogation (STOP for Sign-Off)

Before writing any render code, answer the **4 Creative Questions** in `treatment` + pitch a **beat-by-beat IP Interaction & Camera Plan**:
1. **Core Conflict (`coreConflict`)**: What is the emotional hook and central tension of this story?
2. **World & Breathing Plan (`worldPlan`)**: How do `daylight_paper`, `dark_studio`, and `video_backdrop` breathe naturally across acts? (Zero rigid percentage quotas!)
3. **IP Physical Strategy (`ipStrategy`)**: Per beat, which form (`2d_interactive`, `pixel_2d`, `voxel_3d`, `pip_badge`, or `none`) appears, how does it physically touch/manipulate the UI, and which `bespokeSpriteSpec` poses need generation + keying?
4. **Camera & Keyword Thesis (`cameraThesis`)**: How does the `6000×4000` 2.5D optical camera move between stations, and which verbatim `script.txt` keywords hit on vocal stress?

**Pause for user approval before Stage 1B.**

## Stage 1B — Playable Pre-Production Board (`scripts/build_preprod_board_v2.py`)

Write `storyboard.json` matching `resources/storyboard.schema.json`, then generate `preprod_board.html`:
```bash
python3 .agents/skills/procedural-orange-cinema-v2/scripts/build_preprod_board_v2.py \
  --storyboard <project>/storyboard.json --out <project>/preprod_board.html
```
Display inline via `html_render` (or generate `--inline-out` for T3 inline preview). The V2 board provides:
- **Live Playable 2.5D Camera Previews** inside every beat card (scrub/play the actual `cameraMove` trajectory, backdrop polarity, and IP anchor placement right in the browser).
- **4-Column Asset Readiness Matrix**:
  1. ✅ **User Ready** (VO, screencasts, supplied images)
  2. 🌐 **Web Collected** (searched docs, reference `video_backdrop` clips)
  3. ✂️ **Bespoke IP Sprite Keying Queue** (`turnaround_sheet.jpg` → green-screen gen → `key_sprite.py`)
  4. 🎬 **3D Voxel & AI Clip Slots** (Three.js/Blender voxel beats + bounded 2–4s Google Flow / Omni Flash 1.2 slots)

## Stage 1C — ~20s Low-Res Animatic Proof (`scripts/animatic_preview.py`)

Once the board is approved, render a fast low-res animatic MP4 synced to the **real VO audio**:
```bash
python3 .agents/skills/procedural-orange-cinema-v2/scripts/animatic_preview.py \
  --storyboard <project>/storyboard.json --audio <vo.wav> --out <project>/animatic_preview.mp4
```
Use this ~20s full-film rhythm proof to verify camera pacing, beat cuts, and IP entrances against the real voiceover **before** committing to HD rendering.

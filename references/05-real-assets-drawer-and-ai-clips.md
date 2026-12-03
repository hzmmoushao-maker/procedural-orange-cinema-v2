# 05 · Real Assets, Frosted Theory Drawer & AI Short Drama Clips

## Screencast & Demo Packaging (`<FrostedTheoryDrawer>`)

Raw full-screen screencasts lose viewer attention during wait times or dense UI steps. Package real footage using `scripts/editorial_kit.py` + `engine/ip_interaction.js`:
- **Spotlight & Speed-Ramp**: Dim surrounding chrome, spotlight `spotlightRect` `[x, y, w, h]`, and speed-ramp dead loading waits.
- **`<FrostedTheoryDrawer>`**: Slide in a translucent frosted-glass side/bottom drawer (`rgba(22, 21, 20, 0.78)` + `18px` backdrop blur) to explain the underlying principle *while* the real UI keeps running underneath.
- **Optional `pip_badge`**: Use the 8-expression voice-reactive corner avatar during long screencasts if helpful; exit cleanly as soon as the UI needs full width.

## Searched Source Documents (Oblique Highlight + EN→ZH Morph)

When citing primary papers, documentation, or source screenshots (`sourceAsset`):
- Place the real document on the `6000×4000` tabletop at a slight oblique 2.5D tilt (never a flat `1.0x` screenshot).
- Sweep a Blaze Orange multiply highlight (`rgba(242, 81, 20, 0.26)` on `daylight_paper` / `0.34` on `dark_studio`) across the exact cited line.
- For foreign-language sources in Chinese videos, trigger an in-place **EN→ZH morph** (`translateZh`) synchronized to the VO beat.

## Full-Bleed `video_backdrop`

Use `backdrop: "video_backdrop"` to run real footage full-bleed behind a warm charcoal scrim (`rgba(22, 21, 20, 0.56)` + `6px` blur). Foreground cards, `pixel_2d` actions, and `#F25114` typography stay crisp and readable over living motion.

## AI Short Drama Clips (Google Flow / Omni Flash 1.2)

AI video generation (`aiClipSlot`) is a **surgical spice**, bounded strictly to **2–4s clips**:
- **Allowed**: Expressive emotional drama, natural-motion B-roll (atmospheric physical metaphors, live-action gestures, cinematic lighting reactions), or optional green-screen IP motion keyed into the 2.5D stage.
- **HARD BAN**: Never use AI video generators for exact Chinese text, data charts, UI mockups, or code blocks—always render those deterministically in code/SVG/HTML.

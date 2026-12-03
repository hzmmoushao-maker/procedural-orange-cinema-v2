# 01 · One IP DNA → Four Unified Forms & Physical UI Interaction

## Master IP Anchor (`assets/ip/master/`)

All character appearances derive from **White Hair Boy** (`assets/ip/master/hero_keyart.jpg` & `assets/ip/master/turnaround_sheet.jpg`):
- **Locked 1:1 Identity**: Messy silver-white hair (`#ECEFF4`), deadpan tired icy-blue eyes (`#8BBCE8`), subtle coral blush (`#F4978E`), black hoop earrings (`#161514`), oversized white tee (`#FAFAFA`) with black collar & sleeve trim.
- **Free Variation**: Accessories, held props, micro-expressions, and physical posture adapt freely to each scene's narrative role.

## Four Derived Forms (`assets/ip/`)

Choose the form that best serves the beat—never force a form where it doesn't add clarity or charm:

1. **`2d_actor/` (`ipForm: "2d_interactive"`)**
   - HD transparent poses **plus scene-specific bespoke UI-interactive poses** generated from `turnaround_sheet.jpg`.
   - **Generation & Keying Pipeline**: `垫图 (turnaround_sheet.jpg) → 绿幕生图 → scripts/key_sprite.py 精准抠图` (clean alpha edges, zero green spill).
   - **Rule**: Never leave a 2D sprite stiffly standing in a corner ("站桩"). If a 2D character is on screen, it must physically interact with the 2.5D UI or props.
2. **`pip_badge/` (`ipForm: "pip_badge"`)**
   - 8-expression circular voice-reactive corner avatar.
   - Use **only when helpful** (e.g., long screencasts or dense multi-window layouts where a full actor would block UI); **exit cleanly** when full-bleed evidence or 3D takes over.
3. **`head_hand/` (`ipForm: "head_hand"`)**
   - Minimal big-head (same White Hair Boy head) + code-driven sketchy elastic arms/hands (`engine/head_hand_rig.js`).
   - Ideal for fast, playful, zero-cost physical interaction with cards, equations, sliders, and screenshots (陈与小金 style).
4. **`voxel_3d/` (`ipForm: "voxel_3d"`)**
   - Minecraft-style blocky 3D voxel White Hair Boy (`engine/voxel_character.js` in Three.js, with one-switch upgrade to `scripts/voxel_blender.py` in Blender 4.5 for flagship lighting/physics).

## Physical UI Interaction Grammar (Illustrative, Never Rigid!)

The examples below are **illustrative techniques, NOT cookie-cutter templates**—invent whatever physical gesture fits the beat:
- *Holding a Blaze Orange card and flicking it onto the tabletop*
- *Peeking over the top edge of a browser window or code block*
- *Pulling a webpage tab or dragging a spotlight mask across a paper*
- *Leaning against a floating metric card as the 2.5D camera pushes past*

### Anchor Prop Handoff + 4-Layer Z-Sandwich

When a `2d_interactive` sprite touches UI:
1. **Anchor Prop Handoff**: Align the sprite's hand/shoulder anchor coordinate directly to the UI element's world-space edge (`engine/ip_interaction.js`) so the prop moves *with* the hand, not independently.
2. **4-Layer Z-Sandwich**:
   - `Z0`: Studio backdrop (`daylight_paper` / `dark_studio` / `video_backdrop`)
   - `Z1`: Rear UI / background cards / document sheet
   - `Z2`: **White Hair Boy** (`2d_actor` or `head_hand` rig)
   - `Z3`: Foreground overlapping card edge, Blaze Orange highlight, or prop

## Per-Beat Planning Checklist

For every beat in `storyboard.json`, explicitly decide:
1. **Where 2D fits** (vs. `head_hand`, `voxel_3d`, `pip_badge`, or `none`);
2. **How the IP physically interacts with UI/props** (`ipInteractionPlan`);
3. **Which bespoke interactive sprites** need generation + `key_sprite.py` keying (`bespokeSpriteSpec`).

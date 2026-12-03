# 06 · QA Gate & Clean Studio Audio Master

## Strict Draft → Audited Final Promotion Rule

**NEVER** name an unaudited render `*_final.mp4`. Every render must first be written as `*_draft.mp4` and promoted **only** by `scripts/audit_render.py`:

```bash
python3 .agents/skills/procedural-orange-cinema-v2/scripts/audit_render.py \
  <project>/render_draft.mp4 \
  --words <project>/data/words.json \
  --aspect 16:9 \
  --promote-to <project>/render_final.mp4
```

If any check fails, `audit_render.py` blocks promotion and prints the exact failing metrics and timestamps.

## Mandatory Visual & Motion Checks

1. **`static_stall_events` (Full, Non-Truncated)**:
   - Reports every window where frame-to-frame motion stalls for `>= 1.5s`.
   - `static_stall_count` must equal **`0`**.
2. **`camera_vitality` (Tripod Check)**:
   - Verifies that beats do not degenerate into static `1.0x` tripod PPT slideshows; confirms active optical camera motion or physical IP/UI actuation across the timeline.
3. **Color & Accent Integrity**:
   - Confirms Blaze Orange `#F25114` presence and studio world contrast (zero ungraded flat-black `#000000` void or clipped neon orange).

## Clean Studio Audio Master

- **Integrated Loudness**: **`-14.0 LUFS`** (`<= -1.0 dBTP` true peak, `normalize=0` when muxing pre-mastered stems).
- **Audible Foreground Foley**: Sync tactile `earshot` foley hits (`0 ± 33ms` to visual impacts and `cameraMove` whip-pans) at **`-10 to -15 dB`** peaks beside `-20 dB` VO.
- **Zero Broadband Room-Tone Hiss**:
  - **HARD BAN** on loud static broadband `room_tone` hiss beds.
  - `sfx_silence_p10_db` must be **`<= -38 dB`** — clean studio silence between crisp, intentional foley hits.

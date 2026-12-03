/**
 * procedural-orange-cinema-v2 — Primary Form 3: Crisp 2D Pixel-Art White Hair Boy Rig
 *
 * High-craft 32-bit indie pixel-art character ("像素风白发少年") sharing the exact retro-modern DNA
 * of Form 4 (Three.js Minecraft Voxel White Hair Boy) and the master hero_keyart.jpg:
 *   - Balanced retro chibi-human proportions (~32x46 logical sprite pixels, ~38% head / 34% torso / 28% legs)
 *   - Crisp 1px dark sepia-brown pixel outline (#1E1715) + 2-tone pixel shading (zero gradients, zero blur)
 *   - Messy silver-white pixel hair (#F2F2EE / #D7D8D6 / #B4B6B8) with middle-part bangs & wild tufts
 *   - Heavy-lidded tired icy-blue pixel eyes (#7BB3E4 / #3A648E) + 1px catchlight + under-eye bags
 *   - Coral pixel blush bar (#E98377 / #F1A298) + 2x2 jet-black stud earrings (#1A1816)
 *   - Oversized white ringer tee (#FAFAFA / #E2E0DC) with black collar & sleeves + charcoal pants + brown shoes
 *   - Live 4-state pixel talking mouth ('closed' | 'small' | 'open' | 'wide_o') + 10 pixel expressions
 *   - Natural blink cycle + 1px pupil gaze tracking + 4-frame walk cycle + articulated pixel IK arms
 *   - Swappable accessories ('none' | 'headphones' | 'glasses' | 'hoodie') + 10 Blaze Orange #F25114 pixel props
 *   - Full 4-plane Z-Sandwich Plane-4 foreground arm/prop projection (setForegroundContainer)
 */

export const PIXEL_PALETTE = {
  OUTLINE: '#1E1715',
  HAIR_LIGHT: '#F2F2EE',
  HAIR_MID: '#D7D8D6',
  HAIR_DARK: '#B4B6B8',
  SKIN: '#F5DFD6',
  SKIN_SHADE: '#E4C3B6',
  EAR_INNER: '#C99B8E',
  EYE_SCLERA: '#FAF9F7',
  EYE_BLUE: '#7BB3E4',
  EYE_BLUE_DARK: '#3A648E',
  EYE_PUPIL: '#1E1715',
  EYE_GLINT: '#FFFFFF',
  EYE_BAG: '#C89E9A',
  EYELID_CLOSED: '#EBD0C3',
  BROW: '#8F8278',
  BROW_DARK: '#6E6158',
  BLUSH: '#E98377',
  BLUSH_SOFT: '#F1A298',
  BLUSH_HATCH: '#C65A4E',
  MOUTH_DARK: '#6D2729',
  MOUTH_TONGUE: '#E48680',
  TEETH: '#FAF6F2',
  EARRING: '#1A1816',
  TEE_WHITE: '#FAFAFA',
  TEE_SHADE: '#E2E0DC',
  TEE_DEEP: '#CCC9C3',
  SLEEVE_BLACK: '#1C1A19',
  SLEEVE_HILITE: '#312E2C',
  PANTS: '#323236',
  PANTS_DARK: '#222226',
  PANTS_HILITE: '#47474E',
  SHOE: '#583E32',
  SHOE_HILITE: '#755546',
  SHOE_SOLE: '#34231C',
  BLAZE: '#F25114',
  BLAZE_HILITE: '#FF7D47',
  BLAZE_DARK: '#B83809',
  WOOD: '#F2DEC4',
  WOOD_SHADE: '#D9BC98',
  ERASER: '#E8A298',
  METAL: '#E5E0D6',
  METAL_SHADE: '#B6B0A6',
  GLASS_TINT: 'rgba(195, 232, 252, 0.36)',
  HOODIE: '#303035',
  HOODIE_DARK: '#212125',
  HOODIE_HILITE: '#46464E',
  GOLD: '#F6B84E',
  GOLD_DARK: '#C98A28',
};

const P = PIXEL_PALETTE;
let pixelRigUid = 0;

// Logical pixel scale at scale=1.0: 46 logical pixels tall * 4.4 = 202.4 world units
const BASE_PX_UNIT = 4.4;
const CHAR_ANCHOR_X = 22;
const CHAR_ANCHOR_Y = 48;

/* -------------------------------------------------------------------------- */
/*  Crisp Sparse-Integer Pixel Grid & RLE SVG Emitter                         */
/* -------------------------------------------------------------------------- */

class PixelGrid {
  constructor() {
    this.cells = new Map();
    this.minX = Infinity;
    this.maxX = -Infinity;
    this.minY = Infinity;
    this.maxY = -Infinity;
  }

  _key(x, y) {
    return `${x},${y}`;
  }

  set(x, y, color) {
    if (!color) return;
    const ix = Math.round(x);
    const iy = Math.round(y);
    this.cells.set(this._key(ix, iy), { x: ix, y: iy, color });
    if (ix < this.minX) this.minX = ix;
    if (ix > this.maxX) this.maxX = ix;
    if (iy < this.minY) this.minY = iy;
    if (iy > this.maxY) this.maxY = iy;
  }

  get(x, y) {
    return this.cells.get(this._key(Math.round(x), Math.round(y)))?.color ?? null;
  }

  has(x, y) {
    return this.cells.has(this._key(Math.round(x), Math.round(y)));
  }

  del(x, y) {
    this.cells.delete(this._key(Math.round(x), Math.round(y)));
  }

  rect(x, y, w, h, color) {
    const ix = Math.round(x);
    const iy = Math.round(y);
    const iw = Math.round(w);
    const ih = Math.round(h);
    for (let dy = 0; dy < ih; dy++) {
      for (let dx = 0; dx < iw; dx++) {
        this.set(ix + dx, iy + dy, color);
      }
    }
  }

  hline(x1, x2, y, color) {
    const a = Math.min(Math.round(x1), Math.round(x2));
    const b = Math.max(Math.round(x1), Math.round(x2));
    const iy = Math.round(y);
    for (let x = a; x <= b; x++) this.set(x, iy, color);
  }

  vline(x, y1, y2, color) {
    const a = Math.min(Math.round(y1), Math.round(y2));
    const b = Math.max(Math.round(y1), Math.round(y2));
    const ix = Math.round(x);
    for (let y = a; y <= b; y++) this.set(ix, y, color);
  }

  line(x0, y0, x1, y1, color) {
    let ix0 = Math.round(x0);
    let iy0 = Math.round(y0);
    const ix1 = Math.round(x1);
    const iy1 = Math.round(y1);
    const dx = Math.abs(ix1 - ix0);
    const dy = Math.abs(iy1 - iy0);
    const sx = ix0 < ix1 ? 1 : -1;
    const sy = iy0 < iy1 ? 1 : -1;
    let err = dx - dy;
    while (true) {
      this.set(ix0, iy0, color);
      if (ix0 === ix1 && iy0 === iy1) break;
      const e2 = 2 * err;
      if (e2 > -dy) {
        err -= dy;
        ix0 += sx;
      }
      if (e2 < dx) {
        err += dx;
        iy0 += sy;
      }
    }
  }

  thickLine(x0, y0, x1, y1, color, thickness = 2) {
    let ix0 = Math.round(x0);
    let iy0 = Math.round(y0);
    const ix1 = Math.round(x1);
    const iy1 = Math.round(y1);
    const dx = Math.abs(ix1 - ix0);
    const dy = Math.abs(iy1 - iy0);
    const sx = ix0 < ix1 ? 1 : -1;
    const sy = iy0 < iy1 ? 1 : -1;
    let err = dx - dy;
    const drawBrush = (cx, cy) => {
      if (thickness <= 1) {
        this.set(cx, cy, color);
      } else if (thickness === 2) {
        this.set(cx, cy, color);
        this.set(cx + 1, cy, color);
        this.set(cx, cy + 1, color);
        this.set(cx + 1, cy + 1, color);
      } else {
        this.rect(cx - 1, cy - 1, 3, 3, color);
      }
    };
    while (true) {
      drawBrush(ix0, iy0);
      if (ix0 === ix1 && iy0 === iy1) break;
      const e2 = 2 * err;
      if (e2 > -dy) {
        err -= dy;
        ix0 += sx;
      }
      if (e2 < dx) {
        err += dx;
        iy0 += sy;
      }
    }
  }

  /**
   * Stamp a 4-neighbor 1px outline around all currently filled pixels
   * (excluding any coordinates in `skipFn(x, y)`).
   */
  applyOutline(outlineColor = P.OUTLINE, skipFn = null) {
    if (this.cells.size === 0) return;
    const toAdd = [];
    const dirs = [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
    ];
    for (const cell of this.cells.values()) {
      if (skipFn && skipFn(cell.x, cell.y, cell.color)) continue;
      for (const [dx, dy] of dirs) {
        const nx = cell.x + dx;
        const ny = cell.y + dy;
        if (!this.has(nx, ny)) {
          toAdd.push([nx, ny]);
        }
      }
    }
    for (const [nx, ny] of toAdd) {
      this.set(nx, ny, outlineColor);
    }
  }

  /**
   * Merge horizontal same-color runs into crisp `<rect>` elements.
   * Uses a tiny overlap (`+0.03`) inside `shape-rendering="crispEdges"` only on
   * solid opaque fills so CSS 3D perspective never shows subpixel hairline seams.
   */
  toSVGRects(originX, originY, pxSize, { flipX = false, anchorX = CHAR_ANCHOR_X, opacityMap = null } = {}) {
    if (this.cells.size === 0) return '';
    const rows = new Map();
    for (const cell of this.cells.values()) {
      const gx = flipX ? anchorX * 2 - 1 - cell.x : cell.x;
      let row = rows.get(cell.y);
      if (!row) {
        row = [];
        rows.set(cell.y, row);
      }
      row.push({ x: gx, color: cell.color });
    }

    const sortedYs = Array.from(rows.keys()).sort((a, b) => a - b);
    const rects = [];
    const pad = 0.025; // prevents 3D CSS transform subpixel seams without blurring pixel edges

    for (const y of sortedYs) {
      const row = rows.get(y).sort((a, b) => a.x - b.x);
      let i = 0;
      while (i < row.length) {
        const startX = row[i].x;
        const color = row[i].color;
        let endX = startX;
        while (i + 1 < row.length && row[i + 1].x === endX + 1 && row[i + 1].color === color) {
          i++;
          endX = row[i].x;
        }
        const rx = originX + startX * pxSize;
        const ry = originY + y * pxSize;
        const rw = (endX - startX + 1) * pxSize + pad;
        const rh = pxSize + pad;
        const opAttr = opacityMap && opacityMap[color] !== undefined ? ` opacity="${opacityMap[color]}"` : '';
        rects.push(
          `<rect x="${rx.toFixed(2)}" y="${ry.toFixed(2)}" width="${rw.toFixed(2)}" height="${rh.toFixed(2)}" fill="${color}"${opAttr}/>`,
        );
        i++;
      }
    }

    return rects.join('');
  }
}

/* -------------------------------------------------------------------------- */
/*  Mouth, Eyes, Hair, Body & Accessories Pixel Painters                      */
/* -------------------------------------------------------------------------- */

function resolveMouthState(mouthState, rms, idlePhase) {
  if (mouthState && mouthState !== 'auto') return mouthState;
  if (typeof rms === 'number' && rms > 0.05) {
    const syllable = rms * (0.64 + 0.36 * Math.sin((idlePhase || 0) * 19.0));
    if (syllable < 0.12) return 'closed';
    if (syllable < 0.28) return 'small';
    if (syllable < 0.56) return 'open';
    return 'wide_o';
  }
  return 'closed';
}

function paintPixelHead(g, expression = 'deadpan', opts = {}) {
  const headY = opts.headOffsetY ?? 0;
  const mouthState = resolveMouthState(opts.mouthState, opts.rms, opts.idlePhase);
  const blink = Boolean(opts.blink) || expression === 'yawning';
  const gazeX = opts.gazeOffset?.[0] ?? 0;
  const hat = opts.hat ?? opts.accessory ?? 'none';

  // Gaze shift clamped to [-1, 0, +1] logical pixel
  const irisShift = gazeX > 0.55 ? 1 : gazeX < -0.55 ? -1 : 0;

  // 1. Back nape messy silver-white hair tufts behind ears/chin
  g.rect(11, 14 + headY, 3, 4, P.HAIR_DARK);
  g.set(10, 16 + headY, P.HAIR_DARK);
  g.rect(12, 18 + headY, 3, 2, P.HAIR_DARK);
  g.set(13, 20 + headY, P.HAIR_MID);

  g.rect(30, 14 + headY, 3, 4, P.HAIR_DARK);
  g.set(33, 16 + headY, P.HAIR_DARK);
  g.rect(29, 18 + headY, 3, 2, P.HAIR_DARK);
  g.set(30, 20 + headY, P.HAIR_MID);

  // 2. Ears (symmetric at x=12..13 and x=30..31)
  g.rect(12, 12 + headY, 2, 4, P.SKIN);
  g.set(13, 13 + headY, P.EAR_INNER);
  g.set(13, 14 + headY, P.SKIN_SHADE);

  g.rect(30, 12 + headY, 2, 4, P.SKIN);
  g.set(30, 13 + headY, P.EAR_INNER);
  g.set(30, 14 + headY, P.SKIN_SHADE);

  // 3. Face base (16px wide x=14..29, gently tapered jaw)
  g.rect(14, 7 + headY, 16, 11, P.SKIN);
  g.rect(15, 18 + headY, 14, 1, P.SKIN);
  g.rect(16, 19 + headY, 12, 1, P.SKIN_SHADE);
  // Subtle cheek/jaw shadow
  g.set(14, 17 + headY, P.SKIN_SHADE);
  g.set(29, 17 + headY, P.SKIN_SHADE);
  g.set(15, 18 + headY, P.SKIN_SHADE);
  g.set(28, 18 + headY, P.SKIN_SHADE);

  // 4. Jet-black 2x2 pixel stud earrings under ears
  g.rect(11, 15 + headY, 2, 2, P.EARRING);
  g.rect(31, 15 + headY, 2, 2, P.EARRING);

  // 5. Coral pixel blush bar across nose bridge & cheeks
  if (expression === 'embarrassed') {
    g.rect(14, 14 + headY, 16, 2, P.BLUSH);
    g.rect(15, 16 + headY, 4, 1, P.BLUSH_SOFT);
    g.rect(25, 16 + headY, 4, 1, P.BLUSH_SOFT);
    g.rect(15, 15 + headY, 3, 1, P.BLUSH_HATCH);
    g.rect(26, 15 + headY, 3, 1, P.BLUSH_HATCH);
  } else {
    g.rect(14, 14 + headY, 2, 1, P.BLUSH_SOFT);
    g.rect(28, 14 + headY, 2, 1, P.BLUSH_SOFT);
    g.rect(14, 15 + headY, 16, 1, P.BLUSH);
    g.rect(15, 16 + headY, 3, 1, P.BLUSH_SOFT);
    g.rect(26, 16 + headY, 3, 1, P.BLUSH_SOFT);
    // Crisp signature blush hatch accents
    g.set(16, 15 + headY, P.BLUSH_HATCH);
    g.set(27, 15 + headY, P.BLUSH_HATCH);
  }

  // 6. Eyebrows (taupe #8F8278)
  if (expression === 'surprised') {
    g.hline(16, 19, 8 + headY, P.BROW);
    g.hline(24, 27, 8 + headY, P.BROW);
  } else if (expression === 'skeptical') {
    g.hline(16, 19, 8 + headY, P.BROW);
    g.hline(24, 27, 10 + headY, P.BROW);
  } else if (expression === 'annoyed') {
    g.hline(16, 17, 9 + headY, P.BROW);
    g.hline(18, 19, 10 + headY, P.BROW_DARK);
    g.hline(24, 25, 10 + headY, P.BROW_DARK);
    g.hline(26, 27, 9 + headY, P.BROW);
  } else if (expression === 'embarrassed' || expression === 'yawning') {
    g.hline(16, 17, 10 + headY, P.BROW);
    g.hline(18, 19, 9 + headY, P.BROW);
    g.hline(24, 25, 9 + headY, P.BROW);
    g.hline(26, 27, 10 + headY, P.BROW);
  } else {
    g.hline(16, 19, 9 + headY, P.BROW);
    g.hline(24, 27, 9 + headY, P.BROW);
  }

  // 7. Heavy-lidded tired icy-blue pixel eyes (or blink / surprised)
  const paintEye = (eyeLeftX, isLeft) => {
    if (blink) {
      g.rect(eyeLeftX, 11 + headY, 4, 2, P.EYELID_CLOSED);
      g.hline(eyeLeftX, eyeLeftX + 3, 13 + headY, P.OUTLINE);
      g.hline(eyeLeftX, eyeLeftX + 3, 14 + headY, P.EYE_BAG);
      return;
    }

    if (expression === 'surprised') {
      // Wide-open tall eyes
      g.hline(eyeLeftX, eyeLeftX + 3, 10 + headY, P.OUTLINE);
      g.rect(eyeLeftX, 11 + headY, 4, 3, P.EYE_SCLERA);
      const ix = Math.max(eyeLeftX, Math.min(eyeLeftX + 2, eyeLeftX + 1 + irisShift));
      g.rect(ix, 11 + headY, 2, 3, P.EYE_BLUE);
      g.hline(ix, ix + 1, 11 + headY, P.EYE_BLUE_DARK);
      g.set(ix + 1, 12 + headY, P.EYE_PUPIL);
      g.set(ix, 11 + headY, P.EYE_GLINT);
      return;
    }

    const lidRow = expression === 'drowsy' ? 12 : 11;
    // Flat heavy upper lid (extends 1px outward for deadpan character!)
    const lidStart = isLeft ? eyeLeftX - 1 : eyeLeftX;
    const lidEnd = isLeft ? eyeLeftX + 3 : eyeLeftX + 4;
    g.hline(lidStart, lidEnd, lidRow + headY, P.OUTLINE);

    if (expression === 'drowsy') {
      g.hline(eyeLeftX, eyeLeftX + 3, 11 + headY, P.EYELID_CLOSED);
      g.hline(eyeLeftX, eyeLeftX + 3, 13 + headY, P.EYE_SCLERA);
      const ix = Math.max(eyeLeftX, Math.min(eyeLeftX + 2, eyeLeftX + 1 + irisShift));
      g.set(ix, 13 + headY, P.EYE_BLUE);
      g.set(ix + 1, 13 + headY, P.EYE_PUPIL);
    } else {
      g.rect(eyeLeftX, 12 + headY, 4, 2, P.EYE_SCLERA);
      const ix = Math.max(eyeLeftX, Math.min(eyeLeftX + 2, eyeLeftX + 1 + irisShift));
      // 2x2 icy-blue iris with dark top shade, pupil, and 1px white catchlight
      g.set(ix, 12 + headY, P.EYE_GLINT);
      g.set(ix + 1, 12 + headY, P.EYE_BLUE_DARK);
      g.set(ix, 13 + headY, P.EYE_BLUE);
      g.set(ix + 1, 13 + headY, P.EYE_PUPIL);
    }
    // Tired dark under-eye ring
    g.hline(eyeLeftX, eyeLeftX + 3, 14 + headY, P.EYE_BAG);
  };

  paintEye(16, true);
  paintEye(24, false);

  // 8. Live 4-state pixel mouth (x=20..23, y=16..18)
  if (mouthState === 'small') {
    g.rect(21, 17 + headY, 2, 1, P.MOUTH_DARK);
    g.set(21, 18 + headY, P.MOUTH_TONGUE);
    g.set(22, 18 + headY, P.MOUTH_DARK);
  } else if (mouthState === 'open') {
    g.hline(20, 23, 16 + headY, P.MOUTH_DARK);
    g.hline(21, 22, 16 + headY, P.TEETH);
    g.rect(20, 17 + headY, 4, 1, P.MOUTH_DARK);
    g.hline(21, 22, 18 + headY, P.MOUTH_TONGUE);
  } else if (mouthState === 'wide_o') {
    // Clean rounded pixel O (no chunky black box!)
    g.hline(21, 22, 16 + headY, P.MOUTH_DARK);
    g.rect(20, 17 + headY, 4, 1, P.MOUTH_DARK);
    g.hline(21, 22, 17 + headY, '#4A181A');
    g.hline(21, 22, 18 + headY, P.MOUTH_TONGUE);
  } else {
    // Closed mouth varies with expression
    if (expression === 'surprised') {
      g.rect(21, 17 + headY, 2, 2, P.MOUTH_DARK);
      g.set(21, 18 + headY, P.MOUTH_TONGUE);
    } else if (expression === 'yawning') {
      g.hline(21, 22, 16 + headY, P.MOUTH_DARK);
      g.rect(20, 17 + headY, 4, 2, P.MOUTH_DARK);
      g.hline(21, 22, 18 + headY, P.MOUTH_TONGUE);
    } else if (expression === 'smirk' || expression === 'faint_smile') {
      g.hline(20, 22, 17 + headY, P.OUTLINE);
      g.set(23, 16 + headY, P.OUTLINE);
    } else if (expression === 'skeptical') {
      g.hline(20, 22, 17 + headY, P.OUTLINE);
      g.set(23, 16 + headY, P.OUTLINE);
    } else if (expression === 'annoyed') {
      g.set(20, 17 + headY, P.OUTLINE);
      g.set(21, 16 + headY, P.OUTLINE);
      g.set(22, 17 + headY, P.OUTLINE);
      g.set(23, 16 + headY, P.OUTLINE);
    } else if (expression === 'embarrassed') {
      g.set(20, 17 + headY, P.OUTLINE);
      g.hline(21, 22, 18 + headY, P.OUTLINE);
      g.set(23, 17 + headY, P.OUTLINE);
    } else {
      // Classic deadpan flat pixel line
      g.hline(20, 23, 17 + headY, P.OUTLINE);
    }
  }

  // 9. Messy Silver-White Pixel Hair Crown + Wild Side Tufts + Middle-Part Bangs
  //    Crafted for high-craft retro-modern pixel readability (Celeste / Voxel twin)
  // Crown base
  g.rect(13, 4 + headY, 18, 4, P.HAIR_LIGHT);
  g.rect(15, 3 + headY, 14, 1, P.HAIR_LIGHT);
  // Wild asymmetric top hair spikes (preserving center part notch at x=21..22)
  g.rect(16, 2 + headY, 3, 1, P.HAIR_LIGHT);
  g.set(17, 1 + headY, P.HAIR_LIGHT);
  g.rect(24, 2 + headY, 4, 1, P.HAIR_LIGHT);
  g.set(26, 1 + headY, P.HAIR_LIGHT);
  g.set(13, 3 + headY, P.HAIR_MID);
  g.set(30, 3 + headY, P.HAIR_MID);
  // Center part shadow line
  g.set(21, 3 + headY, P.HAIR_MID);
  g.set(22, 4 + headY, P.HAIR_MID);
  g.set(21, 5 + headY, P.HAIR_MID);

  // Side wild tufts (flaring left & right organically)
  g.rect(10, 5 + headY, 3, 3, P.HAIR_LIGHT);
  g.set(9, 6 + headY, P.HAIR_LIGHT);
  g.rect(10, 8 + headY, 4, 3, P.HAIR_MID);
  g.set(9, 9 + headY, P.HAIR_MID);
  g.rect(11, 11 + headY, 3, 1, P.HAIR_DARK);

  g.rect(31, 5 + headY, 3, 3, P.HAIR_LIGHT);
  g.set(34, 6 + headY, P.HAIR_LIGHT);
  g.rect(30, 8 + headY, 4, 3, P.HAIR_MID);
  g.set(34, 9 + headY, P.HAIR_MID);
  g.rect(30, 11 + headY, 3, 1, P.HAIR_DARK);

  // Temple framing curls hugging face edges
  g.rect(14, 7 + headY, 2, 3, P.HAIR_LIGHT);
  g.set(14, 10 + headY, P.HAIR_MID);
  g.rect(28, 7 + headY, 2, 3, P.HAIR_LIGHT);
  g.set(29, 10 + headY, P.HAIR_MID);

  // Authentic middle-part bangs dipping between eyebrows (x=20 & x=23, subtle asymmetry)
  g.set(19, 8 + headY, P.HAIR_LIGHT);
  g.set(20, 8 + headY, P.HAIR_LIGHT);
  g.set(20, 9 + headY, P.HAIR_LIGHT);
  g.set(20, 10 + headY, P.HAIR_MID);
  g.set(20, 11 + headY, P.HAIR_DARK); // gentle tip between brows

  g.set(23, 8 + headY, P.HAIR_LIGHT);
  g.set(24, 8 + headY, P.HAIR_LIGHT);
  g.set(23, 9 + headY, P.HAIR_LIGHT);
  g.set(23, 10 + headY, P.HAIR_MID);

  // Subtle 2-tone hair crown shading
  g.hline(14, 18, 7 + headY, P.HAIR_MID);
  g.hline(25, 29, 7 + headY, P.HAIR_MID);
  g.set(12, 7 + headY, P.HAIR_MID);
  g.set(31, 7 + headY, P.HAIR_MID);

  // 10. Headgear / Glasses
  if (hat === 'headphones') {
    // Matte black headband arcing cleanly over crown + Blaze Orange #F25114 earcups
    g.hline(14, 29, 1 + headY, P.SLEEVE_BLACK);
    g.hline(16, 27, 0 + headY, P.SLEEVE_HILITE);
    g.vline(12, 2 + headY, 8 + headY, P.SLEEVE_BLACK);
    g.vline(13, 2 + headY, 4 + headY, P.SLEEVE_BLACK);
    g.vline(31, 2 + headY, 8 + headY, P.SLEEVE_BLACK);
    g.vline(30, 2 + headY, 4 + headY, P.SLEEVE_BLACK);

    // Left earcup
    g.rect(9, 9 + headY, 4, 7, P.SLEEVE_BLACK);
    g.rect(10, 11 + headY, 2, 3, P.BLAZE);
    g.set(10, 11 + headY, P.BLAZE_HILITE);

    // Right earcup
    g.rect(31, 9 + headY, 4, 7, P.SLEEVE_BLACK);
    g.rect(32, 11 + headY, 2, 3, P.BLAZE);
    g.set(32, 11 + headY, P.BLAZE_HILITE);
  } else if (hat === 'glasses') {
    // Crisp 1px wireframe spectacles around eyes
    g.hline(15, 20, 10 + headY, P.OUTLINE);
    g.hline(15, 20, 14 + headY, P.OUTLINE);
    g.vline(15, 11 + headY, 13 + headY, P.OUTLINE);
    g.vline(20, 11 + headY, 13 + headY, P.OUTLINE);

    g.hline(23, 28, 10 + headY, P.OUTLINE);
    g.hline(23, 28, 14 + headY, P.OUTLINE);
    g.vline(23, 11 + headY, 13 + headY, P.OUTLINE);
    g.vline(28, 11 + headY, 13 + headY, P.OUTLINE);

    g.hline(21, 22, 11 + headY, P.OUTLINE); // nose bridge
    g.set(14, 11 + headY, P.OUTLINE);
    g.set(29, 11 + headY, P.OUTLINE);
    // 1px specular glint on lenses
    g.set(16, 11 + headY, P.EYE_GLINT);
    g.set(24, 11 + headY, P.EYE_GLINT);
  } else if (hat === 'beret') {
    g.rect(15, 0 + headY, 13, 3, P.SLEEVE_BLACK);
    g.rect(17, -1 + headY, 9, 1, P.SLEEVE_HILITE);
    g.hline(16, 27, 3 + headY, P.BLAZE);
    g.set(21, -2 + headY, P.BLAZE);
  } else if (hat === 'top_hat') {
    g.rect(17, -5 + headY, 10, 7, P.SLEEVE_BLACK);
    g.hline(17, 26, 1 + headY, P.BLAZE);
    g.hline(14, 29, 2 + headY, P.OUTLINE);
  }
}

function paintPixelBodyAndLegs(g, opts = {}) {
  const bobY = opts.bodyOffsetY ?? 0;
  const walkFrame = opts.walkFrame ?? -1; // -1 = idle, 0..3 = 4-frame walk cycle
  const hat = opts.hat ?? opts.accessory ?? 'none';
  const isHoodie = hat === 'hoodie';

  // 1. Neck (y=21, x=20..23)
  g.rect(20, 21 + bobY, 4, 1, P.SKIN_SHADE);

  // 2. Oversized White Ringer T-Shirt (or Dark Charcoal Hoodie with Blaze Orange zipper)
  if (isHoodie) {
    // Cozy charcoal hoodie torso + hood collar + Blaze Orange center zipper
    g.rect(15, 22 + bobY, 14, 9, P.HOODIE);
    g.rect(14, 31 + bobY, 16, 4, P.HOODIE);
    g.rect(15, 22 + bobY, 2, 12, P.HOODIE_HILITE);
    g.rect(27, 22 + bobY, 2, 12, P.HOODIE_DARK);
    g.hline(14, 29, 34 + bobY, P.HOODIE_DARK);
    // Hood collar rim
    g.rect(17, 21 + bobY, 3, 2, P.HOODIE_DARK);
    g.rect(24, 21 + bobY, 3, 2, P.HOODIE_DARK);
    g.hline(19, 24, 23 + bobY, P.HOODIE_DARK);
    // Blaze Orange center zipper + pocket
    g.vline(21, 24 + bobY, 34 + bobY, P.BLAZE);
    g.vline(22, 24 + bobY, 34 + bobY, P.BLAZE_DARK);
    g.rect(16, 29 + bobY, 4, 4, P.HOODIE_DARK);
    g.rect(24, 29 + bobY, 4, 4, P.HOODIE_DARK);
    // Hoodie sleeves
    g.rect(11, 23 + bobY, 4, 7, P.HOODIE);
    g.rect(11, 23 + bobY, 2, 3, P.HOODIE_HILITE);
    g.hline(11, 14, 29 + bobY, P.HOODIE_DARK);
    g.rect(29, 23 + bobY, 4, 7, P.HOODIE);
    g.rect(31, 23 + bobY, 2, 3, P.HOODIE_HILITE);
    g.hline(29, 32, 29 + bobY, P.HOODIE_DARK);
  } else {
    // Iconic White Ringer T-Shirt + Jet-Black Collar + Jet-Black Short Sleeves
    g.rect(15, 22 + bobY, 14, 8, P.TEE_WHITE);
    g.rect(14, 30 + bobY, 16, 5, P.TEE_WHITE);
    // Crisp 2-tone fabric fold shading along edges & hem
    g.rect(15, 24 + bobY, 1, 10, P.TEE_SHADE);
    g.rect(27, 24 + bobY, 2, 10, P.TEE_SHADE);
    g.hline(14, 29, 33 + bobY, P.TEE_SHADE);
    g.hline(14, 29, 34 + bobY, P.TEE_DEEP);
    // Clean subtle vertical side-drape shading
    g.vline(14, 31 + bobY, 33 + bobY, P.TEE_SHADE);
    g.vline(28, 30 + bobY, 33 + bobY, P.TEE_SHADE);

    // Jet-black ringer collar
    g.rect(18, 21 + bobY, 2, 2, P.SLEEVE_BLACK);
    g.rect(24, 21 + bobY, 2, 2, P.SLEEVE_BLACK);
    g.hline(19, 24, 22 + bobY, P.SLEEVE_BLACK);
    g.hline(20, 23, 23 + bobY, P.SLEEVE_BLACK);

    // Jet-black short sleeves
    g.rect(11, 23 + bobY, 4, 6, P.SLEEVE_BLACK);
    g.rect(12, 23 + bobY, 2, 2, P.SLEEVE_HILITE);
    g.rect(29, 23 + bobY, 4, 6, P.SLEEVE_BLACK);
    g.rect(30, 23 + bobY, 2, 2, P.SLEEVE_HILITE);
  }

  // 3. Loose Dark Charcoal Pants + Brown Pixel Shoes (idle vs 4-frame walk cycle)
  // Waist/hips block
  g.rect(15, 35 + bobY, 14, 3, P.PANTS);
  g.hline(15, 28, 35 + bobY, P.PANTS_DARK); // waistband line
  g.vline(21, 36 + bobY, 37 + bobY, P.PANTS_DARK); // fly crease

  if (walkFrame < 0) {
    // Relaxed standing pose (legs slightly apart, 2px center gap)
    // Left leg (x=15..20)
    g.rect(15, 38 + bobY, 6, 7, P.PANTS);
    g.rect(16, 39 + bobY, 2, 4, P.PANTS_HILITE);
    g.vline(20, 38 + bobY, 44 + bobY, P.PANTS_DARK);
    // Right leg (x=23..28)
    g.rect(23, 38 + bobY, 6, 7, P.PANTS);
    g.rect(25, 39 + bobY, 2, 4, P.PANTS_HILITE);
    g.vline(23, 38 + bobY, 44 + bobY, P.PANTS_DARK);

    // Brown pixel shoes
    g.rect(14, 45, 6, 2, P.SHOE);
    g.rect(15, 45, 2, 1, P.SHOE_HILITE);
    g.hline(14, 19, 47, P.SHOE_SOLE);

    g.rect(24, 45, 6, 2, P.SHOE);
    g.rect(27, 45, 2, 1, P.SHOE_HILITE);
    g.hline(24, 29, 47, P.SHOE_SOLE);
  } else {
    // Authentic 4-frame indie pixel walk cycle:
    // 0: Left forward / Right back | 1: Right passing lifted | 2: Right forward / Left back | 3: Left passing lifted
    const f = ((walkFrame % 4) + 4) % 4;
    let lDx = 0;
    let lLift = 0;
    let rDx = 0;
    let rLift = 0;
    if (f === 0) {
      lDx = -2;
      lLift = 1;
      rDx = 2;
      rLift = 0;
    } else if (f === 1) {
      lDx = 0;
      lLift = 0;
      rDx = 0;
      rLift = 2;
    } else if (f === 2) {
      lDx = 2;
      lLift = 0;
      rDx = -2;
      rLift = 1;
    } else {
      lDx = 0;
      lLift = 2;
      rDx = 0;
      rLift = 0;
    }

    // Left pant leg + shoe
    g.rect(15 + lDx, 38 + bobY, 6, Math.max(4, 7 - lLift), P.PANTS);
    g.rect(16 + lDx, 39 + bobY, 2, 3, P.PANTS_HILITE);
    g.rect(14 + lDx, 45 - lLift, 6, 2, P.SHOE);
    g.rect(15 + lDx, 45 - lLift, 2, 1, P.SHOE_HILITE);
    g.hline(14 + lDx, 19 + lDx, 47 - lLift, P.SHOE_SOLE);

    // Right pant leg + shoe
    g.rect(23 + rDx, 38 + bobY, 6, Math.max(4, 7 - rLift), P.PANTS);
    g.rect(25 + rDx, 39 + bobY, 2, 3, P.PANTS_HILITE);
    g.rect(24 + rDx, 45 - rLift, 6, 2, P.SHOE);
    g.rect(27 + rDx, 45 - rLift, 2, 1, P.SHOE_HILITE);
    g.hline(24 + rDx, 29 + rDx, 47 - rLift, P.SHOE_SOLE);
  }
}

/* -------------------------------------------------------------------------- */
/*  Stepped Pixel Arm IK & Hand + Crisp Pixel Props                           */
/* -------------------------------------------------------------------------- */

/**
 * Compute natural 2-bone pixel reach coordinates in world space.
 * Compatible with `solveElasticArmIK` return shape (`{ shoulder, elbow, ctrl, target, clampedTarget, dist, tangentAngleDeg }`).
 */
export function solvePixelReachArm(shoulder, target, maxNaturalReach = 74, sideSign = 1, scale = 1) {
  const dx = target[0] - shoulder[0];
  const dy = target[1] - shoulder[1];
  const dist = Math.hypot(dx, dy);
  const safeDist = Math.max(1e-3, dist);
  const ux = dx / safeDist;
  const uy = dy / safeDist;

  // Clamp wrist position so pixel arms stay naturally proportioned (no rubber-noodle stretching!)
  const reachLimit = Math.max(20 * scale, maxNaturalReach);
  const clampedDist = Math.min(dist, reachLimit);
  const clampedTarget = [shoulder[0] + ux * clampedDist, shoulder[1] + uy * clampedDist];

  let nx = -uy * sideSign;
  let ny = ux * sideSign;
  if (ny < 0.25 && Math.abs(ux) > 0.35) {
    nx = sideSign * 0.24;
    ny = 0.95;
  }

  const slack = Math.max(0, reachLimit * reachLimit - clampedDist * clampedDist);
  const bend =
    clampedDist < reachLimit
      ? Math.max(6 * scale, Math.min(26 * scale, 0.36 * Math.sqrt(slack)))
      : 4 * scale;

  const mid = [(shoulder[0] + clampedTarget[0]) * 0.5, (shoulder[1] + clampedTarget[1]) * 0.5];
  const elbow = [mid[0] + nx * bend, mid[1] + ny * bend];
  const tangentAngleDeg = (Math.atan2(target[1] - elbow[1], target[0] - elbow[0]) * 180) / Math.PI;

  return {
    shoulder,
    elbow,
    ctrl: elbow,
    target: clampedTarget,
    rawTarget: target,
    clampedTarget,
    dist,
    tangentAngleDeg,
  };
}

function paintPixelHand(g, hx, hy, mode = 'open', sideSign = 1) {
  const cx = Math.round(hx);
  const cy = Math.round(hy);
  if (mode === 'point') {
    g.rect(cx - 1, cy - 1, 3, 3, P.SKIN);
    g.set(cx + sideSign * 2, cy, P.SKIN);
    g.set(cx, cy + 1, P.SKIN_SHADE);
  } else if (mode === 'grip' || mode === 'fist') {
    g.rect(cx - 1, cy - 1, 3, 3, P.SKIN);
    g.set(cx + sideSign, cy, P.SKIN_SHADE);
  } else if (mode === 'wave') {
    g.rect(cx - 1, cy - 2, 3, 3, P.SKIN);
    g.set(cx - 2, cy - 2, P.SKIN);
    g.set(cx + 2, cy - 1, P.SKIN);
    g.set(cx, cy + 1, P.SKIN_SHADE);
  } else {
    g.rect(cx - 1, cy - 1, 3, 3, P.SKIN);
    g.set(cx, cy + 1, P.SKIN_SHADE);
  }
}

/**
 * Paint a crisp Blaze Orange #F25114 pixel-art prop directly onto the PixelGrid
 * (so prop + hand share the exact same logical pixel scale and 1px #1E1715 outline!).
 */
function paintPixelProp(g, hx, hy, prop, aimAngleDeg = 0, sideSign = 1) {
  if (!prop || prop === 'none') return null;
  const cx = Math.round(hx);
  const cy = Math.round(hy);
  let skipOutline = null;

  if (prop === 'pencil') {
    // Sleek crisp Blaze Orange pixel pencil angled smartly from grip
    const dir = sideSign >= 0 ? 1 : -1;
    // Eraser at back
    g.set(cx - dir * 2, cy + 2, P.ERASER);
    g.set(cx - dir * 2, cy + 1, P.ERASER);
    // Shaft (1px Blaze Orange + 1px highlight on upper edge)
    for (let k = -1; k <= 5; k++) {
      g.set(cx + dir * k, cy - k, P.BLAZE);
      g.set(cx + dir * k, cy - k - 1, P.BLAZE_HILITE);
    }
    // Wood cone + graphite tip
    g.set(cx + dir * 6, cy - 6, P.WOOD);
    g.set(cx + dir * 6, cy - 7, P.WOOD);
    g.set(cx + dir * 7, cy - 7, P.OUTLINE);
  } else if (prop === 'pointer') {
    // Sleek silver-ivory pointer wand extending along aim direction with glowing Blaze Orange tip
    const rad = (aimAngleDeg * Math.PI) / 180;
    const ux = Math.cos(rad);
    const uy = Math.sin(rad);
    const len = 14;
    const tipX = Math.round(cx + ux * len);
    const tipY = Math.round(cy + uy * len);
    // Metallic ivory shaft
    g.line(cx, cy, tipX, tipY, P.METAL);
    // Orange grip handle near hand
    g.line(cx, cy, Math.round(cx + ux * 3), Math.round(cy + uy * 3), P.BLAZE);
    // Glowing Blaze Orange 2x2 pixel tip
    g.rect(tipX, tipY - 1, 2, 2, P.BLAZE);
    g.set(tipX, tipY - 1, P.BLAZE_HILITE);
  } else if (prop === 'card') {
    // Crisp white + Blaze Orange header UI card held out in hand
    const x0 = cx + (sideSign >= 0 ? 1 : -10);
    const y0 = cy - 8;
    g.rect(x0, y0, 10, 8, P.TEE_WHITE);
    g.rect(x0, y0, 10, 2, P.BLAZE);
    g.hline(x0 + 1, x0 + 7, y0 + 4, P.OUTLINE);
    g.hline(x0 + 1, x0 + 5, y0 + 6, P.HAIR_DARK);
  } else if (prop === 'magnifier') {
    // Blaze Orange pixel handle + dark pixel rim + TRUE HOLLOW transparent glass lens
    const lx = cx + sideSign * 2;
    const ly = cy - 7;
    // Handle
    g.rect(cx, cy - 2, 2, 5, P.BLAZE);
    g.set(cx + 1, cy - 2, P.BLAZE_DARK);
    // Hollow octagonal-pixel lens rim
    g.hline(lx - 2, lx + 2, ly - 4, P.SLEEVE_BLACK);
    g.hline(lx - 2, lx + 2, ly + 2, P.SLEEVE_BLACK);
    g.vline(lx - 3, ly - 3, ly + 1, P.SLEEVE_BLACK);
    g.vline(lx + 3, ly - 3, ly + 1, P.SLEEVE_BLACK);
    // Diagonal 1px specular glass glint (center stays completely transparent!)
    g.set(lx - 2, ly - 3, P.EYE_GLINT);
    g.set(lx - 1, ly - 2, P.EYE_GLINT);
    skipOutline = new Set();
    for (let gy = ly - 3; gy <= ly + 1; gy++) {
      for (let gx = lx - 2; gx <= lx + 2; gx++) {
        skipOutline.add(`${gx},${gy}`);
      }
    }
  } else if (prop === 'coffee') {
    // Matte black pixel coffee cup with Blaze Orange sleeve + white lid + tiny steam
    const kx = cx + (sideSign >= 0 ? 0 : -4);
    const ky = cy - 4;
    g.rect(kx, ky, 5, 6, P.SLEEVE_BLACK);
    g.rect(kx, ky + 2, 5, 2, P.BLAZE);
    g.set(kx + 1, ky + 2, P.BLAZE_HILITE);
    g.hline(kx - 1, kx + 5, ky - 1, P.TEE_WHITE); // cup lid
    g.set(kx + 1, ky - 3, P.HAIR_MID); // steam pixel
    g.set(kx + 3, ky - 4, P.HAIR_LIGHT);
  } else if (prop === 'tablet') {
    // Dark slate pixel tablet with Blaze Orange chart bars
    const tx = cx + (sideSign >= 0 ? 0 : -8);
    const ty = cy - 7;
    g.rect(tx, ty, 9, 7, P.PANTS_DARK);
    g.rect(tx + 1, ty + 1, 7, 5, P.PANTS);
    g.vline(tx + 2, ty + 4, ty + 5, P.EYE_BLUE);
    g.vline(tx + 4, ty + 3, ty + 5, P.BLAZE);
    g.vline(tx + 6, ty + 2, ty + 5, P.BLAZE_HILITE);
  } else if (prop === 'flag') {
    // Pole + fluttering Blaze Orange pixel pennant
    g.vline(cx, cy - 15, cy + 2, P.METAL);
    g.rect(cx + 1, cy - 15, 7, 4, P.BLAZE);
    g.rect(cx + 8, cy - 14, 2, 2, P.BLAZE_HILITE);
    g.hline(cx + 1, cx + 6, cy - 12, P.BLAZE_DARK);
    g.set(cx, cy - 16, P.BLAZE);
  } else if (prop === 'umbrella') {
    // Wide Blaze Orange pixel umbrella canopy raised cleanly above shoulder + curved J-handle
    const ux = cx + sideSign * 1;
    const uy = cy - 19;
    // Shaft + J-handle
    g.vline(ux, uy - 1, cy + 3, P.METAL_SHADE);
    g.set(ux - 1, cy + 3, P.OUTLINE);
    g.set(ux - 2, cy + 2, P.OUTLINE);
    // Wide curved canopy (13px wide)
    g.hline(ux - 2, ux + 2, uy, P.BLAZE_HILITE);
    g.hline(ux - 4, ux + 4, uy + 1, P.BLAZE);
    g.hline(ux - 2, ux + 1, uy + 1, P.BLAZE_HILITE);
    g.hline(ux - 6, ux + 6, uy + 2, P.BLAZE);
    g.hline(ux - 6, ux + 6, uy + 3, P.BLAZE_DARK);
    // Scalloped bottom rib tips
    g.set(ux - 5, uy + 4, P.BLAZE_DARK);
    g.set(ux, uy + 4, P.BLAZE_DARK);
    g.set(ux + 5, uy + 4, P.BLAZE_DARK);
    // Top ferrule tip
    g.set(ux, uy - 1, P.SLEEVE_BLACK);
    g.set(ux, uy - 2, P.SLEEVE_BLACK);
  } else if (prop === 'paintbrush') {
    const dir = sideSign >= 0 ? 1 : -1;
    for (let k = -1; k <= 4; k++) {
      g.set(cx + dir * k, cy - k, P.SHOE_HILITE);
    }
    g.set(cx + dir * 5, cy - 5, P.METAL);
    g.rect(cx + dir * 6, cy - 7, 2, 2, P.BLAZE);
    g.set(cx + dir * 8, cy - 8, P.BLAZE_HILITE);
  } else if (prop === 'medal') {
    g.rect(cx - 1, cy - 2, 3, 2, P.BLAZE);
    g.rect(cx - 2, cy, 5, 4, P.GOLD);
    g.rect(cx - 1, cy + 1, 3, 2, P.BLAZE);
    g.set(cx, cy + 1, P.TEE_WHITE);
  }

  return skipOutline;
}

/* -------------------------------------------------------------------------- */
/*  Standalone Pixel-Art Portrait SVG Helper (`buildPixelWhiteHairBoyHeadSVG`)*/
/* -------------------------------------------------------------------------- */

/**
 * Crisp `shape-rendering="crispEdges"` pixel-art White Hair Boy portrait helper
 * fitting inside `viewBox="-82 -86 164 156"` (used by `createAvatarBadgePIP` SVG fallback
 * and `buildWhiteHairBoyHeadSVG` shim).
 * Accepts either `(expression, opts)` or `(expression, filterId, opts)`.
 */
export function buildPixelWhiteHairBoyHeadSVG(expression = 'deadpan', filterIdOrOpts = '', maybeOpts = {}) {
  let filterId = '';
  let opts = maybeOpts || {};
  if (filterIdOrOpts && typeof filterIdOrOpts === 'object') {
    opts = filterIdOrOpts;
  } else if (typeof filterIdOrOpts === 'string') {
    filterId = filterIdOrOpts;
  }

  const mouthState = resolveMouthState(opts.mouthState, opts.rms, opts.idlePhase);
  const blink = Boolean(opts.blink);
  const gazeOffset = opts.gazeOffset ?? [0, 0];
  const hat = opts.hat ?? opts.accessory ?? 'none';
  const includeCollar = opts.includeCollar !== false;
  const fAttr = filterId ? `filter="url(#${filterId})"` : '';

  const g = new PixelGrid();
  paintPixelHead(g, expression, {
    headOffsetY: 0,
    mouthState,
    blink,
    gazeOffset,
    hat,
  });

  if (includeCollar) {
    // Neat pixel shoulders & ringer collar filling the bottom of the portrait circle
    g.rect(20, 21, 4, 1, P.SKIN_SHADE);
    g.rect(14, 22, 16, 6, P.TEE_WHITE);
    g.rect(15, 23, 1, 5, P.TEE_SHADE);
    g.rect(28, 23, 1, 5, P.TEE_SHADE);
    g.rect(18, 21, 2, 2, P.SLEEVE_BLACK);
    g.rect(24, 21, 2, 2, P.SLEEVE_BLACK);
    g.hline(19, 24, 22, P.SLEEVE_BLACK);
    g.hline(20, 23, 23, P.SLEEVE_BLACK);
    g.rect(11, 23, 3, 5, P.SLEEVE_BLACK);
    g.rect(30, 23, 3, 5, P.SLEEVE_BLACK);
  }

  g.applyOutline(P.OUTLINE);

  // Map logical pixel portrait (x=9..34, y=0..27 -> 26x28) into viewBox="-82 -86 164 156"
  const px = 5.4;
  const ox = -CHAR_ANCHOR_X * px;
  const oy = -14.0 * px;

  return `<g ${fAttr} shape-rendering="crispEdges">${g.toSVGRects(ox, oy, px)}</g>`;
}

/* -------------------------------------------------------------------------- */
/*  Main Articulated 2D Pixel-Art White Hair Boy Actor Factory                */
/* -------------------------------------------------------------------------- */

/**
 * Create a Crisp 2D Pixel-Art White Hair Boy actor inside `container`.
 * Supports full 4-plane Z-Sandwich foreground hand/prop projection (`setForegroundContainer`),
 * 10 facial expressions, live 4-state talking mouth, blinking, gaze tracking, 4-frame walk cycle,
 * swappable accessories (`headphones | glasses | hoodie`), and 10 Blaze Orange `#F25114` pixel props.
 */
export function createPixelActor(container, opts = {}) {
  const uid = ++pixelRigUid;
  const worldW = opts.worldWidth ?? 6000;
  const worldH = opts.worldHeight ?? 4000;

  const svgNS = 'http://www.w3.org/2000/svg';
  const rootSvg = document.createElementNS(svgNS, 'svg');
  rootSvg.setAttribute('viewBox', `0 0 ${worldW} ${worldH}`);
  rootSvg.setAttribute('width', String(worldW));
  rootSvg.setAttribute('height', String(worldH));
  Object.assign(rootSvg.style, {
    position: 'absolute',
    left: '0',
    top: '0',
    width: `${worldW}px`,
    height: `${worldH}px`,
    overflow: 'visible',
    pointerEvents: 'none',
    imageRendering: 'pixelated',
  });

  rootSvg.innerHTML = `<g class="pixel-actor-body-layer" shape-rendering="crispEdges"></g>`;
  container.appendChild(rootSvg);
  const bodyLayer = rootSvg.querySelector('.pixel-actor-body-layer');

  let foregroundSvg = null;
  let foregroundLayer = null;

  function setForegroundContainer(fgEl) {
    if (foregroundSvg && foregroundSvg.parentElement) {
      foregroundSvg.remove();
    }
    foregroundSvg = null;
    foregroundLayer = null;
    if (!fgEl) return;

    foregroundSvg = document.createElementNS(svgNS, 'svg');
    foregroundSvg.setAttribute('viewBox', `0 0 ${worldW} ${worldH}`);
    foregroundSvg.setAttribute('width', String(worldW));
    foregroundSvg.setAttribute('height', String(worldH));
    Object.assign(foregroundSvg.style, {
      position: 'absolute',
      left: '0',
      top: '0',
      width: `${worldW}px`,
      height: `${worldH}px`,
      overflow: 'visible',
      pointerEvents: 'none',
      imageRendering: 'pixelated',
      // Keep Plane 4 strictly in front of Plane 3 (+28px) with minimal parallax drift from body (z=0)
      transform: 'translate3d(0px, 0px, -32px)',
    });
    foregroundSvg.innerHTML = `
      <defs>
        <filter id="poc-px-hand-drop-${uid}" x="-35%" y="-35%" width="170%" height="170%">
          <feDropShadow dx="3" dy="7" stdDeviation="4" flood-color="#14110E" flood-opacity="0.28"/>
        </filter>
      </defs>
      <g class="pixel-actor-fg-layer" shape-rendering="crispEdges" filter="url(#poc-px-hand-drop-${uid})"></g>
    `;
    fgEl.appendChild(foregroundSvg);
    foregroundLayer = foregroundSvg.querySelector('.pixel-actor-fg-layer');
  }

  if (opts.foregroundContainer) {
    setForegroundContainer(opts.foregroundContainer);
  }

  let lastHands = { left: [0, 0], right: [0, 0] };
  let lastPose = null;

  function setPose(pose = {}) {
    lastPose = pose;
    const x = pose.x ?? opts.x ?? 3000;
    const y = pose.y ?? opts.y ?? 2000;
    const s = pose.scale ?? opts.scale ?? 1.0;
    const px = BASE_PX_UNIT * s;
    const headTiltDeg = pose.headTiltDeg ?? 0;
    const expression = pose.expression ?? opts.expression ?? 'deadpan';
    const actionPose = pose.pose ?? opts.pose ?? 'idle';
    const walkPhase = pose.walkPhase ?? (actionPose === 'walk' ? 0.5 : 0);
    const idlePhase = pose.idlePhase ?? 0;
    const faceDir = pose.faceDir ?? 1;
    const prop = pose.prop ?? opts.prop ?? 'none';
    const propSide = pose.propSide ?? 'right';
    const fgSide = pose.foregroundHandSide ?? (foregroundLayer ? 'right' : 'none');
    const hat = pose.hat ?? pose.accessory ?? opts.hat ?? opts.accessory ?? 'none';

    // Natural ~3.2s periodic blink
    const cycle = ((idlePhase % 3.2) + 3.2) % 3.2;
    const blink =
      pose.blink !== undefined
        ? Boolean(pose.blink)
        : idlePhase > 0 && cycle > 3.04 && cycle < 3.18;

    // Crisp 1-pixel breathing bob or 4-frame walk bounce
    const isWalking = actionPose === 'walk' || walkPhase !== 0;
    let walkFrame = -1;
    let bodyBobPx = 0;
    let headBobPx = 0;
    if (isWalking) {
      walkFrame = Math.floor(Math.abs(walkPhase) * 2.2) % 4;
      bodyBobPx = walkFrame === 1 || walkFrame === 3 ? -1 : 0;
      headBobPx = bodyBobPx;
    } else {
      // Subtle half-second 1px breathing bob
      const breath = Math.sin(idlePhase * Math.PI * 1.3);
      bodyBobPx = breath > 0.55 ? -1 : 0;
      headBobPx = breath > 0.40 ? -1 : 0;
    }

    // World origin of logical pixel grid (0, 0)
    const originX = x - CHAR_ANCHOR_X * px;
    const originY = y - CHAR_ANCHOR_Y * px;

    // Shoulder world coordinates (matching sleeve cuff pixels x=12 / x=31, y=26)
    const leftShoulderWorld = [
      x + (12.5 - CHAR_ANCHOR_X) * px * faceDir,
      originY + (26 + bodyBobPx) * px,
    ];
    const rightShoulderWorld = [
      x + (31.5 - CHAR_ANCHOR_X) * px * faceDir,
      originY + (26 + bodyBobPx) * px,
    ];

    // Default logical pixel hand positions for named poses
    const walkArmSwing = walkFrame === 0 ? 2 : walkFrame === 2 ? -2 : 0;
    let defLeftPx = [12, 33 + bodyBobPx - walkArmSwing];
    let defRightPx = [31, 33 + bodyBobPx + walkArmSwing];

    if (actionPose === 'think') {
      defRightPx = [25, 21 + headBobPx];
    } else if (actionPose === 'wave' || actionPose === 'celebrate') {
      defRightPx = [35, 16 + headBobPx];
    } else if (actionPose === 'hold_card' || actionPose === 'present') {
      defRightPx = [35, 29 + bodyBobPx];
    } else if (actionPose === 'point' || actionPose === 'reach') {
      defRightPx = [37, 25 + bodyBobPx];
    } else if (prop !== 'none' && !pose.rightHandTarget && propSide === 'right') {
      defRightPx = [34, 30 + bodyBobPx];
    } else if (prop !== 'none' && !pose.leftHandTarget && propSide === 'left') {
      defLeftPx = [9, 30 + bodyBobPx];
    }

    const pxToWorld = (pt) => [
      x + (pt[0] + 0.5 - CHAR_ANCHOR_X) * px * faceDir,
      originY + (pt[1] + 0.5) * px,
    ];

    const worldToScreenPx = (wpt) => [
      Math.round((wpt[0] - x) / px + CHAR_ANCHOR_X - 0.5),
      Math.round((wpt[1] - originY) / px - 0.5),
    ];

    const leftTargetWorld = pose.leftHandTarget ?? pxToWorld(defLeftPx);
    const rightTargetWorld = pose.rightHandTarget ?? pxToWorld(defRightPx);

    const maxReachWorld = 14.5 * px;
    const leftArmIK = solvePixelReachArm(leftShoulderWorld, leftTargetWorld, maxReachWorld, -1 * faceDir, s);
    const rightArmIK = solvePixelReachArm(rightShoulderWorld, rightTargetWorld, maxReachWorld, 1 * faceDir, s);

    lastHands = {
      left: [...leftArmIK.clampedTarget],
      right: [...rightArmIK.clampedTarget],
    };

    // Eye gaze tracking toward pointing/reaching hand or explicit gazeTarget
    let gazeOffset = [0, 0];
    let lookTarget = pose.gazeTarget ?? null;
    if (!lookTarget) {
      const rDist = Math.hypot(rightTargetWorld[0] - rightShoulderWorld[0], rightTargetWorld[1] - rightShoulderWorld[1]);
      const lDist = Math.hypot(leftTargetWorld[0] - leftShoulderWorld[0], leftTargetWorld[1] - leftShoulderWorld[1]);
      if (rDist > 11 * px && rDist >= lDist) lookTarget = rightTargetWorld;
      else if (lDist > 11 * px) lookTarget = leftTargetWorld;
    }
    if (lookTarget) {
      const gxRaw = lookTarget[0] - x;
      const gyRaw = lookTarget[1] - (originY + 13 * px);
      const gLen = Math.hypot(gxRaw, gyRaw) || 1;
      gazeOffset = [(gxRaw / gLen) * faceDir, gyRaw / gLen];
    }

    // 1. Build Main Body + Head Pixel Grid
    const bodyGrid = new PixelGrid();
    paintPixelBodyAndLegs(bodyGrid, { bodyOffsetY: bodyBobPx, walkFrame, hat });
    bodyGrid.applyOutline(P.OUTLINE);

    // Head painted on separate PixelGrid so optional headTiltDeg stays crisp around neck pivot
    const headGrid = new PixelGrid();
    paintPixelHead(headGrid, expression, {
      headOffsetY: headBobPx,
      mouthState: pose.mouthState,
      rms: pose.rms,
      idlePhase,
      blink,
      gazeOffset,
      hat,
    });
    headGrid.applyOutline(P.OUTLINE);

    // 2. Build Left & Right Articulated Pixel Arms (+ Pixel Props)
    const leftHandMode = pose.leftHandMode ?? (prop !== 'none' && propSide === 'left' ? 'grip' : 'open');
    const rightHandMode =
      pose.rightHandMode ??
      (prop !== 'none' && propSide === 'right'
        ? 'grip'
        : actionPose === 'point' || actionPose === 'reach'
          ? 'point'
          : actionPose === 'wave' || actionPose === 'celebrate'
            ? 'wave'
            : 'open');

    const leftProp = propSide === 'left' ? prop : 'none';
    const rightProp = propSide === 'right' ? prop : 'none';

    const leftInFg = Boolean(foregroundLayer && (fgSide === 'left' || fgSide === 'both'));
    const rightInFg = Boolean(foregroundLayer && (fgSide === 'right' || fgSide === 'both'));

    const buildArmLayerMarkup = (armIK, shoulderScreenX, shoulderY, handMode, armProp, sideSign, skipSleeveCuff = false) => {
      const g = new PixelGrid();
      const handPx = worldToScreenPx(armIK.clampedTarget);
      const elbowPx = worldToScreenPx(armIK.elbow);
      const sx = Math.round(shoulderScreenX) + (skipSleeveCuff ? sideSign * faceDir : 0);
      const sy = Math.round(shoulderY);

      // Stepped pixel forearm & upper arm (2px thick skin + sleeve cuff)
      g.thickLine(sx, sy, elbowPx[0], elbowPx[1], P.SKIN, 2);
      g.thickLine(elbowPx[0], elbowPx[1], handPx[0], handPx[1], P.SKIN, 2);
      // Slight underside shading along arm
      g.line(sx, sy + 1, elbowPx[0], elbowPx[1] + 1, P.SKIN_SHADE);
      if (!skipSleeveCuff) {
        const sleeveCol = hat === 'hoodie' ? P.HOODIE : P.SLEEVE_BLACK;
        g.rect(sx - 1, sy - 1, 3, 3, sleeveCol);
      }

      // Hand & Prop
      paintPixelHand(g, handPx[0], handPx[1], handMode, sideSign * faceDir);
      const skipSet = paintPixelProp(g, handPx[0], handPx[1], armProp, armIK.tangentAngleDeg, sideSign * faceDir);

      // Prevent outlining inside hollow prop interiors (e.g. magnifier lens)
      const prevCells = skipSet ? new Set(skipSet) : null;
      g.applyOutline(P.OUTLINE);
      if (prevCells) {
        for (const key of prevCells) {
          const [kx, ky] = key.split(',').map(Number);
          if (g.get(kx, ky) === P.OUTLINE) {
            g.del(kx, ky);
          }
        }
      }
      return g.toSVGRects(originX, originY, px);
    };

    const lShoulderX = faceDir < 0 ? CHAR_ANCHOR_X * 2 - 1 - 12 : 12;
    const rShoulderX = faceDir < 0 ? CHAR_ANCHOR_X * 2 - 1 - 31 : 31;
    const leftArmSvg = buildArmLayerMarkup(leftArmIK, lShoulderX, 26 + bodyBobPx, leftHandMode, leftProp, -1, leftInFg);
    const rightArmSvg = buildArmLayerMarkup(rightArmIK, rShoulderX, 26 + bodyBobPx, rightHandMode, rightProp, 1, rightInFg);

    // Ground pixel shadow ellipse under feet (y=47..48)
    const shadowG = new PixelGrid();
    shadowG.hline(14, 29, 47, 'rgba(20, 17, 14, 0.22)');
    shadowG.hline(13, 30, 48, 'rgba(20, 17, 14, 0.28)');
    shadowG.hline(16, 27, 49, 'rgba(20, 17, 14, 0.16)');
    const shadowMarkup = shadowG.toSVGRects(originX, originY, px);

    const bodyMarkup = bodyGrid.toSVGRects(originX, originY, px, { flipX: faceDir < 0 });
    const headMarkup = headGrid.toSVGRects(originX, originY, px, { flipX: faceDir < 0 });

    const neckPivotX = x;
    const neckPivotY = originY + (21 + bodyBobPx) * px;
    const headTransform =
      Math.abs(headTiltDeg) > 0.05
        ? `transform="rotate(${headTiltDeg.toFixed(2)} ${neckPivotX.toFixed(2)} ${neckPivotY.toFixed(2)})"`
        : '';

    bodyLayer.innerHTML = `
      ${shadowMarkup}
      ${!leftInFg ? leftArmSvg : ''}
      ${!rightInFg ? rightArmSvg : ''}
      ${bodyMarkup}
      <g ${headTransform}>${headMarkup}</g>
    `;

    if (foregroundLayer) {
      foregroundLayer.innerHTML = `
        ${leftInFg ? leftArmSvg : ''}
        ${rightInFg ? rightArmSvg : ''}
      `;
    }
  }

  setPose({
    x: opts.x ?? 3000,
    y: opts.y ?? 2000,
    scale: opts.scale ?? 1.0,
    expression: opts.expression ?? 'deadpan',
    pose: opts.pose ?? 'idle',
    prop: opts.prop ?? 'none',
    accessory: opts.accessory ?? opts.hat ?? 'none',
  });

  return {
    el: rootSvg,
    setPose,
    setForegroundContainer,
    getHandWorldPositions: () => ({
      left: [...lastHands.left],
      right: [...lastHands.right],
    }),
    getHandAnchor: (side = 'right') => [...(side === 'left' ? lastHands.left : lastHands.right)],
    getPose: () => lastPose,
    destroy() {
      rootSvg.remove();
      if (foregroundSvg) foregroundSvg.remove();
    },
  };
}

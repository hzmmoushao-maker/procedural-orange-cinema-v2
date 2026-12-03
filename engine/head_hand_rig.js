/**
 * procedural-orange-cinema-v2 — Unified Procedural Ink-Outline Mascot Rig ("白发团子 · 一体轮廓弹性体")
 *
 * Fuses 陈与小金's minimalist single-silhouette editorial charm with White Hair Boy's unmistakable DNA
 * in ONE unified deterministic hand-wobbled ink-outline language (#2A1E1A sepia-ink + matte editorial fills):
 *   - Compact pillow/marshmallow silhouette (no severed neck, no bolted-on stickman shirt torso)
 *   - Iconic messy silver-white hair crown (#F2F0EB + #E0DCD3 shade) with organic middle-parted bangs
 *   - Tired half-lidded icy-blue eyes (#79B0DF) with live gaze tracking & natural periodic blinking
 *   - Signature coral blush band (#EC8B7E) with sketchy hatch strokes & jet-black stud earrings (#1A1816)
 *   - Subtle integrated ringer-collar + white tee hem hugging the bottom base inside the single silhouette
 *   - Live 4-state talking mouth ('closed' | 'small' | 'open' | 'wide_o') + 10 facial expressions
 *   - Stubby legs + elastic rubber-hose IK arms (solveElasticArmIK) + 9 Blaze Orange props & 5 headgear styles
 *   - Full 4-plane Z-Sandwich Plane-4 foreground arm/prop projection (setForegroundContainer)
 */

const INK = '#2A1E1A';
const INK_SOFT = '#6E554D';
const SKIN = '#F6E2D8';
const SKIN_SHADE = '#E4C3B4';
const EAR_SHADE = '#B9857B';
const HAIR_LIGHT = '#F2F0EB';
const HAIR_SHADE = '#E0DCD3';
const EYE_BLUE = '#79B0DF';
const EYE_BLUE_DARK = '#5287BA';
const TIRED_BAG = '#C8A5A0';
const BROW_TAUPE = '#8B7C73';
const BLUSH = '#EC8B7E';
const BLUSH_HATCH = '#B54E40';
const MOUTH_DARK = '#8C3538';
const TONGUE_PINK = '#E68C86';
const COLLAR_BLACK = '#1A1816';
const TEE_WHITE = '#F7F6F3';
const SHOE_DARK = '#25211F';
const BLAZE_ORANGE = '#F25114';

let rigUidCounter = 0;

/* -------------------------------------------------------------------------- */
/*  Deterministic Hand-Wobbled Ink Outline Engine (xkcd / Python-twin style)  */
/* -------------------------------------------------------------------------- */

function lerpPt(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

function evalQuad(p0, p1, p2, t) {
  const mt = 1 - t;
  return [
    mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
    mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1],
  ];
}

function evalCubic(p0, p1, p2, p3, t) {
  const mt = 1 - t;
  const mt2 = mt * mt;
  const t2 = t * t;
  return [
    mt2 * mt * p0[0] + 3 * mt2 * t * p1[0] + 3 * mt * t2 * p2[0] + t2 * t * p3[0],
    mt2 * mt * p0[1] + 3 * mt2 * t * p1[1] + 3 * mt * t2 * p2[1] + t2 * t * p3[1],
  ];
}

/**
 * Sample a sequence of polyline vertices with deterministic smooth sine-harmonic
 * normal perturbation so curves & edges read like crisp editorial pen inkwork.
 */
export function wobblePolyline(points, { seed = 1, amp = 0.65, step = 4.5, closed = false, taperEnds = true } = {}) {
  if (!points || points.length < 2) return points || [];

  const dense = [points[0]];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const dist = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const n = Math.max(1, Math.ceil(dist / Math.max(1.5, step)));
    for (let k = 1; k <= n; k++) {
      dense.push(lerpPt(a, b, k / n));
    }
  }
  if (closed && dense.length > 2) {
    const first = dense[0];
    const last = dense[dense.length - 1];
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) < 0.8) {
      dense.pop();
    }
  }

  const m = dense.length;
  if (m < 3 || amp <= 0) return dense;

  const arc = new Float64Array(m);
  for (let i = 1; i < m; i++) {
    arc[i] = arc[i - 1] + Math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]);
  }

  const out = new Array(m);
  for (let i = 0; i < m; i++) {
    const prev = dense[(i - 1 + m) % m];
    const next = dense[(i + 1) % m];
    let tx = next[0] - prev[0];
    let ty = next[1] - prev[1];
    if (!closed && i === 0) {
      tx = dense[1][0] - dense[0][0];
      ty = dense[1][1] - dense[0][1];
    } else if (!closed && i === m - 1) {
      tx = dense[m - 1][0] - dense[m - 2][0];
      ty = dense[m - 1][1] - dense[m - 2][1];
    }
    const tLen = Math.hypot(tx, ty) || 1;
    const nx = -ty / tLen;
    const ny = tx / tLen;

    const u = i / (m - 1);
    const taper = !closed && taperEnds ? Math.sqrt(Math.max(0, Math.sin(Math.PI * u))) : 1.0;
    const s = arc[i];
    const wave =
      0.62 * Math.sin(s * 0.21 + seed * 2.17) +
      0.38 * Math.sin(s * 0.47 + seed * 5.31 + 1.08);
    const offset = amp * taper * wave;
    out[i] = [dense[i][0] + nx * offset, dense[i][1] + ny * offset];
  }
  return out;
}

function pointsToSvgPath(points, closed = false) {
  if (!points || points.length === 0) return '';
  let d = `M ${points[0][0].toFixed(2)} ${points[0][1].toFixed(2)}`;
  for (let i = 1; i < points.length; i++) {
    d += ` L ${points[i][0].toFixed(2)} ${points[i][1].toFixed(2)}`;
  }
  if (closed) d += ' Z';
  return d;
}

function sketchSegments(start, segments, { seed = 1, amp = 0.62, step = 4.5, closed = false, preserveCorners = false } = {}) {
  const allPts = [];
  let cur = start;

  if (preserveCorners) {
    segments.forEach((seg, idx) => {
      const segPts = [cur];
      if (seg.type === 'L') {
        segPts.push(seg.to);
      } else if (seg.type === 'Q') {
        const n = 10;
        for (let k = 1; k <= n; k++) segPts.push(evalQuad(cur, seg.c, seg.to, k / n));
      } else if (seg.type === 'C') {
        const n = 14;
        for (let k = 1; k <= n; k++) segPts.push(evalCubic(cur, seg.c1, seg.c2, seg.to, k / n));
      }
      const wobbled = wobblePolyline(segPts, {
        seed: seed + idx * 1.37,
        amp,
        step,
        closed: false,
        taperEnds: true,
      });
      if (idx === 0) allPts.push(...wobbled);
      else allPts.push(...wobbled.slice(1));
      cur = seg.to;
    });
    return pointsToSvgPath(allPts, closed);
  }

  allPts.push(cur);
  for (const seg of segments) {
    if (seg.type === 'L') {
      allPts.push(seg.to);
    } else if (seg.type === 'Q') {
      const n = 10;
      for (let k = 1; k <= n; k++) allPts.push(evalQuad(cur, seg.c, seg.to, k / n));
    } else if (seg.type === 'C') {
      const n = 14;
      for (let k = 1; k <= n; k++) allPts.push(evalCubic(cur, seg.c1, seg.c2, seg.to, k / n));
    }
    cur = seg.to;
  }
  const wobbled = wobblePolyline(allPts, { seed, amp, step, closed, taperEnds: !closed });
  return pointsToSvgPath(wobbled, closed);
}

function sketchCirclePath(cx, cy, r, { seed = 1, amp = 0.45, count = 24 } = {}) {
  const pts = [];
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    pts.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]);
  }
  return pointsToSvgPath(wobblePolyline(pts, { seed, amp, step: 4, closed: true }), true);
}

function sketchEllipsePath(cx, cy, rx, ry, { seed = 1, amp = 0.45, count = 24 } = {}) {
  const pts = [];
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    pts.push([cx + Math.cos(a) * rx, cy + Math.sin(a) * ry]);
  }
  return pointsToSvgPath(wobblePolyline(pts, { seed, amp, step: 4, closed: true }), true);
}

function sketchLinePath(x1, y1, x2, y2, { seed = 1, amp = 0.62, step = 4.5 } = {}) {
  const pts = wobblePolyline(
    [
      [x1, y1],
      [x2, y2],
    ],
    { seed, amp, step, closed: false, taperEnds: true },
  );
  return pointsToSvgPath(pts, false);
}

function sketchQuadPath(p0, p1, p2, { seed = 1, amp = 0.62, step = 4.5 } = {}) {
  return sketchSegments(p0, [{ type: 'Q', c: p1, to: p2 }], { seed, amp, step, closed: false });
}

/* -------------------------------------------------------------------------- */
/*  Quadratic Bezier Elastic Arm IK Solver                                    */
/* -------------------------------------------------------------------------- */

function splitQuadBezierAt(S, C, T, u) {
  const P01 = lerpPt(S, C, u);
  const P12 = lerpPt(C, T, u);
  const P012 = lerpPt(P01, P12, u);
  return {
    first: [S, P01, P012],
    second: [P012, P12, T],
  };
}

/**
 * Quadratic Bezier IK solver: computes natural elbow control point `C` given shoulder `S`,
 * wrist target `T`, outward/gravity bias `sideSign` (`-1` left, `+1` right), and natural reach.
 */
export function solveElasticArmIK(shoulder, target, maxNaturalReach = 135, sideSign = 1, scale = 1) {
  const dx = target[0] - shoulder[0];
  const dy = target[1] - shoulder[1];
  const dist = Math.hypot(dx, dy);
  const safeDist = Math.max(1e-3, dist);
  const ux = dx / safeDist;
  const uy = dy / safeDist;

  // Outward + gentle downward sag so rubber-hose arm flows organically
  let nx = -uy * sideSign;
  let ny = ux * sideSign;
  if (ny < 0.25 && Math.abs(ux) > 0.35) {
    nx = sideSign * 0.24;
    ny = 0.95;
  }

  const slack = Math.max(0, maxNaturalReach * maxNaturalReach - dist * dist);
  const bend =
    dist < maxNaturalReach
      ? Math.max(15 * scale, Math.min(68 * scale, 0.46 * Math.sqrt(slack)))
      : Math.max(8 * scale, 22 * scale * (maxNaturalReach / safeDist));

  const mid = [(shoulder[0] + target[0]) * 0.5, (shoulder[1] + target[1]) * 0.5];
  const ctrl = [mid[0] + nx * bend, mid[1] + ny * bend];
  const tangentAngleDeg = (Math.atan2(target[1] - ctrl[1], target[0] - ctrl[0]) * 180) / Math.PI;

  return { shoulder, ctrl, target, dist, tangentAngleDeg };
}

/* -------------------------------------------------------------------------- */
/*  Mouth, Eyes, Hair, and Headgear Builders                                  */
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

function buildMouthSVG(expression, mouthState, seed) {
  const y = 21.0;
  if (mouthState === 'small') {
    const d = sketchEllipsePath(0, y + 1, 5.0, 4.0, { seed: seed + 12, amp: 0.32 });
    return `<path d="${d}" fill="${MOUTH_DARK}" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>`;
  }
  if (mouthState === 'open') {
    const d = sketchSegments(
      [-8.0, y - 2.2],
      [
        { type: 'Q', c: [0, y - 3.2], to: [8.0, y - 2.2] },
        { type: 'C', c1: [8.8, y + 7.5], c2: [-8.8, y + 7.5], to: [-8.0, y - 2.2] },
      ],
      { seed: seed + 13, amp: 0.32, closed: true },
    );
    const tongue = `M -4.8 ${y + 3.0} Q 0 ${y + 0.2} 4.8 ${y + 3.0} Q 0 ${y + 6.2} -4.8 ${y + 3.0} Z`;
    return `
      <path d="${d}" fill="${MOUTH_DARK}" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
      <path d="${tongue}" fill="${TONGUE_PINK}"/>`;
  }
  if (mouthState === 'wide_o') {
    const d = sketchEllipsePath(0, y + 1.4, 5.8, 7.6, { seed: seed + 14, amp: 0.35 });
    const tongue = `M -3.5 ${y + 5.0} Q 0 ${y + 2.5} 3.5 ${y + 5.0} Q 0 ${y + 8.0} -3.5 ${y + 5.0} Z`;
    return `
      <path d="${d}" fill="${MOUTH_DARK}" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
      <path d="${tongue}" fill="${TONGUE_PINK}"/>`;
  }

  if (expression === 'surprised') {
    const d = sketchEllipsePath(0, y + 1.2, 4.6, 5.6, { seed: seed + 15, amp: 0.30 });
    return `<path d="${d}" fill="${MOUTH_DARK}" stroke="${INK}" stroke-width="2.5"/>`;
  }
  if (expression === 'yawning') {
    const d = sketchEllipsePath(0, y + 1.4, 7.2, 8.2, { seed: seed + 16, amp: 0.35 });
    const tongue = `M -4.5 ${y + 5.2} Q 0 ${y + 2.4} 4.5 ${y + 5.2} Q 0 ${y + 8.6} -4.5 ${y + 5.2} Z`;
    return `
      <path d="${d}" fill="${MOUTH_DARK}" stroke="${INK}" stroke-width="2.6"/>
      <path d="${tongue}" fill="${TONGUE_PINK}"/>`;
  }
  if (expression === 'smirk' || expression === 'faint_smile') {
    const d = sketchQuadPath([-9.0, y], [0.5, y + 4.8], [10.8, y - 2.4], { seed: seed + 17, amp: 0.30 });
    return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="2.7" stroke-linecap="round"/>`;
  }
  if (expression === 'skeptical') {
    const d = sketchQuadPath([-7.5, y + 1.0], [0, y + 0.1], [8.5, y - 2.0], { seed: seed + 18, amp: 0.30 });
    return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="2.7" stroke-linecap="round"/>`;
  }
  if (expression === 'annoyed') {
    const d = sketchSegments(
      [-8.0, y + 2.2],
      [
        { type: 'Q', c: [-2.4, y - 2.0], to: [1.5, y + 0.9] },
        { type: 'Q', c: [5.2, y + 3.0], to: [9.0, y - 1.1] },
      ],
      { seed: seed + 19, amp: 0.28, closed: false },
    );
    return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="2.6" stroke-linecap="round"/>`;
  }
  if (expression === 'embarrassed') {
    const d = sketchSegments(
      [-8.5, y + 1.0],
      [
        { type: 'Q', c: [-4.2, y - 2.0], to: [0, y + 1.0] },
        { type: 'Q', c: [4.2, y + 3.8], to: [8.5, y + 0.5] },
      ],
      { seed: seed + 20, amp: 0.26, closed: false },
    );
    return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="2.5" stroke-linecap="round"/>`;
  }

  // Classic White Hair Boy deadpan short neutral line
  const d = sketchQuadPath([-6.2, y + 0.4], [0, y + 1.3], [6.6, y - 0.3], { seed: seed + 21, amp: 0.26 });
  return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="2.6" stroke-linecap="round"/>`;
}

function buildEyeAndBrowsSVG(expression, blink, gazeOffset, seed) {
  const gx = Math.max(-4.0, Math.min(4.0, gazeOffset?.[0] ?? 0));
  const gy = Math.max(-2.6, Math.min(2.6, gazeOffset?.[1] ?? 0));

  // Brows raised slightly so eyes and middle-parted bangs have crisp editorial separation
  let leftBrowD;
  let rightBrowD;
  if (expression === 'surprised') {
    leftBrowD = sketchSegments([-34, -22], [{ type: 'Q', c: [-22, -29], to: [-11, -24] }], { seed: seed + 30, amp: 0.32 });
    rightBrowD = sketchSegments([11, -24], [{ type: 'Q', c: [22, -29], to: [34, -22] }], { seed: seed + 31, amp: 0.32 });
  } else if (expression === 'skeptical') {
    leftBrowD = sketchSegments([-34, -21], [{ type: 'L', to: [-11, -26] }, { type: 'L', to: [-12, -21] }, { type: 'L', to: [-33, -16] }], { seed: seed + 32, amp: 0.32, closed: true });
    rightBrowD = sketchSegments([11, -18], [{ type: 'L', to: [34, -16] }, { type: 'L', to: [33, -11] }, { type: 'L', to: [11, -13] }], { seed: seed + 33, amp: 0.32, closed: true });
  } else if (expression === 'annoyed') {
    leftBrowD = sketchSegments([-34, -23], [{ type: 'L', to: [-10, -16] }, { type: 'L', to: [-11, -11] }, { type: 'L', to: [-34, -18] }], { seed: seed + 34, amp: 0.32, closed: true });
    rightBrowD = sketchSegments([10, -16], [{ type: 'L', to: [34, -23] }, { type: 'L', to: [34, -18] }, { type: 'L', to: [11, -11] }], { seed: seed + 35, amp: 0.32, closed: true });
  } else if (expression === 'embarrassed' || expression === 'yawning') {
    leftBrowD = sketchSegments([-34, -18], [{ type: 'L', to: [-11, -23] }, { type: 'L', to: [-11, -18] }, { type: 'L', to: [-33, -13] }], { seed: seed + 36, amp: 0.32, closed: true });
    rightBrowD = sketchSegments([11, -23], [{ type: 'L', to: [34, -18] }, { type: 'L', to: [33, -13] }, { type: 'L', to: [11, -18] }], { seed: seed + 37, amp: 0.32, closed: true });
  } else {
    leftBrowD = sketchSegments([-34, -20.5], [{ type: 'L', to: [-11, -18.5] }, { type: 'L', to: [-11.5, -13.5] }, { type: 'L', to: [-34, -15.5] }], { seed: seed + 38, amp: 0.30, closed: true });
    rightBrowD = sketchSegments([11, -18.5], [{ type: 'L', to: [34, -20.5] }, { type: 'L', to: [34, -15.5] }, { type: 'L', to: [11.5, -13.5] }], { seed: seed + 39, amp: 0.30, closed: true });
  }

  const browsSvg =
    expression === 'surprised'
      ? `<path d="${leftBrowD}" fill="none" stroke="${INK}" stroke-width="2.9" stroke-linecap="round"/>
         <path d="${rightBrowD}" fill="none" stroke="${INK}" stroke-width="2.9" stroke-linecap="round"/>`
      : `<path d="${leftBrowD}" fill="${BROW_TAUPE}" stroke="${INK}" stroke-width="2.0" stroke-linejoin="round"/>
         <path d="${rightBrowD}" fill="${BROW_TAUPE}" stroke="${INK}" stroke-width="2.0" stroke-linejoin="round"/>`;

  if (blink || expression === 'yawning') {
    const lLid =
      expression === 'yawning'
        ? sketchSegments([-31, -4], [{ type: 'Q', c: [-20, -1], to: [-11, -5] }, { type: 'Q', c: [-20, 1], to: [-31, 1] }], { seed: seed + 40, amp: 0.28 })
        : sketchQuadPath([-32, -3.5], [-21.5, 1.0], [-11, -3.5], { seed: seed + 40, amp: 0.28 });
    const rLid =
      expression === 'yawning'
        ? sketchSegments([31, -4], [{ type: 'Q', c: [20, -1], to: [11, -5] }, { type: 'Q', c: [20, 1], to: [31, 1] }], { seed: seed + 41, amp: 0.28 })
        : sketchQuadPath([11, -3.5], [21.5, 1.0], [32, -3.5], { seed: seed + 41, amp: 0.28 });
    return `
      ${browsSvg}
      <path d="${lLid}" fill="none" stroke="${INK}" stroke-width="3.3" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="${rLid}" fill="none" stroke="${INK}" stroke-width="3.3" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M -30 4.5 Q -21.5 8.5 -13 4.5" fill="none" stroke="${TIRED_BAG}" stroke-width="1.9" stroke-linecap="round"/>
      <path d="M 13 4.5 Q 21.5 8.5 30 4.5" fill="none" stroke="${TIRED_BAG}" stroke-width="1.9" stroke-linecap="round"/>`;
  }

  if (expression === 'surprised') {
    const lSclera = sketchEllipsePath(-21.5, -3.5, 10.6, 11.2, { seed: seed + 42, amp: 0.38 });
    const rSclera = sketchEllipsePath(21.5, -3.5, 10.6, 11.2, { seed: seed + 43, amp: 0.38 });
    const lx = (-21.5 + gx * 0.85).toFixed(2);
    const rx = (21.5 + gx * 0.85).toFixed(2);
    const ey = (-3.5 + gy * 0.85).toFixed(2);
    return `
      ${browsSvg}
      <path d="${lSclera}" fill="#FAF8F6" stroke="${INK}" stroke-width="2.9"/>
      <circle cx="${lx}" cy="${ey}" r="5.6" fill="${EYE_BLUE}" stroke="${INK}" stroke-width="1.8"/>
      <circle cx="${lx}" cy="${ey}" r="2.4" fill="${INK}"/>
      <circle cx="${(Number(lx) - 1.8).toFixed(2)}" cy="${(Number(ey) - 2.0).toFixed(2)}" r="1.7" fill="#FFFFFF"/>

      <path d="${rSclera}" fill="#FAF8F6" stroke="${INK}" stroke-width="2.9"/>
      <circle cx="${rx}" cy="${ey}" r="5.6" fill="${EYE_BLUE}" stroke="${INK}" stroke-width="1.8"/>
      <circle cx="${rx}" cy="${ey}" r="2.4" fill="${INK}"/>
      <circle cx="${(Number(rx) - 1.8).toFixed(2)}" cy="${(Number(ey) - 2.0).toFixed(2)}" r="1.7" fill="#FFFFFF"/>`;
  }

  const lidDrop = expression === 'drowsy' ? 2.6 : expression === 'smirk' || expression === 'faint_smile' ? -0.6 : 0;
  const lidY = -7.5 + lidDrop;
  const botY = 2.2;

  const buildSingleEye = (cx, eSeed, isLeft) => {
    const idClip = `poc-eye-clip-${rigUidCounter}-${isLeft ? 'l' : 'r'}-${Math.abs(Math.round(seed * 10))}`;
    const scleraD = sketchSegments(
      [cx - 11.5, lidY],
      [
        { type: 'Q', c: [cx, lidY - 1.8], to: [cx + 11.5, lidY] },
        { type: 'L', to: [cx + 10.6, botY] },
        { type: 'Q', c: [cx, botY + 3.4], to: [cx - 10.6, botY] },
      ],
      { seed: eSeed, amp: 0.32, closed: true },
    );
    const upperLidD = sketchQuadPath(
      [cx - 13, lidY],
      [cx, lidY - 2.0],
      [cx + 13, lidY + (expression === 'annoyed' ? (isLeft ? 2.2 : -2.2) : 0)],
      { seed: eSeed + 1, amp: 0.30 },
    );
    const ix = (cx + gx).toFixed(2);
    const iy = (-2.6 + gy * 0.7 + lidDrop * 0.4).toFixed(2);
    return `
      <defs>
        <clipPath id="${idClip}"><path d="${scleraD}"/></clipPath>
      </defs>
      <path d="${scleraD}" fill="#FAF8F6" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>
      <g clip-path="url(#${idClip})">
        <circle cx="${ix}" cy="${iy}" r="5.6" fill="${EYE_BLUE}"/>
        <path d="M ${(Number(ix) - 6).toFixed(2)} ${(Number(iy) - 5.5).toFixed(2)} L ${(Number(ix) + 6).toFixed(2)} ${(Number(iy) - 5.5).toFixed(2)} L ${(Number(ix) + 6).toFixed(2)} ${(Number(iy) - 0.8).toFixed(2)} L ${(Number(ix) - 6).toFixed(2)} ${(Number(iy) - 0.8).toFixed(2)} Z" fill="${EYE_BLUE_DARK}"/>
        <circle cx="${ix}" cy="${iy}" r="2.3" fill="${INK}"/>
        <circle cx="${(Number(ix) - 1.8).toFixed(2)}" cy="${(Number(iy) - 1.5).toFixed(2)}" r="1.4" fill="#FFFFFF"/>
      </g>
      <path d="${upperLidD}" fill="none" stroke="${INK}" stroke-width="4.1" stroke-linecap="round"/>
      <path d="M ${(cx - 9).toFixed(1)} 5.6 Q ${cx} 9.6 ${(cx + 9).toFixed(1)} 5.6" fill="none" stroke="${TIRED_BAG}" stroke-width="2.1" stroke-linecap="round"/>
      <path d="M ${(cx - 6.5).toFixed(1)} 8.8 Q ${cx} 11.2 ${(cx + 6.5).toFixed(1)} 8.8" fill="none" stroke="${INK_SOFT}" stroke-width="1.3" stroke-linecap="round" opacity="0.62"/>`;
  };

  return `
    ${browsSvg}
    ${buildSingleEye(-21.5, seed + 44, true)}
    ${buildSingleEye(21.5, seed + 48, false)}`;
}

function buildHeadgearSVG(hat, seed) {
  if (!hat || hat === 'none') return '';

  if (hat === 'glasses') {
    const lLens = sketchCirclePath(-21.5, -3.0, 13.5, { seed: seed + 80, amp: 0.35 });
    const rLens = sketchCirclePath(21.5, -3.0, 13.5, { seed: seed + 81, amp: 0.35 });
    const bridge = sketchQuadPath([-8.0, -4.0], [0, -6.0], [8.0, -4.0], { seed: seed + 82, amp: 0.24 });
    return `
      <g>
        <path d="${lLens}" fill="rgba(255,255,255,0.14)" stroke="${INK}" stroke-width="2.3"/>
        <path d="${rLens}" fill="rgba(255,255,255,0.14)" stroke="${INK}" stroke-width="2.3"/>
        <path d="${bridge}" fill="none" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/>
        <line x1="-35.0" y1="-3.5" x2="-46.5" y2="-6.5" stroke="${INK}" stroke-width="2.1" stroke-linecap="round"/>
        <line x1="35.0" y1="-3.5" x2="46.5" y2="-6.5" stroke="${INK}" stroke-width="2.1" stroke-linecap="round"/>
        <path d="M -28 -8.5 Q -23 -12.5 -17 -9.5" fill="none" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round" opacity="0.72"/>
        <path d="M 14 -8.5 Q 19 -12.5 25 -9.5" fill="none" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round" opacity="0.72"/>
      </g>`;
  }

  if (hat === 'headphones') {
    const bandD = sketchSegments(
      [-56, -8],
      [
        { type: 'C', c1: [-60, -70], c2: [-34, -90], to: [0, -90] },
        { type: 'C', c1: [34, -90], c2: [60, -70], to: [56, -8] },
      ],
      { seed: seed + 83, amp: 0.42, closed: false },
    );
    const lCup = sketchSegments(
      [-64, -14],
      [
        { type: 'Q', c: [-54, -16], to: [-52, -8] },
        { type: 'L', to: [-52, 16] },
        { type: 'Q', c: [-54, 24], to: [-64, 22] },
        { type: 'Q', c: [-73, 18], to: [-73, 4] },
        { type: 'Q', c: [-73, -10], to: [-64, -14] },
      ],
      { seed: seed + 84, amp: 0.38, closed: true },
    );
    const rCup = sketchSegments(
      [64, -14],
      [
        { type: 'Q', c: [73, -10], to: [73, 4] },
        { type: 'Q', c: [73, 18], to: [64, 22] },
        { type: 'Q', c: [54, 24], to: [52, 16] },
        { type: 'L', to: [52, -8] },
        { type: 'Q', c: [54, -16], to: [64, -14] },
      ],
      { seed: seed + 85, amp: 0.38, closed: true },
    );
    return `
      <g>
        <path d="${bandD}" fill="none" stroke="${INK}" stroke-width="9.5" stroke-linecap="round"/>
        <path d="${bandD}" fill="none" stroke="#2D2A29" stroke-width="5.0" stroke-linecap="round"/>
        <path d="${lCup}" fill="#242120" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
        <ellipse cx="-63" cy="4" rx="5.2" ry="10.2" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="2.8"/>
        <path d="${rCup}" fill="#242120" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
        <ellipse cx="63" cy="4" rx="5.2" ry="10.2" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="2.8"/>
      </g>`;
  }

  if (hat === 'beret') {
    const beretD = sketchSegments(
      [-28, -56],
      [
        { type: 'C', c1: [-40, -76], c2: [-14, -92], to: [12, -86] },
        { type: 'C', c1: [34, -82], c2: [38, -64], to: [22, -56] },
        { type: 'Q', c: [-2, -52], to: [-28, -56] },
      ],
      { seed: seed + 86, amp: 0.44, closed: true },
    );
    const stemD = sketchQuadPath([1, -86], [3, -95], [7, -94], { seed: seed + 87, amp: 0.28 });
    return `
      <g transform="translate(-4, 0) rotate(-14)">
        <path d="${stemD}" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="3.4" stroke-linecap="round"/>
        <path d="${beretD}" fill="#282423" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
        <path d="M -24 -57 Q -2 -53 20 -57" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="2.4" stroke-linecap="round"/>
      </g>`;
  }

  if (hat === 'top_hat') {
    const bodyD = sketchSegments(
      [-20, -64],
      [
        { type: 'L', to: [-22, -98] },
        { type: 'Q', c: [0, -101], to: [22, -98] },
        { type: 'L', to: [20, -64] },
      ],
      { seed: seed + 88, amp: 0.40, closed: true },
    );
    const brimD = sketchQuadPath([-34, -63], [0, -60], [34, -63], { seed: seed + 89, amp: 0.36 });
    return `
      <g transform="translate(2, -2) rotate(5)">
        <path d="${bodyD}" fill="#22201F" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
        <path d="M -20.5 -72 Q 0 -69 20.5 -72 L 20.2 -65 Q 0 -62 -20.2 -65 Z" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.0"/>
        <path d="${brimD}" fill="none" stroke="${INK}" stroke-width="5.2" stroke-linecap="round"/>
      </g>`;
  }

  return '';
}

/**
 * Crisp unified hand-wobbled ink-outline White Hair Boy chibi silhouette ("白发团子").
 * Fits cleanly inside `viewBox="-82 -86 164 156"` (used by `createAvatarBadgePIP`) AND
 * embeds directly as the single-silhouette body in `createHeadHandActor`.
 */
export function buildWhiteHairBoyHeadSVG(expression = 'deadpan', filterId = '', opts = {}) {
  const boilFrame = opts.boilFrame ?? 0;
  const seed = 7 + (boilFrame % 4) * 1.9;
  const mouthState = resolveMouthState(opts.mouthState, opts.rms, opts.idlePhase);
  const blink = Boolean(opts.blink);
  const gazeOffset = opts.gazeOffset ?? [0, 0];
  const hat = opts.hat ?? opts.accessory ?? 'none';
  const includeCollar = opts.includeCollar !== false;
  const fAttr = filterId ? `filter="url(#${filterId})"` : '';

  // 1. Back nape messy silver-white hair tufts (asymmetric natural anime silhouette)
  const napeD = sketchSegments(
    [-48, 12],
    [
      { type: 'Q', c: [-62, 18], to: [-66, 26] },
      { type: 'Q', c: [-55, 29], to: [-50, 29] },
      { type: 'Q', c: [-57, 37], to: [-58, 43] },
      { type: 'Q', c: [-46, 40], to: [-39, 37] },
      { type: 'L', to: [-32, 47] },
      { type: 'L', to: [-18, 41] },
      { type: 'L', to: [18, 41] },
      { type: 'L', to: [32, 47] },
      { type: 'Q', c: [46, 40], to: [39, 37] },
      { type: 'Q', c: [57, 37], to: [58, 43] },
      { type: 'Q', c: [55, 29], to: [50, 29] },
      { type: 'Q', c: [62, 18], to: [66, 26] },
      { type: 'L', to: [48, 12] },
    ],
    { seed: seed + 1, amp: 0.45, closed: true, preserveCorners: true },
  );

  // 2. Cute side ears + jet-black circular stud earrings
  const leftEarD = sketchSegments(
    [-49, -6],
    [{ type: 'C', c1: [-64, -9], c2: [-66, 13], to: [-50, 17] }],
    { seed: seed + 2, amp: 0.38, closed: true },
  );
  const rightEarD = sketchSegments(
    [49, -6],
    [{ type: 'C', c1: [64, -9], c2: [66, 13], to: [50, 17] }],
    { seed: seed + 3, amp: 0.38, closed: true },
  );

  // 3. Unified plump marshmallow / dumpling silhouette (single contour, zero neck)
  const bodySilhouetteD = sketchSegments(
    [-51, -20],
    [
      { type: 'C', c1: [-50, -52], c2: [50, -52], to: [51, -20] },
      { type: 'C', c1: [55, 10], c2: [52, 40], to: [36, 50] },
      { type: 'C', c1: [18, 59], c2: [-18, 59], to: [-36, 50] },
      { type: 'C', c1: [-52, 40], c2: [-55, 10], to: [-51, -20] },
    ],
    { seed: seed + 4, amp: 0.56, closed: true },
  );

  const clipId = `poc-mascot-body-clip-${++rigUidCounter}`;

  // Integrated white-tee hem + compact black ringer collar hugging ONLY the bottom base inside the silhouette
  // Gentle downward-sloping shoulder line + compact 30px center collar U-notch so it reads unmistakably as a tee, never a second mouth!
  const collarBlock = includeCollar
    ? `
      <g clip-path="url(#${clipId})">
        <path d="M -52 47 Q -26 42 -13 42 Q 0 47 13 42 Q 26 42 52 47 L 54 64 L -54 64 Z" fill="${TEE_WHITE}"/>
        <path d="M -50 46 Q -26 42 -13 42" fill="none" stroke="${INK}" stroke-width="2.0" stroke-linecap="round"/>
        <path d="M 13 42 Q 26 42 50 46" fill="none" stroke="${INK}" stroke-width="2.0" stroke-linecap="round"/>
        <path d="M -13 42 Q 0 47.5 13 42" fill="none" stroke="${COLLAR_BLACK}" stroke-width="3.0" stroke-linecap="round"/>
      </g>`
    : '';

  // 4. Signature coral blush band across nose bridge & cheeks
  const blushOpacity = expression === 'embarrassed' ? '0.90' : '0.76';
  const blushD = sketchSegments(
    [-39, 5],
    [
      { type: 'Q', c: [-20, 1], to: [0, 4] },
      { type: 'Q', c: [20, 1], to: [39, 5] },
      { type: 'Q', c: [41, 14], to: [29, 16] },
      { type: 'Q', c: [12, 13], to: [0, 13.5] },
      { type: 'Q', c: [-12, 13], to: [-29, 16] },
      { type: 'Q', c: [-41, 14], to: [-39, 5] },
    ],
    { seed: seed + 5, amp: 0.42, closed: true },
  );

  // 5. Iconic messy silver-white hair crown + organic swooping middle-parted bangs
  //    Crafted after hero_keyart.jpg: asymmetrical spiky-fluffy tufts outside + soft curved S-locks inside
  const hairCrownD = sketchSegments(
    [-51, 3],
    [
      // Left messy outer tufts (asymmetrical natural anime sweeps)
      { type: 'Q', c: [-64, 4], to: [-70, -6] },
      { type: 'Q', c: [-63, -15], to: [-75, -28] },
      { type: 'Q', c: [-62, -35], to: [-66, -54] },
      { type: 'Q', c: [-51, -55], to: [-42, -73] },
      { type: 'Q', c: [-27, -69], to: [-12, -82] },
      { type: 'Q', c: [0, -72], to: [18, -81] },
      { type: 'Q', c: [32, -68], to: [46, -71] },
      { type: 'Q', c: [52, -53], to: [67, -50] },
      { type: 'Q', c: [62, -33], to: [75, -25] },
      { type: 'Q', c: [63, -13], to: [69, -4] },
      { type: 'Q', c: [61, 3], to: [51, 3] },
      // Right temple sweep & organic curved middle-part bangs (no uniform sawtooth!)
      { type: 'C', c1: [49, -15], c2: [46, -28], to: [38, -36] },
      { type: 'C', c1: [42, -25], c2: [38, -16], to: [32, -13] },
      { type: 'C', c1: [33, -24], c2: [27, -33], to: [19, -37] },
      { type: 'C', c1: [20, -26], c2: [14, -17], to: [7, -14] },
      { type: 'C', c1: [7, -25], c2: [3, -34], to: [0, -42] },
      // Left inner middle-parted bang (slightly asymmetrical for organic charm)
      { type: 'C', c1: [-3, -34], c2: [-6, -24], to: [-9, -15] },
      { type: 'C', c1: [-15, -20], c2: [-19, -29], to: [-20, -37] },
      { type: 'C', c1: [-28, -32], c2: [-33, -22], to: [-33, -13] },
      { type: 'C', c1: [-39, -17], c2: [-42, -26], to: [-39, -36] },
      { type: 'C', c1: [-47, -27], c2: [-49, -15], to: [-51, 3] },
    ],
    { seed: seed + 6, amp: 0.42, closed: true, preserveCorners: true },
  );

  const hairStrand1 = sketchQuadPath([-36, -50], [-22, -62], [-9, -48], { seed: seed + 7, amp: 0.30 });
  const hairStrand2 = sketchQuadPath([10, -48], [24, -62], [38, -50], { seed: seed + 8, amp: 0.30 });
  const hairStrand3 = sketchQuadPath([-56, -35], [-45, -42], [-37, -36], { seed: seed + 9, amp: 0.28 });
  const hairStrand4 = sketchQuadPath([56, -35], [45, -42], [37, -36], { seed: seed + 10, amp: 0.28 });

  const eyesAndBrows = buildEyeAndBrowsSVG(expression, blink, gazeOffset, seed);
  const mouthSvg = buildMouthSVG(expression, mouthState, seed);
  const headgearSvg = buildHeadgearSVG(hat, seed);

  const glassesInFront = hat === 'glasses' ? headgearSvg : '';
  const hatOnCrown = hat !== 'glasses' ? headgearSvg : '';

  return `
    <g ${fAttr}>
      <defs>
        <clipPath id="${clipId}">
          <path d="${bodySilhouetteD}"/>
        </clipPath>
      </defs>

      <!-- Back nape messy hair tufts -->
      <path d="${napeD}" fill="${HAIR_SHADE}" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>

      <!-- Ears + signature jet-black circular stud earrings -->
      <path d="${leftEarD}" fill="${SKIN}" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
      <path d="M -57 2 Q -53 5 -52 10" fill="none" stroke="${EAR_SHADE}" stroke-width="1.8" stroke-linecap="round"/>
      <circle cx="-55.5" cy="17" r="4.6" fill="${COLLAR_BLACK}"/>
      <circle cx="-55.5" cy="17" r="1.3" fill="${SKIN}"/>

      <path d="${rightEarD}" fill="${SKIN}" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
      <path d="M 57 2 Q 53 5 52 10" fill="none" stroke="${EAR_SHADE}" stroke-width="1.8" stroke-linecap="round"/>
      <circle cx="55.5" cy="17" r="4.6" fill="${COLLAR_BLACK}"/>
      <circle cx="55.5" cy="17" r="1.3" fill="${SKIN}"/>

      <!-- Single cohesive marshmallow face-body silhouette -->
      <path d="${bodySilhouetteD}" fill="${SKIN}"/>
      <g clip-path="url(#${clipId})">
        <path d="M -42 29 Q 0 43 42 29 L 44 41 Q 0 48 -44 41 Z" fill="${SKIN_SHADE}" opacity="0.46"/>
      </g>
      ${collarBlock}
      <path d="${bodySilhouetteD}" fill="none" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>

      <!-- Signature coral blush band + sketchy ink hatch strokes -->
      <path d="${blushD}" fill="${BLUSH}" opacity="${blushOpacity}"/>
      <g stroke="${BLUSH_HATCH}" stroke-width="1.5" stroke-linecap="round" opacity="0.72">
        <line x1="-32" y1="7.5" x2="-27" y2="13"/>
        <line x1="-26" y1="7.5" x2="-21" y2="13"/>
        <line x1="21" y1="7.5" x2="26" y2="13"/>
        <line x1="27" y1="7.5" x2="32" y2="13"/>
        <line x1="-2" y1="6.5" x2="2" y2="11.5"/>
      </g>

      <!-- Expressive living eyes, brows & audio-driven mouth -->
      ${eyesAndBrows}
      ${mouthSvg}

      <!-- Messy silver-white hair crown & organic middle-parted bangs -->
      <path d="${hairCrownD}" fill="${HAIR_LIGHT}" stroke="${INK}" stroke-width="3.1" stroke-linejoin="round"/>
      <path d="M -32 -14 Q -24 -25 -20 -36 Q -28 -27 -32 -14 Z M 32 -14 Q 24 -25 19 -36 Q 28 -27 32 -14 Z M -9 -15 Q -4 -28 0 -41 Q -3 -26 -9 -15 Z M 7 -14 Q 3 -27 0 -41 Q 4 -25 7 -14 Z"
            fill="${HAIR_SHADE}"/>
      <path d="${hairStrand1} M ${hairStrand2.slice(2)} M ${hairStrand3.slice(2)} M ${hairStrand4.slice(2)}"
            fill="none" stroke="${INK}" stroke-width="1.9" stroke-linecap="round" opacity="0.54"/>

      ${glassesInFront}
      ${hatOnCrown}
    </g>`;
}

/* -------------------------------------------------------------------------- */
/*  Chibi Sketch Hands & Blaze Orange Props                                   */
/* -------------------------------------------------------------------------- */

function buildHandSVG(mode = 'open', angleDeg = 0, scale = 1, seed = 1) {
  const hs = scale * 0.88;
  let shape = '';
  if (mode === 'point') {
    const d = sketchSegments(
      [-6, -6],
      [
        { type: 'C', c1: [-1, -9], c2: [7, -7], to: [17, -3.5] },
        { type: 'C', c1: [20, -2.5], c2: [20, 2], to: [15, 2.5] },
        { type: 'L', to: [6, 3.5] },
        { type: 'C', c1: [8, 9], c2: [2.5, 11.5], to: [-3.5, 9] },
        { type: 'C', c1: [-10, 7], c2: [-11, -1.5], to: [-6, -6] },
      ],
      { seed: seed + 60, amp: 0.30, closed: true },
    );
    shape = `<path d="${d}" fill="${SKIN}" stroke="${INK}" stroke-width="3.1" stroke-linejoin="round"/>`;
  } else if (mode === 'grip' || mode === 'fist') {
    const d = sketchEllipsePath(1.5, 0, 8.6, 7.6, { seed: seed + 61, amp: 0.30 });
    shape = `
      <path d="${d}" fill="${SKIN}" stroke="${INK}" stroke-width="3.1"/>
      <path d="M -2 -3.5 Q 3.5 -1 1.5 4" fill="none" stroke="${INK}" stroke-width="2.0" stroke-linecap="round"/>`;
  } else if (mode === 'wave') {
    const d = sketchSegments(
      [-6, 4.5],
      [
        { type: 'C', c1: [-9, -1.5], c2: [-6, -11], to: [-1.5, -12] },
        { type: 'C', c1: [1, -13], c2: [2.5, -6.5], to: [2.5, -6.5] },
        { type: 'C', c1: [4.5, -14], c2: [9, -14], to: [9.5, -5.5] },
        { type: 'C', c1: [12, -12], c2: [15.5, -9], to: [13.5, -2] },
        { type: 'C', c1: [16.5, -5.5], c2: [18, -1.5], to: [14, 3.5] },
        { type: 'C', c1: [10, 9], c2: [-1.5, 10], to: [-6, 4.5] },
      ],
      { seed: seed + 62, amp: 0.28, closed: true },
    );
    shape = `<path d="${d}" fill="${SKIN}" stroke="${INK}" stroke-width="2.9" stroke-linejoin="round"/>`;
  } else {
    // Minimal cute chibi mitten/paw
    const d = sketchSegments(
      [-7, -3.5],
      [
        { type: 'C', c1: [-5, -9], c2: [1, -10], to: [6.5, -7] },
        { type: 'L', to: [14, -8] },
        { type: 'C', c1: [16.5, -8], c2: [16.5, -3.5], to: [12, -2.5] },
        { type: 'L', to: [15.5, 0] },
        { type: 'C', c1: [17.5, 2], c2: [15.5, 5.5], to: [11, 4] },
        { type: 'C', c1: [12.5, 7], c2: [10, 9], to: [5.5, 6.8] },
        { type: 'C', c1: [0, 9.5], c2: [-7, 7], to: [-7, -3.5] },
      ],
      { seed: seed + 63, amp: 0.28, closed: true },
    );
    shape = `<path d="${d}" fill="${SKIN}" stroke="${INK}" stroke-width="2.9" stroke-linejoin="round"/>`;
  }
  return `<g transform="rotate(${angleDeg.toFixed(2)}) scale(${hs.toFixed(3)})">${shape}</g>`;
}

function buildPropSVG(prop, scale = 1, angleDeg = 0, seed = 1) {
  if (!prop || prop === 'none') return '';
  let content = '';

  if (prop === 'umbrella') {
    const shaftD = sketchSegments([0, 12], [{ type: 'L', to: [0, -84] }, { type: 'C', c1: [0, -93], c2: [-11, -93], to: [-11, -84] }], { seed: seed + 90, amp: 0.40 });
    const canopyD = sketchSegments(
      [-64, -52],
      [
        { type: 'Q', c: [0, -114], to: [64, -52] },
        { type: 'Q', c: [42, -59], to: [21, -50] },
        { type: 'Q', c: [0, -60], to: [-21, -50] },
        { type: 'Q', c: [-42, -59], to: [-64, -52] },
      ],
      { seed: seed + 91, amp: 0.50, closed: true },
    );
    content = `
      <g transform="rotate(-18)">
        <path d="${shaftD}" fill="none" stroke="${INK}" stroke-width="4.2" stroke-linecap="round"/>
        <path d="${canopyD}" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="3.6" stroke-linejoin="round"/>
        <path d="M 0 -86 L -21 -50 M 0 -86 L 21 -50" fill="none" stroke="${INK}" stroke-width="2.2"/>
        <circle cx="0" cy="-91" r="3.8" fill="${COLLAR_BLACK}"/>
      </g>`;
  } else if (prop === 'card') {
    const cardD = sketchSegments(
      [-28, -34],
      [
        { type: 'L', to: [36, -34] },
        { type: 'L', to: [36, 12] },
        { type: 'L', to: [-28, 12] },
      ],
      { seed: seed + 92, amp: 0.42, closed: true, preserveCorners: true },
    );
    content = `
      <g transform="translate(8, -26) rotate(-10)">
        <path d="${cardD}" fill="#FAF8F4" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <rect x="-22" y="-27" width="52" height="10" rx="3" fill="${BLAZE_ORANGE}"/>
        <line x1="-22" y1="-8" x2="20" y2="-8" stroke="${INK}" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="-22" y1="1" x2="10" y2="1" stroke="#8C8379" stroke-width="2.4" stroke-linecap="round"/>
      </g>`;
  } else if (prop === 'pointer') {
    // Sleek light-ivory metallic shaft so it contrasts crisply against both daylight & dark studio backdrops
    const rodD = sketchLinePath(-10, 0, 126, -26, { seed: seed + 93, amp: 0.45 });
    const handleD = sketchLinePath(-12, 0, 14, -5.2, { seed: seed + 93.5, amp: 0.25 });
    content = `
      <g transform="rotate(${(angleDeg * 0.55 - 10).toFixed(2)})">
        <path d="${rodD}" fill="none" stroke="${INK}" stroke-width="6.8" stroke-linecap="round"/>
        <path d="${rodD}" fill="none" stroke="#E5E0D6" stroke-width="3.4" stroke-linecap="round"/>
        <path d="${handleD}" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="5.6" stroke-linecap="round"/>
        <circle cx="128" cy="-26.5" r="7.5" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.6"/>
      </g>`;
  } else if (prop === 'magnifier') {
    const rimD = sketchCirclePath(0, -24, 24, { seed: seed + 94, amp: 0.44 });
    const handleD = sketchLinePath(0, 0, 0, 34, { seed: seed + 95, amp: 0.38 });
    content = `
      <g transform="translate(14, -14) rotate(-18)">
        <path d="${handleD}" fill="none" stroke="${BLAZE_ORANGE}" stroke-width="7.8" stroke-linecap="round"/>
        <path d="${handleD}" fill="none" stroke="${INK}" stroke-width="2.2" stroke-linecap="round" opacity="0.45"/>
        <path d="${rimD}" fill="rgba(182, 224, 248, 0.36)" stroke="${INK}" stroke-width="4.8"/>
        <path d="M -12 -32 Q -4 -40 8 -36" fill="none" stroke="#FFFFFF" stroke-width="3.0" stroke-linecap="round" opacity="0.88"/>
      </g>`;
  } else if (prop === 'pencil') {
    const bodyD = sketchSegments(
      [-14, -6],
      [
        { type: 'L', to: [68, -6] },
        { type: 'L', to: [68, 6.5] },
        { type: 'L', to: [-14, 6.5] },
      ],
      { seed: seed + 96, amp: 0.32, closed: true, preserveCorners: true },
    );
    content = `
      <g transform="rotate(${(angleDeg * 0.45 + 14).toFixed(2)})">
        <rect x="-22" y="-6" width="10" height="12.5" rx="2" fill="#E8A298" stroke="${INK}" stroke-width="2.6"/>
        <path d="${bodyD}" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
        <polygon points="68,-6 88,0.2 68,6.5" fill="#F2DEC4" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
        <polygon points="80,-2.2 88,0.2 80,2.6" fill="${INK}"/>
      </g>`;
  } else if (prop === 'flag') {
    const poleD = sketchLinePath(0, 18, 0, -96, { seed: seed + 97, amp: 0.42 });
    const pennantD = sketchSegments(
      [0, -94],
      [
        { type: 'Q', c: [26, -88], to: [56, -78] },
        { type: 'Q', c: [26, -68], to: [0, -60] },
      ],
      { seed: seed + 98, amp: 0.42, closed: true },
    );
    content = `
      <g transform="rotate(8)">
        <path d="${pennantD}" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="3.0" stroke-linejoin="round"/>
        <path d="${poleD}" fill="none" stroke="${INK}" stroke-width="5.6" stroke-linecap="round"/>
        <path d="${poleD}" fill="none" stroke="#E5E0D6" stroke-width="2.4" stroke-linecap="round"/>
        <circle cx="0" cy="-98" r="4.2" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.4"/>
      </g>`;
  } else if (prop === 'paintbrush') {
    const shaftD = sketchSegments(
      [-14, -4.2],
      [
        { type: 'L', to: [52, -4.2] },
        { type: 'L', to: [52, 4.2] },
        { type: 'L', to: [-14, 4.2] },
      ],
      { seed: seed + 99, amp: 0.30, closed: true, preserveCorners: true },
    );
    const bristlesD = sketchSegments(
      [64, -5.2],
      [
        { type: 'C', c1: [76, -8], c2: [86, -2], to: [90, 0] },
        { type: 'C', c1: [86, 5], c2: [74, 8], to: [64, 5.2] },
      ],
      { seed: seed + 100, amp: 0.32, closed: true },
    );
    content = `
      <g transform="rotate(${(angleDeg * 0.45 + 10).toFixed(2)})">
        <path d="${shaftD}" fill="#C98D59" stroke="${INK}" stroke-width="2.7" stroke-linejoin="round"/>
        <rect x="52" y="-5" width="12" height="10" rx="1.5" fill="#CFCAC0" stroke="${INK}" stroke-width="2.5"/>
        <path d="${bristlesD}" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.7" stroke-linejoin="round"/>
      </g>`;
  } else if (prop === 'medal') {
    const discD = sketchCirclePath(0, 14, 16.5, { seed: seed + 101, amp: 0.35 });
    content = `
      <g transform="translate(6, 12)">
        <polygon points="-12,-20 0,0 12,-20" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
        <path d="${discD}" fill="#F6B84E" stroke="${INK}" stroke-width="3.0"/>
        <circle cx="0" cy="14" r="9.5" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.0"/>
        <polygon points="0,7.5 2.2,12 7.2,12.5 3.5,15.8 4.4,20.5 0,18 -4.4,20.5 -3.5,15.8 -7.2,12.5 -2.2,12" fill="#FFFDF8"/>
      </g>`;
  }

  return `<g transform="scale(${scale.toFixed(3)})">${content}</g>`;
}

/* -------------------------------------------------------------------------- */
/*  Main Unified Procedural Mascot Actor Factory                              */
/* -------------------------------------------------------------------------- */

/**
 * Create a 陈与小金-inspired Unified Ink-Outline White Hair Boy mascot rig inside `container`.
 * Always renders the 100% cohesive procedural outline mascot (unless `opts.allowLegacyRasterHead === true`).
 */
export function createHeadHandActor(container, opts = {}) {
  const uid = ++rigUidCounter;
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
  });

  rootSvg.innerHTML = `
    <defs>
      <radialGradient id="poc-shadow-${uid}" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="rgba(26, 22, 18, 0.30)"/>
        <stop offset="68%" stop-color="rgba(26, 22, 18, 0.12)"/>
        <stop offset="100%" stop-color="rgba(26, 22, 18, 0)"/>
      </radialGradient>
    </defs>
    <g class="actor-body-layer"></g>
  `;
  container.appendChild(rootSvg);
  const bodyLayer = rootSvg.querySelector('.actor-body-layer');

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
      // Keep Plane 4 strictly in front of Plane 3 (+28px) while minimizing 3D Z-parallax drift from body (z=0)
      transform: 'translate3d(0px, 0px, -32px)',
    });
    foregroundSvg.innerHTML = `
      <defs>
        <filter id="poc-hand-drop-${uid}" x="-30%" y="-30%" width="160%" height="160%">
          <feDropShadow dx="4" dy="8" stdDeviation="6" flood-color="#14110E" flood-opacity="0.26"/>
        </filter>
      </defs>
      <g class="actor-fg-layer" filter="url(#poc-hand-drop-${uid})"></g>
    `;
    fgEl.appendChild(foregroundSvg);
    foregroundLayer = foregroundSvg.querySelector('.actor-fg-layer');
  }

  if (opts.foregroundContainer) {
    setForegroundContainer(opts.foregroundContainer);
  }

  let lastHands = { left: [0, 0], right: [0, 0] };
  let lastPose = null;

  function renderArmAndHand(armIK, handMode, scale, prop, seed, { skipRoot = false } = {}) {
    const { shoulder, ctrl, target, tangentAngleDeg } = armIK;
    let armDrawS = shoulder;
    let armDrawC = ctrl;
    if (skipRoot) {
      const split = splitQuadBezierAt(shoulder, ctrl, target, 0.25);
      armDrawS = split.second[0];
      armDrawC = split.second[1];
    }
    const armD = sketchQuadPath(armDrawS, armDrawC, target, {
      seed,
      amp: 0.65 * scale,
      step: 7 * scale,
    });

    return `
      <g>
        <path d="${armD}" fill="none" stroke="rgba(244, 241, 234, 0.36)" stroke-width="${(7.8 * scale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="${armD}" fill="none" stroke="${INK}" stroke-width="${(4.6 * scale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        <g transform="translate(${target[0].toFixed(2)}, ${target[1].toFixed(2)})">
          ${prop && prop !== 'none' ? buildPropSVG(prop, scale, tangentAngleDeg, seed) : ''}
          ${buildHandSVG(handMode, tangentAngleDeg, scale, seed)}
        </g>
      </g>`;
  }

  function renderArmRootStub(armIK, scale, seed) {
    const { shoulder, ctrl, target } = armIK;
    const split = splitQuadBezierAt(shoulder, ctrl, target, 0.25);
    const stubD = sketchQuadPath(split.first[0], split.first[1], split.first[2], {
      seed,
      amp: 0.45 * scale,
      step: 6 * scale,
    });
    return `
      <path d="${stubD}" fill="none" stroke="rgba(244, 241, 234, 0.16)" stroke-width="${(7.2 * scale).toFixed(2)}" stroke-linecap="round"/>
      <path d="${stubD}" fill="none" stroke="${INK}" stroke-width="${(4.6 * scale).toFixed(2)}" stroke-linecap="round"/>`;
  }

  function setPose(pose = {}) {
    lastPose = pose;
    const x = pose.x ?? opts.x ?? 3000;
    const y = pose.y ?? opts.y ?? 2000;
    const s = pose.scale ?? opts.scale ?? 1.0;
    const headTiltDeg = pose.headTiltDeg ?? 0;
    const expression = pose.expression ?? opts.expression ?? 'deadpan';
    const walkPhase = pose.walkPhase ?? 0;
    const idlePhase = pose.idlePhase ?? 0;
    const boilFrame = pose.boilFrame ?? 0;
    const seed = 11 + (boilFrame % 4) * 1.9;
    const faceDir = pose.faceDir ?? 1;
    const prop = pose.prop ?? 'none';
    const propSide = pose.propSide ?? 'right';
    const fgSide = pose.foregroundHandSide ?? (foregroundLayer ? 'right' : 'none');
    const hat = pose.hat ?? pose.accessory ?? opts.hat ?? opts.accessory ?? 'none';

    const cycle = ((idlePhase % 3.2) + 3.2) % 3.2;
    const blink = pose.blink !== undefined ? Boolean(pose.blink) : idlePhase > 0 && cycle > 3.04 && cycle < 3.18;

    const idleBobY = Math.sin(idlePhase * 3.1) * 3.6 * s;
    const walkBounceY = walkPhase !== 0 ? -Math.abs(Math.sin(walkPhase)) * 9.5 * s : 0;
    const bodyBobY = idleBobY + walkBounceY;

    const legSwingA = Math.sin(walkPhase) * 16 * s;
    const legSwingB = -Math.sin(walkPhase) * 16 * s;
    const footLiftA = Math.max(0, Math.cos(walkPhase)) * 10 * s;
    const footLiftB = Math.max(0, -Math.cos(walkPhase)) * 10 * s;

    // Compact single-silhouette proportions: feet at y, body center at y - 94*s
    const bodyScale = s * 1.24;
    const bodyCenterY = y - 94 * s + bodyBobY;
    const hipY = y - 32 * s + bodyBobY * 0.75;

    // Arms sprout cleanly from the outer left & right flanks of the silhouette (behind cheek outline)
    const leftShoulder = [x - 63 * s, bodyCenterY + 14 * s];
    const rightShoulder = [x + 63 * s, bodyCenterY + 14 * s];

    const defaultLeftHand = [
      x - 90 * s + Math.sin(idlePhase * 2.2) * 4.5 * s,
      y - 54 * s + bodyBobY * 0.5,
    ];
    const defaultRightHand = [
      x + 90 * s + Math.cos(idlePhase * 2.4) * 4.5 * s,
      y - 56 * s + bodyBobY * 0.5,
    ];

    const leftTarget = pose.leftHandTarget ?? defaultLeftHand;
    const rightTarget = pose.rightHandTarget ?? defaultRightHand;
    lastHands = { left: [...leftTarget], right: [...rightTarget] };

    let gazeOffset = [0, 0];
    let lookTarget = pose.gazeTarget ?? null;
    if (!lookTarget) {
      const rDist = Math.hypot(rightTarget[0] - rightShoulder[0], rightTarget[1] - rightShoulder[1]);
      const lDist = Math.hypot(leftTarget[0] - leftShoulder[0], leftTarget[1] - leftShoulder[1]);
      if (rDist > 68 * s && rDist >= lDist) lookTarget = rightTarget;
      else if (lDist > 68 * s) lookTarget = leftTarget;
    }
    if (lookTarget) {
      const gxRaw = lookTarget[0] - x;
      const gyRaw = lookTarget[1] - bodyCenterY;
      const gLen = Math.hypot(gxRaw, gyRaw) || 1;
      const gAmt = Math.min(1, gLen / (160 * s));
      gazeOffset = [(gxRaw / gLen) * 3.4 * gAmt * faceDir, (gyRaw / gLen) * 2.2 * gAmt];
    }

    const leftArmIK = solveElasticArmIK(leftShoulder, leftTarget, 128 * s, -1, s);
    const rightArmIK = solveElasticArmIK(rightShoulder, rightTarget, 128 * s, 1, s);

    const leftHandMode = pose.leftHandMode ?? (prop !== 'none' && propSide === 'left' ? 'grip' : 'open');
    const rightHandMode = pose.rightHandMode ?? (prop !== 'none' && propSide === 'right' ? 'grip' : 'point');

    const leftProp = propSide === 'left' ? prop : 'none';
    const rightProp = propSide === 'right' ? prop : 'none';

    const leftInFg = foregroundLayer && (fgSide === 'left' || fgSide === 'both');
    const rightInFg = foregroundLayer && (fgSide === 'right' || fgSide === 'both');

    const leftArmMarkup = renderArmAndHand(leftArmIK, leftHandMode, s, leftProp, seed + 20, { skipRoot: leftInFg });
    const rightArmMarkup = renderArmAndHand(rightArmIK, rightHandMode, s, rightProp, seed + 40, { skipRoot: rightInFg });

    const shadowW = (54 + Math.abs(bodyBobY) * 0.35) * s;
    const shadowH = 12.5 * s;

    const legLeftD = sketchQuadPath(
      [x - 18 * s, hipY],
      [x - 21 * s + legSwingA * 0.45, y - 16 * s],
      [x - 20 * s + legSwingA, y - 4 * s - footLiftA],
      { seed: seed + 50, amp: 0.42 * s, step: 5 * s },
    );
    const legRightD = sketchQuadPath(
      [x + 18 * s, hipY],
      [x + 21 * s + legSwingB * 0.45, y - 16 * s],
      [x + 20 * s + legSwingB, y - 4 * s - footLiftB],
      { seed: seed + 53, amp: 0.42 * s, step: 5 * s },
    );

    const legsMarkup = `
      <g>
        <path d="${legLeftD}" fill="none" stroke="rgba(244, 241, 234, 0.16)" stroke-width="${(7.4 * s).toFixed(2)}" stroke-linecap="round"/>
        <path d="${legLeftD}" fill="none" stroke="${INK}" stroke-width="${(4.8 * s).toFixed(2)}" stroke-linecap="round"/>
        <ellipse cx="${(x - 24 * s + legSwingA).toFixed(2)}" cy="${(y - 3 * s - footLiftA).toFixed(2)}"
                 rx="${(12.5 * s).toFixed(2)}" ry="${(6.2 * s).toFixed(2)}"
                 fill="${SHOE_DARK}" stroke="rgba(244, 241, 234, 0.22)" stroke-width="${(1.8 * s).toFixed(2)}"/>

        <path d="${legRightD}" fill="none" stroke="rgba(244, 241, 234, 0.16)" stroke-width="${(7.4 * s).toFixed(2)}" stroke-linecap="round"/>
        <path d="${legRightD}" fill="none" stroke="${INK}" stroke-width="${(4.8 * s).toFixed(2)}" stroke-linecap="round"/>
        <ellipse cx="${(x + 24 * s + legSwingB).toFixed(2)}" cy="${(y - 3 * s - footLiftB).toFixed(2)}"
                 rx="${(12.5 * s).toFixed(2)}" ry="${(6.2 * s).toFixed(2)}"
                 fill="${SHOE_DARK}" stroke="rgba(244, 241, 234, 0.22)" stroke-width="${(1.8 * s).toFixed(2)}"/>
      </g>`;

    const useLegacyRaster =
      opts.allowLegacyRasterHead === true && (pose.expressionSrc || opts.expressionMap?.[expression] || opts.headSrc);

    const mascotBodyMarkup = useLegacyRaster
      ? `<image href="${pose.expressionSrc ?? opts.expressionMap?.[expression] ?? opts.headSrc}" x="-84" y="-84" width="168" height="168" preserveAspectRatio="xMidYMid meet"/>`
      : buildWhiteHairBoyHeadSVG(expression, '', {
          mouthState: pose.mouthState,
          rms: pose.rms,
          idlePhase,
          blink,
          gazeOffset,
          hat,
          boilFrame,
          includeCollar: true,
        });

    // Both arms (or proximal stubs for foreground-projected arms) render BEFORE the silhouette
    // so the shoulder joint tucks cleanly behind the cheek outline — zero piercing!
    bodyLayer.innerHTML = `
      <ellipse cx="${x.toFixed(2)}" cy="${(y + 4 * s).toFixed(2)}" rx="${shadowW.toFixed(2)}" ry="${shadowH.toFixed(2)}"
               fill="url(#poc-shadow-${uid})"/>
      ${leftInFg ? renderArmRootStub(leftArmIK, s, seed + 20) : leftArmMarkup}
      ${rightInFg ? renderArmRootStub(rightArmIK, s, seed + 40) : rightArmMarkup}
      ${legsMarkup}
      <g transform="translate(${x.toFixed(2)}, ${bodyCenterY.toFixed(2)}) scale(${(bodyScale * faceDir).toFixed(4)}, ${bodyScale.toFixed(4)}) rotate(${headTiltDeg.toFixed(2)})">
        ${mascotBodyMarkup}
      </g>
    `;

    if (foregroundLayer) {
      foregroundLayer.innerHTML = `
        ${leftInFg ? leftArmMarkup : ''}
        ${rightInFg ? rightArmMarkup : ''}
      `;
    }
  }

  setPose({
    x: opts.x ?? 3000,
    y: opts.y ?? 2000,
    scale: opts.scale ?? 1.0,
    expression: opts.expression ?? 'deadpan',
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

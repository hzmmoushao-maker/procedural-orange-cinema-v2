/**
 * procedural-orange-cinema-v2 — World-Space 6000x4000 2.5D Virtual Optical Camera
 * Deterministic pure-time ES module with spring & AE easing, responsive aspect framing
 * (16:9, 3:4, 9:16), reusable camera grammar builders, velocity telemetry for shutter
 * motion blur, and per-layer tilt-shift depth of field.
 */

export const WORLD_WIDTH = 6000;
export const WORLD_HEIGHT = 4000;
export const WORLD_CENTER = Object.freeze({ x: 3000, y: 2000 });

export const ASPECT_PRESETS = Object.freeze({
  '16:9': Object.freeze({
    id: '16:9',
    width: 1920,
    height: 1080,
    baseScale: 1.0,
    perspectivePx: 1400,
    safeMargin: Object.freeze({ x: 112, y: 74 }),
    label: '16:9 Cinema Landscape',
  }),
  '3:4': Object.freeze({
    id: '3:4',
    width: 1080,
    height: 1440,
    baseScale: 0.72,
    perspectivePx: 1280,
    safeMargin: Object.freeze({ x: 76, y: 120 }),
    label: '3:4 Editorial Portrait',
  }),
  '9:16': Object.freeze({
    id: '9:16',
    width: 1080,
    height: 1920,
    baseScale: 0.68,
    perspectivePx: 1240,
    safeMargin: Object.freeze({ x: 72, y: 184 }),
    label: '9:16 Vertical Shorts',
  }),
});

export const DEFAULT_CAMERA_STATE = Object.freeze({
  x: WORLD_CENTER.x,
  y: WORLD_CENTER.y,
  zoom: 1.0,
  pitch: 0,
  yaw: 0,
  roll: 0,
  focusZ: 0,
  dofPx: 0,
  perspectivePx: 1400,
});

export const clamp01 = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u);
export const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
export const lerp = (a, b, u) => a + (b - a) * u;

/**
 * Resolve viewport metadata from an aspect key ('16:9' | '3:4' | '9:16') or custom rect.
 */
export function resolveViewport(viewportOrAspect = '16:9') {
  if (typeof viewportOrAspect === 'string') {
    return ASPECT_PRESETS[viewportOrAspect] ?? ASPECT_PRESETS['16:9'];
  }
  if (viewportOrAspect && typeof viewportOrAspect === 'object') {
    const preset = ASPECT_PRESETS[viewportOrAspect.aspect ?? viewportOrAspect.id] ?? ASPECT_PRESETS['16:9'];
    const width = viewportOrAspect.width ?? preset.width;
    const height = viewportOrAspect.height ?? preset.height;
    const baseScale = viewportOrAspect.baseScale ?? Math.min(width / 1920, height / 1080) * (width < height ? 1.24 : 1.0);
    return {
      id: viewportOrAspect.id ?? preset.id,
      width,
      height,
      baseScale,
      perspectivePx: viewportOrAspect.perspectivePx ?? preset.perspectivePx,
      safeMargin: viewportOrAspect.safeMargin ?? preset.safeMargin,
      label: viewportOrAspect.label ?? preset.label,
    };
  }
  return ASPECT_PRESETS['16:9'];
}

/**
 * Compute world-space visible bounds and safe framing rectangle for a camera state + aspect.
 */
export function getSafeFrameWorldRect(camState, viewportOrAspect = '16:9') {
  const vp = resolveViewport(viewportOrAspect);
  const cam = { ...DEFAULT_CAMERA_STATE, ...camState };
  const effZoom = Math.max(0.05, cam.zoom * vp.baseScale);
  const visibleW = vp.width / effZoom;
  const visibleH = vp.height / effZoom;
  const marginX = vp.safeMargin.x / effZoom;
  const marginY = vp.safeMargin.y / effZoom;
  return {
    left: cam.x - visibleW * 0.5,
    top: cam.y - visibleH * 0.5,
    width: visibleW,
    height: visibleH,
    safeLeft: cam.x - visibleW * 0.5 + marginX,
    safeTop: cam.y - visibleH * 0.5 + marginY,
    safeWidth: Math.max(100, visibleW - marginX * 2),
    safeHeight: Math.max(100, visibleH - marginY * 2),
    effectiveZoom: effZoom,
  };
}

/**
 * Compute optimal camera zoom so a world-space content box fits comfortably in any aspect.
 */
export function fitWorldSpanZoom(spanW, spanH, viewportOrAspect = '16:9', fillRatio = 0.82) {
  const vp = resolveViewport(viewportOrAspect);
  const usableW = (vp.width - vp.safeMargin.x * 2) * fillRatio;
  const usableH = (vp.height - vp.safeMargin.y * 2) * fillRatio;
  const effZoom = Math.min(usableW / Math.max(1, spanW), usableH / Math.max(1, spanH));
  return clamp(effZoom / vp.baseScale, 0.25, 8.0);
}

/**
 * Exact cubic Bezier `(u) => y` solver using Newton-Raphson + bisection fallback.
 */
export function cubicBezier(x1, y1, x2, y2) {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;
  const sampleX = (s) => ((ax * s + bx) * s + cx) * s;
  const sampleDX = (s) => (3 * ax * s + 2 * bx) * s + cx;
  const sampleY = (s) => ((ay * s + by) * s + cy) * s;

  return (u) => {
    if (u <= 0) return 0;
    if (u >= 1) return 1;
    if (x1 === y1 && x2 === y2) return u;

    let lo = 0;
    let hi = 1;
    let s = u;
    for (let i = 0; i < 6; i++) {
      const err = sampleX(s) - u;
      if (Math.abs(err) < 1e-7) return sampleY(s);
      if (err < 0) lo = s;
      else hi = s;
      const dx = sampleDX(s);
      if (Math.abs(dx) > 1e-6) {
        const next = s - err / dx;
        s = next > lo && next < hi ? next : 0.5 * (lo + hi);
      } else {
        s = 0.5 * (lo + hi);
      }
    }
    for (let i = 0; i < 12; i++) {
      const err = sampleX(s) - u;
      if (Math.abs(err) < 1e-7 || hi - lo < 1e-7) break;
      if (err < 0) lo = s;
      else hi = s;
      s = 0.5 * (lo + hi);
    }
    return sampleY(s);
  };
}

/**
 * Authentic damped harmonic spring curve mapped cleanly onto normalized progress `t ∈ [0, 1]`.
 * Never linear — underdamped values (`damping < 2*sqrt(stiffness*mass)`) produce organic overshoot.
 */
export function springEase(t, stiffness = 180, damping = 16, opts = {}) {
  const u = clamp01(t);
  if (u === 0) return 0;
  if (u === 1) return 1;

  const mass = Math.max(0.1, opts.mass ?? 1.0);
  const k = Math.max(1.0, stiffness);
  const c = Math.max(0.5, damping);
  const omega0 = Math.sqrt(k / mass);
  const zeta = c / (2 * Math.sqrt(k * mass));

  // Scale physical time so the spring settles cleanly inside [0, 1]
  const settleTau = opts.duration ?? Math.max(0.75, Math.min(1.35, 6.2 / Math.max(2.5, zeta * omega0)));
  const tau = u * settleTau;

  let val;
  if (zeta < 0.999) {
    const sq = Math.sqrt(1 - zeta * zeta);
    const wd = omega0 * sq;
    val = 1 - Math.exp(-zeta * omega0 * tau) * (Math.cos(wd * tau) + (zeta / sq) * Math.sin(wd * tau));
  } else if (zeta <= 1.001) {
    val = 1 - Math.exp(-omega0 * tau) * (1 + omega0 * tau);
  } else {
    const sq = Math.sqrt(zeta * zeta - 1);
    const s1 = -omega0 * (zeta - sq);
    const s2 = -omega0 * (zeta + sq);
    val = 1 - (s2 * Math.exp(s1 * tau) - s1 * Math.exp(s2 * tau)) / (s2 - s1);
  }

  // Smooth tail convergence over final 8% so exact boundary val(1) === 1.0 with C1 continuity
  if (u > 0.92) {
    const blend = (u - 0.92) / 0.08;
    const smooth = blend * blend * (3 - 2 * blend);
    val = lerp(val, 1.0, smooth);
  }
  return val;
}

/**
 * After Effects influence-matched easing: `outInf` (outgoing %, 0-100) and `inInf` (incoming %, 0-100).
 * Default (76, 16) produces AE's crisp camera relocation snap.
 */
export function aeEase(t, outInf = 76, inInf = 16) {
  const u = clamp01(t);
  if (u === 0) return 0;
  if (u === 1) return 1;
  const bothUnit = outInf <= 1 && inInf <= 1 && (outInf > 0 || inInf > 0);
  const x1 = clamp(bothUnit ? outInf : outInf / 100, 0.01, 0.99);
  const x2 = clamp(1 - (bothUnit ? inInf : inInf / 100), 0.01, 0.99);
  return cubicBezier(x1, 0, x2, 1)(u);
}

const PORTAL_RUSH_CURVE = cubicBezier(0.86, 0.0, 0.08, 1.0);
const WHIP_SNAP_CURVE = cubicBezier(0.84, 0.0, 0.1, 1.0);

function resolveSegmentEase(kf0, kf1, u) {
  const mode = kf1.ease ?? kf0.easeOut ?? 'ae';
  if (typeof mode === 'function') return mode(u);
  if (mode === 'hold') return u >= 1 ? 1 : 0;
  if (mode === 'linear') return u;
  if (mode === 'spring') {
    return springEase(u, kf1.stiffness ?? 185, kf1.damping ?? 16.5, { duration: kf1.springDuration });
  }
  if (mode === 'portal') return PORTAL_RUSH_CURVE(u);
  if (mode === 'whip') return WHIP_SNAP_CURVE(u);
  return aeEase(u, kf1.outInf ?? 76, kf1.inInf ?? 18);
}

function sampleRawCameraTrack(keyframes, timeS) {
  if (!keyframes || keyframes.length === 0) {
    return { ...DEFAULT_CAMERA_STATE };
  }
  if (keyframes.length === 1 || timeS <= keyframes[0].time) {
    return { ...DEFAULT_CAMERA_STATE, ...keyframes[0] };
  }
  const last = keyframes[keyframes.length - 1];
  if (timeS >= last.time) {
    return { ...DEFAULT_CAMERA_STATE, ...last };
  }

  let idx = 0;
  for (let i = 0; i < keyframes.length - 1; i++) {
    if (timeS >= keyframes[i].time && timeS <= keyframes[i + 1].time) {
      idx = i;
      break;
    }
  }
  const k0 = { ...DEFAULT_CAMERA_STATE, ...keyframes[idx] };
  const k1 = { ...DEFAULT_CAMERA_STATE, ...keyframes[idx + 1] };
  const dur = k1.time - k0.time;
  const u = dur <= 1e-6 ? 1 : clamp01((timeS - k0.time) / dur);
  const e = resolveSegmentEase(k0, k1, u);

  // Arc zoom dip / vertical swoop during large lateral relocations
  const arcBell = Math.sin(Math.PI * clamp01(e));
  const arcZoomDip = (k1.arcZoomDip ?? 0) * arcBell;
  const arcLiftY = (k1.arcLiftY ?? 0) * arcBell;

  return {
    x: lerp(k0.x, k1.x, e),
    y: lerp(k0.y, k1.y, e) + arcLiftY,
    zoom: Math.max(0.08, lerp(k0.zoom, k1.zoom, e) * (1 - arcZoomDip)),
    pitch: lerp(k0.pitch, k1.pitch, e),
    yaw: lerp(k0.yaw, k1.yaw, e),
    roll: lerp(k0.roll, k1.roll, e),
    focusZ: lerp(k0.focusZ, k1.focusZ, e),
    dofPx: lerp(k0.dofPx, k1.dofPx, e),
    perspectivePx: lerp(k0.perspectivePx, k1.perspectivePx, e),
  };
}

/**
 * Evaluate a camera keyframe track at `timeS` and compute instantaneous velocity telemetry
 * for shutter motion blur and dynamic camera banking.
 */
export function evaluateCameraTrack(keyframes, timeS, opts = {}) {
  const dt = opts.dt ?? 1 / 120;
  const state = sampleRawCameraTrack(keyframes, timeS);
  const prev = sampleRawCameraTrack(keyframes, timeS - dt);
  const next = sampleRawCameraTrack(keyframes, timeS + dt);
  const inv = 1 / (2 * dt);

  const vx = (next.x - prev.x) * inv;
  const vy = (next.y - prev.y) * inv;
  const vZoom = (next.zoom - prev.zoom) * inv;
  const vPitch = (next.pitch - prev.pitch) * inv;
  const vYaw = (next.yaw - prev.yaw) * inv;

  // Perceived screen-space pixel speed at current zoom
  const speedPxPerS = Math.hypot(vx * state.zoom, vy * state.zoom) + Math.abs(vZoom) * 620;
  const motionAngleRad = Math.atan2(vy, vx);
  const blurScale = opts.shutterBlurGain ?? 0.011;
  const motionBlurPx = speedPxPerS > 120 ? clamp((speedPxPerS - 120) * blurScale, 0, 26) : 0;
  const recommendedSamples = speedPxPerS > 1600 ? 6 : speedPxPerS > 420 ? 4 : 1;

  return {
    ...state,
    timeS,
    velocity: {
      vx,
      vy,
      vZoom,
      vPitch,
      vYaw,
      speedPxPerS,
      motionAngleRad,
      motionBlurPx,
      recommendedSamples,
    },
  };
}

// ---------------------------------------------------------------------------
// Reusable Camera Grammar Builders
// ---------------------------------------------------------------------------

/**
 * 1. Card Tour Track: Overview -> spring zoom to Card 1 -> lateral pan/whip across Cards -> pull back.
 */
export function buildCardTourTrack(cards, opts = {}) {
  const startTime = opts.startTime ?? 0;
  const aspect = opts.aspect ?? '16:9';
  const overviewHold = opts.overviewHold ?? 0.25;
  const zoomDur = opts.zoomDur ?? 0.62;
  const panDur = opts.panDur ?? 0.55;
  const holdDur = opts.holdDur ?? 0.75;
  const pullBackDur = opts.pullBackDur ?? 0.6;

  if (!cards || cards.length === 0) {
    return [{ time: startTime, ...DEFAULT_CAMERA_STATE }];
  }

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const c of cards) {
    const hw = (c.width ?? 520) * 0.5;
    const hh = (c.height ?? 360) * 0.5;
    minX = Math.min(minX, c.x - hw);
    maxX = Math.max(maxX, c.x + hw);
    minY = Math.min(minY, c.y - hh);
    maxY = Math.max(maxY, c.y + hh);
  }
  const overviewX = opts.overviewX ?? (minX + maxX) * 0.5;
  const overviewY = opts.overviewY ?? (minY + maxY) * 0.5;
  const overviewZoom = opts.overviewZoom ?? fitWorldSpanZoom(maxX - minX + 180, maxY - minY + 180, aspect, 0.85);

  const kfs = [];
  let t = startTime;
  kfs.push({
    time: t,
    x: overviewX,
    y: overviewY,
    zoom: overviewZoom,
    pitch: opts.overviewPitch ?? 4,
    yaw: 0,
    roll: 0,
    focusZ: 0,
    dofPx: 1.5,
  });

  if (overviewHold > 0) {
    t += overviewHold;
    kfs.push({ ...kfs[0], time: t, ease: 'ae' });
  }

  cards.forEach((card, idx) => {
    const moveT = idx === 0 ? (card.moveS ?? zoomDur) : (card.moveS ?? panDur);
    t += moveT;
    const cardZoom = card.zoom ?? fitWorldSpanZoom(card.width ?? 620, card.height ?? 420, aspect, 0.78);
    kfs.push({
      time: t,
      x: card.x,
      y: card.y,
      zoom: cardZoom,
      pitch: card.pitch ?? (idx % 2 === 0 ? 5 : 3),
      yaw: card.yaw ?? (idx % 2 === 0 ? -3.5 : 3.5),
      roll: card.roll ?? 0,
      focusZ: card.z ?? 0,
      dofPx: card.dofPx ?? 4.5,
      ease: idx === 0 ? 'spring' : 'whip',
      stiffness: opts.stiffness ?? 190,
      damping: opts.damping ?? 15.5,
      arcZoomDip: idx > 0 ? 0.12 : 0,
    });

    const hold = card.holdS ?? holdDur;
    if (hold > 0) {
      t += hold;
      // Micro push during hold so camera never locks dead still
      kfs.push({
        time: t,
        x: card.x,
        y: card.y,
        zoom: cardZoom * (opts.microPushRatio ?? 1.03),
        pitch: card.pitch ?? (idx % 2 === 0 ? 5 : 3),
        yaw: card.yaw ?? (idx % 2 === 0 ? -3.5 : 3.5),
        roll: card.roll ?? 0,
        focusZ: card.z ?? 0,
        dofPx: card.dofPx ?? 4.5,
        ease: 'linear',
      });
    }
  });

  if (opts.pullBack !== false) {
    t += pullBackDur;
    kfs.push({
      time: t,
      x: overviewX,
      y: overviewY,
      zoom: overviewZoom,
      pitch: 2,
      yaw: 0,
      roll: 0,
      focusZ: 0,
      dofPx: 1.5,
      ease: 'ae',
      outInf: 72,
      inInf: 22,
    });
  }

  return kfs;
}

/**
 * 2. Macro Document Track: 14-18 deg oblique paper pitch + shallow tilt-shift DOF + line-by-line focus glide.
 */
export function buildMacroDocTrack(lines, opts = {}) {
  const startTime = opts.startTime ?? 0;
  const aspect = opts.aspect ?? '16:9';
  const pitch = clamp(opts.pitch ?? 16, 12, 20);
  const dofPx = opts.dofPx ?? 8.5;
  const baseZoom = opts.zoom ?? fitWorldSpanZoom(opts.lineWidth ?? 860, opts.lineHeight ?? 280, aspect, 0.78);
  const entryDur = opts.entryDur ?? 0.55;
  const stepDur = opts.stepDur ?? 0.42;
  const holdDur = opts.holdDur ?? 0.65;

  if (!lines || lines.length === 0) {
    return [{ time: startTime, ...DEFAULT_CAMERA_STATE, pitch, dofPx }];
  }

  const first = lines[0];
  let t = startTime;
  const kfs = [
    {
      time: t,
      x: opts.entryX ?? first.x - 160,
      y: opts.entryY ?? first.y - 120,
      zoom: baseZoom * 0.76,
      pitch: pitch - 4,
      yaw: opts.yaw ?? -4.5,
      roll: 0,
      focusZ: first.z ?? 0,
      dofPx: dofPx * 0.7,
    },
  ];

  lines.forEach((ln, idx) => {
    t += idx === 0 ? entryDur : (ln.moveS ?? stepDur);
    const yawDir = opts.yaw ?? lerp(-4.5, 3.0, lines.length > 1 ? idx / (lines.length - 1) : 0);
    const zZoom = ln.zoom ?? baseZoom;
    kfs.push({
      time: t,
      x: ln.x,
      y: ln.y,
      zoom: zZoom,
      pitch,
      yaw: yawDir,
      roll: ln.roll ?? 0,
      focusZ: ln.z ?? 0,
      dofPx,
      ease: 'ae',
      outInf: 70,
      inInf: 26,
    });
    const hold = ln.holdS ?? holdDur;
    if (hold > 0) {
      t += hold;
      kfs.push({
        time: t,
        x: ln.x + (opts.glideDriftX ?? 26),
        y: ln.y,
        zoom: zZoom * 1.035,
        pitch,
        yaw: yawDir + 0.6,
        roll: ln.roll ?? 0,
        focusZ: ln.z ?? 0,
        dofPx,
        ease: 'linear',
      });
    }
  });

  return kfs;
}

/**
 * 3. Whip-Pan Track: Continuous fast tabletop whip-pan with peak velocity signal for shutter blur.
 */
export function buildWhipPanTrack(fromPos, toPos, opts = {}) {
  const startTime = opts.startTime ?? 0;
  const dur = opts.duration ?? 0.42;
  const dx = (toPos.x ?? 0) - (fromPos.x ?? 0);
  const bankSign = dx === 0 ? 0 : -Math.sign(dx);
  const bankRoll = opts.bankRoll ?? 2.4 * bankSign;
  const zoomA = fromPos.zoom ?? 1.0;
  const zoomB = toPos.zoom ?? 1.0;
  const midT = startTime + dur * 0.48;

  return [
    {
      time: startTime,
      x: fromPos.x,
      y: fromPos.y,
      zoom: zoomA,
      pitch: fromPos.pitch ?? 5,
      yaw: fromPos.yaw ?? 0,
      roll: fromPos.roll ?? 0,
      focusZ: fromPos.focusZ ?? 0,
      dofPx: fromPos.dofPx ?? 3,
    },
    {
      time: midT,
      x: lerp(fromPos.x, toPos.x, 0.52),
      y: lerp(fromPos.y, toPos.y, 0.52) - (opts.arcLift ?? 28),
      zoom: Math.min(zoomA, zoomB) * (1 - (opts.midZoomDip ?? 0.12)),
      pitch: lerp(fromPos.pitch ?? 5, toPos.pitch ?? 5, 0.5),
      yaw: bankSign * 4.2,
      roll: bankRoll,
      focusZ: lerp(fromPos.focusZ ?? 0, toPos.focusZ ?? 0, 0.5),
      dofPx: 2,
      ease: 'whip',
      outInf: 88,
      inInf: 8,
    },
    {
      time: startTime + dur,
      x: toPos.x,
      y: toPos.y,
      zoom: zoomB,
      pitch: toPos.pitch ?? 5,
      yaw: toPos.yaw ?? 0,
      roll: toPos.roll ?? 0,
      focusZ: toPos.focusZ ?? 0,
      dofPx: toPos.dofPx ?? 3,
      ease: 'spring',
      stiffness: opts.settleStiffness ?? 220,
      damping: opts.settleDamping ?? 18,
    },
  ];
}

/**
 * 4. Crash Portal Track: Accelerating dive into a hero color block or screen target.
 */
export function buildCrashPortalTrack(targetPos, opts = {}) {
  const startTime = opts.startTime ?? 0;
  const dur = opts.duration ?? 0.55;
  const startPos = opts.fromPos ?? { x: targetPos.x, y: targetPos.y, zoom: 1.0, pitch: 4 };
  const endZoom = opts.endZoom ?? 5.6;

  return [
    {
      time: startTime,
      x: startPos.x,
      y: startPos.y,
      zoom: startPos.zoom ?? 1.0,
      pitch: startPos.pitch ?? 4,
      yaw: startPos.yaw ?? 0,
      roll: startPos.roll ?? 0,
      focusZ: startPos.focusZ ?? 0,
      dofPx: 2,
    },
    {
      time: startTime + dur * 0.28,
      x: lerp(startPos.x, targetPos.x, 0.25),
      y: lerp(startPos.y, targetPos.y, 0.25),
      zoom: (startPos.zoom ?? 1.0) * 0.94,
      pitch: lerp(startPos.pitch ?? 4, 0, 0.35),
      yaw: 0,
      roll: 0,
      focusZ: targetPos.focusZ ?? 0,
      dofPx: 1,
      ease: 'ae',
      outInf: 45,
      inInf: 40,
    },
    {
      time: startTime + dur,
      x: targetPos.x,
      y: targetPos.y,
      zoom: endZoom,
      pitch: 0,
      yaw: 0,
      roll: opts.endRoll ?? 0,
      focusZ: targetPos.focusZ ?? 0,
      dofPx: 0,
      ease: 'portal',
    },
  ];
}

/**
 * 5. Drawer Split Track: Pushes gently into the visible screencast area opposite the sliding
 * frosted theory drawer while raising background depth blur.
 */
export function buildDrawerSplitTrack(screenRect, drawerSide = 'right', opts = {}) {
  const startTime = opts.startTime ?? 0;
  const dur = opts.duration ?? 0.65;
  const aspect = opts.aspect ?? '16:9';
  const shiftSign = drawerSide === 'right' ? -1 : 1;
  const cx = screenRect.x ?? WORLD_CENTER.x;
  const cy = screenRect.y ?? WORLD_CENTER.y;
  const w = screenRect.width ?? 1280;
  const h = screenRect.height ?? 720;

  const startZoom = opts.startZoom ?? fitWorldSpanZoom(w, h, aspect, 0.86);
  const endZoom = opts.endZoom ?? startZoom * (aspect === '16:9' ? 1.18 : 1.12);
  const offsetX = shiftSign * (opts.shiftX ?? (aspect === '16:9' ? 210 : 95));

  return [
    {
      time: startTime,
      x: cx,
      y: cy,
      zoom: startZoom,
      pitch: 2,
      yaw: 0,
      roll: 0,
      focusZ: 0,
      dofPx: 0,
    },
    {
      time: startTime + dur,
      x: cx - offsetX * 0.65,
      y: cy + (opts.shiftY ?? -18),
      zoom: endZoom,
      pitch: 4,
      yaw: shiftSign * -4.5,
      roll: 0,
      focusZ: 24,
      dofPx: opts.dofPx ?? 7,
      ease: 'spring',
      stiffness: 175,
      damping: 19,
    },
  ];
}

/**
 * 6. Horizon Scroll Track: Continuous warm-paper ground horizon horizontal track across stations.
 */
export function buildHorizonScrollTrack(stations, opts = {}) {
  const startTime = opts.startTime ?? 0;
  const aspect = opts.aspect ?? '16:9';
  const moveDur = opts.moveDur ?? 0.72;
  const holdDur = opts.holdDur ?? 0.6;
  const pitch = opts.pitch ?? 5.5;

  if (!stations || stations.length === 0) {
    return [{ time: startTime, ...DEFAULT_CAMERA_STATE, pitch }];
  }

  let t = startTime;
  const kfs = [];
  stations.forEach((st, idx) => {
    const z = st.zoom ?? fitWorldSpanZoom(st.width ?? 900, st.height ?? 560, aspect, 0.8);
    if (idx === 0) {
      kfs.push({
        time: t,
        x: st.x,
        y: st.y,
        zoom: z,
        pitch,
        yaw: st.yaw ?? -2.5,
        roll: 0,
        focusZ: st.z ?? 0,
        dofPx: st.dofPx ?? 3.5,
      });
    } else {
      t += st.moveS ?? moveDur;
      kfs.push({
        time: t,
        x: st.x,
        y: st.y,
        zoom: z,
        pitch,
        yaw: st.yaw ?? (idx % 2 === 0 ? -2 : 2),
        roll: 0,
        focusZ: st.z ?? 0,
        dofPx: st.dofPx ?? 3.5,
        ease: 'ae',
        outInf: 72,
        inInf: 24,
        arcZoomDip: 0.06,
      });
    }

    const hold = st.holdS ?? holdDur;
    if (hold > 0) {
      t += hold;
      kfs.push({
        time: t,
        x: st.x + (opts.driftX ?? 34),
        y: st.y,
        zoom: z * 1.025,
        pitch,
        yaw: (st.yaw ?? 0) + 0.5,
        roll: 0,
        focusZ: st.z ?? 0,
        dofPx: st.dofPx ?? 3.5,
        ease: 'linear',
      });
    }
  });
  return kfs;
}

// ---------------------------------------------------------------------------
// DOM / Stage Projection & Depth-of-Field Helpers
// ---------------------------------------------------------------------------

/**
 * Apply exact 2.5D virtual optical camera matrix to a 6000x4000 `.stage-world` element.
 * Transform order (right-to-left):
 *   1. Translate focal point (cam.x, cam.y) to origin
 *   2. Rotate 3D axes (pitch X, yaw Y, roll Z)
 *   3. Scale by responsive aspect effectiveZoom
 *   4. Translate to viewport center (vw/2, vh/2)
 */
export function applyCameraToStage(stageEl, camState, viewportOrAspect = '16:9') {
  const vp = resolveViewport(viewportOrAspect);
  const cam = { ...DEFAULT_CAMERA_STATE, ...camState };
  const effZoom = Math.max(0.05, cam.zoom * vp.baseScale);

  const transform =
    `translate3d(${(vp.width * 0.5).toFixed(2)}px, ${(vp.height * 0.5).toFixed(2)}px, 0px) ` +
    `scale3d(${effZoom.toFixed(5)}, ${effZoom.toFixed(5)}, ${effZoom.toFixed(5)}) ` +
    `rotateX(${cam.pitch.toFixed(3)}deg) ` +
    `rotateY(${cam.yaw.toFixed(3)}deg) ` +
    `rotateZ(${cam.roll.toFixed(3)}deg) ` +
    `translate3d(${(-cam.x).toFixed(2)}px, ${(-cam.y).toFixed(2)}px, 0px)`;

  if (stageEl) {
    stageEl.style.width = `${WORLD_WIDTH}px`;
    stageEl.style.height = `${WORLD_HEIGHT}px`;
    stageEl.style.transformOrigin = '0 0';
    stageEl.style.transformStyle = 'preserve-3d';
    stageEl.style.transform = transform;

    const parent = stageEl.parentElement;
    if (parent) {
      parent.style.perspective = `${Math.round(cam.perspectivePx ?? vp.perspectivePx)}px`;
      parent.style.perspectiveOrigin = '50% 50%';
    }
  }

  return {
    viewport: vp,
    effectiveZoom: effZoom,
    transform,
  };
}

/**
 * Apply shallow tilt-shift optical Depth of Field blur to a 2.5D layer based on `|layerZ - focusZ|`.
 */
export function applyDepthBlur(layerEl, layerZ, camState, opts = {}) {
  if (!layerEl) return 0;
  const focusZ = camState?.focusZ ?? 0;
  const maxDofPx = camState?.dofPx ?? 0;
  if (maxDofPx <= 0.05) {
    layerEl.style.filter = opts.extraFilter ? opts.extraFilter : '';
    return 0;
  }
  const deadZone = opts.deadZone ?? 35;
  const falloffRange = opts.falloffRange ?? 220;
  const dist = Math.max(0, Math.abs(layerZ - focusZ) - deadZone);
  const ratio = clamp01(dist / falloffRange);
  const blurPx = ratio * maxDofPx;
  const extra = opts.extraFilter ? ` ${opts.extraFilter}` : '';
  layerEl.style.filter = blurPx > 0.12 ? `blur(${blurPx.toFixed(2)}px)${extra}` : (opts.extraFilter ?? '');
  return blurPx;
}

/**
 * procedural-orange-cinema v3.2 — Deterministic After Effects Motion Expression Library
 * Zero-dependency pure-time ES module (`f(t)` — no Math.random, no mutable state).
 */

export const clamp01 = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u);
export const lerp = (a, b, u) => a + (b - a) * u;
export const windowU = (t, startS, durS) =>
  durS <= 0 ? (t >= startS ? 1 : 0) : clamp01((t - startS) / durS);

/**
 * Exact cubic Bezier `(u) => y` using Newton-Raphson (6 iterations) + bisection fallback.
 */
export function cubicBezier(x1, y1, x2, y2) {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const sampleX = (s) => ((ax * s + bx) * s + cx) * s;
  const sampleDX = (s) => (3 * ax * s + 2 * bx) * s + cx;
  const sampleY = (s) => ((ay * s + by) * s + cy) * s;

  return (u) => {
    if (u <= 0) return 0;
    if (u >= 1) return 1;
    if (x1 === y1 && x2 === y2) return u;

    let lo = 0, hi = 1, s = u;
    for (let i = 0; i < 6; i++) {
      const err = sampleX(s) - u;
      if (Math.abs(err) < 1e-7) return sampleY(s);
      if (err < 0) lo = s; else hi = s;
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
      if (err < 0) lo = s; else hi = s;
      s = 0.5 * (lo + hi);
    }
    return sampleY(s);
  };
}

export const AE_CURVES = Object.freeze({
  cameraRelocate: cubicBezier(0.76, 0.0, 0.16, 1.0),
  cameraSnap: cubicBezier(0.84, 0.0, 0.1, 1.0),
  cardPop: cubicBezier(0.16, 1.0, 0.28, 1.0),
  bounceIn: cubicBezier(0.28, 0.0, 0.78, 0.55),
  heavyDrop: cubicBezier(0.55, 0.05, 0.72, 0.2),
  portalRush: cubicBezier(0.86, 0.0, 0.08, 1.0),
});

/** Dan Ebberts velocity-preserving AE inertial bounce (continuous position & velocity at `t1`). */
export function aeInertialBounce(
  t, t0, t1,
  { from = 0, to = 1, curve = AE_CURVES.bounceIn, amp = 0.55, freq = 2.1, decay = 6.5 } = {},
) {
  if (t <= t0) return from;
  const dur = t1 - t0;
  if (dur <= 0) return to;
  if (t <= t1) return lerp(from, to, curve((t - t0) / dur));

  const dt = t - t1;
  if (decay * dt > 12) return to;
  const eps = Math.min(0.002, dur * 0.01);
  const v0 = (to - lerp(from, to, curve((dur - eps) / dur))) / eps;
  const w = freq * 2 * Math.PI;
  return w === 0 ? to : to + (amp * v0 * Math.sin(w * dt)) / (Math.exp(decay * dt) * w);
}

/** Gravitational drop + parabolic bounce sequence, guaranteed `>= 0`. */
export function aeFloorBounce(
  t, t0, dropDur,
  { height = 1.0, restitution = 0.44, maxBounces = 3 } = {},
) {
  if (t <= t0) return height;
  if (dropDur <= 0) return 0;
  const dt = t - t0;
  if (dt <= dropDur) {
    const u = dt / dropDur;
    return Math.max(0, height * (1 - u * u));
  }
  let rem = dt - dropDur;
  for (let k = 1; k <= maxBounces; k++) {
    const tk = 2 * dropDur * Math.pow(restitution, k);
    if (rem <= tk) {
      const s = rem / tk;
      return Math.max(0, 4 * height * Math.pow(restitution, 2 * k) * s * (1 - s));
    }
    rem -= tk;
  }
  return 0;
}

/** Central-difference velocity sampler for scalar or numeric-array `fn(t)`. */
export function sampleVelocity(fn, t, dt = 1 / 120) {
  const a = fn(t + dt), b = fn(t - dt), inv = 1 / (2 * dt);
  return Array.isArray(a) ? a.map((v, i) => (v - b[i]) * inv) : (a - b) * inv;
}

/** Couples instantaneous velocity to gimbal bank, area-preserving stretch, and FOV boost. */
export function velocityCoupled(
  fn, t,
  {
    tiltGain = 0.06, maxTilt = 0.18, stretchGain = 0.015, maxStretch = 0.06,
    fovGain = 0.55, maxFovBoost = 4.5, baseFov = 44, dt = 1 / 120,
  } = {},
) {
  const value = fn(t);
  const velocity = sampleVelocity(fn, t, dt);
  const vx = Array.isArray(velocity) ? (velocity[0] ?? 0) : velocity;
  const speed = Array.isArray(velocity) ? Math.hypot(...velocity) : Math.abs(velocity);
  const rawBank = Math.min(maxTilt, Math.max(-maxTilt, -vx * tiltGain));
  const bankRad = rawBank === 0 ? 0 : rawBank;
  const stretch = Math.min(maxStretch, speed * stretchGain);
  const scaleX = 1 + stretch;
  return {
    value, velocity, speed, bankRad, scaleX, scaleY: 1 / scaleX,
    fov: baseFov + Math.min(maxFovBoost, speed * fovGain),
  };
}

/** AE `valueAtTime(time - delay * index)` follow-delay helper. */
export const followDelay = (fn, t, index, delayS = 0.055) => fn(t - index * delayS);

/** Decoupled camera body + gaze target rig interpolation with arc lift, bank, and FOV boost. */
export function aeCameraRigPose(
  t, t0, dur, poseA, poseB,
  {
    posCurve = AE_CURVES.cameraRelocate, targetCurve = AE_CURVES.cameraSnap,
    targetLead = 0.08, arcLift = 0.0, bankGain = 0.035, maxBankRad = 0.075,
    fovBoostDeg = 3.2, baseFov = 44,
  } = {},
) {
  const u = windowU(t, t0, dur);
  const uPos = posCurve(u);
  const atRest = u <= 0 || u >= 1;
  const uTgt = targetCurve(clamp01(u + (atRest ? 0 : targetLead * Math.sin(Math.PI * u))));
  const lift = atRest ? 0 : Math.sin(Math.PI * uPos) * arcLift;

  const pos = [
    lerp(poseA.pos[0], poseB.pos[0], uPos),
    lerp(poseA.pos[1], poseB.pos[1], uPos) + lift,
    lerp(poseA.pos[2], poseB.pos[2], uPos),
  ];
  const target = [
    lerp(poseA.target[0], poseB.target[0], uTgt),
    lerp(poseA.target[1], poseB.target[1], uTgt),
    lerp(poseA.target[2], poseB.target[2], uTgt),
  ];
  const normSpeed = atRest
    ? 0
    : clamp01((posCurve(clamp01(u + 0.005)) - posCurve(clamp01(u - 0.005))) / 0.01 / 2.6);
  const dx = poseB.pos[0] - poseA.pos[0];
  const rawBank = atRest
    ? 0
    : Math.min(maxBankRad, Math.max(-maxBankRad, -Math.tanh(dx * 0.5) * bankGain * normSpeed));
  const roll = lerp(poseA.roll ?? 0, poseB.roll ?? 0, uPos) + (rawBank === 0 ? 0 : rawBank);
  const fov = lerp(poseA.fov ?? baseFov, poseB.fov ?? baseFov, uPos) + fovBoostDeg * normSpeed;
  return { pos, target, roll, fov, u, normSpeed };
}

/** Strictly impact-triggered decaying multi-harmonic camera shake (zero idle oscillation). */
export function impactDecayShake(
  t, tImpact, { amp = 0.04, freq1 = 19, freq2 = 31, decay = 15, phase = 0.7 } = {},
) {
  const dt = t - tImpact;
  if (dt < 0 || decay * dt > 10) return { x: 0, y: 0, roll: 0 };
  const env = amp * Math.exp(-decay * dt);
  const w1 = freq1 * 2 * Math.PI, w2 = freq2 * 2 * Math.PI;
  return {
    x: env * (0.65 * Math.sin(w1 * dt) + 0.35 * Math.sin(w2 * dt + phase)),
    y: env * (0.65 * Math.cos(w1 * dt + phase * 0.5) + 0.35 * Math.sin(w2 * dt * 1.13)),
    roll: env * 0.5 * Math.sin(w1 * dt * 0.85 + phase),
  };
}

/** Perceptible subtle unidirectional push-in strictly for brief reading holds (<= 1.2s); never use to pad multi-second static subjects. */
export const uniMicroPush = (baseDist, elapsedS, rate = 0.06) =>
  baseDist * Math.exp(-rate * Math.max(0, elapsedS));

/** Monotonic C1-smooth S-curve easing for numeric counters on [0, 1]. */
export const pchipCounter = (u) => {
  const c = clamp01(u);
  return c * c * c * (c * (c * 6 - 15) + 10);
};

// --- Node-only CLI self-test (never references `process` when imported in browser) ---
if (
  typeof process !== 'undefined' &&
  process.argv?.[1]?.endsWith('ae_expressions.mjs') &&
  process.argv.includes('--self-test')
) {
  const { default: assert } = await import('node:assert/strict');
  const near = (a, b, eps = 1e-4, msg) => assert.ok(Math.abs(a - b) <= eps, msg ?? `${a} != ${b}`);

  assert.equal(clamp01(-0.5), 0);
  assert.equal(clamp01(1.5), 1);
  near(lerp(10, 20, 0.25), 12.5);
  near(windowU(1.5, 1.0, 2.0), 0.25);

  for (const [name, fn] of Object.entries(AE_CURVES)) {
    assert.equal(fn(0), 0, `${name}(0)`);
    assert.equal(fn(1), 1, `${name}(1)`);
    for (let i = 0; i <= 20; i++) assert.ok(Number.isFinite(fn(i / 20)), `${name} finite`);
  }

  const bOpts = { from: 0, to: 100 };
  assert.equal(aeInertialBounce(0.5, 1.0, 1.5, bOpts), 0);
  assert.equal(aeInertialBounce(1.5, 1.0, 1.5, bOpts), 100);
  near(aeInertialBounce(1.5001, 1.0, 1.5, bOpts), 100, 0.15, 'pos continuity');
  const vL = (100 - aeInertialBounce(1.499, 1.0, 1.5, bOpts)) / 0.001;
  const vR = (aeInertialBounce(1.501, 1.0, 1.5, bOpts) - 100) / 0.001;
  near(vR, vL * 0.55, Math.abs(vL) * 0.05, 'velocity continuity scaled by amp');
  let peakOvershoot = 100;
  for (let tt = 1.5; tt <= 2.2; tt += 0.005) peakOvershoot = Math.max(peakOvershoot, aeInertialBounce(tt, 1.0, 1.5, bOpts));
  assert.ok(peakOvershoot > 105 && peakOvershoot < 125, `default overshoot in 5-25% range: ${peakOvershoot}`);
  assert.equal(aeInertialBounce(5.0, 1.0, 1.5, bOpts), 100);

  assert.equal(aeFloorBounce(0.0, 0.5, 0.4, { height: 2 }), 2);
  for (let t = 0.5; t <= 2.5; t += 0.02) assert.ok(aeFloorBounce(t, 0.5, 0.4, { height: 2 }) >= 0);
  assert.equal(aeFloorBounce(3.0, 0.5, 0.4, { height: 2 }), 0);

  const vel = sampleVelocity((t) => [t * 2, t * 3, 0], 1.0);
  near(vel[0], 2); near(vel[1], 3);
  const restVC = velocityCoupled(() => [1, 2, 3], 0.5, { baseFov: 44 });
  assert.equal(restVC.bankRad, 0); assert.equal(restVC.fov, 44); assert.equal(restVC.scaleX, 1);

  assert.equal(followDelay((t) => t * 10, 2.0, 3, 0.1), 17);

  const pA = { pos: [0, 1, 5], target: [0, 0, 0], roll: 0, fov: 40 };
  const pB = { pos: [4, 2, 3], target: [2, 1, 0], roll: 0.1, fov: 50 };
  const r0 = aeCameraRigPose(1.0, 1.0, 1.2, pA, pB, { arcLift: 0.5 });
  const r1 = aeCameraRigPose(2.2, 1.0, 1.2, pA, pB, { arcLift: 0.5 });
  assert.deepEqual(r0.pos, pA.pos); assert.deepEqual(r0.target, pA.target);
  assert.equal(r0.roll, 0); assert.equal(r0.fov, 40);
  assert.deepEqual(r1.pos, pB.pos); assert.deepEqual(r1.target, pB.target);
  near(r1.roll, 0.1); near(r1.fov, 50);

  assert.deepEqual(impactDecayShake(0.99, 1.0), { x: 0, y: 0, roll: 0 });
  const s04 = impactDecayShake(1.4, 1.0, { amp: 0.04, decay: 15 });
  assert.ok(Math.abs(s04.x) < 0.001 && Math.abs(s04.y) < 0.001);

  assert.equal(uniMicroPush(5, 0), 5);
  assert.ok(uniMicroPush(5, 2) < 5);
  assert.equal(pchipCounter(0), 0); assert.equal(pchipCounter(1), 1);

  console.log('ae_expressions.mjs --self-test: ALL PASSED');
}

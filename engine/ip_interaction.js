/**
 * procedural-orange-cinema-v2 — Zero-站桩 2D IP × UI Interaction Layer
 *   - createInteractiveZSandwich : True 4-plane 3D Z-layering (backUI / ipBody / activeUI / frontHand)
 *   - animatePropHandoff         : Physical card detachment from IP hand to stage with spring & blur
 *   - createFrostedTheoryDrawer  : Cat-Senior frosted glass theory drawer + animated live vector curve
 *   - createAvatarBadgePIP       : Optional corner speaking badge with VO-driven 4-state lip-sync & blink
 *   - createSpeaking2DActor      : Full 2D actor wrapper with lip-sync, natural blink & alive Lissajous idle
 */

import { springEase, aeEase, clamp01, lerp, applyDepthBlur } from './camera25d.js';
import { buildWhiteHairBoyHeadSVG } from './head_hand_rig.js';

const BLAZE_ORANGE = '#F25114';
const MOUTH_STATES = ['closed', 'small', 'open', 'wide_o'];

const PIP_DEFAULT_ANCHORS = {
  neutral: { x: 0.461, y: 0.750, widthRatio: 0.23, rotateDeg: -2.0 },
  drowsy: { x: 0.461, y: 0.744, widthRatio: 0.24, rotateDeg: -2.0 },
  embarrassed: { x: 0.466, y: 0.738, widthRatio: 0.26, rotateDeg: -2.0 },
  annoyed: { x: 0.480, y: 0.722, widthRatio: 0.28, rotateDeg: -3.0 },
  surprised: { x: 0.472, y: 0.736, widthRatio: 0.23, rotateDeg: -2.0 },
  skeptical: { x: 0.464, y: 0.732, widthRatio: 0.23, rotateDeg: -2.0 },
  yawning: { x: 0.476, y: 0.708, widthRatio: 0.29, rotateDeg: -2.0 },
  faint_smile: { x: 0.480, y: 0.706, widthRatio: 0.30, rotateDeg: -2.0 },
};

const ACTOR_DEFAULT_ANCHORS = {
  front: { x: 0.422, y: 0.231, widthRatio: 0.155, rotateDeg: -3.5 },
  acc_headphones: { x: 0.436, y: 0.355, widthRatio: 0.150, rotateDeg: -3.5 },
  acc_glasses_coffee: { x: 0.452, y: 0.356, widthRatio: 0.155, rotateDeg: -3.5 },
  acc_hoodie: { x: 0.454, y: 0.358, widthRatio: 0.195, rotateDeg: -3.0 },
  acc_lanyard_tablet: { x: 0.412, y: 0.372, widthRatio: 0.155, rotateDeg: -3.5 },
  act_card_toss: { x: 0.395, y: 0.302, widthRatio: 0.158, rotateDeg: -8.0 },
  act_drag_pull: { x: 0.332, y: 0.302, widthRatio: 0.160, rotateDeg: -10.0 },
  act_magnifier: { x: 0.415, y: 0.478, widthRatio: 0.140, rotateDeg: -2.0 },
  act_window_peek: { x: 0.470, y: 0.831, widthRatio: 0.118, rotateDeg: -2.0 },
};

function isImagePath(val) {
  return typeof val === 'string' && (val.includes('/') || val.includes('.') || val.startsWith('data:'));
}

function inferBlinkSrc(src) {
  if (!isImagePath(src) || src.startsWith('data:')) return null;
  if (src.endsWith('_blink.png')) return src;
  if (src.endsWith('.png')) return src.slice(0, -4) + '_blink.png';
  return null;
}

function inferAnchorFromSrc(src, table, fallback) {
  if (typeof src !== 'string') return fallback;
  const fname = src.split('/').pop()?.split('?')[0] ?? '';
  const stem = fname.replace(/_avatar(_blink)?\.png$/i, '').replace(/(_blink)?\.png$/i, '');
  return table[stem] ?? fallback;
}

export function deriveMouthStateFromRms(t = 0, rmsLevel = 0) {
  const rms = clamp01(rmsLevel);
  if (rms < 0.045) return 'closed';
  const stepIdx = Math.max(0, Math.floor((Number(t) || 0) * 10));
  const syllableMod = 0.72 + 0.36 * Math.abs(Math.sin(stepIdx * 2.17 + 0.4));
  const eff = clamp01(rms * syllableMod);
  let code = eff >= 0.72 ? 3 : eff >= 0.28 ? 2 : 1;
  // Deterministic 1-step flap dip between repeated open/wide_o syllables so the jaw visibly moves
  if (stepIdx > 0 && (code === 2 || code === 3)) {
    const prevMod = 0.72 + 0.36 * Math.abs(Math.sin((stepIdx - 1) * 2.17 + 0.4));
    const prevEff = clamp01(rms * prevMod);
    const prevCode = prevEff >= 0.72 ? 3 : prevEff >= 0.28 ? 2 : 1;
    if (prevCode === code && stepIdx % 2 === 1) {
      code = 1;
    }
  }
  return MOUTH_STATES[code];
}

export function isNaturalBlinkAtTime(t = 0, periodSec = 3.2, blinkDurSec = 0.13) {
  const sec = Math.max(0, Number(t) || 0);
  if (sec < 0.4) return false;
  return (sec % periodSec) >= (periodSec - blinkDurSec);
}

function createMouthStack(mouthDir, anchor) {
  const dir = String(mouthDir || '../assets/ip/mouths').replace(/\/+$/, '');
  const imgs = {};
  for (const state of MOUTH_STATES) {
    const img = document.createElement('img');
    img.src = `${dir}/mouth_${state}.png`;
    img.alt = '';
    img.draggable = false;
    Object.assign(img.style, {
      position: 'absolute',
      left: `${(anchor.x * 100).toFixed(3)}%`,
      top: `${(anchor.y * 100).toFixed(3)}%`,
      width: `${(anchor.widthRatio * 100).toFixed(3)}%`,
      aspectRatio: '256 / 192',
      height: 'auto',
      transformOrigin: '50% 31.25%',
      transform: `translate(-50%, -31.25%) rotate(${anchor.rotateDeg ?? 0}deg)`,
      opacity: state === 'closed' ? '1' : '0',
      pointerEvents: 'none',
      userSelect: 'none',
      display: 'block',
    });
    imgs[state] = img;
  }
  return imgs;
}

function updateMouthStack(mouthImgs, anchor, activeMouth, rmsLevel, enabled) {
  const level = clamp01(rmsLevel);
  const jawStretchY = !enabled || activeMouth === 'closed' ? 1 : 1 + level * 0.035;
  const jawSquashX = !enabled || activeMouth === 'closed' ? 1 : 1 - level * 0.014;
  const rot = anchor.rotateDeg ?? 0;

  for (const state of MOUTH_STATES) {
    const img = mouthImgs[state];
    if (!img) continue;
    img.style.left = `${(anchor.x * 100).toFixed(3)}%`;
    img.style.top = `${(anchor.y * 100).toFixed(3)}%`;
    img.style.width = `${(anchor.widthRatio * 100).toFixed(3)}%`;
    img.style.transform =
      `translate(-50%, -31.25%) rotate(${rot}deg) ` +
      `scale(${jawSquashX.toFixed(4)}, ${jawStretchY.toFixed(4)})`;
    img.style.opacity = enabled && state === activeMouth ? '1' : '0';
  }
}

function makePlaneEl(className, zPx, worldW, worldH, existingEl = null) {
  const plane = existingEl ?? document.createElement('div');
  plane.classList.add('poc-z-plane', className);
  Object.assign(plane.style, {
    position: 'absolute',
    left: '0',
    top: '0',
    width: `${worldW}px`,
    height: `${worldH}px`,
    transformStyle: 'preserve-3d',
    transform: `translate3d(0px, 0px, ${zPx}px)`,
    pointerEvents: 'none',
  });
  return plane;
}

/**
 * 4-Plane Z-Sandwich so IP foreground hand/prop sits IN FRONT of active 2.5D UI while IP body
 * stands behind/beside it:
 *   Plane 1 (z = -64px): backUI
 *   Plane 2 (z =   0px): ipBodyEl
 *   Plane 3 (z = +28px): activeUIEl
 *   Plane 4 (z = +62px): frontHandEl
 */
export function createInteractiveZSandwich(stageEl, opts = {}) {
  const worldW = opts.worldWidth ?? 6000;
  const worldH = opts.worldHeight ?? 4000;
  const z = {
    back: opts.zPlanes?.back ?? -64,
    ipBody: opts.zPlanes?.ipBody ?? 0,
    activeUI: opts.zPlanes?.activeUI ?? 28,
    frontHand: opts.zPlanes?.frontHand ?? 62,
  };

  const root = document.createElement('div');
  root.className = 'poc-z-sandwich';
  Object.assign(root.style, {
    position: 'absolute',
    left: '0',
    top: '0',
    width: `${worldW}px`,
    height: `${worldH}px`,
    transformStyle: 'preserve-3d',
    pointerEvents: 'none',
  });

  const backPlane = makePlaneEl('poc-plane-back-ui', z.back, worldW, worldH, opts.backUI);
  const ipBodyPlane = makePlaneEl('poc-plane-ip-body', z.ipBody, worldW, worldH, opts.ipBodyEl);
  const activeUIPlane = makePlaneEl('poc-plane-active-ui', z.activeUI, worldW, worldH, opts.activeUIEl);
  const frontHandPlane = makePlaneEl('poc-plane-front-hand', z.frontHand, worldW, worldH, opts.frontHandEl);

  root.append(backPlane, ipBodyPlane, activeUIPlane, frontHandPlane);
  if (stageEl) stageEl.appendChild(root);

  return {
    root,
    backPlane,
    ipBodyPlane,
    activeUIPlane,
    frontHandPlane,
    zPlanes: z,
    bindActor(actor) {
      if (actor && typeof actor.setForegroundContainer === 'function') {
        actor.setForegroundContainer(frontHandPlane);
      }
    },
    applyDOF(camState) {
      applyDepthBlur(backPlane, z.back, camState);
      applyDepthBlur(ipBodyPlane, z.ipBody, camState);
      applyDepthBlur(activeUIPlane, z.activeUI, camState);
      applyDepthBlur(frontHandPlane, z.frontHand, camState);
    },
    destroy() {
      root.remove();
    },
  };
}

/**
 * Physically detach and launch a real 2.5D UI card from the IP's hand coordinates `fromHandXY`
 * to `toStageXY` with spring overshoot, rotation settle, aerial shadow lift, and motion blur.
 */
export function animatePropHandoff({
  cardEl,
  fromHandXY = [0, 0],
  toStageXY = [0, 0],
  startScale = 0.26,
  endScale = 1.0,
  startRotateDeg = -16,
  endRotateDeg = 0,
  progress = 0,
  stiffness = 188,
  damping = 15.5,
  velocityBlur = true,
  zOffset = 0,
} = {}) {
  const u = clamp01(progress);
  const e = springEase(u, stiffness, damping);
  const eps = 0.015;
  const ePrev = springEase(clamp01(u - eps), stiffness, damping);
  const eNext = springEase(clamp01(u + eps), stiffness, damping);
  const speedNorm = Math.abs(eNext - ePrev) / (2 * eps);

  const x = lerp(fromHandXY[0], toStageXY[0], e);
  const y = lerp(fromHandXY[1], toStageXY[1], e) - Math.sin(Math.PI * clamp01(e)) * 34;
  const scale = Math.max(0.05, lerp(startScale, endScale, e));
  const rotateDeg = lerp(startRotateDeg, endRotateDeg, e);
  const airborne = Math.sin(Math.PI * u);
  const blurPx = velocityBlur && u > 0.02 && u < 0.96 ? Math.min(6.5, speedNorm * 1.15) : 0;
  const shadowBlur = 22 + airborne * 34;
  const shadowY = 12 + airborne * 26;

  if (cardEl) {
    cardEl.style.left = '0px';
    cardEl.style.top = '0px';
    cardEl.style.transformOrigin = '50% 50%';
    cardEl.style.transform =
      `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, ${zOffset.toFixed(2)}px) ` +
      `translate(-50%, -50%) ` +
      `rotate(${rotateDeg.toFixed(3)}deg) ` +
      `scale(${scale.toFixed(4)})`;
    cardEl.style.filter = blurPx > 0.15 ? `blur(${blurPx.toFixed(2)}px)` : '';
    cardEl.style.boxShadow = `0 ${shadowY.toFixed(1)}px ${shadowBlur.toFixed(1)}px rgba(18, 15, 12, ${(0.22 + airborne * 0.14).toFixed(3)})`;
    cardEl.style.opacity = u <= 0 ? '0.96' : '1';
  }

  return { x, y, scale, rotateDeg, blurPx, airborne, eased: e };
}

/**
 * Cat-Senior (`猫学长`) style Frosted Studio Glass Theory Drawer sliding cleanly over
 * a dimmed/blurred screencast to draw live Blaze Orange vector curves and annotations.
 */
export function createFrostedTheoryDrawer(container, opts = {}) {
  const side = opts.side === 'left' ? 'left' : 'right';
  const accent = opts.accentHex ?? BLAZE_ORANGE;
  const width = opts.width ?? 480;
  const title = opts.title ?? '原理拆解 · MECHANISM';
  const subtitle = opts.subtitle ?? 'Nonlinear Spring Actuation';
  const formula = opts.formula ?? 'x(t) = 1 − e^(−ζω₀t) · cos(ω_d t)';

  const drawer = document.createElement('div');
  drawer.className = 'poc-frosted-drawer';
  Object.assign(drawer.style, {
    position: 'absolute',
    top: '28px',
    bottom: '28px',
    [side]: '28px',
    width: `${width}px`,
    maxWidth: 'calc(100% - 56px)',
    borderRadius: '20px',
    background: 'rgba(247, 245, 239, 0.84)',
    backdropFilter: 'blur(18px) saturate(1.18)',
    WebkitBackdropFilter: 'blur(18px) saturate(1.18)',
    border: '1px solid rgba(255, 255, 255, 0.68)',
    boxShadow: '0 24px 64px rgba(12, 11, 10, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.72)',
    padding: '28px 28px 24px',
    boxSizing: 'border-box',
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
    zIndex: '40',
    pointerEvents: 'none',
    color: '#181615',
  });

  drawer.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
      <div style="display:flex;align-items:center;gap:10px;">
        <span style="display:inline-block;width:10px;height:28px;border-radius:4px;background:${accent};"></span>
        <div>
          <div class="poc-drawer-title" style="font:700 26px/1.15 'SmileySans','DingTalkJinBuTi',sans-serif;letter-spacing:0.02em;color:#171615;">${title}</div>
          <div class="poc-drawer-subtitle" style="font:600 12px/1.2 'Inter',sans-serif;letter-spacing:0.12em;text-transform:uppercase;color:#6E675E;margin-top:3px;">${subtitle}</div>
        </div>
      </div>
      <div style="padding:5px 11px;border-radius:999px;background:${accent};color:#FFFDF8;font:700 12px/1 'Inter',sans-serif;letter-spacing:0.08em;">LIVE</div>
    </div>

    <div class="poc-drawer-formula" style="padding:12px 15px;border-radius:12px;background:rgba(23,22,21,0.06);border:1px solid rgba(23,22,21,0.09);font:600 15px/1.3 'RobotoSlab','Inter',monospace;color:#23201E;">
      ${formula}
    </div>

    <div class="poc-drawer-canvas" style="position:relative;height:275px;border-radius:14px;background:rgba(255,253,248,0.74);border:1px solid rgba(23,22,21,0.10);overflow:hidden;padding:12px;">
      <svg class="poc-drawer-svg" viewBox="0 0 400 220" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style="display:block;overflow:visible;">
        <!-- Subtle coordinate grid -->
        <g stroke="rgba(23,22,21,0.08)" stroke-width="1">
          <line x1="36" y1="30" x2="380" y2="30"/>
          <line x1="36" y1="80" x2="380" y2="80"/>
          <line x1="36" y1="130" x2="380" y2="130"/>
          <line x1="36" y1="180" x2="380" y2="180"/>
          <line x1="120" y1="18" x2="120" y2="195"/>
          <line x1="210" y1="18" x2="210" y2="195"/>
          <line x1="300" y1="18" x2="300" y2="195"/>
        </g>
        <!-- Axes -->
        <path d="M36 16 L36 195 L382 195" fill="none" stroke="#2B1E1A" stroke-width="2.4" stroke-linecap="round"/>
        <!-- Target equilibrium dashed line -->
        <line x1="36" y1="68" x2="380" y2="68" stroke="${accent}" stroke-width="1.6" stroke-dasharray="6 6" opacity="0.58"/>
        <text x="44" y="60" font-family="Inter,sans-serif" font-size="11" font-weight="700" fill="${accent}">TARGET 1.00</text>
        <!-- Soft fill under curve -->
        <path class="poc-curve-fill" d="M36 186 C92 186, 118 34, 168 40 C206 44, 224 82, 266 66 C302 52, 332 70, 376 68 L376 195 L36 195 Z"
              fill="${accent}" opacity="0.12"/>
        <!-- Animated main Blaze Orange vector curve -->
        <path class="poc-curve-main" d="M36 186 C92 186, 118 34, 168 40 C206 44, 224 82, 266 66 C302 52, 332 70, 376 68"
              fill="none" stroke="${accent}" stroke-width="4.5" stroke-linecap="round"/>
        <!-- Peak overshoot marker & tangent -->
        <g class="poc-curve-marker" opacity="0">
          <line class="poc-marker-drop" x1="168" y1="40" x2="168" y2="195" stroke="#2B1E1A" stroke-width="1.6" stroke-dasharray="4 4"/>
          <circle cx="168" cy="40" r="8" fill="#FFFDF8" stroke="${accent}" stroke-width="4"/>
          <rect x="180" y="16" width="124" height="26" rx="6" fill="#171615"/>
          <text x="190" y="33" font-family="Inter,sans-serif" font-size="11" font-weight="700" fill="#FFFDF8">OVERSHOOT +14%</text>
        </g>
        <!-- Live leading pen dot -->
        <circle class="poc-curve-tip" cx="36" cy="186" r="6.5" fill="${accent}" stroke="#FFFDF8" stroke-width="2.5"/>
      </svg>
    </div>

    <div style="flex:1;display:flex;flex-direction:column;gap:10px;justify-content:center;">
      <div style="display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:12px;background:rgba(255,253,248,0.68);border:1px solid rgba(23,22,21,0.08);">
        <span style="min-width:26px;height:26px;border-radius:7px;background:${accent};color:#FFFDF8;display:flex;align-items:center;justify-content:center;font:700 12px/1 Inter,sans-serif;">01</span>
        <div>
          <div style="font:700 15px/1.2 'DingTalkJinBuTi',sans-serif;color:#171615;">物理初速度起步</div>
          <div style="font:500 12px/1.3 Inter,sans-serif;color:#6E675E;margin-top:2px;">Instant acceleration without linear ease-in lag</div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:12px;background:rgba(255,253,248,0.68);border:1px solid rgba(23,22,21,0.08);">
        <span style="min-width:26px;height:26px;border-radius:7px;background:#171615;color:#FFFDF8;display:flex;align-items:center;justify-content:center;font:700 12px/1 Inter,sans-serif;">02</span>
        <div>
          <div style="font:700 15px/1.2 'DingTalkJinBuTi',sans-serif;color:#171615;">欠阻尼弹性过冲 (+14%)</div>
          <div style="font:500 12px/1.3 Inter,sans-serif;color:#6E675E;margin-top:2px;">Natural rebound gives UI cards tactile weight</div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:12px;background:rgba(255,253,248,0.68);border:1px solid rgba(23,22,21,0.08);">
        <span style="min-width:26px;height:26px;border-radius:7px;background:#171615;color:#FFFDF8;display:flex;align-items:center;justify-content:center;font:700 12px/1 Inter,sans-serif;">03</span>
        <div>
          <div style="font:700 15px/1.2 'DingTalkJinBuTi',sans-serif;color:#171615;">C¹ 平滑锁定</div>
          <div style="font:500 12px/1.3 Inter,sans-serif;color:#6E675E;margin-top:2px;">Zero final-frame snap or dead freeze</div>
        </div>
      </div>
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;font:600 13px/1.3 'DingTalkJinBuTi','Inter',sans-serif;color:#3B3630;">
      <span>阻尼超调 · Damped Spring</span>
      <span style="color:${accent};font-family:'Inter',sans-serif;font-weight:700;">ζ = 0.56 · 185 N/m</span>
    </div>
  `;

  container.appendChild(drawer);

  const mainCurve = drawer.querySelector('.poc-curve-main');
  const curveFill = drawer.querySelector('.poc-curve-fill');
  const marker = drawer.querySelector('.poc-curve-marker');
  const tip = drawer.querySelector('.poc-curve-tip');
  let curveLen = 460;
  try {
    if (mainCurve && typeof mainCurve.getTotalLength === 'function') {
      curveLen = mainCurve.getTotalLength() || 460;
    }
  } catch {
    curveLen = 460;
  }
  if (mainCurve) {
    mainCurve.style.strokeDasharray = `${curveLen}`;
    mainCurve.style.strokeDashoffset = `${curveLen}`;
  }

  let currentProgress = 0;

  function setScreencastFocus(screencastEl, p) {
    if (!screencastEl) return;
    const e = aeEase(clamp01(p), 70, 20);
    const dim = lerp(1.0, 0.74, e);
    const blur = lerp(0, 4.2, e);
    screencastEl.style.filter = `brightness(${dim.toFixed(3)}) blur(${blur.toFixed(2)}px)`;
  }

  function setProgress(p = 0, screencastEl = opts.screencastEl) {
    currentProgress = clamp01(p);
    const slideEase = springEase(clamp01(currentProgress * 1.35), 175, 19);
    const offscreenDist = width + 64;
    const tx = (side === 'right' ? 1 : -1) * lerp(offscreenDist, 0, slideEase);
    drawer.style.transform = `translate3d(${tx.toFixed(2)}px, 0px, 0px)`;
    drawer.style.opacity = clamp01(currentProgress * 6).toFixed(3);

    // Draw curve progressively during 0.20 .. 0.92 of drawer progress
    const drawU = aeEase(clamp01((currentProgress - 0.18) / 0.72), 68, 22);
    if (mainCurve) {
      mainCurve.style.strokeDashoffset = (curveLen * (1 - drawU)).toFixed(2);
      if (typeof mainCurve.getPointAtLength === 'function' && tip) {
        try {
          const pt = mainCurve.getPointAtLength(curveLen * drawU);
          tip.setAttribute('cx', pt.x.toFixed(2));
          tip.setAttribute('cy', pt.y.toFixed(2));
          tip.style.opacity = drawU > 0.02 ? '1' : '0';
        } catch {
          // ignore fallback in non-layout context
        }
      }
    }
    if (curveFill) {
      curveFill.style.opacity = (0.12 * drawU).toFixed(3);
    }
    if (marker) {
      marker.style.opacity = clamp01((drawU - 0.42) / 0.25).toFixed(3);
    }
    if (screencastEl) {
      setScreencastFocus(screencastEl, currentProgress);
    }
  }

  setProgress(opts.progress ?? 0, opts.screencastEl);

  return {
    el: drawer,
    setProgress,
    setScreencastFocus,
    getProgress: () => currentProgress,
    destroy() {
      drawer.remove();
    },
  };
}

/**
 * Optional Corner Voice PIP Badge with White Hair Boy portrait, Blaze Orange live ring,
 * 4 audio equalizer bars, VO-driven 4-state talking lip-sync, natural blink, and jaw squash/stretch.
 */
export function createAvatarBadgePIP(container, opts = {}) {
  const corner = opts.corner ?? 'bottom-right';
  const accent = opts.accentHex ?? BLAZE_ORANGE;
  const size = opts.size ?? 108;
  const name = opts.name ?? 'WHITE HAIR BOY';
  const margin = opts.margin ?? 28;
  const mouthDir = opts.mouthDir ?? '../assets/ip/mouths';
  const enableLipSync = opts.enableLipSync !== false;
  const enableBlink = opts.enableBlink !== false;

  const badge = document.createElement('div');
  badge.className = 'poc-avatar-pip';
  const isRight = corner.includes('right');
  const isBottom = corner.includes('bottom');

  Object.assign(badge.style, {
    position: 'absolute',
    [isRight ? 'right' : 'left']: `${margin}px`,
    [isBottom ? 'bottom' : 'top']: `${margin}px`,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: '8px',
    zIndex: '60',
    pointerEvents: 'none',
    transformOrigin: '50% 50%',
  });

  const ringWrap = document.createElement('div');
  Object.assign(ringWrap.style, {
    position: 'relative',
    width: `${size}px`,
    height: `${size}px`,
    borderRadius: '50%',
    padding: '4px',
    background: `linear-gradient(145deg, ${accent}, #FF7D45)`,
    boxShadow: '0 14px 36px rgba(13, 12, 11, 0.36)',
    boxSizing: 'border-box',
  });

  const portraitCircle = document.createElement('div');
  Object.assign(portraitCircle.style, {
    position: 'relative',
    width: '100%',
    height: '100%',
    borderRadius: '50%',
    overflow: 'hidden',
    background: '#EFECE5',
    border: '2px solid #171615',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    boxSizing: 'border-box',
  });

  let activeAnchor = opts.mouthAnchor
    ? { ...PIP_DEFAULT_ANCHORS.neutral, ...opts.mouthAnchor }
    : { ...inferAnchorFromSrc(opts.src, PIP_DEFAULT_ANCHORS, PIP_DEFAULT_ANCHORS.neutral) };
  let explicitAnchor = Boolean(opts.mouthAnchor);
  let activeBlinkSrc = enableBlink ? (opts.blinkSrc ?? inferBlinkSrc(opts.src)) : null;
  let isImageMode = false;

  // Pre-build image rig layers (base, blink, 4 mouths) inside portraitStage
  const portraitStage = document.createElement('div');
  Object.assign(portraitStage.style, {
    position: 'relative',
    width: '100%',
    height: '100%',
    pointerEvents: 'none',
  });

  const baseImg = document.createElement('img');
  baseImg.alt = name;
  baseImg.draggable = false;
  Object.assign(baseImg.style, {
    position: 'absolute',
    inset: '0',
    width: '100%',
    height: '100%',
    objectFit: 'cover',
    display: 'block',
    opacity: '1',
  });

  const blinkImg = document.createElement('img');
  blinkImg.alt = '';
  blinkImg.draggable = false;
  Object.assign(blinkImg.style, {
    position: 'absolute',
    inset: '0',
    width: '100%',
    height: '100%',
    objectFit: 'cover',
    display: 'block',
    opacity: '0',
    pointerEvents: 'none',
  });

  const mouthImgs = createMouthStack(mouthDir, activeAnchor);
  portraitStage.append(baseImg, blinkImg, ...MOUTH_STATES.map((s) => mouthImgs[s]));

  const svgWrap = document.createElement('div');
  Object.assign(svgWrap.style, {
    width: '100%',
    height: '100%',
    display: 'none',
  });
  portraitCircle.append(portraitStage, svgWrap);

  function renderPortrait(exprOrSrc, customBlinkSrc = null, customAnchor = null) {
    if (isImagePath(exprOrSrc)) {
      isImageMode = true;
      portraitStage.style.display = 'block';
      svgWrap.style.display = 'none';
      if (baseImg.getAttribute('src') !== exprOrSrc) {
        baseImg.src = exprOrSrc;
      }
      const nextBlink = enableBlink ? (customBlinkSrc ?? inferBlinkSrc(exprOrSrc)) : null;
      activeBlinkSrc = nextBlink;
      if (nextBlink && blinkImg.getAttribute('src') !== nextBlink) {
        blinkImg.src = nextBlink;
      }
      if (customAnchor) {
        activeAnchor = { ...PIP_DEFAULT_ANCHORS.neutral, ...customAnchor };
      } else if (!explicitAnchor) {
        activeAnchor = { ...inferAnchorFromSrc(exprOrSrc, PIP_DEFAULT_ANCHORS, PIP_DEFAULT_ANCHORS.neutral) };
      }
    } else {
      isImageMode = false;
      portraitStage.style.display = 'none';
      svgWrap.style.display = 'block';
      const expr = exprOrSrc || opts.expression || 'deadpan';
      svgWrap.innerHTML = `
        <svg viewBox="-82 -86 164 156" width="100%" height="100%" style="display:block;">
          ${buildWhiteHairBoyHeadSVG(expr)}
        </svg>`;
    }
  }

  renderPortrait(opts.src ?? opts.expression ?? 'deadpan', opts.blinkSrc ?? null, opts.mouthAnchor ?? null);
  ringWrap.appendChild(portraitCircle);

  // Equalizer pill with 4 crisp Blaze Orange bars
  const eqPill = document.createElement('div');
  Object.assign(eqPill.style, {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    padding: '5px 12px',
    borderRadius: '999px',
    background: 'rgba(23, 22, 21, 0.90)',
    border: '1px solid rgba(255, 255, 255, 0.14)',
    boxShadow: '0 6px 18px rgba(0, 0, 0, 0.24)',
  });

  const barsWrap = document.createElement('div');
  Object.assign(barsWrap.style, {
    display: 'flex',
    alignItems: 'flex-end',
    gap: '3px',
    height: '14px',
  });

  const bars = [];
  for (let i = 0; i < 4; i++) {
    const bar = document.createElement('span');
    Object.assign(bar.style, {
      display: 'block',
      width: '3.5px',
      height: '4px',
      borderRadius: '2px',
      background: accent,
    });
    bars.push(bar);
    barsWrap.appendChild(bar);
  }

  const labelEl = document.createElement('span');
  labelEl.textContent = name;
  Object.assign(labelEl.style, {
    font: '700 10px/1 Inter, sans-serif',
    letterSpacing: '0.12em',
    color: '#F4F1EA',
    whiteSpace: 'nowrap',
  });

  eqPill.append(barsWrap, labelEl);
  badge.append(ringWrap, eqPill);
  if (container) container.appendChild(badge);

  let currentExprKey = opts.src ?? opts.expression ?? 'deadpan';
  let visible = opts.visible ?? true;

  function setVisible(nextVisible, fade = 1) {
    visible = Boolean(nextVisible);
    badge.style.display = visible && fade > 0.01 ? 'flex' : 'none';
    badge.style.opacity = visible ? String(clamp01(fade)) : '0';
  }

  function update(t = 0, rmsLevel = 0.35, exprOrOpts = null) {
    if (!visible) return;

    let nextSrc = null;
    let nextBlinkSrc = null;
    let nextAnchor = null;
    let explicitMouth = null;
    let explicitBlink = null;

    if (typeof exprOrOpts === 'string') {
      nextSrc = exprOrOpts;
    } else if (exprOrOpts && typeof exprOrOpts === 'object') {
      nextSrc = exprOrOpts.src ?? null;
      nextBlinkSrc = exprOrOpts.blinkSrc ?? null;
      nextAnchor = exprOrOpts.mouthAnchor ?? null;
      explicitMouth = exprOrOpts.mouthState ?? null;
      if (typeof exprOrOpts.blink === 'boolean') explicitBlink = exprOrOpts.blink;
    }

    if (nextSrc && nextSrc !== currentExprKey) {
      currentExprKey = nextSrc;
      renderPortrait(nextSrc, nextBlinkSrc, nextAnchor);
    } else if (nextAnchor) {
      explicitAnchor = true;
      activeAnchor = { ...PIP_DEFAULT_ANCHORS.neutral, ...nextAnchor };
    }

    const level = clamp01(rmsLevel);

    if (isImageMode) {
      const blinking = enableBlink && Boolean(activeBlinkSrc)
        ? (explicitBlink !== null ? explicitBlink : isNaturalBlinkAtTime(t))
        : false;
      baseImg.style.opacity = blinking ? '0' : '1';
      blinkImg.style.opacity = blinking ? '1' : '0';

      const activeMouth = enableLipSync
        ? (explicitMouth || deriveMouthStateFromRms(t, level))
        : 'closed';
      updateMouthStack(mouthImgs, activeAnchor, activeMouth, level, enableLipSync);
    }

    // Speech-driven gentle spring bounce
    const bounceY = -Math.abs(Math.sin(t * 11.5)) * (5.5 * level);
    const scaleBoost = 1 + 0.045 * level * (0.5 + 0.5 * Math.sin(t * 16.0));
    badge.style.transform = `translate3d(0px, ${bounceY.toFixed(2)}px, 0px) scale(${scaleBoost.toFixed(4)})`;

    // 4 Blaze Orange equalizer bars driven deterministically by t & rmsLevel
    bars.forEach((bar, idx) => {
      const wave = 0.5 + 0.5 * Math.sin(t * (13 + idx * 4.7) + idx * 1.35);
      const h = 3.5 + (10.5 * (0.22 + 0.78 * level) * wave);
      bar.style.height = `${h.toFixed(2)}px`;
    });
  }

  setVisible(visible, 1);

  return {
    el: badge,
    update,
    setVisible,
    setExpression: renderPortrait,
    destroy() {
      badge.remove();
    },
  };
}

/**
 * Full-body / 2D Interactive Actor wrapper supporting:
 *   - Calibrated `mouthAnchor` overlay with 4 preloaded mouth sprites (`closed | small | open | wide_o`)
 *   - Jaw squash-and-stretch (`jawStretchY`, `jawSquashX`) driven by RMS
 *   - Pixel-exact `_blink.png` eye blink layer
 *   - Smooth Lissajous figure-8 alive idle motion + RMS speech bounce
 */
export function createSpeaking2DActor(container, opts = {}) {
  const mouthDir = opts.mouthDir ?? '../assets/ip/mouths';
  const enableLipSync = opts.enableLipSync !== false;
  const enableBlink = opts.enableBlink !== false;

  const root = document.createElement('div');
  root.className = 'poc-speaking-2d-actor';
  const defaultPos = (opts.x !== undefined || opts.y !== undefined) ? 'absolute' : 'relative';
  Object.assign(root.style, {
    position: opts.position ?? defaultPos,
    display: 'inline-block',
    pointerEvents: 'none',
    transformOrigin: opts.transformOrigin ?? '50% 100%',
    willChange: 'transform',
  });
  if (opts.x !== undefined) root.style.left = `${opts.x}px`;
  if (opts.y !== undefined) root.style.top = `${opts.y}px`;
  if (opts.height !== undefined) {
    root.style.height = typeof opts.height === 'number' ? `${opts.height}px` : String(opts.height);
  }
  if (opts.width !== undefined) {
    root.style.width = typeof opts.width === 'number' ? `${opts.width}px` : String(opts.width);
  }
  if (opts.zIndex !== undefined) root.style.zIndex = String(opts.zIndex);

  const stage = document.createElement('div');
  Object.assign(stage.style, {
    position: 'relative',
    display: 'inline-block',
    height: opts.height !== undefined ? '100%' : 'auto',
    width: opts.width !== undefined ? '100%' : 'auto',
  });

  const baseImg = document.createElement('img');
  baseImg.alt = opts.name ?? 'White Hair Boy';
  baseImg.draggable = false;
  Object.assign(baseImg.style, {
    display: 'block',
    height: opts.height !== undefined ? '100%' : 'auto',
    width: opts.width !== undefined ? '100%' : 'auto',
    userSelect: 'none',
    opacity: '1',
  });

  const blinkImg = document.createElement('img');
  blinkImg.alt = '';
  blinkImg.draggable = false;
  Object.assign(blinkImg.style, {
    position: 'absolute',
    inset: '0',
    width: '100%',
    height: '100%',
    objectFit: 'fill',
    display: 'block',
    userSelect: 'none',
    opacity: '0',
    pointerEvents: 'none',
  });

  let activeAnchor = opts.mouthAnchor
    ? { ...ACTOR_DEFAULT_ANCHORS.front, ...opts.mouthAnchor }
    : { ...inferAnchorFromSrc(opts.src, ACTOR_DEFAULT_ANCHORS, ACTOR_DEFAULT_ANCHORS.front) };
  let activeBlinkSrc = null;
  let flipX = Boolean(opts.flipX);
  let calmIdleDefault = Boolean(opts.calmIdle);

  const mouthImgs = createMouthStack(mouthDir, activeAnchor);
  stage.append(baseImg, blinkImg, ...MOUTH_STATES.map((s) => mouthImgs[s]));
  root.appendChild(stage);
  if (container) container.appendChild(root);

  function setPose(spriteCfg) {
    const cfg = typeof spriteCfg === 'string' ? { src: spriteCfg } : (spriteCfg || {});
    if (cfg.src) {
      if (baseImg.getAttribute('src') !== cfg.src) {
        baseImg.src = cfg.src;
      }
      const nextBlink = enableBlink ? (cfg.blinkSrc ?? inferBlinkSrc(cfg.src)) : null;
      activeBlinkSrc = nextBlink;
      if (nextBlink && blinkImg.getAttribute('src') !== nextBlink) {
        blinkImg.src = nextBlink;
      }
      if (!cfg.mouthAnchor) {
        activeAnchor = { ...inferAnchorFromSrc(cfg.src, ACTOR_DEFAULT_ANCHORS, activeAnchor) };
      }
    }
    if (cfg.blinkSrc !== undefined) {
      activeBlinkSrc = enableBlink ? cfg.blinkSrc : null;
      if (activeBlinkSrc) blinkImg.src = activeBlinkSrc;
    }
    if (cfg.mouthAnchor) {
      activeAnchor = { ...ACTOR_DEFAULT_ANCHORS.front, ...cfg.mouthAnchor };
    }
    if (typeof cfg.flipX === 'boolean') flipX = cfg.flipX;
    if (typeof cfg.calmIdle === 'boolean') calmIdleDefault = cfg.calmIdle;
    if (cfg.height !== undefined) {
      root.style.height = typeof cfg.height === 'number' ? `${cfg.height}px` : String(cfg.height);
      stage.style.height = '100%';
      baseImg.style.height = '100%';
    }
    if (cfg.width !== undefined) {
      root.style.width = typeof cfg.width === 'number' ? `${cfg.width}px` : String(cfg.width);
      stage.style.width = '100%';
      baseImg.style.width = '100%';
    }
    updateMouthStack(mouthImgs, activeAnchor, 'closed', 0, enableLipSync);
  }

  if (opts.src) {
    setPose(opts);
  }

  function update(t = 0, state = {}) {
    const st = typeof state === 'number' ? { rms: state } : (state || {});
    if (st.src || st.mouthAnchor || st.blinkSrc) {
      setPose(st);
    }

    const level = clamp01(st.rms ?? 0);
    const calmIdle = st.calmIdle !== undefined ? Boolean(st.calmIdle) : calmIdleDefault;

    const blinking = enableBlink && Boolean(activeBlinkSrc)
      ? (typeof st.blink === 'boolean' ? st.blink : isNaturalBlinkAtTime(t))
      : false;
    baseImg.style.opacity = blinking ? '0' : '1';
    blinkImg.style.opacity = blinking ? '1' : '0';

    const activeMouth = enableLipSync
      ? (st.mouthState || deriveMouthStateFromRms(t, level))
      : 'closed';
    updateMouthStack(mouthImgs, activeAnchor, activeMouth, level, enableLipSync);

    // Lissajous figure-8 alive idle motion + subtle RMS speech bounce
    const idleDx = calmIdle ? 0 : 3.2 * Math.sin(t * 2.1);
    const idleDy = calmIdle ? 0 : 4.8 * Math.cos(t * 4.2);
    const idleRotDeg = calmIdle ? 0 : 0.65 * Math.sin(t * 1.4);
    const speechLift = -Math.abs(Math.sin(t * 11.5)) * (4.0 * level);
    const speechScale = 1 + 0.018 * level * (0.5 + 0.5 * Math.sin(t * 15.0));

    const dx = idleDx + (st.offsetX ?? 0);
    const dy = idleDy + speechLift + (st.offsetY ?? 0);
    const rot = idleRotDeg + (st.rotateDeg ?? 0);
    const sx = (st.scale ?? 1) * speechScale * (flipX ? -1 : 1);
    const sy = (st.scale ?? 1) * speechScale;

    root.style.transform =
      `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0px) ` +
      `rotate(${rot.toFixed(2)}deg) ` +
      `scale(${sx.toFixed(4)}, ${sy.toFixed(4)})`;
  }

  update(0, { rms: 0, mouthState: 'closed', blink: false });

  return {
    el: root,
    update,
    setPose,
    destroy() {
      root.remove();
    },
  };
}

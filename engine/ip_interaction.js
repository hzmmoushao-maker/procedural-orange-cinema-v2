/**
 * procedural-orange-cinema-v2 — Zero-站桩 2D IP × UI Interaction Layer
 *   - createInteractiveZSandwich : True 4-plane 3D Z-layering (backUI / ipBody / activeUI / frontHand)
 *   - animatePropHandoff         : Physical card detachment from IP hand to stage with spring & blur
 *   - createFrostedTheoryDrawer  : Cat-Senior frosted glass theory drawer + animated live vector curve
 *   - createAvatarBadgePIP       : Optional corner speaking badge with 4 Blaze Orange equalizer bars
 */

import { springEase, aeEase, clamp01, lerp, applyDepthBlur } from './camera25d.js';
import { buildWhiteHairBoyHeadSVG } from './head_hand_rig.js';

const BLAZE_ORANGE = '#F25114';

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
 * 4 audio equalizer bars, and deterministic speech-driven spring bounce.
 */
export function createAvatarBadgePIP(container, opts = {}) {
  const corner = opts.corner ?? 'bottom-right';
  const accent = opts.accentHex ?? BLAZE_ORANGE;
  const size = opts.size ?? 108;
  const name = opts.name ?? 'WHITE HAIR BOY';
  const margin = opts.margin ?? 28;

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

  function renderPortrait(exprOrSrc) {
    if (exprOrSrc && (exprOrSrc.includes('/') || exprOrSrc.includes('.') || exprOrSrc.startsWith('data:'))) {
      portraitCircle.innerHTML = `<img src="${exprOrSrc}" alt="${name}" style="width:100%;height:100%;object-fit:cover;display:block;"/>`;
    } else {
      const expr = exprOrSrc || opts.expression || 'deadpan';
      portraitCircle.innerHTML = `
        <svg viewBox="-82 -86 164 156" width="100%" height="100%" style="display:block;">
          ${buildWhiteHairBoyHeadSVG(expr)}
        </svg>`;
    }
  }
  renderPortrait(opts.src ?? opts.expression ?? 'deadpan');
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
  container.appendChild(badge);

  let currentExprKey = opts.src ?? opts.expression ?? 'deadpan';
  let visible = opts.visible ?? true;

  function setVisible(nextVisible, fade = 1) {
    visible = Boolean(nextVisible);
    badge.style.display = visible && fade > 0.01 ? 'flex' : 'none';
    badge.style.opacity = visible ? String(clamp01(fade)) : '0';
  }

  function update(t = 0, rmsLevel = 0.35, exprSrc = null) {
    if (!visible) return;
    if (exprSrc && exprSrc !== currentExprKey) {
      currentExprKey = exprSrc;
      renderPortrait(exprSrc);
    }

    const level = clamp01(rmsLevel);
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

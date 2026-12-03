/**
 * procedural-orange-cinema-v2 — Minimal Big-Head + Elastic Hands Procedural Rig
 * 陈与小金-inspired expressive big-head + sketchy dark-brown ink (#2B1E1A) elastic arms & tiny legs.
 * Pairs a White Hair Boy transparent head sprite (or ultra-faithful inline SVG White Hair Boy
 * with swappable expressions) with a quadratic Bezier IK arm solver, 6 interactive props,
 * ground contact shadow, and optional Z-Sandwich Plane 4 foreground hand/prop projection.
 */

const INK = '#2B1E1A';
const SKIN = '#F3DDD2';
const SKIN_SHADE = '#E1C0B2';
const HAIR_LIGHT = '#F3F1EC';
const HAIR_BASE = '#E5E2DA';
const HAIR_SHADE = '#CFCAC0';
const EYE_BLUE = '#6FA6D6';
const EYE_BLUE_DARK = '#4474A2';
const BLUSH = '#D96B58';
const SHIRT_WHITE = '#F7F6F3';
const SHIRT_SHADE = '#E5E1D8';
const SLEEVE_BLACK = '#1A1A1C';
const PANTS_DARK = '#222326';
const SHOE_DARK = '#2A1F1D';
const BLAZE_ORANGE = '#F25114';

let rigUidCounter = 0;

function splitQuadBezierAt(S, C, T, u) {
  const lerpPt = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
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
 * wrist target `T`, outward bias sign (`-1` left, `+1` right), and rest arm length.
 */
export function solveElasticArmIK(shoulder, target, restLen = 135, bendSign = 1, scale = 1) {
  const dx = target[0] - shoulder[0];
  const dy = target[1] - shoulder[1];
  const dist = Math.hypot(dx, dy);
  const safeDist = Math.max(1e-3, dist);
  const ux = dx / safeDist;
  const uy = dy / safeDist;

  // Normal pointing outward + slightly downward for natural gravity droop
  let nx = -uy * bendSign;
  let ny = ux * bendSign;
  if (ny < 0.25 && Math.abs(ux) > 0.35) {
    // Bias downward sag when reaching horizontally
    nx = bendSign * 0.22;
    ny = 0.96;
  }

  const slack = Math.max(0, restLen * restLen - dist * dist);
  const bend = dist < restLen
    ? Math.max(16 * scale, Math.min(72 * scale, 0.48 * Math.sqrt(slack)))
    : Math.max(8 * scale, 22 * scale * (restLen / safeDist));

  const mid = [(shoulder[0] + target[0]) * 0.5, (shoulder[1] + target[1]) * 0.5];
  const ctrl = [mid[0] + nx * bend, mid[1] + ny * bend];
  const tangentAngleDeg = (Math.atan2(target[1] - ctrl[1], target[0] - ctrl[0]) * 180) / Math.PI;

  return { shoulder, ctrl, target, dist, tangentAngleDeg };
}

/**
 * Crisp inline SVG White Hair Boy head matching hero_keyart.jpg & turnaround_sheet.jpg:
 * messy off-white tufts + middle part bangs, tired half-lidded icy-blue eyes, coral blush
 * across nose/cheeks, thick taupe brows, and black hoop earrings.
 */
export function buildWhiteHairBoyHeadSVG(expression = 'deadpan', filterId = '') {
  const fAttr = filterId ? `filter="url(#${filterId})"` : '';

  let leftEye = '';
  let rightEye = '';
  let brows = '';
  let mouth = '';

  if (expression === 'surprised') {
    brows = `
      <path d="M-40 -26 Q-26 -35 -14 -29" fill="#9E8B82" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>
      <path d="M14 -29 Q26 -35 40 -26" fill="#9E8B82" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>`;
    leftEye = `
      <ellipse cx="-25" cy="-5" rx="13" ry="13.5" fill="#FAF8F6" stroke="${INK}" stroke-width="3.4"/>
      <circle cx="-25" cy="-5" r="6.8" fill="${EYE_BLUE}" stroke="${INK}" stroke-width="2"/>
      <circle cx="-25" cy="-5" r="3" fill="${INK}"/>
      <circle cx="-27.5" cy="-7.5" r="2.2" fill="#FFFFFF"/>`;
    rightEye = `
      <ellipse cx="25" cy="-5" rx="13" ry="13.5" fill="#FAF8F6" stroke="${INK}" stroke-width="3.4"/>
      <circle cx="25" cy="-5" r="6.8" fill="${EYE_BLUE}" stroke="${INK}" stroke-width="2"/>
      <circle cx="25" cy="-5" r="3" fill="${INK}"/>
      <circle cx="22.5" cy="-7.5" r="2.2" fill="#FFFFFF"/>`;
    mouth = `<ellipse cx="0" cy="30" rx="6.5" ry="8" fill="#A64B42" stroke="${INK}" stroke-width="3"/>`;
  } else if (expression === 'skeptical') {
    brows = `
      <path d="M-41 -22 L-13 -28 L-14 -21 L-40 -16 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
      <path d="M13 -19 L41 -17 L40 -11 L13 -13 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
    leftEye = `
      <path d="M-38 -7 Q-25 -10 -12 -6 L-13 3 Q-25 8 -37 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="3"/>
      <circle cx="-21" cy="-2" r="5.6" fill="${EYE_BLUE}"/>
      <circle cx="-21" cy="-2" r="2.4" fill="${INK}"/>
      <path d="M-40 -7 Q-25 -12 -11 -6" fill="none" stroke="${INK}" stroke-width="4.4" stroke-linecap="round"/>
      <path d="M-35 7 Q-25 11 -16 7" fill="none" stroke="#6E443F" stroke-width="2" stroke-linecap="round"/>`;
    rightEye = `
      <path d="M12 -6 Q25 -9 38 -6 L37 3 Q25 8 13 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="3"/>
      <circle cx="29" cy="-2" r="5.6" fill="${EYE_BLUE}"/>
      <circle cx="29" cy="-2" r="2.4" fill="${INK}"/>
      <path d="M11 -6 Q25 -10 40 -6" fill="none" stroke="${INK}" stroke-width="4.6" stroke-linecap="round"/>
      <path d="M16 7 Q25 11 35 7" fill="none" stroke="#6E443F" stroke-width="2" stroke-linecap="round"/>`;
    mouth = `<path d="M-9 30 Q0 28 10 26" fill="none" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>`;
  } else if (expression === 'smirk') {
    brows = `
      <path d="M-40 -20 L-14 -18 L-14 -12 L-40 -14 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="M14 -18 L40 -21 L40 -15 L14 -12 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>`;
    leftEye = `
      <path d="M-38 -7 Q-25 -10 -12 -6 L-13 3 Q-25 8 -37 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="3"/>
      <circle cx="-25" cy="-2" r="5.8" fill="${EYE_BLUE}"/>
      <path d="M-30 -7 A5.8 5.8 0 0 1 -20 -7 L-25 -2 Z" fill="${EYE_BLUE_DARK}"/>
      <circle cx="-25" cy="-1.5" r="2.3" fill="${INK}"/>
      <circle cx="-27" cy="-3.5" r="1.5" fill="#FFFFFF"/>
      <path d="M-40 -7 Q-25 -12 -11 -6" fill="none" stroke="${INK}" stroke-width="4.5" stroke-linecap="round"/>`;
    rightEye = `
      <path d="M12 -6 Q25 -10 38 -7 L37 3 Q25 8 13 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="3"/>
      <circle cx="25" cy="-2" r="5.8" fill="${EYE_BLUE}"/>
      <path d="M20 -7 A5.8 5.8 0 0 1 30 -7 L25 -2 Z" fill="${EYE_BLUE_DARK}"/>
      <circle cx="25" cy="-1.5" r="2.3" fill="${INK}"/>
      <circle cx="23" cy="-3.5" r="1.5" fill="#FFFFFF"/>
      <path d="M11 -6 Q25 -12 40 -7" fill="none" stroke="${INK}" stroke-width="4.5" stroke-linecap="round"/>`;
    mouth = `<path d="M-11 28 Q1 34 13 24" fill="none" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>`;
  } else {
    // Default: iconic deadpan tired half-lidded icy-blue eyes ("死鱼眼") matching hero_keyart.jpg
    brows = `
      <path d="M-40 -22 L-13 -19 L-14 -13 L-40 -16 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="M13 -19 L40 -22 L40 -16 L14 -13 Z" fill="#9E8B82" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>`;
    leftEye = `
      <path d="M-39 -8 Q-25 -10 -12 -8 L-13 3 Q-25 8 -38 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="2.9"/>
      <circle cx="-25" cy="-3" r="6.2" fill="${EYE_BLUE}"/>
      <path d="M-31 -7 A6.2 6.2 0 0 1 -19 -7 L-25 -3 Z" fill="${EYE_BLUE_DARK}"/>
      <circle cx="-25" cy="-2.2" r="2.5" fill="${INK}"/>
      <circle cx="-27.2" cy="-4.0" r="1.4" fill="#FFFFFF"/>
      <path d="M-41 -8 Q-25 -12 -11 -7" fill="none" stroke="${INK}" stroke-width="5.2" stroke-linecap="round"/>
      <path d="M-36 7 Q-25 12 -14 7" fill="none" stroke="#4D312D" stroke-width="2.4" stroke-linecap="round"/>
      <path d="M-33 11 Q-25 14 -17 11" fill="none" stroke="#7A4C46" stroke-width="1.5" stroke-linecap="round" opacity="0.75"/>`;
    rightEye = `
      <path d="M12 -8 Q25 -10 39 -8 L38 3 Q25 8 13 3 Z" fill="#FAF8F6" stroke="${INK}" stroke-width="2.9"/>
      <circle cx="25" cy="-3" r="6.2" fill="${EYE_BLUE}"/>
      <path d="M19 -7 A6.2 6.2 0 0 1 31 -7 L25 -3 Z" fill="${EYE_BLUE_DARK}"/>
      <circle cx="25" cy="-2.2" r="2.5" fill="${INK}"/>
      <circle cx="22.8" cy="-4.0" r="1.4" fill="#FFFFFF"/>
      <path d="M11 -7 Q25 -12 41 -8" fill="none" stroke="${INK}" stroke-width="5.2" stroke-linecap="round"/>
      <path d="M14 7 Q25 12 36 7" fill="none" stroke="#4D312D" stroke-width="2.4" stroke-linecap="round"/>
      <path d="M17 11 Q25 14 33 11" fill="none" stroke="#7A4C46" stroke-width="1.5" stroke-linecap="round" opacity="0.75"/>`;
    mouth = `<path d="M-7 28 Q0 29.5 7 28" fill="none" stroke="${INK}" stroke-width="2.9" stroke-linecap="round"/>`;
  }

  return `
    <g ${fAttr}>
      <!-- Back Nape Sharp Messy White Hair Tufts (behind ears/neck, not wrapping under chin) -->
      <path d="M-54 12 L-72 28 L-52 30 L-62 46 L-40 43 L-44 58 L-20 48 L0 56 L20 48 L44 58 L40 43 L62 46 L52 30 L72 28 L54 12 Z"
            fill="${HAIR_SHADE}" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>

      <!-- Ears + Black Hoop Earrings -->
      <g>
        <path d="M-53 -5 C-68 -12, -73 14, -55 22 Z" fill="${SKIN}" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <path d="M-61 4 Q-57 8 -55 13" fill="none" stroke="#B67A70" stroke-width="2.2" stroke-linecap="round"/>
        <circle cx="-57" cy="24" r="6.8" fill="none" stroke="#141315" stroke-width="4.5"/>
        <circle cx="-57" cy="24" r="2.7" fill="${SKIN}"/>

        <path d="M53 -5 C68 -12, 73 14, 55 22 Z" fill="${SKIN}" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <path d="M61 4 Q57 8 55 13" fill="none" stroke="#B67A70" stroke-width="2.2" stroke-linecap="round"/>
        <circle cx="57" cy="24" r="6.8" fill="none" stroke="#141315" stroke-width="4.5"/>
        <circle cx="57" cy="24" r="2.7" fill="${SKIN}"/>
      </g>

      <!-- Clean Tapered Anime Jaw / Face Shape -->
      <path d="M-54 -28 C-55 16, -38 47, 0 50 C38 47, 55 16, 54 -28 C53 -62, -53 -62, -54 -28 Z"
            fill="${SKIN}" stroke="${INK}" stroke-width="3.8" stroke-linejoin="round"/>
      <!-- Soft chin shading -->
      <path d="M-36 34 Q0 51 36 34 Q18 45 0 46 Q-18 45 -36 34 Z" fill="${SKIN_SHADE}" opacity="0.68"/>

      <!-- Signature Horizontal Coral Blush Across Nose & Cheeks -->
      <path d="M-44 8 Q-24 2 0 6 Q24 2 44 8 Q46 19 32 22 Q12 18 0 18 Q-12 18 -32 22 Q-46 19 -44 8 Z"
            fill="${BLUSH}" opacity="0.66"/>
      <g stroke="#B84B3C" stroke-width="1.5" stroke-linecap="round" opacity="0.68">
        <line x1="-38" y1="12" x2="-32" y2="18"/><line x1="-32" y1="12" x2="-26" y2="18"/>
        <line x1="26" y1="12" x2="32" y2="18"/><line x1="32" y1="12" x2="38" y2="18"/>
        <line x1="-4" y1="10" x2="2" y2="16"/>
      </g>

      ${brows}
      ${leftEye}
      ${rightEye}
      ${mouth}

      <!-- Sharp Messy Anime Off-White Hair Crown + Wild Tapered Locks + Middle-Part Bangs -->
      <path d="M-55 -16
               Q-78 -14 -82 -30
               Q-68 -32 -64 -40
               Q-86 -52 -74 -68
               Q-58 -62 -52 -66
               Q-58 -88 -34 -80
               Q-26 -96 -6 -82
               Q8 -98 26 -82
               Q48 -92 48 -68
               Q66 -74 78 -56
               Q64 -48 64 -40
               Q84 -32 76 -16
               Q64 -16 55 -18
               Q56 -40 36 -54
               Q42 -36 34 -20
               Q26 -38 14 -50
               Q18 -32 7 -15
               Q10 -34 2 -48
               Q0 -50 -2 -48
               Q-10 -34 -7 -15
               Q-18 -32 -14 -50
               Q-26 -38 -34 -20
               Q-42 -36 -36 -54
               Q-56 -40 -55 -16 Z"
            fill="${HAIR_LIGHT}" stroke="${INK}" stroke-width="3.6" stroke-linejoin="round"/>
      <!-- Secondary tapered strand linework -->
      <path d="M-40 -58 Q-24 -70 -10 -56 M10 -58 Q26 -70 42 -56 M-62 -46 Q-48 -54 -40 -46 M62 -46 Q48 -54 40 -46"
            fill="none" stroke="${INK}" stroke-width="2.2" stroke-linecap="round" opacity="0.58"/>
    </g>`;
}

function buildHandSVG(mode = 'open', angleDeg = 0, scale = 1, filterId = '') {
  const fAttr = filterId ? `filter="url(#${filterId})"` : '';
  let shape = '';
  if (mode === 'point') {
    shape = `
      <path d="M-8 -8 C-2 -12, 8 -10, 22 -5 C25 -4, 25 2, 20 3 L8 4 C10 10, 4 14, -4 12 C-12 10, -14 -2, -8 -8 Z"
            fill="${SKIN}" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>`;
  } else if (mode === 'grip' || mode === 'fist') {
    shape = `
      <ellipse cx="3" cy="0" rx="11" ry="9.5" fill="${SKIN}" stroke="${INK}" stroke-width="3.6"/>
      <path d="M-2 -6 Q5 -2 2 5" fill="none" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/>`;
  } else if (mode === 'wave') {
    shape = `
      <path d="M-8 6 C-12 -2, -8 -14, -2 -16 C1 -17, 3 -9, 3 -9 C5 -18, 10 -18, 11 -8 C14 -16, 18 -13, 16 -4 C19 -8, 22 -4, 17 4 C14 11, -2 13, -8 6 Z"
            fill="${SKIN}" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>`;
  } else {
    // Expressive cartoon 4-finger open hand
    shape = `
      <path d="M-9 -5 C-7 -12, 2 -14, 9 -10 L18 -12 C21 -12, 21 -7, 16 -5 L20 -2 C22 0, 20 4, 15 3 L17 7 C18 10, 14 12, 9 9 C2 13, -8 10, -10 2 Z"
            fill="${SKIN}" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>`;
  }
  return `<g transform="rotate(${angleDeg.toFixed(2)}) scale(${scale.toFixed(3)})" ${fAttr}>${shape}</g>`;
}

function buildPropSVG(prop, scale = 1, angleDeg = 0) {
  if (!prop || prop === 'none') return '';
  let content = '';

  if (prop === 'umbrella') {
    content = `
      <g transform="rotate(-22)">
        <path d="M0 10 L0 -86 C0 -94, -10 -94, -10 -86" fill="none" stroke="${INK}" stroke-width="4.5" stroke-linecap="round"/>
        <path d="M-66 -54 Q0 -116 66 -54 Q44 -60 22 -52 Q0 -62 -22 -52 Q-44 -60 -66 -54 Z"
              fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="3.8" stroke-linejoin="round"/>
        <path d="M0 -88 L-22 -52 M0 -88 L22 -52" fill="none" stroke="${INK}" stroke-width="2.4"/>
        <circle cx="0" cy="-93" r="4" fill="#171615"/>
      </g>`;
  } else if (prop === 'card') {
    content = `
      <g transform="translate(8, -28) rotate(-10)">
        <rect x="-28" y="-34" width="64" height="46" rx="6" fill="#FAF8F4" stroke="${INK}" stroke-width="3.4"/>
        <rect x="-22" y="-27" width="52" height="10" rx="3" fill="${BLAZE_ORANGE}"/>
        <line x1="-22" y1="-8" x2="20" y2="-8" stroke="${INK}" stroke-width="2.8" stroke-linecap="round"/>
        <line x1="-22" y1="1" x2="10" y2="1" stroke="#8C8379" stroke-width="2.6" stroke-linecap="round"/>
      </g>`;
  } else if (prop === 'pointer') {
    content = `
      <g transform="rotate(${(angleDeg * 0.65 - 12).toFixed(2)})">
        <line x1="-8" y1="0" x2="128" y2="-28" stroke="#22201E" stroke-width="5.2" stroke-linecap="round"/>
        <circle cx="130" cy="-28.5" r="7" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.6"/>
      </g>`;
  } else if (prop === 'magnifier') {
    content = `
      <g transform="translate(14, -16) rotate(-18)">
        <line x1="0" y1="0" x2="0" y2="34" stroke="${BLAZE_ORANGE}" stroke-width="7.5" stroke-linecap="round"/>
        <line x1="0" y1="0" x2="0" y2="34" stroke="${INK}" stroke-width="2.2" stroke-linecap="round" opacity="0.4"/>
        <circle cx="0" cy="-22" r="24" fill="rgba(182, 224, 248, 0.42)" stroke="#1E1C1B" stroke-width="5.2"/>
        <path d="M-12 -30 Q-4 -38 8 -34" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" opacity="0.85"/>
      </g>`;
  } else if (prop === 'pencil') {
    content = `
      <g transform="rotate(${(angleDeg * 0.5 + 16).toFixed(2)})">
        <rect x="-12" y="-6" width="84" height="13" rx="3" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="3"/>
        <polygon points="72,-6 92,0.5 72,7" fill="#F2DEC4" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
        <polygon points="84,-2 92,0.5 84,3" fill="${INK}"/>
      </g>`;
  } else if (prop === 'medal') {
    content = `
      <g transform="translate(6, 12)">
        <polygon points="-12,-20 0,0 12,-20" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2.8"/>
        <circle cx="0" cy="14" r="17" fill="#F6B84E" stroke="${INK}" stroke-width="3.2"/>
        <circle cx="0" cy="14" r="10" fill="${BLAZE_ORANGE}" stroke="${INK}" stroke-width="2"/>
        <polygon points="0,7 2.4,12 7.8,12.5 3.8,16 4.8,21 0,18.2 -4.8,21 -3.8,16 -7.8,12.5 -2.4,12" fill="#FFFDF8"/>
      </g>`;
  }

  return `<g transform="scale(${scale.toFixed(3)})">${content}</g>`;
}

/**
 * Create a 陈与小金-style Head-Hand White Hair Boy rig inside `container`.
 * Uses world-space SVG overlay so `(x, y)` and `leftHandTarget` / `rightHandTarget`
 * share exact world coordinates with 2.5D UI cards.
 */
export function createHeadHandActor(container, opts = {}) {
  const uid = ++rigUidCounter;
  const worldW = opts.worldWidth ?? 6000;
  const worldH = opts.worldHeight ?? 4000;
  const inkFilterId = `poc-ink-wobble-${uid}`;
  const fgInkFilterId = `poc-fg-ink-wobble-${uid}`;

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
      <filter id="${inkFilterId}" x="-15%" y="-15%" width="130%" height="130%">
        <feTurbulence type="fractalNoise" baseFrequency="0.032" numOctaves="2" seed="7" result="wobble"/>
        <feDisplacementMap in="SourceGraphic" in2="wobble" scale="1.6" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <radialGradient id="poc-shadow-${uid}" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="rgba(26, 22, 18, 0.34)"/>
        <stop offset="68%" stop-color="rgba(26, 22, 18, 0.14)"/>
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
    });
    foregroundSvg.innerHTML = `
      <defs>
        <filter id="${fgInkFilterId}" x="-20%" y="-20%" width="140%" height="140%">
          <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="11" result="wobble"/>
          <feDisplacementMap in="SourceGraphic" in2="wobble" scale="1.4" xChannelSelector="R" yChannelSelector="G"/>
        </filter>
        <filter id="poc-hand-drop-${uid}" x="-30%" y="-30%" width="160%" height="160%">
          <feDropShadow dx="4" dy="8" stdDeviation="6" flood-color="#14110E" flood-opacity="0.28"/>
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

  function renderArmAndHand(armIK, handMode, scale, prop, filterId) {
    const { shoulder, ctrl, target, tangentAngleDeg } = armIK;
    const split = splitQuadBezierAt(shoulder, ctrl, target, 0.28);
    const sleeveD = `M ${split.first[0][0].toFixed(2)} ${split.first[0][1].toFixed(2)} Q ${split.first[1][0].toFixed(2)} ${split.first[1][1].toFixed(2)} ${split.first[2][0].toFixed(2)} ${split.first[2][1].toFixed(2)}`;
    const armD = `M ${split.second[0][0].toFixed(2)} ${split.second[0][1].toFixed(2)} Q ${split.second[1][0].toFixed(2)} ${split.second[1][1].toFixed(2)} ${split.second[2][0].toFixed(2)} ${split.second[2][1].toFixed(2)}`;

    return `
      <g>
        <g filter="url(#${filterId})">
          <!-- Elastic dark-brown ink arm -->
          <path d="${armD}" fill="none" stroke="${INK}" stroke-width="${(6.4 * scale).toFixed(2)}" stroke-linecap="round"/>
          <!-- Iconic black half-sleeve cuff at shoulder -->
          <path d="${sleeveD}" fill="none" stroke="${SLEEVE_BLACK}" stroke-width="${(18 * scale).toFixed(2)}" stroke-linecap="round"/>
          <path d="${sleeveD}" fill="none" stroke="${INK}" stroke-width="${(21 * scale).toFixed(2)}" stroke-linecap="round" opacity="0.25"/>
        </g>
        <g transform="translate(${target[0].toFixed(2)}, ${target[1].toFixed(2)})">
          ${prop && prop !== 'none' ? buildPropSVG(prop, scale, tangentAngleDeg) : ''}
          ${buildHandSVG(handMode, tangentAngleDeg, scale, filterId)}
        </g>
      </g>`;
  }

  function setPose(pose = {}) {
    lastPose = pose;
    const x = pose.x ?? opts.x ?? 3000;
    const y = pose.y ?? opts.y ?? 2000;
    const s = pose.scale ?? opts.scale ?? 1.0;
    const headTiltDeg = pose.headTiltDeg ?? 0;
    const expression = pose.expression ?? opts.expression ?? 'deadpan';
    const expressionSrc = pose.expressionSrc ?? opts.expressionMap?.[expression] ?? opts.headSrc ?? null;
    const walkPhase = pose.walkPhase ?? 0;
    const idlePhase = pose.idlePhase ?? 0;
    const faceDir = pose.faceDir ?? 1; // +1 right/front, -1 flipped
    const prop = pose.prop ?? 'none';
    const propSide = pose.propSide ?? 'right';
    const fgSide = pose.foregroundHandSide ?? (foregroundLayer ? 'right' : 'none');

    // Subtle spring idle bounce so character never looks frozen
    const idleBobY = Math.sin(idlePhase * 3.1) * 4.5 * s;
    const walkBounceY = walkPhase !== 0 ? -Math.abs(Math.sin(walkPhase)) * 11 * s : 0;
    const bodyBobY = idleBobY + walkBounceY;
    const legSwingA = Math.sin(walkPhase) * 18 * s;
    const legSwingB = -Math.sin(walkPhase) * 18 * s;
    const footLiftA = Math.max(0, Math.cos(walkPhase)) * 11 * s;
    const footLiftB = Math.max(0, -Math.cos(walkPhase)) * 11 * s;

    const hipY = y - 62 * s + bodyBobY * 0.7;
    const shoulderY = y - 134 * s + bodyBobY;
    const headCenterY = y - 224 * s + bodyBobY * 1.15;

    const leftShoulder = [x - 32 * s, shoulderY];
    const rightShoulder = [x + 32 * s, shoulderY];

    const defaultLeftHand = [
      x - 68 * s + Math.sin(idlePhase * 2.2) * 5 * s,
      y - 76 * s + bodyBobY * 0.5,
    ];
    const defaultRightHand = [
      x + 68 * s + Math.cos(idlePhase * 2.4) * 5 * s,
      y - 78 * s + bodyBobY * 0.5,
    ];

    const leftTarget = pose.leftHandTarget ?? defaultLeftHand;
    const rightTarget = pose.rightHandTarget ?? defaultRightHand;
    lastHands = { left: [...leftTarget], right: [...rightTarget] };

    const leftArmIK = solveElasticArmIK(leftShoulder, leftTarget, 128 * s, -1, s);
    const rightArmIK = solveElasticArmIK(rightShoulder, rightTarget, 128 * s, 1, s);

    const leftHandMode = pose.leftHandMode ?? (prop !== 'none' && propSide === 'left' ? 'grip' : 'open');
    const rightHandMode = pose.rightHandMode ?? (prop !== 'none' && propSide === 'right' ? 'grip' : 'point');

    const leftProp = propSide === 'left' ? prop : 'none';
    const rightProp = propSide === 'right' ? prop : 'none';

    const leftInFg = foregroundLayer && (fgSide === 'left' || fgSide === 'both');
    const rightInFg = foregroundLayer && (fgSide === 'right' || fgSide === 'both');

    const leftArmMarkup = renderArmAndHand(leftArmIK, leftHandMode, s, leftProp, leftInFg ? fgInkFilterId : inkFilterId);
    const rightArmMarkup = renderArmAndHand(rightArmIK, rightHandMode, s, rightProp, rightInFg ? fgInkFilterId : inkFilterId);

    const shadowW = (62 + Math.abs(bodyBobY) * 0.4) * s;
    const shadowH = 14 * s;

    // Head element (external transparent PNG sprite or crisp inline White Hair Boy SVG)
    const headMarkup = expressionSrc
      ? `<image href="${expressionSrc}" x="-96.0" y="-96.0" width="192" height="178" preserveAspectRatio="xMidYMid meet"/>`
      : buildWhiteHairBoyHeadSVG(expression, inkFilterId);

    // Compact Chen & Xiaojin style torso with White Hair Boy black-collar white tee + charcoal shorts
    const torsoMarkup = `
      <g filter="url(#${inkFilterId})">
        <!-- Stubby sketchy ink legs + shoes -->
        <path d="M ${(x - 16 * s).toFixed(2)} ${hipY.toFixed(2)} Q ${(x - 20 * s + legSwingA * 0.4).toFixed(2)} ${(y - 28 * s).toFixed(2)} ${(x - 22 * s + legSwingA).toFixed(2)} ${(y - 4 * s - footLiftA).toFixed(2)}"
              fill="none" stroke="${INK}" stroke-width="${(6.4 * s).toFixed(2)}" stroke-linecap="round"/>
        <ellipse cx="${(x - 26 * s + legSwingA).toFixed(2)}" cy="${(y - 3 * s - footLiftA).toFixed(2)}" rx="${(14 * s).toFixed(2)}" ry="${(7 * s).toFixed(2)}"
                 fill="${SHOE_DARK}" stroke="${INK}" stroke-width="${(3.2 * s).toFixed(2)}"/>

        <path d="M ${(x + 16 * s).toFixed(2)} ${hipY.toFixed(2)} Q ${(x + 20 * s + legSwingB * 0.4).toFixed(2)} ${(y - 28 * s).toFixed(2)} ${(x + 22 * s + legSwingB).toFixed(2)} ${(y - 4 * s - footLiftB).toFixed(2)}"
              fill="none" stroke="${INK}" stroke-width="${(6.4 * s).toFixed(2)}" stroke-linecap="round"/>
        <ellipse cx="${(x + 26 * s + legSwingB).toFixed(2)}" cy="${(y - 3 * s - footLiftB).toFixed(2)}" rx="${(14 * s).toFixed(2)}" ry="${(7 * s).toFixed(2)}"
                 fill="${SHOE_DARK}" stroke="${INK}" stroke-width="${(3.2 * s).toFixed(2)}"/>

        <!-- Dark charcoal loose pants hem -->
        <path d="M ${(x - 32 * s).toFixed(2)} ${(hipY - 12 * s).toFixed(2)} L ${(x + 32 * s).toFixed(2)} ${(hipY - 12 * s).toFixed(2)} L ${(x + 34 * s).toFixed(2)} ${(hipY + 14 * s).toFixed(2)} L ${(x + 4 * s).toFixed(2)} ${(hipY + 14 * s).toFixed(2)} L ${x.toFixed(2)} ${(hipY + 2 * s).toFixed(2)} L ${(x - 4 * s).toFixed(2)} ${(hipY + 14 * s).toFixed(2)} L ${(x - 34 * s).toFixed(2)} ${(hipY + 14 * s).toFixed(2)} Z"
              fill="${PANTS_DARK}" stroke="${INK}" stroke-width="${(3.5 * s).toFixed(2)}" stroke-linejoin="round"/>

        <!-- Oversized crisp white ringer tee torso -->
        <path d="M ${(x - 33 * s).toFixed(2)} ${(shoulderY - 8 * s).toFixed(2)}
                 C ${(x - 40 * s).toFixed(2)} ${(shoulderY + 24 * s).toFixed(2)}, ${(x - 39 * s).toFixed(2)} ${(hipY - 18 * s).toFixed(2)}, ${(x - 36 * s).toFixed(2)} ${(hipY - 4 * s).toFixed(2)}
                 Q ${x.toFixed(2)} ${(hipY + 3 * s).toFixed(2)} ${(x + 36 * s).toFixed(2)} ${(hipY - 4 * s).toFixed(2)}
                 C ${(x + 39 * s).toFixed(2)} ${(hipY - 18 * s).toFixed(2)}, ${(x + 40 * s).toFixed(2)} ${(shoulderY + 24 * s).toFixed(2)}, ${(x + 33 * s).toFixed(2)} ${(shoulderY - 8 * s).toFixed(2)}
                 Q ${x.toFixed(2)} ${(shoulderY - 14 * s).toFixed(2)} ${(x - 33 * s).toFixed(2)} ${(shoulderY - 8 * s).toFixed(2)} Z"
              fill="${SHIRT_WHITE}" stroke="${INK}" stroke-width="${(3.8 * s).toFixed(2)}" stroke-linejoin="round"/>
        <!-- Subtle tee fold crease -->
        <path d="M ${(x - 20 * s).toFixed(2)} ${(hipY - 22 * s).toFixed(2)} Q ${(x - 6 * s).toFixed(2)} ${(hipY - 14 * s).toFixed(2)} ${(x + 12 * s).toFixed(2)} ${(hipY - 19 * s).toFixed(2)}"
              fill="none" stroke="${SHIRT_SHADE}" stroke-width="${(3 * s).toFixed(2)}" stroke-linecap="round"/>

        <!-- Iconic thick black collar ring + short neck connecting chin to shirt -->
        <rect x="${(x - 10 * s).toFixed(2)}" y="${(shoulderY - 34 * s).toFixed(2)}" width="${(20 * s).toFixed(2)}" height="${(28 * s).toFixed(2)}"
              rx="${(6 * s).toFixed(2)}" fill="${SKIN}" stroke="${INK}" stroke-width="${(3.4 * s).toFixed(2)}"/>
        <path d="M ${(x - 19 * s).toFixed(2)} ${(shoulderY - 10 * s).toFixed(2)} Q ${x.toFixed(2)} ${(shoulderY + 8 * s).toFixed(2)} ${(x + 19 * s).toFixed(2)} ${(shoulderY - 10 * s).toFixed(2)}"
              fill="none" stroke="${SLEEVE_BLACK}" stroke-width="${(8.5 * s).toFixed(2)}" stroke-linecap="round"/>
      </g>`;

    bodyLayer.innerHTML = `
      <!-- Ground contact shadow -->
      <ellipse cx="${x.toFixed(2)}" cy="${(y + 4 * s).toFixed(2)}" rx="${shadowW.toFixed(2)}" ry="${shadowH.toFixed(2)}"
               fill="url(#poc-shadow-${uid})"/>
      ${!leftInFg ? leftArmMarkup : ''}
      ${torsoMarkup}
      <!-- Oversized Head -->
      <g transform="translate(${x.toFixed(2)}, ${headCenterY.toFixed(2)}) scale(${(s * 1.18 * faceDir).toFixed(4)}, ${(s * 1.18).toFixed(4)}) rotate(${headTiltDeg.toFixed(2)})">
        ${headMarkup}
      </g>
      ${!rightInFg ? rightArmMarkup : ''}
    `;

    if (foregroundLayer) {
      foregroundLayer.innerHTML = `
        ${leftInFg ? leftArmMarkup : ''}
        ${rightInFg ? rightArmMarkup : ''}
      `;
    }
  }

  // Initial default idle pose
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
    getHandAnchor: (side = 'right') => [...(side === 'left' ? lastHands.left : lastHands.right)],
    getPose: () => lastPose,
    destroy() {
      rootSvg.remove();
      if (foregroundSvg) foregroundSvg.remove();
    },
  };
}

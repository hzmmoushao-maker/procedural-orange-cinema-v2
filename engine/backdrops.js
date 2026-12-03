/**
 * procedural-orange-cinema-v2 — 3-Backdrop Studio World System
 * Signature Blaze Orange (#F25114) x zero-tint warm neutrals:
 *   1. "daylight_paper" : Warm studio paper (#EFECE5 -> #CFCBC2 vignette) + fine SVG feTurbulence grain
 *   2. "dark_studio"    : Warm charcoal studio (#171615 -> #0D0D0D vignette) + micro-dot grid + soft rim
 *   3. "video_backdrop" : Full-bleed <video> / image plate with luminance scrim, optical blur, & breathing push
 */

export const BLAZE_ORANGE = '#F25114';
export const BACKDROP_MODES = Object.freeze(['daylight_paper', 'dark_studio', 'video_backdrop']);

let instanceCounter = 0;

function ensureLayerRoot(container) {
  const root = document.createElement('div');
  root.className = 'poc-backdrop-layer';
  Object.assign(root.style, {
    position: 'absolute',
    inset: '0',
    width: '100%',
    height: '100%',
    overflow: 'hidden',
    pointerEvents: 'none',
    zIndex: '0',
    userSelect: 'none',
  });
  container.appendChild(root);
  return root;
}

function buildPaperGrainSvg(uid) {
  return `
    <svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" style="position:absolute;inset:0;width:100%;height:100%;opacity:0.32;mix-blend-mode:multiply;">
      <defs>
        <filter id="paper-grain-${uid}" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB">
          <feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="4" seed="17" stitchTiles="stitch" result="noise"/>
          <feColorMatrix type="matrix" values="
            0 0 0 0 0.45
            0 0 0 0 0.42
            0 0 0 0 0.38
            0 0 0 0.22 0" in="noise" result="warmNoise"/>
        </filter>
      </defs>
      <rect width="100%" height="100%" filter="url(#paper-grain-${uid})"/>
    </svg>`;
}

function buildDarkGrainSvg(uid) {
  return `
    <svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" style="position:absolute;inset:0;width:100%;height:100%;opacity:0.24;mix-blend-mode:screen;">
      <defs>
        <filter id="dark-grain-${uid}" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="3" seed="29" stitchTiles="stitch" result="noise"/>
          <feColorMatrix type="matrix" values="
            0 0 0 0 0.85
            0 0 0 0 0.80
            0 0 0 0 0.74
            0 0 0 0.14 0" in="noise"/>
        </filter>
      </defs>
      <rect width="100%" height="100%" filter="url(#dark-grain-${uid})"/>
    </svg>`;
}

function buildSyntheticVideoPlate(accentHex) {
  return `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice" style="width:100%;height:100%;display:block;">
      <defs>
        <radialGradient id="vb-bg" cx="42%" cy="46%" r="72%">
          <stop offset="0%" stop-color="#2A2624"/>
          <stop offset="55%" stop-color="#181615"/>
          <stop offset="100%" stop-color="#0E0D0C"/>
        </radialGradient>
        <radialGradient id="vb-orb-orange" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="${accentHex}" stop-opacity="0.58"/>
          <stop offset="55%" stop-color="${accentHex}" stop-opacity="0.16"/>
          <stop offset="100%" stop-color="${accentHex}" stop-opacity="0"/>
        </radialGradient>
        <radialGradient id="vb-orb-blue" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#6FA6D6" stop-opacity="0.34"/>
          <stop offset="65%" stop-color="#6FA6D6" stop-opacity="0.06"/>
          <stop offset="100%" stop-color="#6FA6D6" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <rect width="1920" height="1080" fill="url(#vb-bg)"/>
      <!-- Out-of-focus studio desk / monitor bokeh silhouettes -->
      <rect x="140" y="120" width="980" height="620" rx="22" fill="#232225" stroke="#363331" stroke-width="3" opacity="0.72"/>
      <rect x="180" y="165" width="900" height="530" rx="12" fill="#141315"/>
      <rect x="230" y="220" width="420" height="22" rx="6" fill="${accentHex}" opacity="0.65"/>
      <rect x="230" y="270" width="680" height="14" rx="5" fill="#E3DFD7" opacity="0.28"/>
      <rect x="230" y="302" width="540" height="14" rx="5" fill="#E3DFD7" opacity="0.22"/>
      <rect x="230" y="365" width="760" height="240" rx="10" fill="#1C1A1C" stroke="#2D2A29" stroke-width="2"/>
      <path d="M265 550 C 400 540, 470 410, 620 435 C 745 456, 820 390, 945 395" fill="none" stroke="${accentHex}" stroke-width="8" stroke-linecap="round" opacity="0.82"/>
      <circle cx="1480" cy="280" r="340" fill="url(#vb-orb-orange)"/>
      <circle cx="380" cy="860" r="300" fill="url(#vb-orb-blue)"/>
      <circle cx="1290" cy="790" r="190" fill="url(#vb-orb-orange)" opacity="0.7"/>
    </svg>`;
}

/**
 * Create a switchable 3-world studio backdrop layer inside `container`.
 * @param {HTMLElement} container
 * @param {'daylight_paper'|'dark_studio'|'video_backdrop'} mode
 * @param {object} opts
 */
export function createBackdropLayer(container, mode = 'daylight_paper', opts = {}) {
  const uid = ++instanceCounter;
  const root = ensureLayerRoot(container);

  let currentMode = BACKDROP_MODES.includes(mode) ? mode : 'daylight_paper';
  let currentOpts = {
    accentHex: BLAZE_ORANGE,
    dimOpacity: 0.48,
    blurPx: 10,
    breathAmp: 0.045,
    breathPeriodS: 9.0,
    parallaxFactor: 0.06,
    showStudioTicks: true,
    src: null,
    poster: null,
    kind: 'auto', // 'auto' | 'video' | 'image' | 'synthetic'
    ...opts,
  };

  let dynamicRefs = {};

  function renderDOM() {
    root.innerHTML = '';
    dynamicRefs = {};
    const accent = currentOpts.accentHex || BLAZE_ORANGE;

    if (currentMode === 'daylight_paper') {
      // Warm macro studio paper (#EFECE5 -> #CFCBC2 vignette), zero sterile #FFFFFF glare
      const base = document.createElement('div');
      Object.assign(base.style, {
        position: 'absolute',
        inset: '-6%',
        background: `
          radial-gradient(ellipse 76% 68% at 50% 44%, #EFECE5 0%, #E5E1D8 48%, #D7D3C9 78%, #CFCBC2 100%)
        `,
      });

      const keyLight = document.createElement('div');
      Object.assign(keyLight.style, {
        position: 'absolute',
        inset: '-10%',
        background: `
          linear-gradient(128deg, rgba(250, 247, 240, 0.42) 0%, rgba(239, 236, 229, 0.0) 48%, rgba(168, 161, 149, 0.24) 100%),
          radial-gradient(circle at 22% 18%, rgba(242, 81, 20, 0.055) 0%, rgba(242, 81, 20, 0) 44%)
        `,
      });

      // Subtle architectural micro-grid + editorial registration marks
      const grid = document.createElement('div');
      Object.assign(grid.style, {
        position: 'absolute',
        inset: '-12%',
        backgroundImage: `
          radial-gradient(circle, rgba(64, 58, 50, 0.14) 1px, transparent 1px)
        `,
        backgroundSize: '44px 44px',
        opacity: '0.45',
      });

      const grain = document.createElement('div');
      Object.assign(grain.style, { position: 'absolute', inset: '0' });
      grain.innerHTML = buildPaperGrainSvg(uid);

      root.append(base, keyLight, grid, grain);

      if (currentOpts.showStudioTicks) {
        const ticks = document.createElement('div');
        Object.assign(ticks.style, {
          position: 'absolute',
          inset: '26px',
          border: '1px solid rgba(58, 52, 46, 0.09)',
          borderRadius: '2px',
        });
        ticks.innerHTML = `
          <div style="position:absolute;top:-1px;left:28px;width:36px;height:3px;background:${accent};opacity:0.85;"></div>
          <div style="position:absolute;bottom:-1px;right:28px;width:36px;height:3px;background:${accent};opacity:0.85;"></div>
          <div style="position:absolute;top:14px;right:18px;font:600 11px/1 Inter, sans-serif;letter-spacing:0.16em;color:rgba(46,42,38,0.42);">STUDIO // PAPER 01</div>
        `;
        root.appendChild(ticks);
      }

      dynamicRefs = { grid, keyLight };
    } else if (currentMode === 'dark_studio') {
      // Warm charcoal studio (#171615 -> #0D0D0D vignette), zero dead #000000 void
      const base = document.createElement('div');
      Object.assign(base.style, {
        position: 'absolute',
        inset: '-6%',
        background: `
          radial-gradient(ellipse 74% 66% at 50% 42%, #1D1B1A 0%, #171615 44%, #111010 78%, #0D0D0D 100%)
        `,
      });

      const rimFalloff = document.createElement('div');
      Object.assign(rimFalloff.style, {
        position: 'absolute',
        inset: '-8%',
        background: `
          radial-gradient(circle at 82% 24%, rgba(242, 81, 20, 0.13) 0%, rgba(242, 81, 20, 0.03) 28%, rgba(242, 81, 20, 0) 58%),
          radial-gradient(circle at 18% 78%, rgba(111, 166, 214, 0.08) 0%, rgba(111, 166, 214, 0) 48%)
        `,
      });

      const microDots = document.createElement('div');
      Object.assign(microDots.style, {
        position: 'absolute',
        inset: '-12%',
        backgroundImage: 'radial-gradient(circle, rgba(239, 236, 229, 0.13) 1px, transparent 1px)',
        backgroundSize: '38px 38px',
        opacity: '0.7',
      });

      const grain = document.createElement('div');
      Object.assign(grain.style, { position: 'absolute', inset: '0' });
      grain.innerHTML = buildDarkGrainSvg(uid);

      root.append(base, microDots, rimFalloff, grain);

      if (currentOpts.showStudioTicks) {
        const ticks = document.createElement('div');
        Object.assign(ticks.style, {
          position: 'absolute',
          inset: '26px',
          border: '1px solid rgba(239, 236, 229, 0.08)',
        });
        ticks.innerHTML = `
          <div style="position:absolute;top:-1px;left:28px;width:40px;height:3px;background:${accent};"></div>
          <div style="position:absolute;bottom:-1px;right:28px;width:40px;height:3px;background:${accent};"></div>
          <div style="position:absolute;top:14px;right:18px;font:600 11px/1 Inter, sans-serif;letter-spacing:0.16em;color:rgba(239,236,229,0.36);">STUDIO // DARKROOM</div>
        `;
        root.appendChild(ticks);
      }

      dynamicRefs = { grid: microDots, rimFalloff };
    } else {
      // "video_backdrop"
      const mediaWrap = document.createElement('div');
      Object.assign(mediaWrap.style, {
        position: 'absolute',
        inset: '-4%',
        width: '108%',
        height: '108%',
        transformOrigin: '50% 50%',
        filter: `blur(${Number(currentOpts.blurPx ?? 10).toFixed(2)}px) saturate(0.92)`,
      });

      const src = currentOpts.src;
      const isVideo =
        currentOpts.kind === 'video' ||
        (currentOpts.kind === 'auto' && typeof src === 'string' && /\.(mp4|webm|mov|m4v)(\?.*)?$/i.test(src));

      let videoEl = null;
      if (src && isVideo) {
        videoEl = document.createElement('video');
        videoEl.src = src;
        if (currentOpts.poster) videoEl.poster = currentOpts.poster;
        videoEl.muted = true;
        videoEl.playsInline = true;
        videoEl.loop = true;
        videoEl.preload = 'auto';
        Object.assign(videoEl.style, {
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          display: 'block',
        });
        mediaWrap.appendChild(videoEl);
      } else if (src) {
        const imgEl = document.createElement('img');
        imgEl.src = src;
        imgEl.alt = 'studio backdrop plate';
        Object.assign(imgEl.style, {
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          display: 'block',
        });
        mediaWrap.appendChild(imgEl);
      } else {
        mediaWrap.innerHTML = buildSyntheticVideoPlate(accent);
      }

      const scrim = document.createElement('div');
      const dim = Math.max(0, Math.min(0.92, currentOpts.dimOpacity ?? 0.48));
      Object.assign(scrim.style, {
        position: 'absolute',
        inset: '0',
        background: `
          radial-gradient(ellipse 80% 72% at 50% 48%, rgba(14, 13, 12, ${(dim * 0.72).toFixed(3)}) 0%, rgba(12, 11, 10, ${Math.min(0.92, dim * 1.25).toFixed(3)}) 100%)
        `,
      });

      const accentGlow = document.createElement('div');
      Object.assign(accentGlow.style, {
        position: 'absolute',
        inset: '0',
        background: `radial-gradient(circle at 85% 18%, rgba(242, 81, 20, 0.14) 0%, rgba(242, 81, 20, 0) 42%)`,
      });

      root.append(mediaWrap, scrim, accentGlow);
      dynamicRefs = { mediaWrap, videoEl, scrim };
    }
  }

  renderDOM();

  function update(t = 0, camState = null) {
    const cx = camState?.x ?? 3000;
    const cy = camState?.y ?? 2000;
    const pf = currentOpts.parallaxFactor ?? 0.06;
    const px = -((cx - 3000) * pf);
    const py = -((cy - 2000) * pf);

    if (dynamicRefs.grid) {
      dynamicRefs.grid.style.transform = `translate3d(${(px % 44).toFixed(2)}px, ${(py % 44).toFixed(2)}px, 0px)`;
    }

    if (currentMode === 'video_backdrop' && dynamicRefs.mediaWrap) {
      const period = Math.max(2.0, currentOpts.breathPeriodS ?? 9.0);
      const amp = currentOpts.breathAmp ?? 0.045;
      const breath = 1.0 + amp * (0.5 - 0.5 * Math.cos((2 * Math.PI * t) / period));
      const panX = Math.sin((t * 0.45)) * 10 + px * 0.25;
      const panY = Math.cos((t * 0.35)) * 6 + py * 0.25;
      dynamicRefs.mediaWrap.style.transform =
        `translate3d(${panX.toFixed(2)}px, ${panY.toFixed(2)}px, 0px) scale(${breath.toFixed(5)})`;

      if (dynamicRefs.videoEl && dynamicRefs.videoEl.readyState >= 1) {
        const dur = dynamicRefs.videoEl.duration;
        if (Number.isFinite(dur) && dur > 0) {
          const targetT = ((t % dur) + dur) % dur;
          if (Math.abs(dynamicRefs.videoEl.currentTime - targetT) > 0.015) {
            dynamicRefs.videoEl.currentTime = targetT;
          }
        }
      }
    }
  }

  function setMode(nextMode, nextOpts = {}) {
    const normalized = BACKDROP_MODES.includes(nextMode) ? nextMode : currentMode;
    currentMode = normalized;
    currentOpts = { ...currentOpts, ...nextOpts };
    renderDOM();
    update(0, null);
  }

  function destroy() {
    root.remove();
  }

  return {
    el: root,
    get mode() {
      return currentMode;
    },
    setMode,
    update,
    destroy,
  };
}

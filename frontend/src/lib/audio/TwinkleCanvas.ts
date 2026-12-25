/**
 * Floating Musical Note Pop-Out Canvas (plain TypeScript, OUTSIDE Svelte $state reactivity).
 *
 * Strictly enforces rules.md & phase.md:
 * - Runs completely outside Svelte `$state` reactivity.
 * - Caps `devicePixelRatio` at `1.5` and pauses `requestAnimationFrame` when `document.hidden` or paused.
 * - Replaces generic dots with floating musical notes (`♩`, `♪`, `♫`, `♬` + pitch badge like `C4`, `G4`)
 *   springing upward from pressed keys and active orchestra rows in the active theme's accent color.
 */

interface NotePopout {
  x: number;
  y: number;
  vx: number;
  vy: number;
  glyph: string;
  label: string;
  scale: number;
  life: number;
  maxLife: number;
  color: string;
  tilt: number;
}

interface PopRing {
  x: number;
  y: number;
  radius: number;
  maxRadius: number;
  life: number;
  maxLife: number;
  color: string;
}

const NOTE_GLYPHS = ['♩', '♪', '♫', '♬'] as const;

export interface TwinkleCanvasController {
  burst(xNorm: number, velocity?: number, label?: string, colorOverride?: string): void;
  refreshPalette(): void;
  setPaused(paused: boolean): void;
  destroy(): void;
}

export function createTwinkleCanvas(canvas: HTMLCanvasElement): TwinkleCanvasController {
  const ctx = canvas.getContext('2d');
  let rafId = 0;
  let destroyed = false;
  let externalPaused = false;
  let windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;
  let width = 600;
  let height = 112;
  let dpr = 1;
  let lastT = performance.now();
  let lastDrawT = 0;
  const FRAME_INTERVAL_MS = 33; // ~30 FPS cap

  let brandColor = '#0b72a8';
  let accentColor = '#b9d3ee';
  let inkColor = '#f3f6fc';
  let panelBg = 'rgba(15, 23, 42, 0.78)';

  const popouts: NotePopout[] = [];
  const rings: PopRing[] = [];
  const reducedMotion =
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function readThemePalette() {
    if (typeof window === 'undefined') return;
    const cs = getComputedStyle(document.documentElement);
    brandColor = cs.getPropertyValue('--brand').trim() || '#0b72a8';
    accentColor = cs.getPropertyValue('--accent').trim() || '#b9d3ee';
    inkColor = cs.getPropertyValue('--ink').trim() || '#f3f6fc';
    const panelRgb = cs.getPropertyValue('--panel-rgb').trim();
    panelBg = panelRgb ? `rgba(${panelRgb}, 0.86)` : 'rgba(15, 23, 42, 0.78)';
  }

  function drawStaticStaff() {
    if (!ctx) return;
    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);
    ctx.strokeStyle = accentColor;
    ctx.globalAlpha = 0.14;
    ctx.lineWidth = 1;
    for (let i = 1; i <= 5; i += 1) {
      const sy = Math.round((height / 6) * i) + 0.5;
      ctx.beginPath();
      ctx.moveTo(14, sy);
      ctx.lineTo(width - 14, sy);
      ctx.stroke();
    }
    ctx.restore();
  }

  function stopLoop() {
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
  }

  function ensureRunning() {
    if (destroyed || externalPaused || document.hidden || windowBlurred || rafId) return;
    if (popouts.length === 0 && rings.length === 0) return;
    lastT = performance.now();
    lastDrawT = 0;
    rafId = requestAnimationFrame(frame);
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = Math.max(240, Math.round(rect.width || 600));
    height = Math.max(84, Math.round(rect.height || 112));
    dpr = Math.min(1.5, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    if (!rafId) drawStaticStaff();
  }

  function burst(xNorm: number, velocity = 0.8, label = '', colorOverride = '') {
    if (destroyed || externalPaused) return;
    const cx = Math.max(28, Math.min(width - 28, xNorm * width));
    const cy = height - 18;
    const v = Math.max(0.35, Math.min(1.0, velocity));
    const col = colorOverride || accentColor;

    rings.push({
      x: cx,
      y: cy,
      radius: 4,
      maxRadius: 20 + v * 20,
      life: 0,
      maxLife: 0.45,
      color: col
    });

    // Primary note + pitch badge popping upward
    const glyphIdx = Math.floor(Math.random() * NOTE_GLYPHS.length);
    popouts.push({
      x: cx,
      y: cy,
      vx: (Math.random() - 0.5) * 26,
      vy: -(72 + v * 48),
      glyph: NOTE_GLYPHS[glyphIdx],
      label: label.trim().slice(0, 8),
      scale: 0.95 + v * 0.28,
      life: 0,
      maxLife: reducedMotion ? 0.55 : 0.95 + Math.random() * 0.25,
      color: col,
      tilt: (Math.random() - 0.5) * 0.22
    });

    // Companion trailing grace note for visual musicality
    if (!reducedMotion) {
      popouts.push({
        x: cx + (Math.random() - 0.5) * 18,
        y: cy - 4,
        vx: (Math.random() - 0.5) * 44,
        vy: -(52 + v * 36),
        glyph: NOTE_GLYPHS[(glyphIdx + 1) % NOTE_GLYPHS.length],
        label: '',
        scale: 0.72,
        life: 0,
        maxLife: 0.72 + Math.random() * 0.2,
        color: brandColor,
        tilt: (Math.random() - 0.5) * 0.35
      });
    }

    if (popouts.length > 96) popouts.splice(0, popouts.length - 96);
    if (rings.length > 36) rings.splice(0, rings.length - 36);
    ensureRunning();
  }

  function frame(now: number) {
    rafId = 0;
    if (destroyed || externalPaused || document.hidden || windowBlurred || !ctx) {
      lastT = now;
      return;
    }

    if (lastDrawT > 0 && now - lastDrawT < FRAME_INTERVAL_MS) {
      rafId = requestAnimationFrame(frame);
      return;
    }
    lastDrawT = now;

    const dt = Math.min(0.05, Math.max(0.001, (now - lastT) / 1000));
    lastT = now;

    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);

    // Crisp staff lines
    ctx.strokeStyle = accentColor;
    ctx.globalAlpha = 0.14;
    ctx.lineWidth = 1;
    for (let i = 1; i <= 5; i += 1) {
      const sy = Math.round((height / 6) * i) + 0.5;
      ctx.beginPath();
      ctx.moveTo(14, sy);
      ctx.lineTo(width - 14, sy);
      ctx.stroke();
    }

    // Ripple rings
    for (let i = rings.length - 1; i >= 0; i -= 1) {
      const rg = rings[i];
      rg.life += dt;
      if (rg.life >= rg.maxLife) {
        rings.splice(i, 1);
        continue;
      }
      const p = rg.life / rg.maxLife;
      const ease = 1 - Math.pow(1 - p, 3);
      rg.radius = 4 + (rg.maxRadius - 4) * ease;
      ctx.globalAlpha = (1 - p) * 0.5;
      ctx.strokeStyle = rg.color;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(rg.x, rg.y, rg.radius, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Floating musical note pop-outs (`♩`, `♪`, `♫`, `♬` + pitch badge)
    for (let i = popouts.length - 1; i >= 0; i -= 1) {
      const np = popouts[i];
      np.life += dt;
      if (np.life >= np.maxLife) {
        popouts.splice(i, 1);
        continue;
      }
      const p = np.life / np.maxLife;
      np.x += np.vx * dt;
      np.y += np.vy * dt;
      np.vx *= 0.96;
      np.vy *= 0.945; // gentle spring ease upward

      const popIn = Math.min(1, p * 6.5);
      const springScale = np.scale * (0.7 + 0.38 * Math.sin(popIn * Math.PI * 0.65));
      const alpha = Math.min(1, p * 5.0) * (1 - Math.pow(p, 1.8));

      ctx.save();
      ctx.translate(np.x, np.y);
      ctx.rotate(np.tilt * (1 - p * 0.5));
      ctx.scale(springScale, springScale);
      ctx.globalAlpha = Math.max(0, alpha);

      // Musical note glyph
      ctx.font = '700 20px "Segoe UI Symbol", "Cambria Math", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = np.color;
      ctx.fillText(np.glyph, 0, 0);

      // Pitch pill badge next to primary note (e.g. C4, G4)
      if (np.label) {
        ctx.font = '600 10.5px ui-monospace, Consolas, monospace';
        const tw = ctx.measureText(np.label).width;
        const bw = tw + 10;
        const bh = 16;
        const bx = 11;
        const by = -8;
        ctx.fillStyle = panelBg;
        ctx.strokeStyle = np.color;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(bx, by, bw, bh, 7);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = inkColor;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(np.label, bx + 5, 0.5);
      }

      ctx.restore();
    }

    ctx.restore();

    if (!destroyed && !externalPaused && !document.hidden && !windowBlurred && (popouts.length > 0 || rings.length > 0)) {
      rafId = requestAnimationFrame(frame);
    }
  }

  function onVisibilityChange() {
    if (document.hidden) {
      stopLoop();
    } else {
      ensureRunning();
    }
  }

  function onWindowBlur() {
    windowBlurred = true;
    stopLoop();
  }

  function onWindowFocus() {
    windowBlurred = false;
    ensureRunning();
  }

  readThemePalette();
  resize();
  drawStaticStaff();
  const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => resize()) : null;
  ro?.observe(canvas);
  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', onVisibilityChange);
  }
  if (typeof window !== 'undefined') {
    window.addEventListener('blur', onWindowBlur);
    window.addEventListener('focus', onWindowFocus);
  }

  return {
    burst,
    refreshPalette() {
      readThemePalette();
      if (!rafId) drawStaticStaff();
    },
    setPaused(paused: boolean) {
      externalPaused = paused;
      if (paused) {
        stopLoop();
      } else {
        ensureRunning();
      }
    },
    destroy() {
      destroyed = true;
      stopLoop();
      ro?.disconnect();
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisibilityChange);
      }
      if (typeof window !== 'undefined') {
        window.removeEventListener('blur', onWindowBlur);
        window.removeEventListener('focus', onWindowFocus);
      }
      popouts.length = 0;
      rings.length = 0;
    }
  };
}

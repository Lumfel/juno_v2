/**
 * Theme-matched Ambient Canvas (stars / rain / petals / lanterns) + optional Jelly Spring Physics.
 * Runs in plain TypeScript outside Svelte $state reactivity.
 * Caps DPR at 1.5, pauses requestAnimationFrame when document.hidden, respects prefers-reduced-motion.
 */

import { THEMES, type AmbientBgMode, type ThemeKey } from './themes';
import type { PageId } from './particleEngine';

const FRAME_INTERVAL_MS = 33; // ~30 FPS cap
const HEAVY_STUDIO_PAGES = new Set<string>(['word', 'slides', 'ledger', 'workspace', 'study', 'gallery']);

export interface AmbientController {
  update(themeKey: ThemeKey, modePref: 'follow' | AmbientBgMode): void;
  setPage(page: PageId): void;
  setPaused(paused: boolean): void;
  destroy(): void;
}

export function createAmbientEngine(
  canvas: HTMLCanvasElement,
  initialTheme: ThemeKey = 'paul'
): AmbientController {
  const ctx = canvas.getContext('2d')!;
  const reducedMotion =
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let themeKey: ThemeKey = initialTheme;
  let mode: AmbientBgMode = THEMES[initialTheme].bgMode;
  let W = 0;
  let H = 0;
  let dpr = 1;
  let rafId = 0;
  let destroyed = false;
  let externalPaused = false;
  let activePage: PageId = 'landing';
  let lastDrawTime = 0;
  let windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;
  let items: Array<Record<string, number>> = [];

  function isCanvasMode(m: AmbientBgMode): boolean {
    return m === 'stars' || m === 'rain' || m === 'petals' || m === 'lanterns';
  }

  function seed() {
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    W = Math.max(300, window.innerWidth);
    H = Math.max(300, window.innerHeight);
    canvas.width = Math.floor(W * dpr);
    canvas.height = Math.floor(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    items = [];

    if (mode === 'stars') {
      const count = Math.min(110, Math.max(40, Math.round((W * H) / 14000)));
      for (let i = 0; i < count; i++) {
        items.push({
          x: Math.random() * W,
          y: Math.random() * H,
          r: Math.random() * 1.4 + 0.35,
          vy: -(Math.random() * 0.22 + 0.05),
          ph: Math.random() * 6.28
        });
      }
    } else if (mode === 'rain') {
      const count = Math.min(95, Math.max(45, Math.round(W / 16)));
      for (let i = 0; i < count; i++) {
        items.push({
          x: Math.random() * W,
          y: Math.random() * H,
          len: 14 + Math.random() * 20,
          vx: -1.1 - Math.random() * 0.6,
          vy: 7 + Math.random() * 5,
          a: 0.12 + Math.random() * 0.2
        });
      }
    } else if (mode === 'petals') {
      for (let i = 0; i < 28; i++) {
        items.push({
          x: Math.random() * W,
          y: Math.random() * H,
          rx: 4 + Math.random() * 3.5,
          ry: 2.2 + Math.random() * 2,
          vx: -0.35 - Math.random() * 0.45,
          vy: 0.45 + Math.random() * 0.55,
          rot: Math.random() * 6.28,
          vr: (Math.random() - 0.5) * 0.025,
          ph: Math.random() * 6.28
        });
      }
    } else if (mode === 'lanterns') {
      for (let i = 0; i < 26; i++) {
        items.push({
          x: Math.random() * W,
          y: Math.random() * H,
          r: 2.2 + Math.random() * 4.5,
          vy: -(0.28 + Math.random() * 0.45),
          sway: 0.25 + Math.random() * 0.45,
          ph: Math.random() * 6.28
        });
      }
    }
  }

  function tick(now: number) {
    if (
      destroyed ||
      externalPaused ||
      document.hidden ||
      windowBlurred ||
      HEAVY_STUDIO_PAGES.has(activePage) ||
      !isCanvasMode(mode) ||
      reducedMotion
    ) {
      rafId = 0;
      if (!isCanvasMode(mode) || reducedMotion || HEAVY_STUDIO_PAGES.has(activePage)) {
        ctx.clearRect(0, 0, W, H);
      }
      return;
    }

    if (lastDrawTime > 0 && now - lastDrawTime < FRAME_INTERVAL_MS) {
      rafId = requestAnimationFrame(tick);
      return;
    }
    lastDrawTime = now;

    ctx.clearRect(0, 0, W, H);
    const t = THEMES[themeKey] ?? THEMES.paul;

    if (mode === 'stars') {
      ctx.fillStyle = t.star;
      for (const s of items) {
        s.y += s.vy;
        if (s.y < -4) {
          s.y = H + 4;
          s.x = Math.random() * W;
        }
        ctx.globalAlpha = 0.24 + 0.52 * Math.pow(Math.sin(now / 900 + s.ph), 2);
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, 6.283);
        ctx.fill();
      }
    } else if (mode === 'rain') {
      ctx.strokeStyle = t.accent;
      ctx.lineWidth = 1;
      for (const d of items) {
        d.x += d.vx;
        d.y += d.vy;
        if (d.y > H + 20) {
          d.y = -20;
          d.x = Math.random() * (W + 120);
        }
        ctx.globalAlpha = d.a;
        ctx.beginPath();
        ctx.moveTo(d.x, d.y);
        ctx.lineTo(d.x + d.vx * 2.2, d.y + d.len);
        ctx.stroke();
      }
    } else if (mode === 'petals') {
      ctx.fillStyle = t.accent;
      for (const pt of items) {
        pt.x += pt.vx + Math.sin(now / 1100 + pt.ph) * 0.35;
        pt.y += pt.vy;
        pt.rot += pt.vr;
        if (pt.y > H + 16) {
          pt.y = -12;
          pt.x = Math.random() * (W + 80);
        }
        if (pt.x < -16) pt.x = W + 12;
        ctx.save();
        ctx.translate(pt.x, pt.y);
        ctx.rotate(pt.rot);
        ctx.globalAlpha = 0.38;
        ctx.beginPath();
        ctx.ellipse(0, 0, pt.rx, pt.ry, 0, 0, 6.283);
        ctx.fill();
        ctx.restore();
      }
    } else if (mode === 'lanterns') {
      for (const l of items) {
        l.y += l.vy;
        const lx = l.x + Math.sin(now / 1400 + l.ph) * 14 * l.sway;
        if (l.y < -18) {
          l.y = H + 18;
          l.x = Math.random() * W;
        }
        const grd = ctx.createRadialGradient(lx, l.y, 0.5, lx, l.y, l.r * 3.2);
        grd.addColorStop(0, 'rgba(255, 210, 130, 0.58)');
        grd.addColorStop(0.5, 'rgba(217, 136, 61, 0.22)');
        grd.addColorStop(1, 'rgba(217, 136, 61, 0)');
        ctx.globalAlpha = 0.72 + 0.22 * Math.sin(now / 650 + l.ph);
        ctx.fillStyle = grd;
        ctx.beginPath();
        ctx.arc(lx, l.y, l.r * 3.2, 0, 6.283);
        ctx.fill();
      }
    }

    ctx.globalAlpha = 1;
    rafId = requestAnimationFrame(tick);
  }

  function stopLoop() {
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
  }

  function ensureRunning() {
    if (
      !destroyed &&
      !externalPaused &&
      !document.hidden &&
      !windowBlurred &&
      !HEAVY_STUDIO_PAGES.has(activePage) &&
      isCanvasMode(mode) &&
      !reducedMotion &&
      !rafId
    ) {
      lastDrawTime = 0;
      rafId = requestAnimationFrame(tick);
    }
  }

  const onResize = () => {
    if (isCanvasMode(mode)) seed();
  };

  const onVis = () => {
    if (document.hidden) {
      stopLoop();
    } else {
      ensureRunning();
    }
  };

  const onWindowBlur = () => {
    windowBlurred = true;
    stopLoop();
  };

  const onWindowFocus = () => {
    windowBlurred = false;
    ensureRunning();
  };

  document.body.setAttribute('data-bg-mode', mode);
  seed();
  window.addEventListener('resize', onResize);
  window.addEventListener('blur', onWindowBlur);
  window.addEventListener('focus', onWindowFocus);
  document.addEventListener('visibilitychange', onVis);
  ensureRunning();

  return {
    update(nextTheme: ThemeKey, modePref: 'follow' | AmbientBgMode) {
      themeKey = nextTheme;
      const t = THEMES[nextTheme] ?? THEMES.paul;
      mode = modePref === 'follow' ? t.bgMode : modePref;
      document.body.setAttribute('data-bg-mode', mode);
      seed();
      if (isCanvasMode(mode) && !reducedMotion && !HEAVY_STUDIO_PAGES.has(activePage)) {
        ensureRunning();
      } else {
        stopLoop();
        ctx.clearRect(0, 0, W, H);
      }
    },
    setPage(nextPage: PageId) {
      activePage = nextPage;
      if (HEAVY_STUDIO_PAGES.has(nextPage)) {
        stopLoop();
        ctx.clearRect(0, 0, W, H);
      } else {
        ensureRunning();
      }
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
      window.removeEventListener('resize', onResize);
      window.removeEventListener('blur', onWindowBlur);
      window.removeEventListener('focus', onWindowFocus);
      document.removeEventListener('visibilitychange', onVis);
    }
  };
}

/**
 * Optional Jelly Squish & Squash spring physics (outside Svelte reactivity).
 */
export function createJellyPhysics(isEnabled: () => boolean): () => void {
  const reducedMotion =
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const PH = { btn: [230, 8], bar: [180, 9], node: [170, 8] } as const;
  const map = new Map<
    HTMLElement,
    { x: number; y: number; vx: number; vy: number; tx: number; ty: number; K: number; C: number }
  >();
  let raf = 0;
  let last = 0;

  function tick(t: number) {
    raf = 0;
    const dt = Math.min(0.032, (t - last) / 1000 || 0.016);
    last = t;
    let live = false;
    map.forEach((s, el) => {
      s.vx += (-s.K * (s.x - s.tx) - s.C * s.vx) * dt;
      s.x += s.vx * dt;
      s.vy += (-s.K * (s.y - s.ty) - s.C * s.vy) * dt;
      s.y += s.vy * dt;
      s.x = Math.max(0.75, Math.min(1.3, s.x));
      s.y = Math.max(0.75, Math.min(1.3, s.y));
      el.style.transform = `scale(${s.x.toFixed(3)},${s.y.toFixed(3)})`;
      if (
        s.tx === 1 &&
        s.ty === 1 &&
        Math.abs(s.x - 1) + Math.abs(s.y - 1) + Math.abs(s.vx) + Math.abs(s.vy) < 0.004
      ) {
        el.style.transform = '';
        map.delete(el);
      } else {
        live = true;
      }
    });
    if (live) raf = requestAnimationFrame(tick);
  }

  function press(el: HTMLElement, type: keyof typeof PH, sx: number, sy: number) {
    if (reducedMotion || !isEnabled()) return;
    let s = map.get(el);
    if (!s) {
      s = { x: 1, y: 1, vx: 0, vy: 0, tx: 1, ty: 1, K: PH[type][0], C: PH[type][1] };
      map.set(el, s);
    }
    s.tx = sx;
    s.ty = sy;
    if (!raf) {
      last = performance.now();
      raf = requestAnimationFrame(tick);
    }
  }

  const onDown = (e: PointerEvent) => {
    if (reducedMotion || !isEnabled()) return;
    const target = e.target as HTMLElement | null;
    if (!target) return;
    const bar = target.closest<HTMLElement>('.tl-task');
    if (bar) {
      press(bar, 'bar', 1.03, 0.9);
      return;
    }
    const node = target.closest<HTMLElement>('.wf-node');
    if (node) {
      press(node, 'node', 1.05, 0.88);
      return;
    }
    const btn = target.closest<HTMLElement>('.nav-pill-btn, .theme-chip, .orange-pop-cta, .ws-tab');
    if (btn) {
      press(btn, 'btn', 1.06, 0.86);
    }
  };

  const releaseAll = () => {
    map.forEach((s) => {
      s.tx = 1;
      s.ty = 1;
    });
    if (map.size && !raf) {
      last = performance.now();
      raf = requestAnimationFrame(tick);
    }
  };

  document.addEventListener('pointerdown', onDown);
  document.addEventListener('pointerup', releaseAll);
  document.addEventListener('pointercancel', releaseAll);

  return () => {
    if (raf) cancelAnimationFrame(raf);
    document.removeEventListener('pointerdown', onDown);
    document.removeEventListener('pointerup', releaseAll);
    document.removeEventListener('pointercancel', releaseAll);
  };
}

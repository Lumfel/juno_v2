/**
 * Persistent 3D Clam & Pearl Particle Stage (plain TypeScript, OUTSIDE Svelte $state reactivity).
 *
 * Enforces rules.md performance & identity requirements:
 * - Authentic JUNO_logo.svg geometry (upper sweeping clam shell, central pearl, lower clam lip).
 * - Light, shapeless Gaussian canvas bokeh blur behind top-left JUNO title on Home.
 * - Caps devicePixelRatio at 1.5 and pauses requestAnimationFrame whenever document.hidden is true.
 */

import { THEMES, hexToRgbTuple, type ThemeKey } from './themes';

export type PageId =
  | 'landing'
  | 'chat'
  | 'workspace'
  | 'ledger'
  | 'word'
  | 'slides'
  | 'study'
  | 'piano'
  | 'translator'
  | 'gallery'
  | 'about';
export type Bg3dMode = 'juno_3d' | 'custom_shape' | 'none';
export type MorphShape = 'emblem' | 'aerogel' | 'torus' | 'wordmark';
export type ForceMode = 'repel' | 'attract' | 'vortex';

export interface ParticleVisualOptions {
  mode?: Bg3dMode;
  shape?: MorphShape;
  scale?: number;
  spread?: number;
  opacity?: number;
  forceMode?: ForceMode;
  forceRadius?: number;
  autoMorph?: boolean;
}

interface Particle {
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  tx: number;
  ty: number;
  tz: number;
  jitterX: number;
  jitterY: number;
  jitterZ: number;
  tone: 'pearl' | 'shell' | 'star';
  size: number;
  phase: number;
}

interface TargetPt {
  x: number;
  y: number;
  z: number;
  tone: 'pearl' | 'shell' | 'star';
}

interface StagePose {
  offsetX: number;
  offsetY: number;
  rotY: number;
  rotX: number;
  scale: number;
  opacity: number;
}

const PAGE_STAGE_POSE: Record<PageId, StagePose> = {
  landing: { offsetX: -0.44, offsetY: 0.04, rotY: 0.0, rotX: -0.03, scale: 1.72, opacity: 0.9 },
  chat: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: 0.02, scale: 1.38, opacity: 0.42 },
  workspace: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: -0.02, scale: 1.34, opacity: 0.36 },
  ledger: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: -0.02, scale: 1.3, opacity: 0.3 },
  word: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: -0.02, scale: 1.28, opacity: 0.32 },
  slides: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: -0.02, scale: 1.28, opacity: 0.3 },
  study: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: -0.01, scale: 1.3, opacity: 0.36 },
  piano: { offsetX: 0.0, offsetY: 0.02, rotY: 3.14, rotX: 0.01, scale: 1.32, opacity: 0.34 },
  translator: { offsetX: 0.0, offsetY: 0.0, rotY: 3.14, rotX: 0.02, scale: 1.34, opacity: 0.38 },
  gallery: { offsetX: 0.0, offsetY: 0.0, rotY: 3.14, rotX: 0.0, scale: 1.0, opacity: 0.0 },
  about: { offsetX: -0.4, offsetY: 0.02, rotY: 12.56, rotX: 0.05, scale: 1.48, opacity: 0.86 }
};

/** Heavy studio views where the 3D background stage stays paused to preserve CPU/GPU for editing. */
const HEAVY_STUDIO_PAGES = new Set<PageId>(['word', 'slides', 'ledger', 'workspace', 'study', 'gallery']);
const FRAME_INTERVAL_MS = 33; // ~30 FPS cap

const SHAPE_CYCLE: MorphShape[] = ['emblem', 'aerogel', 'torus', 'wordmark'];

const UPPER_SHELL_D =
  'M19.19,40.22c-.02,.08-.03,.15-.04,.23-.19-.22-.37-.44-.53-.68-.08-.09-.15-.19-.22-.28h0c-3.04-4.18-4.26-9.62-2.93-15.03,2.4-9.73,12.24-15.67,21.98-13.26,9.73,2.4,15.68,12.25,13.27,21.98-1.58,6.4-6.37,11.15-12.23,12.98l.63-.52h0c4.18-1.79,7.45-5.29,8.56-9.84,.05-.21,.1-.41,.13-.6,.07-.18,.11-.36,.16-.53,1.65-6.69-1.9-13.4-8.02-15.5-1.29-.71-2.71-1.29-4.22-1.66-8.57-2.12-17.13,2.64-19.1,10.61-.92,3.74-.25,7.52,1.61,10.7,.04,.08,.09,.16,.15,.23t0,.02l.77,1.16Z';
const LOWER_LIP_D =
  'M37.03,47.7c-.2,.13-.42,.24-.63,.36-.48,.26-.98,.48-1.51,.67-.55,.22-1.14,.41-1.74,.55-.23,.06-.51,.12-.76,.16l-.14,.03c-.27,.04-.54,.08-.81,.11-2.54,.32-4.98-.08-7.08-.99-1.64-.92-3.14-2.11-4.44-3.51-.06-.07-.11-.16-.17-.24-.1-.13-.18-.27-.26-.41-.19-.3-.35-.62-.5-.95-.11-.26-.22-.52-.31-.8-.06-.23-.13-.47-.19-.71l18.54,5.73Z';

export interface ParticleStageController {
  setTheme(key: ThemeKey): void;
  setPage(page: PageId): void;
  setPaused(paused: boolean): void;
  setShape(shape: MorphShape): void;
  setForceMode(mode: ForceMode): void;
  setForceRadius(radius: number): void;
  setAutoMorph(enabled: boolean): void;
  setVisualOptions(opts: ParticleVisualOptions): void;
  onShapeChange(cb: (shape: MorphShape) => void): void;
  destroy(): void;
}

export function createParticleStage(
  canvas: HTMLCanvasElement,
  initialTheme: ThemeKey = 'paul',
  initialOptions: ParticleVisualOptions = {}
): ParticleStageController {
  const ctx = canvas.getContext('2d')!;
  const PARTICLE_COUNT = 3600;
  const reducedMotion =
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let W = 0;
  let H = 0;
  let dpr = 1;
  let rafId = 0;
  let destroyed = false;
  let autoMorphTimer = 0;
  let lastTime = performance.now();

  let themeKey: ThemeKey = initialTheme;
  let page: PageId = 'landing';
  let bgMode: Bg3dMode = initialOptions.mode ?? 'juno_3d';
  let customShape: MorphShape = initialOptions.shape ?? 'emblem';
  let morphShape: MorphShape = bgMode === 'custom_shape' ? customShape : 'emblem';
  let forceMode: ForceMode = initialOptions.forceMode ?? 'repel';
  let forceStrength = Math.max(45, Math.min(190, initialOptions.forceRadius ?? 115));
  let autoMorph = Boolean(initialOptions.autoMorph);
  let targetUserScale = Math.max(0.5, Math.min(2.0, initialOptions.scale ?? 1.0));
  let curUserScale = targetUserScale;
  let targetSpread = Math.max(0.5, Math.min(2.5, initialOptions.spread ?? 1.0));
  let curSpread = targetSpread;
  let targetUserOpacity = Math.max(0.15, Math.min(1.0, initialOptions.opacity ?? 0.65));
  let curUserOpacity = targetUserOpacity;
  let shapeListener: ((s: MorphShape) => void) | null = null;

  const pose = {
    curX: PAGE_STAGE_POSE.landing.offsetX,
    curY: PAGE_STAGE_POSE.landing.offsetY,
    curScale: PAGE_STAGE_POSE.landing.scale,
    curBaseRotY: PAGE_STAGE_POSE.landing.rotY,
    curBaseRotX: PAGE_STAGE_POSE.landing.rotX,
    curOpacity: PAGE_STAGE_POSE.landing.opacity,
    targetX: PAGE_STAGE_POSE.landing.offsetX,
    targetY: PAGE_STAGE_POSE.landing.offsetY,
    targetScale: PAGE_STAGE_POSE.landing.scale,
    targetBaseRotY: PAGE_STAGE_POSE.landing.rotY,
    targetBaseRotX: PAGE_STAGE_POSE.landing.rotX,
    targetOpacity: PAGE_STAGE_POSE.landing.opacity
  };

  const sprites: Record<'pearl' | 'shell' | 'star' | 'bokeh', HTMLCanvasElement> = {
    pearl: document.createElement('canvas'),
    shell: document.createElement('canvas'),
    star: document.createElement('canvas'),
    bokeh: document.createElement('canvas')
  };

  function makeGlowSprite(rgbCore: string, rgbHalo: string): HTMLCanvasElement {
    const c = document.createElement('canvas');
    c.width = 32;
    c.height = 32;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(16, 16, 0.6, 16, 16, 15);
    grad.addColorStop(0, `rgba(${rgbCore}, 1)`);
    grad.addColorStop(0.32, `rgba(${rgbHalo}, 0.78)`);
    grad.addColorStop(0.68, `rgba(${rgbHalo}, 0.18)`);
    grad.addColorStop(1, `rgba(${rgbHalo}, 0)`);
    g.fillStyle = grad;
    g.fillRect(0, 0, 32, 32);
    return c;
  }

  function makeBokehSprite(rgbHalo: string): HTMLCanvasElement {
    const c = document.createElement('canvas');
    c.width = 48;
    c.height = 48;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(24, 24, 1, 24, 24, 23);
    grad.addColorStop(0, `rgba(${rgbHalo}, 0.36)`);
    grad.addColorStop(0.55, `rgba(${rgbHalo}, 0.14)`);
    grad.addColorStop(1, `rgba(${rgbHalo}, 0)`);
    g.fillStyle = grad;
    g.fillRect(0, 0, 48, 48);
    return c;
  }

  function rebuildSprites() {
    const t = THEMES[themeKey] ?? THEMES.paul;
    const brandRgb = hexToRgbTuple(t.brand).join(', ');
    const accentRgb = hexToRgbTuple(t.accent).join(', ');
    const starRgb = hexToRgbTuple(t.star).join(', ');
    if (t.scheme === 'light') {
      sprites.pearl = makeGlowSprite(brandRgb, brandRgb);
      sprites.shell = makeGlowSprite(accentRgb, brandRgb);
      sprites.star = makeGlowSprite('255, 255, 255', accentRgb);
      sprites.bokeh = makeBokehSprite(brandRgb);
    } else {
      sprites.pearl = makeGlowSprite('238, 248, 255', brandRgb);
      sprites.shell = makeGlowSprite('255, 255, 255', accentRgb);
      sprites.star = makeGlowSprite('255, 255, 255', starRgb);
      sprites.bokeh = makeBokehSprite(accentRgb);
    }
  }

  function sampleSvgPath(pathD: string, count: number, zOffset: number, zThickness: number): TargetPt[] {
    const svgCx = 31.5;
    const svgCy = 31.2;
    const svgScale = 8.2;
    const res = 220;
    const off = document.createElement('canvas');
    off.width = res;
    off.height = res;
    const octx = off.getContext('2d')!;
    const k = res / 64;
    octx.scale(k, k);
    octx.fillStyle = '#ffffff';
    octx.fill(new Path2D(pathD));
    const data = octx.getImageData(0, 0, res, res).data;
    const valid: Array<{ x: number; y: number }> = [];
    for (let py = 0; py < res; py++) {
      for (let px = 0; px < res; px++) {
        if (data[(py * res + px) * 4 + 3] > 120) {
          valid.push({ x: px / k, y: py / k });
        }
      }
    }
    const out: TargetPt[] = [];
    for (let i = 0; i < count; i++) {
      const pick = valid.length ? valid[Math.floor(Math.random() * valid.length)] : { x: svgCx, y: svgCy };
      const lx = (pick.x - svgCx) * svgScale + (Math.random() - 0.5) * 0.65;
      const ly = (pick.y - svgCy) * svgScale + (Math.random() - 0.5) * 0.65;
      const distFromCenter = Math.sqrt(lx * lx + ly * ly) / 160;
      out.push({
        x: lx,
        y: ly,
        z: zOffset + (distFromCenter * 12 - 8) + (Math.random() - 0.5) * zThickness,
        tone: 'shell'
      });
    }
    return out;
  }

  function buildClamPearlTargets(): TargetPt[] {
    const pts: TargetPt[] = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    const svgCx = 31.5;
    const svgCy = 31.2;
    const svgScale = 8.2;

    const pearlCount = Math.floor(PARTICLE_COUNT * 0.46);
    const pearlCx = (32.18 - svgCx) * svgScale;
    const pearlCy = (31.78 - svgCy) * svgScale;
    const pearlR = 11.4 * svgScale;
    for (let i = 0; i < pearlCount; i++) {
      const y = 1 - (i / (pearlCount - 1)) * 2;
      const r = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = goldenAngle * i;
      const rad = pearlR + (Math.random() - 0.5) * 2.5;
      pts.push({
        x: pearlCx + Math.cos(theta) * r * rad,
        y: pearlCy + y * rad,
        z: Math.sin(theta) * r * rad,
        tone: 'pearl'
      });
    }
    const upperCount = Math.floor(PARTICLE_COUNT * 0.35);
    pts.push(...sampleSvgPath(UPPER_SHELL_D, upperCount, -5, 9));
    const lowerCount = Math.floor(PARTICLE_COUNT * 0.16);
    pts.push(...sampleSvgPath(LOWER_LIP_D, lowerCount, 6, 8));
    const starCount = PARTICLE_COUNT - pearlCount - upperCount - lowerCount;
    for (let i = 0; i < starCount; i++) {
      const ang = Math.random() * Math.PI * 2;
      const elev = (Math.random() - 0.5) * Math.PI;
      const rad = 195 + Math.random() * 85;
      pts.push({
        x: Math.cos(ang) * Math.cos(elev) * rad,
        y: Math.sin(elev) * rad * 0.78,
        z: Math.sin(ang) * Math.cos(elev) * rad,
        tone: 'star'
      });
    }
    return pts;
  }

  function buildAerogelTargets(): TargetPt[] {
    const pts: TargetPt[] = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const layer = i % 3;
      const y = 1 - (i / (PARTICLE_COUNT - 1)) * 2;
      const r = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = goldenAngle * i;
      const rad =
        (layer === 0 ? 156 : layer === 1 ? 104 : 52) +
        Math.sin(theta * 5) * Math.cos(y * 5) * 10 +
        (Math.random() - 0.5) * 5;
      pts.push({
        x: Math.cos(theta) * r * rad,
        y: y * rad,
        z: Math.sin(theta) * r * rad,
        tone: layer === 2 ? 'pearl' : layer === 1 ? 'shell' : 'star'
      });
    }
    return pts;
  }

  function buildTorusTargets(): TargetPt[] {
    const pts: TargetPt[] = [];
    const R = 126;
    const rTube = 44;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const u = (i / PARTICLE_COUNT) * Math.PI * 2 * 13;
      const v = (i / PARTICLE_COUNT) * Math.PI * 2;
      const x = (R + rTube * Math.cos(u)) * Math.cos(v);
      const y = (R + rTube * Math.cos(u)) * Math.sin(v);
      const z = rTube * Math.sin(u);
      pts.push({
        x,
        y: y * Math.cos(0.72) - z * Math.sin(0.72),
        z: y * Math.sin(0.72) + z * Math.cos(0.72),
        tone: Math.cos(u) > 0.15 ? 'pearl' : 'shell'
      });
    }
    return pts;
  }

  function buildWordmarkTargets(): TargetPt[] {
    const off = document.createElement('canvas');
    off.width = 520;
    off.height = 180;
    const octx = off.getContext('2d')!;
    octx.fillStyle = '#000';
    octx.fillRect(0, 0, off.width, off.height);
    octx.fillStyle = '#fff';
    octx.font = '400 116px Georgia, "Times New Roman", serif';
    octx.textAlign = 'center';
    octx.textBaseline = 'middle';
    octx.fillText('JUNO', off.width / 2, off.height / 2 + 6);
    const imgData = octx.getImageData(0, 0, off.width, off.height).data;
    const lit: Array<{ x: number; y: number }> = [];
    for (let y = 0; y < off.height; y += 2) {
      for (let x = 0; x < off.width; x += 2) {
        if (imgData[(y * off.width + x) * 4] > 128) {
          lit.push({ x: (x - off.width / 2) * 0.94, y: (y - off.height / 2) * 0.94 });
        }
      }
    }
    const pts: TargetPt[] = [];
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      if (lit.length > 0 && i < PARTICLE_COUNT * 0.92) {
        const pick = lit[Math.floor(Math.random() * lit.length)];
        const zDepth = (Math.random() - 0.5) * 28;
        pts.push({
          x: pick.x + (Math.random() - 0.5) * 1.1,
          y: pick.y + (Math.random() - 0.5) * 1.1,
          z: zDepth,
          tone: zDepth > 4 ? 'pearl' : 'shell'
        });
      } else {
        const ang = Math.random() * Math.PI * 2;
        pts.push({
          x: Math.cos(ang) * 235,
          y: Math.sin(ang) * 95,
          z: (Math.random() - 0.5) * 60,
          tone: 'star'
        });
      }
    }
    return pts;
  }

  const targets: Record<MorphShape, TargetPt[]> = {
    emblem: buildClamPearlTargets(),
    aerogel: buildAerogelTargets(),
    torus: buildTorusTargets(),
    wordmark: buildWordmarkTargets()
  };

  const particles: Particle[] = [];
  const initList = targets[morphShape] ?? targets.emblem;
  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const t = initList[i % initList.length];
    // Deterministic-feel organic unit dispersion vector for Particle Spread slider
    const a1 = Math.random() * Math.PI * 2;
    const a2 = (Math.random() - 0.5) * Math.PI;
    const mag = 16 + Math.random() * 52;
    particles.push({
      x: t.x + (Math.random() - 0.5) * 110,
      y: t.y + (Math.random() - 0.5) * 110,
      z: t.z + (Math.random() - 0.5) * 110,
      vx: 0,
      vy: 0,
      vz: 0,
      tx: t.x,
      ty: t.y,
      tz: t.z,
      jitterX: Math.cos(a1) * Math.cos(a2) * mag,
      jitterY: Math.sin(a2) * mag,
      jitterZ: Math.sin(a1) * Math.cos(a2) * mag,
      tone: t.tone,
      size: 1.4 + Math.random() * 1.9,
      phase: Math.random() * Math.PI * 2
    });
  }

  function applyShapeTargets(next: MorphShape) {
    morphShape = next;
    const list = targets[next] ?? targets.emblem;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const t = list[i % list.length];
      particles[i].tx = t.x;
      particles[i].ty = t.y;
      particles[i].tz = t.z;
      particles[i].tone = t.tone;
    }
    shapeListener?.(next);
  }

  const pointer = { x: 0, y: 0, nx: 0, ny: 0, active: false };
  let mouseRotY = 0;
  let mouseRotX = 0;
  let targetMouseRotY = 0;
  let targetMouseRotX = 0;

  const onPointerMove = (e: PointerEvent) => {
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    pointer.nx = (e.clientX / Math.max(1, W) - 0.5) * 2;
    pointer.ny = (e.clientY / Math.max(1, H) - 0.5) * 2;
    pointer.active = true;
    const mult = 0.34;
    targetMouseRotY = pointer.nx * mult;
    targetMouseRotX = -pointer.ny * (mult * 0.72);
  };

  const onPointerLeave = () => {
    pointer.active = false;
    targetMouseRotX = 0;
    targetMouseRotY = 0;
  };

  function resize() {
    // rules.md: cap devicePixelRatio at 1.5
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    W = Math.max(300, window.innerWidth);
    H = Math.max(300, window.innerHeight);
    canvas.width = Math.floor(W * dpr);
    canvas.height = Math.floor(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  const drawList = new Array<{
    sx: number;
    sy: number;
    rz2: number;
    drawSize: number;
    depthAlpha: number;
    tone: 'pearl' | 'shell' | 'star';
  }>(PARTICLE_COUNT);

  let lastDrawTime = 0;
  let windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;

  function frame(now: number) {
    if (destroyed || externalPaused || document.hidden || windowBlurred || HEAVY_STUDIO_PAGES.has(page)) {
      rafId = 0;
      if (HEAVY_STUDIO_PAGES.has(page)) ctx.clearRect(0, 0, W, H);
      return;
    }

    if (lastDrawTime > 0 && now - lastDrawTime < FRAME_INTERVAL_MS) {
      rafId = requestAnimationFrame(frame);
      return;
    }
    lastDrawTime = now;

    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    const tSec = now * 0.001;

    if (autoMorph && bgMode === 'custom_shape' && !reducedMotion) {
      autoMorphTimer += dt;
      if (autoMorphTimer > 6.5) {
        autoMorphTimer = 0;
        const next = SHAPE_CYCLE[(SHAPE_CYCLE.indexOf(morphShape) + 1) % SHAPE_CYCLE.length];
        customShape = next;
        applyShapeTargets(next);
      }
    }

    const mobileScale = W < 640 ? 0.0 : 1.0;
    pose.curX += (pose.targetX * mobileScale - pose.curX) * 0.06;
    pose.curY += (pose.targetY - pose.curY) * 0.06;
    pose.curScale += (pose.targetScale - pose.curScale) * 0.06;
    pose.curBaseRotY += (pose.targetBaseRotY - pose.curBaseRotY) * 0.055;
    pose.curBaseRotX += (pose.targetBaseRotX - pose.curBaseRotX) * 0.055;
    pose.curOpacity += (pose.targetOpacity - pose.curOpacity) * 0.065;

    curUserScale += (targetUserScale - curUserScale) * 0.085;
    curSpread += (targetSpread - curSpread) * 0.085;
    curUserOpacity += (targetUserOpacity - curUserOpacity) * 0.085;

    mouseRotY += (targetMouseRotY - mouseRotY) * 0.06;
    mouseRotX += (targetMouseRotX - mouseRotX) * 0.06;

    const idleSpin = reducedMotion
      ? 0
      : morphShape === 'emblem' || morphShape === 'wordmark'
        ? Math.sin(tSec * 0.55) * 0.28
        : tSec * 0.24;
    const rotY = pose.curBaseRotY + idleSpin + mouseRotY;
    const rotX = pose.curBaseRotX + mouseRotX;
    const cosY = Math.cos(rotY);
    const sinY = Math.sin(rotY);
    const cosX = Math.cos(rotX);
    const sinX = Math.sin(rotX);

    ctx.clearRect(0, 0, W, H);
    const cx = W * (0.5 + pose.curX);
    const cy = H * (0.5 + pose.curY);
    const baseScale = (Math.min(W, H) / 560) * pose.curScale * curUserScale;
    // Spread controls both radial separation and organic particle dispersion
    const radialSpread = 0.72 + curSpread * 0.28;
    const scatterSpread = Math.max(0, curSpread - 1.0) * 1.15;
    const opacityMult =
      page === 'landing' || page === 'about'
        ? Math.min(1.0, pose.curOpacity * (0.45 + curUserOpacity * 0.7))
        : Math.min(1.0, curUserOpacity * (0.42 + pose.curOpacity * 0.55));
    const focal = 640;
    const forceRadius = forceStrength;

    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const p = particles[i];
      const breathe = reducedMotion ? 0 : Math.sin(tSec * 1.35 + p.phase) * 1.8;
      const gx = (p.tx * radialSpread + p.jitterX * scatterSpread) * baseScale;
      const gy = ((p.ty + breathe) * radialSpread + p.jitterY * scatterSpread) * baseScale;
      const gz = (p.tz * radialSpread + p.jitterZ * scatterSpread) * baseScale;
      p.vx += (gx - p.x) * 0.068;
      p.vy += (gy - p.y) * 0.068;
      p.vz += (gz - p.z) * 0.068;

      const rx1 = p.x * cosY - p.z * sinY;
      const rz1 = p.x * sinY + p.z * cosY;
      const ry2 = p.y * cosX - rz1 * sinX;
      const rz2 = p.y * sinX + rz1 * cosX;
      const persp = focal / Math.max(120, focal + rz2);
      const sx = cx + rx1 * persp;
      const sy = cy + ry2 * persp;

      if (pointer.active && !reducedMotion) {
        const dx = sx - pointer.x;
        const dy = sy - pointer.y;
        const distSq = dx * dx + dy * dy;
        if (distSq < forceRadius * forceRadius && distSq > 1) {
          const dist = Math.sqrt(distSq);
          const strength = (1 - dist / forceRadius) * 2.1;
          let fx = (dx / dist) * strength;
          let fy = (dy / dist) * strength;
          let fz = strength;
          if (forceMode === 'attract') {
            fx = -fx * 0.85;
            fy = -fy * 0.85;
            fz = -fz * 0.5;
          } else if (forceMode === 'vortex') {
            const tx = -dy / dist;
            const ty = dx / dist;
            fx = (tx * 1.15 + (dx / dist) * 0.25) * strength;
            fy = (ty * 1.15 + (dy / dist) * 0.25) * strength;
          }
          p.vx += fx * cosY + fz * sinY;
          p.vy += fy;
          p.vz += -fx * sinY + fz * cosY;
        }
      }

      p.vx *= 0.82;
      p.vy *= 0.82;
      p.vz *= 0.82;
      p.x += p.vx;
      p.y += p.vy;
      p.z += p.vz;

      drawList[i] = {
        sx,
        sy,
        rz2,
        drawSize: Math.max(2.0, p.size * persp * 3.9),
        depthAlpha: Math.max(0.08, Math.min(1, (persp - 0.54) * 1.45)) * opacityMult,
        tone: p.tone
      };
    }

    drawList.sort((a, b) => b.rz2 - a.rz2);
    const t = THEMES[themeKey] ?? THEMES.paul;
    ctx.globalCompositeOperation = t.scheme === 'dark' ? 'lighter' : 'source-over';

    // Shapeless Gaussian canvas bokeh blur behind top-left JUNO title on Home
    let blurCx = 0;
    let blurCy = 0;
    let blurRx = 180;
    let blurRy = 95;
    let hasTitleBlur = false;
    if (page === 'landing') {
      const anchor = document.getElementById('junoTitleAnchor');
      if (anchor) {
        const r = anchor.getBoundingClientRect();
        if (r.width > 10) {
          blurCx = r.left + r.width * 0.48;
          blurCy = r.top + r.height * 0.52;
          blurRx = r.width * 0.78;
          blurRy = r.height * 1.05;
          hasTitleBlur = true;
        }
      }
    }

    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const d = drawList[i];
      if (d.sx < -24 || d.sx > W + 24 || d.sy < -24 || d.sy > H + 24) continue;
      let sp = sprites[d.tone] || sprites.pearl;
      let sz = d.drawSize;
      let al = d.depthAlpha;
      if (hasTitleBlur) {
        const nx = (d.sx - blurCx) / blurRx;
        const ny = (d.sy - blurCy) / blurRy;
        const gauss = Math.exp(-(nx * nx + ny * ny));
        if (gauss > 0.12) {
          sz = d.drawSize * (1 + gauss * 1.15);
          al = d.depthAlpha * (1 - gauss * 0.28);
          if (gauss > 0.64) sp = sprites.bokeh;
        }
      }
      ctx.globalAlpha = al;
      ctx.drawImage(sp, d.sx - sz * 0.5, d.sy - sz * 0.5, sz, sz);
    }

    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    if (reducedMotion) {
      rafId = 0;
      return;
    }
    rafId = requestAnimationFrame(frame);
  }

  let externalPaused = false;

  function stopLoop() {
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
  }

  function startLoop() {
    if (
      !destroyed &&
      !externalPaused &&
      !document.hidden &&
      !windowBlurred &&
      !HEAVY_STUDIO_PAGES.has(page) &&
      !rafId
    ) {
      lastTime = performance.now();
      lastDrawTime = 0;
      rafId = requestAnimationFrame(frame);
    }
  }

  const onVisibilityChange = () => {
    if (document.hidden) {
      stopLoop();
    } else {
      startLoop();
    }
  };

  const onWindowBlur = () => {
    windowBlurred = true;
    stopLoop();
  };

  const onWindowFocus = () => {
    windowBlurred = false;
    startLoop();
  };

  rebuildSprites();
  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  window.addEventListener('pointerleave', onPointerLeave);
  window.addEventListener('blur', onWindowBlur);
  window.addEventListener('focus', onWindowFocus);
  document.addEventListener('visibilitychange', onVisibilityChange);
  startLoop();

  return {
    setTheme(key: ThemeKey) {
      themeKey = key;
      rebuildSprites();
    },
    setPage(nextPage: PageId) {
      page = nextPage;
      if (HEAVY_STUDIO_PAGES.has(nextPage)) {
        stopLoop();
        ctx.clearRect(0, 0, W, H);
        return;
      }
      const p = PAGE_STAGE_POSE[nextPage] ?? PAGE_STAGE_POSE.landing;
      pose.targetX = p.offsetX;
      pose.targetY = p.offsetY;
      pose.targetScale = p.scale;
      pose.targetBaseRotY = p.rotY;
      pose.targetBaseRotX = p.rotX;
      pose.targetOpacity = p.opacity;
      const desiredShape: MorphShape = bgMode === 'custom_shape' ? customShape : 'emblem';
      if (morphShape !== desiredShape) {
        applyShapeTargets(desiredShape);
      }
      startLoop();
    },
    setPaused(paused: boolean) {
      externalPaused = paused;
      if (paused) {
        stopLoop();
      } else {
        startLoop();
      }
    },
    setShape(shape: MorphShape) {
      autoMorphTimer = 0;
      customShape = shape;
      if (bgMode === 'custom_shape') {
        applyShapeTargets(shape);
      }
    },
    setForceMode(mode: ForceMode) {
      forceMode = mode;
    },
    setForceRadius(radius: number) {
      forceStrength = Math.max(45, Math.min(190, radius));
    },
    setAutoMorph(enabled: boolean) {
      autoMorph = enabled;
      autoMorphTimer = 0;
    },
    setVisualOptions(opts: ParticleVisualOptions) {
      if (opts.mode !== undefined) {
        bgMode = opts.mode;
      }
      if (opts.shape !== undefined) {
        customShape = opts.shape;
      }
      if (opts.scale !== undefined && Number.isFinite(opts.scale)) {
        targetUserScale = Math.max(0.5, Math.min(2.0, opts.scale));
      }
      if (opts.spread !== undefined && Number.isFinite(opts.spread)) {
        targetSpread = Math.max(0.5, Math.min(2.5, opts.spread));
      }
      if (opts.opacity !== undefined && Number.isFinite(opts.opacity)) {
        targetUserOpacity = Math.max(0.15, Math.min(1.0, opts.opacity));
      }
      if (opts.forceMode !== undefined) {
        forceMode = opts.forceMode;
      }
      if (opts.forceRadius !== undefined && Number.isFinite(opts.forceRadius)) {
        forceStrength = Math.max(45, Math.min(190, opts.forceRadius));
      }
      if (opts.autoMorph !== undefined) {
        autoMorph = opts.autoMorph;
        autoMorphTimer = 0;
      }
      const desiredShape: MorphShape = bgMode === 'custom_shape' ? customShape : 'emblem';
      if (morphShape !== desiredShape) {
        applyShapeTargets(desiredShape);
      }
    },
    onShapeChange(cb: (shape: MorphShape) => void) {
      shapeListener = cb;
    },
    destroy() {
      destroyed = true;
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
      ctx.clearRect(0, 0, W, H);
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerleave', onPointerLeave);
      window.removeEventListener('blur', onWindowBlur);
      window.removeEventListener('focus', onWindowFocus);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      document.body.classList.remove('morph-interactive');
    }
  };
}

/**
 * All 10 original Juno themes preserved verbatim from Juno v1 & docs/rules.md.
 */

export type ThemeKey =
  | 'paul'
  | 'warm'
  | 'golden'
  | 'far'
  | 'cool'
  | 'sill'
  | 'paris'
  | 'mirage'
  | 'lantern'
  | 'cherry';

export type AmbientBgMode = 'waves' | 'aurora' | 'stars' | 'rain' | 'lanterns' | 'petals' | 'off';

export interface JunoTheme {
  key: ThemeKey;
  name: string;
  scheme: 'dark' | 'light';
  bg: string;
  panel: string;
  line: string;
  ink: string;
  muted: string;
  accent: string;
  brand: string;
  brandInk: string;
  star: string;
  glow: string;
  b1: string;
  b2: string;
  b3: string;
  grain: number;
  bgMode: AmbientBgMode;
  colors: string[];
}

export const THEMES: Record<ThemeKey, JunoTheme> = {
  paul: {
    key: 'paul',
    name: "Paul's Blue",
    scheme: 'dark',
    bg: '#0a1329',
    panel: '#0f2342',
    line: '#1a3f6b',
    ink: '#e8f0fb',
    muted: '#9fb9d8',
    accent: '#b9d3ee',
    brand: '#0b72a8',
    brandInk: '#ffffff',
    star: '#dbe8f8',
    glow: '#0b4c85',
    b1: '#0b4c85',
    b2: '#0b72a8',
    b3: '#1f5f9e',
    grain: 0,
    bgMode: 'waves',
    colors: ['#0b72a8', '#2a8bd1', '#4a74c9', '#1696b5', '#6a8fe0']
  },
  warm: {
    key: 'warm',
    name: 'Warm Hue',
    scheme: 'dark',
    bg: '#151236',
    panel: '#221c5a',
    line: '#46399c',
    ink: '#fff1de',
    muted: '#d6bccb',
    accent: '#f8b255',
    brand: '#c9453b',
    brandInk: '#ffffff',
    star: '#ffd9a6',
    glow: '#e8604f',
    b1: '#5b45c8',
    b2: '#e8604f',
    b3: '#f5a02a',
    grain: 0,
    bgMode: 'aurora',
    colors: ['#c9453b', '#c9701a', '#7a5ad8', '#4e5bd0', '#c43f78']
  },
  golden: {
    key: 'golden',
    name: 'Golden Shadows',
    scheme: 'dark',
    bg: '#070a47',
    panel: '#10146e',
    line: '#2f35b8',
    ink: '#fff0c2',
    muted: '#dccb92',
    accent: '#f7ba25',
    brand: '#e8a117',
    brandInk: '#16104d',
    star: '#ffe08a',
    glow: '#f6a825',
    b1: '#241b8b',
    b2: '#f6a825',
    b3: '#0c1074',
    grain: 0,
    bgMode: 'waves',
    colors: ['#b86f00', '#cf8a0c', '#4a3fd0', '#2f3fb5', '#7d5df0']
  },
  far: {
    key: 'far',
    name: 'Far Side',
    scheme: 'dark',
    bg: '#12101c',
    panel: '#1d1b33',
    line: '#3b3c70',
    ink: '#e9e6f5',
    muted: '#aaa7c9',
    accent: '#f2b04e',
    brand: '#4a5cc0',
    brandInk: '#ffffff',
    star: '#d8dbff',
    glow: '#9a4f2a',
    b1: '#363b66',
    b2: '#4a5cc0',
    b3: '#c9702e',
    grain: 0.22,
    bgMode: 'aurora',
    colors: ['#4a5cc0', '#7b5fb0', '#c9702e', '#3d8f9a', '#a04f86']
  },
  cool: {
    key: 'cool',
    name: 'Cool Ambient',
    scheme: 'dark',
    bg: '#0e1030',
    panel: '#181b4a',
    line: '#353a9c',
    ink: '#e9ecff',
    muted: '#aeb4e8',
    accent: '#b6c0ff',
    brand: '#5a5fd6',
    brandInk: '#ffffff',
    star: '#d6dcff',
    glow: '#5d52cf',
    b1: '#2c3f9f',
    b2: '#5d52cf',
    b3: '#7a62d4',
    grain: 0,
    bgMode: 'stars',
    colors: ['#5a5fd6', '#7a62d4', '#3b57c6', '#9a6fd0', '#4a8fd0']
  },
  sill: {
    key: 'sill',
    name: 'Window Sill',
    scheme: 'light',
    bg: '#9eb4cc',
    panel: '#b6cbe0',
    line: '#486380',
    ink: '#102033',
    muted: '#293d54',
    accent: '#0f3f6c',
    brand: '#1d5a94',
    brandInk: '#ffffff',
    star: '#b89242',
    glow: '#bfa778',
    b1: '#7fb0df',
    b2: '#a9c9ea',
    b3: '#e8cfa0',
    grain: 0,
    bgMode: 'aurora',
    colors: ['#1d5a94', '#2d7a86', '#5e50a8', '#b36828', '#387d52']
  },
  paris: {
    key: 'paris',
    name: 'Raining Paris',
    scheme: 'dark',
    bg: '#070c17',
    panel: '#13233b',
    line: '#365884',
    ink: '#e8f2fc',
    muted: '#94afd0',
    accent: '#82ccfc',
    brand: '#286aa4',
    brandInk: '#ffffff',
    star: '#f2c572',
    glow: '#286aa4',
    b1: '#1a4270',
    b2: '#286aa4',
    b3: '#82ccfc',
    grain: 0,
    bgMode: 'rain',
    colors: ['#286aa4', '#4488c4', '#c9883a', '#5868b8', '#288a9e']
  },
  mirage: {
    key: 'mirage',
    name: 'Sleep Mirage',
    scheme: 'dark',
    bg: '#0b0b0d',
    panel: '#17171a',
    line: '#36363d',
    ink: '#f0f0ed',
    muted: '#9e9ea6',
    accent: '#e4e4df',
    brand: '#d8d8d2',
    brandInk: '#0b0b0d',
    star: '#ffffff',
    glow: '#484850',
    b1: '#2b2b30',
    b2: '#52525a',
    b3: '#888890',
    grain: 0.28,
    bgMode: 'stars',
    colors: ['#888890', '#6e6e76', '#a0a0a8', '#52525a', '#bcbcb6']
  },
  lantern: {
    key: 'lantern',
    name: 'Japanese Lantern',
    scheme: 'dark',
    bg: '#110a06',
    panel: '#21150e',
    line: '#593520',
    ink: '#f2e3ce',
    muted: '#bfa082',
    accent: '#d9883d',
    brand: '#a84217',
    brandInk: '#f7ebd9',
    star: '#e6b86a',
    glow: '#b8521e',
    b1: '#6e2c10',
    b2: '#b84c1e',
    b3: '#d9883d',
    grain: 0.16,
    bgMode: 'lanterns',
    colors: ['#b84c1e', '#cf762b', '#c4923e', '#596b3d', '#9e5834']
  },
  cherry: {
    key: 'cherry',
    name: 'Cherry Bough',
    scheme: 'dark',
    bg: '#1a0c13',
    panel: '#2d1521',
    line: '#7d3c50',
    ink: '#fff0eb',
    muted: '#e0b0b8',
    accent: '#ffba8c',
    brand: '#b03d59',
    brandInk: '#fff6f2',
    star: '#ffe0a8',
    glow: '#e87464',
    b1: '#7d2842',
    b2: '#cf5672',
    b3: '#ffba8c',
    grain: 0.14,
    bgMode: 'petals',
    colors: ['#cf5672', '#e8826b', '#f5ad62', '#a83c58', '#d97288']
  }
};

export const THEME_ORDER: ThemeKey[] = [
  'paul',
  'warm',
  'golden',
  'far',
  'cool',
  'sill',
  'paris',
  'mirage',
  'lantern',
  'cherry'
];

export function hexToRgbTuple(hex: string): [number, number, number] {
  const c = hex.replace('#', '');
  return [
    parseInt(c.slice(0, 2), 16),
    parseInt(c.slice(2, 4), 16),
    parseInt(c.slice(4, 6), 16)
  ];
}

function mixHex(a: string, b: string, t: number): string {
  const [ar, ag, ab] = hexToRgbTuple(a);
  const [br, bg, bb] = hexToRgbTuple(b);
  const clamped = Math.max(0, Math.min(1, t));
  const r = Math.round(ar + (br - ar) * clamped);
  const g = Math.round(ag + (bg - ag) * clamped);
  const bl = Math.round(ab + (bb - ab) * clamped);
  return `#${((1 << 24) | (r << 16) | (g << 8) | bl).toString(16).slice(1)}`;
}

export interface GalleryThemePalette {
  bg: string;
  fog: string;
  floorTint: string;
  floorTintMix: number;
  ambientColor: string;
  ambientIntensity: number;
  keyColor: string;
  keyIntensity: number;
  rimColor: string;
  rimIntensity: number;
  frameColor: string;
  backingColor: string;
  plinthColor: string;
  glassTint: string;
  glassEdge: string;
  wallColor: string;
  isDark: boolean;
}

/**
 * Minimal theme bridge deriving cohesive 3D Gallery scene, fog, floor, light,
 * frame, and easel tones dynamically from any of the 10 Juno themes (including `sill`).
 */
export function deriveGalleryThemePalette(theme: JunoTheme): GalleryThemePalette {
  const isDark = theme.scheme === 'dark';
  if (!isDark) {
    // Light theme (`sill` Window Sill): bright airy gallery tone faithful to theme palette
    const bg = mixHex(theme.bg, '#e6eef7', 0.38);
    return {
      bg,
      fog: bg,
      floorTint: mixHex(theme.panel, '#f2f6fb', 0.45),
      floorTintMix: 0.48,
      ambientColor: '#f7fbff',
      ambientIntensity: 0.94,
      keyColor: mixHex('#fffcf4', theme.glow, 0.14),
      keyIntensity: 0.5,
      rimColor: mixHex(theme.accent, theme.b1, 0.45),
      rimIntensity: 0.28,
      frameColor: mixHex(theme.ink, theme.line, 0.35),
      backingColor: mixHex(theme.panel, '#dde7f2', 0.5),
      plinthColor: mixHex('#b8bfc8', theme.panel, 0.32),
      glassTint: mixHex('#d8eef2', theme.b2, 0.28),
      glassEdge: mixHex(theme.accent, '#ffffff', 0.35),
      wallColor: mixHex(theme.panel, '#edf3fa', 0.55),
      isDark: false
    };
  }

  return {
    bg: theme.bg,
    fog: theme.bg,
    floorTint: mixHex(theme.bg, theme.panel, 0.58),
    floorTintMix: 0.72,
    ambientColor: mixHex('#ffffff', theme.ink, 0.28),
    ambientIntensity: 0.88,
    keyColor: mixHex('#fffdf7', theme.accent, 0.16),
    keyIntensity: 0.54,
    rimColor: mixHex(theme.accent, theme.glow, 0.45),
    rimIntensity: 0.36,
    frameColor: mixHex(theme.panel, theme.line, 0.52),
    backingColor: mixHex(theme.bg, theme.panel, 0.65),
    plinthColor: mixHex('#2f333a', theme.panel, 0.48),
    glassTint: mixHex('#b8d6dc', theme.accent, 0.22),
    glassEdge: mixHex(theme.accent, '#ffffff', 0.28),
    wallColor: mixHex(theme.bg, theme.panel, 0.5),
    isDark: true
  };
}

export function isValidThemeKey(val: unknown): val is ThemeKey {
  return typeof val === 'string' && val in THEMES;
}

export function applyThemeToDom(key: ThemeKey): JunoTheme {
  const t = THEMES[key] ?? THEMES.paul;
  const root = document.documentElement;
  const s = root.style;

  s.setProperty('--bg', t.bg);
  s.setProperty('--panel', t.panel);
  s.setProperty('--line', t.line);
  s.setProperty('--ink', t.ink);
  s.setProperty('--muted', t.muted);
  s.setProperty('--accent', t.accent);
  s.setProperty('--brand', t.brand);
  s.setProperty('--brand-ink', t.brandInk);
  s.setProperty('--star', t.star);
  s.setProperty('--bg-rgb', hexToRgbTuple(t.bg).join(', '));
  s.setProperty('--panel-rgb', hexToRgbTuple(t.panel).join(', '));
  s.setProperty('--accent-rgb', hexToRgbTuple(t.accent).join(', '));
  s.setProperty('--brand-rgb', hexToRgbTuple(t.brand).join(', '));
  s.setProperty('--glow-rgb', hexToRgbTuple(t.glow).join(', '));
  s.setProperty('--b1', t.b1);
  s.setProperty('--b2', t.b2);
  s.setProperty('--b3', t.b3);

  root.setAttribute('data-scheme', t.scheme);
  root.setAttribute('data-theme-key', t.key);
  return t;
}

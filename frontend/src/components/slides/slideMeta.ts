/**
 * Per-deck extended metadata for Juno Slides (strictly offline, zero backend schema churn):
 * - Extended Element Animations: Entrance (Fade, Rise, Zoom, Slide In), Emphasis (Pulse),
 *   Exit (Fade Out, Zoom Out), with click order, timing delay (ms), and duration (ms).
 * - Non-destructive Image Crop insets (top, right, bottom, left in 0..80%).
 * - Embedded Local Video / Audio frames (from `/media/<filename>` or offline IndexedDB blobs).
 */

import type {
  ElementAnim,
  SlideData,
  SlideElement,
  SlideHeaderFooterConfig,
  SlideHfZone,
  SlideMasterConfig
} from '../../lib/bridge';
import type { ThemeKey } from '../../lib/themes';

export type AnimCategory = 'none' | 'entrance' | 'emphasis' | 'exit';

export type ExtendedAnimPreset =
  | 'none'
  | 'fade'
  | 'rise'
  | 'zoom'
  | 'slide_in'
  | 'pulse'
  | 'fade_out'
  | 'zoom_out';

export interface AnimPresetMeta {
  id: ExtendedAnimPreset;
  label: string;
  shortLabel: string;
  category: AnimCategory;
  baseAnim: ElementAnim;
  icon: string;
}

export const ANIM_PRESETS: AnimPresetMeta[] = [
  { id: 'none', label: 'None', shortLabel: 'None', category: 'none', baseAnim: 'none', icon: '⊘' },
  { id: 'fade', label: 'Fade', shortLabel: 'Fade', category: 'entrance', baseAnim: 'fade_in', icon: '◐' },
  { id: 'rise', label: 'Rise', shortLabel: 'Rise', category: 'entrance', baseAnim: 'fly_up', icon: '↑' },
  { id: 'zoom', label: 'Zoom', shortLabel: 'Zoom', category: 'entrance', baseAnim: 'zoom_in', icon: '⊕' },
  { id: 'slide_in', label: 'Slide In', shortLabel: 'Slide', category: 'entrance', baseAnim: 'fade_in', icon: '→' },
  { id: 'pulse', label: 'Pulse', shortLabel: 'Pulse', category: 'emphasis', baseAnim: 'zoom_in', icon: '✦' },
  { id: 'fade_out', label: 'Fade Out', shortLabel: 'Fade Out', category: 'exit', baseAnim: 'fade_in', icon: '◑' },
  { id: 'zoom_out', label: 'Zoom Out', shortLabel: 'Zoom Out', category: 'exit', baseAnim: 'zoom_in', icon: '⊖' }
];

export const ANIM_PRESET_MAP: Record<ExtendedAnimPreset, AnimPresetMeta> = Object.fromEntries(
  ANIM_PRESETS.map((p) => [p.id, p])
) as Record<ExtendedAnimPreset, AnimPresetMeta>;

export type AnimTrigger = 'on_click' | 'with_previous' | 'after_previous';
export type MotionPathKind = 'none' | 'line' | 'arc' | 'loop';

export interface MotionPathConfig {
  kind: MotionPathKind;
  dxPct: number;
  dyPct: number;
}

export interface ElementAnimConfig {
  preset: ExtendedAnimPreset;
  order: number;
  delayMs: number;
  durationMs: number;
  trigger?: AnimTrigger;
  motionPath?: MotionPathConfig;
}

export interface ImageCropRect {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface SlideMediaItem {
  id: string;
  kind: 'video' | 'audio';
  title: string;
  /** Either `/media/<filename>` or `idb://<blobKey>` */
  srcType: 'media_url' | 'idb';
  /** Relative filename under `media/` (e.g. `clip.mp4`) when srcType === 'media_url', or blob key when `idb` */
  ref: string;
  mimeType: string;
  x: number;
  y: number;
  w: number;
  h: number;
  rotation: number;
  autoplay: boolean;
  loop: boolean;
  muted: boolean;
  anim?: ElementAnimConfig;
}

export interface SlideSectionDivider {
  id: string;
  title: string;
  startSlideId: string;
  collapsed: boolean;
}

export interface DeckExtendedMeta {
  /** Keyed by element id */
  anims: Record<string, ElementAnimConfig>;
  /** Keyed by image element id */
  crops: Record<string, ImageCropRect>;
  /** Keyed by slide id */
  mediaBySlide: Record<string, SlideMediaItem[]>;
  /** Collapsible section dividers in thumbnail strip */
  sections?: SlideSectionDivider[];
  /** Selected Juno theme under Design -> Juno Themes subsection ('follow' tracks app theme) */
  junoThemeOverride?: ThemeKey | 'follow';
  /** Element IDs toggled hidden via the Layer Pane */
  hiddenElementIds?: string[];
  /** Rehearsed duration in seconds keyed by slide ID */
  slideTimings?: Record<string, number>;
  /** Optional target talk duration in minutes (0 = off) */
  targetTalkMinutes?: number;
  /** Per-slide auto-advance seconds keyed by slide ID (0 = manual) */
  autoAdvanceBySlide?: Record<string, number>;
  /** Use rehearsed slideTimings for auto-advance during Present Mode */
  useRehearsedTimings?: boolean;
  /** Loop continuously back to first slide in Present Mode (kiosk loop) */
  loopContinuously?: boolean;
  /** Click-to-jump slide action links keyed by element ID -> target slide ID */
  actionLinks?: Record<string, string>;
  /** Deck-level Dynamic Header & Footer configuration */
  headerFooter?: SlideHeaderFooterConfig;
  /** Deck-level Live Slide Master configuration */
  slideMaster?: SlideMasterConfig;
  /** Named Custom Slide Shows (subsets of slide IDs) */
  customShows?: Array<{ id: string; name: string; slideIds: string[] }>;
  /** Slide ID of the Section Summary Zoom overview slide (if created) */
  summaryZoomSlideId?: string;
}

export function defaultSlideHeaderFooter(): SlideHeaderFooterConfig {
  return {
    header_left: '',
    header_center: '',
    header_right: '',
    footer_left: '',
    footer_center: '',
    footer_right: '',
    show_date: false,
    date_mode: 'auto',
    fixed_date: '',
    date_zone: 'footer_left',
    show_slide_number: false,
    slide_num_format: 'slash',
    slide_num_start: 1,
    slide_num_zone: 'footer_right',
    dont_show_on_title: true,
    font_family: '',
    font_size: 11,
    color: '',
    opacity: 0.78,
    header_divider: false,
    footer_divider: false
  };
}

export function defaultSlideMaster(): SlideMasterConfig {
  return {
    logo_url: '',
    logo_position: 'top_right',
    logo_height_px: 30,
    accent_bar_position: 'none',
    accent_bar_color: '',
    accent_bar_thickness_px: 6,
    title_font_family: '',
    body_font_family: '',
    title_color: '',
    body_color: '',
    header_y_pct: 2.5,
    footer_y_pct: 92.5
  };
}

export function resolveSlideSectionName(
  slides: SlideData[],
  slideId: string,
  sections: SlideSectionDivider[] | undefined
): string {
  const secList = sections ?? [];
  if (secList.length === 0) return '';
  const startMap = new Map<string, string>();
  for (const s of secList) {
    if (s.startSlideId) startMap.set(s.startSlideId, s.title || 'Section');
  }
  let cur = '';
  for (const sl of slides) {
    if (startMap.has(sl.id)) cur = startMap.get(sl.id) || '';
    if (sl.id === slideId) return sl.section_name || cur;
  }
  return '';
}

export function resolveEffectiveSlideHf(
  deckHf: SlideHeaderFooterConfig | undefined,
  slide: SlideData
): SlideHeaderFooterConfig {
  const base: SlideHeaderFooterConfig = { ...defaultSlideHeaderFooter(), ...(deckHf ?? {}) };
  const merged: SlideHeaderFooterConfig = slide.header_footer_override
    ? { ...base, ...slide.header_footer_override }
    : base;

  const hasModern = Boolean(
    merged.header_left ||
      merged.header_center ||
      merged.header_right ||
      merged.footer_left ||
      merged.footer_center ||
      merged.footer_right ||
      merged.show_date ||
      merged.show_slide_number
  );
  if (!hasModern && (slide.footer_text || slide.show_slide_number)) {
    return {
      ...merged,
      footer_left: slide.footer_text || '',
      show_slide_number: Boolean(slide.show_slide_number),
      dont_show_on_title: false
    };
  }
  return merged;
}

export function resolveSlideHfZones(params: {
  hf: SlideHeaderFooterConfig;
  slide: SlideData;
  slideNumber: number;
  totalSlides: number;
  deckTitle: string;
  sectionName: string;
  locale?: string;
}): { suppressed: boolean; zones: Record<SlideHfZone, string> } {
  const { hf, slide, slideNumber, totalSlides, deckTitle, sectionName, locale = 'en-US' } = params;
  const emptyZones: Record<SlideHfZone, string> = {
    header_left: '',
    header_center: '',
    header_right: '',
    footer_left: '',
    footer_center: '',
    footer_right: ''
  };
  const isTitleSlide = slideNumber === 1 || slide.layout === 'title';
  if (hf.dont_show_on_title && isTitleSlide) {
    return { suppressed: true, zones: emptyZones };
  }

  const startNum = Math.max(0, Math.min(999, Math.round(hf.slide_num_start ?? 1)));
  const dispNum = startNum + (slideNumber - 1);
  const dispTotal = Math.max(dispNum, startNum + totalSlides - 1);
  const autoDate = new Date().toLocaleDateString(locale, {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  });
  const dateVal = hf.date_mode === 'fixed' ? (hf.fixed_date || autoDate) : autoDate;

  const expand = (raw: string): string => {
    if (!raw) return '';
    return raw
      .replace(/\{title\}/gi, deckTitle || 'Untitled Deck')
      .replace(/\{section\}/gi, sectionName || '')
      .replace(/\{date\}/gi, dateVal)
      .replace(/\{slide\}/gi, String(dispNum))
      .replace(/\{slides\}/gi, String(dispTotal))
      .trim();
  };

  const zones: Record<SlideHfZone, string> = {
    header_left: expand(hf.header_left || ''),
    header_center: expand(hf.header_center || ''),
    header_right: expand(hf.header_right || ''),
    footer_left: expand(hf.footer_left || ''),
    footer_center: expand(hf.footer_center || ''),
    footer_right: expand(hf.footer_right || '')
  };

  const rawAll = `${hf.header_left} ${hf.header_center} ${hf.header_right} ${hf.footer_left} ${hf.footer_center} ${hf.footer_right}`.toLowerCase();
  if (hf.show_date && !rawAll.includes('{date}')) {
    const dz = hf.date_zone || 'footer_left';
    zones[dz] = zones[dz] ? `${zones[dz]}  ·  ${dateVal}` : dateVal;
  }
  if (hf.show_slide_number && !rawAll.includes('{slide}')) {
    const pnStr =
      hf.slide_num_format === 'plain'
        ? String(dispNum)
        : hf.slide_num_format === 'slide_x_of_y'
          ? `Slide ${dispNum} of ${dispTotal}`
          : `${dispNum} / ${dispTotal}`;
    const sz = hf.slide_num_zone || 'footer_right';
    zones[sz] = zones[sz] ? `${zones[sz]}  ·  ${pnStr}` : pnStr;
  }

  return { suppressed: false, zones };
}

export function emptyDeckMeta(): DeckExtendedMeta {
  return {
    anims: {},
    crops: {},
    mediaBySlide: {},
    sections: [],
    junoThemeOverride: 'follow',
    hiddenElementIds: [],
    slideTimings: {},
    targetTalkMinutes: 0,
    autoAdvanceBySlide: {},
    useRehearsedTimings: false,
    loopContinuously: false,
    actionLinks: {},
    headerFooter: defaultSlideHeaderFooter(),
    slideMaster: defaultSlideMaster()
  };
}

function storageKey(deckId: number): string {
  return `juno_slides_ext_v1_${deckId}`;
}

function isValidSlideMediaItem(x: unknown): x is SlideMediaItem {
  if (!x || typeof x !== 'object') return false;
  const r = x as Record<string, unknown>;
  return (
    typeof r.id === 'string' &&
    (r.kind === 'video' || r.kind === 'audio') &&
    typeof r.title === 'string' &&
    (r.srcType === 'media_url' || r.srcType === 'idb') &&
    typeof r.ref === 'string' &&
    typeof r.mimeType === 'string' &&
    typeof r.x === 'number' &&
    Number.isFinite(r.x) &&
    typeof r.y === 'number' &&
    Number.isFinite(r.y) &&
    typeof r.w === 'number' &&
    Number.isFinite(r.w) &&
    typeof r.h === 'number' &&
    Number.isFinite(r.h)
  );
}

function sanitizeMediaBySlide(raw: unknown): Record<string, SlideMediaItem[]> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
  const out: Record<string, SlideMediaItem[]> = {};
  for (const [sid, list] of Object.entries(raw as Record<string, unknown>)) {
    if (!Array.isArray(list)) continue;
    const clean = list.filter(isValidSlideMediaItem);
    if (clean.length > 0) out[sid] = clean;
  }
  return out;
}

export function loadDeckMeta(deckId: number | null): DeckExtendedMeta {
  if (deckId === null || typeof localStorage === 'undefined') return emptyDeckMeta();
  try {
    const raw = localStorage.getItem(storageKey(deckId));
    if (!raw) return emptyDeckMeta();
    const parsed = JSON.parse(raw) as Partial<DeckExtendedMeta>;
    return {
      anims: parsed.anims && typeof parsed.anims === 'object' ? parsed.anims : {},
      crops: parsed.crops && typeof parsed.crops === 'object' ? parsed.crops : {},
      mediaBySlide: sanitizeMediaBySlide(parsed.mediaBySlide),
      sections: Array.isArray(parsed.sections) ? parsed.sections : [],
      junoThemeOverride: parsed.junoThemeOverride ?? 'follow',
      hiddenElementIds: Array.isArray(parsed.hiddenElementIds) ? parsed.hiddenElementIds : [],
      slideTimings: parsed.slideTimings && typeof parsed.slideTimings === 'object' ? parsed.slideTimings : {},
      targetTalkMinutes:
        typeof parsed.targetTalkMinutes === 'number' && Number.isFinite(parsed.targetTalkMinutes)
          ? Math.max(0, Math.min(240, parsed.targetTalkMinutes))
          : 0,
      autoAdvanceBySlide:
        parsed.autoAdvanceBySlide && typeof parsed.autoAdvanceBySlide === 'object' ? parsed.autoAdvanceBySlide : {},
      useRehearsedTimings: Boolean(parsed.useRehearsedTimings),
      loopContinuously: Boolean(parsed.loopContinuously),
      actionLinks: parsed.actionLinks && typeof parsed.actionLinks === 'object' ? parsed.actionLinks : {},
      headerFooter:
        parsed.headerFooter && typeof parsed.headerFooter === 'object'
          ? { ...defaultSlideHeaderFooter(), ...parsed.headerFooter }
          : defaultSlideHeaderFooter(),
      slideMaster:
        parsed.slideMaster && typeof parsed.slideMaster === 'object'
          ? { ...defaultSlideMaster(), ...parsed.slideMaster }
          : defaultSlideMaster()
    };
  } catch {
    return emptyDeckMeta();
  }
}

export function saveDeckMeta(deckId: number | null, meta: DeckExtendedMeta): void {
  if (deckId === null || typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(storageKey(deckId), JSON.stringify(meta));
  } catch {
    // Ignore storage quota errors cleanly
  }
}

export function mapBaseAnimToPreset(base: ElementAnim | undefined): ExtendedAnimPreset {
  if (base === 'fade_in') return 'fade';
  if (base === 'fly_up') return 'rise';
  if (base === 'zoom_in') return 'zoom';
  return 'none';
}

export function resolveElementAnim(el: SlideElement, meta: DeckExtendedMeta): ElementAnimConfig {
  const ext = meta.anims[el.id];
  if (ext) {
    return {
      preset: ext.preset in ANIM_PRESET_MAP ? ext.preset : 'none',
      order: Math.max(0, Math.min(20, Math.round(ext.order || 0))),
      delayMs: Math.max(0, Math.min(5000, Math.round(ext.delayMs || 0))),
      durationMs: Math.max(150, Math.min(2500, Math.round(ext.durationMs || 420)))
    };
  }
  const preset = mapBaseAnimToPreset(el.anim);
  return {
    preset,
    order: preset === 'none' ? 0 : Math.max(1, el.anim_order ?? 1),
    delayMs: 0,
    durationMs: 420
  };
}

export function hasNonEmptyCrop(crop: ImageCropRect | undefined): boolean {
  if (!crop) return false;
  return crop.top > 0.2 || crop.right > 0.2 || crop.bottom > 0.2 || crop.left > 0.2;
}

export function clampCrop(crop: ImageCropRect): ImageCropRect {
  let top = Math.max(0, Math.min(80, Number(crop.top) || 0));
  let bottom = Math.max(0, Math.min(80, Number(crop.bottom) || 0));
  let left = Math.max(0, Math.min(80, Number(crop.left) || 0));
  let right = Math.max(0, Math.min(80, Number(crop.right) || 0));
  if (top + bottom > 85) {
    const excess = top + bottom - 85;
    bottom = Math.max(0, bottom - excess);
  }
  if (left + right > 85) {
    const excess = left + right - 85;
    right = Math.max(0, right - excess);
  }
  return {
    top: Number(top.toFixed(1)),
    right: Number(right.toFixed(1)),
    bottom: Number(bottom.toFixed(1)),
    left: Number(left.toFixed(1))
  };
}

// ------------------------------------------------------------------
// Offline IndexedDB Storage for Local Video / Audio Blobs
// ------------------------------------------------------------------
const IDB_NAME = 'juno_slides_media_v1';
const IDB_STORE = 'blobs';

function openMediaDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const req = indexedDB.open(IDB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(IDB_STORE)) {
        db.createObjectStore(IDB_STORE);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error ?? new Error('Could not open media DB'));
  });
}

export async function putOfflineMediaBlob(key: string, blob: Blob): Promise<void> {
  const db = await openMediaDb();
  try {
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, 'readwrite');
      tx.objectStore(IDB_STORE).put(blob, key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error ?? new Error('Failed to store media blob'));
    });
  } finally {
    db.close();
  }
}

export async function getOfflineMediaBlob(key: string): Promise<Blob | null> {
  try {
    const db = await openMediaDb();
    try {
      return await new Promise<Blob | null>((resolve, reject) => {
        const tx = db.transaction(IDB_STORE, 'readonly');
        const req = tx.objectStore(IDB_STORE).get(key);
        req.onsuccess = () => resolve((req.result as Blob | undefined) ?? null);
        req.onerror = () => reject(req.error ?? new Error('Failed to read media blob'));
      });
    } finally {
      db.close();
    }
  } catch {
    return null;
  }
}

export async function deleteOfflineMediaBlob(key: string): Promise<void> {
  try {
    const db = await openMediaDb();
    try {
      await new Promise<void>((resolve, reject) => {
        const tx = db.transaction(IDB_STORE, 'readwrite');
        tx.objectStore(IDB_STORE).delete(key);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error ?? new Error('Failed to delete media blob'));
      });
    } finally {
      db.close();
    }
  } catch {
    // Best-effort cleanup
  }
}

export function sanitizeMediaRelativePath(raw: string): string {
  let clean = raw.trim().replace(/\\/g, '/').replace(/^\/+/, '');
  if (clean.toLowerCase().startsWith('media/')) {
    clean = clean.slice(6);
  }
  const safeParts = clean
    .split('/')
    .map((p) => p.trim())
    .filter((p) => p && p !== '.' && p !== '..');
  return safeParts.join('/');
}

export function buildMediaPublicUrl(relativeRef: string): string {
  const clean = sanitizeMediaRelativePath(relativeRef);
  if (!clean) return '';
  return `/media/${clean.split('/').map(encodeURIComponent).join('/')}`;
}

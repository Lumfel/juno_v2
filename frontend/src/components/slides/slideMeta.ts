/**
 * Per-deck extended metadata for Juno Slides (strictly offline, zero backend schema churn):
 * - Extended Element Animations: Entrance (Fade, Rise, Zoom, Slide In), Emphasis (Pulse),
 *   Exit (Fade Out, Zoom Out), with click order, timing delay (ms), and duration (ms).
 * - Non-destructive Image Crop insets (top, right, bottom, left in 0..80%).
 * - Embedded Local Video / Audio frames (from `/media/<filename>` or offline IndexedDB blobs).
 */

import type { ElementAnim, SlideElement } from '../../lib/bridge';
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

export interface ElementAnimConfig {
  preset: ExtendedAnimPreset;
  order: number;
  delayMs: number;
  durationMs: number;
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
    actionLinks: {}
  };
}

function storageKey(deckId: number): string {
  return `juno_slides_ext_v1_${deckId}`;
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
      mediaBySlide: parsed.mediaBySlide && typeof parsed.mediaBySlide === 'object' ? parsed.mediaBySlide : {},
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
      actionLinks: parsed.actionLinks && typeof parsed.actionLinks === 'object' ? parsed.actionLinks : {}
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

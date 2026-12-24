import { apiFetch } from './http';

import type { DialectCode } from './grammar';

export type SlideLayout =
  | 'title'
  | 'title_body'
  | 'two_column'
  | 'image_right'
  | 'image_full'
  | 'quote'
  | 'blank'
  | 'kpi_metrics';

export type DeckThemePreset =
  | 'match_juno'
  | 'juno_night'
  | 'swiss_white'
  | 'editorial_warm'
  | 'emerald_exec'
  | 'monochrome_noir'
  | 'gradient_prism';

export type SlideTransition = 'none' | 'fade' | 'slide' | 'zoom';
export type ElementAnim = 'none' | 'fade_in' | 'fly_up' | 'zoom_in';
export type SlideElementKind = 'text' | 'image' | 'shape' | 'table' | 'chart';
export type ShapeKind =
  | 'rect'
  | 'rounded'
  | 'circle'
  | 'line'
  | 'arrow'
  | 'callout'
  | 'triangle'
  | 'star'
  | 'diamond'
  | 'badge';
export type ChartKind = 'bar' | 'line' | 'pie' | 'donut';

export interface DeckThemeSpec {
  name: string;
  bg: string;
  surface: string;
  ink: string;
  muted: string;
  accent: string;
}

export interface SlideBackground {
  color: string;
  gradient: string;
  image_filename: string;
}

export interface SlideElement {
  id: string;
  kind: SlideElementKind;
  x: number;
  y: number;
  w: number;
  h: number;
  z: number;
  rotation: number;
  flip_h?: boolean;
  flip_v?: boolean;
  opacity: number;
  locked: boolean;
  shadow?: boolean;
  anim?: ElementAnim;
  anim_order?: number;
  // Text properties
  text?: string;
  font_family?: string;
  font_size?: number;
  line_height?: number;
  bold?: boolean;
  italic?: boolean;
  underline?: boolean;
  color?: string;
  bg_color?: string;
  align?: 'left' | 'center' | 'right';
  bullets?: boolean;
  auto_fit?: boolean;
  role?: string;
  // Image properties
  src_kind?: 'gallery' | 'media';
  filename?: string;
  fit?: 'contain' | 'cover';
  radius?: number;
  // Shape properties
  shape_kind?: ShapeKind;
  icon_id?: string;
  fill?: string;
  stroke?: string;
  stroke_width?: number;
  text_color?: string;
  // Table properties
  rows?: string[][];
  header_row?: boolean;
  accent_color?: string;
  // Chart properties
  chart_type?: ChartKind;
  title?: string;
  labels?: string[];
  values?: number[];
}

export interface SlideData {
  id: string;
  layout: SlideLayout;
  heading: string;
  subheading: string;
  body: string;
  body_right: string;
  image_filename: string;
  notes: string;
  background?: SlideBackground;
  transition?: SlideTransition;
  transition_ms?: number;
  hidden?: boolean;
  show_slide_number?: boolean;
  footer_text?: string;
  elements?: SlideElement[];
}

export interface SlideDeck {
  id: number;
  title: string;
  dialect: DialectCode;
  theme_preset: DeckThemePreset;
  slides: SlideData[];
  slide_count: number;
  created_at: string;
  updated_at: string;
}

export const listDeckThemes = () =>
  apiFetch<{ themes: Record<DeckThemePreset, DeckThemeSpec> }>('/api/decks/themes');

export const listDecks = () => apiFetch<{ decks: SlideDeck[] }>('/api/decks');

export const createDeck = (payload: {
  title?: string;
  dialect?: DialectCode;
  theme_preset?: DeckThemePreset;
  slides?: SlideData[];
}) =>
  apiFetch<{ deck: SlideDeck }>('/api/decks', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export async function importPptxFile(
  file: File,
  dialect: DialectCode = 'en-US'
): Promise<{ deck: SlideDeck }> {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('dialect', dialect);
  const res = await fetch('/api/decks/import', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { deck: SlideDeck };
}

export const getDeck = (id: number) => apiFetch<{ deck: SlideDeck }>(`/api/decks/${id}`);

export const updateDeck = (
  id: number,
  payload: {
    title?: string;
    dialect?: DialectCode;
    theme_preset?: DeckThemePreset;
    slides?: SlideData[];
  }
) =>
  apiFetch<{ deck: SlideDeck }>(`/api/decks/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteDeck = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/decks/${id}`, { method: 'DELETE' });

export function getDeckExportUrl(id: number): string {
  return `/api/decks/${id}/export`;
}

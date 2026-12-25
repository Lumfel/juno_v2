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

export type SlideTransition = 'none' | 'fade' | 'slide' | 'wipe' | 'zoom';
export type ElementAnim = 'none' | 'fade_in' | 'fly_up' | 'zoom_in';
export type SlideElementKind = 'text' | 'image' | 'shape' | 'table' | 'chart' | 'connector';
export type ConnectorStyle = 'straight' | 'elbow' | 'curved';
export type ConnectorPort = 'top' | 'right' | 'bottom' | 'left';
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
  | 'badge'
  | 'custom_svg';
export type ImageCropShape = 'rect' | 'rounded' | 'circle' | 'diamond' | 'hexagon' | 'pill' | 'triangle';
export type ImageColorFilter = 'none' | 'grayscale' | 'warm' | 'high_contrast' | 'soft_fade';
export type ShapeMergeOp = 'combine' | 'union' | 'subtract' | 'intersect';
export interface MergedSvgPath {
  d: string;
  op?: 'add' | 'sub' | 'int';
}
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
  crop_shape?: ImageCropShape;
  color_filter?: ImageColorFilter;
  alt_text?: string;
  // Shape properties
  shape_kind?: ShapeKind;
  icon_id?: string;
  merge_op?: ShapeMergeOp;
  svg_paths?: MergedSvgPath[];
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
  // Smart Connector properties
  connector_style?: ConnectorStyle;
  start_el_id?: string;
  start_port?: ConnectorPort;
  end_el_id?: string;
  end_port?: ConnectorPort;
  x1?: number;
  y1?: number;
  x2?: number;
  y2?: number;
  arrow_end?: boolean;
  arrow_start?: boolean;
  dashed?: boolean;
}

export type SlideHfZone =
  | 'header_left'
  | 'header_center'
  | 'header_right'
  | 'footer_left'
  | 'footer_center'
  | 'footer_right';

export type SlideNumFormat = 'plain' | 'slash' | 'slide_x_of_y';

export interface SlideHeaderFooterConfig {
  header_left: string;
  header_center: string;
  header_right: string;
  footer_left: string;
  footer_center: string;
  footer_right: string;
  show_date: boolean;
  date_mode: 'auto' | 'fixed';
  fixed_date: string;
  date_zone: SlideHfZone;
  show_slide_number: boolean;
  slide_num_format: SlideNumFormat;
  slide_num_start: number;
  slide_num_zone: SlideHfZone;
  dont_show_on_title: boolean;
  font_family: string;
  font_size: number;
  color: string;
  opacity: number;
  header_divider: boolean;
  footer_divider: boolean;
}

export interface SlideMasterConfig {
  logo_url: string;
  logo_position: 'top_left' | 'top_right' | 'bottom_left' | 'bottom_right';
  logo_height_px: number;
  accent_bar_position: 'none' | 'top' | 'bottom' | 'left';
  accent_bar_color: string;
  accent_bar_thickness_px: number;
  title_font_family: string;
  body_font_family: string;
  title_color: string;
  body_color: string;
  header_y_pct: number;
  footer_y_pct: number;
}

export interface SlideCustomShow {
  id: string;
  name: string;
  slideIds: string[];
}

export interface SlideDeckMeta {
  headerFooter?: SlideHeaderFooterConfig;
  slideMaster?: SlideMasterConfig;
  sections?: Array<{ id: string; title: string; startSlideId: string; collapsed: boolean }>;
  customShows?: SlideCustomShow[];
  summaryZoomSlideId?: string;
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
  hide_master_graphics?: boolean;
  section_name?: string;
  header_footer_override?: Partial<SlideHeaderFooterConfig> | null;
  elements?: SlideElement[];
}

export interface SlideDeck {
  id: number;
  title: string;
  dialect: DialectCode;
  theme_preset: DeckThemePreset;
  slides: SlideData[];
  slide_count: number;
  deck_meta?: SlideDeckMeta;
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
  deck_meta?: SlideDeckMeta;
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
    deck_meta?: SlideDeckMeta;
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

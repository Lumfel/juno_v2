import { apiFetch } from './http';

import type { DialectCode } from './grammar';

import type { StudyCard } from './study';

export type DocPageSize = 'a4' | 'letter' | 'legal' | 'a5' | 'b5';
export type DocMargins = 'normal' | 'narrow' | 'wide' | 'custom';
export type DocOrientation = 'portrait' | 'landscape';
export type DocPaperStyle = 'print_white' | 'sepia' | 'dark';
export type DocLineSpacing = '1.15' | '1.5' | '2.0';
export type DocExportFormat = 'docx' | 'md' | 'html';

export interface DocCustomMargins {
  top_in: number;
  bottom_in: number;
  left_in: number;
  right_in: number;
  mirror_margins?: boolean;
  gutter_in?: number;
}

export interface DocTabStop {
  pos_in: number;
  align: 'left' | 'center' | 'right';
}

export interface DocIndents {
  first_line_in: number;
  hanging_in: number;
  left_in: number;
  right_in: number;
  tab_stops?: DocTabStop[];
}

export type DocStyleKey = 'normal' | 'h1' | 'h2' | 'h3' | 'quote';

export interface DocStyleDef {
  font_family?: string;
  font_size_pt?: number;
  color?: string;
  border_color?: string;
  bold?: boolean;
  italic?: boolean;
  underline?: boolean;
  line_height?: number;
  space_before_px?: number;
  space_after_px?: number;
}

export type DocStyleSet = Partial<Record<DocStyleKey, DocStyleDef>>;

export type DocPageNumFormat = 'plain' | 'page_x_of_y' | 'roman_lower' | 'roman_upper';
export type DocPageNumAlign = 'left' | 'center' | 'right';
export type DocPageNumPos = 'header' | 'footer';

export interface DocHeaderFooter {
  header_left: string;
  header_center: string;
  header_right: string;
  footer_left: string;
  footer_center: string;
  footer_right: string;
  first_header_left: string;
  first_header_center: string;
  first_header_right: string;
  first_footer_left: string;
  first_footer_center: string;
  first_footer_right: string;
  even_header_left: string;
  even_header_center: string;
  even_header_right: string;
  even_footer_left: string;
  even_footer_center: string;
  even_footer_right: string;
  different_first_page: boolean;
  different_odd_even: boolean;
  show_page_numbers: boolean;
  page_num_position: DocPageNumPos;
  page_num_align: DocPageNumAlign;
  page_num_format: DocPageNumFormat;
  page_num_start: number;
  header_from_top_in: number;
  footer_from_bottom_in: number;
  header_border: boolean;
  footer_border: boolean;
  font_size_pt: number;
  font_family: string;
  text_color: string;
  bold: boolean;
  italic: boolean;
  author: string;
  header_bg_tint: string;
  footer_bg_tint: string;
  header_logo_url: string;
  header_logo_height_px: number;
  header_logo_align: DocPageNumAlign;
  header_logo_opacity?: number;
  header_logo_washout?: boolean;
  header_logo_behind?: boolean;
  footer_logo_url: string;
  footer_logo_height_px: number;
  footer_logo_align: DocPageNumAlign;
  footer_logo_opacity?: number;
  footer_logo_washout?: boolean;
  footer_logo_behind?: boolean;
  watermark_text?: string;
}

export type DocSectionBreakType = 'next_page' | 'continuous';

export interface DocSectionConfig {
  id: string;
  break_type: DocSectionBreakType;
  orientation: DocOrientation;
  columns: 1 | 2 | 3;
  page_num_format: DocPageNumFormat;
  page_num_start: number | null;
  link_header_prev: boolean;
  link_footer_prev: boolean;
  header_footer: DocHeaderFooter;
}

export interface StoryboardScene {
  id: string;
  title: string;
  summary: string;
  section_anchor: string;
  anticipation: number;
  beat_done: boolean;
  foreshadowing: string;
  payoff_done: boolean;
  word_target: number;
}

export interface DocStoryboard {
  scenes: StoryboardScene[];
}

export interface DocumentComment {
  id: string;
  quote: string;
  text: string;
  resolved: boolean;
  created_at: string;
}

export interface WordDocument {
  id: number;
  title: string;
  content_html: string;
  plain_text: string;
  dialect: DialectCode;
  ignored_rules: string[];
  page_size: DocPageSize;
  margins: DocMargins;
  orientation: DocOrientation;
  paper_style: DocPaperStyle;
  header_text: string;
  footer_text: string;
  line_spacing: DocLineSpacing;
  comments?: DocumentComment[];
  word_goal?: number;
  custom_margins?: DocCustomMargins;
  indents?: DocIndents;
  storyboard?: DocStoryboard;
  header_footer?: DocHeaderFooter;
  watermark_text?: string;
  sections?: DocSectionConfig[];
  styles?: DocStyleSet;
  word_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentTemplate {
  id: string;
  name: string;
  category: string;
  description: string;
  title: string;
  page_size: DocPageSize;
  margins: DocMargins;
  orientation: DocOrientation;
  line_spacing: DocLineSpacing;
  header_text: string;
  footer_text: string;
  content_html: string;
}

export interface DocumentVersion {
  id: number;
  document_id: number;
  label: string;
  title: string;
  content_html: string;
  plain_text: string;
  word_count: number;
  created_at: string;
}

export interface UploadedMedia {
  filename: string;
  url: string;
  width: number;
  height: number;
  bytes: number;
}

export const listDocumentTemplates = () =>
  apiFetch<{ templates: DocumentTemplate[] }>('/api/documents/templates');

export async function uploadDocumentMedia(file: File): Promise<{ media: UploadedMedia }> {
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch('/api/documents/media', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { media: UploadedMedia };
}

export const listDocuments = () => apiFetch<{ documents: WordDocument[] }>('/api/documents');

export const createDocument = (payload: {
  title?: string;
  content_html?: string;
  plain_text?: string;
  dialect?: DialectCode;
  ignored_rules?: string[];
  page_size?: DocPageSize;
  margins?: DocMargins;
  orientation?: DocOrientation;
  paper_style?: DocPaperStyle;
  header_text?: string;
  footer_text?: string;
  line_spacing?: DocLineSpacing;
  comments?: DocumentComment[];
  word_goal?: number;
  custom_margins?: DocCustomMargins;
  indents?: DocIndents;
  storyboard?: DocStoryboard;
  header_footer?: Partial<DocHeaderFooter>;
  sections?: DocSectionConfig[];
  styles?: DocStyleSet;
  watermark_text?: string;
}) =>
  apiFetch<{ document: WordDocument }>('/api/documents', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const getDocument = (id: number) => apiFetch<{ document: WordDocument }>(`/api/documents/${id}`);

export const updateDocument = (
  id: number,
  payload: {
    title?: string;
    content_html?: string;
    plain_text?: string;
    dialect?: DialectCode;
    ignored_rules?: string[];
    page_size?: DocPageSize;
    margins?: DocMargins;
    orientation?: DocOrientation;
    paper_style?: DocPaperStyle;
    header_text?: string;
    footer_text?: string;
    line_spacing?: DocLineSpacing;
    comments?: DocumentComment[];
    word_goal?: number;
    custom_margins?: DocCustomMargins;
    indents?: DocIndents;
    storyboard?: DocStoryboard;
    header_footer?: Partial<DocHeaderFooter>;
    sections?: DocSectionConfig[];
    styles?: DocStyleSet;
    watermark_text?: string;
  }
) =>
  apiFetch<{ document: WordDocument }>(`/api/documents/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const sendToFlashcards = (payload: {
  front: string;
  back: string;
  tags?: string;
  deck_name?: string;
}) =>
  apiFetch<{ card: Record<string, unknown>; deck_name: string }>('/api/documents/send-to-flashcards', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteDocument = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/documents/${id}`, { method: 'DELETE' });

export const listDocumentVersions = (id: number) =>
  apiFetch<{ versions: DocumentVersion[] }>(`/api/documents/${id}/versions`);

export const createDocumentVersion = (id: number, label = 'Checkpoint') =>
  apiFetch<{ version: DocumentVersion }>(`/api/documents/${id}/versions`, {
    method: 'POST',
    body: JSON.stringify({ label })
  });

export const restoreDocumentVersion = (id: number, versionId: number) =>
  apiFetch<{ document: WordDocument }>(`/api/documents/${id}/versions/${versionId}/restore`, {
    method: 'POST'
  });

export async function importDocxFile(
  file: File,
  dialect: DialectCode = 'en-US'
): Promise<{ document: WordDocument }> {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('dialect', dialect);
  const res = await fetch('/api/documents/import', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { document: WordDocument };
}

export type DocTrackExportMode = 'accept' | 'reject' | 'markup';

export function getDocumentExportUrl(
  id: number,
  format: DocExportFormat = 'docx',
  trackMode: DocTrackExportMode = 'accept'
): string {
  return `/api/documents/${id}/export?format=${encodeURIComponent(format)}&track_mode=${encodeURIComponent(trackMode)}`;
}

export async function runDocumentMailMerge(
  id: number,
  payload: {
    rows: Array<Record<string, string>>;
    output_format: 'docx_zip' | 'html_pack';
    filename_column?: string;
    track_mode?: DocTrackExportMode;
  }
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(`/api/documents/${id}/mail-merge`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  const cd = res.headers.get('Content-Disposition') || '';
  const m = cd.match(/filename="([^"]+)"/i);
  const filename = m?.[1] || (payload.output_format === 'html_pack' ? 'mail_merge.html' : 'mail_merge.zip');
  return { blob: await res.blob(), filename };
}

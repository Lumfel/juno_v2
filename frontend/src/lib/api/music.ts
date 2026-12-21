import { apiFetch } from './http';

export interface MusicTrack {
  file: string;
  name: string;
  url: string;
  size_bytes: number;
}

export interface PianoTrackMeta {
  name: string;
  instruments: string[];
  is_group: boolean;
  note_count: number;
}

export interface PianoParsedSheet {
  bpm: number;
  time_sig: '4/4' | '3/4' | '6/8';
  beats_per_bar: number;
  total_beats: number;
  total_bars: number;
  duration_seconds: number;
  groups: Record<string, string[]>;
  tracks: PianoTrackMeta[];
  events: Array<{
    track: string;
    instrument: 'piano' | 'violin' | 'viola' | 'cello' | 'flute' | 'clarinet' | 'trumpet' | 'drums';
    note: string;
    midi: number;
    start_beat: number;
    duration_beats: number;
    velocity: number;
  }>;
  note_count: number;
  warnings: string[];
  used_ai: boolean;
}

export interface PianoTemplate {
  id: string;
  title: string;
  bpm: number;
  time_sig: '4/4' | '3/4' | '6/8';
  description: string;
  sheet_code: string;
}

export type PianoSectionId = 'keys' | 'strings' | 'woodwinds' | 'brass' | 'percussion';

export interface PianoOrchestraRow {
  id: string;
  name: string;
  instrument: 'piano' | 'violin' | 'viola' | 'cello' | 'flute' | 'clarinet' | 'trumpet' | 'drums';
  section: PianoSectionId;
  bars: string[];
}

export interface PianoMusicXmlResult {
  musicxml: string;
  title: string;
  parts: string[];
  rendered_parts: string[];
  measure_count: number;
  bpm: number;
  time_sig: '4/4' | '3/4' | '6/8';
  truncated?: boolean;
  warnings?: string[];
  used_ai: boolean;
}

export interface PianoComposition {
  id: number;
  title: string;
  sheet_code: string;
  bpm: number;
  time_sig: '4/4' | '3/4' | '6/8';
  mixer: Record<string, { muted?: boolean; solo?: boolean; volume?: number; pan?: number }>;
  rows?: PianoOrchestraRow[];
  created_at: string;
  updated_at: string;
}

export const listMusicTracks = () =>
  apiFetch<{ tracks: MusicTrack[]; count: number; music_dir: string }>('/api/music');

export const listPianoTemplates = () =>
  apiFetch<{ templates: PianoTemplate[] }>('/api/piano/templates');

export const parsePianoSheet = (sheet_code: string, bpm = 96, time_sig: '4/4' | '3/4' | '6/8' = '4/4') =>
  apiFetch<PianoParsedSheet>('/api/piano/parse', {
    method: 'POST',
    body: JSON.stringify({ sheet_code, bpm, time_sig })
  });

export const listPianoCompositions = () =>
  apiFetch<{ compositions: PianoComposition[] }>('/api/piano/compositions');

export const createPianoComposition = (payload: {
  title: string;
  sheet_code: string;
  bpm?: number;
  time_sig?: '4/4' | '3/4' | '6/8';
  mixer?: Record<string, { muted?: boolean; solo?: boolean; volume?: number; pan?: number }>;
  rows?: PianoOrchestraRow[];
}) =>
  apiFetch<{ composition: PianoComposition }>('/api/piano/compositions', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updatePianoComposition = (
  id: number,
  payload: {
    title?: string;
    sheet_code?: string;
    bpm?: number;
    time_sig?: '4/4' | '3/4' | '6/8';
    mixer?: Record<string, { muted?: boolean; solo?: boolean; volume?: number; pan?: number }>;
    rows?: PianoOrchestraRow[];
  }
) =>
  apiFetch<{ composition: PianoComposition }>(`/api/piano/compositions/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const compilePianoRowsToSheet = (
  rows: PianoOrchestraRow[],
  bpm = 96,
  time_sig: '4/4' | '3/4' | '6/8' = '4/4'
) =>
  apiFetch<{ sheet_code: string; parsed: PianoParsedSheet }>('/api/piano/rows-to-sheet', {
    method: 'POST',
    body: JSON.stringify({ rows, bpm, time_sig })
  });

export const extractPianoRowsFromSheet = (
  sheet_code: string,
  bpm = 96,
  time_sig: '4/4' | '3/4' | '6/8' = '4/4'
) =>
  apiFetch<{ rows: PianoOrchestraRow[]; truncated?: boolean; warnings?: string[] }>('/api/piano/sheet-to-rows', {
    method: 'POST',
    body: JSON.stringify({ sheet_code, bpm, time_sig })
  });

export const generatePianoMusicXml = (payload: {
  title: string;
  sheet_code: string;
  bpm?: number;
  time_sig?: '4/4' | '3/4' | '6/8';
  rows?: PianoOrchestraRow[];
  part_filter?: string | null;
}) =>
  apiFetch<PianoMusicXmlResult>('/api/piano/musicxml', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export async function exportPianoMusicXmlBlob(payload: {
  title: string;
  sheet_code: string;
  bpm?: number;
  time_sig?: '4/4' | '3/4' | '6/8';
  rows?: PianoOrchestraRow[];
  part_filter?: string | null;
}): Promise<Blob> {
  const res = await fetch('/api/piano/export-musicxml', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return await res.blob();
}

export const deletePianoComposition = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/piano/compositions/${id}`, { method: 'DELETE' });

export async function exportPianoWavBlob(payload: {
  title: string;
  sheet_code: string;
  bpm?: number;
  time_sig?: '4/4' | '3/4' | '6/8';
  mixer?: Record<string, { muted?: boolean; solo?: boolean; volume?: number; pan?: number }>;
}): Promise<Blob> {
  const res = await fetch('/api/piano/export-wav', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return await res.blob();
}

export const savePianoWavToMusic = (payload: {
  title: string;
  sheet_code: string;
  bpm?: number;
  time_sig?: '4/4' | '3/4' | '6/8';
  mixer?: Record<string, { muted?: boolean; solo?: boolean; volume?: number; pan?: number }>;
}) =>
  apiFetch<{
    filename: string;
    path: string;
    url: string;
    size_bytes: number;
    duration_seconds: number;
    note_count: number;
    used_ai: boolean;
  }>('/api/piano/save-to-music', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

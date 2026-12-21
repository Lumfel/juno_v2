import { apiFetch } from './http';

export interface SongLineItem {
  id: string;
  text: string;
  alternates: string[];
  active_alt: number; // -1 = primary text, >=0 = index into alternates
}

export interface SongSection {
  id: string;
  label: string;
  color: string;
  collapsed: boolean;
  lines: SongLineItem[];
}

export interface SongMemo {
  id: number;
  song_id: number;
  section_id: string;
  label: string;
  filename: string;
  url: string;
  duration_s: number;
  created_at: string;
}

export interface SongProject {
  id: number;
  title: string;
  artist: string;
  key_sig: string;
  bpm: number;
  capo: number;
  sections: SongSection[];
  memos: SongMemo[];
  created_at: string;
  updated_at: string;
}

export interface SongRhymeResult {
  word: string;
  syllables: number;
  perfect: string[];
  slant: string[];
  used_ai: boolean;
}

export const listSongs = () => apiFetch<{ songs: SongProject[] }>('/api/songs');

export const createSong = (payload: {
  title?: string;
  artist?: string;
  key_sig?: string;
  bpm?: number;
  capo?: number;
  sections?: SongSection[];
}) =>
  apiFetch<{ song: SongProject }>('/api/songs', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateSong = (
  id: number,
  payload: {
    title?: string;
    artist?: string;
    key_sig?: string;
    bpm?: number;
    capo?: number;
    sections?: SongSection[];
  }
) =>
  apiFetch<{ song: SongProject }>(`/api/songs/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteSong = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/songs/${id}`, { method: 'DELETE' });

export async function uploadSongMemo(
  songId: number,
  sectionId: string,
  audioBlob: Blob,
  label = 'Voice Memo',
  durationS = 0
): Promise<{ memo: SongMemo }> {
  const form = new FormData();
  const ext = audioBlob.type.includes('wav') ? 'wav' : 'webm';
  form.append('audio', audioBlob, `memo.${ext}`);
  form.append('section_id', sectionId);
  form.append('label', label);
  form.append('duration_s', String(durationS));
  const res = await fetch(`/api/songs/${songId}/memos`, {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { memo: SongMemo };
}

export const deleteSongMemo = (songId: number, memoId: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/songs/${songId}/memos/${memoId}`, { method: 'DELETE' });

export const findSongRhymes = (word: string) =>
  apiFetch<SongRhymeResult>(`/api/songs/rhymes?word=${encodeURIComponent(word)}`);

export const getSongExportUrl = (songId: number, fmt: 'md' | 'json') =>
  `/api/songs/${songId}/export?format=${fmt}`;

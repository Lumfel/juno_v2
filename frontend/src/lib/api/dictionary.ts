import { apiFetch } from './http';

export type DictionaryLang = 'en' | 'hil' | 'tl' | 'es';

export interface DictionaryEntry {
  id: number;
  word: string;
  lang: DictionaryLang;
  phonetic: string;
  part_of_speech: string;
  definitions: string[];
  synonyms: string[];
  antonyms: string[];
  examples: string[];
  cross_links: Record<string, string>;
  source: string;
}

export interface DictionarySearchResult {
  query: string;
  lang: string;
  entries: DictionaryEntry[];
  count: number;
  used_ai: boolean;
}

export interface DictionaryLookupResult {
  query: string;
  resolved_lemma: string;
  exact: DictionaryEntry[];
  cross_matches: DictionaryEntry[];
  related: DictionaryEntry[];
  used_ai: boolean;
}

export interface DictionaryStats {
  total_entries: number;
  by_lang: Record<DictionaryLang, number>;
  db_path: string;
  used_ai: boolean;
}

export interface DictionaryPackImportResult {
  imported: number;
  skipped: number;
  total_entries: number;
  filename: string;
  used_ai: boolean;
}

export const getDictionaryStats = () => apiFetch<DictionaryStats>('/api/dictionary/stats');

export const searchDictionary = (params: {
  q?: string;
  lang?: string;
  limit?: number;
} = {}) => {
  const qs = new URLSearchParams();
  if (params.q) qs.set('q', params.q);
  if (params.lang && params.lang !== 'all') qs.set('lang', params.lang);
  if (params.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return apiFetch<DictionarySearchResult>(`/api/dictionary/search${suffix}`);
};

export const lookupDictionaryWord = (word: string, lang = 'all') => {
  const qs = lang && lang !== 'all' ? `?lang=${encodeURIComponent(lang)}` : '';
  return apiFetch<DictionaryLookupResult>(`/api/dictionary/lookup/${encodeURIComponent(word)}${qs}`);
};

export const addOfflineDictionaryEntry = (payload: {
  word: string;
  definition?: string;
  definitions?: string[];
  lang?: DictionaryLang;
  phonetic?: string;
  part_of_speech?: string;
  synonyms?: string[];
  antonyms?: string[];
  examples?: string[];
  cross_links?: Record<string, string>;
}) =>
  apiFetch<{ entry: DictionaryEntry; stats: DictionaryStats }>('/api/dictionary/entries', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export async function importDictionaryPack(file: File): Promise<DictionaryPackImportResult> {
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch('/api/dictionary/import', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as DictionaryPackImportResult;
}

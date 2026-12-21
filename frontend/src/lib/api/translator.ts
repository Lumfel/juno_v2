import { apiFetch } from './http';

export type LangCode = 'en' | 'tl' | 'hil' | 'fr' | 'es' | 'ja';

export interface MorphemeToken {
  surface: string;
  root: string;
  affixes: string[];
  aspect: string;
  pos: string;
  target_lemma: string;
  target_romaji?: string;
  gender?: string;
  unknown: boolean;
  is_phrase: boolean;
}

export interface TranslationResult {
  source_lang: LangCode;
  target_lang: LangCode;
  source_text: string;
  translated_text: string;
  morphemes: MorphemeToken[];
  unknown_words: string[];
  stages: Record<string, unknown>;
  romaji?: string;
  used_ai: boolean;
}

export const translateOffline = (text: string, source_lang: LangCode, target_lang: LangCode) =>
  apiFetch<TranslationResult>('/api/translate', {
    method: 'POST',
    body: JSON.stringify({ text, source_lang, target_lang })
  });

export const addLexiconWord = (payload: {
  en: string;
  tl?: string;
  hil?: string;
  fr?: string;
  es?: string;
  ja?: string;
  ja_romaji?: string;
  pos?: string;
  gender?: string;
  notes?: string;
}) =>
  apiFetch<{ entry: Record<string, unknown>; total: number }>('/api/lexicon', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export async function importLexiconPack(file: File): Promise<{
  imported: number;
  skipped: number;
  total: number;
  filename: string;
  used_ai: boolean;
}> {
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch('/api/lexicon/import', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return res.json();
}

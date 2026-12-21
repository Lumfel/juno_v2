import { apiFetch } from './http';

export type DialectCode = 'en-US' | 'en-GB';
export type GrammarCategory = 'spelling' | 'grammar' | 'style' | 'dialect';

export type GrammarUiGroup = 'grammar' | 'clarity' | 'delivery' | 'dialect';

export interface DiffOp {
  op: 'equal' | 'delete' | 'insert' | 'punct_insert' | 'highlight';
  text: string;
}

export interface GrammarFinding {
  id: string;
  category: GrammarCategory;
  color: string;
  rule_id: string;
  message: string;
  start: number;
  end: number;
  original: string;
  replacements: string[];
  severity: 'error' | 'warning' | 'info';
  ui_group?: GrammarUiGroup;
  card_title?: string;
  sentence_start?: number;
  sentence_end?: number;
  sentence_text?: string;
  diff_ops?: DiffOp[];
}

export interface ReadabilityMetrics {
  words: number;
  sentences: number;
  characters: number;
  syllables: number;
  avg_words_per_sentence: number;
  avg_syllables_per_word: number;
  flesch_reading_ease: number;
  flesch_kincaid_grade: number;
  reading_time_seconds: number;
  grade_label: string;
}

export type GrammarRegister = 'formal' | 'casual';

export interface GrammarCheckResult {
  dialect: DialectCode;
  register?: GrammarRegister;
  findings: GrammarFinding[];
  counts: {
    spelling: number;
    grammar: number;
    style: number;
    dialect: number;
    total: number;
  };
  group_counts?: {
    all: number;
    grammar: number;
    clarity: number;
    delivery: number;
    dialect: number;
  };
  readability: ReadabilityMetrics;
  used_ai: boolean;
}

export interface DialectConvertResult {
  target_dialect: DialectCode;
  converted_text: string;
  changes: Array<{ original: string; converted: string; start: number; end: number }>;
  change_count: number;
  used_ai: boolean;
}

export interface PersonalDictionaryEntry {
  id: number;
  word: string;
  notes: string;
  created_at: string;
}

export const checkGrammar = (
  text: string,
  dialect: DialectCode = 'en-US',
  register: GrammarRegister = 'formal'
) =>
  apiFetch<GrammarCheckResult>('/api/grammar/check', {
    method: 'POST',
    body: JSON.stringify({ text, dialect, register })
  });

export const convertDialect = (text: string, target_dialect: DialectCode) =>
  apiFetch<DialectConvertResult>('/api/grammar/convert-dialect', {
    method: 'POST',
    body: JSON.stringify({ text, target_dialect })
  });

export const listPersonalDictionary = () =>
  apiFetch<{ words: PersonalDictionaryEntry[] }>('/api/grammar/dictionary');

export const addPersonalDictionaryWord = (word: string, notes = '') =>
  apiFetch<{ entry: PersonalDictionaryEntry; words: PersonalDictionaryEntry[] }>('/api/grammar/dictionary', {
    method: 'POST',
    body: JSON.stringify({ word, notes })
  });

export const deletePersonalDictionaryWord = (word: string) =>
  apiFetch<{ deleted: boolean; word: string; words: PersonalDictionaryEntry[] }>(
    `/api/grammar/dictionary/${encodeURIComponent(word)}`,
    { method: 'DELETE' }
  );

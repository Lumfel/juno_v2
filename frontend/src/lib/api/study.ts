import { apiFetch } from './http';

export interface StudyDeck {
  id: number;
  name: string;
  description: string;
  card_count: number;
  due_count: number;
  mastered_count: number;
  created_at: string;
  updated_at: string;
}

export type StudyRating = 'again' | 'hard' | 'good' | 'easy';

export interface StudyCard {
  id: number;
  deck_id: number;
  front: string;
  back: string;
  cloze_text: string;
  tags: string;
  image_filename: string;
  image_url: string;
  ease_factor: number;
  interval_days: number;
  repetitions: number;
  next_review_at: string;
  is_due: boolean;
  is_learning_due?: boolean;
  cloze_parsed: {
    has_cloze: boolean;
    prompt: string;
    answer: string;
    targets: string[];
    indices: number[];
  };
  interval_previews: Record<StudyRating, number>;
  created_at: string;
  updated_at: string;
}

export interface StudyStats {
  total_decks: number;
  total_cards: number;
  due_today: number;
  mastered_cards: number;
  total_reviews: number;
  reviewed_today: number;
  retention_pct: number;
  streak_days: number;
  history_7d: Array<{ date: string; count: number; passed: number }>;
  used_ai: boolean;
}

export const getStudyStats = () => apiFetch<StudyStats>('/api/study/stats');

export const listStudyDecks = (seedIfEmpty = true) =>
  apiFetch<{ decks: StudyDeck[]; stats: StudyStats }>(
    `/api/study/decks?seed_if_empty=${seedIfEmpty ? 'true' : 'false'}`
  );

export const createStudyDeck = (name: string, description = '') =>
  apiFetch<{ deck: StudyDeck }>('/api/study/decks', {
    method: 'POST',
    body: JSON.stringify({ name, description })
  });

export const deleteStudyDeck = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/study/decks/${id}`, { method: 'DELETE' });

export const listStudyCards = (params: {
  deck_id?: number;
  due_only?: boolean;
  tag?: string;
  q?: string;
} = {}) => {
  const qs = new URLSearchParams();
  if (params.deck_id !== undefined) qs.set('deck_id', String(params.deck_id));
  if (params.due_only) qs.set('due_only', 'true');
  if (params.tag) qs.set('tag', params.tag);
  if (params.q) qs.set('q', params.q);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return apiFetch<{ cards: StudyCard[] }>(`/api/study/cards${suffix}`);
};

export const createStudyCard = (payload: {
  deck_id: number;
  front?: string;
  back?: string;
  cloze_text?: string;
  tags?: string;
  image_filename?: string;
}) =>
  apiFetch<{ card: StudyCard }>('/api/study/cards', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteStudyCard = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/study/cards/${id}`, { method: 'DELETE' });

export const submitStudyReview = (cardId: number, rating: StudyRating) =>
  apiFetch<{ card: StudyCard; stats: StudyStats; used_ai: boolean }>(`/api/study/cards/${cardId}/review`, {
    method: 'POST',
    body: JSON.stringify({ rating })
  });

export const quickAddStudyCard = (payload: {
  front: string;
  back: string;
  cloze_text?: string;
  tags?: string;
  deck_name?: string;
}) =>
  apiFetch<{ card: StudyCard; deck_name: string }>('/api/study/quick-add', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

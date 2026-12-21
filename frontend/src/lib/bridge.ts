/**
 * Unified typed frontend bridge for Juno v2.
 *
 * Works identically in both:
 * - Desktop App mode (`pythonw.exe app_desktop.py` via `pywebview` + local FastAPI)
 * - Web mode (`python.exe app_web.py` via local FastAPI HTTP/SSE on 127.0.0.1:8000)
 */

export type RuntimeMode = 'desktop' | 'web';
export type LangCode = 'en' | 'tl' | 'hil' | 'fr' | 'es' | 'ja';
export type DialectCode = 'en-US' | 'en-GB';
export type GrammarCategory = 'spelling' | 'grammar' | 'style' | 'dialect';
export type ChatMode = 'friend' | 'editor' | 'workspace' | 'translate_polish';

export interface WindowState {
  mode: RuntimeMode;
  frameless: boolean;
  maximized: boolean;
  tray_active?: boolean;
  close_to_tray?: boolean;
  title: string;
}

export interface VoiceStatus {
  available: boolean;
  backend: string;
  device: string;
  compute_type: string;
  vram_mb: number;
  model_size: string;
  model_cached: boolean;
  model_dir: string;
  local_model_path: string | null;
  unload_after: boolean;
}

export interface VoiceTranscriptionResult {
  text: string;
  language: string;
  duration_ms: number;
  device: string;
  compute_type: string;
  model_size: string;
}

export interface ReminderNotificationEvent {
  id: number;
  title: string;
  due_at: string;
  fired_at: string;
}

export type GalleryRoom = '01' | '02' | '03' | '04';
export type GalleryAtmosphere = 'swiss_white' | 'match_theme';
export type GalleryMarbleStyle = 'CARRARA' | 'TRAVERTINE' | 'NERO';
export type GallerySpatialMode = 'ORBIT' | 'PINCH' | 'SOLID' | 'FAN' | 'WARP';

export interface GallerySettings {
  atmosphere: GalleryAtmosphere;
  zen_mode: boolean;
  show_samples: boolean;
  raytrace_enabled: boolean;
  reflect_strength: number;
  marble_roughness: number;
  floor_visible: boolean;
  marble_style: GalleryMarbleStyle;
  fabric_strength: number;
  base_fov: number;
  default_mode: GallerySpatialMode;
  room_names: Record<GalleryRoom, string>;
}

export interface GalleryItem {
  id: number;
  title: string;
  year: string;
  room: GalleryRoom;
  filename: string;
  width: number;
  height: number;
  created_at: string;
  url: string;
}

export interface HealthInfo {
  name: string;
  version: string;
  phase: string;
  offline: boolean;
  runtime_stack: string;
  mode: RuntimeMode;
  db_pragmas: {
    journal_mode: string;
    synchronous: number;
    mmap_size: number;
    foreign_keys: number;
  };
  ollama_url: string;
}

export interface TaskItem {
  id: number;
  workspace_id: number;
  title: string;
  notes: string;
  start_date: string;
  days: number;
  done: number;
  priority: string;
  color: string;
  created_at: string;
  updated_at: string;
}

export interface ReminderItem {
  id: number;
  workspace_id: number;
  title: string;
  due_at: string;
  done: number;
  notified: number;
  created_at: string;
}

export interface WorkflowNode {
  id: number;
  workspace_id: number;
  title: string;
  kind: string;
  x: number;
  y: number;
  notes: string;
  color: string;
  created_at: string;
}

export interface WorkflowEdge {
  id: number;
  workspace_id: number;
  source_id: number;
  target_id: number;
  label: string;
  created_at: string;
}

export type LedgerAccountType = 'asset' | 'liability' | 'equity' | 'income' | 'expense';
export type ReconcileStatus = 'uncleared' | 'cleared' | 'reconciled';

export interface LedgerAccount {
  id: number;
  workspace_id: number;
  code: string;
  name: string;
  account_type: LedgerAccountType;
  subtype: string;
  currency: string;
  opening_balance_cents: number;
  balance_cents: number;
  archived: number;
  created_at: string;
}

export interface LedgerSplitLine {
  id?: number;
  entry_id?: number;
  account_name: string;
  account_type?: LedgerAccountType;
  category: string;
  memo: string;
  signed_cents: number;
}

export interface LedgerEntry {
  id: number;
  workspace_id: number;
  entry_date: string;
  kind: 'income' | 'expense' | 'transfer';
  category: string;
  account: string;
  counter_account: string;
  description: string;
  amount_cents: number;
  currency: string;
  reverses_id: number | null;
  reversed_by_id: number | null;
  voided: number;
  template_key: string;
  payee?: string;
  tags?: string;
  reconcile_status?: ReconcileStatus;
  reconciled_at?: string;
  receipt_filename?: string;
  receipt_url?: string;
  is_split?: number;
  splits?: LedgerSplitLine[];
  running_balance_cents?: number;
  created_at: string;
}

export interface LedgerSummary {
  workspace_id: number;
  total_income_cents: number;
  total_expense_cents: number;
  net_cents: number;
  assets_cents?: number;
  liabilities_cents?: number;
  net_worth_cents?: number;
  account_balances_cents: Record<string, number>;
  category_totals_cents: Record<string, number>;
  entry_count: number;
  split_entry_count?: number;
}

export interface LedgerBudgetItem {
  id: number;
  workspace_id: number;
  month_ym: string;
  category: string;
  budget_cents: number;
  rollover: number;
  rollover_cents: number;
  effective_budget_cents: number;
  spent_cents: number;
  remaining_cents: number;
  percent_used: number;
  overspent: boolean;
  notes: string;
}

export interface LedgerBudgetProgress {
  workspace_id: number;
  month_ym: string;
  items: LedgerBudgetItem[];
  total_budget_cents: number;
  total_spent_cents: number;
  total_remaining_cents: number;
}

export interface IncomeStatementReport {
  workspace_id: number;
  date_from: string;
  date_to: string;
  revenue: Array<{ category: string; amount_cents: number }>;
  expenses: Array<{ category: string; amount_cents: number }>;
  total_income_cents: number;
  total_expense_cents: number;
  net_income_cents: number;
  savings_rate_pct: number;
  previous_period: {
    date_from: string;
    date_to: string;
    total_income_cents: number;
    total_expense_cents: number;
    net_income_cents: number;
    income_delta_cents: number;
    expense_delta_cents: number;
    net_delta_cents: number;
  } | null;
}

export interface BalanceSheetReport {
  workspace_id: number;
  as_of_date: string;
  assets: Array<{ account: string; balance_cents: number }>;
  liabilities: Array<{ account: string; balance_cents: number }>;
  equity: Array<{ account: string; balance_cents: number }>;
  total_assets_cents: number;
  total_liabilities_cents: number;
  total_equity_cents: number;
  net_worth_cents: number;
  balanced: boolean;
}

export interface CashFlowReport {
  workspace_id: number;
  date_from: string;
  date_to: string;
  opening_cash_cents: number;
  operating_inflows_cents: number;
  operating_outflows_cents: number;
  operating_net_cents: number;
  investing_net_cents: number;
  financing_net_cents: number;
  net_cash_change_cents: number;
  ending_cash_cents: number;
}

export interface TrialBalanceReport {
  workspace_id: number;
  as_of_date: string;
  rows: Array<{ account: string; account_type: string; debit_cents: number; credit_cents: number }>;
  total_debits_cents: number;
  total_credits_cents: number;
  balanced: boolean;
}

export interface MonthlyTrendsReport {
  workspace_id: number;
  months: number;
  points: Array<{
    month_ym: string;
    label: string;
    income_cents: number;
    expense_cents: number;
    net_cents: number;
    net_worth_cents: number;
  }>;
}

export interface LedgerRule {
  id: number;
  workspace_id: number;
  priority: number;
  name: string;
  match_field: 'description' | 'payee';
  match_type: 'contains' | 'starts_with' | 'regex';
  pattern: string;
  set_category: string;
  set_account: string;
  set_kind: string;
  set_tags: string;
  enabled: number;
}

export interface ImportPreviewRow {
  row_num: number;
  entry_date: string;
  description: string;
  payee: string;
  kind: 'income' | 'expense' | 'transfer';
  amount_cents: number;
  category: string;
  account: string;
  tags: string;
  matched_rule: string;
  import_hash: string;
  is_duplicate: boolean;
}

export interface ImportPreviewResult {
  filename: string;
  total_rows: number;
  new_rows: number;
  duplicate_rows: number;
  rows: ImportPreviewRow[];
}

export interface LedgerRecurringItem {
  id: number;
  workspace_id: number;
  title: string;
  kind: 'income' | 'expense' | 'transfer';
  amount_cents: number;
  category: string;
  account: string;
  counter_account: string;
  payee: string;
  frequency: 'weekly' | 'biweekly' | 'monthly' | 'quarterly' | 'yearly';
  next_due_date: string;
  auto_remind: number;
  active: number;
}

export interface CashFlowForecast {
  workspace_id: number;
  horizon_days: number;
  starting_cash_cents: number;
  day_30_cents: number;
  day_60_cents: number;
  day_90_cents: number;
  ending_cash_cents: number;
  lowest_cash_cents: number;
  events: Array<{ date: string; title: string; kind: string; delta_cents: number; category: string }>;
  points: Array<{ day: number; date: string; balance_cents: number }>;
}

export interface LedgerFxRate {
  id: number;
  workspace_id: number;
  from_currency: string;
  to_currency: string;
  rate_micros: number;
  rate: number;
  effective_date: string;
  notes: string;
}

export interface LedgerFxConsolidated {
  workspace_id: number;
  base_currency: string;
  total_income_base_cents: number;
  total_expense_base_cents: number;
  net_base_cents: number;
  by_currency: Record<string, { income_cents: number; expense_cents: number; converted_net_cents: number }>;
  unmapped_currencies: string[];
}

export interface LedgerClosedPeriod {
  id: number;
  workspace_id: number;
  period_ym: string;
  lock_through_date: string;
  notes: string;
  closed_at: string;
}

export interface UndoEntry {
  id: number;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  undone: number;
  created_at: string;
}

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
export type DictionaryLang = 'en' | 'hil' | 'tl' | 'es';
export type SlangEra = 'Boomer' | 'Gen X' | 'Millennial' | 'Gen Z';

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

export interface DictionaryEntry {
  id: number;
  word: string;
  lang: DictionaryLang;
  dialect: string;
  pos: string;
  definition: string;
  synonyms: string[];
  antonyms: string[];
  examples: string[];
  cross_links: Record<string, string>;
  era: string;
  era_years: string;
  register: string;
  plain_meaning: string;
  source: string;
}

export interface DictionarySearchResult {
  query: string;
  lang: string;
  era: string;
  slang_only: boolean;
  entries: DictionaryEntry[];
  count: number;
  used_ai: boolean;
}

export interface DictionaryLookupResult {
  query: string;
  exact: DictionaryEntry[];
  cross_matches: DictionaryEntry[];
  related: DictionaryEntry[];
  used_ai: boolean;
}

export interface DictionaryStats {
  total_entries: number;
  by_lang: Record<DictionaryLang, number>;
  by_era: Record<SlangEra, number>;
  slang_total: number;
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
}

export interface DocIndents {
  first_line_in: number;
  hanging_in: number;
  left_in: number;
  right_in: number;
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
  role?: string;
  // Image properties
  src_kind?: 'gallery' | 'media';
  filename?: string;
  fit?: 'contain' | 'cover';
  radius?: number;
  // Shape properties
  shape_kind?: ShapeKind;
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

export interface ChatMessage {
  id: number;
  session_id: string;
  mode: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  model: string;
  created_at: string;
}

export interface MemoryNote {
  id: number;
  title: string;
  content: string;
  tags: string;
  pinned: number;
  created_at: string;
  updated_at: string;
}

export interface MusicTrack {
  file: string;
  name: string;
  url: string;
  size_bytes: number;
}

export interface ChatStreamHandlers {
  onMeta?: (meta: { intent: string; session_id: string; mode: string }) => void;
  onToken?: (delta: string) => void;
  onTool?: (event: { tool: string; arguments: Record<string, unknown>; result: Record<string, unknown> }) => void;
  onDone?: (done: { content: string; intent: string; undo_ids: number[]; assistant_message_id: number }) => void;
  onError?: (message: string) => void;
}

interface PyWebViewApi {
  get_window_state?: () => Promise<WindowState>;
  set_close_to_tray?: (enabled: boolean) => Promise<{ ok: boolean; close_to_tray: boolean }>;
  minimize?: () => Promise<{ ok: boolean }>;
  hide_to_tray?: () => Promise<{ ok: boolean; hidden?: boolean }>;
  toggle_maximize?: () => Promise<{ ok: boolean; maximized: boolean }>;
  set_title?: (title: string) => Promise<{ ok: boolean }>;
  close?: () => Promise<{ ok: boolean }>;
  quit_app?: () => Promise<{ ok: boolean }>;
}

declare global {
  interface Window {
    pywebview?: {
      api?: PyWebViewApi;
    };
  }
}

export function isDesktopRuntime(): boolean {
  return typeof window !== 'undefined' && Boolean(window.pywebview?.api);
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {})
    },
    ...init
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(`HTTP ${res.status}: ${detail || res.statusText}`);
  }
  return (await res.json()) as T;
}

// ------------------------------------------------------------------
// Desktop Window Controls (safe no-op in Web mode)
// ------------------------------------------------------------------
export async function getWindowState(): Promise<WindowState> {
  if (window.pywebview?.api?.get_window_state) {
    return window.pywebview.api.get_window_state();
  }
  return { mode: 'web', frameless: false, maximized: false, title: document.title || 'Juno' };
}

export async function minimizeWindow(): Promise<void> {
  if (window.pywebview?.api?.minimize) {
    await window.pywebview.api.minimize();
  }
}

export async function toggleMaximizeWindow(): Promise<boolean> {
  if (window.pywebview?.api?.toggle_maximize) {
    const res = await window.pywebview.api.toggle_maximize();
    return Boolean(res?.maximized);
  }
  return false;
}

export async function setCloseToTray(enabled: boolean): Promise<void> {
  if (window.pywebview?.api?.set_close_to_tray) {
    await window.pywebview.api.set_close_to_tray(enabled);
  }
}

export async function hideToTray(): Promise<void> {
  window.__junoPauseAudio?.();
  if (window.pywebview?.api?.hide_to_tray) {
    await window.pywebview.api.hide_to_tray();
  }
}

export async function confirmExitDesktop(): Promise<void> {
  window.__junoShutdownAudio?.();
  if (window.pywebview?.api?.quit_app) {
    await window.pywebview.api.quit_app();
  }
}

let cachedShutdownToken = '';

export async function fetchSystemSessionToken(): Promise<string> {
  if (cachedShutdownToken) return cachedShutdownToken;
  const res = await apiFetch<{ shutdown_token: string; mode?: string }>('/api/system/session');
  cachedShutdownToken = String(res.shutdown_token || '');
  return cachedShutdownToken;
}

export async function requestSystemShutdown(): Promise<{ ok: boolean; mode?: string; message?: string }> {
  const token = await fetchSystemSessionToken();
  return apiFetch<{ ok: boolean; mode?: string; message?: string }>('/api/system/shutdown', {
    method: 'POST',
    headers: { 'X-Juno-Shutdown-Token': token },
    body: JSON.stringify({ confirm: true })
  });
}

export async function closeWindow(closeToTray = false): Promise<void> {
  if (closeToTray) {
    window.__junoPauseAudio?.();
  } else {
    window.__junoShutdownAudio?.();
  }
  if (window.pywebview?.api?.close) {
    await window.pywebview.api.close();
  }
}

// ------------------------------------------------------------------
// Health, Settings & Workspaces
// ------------------------------------------------------------------
export const getHealth = () => apiFetch<HealthInfo>('/api/health');

export const getOllamaModels = () =>
  apiFetch<{ online: boolean; models: string[]; base_url: string; error?: string }>('/api/ollama/models');

export const getSettings = () =>
  apiFetch<{ settings: Record<string, unknown>; valid_themes: string[] }>('/api/settings');

export const updateSetting = (key: string, value: unknown) =>
  apiFetch<{ setting: { key: string; value: unknown }; undo_id: number }>(`/api/settings/${encodeURIComponent(key)}`, {
    method: 'PUT',
    body: JSON.stringify({ value })
  });

export const listWorkspaces = () =>
  apiFetch<{ workspaces: Array<{ id: number; name: string; color: string; is_default: number }> }>('/api/workspaces');

export const createWorkspace = (name: string, color = '#0b72a8') =>
  apiFetch<{ workspace: { id: number; name: string; color: string } }>('/api/workspaces', {
    method: 'POST',
    body: JSON.stringify({ name, color })
  });

// ------------------------------------------------------------------
// Tasks, Reminders & Workflow
// ------------------------------------------------------------------
export const listTasks = (workspaceId?: number, includeDone = true) => {
  const params = new URLSearchParams({ include_done: String(includeDone) });
  if (workspaceId !== undefined) params.set('workspace_id', String(workspaceId));
  return apiFetch<{ tasks: TaskItem[] }>(`/api/tasks?${params}`);
};

export const createTask = (payload: {
  title: string;
  start_date?: string;
  days?: number;
  notes?: string;
  priority?: string;
  color?: string;
  workspace_id?: number;
}) =>
  apiFetch<{ task: TaskItem; undo_id: number }>('/api/tasks', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateTask = (id: number, payload: Partial<Omit<TaskItem, 'id' | 'created_at' | 'updated_at'>>) =>
  apiFetch<{ task: TaskItem; undo_id: number }>(`/api/tasks/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteTask = (id: number) =>
  apiFetch<{ deleted: boolean; id: number; undo_id: number }>(`/api/tasks/${id}`, { method: 'DELETE' });

export const listReminders = (workspaceId?: number, includeDone = true) => {
  const params = new URLSearchParams({ include_done: String(includeDone) });
  if (workspaceId !== undefined) params.set('workspace_id', String(workspaceId));
  return apiFetch<{ reminders: ReminderItem[] }>(`/api/reminders?${params}`);
};

export const createReminder = (payload: { title: string; due_at: string; workspace_id?: number }) =>
  apiFetch<{ reminder: ReminderItem; undo_id: number }>('/api/reminders', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateReminder = (id: number, payload: { title?: string; due_at?: string; done?: boolean }) =>
  apiFetch<{ reminder: ReminderItem; undo_id: number }>(`/api/reminders/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteReminder = (id: number) =>
  apiFetch<{ deleted: boolean; id: number; undo_id: number }>(`/api/reminders/${id}`, { method: 'DELETE' });

export const getWorkflow = (workspaceId = 1) =>
  apiFetch<{ nodes: WorkflowNode[]; edges: WorkflowEdge[] }>(`/api/workflow?workspace_id=${workspaceId}`);

export const createWorkflowNode = (payload: {
  title: string;
  kind?: string;
  x?: number;
  y?: number;
  notes?: string;
  color?: string;
  workspace_id?: number;
}) =>
  apiFetch<{ node: WorkflowNode; undo_id: number }>('/api/workflow/nodes', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateWorkflowNode = (id: number, payload: Partial<Omit<WorkflowNode, 'id' | 'workspace_id' | 'created_at'>>) =>
  apiFetch<{ node: WorkflowNode }>(`/api/workflow/nodes/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

// ------------------------------------------------------------------
// Reversible Ledger & 1-Click Undo
// ------------------------------------------------------------------
export const getLedgerTemplates = () =>
  apiFetch<{ templates: Record<string, { label: string; kind: string; category: string; account: string; counter_account: string }> }>(
    '/api/ledger/templates'
  );

export const listLedgerEntries = (workspaceId = 1, includeReversed = true) =>
  apiFetch<{ entries: LedgerEntry[] }>(
    `/api/ledger/entries?workspace_id=${workspaceId}&include_reversed=${includeReversed}`
  );

export const getLedgerSummary = (workspaceId = 1) =>
  apiFetch<{ summary: LedgerSummary }>(`/api/ledger/summary?workspace_id=${workspaceId}`);

export const recordLedgerEntry = (payload: {
  kind: 'income' | 'expense' | 'transfer';
  amount_cents: number;
  description: string;
  category?: string;
  account?: string;
  counter_account?: string;
  entry_date?: string;
  currency?: string;
  workspace_id?: number;
  template_key?: string;
  payee?: string;
  tags?: string;
}) =>
  apiFetch<{ entry: LedgerEntry; undo_id: number | null }>('/api/ledger/entries', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const listLedgerAccounts = (workspaceId = 1, includeArchived = false) =>
  apiFetch<{ accounts: LedgerAccount[] }>(
    `/api/ledger/accounts?workspace_id=${workspaceId}&include_archived=${includeArchived}`
  );

export const createLedgerAccount = (payload: {
  name: string;
  account_type: LedgerAccountType;
  code?: string;
  subtype?: string;
  currency?: string;
  opening_balance_cents?: number;
  workspace_id?: number;
}) =>
  apiFetch<{ account: LedgerAccount }>('/api/ledger/accounts', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateLedgerAccount = (
  id: number,
  payload: {
    name?: string;
    code?: string;
    subtype?: string;
    opening_balance_cents?: number;
    archived?: boolean;
  }
) =>
  apiFetch<{ account: LedgerAccount }>(`/api/ledger/accounts/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const queryLedgerEntries = (params: {
  workspace_id?: number;
  q?: string;
  date_from?: string;
  date_to?: string;
  account?: string;
  category?: string;
  kind?: string;
  reconcile_status?: string;
  tag?: string;
  include_reversed?: boolean;
  sort_by?: string;
  sort_dir?: 'asc' | 'desc';
}) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v) !== '') qs.set(k, String(v));
  });
  return apiFetch<{ entries: LedgerEntry[]; count: number }>(`/api/ledger/entries/query?${qs}`);
};

export const recordLedgerSplitEntry = (payload: {
  description: string;
  splits: LedgerSplitLine[];
  entry_date?: string;
  currency?: string;
  workspace_id?: number;
  payee?: string;
  tags?: string;
  kind?: 'income' | 'expense' | 'transfer';
}) =>
  apiFetch<{ entry: LedgerEntry; undo_id: number | null }>('/api/ledger/entries/split', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const setLedgerReconcileStatus = (id: number, status: ReconcileStatus) =>
  apiFetch<{ entry: LedgerEntry }>(`/api/ledger/entries/${id}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status })
  });

export const reconcileLedgerAccount = (payload: {
  workspace_id?: number;
  account_name: string;
  statement_date: string;
  statement_balance_cents: number;
  entry_ids?: number[];
}) =>
  apiFetch<{ reconciliation: Record<string, unknown> }>('/api/ledger/reconcile', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const getLedgerBudgets = (workspaceId = 1, monthYm?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (monthYm) qs.set('month_ym', monthYm);
  return apiFetch<LedgerBudgetProgress>(`/api/ledger/budgets?${qs}`);
};

export const upsertLedgerBudget = (payload: {
  workspace_id?: number;
  month_ym: string;
  category: string;
  budget_cents: number;
  rollover?: boolean;
  notes?: string;
}) =>
  apiFetch<{ budget: Record<string, unknown> }>('/api/ledger/budgets', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteLedgerBudget = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/ledger/budgets/${id}`, { method: 'DELETE' });

export async function attachLedgerReceipt(entryId: number, file: File): Promise<{ entry: LedgerEntry }> {
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch(`/api/ledger/entries/${entryId}/receipt`, { method: 'POST', body: form });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { entry: LedgerEntry };
}

export const removeLedgerReceipt = (entryId: number) =>
  apiFetch<{ entry: LedgerEntry }>(`/api/ledger/entries/${entryId}/receipt`, { method: 'DELETE' });

export const reverseLedgerEntry = (id: number, reason = '') =>
  apiFetch<{ reversal: LedgerEntry; undo_id: number | null }>(`/api/ledger/entries/${id}/reverse`, {
    method: 'POST',
    body: JSON.stringify({ reason })
  });

// Phase 9: Financial Statements, Rules, Deduplicated Import, Recurring & Live-Formula Excel
export const getIncomeStatement = (workspaceId = 1, dateFrom?: string, dateTo?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (dateFrom) qs.set('date_from', dateFrom);
  if (dateTo) qs.set('date_to', dateTo);
  return apiFetch<IncomeStatementReport>(`/api/ledger/reports/income-statement?${qs}`);
};

export const getBalanceSheet = (workspaceId = 1, asOfDate?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (asOfDate) qs.set('as_of_date', asOfDate);
  return apiFetch<BalanceSheetReport>(`/api/ledger/reports/balance-sheet?${qs}`);
};

export const getCashFlowStatement = (workspaceId = 1, dateFrom?: string, dateTo?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (dateFrom) qs.set('date_from', dateFrom);
  if (dateTo) qs.set('date_to', dateTo);
  return apiFetch<CashFlowReport>(`/api/ledger/reports/cash-flow?${qs}`);
};

export const getTrialBalance = (workspaceId = 1, asOfDate?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (asOfDate) qs.set('as_of_date', asOfDate);
  return apiFetch<TrialBalanceReport>(`/api/ledger/reports/trial-balance?${qs}`);
};

export const getMonthlyTrends = (workspaceId = 1, months = 6) =>
  apiFetch<MonthlyTrendsReport>(`/api/ledger/reports/trends?workspace_id=${workspaceId}&months=${months}`);

export const listLedgerRules = (workspaceId = 1) =>
  apiFetch<{ rules: LedgerRule[] }>(`/api/ledger/rules?workspace_id=${workspaceId}`);

export const createLedgerRule = (payload: {
  workspace_id?: number;
  name: string;
  pattern: string;
  match_field?: 'description' | 'payee';
  match_type?: 'contains' | 'starts_with' | 'regex';
  set_category?: string;
  set_account?: string;
  set_kind?: string;
  set_tags?: string;
  priority?: number;
}) =>
  apiFetch<{ rule: LedgerRule }>('/api/ledger/rules', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteLedgerRule = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/ledger/rules/${id}`, { method: 'DELETE' });

export async function previewLedgerImport(
  file: File,
  workspaceId = 1,
  defaultAccount = 'Bank'
): Promise<ImportPreviewResult> {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('workspace_id', String(workspaceId));
  form.append('default_account', defaultAccount);
  const res = await fetch('/api/ledger/import/preview', { method: 'POST', body: form });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as ImportPreviewResult;
}

export const commitLedgerImport = (payload: {
  workspace_id?: number;
  source_filename: string;
  rows: ImportPreviewRow[];
}) =>
  apiFetch<{ imported_count: number; skipped_duplicates: number; entries: LedgerEntry[] }>(
    '/api/ledger/import/commit',
    {
      method: 'POST',
      body: JSON.stringify(payload)
    }
  );

export const listLedgerRecurring = (workspaceId = 1) =>
  apiFetch<{ items: LedgerRecurringItem[] }>(`/api/ledger/recurring?workspace_id=${workspaceId}`);

export const createLedgerRecurring = (payload: {
  workspace_id?: number;
  title: string;
  kind?: 'income' | 'expense' | 'transfer';
  amount_cents: number;
  category?: string;
  account?: string;
  payee?: string;
  frequency?: 'weekly' | 'biweekly' | 'monthly' | 'quarterly' | 'yearly';
  next_due_date?: string;
  auto_remind?: boolean;
}) =>
  apiFetch<{ item: LedgerRecurringItem }>('/api/ledger/recurring', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteLedgerRecurring = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/ledger/recurring/${id}`, { method: 'DELETE' });

export const postDueLedgerRecurring = (workspaceId = 1, asOfDate?: string) =>
  apiFetch<{ posted_count: number; entries: LedgerEntry[] }>('/api/ledger/recurring/post-due', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, as_of_date: asOfDate })
  });

export const getLedgerForecast = (
  workspaceId = 1,
  days = 90,
  monthlyIncomeDeltaCents = 0,
  monthlyExpenseDeltaCents = 0
) => {
  const qs = new URLSearchParams({
    workspace_id: String(workspaceId),
    days: String(days),
    monthly_income_delta_cents: String(monthlyIncomeDeltaCents),
    monthly_expense_delta_cents: String(monthlyExpenseDeltaCents)
  });
  return apiFetch<CashFlowForecast>(`/api/ledger/forecast?${qs}`);
};

export const getLedgerExportXlsxUrl = (workspaceId = 1) =>
  `/api/ledger/export/xlsx?workspace_id=${workspaceId}`;

export const getLedgerExportCsvUrl = (workspaceId = 1) =>
  `/api/ledger/export/csv?workspace_id=${workspaceId}`;

// Phase 10: Offline Multi-Currency FX, Fiscal Period Close & Cross-Suite Publishing
export const listLedgerFxRates = (workspaceId = 1) =>
  apiFetch<{ rates: LedgerFxRate[] }>(`/api/ledger/fx?workspace_id=${workspaceId}`);

export const upsertLedgerFxRate = (payload: {
  workspace_id?: number;
  from_currency: string;
  to_currency: string;
  rate: number;
  effective_date?: string;
  notes?: string;
}) =>
  apiFetch<{ rate: LedgerFxRate }>('/api/ledger/fx', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const deleteLedgerFxRate = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/ledger/fx/${id}`, { method: 'DELETE' });

export const getLedgerFxConsolidated = (workspaceId = 1, baseCurrency?: string) => {
  const qs = new URLSearchParams({ workspace_id: String(workspaceId) });
  if (baseCurrency) qs.set('base_currency', baseCurrency);
  return apiFetch<LedgerFxConsolidated>(`/api/ledger/fx/consolidated?${qs}`);
};

export const listLedgerClosedPeriods = (workspaceId = 1) =>
  apiFetch<{ periods: LedgerClosedPeriod[]; latest_lock_date: string | null }>(
    `/api/ledger/periods?workspace_id=${workspaceId}`
  );

export const closeLedgerPeriod = (payload: { workspace_id?: number; period_ym: string; notes?: string }) =>
  apiFetch<{ period: LedgerClosedPeriod }>('/api/ledger/periods/close', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const reopenLedgerPeriod = (periodYm: string, workspaceId = 1) =>
  apiFetch<{ reopened: boolean; period_ym: string }>(
    `/api/ledger/periods/${encodeURIComponent(periodYm)}?workspace_id=${workspaceId}`,
    { method: 'DELETE' }
  );

export const publishLedgerToWord = (workspaceId = 1, dateFrom?: string, dateTo?: string) =>
  apiFetch<{ document: WordDocument }>('/api/ledger/publish/word', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, date_from: dateFrom, date_to: dateTo })
  });

export const publishLedgerToSlides = (workspaceId = 1, dateFrom?: string, dateTo?: string) =>
  apiFetch<{ deck: SlideDeck }>('/api/ledger/publish/slides', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, date_from: dateFrom, date_to: dateTo })
  });

export const listUndoEntries = (limit = 20) => apiFetch<{ entries: UndoEntry[] }>(`/api/undo?limit=${limit}`);

export const undoLastAction = () => apiFetch<{ result: Record<string, unknown> }>('/api/undo/last', { method: 'POST' });

export const undoActionById = (id: number) =>
  apiFetch<{ result: Record<string, unknown> }>(`/api/undo/${id}`, { method: 'POST' });

// ------------------------------------------------------------------
// Dedicated 0-AI 6-Language Offline Translator & US/UK Grammar Engine
// ------------------------------------------------------------------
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

export const checkGrammar = (
  text: string,
  dialect: DialectCode = 'en-US',
  register: GrammarRegister = 'formal'
) =>
  apiFetch<GrammarCheckResult>('/api/grammar/check', {
    method: 'POST',
    body: JSON.stringify({ text, dialect, register })
  });

// Phase 5: Full Offline Dictionary & Generational Slang (`data/dictionary.db`, FTS5)
export const getDictionaryStats = () => apiFetch<DictionaryStats>('/api/dictionary/stats');

export const searchDictionary = (params: {
  q?: string;
  lang?: string;
  era?: string;
  slang_only?: boolean;
  limit?: number;
} = {}) => {
  const qs = new URLSearchParams();
  if (params.q) qs.set('q', params.q);
  if (params.lang && params.lang !== 'all') qs.set('lang', params.lang);
  if (params.era && params.era !== 'all') qs.set('era', params.era);
  if (params.slang_only) qs.set('slang_only', 'true');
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
  definition: string;
  lang?: DictionaryLang;
  dialect?: string;
  pos?: string;
  synonyms?: string[];
  antonyms?: string[];
  examples?: string[];
  cross_links?: Record<string, string>;
  era?: string;
  register?: string;
  plain_meaning?: string;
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

// ------------------------------------------------------------------
// Juno Word Pro (`documents`, templates, versions, media, `.docx`/`.md`/`.html` I/O)
// ------------------------------------------------------------------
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

export function getDocumentExportUrl(id: number, format: DocExportFormat = 'docx'): string {
  return `/api/documents/${id}/export?format=${encodeURIComponent(format)}`;
}

// ------------------------------------------------------------------
// Juno Slides Pro (`decks`, themes, freeform elements, `.pptx` export & import)
// ------------------------------------------------------------------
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

// ------------------------------------------------------------------
// Phase 8: Juno Study & Flashcards (100% Offline SM-2)
// ------------------------------------------------------------------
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

// ------------------------------------------------------------------
// Phase 9: Juno Piano & Pocket Orchestra (100% Offline Sheet & WAV)
// ------------------------------------------------------------------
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

// ------------------------------------------------------------------
// Versh-Style Songwriting Mode under Juno Word (`/api/songs`)
// ------------------------------------------------------------------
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

// ------------------------------------------------------------------
// Editable Local Memory & Local Background Music Library
// ------------------------------------------------------------------
export const listMemoryNotes = (q = '') => {
  const qs = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : '';
  return apiFetch<{ notes: MemoryNote[] }>(`/api/memory${qs}`);
};

export const createMemoryNote = (payload: { title: string; content: string; tags?: string; pinned?: boolean }) =>
  apiFetch<{ note: MemoryNote }>('/api/memory', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateMemoryNote = (
  id: number,
  payload: { title?: string; content?: string; tags?: string; pinned?: boolean }
) =>
  apiFetch<{ note: MemoryNote }>(`/api/memory/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteMemoryNote = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/memory/${id}`, { method: 'DELETE' });

export const listMusicTracks = () =>
  apiFetch<{ tracks: MusicTrack[]; count: number; music_dir: string }>('/api/music');

// ------------------------------------------------------------------
// Local CPU Voice (`faster-whisper` int8, 0 GB VRAM) & Reminder Alerts
// ------------------------------------------------------------------
export const getVoiceStatus = () => apiFetch<VoiceStatus>('/api/voice/status');

export async function transcribeVoice(audioBlob: Blob, language?: string): Promise<VoiceTranscriptionResult> {
  const form = new FormData();
  form.append('audio', audioBlob, 'clip.wav');
  if (language) form.append('language', language);
  const res = await fetch('/api/voice/transcribe', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as VoiceTranscriptionResult;
}

export const getReminderNotifications = () =>
  apiFetch<{ notifications: ReminderNotificationEvent[] }>('/api/reminders/notifications');

// ------------------------------------------------------------------
// 3D Fabric Swiss Art Gallery (`/api/gallery` + `/gallery/{filename}`)
// ------------------------------------------------------------------
export const getGallery = (room?: GalleryRoom) => {
  const qs = room ? `?room=${encodeURIComponent(room)}` : '';
  return apiFetch<{ items: GalleryItem[]; settings: GallerySettings; gallery_dir: string }>(`/api/gallery${qs}`);
};

export async function uploadGalleryArtwork(
  file: File | Blob,
  meta: { title?: string; year?: string; room?: GalleryRoom; filename?: string }
): Promise<{ item: GalleryItem }> {
  const form = new FormData();
  const fname = meta.filename ?? (file instanceof File ? file.name : 'artwork.png');
  form.append('file', file, fname);
  if (meta.title !== undefined) form.append('title', meta.title);
  if (meta.year !== undefined) form.append('year', meta.year);
  form.append('room', meta.room ?? '01');

  const res = await fetch('/api/gallery', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { item: GalleryItem };
}

export const updateGalleryArtwork = (
  id: number,
  payload: { title?: string; year?: string; room?: GalleryRoom }
) =>
  apiFetch<{ item: GalleryItem }>(`/api/gallery/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteGalleryArtwork = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/gallery/${id}`, { method: 'DELETE' });

export const updateGallerySettings = (patch: Partial<GallerySettings>) =>
  apiFetch<{ settings: GallerySettings }>('/api/gallery/settings', {
    method: 'PATCH',
    body: JSON.stringify(patch)
  });

export const resetGallerySettings = () =>
  apiFetch<{ settings: GallerySettings }>('/api/gallery/settings', {
    method: 'PATCH',
    body: JSON.stringify({ reset: true })
  });

// ------------------------------------------------------------------
// Chat History, Daily Brief & SSE Streaming
// ------------------------------------------------------------------
export const listChats = (sessionId = 'default', limit = 50) =>
  apiFetch<{ messages: ChatMessage[] }>(`/api/chats?session_id=${encodeURIComponent(sessionId)}&limit=${limit}`);

export const searchChats = (q: string) =>
  apiFetch<{ results: ChatMessage[] }>(`/api/chats/search?q=${encodeURIComponent(q)}`);

export const getDailyBrief = (workspaceId = 1) =>
  apiFetch<{
    workspace_id: number;
    open_tasks_count: number;
    open_tasks: TaskItem[];
    open_reminders_count: number;
    open_reminders: ReminderItem[];
    ledger: LedgerSummary & { currency: string };
  }>(`/api/daily-brief?workspace_id=${workspaceId}`);

export async function streamChat(
  payload: { message: string; session_id?: string; mode?: ChatMode; model?: string },
  handlers: ChatStreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
  let gotTerminal = false;
  try {
    const res = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal
    });
    if (!res.ok || !res.body) {
      const errText = await res.text().catch(() => res.statusText);
      gotTerminal = true;
      handlers.onError?.(errText || `HTTP ${res.status}`);
      return;
    }

    reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    const dispatchBlock = (block: string) => {
      let eventName = 'message';
      const dataLines: string[] = [];
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (!dataLines.length) return;
      const raw = dataLines.join('\n');
      try {
        const parsed = JSON.parse(raw);
        if (eventName === 'meta') handlers.onMeta?.(parsed);
        else if (eventName === 'token') handlers.onToken?.(String(parsed.delta ?? ''));
        else if (eventName === 'tool') handlers.onTool?.(parsed);
        else if (eventName === 'done') {
          gotTerminal = true;
          handlers.onDone?.(parsed);
        } else if (eventName === 'error') {
          gotTerminal = true;
          handlers.onError?.(String(parsed.message || 'Unknown stream error'));
        }
      } catch {
        // Ignore malformed partial frames
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
      let sepIndex = buffer.indexOf('\n\n');
      while (sepIndex !== -1) {
        const block = buffer.slice(0, sepIndex).trim();
        buffer = buffer.slice(sepIndex + 2);
        if (block) dispatchBlock(block);
        sepIndex = buffer.indexOf('\n\n');
      }
    }
    buffer += decoder.decode().replace(/\r\n/g, '\n');
    if (buffer.trim()) {
      dispatchBlock(buffer.trim());
    }
    if (!gotTerminal && !signal?.aborted) {
      handlers.onError?.('Stream ended before completion.');
    }
  } catch (err) {
    if (signal?.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
      return;
    }
    if (!gotTerminal) {
      handlers.onError?.(err instanceof Error ? err.message || err.name : String(err));
    }
  } finally {
    try {
      reader?.releaseLock();
    } catch {
      // Ignore already-released reader
    }
  }
}

import { apiFetch } from './http';

import type { WordDocument } from './documents';

import type { SlideDeck } from './decks';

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

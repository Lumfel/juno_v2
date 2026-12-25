<script lang="ts">
  import { onMount } from 'svelte';
  import { isSafeLocalAssetUrl } from '../lib/sanitizeHtml';
  import {
    attachLedgerReceipt,
    closeLedgerPeriod,
    commitLedgerImport,
    createLedgerAccount,
    createLedgerRecurring,
    createLedgerRule,
    deleteLedgerBudget,
    deleteLedgerFxRate,
    deleteLedgerRecurring,
    deleteLedgerRule,
    getBalanceSheet,
    getCashFlowStatement,
    getIncomeStatement,
    getLedgerBudgets,
    getLedgerExportCsvUrl,
    getLedgerExportXlsxUrl,
    getLedgerForecast,
    getLedgerFxConsolidated,
    getLedgerSummary,
    getMonthlyTrends,
    getTrialBalance,
    listLedgerAccounts,
    listLedgerClosedPeriods,
    listLedgerFxRates,
    listLedgerRecurring,
    listLedgerRules,
    postDueLedgerRecurring,
    previewLedgerImport,
    publishLedgerToSlides,
    publishLedgerToWord,
    queryLedgerEntries,
    reconcileLedgerAccount,
    recordLedgerEntry,
    recordLedgerSplitEntry,
    removeLedgerReceipt,
    reopenLedgerPeriod,
    reverseLedgerEntry,
    setLedgerReconcileStatus,
    upsertLedgerBudget,
    upsertLedgerFxRate,
    type BalanceSheetReport,
    type CashFlowForecast,
    type CashFlowReport,
    type ImportPreviewResult,
    type IncomeStatementReport,
    type LedgerAccount,
    type LedgerAccountType,
    type LedgerBudgetProgress,
    type LedgerClosedPeriod,
    type LedgerEntry,
    type LedgerFxConsolidated,
    type LedgerFxRate,
    type LedgerRecurringItem,
    type LedgerRule,
    type LedgerSummary,
    type MonthlyTrendsReport,
    type ReconcileStatus,
    type TrialBalanceReport
  } from '../lib/bridge';

  interface Props {
    workspaceId: number;
    refreshSignal?: number;
    onNotify: (msg: string, undoId?: number) => void;
  }

  let { workspaceId, refreshSignal = 0, onNotify }: Props = $props();

  // Primary minimalist navigation (4 calm views)
  type ViewTab = 'activity' | 'budgets' | 'reports' | 'plan';
  type ReportKind = 'pnl' | 'balance_sheet' | 'cash_flow' | 'trial_balance';
  type ToolModal = null | 'add' | 'accounts' | 'reconcile' | 'import' | 'rules' | 'fx' | 'periods';

  let activeTab = $state<ViewTab>('activity');
  let reportKind = $state<ReportKind>('pnl');
  let openModal = $state<ToolModal>(null);
  let showToolsMenu = $state(false);
  let showFilters = $state(false);
  let showBudgetForm = $state(false);
  let showRecurringForm = $state(false);
  let showWhatIf = $state(false);
  let showMoreEntryFields = $state(false);
  let entryMode = $state<'simple' | 'split'>('simple');

  // Core data
  let accounts = $state<LedgerAccount[]>([]);
  let entries = $state<LedgerEntry[]>([]);
  let summary = $state<LedgerSummary | null>(null);
  let selectedEntry = $state<LedgerEntry | null>(null);

  // Activity subtle filters
  let filterQ = $state('');
  let filterAccount = $state('');
  let filterKind = $state('');
  let filterStatus = $state('');

  // Quick Entry form
  let sKind = $state<'expense' | 'income' | 'transfer'>('expense');
  let sAmount = $state('');
  let sDesc = $state('');
  let sCategory = $state('General');
  let sAccount = $state('Cash');
  let sCounterAccount = $state('Bank');
  let sDate = $state(new Date().toISOString().slice(0, 10));
  let sPayee = $state('');
  let sTags = $state('');
  let sCurrency = $state('');

  // Split Entry lines
  let spDesc = $state('');
  let spDate = $state(new Date().toISOString().slice(0, 10));
  let spKind = $state<'expense' | 'income' | 'transfer'>('expense');
  let spLines = $state<Array<{ account_name: string; category: string; amount: string }>>([
    { account_name: 'Bank', category: 'Bank', amount: '-500.00' },
    { account_name: 'Expense:Groceries', category: 'Food & Groceries', amount: '350.00' },
    { account_name: 'Expense:Dining', category: 'Dining', amount: '150.00' }
  ]);

  // Budgets
  let budgetMonth = $state(new Date().toISOString().slice(0, 7));
  let budgetProgress = $state<LedgerBudgetProgress | null>(null);
  let newBudgetCat = $state('Food & Groceries');
  let newBudgetAmt = $state('5000');
  let newBudgetRollover = $state(true);

  // Reports (Phase 9)
  let pnlReport = $state<IncomeStatementReport | null>(null);
  let bsReport = $state<BalanceSheetReport | null>(null);
  let cfReport = $state<CashFlowReport | null>(null);
  let tbReport = $state<TrialBalanceReport | null>(null);
  let trendsReport = $state<MonthlyTrendsReport | null>(null);

  // Plan: Recurring & Forecast (Phase 9)
  let recurringItems = $state<LedgerRecurringItem[]>([]);
  let forecast = $state<CashFlowForecast | null>(null);
  let whatIfIncomeDelta = $state(0);
  let whatIfExpenseDelta = $state(0);
  let recTitle = $state('');
  let recKind = $state<'expense' | 'income'>('expense');
  let recAmount = $state('');
  let recCategory = $state('Housing');
  let recAccount = $state('Bank');
  let recFreq = $state<'weekly' | 'biweekly' | 'monthly' | 'quarterly' | 'yearly'>('monthly');
  let recDueDate = $state(new Date().toISOString().slice(0, 10));
  let recAutoRemind = $state(true);

  // Tools Drawers: Accounts, Reconcile, Import, Rules
  let newAcctName = $state('');
  let newAcctType = $state<LedgerAccountType>('asset');
  let newAcctOpening = $state('0.00');

  let reconAccount = $state('Bank');
  let reconDate = $state(new Date().toISOString().slice(0, 10));
  let reconStatement = $state('0.00');

  let rules = $state<LedgerRule[]>([]);
  let ruleName = $state('');
  let rulePattern = $state('');
  let ruleCategory = $state('Dining');

  let importPreview = $state<ImportPreviewResult | null>(null);
  let importAccount = $state('Bank');
  let importFileInput = $state<HTMLInputElement | null>(null);
  let receiptFileInput = $state<HTMLInputElement | null>(null);

  // Phase 10: Offline FX & Period Close
  let fxRates = $state<LedgerFxRate[]>([]);
  let fxConsolidated = $state<LedgerFxConsolidated | null>(null);
  let fxFrom = $state('USD');
  let fxTo = $state('PHP');
  let fxVal = $state('56.50');

  let closedPeriods = $state<LedgerClosedPeriod[]>([]);
  let closePeriodYm = $state(new Date().toISOString().slice(0, 7));
  let closePeriodNotes = $state('');

  const fmt = (cents: number | undefined) => {
    const val = (cents ?? 0) / 100;
    return val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  const shortDate = (iso: string) => {
    if (!iso || iso.length < 10) return iso;
    const d = new Date(`${iso.slice(0, 10)}T00:00:00`);
    return Number.isNaN(d.getTime())
      ? iso
      : d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  };

  const assetAccounts = $derived(accounts.filter((a) => a.account_type === 'asset'));
  const liabilityAccounts = $derived(accounts.filter((a) => a.account_type === 'liability'));

  const splitSumCents = $derived(
    spLines.reduce((acc, ln) => {
      const n = Number(ln.amount);
      return acc + (Number.isFinite(n) ? Math.round(n * 100) : 0);
    }, 0)
  );

  const reconClearedCents = $derived.by(() => {
    const acct = accounts.find((a) => a.name === reconAccount);
    let bal = acct?.opening_balance_cents ?? 0;
    for (const e of entries) {
      if (e.entry_date > reconDate) continue;
      if (e.reconcile_status !== 'cleared' && e.reconcile_status !== 'reconciled') continue;
      if (e.is_split && e.splits) {
        for (const sp of e.splits) {
          if (sp.account_name === reconAccount) bal += sp.signed_cents;
        }
      } else if (e.kind === 'income' && e.account === reconAccount) {
        bal += e.amount_cents;
      } else if (e.kind === 'expense' && e.account === reconAccount) {
        bal -= e.amount_cents;
      } else if (e.kind === 'transfer') {
        if (e.account === reconAccount) bal += e.amount_cents;
        if (e.counter_account === reconAccount) bal -= e.amount_cents;
      }
    }
    return bal;
  });

  const reconDiscrepancyCents = $derived(
    Math.round((Number(reconStatement) || 0) * 100) - reconClearedCents
  );

  // ------------------------------------------------------------------
  // Data Loaders
  // ------------------------------------------------------------------
  async function loadCore() {
    try {
      const [acctRes, sumRes, entRes] = await Promise.all([
        listLedgerAccounts(workspaceId),
        getLedgerSummary(workspaceId),
        queryLedgerEntries({
          workspace_id: workspaceId,
          q: filterQ,
          account: filterAccount,
          kind: filterKind,
          reconcile_status: filterStatus,
          sort_by: 'entry_date',
          sort_dir: 'desc'
        })
      ]);
      accounts = acctRes.accounts;
      summary = sumRes.summary;
      entries = entRes.entries;
      if (selectedEntry) {
        selectedEntry = entries.find((e) => e.id === selectedEntry?.id) ?? null;
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load ledger.');
    }
  }

  async function loadBudgets() {
    try {
      budgetProgress = await getLedgerBudgets(workspaceId, budgetMonth);
    } catch {
      budgetProgress = null;
    }
  }

  async function loadReports() {
    try {
      const [pnl, bs, cf, tb, tr] = await Promise.all([
        getIncomeStatement(workspaceId),
        getBalanceSheet(workspaceId),
        getCashFlowStatement(workspaceId),
        getTrialBalance(workspaceId),
        getMonthlyTrends(workspaceId, 6)
      ]);
      pnlReport = pnl;
      bsReport = bs;
      cfReport = cf;
      tbReport = tb;
      trendsReport = tr;
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load financial statements.');
    }
  }

  async function loadPlan() {
    try {
      const [recRes, fcRes] = await Promise.all([
        listLedgerRecurring(workspaceId),
        getLedgerForecast(
          workspaceId,
          90,
          Math.round(whatIfIncomeDelta * 100),
          Math.round(whatIfExpenseDelta * 100)
        )
      ]);
      recurringItems = recRes.items;
      forecast = fcRes;
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load forecast.');
    }
  }

  async function loadRules() {
    try {
      const res = await listLedgerRules(workspaceId);
      rules = res.rules;
    } catch {
      rules = [];
    }
  }

  async function loadFx() {
    try {
      const [rRes, cRes] = await Promise.all([
        listLedgerFxRates(workspaceId),
        getLedgerFxConsolidated(workspaceId)
      ]);
      fxRates = rRes.rates;
      fxConsolidated = cRes;
    } catch {
      fxRates = [];
    }
  }

  async function loadClosedPeriods() {
    try {
      const res = await listLedgerClosedPeriods(workspaceId);
      closedPeriods = res.periods;
    } catch {
      closedPeriods = [];
    }
  }

  async function handleAddFxRate() {
    const r = Number(fxVal);
    if (!fxFrom.trim() || !fxTo.trim() || !Number.isFinite(r) || r <= 0) return;
    try {
      await upsertLedgerFxRate({
        workspace_id: workspaceId,
        from_currency: fxFrom.trim().toUpperCase(),
        to_currency: fxTo.trim().toUpperCase(),
        rate: r
      });
      await loadFx();
      onNotify(`Saved FX rate ${fxFrom.toUpperCase()} → ${fxTo.toUpperCase()}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save FX rate.');
    }
  }

  async function handleClosePeriod() {
    if (!/^\d{4}-\d{2}$/.test(closePeriodYm.trim())) {
      onNotify('Enter period as YYYY-MM.');
      return;
    }
    try {
      const res = await closeLedgerPeriod({
        workspace_id: workspaceId,
        period_ym: closePeriodYm.trim(),
        notes: closePeriodNotes.trim()
      });
      closePeriodNotes = '';
      await loadClosedPeriods();
      onNotify(`Closed fiscal period ${res.period.period_ym} through ${res.period.lock_through_date}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not close period.');
    }
  }

  async function handlePublishWord() {
    try {
      const res = await publishLedgerToWord(workspaceId);
      onNotify(`Published "${res.document.title}" to Juno Word.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not publish to Juno Word.');
    }
  }

  async function handlePublishSlides() {
    try {
      const res = await publishLedgerToSlides(workspaceId);
      onNotify(`Published "${res.deck.title}" (${res.deck.slide_count} slides) to Juno Slides.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not publish to Juno Slides.');
    }
  }

  async function refreshActiveView() {
    await loadCore();
    if (activeTab === 'budgets') await loadBudgets();
    if (activeTab === 'reports') await loadReports();
    if (activeTab === 'plan') await loadPlan();
  }

  function shiftMonth(delta: number) {
    const [y, m] = budgetMonth.split('-').map(Number);
    const total = y * 12 + (m - 1) + delta;
    const ny = Math.floor(total / 12);
    const nm = (total % 12) + 1;
    budgetMonth = `${ny}-${String(nm).padStart(2, '0')}`;
    void loadBudgets();
  }

  // ------------------------------------------------------------------
  // Actions
  // ------------------------------------------------------------------
  async function handleRecordSubmit() {
    if (entryMode === 'simple') {
      const amt = Number(sAmount);
      if (!Number.isFinite(amt) || amt <= 0 || !sDesc.trim()) {
        onNotify('Enter an amount and short description.');
        return;
      }
      try {
        const res = await recordLedgerEntry({
          workspace_id: workspaceId,
          kind: sKind,
          amount_cents: Math.round(amt * 100),
          description: sDesc.trim(),
          category: sCategory.trim() || 'General',
          account: sAccount,
          counter_account: sKind === 'transfer' ? sCounterAccount : '',
          entry_date: sDate,
          currency: sCurrency.trim() ? sCurrency.trim().toUpperCase() : undefined,
          payee: sPayee.trim(),
          tags: sTags.trim()
        });
        sAmount = '';
        sDesc = '';
        sPayee = '';
        sTags = '';
        sCurrency = '';
        openModal = null;
        await refreshActiveView();
        onNotify(`Recorded "${res.entry.description}".`, res.undo_id ?? undefined);
      } catch (err) {
        onNotify(err instanceof Error ? err.message : 'Could not record entry.');
      }
      return;
    }

    if (!spDesc.trim() || splitSumCents !== 0) {
      onNotify('Split lines must sum to 0.00 and include a description.');
      return;
    }
    try {
      const res = await recordLedgerSplitEntry({
        workspace_id: workspaceId,
        description: spDesc.trim(),
        entry_date: spDate,
        kind: spKind,
        splits: spLines.map((l) => ({
          account_name: l.account_name.trim(),
          category: l.category.trim() || l.account_name.trim(),
          memo: '',
          signed_cents: Math.round((Number(l.amount) || 0) * 100)
        }))
      });
      spDesc = '';
      openModal = null;
      await refreshActiveView();
      onNotify(`Recorded split "${res.entry.description}".`, res.undo_id ?? undefined);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Split entry failed.');
    }
  }

  async function handleStatusChange(entry: LedgerEntry, status: ReconcileStatus) {
    try {
      const res = await setLedgerReconcileStatus(entry.id, status);
      entries = entries.map((e) => (e.id === entry.id ? res.entry : e));
      if (selectedEntry?.id === entry.id) selectedEntry = res.entry;
    } catch {
      onNotify('Could not update reconcile status.');
    }
  }

  async function handleReverse(entry: LedgerEntry) {
    try {
      const res = await reverseLedgerEntry(entry.id, 'User reversal');
      selectedEntry = null;
      await refreshActiveView();
      onNotify(`Reversed "${entry.description}".`, res.undo_id ?? undefined);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reversal failed.');
    }
  }

  async function handleReceiptUpload(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file || !selectedEntry) return;
    try {
      const res = await attachLedgerReceipt(selectedEntry.id, file);
      selectedEntry = res.entry;
      entries = entries.map((it) => (it.id === res.entry.id ? res.entry : it));
      onNotify(`Attached receipt "${file.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Receipt upload failed.');
    }
  }

  async function handleRemoveReceipt(entry: LedgerEntry) {
    try {
      const res = await removeLedgerReceipt(entry.id);
      selectedEntry = res.entry;
      entries = entries.map((it) => (it.id === res.entry.id ? res.entry : it));
      onNotify('Removed receipt.');
    } catch {
      onNotify('Could not remove receipt.');
    }
  }

  async function handleSaveBudget() {
    const amt = Number(newBudgetAmt);
    if (!newBudgetCat.trim() || !Number.isFinite(amt) || amt < 0) return;
    try {
      await upsertLedgerBudget({
        workspace_id: workspaceId,
        month_ym: budgetMonth,
        category: newBudgetCat.trim(),
        budget_cents: Math.round(amt * 100),
        rollover: newBudgetRollover
      });
      showBudgetForm = false;
      await loadBudgets();
      onNotify(`Saved budget for ${newBudgetCat.trim()}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save budget.');
    }
  }

  async function handleCreateAccount() {
    if (!newAcctName.trim()) return;
    try {
      await createLedgerAccount({
        workspace_id: workspaceId,
        name: newAcctName.trim(),
        account_type: newAcctType,
        opening_balance_cents: Math.round((Number(newAcctOpening) || 0) * 100)
      });
      newAcctName = '';
      newAcctOpening = '0.00';
      await loadCore();
      onNotify('Account created.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create account.');
    }
  }

  async function handleLockReconcile() {
    try {
      const res = await reconcileLedgerAccount({
        workspace_id: workspaceId,
        account_name: reconAccount,
        statement_date: reconDate,
        statement_balance_cents: Math.round((Number(reconStatement) || 0) * 100)
      });
      openModal = null;
      await loadCore();
      onNotify(`Locked reconciliation for ${reconAccount} (${String(res.reconciliation.entry_count ?? 0)} entries).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reconciliation discrepancy must be 0.00.');
    }
  }

  async function handleImportPreview(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    try {
      importPreview = await previewLedgerImport(file, workspaceId, importAccount);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not read statement file.');
    }
  }

  async function handleCommitImport() {
    if (!importPreview) return;
    try {
      const res = await commitLedgerImport({
        workspace_id: workspaceId,
        source_filename: importPreview.filename,
        rows: importPreview.rows
      });
      importPreview = null;
      openModal = null;
      await refreshActiveView();
      onNotify(
        `Imported ${res.imported_count} new transaction${res.imported_count === 1 ? '' : 's'}${
          res.skipped_duplicates > 0 ? ` (${res.skipped_duplicates} duplicates skipped)` : ''
        }.`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Import failed.');
    }
  }

  async function handleAddRule() {
    if (!rulePattern.trim() || !ruleCategory.trim()) return;
    try {
      await createLedgerRule({
        workspace_id: workspaceId,
        name: ruleName.trim() || rulePattern.trim(),
        pattern: rulePattern.trim(),
        set_category: ruleCategory.trim()
      });
      ruleName = '';
      rulePattern = '';
      await loadRules();
      onNotify('Auto-categorization rule added.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create rule.');
    }
  }

  async function handleAddRecurring() {
    const amt = Number(recAmount);
    if (!recTitle.trim() || !Number.isFinite(amt) || amt <= 0) return;
    try {
      await createLedgerRecurring({
        workspace_id: workspaceId,
        title: recTitle.trim(),
        kind: recKind,
        amount_cents: Math.round(amt * 100),
        category: recCategory.trim() || 'General',
        account: recAccount,
        frequency: recFreq,
        next_due_date: recDueDate,
        auto_remind: recAutoRemind
      });
      recTitle = '';
      recAmount = '';
      showRecurringForm = false;
      await loadPlan();
      onNotify('Scheduled recurring item.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create schedule.');
    }
  }

  async function handlePostDue() {
    try {
      const res = await postDueLedgerRecurring(workspaceId);
      await refreshActiveView();
      onNotify(
        res.posted_count > 0
          ? `Posted ${res.posted_count} due recurring entr${res.posted_count === 1 ? 'y' : 'ies'}.`
          : 'No recurring bills are due today.'
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Post due failed.');
    }
  }

  async function downloadFile(url: string, fallbackName: string) {
    showToolsMenu = false;
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
      const blob = await res.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = fallbackName;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
      onNotify(`Exported "${fallbackName}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : `Could not export ${fallbackName}.`);
    }
  }

  // Minimalist SVG runway polyline helper
  const forecastLinePath = $derived.by(() => {
    const pts = forecast?.points ?? [];
    if (pts.length < 2) return '';
    const vals = pts.map((p) => p.balance_cents);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const span = Math.max(100, maxV - minV);
    return pts
      .map((p, idx) => {
        const x = 16 + (idx * 568) / Math.max(1, pts.length - 1);
        const y = 112 - ((p.balance_cents - minV) / span) * 90;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  });

  $effect(() => {
    void refreshSignal;
    void loadCore();
  });

  onMount(() => {
    void loadCore();
  });
</script>

<div class="calm-ledger">
  <!-- 1. Quiet 3-Metric Header + Single Primary CTA -->
  <header class="ledger-header">
    <div class="kpi-strip">
      <div class="kpi">
        <span class="kpi-lbl">Net Worth</span>
        <strong class="kpi-val">{fmt(summary?.net_worth_cents)}</strong>
      </div>
      <div class="kpi">
        <span class="kpi-lbl">Cash Available</span>
        <strong class="kpi-val">{fmt(summary?.assets_cents)}</strong>
      </div>
      <div class="kpi">
        <span class="kpi-lbl">Net Flow</span>
        <strong class="kpi-val" class:pos={(summary?.net_cents ?? 0) > 0} class:neg={(summary?.net_cents ?? 0) < 0}>
          {(summary?.net_cents ?? 0) >= 0 ? '+' : ''}{fmt(summary?.net_cents)}
        </strong>
      </div>
    </div>

    <div class="header-actions">
      <button type="button" class="orange-pop-cta add-btn" onclick={() => (openModal = 'add')}>
        + Record
      </button>

      <div class="tools-wrap">
        <button
          type="button"
          class="quiet-btn inner-fill"
          aria-label="Ledger tools"
          onclick={() => (showToolsMenu = !showToolsMenu)}
        >
          ⋯ Tools
        </button>
        {#if showToolsMenu}
          <div class="tools-menu aerogel-rain">
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'accounts'; }}>
              Accounts ({accounts.length})
            </button>
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'reconcile'; }}>
              Reconcile Statement
            </button>
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'import'; importPreview = null; }}>
              Import CSV / Excel
            </button>
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'rules'; void loadRules(); }}>
              Auto-Rules
            </button>
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'fx'; void loadFx(); }}>
              FX Rates
            </button>
            <button type="button" class="menu-item" onclick={() => { showToolsMenu = false; openModal = 'periods'; void loadClosedPeriods(); }}>
              Period Lock
            </button>
            <div class="menu-sep"></div>
            <button
              type="button"
              class="menu-item"
              onclick={() => downloadFile(getLedgerExportXlsxUrl(workspaceId), 'juno_ledger.xlsx')}
            >
              Export Excel (.xlsx)
            </button>
            <button
              type="button"
              class="menu-item"
              onclick={() => downloadFile(getLedgerExportCsvUrl(workspaceId), 'juno_ledger.csv')}
            >
              Export CSV
            </button>
          </div>
        {/if}
      </div>
    </div>
  </header>

  <!-- 2. Minimalist 4-Tab Bar -->
  <nav class="calm-nav hairline-b" aria-label="Ledger sections">
    <button
      type="button"
      class="nav-pill"
      class:active={activeTab === 'activity'}
      onclick={() => (activeTab = 'activity')}
    >
      Activity
    </button>
    <button
      type="button"
      class="nav-pill"
      class:active={activeTab === 'budgets'}
      onclick={() => {
        activeTab = 'budgets';
        void loadBudgets();
      }}
    >
      Budgets
    </button>
    <button
      type="button"
      class="nav-pill"
      class:active={activeTab === 'reports'}
      onclick={() => {
        activeTab = 'reports';
        void loadReports();
      }}
    >
      Reports
    </button>
    <button
      type="button"
      class="nav-pill"
      class:active={activeTab === 'plan'}
      onclick={() => {
        activeTab = 'plan';
        void loadPlan();
      }}
    >
      Plan
    </button>
  </nav>

  <!-- 3. Active View Body -->
  <div class="calm-body">
    {#if activeTab === 'activity'}
      <div class="search-row">
        <input
          type="text"
          class="quiet-search inner-fill"
          placeholder="Search activity…"
          bind:value={filterQ}
          oninput={() => void loadCore()}
        />
        <button
          type="button"
          class="quiet-btn inner-fill"
          class:active-soft={showFilters}
          onclick={() => (showFilters = !showFilters)}
        >
          Filter
        </button>
      </div>

      {#if showFilters}
        <div class="filter-strip">
          <select class="quiet-sel inner-fill" bind:value={filterAccount} onchange={() => void loadCore()}>
            <option value="">All accounts</option>
            {#each accounts as a (a.id)}
              <option value={a.name}>{a.name}</option>
            {/each}
          </select>
          <select class="quiet-sel inner-fill" bind:value={filterKind} onchange={() => void loadCore()}>
            <option value="">All types</option>
            <option value="expense">Expense</option>
            <option value="income">Income</option>
            <option value="transfer">Transfer</option>
          </select>
          <select class="quiet-sel inner-fill" bind:value={filterStatus} onchange={() => void loadCore()}>
            <option value="">Any status</option>
            <option value="uncleared">Uncleared</option>
            <option value="cleared">Cleared</option>
            <option value="reconciled">Reconciled</option>
          </select>
          {#if filterAccount || filterKind || filterStatus || filterQ}
            <button
              type="button"
              class="text-link"
              onclick={() => {
                filterQ = '';
                filterAccount = '';
                filterKind = '';
                filterStatus = '';
                void loadCore();
              }}
            >
              Reset
            </button>
          {/if}
        </div>
      {/if}

      <div class="activity-layout" class:with-inspector={selectedEntry !== null}>
        <div class="txn-list">
          {#if entries.length === 0}
            <div class="empty-calm">
              <p>No transactions yet.</p>
              <button type="button" class="quiet-btn inner-fill" onclick={() => (openModal = 'add')}>
                + Record your first entry
              </button>
            </div>
          {:else}
            {#each entries as e (e.id)}
              <button
                type="button"
                class="txn-row"
                class:selected={selectedEntry?.id === e.id}
                class:is-void={Boolean(e.voided)}
                onclick={() => (selectedEntry = selectedEntry?.id === e.id ? null : e)}
              >
                <div class="txn-main">
                  <span class="txn-title">
                    {e.description}
                    {#if e.is_split}<span class="micro-dot" title="Split entry">Split</span>{/if}
                    {#if e.receipt_url}<span class="micro-dot" title="Receipt attached">📎</span>{/if}
                  </span>
                  <span class="txn-sub">
                    {e.category} · {e.account}
                    {#if e.reconcile_status === 'reconciled'} · ✓{/if}
                  </span>
                </div>
                <span class="txn-date">{shortDate(e.entry_date)}</span>
                <span
                  class="txn-amt"
                  class:pos={e.kind === 'income'}
                  class:transfer={e.kind === 'transfer'}
                >
                  {e.kind === 'income' ? '+' : e.kind === 'expense' ? '−' : '⇄'}{fmt(e.amount_cents)}
                </span>
              </button>
            {/each}
          {/if}
        </div>

        <!-- Progressive Disclosure Entry Inspector -->
        {#if selectedEntry}
          <aside class="detail-pane inner-fill">
            <div class="detail-head">
              <div>
                <h4 class="detail-title">{selectedEntry.description}</h4>
                <span class="detail-sub">{selectedEntry.entry_date} · {selectedEntry.kind}</span>
              </div>
              <button type="button" class="icon-x" onclick={() => (selectedEntry = null)}>×</button>
            </div>

            <div class="detail-amount" class:pos={selectedEntry.kind === 'income'}>
              {selectedEntry.kind === 'income' ? '+' : selectedEntry.kind === 'expense' ? '−' : ''}{fmt(selectedEntry.amount_cents)}
            </div>

            <div class="detail-meta">
              <div><span>Category</span><strong>{selectedEntry.category}</strong></div>
              <div><span>Account</span><strong>{selectedEntry.account}</strong></div>
              {#if selectedEntry.payee}
                <div><span>Payee</span><strong>{selectedEntry.payee}</strong></div>
              {/if}
              {#if selectedEntry.tags}
                <div><span>Tags</span><strong>{selectedEntry.tags}</strong></div>
              {/if}
            </div>

            {#if selectedEntry.is_split && selectedEntry.splits?.length}
              <div class="detail-sec">
                <span class="sec-lbl">Split Legs</span>
                {#each selectedEntry.splits as sp}
                  <div class="split-row-ro">
                    <span>{sp.account_name}</span>
                    <span>{sp.signed_cents >= 0 ? '+' : ''}{fmt(sp.signed_cents)}</span>
                  </div>
                {/each}
              </div>
            {/if}

            <div class="detail-sec">
              <span class="sec-lbl">Status</span>
              <div class="status-pills">
                {#each (['uncleared', 'cleared', 'reconciled'] as ReconcileStatus[]) as st}
                  <button
                    type="button"
                    class="st-pill"
                    class:active={(selectedEntry.reconcile_status || 'uncleared') === st}
                    onclick={() => selectedEntry && handleStatusChange(selectedEntry, st)}
                  >
                    {st[0].toUpperCase() + st.slice(1)}
                  </button>
                {/each}
              </div>
            </div>

            <div class="detail-sec">
              <span class="sec-lbl">Receipt</span>
              {#if selectedEntry.receipt_url && isSafeLocalAssetUrl(selectedEntry.receipt_url)}
                <div class="receipt-box">
                  <img src={selectedEntry.receipt_url} alt="Receipt" class="receipt-img" />
                  <button type="button" class="text-link danger" onclick={() => selectedEntry && handleRemoveReceipt(selectedEntry)}>
                    Remove receipt
                  </button>
                </div>
              {:else}
                <button type="button" class="quiet-btn inner-fill" onclick={() => receiptFileInput?.click()}>
                  + Attach Receipt
                </button>
              {/if}
              <input
                bind:this={receiptFileInput}
                type="file"
                accept="image/*,.pdf"
                class="hidden-file"
                onchange={handleReceiptUpload}
              />
            </div>

            {#if !selectedEntry.voided}
              <button
                type="button"
                class="quiet-btn danger-outline"
                onclick={() => selectedEntry && handleReverse(selectedEntry)}
              >
                Reverse Entry
              </button>
            {/if}
          </aside>
        {/if}
      </div>

    {:else if activeTab === 'budgets'}
      <div class="section-bar">
        <div class="month-nav">
          <button type="button" class="quiet-btn inner-fill" onclick={() => shiftMonth(-1)}>←</button>
          <strong class="month-lbl">{budgetMonth}</strong>
          <button type="button" class="quiet-btn inner-fill" onclick={() => shiftMonth(1)}>→</button>
        </div>
        <div class="section-right">
          {#if budgetProgress}
            <span class="quiet-stat">
              {fmt(budgetProgress.total_spent_cents)} of {fmt(budgetProgress.total_budget_cents)}
            </span>
          {/if}
          <button type="button" class="quiet-btn inner-fill" onclick={() => (showBudgetForm = !showBudgetForm)}>
            {showBudgetForm ? 'Cancel' : '+ Set Budget'}
          </button>
        </div>
      </div>

      {#if showBudgetForm}
        <div class="inline-panel inner-fill">
          <input type="text" class="quiet-inp inner-fill" placeholder="Category (e.g. Dining)" bind:value={newBudgetCat} />
          <input type="number" class="quiet-inp inner-fill" placeholder="Monthly limit" bind:value={newBudgetAmt} />
          <label class="quiet-chk"><input type="checkbox" bind:checked={newBudgetRollover} /> Rollover</label>
          <button type="button" class="orange-pop-cta add-btn" onclick={handleSaveBudget}>Save</button>
        </div>
      {/if}

      <div class="calm-list">
        {#if !budgetProgress || budgetProgress.items.length === 0}
          <div class="empty-calm">
            <p>No budgets configured for {budgetMonth}.</p>
          </div>
        {:else}
          {#each budgetProgress.items as b (b.id)}
            <div class="budget-row">
              <div class="budget-top">
                <span class="budget-cat">{b.category}{#if b.rollover} <em class="subtle-tag">rollover</em>{/if}</span>
                <div class="budget-nums">
                  <span class:neg={b.overspent}>{fmt(b.spent_cents)}</span>
                  <span class="muted"> / {fmt(b.effective_budget_cents)}</span>
                  <button
                    type="button"
                    class="icon-x sm"
                    title="Delete budget"
                    onclick={async () => {
                      await deleteLedgerBudget(b.id);
                      await loadBudgets();
                    }}
                  >×</button>
                </div>
              </div>
              <div class="thin-bar">
                <div
                  class="thin-fill"
                  class:warn={b.percent_used >= 80 && !b.overspent}
                  class:over={b.overspent}
                  style="width: {Math.min(100, b.percent_used)}%;"
                ></div>
              </div>
            </div>
          {/each}
        {/if}
      </div>

    {:else if activeTab === 'reports'}
      <div class="section-bar">
        <div class="seg-group">
          <button type="button" class="seg-btn" class:active={reportKind === 'pnl'} onclick={() => (reportKind = 'pnl')}>P&amp;L</button>
          <button type="button" class="seg-btn" class:active={reportKind === 'balance_sheet'} onclick={() => (reportKind = 'balance_sheet')}>Balance Sheet</button>
          <button type="button" class="seg-btn" class:active={reportKind === 'cash_flow'} onclick={() => (reportKind = 'cash_flow')}>Cash Flow</button>
          <button type="button" class="seg-btn" class:active={reportKind === 'trial_balance'} onclick={() => (reportKind = 'trial_balance')}>Trial Balance</button>
        </div>
        <div class="section-right">
          <button type="button" class="quiet-btn inner-fill" onclick={handlePublishWord} title="Generate Financial Review document in Juno Word">
            → Word
          </button>
          <button type="button" class="quiet-btn inner-fill" onclick={handlePublishSlides} title="Generate 4-slide Executive Deck in Juno Slides">
            → Slides
          </button>
          <button
            type="button"
            class="quiet-btn inner-fill"
            onclick={() => downloadFile(getLedgerExportXlsxUrl(workspaceId), 'juno_ledger.xlsx')}
          >
            Export .xlsx
          </button>
        </div>
      </div>

      <!-- Minimalist 6-Month Cash Trend Sparkline -->
      {#if trendsReport && trendsReport.points.length > 0 && reportKind === 'pnl'}
        {@const maxBar = Math.max(100, ...trendsReport.points.flatMap((p) => [p.income_cents, p.expense_cents]))}
        <div class="trend-card inner-fill">
          <div class="trend-head">
            <span class="sec-lbl">6-Month Rhythm</span>
            <span class="legend-mini"><i class="dot-inc"></i> Income &nbsp; <i class="dot-exp"></i> Expense</span>
          </div>
          <svg class="trend-svg" viewBox="0 0 600 110" preserveAspectRatio="none">
            {#each trendsReport.points as pt, i}
              {@const gx = 32 + i * 96}
              {@const incH = Math.max(2, (pt.income_cents / maxBar) * 74)}
              {@const expH = Math.max(2, (pt.expense_cents / maxBar) * 74)}
              <rect x={gx} y={84 - incH} width="16" height={incH} rx="4" fill="#10b981" fill-opacity="0.85" />
              <rect x={gx + 20} y={84 - expH} width="16" height={expH} rx="4" fill="#94a3b8" fill-opacity="0.55" />
              <text x={gx + 18} y="102" text-anchor="middle" fill="currentColor" opacity="0.6" font-size="11">{pt.label}</text>
            {/each}
          </svg>
        </div>
      {/if}

      <div class="statement-sheet inner-fill">
        {#if reportKind === 'pnl' && pnlReport}
          <div class="stmt-head">
            <h3>Income Statement</h3>
            <span class="muted">{pnlReport.date_from} — {pnlReport.date_to} · Savings {pnlReport.savings_rate_pct}%</span>
          </div>
          <div class="stmt-sec">
            <span class="sec-lbl">Revenue</span>
            {#each pnlReport.revenue as r}
              <div class="stmt-row"><span>{r.category}</span><span class="pos">{fmt(r.amount_cents)}</span></div>
            {:else}
              <div class="stmt-row muted"><span>No revenue recorded</span><span>0.00</span></div>
            {/each}
          </div>
          <div class="stmt-sec">
            <span class="sec-lbl">Expenses</span>
            {#each pnlReport.expenses as ex}
              <div class="stmt-row"><span>{ex.category}</span><span>{fmt(ex.amount_cents)}</span></div>
            {:else}
              <div class="stmt-row muted"><span>No expenses recorded</span><span>0.00</span></div>
            {/each}
          </div>
          <div class="stmt-total">
            <strong>Net Income</strong>
            <strong class:pos={pnlReport.net_income_cents >= 0} class:neg={pnlReport.net_income_cents < 0}>
              {fmt(pnlReport.net_income_cents)}
            </strong>
          </div>

        {:else if reportKind === 'balance_sheet' && bsReport}
          <div class="stmt-head">
            <h3>Balance Sheet</h3>
            <span class="bal-badge" class:ok={bsReport.balanced}>
              {bsReport.balanced ? 'Balanced' : 'Check'} · {bsReport.as_of_date}
            </span>
          </div>
          <div class="stmt-sec">
            <span class="sec-lbl">Assets</span>
            {#each bsReport.assets as a}
              <div class="stmt-row"><span>{a.account}</span><span>{fmt(a.balance_cents)}</span></div>
            {/each}
            <div class="stmt-subtot"><span>Total Assets</span><strong>{fmt(bsReport.total_assets_cents)}</strong></div>
          </div>
          <div class="stmt-sec">
            <span class="sec-lbl">Liabilities</span>
            {#each bsReport.liabilities as lb}
              <div class="stmt-row"><span>{lb.account}</span><span>{fmt(lb.balance_cents)}</span></div>
            {:else}
              <div class="stmt-row muted"><span>None</span><span>0.00</span></div>
            {/each}
            <div class="stmt-subtot"><span>Total Liabilities</span><strong>{fmt(bsReport.total_liabilities_cents)}</strong></div>
          </div>
          <div class="stmt-sec">
            <span class="sec-lbl">Equity</span>
            {#each bsReport.equity as eq}
              <div class="stmt-row"><span>{eq.account}</span><span>{fmt(eq.balance_cents)}</span></div>
            {/each}
            <div class="stmt-subtot"><span>Total Equity</span><strong>{fmt(bsReport.total_equity_cents)}</strong></div>
          </div>

        {:else if reportKind === 'cash_flow' && cfReport}
          <div class="stmt-head">
            <h3>Cash Flow</h3>
            <span class="muted">{cfReport.date_from} — {cfReport.date_to}</span>
          </div>
          <div class="stmt-sec">
            <div class="stmt-row"><span>Opening Cash</span><span>{fmt(cfReport.opening_cash_cents)}</span></div>
            <div class="stmt-row"><span>Operating Inflows</span><span class="pos">+{fmt(cfReport.operating_inflows_cents)}</span></div>
            <div class="stmt-row"><span>Operating Outflows</span><span>−{fmt(cfReport.operating_outflows_cents)}</span></div>
            <div class="stmt-row"><span>Financing &amp; Debt</span><span>{fmt(cfReport.financing_net_cents)}</span></div>
          </div>
          <div class="stmt-total">
            <strong>Ending Cash</strong>
            <strong>{fmt(cfReport.ending_cash_cents)}</strong>
          </div>

        {:else if reportKind === 'trial_balance' && tbReport}
          <div class="stmt-head">
            <h3>Trial Balance</h3>
            <span class="bal-badge" class:ok={tbReport.balanced}>
              {tbReport.balanced ? 'Debits = Credits' : 'Out of Balance'}
            </span>
          </div>
          <div class="tb-head"><span>Account</span><span>Debit</span><span>Credit</span></div>
          {#each tbReport.rows as r}
            <div class="tb-row">
              <span>{r.account}</span>
              <span>{r.debit_cents ? fmt(r.debit_cents) : '—'}</span>
              <span>{r.credit_cents ? fmt(r.credit_cents) : '—'}</span>
            </div>
          {/each}
          <div class="tb-row tb-tot">
            <strong>Totals</strong>
            <strong>{fmt(tbReport.total_debits_cents)}</strong>
            <strong>{fmt(tbReport.total_credits_cents)}</strong>
          </div>
        {/if}
      </div>

    {:else}
      <!-- PLAN: 90-Day Runway + Recurring Bills + Optional What-If -->
      <div class="section-bar">
        <div class="runway-kpis">
          <div><span class="kpi-lbl">30 Days</span><strong>{fmt(forecast?.day_30_cents)}</strong></div>
          <div><span class="kpi-lbl">60 Days</span><strong>{fmt(forecast?.day_60_cents)}</strong></div>
          <div><span class="kpi-lbl">90 Days</span><strong>{fmt(forecast?.day_90_cents)}</strong></div>
        </div>
        <div class="section-right">
          <button type="button" class="quiet-btn inner-fill" onclick={() => (showWhatIf = !showWhatIf)}>
            {showWhatIf ? 'Hide What-If' : 'What-If'}
          </button>
          <button type="button" class="quiet-btn inner-fill" onclick={handlePostDue}>Post Due</button>
          <button type="button" class="quiet-btn inner-fill" onclick={() => (showRecurringForm = !showRecurringForm)}>
            + Schedule
          </button>
        </div>
      </div>

      {#if showWhatIf}
        <div class="inline-panel inner-fill whatif-box">
          <label class="slider-lbl">
            Monthly Income Delta: <strong>{whatIfIncomeDelta >= 0 ? '+' : ''}{whatIfIncomeDelta}</strong>
            <input type="range" min="-20000" max="50000" step="500" bind:value={whatIfIncomeDelta} onchange={() => void loadPlan()} />
          </label>
          <label class="slider-lbl">
            Monthly Expense Delta: <strong>{whatIfExpenseDelta >= 0 ? '+' : ''}{whatIfExpenseDelta}</strong>
            <input type="range" min="-20000" max="30000" step="500" bind:value={whatIfExpenseDelta} onchange={() => void loadPlan()} />
          </label>
        </div>
      {/if}

      {#if forecast && forecastLinePath}
        <div class="trend-card inner-fill">
          <div class="trend-head">
            <span class="sec-lbl">Projected 90-Day Cash Runway</span>
            <span class="muted">Lowest: {fmt(forecast.lowest_cash_cents)}</span>
          </div>
          <svg class="runway-svg" viewBox="0 0 600 128" preserveAspectRatio="none">
            <polyline fill="none" stroke="var(--info, #38bdf8)" stroke-width="2.5" stroke-linecap="round" points={forecastLinePath} />
          </svg>
        </div>
      {/if}

      {#if showRecurringForm}
        <div class="inline-panel inner-fill rec-form">
          <input type="text" class="quiet-inp inner-fill" placeholder="Title (e.g. Internet Bill)" bind:value={recTitle} />
          <select class="quiet-sel inner-fill" bind:value={recKind}>
            <option value="expense">Expense</option>
            <option value="income">Income</option>
          </select>
          <input type="number" class="quiet-inp inner-fill" placeholder="Amount" bind:value={recAmount} />
          <select class="quiet-sel inner-fill" bind:value={recFreq}>
            <option value="weekly">Weekly</option>
            <option value="biweekly">Biweekly</option>
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="yearly">Yearly</option>
          </select>
          <input type="date" class="quiet-inp inner-fill" bind:value={recDueDate} />
          <label class="quiet-chk"><input type="checkbox" bind:checked={recAutoRemind} /> Remind</label>
          <button type="button" class="orange-pop-cta add-btn" onclick={handleAddRecurring}>Save</button>
        </div>
      {/if}

      <div class="calm-list">
        {#if recurringItems.length === 0}
          <div class="empty-calm">
            <p>No recurring bills or paychecks scheduled yet.</p>
          </div>
        {:else}
          {#each recurringItems as item (item.id)}
            <div class="txn-row static">
              <div class="txn-main">
                <span class="txn-title">{item.title}</span>
                <span class="txn-sub">{item.frequency} · Next {shortDate(item.next_due_date)} · {item.account}</span>
              </div>
              <span class="txn-amt" class:pos={item.kind === 'income'}>
                {item.kind === 'income' ? '+' : '−'}{fmt(item.amount_cents)}
              </span>
              <button
                type="button"
                class="icon-x sm"
                title="Remove schedule"
                onclick={async () => {
                  await deleteLedgerRecurring(item.id);
                  await loadPlan();
                }}
              >×</button>
            </div>
          {/each}
        {/if}
      </div>
    {/if}
  </div>
</div>

<!-- Progressive Disclosure Modals (Clean & Focused) -->
{#if openModal}
  <div class="modal-backdrop" role="presentation" onclick={() => (openModal = null)}>
    <div
      class="modal-card aerogel-rain"
      role="dialog"
      tabindex="-1"
      aria-label="Ledger action"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && (openModal = null)}
    >
      {#if openModal === 'add'}
        <div class="modal-head">
          <h3>Record Entry</h3>
          <div class="seg-group">
            <button type="button" class="seg-btn" class:active={entryMode === 'simple'} onclick={() => (entryMode = 'simple')}>Simple</button>
            <button type="button" class="seg-btn" class:active={entryMode === 'split'} onclick={() => (entryMode = 'split')}>Split</button>
          </div>
        </div>

        {#if entryMode === 'simple'}
          <div class="modal-body">
            <div class="seg-group full">
              <button type="button" class="seg-btn" class:active={sKind === 'expense'} onclick={() => (sKind = 'expense')}>Expense</button>
              <button type="button" class="seg-btn" class:active={sKind === 'income'} onclick={() => (sKind = 'income')}>Income</button>
              <button type="button" class="seg-btn" class:active={sKind === 'transfer'} onclick={() => (sKind = 'transfer')}>Transfer</button>
            </div>
            <input type="number" step="0.01" class="big-amt-inp inner-fill" placeholder="0.00" bind:value={sAmount} />
            <input type="text" class="quiet-inp inner-fill" placeholder="What was this for?" bind:value={sDesc} />
            <div class="two-col">
              <input type="text" class="quiet-inp inner-fill" placeholder="Category" bind:value={sCategory} />
              <select class="quiet-sel inner-fill" bind:value={sAccount}>
                {#each accounts as a (a.id)}
                  <option value={a.name}>{a.name}</option>
                {/each}
              </select>
            </div>
            {#if sKind === 'transfer'}
              <select class="quiet-sel inner-fill" bind:value={sCounterAccount}>
                {#each accounts as a (a.id)}
                  <option value={a.name}>From: {a.name}</option>
                {/each}
              </select>
            {/if}

            <button type="button" class="text-link" onclick={() => (showMoreEntryFields = !showMoreEntryFields)}>
              {showMoreEntryFields ? 'Hide details' : '+ Date, payee & tags'}
            </button>
            {#if showMoreEntryFields}
              <div class="two-col">
                <input type="date" class="quiet-inp inner-fill" bind:value={sDate} />
                <input type="text" class="quiet-inp inner-fill" placeholder="Payee" bind:value={sPayee} />
              </div>
              <div class="two-col">
                <input type="text" class="quiet-inp inner-fill" placeholder="Tags (comma separated)" bind:value={sTags} />
                <input type="text" maxlength="6" class="quiet-inp inner-fill" placeholder="Currency (e.g. PHP, USD)" bind:value={sCurrency} />
              </div>
            {/if}

            <div class="modal-foot">
              <button type="button" class="quiet-btn inner-fill" onclick={() => (openModal = null)}>Cancel</button>
              <button type="button" class="orange-pop-cta add-btn" onclick={handleRecordSubmit}>Save Entry</button>
            </div>
          </div>
        {:else}
          <div class="modal-body">
            <div class="two-col">
              <input type="text" class="quiet-inp inner-fill" placeholder="Split description" bind:value={spDesc} />
              <input type="date" class="quiet-inp inner-fill" bind:value={spDate} />
            </div>
            {#each spLines as ln, idx}
              <div class="split-edit-row">
                <input type="text" class="quiet-inp inner-fill" placeholder="Account" bind:value={ln.account_name} />
                <input type="text" class="quiet-inp inner-fill" placeholder="Category" bind:value={ln.category} />
                <input type="number" step="0.01" class="quiet-inp inner-fill" placeholder="+/-" bind:value={ln.amount} />
                <button type="button" class="icon-x sm" onclick={() => (spLines = spLines.filter((_, i) => i !== idx))}>×</button>
              </div>
            {/each}
            <div class="split-foot-row">
              <button
                type="button"
                class="text-link"
                onclick={() => (spLines = [...spLines, { account_name: 'Expense:General', category: 'General', amount: '0.00' }])}
              >
                + Add line
              </button>
              <span class="bal-badge" class:ok={splitSumCents === 0}>
                {splitSumCents === 0 ? 'Balanced (0.00)' : `Off by ${fmt(splitSumCents)}`}
              </span>
            </div>
            <div class="modal-foot">
              <button type="button" class="quiet-btn inner-fill" onclick={() => (openModal = null)}>Cancel</button>
              <button type="button" class="orange-pop-cta add-btn" disabled={splitSumCents !== 0} onclick={handleRecordSubmit}>
                Post Split
              </button>
            </div>
          </div>
        {/if}

      {:else if openModal === 'accounts'}
        <div class="modal-head">
          <h3>Accounts</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          <span class="sec-lbl">Assets</span>
          {#each assetAccounts as a (a.id)}
            <div class="stmt-row"><span>{a.name}</span><strong>{fmt(a.balance_cents)}</strong></div>
          {/each}
          <span class="sec-lbl" style="margin-top:8px;">Liabilities</span>
          {#each liabilityAccounts as a (a.id)}
            <div class="stmt-row"><span>{a.name}</span><strong>{fmt(-(a.balance_cents ?? 0))}</strong></div>
          {/each}
          <div class="menu-sep"></div>
          <div class="two-col">
            <input type="text" class="quiet-inp inner-fill" placeholder="New account name" bind:value={newAcctName} />
            <select class="quiet-sel inner-fill" bind:value={newAcctType}>
              <option value="asset">Asset</option>
              <option value="liability">Liability</option>
              <option value="equity">Equity</option>
            </select>
          </div>
          <div class="two-col">
            <input type="number" step="0.01" class="quiet-inp inner-fill" placeholder="Opening balance" bind:value={newAcctOpening} />
            <button type="button" class="orange-pop-cta add-btn" onclick={handleCreateAccount}>+ Add Account</button>
          </div>
        </div>

      {:else if openModal === 'reconcile'}
        <div class="modal-head">
          <h3>Reconcile Statement</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          <div class="two-col">
            <select class="quiet-sel inner-fill" bind:value={reconAccount}>
              {#each accounts as a (a.id)}
                <option value={a.name}>{a.name}</option>
              {/each}
            </select>
            <input type="date" class="quiet-inp inner-fill" bind:value={reconDate} />
          </div>
          <input type="number" step="0.01" class="quiet-inp inner-fill" placeholder="Bank statement ending balance" bind:value={reconStatement} />
          <div class="stmt-row"><span>Cleared balance</span><strong>{fmt(reconClearedCents)}</strong></div>
          <div class="stmt-row">
            <span>Discrepancy</span>
            <strong class="bal-badge" class:ok={reconDiscrepancyCents === 0}>{fmt(reconDiscrepancyCents)}</strong>
          </div>
          <div class="modal-foot">
            <button type="button" class="quiet-btn inner-fill" onclick={() => (openModal = null)}>Close</button>
            <button
              type="button"
              class="orange-pop-cta add-btn"
              disabled={reconDiscrepancyCents !== 0}
              onclick={handleLockReconcile}
            >
              Lock Reconciliation
            </button>
          </div>
        </div>

      {:else if openModal === 'import'}
        <div class="modal-head">
          <h3>Import Bank Statement</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          <div class="two-col">
            <select class="quiet-sel inner-fill" bind:value={importAccount}>
              {#each accounts as a (a.id)}
                <option value={a.name}>Target: {a.name}</option>
              {/each}
            </select>
            <button type="button" class="quiet-btn inner-fill" onclick={() => importFileInput?.click()}>
              Choose CSV / .xlsx
            </button>
            <input
              bind:this={importFileInput}
              type="file"
              accept=".csv,.xlsx"
              class="hidden-file"
              onchange={handleImportPreview}
            />
          </div>

          {#if importPreview}
            <p class="muted" style="margin:0; font-size:12px;">
              {importPreview.filename}: <strong>{importPreview.new_rows} new</strong> · {importPreview.duplicate_rows} duplicates skipped
            </p>
            <div class="import-list">
              {#each importPreview.rows.slice(0, 25) as r}
                <div class="stmt-row" class:muted={r.is_duplicate}>
                  <span>{r.entry_date} · {r.description} {#if r.is_duplicate}(duplicate){/if}</span>
                  <span>{r.kind === 'income' ? '+' : '−'}{fmt(r.amount_cents)}</span>
                </div>
              {/each}
            </div>
            <div class="modal-foot">
              <button type="button" class="quiet-btn inner-fill" onclick={() => (importPreview = null)}>Clear</button>
              <button
                type="button"
                class="orange-pop-cta add-btn"
                disabled={importPreview.new_rows === 0}
                onclick={handleCommitImport}
              >
                Import {importPreview.new_rows} Rows
              </button>
            </div>
          {/if}
        </div>

      {:else if openModal === 'rules'}
        <div class="modal-head">
          <h3>Auto-Categorization Rules</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          <div class="two-col">
            <input type="text" class="quiet-inp inner-fill" placeholder="If text contains (e.g. Starbucks)" bind:value={rulePattern} />
            <input type="text" class="quiet-inp inner-fill" placeholder="Set category (e.g. Dining)" bind:value={ruleCategory} />
          </div>
          <button type="button" class="orange-pop-cta add-btn" onclick={handleAddRule}>+ Add Rule</button>
          <div class="import-list">
            {#each rules as r (r.id)}
              <div class="stmt-row">
                <span>“{r.pattern}” → <strong>{r.set_category}</strong></span>
                <button
                  type="button"
                  class="icon-x sm"
                  onclick={async () => {
                    await deleteLedgerRule(r.id);
                    await loadRules();
                  }}
                >×</button>
              </div>
            {:else}
              <p class="muted" style="margin:0; font-size:12px;">No rules yet. Rules auto-categorize bank imports with zero AI.</p>
            {/each}
          </div>
        </div>

      {:else if openModal === 'fx'}
        <div class="modal-head">
          <h3>Offline FX Rates</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          {#if fxConsolidated}
            <div class="stmt-row">
              <span>Consolidated Net ({fxConsolidated.base_currency})</span>
              <strong>{fmt(fxConsolidated.net_base_cents)}</strong>
            </div>
          {/if}
          <div class="two-col">
            <input type="text" maxlength="6" class="quiet-inp inner-fill" placeholder="From (USD)" bind:value={fxFrom} />
            <input type="text" maxlength="6" class="quiet-inp inner-fill" placeholder="To (PHP)" bind:value={fxTo} />
          </div>
          <div class="two-col">
            <input type="number" step="0.0001" class="quiet-inp inner-fill" placeholder="Rate (e.g. 56.5)" bind:value={fxVal} />
            <button type="button" class="orange-pop-cta add-btn" onclick={handleAddFxRate}>Save Rate</button>
          </div>
          <div class="import-list">
            {#each fxRates as r (r.id)}
              <div class="stmt-row">
                <span>1 {r.from_currency} = {r.rate} {r.to_currency} ({r.effective_date})</span>
                <button
                  type="button"
                  class="icon-x sm"
                  onclick={async () => {
                    await deleteLedgerFxRate(r.id);
                    await loadFx();
                  }}
                >×</button>
              </div>
            {:else}
              <p class="muted" style="margin:0; font-size:12px;">No custom offline FX rates yet.</p>
            {/each}
          </div>
        </div>

      {:else if openModal === 'periods'}
        <div class="modal-head">
          <h3>Fiscal Period Lock</h3>
          <button type="button" class="icon-x" onclick={() => (openModal = null)}>×</button>
        </div>
        <div class="modal-body">
          <p class="muted" style="margin:0; font-size:12px;">
            Lock closed months so back-dated entries cannot alter finalized statements.
          </p>
          <div class="two-col">
            <input type="text" class="quiet-inp inner-fill" placeholder="YYYY-MM" bind:value={closePeriodYm} />
            <button type="button" class="orange-pop-cta add-btn" onclick={handleClosePeriod}>Lock Month</button>
          </div>
          <input type="text" class="quiet-inp inner-fill" placeholder="Closing note (optional)" bind:value={closePeriodNotes} />
          <div class="import-list">
            {#each closedPeriods as p (p.id)}
              <div class="stmt-row">
                <span><strong>{p.period_ym}</strong> · Locked through {p.lock_through_date}</span>
                <button
                  type="button"
                  class="text-link"
                  onclick={async () => {
                    await reopenLedgerPeriod(p.period_ym, workspaceId);
                    await loadClosedPeriods();
                    onNotify(`Reopened ${p.period_ym}.`);
                  }}
                >
                  Reopen
                </button>
              </div>
            {:else}
              <p class="muted" style="margin:0; font-size:12px;">No locked periods.</p>
            {/each}
          </div>
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .calm-ledger {
    max-width: 1020px;
    margin: 0 auto;
    padding: 8px 4px 28px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  /* 1. Serene 3-Number Header */
  .ledger-header {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }
  .kpi-strip {
    display: flex;
    gap: 34px;
    flex-wrap: wrap;
  }
  .kpi {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .kpi-lbl {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted, #9fb9d8);
  }
  .kpi-val {
    font-size: 26px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
  }
  .header-actions {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .add-btn {
    border-radius: 999px;
    padding: 8px 18px;
    font-size: 12.5px;
    font-weight: 600;
    border: none;
    cursor: pointer;
  }
  .quiet-btn {
    border-radius: 999px;
    padding: 7px 14px;
    font-size: 12px;
    cursor: pointer;
    color: inherit;
    white-space: nowrap;
  }
  .quiet-btn.active-soft {
    border-color: var(--pop-orange, #ff7a3d);
  }
  .tools-wrap {
    position: relative;
  }
  .tools-menu {
    position: absolute;
    right: 0;
    top: calc(100% + 8px);
    z-index: 60;
    min-width: 196px;
    border-radius: 16px;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
  }
  .menu-item {
    text-align: left;
    padding: 8px 11px;
    border-radius: 10px;
    font-size: 12.5px;
    cursor: pointer;
    color: inherit;
  }
  .menu-item:hover {
    background: rgba(255, 255, 255, 0.1);
  }
  .menu-sep {
    height: 1px;
    background: rgba(255, 255, 255, 0.12);
    margin: 4px 6px;
  }

  /* 2. Quiet 4-Tab Bar */
  .calm-nav {
    display: flex;
    gap: 22px;
  }
  .nav-pill {
    padding: 8px 2px 11px;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--muted, #9fb9d8);
    border-bottom: 2px solid transparent;
    cursor: pointer;
  }
  .nav-pill.active {
    color: inherit;
    border-bottom-color: var(--pop-orange, #ff7a3d);
  }

  /* 3. Activity Feed + Progressive Detail Pane */
  .calm-body {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .search-row {
    display: flex;
    gap: 10px;
    align-items: center;
  }
  .quiet-search {
    flex: 1;
    border-radius: 999px;
    padding: 9px 16px;
    font-size: 13px;
    outline: none;
  }
  .filter-strip {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: center;
  }
  .quiet-sel,
  .quiet-inp {
    border-radius: 10px;
    padding: 8px 11px;
    font-size: 12.5px;
    outline: none;
  }
  .activity-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
    align-items: start;
  }
  .activity-layout.with-inspector {
    grid-template-columns: minmax(0, 1fr) 300px;
  }
  .txn-list,
  .calm-list {
    display: flex;
    flex-direction: column;
  }
  .txn-row {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 13px 14px;
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.14);
    border-radius: 12px;
    text-align: left;
    cursor: pointer;
    transition: background-color 0.15s ease;
  }
  .txn-row.static {
    cursor: default;
  }
  .txn-row:hover {
    background: rgba(var(--accent-rgb), 0.09);
  }
  .txn-row.selected {
    background: rgba(255, 122, 61, 0.1);
  }
  .txn-row.is-void {
    opacity: 0.45;
    text-decoration: line-through;
  }
  .txn-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .txn-title {
    font-size: 14px;
    font-weight: 500;
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .micro-dot {
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.1);
    color: var(--muted, #9fb9d8);
  }
  .txn-sub {
    font-size: 12px;
    color: var(--muted, #9fb9d8);
  }
  .txn-date {
    font-size: 12px;
    color: var(--muted, #9fb9d8);
    min-width: 54px;
    text-align: right;
  }
  .txn-amt {
    font-size: 14px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    min-width: 96px;
    text-align: right;
  }
  .pos {
    color: var(--ok, #34d399);
  }
  .neg {
    color: var(--danger, #f87171);
  }
  .transfer {
    color: var(--transfer, #93c5fd);
  }
  .muted {
    color: var(--muted, #9fb9d8);
  }

  /* Entry Detail Drawer */
  .detail-pane {
    border-radius: 18px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .detail-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
  }
  .detail-title {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
  }
  .detail-sub {
    font-size: 11.5px;
    color: var(--muted, #9fb9d8);
  }
  .detail-amount {
    font-size: 24px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .detail-meta {
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 12.5px;
  }
  .detail-meta > div,
  .split-row-ro {
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  .detail-meta span {
    color: var(--muted, #9fb9d8);
  }
  .detail-sec {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .sec-lbl {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted, #9fb9d8);
  }
  .status-pills {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 5px;
  }
  .st-pill {
    padding: 5px 4px;
    border-radius: 8px;
    font-size: 11px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    color: var(--muted, #9fb9d8);
    cursor: pointer;
  }
  .st-pill.active {
    color: inherit;
    border-color: var(--pop-orange, #ff7a3d);
    background: rgba(255, 122, 61, 0.15);
  }
  .receipt-box {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .receipt-img {
    width: 100%;
    max-height: 150px;
    object-fit: cover;
    border-radius: 10px;
  }
  .danger-outline {
    border: 1px solid rgba(220, 38, 38, 0.45);
    color: var(--danger-soft, #fca5a5);
  }

  /* Budgets, Reports & Plan */
  .section-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .section-right,
  .month-nav,
  .seg-group {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .month-lbl {
    min-width: 78px;
    text-align: center;
    font-size: 13.5px;
  }
  .quiet-stat {
    font-size: 12.5px;
    color: var(--muted, #9fb9d8);
  }
  .inline-panel {
    border-radius: 16px;
    padding: 12px;
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
  }
  .budget-row {
    padding: 13px 4px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.14);
  }
  .budget-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 13.5px;
  }
  .budget-nums {
    display: flex;
    align-items: center;
    gap: 6px;
    font-variant-numeric: tabular-nums;
  }
  .subtle-tag {
    font-style: normal;
    font-size: 10.5px;
    color: var(--muted, #9fb9d8);
    margin-left: 6px;
  }
  .thin-bar {
    height: 5px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.16);
    overflow: hidden;
  }
  .thin-fill {
    height: 100%;
    border-radius: 999px;
    background: #34d399;
    transition: width 0.25s ease;
  }
  .thin-fill.warn {
    background: #fbbf24;
  }
  .thin-fill.over {
    background: #f87171;
  }

  .seg-btn {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--muted, #9fb9d8);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    cursor: pointer;
    white-space: nowrap;
  }
  .seg-btn.active {
    color: inherit;
    border-color: var(--pop-orange, #ff7a3d);
    background: rgba(255, 122, 61, 0.14);
  }
  .seg-group.full {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
  }
  .trend-card,
  .statement-sheet {
    border-radius: 18px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .trend-head,
  .stmt-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }
  .stmt-head h3 {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
  }
  .legend-mini {
    font-size: 11px;
    color: var(--muted, #9fb9d8);
  }
  .dot-inc,
  .dot-exp {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 3px;
  }
  .dot-inc { background: #10b981; }
  .dot-exp { background: #94a3b8; }
  .trend-svg,
  .runway-svg {
    width: 100%;
    height: 112px;
  }
  .stmt-sec {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .stmt-row,
  .stmt-subtot,
  .stmt-total {
    display: flex;
    justify-content: space-between;
    font-size: 13.5px;
    font-variant-numeric: tabular-nums;
  }
  .stmt-subtot {
    padding-top: 6px;
    border-top: 1px solid rgba(var(--accent-rgb), 0.16);
  }
  .stmt-total {
    padding-top: 12px;
    border-top: 1px solid rgba(var(--accent-rgb), 0.28);
    font-size: 15px;
  }
  .bal-badge {
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(220, 38, 38, 0.16);
    color: var(--danger-soft, #fca5a5);
  }
  .bal-badge.ok {
    background: rgba(16, 185, 129, 0.16);
    color: var(--ok, #34d399);
  }
  .tb-head,
  .tb-row {
    display: grid;
    grid-template-columns: 1fr 110px 110px;
    gap: 8px;
    font-size: 13px;
    font-variant-numeric: tabular-nums;
  }
  .tb-head {
    font-size: 11px;
    text-transform: uppercase;
    color: var(--muted, #9fb9d8);
    padding-bottom: 6px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  }
  .tb-head span:not(:first-child),
  .tb-row span:not(:first-child),
  .tb-row strong:not(:first-child) {
    text-align: right;
  }
  .tb-tot {
    padding-top: 8px;
    border-top: 1px solid rgba(255, 255, 255, 0.16);
  }
  .runway-kpis {
    display: flex;
    gap: 24px;
  }
  .runway-kpis > div {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .runway-kpis strong {
    font-size: 16px;
    font-variant-numeric: tabular-nums;
  }
  .whatif-box {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
  }
  .slider-lbl {
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 12px;
  }
  .rec-form {
    display: grid;
    grid-template-columns: 1.4fr 0.9fr 0.9fr 0.9fr 1fr auto auto;
    gap: 8px;
  }

  /* Modals */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 120;
    background: var(--modal-backdrop, rgba(8, 12, 22, 0.65));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-card {
    width: min(500px, 95vw);
    max-height: 85vh;
    border-radius: 22px;
    padding: 20px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.94));
    display: flex;
    flex-direction: column;
    gap: 14px;
    overflow-y: auto;
  }
  .modal-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .modal-head h3 {
    margin: 0;
    font-size: 17px;
  }
  .modal-body {
    display: flex;
    flex-direction: column;
    gap: 11px;
  }
  .big-amt-inp {
    font-size: 28px;
    font-weight: 600;
    text-align: center;
    padding: 12px;
    border-radius: 14px;
    font-variant-numeric: tabular-nums;
  }
  .two-col {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .split-edit-row {
    display: grid;
    grid-template-columns: 1.2fr 1fr 0.8fr auto;
    gap: 6px;
    align-items: center;
  }
  .split-foot-row,
  .modal-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-top: 4px;
  }
  .import-list {
    max-height: 200px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding-right: 4px;
  }
  .empty-calm {
    padding: 44px 16px;
    text-align: center;
    color: var(--muted, #9fb9d8);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }
  .empty-calm p {
    margin: 0;
    font-size: 13.5px;
  }
  .text-link {
    font-size: 12px;
    color: var(--muted, #9fb9d8);
    text-decoration: underline;
    cursor: pointer;
    align-self: flex-start;
  }
  .text-link.danger {
    color: var(--danger, #f87171);
  }
  .quiet-chk {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 12px;
    cursor: pointer;
  }
  .icon-x {
    font-size: 18px;
    color: var(--muted, #9fb9d8);
    cursor: pointer;
    padding: 2px 6px;
  }
  .icon-x.sm {
    font-size: 14px;
  }
  .hidden-file {
    display: none;
  }

  @media (max-width: 820px) {
    .activity-layout.with-inspector,
    .whatif-box,
    .rec-form {
      grid-template-columns: 1fr;
    }
  }
</style>

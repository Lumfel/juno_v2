<script lang="ts">
  import ProofreadSidebar from '../ProofreadSidebar.svelte';
  import WordDictionarySidebar from '../WordDictionarySidebar.svelte';
  import type {
    DialectCode,
    DocumentComment,
    GrammarCheckResult,
    GrammarFinding,
    LangCode,
    TranslationResult
  } from '../../lib/bridge';

  interface Props {
    open: boolean;
    sidebarTab: 'grammar' | 'dictionary' | 'translate' | 'comments';
    docTitle: string;
    dialect: DialectCode;
    grammarRegister: 'formal' | 'casual';
    visibleFindings: GrammarFinding[];
    grammarResult: GrammarCheckResult | null;
    grammarMs: number;
    ignoredCount: number;
    activeFindingId: string | null;
    dictLookupWord: string;
    trSource: LangCode;
    trTarget: LangCode;
    trSelection: string;
    trResult: TranslationResult | null;
    trMs: number;
    comments: DocumentComment[];
    onTabChange: (tab: 'grammar' | 'dictionary' | 'translate' | 'comments') => void;
    onAcceptFinding: (f: GrammarFinding, replacement: string) => void;
    onDismissFinding: (f: GrammarFinding) => void;
    onAddDictionary: (f: GrammarFinding) => void;
    onRestoreIgnored: () => void;
    onConvertDialect: (target: DialectCode) => void;
    onChangeRegister: (reg: 'formal' | 'casual') => void;
    onHoverFinding: (f: GrammarFinding | null) => void;
    onAskAiStrengthen: () => void;
    onTrSourceChange: (lang: LangCode) => void;
    onTrTargetChange: (lang: LangCode) => void;
    onSwapTr: () => void;
    onRefreshTr: () => void;
    onAppendTr: () => void;
    onResolveComment: (id: string) => void;
    onDeleteComment: (id: string) => void;
    onNotify: (msg: string) => void;
    onClose: () => void;
  }

  let {
    open,
    sidebarTab,
    docTitle,
    dialect,
    grammarRegister,
    visibleFindings,
    grammarResult,
    grammarMs,
    ignoredCount,
    activeFindingId,
    dictLookupWord,
    trSource,
    trTarget,
    trSelection,
    trResult,
    trMs,
    comments,
    onTabChange,
    onAcceptFinding,
    onDismissFinding,
    onAddDictionary,
    onRestoreIgnored,
    onConvertDialect,
    onChangeRegister,
    onHoverFinding,
    onAskAiStrengthen,
    onTrSourceChange,
    onTrTargetChange,
    onSwapTr,
    onRefreshTr,
    onAppendTr,
    onResolveComment,
    onDeleteComment,
    onNotify,
    onClose
  }: Props = $props();

  const LANG_ORDER: LangCode[] = ['en', 'hil', 'tl', 'fr', 'es', 'ja'];
  const LANG_NAMES: Record<LangCode, string> = {
    en: 'English',
    hil: 'Hiligaynon',
    tl: 'Tagalog',
    fr: 'French',
    es: 'Spanish',
    ja: 'Japanese'
  };
</script>

{#if open}
  <aside class="aerogel-rain inspector-drawer no-print" aria-label="Document Inspector">
    <div class="insp-top hairline-b">
      <div class="insp-tabs">
        <button
          type="button"
          class="insp-tab"
          class:active={sidebarTab === 'grammar'}
          onclick={() => onTabChange('grammar')}
          title="Proofreading & Grammar"
        >
          Proof ({visibleFindings.length})
        </button>
        <button
          type="button"
          class="insp-tab"
          class:active={sidebarTab === 'dictionary'}
          onclick={() => onTabChange('dictionary')}
          title="Offline Dictionary"
        >
          Dict
        </button>
        <button
          type="button"
          class="insp-tab"
          class:active={sidebarTab === 'translate'}
          onclick={() => onTabChange('translate')}
          title="Offline Translator"
        >
          Translate
        </button>
        <button
          type="button"
          class="insp-tab"
          class:active={sidebarTab === 'comments'}
          onclick={() => onTabChange('comments')}
          title="Comments"
        >
          Notes ({comments.filter((c) => !c.resolved).length})
        </button>
      </div>
      <button type="button" class="close-btn" onclick={onClose} title="Close Inspector" aria-label="Close Inspector">×</button>
    </div>

    {#if sidebarTab === 'grammar'}
      <div class="insp-body">
        <ProofreadSidebar
          findings={visibleFindings}
          {dialect}
          register={grammarRegister}
          readability={grammarResult?.readability ?? null}
          elapsedMs={String(grammarMs)}
          {ignoredCount}
          {activeFindingId}
          onAccept={onAcceptFinding}
          onDismiss={onDismissFinding}
          onAddDictionary={onAddDictionary}
          onRestoreIgnored={onRestoreIgnored}
          onConvertDialect={onConvertDialect}
          onChangeRegister={onChangeRegister}
          onHoverFinding={onHoverFinding}
          onAskAiStrengthen={onAskAiStrengthen}
        />
      </div>
    {:else if sidebarTab === 'dictionary'}
      <div class="insp-body">
        <WordDictionarySidebar externalWord={dictLookupWord} sourceLabel={docTitle || 'Juno Word'} {onNotify} />
      </div>
    {:else if sidebarTab === 'comments'}
      <div class="insp-body notes-body">
        {#if comments.length === 0}
          <p class="empty-msg">Select text and click Comment in the Review tab to add a note.</p>
        {:else}
          {#each comments as c (c.id)}
            <div class="cmt-card inner-fill" class:resolved={c.resolved}>
              {#if c.quote}
                <blockquote class="cmt-quote">“{c.quote}”</blockquote>
              {/if}
              <p class="cmt-text">{c.text}</p>
              <div class="cmt-actions">
                <button type="button" class="mini-btn" onclick={() => onResolveComment(c.id)}>
                  {c.resolved ? 'Reopen' : 'Resolve'}
                </button>
                <button type="button" class="mini-btn del" onclick={() => onDeleteComment(c.id)}>Delete</button>
              </div>
            </div>
          {/each}
        {/if}
      </div>
    {:else}
      <div class="insp-body tr-body">
        <div class="tr-lang-row">
          <select
            value={trSource}
            onchange={(e) => onTrSourceChange((e.currentTarget as HTMLSelectElement).value as LangCode)}
            class="rib-sel inner-fill"
            aria-label="Translate source"
          >
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
          <button type="button" class="mini-btn inner-fill" onclick={onSwapTr} title="Swap languages">⇄</button>
          <select
            value={trTarget}
            onchange={(e) => onTrTargetChange((e.currentTarget as HTMLSelectElement).value as LangCode)}
            class="rib-sel inner-fill"
            aria-label="Translate target"
          >
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
        </div>

        <p class="tr-scope">
          {trSelection ? `Selection (${trSelection.length} chars)` : 'Full document'} · {trMs} ms
        </p>

        <div class="tr-out inner-fill">
          <div>{trResult?.translated_text || 'Type in the document to translate offline…'}</div>
          {#if trResult?.romaji}
            <div class="tr-rom">Romaji: {trResult.romaji}</div>
          {/if}
        </div>

        <div class="tr-btn-row">
          <button type="button" class="mini-btn inner-fill" onclick={onRefreshTr}>Refresh</button>
          <button
            type="button"
            class="orange-pop-cta tr-apply"
            disabled={!trResult?.translated_text}
            onclick={onAppendTr}
          >
            Append
          </button>
        </div>
      </div>
    {/if}
  </aside>
{/if}

<style>
  .inspector-drawer {
    width: 312px;
    flex-shrink: 0;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .insp-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 6px;
    gap: 4px;
  }
  .insp-tabs {
    display: flex;
    gap: 2px;
    flex: 1;
  }
  .insp-tab {
    flex: 1;
    padding: 6px 4px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }
  .insp-tab.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .close-btn {
    padding: 4px 8px;
    border-radius: 8px;
    color: var(--muted);
    font-size: 15px;
  }
  .insp-body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 10px;
  }
  .notes-body,
  .tr-body {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }
  .empty-msg {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .cmt-card {
    padding: 8px 10px;
    border-radius: 10px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cmt-card.resolved {
    opacity: 0.6;
  }
  .cmt-quote {
    margin: 0;
    padding-left: 8px;
    border-left: 2px solid var(--accent);
    font-size: 11px;
    color: var(--muted);
  }
  .cmt-text {
    margin: 0;
    font-size: 12px;
    color: var(--ink);
  }
  .cmt-actions {
    display: flex;
    gap: 6px;
  }
  .mini-btn {
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
  }
  .mini-btn.del {
    color: var(--danger-soft, #fca5a5);
  }
  .tr-lang-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .rib-sel {
    flex: 1;
    padding: 5px 7px;
    border-radius: 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .tr-scope {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
  }
  .tr-out {
    padding: 10px;
    border-radius: 10px;
    font-size: 12.5px;
    line-height: 1.5;
    min-height: 110px;
    white-space: pre-wrap;
  }
  .tr-rom {
    margin-top: 8px;
    font-size: 11px;
    color: var(--muted);
  }
  .tr-btn-row {
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  .tr-apply {
    padding: 5px 12px;
    border-radius: 9px;
    font-size: 11.5px;
  }
</style>

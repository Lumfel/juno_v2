<script lang="ts">
  import type {
    DialectCode,
    GrammarFinding,
    GrammarRegister,
    GrammarUiGroup,
    ReadabilityMetrics
  } from '../lib/bridge';

  interface Props {
    findings: GrammarFinding[];
    dialect: DialectCode;
    register?: GrammarRegister;
    readability: ReadabilityMetrics | null;
    elapsedMs?: string;
    ignoredCount?: number;
    activeFindingId?: string | null;
    onAccept: (finding: GrammarFinding, replacement: string) => void;
    onDismiss: (finding: GrammarFinding) => void;
    onAddDictionary?: (finding: GrammarFinding) => void;
    onRestoreIgnored?: () => void;
    onConvertDialect?: (target: DialectCode) => void;
    onChangeRegister?: (register: GrammarRegister) => void;
    onHoverFinding?: (finding: GrammarFinding | null) => void;
    onAskAiStrengthen?: () => void;
  }

  let {
    findings,
    dialect,
    register = 'formal',
    readability,
    elapsedMs = '0.0',
    ignoredCount = 0,
    activeFindingId = null,
    onAccept,
    onDismiss,
    onAddDictionary,
    onRestoreIgnored,
    onConvertDialect,
    onChangeRegister,
    onHoverFinding,
    onAskAiStrengthen
  }: Props = $props();

  let modeTab = $state<'proofread' | 'strengthen'>('proofread');
  let filterGroup = $state<'all' | GrammarUiGroup>('all');
  let expandedId = $state<string | null>(null);
  let menuOpenId = $state<string | null>(null);

  function groupOf(f: GrammarFinding): GrammarUiGroup {
    if (f.ui_group) return f.ui_group;
    if (f.category === 'spelling' || f.category === 'grammar') return 'grammar';
    if (f.category === 'dialect') return 'dialect';
    return 'clarity';
  }

  const counts = $derived.by(() => ({
    all: findings.length,
    grammar: findings.filter((f) => groupOf(f) === 'grammar').length,
    clarity: findings.filter((f) => groupOf(f) === 'clarity').length,
    delivery: findings.filter((f) => groupOf(f) === 'delivery').length,
    dialect: findings.filter((f) => groupOf(f) === 'dialect').length
  }));

  const displayedFindings = $derived.by(() => {
    const base =
      modeTab === 'strengthen'
        ? findings.filter((f) => {
            const g = groupOf(f);
            return g === 'clarity' || g === 'delivery';
          })
        : findings;
    if (filterGroup === 'all') return base;
    return base.filter((f) => groupOf(f) === filterGroup);
  });

  const resolvedExpandedId = $derived.by(() => {
    if (activeFindingId && displayedFindings.some((f) => f.id === activeFindingId)) {
      return activeFindingId;
    }
    if (expandedId && displayedFindings.some((f) => f.id === expandedId)) {
      return expandedId;
    }
    return displayedFindings[0]?.id ?? null;
  });

  function badgeText(n: number): string {
    return n > 99 ? '99+' : String(n);
  }
</script>

<div class="pr-root">
  <!-- Top Tabs: Proofread | Strengthen writing (matching Grammarly reference) -->
  <div class="pr-top-tabs">
    <button
      type="button"
      class="pr-top-tab"
      class:active={modeTab === 'proofread'}
      onclick={() => {
        modeTab = 'proofread';
        filterGroup = 'all';
      }}
    >
      Proofread
    </button>
    <button
      type="button"
      class="pr-top-tab"
      class:active={modeTab === 'strengthen'}
      onclick={() => {
        modeTab = 'strengthen';
        filterGroup = 'all';
      }}
    >
      Strengthen writing
    </button>
  </div>

  <!-- Category Filter Pills with Live Counts -->
  <div class="pr-pills">
    {#if modeTab === 'proofread'}
      <button
        type="button"
        class="pr-pill"
        class:active={filterGroup === 'all'}
        onclick={() => (filterGroup = 'all')}
      >
        <span>All</span>
        <span class="pill-cnt">{badgeText(counts.all)}</span>
      </button>
      <button
        type="button"
        class="pr-pill"
        class:active={filterGroup === 'grammar'}
        onclick={() => (filterGroup = 'grammar')}
      >
        <span>Grammar</span>
        <span class="pill-cnt">{badgeText(counts.grammar)}</span>
      </button>
    {/if}
    <button
      type="button"
      class="pr-pill"
      class:active={filterGroup === 'clarity'}
      onclick={() => (filterGroup = 'clarity')}
    >
      <span>Clarity</span>
      <span class="pill-cnt">{badgeText(counts.clarity)}</span>
    </button>
    <button
      type="button"
      class="pr-pill"
      class:active={filterGroup === 'delivery'}
      onclick={() => (filterGroup = 'delivery')}
    >
      <span>Delivery</span>
      <span class="pill-cnt">{badgeText(counts.delivery)}</span>
    </button>
    {#if modeTab === 'proofread' && counts.dialect > 0}
      <button
        type="button"
        class="pr-pill"
        class:active={filterGroup === 'dialect'}
        onclick={() => (filterGroup = 'dialect')}
      >
        <span>{dialect === 'en-US' ? 'UK→US' : 'US→UK'}</span>
        <span class="pill-cnt">{badgeText(counts.dialect)}</span>
      </button>
    {/if}
  </div>

  <!-- Readability & Dialect Quick Bar -->
  {#if readability}
    <div class="pr-meta-strip">
      <span><strong>{readability.words}</strong>w · Flesch <strong>{readability.flesch_reading_ease}</strong> ({readability.grade_label})</span>
      <span class="pr-ms">{elapsedMs} ms · 0 AI</span>
    </div>
  {/if}

  <div class="pr-util-row">
    {#if onChangeRegister}
      <div class="reg-toggle" role="group" aria-label="Writing register">
        <button
          type="button"
          class="reg-btn"
          class:active={register === 'formal'}
          onclick={() => onChangeRegister('formal')}
          title="Formal register: flags informal slang gently"
        >
          Formal
        </button>
        <button
          type="button"
          class="reg-btn"
          class:active={register === 'casual'}
          onclick={() => onChangeRegister('casual')}
          title="Casual / Creative register: accepts recognized generational slang & idioms"
        >
          Casual
        </button>
      </div>
    {/if}
    {#if onConvertDialect}
      <button
        type="button"
        class="util-link"
        onclick={() => onConvertDialect(dialect === 'en-US' ? 'en-GB' : 'en-US')}
      >
        Convert all to {dialect === 'en-US' ? 'en-GB' : 'en-US'}
      </button>
    {/if}
    {#if ignoredCount > 0 && onRestoreIgnored}
      <button type="button" class="util-link" onclick={onRestoreIgnored}>
        Restore ignored ({ignoredCount})
      </button>
    {/if}
  </div>

  {#if modeTab === 'strengthen' && onAskAiStrengthen}
    <button type="button" class="ai-strengthen-btn" onclick={onAskAiStrengthen}>
      Deep Rewrite with Juno AI →
    </button>
  {/if}

  <!-- Visual Diff Suggestion Cards -->
  {#if displayedFindings.length === 0}
    <div class="pr-empty">
      <strong>Looking sharp!</strong>
      <p>
        {modeTab === 'strengthen'
          ? 'No clarity or delivery suggestions for this text.'
          : `Zero findings for ${dialect}. Hover over any colored underline in the editor for instant fixes.`}
      </p>
    </div>
  {:else}
    <div class="pr-stack">
      {#each displayedFindings as f (f.id)}
        {@const isExpanded = resolvedExpandedId === f.id}
        {@const primary = f.replacements[0] ?? null}
        <div
          class="pr-card"
          class:expanded={isExpanded}
          role="region"
          aria-label={f.card_title || 'Suggestion'}
          onmouseenter={() => onHoverFinding?.(f)}
          onmouseleave={() => onHoverFinding?.(null)}
        >
          <button
            type="button"
            class="pr-card-head"
            onclick={() => (expandedId = isExpanded ? null : f.id)}
          >
            <span class="pr-ico" style="color: {f.color};" aria-hidden="true">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 20h9M16.5 3.5a2.12 2.12 0 113 3L7 19l-4 1 1-4L16.5 3.5z" />
              </svg>
            </span>
            <span class="pr-card-title">{f.card_title || 'Improve your text'}</span>
            <span class="pr-dot" style="background: {f.color};"></span>
          </button>

          {#if isExpanded}
            <div class="pr-sentence">
              {#if f.diff_ops && f.diff_ops.length > 0}
                {#each f.diff_ops as op, idx (idx)}
                  {#if op.op === 'delete'}
                    <del class="diff-del">{op.text}</del>
                  {:else if op.op === 'insert'}
                    <ins class="diff-ins">{op.text}</ins>
                  {:else if op.op === 'punct_insert'}
                    <ins class="diff-punct">{op.text}</ins>
                  {:else if op.op === 'highlight'}
                    <mark class="diff-mark">{op.text}</mark>
                  {:else}
                    <span>{op.text}</span>
                  {/if}
                {/each}
              {:else}
                <del class="diff-del">{f.original}</del>
                {#if primary}{' '}<ins class="diff-ins">{primary}</ins>{/if}
              {/if}
            </div>

            <p class="pr-explain">{f.message}</p>

            {#if f.replacements.length > 1}
              <div class="pr-alts">
                {#each f.replacements.slice(1, 4) as alt}
                  <button type="button" class="alt-chip" onclick={() => onAccept(f, alt)}>{alt}</button>
                {/each}
              </div>
            {/if}

            <div class="pr-actions">
              {#if primary !== null}
                <button type="button" class="accept-btn" onclick={() => onAccept(f, primary)}>Accept</button>
              {/if}
              <button type="button" class="dismiss-btn" onclick={() => onDismiss(f)}>Dismiss</button>

              <div class="more-wrap">
                <button
                  type="button"
                  class="more-btn"
                  onclick={() => (menuOpenId = menuOpenId === f.id ? null : f.id)}
                >
                  •••
                </button>
                {#if menuOpenId === f.id}
                  <div class="more-pop">
                    {#if onAddDictionary && (f.category === 'spelling' || f.category === 'dialect')}
                      <button
                        type="button"
                        onclick={() => {
                          menuOpenId = null;
                          onAddDictionary(f);
                        }}
                      >
                        + Add "{f.original}" to dictionary
                      </button>
                    {/if}
                    <button
                      type="button"
                      onclick={() => {
                        menuOpenId = null;
                        onDismiss(f);
                      }}
                    >
                      Dismiss suggestion
                    </button>
                  </div>
                {/if}
              </div>
            </div>
          {:else}
            <button
              type="button"
              class="pr-preview-line"
              onclick={() => (expandedId = f.id)}
            >
              {f.sentence_text || f.original}
            </button>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .pr-root {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .pr-top-tabs {
    display: flex;
    gap: 14px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
    padding-bottom: 2px;
  }
  .pr-top-tab {
    font-size: 12.5px;
    color: var(--muted);
    padding: 4px 0 7px;
    border-bottom: 2px solid transparent;
  }
  .pr-top-tab.active {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--accent);
  }
  .pr-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .pr-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(var(--bg-rgb), 0.25);
    color: var(--muted);
  }
  .pr-pill.active {
    border-color: var(--ink);
    color: var(--ink);
    font-weight: 600;
  }
  .pill-cnt {
    font-size: 10.5px;
    padding: 0 6px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.12);
    color: var(--ink);
  }
  .pr-meta-strip {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: var(--muted);
    padding: 6px 10px;
    border-radius: 10px;
    background: rgba(var(--bg-rgb), 0.26);
  }
  .pr-meta-strip strong {
    color: var(--ink);
  }
  .pr-ms {
    color: var(--accent);
  }
  .pr-util-row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
  }
  .util-link {
    font-size: 11px;
    color: var(--accent);
  }
  .ai-strengthen-btn {
    padding: 7px 12px;
    border-radius: 10px;
    font-size: 11.5px;
    color: var(--accent);
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    background: rgba(var(--brand-rgb), 0.18);
    text-align: center;
  }
  .pr-empty {
    padding: 14px;
    border-radius: 14px;
    background: rgba(var(--bg-rgb), 0.26);
    font-size: 12px;
    color: var(--muted);
  }
  .pr-empty strong {
    color: var(--ink);
    display: block;
    margin-bottom: 4px;
  }
  .pr-empty p {
    margin: 0;
  }
  .pr-stack {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }
  .pr-card {
    background: rgba(var(--panel-rgb), 0.72);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    border-radius: 14px;
    padding: 11px 13px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.18);
    transition: border-color 0.2s ease, background-color 0.2s ease;
  }
  .pr-card.expanded {
    border-color: rgba(var(--accent-rgb), 0.42);
    background: rgba(var(--panel-rgb), 0.88);
  }
  :global(html[data-scheme='light']) .pr-card {
    background: rgba(255, 255, 255, 0.62);
    border-color: rgba(var(--accent-rgb), 0.26);
    box-shadow: 0 4px 14px rgba(16, 32, 51, 0.08);
  }
  :global(html[data-scheme='light']) .pr-card.expanded {
    background: rgba(255, 255, 255, 0.82);
  }
  .pr-card-head {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    text-align: left;
    color: var(--ink);
  }
  .pr-ico {
    display: inline-flex;
  }
  .pr-card-title {
    font-size: 12.5px;
    font-weight: 600;
    color: var(--ink);
  }
  .pr-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-left: auto;
  }
  .pr-preview-line {
    text-align: left;
    font-size: 12px;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pr-sentence {
    font-size: 13px;
    line-height: 1.58;
    color: var(--ink);
    word-break: break-word;
  }
  .diff-del {
    background: rgba(239, 68, 68, 0.22);
    color: #fca5a5;
    text-decoration: line-through;
    padding: 1px 4px;
    border-radius: 4px;
  }
  .diff-ins {
    background: rgba(var(--brand-rgb), 0.34);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    text-decoration: none;
    font-weight: 600;
    padding: 1px 5px;
    border-radius: 4px;
  }
  .diff-punct {
    display: inline-block;
    background: rgba(var(--brand-rgb), 0.28);
    color: var(--accent);
    border: 1.5px solid var(--accent);
    text-decoration: none;
    font-weight: 700;
    padding: 0 3px;
    margin: 0 1px;
    border-radius: 4px;
    line-height: 1.2;
  }
  .diff-mark {
    background: rgba(168, 85, 247, 0.26);
    color: #e9d5ff;
    padding: 1px 4px;
    border-radius: 4px;
  }
  :global(html[data-scheme='light']) .diff-del {
    background: rgba(220, 38, 38, 0.14);
    color: #b91c1c;
  }
  :global(html[data-scheme='light']) .diff-ins {
    background: rgba(var(--brand-rgb), 0.16);
    color: var(--brand);
    border-color: rgba(var(--brand-rgb), 0.3);
  }
  :global(html[data-scheme='light']) .diff-mark {
    background: rgba(126, 34, 206, 0.14);
    color: #6b21a8;
  }
  .pr-explain {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .pr-alts {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .alt-chip {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.38);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
  }
  .alt-chip:hover {
    border-color: var(--accent);
  }
  .pr-actions {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .accept-btn {
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 12px;
    font-weight: 600;
    padding: 6px 15px;
    border-radius: 999px;
    box-shadow: 0 4px 12px rgba(var(--brand-rgb), 0.32);
    transition: filter 0.15s ease, transform 0.15s ease;
  }
  .accept-btn:hover {
    filter: brightness(1.12);
    transform: translateY(-1px);
  }
  .dismiss-btn {
    font-size: 12px;
    color: var(--muted);
    padding: 5px 9px;
    border-radius: 999px;
  }
  .dismiss-btn:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .more-wrap {
    position: relative;
    margin-left: auto;
  }
  .more-btn {
    color: var(--muted);
    font-size: 13px;
    padding: 4px 7px;
    border-radius: 8px;
    letter-spacing: 0.08em;
  }
  .more-btn:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .more-pop {
    position: absolute;
    right: 0;
    bottom: calc(100% + 5px);
    min-width: 195px;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    border-radius: 12px;
    padding: 4px;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.34);
    display: flex;
    flex-direction: column;
    z-index: 20;
  }
  .more-pop button {
    text-align: left;
    font-size: 11.5px;
    color: var(--ink);
    padding: 6px 8px;
    border-radius: 8px;
  }
  .more-pop button:hover {
    background: rgba(var(--accent-rgb), 0.14);
  }
  .reg-toggle {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.35);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    gap: 2px;
  }
  .reg-btn {
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--muted);
    transition: background 0.15s ease, color 0.15s ease;
  }
  .reg-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
</style>

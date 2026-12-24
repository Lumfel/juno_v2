<script lang="ts">
  interface Props {
    open: boolean;
    findQuery: string;
    replaceQuery: string;
    caseSensitive: boolean;
    wholeWord: boolean;
    matchCount: number;
    activeMatchIdx: number;
    placeholder?: string;
    onFindChange: (q: string) => void;
    onReplaceChange: (r: string) => void;
    onToggleCase: () => void;
    onToggleWholeWord: () => void;
    onFindPrev: () => void;
    onFindNext: () => void;
    onReplaceOne: () => void;
    onReplaceAll: () => void;
    onClose: () => void;
  }

  let {
    open,
    findQuery,
    replaceQuery,
    caseSensitive,
    wholeWord,
    matchCount,
    activeMatchIdx,
    placeholder = 'Find in document…',
    onFindChange,
    onReplaceChange,
    onToggleCase,
    onToggleWholeWord,
    onFindPrev,
    onFindNext,
    onReplaceOne,
    onReplaceAll,
    onClose
  }: Props = $props();
</script>

{#if open}
  <div class="fr-bar hairline-b no-print" role="search" aria-label="Find and Replace">
    <div class="fr-group">
      <input
        type="text"
        class="fr-inp inner-fill"
        value={findQuery}
        {placeholder}
        oninput={(e) => onFindChange((e.currentTarget as HTMLInputElement).value)}
        onkeydown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            if (e.shiftKey) onFindPrev();
            else onFindNext();
          } else if (e.key === 'Escape') {
            onClose();
          }
        }}
        aria-label="Find text"
      />
      <button
        type="button"
        class="fr-opt inner-fill"
        class:active={caseSensitive}
        onclick={onToggleCase}
        title="Match case"
        aria-label="Match case"
      >
        Aa
      </button>
      <button
        type="button"
        class="fr-opt inner-fill"
        class:active={wholeWord}
        onclick={onToggleWholeWord}
        title="Whole word"
        aria-label="Match whole word"
      >
        ab
      </button>
      <span class="fr-count">
        {matchCount > 0 ? `${activeMatchIdx + 1}/${matchCount}` : '0'}
      </span>
      <button type="button" class="fr-btn inner-fill" disabled={matchCount === 0} onclick={onFindPrev} title="Previous match (Shift+Enter)" aria-label="Previous match">↑</button>
      <button type="button" class="fr-btn inner-fill" disabled={matchCount === 0} onclick={onFindNext} title="Next match (Enter)" aria-label="Next match">↓</button>
    </div>

    <div class="fr-group">
      <input
        type="text"
        class="fr-inp inner-fill"
        value={replaceQuery}
        placeholder="Replace with…"
        oninput={(e) => onReplaceChange((e.currentTarget as HTMLInputElement).value)}
        onkeydown={(e) => {
          if (e.key === 'Escape') onClose();
        }}
        aria-label="Replace text"
      />
      <button type="button" class="fr-btn inner-fill" disabled={matchCount === 0} onclick={onReplaceOne} title="Replace active match">Replace</button>
      <button type="button" class="fr-btn inner-fill" disabled={matchCount === 0} onclick={onReplaceAll} title="Replace all matches">All</button>
      <button type="button" class="fr-btn inner-fill" onclick={onClose} title="Close Find & Replace (Esc)" aria-label="Close Find and Replace">×</button>
    </div>
  </div>
{/if}

<style>
  .fr-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    padding: 6px 12px;
    background: rgba(var(--bg-rgb), 0.24);
  }
  .fr-group {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .fr-inp {
    width: 184px;
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .fr-opt,
  .fr-btn {
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .fr-opt.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 700;
  }
  .fr-btn:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .fr-count {
    font-size: 11px;
    color: var(--muted);
    min-width: 34px;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
</style>

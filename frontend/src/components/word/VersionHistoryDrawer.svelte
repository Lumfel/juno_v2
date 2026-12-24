<script lang="ts">
  import type { DocumentVersion } from '../../lib/bridge';

  interface Props {
    open: boolean;
    versions: DocumentVersion[];
    currentText?: string;
    onSaveCheckpoint: () => void;
    onRestore: (v: DocumentVersion) => void;
    onClose: () => void;
  }

  let { open, versions, currentText = '', onSaveCheckpoint, onRestore, onClose }: Props = $props();

  let compareId = $state<number | null>(null);

  const comparedVersion = $derived<DocumentVersion | null>(
    compareId !== null ? versions.find((v) => v.id === compareId) ?? null : null
  );

  interface DiffLine {
    left: string;
    right: string;
    leftKind: 'same' | 'del' | 'empty';
    rightKind: 'same' | 'add' | 'empty';
  }

  // Deterministic line-level LCS side-by-side diff (100% offline)
  function computeSideBySideDiff(oldText: string, newText: string): DiffLine[] {
    const a = (oldText || '').split(/\r?\n/);
    const b = (newText || '').split(/\r?\n/);
    const m = Math.min(a.length, 300);
    const n = Math.min(b.length, 300);

    const dp: number[][] = Array.from({ length: m + 1 }, () => new Array<number>(n + 1).fill(0));
    for (let i = m - 1; i >= 0; i--) {
      for (let j = n - 1; j >= 0; j--) {
        if (a[i] === b[j]) dp[i][j] = dp[i + 1][j + 1] + 1;
        else dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }

    const out: DiffLine[] = [];
    let i = 0;
    let j = 0;
    while (i < m || j < n) {
      if (i < m && j < n && a[i] === b[j]) {
        out.push({ left: a[i], right: b[j], leftKind: 'same', rightKind: 'same' });
        i++;
        j++;
      } else if (i < m && (j >= n || dp[i + 1][j] >= dp[i][j + 1])) {
        out.push({ left: a[i], right: '', leftKind: 'del', rightKind: 'empty' });
        i++;
      } else {
        out.push({ left: '', right: b[j], leftKind: 'empty', rightKind: 'add' });
        j++;
      }
    }
    return out;
  }

  const diffRows = $derived<DiffLine[]>(
    comparedVersion ? computeSideBySideDiff(comparedVersion.plain_text || '', currentText) : []
  );

  const diffStats = $derived.by(() => {
    let added = 0;
    let removed = 0;
    for (const r of diffRows) {
      if (r.rightKind === 'add') added++;
      if (r.leftKind === 'del') removed++;
    }
    return { added, removed };
  });
</script>

{#if open}
  <div class="ver-drawer hairline-b no-print">
    <div class="ver-head">
      <div class="ver-left">
        <strong>Version History</strong>
        <button type="button" class="ver-btn inner-fill" onclick={onSaveCheckpoint}>+ Checkpoint</button>
      </div>
      <button type="button" class="ver-btn inner-fill" onclick={onClose} aria-label="Close version history">×</button>
    </div>

    {#if versions.length === 0}
      <p class="ver-empty">No checkpoints yet.</p>
    {:else}
      <div class="ver-list">
        {#each versions as v (v.id)}
          <div class="ver-row inner-fill" class:active={compareId === v.id}>
            <div class="ver-info">
              <span class="ver-lbl">{v.label}</span>
              <span class="ver-meta">{v.word_count}w · {v.created_at.replace('T', ' ').slice(0, 16)}</span>
            </div>
            <div class="ver-acts">
              <button
                type="button"
                class="ver-btn inner-fill"
                class:is-on={compareId === v.id}
                onclick={() => (compareId = compareId === v.id ? null : v.id)}
                title="Preview side-by-side diff against current document"
              >
                {compareId === v.id ? 'Hide Diff' : 'Diff'}
              </button>
              <button type="button" class="ver-btn inner-fill" onclick={() => onRestore(v)}>Restore</button>
            </div>
          </div>
        {/each}
      </div>
    {/if}

    {#if comparedVersion}
      <div class="diff-shell inner-fill">
        <div class="diff-bar hairline-b">
          <span>Checkpoint: <strong>{comparedVersion.label}</strong></span>
          <span class="diff-stat">
            <span class="st-del">−{diffStats.removed}</span>
            <span class="st-add">+{diffStats.added}</span>
          </span>
          <span>Current Document</span>
        </div>
        <div class="diff-grid">
          {#each diffRows as row, idx (idx)}
            <div class="diff-cell kind-{row.leftKind}">
              <span class="diff-ln">{row.leftKind === 'del' ? '−' : ' '}</span>
              <span class="diff-txt">{row.left || '\u00a0'}</span>
            </div>
            <div class="diff-cell kind-{row.rightKind}">
              <span class="diff-ln">{row.rightKind === 'add' ? '+' : ' '}</span>
              <span class="diff-txt">{row.right || '\u00a0'}</span>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </div>
{/if}

<style>
  .ver-drawer {
    padding: 8px 14px;
    background: rgba(var(--bg-rgb), 0.22);
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 360px;
    overflow-y: auto;
  }
  .ver-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 12.5px;
  }
  .ver-left,
  .ver-acts {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .ver-btn {
    padding: 4px 9px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .ver-btn.is-on {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .ver-empty {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .ver-list {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .ver-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 5px 10px;
    border-radius: 9px;
    gap: 10px;
  }
  .ver-row.active {
    box-shadow: inset 0 0 0 1px var(--brand);
  }
  .ver-info {
    display: flex;
    flex-direction: column;
  }
  .ver-lbl {
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
  }
  .ver-meta {
    font-size: 10.5px;
    color: var(--muted);
  }
  .diff-shell {
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid rgba(var(--accent-rgb), 0.24);
  }
  .diff-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 5px 10px;
    font-size: 11px;
    color: var(--muted);
  }
  .diff-stat {
    display: inline-flex;
    gap: 8px;
    font-family: Consolas, monospace;
    font-weight: 700;
  }
  .st-del {
    color: #ef4444;
  }
  .st-add {
    color: #10b981;
  }
  .diff-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    max-height: 170px;
    overflow-y: auto;
    font-family: Consolas, 'Segoe UI', monospace;
    font-size: 11px;
    line-height: 1.45;
  }
  .diff-cell {
    display: flex;
    gap: 6px;
    padding: 2px 8px;
    border-right: 1px solid rgba(var(--accent-rgb), 0.14);
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.08);
    color: var(--ink);
    white-space: pre-wrap;
    word-break: break-word;
  }
  .diff-cell.kind-del {
    background: rgba(239, 68, 68, 0.16);
  }
  .diff-cell.kind-add {
    background: rgba(16, 185, 129, 0.16);
  }
  .diff-cell.kind-empty {
    opacity: 0.35;
  }
  .diff-ln {
    width: 10px;
    flex-shrink: 0;
    opacity: 0.75;
    user-select: none;
  }
  .diff-txt {
    flex: 1;
    min-width: 0;
  }
</style>

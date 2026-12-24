<script lang="ts">
  import { portal } from '../../lib/portal';
  import { escapeHtml } from '../../lib/sanitizeHtml';
  import type { DocumentVersion, WordDocument } from '../../lib/bridge';

  interface Props {
    open: boolean;
    documents: WordDocument[];
    activeDocId: number | null;
    activeTitle: string;
    activePlainText: string;
    versions: DocumentVersion[];
    onCreateRedlinedCopy: (title: string, redlinedHtml: string) => void;
    onClose: () => void;
  }

  let {
    open,
    documents,
    activeDocId,
    activeTitle,
    activePlainText,
    versions,
    onCreateRedlinedCopy,
    onClose
  }: Props = $props();

  let compareMode = $state<'versions' | 'documents'>('documents');
  let leftKey = $state('');
  let rightKey = $state('current');
  let viewStyle = $state<'side_by_side' | 'inline'>('side_by_side');

  interface DiffToken {
    kind: 'eq' | 'add' | 'del';
    text: string;
  }

  $effect(() => {
    if (open) {
      if (versions.length > 0 && compareMode === 'versions') {
        leftKey = `ver:${versions[0].id}`;
        rightKey = 'current';
      } else {
        const other = documents.find((d) => d.id !== activeDocId);
        leftKey = other ? `doc:${other.id}` : (activeDocId !== null ? `doc:${activeDocId}` : 'current');
        rightKey = 'current';
      }
    }
  });

  function resolveSource(key: string): { label: string; text: string } {
    if (key === 'current') {
      return { label: `${activeTitle || 'Current Document'} (Current)`, text: activePlainText };
    }
    if (key.startsWith('ver:')) {
      const vid = Number(key.slice(4));
      const v = versions.find((item) => item.id === vid);
      return v
        ? { label: `${v.label} (${v.created_at.slice(0, 16).replace('T', ' ')})`, text: v.plain_text }
        : { label: 'Version', text: '' };
    }
    if (key.startsWith('doc:')) {
      const did = Number(key.slice(4));
      const d = documents.find((item) => item.id === did);
      return d ? { label: d.title, text: d.plain_text } : { label: 'Document', text: '' };
    }
    return { label: 'None', text: '' };
  }

  // Deterministic word-level LCS diff (100% offline, capped cleanly for large docs)
  function computeWordDiff(oldText: string, newText: string): DiffToken[] {
    const a = (oldText || '').split(/(\s+)/).filter((t) => t.length > 0).slice(0, 1400);
    const b = (newText || '').split(/(\s+)/).filter((t) => t.length > 0).slice(0, 1400);
    const n = a.length;
    const m = b.length;
    if (n === 0 && m === 0) return [];
    if (n === 0) return [{ kind: 'add', text: b.join('') }];
    if (m === 0) return [{ kind: 'del', text: a.join('') }];

    // Trim common prefix & suffix to keep DP matrix tiny and instant
    let start = 0;
    while (start < n && start < m && a[start] === b[start]) start += 1;
    let endA = n - 1;
    let endB = m - 1;
    while (endA >= start && endB >= start && a[endA] === b[endB]) {
      endA -= 1;
      endB -= 1;
    }

    const prefix: DiffToken[] = start > 0 ? [{ kind: 'eq', text: a.slice(0, start).join('') }] : [];
    const suffix: DiffToken[] = endA + 1 < n ? [{ kind: 'eq', text: a.slice(endA + 1).join('') }] : [];

    const midA = a.slice(start, endA + 1);
    const midB = b.slice(start, endB + 1);
    const la = midA.length;
    const lb = midB.length;

    const midTokens: DiffToken[] = [];
    if (la * lb > 350_000) {
      // Fallback for massive divergent blocks: paragraph-level comparison
      if (la > 0) midTokens.push({ kind: 'del', text: midA.join('') });
      if (lb > 0) midTokens.push({ kind: 'add', text: midB.join('') });
    } else {
      const dp: Int32Array[] = Array.from({ length: la + 1 }, () => new Int32Array(lb + 1));
      for (let i = la - 1; i >= 0; i -= 1) {
        for (let j = lb - 1; j >= 0; j -= 1) {
          if (midA[i] === midB[j]) dp[i][j] = dp[i + 1][j + 1] + 1;
          else dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
        }
      }
      let i = 0;
      let j = 0;
      while (i < la && j < lb) {
        if (midA[i] === midB[j]) {
          midTokens.push({ kind: 'eq', text: midA[i] });
          i += 1;
          j += 1;
        } else if (dp[i + 1][j] >= dp[i][j + 1]) {
          midTokens.push({ kind: 'del', text: midA[i] });
          i += 1;
        } else {
          midTokens.push({ kind: 'add', text: midB[j] });
          j += 1;
        }
      }
      while (i < la) midTokens.push({ kind: 'del', text: midA[i++] });
      while (j < lb) midTokens.push({ kind: 'add', text: midB[j++] });
    }

    // Coalesce adjacent tokens of same kind
    const merged: DiffToken[] = [];
    for (const tok of [...prefix, ...midTokens, ...suffix]) {
      const prev = merged[merged.length - 1];
      if (prev && prev.kind === tok.kind) prev.text += tok.text;
      else merged.push({ ...tok });
    }
    return merged;
  }

  const leftSrc = $derived(resolveSource(leftKey));
  const rightSrc = $derived(resolveSource(rightKey));
  const diffTokens = $derived(computeWordDiff(leftSrc.text, rightSrc.text));

  const diffStats = $derived.by(() => {
    let added = 0;
    let removed = 0;
    for (const t of diffTokens) {
      const words = t.text.trim() ? t.text.trim().split(/\s+/).length : 0;
      if (t.kind === 'add') added += words;
      else if (t.kind === 'del') removed += words;
    }
    return { added, removed };
  });

  function buildRedlinedHtml(): string {
    const nowIso = new Date().toISOString();
    const parts = diffTokens.map((t) => {
      const esc = escapeHtml(t.text).replace(/\n/g, '<br />');
      if (t.kind === 'add') {
        return `<ins class="doc-ins" data-author="Compare" data-ts="${nowIso}">${esc}</ins>`;
      }
      if (t.kind === 'del') {
        return `<del class="doc-del" data-author="Compare" data-ts="${nowIso}">${esc}</del>`;
      }
      return esc;
    });
    return `<p>${parts.join('')}</p>`;
  }
</script>

{#if open}
  <div use:portal class="dc-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="dc-backdrop" onclick={onClose}>
      <div
        class="dc-modal aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Document Compare"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="dc-head hairline-b">
          <div>
            <strong>Document Compare (Offline Redline)</strong>
            <small>Compare two saved documents or version checkpoints side-by-side with inline additions &amp; deletions</small>
          </div>
          <button type="button" class="dc-btn inner-fill" onclick={onClose}>×</button>
        </div>

        <div class="dc-toolbar hairline-b">
          <div class="dc-seg">
            <button
              type="button"
              class="dc-btn inner-fill"
              class:active={compareMode === 'documents'}
              onclick={() => (compareMode = 'documents')}
            >Documents</button>
            <button
              type="button"
              class="dc-btn inner-fill"
              class:active={compareMode === 'versions'}
              onclick={() => (compareMode = 'versions')}
            >Versions ({versions.length})</button>
          </div>

          <div class="dc-pickers">
            <select class="dc-sel inner-fill" bind:value={leftKey} aria-label="Original document or version">
              {#if compareMode === 'versions'}
                {#each versions as v (v.id)}
                  <option value="ver:{v.id}">{v.label} ({v.word_count}w)</option>
                {/each}
                <option value="current">Current Draft</option>
              {:else}
                {#each documents as d (d.id)}
                  <option value="doc:{d.id}">{d.title} ({d.word_count}w)</option>
                {/each}
              {/if}
            </select>
            <span class="dc-vs">vs</span>
            <select class="dc-sel inner-fill" bind:value={rightKey} aria-label="Revised document or version">
              <option value="current">Current Draft ({activeTitle})</option>
              {#if compareMode === 'versions'}
                {#each versions as v (v.id)}
                  <option value="ver:{v.id}">{v.label} ({v.word_count}w)</option>
                {/each}
              {:else}
                {#each documents as d (d.id)}
                  <option value="doc:{d.id}">{d.title} ({d.word_count}w)</option>
                {/each}
              {/if}
            </select>
          </div>

          <div class="dc-seg">
            <button
              type="button"
              class="dc-btn inner-fill"
              class:active={viewStyle === 'side_by_side'}
              onclick={() => (viewStyle = 'side_by_side')}
            >Side-by-Side</button>
            <button
              type="button"
              class="dc-btn inner-fill"
              class:active={viewStyle === 'inline'}
              onclick={() => (viewStyle = 'inline')}
            >Inline Redline</button>
          </div>
        </div>

        <div class="dc-stats">
          <span class="st-add">+{diffStats.added} words added</span>
          <span class="st-del">−{diffStats.removed} words removed</span>
        </div>

        <div class="dc-body">
          {#if viewStyle === 'side_by_side'}
            <div class="dc-sbs">
              <div class="dc-pane">
                <div class="dc-pane-h">Original · {leftSrc.label}</div>
                <div class="dc-pane-txt">
                  {#each diffTokens as tok}
                    {#if tok.kind === 'del'}
                      <del class="diff-del">{tok.text}</del>
                    {:else if tok.kind === 'eq'}
                      <span>{tok.text}</span>
                    {/if}
                  {/each}
                </div>
              </div>
              <div class="dc-pane">
                <div class="dc-pane-h">Revised · {rightSrc.label}</div>
                <div class="dc-pane-txt">
                  {#each diffTokens as tok}
                    {#if tok.kind === 'add'}
                      <ins class="diff-add">{tok.text}</ins>
                    {:else if tok.kind === 'eq'}
                      <span>{tok.text}</span>
                    {/if}
                  {/each}
                </div>
              </div>
            </div>
          {:else}
            <div class="dc-pane single">
              <div class="dc-pane-h">Combined Redline · {leftSrc.label} → {rightSrc.label}</div>
              <div class="dc-pane-txt">
                {#each diffTokens as tok}
                  {#if tok.kind === 'add'}
                    <ins class="diff-add">{tok.text}</ins>
                  {:else if tok.kind === 'del'}
                    <del class="diff-del">{tok.text}</del>
                  {:else}
                    <span>{tok.text}</span>
                  {/if}
                {/each}
              </div>
            </div>
          {/if}
        </div>

        <div class="dc-foot hairline-t">
          <button type="button" class="dc-btn inner-fill" onclick={onClose}>Close</button>
          <button
            type="button"
            class="orange-pop-cta dc-cta"
            disabled={diffStats.added === 0 && diffStats.removed === 0}
            onclick={() => {
              onCreateRedlinedCopy(`${activeTitle || 'Document'} (Redline Compare)`, buildRedlinedHtml());
              onClose();
            }}
          >
            ✦ Create Redlined Copy
          </button>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .dc-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
  }
  .dc-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.66);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .dc-modal {
    width: min(920px, 96vw);
    max-height: 88vh;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
  }
  .dc-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .dc-head strong {
    display: block;
    font-size: 14px;
  }
  .dc-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .dc-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 8px 16px;
    flex-wrap: wrap;
  }
  .dc-seg,
  .dc-pickers {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .dc-vs {
    font-size: 11px;
    color: var(--muted);
    font-weight: 700;
  }
  .dc-sel {
    max-width: 210px;
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .dc-stats {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 6px 16px;
    font-size: 11.5px;
    font-weight: 700;
  }
  .st-add {
    color: #10b981;
  }
  .st-del {
    color: #ef4444;
  }
  .dc-body {
    flex: 1;
    overflow-y: auto;
    padding: 0 16px 14px;
  }
  .dc-sbs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .dc-pane {
    border-radius: 10px;
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    background: #ffffff;
    color: #111827;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .dc-pane-h {
    padding: 6px 10px;
    font-size: 11px;
    font-weight: 700;
    background: #f1f5f9;
    color: #334155;
    border-bottom: 1px solid #e2e8f0;
  }
  .dc-pane-txt {
    padding: 12px 14px;
    font-size: 12.5px;
    line-height: 1.6;
    white-space: pre-wrap;
    max-height: 360px;
    overflow-y: auto;
  }
  .diff-add {
    background: rgba(16, 185, 129, 0.2);
    color: #065f46;
    text-decoration: underline;
    border-radius: 2px;
  }
  .diff-del {
    background: rgba(239, 68, 68, 0.18);
    color: #991b1b;
    text-decoration: line-through;
    border-radius: 2px;
  }
  .dc-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;
  }
  .dc-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .dc-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .dc-cta {
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 700;
  }
</style>

<script module lang="ts">
  export interface QuickInsertItem {
    id: string;
    label: string;
    description: string;
    icon: string;
    keywords?: string[];
    shortcut?: string;
  }
</script>

<script lang="ts">
  import { portal } from '../../lib/portal';

  interface Props {
    open: boolean;
    x: number;
    y: number;
    title?: string;
    items: QuickInsertItem[];
    onSelect: (item: QuickInsertItem) => void;
    onClose: () => void;
  }

  let { open, x, y, title = 'Quick Insert', items, onSelect, onClose }: Props = $props();

  let query = $state('');
  let activeIdx = $state(0);
  let inputEl = $state<HTMLInputElement | null>(null);
  let menuEl = $state<HTMLDivElement | null>(null);

  const filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter((it) => {
      if (it.label.toLowerCase().includes(q)) return true;
      if (it.description.toLowerCase().includes(q)) return true;
      if (it.id.toLowerCase().includes(q)) return true;
      return (it.keywords ?? []).some((k) => k.toLowerCase().includes(q));
    });
  });

  const clampedPos = $derived.by(() => {
    const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const vh = typeof window !== 'undefined' ? window.innerHeight : 800;
    const w = 310;
    const h = 360;
    return {
      left: Math.max(12, Math.min(vw - w - 12, Math.round(x))),
      top: Math.max(12, Math.min(vh - h - 12, Math.round(y)))
    };
  });

  $effect(() => {
    if (open) {
      query = '';
      activeIdx = 0;
      queueMicrotask(() => inputEl?.focus());
    }
  });

  $effect(() => {
    if (activeIdx >= filtered.length) {
      activeIdx = Math.max(0, filtered.length - 1);
    }
  });

  function handleKeydown(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      onClose();
      return;
    }
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      e.stopPropagation();
      if (filtered.length > 0) activeIdx = (activeIdx + 1) % filtered.length;
      return;
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      e.stopPropagation();
      if (filtered.length > 0) activeIdx = (activeIdx - 1 + filtered.length) % filtered.length;
      return;
    }
    if (e.key === 'Enter') {
      e.preventDefault();
      e.stopPropagation();
      const chosen = filtered[activeIdx];
      if (chosen) onSelect(chosen);
    }
  }

  function handleBackdropDown(e: MouseEvent) {
    if (!open) return;
    if (menuEl && !menuEl.contains(e.target as Node)) {
      onClose();
    }
  }
</script>

<svelte:window onmousedown={handleBackdropDown} />

{#if open}
  <div
    bind:this={menuEl}
    class="qip-panel aerogel-rain"
    use:portal
    style="left:{clampedPos.left}px; top:{clampedPos.top}px;"
    role="dialog"
    aria-label={title}
    tabindex="-1"
    onkeydown={handleKeydown}
  >
    <div class="qip-head hairline-b">
      <span class="qip-slash">/</span>
      <input
        bind:this={inputEl}
        type="text"
        class="qip-inp"
        bind:value={query}
        placeholder="{title} — type to filter…"
        aria-label="Filter insert commands"
      />
      <kbd class="qip-esc">Esc</kbd>
    </div>

    <div class="qip-list" role="listbox" aria-label={title}>
      {#each filtered as item, idx (item.id)}
        <button
          type="button"
          class="qip-row"
          class:active={idx === activeIdx}
          role="option"
          aria-selected={idx === activeIdx}
          onmouseenter={() => (activeIdx = idx)}
          onclick={() => onSelect(item)}
        >
          <span class="qip-ic" aria-hidden="true">{item.icon}</span>
          <span class="qip-meta">
            <strong class="qip-lbl">{item.label}</strong>
            <span class="qip-desc">{item.description}</span>
          </span>
          {#if item.shortcut}
            <kbd class="qip-kbd">{item.shortcut}</kbd>
          {/if}
        </button>
      {/each}
      {#if filtered.length === 0}
        <div class="qip-empty">No matching blocks for "{query}"</div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .qip-panel {
    position: fixed;
    z-index: 9550;
    width: 310px;
    max-height: 360px;
    border-radius: 13px;
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    backdrop-filter: blur(18px);
    color: var(--ink);
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.36);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .qip-head {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 10px;
  }
  .qip-slash {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    background: var(--brand);
    color: var(--brand-ink);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 800;
    flex-shrink: 0;
  }
  .qip-inp {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    outline: none;
    font-size: 12.5px;
    color: var(--ink);
  }
  .qip-inp::placeholder {
    color: var(--muted);
  }
  .qip-esc,
  .qip-kbd {
    font-size: 10px;
    padding: 1px 5px;
    border-radius: 5px;
    border: 1px solid var(--line);
    color: var(--muted);
    font-family: inherit;
    flex-shrink: 0;
  }
  .qip-list {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    padding: 5px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .qip-row {
    width: 100%;
    flex-shrink: 0;
    text-align: left;
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 7px 8px;
    border-radius: 9px;
    background: transparent;
    border: 1px solid transparent;
    color: var(--ink);
    cursor: pointer;
  }
  .qip-row.active,
  .qip-row:hover {
    background: rgba(var(--accent-rgb, 249, 115, 22), 0.14);
    border-color: rgba(var(--accent-rgb, 249, 115, 22), 0.38);
  }
  .qip-ic {
    width: 26px;
    height: 26px;
    border-radius: 7px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: rgba(128, 128, 128, 0.14);
    font-size: 13px;
    flex-shrink: 0;
  }
  .qip-meta {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
  .qip-lbl {
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.2;
  }
  .qip-desc {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .qip-empty {
    padding: 18px 10px;
    text-align: center;
    font-size: 12px;
    color: var(--muted);
  }
</style>

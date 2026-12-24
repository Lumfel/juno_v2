<script lang="ts">
  import { portal } from '../../lib/portal';
  import {
    OFFLINE_ICONS,
    OFFLINE_ICON_CATEGORIES,
    type OfflineIconCategory,
    type OfflineIconDef
  } from '../../lib/offlineIcons';

  interface Props {
    open: boolean;
    defaultColor?: string;
    onSelect: (icon: OfflineIconDef, color: string) => void;
    onClose: () => void;
  }

  let { open, defaultColor = '#2E75B6', onSelect, onClose }: Props = $props();

  let query = $state('');
  let category = $state<'all' | OfflineIconCategory>('all');
  let color = $state('#2E75B6');
  let searchEl = $state<HTMLInputElement | null>(null);

  const SWATCHES = ['#2E75B6', '#F97316', '#10B981', '#8B5CF6', '#EF4444', '#EAB308', '#0F172A', '#F8FAFC'];

  $effect(() => {
    if (open) {
      color = /^#[0-9a-fA-F]{6}$/.test(defaultColor) ? defaultColor : '#2E75B6';
      query = '';
      category = 'all';
      queueMicrotask(() => searchEl?.focus());
    }
  });

  const filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return OFFLINE_ICONS.filter((ic) => {
      if (category !== 'all' && ic.category !== category) return false;
      if (!q) return true;
      return (
        ic.label.toLowerCase().includes(q) ||
        ic.id.toLowerCase().includes(q) ||
        ic.tags.some((t) => t.includes(q))
      );
    });
  });

  function handleKeydown(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      onClose();
    }
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="icon-modal-backdrop" use:portal onclick={onClose}>
    <div
      class="icon-modal aerogel-rain"
      role="dialog"
      aria-modal="true"
      aria-label="Offline SVG Icon Picker"
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
    >
      <div class="im-head hairline-b">
        <div>
          <h3 class="font-juno-serif">Offline SVG Icons</h3>
          <p class="im-sub">{OFFLINE_ICONS.length} crisp vector icons · 100% offline</p>
        </div>
        <button type="button" class="im-close inner-fill" onclick={onClose} aria-label="Close">✕</button>
      </div>

      <div class="im-controls hairline-b">
        <input
          bind:this={searchEl}
          type="text"
          class="im-search inner-fill"
          bind:value={query}
          placeholder="Search icons (e.g. star, rocket, chart, lock)…"
          aria-label="Search offline icons"
        />
        <div class="im-cats">
          {#each OFFLINE_ICON_CATEGORIES as cat (cat.id)}
            <button
              type="button"
              class="im-cat inner-fill"
              class:active={category === cat.id}
              onclick={() => (category = cat.id)}
            >
              {cat.label}
            </button>
          {/each}
        </div>
        <div class="im-colors">
          <span class="im-col-lbl">Stroke</span>
          {#each SWATCHES as sw}
            <button
              type="button"
              class="im-sw"
              class:active={color.toLowerCase() === sw.toLowerCase()}
              style="background:{sw};"
              title={sw}
              aria-label="Icon color {sw}"
              onclick={() => (color = sw)}
            ></button>
          {/each}
          <input type="color" class="im-col-inp" bind:value={color} title="Custom icon color" aria-label="Custom icon color" />
        </div>
      </div>

      <div class="im-grid">
        {#each filtered as ic (ic.id)}
          <button
            type="button"
            class="im-tile inner-fill"
            title={ic.label}
            onclick={() => onSelect(ic, color)}
          >
            <svg
              class="im-svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke={color}
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              {@html ic.body}
            </svg>
            <span class="im-lbl">{ic.label}</span>
          </button>
        {/each}
        {#if filtered.length === 0}
          <div class="im-empty">No matching icons for "{query}".</div>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .icon-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 9600;
    background: rgba(8, 12, 22, 0.56);
    backdrop-filter: blur(6px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .icon-modal {
    width: min(640px, 95vw);
    max-height: min(78vh, 660px);
    border-radius: 16px;
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    backdrop-filter: blur(18px);
    color: var(--ink);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .im-head {
    padding: 12px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .im-head h3 {
    margin: 0;
    font-size: 16px;
    color: var(--ink);
  }
  .im-sub {
    margin: 2px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .im-close {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    color: var(--ink);
    cursor: pointer;
  }
  .im-controls {
    padding: 10px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .im-search {
    width: 100%;
    padding: 7px 11px;
    border-radius: 9px;
    font-size: 12.5px;
    color: var(--ink);
    border: 1px solid var(--line);
  }
  .im-cats {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .im-cat {
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
    border: 1px solid var(--line);
    cursor: pointer;
  }
  .im-cat.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: transparent;
    font-weight: 600;
  }
  .im-colors {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .im-col-lbl {
    font-size: 11px;
    color: var(--muted);
    margin-right: 2px;
  }
  .im-sw {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 2px solid var(--line);
    cursor: pointer;
    padding: 0;
  }
  .im-sw.active {
    border-color: var(--brand, #f97316);
    transform: scale(1.14);
  }
  .im-col-inp {
    width: 24px;
    height: 22px;
    border: none;
    background: transparent;
    cursor: pointer;
    padding: 0;
  }
  .im-grid {
    padding: 12px 16px 16px;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
    gap: 8px;
  }
  .im-tile {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 10px 6px;
    border-radius: 11px;
    border: 1px solid var(--line);
    color: var(--ink);
    cursor: pointer;
    transition: transform 0.12s ease, border-color 0.12s ease;
  }
  .im-tile:hover {
    transform: translateY(-1px);
    border-color: var(--brand, #f97316);
  }
  .im-svg {
    width: 26px;
    height: 26px;
    flex-shrink: 0;
  }
  .im-lbl {
    font-size: 10.5px;
    color: var(--ink);
    text-align: center;
    line-height: 1.2;
  }
  .im-empty {
    grid-column: 1 / -1;
    text-align: center;
    padding: 24px 8px;
    font-size: 12.5px;
    color: var(--muted);
  }
</style>

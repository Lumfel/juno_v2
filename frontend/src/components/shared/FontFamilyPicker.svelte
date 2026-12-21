<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { getSystemFonts, STARTER_FONTS } from '../../lib/bridge';

  interface Props {
    value: string;
    title?: string;
    compact?: boolean;
    onChange: (family: string) => void;
  }

  let {
    value,
    title = 'Font family',
    compact = false,
    onChange
  }: Props = $props();

  let fonts = $state<string[]>([...STARTER_FONTS]);
  let open = $state(false);
  let search = $state('');
  let btnEl = $state<HTMLButtonElement | null>(null);
  let searchEl = $state<HTMLInputElement | null>(null);
  let popX = $state(16);
  let popY = $state(60);

  const primaryFamily = $derived.by(() => {
    const raw = (value || 'Segoe UI').split(',')[0].replace(/['"]/g, '').trim();
    return raw || 'Segoe UI';
  });

  const filteredFonts = $derived.by(() => {
    const q = search.trim().toLowerCase();
    if (!q) return fonts;
    return fonts.filter((f) => f.toLowerCase().includes(q));
  });

  async function toggleOpen() {
    if (open) {
      open = false;
      return;
    }
    search = '';
    if (btnEl) {
      const r = btnEl.getBoundingClientRect();
      const popW = 240;
      const popH = 320;
      popX = Math.max(8, Math.min(window.innerWidth - popW - 8, r.left));
      popY = r.bottom + 6 + popH > window.innerHeight ? Math.max(8, r.top - popH - 6) : r.bottom + 6;
    }
    open = true;
    await tick();
    searchEl?.focus();
  }

  function selectFont(fam: string) {
    onChange(fam);
    open = false;
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (open && e.key === 'Escape') open = false;
  }

  onMount(() => {
    void getSystemFonts().then((list) => {
      if (list.length > 0) fonts = list;
    });
  });
</script>

<svelte:window onkeydown={handleWindowKeydown} />

<button
  bind:this={btnEl}
  type="button"
  class="fp-trigger inner-fill"
  class:compact
  class:open
  onclick={() => void toggleOpen()}
  {title}
  aria-label={title}
  aria-expanded={open}
>
  <span class="fp-val" style="font-family: '{primaryFamily}', system-ui, sans-serif;">
    {primaryFamily}
  </span>
  <span class="fp-caret">▾</span>
</button>

{#if open}
  <div class="fp-backdrop" role="presentation" onclick={() => (open = false)}></div>
  <div
    class="fp-popover aerogel-rain"
    role="dialog"
    aria-label="System font picker"
    style="left:{popX}px; top:{popY}px;"
  >
    <div class="fp-search-row hairline-b">
      <input
        bind:this={searchEl}
        type="text"
        class="fp-search inner-fill"
        bind:value={search}
        placeholder="Search {fonts.length} system fonts…"
        aria-label="Filter system fonts"
        onkeydown={(e) => {
          if (e.key === 'Enter' && filteredFonts.length > 0) {
            e.preventDefault();
            selectFont(filteredFonts[0]);
          }
        }}
      />
    </div>
    <div class="fp-list" role="listbox" aria-label="Installed fonts">
      {#if filteredFonts.length === 0}
        <div class="fp-empty">No font matching "{search}".</div>
      {:else}
        {#each filteredFonts as fam (fam)}
          <button
            type="button"
            role="option"
            aria-selected={primaryFamily.toLowerCase() === fam.toLowerCase()}
            class="fp-item"
            class:active={primaryFamily.toLowerCase() === fam.toLowerCase()}
            style="font-family: '{fam}', system-ui, sans-serif;"
            onclick={() => selectFont(fam)}
          >
            {fam}
          </button>
        {/each}
      {/if}
    </div>
  </div>
{/if}

<style>
  .fp-trigger {
    display: inline-flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    width: 144px;
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    flex-shrink: 0;
  }
  .fp-trigger.compact {
    width: 132px;
  }
  .fp-trigger.open {
    border-color: var(--accent);
  }
  .fp-val {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    text-align: left;
  }
  .fp-caret {
    font-size: 9px;
    color: var(--muted);
    flex-shrink: 0;
  }
  .fp-backdrop {
    position: fixed;
    inset: 0;
    z-index: 998;
  }
  .fp-popover {
    position: fixed;
    z-index: 999;
    width: 240px;
    max-height: 320px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
  }
  .fp-search-row {
    padding: 7px 8px;
  }
  .fp-search {
    width: 100%;
    padding: 5px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    outline: none;
  }
  .fp-search:focus {
    border-color: var(--accent);
  }
  .fp-list {
    flex: 1;
    overflow-y: auto;
    padding: 4px;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
  .fp-item {
    width: 100%;
    text-align: left;
    padding: 5px 9px;
    border-radius: 7px;
    font-size: 13px;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fp-item:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .fp-item.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .fp-empty {
    padding: 16px 8px;
    text-align: center;
    font-size: 11.5px;
    color: var(--muted);
  }
</style>

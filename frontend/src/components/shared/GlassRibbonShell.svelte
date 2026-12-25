<script lang="ts" module>
  export interface RibbonTabItem {
    id: string;
    label: string;
    contextual?: boolean;
    accent?: string;
  }

  export interface GlassRibbonContext {
    getDeckWidth: () => number;
    getOpenPopoverId: () => string | null;
    setOpenPopoverId: (id: string | null) => void;
    getTransitionKey: () => number;
  }

  export const GLASS_RIBBON_CTX = Symbol('juno-glass-ribbon-ctx');
</script>

<script lang="ts">
  import { onDestroy, onMount, setContext, type Snippet } from 'svelte';
  import {
    COMMAND_PANEL_SETTINGS_EVENT,
    COMMAND_PANEL_SETTINGS_STORAGE_KEY,
    loadCommandPanelSettings,
    normalizeCommandPanelSettings,
    type CommandPanelSettings
  } from '../../lib/commandPanelSettings';

  interface Props {
    tabs: RibbonTabItem[];
    activeTab: string;
    onTabChange: (id: string) => void;
    transitionStyle?: 'panes' | 'ease';
    paneTransitions?: boolean;
    ariaLabel?: string;
    children: Snippet;
    belowDeck?: Snippet;
  }

  let {
    tabs,
    activeTab,
    onTabChange,
    transitionStyle,
    paneTransitions,
    ariaLabel = 'Ribbon Tabs',
    children,
    belowDeck
  }: Props = $props();

  let savedPrefs = $state<CommandPanelSettings>(loadCommandPanelSettings());
  const effTransitionStyle = $derived(transitionStyle ?? savedPrefs.transitionStyle ?? 'panes');
  const effPaneTransitions = $derived(paneTransitions ?? savedPrefs.paneTransitions ?? true);

  let deckEl = $state<HTMLDivElement | null>(null);
  let deckWidth = $state(1440);
  let openPopoverId = $state<string | null>(null);
  let transitionNonce = $state(0);
  let prevTab = '';
  let resizeObs: ResizeObserver | null = null;
  let prefersReducedMotion = $state(
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false
  );

  $effect(() => {
    const cur = activeTab;
    if (prevTab && prevTab !== cur) {
      transitionNonce += 1;
      openPopoverId = null;
    }
    prevTab = cur;
  });

  setContext<GlassRibbonContext>(GLASS_RIBBON_CTX, {
    getDeckWidth: () => deckWidth,
    getOpenPopoverId: () => openPopoverId,
    setOpenPopoverId: (id: string | null) => {
      openPopoverId = id;
    },
    getTransitionKey: () => transitionNonce
  });

  onMount(() => {
    const mq =
      typeof window !== 'undefined' && typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)')
        : null;
    const onMqChange = (ev: MediaQueryListEvent) => {
      prefersReducedMotion = ev.matches;
    };
    mq?.addEventListener?.('change', onMqChange);

    const onSettingsEvent = (ev: Event) => {
      const detail = (ev as CustomEvent<CommandPanelSettings>).detail;
      savedPrefs = detail ? normalizeCommandPanelSettings(detail) : loadCommandPanelSettings();
    };
    const onStorageChange = (ev: StorageEvent) => {
      if (!ev.key || ev.key === COMMAND_PANEL_SETTINGS_STORAGE_KEY) {
        savedPrefs = loadCommandPanelSettings();
      }
    };
    window.addEventListener(COMMAND_PANEL_SETTINGS_EVENT, onSettingsEvent);
    window.addEventListener('storage', onStorageChange);

    if (deckEl) {
      deckWidth = Math.round(deckEl.getBoundingClientRect().width) || 1440;
      if (typeof ResizeObserver !== 'undefined') {
        resizeObs = new ResizeObserver((entries) => {
          const w = entries[0]?.contentRect?.width;
          if (w && w > 0) {
            deckWidth = Math.round(w);
          }
        });
        resizeObs.observe(deckEl);
      }
    }

    return () => {
      mq?.removeEventListener?.('change', onMqChange);
      window.removeEventListener(COMMAND_PANEL_SETTINGS_EVENT, onSettingsEvent);
      window.removeEventListener('storage', onStorageChange);
    };
  });

  onDestroy(() => {
    resizeObs?.disconnect();
    resizeObs = null;
  });
</script>

<div class="glass-ribbon-shell hairline-b no-print">
  <!-- Top Tab Strip: Standard Tabs + Accent-Tinted Contextual Tabs -->
  <div class="gr-tabbar hairline-b" role="tablist" aria-label={ariaLabel}>
    {#each tabs as t (t.id)}
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === t.id}
        class="gr-tab"
        class:active={activeTab === t.id}
        class:is-contextual={Boolean(t.contextual)}
        style={t.contextual && t.accent ? `--ctx-accent: ${t.accent};` : undefined}
        onclick={() => onTabChange(t.id)}
      >
        {#if t.contextual}
          <span class="gr-ctx-dot" aria-hidden="true"></span>
        {/if}
        <span>{t.label}</span>
      </button>
    {/each}
  </div>

  <!-- Fixed-Height 2-Row Command Deck (Strict overflow: hidden — zero horizontal scrollbars) -->
  <div bind:this={deckEl} class="gr-deck">
    {#if effPaneTransitions && !prefersReducedMotion && effTransitionStyle === 'panes' && transitionNonce > 0}
      {#key transitionNonce}
        <div class="gr-sheen" aria-hidden="true"></div>
      {/key}
    {/if}

    {#key activeTab}
      <div
        class="gr-deck-inner"
        class:anim-panes={effPaneTransitions && !prefersReducedMotion && effTransitionStyle === 'panes' && transitionNonce > 0}
        class:anim-ease={effPaneTransitions && !prefersReducedMotion && effTransitionStyle === 'ease' && transitionNonce > 0}
      >
        {@render children()}
      </div>
    {/key}
  </div>

  {#if belowDeck}
    {@render belowDeck()}
  {/if}
</div>

<style>
  .glass-ribbon-shell {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    background: rgba(var(--panel-rgb), 0.36);
    border-bottom: 0.65px solid rgba(var(--accent-rgb), 0.24);
    user-select: none;
  }

  :global(html[data-scheme='light']) .glass-ribbon-shell {
    background: rgba(var(--panel-rgb), 0.68);
    border-bottom-color: rgba(var(--accent-rgb), 0.36);
  }

  /* Tab Strip (Zero horizontal scrollbars) */
  .gr-tabbar {
    display: flex;
    align-items: center;
    gap: 2px;
    padding: 3px 10px 0;
    overflow: hidden;
    flex-wrap: nowrap;
  }

  .gr-tab {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 11px;
    font-size: 12px;
    font-weight: 450;
    color: var(--muted);
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 7px 7px 0 0;
    white-space: nowrap;
    cursor: pointer;
    transition: color 0.18s ease, background-color 0.18s ease, border-color 0.18s ease;
  }

  .gr-tab:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.08);
  }

  .gr-tab.active {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--brand);
    background: rgba(var(--panel-rgb), 0.28);
  }

  .gr-tab.is-contextual {
    color: var(--ctx-accent, var(--brand));
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.1);
    border-bottom-color: rgba(var(--brand-rgb, 255, 122, 61), 0.38);
    animation: grCtxSlideIn 0.22s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .gr-tab.is-contextual.active {
    color: var(--ink);
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.2);
    border-bottom-color: var(--ctx-accent, var(--brand));
  }

  .gr-ctx-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ctx-accent, var(--brand));
    flex-shrink: 0;
  }

  @keyframes grCtxSlideIn {
    0% {
      opacity: 0;
      transform: translateX(10px) scale(0.96);
    }
    100% {
      opacity: 1;
      transform: translateX(0) scale(1);
    }
  }

  /* Fixed-Height 2-Row Command Deck — STRICT overflow: hidden */
  .gr-deck {
    position: relative;
    height: 90px;
    padding: 5px 10px 4px;
    overflow: hidden;
    display: flex;
    align-items: stretch;
    box-sizing: border-box;
  }

  .gr-deck-inner {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: stretch;
    gap: 6px;
    overflow: hidden;
  }

  .gr-deck-inner.anim-panes {
    animation: grDeckPanes 0.26s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .gr-deck-inner.anim-ease {
    animation: grDeckEase 0.24s ease-in-out both;
  }

  @keyframes grDeckPanes {
    0% {
      opacity: 0;
      transform: translateY(8px);
    }
    100% {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @keyframes grDeckEase {
    0% {
      opacity: 0;
      transform: scale(0.985);
    }
    100% {
      opacity: 1;
      transform: scale(1);
    }
  }

  .gr-sheen {
    position: absolute;
    inset: -20% -10%;
    pointer-events: none;
    z-index: 4;
    background: linear-gradient(
      105deg,
      transparent 35%,
      rgba(255, 255, 255, 0.14) 50%,
      rgba(var(--accent-rgb), 0.12) 54%,
      transparent 68%
    );
    animation: grSheenSweep 0.36s ease-out both;
  }

  @keyframes grSheenSweep {
    0% {
      transform: translateX(-60%);
      opacity: 0;
    }
    40% {
      opacity: 1;
    }
    100% {
      transform: translateX(65%);
      opacity: 0;
    }
  }

  /* Shared Minimalist Control Primitives inside GlassRibbonGroup */
  .glass-ribbon-shell :global(.gr-rows) {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    min-height: 0;
  }

  .glass-ribbon-shell :global(.gr-row) {
    display: flex;
    align-items: center;
    gap: 2px;
    flex-wrap: nowrap;
  }

  /* Resting buttons are completely borderless & transparent */
  .glass-ribbon-shell :global(.gr-btn) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    height: 26px;
    padding: 0 7px;
    border-radius: 6px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    font-size: 11.5px;
    font-weight: 450;
    white-space: nowrap;
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
  }

  .glass-ribbon-shell :global(.gr-btn:hover:not(:disabled)) {
    background: rgba(var(--accent-rgb), 0.13);
    border-color: rgba(var(--accent-rgb), 0.22);
  }

  .glass-ribbon-shell :global(.gr-btn:disabled) {
    opacity: 0.4;
    cursor: default;
  }

  .glass-ribbon-shell :global(.gr-btn.gr-ic) {
    width: 26px;
    min-width: 26px;
    padding: 0;
  }

  .glass-ribbon-shell :global(.gr-btn.gr-split) {
    height: 54px;
    flex-direction: column;
    gap: 3px;
    padding: 4px 8px;
    font-size: 10.5px;
    line-height: 1.1;
  }

  .glass-ribbon-shell :global(.gr-btn.active) {
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.22);
    border-color: rgba(var(--brand-rgb, 255, 122, 61), 0.55);
    color: var(--ink);
    font-weight: 600;
  }

  .glass-ribbon-shell :global(.gr-btn.del:hover:not(:disabled)) {
    background: rgba(220, 38, 38, 0.16);
    border-color: rgba(220, 38, 38, 0.4);
    color: var(--danger, #dc2626);
  }

  /* Subtle hairline input pills ONLY for dropdown selectors & inputs */
  .glass-ribbon-shell :global(.gr-sel),
  .glass-ribbon-shell :global(.gr-inp),
  .glass-ribbon-shell :global(.gr-num) {
    height: 25px;
    padding: 0 7px;
    border-radius: 6px;
    border: 0.65px solid rgba(var(--accent-rgb), 0.28);
    background: rgba(var(--bg-rgb), 0.26);
    color: var(--ink);
    font-size: 11px;
    box-sizing: border-box;
  }

  :global(html[data-scheme='light']) .glass-ribbon-shell :global(.gr-sel),
  :global(html[data-scheme='light']) .glass-ribbon-shell :global(.gr-inp),
  :global(html[data-scheme='light']) .glass-ribbon-shell :global(.gr-num) {
    background: rgba(255, 255, 255, 0.78);
    border-color: rgba(var(--accent-rgb), 0.42);
    color: var(--ink);
  }

  .glass-ribbon-shell :global(.gr-sel:hover),
  .glass-ribbon-shell :global(.gr-inp:hover),
  .glass-ribbon-shell :global(.gr-num:hover) {
    border-color: rgba(var(--accent-rgb), 0.52);
  }

  .glass-ribbon-shell :global(.gr-svg) {
    width: 15px;
    height: 15px;
    stroke: currentColor;
    stroke-width: 1.25;
    fill: none;
    stroke-linecap: round;
    stroke-linejoin: round;
    flex-shrink: 0;
  }

  .glass-ribbon-shell :global(.gr-svg-lg) {
    width: 18px;
    height: 18px;
    stroke: currentColor;
    stroke-width: 1.25;
    fill: none;
    stroke-linecap: round;
    stroke-linejoin: round;
    flex-shrink: 0;
  }

  .glass-ribbon-shell :focus-visible {
    outline: 2px solid var(--brand);
    outline-offset: 1px;
  }

  @media (prefers-reduced-motion: reduce) {
    .gr-tab.is-contextual,
    .gr-deck-inner,
    .gr-sheen {
      animation: none !important;
      transition: none !important;
    }
  }
</style>

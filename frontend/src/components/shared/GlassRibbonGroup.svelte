<script lang="ts">
  import { getContext, onDestroy, type Snippet } from 'svelte';
  import { GLASS_RIBBON_CTX, type GlassRibbonContext } from './GlassRibbonShell.svelte';

  interface Props {
    id?: string;
    label: string;
    priority?: 1 | 2 | 3 | 4;
    collapseBelow?: number;
    order?: number;
    icon?: Snippet;
    children: Snippet;
  }

  let {
    id,
    label,
    priority = 1,
    collapseBelow,
    order = 0,
    icon,
    children
  }: Props = $props();

  const ctx = getContext<GlassRibbonContext | undefined>(GLASS_RIBBON_CTX);
  const groupId = $derived(id || `gr_${label.toLowerCase().replace(/[^a-z0-9]+/g, '_')}_${order}`);

  const PRIORITY_THRESHOLDS: Record<1 | 2 | 3 | 4, number> = {
    1: 680,
    2: 960,
    3: 1120,
    4: 1300
  };

  const effThreshold = $derived(collapseBelow ?? PRIORITY_THRESHOLDS[priority] ?? 680);
  const deckWidth = $derived(ctx ? ctx.getDeckWidth() : 1440);
  const isCollapsed = $derived(deckWidth < effThreshold);
  const isOpen = $derived(isCollapsed && ctx?.getOpenPopoverId() === groupId);

  let triggerEl = $state<HTMLButtonElement | null>(null);
  let popPos = $state({ left: 16, top: 120 });

  function togglePopover(e: MouseEvent) {
    e.stopPropagation();
    if (!ctx) return;
    if (isOpen) {
      ctx.setOpenPopoverId(null);
      return;
    }
    if (triggerEl) {
      const r = triggerEl.getBoundingClientRect();
      const left = Math.max(10, Math.min(window.innerWidth - 320, Math.round(r.left)));
      const top = Math.min(window.innerHeight - 160, Math.round(r.bottom + 6));
      popPos = { left, top };
    }
    ctx.setOpenPopoverId(groupId);
  }

  function handleWindowPointerDown(e: PointerEvent) {
    if (!isOpen) return;
    const t = e.target as HTMLElement | null;
    if (triggerEl?.contains(t)) return;
    if (t?.closest(`[data-gr-popover="${groupId}"]`)) return;
    ctx?.setOpenPopoverId(null);
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (isOpen && e.key === 'Escape') {
      e.preventDefault();
      ctx?.setOpenPopoverId(null);
    }
  }

  /** Lightweight portal action so collapsed group popovers escape the deck's `overflow: hidden`. */
  function portalToBody(node: HTMLElement) {
    if (typeof document !== 'undefined' && document.body) {
      document.body.appendChild(node);
    }
    return {
      destroy() {
        if (node.parentNode) {
          node.parentNode.removeChild(node);
        }
      }
    };
  }

  onDestroy(() => {
    if (isOpen) {
      ctx?.setOpenPopoverId(null);
    }
  });
</script>

<svelte:window onpointerdown={handleWindowPointerDown} onkeydown={handleWindowKeydown} />

{#if isCollapsed}
  <div class="gr-group is-collapsed" style="--gr-order: {order};">
    <button
      bind:this={triggerEl}
      type="button"
      class="gr-collapse-trigger"
      class:active={isOpen}
      aria-expanded={isOpen}
      aria-haspopup="true"
      title="Open {label} tools"
      onclick={togglePopover}
    >
      <span class="gr-col-ico" aria-hidden="true">
        {#if icon}
          {@render icon()}
        {:else}
          <svg class="gr-svg-lg" viewBox="0 0 20 20">
            <rect x="3.5" y="3.5" width="5.5" height="5.5" rx="1.2" />
            <rect x="11" y="3.5" width="5.5" height="5.5" rx="1.2" />
            <rect x="3.5" y="11" width="5.5" height="5.5" rx="1.2" />
            <rect x="11" y="11" width="5.5" height="5.5" rx="1.2" />
          </svg>
        {/if}
      </span>
      <span class="gr-col-lbl">{label} <span class="gr-chev">▾</span></span>
    </button>
  </div>

  {#if isOpen}
    <div
      use:portalToBody
      data-gr-popover={groupId}
      class="gr-popover"
      style="left: {popPos.left}px; top: {popPos.top}px;"
      role="dialog"
      aria-label="{label} tools"
    >
      <div class="gr-popover-head">
        <span>{label}</span>
        <button
          type="button"
          class="gr-pop-close"
          aria-label="Close {label}"
          onclick={() => ctx?.setOpenPopoverId(null)}
        >×</button>
      </div>
      <div class="gr-popover-body">
        {@render children()}
      </div>
    </div>
  {/if}
{:else}
  <section class="gr-group" style="--gr-order: {order};" aria-label={label}>
    <div class="gr-group-content">
      {@render children()}
    </div>
    <span class="gr-group-label">{label}</span>
  </section>
{/if}

<style>
  /* Whisper-thin Liquid Glass Group Panel (NO nested backdrop-filter) */
  .gr-group {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: stretch;
    padding: 4px 7px 2px;
    border-radius: 10px;
    background: rgba(var(--panel-rgb), 0.3);
    border: 0.65px solid rgba(var(--accent-rgb), 0.22);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
    flex-shrink: 0;
    min-width: 0;
    box-sizing: border-box;
    animation: grGroupSettle 0.24s cubic-bezier(0.22, 1, 0.36, 1) both;
    animation-delay: calc(var(--gr-order, 0) * 25ms);
  }

  :global(html[data-scheme='light']) .gr-group {
    background: rgba(255, 255, 255, 0.64);
    border-color: rgba(var(--accent-rgb), 0.36);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
  }

  @keyframes grGroupSettle {
    0% {
      opacity: 0;
      transform: translateY(4px);
    }
    100% {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .gr-group-content {
    flex: 1;
    min-height: 0;
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .gr-group-label {
    font-size: 9.5px;
    letter-spacing: 0.03em;
    color: var(--muted);
    text-align: center;
    line-height: 1.15;
    padding-top: 2px;
    white-space: nowrap;
  }

  .gr-group.is-collapsed {
    padding: 3px 4px;
    justify-content: center;
  }

  .gr-collapse-trigger {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 4px;
    min-width: 56px;
    height: 100%;
    padding: 4px 7px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease;
  }

  .gr-collapse-trigger:hover,
  .gr-collapse-trigger.active {
    background: rgba(var(--accent-rgb), 0.14);
    border-color: rgba(var(--accent-rgb), 0.3);
  }

  .gr-col-ico {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--ink);
  }

  .gr-col-lbl {
    font-size: 10px;
    color: var(--muted);
    white-space: nowrap;
  }

  .gr-chev {
    font-size: 8.5px;
    opacity: 0.75;
  }

  /* Portaled Liquid Glass Popover (outside deck overflow: hidden) */
  :global(.gr-popover) {
    position: fixed;
    z-index: 950;
    min-width: 190px;
    max-width: min(460px, calc(100vw - 24px));
    padding: 8px 10px 10px;
    border-radius: 12px;
    background: rgba(var(--panel-rgb), 0.92);
    border: 0.8px solid rgba(var(--accent-rgb), 0.36);
    box-shadow:
      0 18px 40px rgba(var(--bg-rgb), 0.42),
      inset 0 1px 0 rgba(255, 255, 255, 0.18);
    backdrop-filter: blur(18px) saturate(135%);
    -webkit-backdrop-filter: blur(18px) saturate(135%);
    display: flex;
    flex-direction: column;
    gap: 8px;
    color: var(--ink);
  }

  :global(html[data-scheme='light'] .gr-popover) {
    background: rgba(255, 255, 255, 0.94);
    border-color: rgba(var(--accent-rgb), 0.45);
    box-shadow:
      0 14px 32px rgba(15, 32, 54, 0.18),
      inset 0 1px 0 rgba(255, 255, 255, 0.95);
  }

  :global(.gr-popover-head) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--muted);
    padding-bottom: 4px;
    border-bottom: 0.65px solid rgba(var(--accent-rgb), 0.2);
  }

  :global(.gr-pop-close) {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    border: none;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    font-size: 13px;
    line-height: 1;
  }

  :global(.gr-pop-close:hover) {
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
  }

  :global(.gr-popover-body) {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }

  /* Ensure minimalist controls inside portaled popover inherit identical borderless styling */
  :global(.gr-popover-body .gr-rows) {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  :global(.gr-popover-body .gr-row) {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 3px;
  }
  :global(.gr-popover-body .gr-btn) {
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
    cursor: pointer;
  }
  :global(.gr-popover-body .gr-btn:hover:not(:disabled)) {
    background: rgba(var(--accent-rgb), 0.14);
    border-color: rgba(var(--accent-rgb), 0.24);
  }
  :global(.gr-popover-body .gr-btn.gr-ic) {
    width: 26px;
    min-width: 26px;
    padding: 0;
  }
  :global(.gr-popover-body .gr-btn.active) {
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.22);
    border-color: rgba(var(--brand-rgb, 255, 122, 61), 0.55);
    font-weight: 600;
  }
  :global(.gr-popover-body .gr-sel),
  :global(.gr-popover-body .gr-inp),
  :global(.gr-popover-body .gr-num) {
    height: 25px;
    padding: 0 7px;
    border-radius: 6px;
    border: 0.65px solid rgba(var(--accent-rgb), 0.32);
    background: rgba(var(--bg-rgb), 0.22);
    color: var(--ink);
    font-size: 11px;
  }
  :global(html[data-scheme='light'] .gr-popover-body .gr-sel),
  :global(html[data-scheme='light'] .gr-popover-body .gr-inp),
  :global(html[data-scheme='light'] .gr-popover-body .gr-num) {
    background: rgba(255, 255, 255, 0.85);
  }
  :global(.gr-popover-body .gr-svg) {
    width: 15px;
    height: 15px;
    stroke: currentColor;
    stroke-width: 1.25;
    fill: none;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  @media (prefers-reduced-motion: reduce) {
    .gr-group {
      animation: none !important;
      transition: none !important;
    }
  }
</style>

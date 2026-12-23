<script module lang="ts">
  export interface ContextMenuItem {
    id?: string;
    type?: 'item' | 'divider' | 'header';
    label?: string;
    icon?: string;
    shortcut?: string;
    disabled?: boolean;
    danger?: boolean;
    checked?: boolean;
    accent?: boolean;
    action?: () => void;
    children?: ContextMenuItem[];
  }
</script>

<script lang="ts">
  import { onDestroy, tick } from 'svelte';

  interface Props {
    open: boolean;
    x: number;
    y: number;
    items: ContextMenuItem[];
    onClose: () => void;
  }

  let { open, x, y, items, onClose }: Props = $props();

  let menuEl = $state<HTMLDivElement | null>(null);
  let subMenuEl = $state<HTMLDivElement | null>(null);
  let clampedX = $state(0);
  let clampedY = $state(0);
  let openSubIdx = $state<number | null>(null);
  let subX = $state(0);
  let subY = $state(0);
  let subCloseTimer: ReturnType<typeof setTimeout> | null = null;

  const activeSubItems = $derived<ContextMenuItem[]>(
    openSubIdx !== null && items[openSubIdx]?.children ? (items[openSubIdx].children ?? []) : []
  );

  function clampCoords(rawX: number, rawY: number, w: number, h: number): { x: number; y: number } {
    const pad = 8;
    const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const vh = typeof window !== 'undefined' ? window.innerHeight : 720;
    const cx = Math.max(pad, Math.min(vw - w - pad, rawX));
    const cy = Math.max(pad, Math.min(vh - h - pad, rawY));
    return { x: Math.round(cx), y: Math.round(cy) };
  }

  $effect(() => {
    if (!open) {
      openSubIdx = null;
      return;
    }
    const targetX = x;
    const targetY = y;
    const _len = items.length;
    void _len;
    openSubIdx = null;
    clampedX = targetX;
    clampedY = targetY;
    void tick().then(() => {
      if (!menuEl) return;
      const rect = menuEl.getBoundingClientRect();
      const pos = clampCoords(targetX, targetY, rect.width || 228, rect.height || 260);
      clampedX = pos.x;
      clampedY = pos.y;
    });
  });

  function openSubmenuFor(idx: number, rowEl: HTMLElement) {
    if (subCloseTimer) {
      clearTimeout(subCloseTimer);
      subCloseTimer = null;
    }
    const item = items[idx];
    if (!item?.children || item.children.length === 0 || item.disabled) {
      openSubIdx = null;
      return;
    }
    openSubIdx = idx;
    const rowRect = rowEl.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const estW = 210;
    const estH = Math.min(vh - 24, item.children.length * 32 + 14);
    const fitsRight = rowRect.right + estW + 10 <= vw;
    const initialX = fitsRight ? rowRect.right - 2 : Math.max(8, rowRect.left - estW + 2);
    const initialY = Math.max(8, Math.min(vh - estH - 8, rowRect.top - 4));
    subX = Math.round(initialX);
    subY = Math.round(initialY);

    void tick().then(() => {
      if (!subMenuEl) return;
      const sr = subMenuEl.getBoundingClientRect();
      const rightX = rowRect.right - 2;
      const leftX = rowRect.left - sr.width + 2;
      const finalX = rightX + sr.width + 8 <= vw ? rightX : Math.max(8, leftX);
      const finalY = Math.max(8, Math.min(vh - sr.height - 8, rowRect.top - 4));
      subX = Math.round(finalX);
      subY = Math.round(finalY);
    });
  }

  function scheduleSubmenuClose() {
    if (subCloseTimer) clearTimeout(subCloseTimer);
    subCloseTimer = setTimeout(() => {
      openSubIdx = null;
      subCloseTimer = null;
    }, 180);
  }

  function cancelSubmenuClose() {
    if (subCloseTimer) {
      clearTimeout(subCloseTimer);
      subCloseTimer = null;
    }
  }

  function invokeItem(item: ContextMenuItem) {
    if (item.disabled || item.type === 'divider' || item.type === 'header') return;
    if (item.children && item.children.length > 0) return;
    onClose();
    item.action?.();
  }

  function handleWindowPointerDown(e: PointerEvent) {
    if (!open) return;
    const target = e.target as Node | null;
    if (target && (menuEl?.contains(target) || subMenuEl?.contains(target))) return;
    onClose();
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      if (openSubIdx !== null) {
        openSubIdx = null;
      } else {
        onClose();
      }
    }
  }

  function handleWindowScroll(e: Event) {
    if (!open) return;
    const target = e.target as Node | null;
    if (target && (menuEl?.contains(target) || subMenuEl?.contains(target))) return;
    onClose();
  }

  function handleWindowResize() {
    if (open) onClose();
  }

  $effect(() => {
    if (!open) return;
    window.addEventListener('pointerdown', handleWindowPointerDown, true);
    window.addEventListener('scroll', handleWindowScroll, true);
    window.addEventListener('resize', handleWindowResize);
    window.addEventListener('blur', handleWindowResize);
    return () => {
      window.removeEventListener('pointerdown', handleWindowPointerDown, true);
      window.removeEventListener('scroll', handleWindowScroll, true);
      window.removeEventListener('resize', handleWindowResize);
      window.removeEventListener('blur', handleWindowResize);
    };
  });

  onDestroy(() => {
    if (subCloseTimer) clearTimeout(subCloseTimer);
  });
</script>

<svelte:window onkeydown={handleWindowKeydown} />

{#if open && items.length > 0}
  <div
    bind:this={menuEl}
    class="juno-ctx-menu aerogel-rain"
    role="menu"
    tabindex="-1"
    style="left: {clampedX}px; top: {clampedY}px;"
    oncontextmenu={(e) => e.preventDefault()}
  >
    {#each items as item, idx (item.id ?? `${idx}-${item.label ?? item.type ?? 'i'}`)}
      {#if item.type === 'divider'}
        <div class="ctx-divider" role="separator"></div>
      {:else if item.type === 'header'}
        <div class="ctx-header">{item.label}</div>
      {:else}
        {@const hasSub = Boolean(item.children && item.children.length > 0)}
        <button
          type="button"
          role="menuitem"
          class="ctx-row"
          class:is-disabled={Boolean(item.disabled)}
          class:is-danger={Boolean(item.danger)}
          class:is-accent={Boolean(item.accent)}
          class:sub-open={openSubIdx === idx}
          disabled={Boolean(item.disabled)}
          aria-haspopup={hasSub ? 'menu' : undefined}
          aria-expanded={hasSub ? openSubIdx === idx : undefined}
          onmouseenter={(e) => {
            if (hasSub) openSubmenuFor(idx, e.currentTarget as HTMLElement);
            else scheduleSubmenuClose();
          }}
          onclick={(e) => {
            if (hasSub) {
              openSubmenuFor(idx, e.currentTarget as HTMLElement);
            } else {
              invokeItem(item);
            }
          }}
        >
          <span class="ctx-ic" aria-hidden="true">
            {#if item.checked}✓{:else}{item.icon ?? ''}{/if}
          </span>
          <span class="ctx-lbl">{item.label}</span>
          {#if hasSub}
            <span class="ctx-caret" aria-hidden="true">▸</span>
          {:else if item.shortcut}
            <span class="ctx-sc">{item.shortcut}</span>
          {/if}
        </button>
      {/if}
    {/each}
  </div>

  {#if openSubIdx !== null && activeSubItems.length > 0}
    <div
      bind:this={subMenuEl}
      class="juno-ctx-menu juno-ctx-sub aerogel-rain"
      role="menu"
      tabindex="-1"
      style="left: {subX}px; top: {subY}px;"
      onmouseenter={cancelSubmenuClose}
      onmouseleave={scheduleSubmenuClose}
      oncontextmenu={(e) => e.preventDefault()}
    >
      {#each activeSubItems as sub, sIdx (sub.id ?? `s-${sIdx}-${sub.label ?? sub.type ?? 'i'}`)}
        {#if sub.type === 'divider'}
          <div class="ctx-divider" role="separator"></div>
        {:else if sub.type === 'header'}
          <div class="ctx-header">{sub.label}</div>
        {:else}
          <button
            type="button"
            role="menuitem"
            class="ctx-row"
            class:is-disabled={Boolean(sub.disabled)}
            class:is-danger={Boolean(sub.danger)}
            class:is-accent={Boolean(sub.accent)}
            disabled={Boolean(sub.disabled)}
            onclick={() => invokeItem(sub)}
          >
            <span class="ctx-ic" aria-hidden="true">
              {#if sub.checked}✓{:else}{sub.icon ?? ''}{/if}
            </span>
            <span class="ctx-lbl">{sub.label}</span>
            {#if sub.shortcut}
              <span class="ctx-sc">{sub.shortcut}</span>
            {/if}
          </button>
        {/if}
      {/each}
    </div>
  {/if}
{/if}

<style>
  .juno-ctx-menu {
    position: fixed;
    z-index: 1200;
    min-width: 214px;
    max-width: 300px;
    max-height: calc(100vh - 16px);
    overflow-y: auto;
    padding: 5px;
    border-radius: 12px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.32);
    backdrop-filter: blur(18px);
    display: flex;
    flex-direction: column;
    gap: 1px;
    user-select: none;
  }
  .juno-ctx-sub {
    z-index: 1205;
    min-width: 192px;
  }
  .ctx-divider {
    height: 1px;
    margin: 4px 6px;
    background: rgba(var(--accent-rgb), 0.22);
  }
  .ctx-header {
    padding: 4px 10px 2px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .ctx-row {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 9px;
    border-radius: 7px;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 12px;
    text-align: left;
    cursor: pointer;
    line-height: 1.25;
  }
  .ctx-row:hover:not(:disabled),
  .ctx-row.sub-open:not(:disabled) {
    background: rgba(var(--accent-rgb), 0.18);
  }
  .ctx-row.is-disabled {
    opacity: 0.42;
    cursor: default;
  }
  .ctx-row.is-danger {
    color: #ef4444;
  }
  .ctx-row.is-danger:hover:not(:disabled) {
    background: rgba(239, 68, 68, 0.14);
  }
  .ctx-row.is-accent {
    color: var(--brand, #f97316);
    font-weight: 600;
  }
  .ctx-ic {
    width: 16px;
    text-align: center;
    font-size: 12px;
    flex-shrink: 0;
    opacity: 0.9;
  }
  .ctx-lbl {
    flex: 1;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .ctx-sc {
    font-size: 10.5px;
    color: var(--muted);
    font-family: Consolas, 'Segoe UI', monospace;
    margin-left: 10px;
    flex-shrink: 0;
  }
  .ctx-caret {
    font-size: 11px;
    color: var(--muted);
    margin-left: 8px;
    flex-shrink: 0;
  }
</style>

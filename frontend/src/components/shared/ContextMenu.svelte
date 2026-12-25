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

  export interface ContextMenuMiniToolbar {
    mode: 'word' | 'slides';
    fontFamily: string;
    fontSize: number;
    bold?: boolean;
    italic?: boolean;
    underline?: boolean;
    textColor?: string;
    highlightColor?: string;
    align?: 'left' | 'center' | 'right';
    bullets?: boolean;
    formatPainterActive?: boolean;
    onFontFamily: (family: string) => void;
    onFontSize: (size: number) => void;
    onStepFontSize: (delta: 1 | -1) => void;
    onFormatPainter?: () => void;
    onBold: () => void;
    onItalic: () => void;
    onUnderline: () => void;
    onHighlightColor: (hex: string) => void;
    onTextColor: (hex: string) => void;
    onBullets?: () => void;
    onNumbering?: () => void;
    onApplyStyle?: (preset: 'normal' | 'h1' | 'h2' | 'title' | 'quote') => void;
    onNewComment?: () => void;
    onAlign?: (align: 'left' | 'center' | 'right') => void;
    onDuplicate?: () => void;
  }
</script>

<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import { getSystemFonts, STARTER_FONTS } from '../../lib/bridge';
  import { portal } from '../../lib/portal';
  import { sanitizeCssColor, sanitizeHfFontFamily } from '../../lib/sanitizeHtml';

  interface Props {
    open: boolean;
    x: number;
    y: number;
    items: ContextMenuItem[];
    miniToolbar?: ContextMenuMiniToolbar | null;
    onClose: () => void;
  }

  let { open, x, y, items, miniToolbar = null, onClose }: Props = $props();

  const MINI_FONT_SIZES = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 44, 54, 72];

  let menuEl = $state<HTMLDivElement | null>(null);
  let subMenuEl = $state<HTMLDivElement | null>(null);
  let miniBarEl = $state<HTMLDivElement | null>(null);
  let clampedX = $state(0);
  let clampedY = $state(0);
  let miniX = $state(0);
  let miniY = $state(0);
  let stylesOpen = $state(false);
  let availableFonts = $state<string[]>([...STARTER_FONTS]);
  let openSubIdx = $state<number | null>(null);
  let subX = $state(0);
  let subY = $state(0);
  let subCloseTimer: ReturnType<typeof setTimeout> | null = null;

  const activeSubItems = $derived<ContextMenuItem[]>(
    openSubIdx !== null && items[openSubIdx]?.children ? (items[openSubIdx].children ?? []) : []
  );

  const primaryFontName = $derived.by(() => {
    const raw = (miniToolbar?.fontFamily || 'Segoe UI').split(',')[0].replace(/['"]/g, '').trim();
    return raw || 'Segoe UI';
  });

  const miniFontOptions = $derived.by(() => {
    const cur = primaryFontName;
    if (!cur || availableFonts.some((f) => f.toLowerCase() === cur.toLowerCase())) return availableFonts;
    return [cur, ...availableFonts];
  });

  function clampCoords(rawX: number, rawY: number, w: number, h: number, topMin = 8): { x: number; y: number } {
    const pad = 8;
    const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const vh = typeof window !== 'undefined' ? window.innerHeight : 720;
    const cx = Math.max(pad, Math.min(vw - w - pad, rawX));
    const cy = Math.max(topMin, Math.min(vh - h - pad, rawY));
    return { x: Math.round(cx), y: Math.round(cy) };
  }

  $effect(() => {
    if (!open) {
      openSubIdx = null;
      stylesOpen = false;
      return;
    }
    const targetX = x;
    const targetY = y;
    const hasMini = Boolean(miniToolbar);
    const _len = items.length;
    void _len;
    openSubIdx = null;
    stylesOpen = false;
    clampedX = targetX;
    clampedY = targetY;
    miniX = targetX;
    miniY = Math.max(8, targetY - 76);
    void tick().then(() => {
      if (!menuEl) return;
      const vw = typeof window !== 'undefined' ? window.innerWidth : 1280;
      const vh = typeof window !== 'undefined' ? window.innerHeight : 720;
      const rect = menuEl.getBoundingClientRect();
      const miniRect = miniBarEl?.getBoundingClientRect();
      const miniW = miniRect?.width || 396;
      const miniH = miniRect?.height || 68;
      const topReserve = hasMini ? miniH + 14 : 8;
      const pos = clampCoords(targetX, targetY, rect.width || 228, rect.height || 260, topReserve);
      clampedX = pos.x;
      clampedY = pos.y;
      if (hasMini) {
        const aboveY = pos.y - miniH - 6;
        miniX = Math.round(Math.max(8, Math.min(vw - miniW - 8, pos.x)));
        miniY = Math.round(
          aboveY >= 8 ? aboveY : Math.min(vh - miniH - 8, pos.y + (rect.height || 200) + 6)
        );
      }
    });
  });

  onMount(() => {
    void getSystemFonts()
      .then((res) => {
        if (Array.isArray(res) && res.length > 0) availableFonts = res;
      })
      .catch(() => {});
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
    if (target && (menuEl?.contains(target) || subMenuEl?.contains(target) || miniBarEl?.contains(target))) return;
    onClose();
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      if (stylesOpen) {
        stylesOpen = false;
      } else if (openSubIdx !== null) {
        openSubIdx = null;
      } else {
        onClose();
      }
    }
  }

  function handleWindowScroll(e: Event) {
    if (!open) return;
    const target = e.target as Node | null;
    if (target && (menuEl?.contains(target) || subMenuEl?.contains(target) || miniBarEl?.contains(target))) return;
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
  <div use:portal class="juno-ctx-portal">
  <!-- Microsoft Office-Style Floating Mini-Toolbar perched above the Context Menu -->
  {#if miniToolbar}
    {@const mt = miniToolbar}
    <div
      bind:this={miniBarEl}
      class="juno-mini-toolbar aerogel-rain"
      role="toolbar"
      aria-label="Quick Formatting Toolbar"
      tabindex="-1"
      style="left: {miniX}px; top: {miniY}px;"
      oncontextmenu={(e) => e.preventDefault()}
    >
      <div class="mt-rows">
        <!-- Row 1: Font Family, Size, A^, Av, Format Painter -->
        <div class="mt-row">
          <select
            class="mt-sel mt-font-sel inner-fill"
            aria-label="Font family"
            value={primaryFontName}
            style="font-family: {sanitizeHfFontFamily(primaryFontName) || 'Segoe UI'}, sans-serif;"
            onchange={(e) => mt.onFontFamily((e.currentTarget as HTMLSelectElement).value)}
          >
            {#each miniFontOptions as f (f)}
              <option value={f} style="font-family: {sanitizeHfFontFamily(f) || 'Segoe UI'}, sans-serif;">{f}</option>
            {/each}
          </select>

          <select
            class="mt-sel mt-size-sel inner-fill"
            aria-label="Font size"
            value={String(Math.round(mt.fontSize || 12))}
            onchange={(e) => mt.onFontSize(Number((e.currentTarget as HTMLSelectElement).value))}
          >
            {#if !MINI_FONT_SIZES.includes(Math.round(mt.fontSize || 12))}
              <option value={String(Math.round(mt.fontSize || 12))}>{Math.round(mt.fontSize || 12)}</option>
            {/if}
            {#each MINI_FONT_SIZES as sz (sz)}
              <option value={String(sz)}>{sz}</option>
            {/each}
          </select>

          <button
            type="button"
            class="mt-btn"
            title="Increase Font Size"
            aria-label="Increase font size"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onStepFontSize(1)}
          >A<sup>^</sup></button>
          <button
            type="button"
            class="mt-btn"
            title="Decrease Font Size"
            aria-label="Decrease font size"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onStepFontSize(-1)}
          >A<sup>v</sup></button>
          {#if mt.onFormatPainter}
            <button
              type="button"
              class="mt-btn"
              class:active={Boolean(mt.formatPainterActive)}
              title="Format Painter"
              aria-label="Format Painter"
              onmousedown={(e) => e.preventDefault()}
              onclick={() => {
                mt.onFormatPainter?.();
                onClose();
              }}
            >🖌</button>
          {/if}
        </div>

        <!-- Row 2: B, I, U, Highlight, Font Color, Lists / Align -->
        <div class="mt-row">
          <button
            type="button"
            class="mt-btn"
            class:active={Boolean(mt.bold)}
            title="Bold (Ctrl+B)"
            aria-label="Bold"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onBold()}
          ><strong>B</strong></button>
          <button
            type="button"
            class="mt-btn"
            class:active={Boolean(mt.italic)}
            title="Italic (Ctrl+I)"
            aria-label="Italic"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onItalic()}
          ><em>I</em></button>
          <button
            type="button"
            class="mt-btn"
            class:active={Boolean(mt.underline)}
            title="Underline (Ctrl+U)"
            aria-label="Underline"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onUnderline()}
          ><u>U</u></button>

          <label class="mt-color-btn" title={mt.mode === 'word' ? 'Text Highlight Color' : 'Fill / Background Color'}>
            <span class="mt-col-ic">🖍</span>
            <span class="mt-col-bar" style="background: {sanitizeCssColor(mt.highlightColor, '#fde047')};"></span>
            <input
              type="color"
              class="mt-col-inp"
              value={mt.highlightColor && /^#[0-9a-fA-F]{6}$/.test(mt.highlightColor) ? mt.highlightColor : '#fde047'}
              oninput={(e) => mt.onHighlightColor((e.currentTarget as HTMLInputElement).value)}
            />
          </label>

          <label class="mt-color-btn" title="Font Color">
            <span class="mt-col-ic"><strong>A</strong></span>
            <span class="mt-col-bar" style="background: {sanitizeCssColor(mt.textColor, '#ef4444')};"></span>
            <input
              type="color"
              class="mt-col-inp"
              value={mt.textColor && /^#[0-9a-fA-F]{6}$/.test(mt.textColor) ? mt.textColor : '#ef4444'}
              oninput={(e) => mt.onTextColor((e.currentTarget as HTMLInputElement).value)}
            />
          </label>

          {#if mt.mode === 'word'}
            {#if mt.onBullets}
              <button
                type="button"
                class="mt-btn"
                title="Bulleted List"
                aria-label="Bulleted list"
                onmousedown={(e) => e.preventDefault()}
                onclick={() => mt.onBullets?.()}
              >•≡</button>
            {/if}
            {#if mt.onNumbering}
              <button
                type="button"
                class="mt-btn"
                title="Numbered List"
                aria-label="Numbered list"
                onmousedown={(e) => e.preventDefault()}
                onclick={() => mt.onNumbering?.()}
              >1.</button>
            {/if}
          {:else if mt.onAlign}
            <button
              type="button"
              class="mt-btn"
              class:active={mt.align === 'left'}
              title="Align Left"
              aria-label="Align left"
              onmousedown={(e) => e.preventDefault()}
              onclick={() => mt.onAlign?.('left')}
            >≡</button>
            <button
              type="button"
              class="mt-btn"
              class:active={mt.align === 'center'}
              title="Align Center"
              aria-label="Align center"
              onmousedown={(e) => e.preventDefault()}
              onclick={() => mt.onAlign?.('center')}
            >≣</button>
            <button
              type="button"
              class="mt-btn"
              class:active={mt.align === 'right'}
              title="Align Right"
              aria-label="Align right"
              onmousedown={(e) => e.preventDefault()}
              onclick={() => mt.onAlign?.('right')}
            >⫤</button>
          {/if}
        </div>
      </div>

      <!-- Right Vertical-Divided Quick Actions (Styles & New Comment / Bullets & Duplicate) -->
      {#if mt.mode === 'word' && (mt.onApplyStyle || mt.onNewComment)}
        <div class="mt-vdiv"></div>
        {#if mt.onApplyStyle}
          <div class="mt-style-wrap">
            <button
              type="button"
              class="mt-tall-btn"
              class:active={stylesOpen}
              title="Paragraph Styles"
              onmousedown={(e) => e.preventDefault()}
              onclick={() => (stylesOpen = !stylesOpen)}
            >
              <span class="mt-tall-ic">A🖌</span>
              <span class="mt-tall-lbl">Styles ▾</span>
            </button>
            {#if stylesOpen}
              <div class="mt-style-pop aerogel-rain">
                {#each ([
                  ['normal', 'Normal'],
                  ['h1', 'Heading 1'],
                  ['h2', 'Heading 2'],
                  ['title', 'Title'],
                  ['quote', 'Quote']
                ] as const) as [preset, lbl]}
                  <button
                    type="button"
                    class="ctx-row"
                    onmousedown={(e) => e.preventDefault()}
                    onclick={() => {
                      mt.onApplyStyle?.(preset);
                      stylesOpen = false;
                      onClose();
                    }}
                  >{lbl}</button>
                {/each}
              </div>
            {/if}
          </div>
        {/if}
        {#if mt.onNewComment}
          <div class="mt-vdiv"></div>
          <button
            type="button"
            class="mt-tall-btn"
            title="New Comment"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => {
              onClose();
              mt.onNewComment?.();
            }}
          >
            <span class="mt-tall-ic">💬+</span>
            <span class="mt-tall-lbl">New<br />Comment</span>
          </button>
        {/if}
      {:else if mt.mode === 'slides' && (mt.onBullets || mt.onDuplicate)}
        <div class="mt-vdiv"></div>
        {#if mt.onBullets}
          <button
            type="button"
            class="mt-tall-btn"
            class:active={Boolean(mt.bullets)}
            title="Toggle Bullets"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => mt.onBullets?.()}
          >
            <span class="mt-tall-ic">•≡</span>
            <span class="mt-tall-lbl">Bullets</span>
          </button>
        {/if}
        {#if mt.onDuplicate}
          <div class="mt-vdiv"></div>
          <button
            type="button"
            class="mt-tall-btn"
            title="Duplicate (Ctrl+D)"
            onmousedown={(e) => e.preventDefault()}
            onclick={() => {
              onClose();
              mt.onDuplicate?.();
            }}
          >
            <span class="mt-tall-ic">⧉</span>
            <span class="mt-tall-lbl">Duplicate</span>
          </button>
        {/if}
      {/if}
    </div>
  {/if}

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
  </div>
{/if}

<style>
  .juno-ctx-portal {
    position: fixed;
    inset: 0;
    z-index: 9600;
    pointer-events: none;
  }
  .juno-ctx-menu {
    position: fixed;
    z-index: 9602;
    pointer-events: auto;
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
    z-index: 9604;
    min-width: 192px;
  }
  .ctx-divider {
    height: 1px;
    margin: 4px 6px;
    background: rgba(var(--accent-rgb), 0.22);
    flex-shrink: 0;
  }
  .ctx-header {
    padding: 4px 10px 2px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
    flex-shrink: 0;
  }
  .ctx-row {
    width: 100%;
    flex-shrink: 0;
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

  /* Microsoft Office-Style Floating Mini-Toolbar */
  .juno-mini-toolbar {
    position: fixed;
    z-index: 9606;
    pointer-events: auto;
    display: inline-flex;
    align-items: stretch;
    gap: 5px;
    padding: 5px 7px;
    border-radius: 12px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.32);
    backdrop-filter: blur(18px);
    user-select: none;
  }
  .mt-rows {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .mt-row {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .mt-sel {
    height: 25px;
    border-radius: 6px;
    padding: 0 6px;
    font-size: 11.5px;
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    outline: none;
    cursor: pointer;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .mt-font-sel {
    width: 124px;
  }
  .mt-size-sel {
    width: 52px;
  }
  .mt-btn {
    height: 25px;
    min-width: 26px;
    padding: 0 6px;
    border-radius: 6px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    font-size: 12px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .mt-btn:hover,
  .mt-color-btn:hover,
  .mt-tall-btn:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .mt-btn.active,
  .mt-tall-btn.active {
    background: rgba(var(--accent-rgb), 0.24);
    border-color: rgba(var(--accent-rgb), 0.45);
    color: var(--brand, var(--ink));
  }
  .mt-color-btn {
    position: relative;
    height: 25px;
    width: 28px;
    border-radius: 6px;
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1px;
    cursor: pointer;
    overflow: hidden;
  }
  .mt-col-ic {
    font-size: 11.5px;
    line-height: 1;
  }
  .mt-col-bar {
    width: 15px;
    height: 3px;
    border-radius: 2px;
  }
  .mt-col-inp {
    position: absolute;
    inset: 0;
    opacity: 0;
    cursor: pointer;
    width: 100%;
    height: 100%;
    border: none;
  }
  .mt-vdiv {
    width: 1px;
    background: rgba(var(--accent-rgb), 0.22);
    margin: 2px 1px;
  }
  .mt-style-wrap {
    position: relative;
    display: flex;
    align-items: stretch;
  }
  .mt-tall-btn {
    min-width: 52px;
    padding: 4px 7px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    cursor: pointer;
  }
  .mt-tall-ic {
    font-size: 14px;
    line-height: 1.1;
  }
  .mt-tall-lbl {
    font-size: 10px;
    line-height: 1.15;
    color: var(--muted);
    text-align: center;
  }
  .mt-style-pop {
    position: absolute;
    top: calc(100% + 6px);
    left: 0;
    z-index: 1220;
    min-width: 132px;
    padding: 4px;
    border-radius: 10px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.98));
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.3);
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
</style>

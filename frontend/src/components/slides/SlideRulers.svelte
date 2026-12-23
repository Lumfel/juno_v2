<script lang="ts">
  import type { Snippet } from 'svelte';

  interface Props {
    enabled: boolean;
    /** Selected element bounds in 0..100% slide coordinates (optional highlight band on rulers) */
    selectionRect?: { x: number; y: number; w: number; h: number } | null;
    children: Snippet;
  }

  let { enabled = false, selectionRect = null, children }: Props = $props();

  let unit = $state<'in' | 'pct'>('in');
  let cursorPct = $state<{ x: number; y: number } | null>(null);
  let stageBoxEl = $state<HTMLDivElement | null>(null);

  // Standard 16:9 PowerPoint widescreen slide dimensions: 13.333 in × 7.5 in
  const H_INCHES = 13.33;
  const V_INCHES = 7.5;

  const hTicks = $derived.by(() => {
    const ticks: Array<{ pct: number; major: boolean; mid: boolean; label: string }> = [];
    if (unit === 'in') {
      for (let q = 0; q <= Math.floor(H_INCHES * 4); q++) {
        const val = q / 4;
        const pct = (val / H_INCHES) * 100;
        const major = q % 4 === 0;
        const mid = q % 2 === 0 && !major;
        ticks.push({ pct, major, mid, label: major ? String(val) : '' });
      }
    } else {
      for (let p = 0; p <= 100; p += 2) {
        const major = p % 10 === 0;
        const mid = p % 5 === 0 && !major;
        ticks.push({ pct: p, major, mid, label: major ? `${p}` : '' });
      }
    }
    return ticks;
  });

  const vTicks = $derived.by(() => {
    const ticks: Array<{ pct: number; major: boolean; mid: boolean; label: string }> = [];
    if (unit === 'in') {
      for (let q = 0; q <= Math.floor(V_INCHES * 4); q++) {
        const val = q / 4;
        const pct = (val / V_INCHES) * 100;
        const major = q % 4 === 0;
        const mid = q % 2 === 0 && !major;
        ticks.push({ pct, major, mid, label: major ? String(val) : '' });
      }
    } else {
      for (let p = 0; p <= 100; p += 2) {
        const major = p % 10 === 0;
        const mid = p % 5 === 0 && !major;
        ticks.push({ pct: p, major, mid, label: major ? `${p}` : '' });
      }
    }
    return ticks;
  });

  function handlePointerMove(e: PointerEvent) {
    if (!enabled || !stageBoxEl) return;
    const r = stageBoxEl.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const x = Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100));
    const y = Math.max(0, Math.min(100, ((e.clientY - r.top) / r.height) * 100));
    cursorPct = { x, y };
  }

  function handlePointerLeave() {
    cursorPct = null;
  }

  function toggleUnit() {
    unit = unit === 'in' ? 'pct' : 'in';
  }
</script>

<div class="ruler-shell" class:with-rulers={enabled}>
  {#if enabled}
    <!-- Origin Corner Unit Switcher -->
    <button
      type="button"
      class="ruler-corner"
      onclick={toggleUnit}
      title="Switch ruler units (Inches / Percent)"
      aria-label="Switch ruler units"
    >
      {unit === 'in' ? 'in' : '%'}
    </button>

    <!-- Horizontal Ruler (13.33 in or 0-100%) -->
    <div class="ruler-h" aria-hidden="true">
      {#if selectionRect}
        <div
          class="ruler-sel-h"
          style="left: {Math.max(0, selectionRect.x)}%; width: {Math.min(100, selectionRect.w)}%;"
        ></div>
      {/if}
      {#each hTicks as t (t.pct)}
        <div
          class="tick-h"
          class:major={t.major}
          class:mid={t.mid}
          style="left: {t.pct}%;"
        >
          {#if t.label}
            <span class="tick-lbl-h">{t.label}</span>
          {/if}
        </div>
      {/each}
      {#if cursorPct}
        <div class="cursor-tick-h" style="left: {cursorPct.x}%;"></div>
      {/if}
    </div>

    <!-- Vertical Ruler (7.5 in or 0-100%) -->
    <div class="ruler-v" aria-hidden="true">
      {#if selectionRect}
        <div
          class="ruler-sel-v"
          style="top: {Math.max(0, selectionRect.y)}%; height: {Math.min(100, selectionRect.h)}%;"
        ></div>
      {/if}
      {#each vTicks as t (t.pct)}
        <div
          class="tick-v"
          class:major={t.major}
          class:mid={t.mid}
          style="top: {t.pct}%;"
        >
          {#if t.label}
            <span class="tick-lbl-v">{t.label}</span>
          {/if}
        </div>
      {/each}
      {#if cursorPct}
        <div class="cursor-tick-v" style="top: {cursorPct.y}%;"></div>
      {/if}
    </div>
  {/if}

  <!-- Stage Slot -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    bind:this={stageBoxEl}
    class="ruler-stage-slot"
    onpointermove={handlePointerMove}
    onpointerleave={handlePointerLeave}
  >
    {@render children()}
  </div>
</div>

<style>
  .ruler-shell {
    width: min(100%, 920px);
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto;
  }
  .ruler-shell.with-rulers {
    width: min(100%, 944px);
    grid-template-columns: 24px minmax(0, 1fr);
    grid-template-rows: 22px auto;
  }
  .ruler-corner {
    grid-column: 1;
    grid-row: 1;
    background: var(--panel);
    color: var(--muted);
    border: 1px solid rgba(var(--accent-rgb), 0.25);
    border-radius: 7px 0 0 0;
    font-size: 9px;
    font-weight: 700;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0;
  }
  .ruler-corner:hover {
    color: var(--ink);
  }
  .ruler-h {
    grid-column: 2;
    grid-row: 1;
    position: relative;
    background: var(--panel);
    border-top: 1px solid rgba(var(--accent-rgb), 0.25);
    border-right: 1px solid rgba(var(--accent-rgb), 0.25);
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.25);
    border-radius: 0 7px 0 0;
    overflow: hidden;
    user-select: none;
  }
  .ruler-v {
    grid-column: 1;
    grid-row: 2;
    position: relative;
    background: var(--panel);
    border-left: 1px solid rgba(var(--accent-rgb), 0.25);
    border-right: 1px solid rgba(var(--accent-rgb), 0.25);
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.25);
    border-radius: 0 0 0 7px;
    overflow: hidden;
    user-select: none;
  }
  .ruler-stage-slot {
    grid-column: 1;
    grid-row: 1;
    min-width: 0;
  }
  .ruler-shell.with-rulers .ruler-stage-slot {
    grid-column: 2;
    grid-row: 2;
  }
  .ruler-sel-h {
    position: absolute;
    top: 0;
    bottom: 0;
    background: rgba(var(--accent-rgb), 0.22);
    pointer-events: none;
  }
  .ruler-sel-v {
    position: absolute;
    left: 0;
    right: 0;
    background: rgba(var(--accent-rgb), 0.22);
    pointer-events: none;
  }
  .tick-h {
    position: absolute;
    bottom: 0;
    width: 1px;
    height: 4px;
    background: var(--muted);
    opacity: 0.5;
  }
  .tick-h.mid {
    height: 7px;
    opacity: 0.7;
  }
  .tick-h.major {
    height: 11px;
    opacity: 0.9;
  }
  .tick-lbl-h {
    position: absolute;
    top: -10px;
    left: 3px;
    font-size: 8.5px;
    font-family: Consolas, monospace;
    color: var(--muted);
    line-height: 1;
  }
  .tick-v {
    position: absolute;
    right: 0;
    height: 1px;
    width: 4px;
    background: var(--muted);
    opacity: 0.5;
  }
  .tick-v.mid {
    width: 7px;
    opacity: 0.7;
  }
  .tick-v.major {
    width: 11px;
    opacity: 0.9;
  }
  .tick-lbl-v {
    position: absolute;
    left: -10px;
    top: 2px;
    font-size: 8px;
    font-family: Consolas, monospace;
    color: var(--muted);
    line-height: 1;
  }
  .cursor-tick-h {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 1.5px;
    background: var(--brand, #f97316);
    pointer-events: none;
  }
  .cursor-tick-v {
    position: absolute;
    left: 0;
    right: 0;
    height: 1.5px;
    background: var(--brand, #f97316);
    pointer-events: none;
  }
</style>

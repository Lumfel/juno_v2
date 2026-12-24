<script lang="ts">
  import type { DocCustomMargins, DocIndents, DocTabStop } from '../../lib/bridge';

  interface Props {
    paperWidthPx: number;
    paperMinHeightPx: number;
    zoom: number;
    screenDpi?: number;
    marginPx: { top: number; bottom: number; left: number; right: number };
    indents: DocIndents;
    tabStops?: DocTabStop[];
    customMargins: DocCustomMargins;
    rulerInches: number[];
    usableWidthIn: number;
    unit?: 'in' | 'cm';
    hasParaSelection?: boolean;
    onUnitChange?: (next: 'in' | 'cm') => void;
    onUpdateIndents: (next: DocIndents) => void;
    onUpdateTabStops?: (next: DocTabStop[]) => void;
    onUpdateMargins: (next: DocCustomMargins) => void;
  }

  let {
    paperWidthPx,
    paperMinHeightPx,
    zoom,
    screenDpi = 96,
    marginPx,
    indents,
    tabStops = [],
    customMargins,
    rulerInches,
    usableWidthIn,
    unit = 'in',
    hasParaSelection = false,
    onUnitChange,
    onUpdateIndents,
    onUpdateTabStops,
    onUpdateMargins
  }: Props = $props();

  const CM_PER_IN = 2.54;

  let hRulerEl = $state<HTMLDivElement | null>(null);
  let ticksEl = $state<HTMLDivElement | null>(null);
  let activeTabAlign = $state<'left' | 'center' | 'right'>('left');

  type DragKind = 'first' | 'hanging' | 'left' | 'right' | 'marginL' | 'marginR' | 'tab';
  let dragKind = $state<DragKind | null>(null);
  let dragTabIdx = $state<number>(-1);
  let dragReadout = $state<{ label: string; xPct: number } | null>(null);
  let dragLeftStart = $state<{ startIn: number; baseLeft: number; baseFirst: number; baseHang: number } | null>(null);

  const scaledW = $derived(Math.round((paperWidthPx * zoom) / 100));
  const scaledH = $derived(Math.round((paperMinHeightPx * zoom) / 100));

  const majorTicks = $derived.by(() => {
    if (unit === 'cm') {
      const totalCm = Math.max(2, Math.floor(usableWidthIn * CM_PER_IN));
      return Array.from({ length: totalCm + 1 }, (_, cm) => ({
        label: String(cm),
        pct: Math.min(100, (cm / (usableWidthIn * CM_PER_IN)) * 100)
      }));
    }
    const maxIn = Math.max(1, rulerInches[rulerInches.length - 1] ?? Math.floor(usableWidthIn));
    return Array.from({ length: maxIn + 1 }, (_, i) => ({
      label: String(i),
      pct: Math.min(100, (i / Math.max(1, usableWidthIn)) * 100)
    }));
  });

  const minorTicks = $derived.by(() => {
    const out: Array<{ pct: number; tall: boolean }> = [];
    if (unit === 'cm') {
      const totalCm = usableWidthIn * CM_PER_IN;
      const steps = Math.floor(totalCm * 4);
      for (let i = 1; i < steps; i++) {
        if (i % 4 === 0) continue;
        out.push({ pct: (i / (totalCm * 4)) * 100, tall: i % 2 === 0 });
      }
      return out;
    }
    const steps = Math.floor(usableWidthIn * 8);
    for (let i = 1; i < steps; i++) {
      if (i % 8 === 0) continue;
      out.push({ pct: (i / (usableWidthIn * 8)) * 100, tall: i % 4 === 0 });
    }
    return out;
  });

  const vertTicks = $derived.by(() => {
    const totalIn = paperMinHeightPx / screenDpi;
    if (unit === 'cm') {
      const n = Math.max(4, Math.floor(totalIn * CM_PER_IN));
      return Array.from({ length: n + 1 }, (_, i) => i);
    }
    return Array.from({ length: Math.max(4, Math.floor(totalIn)) + 1 }, (_, i) => i);
  });

  const firstLinePosIn = $derived(Math.max(0, indents.left_in + indents.first_line_in));
  const hangingPosIn = $derived(Math.max(0, indents.left_in + indents.hanging_in));
  const leftBasePosIn = $derived(Math.max(0, indents.left_in + indents.hanging_in));

  function formatLen(inches: number): string {
    if (unit === 'cm') return `${(inches * CM_PER_IN).toFixed(2)} cm`;
    return `${inches.toFixed(2)}"`;
  }

  function snapIn(val: number, lo: number, hi: number): number {
    const step = unit === 'cm' ? 0.25 / CM_PER_IN : 0.125;
    const snapped = Math.round(val / step) * step;
    return Math.round(Math.max(lo, Math.min(hi, snapped)) * 100) / 100;
  }

  function toPct(posIn: number): number {
    return Math.min(99, Math.max(0, (posIn / Math.max(1, usableWidthIn)) * 100));
  }

  function cycleTabAlign() {
    activeTabAlign =
      activeTabAlign === 'left' ? 'center' : activeTabAlign === 'center' ? 'right' : 'left';
  }

  function tabGlyph(al: 'left' | 'center' | 'right'): string {
    return al === 'center' ? '┴' : al === 'right' ? '⌋' : '⌊';
  }

  function getPointerInchesFromLeftMargin(clientX: number): number {
    if (!hRulerEl) return 0;
    const rect = hRulerEl.getBoundingClientRect();
    const scale = Math.max(0.3, zoom / 100);
    const localX = (clientX - rect.left) / scale;
    return (localX - marginPx.left) / screenDpi;
  }

  function startDrag(kind: DragKind, e: PointerEvent, tabIndex = -1) {
    e.preventDefault();
    e.stopPropagation();
    dragKind = kind;
    dragTabIdx = tabIndex;
    if (kind === 'left') {
      dragLeftStart = {
        startIn: getPointerInchesFromLeftMargin(e.clientX),
        baseLeft: indents.left_in,
        baseFirst: indents.first_line_in,
        baseHang: indents.hanging_in
      };
    } else {
      dragLeftStart = null;
    }
    try {
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    } catch {
      // ignore synthetic events
    }
  }

  function handleTicksClick(e: MouseEvent) {
    if (dragKind !== null || !ticksEl || !onUpdateTabStops) return;
    // Ignore clicks on buttons/pins inside the tick bar
    if ((e.target as HTMLElement)?.closest('button')) return;
    const rect = ticksEl.getBoundingClientRect();
    const rel = (e.clientX - rect.left) / Math.max(1, rect.width);
    const rawIn = rel * usableWidthIn;
    const pos = snapIn(rawIn, 0.125, Math.max(0.5, usableWidthIn - 0.125));
    // If clicking right on an existing tab stop within 0.12", skip duplicate
    if (tabStops.some((t) => Math.abs(t.pos_in - pos) < 0.1)) return;
    const next = [...tabStops, { pos_in: pos, align: activeTabAlign }]
      .sort((a, b) => a.pos_in - b.pos_in)
      .slice(0, 16);
    onUpdateTabStops(next);
  }

  function removeTabStop(idx: number, e?: Event) {
    e?.preventDefault();
    e?.stopPropagation();
    if (!onUpdateTabStops) return;
    onUpdateTabStops(tabStops.filter((_, i) => i !== idx));
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragKind || !hRulerEl) return;
    const rect = hRulerEl.getBoundingClientRect();
    const scale = Math.max(0.3, zoom / 100);
    const localX = (e.clientX - rect.left) / scale;
    const leftEdge = marginPx.left;
    const rightEdge = paperWidthPx - marginPx.right;
    const posIn = (localX - leftEdge) / screenDpi;

    if (dragKind === 'marginL') {
      const nextLeft = snapIn(localX / screenDpi, 0.25, 2.5);
      onUpdateMargins({ ...customMargins, left_in: nextLeft });
      dragReadout = { label: `Left Margin: ${formatLen(nextLeft)}`, xPct: 4 };
    } else if (dragKind === 'marginR') {
      const nextRight = snapIn((paperWidthPx - localX) / screenDpi, 0.25, 2.5);
      onUpdateMargins({ ...customMargins, right_in: nextRight });
      dragReadout = { label: `Right Margin: ${formatLen(nextRight)}`, xPct: 92 };
    } else if (dragKind === 'first') {
      const target = snapIn(posIn, 0, Math.min(3.0, usableWidthIn - 0.75));
      if (target >= hangingPosIn) {
        const nextFirst = Math.round(Math.max(0, target - indents.left_in) * 100) / 100;
        onUpdateIndents({ ...indents, first_line_in: nextFirst, hanging_in: 0 });
        dragReadout = { label: `First-Line: ${formatLen(nextFirst)}`, xPct: toPct(target) };
      } else {
        const nextHang = Math.round(Math.max(0, hangingPosIn - target) * 100) / 100;
        onUpdateIndents({ ...indents, left_in: target, first_line_in: 0, hanging_in: nextHang });
        dragReadout = { label: `First-Line: ${formatLen(target)} (Hang ${formatLen(nextHang)})`, xPct: toPct(target) };
      }
    } else if (dragKind === 'hanging') {
      const target = snapIn(posIn, 0, Math.min(3.0, usableWidthIn - 0.75));
      if (target >= firstLinePosIn) {
        const nextHang = Math.round(Math.max(0, target - firstLinePosIn) * 100) / 100;
        onUpdateIndents({ ...indents, left_in: firstLinePosIn, first_line_in: 0, hanging_in: nextHang });
        dragReadout = { label: `Hanging: ${formatLen(nextHang)}`, xPct: toPct(target) };
      } else {
        const nextFirst = Math.round(Math.max(0, firstLinePosIn - target) * 100) / 100;
        onUpdateIndents({ ...indents, left_in: target, first_line_in: nextFirst, hanging_in: 0 });
        dragReadout = { label: `Left: ${formatLen(target)} · First: ${formatLen(nextFirst)}`, xPct: toPct(target) };
      }
    } else if (dragKind === 'left' && dragLeftStart) {
      const delta = posIn - dragLeftStart.startIn;
      const nextLeft = snapIn(dragLeftStart.baseLeft + delta, 0, Math.min(2.5, usableWidthIn - 1.0));
      onUpdateIndents({
        ...indents,
        left_in: nextLeft,
        first_line_in: dragLeftStart.baseFirst,
        hanging_in: dragLeftStart.baseHang
      });
      dragReadout = { label: `Left Indent: ${formatLen(nextLeft)}`, xPct: toPct(nextLeft + dragLeftStart.baseHang) };
    } else if (dragKind === 'right') {
      const nextRight = snapIn((rightEdge - localX) / screenDpi, 0, Math.min(2.5, usableWidthIn - 1.0));
      onUpdateIndents({ ...indents, right_in: nextRight });
      dragReadout = { label: `Right Indent: ${formatLen(nextRight)}`, xPct: toPct(usableWidthIn - nextRight) };
    } else if (dragKind === 'tab' && dragTabIdx >= 0 && onUpdateTabStops) {
      const dy = Math.abs(e.clientY - (rect.top + rect.height / 2));
      if (dy > 26) {
        // Pulled off ruler vertically -> preview removal
        dragReadout = { label: 'Release to remove tab stop', xPct: toPct(Math.max(0, posIn)) };
        return;
      }
      const nextPos = snapIn(posIn, 0.125, Math.max(0.5, usableWidthIn - 0.125));
      const nextTabs = tabStops.map((t, i) => (i === dragTabIdx ? { ...t, pos_in: nextPos } : t));
      onUpdateTabStops(nextTabs);
      const al = tabStops[dragTabIdx]?.align ?? 'left';
      dragReadout = { label: `${al[0].toUpperCase() + al.slice(1)} Tab: ${formatLen(nextPos)}`, xPct: toPct(nextPos) };
    }
  }

  function stopDrag(e?: PointerEvent) {
    if (dragKind === 'tab' && dragTabIdx >= 0 && e && hRulerEl && onUpdateTabStops) {
      const rect = hRulerEl.getBoundingClientRect();
      const dy = Math.abs(e.clientY - (rect.top + rect.height / 2));
      if (dy > 26) {
        onUpdateTabStops(tabStops.filter((_, i) => i !== dragTabIdx));
      } else {
        onUpdateTabStops([...tabStops].sort((a, b) => a.pos_in - b.pos_in));
      }
    }
    dragKind = null;
    dragTabIdx = -1;
    dragLeftStart = null;
    dragReadout = null;
  }
</script>

<!-- Interactive Horizontal Ruler (Inch/cm, 4 Indent Markers, Click-to-Place Tab Stops) -->
<div
  class="h-ruler-wrap hairline-b no-print"
  role="group"
  aria-label="Interactive horizontal page ruler"
  onpointermove={onPointerMove}
  onpointerup={stopDrag}
  onpointercancel={stopDrag}
>
  <div class="ruler-controls">
    <button
      type="button"
      class="rc-btn inner-fill"
      onclick={cycleTabAlign}
      title="Tab stop type: {activeTabAlign} tab (click to cycle Left / Center / Right; click ruler to place)"
      aria-label="Cycle tab stop alignment"
    >
      {tabGlyph(activeTabAlign)}
    </button>
    <button
      type="button"
      class="rc-btn unit-btn inner-fill"
      onclick={() => onUnitChange?.(unit === 'in' ? 'cm' : 'in')}
      title="Switch ruler units between Inches and Centimeters"
      aria-label="Toggle ruler units"
    >
      {unit}
    </button>
  </div>

  <div class="h-ruler" bind:this={hRulerEl} style="width: {scaledW}px;">
    <div class="r-margin" style="width: {Math.round((marginPx.left * zoom) / 100)}px;">
      <button
        type="button"
        class="margin-handle right"
        onpointerdown={(e) => startDrag('marginL', e)}
        title="Drag left margin ({formatLen(marginPx.left / screenDpi)})"
        aria-label="Drag left margin"
      ></button>
    </div>

    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="r-ticks"
      bind:this={ticksEl}
      onclick={handleTicksClick}
      title={hasParaSelection
        ? 'Click ruler to place a tab stop for the active paragraph · Drag markers to adjust indents'
        : 'Click ruler to place a tab stop · Drag markers to adjust indents'}
    >
      {#each minorTicks as mt}
        <span class="r-minor" class:tall={mt.tall} style="left: {mt.pct}%;"></span>
      {/each}

      {#each majorTicks as t}
        <span class="r-tick" style="left: {t.pct}%;">{t.label}</span>
      {/each}

      <!-- Placed Tab Stops (drag horizontally to move; drag off or right-click to remove) -->
      {#each tabStops as tb, idx (`${idx}-${tb.align}`)}
        <button
          type="button"
          class="tab-stop-pin"
          style="left: {toPct(tb.pos_in)}%;"
          onpointerdown={(e) => startDrag('tab', e, idx)}
          oncontextmenu={(e) => removeTabStop(idx, e)}
          ondblclick={(e) => removeTabStop(idx, e)}
          title="{tb.align[0].toUpperCase() + tb.align.slice(1)} tab at {formatLen(tb.pos_in)} — drag to move, drag down or right-click to remove"
          aria-label="{tb.align} tab stop at {formatLen(tb.pos_in)}"
        >
          {tabGlyph(tb.align)}
        </button>
      {/each}

      <!-- 1. First-Line Indent (top downward triangle) -->
      <button
        type="button"
        class="indent-pin top-tri"
        style="left: {toPct(firstLinePosIn)}%;"
        onpointerdown={(e) => startDrag('first', e)}
        title="First-Line Indent ({formatLen(indents.first_line_in)}) — drag to adjust"
        aria-label="Drag first-line indent"
      >▼</button>

      <!-- 2. Hanging Indent (middle upward triangle) -->
      <button
        type="button"
        class="indent-pin hang-tri"
        style="left: {toPct(hangingPosIn)}%;"
        onpointerdown={(e) => startDrag('hanging', e)}
        title="Hanging Indent ({formatLen(indents.hanging_in)}) — drag to adjust wrapped lines"
        aria-label="Drag hanging indent"
      >▲</button>

      <!-- 3. Left Indent (bottom square moving left + first/hanging together) -->
      <button
        type="button"
        class="indent-pin left-box"
        style="left: {toPct(leftBasePosIn)}%;"
        onpointerdown={(e) => startDrag('left', e)}
        title="Left Indent ({formatLen(indents.left_in)}) — drag to shift entire paragraph left edge"
        aria-label="Drag left indent"
      >▪</button>

      <!-- 4. Right Indent (right upward triangle) -->
      <button
        type="button"
        class="indent-pin right-tri"
        style="right: {toPct(indents.right_in)}%;"
        onpointerdown={(e) => startDrag('right', e)}
        title="Right Indent ({formatLen(indents.right_in)}) — drag to adjust"
        aria-label="Drag right indent"
      >▲</button>

      {#if dragReadout}
        <div class="drag-tip" style="left: {Math.min(86, Math.max(14, dragReadout.xPct))}%;">
          {dragReadout.label}
        </div>
      {/if}
    </div>

    <div class="r-margin" style="width: {Math.round((marginPx.right * zoom) / 100)}px;">
      <button
        type="button"
        class="margin-handle left"
        onpointerdown={(e) => startDrag('marginR', e)}
        title="Drag right margin ({formatLen(marginPx.right / screenDpi)})"
        aria-label="Drag right margin"
      ></button>
    </div>
  </div>
</div>

<!-- Synchronized Vertical Ruler Rail -->
<div class="v-ruler-float no-print" style="height: {Math.min(scaledH, 680)}px;" aria-hidden="true">
  <div class="v-margin" style="height: {Math.round((marginPx.top * zoom) / 100)}px;"></div>
  <div class="v-ticks">
    {#each vertTicks as vt}
      <span class="v-tick">{vt}</span>
    {/each}
  </div>
</div>

<style>
  .h-ruler-wrap {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 4px 14px;
    background: rgba(var(--bg-rgb), 0.22);
    overflow: visible;
    user-select: none;
    position: relative;
    z-index: 6;
  }
  .ruler-controls {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    flex-shrink: 0;
  }
  .rc-btn {
    height: 22px;
    min-width: 24px;
    padding: 0 5px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 700;
    color: var(--ink);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border: 1px solid rgba(var(--accent-rgb), 0.22);
  }
  .rc-btn:hover {
    border-color: var(--accent);
    color: var(--accent);
  }
  .unit-btn {
    font-size: 9.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    min-width: 26px;
  }
  .h-ruler {
    position: relative;
    height: 24px;
    display: flex;
    align-items: center;
    background: rgba(var(--panel-rgb), 0.78);
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    border-radius: 4px;
    font-size: 9px;
    color: var(--muted);
    flex-shrink: 0;
  }
  .r-margin {
    position: relative;
    height: 100%;
    background: rgba(var(--accent-rgb), 0.14);
    flex-shrink: 0;
  }
  .margin-handle {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 6px;
    cursor: ew-resize;
    background: transparent;
  }
  .margin-handle.right {
    right: -3px;
  }
  .margin-handle.left {
    left: -3px;
  }
  .r-ticks {
    position: relative;
    flex: 1;
    height: 100%;
    cursor: crosshair;
  }
  .r-minor {
    position: absolute;
    bottom: 0;
    width: 1px;
    height: 4px;
    background: rgba(var(--ink-rgb, 200, 200, 210), 0.24);
    pointer-events: none;
  }
  .r-minor.tall {
    height: 7px;
    background: rgba(var(--ink-rgb, 200, 200, 210), 0.42);
  }
  .r-tick {
    position: absolute;
    top: 50%;
    transform: translate(-50%, -50%);
    opacity: 0.82;
    pointer-events: none;
    font-size: 8.5px;
    font-variant-numeric: tabular-nums;
  }
  .tab-stop-pin {
    position: absolute;
    bottom: 0;
    transform: translateX(-50%);
    font-size: 11px;
    line-height: 1;
    font-weight: 800;
    color: var(--brand, #f97316);
    cursor: ew-resize;
    padding: 0 2px;
    z-index: 4;
    background: transparent;
  }
  .tab-stop-pin:hover {
    transform: translateX(-50%) scale(1.2);
  }
  .indent-pin {
    position: absolute;
    font-size: 9px;
    line-height: 1;
    color: var(--accent);
    cursor: ew-resize;
    padding: 0 2px;
    transform: translateX(-50%);
    z-index: 5;
    background: transparent;
  }
  .indent-pin.top-tri {
    top: -1px;
  }
  .indent-pin.hang-tri {
    bottom: 4px;
    font-size: 8.5px;
  }
  .indent-pin.left-box {
    bottom: -3px;
    font-size: 10px;
    color: var(--brand, var(--accent));
  }
  .indent-pin.right-tri {
    bottom: 0;
    transform: translateX(50%);
  }
  .drag-tip {
    position: absolute;
    top: 26px;
    transform: translateX(-50%);
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 10px;
    font-weight: 600;
    white-space: nowrap;
    background: rgba(var(--panel-rgb), 0.96);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
    pointer-events: none;
    z-index: 20;
  }
  .v-ruler-float {
    position: absolute;
    left: 6px;
    top: 32px;
    width: 18px;
    border-radius: 4px;
    background: rgba(var(--panel-rgb), 0.62);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    pointer-events: none;
    z-index: 4;
  }
  .v-margin {
    background: rgba(var(--accent-rgb), 0.14);
    flex-shrink: 0;
  }
  .v-ticks {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    padding: 4px 0;
    font-size: 8.5px;
    color: var(--muted);
  }
  .v-tick {
    opacity: 0.7;
  }
  @media (max-width: 900px) {
    .v-ruler-float {
      display: none;
    }
  }
</style>

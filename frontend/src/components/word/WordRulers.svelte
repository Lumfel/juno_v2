<script lang="ts">
  import type { DocCustomMargins, DocIndents } from '../../lib/bridge';

  interface Props {
    paperWidthPx: number;
    paperMinHeightPx: number;
    zoom: number;
    screenDpi?: number;
    marginPx: { top: number; bottom: number; left: number; right: number };
    indents: DocIndents;
    customMargins: DocCustomMargins;
    rulerInches: number[];
    usableWidthIn: number;
    onUpdateIndents: (next: DocIndents) => void;
    onUpdateMargins: (next: DocCustomMargins) => void;
  }

  let {
    paperWidthPx,
    paperMinHeightPx,
    zoom,
    screenDpi = 96,
    marginPx,
    indents,
    customMargins,
    rulerInches,
    usableWidthIn,
    onUpdateIndents,
    onUpdateMargins
  }: Props = $props();

  let hRulerEl = $state<HTMLDivElement | null>(null);
  let dragKind = $state<'first' | 'left' | 'right' | 'marginL' | 'marginR' | null>(null);

  const scaledW = $derived(Math.round((paperWidthPx * zoom) / 100));
  const scaledH = $derived(Math.round((paperMinHeightPx * zoom) / 100));
  const vertInches = $derived(
    Array.from({ length: Math.max(4, Math.floor(paperMinHeightPx / screenDpi)) + 1 }, (_, i) => i)
  );

  function clamp(v: number, lo: number, hi: number): number {
    return Math.round(Math.max(lo, Math.min(hi, v)) * 20) / 20;
  }

  function startDrag(kind: typeof dragKind, e: PointerEvent) {
    e.preventDefault();
    dragKind = kind;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragKind || !hRulerEl) return;
    const rect = hRulerEl.getBoundingClientRect();
    const scale = Math.max(0.3, zoom / 100);
    const localX = (e.clientX - rect.left) / scale;
    const leftEdge = marginPx.left;
    const rightEdge = paperWidthPx - marginPx.right;

    if (dragKind === 'marginL') {
      const nextLeft = clamp(localX / screenDpi, 0.25, 2.5);
      onUpdateMargins({ ...customMargins, left_in: nextLeft });
    } else if (dragKind === 'marginR') {
      const nextRight = clamp((paperWidthPx - localX) / screenDpi, 0.25, 2.5);
      onUpdateMargins({ ...customMargins, right_in: nextRight });
    } else if (dragKind === 'first') {
      const deltaIn = clamp((localX - leftEdge) / screenDpi - indents.left_in, 0, 2.5);
      onUpdateIndents({ ...indents, first_line_in: deltaIn, hanging_in: 0 });
    } else if (dragKind === 'left') {
      const nextLeft = clamp((localX - leftEdge) / screenDpi, 0, 2.5);
      onUpdateIndents({ ...indents, left_in: nextLeft });
    } else if (dragKind === 'right') {
      const nextRight = clamp((rightEdge - localX) / screenDpi, 0, 2.5);
      onUpdateIndents({ ...indents, right_in: nextRight });
    }
  }

  function stopDrag() {
    dragKind = null;
  }
</script>

<!-- Synchronized Horizontal Ruler (draggable margin & indent stops) -->
<div class="h-ruler-wrap hairline-b no-print" role="group" aria-label="Horizontal page ruler" onpointermove={onPointerMove} onpointerup={stopDrag}>
  <div class="h-ruler" bind:this={hRulerEl} style="width: {scaledW}px;">
    <div class="r-margin" style="width: {Math.round((marginPx.left * zoom) / 100)}px;">
      <button
        type="button"
        class="margin-handle right"
        onpointerdown={(e) => startDrag('marginL', e)}
        title="Drag left margin ({(marginPx.left / screenDpi).toFixed(2)}&quot;)"
        aria-label="Drag left margin"
      ></button>
    </div>

    <div class="r-ticks">
      {#each rulerInches as inch}
        <span class="r-tick">{inch}</span>
      {/each}

      <!-- First-line indent stop (top triangle) -->
      <button
        type="button"
        class="indent-pin top"
        style="left: {Math.min(96, Math.max(0, ((indents.left_in + indents.first_line_in) / usableWidthIn) * 100))}%;"
        onpointerdown={(e) => startDrag('first', e)}
        title="First-line indent ({indents.first_line_in.toFixed(2)}&quot;) — drag to adjust"
        aria-label="Drag first-line indent"
      >▼</button>

      <!-- Left indent stop (bottom triangle) -->
      <button
        type="button"
        class="indent-pin bot"
        style="left: {Math.min(96, Math.max(0, ((indents.left_in + indents.hanging_in) / usableWidthIn) * 100))}%;"
        onpointerdown={(e) => startDrag('left', e)}
        title="Left indent ({(indents.left_in + indents.hanging_in).toFixed(2)}&quot;) — drag to adjust"
        aria-label="Drag left indent"
      >▲</button>

      <!-- Right indent stop -->
      <button
        type="button"
        class="indent-pin bot right-pin"
        style="right: {Math.min(96, Math.max(0, (indents.right_in / usableWidthIn) * 100))}%;"
        onpointerdown={(e) => startDrag('right', e)}
        title="Right indent ({indents.right_in.toFixed(2)}&quot;) — drag to adjust"
        aria-label="Drag right indent"
      >▲</button>
    </div>

    <div class="r-margin" style="width: {Math.round((marginPx.right * zoom) / 100)}px;">
      <button
        type="button"
        class="margin-handle left"
        onpointerdown={(e) => startDrag('marginR', e)}
        title="Drag right margin ({(marginPx.right / screenDpi).toFixed(2)}&quot;)"
        aria-label="Drag right margin"
      ></button>
    </div>
  </div>
</div>

<!-- Optional Vertical Ruler Rail Helper (exported via CSS class positioned beside paper) -->
<div class="v-ruler-float no-print" style="height: {Math.min(scaledH, 680)}px;" aria-hidden="true">
  <div class="v-margin" style="height: {Math.round((marginPx.top * zoom) / 100)}px;"></div>
  <div class="v-ticks">
    {#each vertInches as vi}
      <span class="v-tick">{vi}</span>
    {/each}
  </div>
</div>

<style>
  .h-ruler-wrap {
    display: flex;
    justify-content: center;
    padding: 4px 20px;
    background: rgba(var(--bg-rgb), 0.2);
    overflow: hidden;
    user-select: none;
  }
  .h-ruler {
    position: relative;
    height: 22px;
    display: flex;
    align-items: center;
    background: rgba(var(--panel-rgb), 0.72);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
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
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 5px;
  }
  .r-tick {
    opacity: 0.75;
    pointer-events: none;
  }
  .indent-pin {
    position: absolute;
    font-size: 9px;
    line-height: 1;
    color: var(--accent);
    cursor: ew-resize;
    padding: 0;
    transform: translateX(-50%);
    z-index: 3;
  }
  .indent-pin.top {
    top: -1px;
  }
  .indent-pin.bot {
    bottom: -1px;
  }
  .indent-pin.right-pin {
    transform: translateX(50%);
  }
  .v-ruler-float {
    position: absolute;
    left: 6px;
    top: 18px;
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

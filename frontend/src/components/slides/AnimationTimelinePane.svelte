<script lang="ts">
  import {
    ANIM_PRESET_MAP,
    type AnimTrigger,
    type ElementAnimConfig
  } from './slideMeta';
  import type { SlideElement } from '../../lib/bridge';

  export interface TimelineRow {
    el: SlideElement;
    cfg: ElementAnimConfig;
    startMs: number;
    endMs: number;
    clickGroup: number;
  }

  interface Props {
    open: boolean;
    elements: SlideElement[];
    anims: Record<string, ElementAnimConfig>;
    selectedId: string | null;
    playingElId?: string | null;
    onSelect: (id: string) => void;
    onUpdateAnim: (elId: string, patch: Partial<ElementAnimConfig>) => void;
    onReorder: (orderedIds: string[]) => void;
    onRemove: (elId: string) => void;
    onPlayAll: () => void;
    onClose: () => void;
  }

  let {
    open,
    elements,
    anims,
    selectedId,
    playingElId = null,
    onSelect,
    onUpdateAnim,
    onReorder,
    onRemove,
    onPlayAll,
    onClose
  }: Props = $props();

  let dragFromIdx = $state<number | null>(null);
  let dragOverIdx = $state<number | null>(null);

  function describeElement(el: SlideElement): string {
    const rawLabel = (el as { label?: string }).label?.trim();
    if (rawLabel) return rawLabel.slice(0, 26);
    if (el.kind === 'text') {
      const first = (el.text || '').trim().split('\n')[0];
      return first ? first.slice(0, 26) : 'Text Box';
    }
    if (el.kind === 'shape') {
      return (el.text || '').trim().slice(0, 24) || `${(el.shape_kind || 'Shape')[0].toUpperCase()}${(el.shape_kind || 'shape').slice(1)}`;
    }
    if (el.kind === 'image') return el.filename?.slice(0, 24) || 'Image';
    if (el.kind === 'table') return 'Table';
    if (el.kind === 'chart') return el.title?.slice(0, 24) || 'Chart';
    if (el.kind === 'connector') return 'Connector';
    return 'Object';
  }

  function iconForKind(el: SlideElement): string {
    if (el.kind === 'text') return 'T';
    if (el.kind === 'shape') return '▢';
    if (el.kind === 'image') return '🖼';
    if (el.kind === 'table') return '▦';
    if (el.kind === 'chart') return '📊';
    if (el.kind === 'connector') return '↗';
    return '◆';
  }

  const rows = $derived.by<TimelineRow[]>(() => {
    const active: Array<{ el: SlideElement; cfg: ElementAnimConfig }> = [];
    for (const el of elements) {
      const cfg = anims[el.id];
      if (cfg && cfg.preset !== 'none') {
        active.push({ el, cfg });
      }
    }
    active.sort((a, b) => (a.cfg.order || 1) - (b.cfg.order || 1));

    const computed: TimelineRow[] = [];
    let groupNum = 0;
    let prevStart = 0;
    let prevEnd = 0;
    for (let i = 0; i < active.length; i += 1) {
      const { el, cfg } = active[i];
      const trig: AnimTrigger = i === 0 ? 'on_click' : (cfg.trigger || 'on_click');
      const delay = Math.max(0, cfg.delayMs || 0);
      const dur = Math.max(150, cfg.durationMs || 520);
      let startMs = 0;
      if (i === 0 || trig === 'on_click') {
        groupNum += 1;
        startMs = i === 0 ? delay : prevEnd + 220 + delay;
      } else if (trig === 'with_previous') {
        startMs = prevStart + delay;
      } else {
        startMs = prevEnd + delay;
      }
      const endMs = startMs + dur;
      computed.push({ el, cfg: { ...cfg, trigger: trig }, startMs, endMs, clickGroup: groupNum });
      prevStart = startMs;
      prevEnd = Math.max(prevEnd, endMs);
    }
    return computed;
  });

  const maxTimelineMs = $derived(
    Math.max(2000, ...rows.map((r) => r.endMs + 200))
  );

  function moveRow(fromIdx: number, toIdx: number) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || toIdx >= rows.length) return;
    const ids = rows.map((r) => r.el.id);
    const [moved] = ids.splice(fromIdx, 1);
    ids.splice(toIdx, 0, moved);
    onReorder(ids);
  }
</script>

{#if open}
  <aside class="anim-pane aerogel-rain no-print" aria-label="Animation Timeline Pane">
    <div class="ap-head hairline-b">
      <div class="ap-title">
        <strong>Animation Pane</strong>
        <span class="ap-count">{rows.length}</span>
      </div>
      <div class="ap-actions">
        <button
          type="button"
          class="orange-pop-cta ap-play"
          disabled={rows.length === 0}
          onclick={onPlayAll}
          title="Play full animation sequence on slide"
        >
          ▶ Play All
        </button>
        <button type="button" class="ap-close inner-fill" onclick={onClose} title="Close Animation Pane" aria-label="Close Animation Pane">×</button>
      </div>
    </div>

    {#if rows.length === 0}
      <div class="ap-empty">
        <p>No animations on this slide yet.</p>
        <small>Select any shape, text box, or image and pick an effect in the Animations ribbon.</small>
      </div>
    {:else}
      <!-- Ruler scale header -->
      <div class="ap-ruler hairline-b" aria-hidden="true">
        <span>0s</span>
        <span>{((maxTimelineMs * 0.25) / 1000).toFixed(1)}s</span>
        <span>{((maxTimelineMs * 0.5) / 1000).toFixed(1)}s</span>
        <span>{((maxTimelineMs * 0.75) / 1000).toFixed(1)}s</span>
        <span>{(maxTimelineMs / 1000).toFixed(1)}s</span>
      </div>

      <div class="ap-list">
        {#each rows as row, idx (row.el.id)}
          {@const meta = ANIM_PRESET_MAP[row.cfg.preset]}
          {@const leftPct = Math.min(92, (row.startMs / maxTimelineMs) * 100)}
          {@const widthPct = Math.max(4, Math.min(100 - leftPct, ((row.endMs - row.startMs) / maxTimelineMs) * 100))}
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="ap-row"
            class:selected={selectedId === row.el.id}
            class:playing={playingElId === row.el.id}
            class:drag-over={dragOverIdx === idx && dragFromIdx !== idx}
            draggable="true"
            ondragstart={(e) => {
              dragFromIdx = idx;
              e.dataTransfer?.setData('text/plain', row.el.id);
            }}
            ondragover={(e) => {
              e.preventDefault();
              dragOverIdx = idx;
            }}
            ondragleave={() => {
              if (dragOverIdx === idx) dragOverIdx = null;
            }}
            ondrop={(e) => {
              e.preventDefault();
              if (dragFromIdx !== null) moveRow(dragFromIdx, idx);
              dragFromIdx = null;
              dragOverIdx = null;
            }}
            ondragend={() => {
              dragFromIdx = null;
              dragOverIdx = null;
            }}
            onclick={() => onSelect(row.el.id)}
          >
            <div class="ap-row-top">
              <span class="ap-grip" title="Drag to reorder">⋮⋮</span>
              <span class="ap-step" title="Click group {row.clickGroup}">
                {row.cfg.trigger === 'on_click' ? row.clickGroup : row.cfg.trigger === 'with_previous' ? '≡' : '↳'}
              </span>
              <span class="ap-ic">{iconForKind(row.el)}</span>
              <span class="ap-name">{describeElement(row.el)}</span>
              <span class="ap-badge cat-{meta?.category ?? 'entrance'}">{meta?.shortLabel ?? row.cfg.preset}</span>
              <button
                type="button"
                class="ap-mini"
                disabled={idx === 0}
                onclick={(e) => {
                  e.stopPropagation();
                  moveRow(idx, idx - 1);
                }}
                title="Move earlier"
              >↑</button>
              <button
                type="button"
                class="ap-mini"
                disabled={idx === rows.length - 1}
                onclick={(e) => {
                  e.stopPropagation();
                  moveRow(idx, idx + 1);
                }}
                title="Move later"
              >↓</button>
              <button
                type="button"
                class="ap-mini del"
                onclick={(e) => {
                  e.stopPropagation();
                  onRemove(row.el.id);
                }}
                title="Remove animation"
              >×</button>
            </div>

            <!-- Visual Delay / Duration Timeline Bar -->
            <div class="ap-track" title="Start: {(row.startMs / 1000).toFixed(2)}s · Duration: {((row.endMs - row.startMs) / 1000).toFixed(2)}s">
              <div
                class="ap-bar cat-{meta?.category ?? 'entrance'}"
                style="left: {leftPct}%; width: {widthPct}%;"
              ></div>
            </div>

            <!-- Trigger + Delay + Duration Controls -->
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <div class="ap-controls" onclick={(e) => e.stopPropagation()}>
              <select
                class="ap-sel inner-fill"
                aria-label="Animation trigger"
                value={row.cfg.trigger || 'on_click'}
                onchange={(e) =>
                  onUpdateAnim(row.el.id, {
                    trigger: (e.currentTarget as HTMLSelectElement).value as AnimTrigger
                  })}
              >
                <option value="on_click">On Click</option>
                <option value="with_previous">With Previous</option>
                <option value="after_previous">After Previous</option>
              </select>
              <label class="ap-num-wrap" title="Delay (ms)">
                <span>Del</span>
                <input
                  type="number"
                  min="0"
                  max="5000"
                  step="50"
                  class="ap-num inner-fill"
                  value={row.cfg.delayMs}
                  onchange={(e) =>
                    onUpdateAnim(row.el.id, {
                      delayMs: Math.max(0, Math.min(5000, Number((e.currentTarget as HTMLInputElement).value) || 0))
                    })}
                />
              </label>
              <label class="ap-num-wrap" title="Duration (ms)">
                <span>Dur</span>
                <input
                  type="number"
                  min="150"
                  max="4000"
                  step="50"
                  class="ap-num inner-fill"
                  value={row.cfg.durationMs}
                  onchange={(e) =>
                    onUpdateAnim(row.el.id, {
                      durationMs: Math.max(150, Math.min(4000, Number((e.currentTarget as HTMLInputElement).value) || 520))
                    })}
                />
              </label>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </aside>
{/if}

<style>
  .anim-pane {
    width: 300px;
    min-width: 280px;
    max-width: 330px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
    flex-shrink: 0;
  }
  .ap-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 10px;
    gap: 8px;
  }
  .ap-title {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12.5px;
  }
  .ap-count {
    padding: 1px 6px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    background: rgba(var(--accent-rgb), 0.18);
    color: var(--accent);
  }
  .ap-actions {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .ap-play {
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 700;
  }
  .ap-close {
    width: 24px;
    height: 24px;
    border-radius: 6px;
    color: var(--ink);
    font-size: 13px;
  }
  .ap-empty {
    padding: 20px 14px;
    text-align: center;
    color: var(--muted);
    font-size: 12px;
  }
  .ap-empty p {
    margin: 0 0 6px;
    color: var(--ink);
    font-weight: 600;
  }
  .ap-ruler {
    display: flex;
    justify-content: space-between;
    padding: 3px 10px;
    font-size: 9.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .ap-list {
    flex: 1;
    overflow-y: auto;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .ap-row {
    padding: 7px 8px;
    border-radius: 9px;
    background: rgba(var(--bg-rgb), 0.25);
    border: 1px solid rgba(var(--accent-rgb), 0.14);
    display: flex;
    flex-direction: column;
    gap: 6px;
    cursor: pointer;
    transition: border-color 0.12s ease, background 0.12s ease;
  }
  .ap-row.selected {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.1);
  }
  .ap-row.playing {
    box-shadow: 0 0 0 1.5px #10b981;
  }
  .ap-row.drag-over {
    border-top: 2px solid var(--brand);
  }
  .ap-row-top {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 11px;
  }
  .ap-grip {
    color: var(--muted);
    cursor: grab;
    font-size: 11px;
    user-select: none;
  }
  .ap-step {
    min-width: 17px;
    height: 17px;
    border-radius: 50%;
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 9.5px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .ap-ic {
    font-size: 11px;
    opacity: 0.8;
  }
  .ap-name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 600;
  }
  .ap-badge {
    padding: 1px 5px;
    border-radius: 5px;
    font-size: 9.5px;
    font-weight: 700;
    flex-shrink: 0;
  }
  .ap-badge.cat-entrance {
    background: rgba(16, 185, 129, 0.2);
    color: var(--ok);
  }
  .ap-badge.cat-emphasis {
    background: rgba(245, 158, 11, 0.22);
    color: var(--warn);
  }
  .ap-badge.cat-exit {
    background: rgba(244, 63, 94, 0.2);
    color: #fb7185;
  }
  .ap-mini {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    font-size: 10px;
    color: var(--muted);
    background: transparent;
  }
  .ap-mini:hover:not(:disabled) {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.16);
  }
  .ap-mini.del:hover {
    color: #fb7185;
  }
  .ap-track {
    position: relative;
    height: 8px;
    border-radius: 999px;
    background: rgba(var(--ink-rgb, 200, 200, 220), 0.1);
    overflow: hidden;
  }
  .ap-bar {
    position: absolute;
    top: 0;
    bottom: 0;
    border-radius: 999px;
  }
  .ap-bar.cat-entrance {
    background: linear-gradient(90deg, #10b981, #34d399);
  }
  .ap-bar.cat-emphasis {
    background: linear-gradient(90deg, #f59e0b, #fbbf24);
  }
  .ap-bar.cat-exit {
    background: linear-gradient(90deg, #f43f5e, #fb7185);
  }
  .ap-controls {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .ap-sel {
    flex: 1;
    min-width: 0;
    padding: 3px 5px;
    border-radius: 6px;
    font-size: 10.5px;
    color: var(--ink);
  }
  .ap-num-wrap {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    font-size: 9.5px;
    color: var(--muted);
  }
  .ap-num {
    width: 48px;
    padding: 2px 4px;
    border-radius: 5px;
    font-size: 10px;
    color: var(--ink);
    text-align: right;
  }
</style>

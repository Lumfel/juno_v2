<script lang="ts">
  import type { StoryboardScene } from '../lib/bridge';

  interface Props {
    scenes: StoryboardScene[];
    liveWordCount: number;
    wordGoal: number;
    headingOptions: string[];
    onChange: (next: StoryboardScene[]) => void;
    onJumpAnchor: (anchorText: string) => void;
    onClose: () => void;
  }

  let { scenes, liveWordCount, wordGoal, headingOptions, onChange, onJumpAnchor, onClose }: Props = $props();

  let dragIdx = $state<number | null>(null);

  const beatPct = $derived.by(() => {
    if (scenes.length === 0) return 0;
    const done = scenes.filter((s) => s.beat_done).length;
    return Math.round((done / scenes.length) * 100);
  });

  const foreshadowStats = $derived.by(() => {
    const withSetup = scenes.filter((s) => s.foreshadowing.trim().length > 0);
    const resolved = withSetup.filter((s) => s.payoff_done).length;
    return { total: withSetup.length, resolved };
  });

  const targetWords = $derived.by(() => {
    const sumScenes = scenes.reduce((acc, s) => acc + (s.word_target || 0), 0);
    return sumScenes > 0 ? sumScenes : wordGoal;
  });

  const wordPct = $derived.by(() => {
    if (targetWords <= 0) return 0;
    return Math.min(100, Math.round((liveWordCount / targetWords) * 100));
  });

  const avgAnticipation = $derived.by(() => {
    if (scenes.length === 0) return '0.0';
    const avg = scenes.reduce((acc, s) => acc + (s.anticipation || 5), 0) / scenes.length;
    return avg.toFixed(1);
  });

  const curvePoints = $derived.by(() => {
    if (scenes.length === 0) return '';
    const w = 160;
    const h = 34;
    if (scenes.length === 1) {
      const y = h - ((scenes[0].anticipation - 1) / 9) * (h - 6) - 3;
      return `8,${y.toFixed(1)} ${w - 8},${y.toFixed(1)}`;
    }
    return scenes
      .map((s, i) => {
        const x = 8 + (i / (scenes.length - 1)) * (w - 16);
        const y = h - ((s.anticipation - 1) / 9) * (h - 6) - 3;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  });

  function addScene() {
    const idx = scenes.length + 1;
    const next: StoryboardScene = {
      id: `sc_${Date.now().toString(36)}_${idx}`,
      title: `Scene ${idx}`,
      summary: '',
      section_anchor: headingOptions[idx - 1] || '',
      anticipation: Math.min(10, 4 + idx),
      beat_done: false,
      foreshadowing: '',
      payoff_done: false,
      word_target: 350
    };
    onChange([...scenes, next]);
  }

  function updateScene(id: string, patch: Partial<StoryboardScene>) {
    onChange(scenes.map((s) => (s.id === id ? { ...s, ...patch } : s)));
  }

  function deleteScene(id: string) {
    onChange(scenes.filter((s) => s.id !== id));
  }

  function reorderScene(fromIdx: number, toIdx: number) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= scenes.length || toIdx >= scenes.length) return;
    const next = [...scenes];
    const [moved] = next.splice(fromIdx, 1);
    next.splice(toIdx, 0, moved);
    onChange(next);
  }
</script>

<section class="sb-panel hairline-t no-print" aria-label="Storyboard Note Progressions">
  <!-- Live Anticipation Updates Bar -->
  <div class="sb-bar hairline-b">
    <div class="sb-title-block">
      <strong class="sb-heading">Storyboard Note Progressions</strong>
      <span class="sb-sub">Drag scene cards to reorder · linked to headings</span>
    </div>

    <div class="sb-metrics">
      <div class="sb-metric" title="Per-scene Anticipation / Tension Curve (1–10)">
        <span class="m-lbl">Anticipation Curve (avg {avgAnticipation}/10)</span>
        <svg class="tension-svg" viewBox="0 0 160 34" aria-hidden="true">
          {#if curvePoints}
            <polyline fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points={curvePoints} />
            {#each scenes as s, i (s.id)}
              {@const cx = scenes.length === 1 ? 80 : 8 + (i / (scenes.length - 1)) * 144}
              {@const cy = 34 - ((s.anticipation - 1) / 9) * 28 - 3}
              <circle cx={cx} cy={cy} r="3" fill={s.beat_done ? 'var(--brand)' : 'var(--accent)'} />
            {/each}
          {:else}
            <line x1="8" y1="17" x2="152" y2="17" stroke="rgba(var(--accent-rgb), 0.35)" stroke-dasharray="3 3" />
          {/if}
        </svg>
      </div>

      <div class="sb-metric">
        <span class="m-lbl">Beats {scenes.filter((s) => s.beat_done).length}/{scenes.length} ({beatPct}%)</span>
        <div class="m-track"><div class="m-fill" style="width:{beatPct}%;"></div></div>
      </div>

      <div class="sb-metric">
        <span class="m-lbl">Payoffs {foreshadowStats.resolved}/{foreshadowStats.total}</span>
        <div class="m-track">
          <div
            class="m-fill accent-fill"
            style="width:{foreshadowStats.total > 0 ? Math.round((foreshadowStats.resolved / foreshadowStats.total) * 100) : 0}%;"
          ></div>
        </div>
      </div>

      <div class="sb-metric">
        <span class="m-lbl">Words {liveWordCount}{targetWords > 0 ? `/${targetWords} (${wordPct}%)` : ''}</span>
        <div class="m-track"><div class="m-fill" style="width:{wordPct}%;"></div></div>
      </div>
    </div>

    <div class="sb-actions">
      <button type="button" class="orange-pop-cta sb-add" onclick={addScene}>+ Scene Beat</button>
      <button type="button" class="sb-close inner-fill" onclick={onClose} title="Hide Storyboard">×</button>
    </div>
  </div>

  <!-- Draggable Scene / Beat Cards Rail -->
  <div class="sb-rail">
    {#if scenes.length === 0}
      <div class="sb-empty inner-fill">
        No scenes yet. Click <strong>+ Scene Beat</strong> to map beats, tension (1–10), foreshadowing setups, and word targets.
      </div>
    {:else}
      {#each scenes as sc, idx (sc.id)}
        <article
          class="sb-card inner-fill"
          class:done={sc.beat_done}
          draggable="true"
          ondragstart={() => (dragIdx = idx)}
          ondragover={(e) => e.preventDefault()}
          ondrop={() => {
            if (dragIdx !== null) reorderScene(dragIdx, idx);
            dragIdx = null;
          }}
        >
          <div class="sc-top">
            <span class="sc-num">#{idx + 1}</span>
            <input
              type="text"
              class="sc-title"
              value={sc.title}
              placeholder="Scene title..."
              oninput={(e) => updateScene(sc.id, { title: (e.currentTarget as HTMLInputElement).value })}
            />
            <label class="sc-chk" title="Mark beat complete">
              <input
                type="checkbox"
                checked={sc.beat_done}
                onchange={(e) => updateScene(sc.id, { beat_done: (e.currentTarget as HTMLInputElement).checked })}
              />
              Done
            </label>
            <button type="button" class="sc-del" title="Remove scene" onclick={() => deleteScene(sc.id)}>×</button>
          </div>

          <textarea
            class="sc-sum"
            rows="2"
            placeholder="Scene progression / emotional beat..."
            value={sc.summary}
            oninput={(e) => updateScene(sc.id, { summary: (e.currentTarget as HTMLTextAreaElement).value })}
          ></textarea>

          <div class="sc-row">
            <span class="sc-lbl">Tension <strong>{sc.anticipation}/10</strong></span>
            <input
              type="range"
              min="1"
              max="10"
              value={sc.anticipation}
              class="sc-range"
              oninput={(e) => updateScene(sc.id, { anticipation: Number((e.currentTarget as HTMLInputElement).value) })}
            />
          </div>

          <div class="sc-row">
            <input
              type="text"
              class="sc-inp"
              placeholder="Foreshadowing clue..."
              value={sc.foreshadowing}
              oninput={(e) => updateScene(sc.id, { foreshadowing: (e.currentTarget as HTMLInputElement).value })}
            />
            <label class="sc-chk" title="Payoff delivered">
              <input
                type="checkbox"
                checked={sc.payoff_done}
                onchange={(e) => updateScene(sc.id, { payoff_done: (e.currentTarget as HTMLInputElement).checked })}
              />
              Payoff
            </label>
          </div>

          <div class="sc-foot">
            <input
              type="text"
              class="sc-inp anchor-inp"
              list="juno-heading-anchors"
              placeholder="Section heading..."
              value={sc.section_anchor}
              oninput={(e) => updateScene(sc.id, { section_anchor: (e.currentTarget as HTMLInputElement).value })}
            />
            {#if sc.section_anchor.trim()}
              <button type="button" class="sc-jump" onclick={() => onJumpAnchor(sc.section_anchor)}>Jump →</button>
            {/if}
            <input
              type="number"
              min="0"
              step="50"
              class="sc-wt"
              title="Scene word target"
              value={sc.word_target}
              onchange={(e) => updateScene(sc.id, { word_target: Math.max(0, Number((e.currentTarget as HTMLInputElement).value) || 0) })}
            />
            <span class="sc-wunit">w</span>
          </div>
        </article>
      {/each}
    {/if}
  </div>

  <datalist id="juno-heading-anchors">
    {#each headingOptions as h}
      <option value={h}></option>
    {/each}
  </datalist>
</section>

<style>
  .sb-panel {
    background: rgba(var(--panel-rgb), 0.72);
    display: flex;
    flex-direction: column;
    max-height: 270px;
    flex-shrink: 0;
  }
  .sb-bar {
    padding: 8px 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .sb-title-block {
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
  .sb-heading {
    font-size: 12px;
    color: var(--ink);
    letter-spacing: 0.03em;
  }
  .sb-sub {
    font-size: 10.5px;
    color: var(--muted);
  }
  .sb-metrics {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
    flex: 1;
    justify-content: center;
  }
  .sb-metric {
    display: flex;
    flex-direction: column;
    gap: 3px;
    min-width: 108px;
  }
  .m-lbl {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .tension-svg {
    width: 160px;
    height: 28px;
    background: rgba(var(--bg-rgb), 0.34);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    border-radius: 8px;
  }
  .m-track {
    height: 6px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.45);
    overflow: hidden;
  }
  .m-fill {
    height: 100%;
    background: var(--brand);
    border-radius: 999px;
    transition: width 0.2s ease;
  }
  .accent-fill {
    background: var(--accent);
  }
  .sb-actions {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .sb-add {
    padding: 5px 11px;
    font-size: 11px;
  }
  .sb-close {
    width: 24px;
    height: 24px;
    border-radius: 999px;
    font-size: 13px;
    color: var(--muted);
  }
  .sb-rail {
    display: flex;
    gap: 10px;
    padding: 10px 14px;
    overflow-x: auto;
    align-items: stretch;
  }
  .sb-empty {
    padding: 16px 18px;
    border-radius: 14px;
    font-size: 12px;
    color: var(--muted);
    width: 100%;
    text-align: center;
  }
  .sb-card {
    min-width: 255px;
    max-width: 268px;
    padding: 9px 11px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    cursor: grab;
    border: 1px solid rgba(var(--accent-rgb), 0.22);
  }
  .sb-card.done {
    border-color: var(--brand);
  }
  .sc-top,
  .sc-row,
  .sc-foot {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .sc-num {
    font-size: 10.5px;
    font-weight: 700;
    color: var(--accent);
  }
  .sc-title {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.18);
    color: var(--ink);
    font-size: 12px;
    font-weight: 600;
    outline: none;
    padding: 1px 2px;
  }
  .sc-chk {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .sc-del {
    color: var(--muted);
    font-size: 13px;
    padding: 0 3px;
  }
  .sc-del:hover {
    color: #ef4444;
  }
  .sc-sum {
    width: 100%;
    resize: none;
    background: rgba(var(--bg-rgb), 0.28);
    border: 1px solid rgba(var(--accent-rgb), 0.14);
    border-radius: 8px;
    padding: 4px 7px;
    color: var(--ink);
    font-size: 11px;
    line-height: 1.38;
    outline: none;
  }
  .sc-lbl {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .sc-range {
    flex: 1;
    accent-color: var(--brand);
  }
  .sc-inp {
    flex: 1;
    min-width: 0;
    background: rgba(var(--bg-rgb), 0.28);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    border-radius: 8px;
    padding: 3px 7px;
    color: var(--ink);
    font-size: 11px;
    outline: none;
  }
  .sc-jump {
    font-size: 10.5px;
    color: var(--accent);
    white-space: nowrap;
    padding: 2px 6px;
    border-radius: 999px;
    background: rgba(var(--brand-rgb), 0.22);
  }
  .sc-wt {
    width: 52px;
    background: rgba(var(--bg-rgb), 0.28);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    border-radius: 8px;
    padding: 2px 5px;
    color: var(--ink);
    font-size: 10.5px;
    text-align: right;
  }
  .sc-wunit {
    font-size: 10px;
    color: var(--muted);
  }
</style>

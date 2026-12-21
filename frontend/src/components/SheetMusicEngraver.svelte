<script lang="ts">
  import { onDestroy } from 'svelte';
  import type { OpenSheetMusicDisplay } from 'opensheetmusicdisplay';
  import type { BeatTickPayload } from '../lib/audio/OrchestraEngine';

  interface Props {
    musicxml: string;
    title: string;
    parts: string[];
    activePart: string;
    beatState: BeatTickPayload;
    isPlaying: boolean;
    onPartChange: (part: string) => void;
    onDownloadMusicXml: () => void;
    onNotify: (msg: string) => void;
  }

  let {
    musicxml,
    title,
    parts,
    activePart,
    beatState,
    isPlaying,
    onPartChange,
    onDownloadMusicXml,
    onNotify
  }: Props = $props();

  let hostEl = $state<HTMLDivElement | null>(null);
  let zoomPct = $state(95);
  let paperDark = $state(false);
  let loading = $state(false);
  let renderError = $state('');

  // Keep OSMD strictly outside Svelte $state reactivity
  let osmd: OpenSheetMusicDisplay | null = null;
  let lastRenderedXml = '';
  let lastZoom = 95;
  let destroyed = false;
  let renderSeq = 0;

  async function ensureOsmd(): Promise<OpenSheetMusicDisplay | null> {
    if (destroyed || !hostEl) return null;
    if (!osmd) {
      const mod = await import('opensheetmusicdisplay');
      if (destroyed || !hostEl) return null;
      const OSMD = mod.OpenSheetMusicDisplay;
      osmd = new OSMD(hostEl, {
        autoResize: true,
        backend: 'svg',
        drawTitle: true,
        drawSubtitle: false,
        drawComposer: true,
        drawPartNames: true,
        drawPartAbbreviations: true,
        drawMetronomeMarks: true,
        drawMeasureNumbers: true,
        followCursor: true,
        drawingParameters: 'default'
      });
    }
    return osmd;
  }

  async function renderScore(xml: string, zPct: number) {
    if (!xml.trim() || !hostEl) return;
    const seq = ++renderSeq;
    loading = true;
    renderError = '';
    try {
      const inst = await ensureOsmd();
      if (!inst || destroyed || seq !== renderSeq) return;
      if (xml !== lastRenderedXml) {
        await inst.load(xml);
        if (destroyed || seq !== renderSeq) return;
        lastRenderedXml = xml;
      }
      inst.zoom = Math.max(0.55, Math.min(1.6, zPct / 100));
      lastZoom = zPct;
      inst.render();
      if (inst.cursor) {
        inst.cursor.reset();
        if (isPlaying) inst.cursor.show();
        else inst.cursor.hide();
      }
    } catch (err) {
      if (!destroyed && seq === renderSeq) {
        renderError = err instanceof Error ? err.message : 'Unable to engrave MusicXML score.';
      }
    } finally {
      if (!destroyed && seq === renderSeq) {
        loading = false;
      }
    }
  }

  $effect(() => {
    const xml = musicxml;
    const z = zoomPct;
    if (hostEl && xml && (xml !== lastRenderedXml || z !== lastZoom)) {
      void renderScore(xml, z);
    }
  });

  // Track playback cursor by measure + beat
  $effect(() => {
    const cur = osmd?.cursor;
    if (!cur) return;
    if (!isPlaying) {
      try {
        cur.reset();
        cur.hide();
      } catch {
        // Ignore cursor reset error before initial render
      }
      return;
    }
    try {
      cur.show();
      // Advance/sync cursor to active measure (1-based)
      const targetMeasureIdx = Math.max(0, (beatState.bar || 1) - 1);
      const it = cur.iterator;
      if (it) {
        if (it.EndReached || it.CurrentMeasureIndex > targetMeasureIdx) {
          cur.reset();
        }
        let guard = 0;
        while (!cur.iterator.EndReached && cur.iterator.CurrentMeasureIndex < targetMeasureIdx && guard < 120) {
          cur.next();
          guard += 1;
        }
        if (beatState.beatInBar > 1 && !cur.iterator.EndReached) {
          cur.next();
        }
      }
    } catch {
      // Cursor not ready for current sheet
    }
  });

  function downloadSvg() {
    const svg = hostEl?.querySelector('svg');
    if (!svg) {
      onNotify('Engrave a score first before exporting SVG.');
      return;
    }
    const clone = svg.cloneNode(true) as SVGSVGElement;
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    const serialized = new XMLSerializer().serializeToString(clone);
    const blob = new Blob([serialized], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(title || 'juno_score').replace(/[^A-Za-z0-9._ -]+/g, '') || 'juno_score'}.svg`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    onNotify('Downloaded engraved SVG sheet music.');
  }

  function printSheetPdf() {
    window.print();
  }

  onDestroy(() => {
    destroyed = true;
    try {
      osmd?.clear();
    } catch {
      // ignore
    }
    osmd = null;
  });
</script>

<section class="engraver-panel aerogel-rain">
  <header class="eng-toolbar hairline-b no-print">
    <div class="eng-left">
      <strong class="font-juno-serif">Offline Sheet Music</strong>
      <span class="eng-tag hairline-all">MusicXML 4.0 · SVG</span>

      <label class="eng-ctrl">
        <span>Part</span>
        <select
          class="eng-sel inner-fill"
          value={activePart}
          onchange={(e) => onPartChange((e.currentTarget as HTMLSelectElement).value)}
        >
          <option value="all">Full Score ({parts.length})</option>
          {#each parts as p}
            <option value={p}>{p}</option>
          {/each}
        </select>
      </label>

      <label class="eng-ctrl">
        <span>Zoom {zoomPct}%</span>
        <input
          type="range"
          min="60"
          max="150"
          step="5"
          bind:value={zoomPct}
          class="juno-slider eng-zoom"
        />
      </label>

      <button
        type="button"
        class="eng-btn hairline-all"
        class:active={paperDark}
        onclick={() => (paperDark = !paperDark)}
        title="Switch between Crisp Print Paper and Night Slate engraving"
      >
        {paperDark ? 'Night Ink' : 'Print Paper'}
      </button>
    </div>

    <div class="eng-right">
      <button type="button" class="eng-btn hairline-all" onclick={onDownloadMusicXml}>
        ⬇ .musicxml
      </button>
      <button type="button" class="eng-btn hairline-all" onclick={downloadSvg}>
        ⬇ .svg
      </button>
      <button type="button" class="eng-btn hairline-all" onclick={printSheetPdf}>
        Print / PDF
      </button>
    </div>
  </header>

  <div class="eng-stage" class:night={paperDark}>
    {#if loading}
      <div class="eng-status">Engraving MusicXML 4.0 score offline…</div>
    {/if}
    {#if renderError}
      <div class="eng-error">{renderError}</div>
    {/if}
    <div class="osmd-host" bind:this={hostEl}></div>
  </div>
</section>

<style>
  .engraver-panel {
    border-radius: 18px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .eng-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    padding: 10px 14px;
  }
  .eng-left,
  .eng-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .eng-tag {
    font-size: 10.5px;
    padding: 2px 8px;
    border-radius: 999px;
    color: var(--accent);
    background: rgba(var(--bg-rgb), 0.25);
  }
  .eng-ctrl {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .eng-sel {
    font-size: 12px;
    padding: 4px 8px;
    border-radius: 9px;
    color: var(--ink);
  }
  .eng-zoom {
    width: 82px;
  }
  .eng-btn {
    padding: 5px 10px;
    border-radius: 10px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .eng-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .eng-stage {
    position: relative;
    background: #fcfcfd;
    color: #111827;
    padding: 14px 16px;
    overflow: auto;
    max-height: 460px;
    min-height: 180px;
  }
  .eng-stage.night {
    background: #0f172a;
    color: #e8f0fb;
  }
  .eng-stage.night :global(svg) {
    filter: invert(0.92) hue-rotate(180deg);
  }
  .osmd-host {
    width: 100%;
    min-height: 150px;
  }
  .eng-status,
  .eng-error {
    font-size: 12px;
    padding: 8px 12px;
    border-radius: 10px;
    margin-bottom: 8px;
  }
  .eng-status {
    background: rgba(15, 23, 42, 0.08);
    color: #1e293b;
  }
  .eng-error {
    background: rgba(239, 68, 68, 0.14);
    color: #b91c1c;
  }
</style>

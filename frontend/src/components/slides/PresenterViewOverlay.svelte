<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import SlideStageEnhancer from './SlideStageEnhancer.svelte';
  import type { DeckExtendedMeta } from './slideMeta';
  import type { DeckThemeSpec, SlideData } from '../../lib/bridge';

  interface Props {
    open: boolean;
    presenterCockpit: boolean;
    slides: SlideData[];
    activeSlideIdx: number;
    activeSlide: SlideData | null;
    nextSlide: SlideData | null;
    theme: DeckThemeSpec;
    meta: DeckExtendedMeta;
    revealStep: number;
    maxBuildStep: number;
    presentSeconds: number;
    timerPaused: boolean;
    laserMode: boolean;
    inkMode: boolean;
    showGrid: boolean;
    screenBlank: 'none' | 'black' | 'white';
    onToggleCockpit: () => void;
    onTogglePauseTimer: () => void;
    onResetTimer: () => void;
    onToggleLaser: () => void;
    onToggleInk: () => void;
    onToggleGrid: () => void;
    onSetBlank: (mode: 'none' | 'black' | 'white') => void;
    onJumpSlide: (idx: number) => void;
    onPrev: () => void;
    onNext: () => void;
    onResetBuilds: () => void;
    onExit: () => void;
  }

  let {
    open,
    presenterCockpit,
    slides,
    activeSlideIdx,
    activeSlide,
    nextSlide,
    theme,
    meta,
    revealStep,
    maxBuildStep,
    presentSeconds,
    timerPaused,
    laserMode,
    inkMode,
    showGrid,
    screenBlank,
    onToggleCockpit,
    onTogglePauseTimer,
    onResetTimer,
    onToggleLaser,
    onToggleInk,
    onToggleGrid,
    onSetBlank,
    onJumpSlide,
    onPrev,
    onNext,
    onResetBuilds,
    onExit
  }: Props = $props();

  let notesFontPx = $state(15);
  let laserPos = $state<{ x: number; y: number } | null>(null);
  let inkCanvasEl = $state<HTMLCanvasElement | null>(null);
  let inkDrawing = false;
  let clockStr = $state('');
  let clockTimer: ReturnType<typeof setInterval> | null = null;

  function formatTimer(sec: number): string {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    if (h > 0) {
      return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    }
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  function updateClock() {
    const now = new Date();
    clockStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  export function clearInk() {
    if (!inkCanvasEl) return;
    const ctx = inkCanvasEl.getContext('2d');
    ctx?.clearRect(0, 0, inkCanvasEl.width, inkCanvasEl.height);
  }

  $effect(() => {
    const _id = activeSlide?.id;
    void _id;
    clearInk();
  });

  function handlePointerMove(e: PointerEvent) {
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = e.clientX - box.left;
    const y = e.clientY - box.top;
    if (laserMode) laserPos = { x, y };
    if (inkMode && inkDrawing && inkCanvasEl) {
      const ctx = inkCanvasEl.getContext('2d');
      if (ctx) {
        ctx.strokeStyle = '#ff4d4d';
        ctx.lineWidth = 3.5;
        ctx.lineCap = 'round';
        ctx.lineTo((x / box.width) * inkCanvasEl.width, (y / box.height) * inkCanvasEl.height);
        ctx.stroke();
      }
    }
  }

  function handlePointerDown(e: PointerEvent) {
    if (!inkMode || !inkCanvasEl) return;
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * inkCanvasEl.width;
    const y = ((e.clientY - box.top) / box.height) * inkCanvasEl.height;
    const ctx = inkCanvasEl.getContext('2d');
    if (ctx) {
      inkDrawing = true;
      ctx.beginPath();
      ctx.moveTo(x, y);
    }
  }

  onMount(() => {
    updateClock();
    clockTimer = setInterval(updateClock, 15000);
  });

  onDestroy(() => {
    if (clockTimer) clearInterval(clockTimer);
  });
</script>

{#if open && activeSlide}
  <div class="presenter-overlay">
    <!-- Top Presenter HUD -->
    <div class="pres-hud">
      <div class="pres-left">
        <span class="pres-mode-pill">{presenterCockpit ? 'PRESENTER VIEW' : 'SLIDE SHOW'}</span>
        <span class="pres-badge">Slide {activeSlideIdx + 1} / {slides.length}</span>
        {#if maxBuildStep > 0}
          <span class="pres-step">Build {Math.min(revealStep, maxBuildStep)}/{maxBuildStep}</span>
        {/if}
        <span class="pres-timer" title="Elapsed presentation time">{formatTimer(presentSeconds)}</span>
        <button type="button" class="pres-btn" onclick={onTogglePauseTimer} title="Pause/Resume timer">
          {timerPaused ? '▶' : '⏸'}
        </button>
        <button type="button" class="pres-btn" onclick={onResetTimer} title="Reset timer">↺</button>
        {#if clockStr}
          <span class="pres-clock" title="Current local time">{clockStr}</span>
        {/if}
      </div>

      <div class="pres-center">
        <button type="button" class="pres-btn" class:active={presenterCockpit} onclick={onToggleCockpit} title="Toggle Presenter View (N)">
          {presenterCockpit ? '◧ Presenter View' : '⛶ Fullscreen'}
        </button>
        <button type="button" class="pres-btn" class:active={laserMode} onclick={onToggleLaser} title="Laser Pointer (L)">🔴 Laser</button>
        <button type="button" class="pres-btn" class:active={inkMode} onclick={onToggleInk} title="Ink Pen (P)">✏ Ink</button>
        <button type="button" class="pres-btn" onclick={clearInk} title="Clear Ink (C)">Clear</button>
        <button type="button" class="pres-btn" class:active={showGrid} onclick={onToggleGrid} title="Jump Grid (G)">▦ Grid</button>
        <button type="button" class="pres-btn" class:active={screenBlank === 'black'} onclick={() => onSetBlank(screenBlank === 'black' ? 'none' : 'black')} title="Blackout (B)">⬛</button>
        <button type="button" class="pres-btn" class:active={screenBlank === 'white'} onclick={() => onSetBlank(screenBlank === 'white' ? 'none' : 'white')} title="Whiteout (W)">⬜</button>
      </div>

      <div class="pres-right">
        <button type="button" class="pres-btn" onclick={onPrev}>← Prev</button>
        <button type="button" class="pres-btn primary" onclick={onNext}>Next →</button>
        <button type="button" class="pres-btn exit" onclick={onExit}>Exit (Esc)</button>
      </div>
    </div>

    <!-- Main Body -->
    <div class="pres-main" class:is-cockpit={presenterCockpit}>
      {#if showGrid}
        <div class="pres-jump-grid">
          {#each slides as s, idx (s.id)}
            <button
              type="button"
              class="pres-jump-card"
              class:active={idx === activeSlideIdx}
              onclick={() => onJumpSlide(idx)}
            >
              <SlideStageEnhancer
                slide={s}
                {theme}
                slideNumber={idx + 1}
                totalSlides={slides.length}
                {meta}
                mini={true}
                readonly={true}
              />
              <span>{idx + 1}. {s.heading || `Slide ${idx + 1}`}</span>
            </button>
          {/each}
        </div>
      {:else}
        <div class="pres-primary-col">
          {#if presenterCockpit}
            <div class="col-label">
              <span>Current Slide</span>
              {#if maxBuildStep > 0}
                <button type="button" class="mini-reset" onclick={onResetBuilds}>↺ Replay Builds</button>
              {/if}
            </div>
          {/if}

          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="pres-stage-wrap"
            class:cursor-laser={laserMode}
            class:cursor-ink={inkMode}
            onpointermove={handlePointerMove}
            onpointerdown={handlePointerDown}
            onpointerup={() => (inkDrawing = false)}
            onpointerleave={() => {
              inkDrawing = false;
              laserPos = null;
            }}
          >
            {#key activeSlide.id}
              <div
                class="pres-anim tr-{activeSlide.transition || 'fade'}"
                style="animation-duration: {activeSlide.transition_ms ?? 420}ms;"
              >
                <SlideStageEnhancer
                  slide={activeSlide}
                  {theme}
                  slideNumber={activeSlideIdx + 1}
                  totalSlides={slides.length}
                  {meta}
                  {revealStep}
                  readonly={true}
                />
              </div>
            {/key}

            <canvas bind:this={inkCanvasEl} class="ink-layer" width="1280" height="720"></canvas>

            {#if laserMode && laserPos}
              <div class="laser-dot" style="left:{laserPos.x}px; top:{laserPos.y}px;"></div>
            {/if}

            {#if screenBlank !== 'none'}
              <button
                type="button"
                class="blank-curtain"
                class:is-white={screenBlank === 'white'}
                onclick={() => onSetBlank('none')}
              >
                Click or press Esc / {screenBlank === 'black' ? 'B' : 'W'} to resume
              </button>
            {/if}
          </div>

          {#if presenterCockpit}
            <div class="filmstrip">
              {#each slides as s, idx (s.id)}
                <button
                  type="button"
                  class="film-thumb"
                  class:active={idx === activeSlideIdx}
                  onclick={() => onJumpSlide(idx)}
                  title="Jump to Slide {idx + 1}"
                >
                  <SlideStageEnhancer
                    slide={s}
                    {theme}
                    slideNumber={idx + 1}
                    totalSlides={slides.length}
                    {meta}
                    mini={true}
                    readonly={true}
                  />
                  <span class="film-num">{idx + 1}</span>
                </button>
              {/each}
            </div>
          {/if}
        </div>

        {#if presenterCockpit}
          <aside class="pres-side">
            <div class="pres-next-box">
              <div class="side-head">
                <span class="pres-sub-lbl">Next Slide</span>
                {#if nextSlide}
                  <span class="next-name">{nextSlide.heading || 'Upcoming'}</span>
                {/if}
              </div>
              {#if nextSlide}
                <SlideStageEnhancer
                  slide={nextSlide}
                  {theme}
                  slideNumber={activeSlideIdx + 2}
                  totalSlides={slides.length}
                  {meta}
                  mini={true}
                  readonly={true}
                />
              {:else}
                <div class="pres-end-card">End of Presentation</div>
              {/if}
            </div>

            <div class="pres-notes-box">
              <div class="side-head">
                <span class="pres-sub-lbl">Speaker Notes</span>
                <div class="notes-zoom">
                  <button type="button" class="nz-btn" onclick={() => (notesFontPx = Math.max(12, notesFontPx - 2))} title="Decrease notes font size">A−</button>
                  <button type="button" class="nz-btn" onclick={() => (notesFontPx = Math.min(28, notesFontPx + 2))} title="Increase notes font size">A+</button>
                </div>
              </div>
              <div class="pres-notes-scroll">
                <p class="pres-notes-text" style="font-size: {notesFontPx}px;">
                  {activeSlide.notes || 'No speaker notes for this slide.'}
                </p>
              </div>
            </div>
          </aside>
        {/if}
      {/if}
    </div>
  </div>
{/if}

<style>
  .presenter-overlay {
    position: fixed;
    inset: 0;
    z-index: 220;
    background: var(--bg, #050811);
    color: var(--ink, #f8fafc);
    display: flex;
    flex-direction: column;
  }
  .pres-hud {
    padding: 9px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: var(--panel, rgba(15, 23, 42, 0.94));
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.22);
    flex-wrap: wrap;
  }
  .pres-left,
  .pres-center,
  .pres-right {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .pres-mode-pill {
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 2px 7px;
    border-radius: 999px;
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
  }
  .pres-badge {
    font-size: 12px;
    font-weight: 700;
    color: var(--ink);
  }
  .pres-step {
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.16);
    color: var(--ink);
  }
  .pres-timer {
    font-family: Consolas, monospace;
    font-size: 13.5px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 7px;
    background: rgba(var(--accent-rgb), 0.14);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    color: var(--ink);
  }
  .pres-clock {
    font-family: Consolas, monospace;
    font-size: 11.5px;
    color: var(--muted);
    margin-left: 2px;
  }
  .pres-btn {
    background: rgba(var(--accent-rgb), 0.12);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    color: var(--ink);
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 11.5px;
    cursor: pointer;
  }
  .pres-btn.active {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
    border-color: var(--brand, #f97316);
    font-weight: 600;
  }
  .pres-btn.primary {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
    border-color: transparent;
    font-weight: 600;
  }
  .pres-btn.exit {
    border-color: rgba(239, 68, 68, 0.55);
  }
  .pres-main {
    flex: 1;
    min-height: 0;
    padding: 16px 20px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 18px;
    overflow: hidden;
  }
  .pres-main.is-cockpit {
    align-items: stretch;
  }
  .pres-primary-col {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    gap: 10px;
  }
  .col-label {
    width: 100%;
    max-width: 980px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
  }
  .mini-reset {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 7px;
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
    cursor: pointer;
  }
  .pres-stage-wrap {
    position: relative;
    width: 100%;
    max-width: min(1160px, 78vw);
  }
  .pres-main.is-cockpit .pres-stage-wrap {
    max-width: 980px;
  }
  .pres-stage-wrap.cursor-laser { cursor: none; }
  .pres-stage-wrap.cursor-ink { cursor: crosshair; }
  .ink-layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 32;
  }
  .laser-dot {
    position: absolute;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: radial-gradient(circle, #ffffff 0%, #ef4444 45%, rgba(239, 68, 68, 0) 75%);
    box-shadow: 0 0 18px 6px rgba(239, 68, 68, 0.85);
    transform: translate(-50%, -50%);
    pointer-events: none;
    z-index: 40;
  }
  .blank-curtain {
    position: absolute;
    inset: 0;
    z-index: 60;
    background: #000000;
    color: rgba(255, 255, 255, 0.48);
    border-radius: 12px;
    font-size: 12px;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding-bottom: 18px;
    cursor: pointer;
  }
  .blank-curtain.is-white {
    background: #ffffff;
    color: rgba(0, 0, 0, 0.48);
  }
  .filmstrip {
    width: 100%;
    max-width: 980px;
    display: flex;
    gap: 8px;
    overflow-x: auto;
    padding: 4px 2px;
  }
  .film-thumb {
    position: relative;
    width: 112px;
    flex-shrink: 0;
    border-radius: 8px;
    padding: 3px;
    background: var(--panel);
    border: 1.5px solid rgba(var(--accent-rgb), 0.22);
    cursor: pointer;
  }
  .film-thumb.active {
    border-color: var(--brand, #f97316);
  }
  .film-num {
    position: absolute;
    right: 5px;
    bottom: 4px;
    font-size: 9px;
    font-weight: 700;
    padding: 1px 4px;
    border-radius: 4px;
    background: rgba(0, 0, 0, 0.65);
    color: #fff;
  }
  .pres-side {
    width: min(360px, 34vw);
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-height: 0;
  }
  .pres-next-box,
  .pres-notes-box {
    background: var(--panel);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    border-radius: 14px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .pres-notes-box {
    flex: 1;
    min-height: 0;
  }
  .side-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .pres-sub-lbl {
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
  }
  .next-name {
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .notes-zoom {
    display: flex;
    gap: 4px;
  }
  .nz-btn {
    padding: 2px 7px;
    border-radius: 6px;
    font-size: 11px;
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
    cursor: pointer;
  }
  .pres-notes-scroll {
    flex: 1;
    overflow-y: auto;
  }
  .pres-notes-text {
    margin: 0;
    line-height: 1.62;
    white-space: pre-wrap;
    color: var(--ink);
  }
  .pres-end-card {
    aspect-ratio: 16 / 9;
    border-radius: 8px;
    background: rgba(var(--accent-rgb), 0.08);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    color: var(--muted);
  }
  .pres-jump-grid {
    width: 100%;
    height: 100%;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 14px;
    align-content: start;
  }
  .pres-jump-card {
    background: var(--panel);
    border: 1.5px solid rgba(var(--accent-rgb), 0.24);
    border-radius: 12px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    color: var(--ink);
    font-size: 12px;
    text-align: left;
    cursor: pointer;
  }
  .pres-jump-card.active {
    border-color: var(--brand, #f97316);
  }
  .pres-anim.tr-fade { animation: presSlideFadeIn ease-out; }
  .pres-anim.tr-slide { animation: presSlideMoveIn ease-out; }
  .pres-anim.tr-zoom { animation: presSlideZoomIn ease-out; }
  @keyframes presSlideFadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes presSlideMoveIn {
    from { opacity: 0; transform: translateX(48px); }
    to { opacity: 1; transform: translateX(0); }
  }
  @keyframes presSlideZoomIn {
    from { opacity: 0; transform: scale(0.92); }
    to { opacity: 1; transform: scale(1); }
  }
</style>

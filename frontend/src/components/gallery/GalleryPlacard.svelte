<script lang="ts">
  import { onDestroy } from 'svelte';
  import type { GalleryDisplayArtwork } from '../../lib/gallery/GalleryEngine';

  interface Props {
    artwork: GalleryDisplayArtwork;
    roomLabel: string;
    sketchEnabled: boolean;
    onPrev: () => void;
    onNext: () => void;
    onEdit: () => void;
    onDelete: () => void;
    onClose: () => void;
  }

  let { artwork, roomLabel, sketchEnabled, onPrev, onNext, onEdit, onDelete, onClose }: Props = $props();

  let cardEl = $state<HTMLElement | null>(null);
  let sketchCanvas = $state<HTMLCanvasElement | null>(null);

  // Lightweight ~6 FPS boiling hand-drawn pencil/ink border (Life is Strange sketchbook aesthetic)
  $effect(() => {
    if (!sketchEnabled || !sketchCanvas || !cardEl) return;

    const canvas = sketchCanvas;
    const host = cardEl;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let frame = 0;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);

    const resize = () => {
      const rect = host.getBoundingClientRect();
      const w = Math.max(10, Math.round(rect.width));
      const h = Math.max(10, Math.round(rect.height));
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const drawSketchLine = (
      x1: number,
      y1: number,
      x2: number,
      y2: number,
      seedBase: number,
      jitter: number
    ) => {
      const segs = 12;
      let s = seedBase;
      const rand = () => {
        s = (s * 16807) % 2147483647;
        return ((s - 1) / 2147483646 - 0.5) * 2;
      };
      ctx.beginPath();
      ctx.moveTo(x1 + rand() * jitter, y1 + rand() * jitter);
      for (let i = 1; i < segs; i++) {
        const t = i / segs;
        const px = x1 + (x2 - x1) * t + rand() * jitter;
        const py = y1 + (y2 - y1) * t + rand() * jitter;
        ctx.lineTo(px, py);
      }
      ctx.lineTo(x2 + rand() * jitter, y2 + rand() * jitter);
      ctx.stroke();
    };

    const renderFrame = () => {
      if (document.hidden) return;
      const rect = host.getBoundingClientRect();
      const w = rect.width;
      const h = rect.height;
      if (w < 10 || h < 10) return;

      ctx.clearRect(0, 0, w, h);
      const boilStep = frame % 3;
      const seed = 131 + boilStep * 997;
      const pad = 4;

      // Outer sketchy double-pass chalk/graphite border
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';

      ctx.strokeStyle = 'rgba(255, 250, 238, 0.62)';
      ctx.lineWidth = 1.45;
      drawSketchLine(pad, pad, w - pad, pad, seed + 11, 1.35);
      drawSketchLine(w - pad, pad, w - pad, h - pad, seed + 23, 1.35);
      drawSketchLine(w - pad, h - pad, pad, h - pad, seed + 37, 1.35);
      drawSketchLine(pad, h - pad, pad, pad, seed + 53, 1.35);

      ctx.strokeStyle = 'rgba(255, 245, 224, 0.28)';
      ctx.lineWidth = 0.9;
      drawSketchLine(pad + 2, pad + 2, w - pad - 2, pad + 2, seed + 71, 1.8);
      drawSketchLine(w - pad - 2, pad + 2, w - pad - 2, h - pad - 2, seed + 89, 1.8);
      drawSketchLine(w - pad - 2, h - pad - 2, pad + 2, h - pad - 2, seed + 101, 1.8);
      drawSketchLine(pad + 2, h - pad - 2, pad + 2, pad + 2, seed + 113, 1.8);

      // Subtle hand-drawn divider beneath header
      const divY = Math.min(54, h * 0.42);
      ctx.strokeStyle = 'rgba(255, 250, 238, 0.32)';
      ctx.lineWidth = 1.05;
      drawSketchLine(16, divY, w - 16, divY, seed + 149, 1.1);

      frame += 1;
    };

    resize();
    renderFrame();
    const ro = new ResizeObserver(() => {
      resize();
      renderFrame();
    });
    ro.observe(host);
    const timer = window.setInterval(renderFrame, 166); // ~6 FPS

    return () => {
      window.clearInterval(timer);
      ro.disconnect();
    };
  });

  onDestroy(() => {
    // Cleanup handled by $effect teardown
  });
</script>

<aside
  class="placard"
  class:sketch={sketchEnabled}
  bind:this={cardEl}
  aria-label="Artwork description placard"
>
  {#if sketchEnabled}
    <canvas class="sketch-overlay" bind:this={sketchCanvas} aria-hidden="true"></canvas>
  {/if}

  <div class="placard-head">
    <div class="placard-title-wrap">
      <div class="placard-title-row">
        <span class="placard-code">{artwork.code}</span>
        <h2 class="placard-title">{artwork.title}</h2>
        {#if artwork.year}
          <span class="placard-year">{artwork.year}</span>
        {/if}
      </div>
      <div class="placard-meta">
        <span>{roomLabel}</span>
        <span class="dot">·</span>
        <span>{artwork.width} × {artwork.height} px</span>
        <span class="dot">·</span>
        <span>{artwork.tierCm} cm tier</span>
      </div>
    </div>

    <div class="placard-nav">
      <button type="button" class="icon-btn" onclick={onPrev} title="Previous artwork (Left Arrow)" aria-label="Previous artwork">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 18 9 12 15 6" />
        </svg>
      </button>
      <button type="button" class="icon-btn" onclick={onNext} title="Next artwork (Right Arrow)" aria-label="Next artwork">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="9 18 15 12 9 6" />
        </svg>
      </button>
      {#if artwork.isUser && artwork.dbId}
        <button type="button" class="icon-btn" onclick={onEdit} title="Edit label, description & placement" aria-label="Edit artwork">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 20h9" />
            <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
          </svg>
        </button>
        <button type="button" class="icon-btn danger" onclick={onDelete} title="Delete artwork" aria-label="Delete artwork">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="3 6 5 6 21 6" />
            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
            <path d="M10 11v6" />
            <path d="M14 11v6" />
          </svg>
        </button>
      {/if}
      <button type="button" class="icon-btn" onclick={onClose} title="Close placard (Esc)" aria-label="Close placard">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <line x1="18" y1="6" x2="6" y2="18" />
          <line x1="6" y1="6" x2="18" y2="18" />
        </svg>
      </button>
    </div>
  </div>

  {#if artwork.description}
    <p class="placard-desc">{artwork.description}</p>
  {:else if artwork.isUser}
    <p class="placard-desc empty">No description yet. Click Edit to add curatorial notes or move rooms.</p>
  {/if}
</aside>

<style>
  .placard {
    position: absolute;
    left: 50%;
    bottom: 58px;
    transform: translateX(-50%);
    z-index: 26;
    width: min(620px, calc(100vw - 44px));
    background: rgba(10, 11, 14, 0.78);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    padding: 14px 18px;
    color: #f4f5f7;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.36);
    display: flex;
    flex-direction: column;
    gap: 10px;
    pointer-events: auto;
    user-select: text;
  }

  .placard.sketch {
    border-color: transparent;
    border-radius: 4px;
    background: rgba(12, 11, 10, 0.84);
  }

  .sketch-overlay {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 2;
  }

  .placard-head {
    position: relative;
    z-index: 3;
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
  }

  .placard-title-wrap {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .placard-title-row {
    display: flex;
    align-items: baseline;
    gap: 8px;
    flex-wrap: wrap;
  }

  .placard-code {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: rgba(255, 255, 255, 0.6);
    font-variant-numeric: tabular-nums;
  }

  .placard-title {
    margin: 0;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #ffffff;
    line-height: 1.3;
  }

  .placard-year {
    font-size: 11px;
    font-weight: 500;
    color: rgba(255, 255, 255, 0.72);
    font-variant-numeric: tabular-nums;
  }

  .placard-meta {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    font-size: 10px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: rgba(255, 255, 255, 0.68);
    font-variant-numeric: tabular-nums;
  }

  .placard-meta .dot {
    opacity: 0.45;
  }

  .placard-nav {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }

  .icon-btn {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: rgba(255, 255, 255, 0.82);
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.08);
    transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease;
  }

  .icon-btn:hover {
    color: #ffffff;
    background: rgba(255, 255, 255, 0.16);
    border-color: rgba(255, 255, 255, 0.22);
  }

  .icon-btn.danger:hover {
    color: #ffd4d4;
    background: rgba(227, 6, 19, 0.34);
    border-color: rgba(255, 100, 100, 0.45);
  }

  .placard-desc {
    position: relative;
    z-index: 3;
    margin: 0;
    padding-top: 8px;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
    font-size: 12.5px;
    line-height: 1.55;
    color: rgba(244, 245, 247, 0.92);
    white-space: pre-wrap;
    max-height: 112px;
    overflow-y: auto;
  }

  .placard.sketch .placard-desc {
    border-top-color: transparent;
  }

  .placard-desc.empty {
    color: rgba(244, 245, 247, 0.56);
    font-style: italic;
    font-size: 11.5px;
  }
</style>

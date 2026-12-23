<script lang="ts">
  import { onDestroy } from 'svelte';
  import { clampCrop, type ImageCropRect } from './slideMeta';

  interface Props {
    open: boolean;
    imageUrl: string;
    imageName: string;
    initialCrop: ImageCropRect;
    onApply: (crop: ImageCropRect) => void;
    onClose: () => void;
  }

  let { open, imageUrl, imageName, initialCrop, onApply, onClose }: Props = $props();

  let crop = $state<ImageCropRect>({ top: 0, right: 0, bottom: 0, left: 0 });
  let imgBoxEl = $state<HTMLDivElement | null>(null);
  let naturalAspect = $state(16 / 9);

  type CropEdge = 'n' | 's' | 'e' | 'w' | 'nw' | 'ne' | 'sw' | 'se' | 'move';
  let drag: {
    edge: CropEdge;
    startX: number;
    startY: number;
    orig: ImageCropRect;
  } | null = null;

  $effect(() => {
    if (open) {
      crop = clampCrop(initialCrop);
    }
  });

  function startEdgeDrag(e: PointerEvent, edge: CropEdge) {
    e.preventDefault();
    e.stopPropagation();
    drag = {
      edge,
      startX: e.clientX,
      startY: e.clientY,
      orig: { ...crop }
    };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
  }

  function onPointerMove(e: PointerEvent) {
    if (!drag || !imgBoxEl) return;
    const r = imgBoxEl.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const dx = ((e.clientX - drag.startX) / r.width) * 100;
    const dy = ((e.clientY - drag.startY) / r.height) * 100;
    const o = drag.orig;
    const next: ImageCropRect = { ...o };

    if (drag.edge === 'move') {
      const visW = 100 - o.left - o.right;
      const visH = 100 - o.top - o.bottom;
      const newLeft = Math.max(0, Math.min(100 - visW, o.left + dx));
      const newTop = Math.max(0, Math.min(100 - visH, o.top + dy));
      next.left = newLeft;
      next.right = 100 - visW - newLeft;
      next.top = newTop;
      next.bottom = 100 - visH - newTop;
    } else {
      if (drag.edge.includes('w')) next.left = Math.max(0, Math.min(90 - o.right, o.left + dx));
      if (drag.edge.includes('e')) next.right = Math.max(0, Math.min(90 - o.left, o.right - dx));
      if (drag.edge.includes('n')) next.top = Math.max(0, Math.min(90 - o.bottom, o.top + dy));
      if (drag.edge.includes('s')) next.bottom = Math.max(0, Math.min(90 - o.top, o.bottom - dy));
    }
    crop = clampCrop(next);
  }

  function onPointerUp() {
    drag = null;
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerup', onPointerUp);
  }

  function applyAspectPreset(targetRatio: number | null) {
    if (targetRatio === null) {
      crop = { top: 0, right: 0, bottom: 0, left: 0 };
      return;
    }
    const imgR = naturalAspect || 16 / 9;
    if (imgR > targetRatio) {
      // Image is wider than target -> crop left & right
      const keepFrac = targetRatio / imgR;
      const side = ((1 - keepFrac) / 2) * 100;
      crop = clampCrop({ top: 0, bottom: 0, left: side, right: side });
    } else {
      // Image is taller than target -> crop top & bottom
      const keepFrac = imgR / targetRatio;
      const vert = ((1 - keepFrac) / 2) * 100;
      crop = clampCrop({ top: vert, bottom: vert, left: 0, right: 0 });
    }
  }

  function handleImgLoad(e: Event) {
    const img = e.currentTarget as HTMLImageElement;
    if (img.naturalWidth > 0 && img.naturalHeight > 0) {
      naturalAspect = img.naturalWidth / img.naturalHeight;
    }
  }

  onDestroy(() => {
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerup', onPointerUp);
  });
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="crop-backdrop" onclick={onClose}>
    <div class="crop-modal aerogel-rain" onclick={(e) => e.stopPropagation()}>
      <div class="crop-head hairline-b">
        <div>
          <h3 class="crop-title font-juno-serif">Crop Image (Non-Destructive)</h3>
          <p class="crop-sub">{imageName || 'Slide image'} — original file stays untouched</p>
        </div>
        <button type="button" class="crop-btn inner-fill" onclick={onClose}>✕</button>
      </div>

      <div class="crop-presets">
        <span class="preset-lbl">Ratio:</span>
        <button type="button" class="crop-btn inner-fill" onclick={() => applyAspectPreset(null)}>Reset / Full</button>
        <button type="button" class="crop-btn inner-fill" onclick={() => applyAspectPreset(16 / 9)}>16:9</button>
        <button type="button" class="crop-btn inner-fill" onclick={() => applyAspectPreset(4 / 3)}>4:3</button>
        <button type="button" class="crop-btn inner-fill" onclick={() => applyAspectPreset(1)}>1:1 Square</button>
        <button type="button" class="crop-btn inner-fill" onclick={() => applyAspectPreset(3 / 2)}>3:2</button>
      </div>

      <div class="crop-stage">
        <div bind:this={imgBoxEl} class="crop-img-wrap">
          <img
            src={imageUrl}
            alt={imageName}
            class="crop-base-img"
            draggable="false"
            onload={handleImgLoad}
          />
          <!-- Dimmed outside mask -->
          <div class="mask-top" style="height:{crop.top}%;"></div>
          <div class="mask-bottom" style="height:{crop.bottom}%;"></div>
          <div class="mask-left" style="top:{crop.top}%; bottom:{crop.bottom}%; width:{crop.left}%;"></div>
          <div class="mask-right" style="top:{crop.top}%; bottom:{crop.bottom}%; width:{crop.right}%;"></div>

          <!-- Active draggable crop frame + 8 handles -->
          <div
            class="crop-frame"
            style="top:{crop.top}%; right:{crop.right}%; bottom:{crop.bottom}%; left:{crop.left}%;"
            onpointerdown={(e) => startEdgeDrag(e, 'move')}
          >
            <span class="grid-line v1"></span>
            <span class="grid-line v2"></span>
            <span class="grid-line h1"></span>
            <span class="grid-line h2"></span>
            <div class="ch nw" onpointerdown={(e) => startEdgeDrag(e, 'nw')}></div>
            <div class="ch n" onpointerdown={(e) => startEdgeDrag(e, 'n')}></div>
            <div class="ch ne" onpointerdown={(e) => startEdgeDrag(e, 'ne')}></div>
            <div class="ch e" onpointerdown={(e) => startEdgeDrag(e, 'e')}></div>
            <div class="ch se" onpointerdown={(e) => startEdgeDrag(e, 'se')}></div>
            <div class="ch s" onpointerdown={(e) => startEdgeDrag(e, 's')}></div>
            <div class="ch sw" onpointerdown={(e) => startEdgeDrag(e, 'sw')}></div>
            <div class="ch w" onpointerdown={(e) => startEdgeDrag(e, 'w')}></div>
          </div>
        </div>
      </div>

      <div class="crop-sliders">
        <label>
          Top ({crop.top}%)
          <input type="range" min="0" max="80" step="0.5" value={crop.top} oninput={(e) => (crop = clampCrop({ ...crop, top: Number((e.currentTarget as HTMLInputElement).value) }))} />
        </label>
        <label>
          Right ({crop.right}%)
          <input type="range" min="0" max="80" step="0.5" value={crop.right} oninput={(e) => (crop = clampCrop({ ...crop, right: Number((e.currentTarget as HTMLInputElement).value) }))} />
        </label>
        <label>
          Bottom ({crop.bottom}%)
          <input type="range" min="0" max="80" step="0.5" value={crop.bottom} oninput={(e) => (crop = clampCrop({ ...crop, bottom: Number((e.currentTarget as HTMLInputElement).value) }))} />
        </label>
        <label>
          Left ({crop.left}%)
          <input type="range" min="0" max="80" step="0.5" value={crop.left} oninput={(e) => (crop = clampCrop({ ...crop, left: Number((e.currentTarget as HTMLInputElement).value) }))} />
        </label>
      </div>

      <div class="crop-foot hairline-t">
        <button type="button" class="crop-btn inner-fill" onclick={() => (crop = { top: 0, right: 0, bottom: 0, left: 0 })}>
          Reset Crop
        </button>
        <div class="foot-right">
          <button type="button" class="crop-btn inner-fill" onclick={onClose}>Cancel</button>
          <button type="button" class="orange-pop-cta apply-btn" onclick={() => { onApply(clampCrop(crop)); onClose(); }}>
            Apply Crop
          </button>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .crop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 260;
    background: var(--modal-backdrop, rgba(6, 10, 20, 0.72));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .crop-modal {
    width: min(680px, 94vw);
    max-height: 90vh;
    border-radius: 20px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .crop-head {
    padding: 14px 18px;
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }
  .crop-title {
    margin: 0;
    font-size: 17px;
  }
  .crop-sub {
    margin: 3px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .crop-presets {
    padding: 10px 18px 0;
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .preset-lbl {
    font-size: 11.5px;
    color: var(--muted);
    margin-right: 4px;
  }
  .crop-stage {
    padding: 14px 18px;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 220px;
    max-height: 46vh;
    overflow: hidden;
  }
  .crop-img-wrap {
    position: relative;
    display: inline-block;
    max-width: 100%;
    max-height: 42vh;
    user-select: none;
    line-height: 0;
  }
  .crop-base-img {
    max-width: 100%;
    max-height: 42vh;
    display: block;
    border-radius: 6px;
  }
  .mask-top,
  .mask-bottom,
  .mask-left,
  .mask-right {
    position: absolute;
    background: rgba(0, 0, 0, 0.58);
    pointer-events: none;
  }
  .mask-top { top: 0; left: 0; right: 0; }
  .mask-bottom { bottom: 0; left: 0; right: 0; }
  .mask-left { left: 0; }
  .mask-right { right: 0; }

  .crop-frame {
    position: absolute;
    border: 2px solid #ffffff;
    box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.6);
    cursor: move;
    box-sizing: border-box;
  }
  .grid-line {
    position: absolute;
    background: rgba(255, 255, 255, 0.35);
    pointer-events: none;
  }
  .grid-line.v1 { left: 33.33%; top: 0; bottom: 0; width: 1px; }
  .grid-line.v2 { left: 66.66%; top: 0; bottom: 0; width: 1px; }
  .grid-line.h1 { top: 33.33%; left: 0; right: 0; height: 1px; }
  .grid-line.h2 { top: 66.66%; left: 0; right: 0; height: 1px; }

  .ch {
    position: absolute;
    width: 11px;
    height: 11px;
    background: var(--brand, #f97316);
    border: 2px solid #ffffff;
    border-radius: 2px;
    z-index: 4;
  }
  .ch.nw { left: -6px; top: -6px; cursor: nwse-resize; }
  .ch.n { left: calc(50% - 5.5px); top: -6px; cursor: ns-resize; }
  .ch.ne { right: -6px; top: -6px; cursor: nesw-resize; }
  .ch.e { right: -6px; top: calc(50% - 5.5px); cursor: ew-resize; }
  .ch.se { right: -6px; bottom: -6px; cursor: nwse-resize; }
  .ch.s { left: calc(50% - 5.5px); bottom: -6px; cursor: ns-resize; }
  .ch.sw { left: -6px; bottom: -6px; cursor: nesw-resize; }
  .ch.w { left: -6px; top: calc(50% - 5.5px); cursor: ew-resize; }

  .crop-sliders {
    padding: 0 18px 12px;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px 14px;
  }
  .crop-sliders label {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 11px;
    color: var(--muted);
  }
  .crop-foot {
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .foot-right {
    display: flex;
    gap: 8px;
  }
  .crop-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .apply-btn {
    padding: 6px 14px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 600;
    border: none;
    cursor: pointer;
  }
</style>

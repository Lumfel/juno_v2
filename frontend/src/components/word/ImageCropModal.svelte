<script lang="ts">
  import { portal } from '../../lib/portal';

  export interface CropInsets {
    top: number;
    right: number;
    bottom: number;
    left: number;
  }

  interface Props {
    open: boolean;
    src: string;
    initialCrop: CropInsets;
    onApply: (crop: CropInsets) => void;
    onClose: () => void;
  }

  let { open, src, initialCrop, onApply, onClose }: Props = $props();

  let top = $state(0);
  let right = $state(0);
  let bottom = $state(0);
  let left = $state(0);
  let stageEl = $state<HTMLDivElement | null>(null);
  let dragEdge = $state<'top' | 'right' | 'bottom' | 'left' | null>(null);

  $effect(() => {
    if (open) {
      top = Math.max(0, Math.min(45, Math.round(initialCrop.top || 0)));
      right = Math.max(0, Math.min(45, Math.round(initialCrop.right || 0)));
      bottom = Math.max(0, Math.min(45, Math.round(initialCrop.bottom || 0)));
      left = Math.max(0, Math.min(45, Math.round(initialCrop.left || 0)));
    }
  });

  function startEdge(edge: 'top' | 'right' | 'bottom' | 'left', e: PointerEvent) {
    e.preventDefault();
    e.stopPropagation();
    dragEdge = edge;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragEdge || !stageEl) return;
    const rect = stageEl.getBoundingClientRect();
    const rx = Math.max(0, Math.min(100, ((e.clientX - rect.left) / Math.max(1, rect.width)) * 100));
    const ry = Math.max(0, Math.min(100, ((e.clientY - rect.top) / Math.max(1, rect.height)) * 100));
    if (dragEdge === 'top') {
      top = Math.round(Math.max(0, Math.min(45, Math.min(80 - bottom, ry))));
    } else if (dragEdge === 'bottom') {
      bottom = Math.round(Math.max(0, Math.min(45, Math.min(80 - top, 100 - ry))));
    } else if (dragEdge === 'left') {
      left = Math.round(Math.max(0, Math.min(45, Math.min(80 - right, rx))));
    } else if (dragEdge === 'right') {
      right = Math.round(Math.max(0, Math.min(45, Math.min(80 - left, 100 - rx))));
    }
  }

  function stopEdge() {
    dragEdge = null;
  }

  function resetCrop() {
    top = 0;
    right = 0;
    bottom = 0;
    left = 0;
  }
</script>

{#if open}
  <div use:portal class="crop-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="crop-backdrop" onclick={onClose}>
      <div
        class="crop-dialog aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Crop Image (Non-Destructive)"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="crop-head hairline-b">
          <div>
            <strong>Crop Image</strong>
            <small>Non-destructive — original image is preserved</small>
          </div>
          <button type="button" class="cbtn inner-fill" onclick={onClose}>×</button>
        </div>

        <div
          class="crop-stage-wrap"
          onpointermove={onPointerMove}
          onpointerup={stopEdge}
          onpointercancel={stopEdge}
        >
          <div class="crop-stage" bind:this={stageEl}>
            <img {src} alt="Crop preview" class="crop-img-bg" draggable="false" />
            <img
              {src}
              alt="Cropped region"
              class="crop-img-fg"
              style="clip-path: inset({top}% {right}% {bottom}% {left}%);"
              draggable="false"
            />
            <div
              class="crop-box"
              style="top: {top}%; right: {right}%; bottom: {bottom}%; left: {left}%;"
            >
              <button
                type="button"
                class="edge-handle h-top"
                onpointerdown={(e) => startEdge('top', e)}
                aria-label="Drag top crop edge"
              ></button>
              <button
                type="button"
                class="edge-handle h-bot"
                onpointerdown={(e) => startEdge('bottom', e)}
                aria-label="Drag bottom crop edge"
              ></button>
              <button
                type="button"
                class="edge-handle h-left"
                onpointerdown={(e) => startEdge('left', e)}
                aria-label="Drag left crop edge"
              ></button>
              <button
                type="button"
                class="edge-handle h-right"
                onpointerdown={(e) => startEdge('right', e)}
                aria-label="Drag right crop edge"
              ></button>
            </div>
          </div>
        </div>

        <div class="crop-sliders">
          <label>
            <span>Top {top}%</span>
            <input type="range" min="0" max="45" bind:value={top} class="juno-slider" />
          </label>
          <label>
            <span>Bottom {bottom}%</span>
            <input type="range" min="0" max="45" bind:value={bottom} class="juno-slider" />
          </label>
          <label>
            <span>Left {left}%</span>
            <input type="range" min="0" max="45" bind:value={left} class="juno-slider" />
          </label>
          <label>
            <span>Right {right}%</span>
            <input type="range" min="0" max="45" bind:value={right} class="juno-slider" />
          </label>
        </div>

        <div class="crop-foot hairline-t">
          <button type="button" class="cbtn inner-fill" onclick={resetCrop}>Reset Crop</button>
          <div class="cf-right">
            <button type="button" class="cbtn inner-fill" onclick={onClose}>Cancel</button>
            <button
              type="button"
              class="orange-pop-cta cbtn-cta"
              onclick={() => onApply({ top, right, bottom, left })}
            >
              Apply Crop
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .crop-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
  }
  .crop-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.62);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .crop-dialog {
    width: min(560px, 94vw);
    border-radius: 16px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    color: var(--ink);
  }
  .crop-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .crop-head strong {
    display: block;
    font-size: 13.5px;
  }
  .crop-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .crop-stage-wrap {
    padding: 16px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(0, 0, 0, 0.25);
    user-select: none;
  }
  .crop-stage {
    position: relative;
    display: inline-block;
    max-width: 100%;
    max-height: 320px;
    line-height: 0;
  }
  .crop-img-bg {
    display: block;
    max-width: 100%;
    max-height: 320px;
    opacity: 0.28;
    filter: grayscale(0.4);
  }
  .crop-img-fg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: contain;
    pointer-events: none;
  }
  .crop-box {
    position: absolute;
    border: 2px solid var(--brand, #f97316);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.7);
    pointer-events: none;
  }
  .edge-handle {
    position: absolute;
    background: var(--brand, #f97316);
    border: 1.5px solid #ffffff;
    border-radius: 3px;
    pointer-events: auto;
  }
  .h-top {
    top: -5px;
    left: 50%;
    transform: translateX(-50%);
    width: 28px;
    height: 8px;
    cursor: ns-resize;
  }
  .h-bot {
    bottom: -5px;
    left: 50%;
    transform: translateX(-50%);
    width: 28px;
    height: 8px;
    cursor: ns-resize;
  }
  .h-left {
    left: -5px;
    top: 50%;
    transform: translateY(-50%);
    width: 8px;
    height: 28px;
    cursor: ew-resize;
  }
  .h-right {
    right: -5px;
    top: 50%;
    transform: translateY(-50%);
    width: 8px;
    height: 28px;
    cursor: ew-resize;
  }
  .crop-sliders {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px 16px;
    padding: 12px 16px;
    font-size: 11px;
    color: var(--muted);
  }
  .crop-sliders label {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .crop-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;
  }
  .cf-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .cbtn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .cbtn-cta {
    padding: 5px 14px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 600;
  }
</style>

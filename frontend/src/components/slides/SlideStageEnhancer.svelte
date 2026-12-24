<script lang="ts">
  import { onDestroy } from 'svelte';
  import SlideCanvas from '../SlideCanvas.svelte';
  import type { DeckThemeSpec, GrammarFinding, SlideData, SlideElement } from '../../lib/bridge';
  import {
    ANIM_PRESET_MAP,
    buildMediaPublicUrl,
    getOfflineMediaBlob,
    hasNonEmptyCrop,
    resolveElementAnim,
    type DeckExtendedMeta,
    type SlideMediaItem
  } from './slideMeta';

  interface Props {
    slide: SlideData;
    theme: DeckThemeSpec;
    slideNumber?: number;
    totalSlides?: number;
    selectedId?: string | null;
    selectedIds?: string[];
    selectedMediaId?: string | null;
    readonly?: boolean;
    mini?: boolean;
    /** Active animation step in Present/Preview mode; null in normal editing */
    revealStep?: number | null;
    /** Bump to force re-triggering animations (e.g. Preview button) */
    animReplayNonce?: number;
    meta: DeckExtendedMeta;
    findingsByElement?: Record<string, GrammarFinding[]>;
    onSelect?: (id: string | null, additive?: boolean) => void;
    onMarqueeSelect?: (ids: string[], additive: boolean) => void;
    onAltCloneDrag?: (ids: string[]) => { primaryId: string; origins: Record<string, { x: number; y: number }> } | null;
    onSelectMedia?: (mediaId: string | null) => void;
    onUpdateElement?: (id: string, patch: Partial<SlideElement>, commit?: boolean) => void;
    onUpdateMedia?: (mediaId: string, patch: Partial<SlideMediaItem>) => void;
    onDeleteMedia?: (mediaId: string) => void;
    onMoveGroup?: (deltas: Record<string, { x: number; y: number }>, commit?: boolean) => void;
    onQuickAction?: (action: 'duplicate' | 'front' | 'delete', id: string) => void;
    onHoverFinding?: (payload: { elementId: string; finding: GrammarFinding; rect: DOMRect } | null) => void;
  }

  let {
    slide,
    theme,
    slideNumber = 1,
    totalSlides = 1,
    selectedId = null,
    selectedIds = [],
    selectedMediaId = null,
    readonly = false,
    mini = false,
    revealStep = null,
    animReplayNonce = 0,
    meta,
    findingsByElement = {},
    onSelect,
    onMarqueeSelect,
    onAltCloneDrag,
    onSelectMedia,
    onUpdateElement,
    onUpdateMedia,
    onDeleteMedia,
    onMoveGroup,
    onQuickAction,
    onHoverFinding
  }: Props = $props();

  let hostEl = $state<HTMLDivElement | null>(null);

  // Resolved object URLs for IndexedDB media blobs (revoked cleanly on unmount)
  let blobUrlMap = $state<Record<string, string>>({});
  const ownedBlobUrls = new Set<string>();

  // Rotation handle drag state
  let rotatingElId = $state<string | null>(null);
  let liveRotDeg = $state<number | null>(null);
  let rotCenter = { x: 0, y: 0 };

  // Media drag/resize state
  let mediaDrag: {
    id: string;
    mode: 'move' | 'se';
    startX: number;
    startY: number;
    origX: number;
    origY: number;
    origW: number;
    origH: number;
  } | null = null;

  const orderedElements = $derived.by(() =>
    [...(slide.elements ?? [])].sort((a, b) => (a.z ?? 0) - (b.z ?? 0))
  );

  const slideMedia = $derived<SlideMediaItem[]>(meta.mediaBySlide[slide.id] ?? []);

  const singleSelectedEl = $derived.by<SlideElement | null>(() => {
    if (readonly || mini) return null;
    const activeCount = selectedIds.length > 0 ? selectedIds.length : selectedId ? 1 : 0;
    if (activeCount !== 1 || !selectedId) return null;
    const found = (slide.elements ?? []).find((e) => e.id === selectedId) ?? null;
    return found && !found.locked ? found : null;
  });

  // Load any IDB media blobs for the current slide
  $effect(() => {
    const items = slideMedia;
    for (const m of items) {
      if (m.srcType === 'idb' && !blobUrlMap[m.ref]) {
        void getOfflineMediaBlob(m.ref).then((blob) => {
          if (!blob) return;
          const url = URL.createObjectURL(blob);
          ownedBlobUrls.add(url);
          blobUrlMap = { ...blobUrlMap, [m.ref]: url };
        });
      }
    }
  });

  function resolveMediaSrc(item: SlideMediaItem): string {
    if (item.srcType === 'media_url') return buildMediaPublicUrl(item.ref);
    return blobUrlMap[item.ref] ?? '';
  }

  // Synchronize non-destructive image crops + full extended animations onto SlideCanvas DOM nodes
  const ALL_ANIM_CLASSES = [
    'juno-anim-hidden',
    'juno-anim-exited',
    'juno-anim-fade',
    'juno-anim-rise',
    'juno-anim-zoom',
    'juno-anim-slide-in',
    'juno-anim-pulse',
    'juno-anim-fade-out',
    'juno-anim-zoom-out'
  ];

  $effect(() => {
    const root = hostEl;
    const els = orderedElements;
    const currentMeta = meta;
    const step = revealStep;
    const _nonce = animReplayNonce;
    void _nonce;
    if (!root) return;

    const nodes = root.querySelectorAll<HTMLElement>('.slide-stage > .slide-el');
    nodes.forEach((node, idx) => {
      const el = els[idx];
      if (!el) return;

      // 1. Non-destructive image crop via clip-path
      if (el.kind === 'image') {
        const img = node.querySelector<HTMLImageElement>('img.el-img');
        if (img) {
          const crop = currentMeta.crops[el.id];
          if (hasNonEmptyCrop(crop) && crop) {
            const rad = `${Math.round(el.radius ?? 0)}px`;
            img.style.clipPath = `inset(${crop.top}% ${crop.right}% ${crop.bottom}% ${crop.left}% round ${rad})`;
          } else {
            img.style.clipPath = '';
          }
        }
      }

      // 2. Full Element Animations (Entrance / Emphasis / Exit + delayMs + durationMs)
      node.classList.remove(...ALL_ANIM_CLASSES);
      node.style.animationDelay = '';
      node.style.animationDuration = '';

      if (step === null) return;

      const cfg = resolveElementAnim(el, currentMeta);
      if (cfg.preset === 'none' || cfg.order <= 0) return;
      const presetInfo = ANIM_PRESET_MAP[cfg.preset];

      if (presetInfo.category === 'entrance') {
        if (step < cfg.order) {
          node.classList.add('juno-anim-hidden');
        } else if (step === cfg.order) {
          node.style.animationDelay = `${cfg.delayMs}ms`;
          node.style.animationDuration = `${cfg.durationMs}ms`;
          const cls =
            cfg.preset === 'fade'
              ? 'juno-anim-fade'
              : cfg.preset === 'rise'
                ? 'juno-anim-rise'
                : cfg.preset === 'zoom'
                  ? 'juno-anim-zoom'
                  : 'juno-anim-slide-in';
          node.classList.add(cls);
        }
      } else if (presetInfo.category === 'emphasis') {
        if (step === cfg.order) {
          node.style.animationDelay = `${cfg.delayMs}ms`;
          node.style.animationDuration = `${Math.max(420, cfg.durationMs)}ms`;
          node.classList.add('juno-anim-pulse');
        }
      } else if (presetInfo.category === 'exit') {
        if (step === cfg.order) {
          node.style.animationDelay = `${cfg.delayMs}ms`;
          node.style.animationDuration = `${cfg.durationMs}ms`;
          node.classList.add(cfg.preset === 'zoom_out' ? 'juno-anim-zoom-out' : 'juno-anim-fade-out');
        } else if (step > cfg.order) {
          node.classList.add('juno-anim-exited');
        }
      }
    });
  });

  // Pause all embedded video/audio elements when slide changes or unmounts
  function pauseAllEmbeddedMedia() {
    if (!hostEl) return;
    hostEl.querySelectorAll<HTMLMediaElement>('video, audio').forEach((m) => {
      try {
        m.pause();
      } catch {
        // Ignore
      }
    });
  }

  $effect(() => {
    const _sid = slide.id;
    void _sid;
    return () => {
      pauseAllEmbeddedMedia();
    };
  });

  // Interactive Rotation Handle drag
  function startRotate(e: PointerEvent, el: SlideElement) {
    if (readonly || mini || !hostEl) return;
    e.preventDefault();
    e.stopPropagation();
    const r = hostEl.getBoundingClientRect();
    rotCenter = {
      x: r.left + ((el.x + el.w / 2) / 100) * r.width,
      y: r.top + ((el.y + el.h / 2) / 100) * r.height
    };
    rotatingElId = el.id;
    liveRotDeg = el.rotation ?? 0;
    window.addEventListener('pointermove', onRotateMove);
    window.addEventListener('pointerup', onRotateUp);
  }

  function onRotateMove(e: PointerEvent) {
    if (!rotatingElId) return;
    const rad = Math.atan2(e.clientY - rotCenter.y, e.clientX - rotCenter.x);
    let deg = Math.round((rad * 180) / Math.PI + 90);
    if (e.shiftKey) deg = Math.round(deg / 15) * 15;
    if (deg > 180) deg -= 360;
    if (deg < -180) deg += 360;
    liveRotDeg = deg;
    onUpdateElement?.(rotatingElId, { rotation: deg }, false);
  }

  function onRotateUp() {
    if (rotatingElId) {
      onUpdateElement?.(rotatingElId, {}, true);
    }
    rotatingElId = null;
    liveRotDeg = null;
    window.removeEventListener('pointermove', onRotateMove);
    window.removeEventListener('pointerup', onRotateUp);
  }

  // Interactive Media Frame Move / Resize
  function startMediaDrag(e: PointerEvent, item: SlideMediaItem, mode: 'move' | 'se') {
    if (readonly || mini) return;
    e.stopPropagation();
    onSelect?.(null);
    onSelectMedia?.(item.id);
    mediaDrag = {
      id: item.id,
      mode,
      startX: e.clientX,
      startY: e.clientY,
      origX: item.x,
      origY: item.y,
      origW: item.w,
      origH: item.h
    };
    window.addEventListener('pointermove', onMediaMove);
    window.addEventListener('pointerup', onMediaUp);
  }

  function onMediaMove(e: PointerEvent) {
    if (!mediaDrag || !hostEl) return;
    const r = hostEl.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const dx = ((e.clientX - mediaDrag.startX) / r.width) * 100;
    const dy = ((e.clientY - mediaDrag.startY) / r.height) * 100;
    if (mediaDrag.mode === 'move') {
      const nx = Number(Math.max(0, Math.min(92, mediaDrag.origX + dx)).toFixed(2));
      const ny = Number(Math.max(0, Math.min(92, mediaDrag.origY + dy)).toFixed(2));
      onUpdateMedia?.(mediaDrag.id, { x: nx, y: ny });
    } else {
      const nw = Number(Math.max(16, Math.min(100 - mediaDrag.origX, mediaDrag.origW + dx)).toFixed(2));
      const nh = Number(Math.max(10, Math.min(100 - mediaDrag.origY, mediaDrag.origH + dy)).toFixed(2));
      onUpdateMedia?.(mediaDrag.id, { w: nw, h: nh });
    }
  }

  function onMediaUp() {
    mediaDrag = null;
    window.removeEventListener('pointermove', onMediaMove);
    window.removeEventListener('pointerup', onMediaUp);
  }

  onDestroy(() => {
    pauseAllEmbeddedMedia();
    window.removeEventListener('pointermove', onRotateMove);
    window.removeEventListener('pointerup', onRotateUp);
    window.removeEventListener('pointermove', onMediaMove);
    window.removeEventListener('pointerup', onMediaUp);
    for (const url of ownedBlobUrls) {
      URL.revokeObjectURL(url);
    }
    ownedBlobUrls.clear();
  });
</script>

<div bind:this={hostEl} class="stage-enhancer" class:is-mini={mini}>
  <!-- Pass revealStep={null} so SlideStageEnhancer drives all 7 extended presets + delayMs deterministically -->
  <SlideCanvas
    {slide}
    {theme}
    {slideNumber}
    {totalSlides}
    {selectedId}
    {selectedIds}
    {readonly}
    {mini}
    revealStep={null}
    {findingsByElement}
    hiddenElementIds={meta.hiddenElementIds ?? []}
    onSelect={(id, add) => {
      if (id) onSelectMedia?.(null);
      onSelect?.(id, add);
    }}
    {onMarqueeSelect}
    {onAltCloneDrag}
    {onUpdateElement}
    {onMoveGroup}
    {onQuickAction}
    {onHoverFinding}
  />

  <!-- Embedded Local Video / Audio Frames -->
  {#if slideMedia.length > 0}
    <div class="media-overlay-layer" class:is-mini={mini}>
      {#each slideMedia as m (m.id)}
        {@const src = resolveMediaSrc(m)}
        {@const isSel = !readonly && !mini && selectedMediaId === m.id}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div
          class="slide-media-box"
          class:selected={isSel}
          class:is-audio={m.kind === 'audio'}
          style="
            left: {m.x}%;
            top: {m.y}%;
            width: {m.w}%;
            height: {m.h}%;
            transform: rotate({m.rotation ?? 0}deg);
          "
          onpointerdown={(e) => startMediaDrag(e, m, 'move')}
        >
          {#if !mini}
            <div class="media-bar">
              <span class="media-title">{m.kind === 'video' ? '🎬' : '🔊'} {m.title}</span>
              {#if !readonly}
                <button
                  type="button"
                  class="media-del"
                  title="Remove media"
                  onpointerdown={(e) => e.stopPropagation()}
                  onclick={(e) => {
                    e.stopPropagation();
                    onDeleteMedia?.(m.id);
                  }}
                >×</button>
              {/if}
            </div>
          {/if}
          {#if src}
            {#if m.kind === 'video'}
              <!-- svelte-ignore a11y_media_has_caption -->
              <video
                {src}
                class="media-el"
                controls={!mini}
                autoplay={readonly && !mini && m.autoplay}
                loop={m.loop}
                muted={m.muted || mini}
                playsinline
                onpointerdown={(e) => e.stopPropagation()}
              ></video>
            {:else}
              <div class="audio-wrap" onpointerdown={(e) => e.stopPropagation()}>
                {#if !mini}
                  <audio
                    {src}
                    class="audio-el"
                    controls
                    autoplay={readonly && m.autoplay}
                    loop={m.loop}
                    muted={m.muted}
                  ></audio>
                {:else}
                  <span class="mini-aud">🔊 Audio</span>
                {/if}
              </div>
            {/if}
          {:else}
            <div class="media-loading">Loading local media…</div>
          {/if}

          {#if isSel}
            <div
              class="media-rz"
              title="Drag to resize media"
              onpointerdown={(e) => startMediaDrag(e, m, 'se')}
            ></div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}

  <!-- Editor-only Rich Click-Order Animation Badges & Interactive Rotation Handle -->
  {#if !readonly && !mini}
    <div class="editor-hud-layer">
      {#each orderedElements as el (el.id)}
        {@const cfg = resolveElementAnim(el, meta)}
        {#if cfg.preset !== 'none' && cfg.order > 0}
          {@const info = ANIM_PRESET_MAP[cfg.preset]}
          <div
            class="ext-anim-badge cat-{info.category}"
            style="left: {el.x}%; top: {el.y}%;"
            title="Step {cfg.order}: {info.label} ({info.category}){cfg.delayMs ? ` · +${cfg.delayMs}ms delay` : ''}"
          >
            <span class="ab-num">{cfg.order}</span>
            <span class="ab-lbl">{info.shortLabel}{cfg.delayMs ? ` +${cfg.delayMs}ms` : ''}</span>
          </div>
        {/if}
      {/each}

      {#if singleSelectedEl}
        {@const el = singleSelectedEl}
        {@const deg = rotatingElId === el.id && liveRotDeg !== null ? liveRotDeg : (el.rotation ?? 0)}
        <div
          class="rot-anchor-box"
          style="
            left: {el.x}%;
            top: {el.y}%;
            width: {el.w}%;
            height: {el.h}%;
            transform: rotate({deg}deg);
          "
        >
          <div class="rot-stem"></div>
          <button
            type="button"
            class="rot-knob"
            title="Drag to rotate ({deg}° · hold Shift for 15° snap)"
            aria-label="Rotate element"
            onpointerdown={(e) => startRotate(e, el)}
          >
            ↻
          </button>
          {#if rotatingElId === el.id || deg !== 0}
            <span class="rot-deg-pill">{deg}°</span>
          {/if}
        </div>
      {/if}
    </div>
  {/if}
</div>

<style>
  .stage-enhancer {
    position: relative;
    width: 100%;
    overflow: visible;
  }
  .stage-enhancer :global(.rot-handle) {
    display: none;
  }

  /* Extended Element Animations applied cleanly to SlideCanvas .slide-el children */
  .stage-enhancer :global(.slide-el.juno-anim-hidden),
  .stage-enhancer :global(.slide-el.juno-anim-exited) {
    opacity: 0 !important;
    pointer-events: none;
  }
  .stage-enhancer :global(.slide-el.juno-anim-fade) {
    animation: junoSlideFade 420ms ease-out both;
  }
  .stage-enhancer :global(.slide-el.juno-anim-rise) {
    animation: junoSlideRise 440ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .stage-enhancer :global(.slide-el.juno-anim-zoom) {
    animation: junoSlideZoom 380ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .stage-enhancer :global(.slide-el.juno-anim-slide-in) {
    animation: junoSlideInLeft 440ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .stage-enhancer :global(.slide-el.juno-anim-pulse) {
    animation: junoSlidePulse 560ms ease-in-out both;
  }
  .stage-enhancer :global(.slide-el.juno-anim-fade-out) {
    animation: junoSlideFadeOut 400ms ease-in forwards;
  }
  .stage-enhancer :global(.slide-el.juno-anim-zoom-out) {
    animation: junoSlideZoomOut 400ms ease-in forwards;
  }

  @keyframes -global-junoSlideFade {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes -global-junoSlideRise {
    from { opacity: 0; translate: 0 28px; }
    to { opacity: 1; translate: 0 0; }
  }
  @keyframes -global-junoSlideZoom {
    from { opacity: 0; scale: 0.78; }
    to { opacity: 1; scale: 1; }
  }
  @keyframes -global-junoSlideInLeft {
    from { opacity: 0; translate: -54px 0; }
    to { opacity: 1; translate: 0 0; }
  }
  @keyframes -global-junoSlidePulse {
    0% { scale: 1; }
    35% { scale: 1.09; filter: drop-shadow(0 0 12px rgba(249, 115, 22, 0.55)); }
    70% { scale: 0.97; }
    100% { scale: 1; }
  }
  @keyframes -global-junoSlideFadeOut {
    from { opacity: 1; }
    to { opacity: 0; }
  }
  @keyframes -global-junoSlideZoomOut {
    from { opacity: 1; scale: 1; }
    to { opacity: 0; scale: 0.72; }
  }

  /* Hide SlideCanvas default small dot badge when our rich click-order badges are shown */
  .stage-enhancer :global(.anim-badge) {
    display: none;
  }
  .stage-enhancer :global(.rot-handle) {
    opacity: 0;
    pointer-events: none;
  }

  /* Embedded Media Overlay */
  .media-overlay-layer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 28;
    overflow: hidden;
    border-radius: 12px;
  }
  .media-overlay-layer.is-mini {
    border-radius: 6px;
  }
  .slide-media-box {
    position: absolute;
    pointer-events: auto;
    border-radius: 10px;
    overflow: hidden;
    background: rgba(10, 16, 28, 0.88);
    border: 1.5px solid rgba(var(--accent-rgb), 0.35);
    display: flex;
    flex-direction: column;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.36);
    cursor: grab;
  }
  .slide-media-box.selected {
    outline: 2px solid #38bdf8;
    outline-offset: 2px;
  }
  .media-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 3px 8px;
    font-size: 10.5px;
    background: rgba(15, 23, 42, 0.92);
    color: #f8fafc;
    flex-shrink: 0;
  }
  .media-title {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .media-del {
    color: #fca5a5;
    font-size: 13px;
    padding: 0 4px;
    cursor: pointer;
  }
  .media-el {
    width: 100%;
    flex: 1;
    min-height: 0;
    background: #000;
    display: block;
    object-fit: contain;
  }
  .audio-wrap {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 4px 8px;
  }
  .audio-el {
    width: 100%;
    height: 32px;
  }
  .mini-aud {
    font-size: 9px;
    color: #f8fafc;
  }
  .media-loading {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 11px;
    color: #94a3b8;
  }
  .media-rz {
    position: absolute;
    right: 0;
    bottom: 0;
    width: 12px;
    height: 12px;
    background: var(--brand, #f97316);
    border-top-left-radius: 4px;
    cursor: nwse-resize;
  }

  /* Editor HUD: Click-Order Badges & Interactive Rotation Handle */
  .editor-hud-layer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 35;
  }
  .ext-anim-badge {
    position: absolute;
    transform: translate(-6px, -11px);
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 1px 6px 1px 2px;
    border-radius: 999px;
    font-size: 9.5px;
    font-weight: 700;
    color: #ffffff;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.36);
    white-space: nowrap;
  }
  .ext-anim-badge.cat-entrance {
    background: #059669;
  }
  .ext-anim-badge.cat-emphasis {
    background: #d97706;
  }
  .ext-anim-badge.cat-exit {
    background: #e11d48;
  }
  .ab-num {
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: rgba(0, 0, 0, 0.28);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 9.5px;
  }
  .ab-lbl {
    letter-spacing: 0.01em;
  }

  .rot-anchor-box {
    position: absolute;
    pointer-events: none;
  }
  .rot-stem {
    position: absolute;
    top: -26px;
    left: 50%;
    width: 1.5px;
    height: 22px;
    background: var(--brand, #f97316);
    transform: translateX(-50%);
  }
  .rot-knob {
    position: absolute;
    top: -40px;
    left: 50%;
    transform: translateX(-50%);
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
    border: 2px solid #ffffff;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.42);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 700;
    line-height: 1;
    cursor: grab;
    pointer-events: auto;
    padding: 0;
  }
  .rot-knob:active {
    cursor: grabbing;
  }
  .rot-deg-pill {
    position: absolute;
    top: -40px;
    left: calc(50% + 16px);
    background: var(--panel, #0f172a);
    color: var(--ink, #f8fafc);
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    border-radius: 999px;
    padding: 1px 6px;
    font-size: 10px;
    font-family: Consolas, monospace;
    font-weight: 600;
    white-space: nowrap;
  }
</style>

<script lang="ts">
  import type { ForceMode, MorphShape } from '../lib/particleEngine';

  interface Props {
    shape: MorphShape;
    forceMode: ForceMode;
    forceRadius: number;
    autoMorph: boolean;
    particles3dEnabled?: boolean;
    onEnableParticles?: () => void;
    onShape: (s: MorphShape) => void;
    onForceMode: (m: ForceMode) => void;
    onForceRadius: (r: number) => void;
    onToggleAuto: () => void;
  }

  let {
    shape,
    forceMode,
    forceRadius,
    autoMorph,
    particles3dEnabled = true,
    onEnableParticles,
    onShape,
    onForceMode,
    onForceRadius,
    onToggleAuto
  }: Props = $props();

  let hudVisible = $state(true);

  const SHAPE_INFO: Record<MorphShape, { title: string; sub: string }> = {
    emblem: {
      title: 'Clam & Pearl',
      sub: 'Move cursor to tilt and ripple particles in space. Click anywhere for a pulse.'
    },
    aerogel: {
      title: 'Pearl Core',
      sub: 'Layered translucent silica shells orbiting a luminous central pearl.'
    },
    torus: {
      title: 'Orbit',
      sub: 'Continuous orbital field flowing smoothly in deep space.'
    },
    wordmark: {
      title: 'JUNO',
      sub: 'Sculpted serif letterforms suspended in responsive starlight.'
    }
  };
</script>

<!-- Interactive 3D Morph HUD (pointer-events pass through to #particleStage) -->
<section class="morph-overlay">
  <div class="morph-top" class:hidden-hud={!hudVisible}>
    <h2 class="morph-title font-juno-serif">{SHAPE_INFO[shape].title}</h2>
    <p class="morph-sub">{SHAPE_INFO[shape].sub}</p>
    {#if !particles3dEnabled}
      <div class="aerogel-rain paused-banner">
        <span>3D Particles are disabled in Settings (zero-CPU static gradient mode).</span>
        {#if onEnableParticles}
          <button type="button" class="enable-btn" onclick={onEnableParticles}>Enable 3D Particles</button>
        {/if}
      </div>
    {/if}
  </div>

  <div class="morph-zen">
    <button type="button" class="aerogel-rain zen-btn" onclick={() => (hudVisible = !hudVisible)}>
      {hudVisible ? 'Hide UI' : 'Show UI'}
    </button>
  </div>

  <div class="morph-bottom" class:hidden-hud={!hudVisible}>
    <div class="aerogel-rain morph-dock" class:dock-disabled={!particles3dEnabled}>
      <div class="dock-group" role="group" aria-label="Particle formations">
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={shape === 'emblem'} onclick={() => onShape('emblem')}>Clam &amp; Pearl</button>
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={shape === 'aerogel'} onclick={() => onShape('aerogel')}>Pearl Core</button>
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={shape === 'torus'} onclick={() => onShape('torus')}>Orbit</button>
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={shape === 'wordmark'} onclick={() => onShape('wordmark')}>JUNO</button>
      </div>

      <span class="dock-sep"></span>

      <div class="dock-group" role="group" aria-label="Cursor reaction">
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={forceMode === 'repel'} onclick={() => onForceMode('repel')}>Repel</button>
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={forceMode === 'attract'} onclick={() => onForceMode('attract')}>Attract</button>
        <button type="button" class="nav-pill-btn dock-btn" disabled={!particles3dEnabled} class:active={forceMode === 'vortex'} onclick={() => onForceMode('vortex')}>Vortex</button>
      </div>

      <span class="dock-sep"></span>

      <div class="dock-group">
        <button
          type="button"
          class="auto-btn inner-fill"
          disabled={!particles3dEnabled}
          class:on={autoMorph}
          onclick={onToggleAuto}
        >
          {autoMorph ? 'Auto: On' : 'Auto'}
        </button>
        <input
          type="range"
          min="45"
          max="190"
          disabled={!particles3dEnabled}
          value={forceRadius}
          oninput={(e) => onForceRadius(Number((e.currentTarget as HTMLInputElement).value))}
          aria-label="Cursor force radius"
          class="juno-slider radius-slider"
        />
      </div>
    </div>
  </div>
</section>

<style>
  .morph-overlay {
    position: fixed;
    inset: 44px 0 28px 72px;
    z-index: 20;
    pointer-events: none;
  }
  .morph-top {
    position: absolute;
    top: 20px;
    left: 24px;
    max-width: 320px;
    transition: opacity 0.3s ease;
  }
  .morph-title {
    margin: 0;
    font-size: 28px;
    font-weight: 400;
    letter-spacing: 0.04em;
  }
  .paused-banner {
    margin-top: 12px;
    padding: 10px 12px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 12px;
    color: var(--ink);
    pointer-events: auto;
  }
  .enable-btn {
    align-self: flex-start;
    padding: 5px 12px;
    border-radius: 999px;
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 11.5px;
    font-weight: 600;
  }
  .dock-disabled {
    opacity: 0.5;
  }
  .morph-sub {
    margin: 6px 0 0;
    font-size: 12px;
    line-height: 1.55;
    font-weight: 300;
    color: var(--muted);
  }
  .morph-zen {
    position: absolute;
    top: 20px;
    right: 24px;
    pointer-events: auto;
  }
  .zen-btn {
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--muted);
  }
  .morph-bottom {
    position: absolute;
    bottom: 24px;
    left: 16px;
    right: 16px;
    display: flex;
    justify-content: center;
    pointer-events: auto;
    transition: opacity 0.3s ease;
  }
  .hidden-hud {
    opacity: 0;
    pointer-events: none !important;
  }
  .morph-dock {
    border-radius: 999px;
    padding: 8px 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 10px;
  }
  .dock-group {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .dock-btn {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
  }
  .dock-sep {
    width: 1px;
    height: 16px;
    background: rgba(var(--accent-rgb), 0.24);
  }
  .auto-btn {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--muted);
  }
  .auto-btn.on {
    border-color: var(--pop-orange);
    color: var(--ink);
  }
  .radius-slider {
    width: 84px;
    margin-left: 4px;
  }
  @media (max-width: 767px) {
    .morph-overlay {
      left: 0;
      top: 84px;
    }
    .morph-dock {
      border-radius: 18px;
    }
  }
</style>

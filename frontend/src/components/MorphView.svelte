<script lang="ts">
  import type { Bg3dMode, ForceMode, MorphShape } from '../lib/particleEngine';

  interface Props {
    mode: Bg3dMode;
    shape: MorphShape;
    scale: number;
    spread: number;
    opacity: number;
    forceMode: ForceMode;
    forceRadius: number;
    autoMorph: boolean;
    onMode: (m: Bg3dMode) => void;
    onShape: (s: MorphShape) => void;
    onScale: (v: number) => void;
    onSpread: (v: number) => void;
    onOpacity: (v: number) => void;
    onForceMode: (m: ForceMode) => void;
    onForceRadius: (r: number) => void;
    onToggleAuto: () => void;
    onReset: () => void;
  }

  let {
    mode,
    shape,
    scale,
    spread,
    opacity,
    forceMode,
    forceRadius,
    autoMorph,
    onMode,
    onShape,
    onScale,
    onSpread,
    onOpacity,
    onForceMode,
    onForceRadius,
    onToggleAuto,
    onReset
  }: Props = $props();

  const SHAPES: Array<{ id: MorphShape; label: string }> = [
    { id: 'emblem', label: 'Clam & Pearl' },
    { id: 'aerogel', label: 'Pearl Core' },
    { id: 'torus', label: 'Orbit' },
    { id: 'wordmark', label: 'JUNO' }
  ];

  const FORCES: Array<{ id: ForceMode; label: string }> = [
    { id: 'repel', label: 'Repel' },
    { id: 'attract', label: 'Attract' },
    { id: 'vortex', label: 'Vortex' }
  ];
</script>

<!-- Migrated Background 3D Controls inside General Settings -->
<div class="bg3d-panel" aria-label="Background 3D controls">
  <div class="bg3d-head">
    <span class="bg3d-subhead font-juno-serif">Background 3D</span>
    <button type="button" class="bg3d-reset" onclick={onReset} title="Reset 3D background settings to defaults">
      Reset
    </button>
  </div>

  <!-- Background Mode: Juno 3D | Custom Shape | None (Off) -->
  <div class="bg3d-seg inner-fill" role="group" aria-label="Background 3D mode">
    <button
      type="button"
      class="bg3d-seg-btn"
      class:active={mode === 'juno_3d'}
      onclick={() => onMode('juno_3d')}
      title="Mirrored Clam & Pearl 3D emblem subtly behind the UI"
    >
      Juno 3D
    </button>
    <button
      type="button"
      class="bg3d-seg-btn"
      class:active={mode === 'custom_shape'}
      onclick={() => onMode('custom_shape')}
      title="Choose a custom 3D particle formation"
    >
      Custom Shape
    </button>
    <button
      type="button"
      class="bg3d-seg-btn"
      class:active={mode === 'none'}
      onclick={() => onMode('none')}
      title="Completely unmount 3D canvas & RAF loop (0% GPU)"
    >
      None
    </button>
  </div>

  {#if mode === 'none'}
    <div class="bg3d-off-box inner-fill">
      <p class="bg3d-off-note">
        3D particle canvas &amp; animation loops are unmounted (static theme gradient, 0% GPU).
      </p>
      <button type="button" class="bg3d-enable-btn" onclick={() => onMode('juno_3d')}>
        Enable 3D Particles
      </button>
    </div>
  {:else}
    {#if mode === 'custom_shape'}
      <div class="bg3d-shape-row" role="group" aria-label="3D shape formation">
        {#each SHAPES as item (item.id)}
          <button
            type="button"
            class="bg3d-chip inner-fill"
            class:active={shape === item.id}
            onclick={() => onShape(item.id)}
          >
            {item.label}
          </button>
        {/each}
      </div>

      <label class="bg3d-check-row">
        <span>Auto-cycle shapes</span>
        <input type="checkbox" checked={autoMorph} onchange={onToggleAuto} />
      </label>
    {/if}

    <!-- Size / Scale (0.5x - 2.0x) -->
    <label class="bg3d-slider-field">
      <div class="bg3d-slider-lbl">
        <span>Size / Scale</span>
        <strong>{scale.toFixed(2)}×</strong>
      </div>
      <input
        type="range"
        min="0.5"
        max="2.0"
        step="0.05"
        value={scale}
        oninput={(e) => onScale(Number((e.currentTarget as HTMLInputElement).value))}
        class="juno-slider bg3d-range"
        aria-label="Background 3D size scale"
      />
    </label>

    <!-- Particle Spread / Apart (0.5x - 2.5x) -->
    <label class="bg3d-slider-field">
      <div class="bg3d-slider-lbl">
        <span>Particle Spread</span>
        <strong>{spread.toFixed(2)}×</strong>
      </div>
      <input
        type="range"
        min="0.5"
        max="2.5"
        step="0.05"
        value={spread}
        oninput={(e) => onSpread(Number((e.currentTarget as HTMLInputElement).value))}
        class="juno-slider bg3d-range"
        aria-label="Particle spread dispersion"
      />
    </label>

    <!-- Opacity (0.15 - 1.0) -->
    <label class="bg3d-slider-field">
      <div class="bg3d-slider-lbl">
        <span>Opacity</span>
        <strong>{Math.round(opacity * 100)}%</strong>
      </div>
      <input
        type="range"
        min="0.15"
        max="1.0"
        step="0.05"
        value={opacity}
        oninput={(e) => onOpacity(Number((e.currentTarget as HTMLInputElement).value))}
        class="juno-slider bg3d-range"
        aria-label="Background 3D opacity"
      />
    </label>

    <!-- Cursor Reaction & Radius -->
    <div class="bg3d-force-row">
      <span class="bg3d-mini-lbl">Cursor</span>
      <div class="bg3d-force-btns" role="group" aria-label="Cursor particle force">
        {#each FORCES as fm (fm.id)}
          <button
            type="button"
            class="bg3d-chip inner-fill"
            class:active={forceMode === fm.id}
            onclick={() => onForceMode(fm.id)}
          >
            {fm.label}
          </button>
        {/each}
      </div>
    </div>

    <label class="bg3d-slider-field">
      <div class="bg3d-slider-lbl">
        <span>Cursor Radius</span>
        <strong>{Math.round(forceRadius)} px</strong>
      </div>
      <input
        type="range"
        min="45"
        max="190"
        step="5"
        value={forceRadius}
        oninput={(e) => onForceRadius(Number((e.currentTarget as HTMLInputElement).value))}
        class="juno-slider bg3d-range"
        aria-label="Cursor force radius"
      />
    </label>
  {/if}
</div>

<style>
  .bg3d-panel {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }

  .bg3d-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .bg3d-subhead {
    font-size: 10.5px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--accent);
  }

  .bg3d-reset {
    font-size: 10.5px;
    color: var(--muted);
    padding: 2px 7px;
    border-radius: 6px;
    border: 1px solid rgba(var(--accent-rgb), 0.22);
  }

  .bg3d-reset:hover {
    color: var(--ink);
    border-color: var(--accent);
  }

  .bg3d-seg {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    padding: 3px;
    border-radius: 10px;
    gap: 3px;
  }

  .bg3d-seg-btn {
    padding: 5px 4px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 500;
    color: var(--muted);
    text-align: center;
    transition: background 0.14s ease, color 0.14s ease;
  }

  .bg3d-seg-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }

  .bg3d-off-box {
    padding: 8px 10px;
    border-radius: 10px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }

  .bg3d-off-note {
    margin: 0;
    font-size: 11px;
    line-height: 1.45;
    color: var(--muted);
  }

  .bg3d-enable-btn {
    align-self: flex-start;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 11px;
    font-weight: 600;
  }

  .bg3d-shape-row {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 5px;
  }

  .bg3d-chip {
    padding: 5px 8px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--muted);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
    transition: border-color 0.12s ease, color 0.12s ease, background 0.12s ease;
  }

  .bg3d-chip:hover {
    color: var(--ink);
    border-color: var(--accent);
  }

  .bg3d-chip.active {
    color: var(--brand-ink);
    background: var(--brand);
    border-color: var(--brand);
    font-weight: 600;
  }

  .bg3d-check-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: var(--muted);
    font-size: 11.5px;
  }

  .bg3d-slider-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .bg3d-slider-lbl {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--muted);
  }

  .bg3d-slider-lbl strong {
    color: var(--ink);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }

  .bg3d-range {
    width: 100%;
  }

  .bg3d-force-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .bg3d-mini-lbl {
    font-size: 11.5px;
    color: var(--muted);
  }

  .bg3d-force-btns {
    display: inline-flex;
    gap: 4px;
  }
</style>

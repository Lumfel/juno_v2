<script module lang="ts">
  export interface ColorPalettePreset {
    id: string;
    name: string;
    colors: string[];
  }

  export const CURATED_COLOR_PALETTES: ColorPalettePreset[] = [
    {
      id: 'classic_office',
      name: 'Classic Office',
      colors: ['#1F4E79', '#2E75B6', '#C55A11', '#548235', '#404040', '#F2F2F2']
    },
    {
      id: 'midnight_navy',
      name: 'Midnight Navy',
      colors: ['#0A1329', '#1D3557', '#457B9D', '#A8DADC', '#E63946', '#F1FAEE']
    },
    {
      id: 'editorial_warm',
      name: 'Editorial Warm',
      colors: ['#292524', '#78350F', '#C2410C', '#D97706', '#F3EBDC', '#FAF6EE']
    },
    {
      id: 'forest_sage',
      name: 'Forest Sage',
      colors: ['#06281E', '#14532D', '#15803D', '#65A30D', '#D9F99D', '#F0FDF4']
    },
    {
      id: 'monochrome_slate',
      name: 'Monochrome Slate',
      colors: ['#09090B', '#27272A', '#52525B', '#A1A1AA', '#E4E4E7', '#FFFFFF']
    },
    {
      id: 'vibrant_accent',
      name: 'Vibrant Accent',
      colors: ['#4F46E5', '#0EA5E9', '#10B981', '#F59E0B', '#EC4899', '#EF4444']
    }
  ];

  const RECENT_STORAGE_KEY = 'juno_recent_palette_colors_v1';

  function loadRecentColors(): string[] {
    if (typeof localStorage === 'undefined') return [];
    try {
      const parsed = JSON.parse(localStorage.getItem(RECENT_STORAGE_KEY) || '[]');
      if (Array.isArray(parsed)) {
        return parsed.filter((c): c is string => typeof c === 'string' && /^#[0-9A-Fa-f]{6}$/.test(c)).slice(0, 8);
      }
    } catch {
      // ignore storage failures
    }
    return [];
  }

  function pushRecentColor(hex: string): string[] {
    const norm = hex.trim().toUpperCase();
    if (!/^#[0-9A-F]{6}$/.test(norm)) return loadRecentColors();
    const next = [norm, ...loadRecentColors().filter((c) => c.toUpperCase() !== norm)].slice(0, 8);
    try {
      localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
    return next;
  }
</script>

<script lang="ts">
  import { portal } from '../../lib/portal';
  import { sanitizeCssColor } from '../../lib/sanitizeHtml';

  interface Props {
    value: string;
    label?: string;
    title?: string;
    variant?: 'text' | 'highlight' | 'swatch';
    allowClear?: boolean;
    onChange: (hex: string) => void;
    onClear?: () => void;
  }

  let {
    value,
    label = '',
    title = 'Choose color',
    variant = 'swatch',
    allowClear = false,
    onChange,
    onClear
  }: Props = $props();

  let open = $state(false);
  let btnEl = $state<HTMLButtonElement | null>(null);
  let popX = $state(16);
  let popY = $state(60);
  let hexDraft = $state('#1F4E79');
  let recentColors = $state<string[]>(loadRecentColors());

  $effect(() => {
    if (/^#[0-9A-Fa-f]{6}$/.test(value || '')) {
      hexDraft = value.toUpperCase();
    }
  });

  function toggleOpen() {
    if (open) {
      open = false;
      return;
    }
    recentColors = loadRecentColors();
    if (btnEl) {
      const r = btnEl.getBoundingClientRect();
      const popW = 248;
      const popH = 310;
      popX = Math.max(8, Math.min(window.innerWidth - popW - 8, r.left));
      popY = r.bottom + 6 + popH > window.innerHeight ? Math.max(8, r.top - popH - 6) : r.bottom + 6;
    }
    open = true;
  }

  function pickColor(hex: string, closeAfter = true) {
    const norm = hex.trim();
    if (!/^#[0-9A-Fa-f]{6}$/.test(norm)) return;
    hexDraft = norm.toUpperCase();
    recentColors = pushRecentColor(norm);
    onChange(norm);
    if (closeAfter) open = false;
  }

  function handleHexSubmit() {
    const clean = hexDraft.trim().startsWith('#') ? hexDraft.trim() : `#${hexDraft.trim()}`;
    if (/^#[0-9A-Fa-f]{6}$/.test(clean)) {
      pickColor(clean, true);
    }
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (open && e.key === 'Escape') open = false;
  }
</script>

<svelte:window onkeydown={handleWindowKeydown} />

<button
  bind:this={btnEl}
  type="button"
  class="cp-trigger inner-fill"
  class:open
  onclick={toggleOpen}
  {title}
  aria-label={title}
  aria-expanded={open}
>
  {#if variant === 'text'}
    <span class="cp-glyph" style="border-bottom: 2.5px solid {sanitizeCssColor(value, '#111827')};">A</span>
  {:else if variant === 'highlight'}
    <span class="cp-hi" style="background:{sanitizeCssColor(value, '#FEF08A')};">ab</span>
  {:else}
    <span class="cp-dot" style="background:{sanitizeCssColor(value, 'transparent')};"></span>
    {#if label}
      <span class="cp-lbl">{label}</span>
    {/if}
  {/if}
  <span class="cp-caret">▾</span>
</button>

{#if open}
  <div use:portal class="cp-portal-root">
    <div class="cp-backdrop" role="presentation" onclick={() => (open = false)}></div>
    <div
      class="cp-popover aerogel-rain"
      role="dialog"
      aria-label={title}
      style="left:{popX}px; top:{popY}px;"
    >
    <div class="cp-palettes">
      {#each CURATED_COLOR_PALETTES as pal (pal.id)}
        <div class="cp-pal-row">
          <span class="cp-pal-name">{pal.name}</span>
          <div class="cp-swatches">
            {#each pal.colors as hex}
              <button
                type="button"
                class="cp-sw"
                class:selected={value?.toUpperCase() === hex.toUpperCase()}
                style="background:{sanitizeCssColor(hex, 'transparent')};"
                title="{pal.name}: {hex}"
                aria-label="{pal.name} {hex}"
                onclick={() => pickColor(hex, true)}
              ></button>
            {/each}
          </div>
        </div>
      {/each}
    </div>

    {#if recentColors.length > 0}
      <div class="cp-sec hairline-t">
        <span class="cp-pal-name">Recent</span>
        <div class="cp-swatches">
          {#each recentColors as hex}
            <button
              type="button"
              class="cp-sw"
              class:selected={value?.toUpperCase() === hex.toUpperCase()}
              style="background:{sanitizeCssColor(hex, 'transparent')};"
              title="Recent: {hex}"
              aria-label="Recent color {hex}"
              onclick={() => pickColor(hex, true)}
            ></button>
          {/each}
        </div>
      </div>
    {/if}

    <div class="cp-custom hairline-t">
      <label class="cp-native inner-fill" title="Custom color wheel">
        <span class="cp-native-dot" style="background:{sanitizeCssColor(value, '#1F4E79')};"></span>
        <input
          type="color"
          value={/^#[0-9A-Fa-f]{6}$/.test(value || '') ? value : '#1F4E79'}
          oninput={(e) => pickColor((e.currentTarget as HTMLInputElement).value, false)}
        />
      </label>
      <input
        type="text"
        class="cp-hex inner-fill"
        bind:value={hexDraft}
        maxlength="7"
        placeholder="#RRGGBB"
        aria-label="Custom hex color"
        onkeydown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            handleHexSubmit();
          }
        }}
        onblur={handleHexSubmit}
      />
      {#if allowClear && onClear}
        <button
          type="button"
          class="cp-clear inner-fill"
          onclick={() => {
            onClear();
            open = false;
          }}
          title="Clear color"
        >Clear</button>
      {/if}
    </div>
    </div>
  </div>
{/if}

<style>
  .cp-trigger {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 6px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    flex-shrink: 0;
  }
  .cp-trigger.open {
    border-color: var(--accent);
  }
  .cp-glyph {
    font-weight: 700;
    line-height: 1.1;
    padding: 0 2px;
  }
  .cp-hi {
    color: #111827;
    font-weight: 600;
    padding: 0 3px;
    border-radius: 3px;
    line-height: 1.25;
  }
  .cp-dot {
    width: 13px;
    height: 13px;
    border-radius: 3px;
    border: 1px solid rgba(var(--ink-rgb, 148, 163, 184), 0.45);
    display: inline-block;
  }
  .cp-lbl {
    font-size: 11px;
    color: var(--ink);
  }
  .cp-caret {
    font-size: 9px;
    color: var(--muted);
  }
  .cp-portal-root {
    position: fixed;
    inset: 0;
    z-index: 9500;
    pointer-events: none;
  }
  .cp-backdrop {
    position: fixed;
    inset: 0;
    z-index: 9501;
    pointer-events: auto;
  }
  .cp-popover {
    position: fixed;
    z-index: 9502;
    pointer-events: auto;
    width: 248px;
    border-radius: 12px;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.42);
    border: 1px solid rgba(var(--accent-rgb), 0.34);
  }
  .cp-palettes {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .cp-pal-row,
  .cp-sec {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .cp-sec {
    padding-top: 6px;
  }
  .cp-pal-name {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.03em;
    color: var(--muted);
  }
  .cp-swatches {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .cp-sw {
    width: 24px;
    height: 19px;
    border-radius: 5px;
    border: 1px solid rgba(128, 128, 128, 0.45);
    cursor: pointer;
    transition: transform 0.1s ease, outline 0.1s ease;
  }
  .cp-sw:hover {
    transform: scale(1.12);
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .cp-sw.selected {
    outline: 2px solid var(--brand);
    outline-offset: 1px;
  }
  .cp-custom {
    padding-top: 7px;
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .cp-native {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 26px;
    border-radius: 6px;
    cursor: pointer;
    flex-shrink: 0;
  }
  .cp-native-dot {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid rgba(128, 128, 128, 0.5);
  }
  .cp-native input[type='color'] {
    position: absolute;
    inset: 0;
    opacity: 0;
    cursor: pointer;
  }
  .cp-hex {
    flex: 1;
    min-width: 0;
    padding: 4px 7px;
    border-radius: 6px;
    font-size: 11px;
    font-family: ui-monospace, 'Cascadia Mono', monospace;
    color: var(--ink);
  }
  .cp-clear {
    padding: 4px 7px;
    border-radius: 6px;
    font-size: 10.5px;
    color: var(--muted);
  }
  .cp-clear:hover {
    color: var(--ink);
  }
</style>

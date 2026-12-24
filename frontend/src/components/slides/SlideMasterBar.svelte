<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import type { SlideMasterConfig } from '../../lib/bridge';

  interface Props {
    master: SlideMasterConfig;
    hideMasterOnActiveSlide: boolean;
    onChangeMaster: (patch: Partial<SlideMasterConfig>) => void;
    onToggleHideOnSlide: (hide: boolean) => void;
    onUploadLogo: () => void;
    onPickGalleryLogo: () => void;
    onClearLogo: () => void;
    onApplyFontsToAll: () => void;
    onOpenHeaderFooter: () => void;
    onResetSlide: () => void;
    onClose: () => void;
  }

  let {
    master,
    hideMasterOnActiveSlide,
    onChangeMaster,
    onToggleHideOnSlide,
    onUploadLogo,
    onPickGalleryLogo,
    onClearLogo,
    onApplyFontsToAll,
    onOpenHeaderFooter,
    onResetSlide,
    onClose
  }: Props = $props();
</script>

<div class="sm-bar aerogel-rain hairline-b no-print" role="toolbar" aria-label="Slide Master tools">
  <div class="sm-top hairline-b">
    <span class="sm-badge">Slide Master</span>
    <span class="sm-sub">Persistent corner logo, accent bar, master typography &amp; header/footer placement across all slides</span>
    <label class="sm-chk" title="Hide master logo and accent bar on the current slide only">
      <input
        type="checkbox"
        checked={hideMasterOnActiveSlide}
        onchange={(e) => onToggleHideOnSlide((e.currentTarget as HTMLInputElement).checked)}
      />
      <span>Hide Master Graphics on Slide</span>
    </label>
    <button type="button" class="sm-btn inner-fill" onclick={onResetSlide} title="Restore master fonts, colors, and header/footer on active slide">
      ↺ Reset Slide
    </button>
    <button type="button" class="sm-close" onclick={onClose} title="Close Slide Master view (Esc)">
      ✕ Close Master View
    </button>
  </div>

  <div class="sm-band">
    <!-- Corner Logo -->
    <div class="sm-grp">
      <span class="sm-lbl">Logo</span>
      <button type="button" class="sm-btn inner-fill" onclick={onUploadLogo} title="Upload local corner logo">🖼 Upload</button>
      <button type="button" class="sm-btn inner-fill" onclick={onPickGalleryLogo} title="Pick corner logo from Juno Gallery">Juno Gallery</button>
      {#if master.logo_url}
        <select
          class="sm-sel inner-fill"
          aria-label="Master logo corner"
          value={master.logo_position}
          onchange={(e) =>
            onChangeMaster({
              logo_position: (e.currentTarget as HTMLSelectElement).value as SlideMasterConfig['logo_position']
            })}
        >
          <option value="top_left">Top Left</option>
          <option value="top_right">Top Right</option>
          <option value="bottom_left">Bottom Left</option>
          <option value="bottom_right">Bottom Right</option>
        </select>
        <label class="sm-range-lbl" title="Logo height ({master.logo_height_px}px)">
          <span>{master.logo_height_px}px</span>
          <input
            type="range"
            min="18"
            max="64"
            step="2"
            value={master.logo_height_px}
            oninput={(e) => onChangeMaster({ logo_height_px: Number((e.currentTarget as HTMLInputElement).value) || 30 })}
          />
        </label>
        <button type="button" class="sm-btn ic inner-fill del" onclick={onClearLogo} title="Remove master logo" aria-label="Remove logo">×</button>
      {/if}
    </div>

    <span class="sm-div"></span>

    <!-- Accent Bar -->
    <div class="sm-grp">
      <span class="sm-lbl">Bar</span>
      <select
        class="sm-sel inner-fill"
        aria-label="Accent bar position"
        value={master.accent_bar_position}
        onchange={(e) =>
          onChangeMaster({
            accent_bar_position: (e.currentTarget as HTMLSelectElement).value as SlideMasterConfig['accent_bar_position']
          })}
      >
        <option value="none">None</option>
        <option value="top">Top Edge</option>
        <option value="bottom">Bottom Edge</option>
        <option value="left">Left Edge</option>
      </select>
      {#if master.accent_bar_position !== 'none'}
        <ColorPalettePicker
          value={master.accent_bar_color || '#38bdf8'}
          variant="swatch"
          title="Accent bar color"
          allowClear={true}
          onChange={(hex) => onChangeMaster({ accent_bar_color: hex })}
          onClear={() => onChangeMaster({ accent_bar_color: '' })}
        />
        <label class="sm-range-lbl" title="Accent bar thickness ({master.accent_bar_thickness_px}px)">
          <span>{master.accent_bar_thickness_px}px</span>
          <input
            type="range"
            min="2"
            max="16"
            step="1"
            value={master.accent_bar_thickness_px}
            oninput={(e) => onChangeMaster({ accent_bar_thickness_px: Number((e.currentTarget as HTMLInputElement).value) || 6 })}
          />
        </label>
      {/if}
    </div>

    <span class="sm-div"></span>

    <!-- Master Typography -->
    <div class="sm-grp">
      <span class="sm-lbl">Title</span>
      <FontFamilyPicker
        compact={true}
        value={master.title_font_family || 'Georgia'}
        title="Master default title font"
        onChange={(fam) => onChangeMaster({ title_font_family: fam })}
      />
      <ColorPalettePicker
        value={master.title_color || '#f1f5f9'}
        variant="text"
        title="Master default title color"
        allowClear={true}
        onChange={(hex) => onChangeMaster({ title_color: hex })}
        onClear={() => onChangeMaster({ title_color: '' })}
      />
      <span class="sm-lbl">Body</span>
      <FontFamilyPicker
        compact={true}
        value={master.body_font_family || 'Segoe UI'}
        title="Master default body font"
        onChange={(fam) => onChangeMaster({ body_font_family: fam })}
      />
      <ColorPalettePicker
        value={master.body_color || '#e2e8f0'}
        variant="text"
        title="Master default body color"
        allowClear={true}
        onChange={(hex) => onChangeMaster({ body_color: hex })}
        onClear={() => onChangeMaster({ body_color: '' })}
      />
      <button type="button" class="sm-btn inner-fill" onclick={onApplyFontsToAll} title="Push master title/body fonts & colors to every slide">
        Apply to All
      </button>
    </div>

    <span class="sm-div"></span>

    <!-- Header / Footer Vertical Placement -->
    <div class="sm-grp">
      <label class="sm-range-lbl" title="Header vertical position ({master.header_y_pct}%)">
        <span>Hdr Y</span>
        <input
          type="range"
          min="1.5"
          max="10"
          step="0.5"
          value={master.header_y_pct}
          oninput={(e) => onChangeMaster({ header_y_pct: Number((e.currentTarget as HTMLInputElement).value) || 2.5 })}
        />
      </label>
      <label class="sm-range-lbl" title="Footer vertical position ({master.footer_y_pct}%)">
        <span>Ftr Y</span>
        <input
          type="range"
          min="88"
          max="96"
          step="0.5"
          value={master.footer_y_pct}
          oninput={(e) => onChangeMaster({ footer_y_pct: Number((e.currentTarget as HTMLInputElement).value) || 92.5 })}
        />
      </label>
      <button type="button" class="sm-btn inner-fill" onclick={onOpenHeaderFooter} title="Open Header & Footer settings">
        Header &amp; Footer…
      </button>
    </div>
  </div>
</div>

<style>
  .sm-bar {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    border-top: 2px solid #8b5cf6;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
  }
  .sm-top {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 12px;
    overflow-x: auto;
  }
  .sm-badge {
    padding: 2px 9px;
    border-radius: 6px;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    background: #7c3aed;
    color: #ffffff;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sm-sub {
    font-size: 11px;
    color: var(--muted);
    margin-right: auto;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sm-close {
    padding: 3px 11px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 700;
    background: #dc2626;
    color: #ffffff;
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sm-close:hover {
    background: #b91c1c;
  }
  .sm-band {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 12px;
    overflow-x: auto;
    min-height: 38px;
  }
  .sm-grp {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }
  .sm-lbl {
    font-size: 10.5px;
    font-weight: 600;
    color: var(--muted);
    white-space: nowrap;
  }
  .sm-div {
    width: 1px;
    height: 20px;
    background: rgba(var(--accent-rgb), 0.22);
    flex-shrink: 0;
  }
  .sm-btn {
    padding: 3px 8px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sm-btn.ic {
    min-width: 24px;
    text-align: center;
  }
  .sm-btn.del {
    color: #ef4444;
  }
  .sm-sel {
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    flex-shrink: 0;
  }
  .sm-chk {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .sm-range-lbl {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sm-range-lbl input {
    width: 58px;
    accent-color: #8b5cf6;
  }
</style>

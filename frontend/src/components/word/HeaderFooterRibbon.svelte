<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import type { DocHeaderFooter, DocPageNumAlign, DocPageNumFormat, DocPageNumPos } from '../../lib/bridge';

  export type HfFieldToken =
    | '{page}'
    | '{pages}'
    | '{date}'
    | '{time}'
    | '{title}'
    | '{author}'
    | '{wordcount}'
    | '{chapter}'
    | '{heading}';

  export type HfVisualTemplate = 'letterhead' | 'academic' | 'executive' | 'minimal' | 'clear';

  interface Props {
    activeZone: 'header' | 'footer';
    activeVariantLabel: string;
    sectionNumber?: number;
    totalSections?: number;
    linkToPrevious?: boolean;
    sectionPageNumFormat?: DocPageNumFormat;
    sectionPageNumStart?: number | null;
    config: DocHeaderFooter;
    onChange: (patch: Partial<DocHeaderFooter>) => void;
    onSwitchZone: (zone: 'header' | 'footer') => void;
    onToggleLinkToPrevious?: () => void;
    onSectionNumberingChange?: (fmt: DocPageNumFormat, start: number | null) => void;
    onExecInline: (cmd: 'bold' | 'italic' | 'underline' | 'foreColor' | 'fontName' | 'fontSizePt', value?: string) => void;
    onInsertField: (token: HfFieldToken) => void;
    onApplyTemplate: (tpl: HfVisualTemplate) => void;
    onUploadLogo: () => void;
    onPickGalleryLogo: () => void;
    onClearLogo: () => void;
    onClose: () => void;
  }

  let {
    activeZone,
    activeVariantLabel,
    sectionNumber = 1,
    totalSections = 1,
    linkToPrevious = true,
    sectionPageNumFormat,
    sectionPageNumStart = null,
    config,
    onChange,
    onSwitchZone,
    onToggleLinkToPrevious,
    onSectionNumberingChange,
    onExecInline,
    onInsertField,
    onApplyTemplate,
    onUploadLogo,
    onPickGalleryLogo,
    onClearLogo,
    onClose
  }: Props = $props();

  const effPnFormat = $derived<DocPageNumFormat>(sectionPageNumFormat ?? config.page_num_format);
  const isRestartingNum = $derived(sectionNumber > 1 ? sectionPageNumStart !== null : true);
  const effPnStart = $derived(
    sectionNumber > 1 ? (sectionPageNumStart ?? 1) : (sectionPageNumStart ?? config.page_num_start ?? 1)
  );

  const activeLogoUrl = $derived(activeZone === 'header' ? config.header_logo_url : config.footer_logo_url);
  const activeLogoHeight = $derived(
    activeZone === 'header' ? config.header_logo_height_px || 32 : config.footer_logo_height_px || 24
  );
  const activeLogoAlign = $derived(
    activeZone === 'header' ? config.header_logo_align || 'left' : config.footer_logo_align || 'left'
  );
  const activeLogoOpacity = $derived(
    activeZone === 'header' ? (config.header_logo_opacity ?? 1) : (config.footer_logo_opacity ?? 1)
  );
  const activeLogoWashout = $derived(
    activeZone === 'header' ? Boolean(config.header_logo_washout) : Boolean(config.footer_logo_washout)
  );
  const activeLogoBehind = $derived(
    activeZone === 'header' ? Boolean(config.header_logo_behind) : Boolean(config.footer_logo_behind)
  );
  const activeBgTint = $derived(activeZone === 'header' ? config.header_bg_tint || '' : config.footer_bg_tint || '');

  const FIELD_CHIPS: Array<{ token: HfFieldToken; label: string; tip: string }> = [
    { token: '{page}', label: '+ Page', tip: 'Insert current page number (OOXML PAGE)' },
    { token: '{pages}', label: '+ Pages', tip: 'Insert total page count (OOXML NUMPAGES)' },
    { token: '{chapter}', label: '+ Chapter', tip: 'Dynamic STYLEREF: active H1 heading for this page' },
    { token: '{heading}', label: '+ Heading', tip: 'Dynamic STYLEREF: active H2 heading (fallback H1)' },
    { token: '{date}', label: '+ Date', tip: 'Insert current localized date' },
    { token: '{time}', label: '+ Time', tip: 'Insert current time' },
    { token: '{title}', label: '+ Title', tip: 'Insert document title' },
    { token: '{author}', label: '+ Author', tip: 'Insert document author' },
    { token: '{wordcount}', label: '+ Words', tip: 'Insert live document word count (OOXML NUMWORDS)' }
  ];
</script>

<div class="hf-ribbon aerogel-rain hairline-b no-print" role="toolbar" aria-label="Header and Footer tools">
  <!-- Top Strip: Contextual Badge + Visual 1-Click Templates + Close -->
  <div class="hf-top-strip hairline-b">
    <span class="hf-ctx-badge">Header &amp; Footer</span>
    <span class="hf-active-pill">{activeVariantLabel}</span>
    {#if totalSections > 1}
      <span
        class="hf-sec-status"
        class:is-linked={sectionNumber > 1 && linkToPrevious}
        class:is-indep={sectionNumber > 1 && !linkToPrevious}
      >
        {#if sectionNumber === 1}
          Section 1 of {totalSections}
        {:else if linkToPrevious}
          Section {sectionNumber} · Same as Previous
        {:else}
          Section {sectionNumber} · Independent
        {/if}
      </span>
    {/if}

    <div class="hf-tpl-bar" role="group" aria-label="Header and Footer visual templates">
      <button
        type="button"
        class="hf-tpl-chip inner-fill"
        onclick={() => onApplyTemplate('letterhead')}
        title="Classic Letterhead: Logo slot + 2-line bold title/subtitle + divider rule"
      >
        Classic Letterhead
      </button>
      <button
        type="button"
        class="hf-tpl-chip inner-fill"
        onclick={() => onApplyTemplate('academic')}
        title={'Academic / Thesis: Running {chapter} on left + right-aligned {page}'}
      >
        Academic / Thesis
      </button>
      <button
        type="button"
        class="hf-tpl-chip inner-fill"
        onclick={() => onApplyTemplate('executive')}
        title={'Executive Band: Subtle tinted bar + {title} + Page X of Y'}
      >
        Executive Band
      </button>
      <button
        type="button"
        class="hf-tpl-chip inner-fill"
        onclick={() => onApplyTemplate('minimal')}
        title="Minimal: Clean running title & subtle page number"
      >
        Minimal
      </button>
      <button
        type="button"
        class="hf-tpl-chip inner-fill del"
        onclick={() => onApplyTemplate('clear')}
        title="Clear active {activeZone}"
      >
        Clear
      </button>
    </div>

    <span class="hf-hint">Drag dashed line to adjust margin · Esc to exit</span>
    <button
      type="button"
      class="hf-close-btn"
      onclick={onClose}
      title="Close Header and Footer (Esc)"
    >
      ✕ Close
    </button>
  </div>

  <!-- Row 1: Rich Inline Formatting, Logo/Image Controls, Tint/Rule & Navigation -->
  <div class="hf-band hairline-b">
    <!-- Rich Typography (per-selection or band) -->
    <div class="hf-grp">
      <FontFamilyPicker
        compact={true}
        value={config.font_family || 'Segoe UI'}
        title="Header/Footer font family (applies to selection or band)"
        onChange={(fam) => {
          onExecInline('fontName', fam);
          onChange({ font_family: fam });
        }}
      />
      <select
        class="hf-sel inner-fill"
        aria-label="Header and footer font size"
        title="Font size (applies to selection or band)"
        value={String(config.font_size_pt)}
        onchange={(e) => {
          const pt = Number((e.currentTarget as HTMLSelectElement).value) || 10;
          onExecInline('fontSizePt', String(pt));
          onChange({ font_size_pt: pt });
        }}
      >
        <option value="8">8pt</option>
        <option value="9">9pt</option>
        <option value="10">10pt</option>
        <option value="11">11pt</option>
        <option value="12">12pt</option>
        <option value="14">14pt</option>
        <option value="16">16pt</option>
      </select>
      <button
        type="button"
        class="hf-btn ic inner-fill"
        class:active={config.bold}
        onmousedown={(e) => e.preventDefault()}
        onclick={() => onExecInline('bold')}
        title="Bold selected text (or toggle band bold)"
        aria-label="Bold"
      ><strong>B</strong></button>
      <button
        type="button"
        class="hf-btn ic inner-fill"
        class:active={config.italic}
        onmousedown={(e) => e.preventDefault()}
        onclick={() => onExecInline('italic')}
        title="Italic selected text (or toggle band italic)"
        aria-label="Italic"
      ><em>I</em></button>
      <button
        type="button"
        class="hf-btn ic inner-fill"
        onmousedown={(e) => e.preventDefault()}
        onclick={() => onExecInline('underline')}
        title="Underline selected text"
        aria-label="Underline"
      ><u>U</u></button>
      <ColorPalettePicker
        value={config.text_color || '#334155'}
        variant="text"
        title="Header/Footer text color (selection or band)"
        allowClear={true}
        onChange={(hex) => onExecInline('foreColor', hex)}
        onClear={() => onChange({ text_color: '' })}
      />
      <ColorPalettePicker
        value={activeBgTint || '#f1f5f9'}
        variant="swatch"
        label="Tint"
        title="Subtle background band tint for {activeZone}"
        allowClear={true}
        onChange={(hex) =>
          activeZone === 'header' ? onChange({ header_bg_tint: hex }) : onChange({ footer_bg_tint: hex })}
        onClear={() =>
          activeZone === 'header' ? onChange({ header_bg_tint: '' }) : onChange({ footer_bg_tint: '' })}
      />
      <button
        type="button"
        class="hf-btn inner-fill"
        class:active={activeZone === 'header' ? config.header_border : config.footer_border}
        onclick={() =>
          activeZone === 'header'
            ? onChange({ header_border: !config.header_border })
            : onChange({ footer_border: !config.footer_border })}
        title="Toggle subtle divider rule on {activeZone}"
      >
        ― Rule
      </button>
    </div>

    <span class="hf-div"></span>

    <!-- Inline Logo / Image Insert + Height Slider + Alignment -->
    <div class="hf-grp">
      <button
        type="button"
        class="hf-btn inner-fill"
        onclick={onUploadLogo}
        title="Upload local logo/image into {activeZone}"
      >
        🖼 Logo
      </button>
      <button
        type="button"
        class="hf-btn inner-fill"
        onclick={onPickGalleryLogo}
        title="Pick logo/image from Juno Gallery"
      >
        Juno Gallery
      </button>
      {#if activeLogoUrl}
        <label class="hf-num-lbl" title="Logo height ({activeLogoHeight}px)">
          <span>{activeLogoHeight}px</span>
          <input
            type="range"
            min="18"
            max="72"
            step="2"
            class="hf-range"
            value={activeLogoHeight}
            oninput={(e) => {
              const h = Math.max(18, Math.min(72, Number((e.currentTarget as HTMLInputElement).value) || 32));
              if (activeZone === 'header') onChange({ header_logo_height_px: h });
              else onChange({ footer_logo_height_px: h });
            }}
          />
        </label>
        <div class="hf-seg" role="group" aria-label="Logo alignment">
          {#each (['left', 'center', 'right'] as const) as al (al)}
            <button
              type="button"
              class="hf-seg-btn"
              class:active={activeLogoAlign === al}
              onclick={() =>
                activeZone === 'header' ? onChange({ header_logo_align: al }) : onChange({ footer_logo_align: al })}
              title="Align logo {al}"
            >
              {al[0].toUpperCase()}
            </button>
          {/each}
        </div>
        <label class="hf-num-lbl" title="Logo opacity ({Math.round(activeLogoOpacity * 100)}%)">
          <span>{Math.round(activeLogoOpacity * 100)}%</span>
          <input
            type="range"
            min="0.15"
            max="1"
            step="0.05"
            class="hf-range"
            value={activeLogoOpacity}
            oninput={(e) => {
              const op = Math.max(0.15, Math.min(1, Number((e.currentTarget as HTMLInputElement).value) || 1));
              if (activeZone === 'header') onChange({ header_logo_opacity: op });
              else onChange({ footer_logo_opacity: op });
            }}
          />
        </label>
        <button
          type="button"
          class="hf-btn inner-fill"
          class:active={activeLogoWashout}
          onclick={() =>
            activeZone === 'header'
              ? onChange({ header_logo_washout: !activeLogoWashout })
              : onChange({ footer_logo_washout: !activeLogoWashout })}
          title="Washout letterhead effect"
        >
          Washout
        </button>
        <button
          type="button"
          class="hf-btn inner-fill"
          class:active={activeLogoBehind}
          onclick={() =>
            activeZone === 'header'
              ? onChange({ header_logo_behind: !activeLogoBehind })
              : onChange({ footer_logo_behind: !activeLogoBehind })}
          title={activeLogoBehind ? 'Behind text — click to place In Front of text' : 'In Front of text — click to place Behind text'}
        >
          {activeLogoBehind ? 'Behind' : 'In Front'}
        </button>
        <button
          type="button"
          class="hf-btn ic inner-fill del"
          onclick={onClearLogo}
          title="Remove {activeZone} logo"
          aria-label="Remove logo"
        >×</button>
      {/if}
    </div>

    <span class="hf-div"></span>

    <!-- Navigation -->
    <div class="hf-grp">
      <button
        type="button"
        class="hf-btn inner-fill"
        class:active={activeZone === 'header'}
        onclick={() => onSwitchZone('header')}
        title="Jump to Header"
      >
        ↑ Header
      </button>
      <button
        type="button"
        class="hf-btn inner-fill"
        class:active={activeZone === 'footer'}
        onclick={() => onSwitchZone('footer')}
        title="Jump to Footer"
      >
        ↓ Footer
      </button>
      {#if sectionNumber > 1 && onToggleLinkToPrevious}
        <button
          type="button"
          class="hf-btn inner-fill"
          class:active={linkToPrevious}
          onclick={onToggleLinkToPrevious}
          title={linkToPrevious ? 'Linked to previous section — click to customize independently' : 'Independent from previous section — click to re-link'}
        >
          🔗 Link to Previous
        </button>
      {/if}
    </div>
  </div>

  <!-- Row 2: Dynamic STYLEREF & Metadata Field Chips, Page Numbers, Options & Edge Position -->
  <div class="hf-band">
    <!-- Dynamic Field Chips -->
    <div class="hf-grp">
      {#each FIELD_CHIPS as chip (chip.token)}
        <button
          type="button"
          class="hf-chip inner-fill"
          onmousedown={(e) => e.preventDefault()}
          onclick={() => onInsertField(chip.token)}
          title={chip.tip}
        >
          {chip.label}
        </button>
      {/each}
      <input
        type="text"
        class="hf-author-inp inner-fill"
        value={config.author || ''}
        placeholder="Author…"
        title="Document author name for { '{author}' } field"
        aria-label="Author name"
        oninput={(e) => onChange({ author: (e.currentTarget as HTMLInputElement).value })}
      />
    </div>

    <span class="hf-div"></span>

    <!-- Page Numbers -->
    <div class="hf-grp">
      <button
        type="button"
        class="hf-btn inner-fill"
        class:active={config.show_page_numbers}
        onclick={() => onChange({ show_page_numbers: !config.show_page_numbers })}
        title="Toggle automatic Page Numbers"
      >
        # Page No.
      </button>
      {#if config.show_page_numbers}
        <select
          class="hf-sel inner-fill"
          aria-label="Page number position"
          title="Page number position"
          value={config.page_num_position}
          onchange={(e) => onChange({ page_num_position: (e.currentTarget as HTMLSelectElement).value as DocPageNumPos })}
        >
          <option value="footer">Bottom</option>
          <option value="header">Top</option>
        </select>
        <select
          class="hf-sel inner-fill"
          aria-label="Page number alignment"
          title="Page number alignment"
          value={config.page_num_align}
          onchange={(e) => onChange({ page_num_align: (e.currentTarget as HTMLSelectElement).value as DocPageNumAlign })}
        >
          <option value="left">Left</option>
          <option value="center">Center</option>
          <option value="right">Right</option>
        </select>
        <select
          class="hf-sel inner-fill"
          aria-label="Page number format"
          title="Page number format for Section {sectionNumber}"
          value={effPnFormat}
          onchange={(e) => {
            const fmt = (e.currentTarget as HTMLSelectElement).value as DocPageNumFormat;
            if (onSectionNumberingChange) {
              onSectionNumberingChange(fmt, sectionNumber > 1 ? sectionPageNumStart : effPnStart);
            } else {
              onChange({ page_num_format: fmt });
            }
          }}
        >
          <option value="page_x_of_y">Page 1 of N</option>
          <option value="plain">1, 2, 3</option>
          <option value="roman_lower">i, ii, iii</option>
          <option value="roman_upper">I, II, III</option>
        </select>
        {#if sectionNumber > 1 && onSectionNumberingChange}
          <label class="hf-chk" title="Restart page numbering for Section {sectionNumber}">
            <input
              type="checkbox"
              checked={isRestartingNum}
              onchange={(e) => {
                const restart = (e.currentTarget as HTMLInputElement).checked;
                onSectionNumberingChange(effPnFormat, restart ? 1 : null);
              }}
            />
            <span>Restart #</span>
          </label>
        {/if}
        {#if isRestartingNum}
          <label class="hf-num-lbl" title="Starting page number for Section {sectionNumber}">
            <span>Start</span>
            <input
              type="number"
              min="0"
              max="999"
              class="hf-num inner-fill"
              value={effPnStart}
              oninput={(e) => {
                const n = Math.max(0, Math.min(999, Math.round(Number((e.currentTarget as HTMLInputElement).value) || 0)));
                if (onSectionNumberingChange) {
                  onSectionNumberingChange(effPnFormat, n);
                } else {
                  onChange({ page_num_start: n });
                }
              }}
            />
          </label>
        {/if}
      {/if}
    </div>

    <span class="hf-div"></span>

    <!-- MS Word Options & Edge Distances -->
    <div class="hf-grp">
      <label class="hf-chk" title="Use a separate or blank header/footer on Page 1">
        <input
          type="checkbox"
          checked={config.different_first_page}
          onchange={(e) => onChange({ different_first_page: (e.currentTarget as HTMLInputElement).checked })}
        />
        <span>First Page</span>
      </label>
      <label class="hf-chk" title="Use alternating headers and footers for odd vs. even pages">
        <input
          type="checkbox"
          checked={config.different_odd_even}
          onchange={(e) => onChange({ different_odd_even: (e.currentTarget as HTMLInputElement).checked })}
        />
        <span>Odd &amp; Even</span>
      </label>
      <label class="hf-num-lbl" title="Header distance from top of page (inches)">
        <span>Top&Prime;</span>
        <input
          type="number"
          step="0.05"
          min="0.15"
          max="1.8"
          class="hf-num inner-fill"
          value={config.header_from_top_in}
          oninput={(e) => {
            const v = Math.max(0.15, Math.min(1.8, Number((e.currentTarget as HTMLInputElement).value) || 0.35));
            onChange({ header_from_top_in: Math.round(v * 100) / 100 });
          }}
        />
      </label>
      <label class="hf-num-lbl" title="Footer distance from bottom of page (inches)">
        <span>Bot&Prime;</span>
        <input
          type="number"
          step="0.05"
          min="0.15"
          max="1.8"
          class="hf-num inner-fill"
          value={config.footer_from_bottom_in}
          oninput={(e) => {
            const v = Math.max(0.15, Math.min(1.8, Number((e.currentTarget as HTMLInputElement).value) || 0.35));
            onChange({ footer_from_bottom_in: Math.round(v * 100) / 100 });
          }}
        />
      </label>
    </div>
  </div>
</div>

<style>
  .hf-ribbon {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    border-top: 2px solid var(--brand);
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.95));
  }
  .hf-top-strip {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 8px;
    padding: 5px 12px;
    overflow: hidden;
  }
  .hf-ctx-badge {
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: 6px;
    background: var(--brand);
    color: var(--brand-ink);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-active-pill {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-sec-status {
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 700;
    background: rgba(var(--accent-rgb), 0.16);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-sec-status.is-linked {
    background: rgba(37, 99, 235, 0.16);
    color: #3b82f6;
    border-color: rgba(59, 130, 246, 0.36);
  }
  .hf-sec-status.is-indep {
    background: rgba(16, 185, 129, 0.16);
    color: #10b981;
    border-color: rgba(16, 185, 129, 0.36);
  }
  .hf-tpl-bar {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .hf-tpl-chip {
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .hf-tpl-chip:hover {
    border-color: var(--brand);
  }
  .hf-tpl-chip.del,
  .hf-btn.del {
    color: #ef4444;
  }
  .hf-hint {
    font-size: 10.5px;
    color: var(--muted);
    margin-left: auto;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .hf-close-btn {
    padding: 3px 11px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 700;
    background: #dc2626;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.18);
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-close-btn:hover {
    background: #b91c1c;
  }
  .hf-band {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 8px;
    padding: 5px 12px;
    overflow: hidden;
    min-height: 36px;
  }
  .hf-grp {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .hf-div {
    width: 1px;
    height: 20px;
    background: rgba(var(--accent-rgb), 0.22);
    flex-shrink: 0;
  }
  .hf-btn,
  .hf-chip {
    padding: 3px 8px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .hf-chip {
    font-size: 10.5px;
    padding: 2px 7px;
    border-radius: 999px;
  }
  .hf-chip:hover {
    border-color: var(--brand);
  }
  .hf-btn.ic {
    min-width: 26px;
    padding: 3px 6px;
    text-align: center;
  }
  .hf-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
    font-weight: 600;
  }
  .hf-sel {
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    flex-shrink: 0;
  }
  .hf-range {
    width: 66px;
    accent-color: var(--brand);
    cursor: pointer;
  }
  .hf-seg {
    display: inline-flex;
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    border-radius: 7px;
    overflow: hidden;
    flex-shrink: 0;
  }
  .hf-seg-btn {
    padding: 2px 6px;
    font-size: 10.5px;
    font-weight: 600;
    color: var(--ink);
    background: transparent;
    cursor: pointer;
  }
  .hf-seg-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .hf-author-inp {
    width: 96px;
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    flex-shrink: 0;
  }
  .hf-chk {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .hf-num-lbl {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-num {
    width: 52px;
    padding: 2px 5px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
  }
</style>

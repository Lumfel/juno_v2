<script lang="ts">
  import type { DocHeaderFooter, DocPageNumAlign, DocPageNumFormat, DocPageNumPos } from '../../lib/bridge';

  interface Props {
    activeZone: 'header' | 'footer';
    activeVariantLabel: string;
    config: DocHeaderFooter;
    onChange: (patch: Partial<DocHeaderFooter>) => void;
    onSwitchZone: (zone: 'header' | 'footer') => void;
    onInsertField: (token: '{page}' | '{pages}' | '{date}' | '{title}') => void;
    onApplyHeaderPreset: (preset: 'blank' | 'three_col' | 'running_rule' | 'title_date' | 'clear') => void;
    onApplyFooterPreset: (preset: 'blank' | 'three_col' | 'page_x_of_y' | 'confidential' | 'clear') => void;
    onClose: () => void;
  }

  let {
    activeZone,
    activeVariantLabel,
    config,
    onChange,
    onSwitchZone,
    onInsertField,
    onApplyHeaderPreset,
    onApplyFooterPreset,
    onClose
  }: Props = $props();

  function handleHeaderPresetSelect(e: Event) {
    const sel = e.currentTarget as HTMLSelectElement;
    const v = sel.value as 'blank' | 'three_col' | 'running_rule' | 'title_date' | 'clear' | '';
    if (v) {
      onApplyHeaderPreset(v);
      sel.value = '';
    }
  }

  function handleFooterPresetSelect(e: Event) {
    const sel = e.currentTarget as HTMLSelectElement;
    const v = sel.value as 'blank' | 'three_col' | 'page_x_of_y' | 'confidential' | 'clear' | '';
    if (v) {
      onApplyFooterPreset(v);
      sel.value = '';
    }
  }
</script>

<div class="hf-ribbon aerogel-rain hairline-b no-print" role="toolbar" aria-label="Header and Footer tools">
  <div class="hf-top-strip hairline-b">
    <span class="hf-ctx-badge">Header &amp; Footer</span>
    <span class="hf-active-pill">{activeVariantLabel}</span>
    <span class="hf-hint">Double-click document body or press Esc to return</span>
    <button
      type="button"
      class="hf-close-btn"
      onclick={onClose}
      title="Close Header and Footer (Esc)"
    >
      ✕ Close Header &amp; Footer
    </button>
  </div>

  <div class="hf-band">
    <!-- Presets -->
    <div class="hf-grp">
      <select
        class="hf-sel inner-fill"
        aria-label="Header presets"
        title="Apply built-in Header preset"
        onchange={handleHeaderPresetSelect}
      >
        <option value="">Header ▾</option>
        <option value="blank">Blank (Left)</option>
        <option value="three_col">Blank (Three Columns)</option>
        <option value="running_rule">Running Head + Rule</option>
        <option value="title_date">Title &amp; Date</option>
        <option value="clear">Remove Header</option>
      </select>

      <select
        class="hf-sel inner-fill"
        aria-label="Footer presets"
        title="Apply built-in Footer preset"
        onchange={handleFooterPresetSelect}
      >
        <option value="">Footer ▾</option>
        <option value="blank">Blank (Left)</option>
        <option value="three_col">Blank (Three Columns)</option>
        <option value="page_x_of_y">Page X of Y (Right)</option>
        <option value="confidential">Confidential + Page #</option>
        <option value="clear">Remove Footer</option>
      </select>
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
          title="Page number format"
          value={config.page_num_format}
          onchange={(e) => onChange({ page_num_format: (e.currentTarget as HTMLSelectElement).value as DocPageNumFormat })}
        >
          <option value="page_x_of_y">Page 1 of N</option>
          <option value="plain">1, 2, 3</option>
          <option value="roman_lower">i, ii, iii</option>
          <option value="roman_upper">I, II, III</option>
        </select>
        <label class="hf-num-lbl" title="Starting page number">
          <span>Start</span>
          <input
            type="number"
            min="0"
            max="999"
            class="hf-num inner-fill"
            value={config.page_num_start}
            oninput={(e) => {
              const n = Math.max(0, Math.min(999, Math.round(Number((e.currentTarget as HTMLInputElement).value) || 0)));
              onChange({ page_num_start: n });
            }}
          />
        </label>
      {/if}
    </div>

    <span class="hf-div"></span>

    <!-- Insert Quick Fields -->
    <div class="hf-grp">
      <button type="button" class="hf-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => onInsertField('{page}')} title="Insert current page number field">
        + Page #
      </button>
      <button type="button" class="hf-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => onInsertField('{pages}')} title="Insert total page count field">
        + Pages
      </button>
      <button type="button" class="hf-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => onInsertField('{date}')} title="Insert current date">
        + Date
      </button>
      <button type="button" class="hf-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => onInsertField('{title}')} title="Insert document title">
        + Title
      </button>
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
    </div>

    <span class="hf-div"></span>

    <!-- MS Word Options -->
    <div class="hf-grp">
      <label class="hf-chk" title="Use a separate or blank header/footer on Page 1">
        <input
          type="checkbox"
          checked={config.different_first_page}
          onchange={(e) => onChange({ different_first_page: (e.currentTarget as HTMLInputElement).checked })}
        />
        <span>Different First Page</span>
      </label>
      <label class="hf-chk" title="Use alternating headers and footers for odd vs. even pages">
        <input
          type="checkbox"
          checked={config.different_odd_even}
          onchange={(e) => onChange({ different_odd_even: (e.currentTarget as HTMLInputElement).checked })}
        />
        <span>Odd &amp; Even</span>
      </label>
    </div>

    <span class="hf-div"></span>

    <!-- Position & Styling -->
    <div class="hf-grp">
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
      <select
        class="hf-sel inner-fill"
        aria-label="Header and footer font size"
        title="Header and footer font size"
        value={String(config.font_size_pt)}
        onchange={(e) => onChange({ font_size_pt: Number((e.currentTarget as HTMLSelectElement).value) || 10 })}
      >
        <option value="8">8pt</option>
        <option value="9">9pt</option>
        <option value="10">10pt</option>
        <option value="11">11pt</option>
        <option value="12">12pt</option>
        <option value="14">14pt</option>
      </select>
      <button
        type="button"
        class="hf-btn ic inner-fill"
        class:active={config.bold}
        onclick={() => onChange({ bold: !config.bold })}
        title="Bold header/footer text"
        aria-label="Bold"
      ><strong>B</strong></button>
      <button
        type="button"
        class="hf-btn ic inner-fill"
        class:active={config.italic}
        onclick={() => onChange({ italic: !config.italic })}
        title="Italic header/footer text"
        aria-label="Italic"
      ><em>I</em></button>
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
  </div>
</div>

<style>
  .hf-ribbon {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    border-top: 2px solid var(--brand);
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.94));
  }
  .hf-top-strip {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 12px;
    flex-wrap: wrap;
  }
  .hf-ctx-badge {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 2px 9px;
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
  .hf-hint {
    font-size: 11px;
    color: var(--muted);
    margin-right: auto;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .hf-close-btn {
    padding: 4px 12px;
    border-radius: 8px;
    font-size: 11.5px;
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
    gap: 8px;
    padding: 6px 12px;
    overflow-x: auto;
    min-height: 40px;
  }
  .hf-grp {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }
  .hf-div {
    width: 1px;
    height: 22px;
    background: rgba(var(--accent-rgb), 0.22);
    flex-shrink: 0;
  }
  .hf-btn {
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .hf-btn.ic {
    min-width: 26px;
    padding: 4px 6px;
    text-align: center;
  }
  .hf-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
    font-weight: 600;
  }
  .hf-sel {
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    flex-shrink: 0;
  }
  .hf-chk {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 11.5px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
  }
  .hf-num-lbl {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .hf-num {
    width: 54px;
    padding: 3px 6px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
</style>

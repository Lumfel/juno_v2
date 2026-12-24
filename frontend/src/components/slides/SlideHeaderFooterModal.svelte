<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import { portal } from '../../lib/portal';
  import { defaultSlideHeaderFooter } from './slideMeta';
  import type { SlideHeaderFooterConfig, SlideHfZone, SlideNumFormat } from '../../lib/bridge';

  interface Props {
    open: boolean;
    config: SlideHeaderFooterConfig;
    hasSlideOverride: boolean;
    activeSlideNumber: number;
    onApplyToSlide: (cfg: SlideHeaderFooterConfig) => void;
    onApplyToAll: (cfg: SlideHeaderFooterConfig) => void;
    onClearSlideOverride: () => void;
    onClose: () => void;
  }

  let {
    open,
    config,
    hasSlideOverride,
    activeSlideNumber,
    onApplyToSlide,
    onApplyToAll,
    onClearSlideOverride,
    onClose
  }: Props = $props();

  let draft = $state<SlideHeaderFooterConfig>(defaultSlideHeaderFooter());
  let activeField = $state<SlideHfZone>('footer_left');

  $effect(() => {
    if (open) {
      draft = { ...config };
    }
  });

  const TOKENS: Array<{ token: string; label: string; tip: string }> = [
    { token: '{title}', label: '+ Title', tip: 'Presentation title' },
    { token: '{section}', label: '+ Section', tip: 'Active slide section name' },
    { token: '{date}', label: '+ Date', tip: 'Auto or fixed date' },
    { token: '{slide}', label: '+ Slide #', tip: 'Current slide number' },
    { token: '{slides}', label: '+ Total', tip: 'Total slide count' }
  ];

  const ZONE_OPTS: Array<{ id: SlideHfZone; label: string }> = [
    { id: 'footer_left', label: 'Footer Left' },
    { id: 'footer_center', label: 'Footer Center' },
    { id: 'footer_right', label: 'Footer Right' },
    { id: 'header_left', label: 'Header Left' },
    { id: 'header_center', label: 'Header Center' },
    { id: 'header_right', label: 'Header Right' }
  ];

  function insertToken(tok: string) {
    const cur = draft[activeField] || '';
    const next = cur && !cur.endsWith(' ') ? `${cur} ${tok}` : `${cur}${tok}`;
    draft = { ...draft, [activeField]: next };
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (open && e.key === 'Escape') {
      e.preventDefault();
      onClose();
    }
  }
</script>

<svelte:window onkeydown={handleWindowKeydown} />

{#if open}
  <div use:portal class="shf-portal">
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <div class="shf-backdrop" onclick={onClose}>
      <div
        class="shf-modal aerogel-rain"
        role="dialog"
        aria-modal="true"
        aria-label="Slide Header and Footer"
        tabindex="-1"
        onclick={(e) => e.stopPropagation()}
      >
        <div class="shf-head hairline-b">
          <div>
            <h3>Header &amp; Footer</h3>
            <p>Configure dynamic 3-zone Headers, Footers, Date &amp; Time, and Slide Numbers</p>
          </div>
          <button type="button" class="shf-x inner-fill" onclick={onClose} aria-label="Close">×</button>
        </div>

        <div class="shf-body">
          <!-- Dynamic Token Chips -->
          <div class="shf-token-row">
            <span class="shf-lbl-sm">Insert token into active box:</span>
            <div class="shf-chips">
              {#each TOKENS as t (t.token)}
                <button
                  type="button"
                  class="shf-chip inner-fill"
                  onmousedown={(e) => e.preventDefault()}
                  onclick={() => insertToken(t.token)}
                  title={t.tip}
                >
                  {t.label}
                </button>
              {/each}
            </div>
          </div>

          <!-- Header 3 Zones -->
          <div class="shf-sec">
            <div class="shf-sec-head">
              <strong>Header (Top Margin)</strong>
              <label class="shf-chk">
                <input
                  type="checkbox"
                  checked={draft.header_divider}
                  onchange={(e) => (draft = { ...draft, header_divider: (e.currentTarget as HTMLInputElement).checked })}
                />
                <span>Divider line</span>
              </label>
            </div>
            <div class="shf-3col">
              <input
                type="text"
                class="shf-inp inner-fill"
                placeholder="Header Left (e.g. {'{section}'})"
                value={draft.header_left}
                onfocus={() => (activeField = 'header_left')}
                oninput={(e) => (draft = { ...draft, header_left: (e.currentTarget as HTMLInputElement).value })}
              />
              <input
                type="text"
                class="shf-inp inner-fill center"
                placeholder="Header Center"
                value={draft.header_center}
                onfocus={() => (activeField = 'header_center')}
                oninput={(e) => (draft = { ...draft, header_center: (e.currentTarget as HTMLInputElement).value })}
              />
              <input
                type="text"
                class="shf-inp inner-fill right"
                placeholder="Header Right (e.g. {'{title}'})"
                value={draft.header_right}
                onfocus={() => (activeField = 'header_right')}
                oninput={(e) => (draft = { ...draft, header_right: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>
          </div>

          <!-- Footer 3 Zones -->
          <div class="shf-sec">
            <div class="shf-sec-head">
              <strong>Footer (Bottom Margin)</strong>
              <label class="shf-chk">
                <input
                  type="checkbox"
                  checked={draft.footer_divider}
                  onchange={(e) => (draft = { ...draft, footer_divider: (e.currentTarget as HTMLInputElement).checked })}
                />
                <span>Divider line</span>
              </label>
            </div>
            <div class="shf-3col">
              <input
                type="text"
                class="shf-inp inner-fill"
                placeholder="Footer Left (e.g. Confidential)"
                value={draft.footer_left}
                onfocus={() => (activeField = 'footer_left')}
                oninput={(e) => (draft = { ...draft, footer_left: (e.currentTarget as HTMLInputElement).value })}
              />
              <input
                type="text"
                class="shf-inp inner-fill center"
                placeholder="Footer Center"
                value={draft.footer_center}
                onfocus={() => (activeField = 'footer_center')}
                oninput={(e) => (draft = { ...draft, footer_center: (e.currentTarget as HTMLInputElement).value })}
              />
              <input
                type="text"
                class="shf-inp inner-fill right"
                placeholder="Footer Right"
                value={draft.footer_right}
                onfocus={() => (activeField = 'footer_right')}
                oninput={(e) => (draft = { ...draft, footer_right: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>
          </div>

          <!-- Date & Time + Slide Number Grid -->
          <div class="shf-2col">
            <div class="shf-box inner-fill">
              <label class="shf-chk strong">
                <input
                  type="checkbox"
                  checked={draft.show_date}
                  onchange={(e) => (draft = { ...draft, show_date: (e.currentTarget as HTMLInputElement).checked })}
                />
                <span>Date &amp; Time</span>
              </label>
              {#if draft.show_date}
                <div class="shf-inline">
                  <label class="shf-chk">
                    <input
                      type="radio"
                      name="shf_date_mode"
                      checked={draft.date_mode === 'auto'}
                      onchange={() => (draft = { ...draft, date_mode: 'auto' })}
                    />
                    <span>Auto-updating</span>
                  </label>
                  <label class="shf-chk">
                    <input
                      type="radio"
                      name="shf_date_mode"
                      checked={draft.date_mode === 'fixed'}
                      onchange={() => (draft = { ...draft, date_mode: 'fixed' })}
                    />
                    <span>Fixed</span>
                  </label>
                </div>
                {#if draft.date_mode === 'fixed'}
                  <input
                    type="text"
                    class="shf-inp inner-fill"
                    placeholder="e.g. Dec 24, 2026"
                    value={draft.fixed_date}
                    oninput={(e) => (draft = { ...draft, fixed_date: (e.currentTarget as HTMLInputElement).value })}
                  />
                {/if}
                <label class="shf-field-row">
                  <span>Zone</span>
                  <select
                    class="shf-sel inner-fill"
                    value={draft.date_zone}
                    onchange={(e) => (draft = { ...draft, date_zone: (e.currentTarget as HTMLSelectElement).value as SlideHfZone })}
                  >
                    {#each ZONE_OPTS as z (z.id)}
                      <option value={z.id}>{z.label}</option>
                    {/each}
                  </select>
                </label>
              {/if}
            </div>

            <div class="shf-box inner-fill">
              <label class="shf-chk strong">
                <input
                  type="checkbox"
                  checked={draft.show_slide_number}
                  onchange={(e) => (draft = { ...draft, show_slide_number: (e.currentTarget as HTMLInputElement).checked })}
                />
                <span>Slide Number</span>
              </label>
              {#if draft.show_slide_number}
                <label class="shf-field-row">
                  <span>Format</span>
                  <select
                    class="shf-sel inner-fill"
                    value={draft.slide_num_format}
                    onchange={(e) =>
                      (draft = { ...draft, slide_num_format: (e.currentTarget as HTMLSelectElement).value as SlideNumFormat })}
                  >
                    <option value="plain">1</option>
                    <option value="slash">1 / 12</option>
                    <option value="slide_x_of_y">Slide 1 of 12</option>
                  </select>
                </label>
                <div class="shf-inline">
                  <label class="shf-field-row">
                    <span>Start</span>
                    <input
                      type="number"
                      min="0"
                      max="999"
                      class="shf-num inner-fill"
                      value={draft.slide_num_start}
                      oninput={(e) =>
                        (draft = {
                          ...draft,
                          slide_num_start: Math.max(0, Math.min(999, Math.round(Number((e.currentTarget as HTMLInputElement).value) || 0)))
                        })}
                    />
                  </label>
                  <label class="shf-field-row">
                    <span>Zone</span>
                    <select
                      class="shf-sel inner-fill"
                      value={draft.slide_num_zone}
                      onchange={(e) =>
                        (draft = { ...draft, slide_num_zone: (e.currentTarget as HTMLSelectElement).value as SlideHfZone })}
                    >
                      {#each ZONE_OPTS as z (z.id)}
                        <option value={z.id}>{z.label}</option>
                      {/each}
                    </select>
                  </label>
                </div>
              {/if}
            </div>
          </div>

          <!-- Title Slide Suppression + Styling -->
          <div class="shf-style-row inner-fill">
            <label class="shf-chk strong">
              <input
                type="checkbox"
                checked={draft.dont_show_on_title}
                onchange={(e) => (draft = { ...draft, dont_show_on_title: (e.currentTarget as HTMLInputElement).checked })}
              />
              <span>Don't show on title slide</span>
            </label>

            <div class="shf-style-controls">
              <FontFamilyPicker
                compact={true}
                value={draft.font_family || 'Segoe UI'}
                title="Header & Footer font family"
                onChange={(fam) => (draft = { ...draft, font_family: fam })}
              />
              <select
                class="shf-sel inner-fill"
                aria-label="Font size"
                value={String(draft.font_size || 11)}
                onchange={(e) => (draft = { ...draft, font_size: Number((e.currentTarget as HTMLSelectElement).value) || 11 })}
              >
                <option value="8">8px</option>
                <option value="9">9px</option>
                <option value="10">10px</option>
                <option value="11">11px</option>
                <option value="12">12px</option>
                <option value="14">14px</option>
                <option value="16">16px</option>
              </select>
              <ColorPalettePicker
                value={draft.color || '#94a3b8'}
                variant="text"
                title="Header & Footer color"
                allowClear={true}
                onChange={(hex) => (draft = { ...draft, color: hex })}
                onClear={() => (draft = { ...draft, color: '' })}
              />
              <label class="shf-op-lbl" title="Opacity ({Math.round((draft.opacity ?? 0.78) * 100)}%)">
                <span>{Math.round((draft.opacity ?? 0.78) * 100)}%</span>
                <input
                  type="range"
                  min="0.25"
                  max="1"
                  step="0.05"
                  value={draft.opacity ?? 0.78}
                  oninput={(e) => (draft = { ...draft, opacity: Number((e.currentTarget as HTMLInputElement).value) })}
                />
              </label>
            </div>
          </div>
        </div>

        <div class="shf-foot hairline-t">
          {#if hasSlideOverride}
            <button type="button" class="shf-btn inner-fill del" onclick={onClearSlideOverride}>
              Clear Slide {activeSlideNumber} Override
            </button>
          {/if}
          <div class="shf-foot-r">
            <button type="button" class="shf-btn inner-fill" onclick={onClose}>Cancel</button>
            <button type="button" class="shf-btn inner-fill" onclick={() => onApplyToSlide({ ...draft })}>
              Apply to Slide {activeSlideNumber}
            </button>
            <button type="button" class="shf-btn primary" onclick={() => onApplyToAll({ ...draft })}>
              Apply to All
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .shf-portal {
    position: fixed;
    inset: 0;
    z-index: 9400;
  }
  .shf-backdrop {
    position: fixed;
    inset: 0;
    background: var(--modal-backdrop, rgba(6, 10, 22, 0.58));
    backdrop-filter: blur(8px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .shf-modal {
    width: min(680px, 96vw);
    max-height: 90vh;
    border-radius: 18px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.48);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
  }
  .shf-head {
    padding: 14px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .shf-head h3 {
    margin: 0;
    font-size: 15px;
    font-weight: 700;
  }
  .shf-head p {
    margin: 2px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .shf-x {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    font-size: 16px;
    color: var(--ink);
    cursor: pointer;
  }
  .shf-body {
    padding: 14px 18px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .shf-token-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .shf-lbl-sm {
    font-size: 11px;
    color: var(--muted);
  }
  .shf-chips {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .shf-chip {
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
    cursor: pointer;
  }
  .shf-chip:hover {
    border-color: var(--brand);
  }
  .shf-sec {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .shf-sec-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 12px;
  }
  .shf-3col {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 7px;
  }
  .shf-2col {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .shf-box {
    padding: 10px 12px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .shf-inline {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .shf-field-row {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .shf-inp {
    width: 100%;
    padding: 6px 8px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    box-sizing: border-box;
  }
  .shf-inp.center {
    text-align: center;
  }
  .shf-inp.right {
    text-align: right;
  }
  .shf-sel {
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .shf-num {
    width: 58px;
    padding: 4px 6px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .shf-chk {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
  }
  .shf-chk.strong {
    font-weight: 600;
  }
  .shf-style-row {
    padding: 10px 12px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .shf-style-controls {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .shf-op-lbl {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: var(--muted);
  }
  .shf-op-lbl input {
    width: 72px;
    accent-color: var(--brand);
  }
  .shf-foot {
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .shf-foot-r {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
  }
  .shf-btn {
    padding: 6px 13px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
  }
  .shf-btn.primary {
    background: var(--brand);
    color: var(--brand-ink);
    border: 1px solid var(--brand);
  }
  .shf-btn.del {
    color: #ef4444;
  }
</style>

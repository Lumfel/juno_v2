<script lang="ts">
  import { portal } from '../../lib/portal';

  export type SlidePrintLayout =
    | 'full_slide'
    | 'notes_page'
    | 'handout_2'
    | 'handout_3_notes'
    | 'handout_4'
    | 'handout_6';

  interface Props {
    open: boolean;
    layout: SlidePrintLayout;
    slideCount: number;
    onSelectLayout: (next: SlidePrintLayout) => void;
    onPrint: () => void;
    onClose: () => void;
  }

  let { open, layout, slideCount, onSelectLayout, onPrint, onClose }: Props = $props();

  const LAYOUT_OPTIONS: Array<{ id: SlidePrintLayout; title: string; desc: string; icon: string }> = [
    { id: 'full_slide', title: 'Full Page Slides', desc: '1 slide per landscape page', icon: '▭' },
    { id: 'notes_page', title: '1 Slide + Notes', desc: 'Slide on top + formatted Speaker Notes below', icon: '◫' },
    { id: 'handout_2', title: '2 Slides / Page', desc: '2 stacked slides per portrait handout page', icon: '⬒' },
    { id: 'handout_3_notes', title: '3 Slides / Page + Lines', desc: '3 slides left + ruled audience note lines right', icon: '☰' },
    { id: 'handout_4', title: '4 Slides / Page', desc: '2×2 crisp landscape grid', icon: '⊞' },
    { id: 'handout_6', title: '6 Slides / Page', desc: '3×2 compact landscape overview grid', icon: '▦' }
  ];
</script>

{#if open}
  <div use:portal class="hp-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="hp-backdrop" onclick={onClose}>
      <div
        class="hp-modal aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Handout & Notes Page Print Layouts"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="hp-head hairline-b">
          <div>
            <strong>Handout &amp; Notes Print Layouts</strong>
            <small>{slideCount} visible slide{slideCount === 1 ? '' : 's'} ready for print or Save as PDF</small>
          </div>
          <button type="button" class="hp-btn inner-fill" onclick={onClose}>×</button>
        </div>

        <div class="hp-grid">
          {#each LAYOUT_OPTIONS as opt (opt.id)}
            <button
              type="button"
              class="hp-card inner-fill"
              class:active={layout === opt.id}
              onclick={() => onSelectLayout(opt.id)}
            >
              <span class="hp-ic">{opt.icon}</span>
              <strong>{opt.title}</strong>
              <small>{opt.desc}</small>
            </button>
          {/each}
        </div>

        <div class="hp-foot hairline-t">
          <button type="button" class="hp-btn inner-fill" onclick={onClose}>Cancel</button>
          <button
            type="button"
            class="orange-pop-cta hp-cta"
            onclick={() => {
              onClose();
              onPrint();
            }}
          >
            🖨 Print / Save PDF
          </button>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .hp-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
  }
  .hp-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.64);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .hp-modal {
    width: min(580px, 94vw);
    border-radius: 16px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    color: var(--ink);
  }
  .hp-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .hp-head strong {
    display: block;
    font-size: 14px;
  }
  .hp-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .hp-grid {
    padding: 14px 16px;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }
  .hp-card {
    padding: 12px;
    border-radius: 11px;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--ink);
    border: 1.5px solid transparent;
  }
  .hp-card.active {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.14);
  }
  .hp-ic {
    font-size: 18px;
    color: var(--accent);
  }
  .hp-card strong {
    font-size: 12.5px;
  }
  .hp-card small {
    font-size: 11px;
    color: var(--muted);
  }
  .hp-foot {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    padding: 10px 16px;
  }
  .hp-btn {
    padding: 5px 12px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .hp-cta {
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 700;
  }
</style>

<script lang="ts">
  import { portal } from '../../lib/portal';
  import type { DeckThemeSpec, SlideData, SlideElement } from '../../lib/bridge';

  export interface A11yIssue {
    id: string;
    slideIdx: number;
    slideId: string;
    elementId: string;
    severity: 'error' | 'warning';
    kind: 'contrast' | 'font_size' | 'alt_text' | 'overlap';
    title: string;
    detail: string;
    fixLabel: string;
  }

  interface Props {
    open: boolean;
    slides: SlideData[];
    theme: DeckThemeSpec;
    onJumpToIssue: (slideIdx: number, elementId: string) => void;
    onAutoFix: (issue: A11yIssue) => void;
    onClose: () => void;
  }

  let { open, slides, theme, onJumpToIssue, onAutoFix, onClose }: Props = $props();

  function hexToRgb(hex: string | undefined, fallback: [number, number, number]): [number, number, number] {
    const raw = (hex || '').trim().replace(/^#/, '');
    const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return fallback;
    return [
      parseInt(full.slice(0, 2), 16),
      parseInt(full.slice(2, 4), 16),
      parseInt(full.slice(4, 6), 16)
    ];
  }

  function relLuminance(rgb: [number, number, number]): number {
    const chan = rgb.map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * chan[0] + 0.7152 * chan[1] + 0.0722 * chan[2];
  }

  function contrastRatio(fgHex: string, bgHex: string): number {
    const l1 = relLuminance(hexToRgb(fgHex, [240, 244, 248]));
    const l2 = relLuminance(hexToRgb(bgHex, [15, 23, 42]));
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }

  function overlapRatio(a: SlideElement, b: SlideElement): number {
    const x1 = Math.max(a.x, b.x);
    const y1 = Math.max(a.y, b.y);
    const x2 = Math.min(a.x + a.w, b.x + b.w);
    const y2 = Math.min(a.y + a.h, b.y + b.h);
    if (x2 <= x1 || y2 <= y1) return 0;
    const inter = (x2 - x1) * (y2 - y1);
    const minArea = Math.max(1, Math.min(a.w * a.h, b.w * b.h));
    return inter / minArea;
  }

  const issues = $derived.by<A11yIssue[]>(() => {
    const list: A11yIssue[] = [];
    slides.forEach((sl, sIdx) => {
      if (sl.hidden) return;
      const slideBgHex = sl.background?.color || theme.bg || '#0A1329';
      const els = sl.elements ?? [];

      for (const el of els) {
        // 1. Missing Alt Text on images
        if (el.kind === 'image' && el.filename && !(el.alt_text || '').trim()) {
          list.push({
            id: `alt_${sl.id}_${el.id}`,
            slideIdx: sIdx,
            slideId: sl.id,
            elementId: el.id,
            severity: 'error',
            kind: 'alt_text',
            title: `Slide ${sIdx + 1}: Image missing Alt-Text`,
            detail: `Image "${el.filename}" has no descriptive alt-text for screen readers.`,
            fixLabel: 'Add Alt-Text'
          });
        }

        // 2. Tiny Fonts (< 12pt)
        if ((el.kind === 'text' || (el.kind === 'shape' && el.text?.trim())) && (el.font_size ?? 16) < 12) {
          list.push({
            id: `font_${sl.id}_${el.id}`,
            slideIdx: sIdx,
            slideId: sl.id,
            elementId: el.id,
            severity: 'warning',
            kind: 'font_size',
            title: `Slide ${sIdx + 1}: Small font (${el.font_size}pt)`,
            detail: `"${(el.text || '').trim().slice(0, 34)}" is below 12pt readability floor.`,
            fixLabel: 'Set 14pt'
          });
        }

        // 3. Low-Contrast Text (WCAG AA < 4.5:1)
        if (el.kind === 'text' && el.text?.trim()) {
          const fg = el.color || (el.role === 'subheading' ? theme.muted : theme.ink);
          const bg = el.bg_color && el.bg_color !== 'transparent' ? el.bg_color : slideBgHex;
          const ratio = contrastRatio(fg, bg);
          if (ratio < 4.5) {
            list.push({
              id: `ctr_${sl.id}_${el.id}`,
              slideIdx: sIdx,
              slideId: sl.id,
              elementId: el.id,
              severity: 'error',
              kind: 'contrast',
              title: `Slide ${sIdx + 1}: Low text contrast (${ratio.toFixed(1)}:1)`,
              detail: `"${el.text.trim().slice(0, 34)}" fails WCAG AA 4.5:1 against background.`,
              fixLabel: 'Auto-Contrast'
            });
          }
        }
      }

      // 4. Overlapping Text Boxes (> 15% overlap)
      const textEls = els.filter((e) => e.kind === 'text' && Boolean(e.text?.trim()));
      for (let i = 0; i < textEls.length; i += 1) {
        for (let j = i + 1; j < textEls.length; j += 1) {
          const ov = overlapRatio(textEls[i], textEls[j]);
          if (ov > 0.15) {
            list.push({
              id: `ov_${sl.id}_${textEls[i].id}_${textEls[j].id}`,
              slideIdx: sIdx,
              slideId: sl.id,
              elementId: textEls[j].id,
              severity: 'warning',
              kind: 'overlap',
              title: `Slide ${sIdx + 1}: Overlapping text boxes (${Math.round(ov * 100)}%)`,
              detail: `"${(textEls[j].text || '').trim().slice(0, 28)}" overlaps another text box.`,
              fixLabel: 'Separate Box'
            });
          }
        }
      }
    });
    return list;
  });
</script>

{#if open}
  <div use:portal class="a11y-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="a11y-backdrop" onclick={onClose}>
      <div
        class="a11y-modal aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Presentation Accessibility Checker"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="a11y-head hairline-b">
          <div>
            <strong>Accessibility Checker (WCAG AA · Offline)</strong>
            <small>Checks contrast (&lt; 4.5:1), tiny fonts (&lt; 12pt), missing image alt-text, &amp; overlapping text</small>
          </div>
          <button type="button" class="a-btn inner-fill" onclick={onClose}>×</button>
        </div>

        <div class="a11y-body">
          {#if issues.length === 0}
            <div class="a11y-pass">
              <span class="pass-ic">✓</span>
              <strong>All Accessibility Checks Passed!</strong>
              <p>Zero WCAG contrast issues, tiny fonts, missing alt-text, or overlapping text boxes across {slides.filter((s) => !s.hidden).length} visible slides.</p>
            </div>
          {:else}
            <div class="a11y-summary">
              Found <strong>{issues.length}</strong> accessibility item{issues.length === 1 ? '' : 's'} across your deck:
            </div>
            <div class="a11y-list">
              {#each issues as iss (iss.id)}
                <div class="a11y-row inner-fill">
                  <span class="sev-dot" class:err={iss.severity === 'error'}></span>
                  <div class="a11y-info">
                    <strong>{iss.title}</strong>
                    <small>{iss.detail}</small>
                  </div>
                  <div class="a11y-acts">
                    <button
                      type="button"
                      class="a-btn inner-fill"
                      onclick={() => {
                        onJumpToIssue(iss.slideIdx, iss.elementId);
                        onClose();
                      }}
                    >Jump</button>
                    <button
                      type="button"
                      class="orange-pop-cta a-fix"
                      onclick={() => onAutoFix(iss)}
                    >{iss.fixLabel}</button>
                  </div>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .a11y-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
  }
  .a11y-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.64);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .a11y-modal {
    width: min(680px, 94vw);
    max-height: 82vh;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
  }
  .a11y-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .a11y-head strong {
    display: block;
    font-size: 14px;
  }
  .a11y-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .a11y-body {
    padding: 14px 16px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .a11y-pass {
    padding: 26px 16px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
  }
  .pass-ic {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: rgba(16, 185, 129, 0.2);
    color: #34d399;
    font-size: 18px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .a11y-pass p {
    margin: 0;
    font-size: 12px;
    color: var(--muted);
  }
  .a11y-summary {
    font-size: 12px;
    color: var(--muted);
  }
  .a11y-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .a11y-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 11px;
    border-radius: 10px;
  }
  .sev-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #f59e0b;
    flex-shrink: 0;
  }
  .sev-dot.err {
    background: #ef4444;
  }
  .a11y-info {
    flex: 1;
    min-width: 0;
  }
  .a11y-info strong {
    display: block;
    font-size: 12.5px;
  }
  .a11y-info small {
    display: block;
    font-size: 11px;
    color: var(--muted);
  }
  .a11y-acts {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }
  .a-btn {
    padding: 4px 10px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
  }
  .a-fix {
    padding: 4px 10px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 700;
  }
</style>

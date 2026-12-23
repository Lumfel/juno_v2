<script lang="ts">
  interface Props {
    open: boolean;
    onInsert: (payload: { formula: string; fontSize: number; framed: boolean }) => void;
    onClose: () => void;
  }

  let { open, onInsert, onClose }: Props = $props();

  let formula = $state('x = (−b ± √(b² − 4ac)) / 2a');
  let fontSize = $state(28);
  let framed = $state(true);

  const PRESETS: Array<{ label: string; expr: string }> = [
    { label: 'Quadratic', expr: 'x = (−b ± √(b² − 4ac)) / 2a' },
    { label: 'Pythagorean', expr: 'a² + b² = c²' },
    { label: "Euler's Identity", expr: 'e^(iπ) + 1 = 0' },
    { label: 'Gaussian Integral', expr: '∫₋∞^∞ e^(−x²) dx = √π' },
    { label: 'Mean / Sum', expr: 'x̄ = (1 / n) ∑ᵢ₌₁ⁿ xᵢ' },
    { label: 'Std. Deviation', expr: 'σ = √( (1 / N) ∑ (xᵢ − μ)² )' },
    { label: 'Bayes Theorem', expr: 'P(A | B) = P(B | A) · P(A) / P(B)' },
    { label: 'Linear Model', expr: 'ŷ = Wx + b' }
  ];

  const SYMBOLS = [
    '±', '×', '÷', '·', '≠', '≈', '≤', '≥', '∞', '√', '∑', '∏', '∫', '∂', '∇',
    'π', 'θ', 'λ', 'μ', 'σ', 'Δ', 'Ω', 'α', 'β', 'γ', '→', '⇒', '⇔', '∈', '∀', '∃',
    '²', '³', 'ⁿ', '⁻¹', '½', '¼'
  ];

  function appendSymbol(sym: string) {
    formula = `${formula}${sym}`;
  }

  function handleSubmit() {
    const clean = formula.trim();
    if (!clean) return;
    onInsert({ formula: clean, fontSize, framed });
    onClose();
  }
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="eq-backdrop" onclick={onClose}>
    <div class="eq-modal aerogel-rain" onclick={(e) => e.stopPropagation()}>
      <div class="eq-head hairline-b">
        <div>
          <h3 class="eq-title font-juno-serif">Insert Equation Block</h3>
          <p class="eq-sub">100% offline Unicode math · exports natively to PowerPoint (.pptx)</p>
        </div>
        <button type="button" class="eq-btn inner-fill" onclick={onClose}>✕</button>
      </div>

      <div class="eq-body">
        <div class="eq-label">Templates</div>
        <div class="eq-presets">
          {#each PRESETS as p (p.label)}
            <button type="button" class="eq-btn inner-fill" onclick={() => (formula = p.expr)}>
              {p.label}
            </button>
          {/each}
        </div>

        <div class="eq-label">Formula</div>
        <textarea
          class="eq-input inner-fill"
          rows="2"
          bind:value={formula}
          placeholder="Type or build an equation..."
        ></textarea>

        <div class="eq-label">Math Symbols</div>
        <div class="eq-symbols">
          {#each SYMBOLS as s}
            <button type="button" class="sym-btn inner-fill" onclick={() => appendSymbol(s)}>{s}</button>
          {/each}
        </div>

        <div class="eq-preview" class:framed={framed} style="font-size: {Math.min(34, Math.max(16, fontSize))}px;">
          {formula || 'Equation preview'}
        </div>

        <div class="eq-opts">
          <label class="opt-item">
            Size
            <input type="number" min="14" max="64" class="num-in inner-fill" bind:value={fontSize} />
            pt
          </label>
          <label class="opt-item">
            <input type="checkbox" bind:checked={framed} />
            Subtle backdrop card
          </label>
        </div>
      </div>

      <div class="eq-foot hairline-t">
        <button type="button" class="eq-btn inner-fill" onclick={onClose}>Cancel</button>
        <button type="button" class="orange-pop-cta insert-btn" disabled={!formula.trim()} onclick={handleSubmit}>
          Insert Equation
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  .eq-backdrop {
    position: fixed;
    inset: 0;
    z-index: 260;
    background: var(--modal-backdrop, rgba(6, 10, 20, 0.72));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .eq-modal {
    width: min(600px, 94vw);
    max-height: 88vh;
    border-radius: 20px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .eq-head {
    padding: 14px 18px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
  }
  .eq-title { margin: 0; font-size: 17px; }
  .eq-sub { margin: 3px 0 0; font-size: 11.5px; color: var(--muted); }
  .eq-body {
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow-y: auto;
  }
  .eq-label {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    font-weight: 600;
  }
  .eq-presets {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .eq-input {
    width: 100%;
    border-radius: 10px;
    padding: 9px 11px;
    font-family: 'Cambria Math', Georgia, serif;
    font-size: 16px;
    color: var(--ink);
  }
  .eq-symbols {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .sym-btn {
    min-width: 30px;
    height: 28px;
    border-radius: 6px;
    font-family: 'Cambria Math', Georgia, serif;
    font-size: 14px;
    color: var(--ink);
    cursor: pointer;
  }
  .eq-preview {
    padding: 16px;
    border-radius: 12px;
    text-align: center;
    font-family: 'Cambria Math', Georgia, serif;
    color: var(--ink);
    min-height: 58px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .eq-preview.framed {
    background: rgba(var(--accent-rgb), 0.12);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
  }
  .eq-opts {
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 12px;
    color: var(--ink);
  }
  .opt-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .num-in {
    width: 58px;
    border-radius: 7px;
    padding: 3px 6px;
    font-size: 12px;
    color: var(--ink);
  }
  .eq-foot {
    padding: 12px 18px;
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  .eq-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .insert-btn {
    padding: 6px 14px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 600;
    border: none;
    cursor: pointer;
  }
</style>

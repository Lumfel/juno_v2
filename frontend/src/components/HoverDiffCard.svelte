<script lang="ts">
  import type { GrammarFinding } from '../lib/bridge';
  import { portal } from '../lib/portal';

  interface Props {
    finding: GrammarFinding;
    x: number;
    y: number;
    onAccept: (finding: GrammarFinding, replacement: string) => void;
    onDismiss: (finding: GrammarFinding) => void;
    onAddDictionary?: (finding: GrammarFinding) => void;
    onAskAiRewrite?: (finding: GrammarFinding) => void;
    onCardEnter?: () => void;
    onCardLeave?: () => void;
  }

  let {
    finding,
    x,
    y,
    onAccept,
    onDismiss,
    onAddDictionary,
    onAskAiRewrite,
    onCardEnter,
    onCardLeave
  }: Props = $props();

  let menuOpen = $state(false);
  const primaryReplacement = $derived(finding.replacements[0] ?? null);
  const extraReplacements = $derived(finding.replacements.slice(1, 4));
</script>

<div
  use:portal
  class="hover-card"
  style="left: {x}px; top: {y}px;"
  role="dialog"
  tabindex="-1"
  aria-label="Improve your text suggestion"
  onmouseenter={() => onCardEnter?.()}
  onmouseleave={() => {
    menuOpen = false;
    onCardLeave?.();
  }}
>
  <div class="hc-head">
    <span class="hc-icon" style="color: {finding.color};" aria-hidden="true">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 20h9M16.5 3.5a2.12 2.12 0 113 3L7 19l-4 1 1-4L16.5 3.5z" />
      </svg>
    </span>
    <span class="hc-title">{finding.card_title || 'Improve your text'}</span>
    <span class="hc-cat-dot" style="background: {finding.color};" title={finding.category}></span>
  </div>

  <!-- Sentence Context with Inline Red-Strike / Blue-Insert / Boxed-Punctuation Diff -->
  <div class="hc-sentence">
    {#if finding.diff_ops && finding.diff_ops.length > 0}
      {#each finding.diff_ops as op, idx (idx)}
        {#if op.op === 'delete'}
          <del class="diff-del">{op.text}</del>
        {:else if op.op === 'insert'}
          <ins class="diff-ins">{op.text}</ins>
        {:else if op.op === 'punct_insert'}
          <ins class="diff-punct">{op.text}</ins>
        {:else if op.op === 'highlight'}
          <mark class="diff-mark">{op.text}</mark>
        {:else}
          <span>{op.text}</span>
        {/if}
      {/each}
    {:else}
      <del class="diff-del">{finding.original}</del>
      {#if primaryReplacement}
        {' '}<ins class="diff-ins">{primaryReplacement}</ins>
      {/if}
    {/if}
  </div>

  <p class="hc-msg">{finding.message}</p>

  {#if extraReplacements.length > 0}
    <div class="hc-alts">
      {#each extraReplacements as alt}
        <button type="button" class="alt-pill" onclick={() => onAccept(finding, alt)}>{alt}</button>
      {/each}
    </div>
  {/if}

  <div class="hc-actions">
    {#if primaryReplacement !== null}
      <button type="button" class="accept-btn" onclick={() => onAccept(finding, primaryReplacement)}>
        Accept
      </button>
    {/if}
    <button type="button" class="dismiss-btn" onclick={() => onDismiss(finding)}>Dismiss</button>

    <div class="more-wrap">
      <button
        type="button"
        class="more-btn"
        aria-label="More options"
        onclick={() => (menuOpen = !menuOpen)}
      >
        •••
      </button>
      {#if menuOpen}
        <div class="more-menu">
          {#if onAddDictionary && (finding.category === 'spelling' || finding.category === 'dialect')}
            <button
              type="button"
              onclick={() => {
                menuOpen = false;
                onAddDictionary(finding);
              }}
            >
              + Add "{finding.original}" to dictionary
            </button>
          {/if}
          {#if onAskAiRewrite}
            <button
              type="button"
              onclick={() => {
                menuOpen = false;
                onAskAiRewrite(finding);
              }}
            >
              Rewrite sentence with Juno AI →
            </button>
          {/if}
          <button
            type="button"
            onclick={() => {
              menuOpen = false;
              onDismiss(finding);
            }}
          >
            Ignore in this document
          </button>
        </div>
      {/if}
    </div>
  </div>
</div>

<style>
  .hover-card {
    position: fixed;
    z-index: 9400;
    width: min(370px, calc(100vw - 24px));
    background: rgba(var(--panel-rgb), 0.96);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    border-radius: 16px;
    padding: 14px 16px;
    box-shadow:
      0 20px 46px rgba(0, 0, 0, 0.42),
      inset 0 1px 0 var(--glass-highlight);
    display: flex;
    flex-direction: column;
    gap: 10px;
    animation: popIn 0.13s ease-out;
  }
  :global(html[data-scheme='light']) .hover-card {
    background: rgba(240, 246, 252, 0.96);
    border-color: rgba(var(--accent-rgb), 0.36);
    box-shadow: 0 16px 38px rgba(16, 32, 51, 0.2);
  }
  @keyframes popIn {
    from {
      opacity: 0;
      transform: translateY(-4px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
  .hc-head {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .hc-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .hc-title {
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
  }
  .hc-cat-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-left: auto;
  }
  .hc-sentence {
    font-size: 14px;
    line-height: 1.62;
    color: var(--ink);
    word-break: break-word;
  }
  .diff-del {
    background: rgba(239, 68, 68, 0.22);
    color: #fca5a5;
    text-decoration: line-through;
    padding: 1px 4px;
    border-radius: 4px;
  }
  .diff-ins {
    background: rgba(var(--brand-rgb), 0.34);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.36);
    text-decoration: none;
    font-weight: 600;
    padding: 1px 5px;
    border-radius: 4px;
  }
  .diff-punct {
    display: inline-block;
    background: rgba(var(--brand-rgb), 0.28);
    color: var(--accent);
    border: 1.5px solid var(--accent);
    text-decoration: none;
    font-weight: 700;
    padding: 0 3px;
    margin: 0 1px;
    border-radius: 4px;
    line-height: 1.25;
  }
  .diff-mark {
    background: rgba(168, 85, 247, 0.26);
    color: #e9d5ff;
    padding: 1px 4px;
    border-radius: 4px;
  }
  :global(html[data-scheme='light']) .diff-del {
    background: rgba(220, 38, 38, 0.14);
    color: #b91c1c;
  }
  :global(html[data-scheme='light']) .diff-ins {
    background: rgba(var(--brand-rgb), 0.16);
    color: var(--brand);
    border-color: rgba(var(--brand-rgb), 0.3);
  }
  :global(html[data-scheme='light']) .diff-mark {
    background: rgba(126, 34, 206, 0.14);
    color: #6b21a8;
  }
  .hc-msg {
    margin: 0;
    font-size: 12px;
    color: var(--muted);
  }
  .hc-alts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .alt-pill {
    font-size: 11.5px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.42);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
  }
  .alt-pill:hover {
    border-color: var(--accent);
  }
  .hc-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    padding-top: 2px;
  }
  .accept-btn {
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 13px;
    font-weight: 600;
    padding: 7px 18px;
    border-radius: 999px;
    box-shadow: 0 5px 14px rgba(var(--brand-rgb), 0.35);
    transition: filter 0.15s ease, transform 0.15s ease;
  }
  .accept-btn:hover {
    filter: brightness(1.12);
    transform: translateY(-1px);
  }
  .dismiss-btn {
    font-size: 13px;
    color: var(--muted);
    padding: 6px 10px;
    border-radius: 999px;
  }
  .dismiss-btn:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .more-wrap {
    position: relative;
    margin-left: auto;
  }
  .more-btn {
    color: var(--muted);
    font-size: 14px;
    padding: 4px 8px;
    border-radius: 8px;
    letter-spacing: 0.08em;
  }
  .more-btn:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .more-menu {
    position: absolute;
    right: 0;
    bottom: calc(100% + 6px);
    min-width: 215px;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    border-radius: 12px;
    padding: 5px;
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.36);
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .more-menu button {
    text-align: left;
    font-size: 12px;
    color: var(--ink);
    padding: 7px 10px;
    border-radius: 8px;
  }
  .more-menu button:hover {
    background: rgba(var(--accent-rgb), 0.14);
  }
</style>

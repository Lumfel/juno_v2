<script lang="ts">
  interface Props {
    slideNumber: number;
    totalSlides: number;
    notes: string;
    expanded?: boolean;
    onInput: (val: string) => void;
  }

  let {
    slideNumber,
    totalSlides,
    notes,
    expanded = $bindable(false),
    onInput
  }: Props = $props();

  const wordCount = $derived.by(() => {
    const t = (notes || '').trim();
    return t ? t.split(/\s+/).length : 0;
  });
</script>

<div class="notes-drawer hairline-t no-print" class:expanded>
  <button
    type="button"
    class="notes-toggle"
    aria-expanded={expanded}
    onclick={() => (expanded = !expanded)}
    title={expanded ? 'Collapse Speaker Notes' : 'Expand Speaker Notes (exported to .pptx)'}
  >
    <span class="chev">{expanded ? '▾' : '▸'}</span>
    <span class="nt-title">Speaker Notes · Slide {slideNumber}/{totalSlides}</span>
    {#if !expanded && wordCount > 0}
      <span class="nt-preview">{notes.trim().slice(0, 72)}{notes.trim().length > 72 ? '…' : ''}</span>
    {/if}
    <span class="nt-meta">{wordCount}w</span>
  </button>

  {#if expanded}
    <textarea
      class="notes-area inner-fill"
      rows="3"
      placeholder="Presenter cues and talking points (exported to PowerPoint Notes & shown in Presenter Mode)…"
      value={notes}
      oninput={(e) => onInput((e.currentTarget as HTMLTextAreaElement).value)}
    ></textarea>
  {/if}
</div>

<style>
  .notes-drawer {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 5px 12px 7px;
    flex-shrink: 0;
  }
  .notes-toggle {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    text-align: left;
    color: var(--ink);
    font-size: 11.5px;
    padding: 2px 0;
  }
  .chev {
    font-size: 10px;
    color: var(--muted);
  }
  .nt-title {
    font-weight: 600;
    color: var(--muted);
    white-space: nowrap;
  }
  .nt-preview {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--muted);
    font-style: italic;
    font-size: 11px;
  }
  .nt-meta {
    margin-left: auto;
    font-size: 10.5px;
    color: var(--muted);
  }
  .notes-area {
    width: 100%;
    resize: vertical;
    min-height: 54px;
    max-height: 150px;
    padding: 7px 10px;
    border-radius: 9px;
    font-size: 12px;
    line-height: 1.45;
    color: var(--ink);
    outline: none;
  }
  .notes-area:focus {
    border-color: var(--accent);
  }
</style>

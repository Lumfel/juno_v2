<script lang="ts">
  import { onMount } from 'svelte';
  import { sanitizeHfSlotHtml } from '../../lib/sanitizeHtml';

  interface Props {
    value: string;
    align: 'left' | 'center' | 'right';
    placeholder?: string;
    ariaLabel: string;
    dataKey: string;
    onFocus: () => void;
    onChange: (html: string) => void;
    onEscape: () => void;
    onDropImage?: (file: File) => void;
  }

  let {
    value,
    align,
    placeholder = '',
    ariaLabel,
    dataKey,
    onFocus,
    onChange,
    onEscape,
    onDropImage
  }: Props = $props();

  let el = $state<HTMLDivElement | null>(null);
  let dragOver = $state(false);
  let lastEmitted = '';

  function syncDomFromProp(nextVal: string) {
    if (!el) return;
    const clean = sanitizeHfSlotHtml(nextVal || '');
    if (el.innerHTML !== clean) {
      el.innerHTML = clean;
    }
    lastEmitted = clean;
  }

  onMount(() => {
    syncDomFromProp(value);
  });

  $effect(() => {
    const cur = sanitizeHfSlotHtml(value || '');
    if (!el) return;
    // Only overwrite DOM when value changed externally (presets, quick fields, or synced sister page)
    if (cur !== lastEmitted) {
      if (document.activeElement !== el) {
        el.innerHTML = cur;
        lastEmitted = cur;
      } else {
        // Active slot was updated externally (e.g. template/field insert)
        el.innerHTML = cur;
        lastEmitted = cur;
        // Move caret to end so typing continues naturally
        const sel = window.getSelection();
        if (sel) {
          const r = document.createRange();
          r.selectNodeContents(el);
          r.collapse(false);
          sel.removeAllRanges();
          sel.addRange(r);
        }
      }
    }
  });

  function handleInput() {
    if (!el) return;
    const raw = el.innerHTML;
    // Treat lone trailing <br> from contenteditable clear as empty
    const normalized = raw === '<br>' || raw === '<div><br></div>' ? '' : raw;
    const clean = sanitizeHfSlotHtml(normalized);
    lastEmitted = clean;
    onChange(clean);
  }

  function handlePaste(e: ClipboardEvent) {
    e.preventDefault();
    const text = e.clipboardData?.getData('text/plain') || '';
    if (!text) return;
    document.execCommand('insertText', false, text);
    handleInput();
  }

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      onEscape();
    }
  }

  function handleDragOver(e: DragEvent) {
    if (!onDropImage) return;
    if (e.dataTransfer?.types.includes('Files')) {
      e.preventDefault();
      dragOver = true;
    }
  }

  function handleDrop(e: DragEvent) {
    dragOver = false;
    if (!onDropImage) return;
    const file = e.dataTransfer?.files?.[0];
    if (file && file.type.startsWith('image/')) {
      e.preventDefault();
      e.stopPropagation();
      onDropImage(file);
    }
  }
</script>

<div
  bind:this={el}
  class="hf-rich-slot {align}"
  class:is-drag-over={dragOver}
  contenteditable="true"
  role="textbox"
  tabindex="0"
  aria-multiline="true"
  aria-label={ariaLabel}
  data-hf-slot={dataKey}
  data-placeholder={placeholder}
  spellcheck="false"
  onfocus={onFocus}
  oninput={handleInput}
  onpaste={handlePaste}
  onkeydown={handleKeydown}
  ondragover={handleDragOver}
  ondragleave={() => (dragOver = false)}
  ondrop={handleDrop}
></div>

<style>
  .hf-rich-slot {
    width: 100%;
    min-width: 0;
    min-height: 20px;
    line-height: 1.3;
    background: transparent;
    border: 1px dashed rgba(59, 130, 246, 0.25);
    border-radius: 4px;
    padding: 2px 5px;
    color: inherit;
    font: inherit;
    outline: none;
    overflow-wrap: break-word;
    word-break: break-word;
    white-space: pre-wrap;
    box-sizing: border-box;
  }
  .hf-rich-slot.is-drag-over {
    border-color: var(--brand, #2563eb);
    background: rgba(59, 130, 246, 0.14);
  }
  .hf-rich-slot:focus {
    border-color: #2563eb;
    background: rgba(59, 130, 246, 0.08);
  }
  .hf-rich-slot:empty::before {
    content: attr(data-placeholder);
    color: currentColor;
    opacity: 0.35;
    pointer-events: none;
  }
  .hf-rich-slot.left {
    text-align: left;
  }
  .hf-rich-slot.center {
    text-align: center;
  }
  .hf-rich-slot.right {
    text-align: right;
  }
</style>

/**
 * Deterministic voice-command punctuation & Speak-and-Write Everywhere cursor insertion.
 * Zero AI, zero network calls — works identically across Word, Slides, Chat, and inputs.
 */

export interface DictationCommandResult {
  text: string;
  undoRequested: boolean;
}

const VOICE_COMMAND_RULES: Array<[RegExp, string]> = [
  [/\bnew\s+paragraph\b[.,!?]?/gi, '\n\n'],
  [/\bnew\s+line\b[.,!?]?/gi, '\n'],
  [/\bquestion\s+mark\b[.,!?]?/gi, '?'],
  [/\bexclamation\s+(?:mark|point)\b[.,!?]?/gi, '!'],
  [/\bfull\s+stop\b[.,!?]?/gi, '.'],
  [/\bperiod\b[.,!?]?/gi, '.'],
  [/\bcomma\b[.,!?]?/gi, ','],
  [/\bsemicolon\b[.,!?]?/gi, ';'],
  [/\bcolon\b[.,!?]?/gi, ':'],
  [/\bopen\s+quote\b[.,!?]?/gi, ' "'],
  [/\bclose\s+quote\b[.,!?]?/gi, '"'],
  [/\bem\s+dash\b[.,!?]?/gi, ' — '],
  [/\bdash\b[.,!?]?/gi, ' - ']
];

/**
 * Convert spoken punctuation/formatting commands into clean punctuation.
 * Detects trailing or standalone "undo" command so the caller can revert the last insert.
 */
export function applyDictationVoiceCommands(raw: string): DictationCommandResult {
  const trimmed = (raw || '').trim();
  if (!trimmed) return { text: '', undoRequested: false };

  // Standalone "undo" or "undo that" triggers revert of previous dictation chunk
  if (/^(?:undo(?:\s+that)?|scratch\s+that)[.!?]*$/i.test(trimmed)) {
    return { text: '', undoRequested: true };
  }

  let out = trimmed;
  for (const [re, repl] of VOICE_COMMAND_RULES) {
    out = out.replace(re, repl);
  }

  // Clean spacing around punctuation marks and newlines
  out = out
    .replace(/[ \t]+([,.;:!?])/g, '$1')
    .replace(/([,.;:!?])([^\s\n"'”)\]])/g, '$1 $2')
    .replace(/[ \t]*\n[ \t]*/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/[ \t]{2,}/g, ' ')
    .trim();

  // Capitalize first letter after sentence-ending punctuation or paragraph break
  out = out.replace(/(^|[.!?]\s+|\n\n)([a-z])/g, (_m, prefix: string, ch: string) => `${prefix}${ch.toUpperCase()}`);

  return { text: out, undoRequested: false };
}

export interface DictationUndoRecord {
  target: HTMLElement;
  kind: 'input' | 'contenteditable';
  prevValue?: string;
  prevSelStart?: number;
  prevSelEnd?: number;
  prevHtml?: string;
}

/**
 * Insert dictated text cleanly at the active cursor position inside an `<input>`, `<textarea>`,
 * or `contenteditable` editor (Juno Word / Slides), returning an undo snapshot.
 */
export function insertTextAtEditableTarget(
  target: HTMLElement | null,
  text: string,
  savedRange?: Range | null
): { inserted: boolean; undoRecord: DictationUndoRecord | null } {
  if (!target || !target.isConnected || !text) {
    return { inserted: false, undoRecord: null };
  }

  if (target instanceof HTMLTextAreaElement || target instanceof HTMLInputElement) {
    const type = (target instanceof HTMLInputElement ? target.type : 'text').toLowerCase();
    if (
      target instanceof HTMLInputElement &&
      !['text', 'search', 'url', 'email', 'tel', ''].includes(type)
    ) {
      return { inserted: false, undoRecord: null };
    }
    const prevValue = target.value;
    const start = target.selectionStart ?? prevValue.length;
    const end = target.selectionEnd ?? prevValue.length;
    const needLeadSpace = start > 0 && !/[\s\n([{"']$/.test(prevValue.slice(0, start)) && !/^[,.;:!?\n]/.test(text);
    const payload = needLeadSpace ? ` ${text}` : text;

    target.focus();
    target.value = prevValue.slice(0, start) + payload + prevValue.slice(end);
    const nextPos = start + payload.length;
    try {
      target.setSelectionRange(nextPos, nextPos);
    } catch {
      // ignore non-selectable input types
    }
    target.dispatchEvent(new Event('input', { bubbles: true }));
    return {
      inserted: true,
      undoRecord: {
        target,
        kind: 'input',
        prevValue,
        prevSelStart: start,
        prevSelEnd: end
      }
    };
  }

  if (target.isContentEditable) {
    const prevHtml = target.innerHTML;
    target.focus();
    const sel = window.getSelection();
    // Restore the last saved caret/selection range inside this contenteditable if focus left it
    if (sel && savedRange && target.contains(savedRange.commonAncestorContainer)) {
      try {
        sel.removeAllRanges();
        sel.addRange(savedRange.cloneRange());
      } catch {
        // ignore stale range
      }
    }
    let inserted = false;
    if (sel && sel.rangeCount > 0 && target.contains(sel.anchorNode)) {
      try {
        const ok = document.execCommand('insertText', false, text);
        if (ok) inserted = true;
      } catch {
        inserted = false;
      }
      if (!inserted) {
        const range = sel.getRangeAt(0);
        range.deleteContents();
        const node = document.createTextNode(text);
        range.insertNode(node);
        range.setStartAfter(node);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
        inserted = true;
      }
    } else {
      // Append cleanly at end of contenteditable if caret was never placed
      const p = document.createElement('p');
      p.textContent = text;
      target.appendChild(p);
      inserted = true;
    }
    target.dispatchEvent(new Event('input', { bubbles: true }));
    return {
      inserted,
      undoRecord: {
        target,
        kind: 'contenteditable',
        prevHtml
      }
    };
  }

  return { inserted: false, undoRecord: null };
}

export function revertDictationUndoRecord(rec: DictationUndoRecord | null): boolean {
  if (!rec || !rec.target.isConnected) return false;
  if (rec.kind === 'input' && (rec.target instanceof HTMLTextAreaElement || rec.target instanceof HTMLInputElement)) {
    rec.target.focus();
    rec.target.value = rec.prevValue ?? '';
    try {
      rec.target.setSelectionRange(rec.prevSelStart ?? 0, rec.prevSelEnd ?? 0);
    } catch {
      // ignore
    }
    rec.target.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  }
  if (rec.kind === 'contenteditable' && rec.target.isContentEditable) {
    rec.target.focus();
    rec.target.innerHTML = rec.prevHtml ?? '';
    rec.target.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  }
  return false;
}

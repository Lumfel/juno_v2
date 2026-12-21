/**
 * Shared DOM Text-Offset Mapper, CSS Custom Highlight Painter & Hover Hit-Tester.
 *
 * Maps exact backend character offsets (`GrammarFinding.start..end`) to live `Range` objects
 * inside a `contenteditable` element without mutating the DOM or breaking cursor/undo behavior.
 */

import type { GrammarCategory, GrammarFinding } from './bridge';

export interface TextSegment {
  node: Text;
  start: number;
  end: number;
}

const BLOCK_TAGS = new Set(['P', 'DIV', 'H1', 'H2', 'H3', 'LI', 'BLOCKQUOTE', 'TR']);

export function extractEditorSegments(root: HTMLElement): { text: string; segments: TextSegment[] } {
  const segments: TextSegment[] = [];
  let text = '';

  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const val = node.nodeValue ?? '';
      if (val.length > 0) {
        const start = text.length;
        text += val;
        segments.push({ node: node as Text, start, end: text.length });
      }
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const el = node as HTMLElement;
    if (el.tagName === 'BR') {
      text += '\n';
      return;
    }
    const isBlock = el !== root && BLOCK_TAGS.has(el.tagName);
    if (isBlock && text.length > 0 && !text.endsWith('\n')) {
      text += '\n';
    }
    for (const child of Array.from(el.childNodes)) {
      walk(child);
    }
    if (isBlock && text.length > 0 && !text.endsWith('\n')) {
      text += '\n';
    }
  };

  walk(root);
  return { text, segments };
}

export function makeRangeForOffsets(segments: TextSegment[], start: number, end: number): Range | null {
  if (start < 0 || end <= start) return null;
  let startNode: Text | null = null;
  let startOffset = 0;
  let endNode: Text | null = null;
  let endOffset = 0;

  for (const seg of segments) {
    if (!startNode && start >= seg.start && start < seg.end) {
      startNode = seg.node;
      startOffset = Math.min(seg.node.length, Math.max(0, start - seg.start));
    }
    if (end > seg.start && end <= seg.end) {
      endNode = seg.node;
      endOffset = Math.min(seg.node.length, Math.max(0, end - seg.start));
      break;
    }
  }
  if (!startNode || !endNode) return null;
  try {
    const r = document.createRange();
    r.setStart(startNode, startOffset);
    r.setEnd(endNode, endOffset);
    return r;
  } catch {
    return null;
  }
}

export function clearGrammarHighlights(): void {
  const hl = (globalThis as unknown as { CSS?: { highlights?: Map<string, unknown> } }).CSS?.highlights;
  if (!hl) return;
  hl.delete('juno-spelling');
  hl.delete('juno-grammar');
  hl.delete('juno-style');
  hl.delete('juno-dialect');
  hl.delete('juno-hover-focus');
}

export function paintGrammarHighlights(
  root: HTMLElement | null,
  findings: GrammarFinding[],
  focusedFindingId: string | null = null
): void {
  clearGrammarHighlights();
  if (!root) return;
  const cssHl = (globalThis as unknown as { CSS?: { highlights?: Map<string, unknown> } }).CSS?.highlights;
  const HighlightCtor = (globalThis as unknown as { Highlight?: new (...ranges: Range[]) => unknown }).Highlight;
  if (!cssHl || !HighlightCtor) return;

  const { segments } = extractEditorSegments(root);
  const buckets: Record<GrammarCategory, Range[]> = {
    spelling: [],
    grammar: [],
    style: [],
    dialect: []
  };
  let focusRange: Range | null = null;

  for (const f of findings) {
    const r = makeRangeForOffsets(segments, f.start, f.end);
    if (!r) continue;
    buckets[f.category].push(r);
    if (focusedFindingId && f.id === focusedFindingId) {
      focusRange = r;
    }
  }

  (Object.keys(buckets) as GrammarCategory[]).forEach((cat) => {
    if (buckets[cat].length > 0) {
      cssHl.set(`juno-${cat}`, new HighlightCtor(...buckets[cat]));
    }
  });

  if (focusRange) {
    cssHl.set('juno-hover-focus', new HighlightCtor(focusRange));
  }
}

/**
 * Hit-test the user's pointer `(clientX, clientY)` against every active finding's rendered
 * client rects so hovering over ANY underlined phrase pops `HoverDiffCard` smoothly.
 */
export function findHoveredFindingAtPoint(
  root: HTMLElement,
  findings: GrammarFinding[],
  clientX: number,
  clientY: number
): { finding: GrammarFinding; rect: DOMRect } | null {
  if (!findings.length) return null;
  const { segments } = extractEditorSegments(root);
  const pad = 3;

  for (const f of findings) {
    const range = makeRangeForOffsets(segments, f.start, f.end);
    if (!range) continue;
    const rects = range.getClientRects();
    for (let i = 0; i < rects.length; i++) {
      const rect = rects[i];
      if (
        rect.width > 0 &&
        rect.height > 0 &&
        clientX >= rect.left - pad &&
        clientX <= rect.right + pad &&
        clientY >= rect.top - pad &&
        clientY <= rect.bottom + pad
      ) {
        return { finding: f, rect };
      }
    }
  }
  return null;
}

export function computeCardAnchor(rect: DOMRect, cardWidth = 370, cardHeight = 215): { x: number; y: number } {
  const x = Math.max(12, Math.min(window.innerWidth - cardWidth - 12, rect.left));
  const preferBelow = rect.bottom + 10 + cardHeight <= window.innerHeight - 12;
  const y = preferBelow
    ? rect.bottom + 8
    : Math.max(54, rect.top - cardHeight - 8);
  return { x, y };
}

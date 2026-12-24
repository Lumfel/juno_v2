/**
 * Strict allowlist HTML sanitizer & escapers for Juno Word Pro (`C-01` XSS defense).
 *
 * - Strips `<script>`, `<style>`, `<iframe>`, `<object>`, `<embed>`, `<svg>`, `<math>`,
 *   and all `on*` event attributes.
 * - Restricts `<img src>` strictly to local `/gallery/` or `/media/` (zero external beacons).
 * - Restricts `<a href>` strictly to `http://`, `https://`, `mailto:`, or `#` (blocks `javascript:`).
 * - Allowlists safe inline CSS properties while rejecting `url(...)` / `expression(...)`.
 */

const BLOCKED_TAGS = new Set([
  'SCRIPT',
  'STYLE',
  'IFRAME',
  'OBJECT',
  'EMBED',
  'APPLET',
  'SVG',
  'MATH',
  'TEMPLATE',
  'NOSCRIPT',
  'FORM',
  'TEXTAREA',
  'SELECT',
  'BUTTON',
  'LINK',
  'META',
  'BASE'
]);

const ALLOWED_TAGS = new Set([
  'P',
  'BR',
  'DIV',
  'SPAN',
  'H1',
  'H2',
  'H3',
  'H4',
  'STRONG',
  'B',
  'EM',
  'I',
  'U',
  'S',
  'DEL',
  'STRIKE',
  'SUB',
  'SUP',
  'BLOCKQUOTE',
  'PRE',
  'CODE',
  'UL',
  'OL',
  'LI',
  'TABLE',
  'THEAD',
  'TBODY',
  'TFOOT',
  'TR',
  'TH',
  'TD',
  'FIGURE',
  'FIGCAPTION',
  'IMG',
  'A',
  'HR',
  'INPUT',
  'FONT'
]);

const SAFE_CSS_PROPS = new Set([
  'color',
  'background-color',
  'font-family',
  'font-size',
  'font-weight',
  'font-style',
  'text-decoration',
  'text-align',
  'margin-left',
  'padding-left',
  'width',
  'line-height'
]);

export function escapeHtml(raw: string): string {
  return String(raw ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function isSafeHref(raw: string): boolean {
  const cleaned = String(raw ?? '')
    .replace(/[\u0000-\u001F\u007F\s]+/g, '')
    .toLowerCase();
  return (
    cleaned.startsWith('http://') ||
    cleaned.startsWith('https://') ||
    cleaned.startsWith('mailto:') ||
    cleaned.startsWith('#')
  );
}

export function isSafeLocalImgSrc(raw: string): boolean {
  const cleaned = String(raw ?? '').trim();
  if (!cleaned || cleaned.includes('..') || cleaned.includes('\\')) return false;
  return /^\/(?:gallery|media)\/[A-Za-z0-9._%-]+$/.test(cleaned);
}

const HEX_COLOR_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;
const RGB_COLOR_RE =
  /^rgba?\(\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\s*,\s*(?:0|1|0?\.\d+))?\s*\)$/;

export function sanitizeCssColor(raw: unknown, fallback = ''): string {
  const cleaned = String(raw ?? '').trim();
  if (!cleaned || cleaned.length > 64) return fallback;
  if (cleaned.toLowerCase() === 'transparent') return 'transparent';
  if (HEX_COLOR_RE.test(cleaned)) return cleaned;
  if (RGB_COLOR_RE.test(cleaned)) return cleaned;
  return fallback;
}

function sanitizeInlineStyle(styleText: string): string {
  const safeDecls: string[] = [];
  for (const part of styleText.split(';')) {
    const idx = part.indexOf(':');
    if (idx === -1) continue;
    const prop = part.slice(0, idx).trim().toLowerCase();
    const val = part.slice(idx + 1).trim();
    if (!SAFE_CSS_PROPS.has(prop) || !val) continue;
    const lowVal = val.toLowerCase();
    if (
      lowVal.includes('url(') ||
      lowVal.includes('expression(') ||
      lowVal.includes('javascript:') ||
      lowVal.includes('vbscript:') ||
      lowVal.includes('@import')
    ) {
      continue;
    }
    safeDecls.push(`${prop}: ${val}`);
  }
  return safeDecls.join('; ');
}

function sanitizeClasses(cls: string): string {
  return cls
    .split(/\s+/)
    .filter((tok) => /^[A-Za-z0-9_-]+$/.test(tok))
    .join(' ');
}

function cleanNode(node: Node, outDoc: Document): Node | null {
  if (node.nodeType === Node.TEXT_NODE) {
    return outDoc.createTextNode(node.textContent ?? '');
  }
  if (node.nodeType !== Node.ELEMENT_NODE) {
    return null;
  }

  const el = node as HTMLElement;
  const tag = el.tagName.toUpperCase();
  if (BLOCKED_TAGS.has(tag)) {
    return null;
  }

  if (!ALLOWED_TAGS.has(tag)) {
    // Unwrap disallowed benign containers (e.g. <section>, <article>) while sanitizing children
    const frag = outDoc.createDocumentFragment();
    for (const child of Array.from(el.childNodes)) {
      const cleaned = cleanNode(child, outDoc);
      if (cleaned) frag.appendChild(cleaned);
    }
    return frag;
  }

  if (tag === 'INPUT' && (el.getAttribute('type') || '').toLowerCase() !== 'checkbox') {
    return null;
  }

  const outEl = outDoc.createElement(tag.toLowerCase());

  const cls = el.getAttribute('class');
  if (cls) {
    const safeCls = sanitizeClasses(cls);
    if (safeCls) outEl.setAttribute('class', safeCls);
  }

  const style = el.getAttribute('style');
  if (style) {
    const safeStyle = sanitizeInlineStyle(style);
    if (safeStyle) outEl.setAttribute('style', safeStyle);
  }

  if (tag === 'A') {
    const href = el.getAttribute('href') || '';
    if (isSafeHref(href)) {
      outEl.setAttribute('href', href.trim());
      outEl.setAttribute('target', '_blank');
      outEl.setAttribute('rel', 'noopener noreferrer');
    }
  } else if (tag === 'IMG') {
    const src = el.getAttribute('src') || '';
    if (!isSafeLocalImgSrc(src)) return null;
    outEl.setAttribute('src', src.trim());
    const alt = el.getAttribute('alt');
    if (alt) outEl.setAttribute('alt', alt.slice(0, 240));
    const dw = el.getAttribute('data-w');
    if (dw && /^\d{1,3}$/.test(dw)) {
      const n = Math.max(10, Math.min(100, Number(dw)));
      outEl.setAttribute('data-w', String(n));
    }
  } else if (tag === 'FIGURE') {
    const align = (el.getAttribute('data-align') || '').toLowerCase();
    if (align === 'left' || align === 'center' || align === 'right') {
      outEl.setAttribute('data-align', align);
    }
  } else if (tag === 'SUP') {
    const fn = el.getAttribute('data-fn');
    if (fn) outEl.setAttribute('data-fn', fn.slice(0, 500));
    const title = el.getAttribute('title');
    if (title) outEl.setAttribute('title', title.slice(0, 500));
  } else if (tag === 'HR') {
    if ((el.getAttribute('data-page-break') || '').toLowerCase() === 'true') {
      outEl.setAttribute('data-page-break', 'true');
    }
  } else if (tag === 'INPUT') {
    outEl.setAttribute('type', 'checkbox');
    if (el.hasAttribute('checked')) outEl.setAttribute('checked', 'checked');
  } else if (tag === 'TD' || tag === 'TH') {
    const cs = el.getAttribute('colspan');
    if (cs && /^\d{1,2}$/.test(cs)) {
      const n = Math.max(1, Math.min(12, Number(cs)));
      if (n > 1) outEl.setAttribute('colspan', String(n));
    }
    const rs = el.getAttribute('rowspan');
    if (rs && /^\d{1,2}$/.test(rs)) {
      const n = Math.max(1, Math.min(12, Number(rs)));
      if (n > 1) outEl.setAttribute('rowspan', String(n));
    }
  } else if (tag === 'H1' || tag === 'H2' || tag === 'H3') {
    const anc = (el.getAttribute('data-juno-anchor') || '').trim();
    if (anc && /^[A-Za-z0-9_-]{2,48}$/.test(anc)) {
      outEl.setAttribute('data-juno-anchor', anc);
    }
  } else if (tag === 'DIV') {
    if ((el.getAttribute('data-juno-toc') || '').toLowerCase() === 'true') {
      outEl.setAttribute('data-juno-toc', 'true');
    }
    const lang = (el.getAttribute('data-lang') || '').trim();
    if (lang && /^[A-Za-z0-9_+.# -]{1,24}$/.test(lang)) {
      outEl.setAttribute('data-lang', lang);
    }
  } else if (tag === 'FONT') {
    const col = (el.getAttribute('color') || '').trim();
    if (/^#[0-9a-fA-F]{3,6}$/.test(col)) outEl.setAttribute('color', col);
    const face = (el.getAttribute('face') || '').trim();
    if (/^[A-Za-z0-9 ,'"-]+$/.test(face)) outEl.setAttribute('face', face);
  }

  for (const child of Array.from(el.childNodes)) {
    const cleaned = cleanNode(child, outDoc);
    if (cleaned) outEl.appendChild(cleaned);
  }
  return outEl;
}

export function sanitizeDocumentHtml(rawHtml: string): string {
  if (!rawHtml || typeof DOMParser === 'undefined') return '';
  const parser = new DOMParser();
  const parsed = parser.parseFromString(rawHtml, 'text/html');
  const outDoc = document.implementation.createHTMLDocument('');
  const container = outDoc.createElement('div');
  for (const child of Array.from(parsed.body.childNodes)) {
    const cleaned = cleanNode(child, outDoc);
    if (cleaned) container.appendChild(cleaned);
  }
  return container.innerHTML;
}

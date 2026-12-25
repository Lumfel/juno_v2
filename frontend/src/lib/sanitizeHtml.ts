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
  'INS',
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
  'margin-top',
  'margin-bottom',
  'padding-left',
  'padding-right',
  'text-indent',
  'width',
  'height',
  'min-width',
  'line-height',
  'clip-path',
  'transform',
  'filter',
  'left',
  'top',
  'z-index'
]);

const CLIP_PATH_INSET_RE =
  /^(?:inset\(\s*\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%\s+\d{1,2}(?:\.\d+)?%(?:\s+round\s+\d{1,3}px)?\s*\)|ellipse\([0-9.% a-z]+\)|polygon\([0-9.%, ]+\))$/i;
const SAFE_TRANSFORM_RE =
  /^(?:(?:rotate\(-?\d{1,3}(?:\.\d+)?deg\)|scaleX\(-?1\)|scaleY\(-?1\)|scale\(-?1,\s*-?1\)|translate3d\(-?\d{1,4}(?:\.\d+)?px,\s*-?\d{1,4}(?:\.\d+)?px,\s*0(?:px)?\))\s*){1,4}$/i;
const SAFE_FILTER_RE = /^(?:none|(?:(?:brightness|contrast|grayscale|sepia|opacity)\(\d{1,3}%\)\s*){1,5})$/i;
const SAFE_ZINDEX_RE = /^-?\d{1,3}$/;
const IMG_WRAP_MODES = new Set([
  'inline',
  'square',
  'square_left',
  'square_right',
  'tight',
  'through',
  'top_bottom',
  'behind',
  'in_front'
]);
const IMG_FILTER_MODES = new Set(['none', 'grayscale', 'sepia', 'washout']);
const IMG_STYLE_MODES = new Set(['none', 'rounded', 'shadow', 'glass', 'border']);
const IMG_CROP_SHAPES = new Set(['rect', 'rounded', 'circle', 'diamond', 'hexagon', 'pill', 'triangle']);
const CROP_ATTR_RE = /^\d{1,2},\d{1,2},\d{1,2},\d{1,2}$/;
const PTABS_ATTR_RE =
  /^(?:\d{1,2}(?:\.\d{1,2})?:(?:left|center|right))(?:,\d{1,2}(?:\.\d{1,2})?:(?:left|center|right)){0,15}$/;
const SAFE_ID_ATTR_RE = /^[A-Za-z0-9_-]{2,48}$/;
const TABLE_FORMULA_RE = /^=(?:SUM|AVG|COUNT)\((?:ABOVE|LEFT)\)$/i;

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

const ENCODED_TRAVERSAL_RE = /%2e|%2f|%5c/i;

export function isSafeLocalImgSrc(raw: string): boolean {
  const cleaned = String(raw ?? '').trim();
  if (!cleaned || cleaned.includes('..') || cleaned.includes('\\') || ENCODED_TRAVERSAL_RE.test(cleaned)) {
    return false;
  }
  return /^\/(?:gallery|media)\/[A-Za-z0-9._%-]+$/.test(cleaned);
}

export function isSafeLocalAssetUrl(raw: unknown): boolean {
  const cleaned = String(raw ?? '').trim();
  if (!cleaned || cleaned.includes('..') || cleaned.includes('\\') || ENCODED_TRAVERSAL_RE.test(cleaned)) {
    return false;
  }
  return /^\/(?:media|gallery|receipts)\/[A-Za-z0-9._%-]+$/.test(cleaned);
}

const SAFE_CSS_GRADIENT_RE =
  /^(?:repeating-)?(?:linear|radial|conic)-gradient\(\s*[A-Za-z0-9#(),.%\s+-]+\)$/i;

export function sanitizeCssGradient(raw: unknown): string {
  const cleaned = String(raw ?? '').trim();
  if (!cleaned || cleaned.length > 320) return '';
  const low = cleaned.toLowerCase();
  if (low.includes('url(') || low.includes('expression(') || low.includes('image-set(') || cleaned.includes('\\')) {
    return '';
  }
  return SAFE_CSS_GRADIENT_RE.test(cleaned) ? cleaned : '';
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

const SAFE_LEN_RE = /^(?:0|-?\d+(?:\.\d+)?(?:px|pt|em|rem|%|in|cm|mm)|auto)$/i;
const SAFE_FONT_FAMILY_VAL_RE = /^[A-Za-z0-9 _,'"-]{1,120}$/;
const SAFE_FONT_WEIGHT_RE = /^(?:normal|bold|bolder|lighter|[1-9]00)$/i;
const SAFE_FONT_STYLE_RE = /^(?:normal|italic|oblique)$/i;
const SAFE_TEXT_DECOR_RE = /^(?:none|underline|line-through|overline)(?:\s+(?:underline|line-through|overline))*$/i;
const SAFE_TEXT_ALIGN_RE = /^(?:left|right|center|justify|start|end)$/i;
const SAFE_LINE_HEIGHT_RE = /^(?:normal|\d+(?:\.\d+)?(?:px|pt|em|rem|%)?)$/i;

function sanitizeInlineStyle(styleText: string): string {
  const safeDecls: string[] = [];
  for (const part of styleText.split(';')) {
    const idx = part.indexOf(':');
    if (idx === -1) continue;
    const prop = part.slice(0, idx).trim().toLowerCase();
    const val = part.slice(idx + 1).trim();
    if (!SAFE_CSS_PROPS.has(prop) || !val || val.length > 160) continue;
    const lowVal = val.toLowerCase();
    if (
      val.includes('\\') ||
      lowVal.includes('url(') ||
      lowVal.includes('image-set(') ||
      lowVal.includes('expression(') ||
      lowVal.includes('javascript:') ||
      lowVal.includes('vbscript:') ||
      lowVal.includes('@import')
    ) {
      continue;
    }
    if (prop === 'color' || prop === 'background-color') {
      const safeCol = sanitizeCssColor(val, '');
      if (!safeCol) continue;
      safeDecls.push(`${prop}: ${safeCol}`);
      continue;
    }
    if (prop === 'font-family') {
      if (!SAFE_FONT_FAMILY_VAL_RE.test(val)) continue;
    } else if (prop === 'font-weight') {
      if (!SAFE_FONT_WEIGHT_RE.test(val)) continue;
    } else if (prop === 'font-style') {
      if (!SAFE_FONT_STYLE_RE.test(val)) continue;
    } else if (prop === 'text-decoration') {
      if (!SAFE_TEXT_DECOR_RE.test(val)) continue;
    } else if (prop === 'text-align') {
      if (!SAFE_TEXT_ALIGN_RE.test(val)) continue;
    } else if (prop === 'line-height') {
      if (!SAFE_LINE_HEIGHT_RE.test(val)) continue;
    } else if (prop === 'clip-path') {
      if (!CLIP_PATH_INSET_RE.test(val)) continue;
    } else if (prop === 'transform') {
      if (!SAFE_TRANSFORM_RE.test(val)) continue;
    } else if (prop === 'filter') {
      if (!SAFE_FILTER_RE.test(val)) continue;
    } else if (prop === 'z-index') {
      if (!SAFE_ZINDEX_RE.test(val)) continue;
    } else {
      // font-size, margin-*, padding-*, text-indent, width, height, min-width, left, top
      if (!SAFE_LEN_RE.test(val)) continue;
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
    for (const pxAttr of ['data-w-px', 'data-h-px'] as const) {
      const pv = (el.getAttribute(pxAttr) || '').trim();
      if (/^\d{1,4}$/.test(pv)) {
        outEl.setAttribute(pxAttr, String(Math.max(24, Math.min(2400, Number(pv)))));
      }
    }
    const drot = (el.getAttribute('data-rot') || '').trim();
    if (/^-?\d{1,3}$/.test(drot)) {
      outEl.setAttribute('data-rot', String(Math.max(-360, Math.min(360, Number(drot)))));
    }
    for (const bAttr of ['data-flip-h', 'data-flip-v'] as const) {
      if ((el.getAttribute(bAttr) || '').trim().toLowerCase() === 'true') {
        outEl.setAttribute(bAttr, 'true');
      }
    }
    const dlr = (el.getAttribute('data-lock-ratio') || '').trim().toLowerCase();
    if (dlr === 'true' || dlr === 'false') outEl.setAttribute('data-lock-ratio', dlr);
    const df = (el.getAttribute('data-filter') || '').trim().toLowerCase();
    if (IMG_FILTER_MODES.has(df)) outEl.setAttribute('data-filter', df);
    for (const bcAttr of ['data-brightness', 'data-contrast'] as const) {
      const bcv = (el.getAttribute(bcAttr) || '').trim();
      if (/^\d{1,3}$/.test(bcv)) {
        outEl.setAttribute(bcAttr, String(Math.max(40, Math.min(180, Number(bcv)))));
      }
    }
    const dst = (el.getAttribute('data-img-style') || '').trim().toLowerCase();
    if (IMG_STYLE_MODES.has(dst)) outEl.setAttribute('data-img-style', dst);
    const dcs = (el.getAttribute('data-crop-shape') || '').trim().toLowerCase();
    if (IMG_CROP_SHAPES.has(dcs)) outEl.setAttribute('data-crop-shape', dcs);
    const dlink = (el.getAttribute('data-link') || '').trim();
    if (dlink && isSafeHref(dlink)) outEl.setAttribute('data-link', dlink.slice(0, 500));
    const dcrop = (el.getAttribute('data-crop') || '').trim();
    if (CROP_ATTR_RE.test(dcrop)) {
      const vals = dcrop.split(',').map((x) => Math.max(0, Math.min(45, Number(x))));
      if (vals[0] + vals[2] <= 80 && vals[1] + vals[3] <= 80) {
        outEl.setAttribute('data-crop', vals.join(','));
      }
    }
  } else if (tag === 'FIGURE') {
    const align = (el.getAttribute('data-align') || '').toLowerCase();
    if (align === 'left' || align === 'center' || align === 'right') {
      outEl.setAttribute('data-align', align);
    }
    const wr = (el.getAttribute('data-wrap') || '').toLowerCase();
    if (IMG_WRAP_MODES.has(wr)) {
      outEl.setAttribute('data-wrap', wr);
    }
    for (const coordAttr of ['data-x', 'data-y'] as const) {
      const cv = (el.getAttribute(coordAttr) || '').trim();
      if (/^-?\d{1,4}(?:\.\d+)?$/.test(cv)) {
        const n = Math.round(Math.max(-2000, Math.min(2000, Number(cv))) * 10) / 10;
        outEl.setAttribute(coordAttr, String(n));
      }
    }
    const dz = (el.getAttribute('data-z') || '').trim();
    if (/^-?\d{1,3}$/.test(dz)) {
      outEl.setAttribute('data-z', String(Math.max(-10, Math.min(100, Number(dz)))));
    }
    const fid = (el.getAttribute('data-juno-fid') || '').trim();
    if (fid && SAFE_ID_ATTR_RE.test(fid)) {
      outEl.setAttribute('data-juno-fid', fid);
    }
  } else if (tag === 'FIGCAPTION') {
    const ck = (el.getAttribute('data-caption-kind') || '').toLowerCase();
    if (ck === 'figure' || ck === 'table') outEl.setAttribute('data-caption-kind', ck);
    const cid = (el.getAttribute('data-caption-id') || '').trim();
    if (cid && SAFE_ID_ATTR_RE.test(cid)) outEl.setAttribute('data-caption-id', cid);
    const cnum = (el.getAttribute('data-caption-num') || '').trim();
    if (/^\d{1,3}$/.test(cnum)) outEl.setAttribute('data-caption-num', String(Math.max(1, Math.min(999, Number(cnum)))));
  } else if (tag === 'P' || tag === 'LI' || tag === 'BLOCKQUOTE') {
    const ck = (el.getAttribute('data-caption-kind') || '').toLowerCase();
    if (ck === 'figure' || ck === 'table') outEl.setAttribute('data-caption-kind', ck);
    const cid = (el.getAttribute('data-caption-id') || '').trim();
    if (cid && SAFE_ID_ATTR_RE.test(cid)) outEl.setAttribute('data-caption-id', cid);
    const cnum = (el.getAttribute('data-caption-num') || '').trim();
    if (/^\d{1,3}$/.test(cnum)) outEl.setAttribute('data-caption-num', String(Math.max(1, Math.min(999, Number(cnum)))));
    for (const pAttr of ['data-p-left', 'data-p-first', 'data-p-hang', 'data-p-right'] as const) {
      const pv = (el.getAttribute(pAttr) || '').trim();
      if (pv) {
        const fval = Number(pv);
        if (Number.isFinite(fval)) {
          outEl.setAttribute(pAttr, String(Math.round(Math.max(0, Math.min(3.5, fval)) * 100) / 100));
        }
      }
    }
    const ptabs = (el.getAttribute('data-p-tabs') || '').trim().toLowerCase();
    if (ptabs && PTABS_ATTR_RE.test(ptabs)) {
      outEl.setAttribute('data-p-tabs', ptabs);
    }
    for (const pgAttr of ['data-keep-next', 'data-keep-lines', 'data-widow-ctrl'] as const) {
      if ((el.getAttribute(pgAttr) || '').trim().toLowerCase() === 'true') {
        outEl.setAttribute(pgAttr, 'true');
      }
    }
  } else if (tag === 'TABLE') {
    if ((el.getAttribute('data-repeat-header') || '').trim().toLowerCase() === 'true') {
      outEl.setAttribute('data-repeat-header', 'true');
    }
  } else if (tag === 'INS' || tag === 'DEL') {
    const auth = (el.getAttribute('data-author') || '').replace(/\u0000/g, '').trim().slice(0, 80);
    if (auth) outEl.setAttribute('data-author', auth);
    const ts = (el.getAttribute('data-ts') || '').replace(/\u0000/g, '').trim().slice(0, 40);
    if (ts) outEl.setAttribute('data-ts', ts);
    const ttl = (el.getAttribute('title') || '').replace(/\u0000/g, '').trim().slice(0, 140);
    if (ttl) outEl.setAttribute('title', ttl);
  } else if (tag === 'SPAN') {
    const ta = (el.getAttribute('data-tab-align') || '').toLowerCase();
    if (ta === 'left' || ta === 'center' || ta === 'right') {
      outEl.setAttribute('data-tab-align', ta);
    }
    const sbn = (el.getAttribute('data-sb-node-id') || '').trim();
    if (sbn && SAFE_ID_ATTR_RE.test(sbn)) {
      outEl.setAttribute('data-sb-node-id', sbn);
    }
    const idxEntry = (el.getAttribute('data-index-entry') || '').replace(/\u0000/g, '').trim().slice(0, 100);
    if (idxEntry) outEl.setAttribute('data-index-entry', idxEntry);
    const toaCat = (el.getAttribute('data-toa-cat') || '').trim();
    if (toaCat === 'Cases' || toaCat === 'Statutes' || toaCat === 'Rules') {
      outEl.setAttribute('data-toa-cat', toaCat);
    }
    const toaCite = (el.getAttribute('data-toa-cite') || '').replace(/\u0000/g, '').trim().slice(0, 140);
    if (toaCite) outEl.setAttribute('data-toa-cite', toaCite);
    const qp = (el.getAttribute('data-qp') || '').trim().toLowerCase();
    if (qp === 'author' || qp === 'title' || qp === 'date' || qp === 'wordcount') {
      outEl.setAttribute('data-qp', qp);
    }
    if (sbn || idxEntry || toaCite) {
      const ttl = (el.getAttribute('title') || '').replace(/\u0000/g, '').trim().slice(0, 140);
      if (ttl) outEl.setAttribute('title', ttl);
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
    const df = (el.getAttribute('data-formula') || '').trim().toUpperCase();
    if (df && TABLE_FORMULA_RE.test(df)) {
      outEl.setAttribute('data-formula', df);
    }
  } else if (tag === 'H1' || tag === 'H2' || tag === 'H3') {
    const anc = (el.getAttribute('data-juno-anchor') || '').trim();
    if (anc && /^[A-Za-z0-9_-]{2,48}$/.test(anc)) {
      outEl.setAttribute('data-juno-anchor', anc);
    }
    for (const pgAttr of ['data-keep-next', 'data-keep-lines', 'data-widow-ctrl'] as const) {
      if ((el.getAttribute(pgAttr) || '').trim().toLowerCase() === 'true') {
        outEl.setAttribute(pgAttr, 'true');
      }
    }
  } else if (tag === 'DIV') {
    for (const boolDivAttr of ['data-juno-toc', 'data-juno-lof', 'data-juno-index', 'data-juno-toa', 'data-bib', 'data-signature'] as const) {
      if ((el.getAttribute(boolDivAttr) || '').toLowerCase() === 'true') {
        outEl.setAttribute(boolDivAttr, 'true');
      }
    }
    const tocTpl = (el.getAttribute('data-toc-tpl') || '').trim().toLowerCase();
    if (tocTpl === 'classic' || tocTpl === 'modern' || tocTpl === 'minimal') {
      outEl.setAttribute('data-toc-tpl', tocTpl);
    }
    const saKind = (el.getAttribute('data-smartart') || '').trim().toLowerCase();
    if (saKind === 'process' || saKind === 'cycle' || saKind === 'hierarchy' || saKind === 'list') {
      outEl.setAttribute('data-smartart', saKind);
    }
    const waKind = (el.getAttribute('data-wordart') || '').trim().toLowerCase();
    if (waKind === 'editorial' || waKind === 'gradient' || waKind === 'outline' || waKind === 'glass') {
      outEl.setAttribute('data-wordart', waKind);
    }
    const lang = (el.getAttribute('data-lang') || '').trim();
    if (lang && /^[A-Za-z0-9_+.# -]{1,24}$/.test(lang)) {
      outEl.setAttribute('data-lang', lang);
    }
    const secId = (el.getAttribute('data-section-id') || '').trim();
    if (secId && /^[A-Za-z0-9_-]{2,48}$/.test(secId)) {
      outEl.setAttribute('data-section-id', secId);
    }
    const bt = (el.getAttribute('data-break-type') || '').trim().toLowerCase();
    if (bt === 'next_page' || bt === 'continuous') {
      outEl.setAttribute('data-break-type', bt);
    }
    if ((el.getAttribute('class') || '').split(/\s+/).includes('doc-section-break')) {
      outEl.setAttribute('contenteditable', 'false');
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

const HF_ALLOWED_TAGS = new Set(['B', 'STRONG', 'I', 'EM', 'U', 'BR', 'SPAN', 'FONT', 'DIV', 'P']);
const HF_FONT_FAMILY_RE = /^[A-Za-z0-9 ,_-]{1,80}$/;
const HF_FONT_SIZE_RE = /^(\d{1,2}(?:\.\d)?)(pt|px)$/i;

export function sanitizeHfFontFamily(raw: unknown): string {
  const cleaned = String(raw ?? '')
    .trim()
    .replace(/['"]/g, '')
    .replace(/[^A-Za-z0-9 ,_-]/g, '')
    .trim();
  return HF_FONT_FAMILY_RE.test(cleaned) ? cleaned : '';
}

function sanitizeHfInlineStyle(styleText: string): string {
  const safeDecls: string[] = [];
  for (const part of styleText.split(';')) {
    const idx = part.indexOf(':');
    if (idx === -1) continue;
    const prop = part.slice(0, idx).trim().toLowerCase();
    const val = part.slice(idx + 1).trim();
    if (!val) continue;
    const low = val.toLowerCase();
    if (
      low.includes('url(') ||
      low.includes('expression(') ||
      low.includes('javascript:') ||
      low.includes('vbscript:') ||
      low.includes('@import')
    ) {
      continue;
    }
    if (prop === 'color') {
      const c = sanitizeCssColor(val, '');
      if (c && c !== 'transparent') safeDecls.push(`color: ${c}`);
    } else if (prop === 'font-family') {
      const ff = sanitizeHfFontFamily(val);
      if (ff) safeDecls.push(`font-family: ${ff}`);
    } else if (prop === 'font-size') {
      const m = HF_FONT_SIZE_RE.exec(val);
      if (m) {
        const num = Number(m[1]);
        const unit = m[2].toLowerCase();
        if ((unit === 'pt' && num >= 7 && num <= 28) || (unit === 'px' && num >= 9 && num <= 38)) {
          safeDecls.push(`font-size: ${m[1]}${unit}`);
        }
      }
    } else if (prop === 'font-weight' && (low === 'normal' || low === 'bold' || low === '600' || low === '700')) {
      safeDecls.push(`font-weight: ${low}`);
    } else if (prop === 'font-style' && (low === 'normal' || low === 'italic')) {
      safeDecls.push(`font-style: ${low}`);
    } else if (prop === 'text-decoration' && (low === 'none' || low === 'underline')) {
      safeDecls.push(`text-decoration: ${low}`);
    }
  }
  return safeDecls.join('; ');
}

function cleanHfNode(node: Node, outDoc: Document): Node | null {
  if (node.nodeType === Node.TEXT_NODE) {
    return outDoc.createTextNode(node.textContent || '');
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return null;
  const el = node as HTMLElement;
  const tag = el.tagName.toUpperCase();
  if (BLOCKED_TAGS.has(tag)) return null;
  if (!HF_ALLOWED_TAGS.has(tag)) {
    const frag = outDoc.createDocumentFragment();
    for (const child of Array.from(el.childNodes)) {
      const c = cleanHfNode(child, outDoc);
      if (c) frag.appendChild(c);
    }
    return frag;
  }
  const outEl = outDoc.createElement(tag.toLowerCase());
  const styleRaw = el.getAttribute('style');
  if (styleRaw) {
    const safeCss = sanitizeHfInlineStyle(styleRaw);
    if (safeCss) outEl.setAttribute('style', safeCss);
  }
  if (tag === 'FONT') {
    const c = sanitizeCssColor(el.getAttribute('color') || '', '');
    if (c && c !== 'transparent') outEl.setAttribute('color', c);
    const ff = sanitizeHfFontFamily(el.getAttribute('face') || '');
    if (ff) outEl.setAttribute('face', ff);
  }
  for (const child of Array.from(el.childNodes)) {
    const c = cleanHfNode(child, outDoc);
    if (c) outEl.appendChild(c);
  }
  return outEl;
}

/**
 * Strict allowlist sanitizer for rich Header/Footer contenteditable HTML.
 * Preserves plain text without wrapping tags and strips any XSS/unsafe CSS.
 */
export function sanitizeHfSlotHtml(rawHtml: string): string {
  const txt = String(rawHtml ?? '').replace(/\u0000/g, '').slice(0, 2000);
  if (!txt) return '';
  if (!txt.includes('<') && !txt.includes('>')) return txt;
  if (typeof DOMParser === 'undefined') return escapeHtml(txt);
  const parser = new DOMParser();
  const parsed = parser.parseFromString(txt, 'text/html');
  const outDoc = document.implementation.createHTMLDocument('');
  const container = outDoc.createElement('div');
  for (const child of Array.from(parsed.body.childNodes)) {
    const cleaned = cleanHfNode(child, outDoc);
    if (cleaned) container.appendChild(cleaned);
  }
  return container.innerHTML;
}

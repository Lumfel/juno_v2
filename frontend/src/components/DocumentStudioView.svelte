<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import WordSongwritingMode from './WordSongwritingMode.svelte';
  import WordStoryboardPanel, {
    NODE_TYPE_META,
    normalizeStoryboardGraph,
    type StoryboardGraph,
    type StoryboardNode
  } from './WordStoryboardPanel.svelte';
  import DocumentInspectorDrawer from './word/DocumentInspectorDrawer.svelte';
  import FindReplaceBar from './word/FindReplaceBar.svelte';
  import HeaderFooterRibbon from './word/HeaderFooterRibbon.svelte';
  import VersionHistoryDrawer from './word/VersionHistoryDrawer.svelte';
  import WordRibbon, { type WordRibbonTab } from './word/WordRibbon.svelte';
  import WordRulers from './word/WordRulers.svelte';
  import ColorPalettePicker from './shared/ColorPalettePicker.svelte';
  import ContextMenu, { type ContextMenuItem, type ContextMenuMiniToolbar } from './shared/ContextMenu.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import QuickInsertPalette, { type QuickInsertItem } from './shared/QuickInsertPalette.svelte';
  import SvgIconPickerModal from './shared/SvgIconPickerModal.svelte';
  import type { WordGalleryTemplate } from './shared/TemplateGalleryStrip.svelte';
  import { buildOfflineIconSvg, type OfflineIconDef } from '../lib/offlineIcons';
  import { engineScheduler } from '../lib/engineScheduler';
  import { portal } from '../lib/portal';
  import { escapeHtml, isSafeHref, isSafeLocalImgSrc, sanitizeDocumentHtml } from '../lib/sanitizeHtml';
  import {
    clearGrammarHighlights,
    computeCardAnchor,
    extractEditorSegments,
    findHoveredFindingAtPoint,
    makeRangeForOffsets,
    paintGrammarHighlights
  } from '../lib/grammarHighlight';
  import {
    addPersonalDictionaryWord,
    checkGrammar,
    convertDialect,
    createDocument,
    createDocumentVersion,
    deleteDocument,
    getDocumentExportUrl,
    getGallery,
    importDocxFile,
    listDocuments,
    listDocumentTemplates,
    listDocumentVersions,
    restoreDocumentVersion,
    translateOffline,
    updateDocument,
    uploadDocumentMedia,
    type DialectCode,
    type DocCustomMargins,
    type DocExportFormat,
    type DocHeaderFooter,
    type DocIndents,
    type DocLineSpacing,
    type DocMargins,
    type DocOrientation,
    type DocPageSize,
    type DocPaperStyle,
    type DocumentComment,
    type DocumentTemplate,
    type DocumentVersion,
    type GalleryItem,
    type GrammarCheckResult,
    type GrammarFinding,
    type LangCode,
    type TranslationResult,
    type WordDocument
  } from '../lib/bridge';

  interface Props {
    onAskAi: (promptText: string) => void;
    onNotify: (msg: string) => void;
  }

  interface OutlineHeading {
    id: string;
    level: number;
    text: string;
  }

  let { onAskAi, onNotify }: Props = $props();

  // Mode & Collapsible Sidebars (collapsed by default so paper owns the full viewport)
  let wordMode = $state<'document' | 'storyboard' | 'songwriting'>('document');
  let leftSidebarOpen = $state(false);
  let rightInspectorOpen = $state(false);
  let leftRailTab = $state<'docs' | 'outline'>('docs');
  let ribbonTab = $state<WordRibbonTab>('home');
  let sidebarTab = $state<'grammar' | 'dictionary' | 'translate' | 'comments'>('grammar');
  let focusMode = $state(false);
  let showRuler = $state(true);
  let viewLayout = $state<'single' | 'side_by_side'>('single');
  let zoom = $state(100);

  // Active Document State
  let documents = $state<WordDocument[]>([]);
  let activeDocId = $state<number | null>(null);
  let docTitle = $state('Untitled Document');
  let dialect = $state<DialectCode>('en-US');
  let grammarRegister = $state<'formal' | 'casual'>('formal');
  let ignoredRules = $state<string[]>([]);
  let saveState = $state<'saved' | 'saving' | 'dirty'>('saved');

  // Word Page & Visual Design State
  let pageSize = $state<DocPageSize>('letter');
  let margins = $state<DocMargins>('normal');
  let orientation = $state<DocOrientation>('portrait');
  let paperStyle = $state<DocPaperStyle>('print_white');
  let customPageColor = $state('#ffffff');
  let watermarkText = $state('');
  let columns = $state<1 | 2 | 3>(1);
  let tableStyle = $state<'minimal' | 'striped' | 'executive'>('minimal');
  function makeDefaultHeaderFooter(hdr = '', ftr = ''): DocHeaderFooter {
    return {
      header_left: hdr,
      header_center: '',
      header_right: '',
      footer_left: ftr,
      footer_center: '',
      footer_right: '',
      first_header_left: '',
      first_header_center: '',
      first_header_right: '',
      first_footer_left: '',
      first_footer_center: '',
      first_footer_right: '',
      even_header_left: '',
      even_header_center: '',
      even_header_right: '',
      even_footer_left: '',
      even_footer_center: '',
      even_footer_right: '',
      different_first_page: false,
      different_odd_even: false,
      show_page_numbers: true,
      page_num_position: 'footer',
      page_num_align: 'right',
      page_num_format: 'page_x_of_y',
      page_num_start: 1,
      header_from_top_in: 0.35,
      footer_from_bottom_in: 0.35,
      header_border: false,
      footer_border: false,
      font_size_pt: 10,
      bold: false,
      italic: false
    };
  }

  let headerText = $state('');
  let footerText = $state('');
  let showPageNumbers = $state(true);
  let hfConfig = $state<DocHeaderFooter>(makeDefaultHeaderFooter());
  let hfEditZone = $state<'header' | 'footer' | null>(null);
  let hfActivePageIdx = $state(0);
  let hfActiveSlot = $state<'left' | 'center' | 'right'>('left');
  let paperStageEl = $state<HTMLDivElement | null>(null);
  let lineSpacing = $state<DocLineSpacing>('1.5');
  let paraSpaceAfterPx = $state(10);
  let customMargins = $state<DocCustomMargins>({ top_in: 1.0, bottom_in: 1.0, left_in: 1.0, right_in: 1.0 });
  let indents = $state<DocIndents>({ first_line_in: 0.0, hanging_in: 0.0, left_in: 0.0, right_in: 0.0 });
  let storyboardGraph = $state<StoryboardGraph>({ scenes: [], edges: [], groups: [], viewport: { x: 0, y: 0, zoom: 1 } });
  let docPlainSnapshot = $state('');
  let mentionCursorMap: Record<string, number> = {};
  let wordGoal = $state(0);
  let comments = $state<DocumentComment[]>([]);
  let footnotesList = $state<Array<{ num: number; text: string }>>([]);
  let endnotesList = $state<Array<{ num: number; roman: string; text: string }>>([]);
  let bookmarksList = $state<Array<{ href: string; label: string }>>([]);
  let autoHyphenation = $state(false);
  let showFormattingMarks = $state(false);
  let pageBorder = $state<'none' | 'box' | 'shadow' | 'hairline'>('none');
  let showLineNumbers = $state(false);
  let readMode = $state(false);
  let readFontPx = $state(18);
  let readWide = $state(false);
  let readHtmlSnapshot = $state('');
  let showCoverPageBar = $state(false);
  let coverAuthor = $state('');
  let showDateTimeBar = $state(false);
  let showCrossRefBar = $state(false);
  let figureItems = $state<Array<{ id: string; label: string }>>([]);
  let trackChangesOn = $state(false);
  let trackedChangeCount = $state(0);
  let selectedTrackedEl = $state<{ el: HTMLElement; kind: 'ins' | 'del'; x: number; y: number } | null>(null);
  let dictLookupWord = $state('');

  // Active Caret / Ribbon State
  let fontFamily = $state('Inter, system-ui, sans-serif');
  let fontSize = $state('12pt');
  let blockStyle = $state('P');
  let textColor = $state('#111827');
  let highlightColor = $state('#fef08a');
  let inTable = $state(false);
  let formatPainterActive = $state(false);
  let paintedStyle = $state<{
    bold: boolean;
    italic: boolean;
    underline: boolean;
    color: string;
    fontFamily: string;
    fontSize: string;
  } | null>(null);

  // Outline & Live Metrics + Pagination Measurement
  let outlineItems = $state<OutlineHeading[]>([]);
  let liveWordCount = $state(0);
  let liveCharCount = $state(0);
  let liveParaCount = $state(1);
  let measuredContentHeight = $state(1056);
  let currentPageNum = $state(1);

  // Popovers, Bars & Modals
  let showFindBar = $state(false);
  let showGoToPageBar = $state(false);
  let goToPageInput = $state(1);
  let findQuery = $state('');
  let replaceQuery = $state('');
  let findCaseSensitive = $state(false);
  let findWholeWord = $state(false);
  let findMatches = $state<Array<{ start: number; end: number }>>([]);
  let activeMatchIdx = $state(0);

  let showVersionsPanel = $state(false);
  let versions = $state<DocumentVersion[]>([]);
  let showStatsModal = $state(false);
  let showTemplatesModal = $state(false);
  let templates = $state<DocumentTemplate[]>([]);
  let showGalleryModal = $state(false);
  let galleryItems = $state<GalleryItem[]>([]);
  let showLinkBar = $state(false);
  let linkUrlInput = $state('https://');
  let showCommentBar = $state(false);
  let commentDraftText = $state('');
  let commentDraftQuote = $state('');
  let showFootnoteBar = $state(false);
  let footnoteDraftText = $state('');
  let showEndnoteBar = $state(false);
  let endnoteDraftText = $state('');
  let showBookmarkBar = $state(false);
  let bookmarkDraftName = $state('');
  let showShapeBar = $state(false);
  let shapeKind = $state<'rect' | 'rounded' | 'arrow' | 'line' | 'callout'>('rounded');
  let shapeLabel = $state('Process Step');
  let shapeColor = $state('#2E75B6');
  let showChartBar = $state(false);
  let chartType = $state<'bar' | 'line'>('bar');
  let chartTitle = $state('Quarterly Metrics');
  let chartRows = $state<Array<{ label: string; value: number }>>([
    { label: 'Q1', value: 42 },
    { label: 'Q2', value: 68 },
    { label: 'Q3', value: 55 },
    { label: 'Q4', value: 84 }
  ]);
  let showEquationBar = $state(false);
  let equationDraft = $state('x = (-b ± √(b² - 4ac)) / 2a');
  let showCodeBar = $state(false);
  let codeDraftLang = $state('typescript');
  let codeDraftSnippet = $state('');
  let showIconPicker = $state(false);
  let showQuickInsert = $state(false);
  let quickInsertPos = $state({ x: 240, y: 180 });
  let quickInsertSlashTrigger = $state(false);
  let isPaperDropActive = $state(false);
  const CODE_LANGS = ['typescript', 'javascript', 'python', 'sql', 'html', 'css', 'json', 'bash', 'plaintext'];
  const WORD_QUICK_INSERT_ITEMS: QuickInsertItem[] = [
    { id: 'h1', label: 'Heading 1', description: 'Large section title', icon: 'H1', keywords: ['title', 'header'] },
    { id: 'h2', label: 'Heading 2', description: 'Sub-section heading', icon: 'H2', keywords: ['subtitle', 'header'] },
    { id: 'h3', label: 'Heading 3', description: 'Minor heading', icon: 'H3', keywords: ['header'] },
    { id: 'table', label: 'Table (3×3)', description: 'Structured data grid', icon: '⊞', keywords: ['grid', 'rows', 'columns'] },
    { id: 'callout', label: 'Callout', description: 'Highlighted note box', icon: '❝', keywords: ['note', 'tip', 'box'] },
    { id: 'code', label: 'Code Block', description: 'Monospace code with language tag', icon: '</>', keywords: ['snippet', 'pre', 'program'] },
    { id: 'equation', label: 'Equation', description: 'Math / Unicode formula block', icon: '∑', keywords: ['math', 'formula'] },
    { id: 'checklist', label: 'Checklist', description: 'Interactive task checkboxes', icon: '☑', keywords: ['todo', 'tasks'] },
    { id: 'divider', label: 'Divider', description: 'Horizontal rule separator', icon: '—', keywords: ['hr', 'line', 'rule'] },
    { id: 'image', label: 'Image', description: 'Upload local image from disk', icon: '🖼', keywords: ['photo', 'picture', 'upload'] },
    { id: 'gallery', label: 'Juno Gallery', description: 'Insert artwork from Juno Gallery', icon: '🎨', keywords: ['art', '3d'] },
    { id: 'icon', label: 'SVG Icon', description: '44 crisp offline stroke icons', icon: '✦', keywords: ['vector', 'symbol', 'graphic'] },
    { id: 'pagebreak', label: 'Page Break', description: 'Start a new page', icon: '⤓', shortcut: 'Ctrl+↵', keywords: ['break', 'sheet'] },
    { id: 'toc', label: 'Auto Table of Contents', description: 'Linked H1/H2/H3 outline with 1-click refresh', icon: '☰', keywords: ['contents', 'index', 'outline'] }
  ];
  let showCitationsBar = $state(false);
  interface CitationEntry {
    id: string;
    author: string;
    year: string;
    title: string;
    source: string;
  }
  let citationStyle = $state<'APA' | 'MLA' | 'IEEE'>('APA');
  let citations = $state<CitationEntry[]>([]);
  let citAuthor = $state('');
  let citYear = $state('2026');
  let citTitle = $state('');
  let citSource = $state('');
  let showTableGrid = $state(false);
  let tableGridPos = $state({ x: 160, y: 150 });
  let tableHoverRow = $state(3);
  let tableHoverCol = $state(3);
  let showSymbolsMenu = $state(false);
  let symbolsPos = $state({ x: 320, y: 150 });
  let selectedImgToolbar = $state<{ figure: HTMLElement; img: HTMLImageElement; x: number; y: number } | null>(null);
  let pendingReplaceImg = $state<HTMLImageElement | null>(null);
  let ctxMenu = $state<{ open: boolean; x: number; y: number; items: ContextMenuItem[] }>({
    open: false,
    x: 0,
    y: 0,
    items: []
  });

  const SYMBOLS = ['—', '–', '…', '©', '™', '®', '±', '×', '÷', '°', '₱', '$', '€', '¥', '→', '←', '✓', '•'];
  const EQ_SYMBOLS = ['∑', '∫', '√', 'π', 'θ', 'α', 'β', 'Δ', '±', '×', '÷', '≤', '≥', '≠', '≈', '∞', '→', '²', '³', '½'];
  const EQ_PRESETS: Array<{ label: string; expr: string }> = [
    { label: 'Quadratic', expr: 'x = (-b ± √(b² − 4ac)) / 2a' },
    { label: 'Pythagorean', expr: 'a² + b² = c²' },
    { label: 'Euler', expr: 'e^(iπ) + 1 = 0' },
    { label: 'Sum', expr: '∑(i = 1..n) xᵢ = n·x̄' },
    { label: 'Integral', expr: '∫ₐᵇ f(x) dx = F(b) − F(a)' }
  ];

  // Grammar & Translation State
  let grammarResult = $state<GrammarCheckResult | null>(null);
  let grammarMs = $state(0);
  let hoveredSidebarId = $state<string | null>(null);
  let activePopover = $state<{ finding: GrammarFinding; x: number; y: number } | null>(null);
  let pointerInCard = false;
  let lastHoverCandidateId: string | null = null;
  let hoverOpenTimer: ReturnType<typeof setTimeout> | null = null;
  let hoverCloseTimer: ReturnType<typeof setTimeout> | null = null;

  let trSource = $state<LangCode>('en');
  let trTarget = $state<LangCode>('hil');
  let trResult = $state<TranslationResult | null>(null);
  let trSelection = $state('');
  let trMs = $state(0);

  // DOM Refs & Timers
  let editorEl = $state<HTMLDivElement | null>(null);
  let paperScrollEl = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let mediaInputEl = $state<HTMLInputElement | null>(null);
  let savedSelectionRange: Range | null = null;
  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let grammarTimer: ReturnType<typeof setTimeout> | null = null;
  let editorResizeObs: ResizeObserver | null = null;

  // Accurate 96 DPI Page Dimensions & Rulers
  const SCREEN_DPI = 96;
  const PAGE_GAP_PX = 24;
  const PAGE_PX_MAP: Record<DocPageSize, [number, number]> = {
    a4: [794, 1122],
    letter: [816, 1056],
    legal: [816, 1344],
    a5: [559, 794],
    b5: [665, 945]
  };

  const paperWidthPx = $derived.by(() => {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.letter;
    return orientation === 'landscape' ? ph : pw;
  });

  const paperMinHeightPx = $derived.by(() => {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.letter;
    return orientation === 'landscape' ? pw : ph;
  });

  const paperMarginPx = $derived.by(() => {
    if (margins === 'custom') {
      return {
        top: Math.round(customMargins.top_in * SCREEN_DPI),
        bottom: Math.round(customMargins.bottom_in * SCREEN_DPI),
        left: Math.round(customMargins.left_in * SCREEN_DPI),
        right: Math.round(customMargins.right_in * SCREEN_DPI)
      };
    }
    const mgIn = margins === 'narrow' ? 0.5 : margins === 'wide' ? 1.25 : 1.0;
    const px = Math.round(mgIn * SCREEN_DPI);
    return { top: px, bottom: px, left: px, right: px };
  });

  const usableWidthIn = $derived(
    Math.max(2, (paperWidthPx - paperMarginPx.left - paperMarginPx.right) / SCREEN_DPI)
  );

  const rulerInches = $derived.by(() => {
    const maxIn = Math.max(2, Math.floor(usableWidthIn));
    return Array.from({ length: maxIn + 1 }, (_, i) => i);
  });

  const paperIndentStyle = $derived.by(() => {
    const leftPx = Math.round((indents.left_in + indents.hanging_in) * SCREEN_DPI);
    const rightPx = Math.round(indents.right_in * SCREEN_DPI);
    const firstPx =
      indents.hanging_in > 0
        ? -Math.round(indents.hanging_in * SCREEN_DPI)
        : Math.round(indents.first_line_in * SCREEN_DPI);
    return `--doc-ind-left:${leftPx}px; --doc-ind-right:${rightPx}px; --doc-ind-first:${firstPx}px; --doc-para-gap:${paraSpaceAfterPx}px;`;
  });

  const pageCount = $derived(
    Math.max(1, Math.ceil(Math.max(paperMinHeightPx, measuredContentHeight) / paperMinHeightPx))
  );

  const totalSheetsHeightPx = $derived(pageCount * paperMinHeightPx + (pageCount - 1) * PAGE_GAP_PX);

  const lineNumberList = $derived.by(() => {
    const lhPx = 15 * parseFloat(lineSpacing || '1.5');
    const usableH = Math.max(200, measuredContentHeight - paperMarginPx.top - paperMarginPx.bottom);
    const count = Math.max(12, Math.min(400, Math.ceil(usableH / Math.max(16, lhPx))));
    return Array.from({ length: count }, (_, i) => i + 1);
  });

  const effectiveSpreadWidthPx = $derived(
    viewLayout === 'side_by_side' && pageCount > 1 ? paperWidthPx * 2 + 24 : paperWidthPx
  );

  const effectiveSpreadHeightPx = $derived(
    viewLayout === 'side_by_side' && pageCount > 1
      ? Math.ceil(pageCount / 2) * paperMinHeightPx + Math.max(0, Math.ceil(pageCount / 2) - 1) * PAGE_GAP_PX
      : totalSheetsHeightPx
  );

  const scaledFrameWidthPx = $derived(Math.round((effectiveSpreadWidthPx * zoom) / 100));
  const scaledFrameHeightPx = $derived(Math.round((effectiveSpreadHeightPx * zoom) / 100));

  const resolvedPaperBg = $derived.by(() => {
    if (paperStyle === 'dark') return '#111827';
    if (paperStyle === 'sepia') return '#f7f1e3';
    return customPageColor || '#ffffff';
  });

  function ignoreKey(f: GrammarFinding): string {
    return `${f.rule_id}::${f.original.toLowerCase()}`;
  }

  const visibleFindings = $derived.by(() => {
    if (!grammarResult) return [];
    const ignoredSet = new Set(ignoredRules);
    return grammarResult.findings.filter((f) => !ignoredSet.has(ignoreKey(f)));
  });

  function paintInlineHighlights(findings: GrammarFinding[]) {
    paintGrammarHighlights(editorEl, findings, hoveredSidebarId || activePopover?.finding.id || null);
  }

  function refreshOutlineAndCounts() {
    if (!editorEl) {
      outlineItems = [];
      liveWordCount = 0;
      liveCharCount = 0;
      liveParaCount = 1;
      return;
    }
    const { text } = extractEditorSegments(editorEl);
    docPlainSnapshot = text;
    const trimmed = text.trim();
    liveCharCount = trimmed.length;
    liveWordCount = trimmed ? trimmed.split(/\s+/).filter(Boolean).length : 0;
    liveParaCount = Math.max(1, editorEl.querySelectorAll('p, h1, h2, h3, li, blockquote').length);
    measuredContentHeight = Math.max(paperMinHeightPx, editorEl.scrollHeight + 48);

    const headings = Array.from(editorEl.querySelectorAll('h1, h2, h3'));
    const nextOutline: OutlineHeading[] = [];
    const seenAnchors = new Set<string>();
    headings.forEach((el, idx) => {
      const label = (el.textContent || '').trim();
      if (!label) return;
      let anchor = (el.getAttribute('data-juno-anchor') || '').trim();
      if (!anchor || !/^[A-Za-z0-9_-]{2,48}$/.test(anchor) || seenAnchors.has(anchor)) {
        anchor = `ja_${idx}_${Math.random().toString(36).slice(2, 7)}`;
        el.setAttribute('data-juno-anchor', anchor);
      }
      seenAnchors.add(anchor);
      el.setAttribute('data-juno-hid', anchor);
      nextOutline.push({ id: anchor, level: Number(el.tagName.slice(1)) || 1, text: label });
    });
    outlineItems = nextOutline;

    const figs = Array.from(editorEl.querySelectorAll('figure, img')).filter((el) => {
      if (el.tagName === 'IMG' && el.closest('figure')) return false;
      return true;
    });
    const nextFigs: Array<{ id: string; label: string }> = [];
    figs.forEach((el, idx) => {
      const fid = `juno-f-${idx}`;
      el.setAttribute('data-juno-fid', fid);
      const cap =
        el.querySelector('figcaption')?.textContent?.trim() ||
        el.getAttribute('alt')?.trim() ||
        el.querySelector('img')?.getAttribute('alt')?.trim() ||
        `Figure ${idx + 1}`;
      nextFigs.push({ id: fid, label: `Figure ${idx + 1}: ${cap.slice(0, 42)}` });
    });
    figureItems = nextFigs;

    const fnNodes = Array.from(editorEl.querySelectorAll('sup.doc-fn'));
    const nextFns: Array<{ num: number; text: string }> = [];
    fnNodes.forEach((fn, idx) => {
      const n = idx + 1;
      fn.textContent = String(n);
      nextFns.push({ num: n, text: fn.getAttribute('data-fn') || '' });
    });
    footnotesList = nextFns;

    const enNodes = Array.from(editorEl.querySelectorAll('sup.doc-en'));
    const nextEns: Array<{ num: number; roman: string; text: string }> = [];
    enNodes.forEach((en, idx) => {
      const n = idx + 1;
      const rom = toRoman(n);
      en.textContent = rom;
      nextEns.push({ num: n, roman: rom, text: en.getAttribute('data-fn') || '' });
    });
    endnotesList = nextEns;

    const bmNodes = Array.from(editorEl.querySelectorAll('a.doc-bookmark'));
    bookmarksList = bmNodes
      .map((a) => ({
        href: a.getAttribute('href') || '',
        label: (a.textContent || '').replace(/^🔖\s*/, '').trim() || (a.getAttribute('href') || '').replace(/^#bm-/, '')
      }))
      .filter((b) => b.href.startsWith('#bm-'));

    trackedChangeCount = editorEl.querySelectorAll('.tc-ins, .tc-del').length;
  }

  function toRoman(num: number): string {
    const table: Array<[number, string]> = [
      [10, 'x'],
      [9, 'ix'],
      [5, 'v'],
      [4, 'iv'],
      [1, 'i']
    ];
    let rem = num;
    let out = '';
    for (const [v, sym] of table) {
      while (rem >= v) {
        out += sym;
        rem -= v;
      }
    }
    return out || String(num);
  }

  function handlePaperScroll() {
    if (!paperScrollEl) return;
    const scale = Math.max(0.3, zoom / 100);
    const pagePitch = (paperMinHeightPx + PAGE_GAP_PX) * scale;
    const idx = Math.floor((paperScrollEl.scrollTop + pagePitch * 0.35) / Math.max(1, pagePitch));
    currentPageNum = Math.max(1, Math.min(pageCount, idx + 1));
  }

  function jumpToHeading(id: string, highlight = false) {
    if (!editorEl) return;
    const target = (editorEl.querySelector(`[data-juno-anchor="${id}"]`) ||
      editorEl.querySelector(`[data-juno-hid="${id}"]`)) as HTMLElement | null;
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      const sel = window.getSelection();
      if (sel) {
        const range = document.createRange();
        range.selectNodeContents(target);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
      }
      if (highlight) {
        target.classList.remove('juno-heading-flash');
        void target.offsetWidth;
        target.classList.add('juno-heading-flash');
        setTimeout(() => target.classList.remove('juno-heading-flash'), 2000);
      }
      editorEl.focus();
    }
  }

  async function cycleCharacterMentionInWord(charName: string) {
    const clean = charName.trim();
    if (!clean) return;
    wordMode = 'document';
    await tick();
    if (!editorEl) return;
    const { text, segments } = extractEditorSegments(editorEl);
    const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const re = new RegExp(`\\b${escaped}\\b`, 'gi');
    const hits: Array<{ start: number; end: number }> = [];
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      hits.push({ start: m.index, end: m.index + m[0].length });
      if (hits.length > 500) break;
    }
    if (hits.length === 0) {
      onNotify(`No mentions of "${clean}" found in this document.`);
      return;
    }
    const key = clean.toLowerCase();
    const cur = mentionCursorMap[key] ?? 0;
    const hit = hits[cur % hits.length];
    mentionCursorMap[key] = (cur + 1) % hits.length;
    const range = makeRangeForOffsets(segments, hit.start, hit.end);
    if (range) {
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
      const parentEl =
        range.startContainer.nodeType === Node.ELEMENT_NODE
          ? (range.startContainer as HTMLElement)
          : range.startContainer.parentElement;
      parentEl?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      editorEl.focus();
    }
    onNotify(`"${clean}" — mention ${(cur % hits.length) + 1} of ${hits.length}.`);
  }

  async function jumpToStoryboardAnchor(anchorRef: string) {
    const raw = anchorRef.trim();
    if (!raw) return;
    wordMode = 'document';
    await tick();
    refreshOutlineAndCounts();
    const clean = raw.toLowerCase();
    // 1. Prefer exact stable heading ID (`data-juno-anchor`) so duplicate/renamed headings stay linked
    const byId = outlineItems.find((h) => h.id === raw);
    // 2. Graceful legacy fallback by exact/substring heading text
    const hit =
      byId ||
      outlineItems.find((h) => h.text.trim().toLowerCase() === clean) ||
      outlineItems.find((h) => h.text.trim().toLowerCase().includes(clean));
    if (hit) {
      jumpToHeading(hit.id, true);
    } else {
      onNotify(`No heading matching "${anchorRef}" found in this document.`);
    }
  }

  function updateContextualCaretState() {
    if (!editorEl) {
      inTable = false;
      return;
    }
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) {
      inTable = false;
      return;
    }
    const node = sel.anchorNode;
    if (!node || !editorEl.contains(node)) {
      inTable = false;
      return;
    }
    savedSelectionRange = sel.getRangeAt(0).cloneRange();
    const el = node.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node.parentElement;
    inTable = Boolean(el?.closest('table'));
    const block = el?.closest('h1, h2, h3, blockquote, p');
    blockStyle = block ? block.tagName.toUpperCase() : 'P';
  }

  function restoreSavedSelection() {
    if (!editorEl) return;
    editorEl.focus();
    if (savedSelectionRange && editorEl.contains(savedSelectionRange.commonAncestorContainer)) {
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(savedSelectionRange);
      }
    }
  }

  // Persistence
  async function persistActiveDocument() {
    if (activeDocId === null || !editorEl) return;
    saveState = 'saving';
    try {
      const htmlContent = sanitizeDocumentHtml(editorEl.innerHTML);
      const { text } = extractEditorSegments(editorEl);
      const res = await updateDocument(activeDocId, {
        title: docTitle.trim() || 'Untitled Document',
        content_html: htmlContent,
        plain_text: text,
        dialect,
        ignored_rules: ignoredRules,
        page_size: pageSize,
        margins,
        orientation,
        paper_style: paperStyle,
        header_text: headerText,
        footer_text: footerText,
        header_footer: hfConfig,
        line_spacing: lineSpacing,
        comments,
        word_goal: wordGoal,
        custom_margins: customMargins,
        indents,
        storyboard: storyboardGraph as unknown as WordDocument['storyboard']
      });
      documents = documents.map((d) => (d.id === res.document.id ? res.document : d));
      saveState = 'saved';
    } catch {
      saveState = 'dirty';
    }
  }

  function scheduleSave() {
    saveState = 'dirty';
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      void persistActiveDocument();
    }, 650);
  }

  async function selectDocument(doc: WordDocument) {
    activeDocId = doc.id;
    docTitle = doc.title;
    dialect = doc.dialect;
    ignoredRules = [...(doc.ignored_rules || [])];
    pageSize = doc.page_size || 'letter';
    margins = doc.margins || 'normal';
    orientation = doc.orientation || 'portrait';
    paperStyle = doc.paper_style || 'print_white';
    headerText = doc.header_text || '';
    footerText = doc.footer_text || '';
    hfConfig = doc.header_footer
      ? { ...makeDefaultHeaderFooter(headerText, footerText), ...doc.header_footer }
      : makeDefaultHeaderFooter(headerText, footerText);
    showPageNumbers = hfConfig.show_page_numbers;
    hfEditZone = null;
    hfActivePageIdx = 0;
    lineSpacing = doc.line_spacing || '1.5';
    comments = [...(doc.comments || [])];
    wordGoal = doc.word_goal || 0;
    customMargins = doc.custom_margins ? { ...doc.custom_margins } : { top_in: 1, bottom_in: 1, left_in: 1, right_in: 1 };
    indents = doc.indents ? { ...doc.indents } : { first_line_in: 0, hanging_in: 0, left_in: 0, right_in: 0 };
    storyboardGraph = normalizeStoryboardGraph(doc.storyboard);
    activePopover = null;
    saveState = 'saved';

    await tick();
    if (editorEl) {
      editorEl.innerHTML = sanitizeDocumentHtml(doc.content_html || '<p><br></p>');
      refreshOutlineAndCounts();
    }
    void runGrammarAnalysis();
    if (showVersionsPanel) void refreshVersions();
  }

  async function handleNewDocument(initial = false) {
    try {
      const res = await createDocument({
        title: initial ? 'Welcome Document' : `Untitled ${documents.length + 1}`,
        content_html: initial
          ? '<h1>Untitled Document</h1><p>Start writing cleanly offline. Use the tabbed Ribbon above for styles, layout, tables, and 0-AI US/UK proofreading.</p>'
          : '<p><br></p>',
        dialect,
        page_size: pageSize,
        margins,
        orientation,
        paper_style: paperStyle,
        line_spacing: lineSpacing
      });
      documents = [res.document, ...documents];
      await selectDocument(res.document);
      if (!initial) onNotify('Created new document.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create document.');
    }
  }

  async function handleDeleteDocument(doc: WordDocument) {
    try {
      await deleteDocument(doc.id);
      documents = documents.filter((d) => d.id !== doc.id);
      if (activeDocId === doc.id) {
        if (documents.length > 0) await selectDocument(documents[0]);
        else await handleNewDocument(false);
      }
      onNotify(`Deleted "${doc.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Delete failed.');
    }
  }

  // Grammar & Translation
  async function runGrammarAnalysis() {
    if (!editorEl) return;
    const { text } = extractEditorSegments(editorEl);
    if (!text.trim()) {
      grammarResult = null;
      clearGrammarHighlights();
      return;
    }
    const t0 = performance.now();
    try {
      const res = await checkGrammar(text, dialect, grammarRegister);
      grammarMs = Math.max(1, Math.round(performance.now() - t0));
      grammarResult = res;
      paintInlineHighlights(visibleFindings);
    } catch {
      // ignore transient error
    }
  }

  function scheduleGrammar() {
    if (grammarTimer) clearTimeout(grammarTimer);
    grammarTimer = setTimeout(() => {
      void runGrammarAnalysis();
    }, 450);
  }

  async function runDocTranslate() {
    if (!editorEl) return;
    const srcText = trSelection.trim() || extractEditorSegments(editorEl).text.trim();
    if (!srcText) {
      trResult = null;
      return;
    }
    const t0 = performance.now();
    try {
      trResult = await translateOffline(srcText.slice(0, 6000), trSource, trTarget);
      trMs = Math.max(1, Math.round(performance.now() - t0));
    } catch {
      // ignore
    }
  }

  // Hover-to-Improve Diff Card
  function handleEditorMouseMove(e: MouseEvent) {
    if (!editorEl || visibleFindings.length === 0) return;
    const hit = findHoveredFindingAtPoint(editorEl, visibleFindings, e.clientX, e.clientY);
    if (hit) {
      if (hoverCloseTimer) {
        clearTimeout(hoverCloseTimer);
        hoverCloseTimer = null;
      }
      if (activePopover?.finding.id === hit.finding.id) return;
      if (lastHoverCandidateId === hit.finding.id && hoverOpenTimer) return;
      lastHoverCandidateId = hit.finding.id;
      if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
      const pos = computeCardAnchor(hit.rect);
      hoverOpenTimer = setTimeout(() => {
        activePopover = { finding: hit.finding, x: pos.x, y: pos.y };
        paintInlineHighlights(visibleFindings);
      }, 110);
    } else {
      lastHoverCandidateId = null;
      if (hoverOpenTimer) {
        clearTimeout(hoverOpenTimer);
        hoverOpenTimer = null;
      }
      if (activePopover && !pointerInCard && !hoverCloseTimer) {
        hoverCloseTimer = setTimeout(() => {
          if (!pointerInCard) {
            activePopover = null;
            paintInlineHighlights(visibleFindings);
          }
          hoverCloseTimer = null;
        }, 240);
      }
    }
  }

  function handleEditorMouseLeave() {
    lastHoverCandidateId = null;
    if (hoverOpenTimer) {
      clearTimeout(hoverOpenTimer);
      hoverOpenTimer = null;
    }
    if (activePopover && !pointerInCard) {
      hoverCloseTimer = setTimeout(() => {
        if (!pointerInCard) {
          activePopover = null;
          paintInlineHighlights(visibleFindings);
        }
        hoverCloseTimer = null;
      }, 240);
    }
  }

  function applyFindingFix(finding: GrammarFinding, replacement: string) {
    if (!editorEl) return;
    const { segments } = extractEditorSegments(editorEl);
    const range = makeRangeForOffsets(segments, finding.start, finding.end);
    if (!range) return;
    range.deleteContents();
    range.insertNode(document.createTextNode(replacement));
    editorEl.normalize();
    activePopover = null;
    refreshOutlineAndCounts();
    scheduleSave();
    void runGrammarAnalysis();
  }

  function ignoreFinding(finding: GrammarFinding) {
    const key = ignoreKey(finding);
    if (!ignoredRules.includes(key)) {
      ignoredRules = [...ignoredRules, key];
      scheduleSave();
    }
    activePopover = null;
    paintInlineHighlights(visibleFindings);
  }

  async function addFindingToDictionary(finding: GrammarFinding) {
    const word = finding.original.trim();
    if (!word) return;
    try {
      await addPersonalDictionaryWord(word);
      activePopover = null;
      onNotify(`Added "${word}" to personal dictionary.`);
      void runGrammarAnalysis();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Dictionary update failed.');
    }
  }

  async function handleConvertDialect(target: DialectCode) {
    if (!editorEl) return;
    const { text } = extractEditorSegments(editorEl);
    if (!text.trim()) return;
    try {
      const res = await convertDialect(text, target);
      dialect = target;
      if (res.change_count > 0) {
        for (const ch of [...res.changes].sort((a, b) => b.start - a.start)) {
          const { segments } = extractEditorSegments(editorEl);
          const r = makeRangeForOffsets(segments, ch.start, ch.end);
          if (r) {
            r.deleteContents();
            r.insertNode(document.createTextNode(ch.converted));
          }
        }
        editorEl.normalize();
      }
      scheduleSave();
      void runGrammarAnalysis();
      onNotify(`Converted ${res.change_count} terms to ${target}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Dialect conversion failed.');
    }
  }

  // Formatting & Ribbon Commands
  function execFormat(cmd: string, value?: string) {
    restoreSavedSelection();
    try {
      document.execCommand(cmd, false, value);
    } catch {
      // ignore unsupported browser command
    }
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
  }

  function applyFontSize(pt: string) {
    fontSize = pt;
    restoreSavedSelection();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
    const range = sel.getRangeAt(0);
    const span = document.createElement('span');
    span.style.fontSize = pt;
    try {
      span.appendChild(range.extractContents());
      range.insertNode(span);
    } catch {
      // ignore cross-block split
    }
    scheduleSave();
  }

  function applyStylePreset(preset: 'normal' | 'no_spacing' | 'h1' | 'h2' | 'title' | 'quote') {
    restoreSavedSelection();
    if (preset === 'normal') {
      document.execCommand('formatBlock', false, 'P');
      paraSpaceAfterPx = 10;
    } else if (preset === 'no_spacing') {
      document.execCommand('formatBlock', false, 'P');
      paraSpaceAfterPx = 0;
    } else if (preset === 'h1') {
      document.execCommand('formatBlock', false, 'H1');
    } else if (preset === 'h2') {
      document.execCommand('formatBlock', false, 'H2');
    } else if (preset === 'title') {
      document.execCommand('formatBlock', false, 'H1');
      document.execCommand('justifyCenter', false);
    } else if (preset === 'quote') {
      document.execCommand('formatBlock', false, 'BLOCKQUOTE');
    }
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
  }

  function activateFormatPainter() {
    if (formatPainterActive) {
      formatPainterActive = false;
      paintedStyle = null;
      return;
    }
    const sel = window.getSelection();
    const node = sel?.anchorNode;
    const el = node?.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node?.parentElement;
    if (!el) return;
    const cs = getComputedStyle(el);
    paintedStyle = {
      bold: Number(cs.fontWeight) >= 600 || cs.fontWeight === 'bold',
      italic: cs.fontStyle === 'italic',
      underline: cs.textDecorationLine.includes('underline'),
      color: cs.color,
      fontFamily: cs.fontFamily,
      fontSize: cs.fontSize
    };
    formatPainterActive = true;
    onNotify('Format Painter active — select text to apply copied formatting.');
  }

  function applyPaintedStyleIfActive() {
    if (!formatPainterActive || !paintedStyle) return;
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    const span = document.createElement('span');
    if (paintedStyle.bold) span.style.fontWeight = '700';
    if (paintedStyle.italic) span.style.fontStyle = 'italic';
    if (paintedStyle.underline) span.style.textDecoration = 'underline';
    span.style.color = paintedStyle.color;
    span.style.fontFamily = paintedStyle.fontFamily;
    span.style.fontSize = paintedStyle.fontSize;
    try {
      span.appendChild(range.extractContents());
      range.insertNode(span);
    } catch {
      // ignore
    }
    formatPainterActive = false;
    paintedStyle = null;
    scheduleSave();
  }

  // Insert Helpers (Tables, Images, Gallery, Page Breaks, TOC, Footnotes, Symbols)
  function insertHtmlAtCaret(rawHtml: string) {
    restoreSavedSelection();
    document.execCommand('insertHTML', false, sanitizeDocumentHtml(rawHtml));
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function insertTable(rows: number, cols: number) {
    const headerCells = Array.from({ length: cols }, (_, c) => `<th>Header ${c + 1}</th>`).join('');
    const bodyRows = Array.from(
      { length: Math.max(1, rows - 1) },
      () => `<tr>${Array.from({ length: cols }, () => '<td><br></td>').join('')}</tr>`
    ).join('');
    insertHtmlAtCaret(`<table><tr>${headerCells}</tr>${bodyRows}</table><p><br></p>`);
    showTableGrid = false;
  }

  function getActiveTableCell(): HTMLTableCellElement | null {
    const sel = window.getSelection();
    const node = sel?.anchorNode;
    const el = node?.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node?.parentElement;
    const cell = el?.closest('td, th') as HTMLTableCellElement | null;
    return cell && editorEl?.contains(cell) ? cell : null;
  }

  function mergeTableCellRight(targetCell?: HTMLTableCellElement | null) {
    const cell = targetCell ?? getActiveTableCell();
    if (!cell) {
      onNotify('Place cursor inside a table cell to merge.');
      return;
    }
    const next = cell.nextElementSibling as HTMLTableCellElement | null;
    if (!next || (next.tagName !== 'TD' && next.tagName !== 'TH')) {
      onNotify('No adjacent cell on the right to merge.');
      return;
    }
    const nextHtml = next.innerHTML.trim();
    const curHtml = cell.innerHTML.trim();
    if (nextHtml && nextHtml !== '<br>') {
      cell.innerHTML = curHtml && curHtml !== '<br>' ? `${curHtml} ${nextHtml}` : nextHtml;
    }
    cell.colSpan = Math.min(12, (cell.colSpan || 1) + (next.colSpan || 1));
    next.remove();
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function splitTableCell(targetCell?: HTMLTableCellElement | null) {
    const cell = targetCell ?? getActiveTableCell();
    if (!cell) {
      onNotify('Place cursor inside a table cell to split.');
      return;
    }
    const span = cell.colSpan || 1;
    if (span > 1) {
      cell.colSpan = 1;
      for (let i = 1; i < span; i += 1) {
        const fresh = document.createElement(cell.tagName.toLowerCase()) as HTMLTableCellElement;
        fresh.innerHTML = '<br>';
        cell.after(fresh);
      }
    } else {
      const fresh = document.createElement(cell.tagName.toLowerCase()) as HTMLTableCellElement;
      fresh.innerHTML = '<br>';
      cell.after(fresh);
    }
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function setTableCellFill(hex: string, targetCell?: HTMLTableCellElement | null) {
    const cell = targetCell ?? getActiveTableCell();
    if (!cell) return;
    cell.style.backgroundColor = hex ? hex : '';
    scheduleSave();
  }

  function jumpToPageNumber(pageNum: number) {
    if (!paperScrollEl) return;
    const clamped = Math.max(1, Math.min(pageCount, Math.round(pageNum || 1)));
    const scale = Math.max(0.3, zoom / 100);
    const pagePitch = (paperMinHeightPx + PAGE_GAP_PX) * scale;
    paperScrollEl.scrollTo({ top: Math.round((clamped - 1) * pagePitch), behavior: 'smooth' });
    currentPageNum = clamped;
    showGoToPageBar = false;
  }

  function mutateCurrentTable(op: 'addRow' | 'addCol' | 'delRow' | 'delTable') {
    const sel = window.getSelection();
    const el = sel?.anchorNode?.nodeType === Node.ELEMENT_NODE ? (sel.anchorNode as HTMLElement) : sel?.anchorNode?.parentElement;
    const tbl = el?.closest('table');
    if (!tbl) return;
    if (op === 'delTable') {
      tbl.remove();
    } else if (op === 'addRow') {
      const colCount = tbl.rows[0]?.cells.length || 2;
      const tr = tbl.insertRow();
      for (let i = 0; i < colCount; i += 1) {
        const td = tr.insertCell();
        td.innerHTML = '<br>';
      }
    } else if (op === 'addCol') {
      Array.from(tbl.rows).forEach((row, rIdx) => {
        const cell = document.createElement(rIdx === 0 ? 'th' : 'td');
        cell.innerHTML = rIdx === 0 ? 'Column' : '<br>';
        row.appendChild(cell);
      });
    } else if (op === 'delRow') {
      const tr = el?.closest('tr');
      if (tr && tbl.rows.length > 1) tr.remove();
    }
    scheduleSave();
  }

  function mutateTableCell(
    cell: HTMLTableCellElement,
    op: 'rowAbove' | 'rowBelow' | 'colLeft' | 'colRight' | 'delRow' | 'delCol' | 'delTable'
  ) {
    const tr = cell.closest('tr') as HTMLTableRowElement | null;
    const tbl = cell.closest('table') as HTMLTableElement | null;
    if (!tbl || !tr) return;
    const colIdx = cell.cellIndex;
    const colCount = Math.max(1, tr.cells.length);

    if (op === 'delTable') {
      tbl.remove();
    } else if (op === 'rowAbove' || op === 'rowBelow') {
      const targetRowIdx = op === 'rowAbove' ? tr.rowIndex : tr.rowIndex + 1;
      const newTr = tbl.insertRow(targetRowIdx);
      for (let i = 0; i < colCount; i += 1) {
        const td = newTr.insertCell();
        td.innerHTML = '<br>';
      }
    } else if (op === 'colLeft' || op === 'colRight') {
      const insertIdx = op === 'colLeft' ? colIdx : colIdx + 1;
      Array.from(tbl.rows).forEach((row, rIdx) => {
        const newCell = document.createElement(rIdx === 0 ? 'th' : 'td');
        newCell.innerHTML = rIdx === 0 ? 'Column' : '<br>';
        const refCell = row.cells[insertIdx] ?? null;
        row.insertBefore(newCell, refCell);
      });
    } else if (op === 'delRow') {
      if (tbl.rows.length > 1) tr.remove();
    } else if (op === 'delCol') {
      if (colCount > 1) {
        Array.from(tbl.rows).forEach((row) => {
          if (row.cells[colIdx]) row.deleteCell(colIdx);
        });
      }
    }
    refreshOutlineAndCounts();
    scheduleSave();
  }

  async function pasteFromClipboard(plainOnly: boolean) {
    restoreSavedSelection();
    try {
      if (!plainOnly && navigator.clipboard?.read) {
        const clipItems = await navigator.clipboard.read();
        for (const ci of clipItems) {
          if (ci.types.includes('text/html')) {
            const htmlBlob = await ci.getType('text/html');
            const rawHtml = await htmlBlob.text();
            if (rawHtml.trim()) {
              document.execCommand('insertHTML', false, sanitizeDocumentHtml(rawHtml));
              refreshOutlineAndCounts();
              scheduleSave();
              scheduleGrammar();
              return;
            }
          }
        }
      }
      if (navigator.clipboard?.readText) {
        const txt = await navigator.clipboard.readText();
        if (txt) {
          document.execCommand('insertText', false, txt);
          refreshOutlineAndCounts();
          scheduleSave();
          scheduleGrammar();
          return;
        }
      }
    } catch {
      // Fallback below
    }
    try {
      document.execCommand('paste');
      refreshOutlineAndCounts();
      scheduleSave();
      scheduleGrammar();
    } catch {
      onNotify(plainOnly ? 'Press Ctrl+Shift+V to paste plain text.' : 'Press Ctrl+V to paste.');
    }
  }

  function addCaptionToImage(img: HTMLImageElement) {
    const existingFig = img.closest('figure');
    let fig: HTMLElement;
    if (existingFig) {
      fig = existingFig as HTMLElement;
    } else {
      fig = document.createElement('figure');
      fig.style.textAlign = 'center';
      img.parentNode?.insertBefore(fig, img);
      fig.appendChild(img);
    }
    let cap = fig.querySelector('figcaption') as HTMLElement | null;
    if (!cap) {
      cap = document.createElement('figcaption');
      cap.textContent = img.alt?.trim() || 'Figure caption';
      fig.appendChild(cap);
    }
    const sel = window.getSelection();
    if (sel) {
      const range = document.createRange();
      range.selectNodeContents(cap);
      sel.removeAllRanges();
      sel.addRange(range);
    }
    editorEl?.focus();
    scheduleSave();
  }

  function sendImageToStoryboard(img: HTMLImageElement) {
    const rawSrc = img.getAttribute('src') || '';
    let srcKind: 'gallery' | 'media' = 'media';
    let filename = '';
    if (rawSrc.startsWith('/gallery/')) {
      srcKind = 'gallery';
      filename = decodeURIComponent(rawSrc.slice('/gallery/'.length));
    } else if (rawSrc.startsWith('/media/')) {
      srcKind = 'media';
      filename = decodeURIComponent(rawSrc.slice('/media/'.length));
    }
    const existingCount = storyboardGraph.scenes.length;
    const fig = img.closest('figure');
    const capText = fig?.querySelector('figcaption')?.textContent?.trim() || '';
    const title = capText || img.alt?.trim() || `Image Beat ${existingCount + 1}`;
    const newNode: StoryboardNode = {
      id: `sb_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
      title,
      summary: `Sent from "${docTitle || 'Document'}"`,
      section_anchor: outlineItems[0]?.text || '',
      node_type: 'image',
      anticipation: 5,
      beat_done: false,
      foreshadowing: '',
      payoff_done: false,
      word_target: 300,
      color: '#EC4899',
      x: 80 + (existingCount % 4) * 280,
      y: 80 + Math.floor(existingCount / 4) * 240,
      image_filename: filename,
      image_src_kind: filename ? srcKind : '',
      image_fit: 'cover',
      char_role: '',
      char_arc: '',
      char_traits: '',
      traits: [],
      text_blocks: []
    };
    storyboardGraph = {
      ...storyboardGraph,
      scenes: [...storyboardGraph.scenes, newNode]
    };
    scheduleSave();
    onNotify(`Sent "${title}" to Storyboard.`);
  }

  const WORD_PT_STEPS = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 44, 54, 72];

  const wordMiniToolbar = $derived<ContextMenuMiniToolbar>({
    mode: 'word',
    fontFamily,
    fontSize: Number.parseFloat(fontSize) || 12,
    textColor,
    highlightColor,
    formatPainterActive,
    onFontFamily: (f) => {
      fontFamily = f;
      execFormat('fontName', f);
    },
    onFontSize: (sz) => applyFontSize(`${sz}pt`),
    onStepFontSize: (delta) => {
      const cur = Number.parseFloat(fontSize) || 12;
      let idx = WORD_PT_STEPS.findIndex((v) => v >= cur);
      if (idx < 0) idx = WORD_PT_STEPS.length - 1;
      const next = WORD_PT_STEPS[Math.max(0, Math.min(WORD_PT_STEPS.length - 1, idx + delta))];
      applyFontSize(`${next}pt`);
    },
    onFormatPainter: activateFormatPainter,
    onBold: () => execFormat('bold'),
    onItalic: () => execFormat('italic'),
    onUnderline: () => execFormat('underline'),
    onHighlightColor: (hex) => {
      highlightColor = hex;
      execFormat('hiliteColor', hex);
    },
    onTextColor: (hex) => {
      textColor = hex;
      execFormat('foreColor', hex);
    },
    onBullets: () => execFormat('insertUnorderedList'),
    onNumbering: () => execFormat('insertOrderedList'),
    onApplyStyle: (preset) => applyStylePreset(preset),
    onNewComment: () => {
      restoreSavedSelection();
      commentDraftQuote = window.getSelection()?.toString().trim().slice(0, 140) || '';
      showCommentBar = true;
    }
  });

  function handleWordContextMenu(e: MouseEvent) {
    if (!editorEl) return;
    e.preventDefault();
    e.stopPropagation();
    activePopover = null;
    selectedImgToolbar = null;

    const target = e.target as HTMLElement | null;
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && editorEl.contains(sel.anchorNode)) {
      savedSelectionRange = sel.getRangeAt(0).cloneRange();
    }
    const selectedText = (sel?.toString() || '').trim();
    const imgTarget = target?.tagName === 'IMG' ? (target as HTMLImageElement) : null;
    const cellTarget = target?.closest('td, th') as HTMLTableCellElement | null;
    const flaggedHit =
      visibleFindings.length > 0
        ? findHoveredFindingAtPoint(editorEl, visibleFindings, e.clientX, e.clientY)
        : null;

    const items: ContextMenuItem[] = [];

    // 1. Misspelled / Flagged word suggestions at the very top
    if (flaggedHit) {
      const f = flaggedHit.finding;
      items.push({ type: 'header', label: `${f.category.toUpperCase()} · "${f.original}"` });
      if (f.replacements.length > 0) {
        for (const sug of f.replacements.slice(0, 4)) {
          items.push({
            icon: '✦',
            label: sug,
            accent: true,
            action: () => applyFindingFix(f, sug)
          });
        }
      } else {
        items.push({ icon: 'ⓘ', label: f.message.slice(0, 44), disabled: true });
      }
      items.push({
        icon: '＋',
        label: 'Add to Dictionary',
        action: () => void addFindingToDictionary(f)
      });
      items.push({
        icon: '✕',
        label: 'Dismiss',
        action: () => ignoreFinding(f)
      });
      items.push({ type: 'divider' });
    }

    // 2. Right-click on an Image
    if (imgTarget) {
      const fig = (imgTarget.closest('figure') as HTMLElement) || imgTarget;
      items.push(
        {
          icon: '🖼',
          label: 'Replace Image',
          children: [
            {
              icon: '⬆',
              label: 'Upload from Disk…',
              action: () => {
                pendingReplaceImg = imgTarget;
                mediaInputEl?.click();
              }
            },
            {
              icon: '🎨',
              label: 'Choose from Juno Gallery…',
              action: () => {
                pendingReplaceImg = imgTarget;
                void openGalleryModal();
              }
            }
          ]
        },
        {
          icon: '↔',
          label: 'Resize / Align',
          children: [
            { label: 'Width 25%', action: () => { imgTarget.style.width = '25%'; scheduleSave(); } },
            { label: 'Width 50%', action: () => { imgTarget.style.width = '50%'; scheduleSave(); } },
            { label: 'Width 75%', action: () => { imgTarget.style.width = '75%'; scheduleSave(); } },
            { label: 'Width 100%', action: () => { imgTarget.style.width = '100%'; scheduleSave(); } },
            { type: 'divider' },
            { icon: '≡', label: 'Align Left', action: () => { fig.style.textAlign = 'left'; scheduleSave(); } },
            { icon: '≣', label: 'Align Center', action: () => { fig.style.textAlign = 'center'; scheduleSave(); } },
            { icon: '⫤', label: 'Align Right', action: () => { fig.style.textAlign = 'right'; scheduleSave(); } }
          ]
        },
        { icon: '✎', label: 'Add Caption', action: () => addCaptionToImage(imgTarget) },
        { icon: '◈', label: 'Send to Storyboard', action: () => sendImageToStoryboard(imgTarget) },
        { type: 'divider' },
        {
          icon: '🗑',
          label: 'Delete Image',
          danger: true,
          action: () => {
            fig.remove();
            refreshOutlineAndCounts();
            scheduleSave();
          }
        }
      );
      ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
      return;
    }

    // 3. Right-click inside a Table
    if (cellTarget && editorEl.contains(cellTarget)) {
      const tbl = cellTarget.closest('table');
      const rowCount = tbl?.rows.length ?? 1;
      const colCount = cellTarget.closest('tr')?.cells.length ?? 1;

      if (selectedText) {
        items.push(
          { icon: '✂', label: 'Cut', shortcut: 'Ctrl+X', action: () => execFormat('cut') },
          { icon: '⧉', label: 'Copy', shortcut: 'Ctrl+C', action: () => execFormat('copy') },
          { icon: '📋', label: 'Paste', shortcut: 'Ctrl+V', action: () => void pasteFromClipboard(false) },
          { type: 'divider' }
        );
      }
      items.push(
        { icon: '↑', label: 'Insert Row Above', action: () => mutateTableCell(cellTarget, 'rowAbove') },
        { icon: '↓', label: 'Insert Row Below', action: () => mutateTableCell(cellTarget, 'rowBelow') },
        { icon: '←', label: 'Insert Column Left', action: () => mutateTableCell(cellTarget, 'colLeft') },
        { icon: '→', label: 'Insert Column Right', action: () => mutateTableCell(cellTarget, 'colRight') },
        { type: 'divider' },
        { icon: '−', label: 'Delete Row', disabled: rowCount <= 1, action: () => mutateTableCell(cellTarget, 'delRow') },
        { icon: '−', label: 'Delete Column', disabled: colCount <= 1, action: () => mutateTableCell(cellTarget, 'delCol') },
        { icon: '◫', label: 'Merge Cell Right', disabled: !cellTarget.nextElementSibling, action: () => mergeTableCellRight(cellTarget) },
        { icon: '⊞', label: 'Split Cell', action: () => splitTableCell(cellTarget) },
        {
          icon: '🎨',
          label: 'Cell Fill',
          children: [
            { label: 'Clear Fill', action: () => setTableCellFill('', cellTarget) },
            { label: 'Soft Slate', action: () => setTableCellFill('#e2e8f0', cellTarget) },
            { label: 'Warm Cream', action: () => setTableCellFill('#fef3c7', cellTarget) },
            { label: 'Ice Blue', action: () => setTableCellFill('#dbeafe', cellTarget) },
            { label: 'Mint Tint', action: () => setTableCellFill('#d1fae5', cellTarget) },
            { label: 'Rose Tint', action: () => setTableCellFill('#ffe4e6', cellTarget) }
          ]
        },
        { icon: '🗑', label: 'Delete Table', danger: true, action: () => mutateTableCell(cellTarget, 'delTable') },
        { type: 'divider' },
        {
          icon: '▦',
          label: 'Table Style',
          children: [
            { label: 'Minimal', checked: tableStyle === 'minimal', action: () => (tableStyle = 'minimal') },
            { label: 'Striped', checked: tableStyle === 'striped', action: () => (tableStyle = 'striped') },
            { label: 'Executive', checked: tableStyle === 'executive', action: () => (tableStyle = 'executive') }
          ]
        }
      );
      ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
      return;
    }

    // 4. Text Selected
    if (selectedText) {
      items.push(
        { icon: '✂', label: 'Cut', shortcut: 'Ctrl+X', action: () => execFormat('cut') },
        { icon: '⧉', label: 'Copy', shortcut: 'Ctrl+C', action: () => execFormat('copy') },
        { icon: '📋', label: 'Paste', shortcut: 'Ctrl+V', action: () => void pasteFromClipboard(false) },
        { icon: '📄', label: 'Paste Plain Text', shortcut: 'Ctrl+Shift+V', action: () => void pasteFromClipboard(true) },
        { type: 'divider' },
        { icon: 'B', label: 'Bold', shortcut: 'Ctrl+B', action: () => execFormat('bold') },
        { icon: 'I', label: 'Italic', shortcut: 'Ctrl+I', action: () => execFormat('italic') },
        { icon: 'U', label: 'Underline', shortcut: 'Ctrl+U', action: () => execFormat('underline') },
        { icon: '⌫', label: 'Clear Formatting', action: () => execFormat('removeFormat') },
        {
          icon: 'Aa',
          label: 'Font / Style',
          children: [
            { label: 'Normal', action: () => applyStylePreset('normal') },
            { label: 'No Spacing', action: () => applyStylePreset('no_spacing') },
            { label: 'Heading 1', action: () => applyStylePreset('h1') },
            { label: 'Heading 2', action: () => applyStylePreset('h2') },
            { label: 'Title', action: () => applyStylePreset('title') },
            { label: 'Quote', action: () => applyStylePreset('quote') },
            { type: 'divider' },
            { label: 'Georgia (Serif)', action: () => { fontFamily = 'Georgia, serif'; execFormat('fontName', 'Georgia, serif'); } },
            { label: 'Segoe UI (Sans)', action: () => { fontFamily = 'Segoe UI, sans-serif'; execFormat('fontName', 'Segoe UI, sans-serif'); } },
            { label: 'Consolas (Mono)', action: () => { fontFamily = 'Consolas, monospace'; execFormat('fontName', 'Consolas, monospace'); } },
            { type: 'divider' },
            { label: 'Size 10pt', action: () => applyFontSize('10pt') },
            { label: 'Size 12pt', action: () => applyFontSize('12pt') },
            { label: 'Size 16pt', action: () => applyFontSize('16pt') },
            { label: 'Size 22pt', action: () => applyFontSize('22pt') }
          ]
        },
        { type: 'divider' },
        { icon: '🔗', label: 'Link', shortcut: 'Ctrl+K', action: () => (showLinkBar = true) },
        {
          icon: '💬',
          label: 'Add Comment',
          action: () => {
            commentDraftQuote = selectedText.slice(0, 140);
            showCommentBar = true;
          }
        },
        {
          icon: '📖',
          label: 'Look up in Dictionary',
          action: () => {
            dictLookupWord = selectedText.split(/\s+/)[0].replace(/[^A-Za-z'-]/g, '') || selectedText.slice(0, 40);
            rightInspectorOpen = true;
            sidebarTab = 'dictionary';
          }
        },
        {
          icon: '⇄',
          label: 'Translate Selection',
          action: () => {
            trSelection = selectedText;
            rightInspectorOpen = true;
            sidebarTab = 'translate';
            void runDocTranslate();
          }
        },
        {
          icon: '🔊',
          label: 'Read Aloud Selection',
          action: () => {
            window.dispatchEvent(
              new CustomEvent('juno:open-voice-orb', {
                detail: { mode: 'tts', text: selectedText, autoStartTts: true }
              })
            );
          }
        }
      );
      ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
      return;
    }

    // 5. Blank paper area (no selection, table, or image)
    items.push(
      { icon: '📋', label: 'Paste', shortcut: 'Ctrl+V', action: () => void pasteFromClipboard(false) },
      { icon: '📄', label: 'Paste Plain Text', shortcut: 'Ctrl+Shift+V', action: () => void pasteFromClipboard(true) },
      { icon: '▣', label: 'Select All', shortcut: 'Ctrl+A', action: () => execFormat('selectAll') },
      { type: 'divider' },
      {
        icon: '⎯',
        label: 'Insert Page Break',
        shortcut: 'Ctrl+Enter',
        action: () => insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>')
      },
      { icon: '▦', label: 'Insert Table (3×3)', action: () => insertTable(3, 3) },
      { icon: '∑', label: 'Insert Equation', action: () => (showEquationBar = true) },
      { type: 'divider' },
      {
        icon: '¶',
        label: 'Paragraph Settings',
        children: [
          { type: 'header', label: 'Line Spacing' },
          { label: 'Tight (1.15)', checked: lineSpacing === '1.15', action: () => { lineSpacing = '1.15'; scheduleSave(); } },
          { label: 'Relaxed (1.5)', checked: lineSpacing === '1.5', action: () => { lineSpacing = '1.5'; scheduleSave(); } },
          { label: 'Double (2.0)', checked: lineSpacing === '2.0', action: () => { lineSpacing = '2.0'; scheduleSave(); } },
          { type: 'divider' },
          { type: 'header', label: 'Space After Paragraph' },
          { label: '0 px (No Spacing)', checked: paraSpaceAfterPx === 0, action: () => (paraSpaceAfterPx = 0) },
          { label: '10 px (Standard)', checked: paraSpaceAfterPx === 10, action: () => (paraSpaceAfterPx = 10) },
          { label: '18 px (Wide)', checked: paraSpaceAfterPx === 18, action: () => (paraSpaceAfterPx = 18) },
          { type: 'divider' },
          { label: 'Auto-Hyphenation', checked: autoHyphenation, action: () => (autoHyphenation = !autoHyphenation) },
          { label: 'Open Layout Ribbon…', action: () => (ribbonTab = 'layout') }
        ]
      }
    );
    ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
  }

  async function handleUploadImage(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) {
      pendingReplaceImg = null;
      return;
    }
    try {
      const res = await uploadDocumentMedia(file);
      if (!isSafeLocalImgSrc(res.media.url)) throw new Error('Unsafe media URL');
      if (pendingReplaceImg && editorEl?.contains(pendingReplaceImg)) {
        pendingReplaceImg.src = res.media.url;
        pendingReplaceImg.alt = file.name;
        pendingReplaceImg = null;
        scheduleSave();
        onNotify(`Replaced image with "${file.name}".`);
        return;
      }
      pendingReplaceImg = null;
      insertHtmlAtCaret(
        `<figure style="text-align:center;"><img src="${escapeHtml(res.media.url)}" alt="${escapeHtml(file.name)}" style="width:70%;" /><figcaption>${escapeHtml(file.name)}</figcaption></figure><p><br></p>`
      );
      onNotify(`Inserted "${file.name}".`);
    } catch (err) {
      pendingReplaceImg = null;
      onNotify(err instanceof Error ? err.message : 'Image upload failed.');
    }
  }

  function insertGalleryArtwork(item: GalleryItem) {
    if (!isSafeLocalImgSrc(item.url)) return;
    if (pendingReplaceImg && editorEl?.contains(pendingReplaceImg)) {
      pendingReplaceImg.src = item.url;
      pendingReplaceImg.alt = item.title || item.filename;
      pendingReplaceImg = null;
      showGalleryModal = false;
      scheduleSave();
      onNotify(`Replaced image with "${item.title || item.filename}".`);
      return;
    }
    pendingReplaceImg = null;
    const safeTitle = escapeHtml(item.title || item.filename);
    insertHtmlAtCaret(
      `<figure style="text-align:center;"><img src="${escapeHtml(item.url)}" alt="${safeTitle}" style="width:72%;" /><figcaption>${safeTitle}</figcaption></figure><p><br></p>`
    );
    showGalleryModal = false;
  }

  function buildTocBodyHtml(): string {
    const itemsHtml = outlineItems
      .map(
        (h) =>
          `<p class="juno-toc-item juno-toc-l${h.level}" style="margin-left:${(h.level - 1) * 18}px;"><a class="juno-toc-link" href="#toc-${escapeHtml(h.id)}">${escapeHtml(h.text)}</a></p>`
      )
      .join('');
    return `<div class="juno-toc-head"><strong>Table of Contents</strong> <a class="juno-toc-refresh" href="#toc-refresh">↻ Refresh</a></div>${itemsHtml}`;
  }

  function insertTableOfContents() {
    refreshOutlineAndCounts();
    if (outlineItems.length === 0) {
      onNotify('Add Heading 1, 2, or 3 titles first to build a Table of Contents.');
      return;
    }
    insertHtmlAtCaret(`<div class="juno-toc" data-juno-toc="true">${buildTocBodyHtml()}</div><p><br></p>`);
    onNotify(`Inserted Auto TOC (${outlineItems.length} headings).`);
  }

  function refreshTableOfContents() {
    if (!editorEl) return;
    refreshOutlineAndCounts();
    const tocNodes = Array.from(editorEl.querySelectorAll<HTMLElement>('.juno-toc, [data-juno-toc="true"]'));
    if (tocNodes.length === 0) {
      insertTableOfContents();
      return;
    }
    if (outlineItems.length === 0) {
      onNotify('No H1/H2/H3 headings found to populate Table of Contents.');
      return;
    }
    const nextInner = buildTocBodyHtml();
    for (const toc of tocNodes) {
      toc.setAttribute('data-juno-toc', 'true');
      toc.classList.add('juno-toc');
      toc.innerHTML = nextInner;
    }
    refreshOutlineAndCounts();
    scheduleSave();
    onNotify(`Refreshed Table of Contents (${outlineItems.length} headings).`);
  }

  function insertCodeBlock(lang = 'plaintext', snippet = '') {
    const safeLang = (lang || 'plaintext').replace(/[^A-Za-z0-9_+.# -]/g, '').slice(0, 24) || 'plaintext';
    const body = snippet.trim() ? escapeHtml(snippet) : '// Write code here…';
    insertHtmlAtCaret(
      `<div class="juno-code-block" data-lang="${escapeHtml(safeLang)}"><div class="juno-code-hdr">${escapeHtml(safeLang)}</div><pre><code>${body}</code></pre></div><p><br></p>`
    );
  }

  async function handleInsertSvgIcon(icon: OfflineIconDef, color: string) {
    showIconPicker = false;
    const svg = buildOfflineIconSvg(icon.id, color, 96);
    if (!svg) return;
    try {
      await rasterizeSvgAndInsert(
        svg,
        `icon_${icon.id}_${Date.now()}.png`,
        96,
        96,
        icon.label,
        10
      );
      onNotify(`Inserted "${icon.label}" icon.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not insert SVG icon.');
    }
  }

  async function uploadAndInsertImageFiles(files: File[]) {
    const allowed = files.filter((f) =>
      ['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes((f.type || '').toLowerCase()) ||
      /\.(png|jpe?g|webp|gif)$/i.test(f.name || '')
    );
    if (allowed.length === 0) return;
    let inserted = 0;
    for (const rawFile of allowed) {
      try {
        const ext = (rawFile.type.split('/')[1] || 'png').replace('jpeg', 'jpg').replace(/[^a-z0-9]/gi, '') || 'png';
        const namedFile = rawFile.name && rawFile.name.includes('.')
          ? rawFile
          : new File([rawFile], `pasted_${Date.now()}.${ext}`, { type: rawFile.type || 'image/png' });
        const res = await uploadDocumentMedia(namedFile);
        if (!isSafeLocalImgSrc(res.media.url)) throw new Error('Invalid local media URL.');
        const safeUrl = escapeHtml(res.media.url);
        const safeAlt = escapeHtml(namedFile.name);
        insertHtmlAtCaret(
          `<figure data-align="center" style="text-align:center;"><img src="${safeUrl}" alt="${safeAlt}" data-w="72" style="width:72%;" /></figure><p><br></p>`
        );
        inserted += 1;
      } catch (err) {
        onNotify(err instanceof Error ? err.message : 'Image upload failed.');
      }
    }
    if (inserted > 0) {
      onNotify(`Inserted ${inserted} image${inserted === 1 ? '' : 's'} into document.`);
    }
  }

  function openWordQuickInsert(fromSlash = false) {
    let x = 260;
    let y = 180;
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && editorEl?.contains(sel.anchorNode)) {
      const r = sel.getRangeAt(0).cloneRange();
      savedSelectionRange = r;
      const rect = r.getBoundingClientRect();
      if (rect && (rect.left > 0 || rect.top > 0)) {
        x = rect.left;
        y = rect.bottom + 8;
      }
    } else if (editorEl) {
      const er = editorEl.getBoundingClientRect();
      x = er.left + 48;
      y = Math.max(120, er.top + 48);
    }
    quickInsertPos = { x, y };
    quickInsertSlashTrigger = fromSlash;
    showQuickInsert = true;
  }

  function removePrecedingSlashIfNeeded() {
    if (!quickInsertSlashTrigger) return;
    quickInsertSlashTrigger = false;
    restoreSavedSelection();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    if (range.collapsed && range.startContainer.nodeType === Node.TEXT_NODE && range.startOffset > 0) {
      const tn = range.startContainer as Text;
      if (tn.data[range.startOffset - 1] === '/') {
        tn.deleteData(range.startOffset - 1, 1);
        const nextRange = document.createRange();
        nextRange.setStart(tn, Math.max(0, range.startOffset - 1));
        nextRange.collapse(true);
        sel.removeAllRanges();
        sel.addRange(nextRange);
        savedSelectionRange = nextRange.cloneRange();
      }
    }
  }

  function handleWordQuickInsertSelect(item: QuickInsertItem) {
    showQuickInsert = false;
    removePrecedingSlashIfNeeded();
    restoreSavedSelection();
    switch (item.id) {
      case 'h1':
        applyStylePreset('h1');
        break;
      case 'h2':
        applyStylePreset('h2');
        break;
      case 'h3':
        execFormat('formatBlock', 'H3');
        break;
      case 'table':
        insertTable(3, 3);
        break;
      case 'callout':
        insertHtmlAtCaret('<div class="doc-callout"><strong>Note</strong><p>Callout text…</p></div><p><br></p>');
        break;
      case 'code':
        insertCodeBlock(codeDraftLang, '');
        break;
      case 'equation':
        showEquationBar = true;
        break;
      case 'checklist':
        insertHtmlAtCaret('<ul class="doc-checklist"><li><input type="checkbox" /> Task item</li></ul><p><br></p>');
        break;
      case 'divider':
        insertHtmlAtCaret('<hr /><p><br></p>');
        break;
      case 'image':
        mediaInputEl?.click();
        break;
      case 'gallery':
        void openGalleryModal();
        break;
      case 'icon':
        showIconPicker = true;
        break;
      case 'pagebreak':
        insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>');
        break;
      case 'toc':
        insertTableOfContents();
        break;
    }
  }

  function confirmInsertLink() {
    const url = linkUrlInput.trim();
    if (!isSafeHref(url)) {
      onNotify('Only http://, https://, or mailto: links are allowed.');
      return;
    }
    execFormat('createLink', url);
    showLinkBar = false;
  }

  function confirmInsertFootnote() {
    const note = footnoteDraftText.trim();
    if (!note) return;
    insertHtmlAtCaret(`<sup class="doc-fn" data-fn="${escapeHtml(note)}">[${footnotesList.length + 1}]</sup>`);
    footnoteDraftText = '';
    showFootnoteBar = false;
  }

  function confirmInsertEndnote() {
    const note = endnoteDraftText.trim();
    if (!note) return;
    const rom = toRoman(endnotesList.length + 1);
    insertHtmlAtCaret(
      `<sup class="doc-en" data-fn="${escapeHtml(note)}" title="Endnote: ${escapeHtml(note)}">${rom}</sup>`
    );
    endnoteDraftText = '';
    showEndnoteBar = false;
  }

  function confirmInsertBookmark() {
    const label = bookmarkDraftName.trim();
    if (!label) return;
    const slug =
      label
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '') || `mark-${Date.now().toString(36)}`;
    insertHtmlAtCaret(`<a class="doc-bookmark" href="#bm-${escapeHtml(slug)}">🔖 ${escapeHtml(label)}</a> `);
    bookmarkDraftName = '';
    onNotify(`Inserted bookmark "${label}".`);
  }

  function jumpToBookmark(href: string) {
    if (!editorEl) return;
    const target = Array.from(editorEl.querySelectorAll('a.doc-bookmark')).find(
      (a) => a.getAttribute('href') === href
    ) as HTMLElement | undefined;
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      target.classList.remove('juno-heading-flash');
      void target.offsetWidth;
      target.classList.add('juno-heading-flash');
      setTimeout(() => target.classList.remove('juno-heading-flash'), 1900);
    }
  }

  // Vector SVG -> 2x HiDPI PNG via /media/ (100% XSS-safe, offline, native .docx & PDF export)
  async function rasterizeSvgAndInsert(
    svgMarkup: string,
    filename: string,
    widthPx: number,
    heightPx: number,
    alt: string,
    widthPct: number,
    caption = ''
  ) {
    const blob = new Blob([svgMarkup], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    try {
      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const im = new Image();
        im.onload = () => resolve(im);
        im.onerror = () => reject(new Error('Could not render SVG graphic.'));
        im.src = url;
      });
      const scale = 2;
      const canvas = document.createElement('canvas');
      canvas.width = widthPx * scale;
      canvas.height = heightPx * scale;
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('Canvas 2D unavailable.');
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, widthPx, heightPx);
      const pngBlob = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('PNG encode failed.'))), 'image/png');
      });
      const file = new File([pngBlob], filename, { type: 'image/png' });
      const res = await uploadDocumentMedia(file);
      if (!isSafeLocalImgSrc(res.media.url)) throw new Error('Unsafe media URL');
      const capHtml = caption.trim() ? `<figcaption>${escapeHtml(caption.trim())}</figcaption>` : '';
      insertHtmlAtCaret(
        `<figure data-align="center" style="text-align:center;"><img src="${escapeHtml(res.media.url)}" alt="${escapeHtml(alt)}" data-w="${widthPct}" style="width:${widthPct}%;" />${capHtml}</figure><p><br></p>`
      );
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  function buildShapeSvg(
    kind: 'rect' | 'rounded' | 'arrow' | 'line' | 'callout',
    label: string,
    color: string
  ): { svg: string; w: number; h: number } {
    const esc = escapeHtml(label.trim());
    const col = /^#[0-9a-fA-F]{6}$/.test(color) ? color : '#2E75B6';
    const w = 420;
    const h = kind === 'line' ? 64 : 136;
    let body = '';
    if (kind === 'rect') {
      body = `<rect x="12" y="14" width="396" height="108" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-width="3" />`;
    } else if (kind === 'rounded') {
      body = `<rect x="12" y="14" width="396" height="108" rx="18" ry="18" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-width="3" />`;
    } else if (kind === 'arrow') {
      body = `<path d="M 16 44 L 316 44 L 316 18 L 404 68 L 316 118 L 316 92 L 16 92 Z" fill="${col}" fill-opacity="0.16" stroke="${col}" stroke-width="3" stroke-linejoin="round" />`;
    } else if (kind === 'line') {
      body = `<line x1="16" y1="32" x2="392" y2="32" stroke="${col}" stroke-width="4" stroke-linecap="round" /><polygon points="406,32 388,22 388,42" fill="${col}" />`;
    } else {
      body = `<path d="M 16 14 H 404 Q 408 14 408 18 V 92 Q 408 96 404 96 H 112 L 74 126 L 82 96 H 16 Q 12 96 12 92 V 18 Q 12 14 16 14 Z" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-width="3" stroke-linejoin="round" />`;
    }
    const textY = kind === 'line' ? 20 : kind === 'callout' ? 60 : 73;
    const txt = esc
      ? `<text x="${kind === 'arrow' ? 180 : 210}" y="${textY}" text-anchor="middle" font-family="Segoe UI, system-ui, sans-serif" font-size="18" font-weight="600" fill="#1e293b">${esc}</text>`
      : '';
    return {
      svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${body}${txt}</svg>`,
      w,
      h
    };
  }

  async function confirmInsertShape() {
    try {
      const { svg, w, h } = buildShapeSvg(shapeKind, shapeLabel, shapeColor);
      await rasterizeSvgAndInsert(
        svg,
        `shape_${shapeKind}_${Date.now()}.png`,
        w,
        h,
        `Shape: ${shapeKind} ${shapeLabel}`.trim(),
        shapeKind === 'line' ? 65 : 58
      );
      showShapeBar = false;
      onNotify(`Inserted ${shapeKind} shape.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not insert shape.');
    }
  }

  function buildChartSvg(
    kind: 'bar' | 'line',
    title: string,
    rows: Array<{ label: string; value: number }>
  ): { svg: string; w: number; h: number } {
    const cleanRows = rows.filter((r) => r.label.trim() || Number.isFinite(r.value)).slice(0, 12);
    const data = cleanRows.length > 0 ? cleanRows : [{ label: 'A', value: 10 }];
    const w = 560;
    const h = 300;
    const padL = 56;
    const padR = 24;
    const padT = 48;
    const padB = 46;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const maxVal = Math.max(1, ...data.map((d) => Math.max(0, Number(d.value) || 0)));

    const gridLines: string[] = [];
    for (let g = 0; g <= 4; g += 1) {
      const y = padT + plotH - (g / 4) * plotH;
      const lbl = Math.round((g / 4) * maxVal);
      gridLines.push(
        `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${w - padR}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-width="1" />` +
          `<text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="11" fill="#64748b">${lbl}</text>`
      );
    }

    const palette = ['#2E75B6', '#10B981', '#F59E0B', '#EC4899', '#6366F1', '#0EA5E9'];
    let series = '';
    if (kind === 'bar') {
      const slotW = plotW / data.length;
      const barW = Math.min(54, Math.max(16, slotW * 0.58));
      series = data
        .map((d, i) => {
          const val = Math.max(0, Number(d.value) || 0);
          const bh = (val / maxVal) * plotH;
          const x = padL + i * slotW + (slotW - barW) / 2;
          const y = padT + plotH - bh;
          const col = palette[i % palette.length];
          return (
            `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="5" fill="${col}" />` +
            `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11" font-weight="600" fill="#1e293b">${val}</text>` +
            `<text x="${(x + barW / 2).toFixed(1)}" y="${h - 18}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11.5" fill="#334155">${escapeHtml(d.label.slice(0, 12))}</text>`
          );
        })
        .join('');
    } else {
      const pts = data.map((d, i) => {
        const val = Math.max(0, Number(d.value) || 0);
        const x = data.length === 1 ? padL + plotW / 2 : padL + (i / (data.length - 1)) * plotW;
        const y = padT + plotH - (val / maxVal) * plotH;
        return { x, y, val, label: d.label };
      });
      const poly = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
      const dots = pts
        .map(
          (p) =>
            `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4.5" fill="#2E75B6" stroke="#ffffff" stroke-width="2" />` +
            `<text x="${p.x.toFixed(1)}" y="${(p.y - 9).toFixed(1)}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11" font-weight="600" fill="#1e293b">${p.val}</text>` +
            `<text x="${p.x.toFixed(1)}" y="${h - 18}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11.5" fill="#334155">${escapeHtml(p.label.slice(0, 12))}</text>`
        )
        .join('');
      series = `<polyline fill="none" stroke="#2E75B6" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" points="${poly}" />${dots}`;
    }

    const svg =
      `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">` +
      `<rect x="1" y="1" width="${w - 2}" height="${h - 2}" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5" />` +
      `<text x="${w / 2}" y="28" text-anchor="middle" font-family="Segoe UI, system-ui, sans-serif" font-size="15" font-weight="700" fill="#0f172a">${escapeHtml(title.trim() || 'Chart')}</text>` +
      gridLines.join('') +
      `<line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="#94a3b8" stroke-width="1.4" />` +
      series +
      `</svg>`;
    return { svg, w, h };
  }

  function openChartBuilder() {
    showChartBar = !showChartBar;
    if (!showChartBar) return;
    // Auto-pull small table data if caret is inside a <table>
    const sel = window.getSelection();
    const el = sel?.anchorNode?.nodeType === Node.ELEMENT_NODE ? (sel.anchorNode as HTMLElement) : sel?.anchorNode?.parentElement;
    const tbl = el?.closest('table');
    if (tbl && tbl.rows.length >= 2) {
      const pulled: Array<{ label: string; value: number }> = [];
      for (let r = 1; r < tbl.rows.length; r += 1) {
        const row = tbl.rows[r];
        if (row.cells.length >= 2) {
          const lbl = (row.cells[0].textContent || '').trim();
          const num = parseFloat((row.cells[1].textContent || '').replace(/[^0-9.-]/g, ''));
          if (lbl && Number.isFinite(num)) pulled.push({ label: lbl, value: num });
        }
      }
      if (pulled.length >= 2) chartRows = pulled;
    }
  }

  async function confirmInsertChart() {
    try {
      const { svg, w, h } = buildChartSvg(chartType, chartTitle, chartRows);
      await rasterizeSvgAndInsert(
        svg,
        `chart_${chartType}_${Date.now()}.png`,
        w,
        h,
        `Chart: ${chartTitle}`,
        76,
        chartTitle
      );
      showChartBar = false;
      onNotify(`Inserted ${chartType} chart.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not insert chart.');
    }
  }

  function formatUnicodeEquation(raw: string): string {
    return raw
      .replaceAll('<=', '≤')
      .replaceAll('>=', '≥')
      .replaceAll('!=', '≠')
      .replaceAll('+-', '±')
      .replaceAll('->', '→')
      .replaceAll('<-', '←')
      .replace(/\bsqrt\b/gi, '√')
      .replace(/\bpi\b/gi, 'π')
      .replace(/\balpha\b/gi, 'α')
      .replace(/\bbeta\b/gi, 'β')
      .replace(/\btheta\b/gi, 'θ')
      .replace(/\bDelta\b/g, 'Δ')
      .replaceAll('^2', '²')
      .replaceAll('^3', '³');
  }

  function confirmInsertEquation() {
    const clean = formatUnicodeEquation(equationDraft.trim());
    if (!clean) return;
    insertHtmlAtCaret(`<div class="doc-equation"><span class="eq-formula">${escapeHtml(clean)}</span></div><p><br></p>`);
    showEquationBar = false;
  }

  function toggleDropCapOnCaret() {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    const node = sel?.anchorNode;
    const el = node?.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node?.parentElement;
    const para = el?.closest('p') as HTMLElement | null;
    if (!para || !editorEl.contains(para)) {
      onNotify('Place your cursor inside a paragraph to toggle Drop Cap.');
      return;
    }
    para.classList.toggle('doc-dropcap');
    scheduleSave();
  }

  function insertFloatingTextBox() {
    insertHtmlAtCaret(
      `<div class="doc-textbox"><p><strong>Text Box</strong></p><p>Click to type callout notes, pull quotes, or sidebars…</p></div><p><br></p>`
    );
    onNotify('Inserted Floating Text Box.');
  }

  function insertCoverPage(preset: 'minimal' | 'executive' | 'academic') {
    if (!editorEl) return;
    const titleSafe = escapeHtml(docTitle.trim() || 'Untitled Document');
    const authorSafe = escapeHtml(coverAuthor.trim() || 'Author Name');
    const dateSafe = escapeHtml(
      new Date().toLocaleDateString(dialect === 'en-GB' ? 'en-GB' : 'en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      })
    );
    let coverHtml = '';
    if (preset === 'minimal') {
      coverHtml =
        `<div class="doc-cover cover-minimal">` +
        `<p style="letter-spacing:0.16em;text-transform:uppercase;font-size:10pt;opacity:0.65;">DOCUMENT</p>` +
        `<h1 style="font-size:28pt;margin:18px 0 8px;">${titleSafe}</h1>` +
        `<p style="font-size:13pt;opacity:0.75;">Subtitle or concise summary</p>` +
        `<hr />` +
        `<p style="margin-top:24px;"><strong>${authorSafe}</strong> · ${dateSafe}</p>` +
        `</div><hr class="juno-page-break" data-page-break="true" />`;
    } else if (preset === 'executive') {
      coverHtml =
        `<div class="doc-cover cover-executive">` +
        `<p style="letter-spacing:0.14em;text-transform:uppercase;font-size:9.5pt;font-weight:700;">EXECUTIVE REPORT</p>` +
        `<h1 style="font-size:26pt;margin:14px 0 10px;">${titleSafe}</h1>` +
        `<p style="font-size:12pt;">Strategic overview, key findings, and recommended next steps.</p>` +
        `<p style="margin-top:28px;"><strong>Prepared by:</strong> ${authorSafe}<br /><strong>Date:</strong> ${dateSafe}</p>` +
        `</div><hr class="juno-page-break" data-page-break="true" />`;
    } else {
      coverHtml =
        `<div class="doc-cover cover-academic" style="text-align:center;">` +
        `<p style="font-size:11pt;letter-spacing:0.08em;text-transform:uppercase;">Department / Institution Name</p>` +
        `<h1 style="font-size:24pt;margin:36px 0 14px;">${titleSafe}</h1>` +
        `<p style="font-size:12pt;">${authorSafe}</p>` +
        `<p style="font-size:11pt;opacity:0.75;">Course · Advisor · ${dateSafe}</p>` +
        `</div><hr class="juno-page-break" data-page-break="true" />`;
    }
    editorEl.innerHTML = sanitizeDocumentHtml(coverHtml + editorEl.innerHTML);
    showCoverPageBar = false;
    refreshOutlineAndCounts();
    scheduleSave();
    onNotify(`Inserted ${preset[0].toUpperCase() + preset.slice(1)} Cover Page.`);
  }

  function getDateTimePresets(): Array<{ label: string; value: string }> {
    const now = new Date();
    const loc = dialect === 'en-GB' ? 'en-GB' : 'en-US';
    const yyyy = now.getFullYear();
    const mm = String(now.getMonth() + 1).padStart(2, '0');
    const dd = String(now.getDate()).padStart(2, '0');
    return [
      {
        label: 'Long Date',
        value: now.toLocaleDateString(loc, { year: 'numeric', month: 'long', day: 'numeric' })
      },
      { label: 'ISO Date', value: `${yyyy}-${mm}-${dd}` },
      { label: 'Short Date', value: now.toLocaleDateString(loc) },
      {
        label: 'Date & Time',
        value: now.toLocaleString(loc, {
          month: 'short',
          day: 'numeric',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit'
        })
      }
    ];
  }

  function insertCrossReference(targetType: 'heading' | 'figure', targetId: string, label: string) {
    const prefix = targetType === 'heading' ? 'See Section: ' : 'See ';
    insertHtmlAtCaret(
      `<a class="doc-xref" href="#xref-${escapeHtml(targetId)}">${escapeHtml(prefix + label)}</a> `
    );
    showCrossRefBar = false;
    onNotify(`Inserted cross-reference to "${label}".`);
  }

  function jumpToCrossRef(href: string) {
    if (!editorEl) return;
    const rawId = href.replace(/^#xref-/, '');
    const target =
      (editorEl.querySelector(`[data-juno-hid="${rawId}"]`) as HTMLElement | null) ||
      (editorEl.querySelector(`[data-juno-fid="${rawId}"]`) as HTMLElement | null);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      target.classList.remove('juno-heading-flash');
      void target.offsetWidth;
      target.classList.add('juno-heading-flash');
      setTimeout(() => target.classList.remove('juno-heading-flash'), 1900);
    } else {
      onNotify('Target heading or figure no longer exists.');
    }
  }

  function toggleReadMode() {
    if (!readMode && editorEl) {
      readHtmlSnapshot = sanitizeDocumentHtml(editorEl.innerHTML);
    }
    readMode = !readMode;
  }

  // Track Changes: Accept / Reject individually or in bulk
  function acceptTrackedElement(el: HTMLElement) {
    if (!editorEl || !editorEl.contains(el)) return;
    if (el.classList.contains('tc-del')) {
      el.remove();
    } else {
      const parent = el.parentNode;
      if (parent) {
        while (el.firstChild) parent.insertBefore(el.firstChild, el);
        el.remove();
      }
    }
    selectedTrackedEl = null;
    editorEl.normalize();
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function rejectTrackedElement(el: HTMLElement) {
    if (!editorEl || !editorEl.contains(el)) return;
    if (el.classList.contains('tc-ins')) {
      el.remove();
    } else {
      const parent = el.parentNode;
      if (parent) {
        while (el.firstChild) parent.insertBefore(el.firstChild, el);
        el.remove();
      }
    }
    selectedTrackedEl = null;
    editorEl.normalize();
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function acceptAllTrackedChanges() {
    if (!editorEl) return;
    Array.from(editorEl.querySelectorAll('.tc-ins, .tc-del')).forEach((n) => acceptTrackedElement(n as HTMLElement));
    onNotify('Accepted all tracked changes.');
  }

  function rejectAllTrackedChanges() {
    if (!editorEl) return;
    Array.from(editorEl.querySelectorAll('.tc-ins, .tc-del')).forEach((n) => rejectTrackedElement(n as HTMLElement));
    onNotify('Rejected all tracked changes.');
  }

  // Offline APA / MLA / IEEE Citations & Bibliography Formatter
  function addCitationSource() {
    const author = citAuthor.trim();
    const title = citTitle.trim();
    if (!author || !title) return;
    const entry: CitationEntry = {
      id: `cit_${Date.now().toString(36)}`,
      author,
      year: citYear.trim() || 'n.d.',
      title,
      source: citSource.trim() || 'Independent Publication'
    };
    citations = [...citations, entry];
    citAuthor = '';
    citTitle = '';
    citSource = '';
  }

  function formatInTextCitation(entry: CitationEntry, idx: number, style: 'APA' | 'MLA' | 'IEEE'): string {
    const surname = entry.author.split(',')[0].trim().split(/\s+/).slice(-1)[0] || entry.author;
    if (style === 'IEEE') return `[${idx + 1}]`;
    if (style === 'MLA') return `(${surname})`;
    return `(${surname}, ${entry.year})`;
  }

  function insertInTextCitation(entry: CitationEntry, idx: number) {
    const token = formatInTextCitation(entry, idx, citationStyle);
    insertHtmlAtCaret(`<span class="doc-citation">${escapeHtml(token)}</span> `);
  }

  function insertBibliographyBlock() {
    if (citations.length === 0) {
      onNotify('Add at least one citation source first.');
      return;
    }
    const ordered =
      citationStyle === 'IEEE'
        ? citations
        : [...citations].sort((a, b) => a.author.localeCompare(b.author));
    const heading = citationStyle === 'MLA' ? 'Works Cited' : 'References';
    const items = ordered
      .map((c, idx) => {
        const a = escapeHtml(c.author);
        const y = escapeHtml(c.year);
        const t = escapeHtml(c.title);
        const s = escapeHtml(c.source);
        if (citationStyle === 'IEEE') {
          return `<p class="doc-bib-item">[${idx + 1}] ${a}, “${t},” <em>${s}</em>, ${y}.</p>`;
        }
        if (citationStyle === 'MLA') {
          return `<p class="doc-bib-item">${a}. <em>${t}</em>. ${s}, ${y}.</p>`;
        }
        return `<p class="doc-bib-item">${a} (${y}). <em>${t}</em>. ${s}.</p>`;
      })
      .join('');
    insertHtmlAtCaret(`<h2>${heading}</h2>${items}<p><br></p>`);
    onNotify(`Inserted ${citationStyle} bibliography (${ordered.length} sources).`);
  }

  // Storyboard -> Word Margin Comment
  function handleStoryboardSendToComment(node: StoryboardNode) {
    const typeLabel = (NODE_TYPE_META[node.node_type] ?? NODE_TYPE_META.scene).label;
    const rawAnchor = node.section_anchor.trim();
    const matchedHeading =
      outlineItems.find((h) => h.id === rawAnchor) ||
      outlineItems.find((h) => h.text.trim().toLowerCase() === rawAnchor.toLowerCase());
    const anchorLabel = matchedHeading?.text || rawAnchor;
    const quote = anchorLabel || node.title.trim() || 'Storyboard Note';
    const detail = node.summary.trim() || `Linked from Storyboard (${typeLabel}).`;
    comments = [
      {
        id: `c_sb_${Date.now().toString(36)}`,
        quote,
        text: `[${typeLabel}: ${node.title.trim() || 'Untitled'}] ${detail}`,
        resolved: false,
        created_at: new Date().toISOString()
      },
      ...comments
    ];
    scheduleSave();
    rightInspectorOpen = true;
    sidebarTab = 'comments';
    onNotify(anchorLabel ? `Attached Word comment linked to "${anchorLabel}".` : `Sent "${node.title}" to Word Comments.`);
  }

  function confirmAddComment() {
    const text = commentDraftText.trim();
    if (!text) return;
    comments = [
      { id: `c_${Date.now()}`, quote: commentDraftQuote, text, resolved: false, created_at: new Date().toISOString() },
      ...comments
    ];
    commentDraftText = '';
    commentDraftQuote = '';
    showCommentBar = false;
    rightInspectorOpen = true;
    sidebarTab = 'comments';
    scheduleSave();
  }

  // Real Find & Replace with advancing next/prev cursor, case & whole-word toggles
  function recomputeFindMatches() {
    if (!editorEl || !findQuery) {
      findMatches = [];
      activeMatchIdx = 0;
      return;
    }
    const { text } = extractEditorSegments(editorEl);
    const escaped = findQuery.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pattern = findWholeWord ? `\\b${escaped}\\b` : escaped;
    const re = new RegExp(pattern, findCaseSensitive ? 'g' : 'gi');
    const hits: Array<{ start: number; end: number }> = [];
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      hits.push({ start: m.index, end: m.index + m[0].length });
      if (m[0].length === 0) re.lastIndex += 1;
      if (hits.length > 2000) break;
    }
    findMatches = hits;
    if (activeMatchIdx >= hits.length) activeMatchIdx = 0;
  }

  function selectFindMatch(idx: number) {
    if (!editorEl || findMatches.length === 0) return;
    const safeIdx = ((idx % findMatches.length) + findMatches.length) % findMatches.length;
    activeMatchIdx = safeIdx;
    const hit = findMatches[safeIdx];
    const { segments } = extractEditorSegments(editorEl);
    const range = makeRangeForOffsets(segments, hit.start, hit.end);
    if (range) {
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
      const el = range.startContainer.parentElement;
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  function replaceCurrentMatch() {
    if (!editorEl || findMatches.length === 0) return;
    const hit = findMatches[activeMatchIdx];
    const { segments } = extractEditorSegments(editorEl);
    const range = makeRangeForOffsets(segments, hit.start, hit.end);
    if (!range) return;
    range.deleteContents();
    range.insertNode(document.createTextNode(replaceQuery));
    editorEl.normalize();
    recomputeFindMatches();
    if (findMatches.length > 0) selectFindMatch(activeMatchIdx);
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function replaceAllMatches() {
    if (!editorEl || findMatches.length === 0) return;
    const count = findMatches.length;
    for (const hit of [...findMatches].reverse()) {
      const { segments } = extractEditorSegments(editorEl);
      const range = makeRangeForOffsets(segments, hit.start, hit.end);
      if (range) {
        range.deleteContents();
        range.insertNode(document.createTextNode(replaceQuery));
      }
    }
    editorEl.normalize();
    recomputeFindMatches();
    refreshOutlineAndCounts();
    scheduleSave();
    onNotify(`Replaced ${count} occurrences.`);
  }

  // Editor Events (strict C-01 paste sanitization + offline clipboard image upload)
  function handleEditorPaste(e: ClipboardEvent) {
    const items = Array.from(e.clipboardData?.items ?? []);
    const imgFiles: File[] = [];
    for (const item of items) {
      if (item.kind === 'file' && item.type.startsWith('image/')) {
        const f = item.getAsFile();
        if (f) imgFiles.push(f);
      }
    }
    if (imgFiles.length > 0) {
      e.preventDefault();
      void uploadAndInsertImageFiles(imgFiles);
      return;
    }
    e.preventDefault();
    const html = e.clipboardData?.getData('text/html');
    const plain = e.clipboardData?.getData('text/plain') || '';
    if (html && html.trim()) {
      document.execCommand('insertHTML', false, sanitizeDocumentHtml(html));
    } else if (plain) {
      document.execCommand('insertText', false, plain);
    }
    refreshOutlineAndCounts();
    scheduleSave();
    scheduleGrammar();
  }

  function handlePaperDragOver(e: DragEvent) {
    const types = Array.from(e.dataTransfer?.types ?? []);
    if (types.includes('Files')) {
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      isPaperDropActive = true;
    }
  }

  function handlePaperDragLeave(e: DragEvent) {
    const rel = e.relatedTarget as Node | null;
    if (!rel || !(e.currentTarget as HTMLElement).contains(rel)) {
      isPaperDropActive = false;
    }
  }

  function handlePaperDrop(e: DragEvent) {
    isPaperDropActive = false;
    const files = Array.from(e.dataTransfer?.files ?? []);
    const imgs = files.filter((f) => f.type.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(f.name));
    if (imgs.length > 0) {
      e.preventDefault();
      void uploadAndInsertImageFiles(imgs);
    }
  }

  function handleEditorInput() {
    refreshOutlineAndCounts();
    if (showFindBar) recomputeFindMatches();
    scheduleSave();
    scheduleGrammar();
  }

  function handleEditorKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key === '/') {
      e.preventDefault();
      openWordQuickInsert(false);
      return;
    }
    if (!e.ctrlKey && !e.metaKey && !e.altKey && e.key === '/' && editorEl) {
      const sel = window.getSelection();
      if (sel && sel.rangeCount > 0 && sel.isCollapsed && editorEl.contains(sel.anchorNode)) {
        const anchorEl =
          sel.anchorNode?.nodeType === Node.ELEMENT_NODE
            ? (sel.anchorNode as HTMLElement)
            : sel.anchorNode?.parentElement;
        if (!anchorEl?.closest('pre, code, .juno-code-block')) {
          let atBoundary = false;
          if (sel.anchorNode?.nodeType === Node.TEXT_NODE) {
            const txt = (sel.anchorNode as Text).data.slice(0, sel.anchorOffset);
            atBoundary = txt.length === 0 || /\s$/.test(txt);
          } else {
            atBoundary = true;
          }
          if (atBoundary) {
            queueMicrotask(() => openWordQuickInsert(true));
          }
        }
      }
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>');
      return;
    }

    // Track Changes interception (wraps typed chars in `.tc-ins` and deletions in `.tc-del`)
    if (trackChangesOn && editorEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const sel = window.getSelection();
      if (!sel || sel.rangeCount === 0) return;
      const range = sel.getRangeAt(0);
      if (!editorEl.contains(range.commonAncestorContainer)) return;

      if (e.key.length === 1) {
        e.preventDefault();
        if (!range.collapsed) {
          const delText = range.toString();
          range.deleteContents();
          if (delText) {
            const delEl = document.createElement('del');
            delEl.className = 'tc-del';
            delEl.textContent = delText;
            range.insertNode(delEl);
            range.setStartAfter(delEl);
            range.collapse(true);
          }
        }
        const anchorEl =
          range.startContainer.nodeType === Node.ELEMENT_NODE
            ? (range.startContainer as HTMLElement)
            : range.startContainer.parentElement;
        const existingIns = anchorEl?.closest('.tc-ins') as HTMLElement | null;
        if (existingIns && editorEl.contains(existingIns)) {
          const tNode = document.createTextNode(e.key);
          range.insertNode(tNode);
          range.setStartAfter(tNode);
          range.collapse(true);
        } else {
          const ins = document.createElement('span');
          ins.className = 'tc-ins';
          ins.textContent = e.key;
          range.insertNode(ins);
          range.setStart(ins.firstChild!, 1);
          range.collapse(true);
        }
        sel.removeAllRanges();
        sel.addRange(range);
        refreshOutlineAndCounts();
        scheduleSave();
        return;
      }

      if (e.key === 'Backspace' || e.key === 'Delete') {
        const anchorEl =
          range.startContainer.nodeType === Node.ELEMENT_NODE
            ? (range.startContainer as HTMLElement)
            : range.startContainer.parentElement;
        // Let normal deletion work inside user's own uncommitted `.tc-ins`
        if (anchorEl?.closest('.tc-ins')) return;

        if (!range.collapsed) {
          e.preventDefault();
          const delText = range.toString();
          range.deleteContents();
          if (delText) {
            const delEl = document.createElement('del');
            delEl.className = 'tc-del';
            delEl.textContent = delText;
            range.insertNode(delEl);
            range.setStartAfter(delEl);
            range.collapse(true);
            sel.removeAllRanges();
            sel.addRange(range);
            refreshOutlineAndCounts();
            scheduleSave();
          }
          return;
        }

        // Single-character Backspace inside text node -> mark as `.tc-del`
        if (e.key === 'Backspace' && range.startContainer.nodeType === Node.TEXT_NODE && range.startOffset > 0) {
          e.preventDefault();
          const tn = range.startContainer as Text;
          const pos = range.startOffset;
          const ch = tn.data[pos - 1];
          const before = tn.data.slice(0, pos - 1);
          const after = tn.data.slice(pos);
          tn.data = before;
          const delEl = document.createElement('del');
          delEl.className = 'tc-del';
          delEl.textContent = ch;
          const afterNode = document.createTextNode(after);
          tn.after(delEl, afterNode);
          const nextRange = document.createRange();
          nextRange.setStart(tn, before.length);
          nextRange.collapse(true);
          sel.removeAllRanges();
          sel.addRange(nextRange);
          refreshOutlineAndCounts();
          scheduleSave();
        }
      }
    }
  }

  function handleEditorClick(e?: MouseEvent) {
    const target = e?.target as HTMLElement | null;
    if (target && target.tagName === 'INPUT' && (target as HTMLInputElement).type === 'checkbox') {
      const cb = target as HTMLInputElement;
      if (cb.checked) cb.setAttribute('checked', 'checked');
      else cb.removeAttribute('checked');
      scheduleSave();
      return;
    }
    const tocRefreshHit = target?.closest('a.juno-toc-refresh') as HTMLAnchorElement | null;
    if (tocRefreshHit && editorEl?.contains(tocRefreshHit)) {
      e?.preventDefault();
      refreshTableOfContents();
      return;
    }
    const tocLinkHit = target?.closest('a.juno-toc-link') as HTMLAnchorElement | null;
    if (tocLinkHit && editorEl?.contains(tocLinkHit)) {
      e?.preventDefault();
      const href = tocLinkHit.getAttribute('href') || '';
      const anchorId = href.replace(/^#toc-/, '');
      if (anchorId) jumpToHeading(anchorId);
      return;
    }
    const xrefHit = target?.closest('a.doc-xref') as HTMLAnchorElement | null;
    if (xrefHit && editorEl?.contains(xrefHit)) {
      e?.preventDefault();
      jumpToCrossRef(xrefHit.getAttribute('href') || '');
      return;
    }
    const bmHit = target?.closest('a.doc-bookmark') as HTMLAnchorElement | null;
    if (bmHit && editorEl?.contains(bmHit)) {
      e?.preventDefault();
      jumpToBookmark(bmHit.getAttribute('href') || '');
      return;
    }
    const trackedHit = target?.closest('.tc-ins, .tc-del') as HTMLElement | null;
    if (trackedHit && editorEl?.contains(trackedHit)) {
      const rect = trackedHit.getBoundingClientRect();
      selectedTrackedEl = {
        el: trackedHit,
        kind: trackedHit.classList.contains('tc-del') ? 'del' : 'ins',
        x: Math.max(16, Math.min(window.innerWidth - 220, rect.left)),
        y: Math.max(68, rect.top - 40)
      };
      return;
    }
    selectedTrackedEl = null;

    if (target && target.tagName === 'IMG') {
      const img = target as HTMLImageElement;
      const figure = (img.closest('figure') as HTMLElement) || img;
      const rect = img.getBoundingClientRect();
      selectedImgToolbar = {
        figure,
        img,
        x: Math.max(16, Math.min(window.innerWidth - 360, rect.left)),
        y: Math.max(68, rect.top - 42)
      };
      return;
    }
    selectedImgToolbar = null;
    applyPaintedStyleIfActive();
    updateContextualCaretState();
    const selText = window.getSelection()?.toString().trim() || '';
    trSelection = selText;
    if (selText && rightInspectorOpen && sidebarTab === 'translate') {
      void runDocTranslate();
    }
  }

  // ------------------------------------------------------------------
  // Double-Click In-Place Header & Footer Editing (MS Word Parity)
  // ------------------------------------------------------------------
  type HfVariant = 'first' | 'even' | 'default';
  type HfSlot = 'left' | 'center' | 'right';
  type HfTextKey =
    | 'header_left'
    | 'header_center'
    | 'header_right'
    | 'footer_left'
    | 'footer_center'
    | 'footer_right'
    | 'first_header_left'
    | 'first_header_center'
    | 'first_header_right'
    | 'first_footer_left'
    | 'first_footer_center'
    | 'first_footer_right'
    | 'even_header_left'
    | 'even_header_center'
    | 'even_header_right'
    | 'even_footer_left'
    | 'even_footer_center'
    | 'even_footer_right';

  function getHfVariantForPage(pIdx: number): HfVariant {
    if (hfConfig.different_first_page && pIdx === 0) return 'first';
    if (hfConfig.different_odd_even && (pIdx + 1) % 2 === 0) return 'even';
    return 'default';
  }

  function getHfKey(zone: 'header' | 'footer', variant: HfVariant, slot: HfSlot): HfTextKey {
    const prefix = variant === 'first' ? 'first_' : variant === 'even' ? 'even_' : '';
    return `${prefix}${zone}_${slot}` as HfTextKey;
  }

  function getHfBandLabel(zone: 'header' | 'footer', pIdx: number): string {
    const zLabel = zone === 'header' ? 'Header' : 'Footer';
    if (hfConfig.different_first_page && pIdx === 0) return `First Page ${zLabel}`;
    if (hfConfig.different_odd_even) {
      return (pIdx + 1) % 2 === 0 ? `Even Page ${zLabel}` : `Odd Page ${zLabel}`;
    }
    return zLabel;
  }

  function toRomanNumeral(num: number, upper: boolean): string {
    if (num <= 0) return String(num);
    const table: Array<[number, string]> = [
      [1000, 'm'],
      [900, 'cm'],
      [500, 'd'],
      [400, 'cd'],
      [100, 'c'],
      [90, 'xc'],
      [50, 'l'],
      [40, 'xl'],
      [10, 'x'],
      [9, 'ix'],
      [5, 'v'],
      [4, 'iv'],
      [1, 'i']
    ];
    let rem = num;
    let out = '';
    for (const [val, sym] of table) {
      while (rem >= val) {
        out += sym;
        rem -= val;
      }
    }
    return upper ? out.toUpperCase() : out;
  }

  function formatPageNumberValue(num: number): string {
    if (hfConfig.page_num_format === 'roman_lower') return toRomanNumeral(num, false);
    if (hfConfig.page_num_format === 'roman_upper') return toRomanNumeral(num, true);
    return String(num);
  }

  function expandHfTokens(raw: string, pIdx: number, total: number): string {
    if (!raw) return '';
    const curNum = hfConfig.page_num_start + pIdx;
    const totalNum = Math.max(curNum, hfConfig.page_num_start + total - 1);
    const today = new Date().toLocaleDateString(dialect === 'en-GB' ? 'en-GB' : 'en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
    return raw
      .replace(/\{page\}/gi, formatPageNumberValue(curNum))
      .replace(/\{pages\}/gi, formatPageNumberValue(totalNum))
      .replace(/\{date\}/gi, today)
      .replace(/\{title\}/gi, docTitle.trim() || 'Untitled Document');
  }

  function getRenderedHfSlots(zone: 'header' | 'footer', pIdx: number, total: number): { left: string; center: string; right: string } {
    const variant = getHfVariantForPage(pIdx);
    const rawL = hfConfig[getHfKey(zone, variant, 'left')] || '';
    const rawC = hfConfig[getHfKey(zone, variant, 'center')] || '';
    const rawR = hfConfig[getHfKey(zone, variant, 'right')] || '';
    let left = expandHfTokens(rawL, pIdx, total);
    let center = expandHfTokens(rawC, pIdx, total);
    let right = expandHfTokens(rawR, pIdx, total);

    const suppressAutoOnFirst = hfConfig.different_first_page && pIdx === 0;
    const hasExplicitPn = /\{page\}/i.test(`${rawL} ${rawC} ${rawR}`);
    if (hfConfig.show_page_numbers && hfConfig.page_num_position === zone && !suppressAutoOnFirst && !hasExplicitPn) {
      const curNum = hfConfig.page_num_start + pIdx;
      const totalNum = Math.max(curNum, hfConfig.page_num_start + total - 1);
      const pnStr =
        hfConfig.page_num_format === 'page_x_of_y'
          ? `Page ${formatPageNumberValue(curNum)} of ${formatPageNumberValue(totalNum)}`
          : formatPageNumberValue(curNum);
      if (hfConfig.page_num_align === 'left') {
        left = left ? `${left}  ${pnStr}` : pnStr;
      } else if (hfConfig.page_num_align === 'center') {
        center = center ? `${center}  ${pnStr}` : pnStr;
      } else {
        right = right ? `${right}  ${pnStr}` : pnStr;
      }
    }
    return { left, center, right };
  }

  function updateHfConfig(patch: Partial<DocHeaderFooter>) {
    hfConfig = { ...hfConfig, ...patch };
    showPageNumbers = hfConfig.show_page_numbers;
    headerText = hfConfig.header_left || hfConfig.header_center || hfConfig.header_right || '';
    footerText = hfConfig.footer_left || hfConfig.footer_center || hfConfig.footer_right || '';
    scheduleSave();
  }

  function updateHfSlotText(zone: 'header' | 'footer', pIdx: number, slot: HfSlot, value: string) {
    const variant = getHfVariantForPage(pIdx);
    const key = getHfKey(zone, variant, slot);
    updateHfConfig({ [key]: value } as Partial<DocHeaderFooter>);
  }

  async function enterHeaderFooterMode(zone: 'header' | 'footer', pIdx = 0, slot: HfSlot = 'left') {
    const clampedPage = Math.max(0, Math.min(pageCount - 1, pIdx));
    hfEditZone = zone;
    hfActivePageIdx = clampedPage;
    hfActiveSlot = slot;
    await tick();
    const sel = `input[data-hf-input="${clampedPage}-${zone}-${slot}"]`;
    const el = paperStageEl?.querySelector<HTMLInputElement>(sel);
    el?.focus();
    el?.select();
  }

  function exitHeaderFooterMode() {
    if (hfEditZone === null) return;
    hfEditZone = null;
    scheduleSave();
    void tick().then(() => editorEl?.focus());
  }

  function insertHfQuickField(token: '{page}' | '{pages}' | '{date}' | '{title}') {
    const zone = hfEditZone ?? 'header';
    const variant = getHfVariantForPage(hfActivePageIdx);
    const key = getHfKey(zone, variant, hfActiveSlot);
    const cur = hfConfig[key] || '';
    const next = cur && !cur.endsWith(' ') ? `${cur} ${token}` : `${cur}${token}`;
    updateHfConfig({ [key]: next } as Partial<DocHeaderFooter>);
    void tick().then(() => {
      const sel = `input[data-hf-input="${hfActivePageIdx}-${zone}-${hfActiveSlot}"]`;
      const el = paperStageEl?.querySelector<HTMLInputElement>(sel);
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });
  }

  function applyHeaderPreset(preset: 'blank' | 'three_col' | 'running_rule' | 'title_date' | 'clear') {
    const v = getHfVariantForPage(hfActivePageIdx);
    const kL = getHfKey('header', v, 'left');
    const kC = getHfKey('header', v, 'center');
    const kR = getHfKey('header', v, 'right');
    if (preset === 'clear') {
      updateHfConfig({ [kL]: '', [kC]: '', [kR]: '', header_border: false } as Partial<DocHeaderFooter>);
    } else if (preset === 'blank') {
      updateHfConfig({ [kL]: '{title}', [kC]: '', [kR]: '' } as Partial<DocHeaderFooter>);
    } else if (preset === 'three_col') {
      updateHfConfig({ [kL]: '{title}', [kC]: 'Draft', [kR]: '{date}' } as Partial<DocHeaderFooter>);
    } else if (preset === 'running_rule') {
      updateHfConfig({ [kL]: '{title}', [kC]: '', [kR]: '{date}', header_border: true } as Partial<DocHeaderFooter>);
    } else if (preset === 'title_date') {
      updateHfConfig({ [kL]: '{title}', [kC]: '', [kR]: '{date}' } as Partial<DocHeaderFooter>);
    }
    void enterHeaderFooterMode('header', hfActivePageIdx, 'left');
  }

  function applyFooterPreset(preset: 'blank' | 'three_col' | 'page_x_of_y' | 'confidential' | 'clear') {
    const v = getHfVariantForPage(hfActivePageIdx);
    const kL = getHfKey('footer', v, 'left');
    const kC = getHfKey('footer', v, 'center');
    const kR = getHfKey('footer', v, 'right');
    if (preset === 'clear') {
      updateHfConfig({ [kL]: '', [kC]: '', [kR]: '', footer_border: false, show_page_numbers: false } as Partial<DocHeaderFooter>);
    } else if (preset === 'blank') {
      updateHfConfig({ [kL]: '', [kC]: '', [kR]: '' } as Partial<DocHeaderFooter>);
    } else if (preset === 'three_col') {
      updateHfConfig({ [kL]: '{title}', [kC]: '{date}', [kR]: 'Page {page} of {pages}', show_page_numbers: true } as Partial<DocHeaderFooter>);
    } else if (preset === 'page_x_of_y') {
      updateHfConfig({
        [kL]: '',
        [kC]: '',
        [kR]: '',
        show_page_numbers: true,
        page_num_position: 'footer',
        page_num_align: 'right',
        page_num_format: 'page_x_of_y'
      } as Partial<DocHeaderFooter>);
    } else if (preset === 'confidential') {
      updateHfConfig({
        [kL]: 'Confidential',
        [kC]: '',
        [kR]: 'Page {page} of {pages}',
        footer_border: true,
        show_page_numbers: true
      } as Partial<DocHeaderFooter>);
    }
    void enterHeaderFooterMode('footer', hfActivePageIdx, 'left');
  }

  function detectHfHitFromPointer(e: MouseEvent): { zone: 'header' | 'footer'; pageIdx: number; slot: HfSlot } | null {
    if (!paperStageEl) return null;
    const rect = paperStageEl.getBoundingClientRect();
    const scale = Math.max(0.25, zoom / 100);
    const stageX = (e.clientX - rect.left) / scale;
    const stageY = (e.clientY - rect.top) / scale;
    const isSideBySide = viewLayout === 'side_by_side' && pageCount > 1;
    const colStride = paperWidthPx + PAGE_GAP_PX;
    const rowStride = paperMinHeightPx + PAGE_GAP_PX;
    const colIdx = isSideBySide ? Math.max(0, Math.min(1, Math.floor(stageX / colStride))) : 0;
    const rowIdx = Math.max(0, Math.floor(stageY / rowStride));
    const pageIdx = isSideBySide ? rowIdx * 2 + colIdx : rowIdx;
    if (pageIdx < 0 || pageIdx >= pageCount) return null;

    const localX = isSideBySide ? stageX - colIdx * colStride : stageX;
    const localY = stageY - rowIdx * rowStride;
    if (localX < 0 || localX > paperWidthPx || localY < 0 || localY > paperMinHeightPx) return null;

    const innerW = Math.max(60, paperWidthPx - paperMarginPx.left - paperMarginPx.right);
    const relX = (localX - paperMarginPx.left) / innerW;
    const slot: HfSlot = relX > 0.66 ? 'right' : relX > 0.33 ? 'center' : 'left';
    const topBandH = Math.max(46, paperMarginPx.top - 4);
    const botBandH = Math.max(46, paperMarginPx.bottom - 4);

    if (localY <= topBandH) return { zone: 'header', pageIdx, slot };
    if (localY >= paperMinHeightPx - botBandH) return { zone: 'footer', pageIdx, slot };
    return null;
  }

  function handleEditorDblClick(e: MouseEvent) {
    const hfHit = detectHfHitFromPointer(e);
    if (hfHit) {
      e.preventDefault();
      window.getSelection()?.removeAllRanges();
      void enterHeaderFooterMode(hfHit.zone, hfHit.pageIdx, hfHit.slot);
      return;
    }
    const word = (window.getSelection()?.toString() || '').trim();
    if (word && /^[A-Za-z'-]{2,40}$/.test(word)) {
      dictLookupWord = word;
      rightInspectorOpen = true;
      sidebarTab = 'dictionary';
    }
  }

  function handleStudioKeydown(e: KeyboardEvent) {
    if (hfEditZone !== null && e.key === 'Escape') {
      e.preventDefault();
      exitHeaderFooterMode();
      return;
    }
    if (readMode && e.key === 'Escape') {
      e.preventDefault();
      readMode = false;
      return;
    }
    if (wordMode === 'songwriting') return;
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'f' || e.key.toLowerCase() === 'h')) {
      e.preventDefault();
      showFindBar = true;
      recomputeFindMatches();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'g') {
      e.preventDefault();
      goToPageInput = currentPageNum;
      showGoToPageBar = !showGoToPageBar;
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      showLinkBar = true;
    } else if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'c') {
      e.preventDefault();
      activateFormatPainter();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      void persistActiveDocument();
      onNotify('Saved document.');
    }
  }

  // Import / Export / Versions / Templates
  async function handleImportFile(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) return;
    try {
      const res = await importDocxFile(file, dialect);
      documents = [res.document, ...documents];
      await selectDocument(res.document);
      onNotify(`Imported "${file.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Import failed.');
    }
  }

  async function handleExport(fmt: DocExportFormat | 'pdf') {
    await persistActiveDocument();
    if (fmt === 'pdf') {
      window.print();
      return;
    }
    if (activeDocId === null) return;
    const a = document.createElement('a');
    a.href = getDocumentExportUrl(activeDocId, fmt);
    a.download = `${docTitle || 'document'}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  async function refreshVersions() {
    if (activeDocId === null) return;
    try {
      versions = (await listDocumentVersions(activeDocId)).versions;
    } catch {
      versions = [];
    }
  }

  async function handleSaveCheckpoint() {
    if (activeDocId === null) return;
    await persistActiveDocument();
    try {
      await createDocumentVersion(activeDocId, `Checkpoint (${liveWordCount}w)`);
      await refreshVersions();
      onNotify('Saved version checkpoint.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Checkpoint failed.');
    }
  }

  async function handleRestoreVersion(v: DocumentVersion) {
    if (activeDocId === null) return;
    try {
      const res = await restoreDocumentVersion(activeDocId, v.id);
      documents = documents.map((d) => (d.id === res.document.id ? res.document : d));
      await selectDocument(res.document);
      showVersionsPanel = false;
      onNotify(`Restored "${v.label}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Restore failed.');
    }
  }

  async function openTemplatesModal() {
    showTemplatesModal = true;
    if (templates.length === 0) {
      try {
        templates = (await listDocumentTemplates()).templates;
      } catch {
        templates = [];
      }
    }
  }

  async function createFromGalleryTemplate(tpl: WordGalleryTemplate) {
    try {
      const res = await createDocument({
        title: tpl.title,
        content_html: tpl.content_html,
        dialect,
        page_size: tpl.page_size,
        margins: tpl.margins,
        orientation: tpl.orientation,
        paper_style: tpl.paper_style,
        header_text: tpl.header_text,
        footer_text: tpl.footer_text,
        line_spacing: tpl.line_spacing
      });
      documents = [res.document, ...documents];
      columns = tpl.columns;
      ribbonTab = 'home';
      await selectDocument(res.document);
      onNotify(`Created "${tpl.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create from template.');
    }
  }

  async function createFromTemplate(tpl: DocumentTemplate) {
    try {
      const res = await createDocument({
        title: tpl.name,
        content_html: tpl.content_html,
        dialect,
        page_size: tpl.page_size,
        margins: tpl.margins,
        orientation: tpl.orientation,
        line_spacing: tpl.line_spacing
      });
      documents = [res.document, ...documents];
      showTemplatesModal = false;
      await selectDocument(res.document);
      onNotify(`Created from template "${tpl.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Template failed.');
    }
  }

  async function openGalleryModal() {
    showGalleryModal = true;
    try {
      galleryItems = (await getGallery()).items;
    } catch {
      galleryItems = [];
    }
  }

  function handleWordDictate() {
    if (editorEl) {
      editorEl.focus();
    }
    window.dispatchEvent(
      new CustomEvent('juno:open-voice-orb', {
        detail: { mode: 'dictate', autoStart: true }
      })
    );
  }

  function handleWordReadAloud() {
    const sel = window.getSelection()?.toString().trim() || '';
    const text = (sel || (editorEl ? extractEditorSegments(editorEl).text.trim() : '')).slice(0, 6000);
    if (!text) {
      onNotify('Write or select text in your document first to read aloud.');
      return;
    }
    window.dispatchEvent(
      new CustomEvent('juno:open-voice-orb', {
        detail: { mode: 'tts', text, autoStartTts: true }
      })
    );
  }

  function handleOptInAiPolish() {
    if (!editorEl) return;
    const sel = window.getSelection()?.toString().trim();
    const snippet = (sel || extractEditorSegments(editorEl).text.trim()).slice(0, 3200);
    if (!snippet) {
      onNotify('Write or select text first.');
      return;
    }
    onAskAi(`Polish this ${dialect} excerpt from "${docTitle}" while preserving my voice:\n\n${snippet}`);
  }

  function updateSelectedImageWidth(pct: number) {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.img.style.width = `${pct}%`;
    scheduleSave();
  }

  function updateSelectedImageAlign(align: 'left' | 'center' | 'right') {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.figure.style.textAlign = align;
    scheduleSave();
  }

  function deleteSelectedImage() {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.figure.remove();
    selectedImgToolbar = null;
    scheduleSave();
  }

  $effect(() => {
    engineScheduler.setUnsaved('word-doc', saveState === 'dirty');
  });

  $effect(() => {
    const el = editorEl;
    editorResizeObs?.disconnect();
    if (el && typeof ResizeObserver !== 'undefined') {
      editorResizeObs = new ResizeObserver(() => {
        measuredContentHeight = Math.max(paperMinHeightPx, el.scrollHeight + 48);
      });
      editorResizeObs.observe(el);
    }
  });

  onMount(() => {
    void (async () => {
      try {
        const res = await listDocuments();
        documents = res.documents;
        if (documents.length > 0) await selectDocument(documents[0]);
        else await handleNewDocument(true);
      } catch {
        onNotify('Could not load documents from local SQLite.');
      }
    })();
  });

  onDestroy(() => {
    engineScheduler.setUnsaved('word-doc', false);
    clearGrammarHighlights();
    editorResizeObs?.disconnect();
    if (saveTimer) clearTimeout(saveTimer);
    if (grammarTimer) clearTimeout(grammarTimer);
    if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
  });
</script>

<svelte:window onkeydown={handleStudioKeydown} />

<div class="word-outer-wrap">
  <!-- Compact Unified Top Bar: Document Title + Mode Switcher (Document | Storyboard | Songwriting) + Drawer Toggles -->
  <header class="word-top-bar aerogel-rain no-print">
    <div class="wt-left">
      {#if wordMode !== 'songwriting'}
        <button
          type="button"
          class="ic-toggle inner-fill"
          class:active={leftSidebarOpen}
          onclick={() => (leftSidebarOpen = !leftSidebarOpen)}
          title="Documents & Outline"
          aria-label="Toggle Documents and Outline"
        >☰</button>
        <input
          type="text"
          bind:value={docTitle}
          oninput={scheduleSave}
          placeholder="Document title…"
          class="doc-title-inp font-juno-serif"
          aria-label="Document title"
        />
        <span class="save-dot" title={saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? 'Unsaved changes' : 'Saved locally'}>
          {saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? '•' : '✓'}
        </span>
      {:else}
        <span class="font-juno-serif wt-brand">Juno Word</span>
      {/if}
    </div>

    <div class="wt-modes" role="tablist" aria-label="Word Studio Mode">
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'document'}
        class="wm-tab"
        class:active={wordMode === 'document'}
        onclick={() => (wordMode = 'document')}
      >Document</button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'storyboard'}
        class="wm-tab"
        class:active={wordMode === 'storyboard'}
        onclick={() => {
          refreshOutlineAndCounts();
          wordMode = 'storyboard';
        }}
      >Storyboard{storyboardGraph.scenes.length > 0 ? ` (${storyboardGraph.scenes.length})` : ''}</button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'songwriting'}
        class="wm-tab"
        class:active={wordMode === 'songwriting'}
        title="Songwriting (Versh Mode) — chords, rhymes, voice memos"
        onclick={() => (wordMode = 'songwriting')}
      >Songwriting</button>
    </div>

    <div class="wt-right">
      {#if wordMode !== 'songwriting'}
        <button
          type="button"
          class="ic-toggle inner-fill"
          class:active={rightInspectorOpen}
          onclick={() => (rightInspectorOpen = !rightInspectorOpen)}
          title="Proofreading, Dictionary & Translate"
          aria-label="Toggle Inspector Drawer"
        >
          ✓{#if visibleFindings.length > 0}<span class="badge-num">{visibleFindings.length}</span>{/if}
        </button>
        <button
          type="button"
          class="ic-toggle inner-fill"
          class:active={focusMode}
          onclick={() => {
            focusMode = !focusMode;
            if (focusMode) {
              leftSidebarOpen = false;
              rightInspectorOpen = false;
            }
          }}
          title="Focus Mode"
          aria-label="Toggle Focus Mode"
        >⛶</button>
      {/if}
    </div>
  </header>

  <input bind:this={fileInputEl} type="file" accept=".docx,.md,.txt" class="hidden-file" onchange={handleImportFile} />
  <input bind:this={mediaInputEl} type="file" accept="image/png,image/jpeg,image/webp,image/gif" class="hidden-file" onchange={handleUploadImage} />

  {#if wordMode === 'songwriting'}
    <WordSongwritingMode {onNotify} />
  {:else}
    <div class="word-body">
      <!-- Collapsible Left Documents & Outline Drawer (collapsed by default) -->
      {#if leftSidebarOpen && !focusMode}
        <aside class="aerogel-rain doc-drawer no-print" aria-label="Documents and Outline">
          <div class="dr-head hairline-b">
            <div class="dr-tabs">
              <button type="button" class="dr-tab" class:active={leftRailTab === 'docs'} onclick={() => (leftRailTab = 'docs')}>
                Docs ({documents.length})
              </button>
              <button
                type="button"
                class="dr-tab"
                class:active={leftRailTab === 'outline'}
                onclick={() => {
                  leftRailTab = 'outline';
                  refreshOutlineAndCounts();
                }}
              >
                Outline ({outlineItems.length})
              </button>
            </div>
            <button type="button" class="dr-new inner-fill" onclick={() => handleNewDocument(false)} title="New blank document">+</button>
          </div>

          {#if leftRailTab === 'docs'}
            <div class="dr-list">
              {#each documents as doc (doc.id)}
                <div class="doc-item inner-fill" class:active={doc.id === activeDocId}>
                  <button type="button" class="doc-select" onclick={() => selectDocument(doc)}>
                    <span class="doc-name">{doc.title}</span>
                    <span class="doc-meta">{doc.word_count}w · {doc.dialect}</span>
                  </button>
                  <button type="button" class="doc-del" title="Delete document" onclick={() => handleDeleteDocument(doc)}>×</button>
                </div>
              {/each}
            </div>
          {:else}
            <div class="dr-list">
              {#if outlineItems.length === 0}
                <p class="dr-empty">Add Heading 1–3 titles to build an outline.</p>
              {:else}
                {#each outlineItems as item (item.id)}
                  <button
                    type="button"
                    class="outline-item inner-fill"
                    style="padding-left: {10 + (item.level - 1) * 14}px;"
                    onclick={() => jumpToHeading(item.id)}
                  >
                    <span class="o-lvl">H{item.level}</span>
                    <span class="o-txt">{item.text}</span>
                  </button>
                {/each}
              {/if}
            </div>
          {/if}
        </aside>
      {/if}

      <!-- Main Word Pro Viewport -->
      <section class="aerogel-rain word-canvas-shell">
        {#if !focusMode && wordMode !== 'storyboard'}
          <WordRibbon
            {ribbonTab}
            {fontFamily}
            {fontSize}
            {blockStyle}
            {textColor}
            {highlightColor}
            {formatPainterActive}
            {inTable}
            {pageSize}
            {margins}
            {customMargins}
            {orientation}
            {paperStyle}
            {lineSpacing}
            {paraSpaceAfterPx}
            {columns}
            {watermarkText}
            pageColor={customPageColor}
            {tableStyle}
            {headerText}
            {footerText}
            {showPageNumbers}
            {showFormattingMarks}
            {pageBorder}
            {showLineNumbers}
            {readMode}
            {autoHyphenation}
            {trackChangesOn}
            {trackedChangeCount}
            {dialect}
            {showRuler}
            {viewLayout}
            {focusMode}
            {leftSidebarOpen}
            {rightInspectorOpen}
            onTabChange={(t) => (ribbonTab = t)}
            onNewDoc={() => handleNewDocument(false)}
            onSelectGalleryTemplate={createFromGalleryTemplate}
            onOpenTemplates={openTemplatesModal}
            onImportFile={() => fileInputEl?.click()}
            onExport={handleExport}
            onSaveNow={() => {
              void persistActiveDocument();
              onNotify('Saved.');
            }}
            onOpenVersions={() => {
              showVersionsPanel = !showVersionsPanel;
              if (showVersionsPanel) void refreshVersions();
            }}
            onExec={execFormat}
            onFontFamily={(f) => {
              fontFamily = f;
              execFormat('fontName', f);
            }}
            onFontSize={applyFontSize}
            onApplyStylePreset={applyStylePreset}
            onTextColor={(c) => {
              textColor = c;
              execFormat('foreColor', c);
            }}
            onHighlightColor={(c) => {
              highlightColor = c;
              execFormat('hiliteColor', c);
            }}
            onFormatPainter={activateFormatPainter}
            onOpenFindReplace={() => {
              showFindBar = !showFindBar;
              if (showFindBar) recomputeFindMatches();
            }}
            onOpenGoToPage={() => {
              goToPageInput = currentPageNum;
              showGoToPageBar = !showGoToPageBar;
            }}
            onOpenTablePicker={(e) => {
              const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
              tableGridPos = { x: Math.max(12, Math.min(window.innerWidth - 220, r.left)), y: r.bottom + 6 };
              showTableGrid = !showTableGrid;
              showSymbolsMenu = false;
            }}
            onTableStyle={(s) => (tableStyle = s)}
            onTableRowAdd={() => mutateCurrentTable('addRow')}
            onTableColAdd={() => mutateCurrentTable('addCol')}
            onTableRowDel={() => mutateCurrentTable('delRow')}
            onTableMergeRight={() => mergeTableCellRight()}
            onTableSplitCell={() => splitTableCell()}
            onTableCellFill={(hex) => setTableCellFill(hex)}
            onTableDelete={() => mutateCurrentTable('delTable')}
            onUploadImage={() => mediaInputEl?.click()}
            onOpenGallery={openGalleryModal}
            onOpenShapeBar={() => (showShapeBar = !showShapeBar)}
            onOpenChartBar={openChartBuilder}
            onOpenEquationBar={() => (showEquationBar = !showEquationBar)}
            onOpenCodeBar={() => (showCodeBar = !showCodeBar)}
            onOpenIconPicker={() => (showIconPicker = true)}
            onOpenQuickInsert={() => openWordQuickInsert(false)}
            onToggleDropCap={toggleDropCapOnCaret}
            onOpenBookmarkBar={() => (showBookmarkBar = !showBookmarkBar)}
            onOpenCrossRefBar={() => {
              refreshOutlineAndCounts();
              showCrossRefBar = !showCrossRefBar;
            }}
            onOpenCoverPageBar={() => (showCoverPageBar = !showCoverPageBar)}
            onOpenDateTimeBar={() => (showDateTimeBar = !showDateTimeBar)}
            onInsertTextBox={insertFloatingTextBox}
            onToggleFormattingMarks={() => (showFormattingMarks = !showFormattingMarks)}
            onPageBorder={(b) => (pageBorder = b)}
            onToggleLineNumbers={() => (showLineNumbers = !showLineNumbers)}
            onToggleReadMode={toggleReadMode}
            onOpenLink={() => (showLinkBar = !showLinkBar)}
            onInsertPageBreak={() => insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>')}
            onInsertChecklist={() => insertHtmlAtCaret('<ul class="doc-checklist"><li><input type="checkbox" /> Task item</li></ul><p><br></p>')}
            onInsertCallout={() => insertHtmlAtCaret('<div class="doc-callout"><strong>Note</strong><p>Callout text…</p></div><p><br></p>')}
            onInsertRule={() => insertHtmlAtCaret('<hr /><p><br></p>')}
            onOpenSymbols={(e) => {
              const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
              symbolsPos = { x: Math.max(12, Math.min(window.innerWidth - 260, r.left)), y: r.bottom + 6 };
              showSymbolsMenu = !showSymbolsMenu;
              showTableGrid = false;
            }}
            onPaperStyle={(s) => {
              paperStyle = s;
              scheduleSave();
            }}
            onPageColor={(hex) => {
              customPageColor = hex;
              paperStyle = 'print_white';
            }}
            onWatermark={(txt) => (watermarkText = txt)}
            onPageSize={(s) => {
              pageSize = s;
              scheduleSave();
            }}
            onOrientation={(o) => {
              orientation = o;
              scheduleSave();
            }}
            onMargins={(m) => {
              margins = m;
              scheduleSave();
            }}
            onCustomMargins={(cm) => {
              customMargins = cm;
              margins = 'custom';
              scheduleSave();
            }}
            onColumns={(c) => (columns = c)}
            onToggleHyphenation={() => (autoHyphenation = !autoHyphenation)}
            onLineSpacing={(ls) => {
              lineSpacing = ls;
              scheduleSave();
            }}
            onParaSpaceAfter={(px) => (paraSpaceAfterPx = px)}
            onHeaderText={(t) => {
              updateHfConfig({ header_left: t });
            }}
            onFooterText={(t) => {
              updateHfConfig({ footer_left: t });
            }}
            onTogglePageNumbers={() => {
              updateHfConfig({ show_page_numbers: !hfConfig.show_page_numbers });
            }}
            onEditHeader={() => void enterHeaderFooterMode('header', Math.max(0, currentPageNum - 1), 'left')}
            onEditFooter={() => void enterHeaderFooterMode('footer', Math.max(0, currentPageNum - 1), 'left')}
            onInsertToc={insertTableOfContents}
            onRefreshToc={refreshTableOfContents}
            onOpenFootnote={() => (showFootnoteBar = !showFootnoteBar)}
            onOpenEndnote={() => (showEndnoteBar = !showEndnoteBar)}
            onOpenCitations={() => (showCitationsBar = !showCitationsBar)}
            onDialect={(d) => {
              dialect = d;
              scheduleSave();
              void runGrammarAnalysis();
            }}
            onRunProofread={() => {
              rightInspectorOpen = true;
              sidebarTab = 'grammar';
              void runGrammarAnalysis();
            }}
            onToggleTrackChanges={() => {
              trackChangesOn = !trackChangesOn;
              onNotify(trackChangesOn ? 'Track Changes ON — edits are marked inline.' : 'Track Changes OFF.');
            }}
            onAcceptAllChanges={acceptAllTrackedChanges}
            onRejectAllChanges={rejectAllTrackedChanges}
            onOpenComment={() => {
              commentDraftQuote = window.getSelection()?.toString().trim().slice(0, 140) || '';
              showCommentBar = !showCommentBar;
            }}
            onOpenDictionary={() => {
              rightInspectorOpen = true;
              sidebarTab = 'dictionary';
            }}
            onOpenTranslate={() => {
              rightInspectorOpen = true;
              sidebarTab = 'translate';
              void runDocTranslate();
            }}
            onDictate={handleWordDictate}
            onReadAloud={handleWordReadAloud}
            onAskAi={handleOptInAiPolish}
            onToggleRuler={() => (showRuler = !showRuler)}
            onViewLayout={(v) => (viewLayout = v)}
            onToggleFocus={() => (focusMode = !focusMode)}
            onToggleLeftSidebar={() => (leftSidebarOpen = !leftSidebarOpen)}
            onToggleRightInspector={() => (rightInspectorOpen = !rightInspectorOpen)}
          />
          {#if hfEditZone !== null}
            <HeaderFooterRibbon
              activeZone={hfEditZone}
              activeVariantLabel={getHfBandLabel(hfEditZone, hfActivePageIdx)}
              config={hfConfig}
              onChange={updateHfConfig}
              onSwitchZone={(z) => void enterHeaderFooterMode(z, hfActivePageIdx, hfActiveSlot)}
              onInsertField={insertHfQuickField}
              onApplyHeaderPreset={applyHeaderPreset}
              onApplyFooterPreset={applyFooterPreset}
              onClose={exitHeaderFooterMode}
            />
          {/if}
        {/if}

        <!-- Find & Replace Bar (`Ctrl+H` / `Ctrl+F`) -->
        <FindReplaceBar
          open={showFindBar && wordMode !== 'storyboard'}
          {findQuery}
          {replaceQuery}
          caseSensitive={findCaseSensitive}
          wholeWord={findWholeWord}
          matchCount={findMatches.length}
          {activeMatchIdx}
          onFindChange={(q) => {
            findQuery = q;
            recomputeFindMatches();
          }}
          onReplaceChange={(r) => (replaceQuery = r)}
          onToggleCase={() => {
            findCaseSensitive = !findCaseSensitive;
            recomputeFindMatches();
          }}
          onToggleWholeWord={() => {
            findWholeWord = !findWholeWord;
            recomputeFindMatches();
          }}
          onFindPrev={() => selectFindMatch(activeMatchIdx - 1)}
          onFindNext={() => selectFindMatch(activeMatchIdx + 1)}
          onReplaceOne={replaceCurrentMatch}
          onReplaceAll={replaceAllMatches}
          onClose={() => (showFindBar = false)}
        />

        <!-- Inline Micro-Bars (Link / Footnote / Comment) -->
        {#if showLinkBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input type="url" class="mb-inp inner-fill" bind:value={linkUrlInput} placeholder="https://…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmInsertLink}>Insert Link</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showLinkBar = false)}>×</button>
          </div>
        {/if}
        {#if showFootnoteBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input type="text" class="mb-inp inner-fill" bind:value={footnoteDraftText} placeholder="Footnote text…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmInsertFootnote}>Insert Footnote</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showFootnoteBar = false)}>×</button>
          </div>
        {/if}
        {#if showEndnoteBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input type="text" class="mb-inp inner-fill" bind:value={endnoteDraftText} placeholder="Endnote text (Roman numeral)…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmInsertEndnote}>Insert Endnote</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showEndnoteBar = false)}>×</button>
          </div>
        {/if}
        {#if showBookmarkBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <input type="text" class="mb-inp inner-fill" bind:value={bookmarkDraftName} placeholder="New bookmark name…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmInsertBookmark}>+ Bookmark</button>
            {#if bookmarksList.length > 0}
              <div class="bm-chips">
                {#each bookmarksList as bm (bm.href)}
                  <button type="button" class="bm-chip inner-fill" onclick={() => jumpToBookmark(bm.href)}>🔖 {bm.label}</button>
                {/each}
              </div>
            {/if}
            <button type="button" class="mb-btn inner-fill" onclick={() => (showBookmarkBar = false)}>×</button>
          </div>
        {/if}
        {#if showCoverPageBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <input type="text" class="mb-inp inner-fill cit-sm" bind:value={coverAuthor} placeholder="Author name (optional)…" />
            <button type="button" class="mb-btn inner-fill" onclick={() => insertCoverPage('minimal')}>Minimal Cover</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => insertCoverPage('executive')}>Executive Cover</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => insertCoverPage('academic')}>Academic Cover</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCoverPageBar = false)}>×</button>
          </div>
        {/if}
        {#if showDateTimeBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            {#each getDateTimePresets() as dt (dt.label)}
              <button
                type="button"
                class="bm-chip inner-fill"
                onclick={() => {
                  insertHtmlAtCaret(escapeHtml(dt.value));
                  showDateTimeBar = false;
                }}
              >
                {dt.label}: <strong>{dt.value}</strong>
              </button>
            {/each}
            <button type="button" class="mb-btn inner-fill" onclick={() => (showDateTimeBar = false)}>×</button>
          </div>
        {/if}
        {#if showGoToPageBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input
              type="number"
              min="1"
              max={pageCount}
              class="mb-inp inner-fill cit-yr"
              aria-label="Go to page number"
              title="Page number (1–{pageCount})"
              bind:value={goToPageInput}
              onkeydown={(e) => e.key === 'Enter' && jumpToPageNumber(goToPageInput)}
            />
            <span class="tc-lbl">/ {pageCount}</span>
            <button type="button" class="orange-pop-cta mb-cta" onclick={() => jumpToPageNumber(goToPageInput)}>Go</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showGoToPageBar = false)}>×</button>
          </div>
        {/if}
        {#if showCrossRefBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <span class="tc-lbl" title="Insert jumpable cross-reference">↗</span>
            {#if outlineItems.length === 0 && figureItems.length === 0}
              <span class="tc-lbl">Add headings or figures first.</span>
            {:else}
              <div class="bm-chips">
                {#each outlineItems as h (h.id)}
                  <button type="button" class="bm-chip inner-fill" onclick={() => insertCrossReference('heading', h.id, h.text)}>
                    H{h.level}: {h.text.slice(0, 28)}
                  </button>
                {/each}
                {#each figureItems as fg (fg.id)}
                  <button type="button" class="bm-chip inner-fill" onclick={() => insertCrossReference('figure', fg.id, fg.label)}>
                    🖼 {fg.label}
                  </button>
                {/each}
              </div>
            {/if}
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCrossRefBar = false)}>×</button>
          </div>
        {/if}
        {#if showShapeBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <select class="mb-sel inner-fill" bind:value={shapeKind} aria-label="Shape type">
              <option value="rect">Rectangle</option>
              <option value="rounded">Rounded Box</option>
              <option value="arrow">Arrow</option>
              <option value="line">Arrow Line</option>
              <option value="callout">Callout</option>
            </select>
            <input type="text" class="mb-inp inner-fill" bind:value={shapeLabel} placeholder="Shape label (optional)…" />
            <ColorPalettePicker value={shapeColor} variant="swatch" title="Shape accent color" onChange={(hex) => (shapeColor = hex)} />
            <button type="button" class="orange-pop-cta mb-cta" onclick={() => void confirmInsertShape()}>Insert Shape</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showShapeBar = false)}>×</button>
          </div>
        {/if}
        {#if showChartBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar chart-bar">
            <select class="mb-sel inner-fill" bind:value={chartType} aria-label="Chart type">
              <option value="bar">Bar Chart</option>
              <option value="line">Line Chart</option>
            </select>
            <input type="text" class="mb-inp inner-fill" bind:value={chartTitle} placeholder="Chart title…" />
            <div class="chart-rows-inline">
              {#each chartRows as row, idx (idx)}
                <div class="ch-pair inner-fill">
                  <input type="text" class="ch-lbl" bind:value={row.label} placeholder="Label" />
                  <input type="number" class="ch-val" bind:value={row.value} />
                  {#if chartRows.length > 2}
                    <button type="button" class="ch-rm" onclick={() => (chartRows = chartRows.filter((_, i) => i !== idx))}>×</button>
                  {/if}
                </div>
              {/each}
              <button
                type="button"
                class="mb-btn inner-fill"
                onclick={() => (chartRows = [...chartRows, { label: `Item ${chartRows.length + 1}`, value: 50 }])}
              >+ Row</button>
            </div>
            <button type="button" class="orange-pop-cta mb-cta" onclick={() => void confirmInsertChart()}>Insert Chart</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showChartBar = false)}>×</button>
          </div>
        {/if}
        {#if showEquationBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <input type="text" class="mb-inp inner-fill eq-inp" bind:value={equationDraft} placeholder="Type equation (e.g. a^2 + b^2 = c^2, sqrt(x), pi, <=)…" />
            <div class="eq-syms">
              {#each EQ_SYMBOLS as sym}
                <button type="button" class="eq-sym inner-fill" onclick={() => (equationDraft += sym)}>{sym}</button>
              {/each}
              {#each EQ_PRESETS as pr}
                <button type="button" class="bm-chip inner-fill" onclick={() => (equationDraft = pr.expr)}>{pr.label}</button>
              {/each}
            </div>
            <button type="button" class="orange-pop-cta mb-cta" onclick={confirmInsertEquation}>Insert Equation</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showEquationBar = false)}>×</button>
          </div>
        {/if}
        {#if showCitationsBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar cit-bar">
            <select class="mb-sel inner-fill" bind:value={citationStyle} aria-label="Citation style">
              <option value="APA">APA 7th</option>
              <option value="MLA">MLA 9th</option>
              <option value="IEEE">IEEE</option>
            </select>
            <input type="text" class="mb-inp inner-fill cit-sm" bind:value={citAuthor} placeholder="Author (e.g. Reyes, M.)" />
            <input type="text" class="mb-inp inner-fill cit-yr" bind:value={citYear} placeholder="Year" />
            <input type="text" class="mb-inp inner-fill cit-sm" bind:value={citTitle} placeholder="Title" />
            <input type="text" class="mb-inp inner-fill cit-sm" bind:value={citSource} placeholder="Publisher / Journal" />
            <button type="button" class="mb-btn inner-fill" onclick={addCitationSource}>+ Source</button>
            <button type="button" class="orange-pop-cta mb-cta" onclick={insertBibliographyBlock}>Insert Bibliography</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCitationsBar = false)}>×</button>
            {#if citations.length > 0}
              <div class="bm-chips" style="width:100%;">
                {#each citations as c, idx (c.id)}
                  <button
                    type="button"
                    class="bm-chip inner-fill"
                    title="Click to insert in-text citation at cursor"
                    onclick={() => insertInTextCitation(c, idx)}
                  >
                    + {formatInTextCitation(c, idx, citationStyle)} {c.title.slice(0, 26)}
                  </button>
                {/each}
              </div>
            {/if}
          </div>
        {/if}
        {#if showCommentBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input type="text" class="mb-inp inner-fill" bind:value={commentDraftText} placeholder="Comment note…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmAddComment}>Add Comment</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCommentBar = false)}>×</button>
          </div>
        {/if}
        {#if showCodeBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <select class="mb-inp inner-fill code-lang-sel" bind:value={codeDraftLang} aria-label="Code language">
              {#each CODE_LANGS as lg}
                <option value={lg}>{lg}</option>
              {/each}
            </select>
            <input
              type="text"
              class="mb-inp inner-fill"
              bind:value={codeDraftSnippet}
              placeholder="Optional first line of code…"
              onkeydown={(e) => {
                if (e.key === 'Enter') {
                  insertCodeBlock(codeDraftLang, codeDraftSnippet);
                  codeDraftSnippet = '';
                  showCodeBar = false;
                }
              }}
            />
            <button
              type="button"
              class="mb-btn inner-fill"
              onclick={() => {
                insertCodeBlock(codeDraftLang, codeDraftSnippet);
                codeDraftSnippet = '';
                showCodeBar = false;
              }}
            >
              Insert Code Block
            </button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCodeBar = false)}>×</button>
          </div>
        {/if}

        <VersionHistoryDrawer
          open={showVersionsPanel && wordMode !== 'storyboard'}
          {versions}
          currentText={editorEl ? extractEditorSegments(editorEl).text : ''}
          onSaveCheckpoint={handleSaveCheckpoint}
          onRestore={handleRestoreVersion}
          onClose={() => (showVersionsPanel = false)}
        />

        <!-- Paginated Paper Desk + Synchronized Horizontal & Vertical Rulers (kept mounted for live heading anchors) -->
        <div class="desk-host" class:hidden-for-storyboard={wordMode === 'storyboard'}>
          {#if showRuler && !focusMode}
            <WordRulers
              {paperWidthPx}
              {paperMinHeightPx}
              {zoom}
              screenDpi={SCREEN_DPI}
              marginPx={paperMarginPx}
              {indents}
              {customMargins}
              {rulerInches}
              {usableWidthIn}
              onUpdateIndents={(next) => {
                indents = next;
                scheduleSave();
              }}
              onUpdateMargins={(next) => {
                customMargins = next;
                margins = 'custom';
                scheduleSave();
              }}
            />
          {/if}

          <!-- Safe Block-Scroll Desk: margin: 0 auto + exact scaled bounding box (ZERO left-edge clipping!) -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="paper-scroll"
            class:is-drop-target={isPaperDropActive}
            bind:this={paperScrollEl}
            onscroll={handlePaperScroll}
            oncontextmenu={handleWordContextMenu}
            ondragover={handlePaperDragOver}
            ondragleave={handlePaperDragLeave}
            ondrop={handlePaperDrop}
          >
            <div
              class="paper-zoom-frame"
              style="width: {scaledFrameWidthPx}px; min-height: {scaledFrameHeightPx}px;"
            >
              <div
                bind:this={paperStageEl}
                class="paper-scale-stage"
                class:side-by-side={viewLayout === 'side_by_side' && pageCount > 1}
                class:is-hf-editing={hfEditZone !== null}
                style="width: {effectiveSpreadWidthPx}px; min-height: {effectiveSpreadHeightPx}px; transform: scale({zoom / 100}); transform-origin: top left;"
              >
                <!-- Discrete Paginated Sheet Underlays (Visual Page Breaks, Shadows, Watermark) -->
                <div class="page-sheets-backdrop" aria-hidden="true">
                  {#each Array.from({ length: pageCount }, (_, i) => i) as pIdx}
                    {@const hdrSlots = getRenderedHfSlots('header', pIdx, pageCount)}
                    {@const ftrSlots = getRenderedHfSlots('footer', pIdx, pageCount)}
                    <div
                      class="paper-sheet page-card border-{pageBorder}"
                      class:paper-white={paperStyle === 'print_white'}
                      class:paper-sepia={paperStyle === 'sepia'}
                      class:paper-dark={paperStyle === 'dark'}
                      style="width: {paperWidthPx}px; height: {paperMinHeightPx}px; background: {resolvedPaperBg};"
                    >
                      {#if watermarkText.trim()}
                        <div class="page-watermark">{watermarkText}</div>
                      {/if}
                      {#if hfEditZone === null && (hdrSlots.left || hdrSlots.center || hdrSlots.right)}
                        <div
                          class="paper-header-band"
                          class:has-rule={hfConfig.header_border}
                          style="top: {Math.round(hfConfig.header_from_top_in * SCREEN_DPI)}px; padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px; font-size:{hfConfig.font_size_pt}pt; font-weight:{hfConfig.bold ? 700 : 400}; font-style:{hfConfig.italic ? 'italic' : 'normal'};"
                        >
                          <span class="hf-col left">{hdrSlots.left}</span>
                          <span class="hf-col center">{hdrSlots.center}</span>
                          <span class="hf-col right">{hdrSlots.right}</span>
                        </div>
                      {/if}
                      {#if hfEditZone === null && (ftrSlots.left || ftrSlots.center || ftrSlots.right)}
                        <div
                          class="paper-footer-band"
                          class:has-rule={hfConfig.footer_border}
                          style="bottom: {Math.round(hfConfig.footer_from_bottom_in * SCREEN_DPI)}px; padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px; font-size:{hfConfig.font_size_pt}pt; font-weight:{hfConfig.bold ? 700 : 400}; font-style:{hfConfig.italic ? 'italic' : 'normal'};"
                        >
                          <span class="hf-col left">{ftrSlots.left}</span>
                          <span class="hf-col center">{ftrSlots.center}</span>
                          <span class="hf-col right">{ftrSlots.right}</span>
                        </div>
                      {/if}
                    </div>
                  {/each}
                </div>

                <!-- Interactive Per-Page Header & Footer Double-Click Zones + In-Place MS-Word Editors -->
                <div class="page-hf-overlay no-print">
                  {#each Array.from({ length: pageCount }, (_, i) => i) as pIdx}
                    {@const variant = getHfVariantForPage(pIdx)}
                    {@const topBandH = Math.max(46, paperMarginPx.top - 4)}
                    {@const botBandH = Math.max(46, paperMarginPx.bottom - 4)}
                    <div
                      class="hf-page-frame"
                      class:paper-white={paperStyle === 'print_white'}
                      class:paper-sepia={paperStyle === 'sepia'}
                      class:paper-dark={paperStyle === 'dark'}
                      style="width: {paperWidthPx}px; height: {paperMinHeightPx}px;"
                    >
                      {#if hfEditZone === null}
                        <!-- Subtle double-click margin triggers: full margin on outer edges, slim 28px header/footer band on inner pages so body text clicks are never blocked -->
                        <!-- svelte-ignore a11y_no_static_element_interactions -->
                        <!-- svelte-ignore a11y_click_events_have_key_events -->
                        <div
                          class="hf-hit-zone is-header"
                          style="height: {pIdx === 0 ? topBandH : 28}px;"
                          title="Double-click to edit header"
                          onclick={() => editorEl?.focus()}
                          ondblclick={(e) => {
                            e.stopPropagation();
                            const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
                            const rel = (e.clientX - r.left) / Math.max(1, r.width);
                            const sl = rel > 0.66 ? 'right' : rel > 0.33 ? 'center' : 'left';
                            void enterHeaderFooterMode('header', pIdx, sl);
                          }}
                        ></div>
                        <!-- svelte-ignore a11y_no_static_element_interactions -->
                        <!-- svelte-ignore a11y_click_events_have_key_events -->
                        <div
                          class="hf-hit-zone is-footer"
                          style="height: {pIdx === pageCount - 1 ? botBandH : 28}px;"
                          title="Double-click to edit footer"
                          onclick={() => editorEl?.focus()}
                          ondblclick={(e) => {
                            e.stopPropagation();
                            const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
                            const rel = (e.clientX - r.left) / Math.max(1, r.width);
                            const sl = rel > 0.66 ? 'right' : rel > 0.33 ? 'center' : 'left';
                            void enterHeaderFooterMode('footer', pIdx, sl);
                          }}
                        ></div>
                      {:else}
                        <!-- Active Header In-Place Editor -->
                        <div
                          class="hf-edit-band is-header"
                          class:is-focused={hfEditZone === 'header' && hfActivePageIdx === pIdx}
                          class:has-rule={hfConfig.header_border}
                          style="height: {Math.max(56, paperMarginPx.top)}px; padding: {Math.round(hfConfig.header_from_top_in * SCREEN_DPI)}px {paperMarginPx.right}px 6px {paperMarginPx.left}px;"
                        >
                          <div class="hf-slots-row" style="font-size:{hfConfig.font_size_pt}pt; font-weight:{hfConfig.bold ? 700 : 400}; font-style:{hfConfig.italic ? 'italic' : 'normal'};">
                            <input
                              type="text"
                              class="hf-slot-inp left"
                              data-hf-input="{pIdx}-header-left"
                              placeholder="Type header…"
                              aria-label="{getHfBandLabel('header', pIdx)} left"
                              value={hfConfig[getHfKey('header', variant, 'left')]}
                              onfocus={() => {
                                hfEditZone = 'header';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'left';
                              }}
                              oninput={(e) => updateHfSlotText('header', pIdx, 'left', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                            <input
                              type="text"
                              class="hf-slot-inp center"
                              data-hf-input="{pIdx}-header-center"
                              placeholder="Center"
                              aria-label="{getHfBandLabel('header', pIdx)} center"
                              value={hfConfig[getHfKey('header', variant, 'center')]}
                              onfocus={() => {
                                hfEditZone = 'header';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'center';
                              }}
                              oninput={(e) => updateHfSlotText('header', pIdx, 'center', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                            <input
                              type="text"
                              class="hf-slot-inp right"
                              data-hf-input="{pIdx}-header-right"
                              placeholder={hfConfig.show_page_numbers && hfConfig.page_num_position === 'header' && hfConfig.page_num_align === 'right' && !(hfConfig.different_first_page && pIdx === 0) ? formatPageNumberValue(hfConfig.page_num_start + pIdx) : 'Right'}
                              aria-label="{getHfBandLabel('header', pIdx)} right"
                              value={hfConfig[getHfKey('header', variant, 'right')]}
                              onfocus={() => {
                                hfEditZone = 'header';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'right';
                              }}
                              oninput={(e) => updateHfSlotText('header', pIdx, 'right', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                          </div>
                          <span class="hf-zone-tag is-header">{getHfBandLabel('header', pIdx)}</span>
                        </div>

                        <!-- Dimmed Body Exit Shield: double-click anywhere in body to exit Header & Footer mode -->
                        <!-- svelte-ignore a11y_no_static_element_interactions -->
                        <div
                          class="hf-body-exit-shield"
                          style="top: {Math.max(56, paperMarginPx.top)}px; bottom: {Math.max(56, paperMarginPx.bottom)}px;"
                          title="Double-click document body to close Header & Footer"
                          ondblclick={(e) => {
                            e.stopPropagation();
                            exitHeaderFooterMode();
                          }}
                        ></div>

                        <!-- Active Footer In-Place Editor -->
                        <div
                          class="hf-edit-band is-footer"
                          class:is-focused={hfEditZone === 'footer' && hfActivePageIdx === pIdx}
                          class:has-rule={hfConfig.footer_border}
                          style="height: {Math.max(56, paperMarginPx.bottom)}px; padding: 6px {paperMarginPx.right}px {Math.round(hfConfig.footer_from_bottom_in * SCREEN_DPI)}px {paperMarginPx.left}px;"
                        >
                          <span class="hf-zone-tag is-footer">{getHfBandLabel('footer', pIdx)}</span>
                          <div class="hf-slots-row" style="font-size:{hfConfig.font_size_pt}pt; font-weight:{hfConfig.bold ? 700 : 400}; font-style:{hfConfig.italic ? 'italic' : 'normal'};">
                            <input
                              type="text"
                              class="hf-slot-inp left"
                              data-hf-input="{pIdx}-footer-left"
                              placeholder="Type footer…"
                              aria-label="{getHfBandLabel('footer', pIdx)} left"
                              value={hfConfig[getHfKey('footer', variant, 'left')]}
                              onfocus={() => {
                                hfEditZone = 'footer';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'left';
                              }}
                              oninput={(e) => updateHfSlotText('footer', pIdx, 'left', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                            <input
                              type="text"
                              class="hf-slot-inp center"
                              data-hf-input="{pIdx}-footer-center"
                              placeholder="Center"
                              aria-label="{getHfBandLabel('footer', pIdx)} center"
                              value={hfConfig[getHfKey('footer', variant, 'center')]}
                              onfocus={() => {
                                hfEditZone = 'footer';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'center';
                              }}
                              oninput={(e) => updateHfSlotText('footer', pIdx, 'center', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                            <input
                              type="text"
                              class="hf-slot-inp right"
                              data-hf-input="{pIdx}-footer-right"
                              placeholder={hfConfig.show_page_numbers && hfConfig.page_num_position === 'footer' && hfConfig.page_num_align === 'right' && !(hfConfig.different_first_page && pIdx === 0) ? (hfConfig.page_num_format === 'page_x_of_y' ? `Page ${formatPageNumberValue(hfConfig.page_num_start + pIdx)} of ${formatPageNumberValue(hfConfig.page_num_start + pageCount - 1)}` : formatPageNumberValue(hfConfig.page_num_start + pIdx)) : 'Right'}
                              aria-label="{getHfBandLabel('footer', pIdx)} right"
                              value={hfConfig[getHfKey('footer', variant, 'right')]}
                              onfocus={() => {
                                hfEditZone = 'footer';
                                hfActivePageIdx = pIdx;
                                hfActiveSlot = 'right';
                              }}
                              oninput={(e) => updateHfSlotText('footer', pIdx, 'right', (e.currentTarget as HTMLInputElement).value)}
                              onkeydown={(e) => {
                                if (e.key === 'Escape') {
                                  e.preventDefault();
                                  exitHeaderFooterMode();
                                }
                              }}
                            />
                          </div>
                        </div>
                      {/if}
                    </div>
                  {/each}
                </div>

                <!-- Continuous Editable Document Surface Aligned Precisely Over the Discrete Page Sheets -->
                <div
                  class="paper-sheet editor-overlay"
                  class:paper-white={paperStyle === 'print_white'}
                  class:paper-sepia={paperStyle === 'sepia'}
                  class:paper-dark={paperStyle === 'dark'}
                  class:tbl-minimal={tableStyle === 'minimal'}
                  class:tbl-striped={tableStyle === 'striped'}
                  class:tbl-executive={tableStyle === 'executive'}
                  style="width: {paperWidthPx}px; min-height: {totalSheetsHeightPx}px;"
                >
                  {#if showLineNumbers}
                    <div
                      class="line-num-gutter"
                      aria-hidden="true"
                      style="top: {paperMarginPx.top}px; width: {Math.max(28, paperMarginPx.left - 14)}px; line-height: {lineSpacing};"
                    >
                      {#each lineNumberList as ln (ln)}
                        <div>{ln}</div>
                      {/each}
                    </div>
                  {/if}
                  <div
                    bind:this={editorEl}
                    class="word-paper"
                    class:auto-hyphen={autoHyphenation}
                    class:show-marks={showFormattingMarks}
                    lang={dialect === 'en-GB' ? 'en-GB' : 'en-US'}
                    style="padding: {paperMarginPx.top}px {paperMarginPx.right}px {paperMarginPx.bottom}px {paperMarginPx.left}px; line-height: {lineSpacing}; column-count: {columns}; column-gap: 32px; {paperIndentStyle}"
                    contenteditable="true"
                    role="textbox"
                    tabindex="0"
                    aria-multiline="true"
                    aria-label="Document editor"
                    spellcheck="false"
                    oninput={handleEditorInput}
                    onpaste={handleEditorPaste}
                    onclick={handleEditorClick}
                    ondblclick={handleEditorDblClick}
                    onkeydown={handleEditorKeydown}
                    onkeyup={() => handleEditorClick()}
                    onmousemove={handleEditorMouseMove}
                    onmouseleave={handleEditorMouseLeave}
                    oncontextmenu={handleWordContextMenu}
                  ></div>

                  {#if footnotesList.length > 0}
                    <div class="paper-footnotes" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
                      <div class="fn-rule"></div>
                      {#each footnotesList as fn (fn.num)}
                        <div class="fn-row"><sup>{fn.num}</sup> <span>{fn.text}</span></div>
                      {/each}
                    </div>
                  {/if}
                  {#if endnotesList.length > 0}
                    <div class="paper-footnotes paper-endnotes" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
                      <div class="fn-rule"></div>
                      <div class="en-heading">Endnotes</div>
                      {#each endnotesList as en (en.num)}
                        <div class="fn-row"><sup>{en.roman}</sup> <span>{en.text}</span></div>
                      {/each}
                    </div>
                  {/if}
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Full-Viewport Storyboard Workflow Node Canvas -->
        {#if wordMode === 'storyboard'}
          <WordStoryboardPanel
            graph={storyboardGraph}
            headingOptions={outlineItems}
            documentPlainText={docPlainSnapshot}
            onChange={(next) => {
              storyboardGraph = next;
              scheduleSave();
            }}
            onJumpAnchor={jumpToStoryboardAnchor}
            onCycleMention={(name) => void cycleCharacterMentionInWord(name)}
            onSendToComment={handleStoryboardSendToComment}
            {onNotify}
            onClose={() => (wordMode = 'document')}
          />
        {/if}

        <!-- Word-Style Bottom Status Bar -->
        <footer class="status-bar hairline-t no-print" class:hidden-for-storyboard={wordMode === 'storyboard'}>
          <div class="sb-left">
            <button
              type="button"
              class="sb-btn"
              onclick={() => {
                goToPageInput = currentPageNum;
                showGoToPageBar = !showGoToPageBar;
              }}
              title="Go to Page (Ctrl+G)"
            >Page {currentPageNum} of {pageCount}</button>
            <span class="sep">·</span>
            <button type="button" class="sb-btn" onclick={() => (showStatsModal = true)} title="Document statistics">
              {liveWordCount} words · {liveCharCount} chars
            </button>
            <span class="sep">·</span>
            <button
              type="button"
              class="sb-btn"
              onclick={() => {
                rightInspectorOpen = true;
                sidebarTab = 'grammar';
              }}
              title={visibleFindings.length === 0 ? 'No proofing issues' : `${visibleFindings.length} proofing suggestions`}
              aria-label="Open Proofing Inspector"
            >
              {visibleFindings.length === 0 ? '✓' : `⚑ ${visibleFindings.length}`}
            </button>
            <span class="sep">·</span>
            <select
              class="sb-sel"
              value={dialect}
              onchange={(e) => {
                dialect = (e.currentTarget as HTMLSelectElement).value as DialectCode;
                scheduleSave();
                void runGrammarAnalysis();
              }}
              aria-label="Language dialect"
            >
              <option value="en-US">English (US)</option>
              <option value="en-GB">English (UK)</option>
            </select>
          </div>

          <div class="sb-right">
            <button type="button" class="sb-ic" class:active={focusMode} onclick={() => (focusMode = !focusMode)} title="Focus Mode" aria-label="Focus Mode">⛶</button>
            <button type="button" class="sb-ic" class:active={viewLayout === 'single'} onclick={() => (viewLayout = 'single')} title="Print Layout (Single Page)" aria-label="Single Page Layout">▭</button>
            <button type="button" class="sb-ic" class:active={viewLayout === 'side_by_side'} onclick={() => (viewLayout = 'side_by_side')} title="Side-by-Side (2-Page)" aria-label="Side by Side Layout">▯▯</button>
            <input type="range" min="30" max="200" step="5" bind:value={zoom} class="juno-slider zoom-sl" aria-label="Zoom" />
            <button type="button" class="sb-btn" onclick={() => (zoom = 100)} title="Reset zoom to 100%">{zoom}%</button>
          </div>
        </footer>
      </section>

      <!-- Collapsible Right Inspector Drawer (collapsed by default) -->
      <DocumentInspectorDrawer
        open={rightInspectorOpen && !focusMode}
        {sidebarTab}
        {docTitle}
        {dialect}
        {grammarRegister}
        {visibleFindings}
        {grammarResult}
        {grammarMs}
        ignoredCount={ignoredRules.length}
        activeFindingId={activePopover?.finding.id ?? hoveredSidebarId}
        {dictLookupWord}
        {trSource}
        {trTarget}
        {trSelection}
        {trResult}
        {trMs}
        {comments}
        onTabChange={(t) => {
          sidebarTab = t;
          if (t === 'translate') void runDocTranslate();
        }}
        onAcceptFinding={applyFindingFix}
        onDismissFinding={ignoreFinding}
        onAddDictionary={addFindingToDictionary}
        onRestoreIgnored={() => {
          ignoredRules = [];
          scheduleSave();
          paintInlineHighlights(visibleFindings);
        }}
        onConvertDialect={handleConvertDialect}
        onChangeRegister={(reg) => {
          grammarRegister = reg;
          void runGrammarAnalysis();
        }}
        onHoverFinding={(f) => {
          hoveredSidebarId = f?.id ?? null;
          paintInlineHighlights(visibleFindings);
        }}
        onAskAiStrengthen={handleOptInAiPolish}
        onTrSourceChange={(l) => {
          trSource = l;
          void runDocTranslate();
        }}
        onTrTargetChange={(l) => {
          trTarget = l;
          void runDocTranslate();
        }}
        onSwapTr={() => {
          const tmp = trSource;
          trSource = trTarget;
          trTarget = tmp;
          void runDocTranslate();
        }}
        onRefreshTr={() => void runDocTranslate()}
        onAppendTr={() => {
          if (trResult?.translated_text) {
            insertHtmlAtCaret(`<p>${escapeHtml(trResult.translated_text)}</p>`);
          }
        }}
        onResolveComment={(id) => {
          comments = comments.map((c) => (c.id === id ? { ...c, resolved: !c.resolved } : c));
          scheduleSave();
        }}
        onDeleteComment={(id) => {
          comments = comments.filter((c) => c.id !== id);
          scheduleSave();
        }}
        {onNotify}
        onClose={() => (rightInspectorOpen = false)}
      />
    </div>
  {/if}
</div>

<!-- Shared 3D Gallery Image Picker Modal -->
<QuickInsertPalette
  open={showQuickInsert && wordMode === 'document'}
  x={quickInsertPos.x}
  y={quickInsertPos.y}
  title="Insert Block"
  items={WORD_QUICK_INSERT_ITEMS}
  onSelect={handleWordQuickInsertSelect}
  onClose={() => {
    showQuickInsert = false;
    quickInsertSlashTrigger = false;
  }}
/>

<SvgIconPickerModal
  open={showIconPicker}
  defaultColor={textColor || '#2E75B6'}
  onSelect={handleInsertSvgIcon}
  onClose={() => (showIconPicker = false)}
/>

<!-- Floating Track Changes Accept/Reject Popover -->
{#if selectedTrackedEl}
  <div class="tc-float aerogel-rain no-print" style="left:{selectedTrackedEl.x}px; top:{selectedTrackedEl.y}px;">
    <span class="tc-lbl">{selectedTrackedEl.kind === 'del' ? 'Deletion' : 'Insertion'}</span>
    <button type="button" class="tc-act acc" onclick={() => selectedTrackedEl && acceptTrackedElement(selectedTrackedEl.el)}>✓ Accept</button>
    <button type="button" class="tc-act rej" onclick={() => selectedTrackedEl && rejectTrackedElement(selectedTrackedEl.el)}>× Reject</button>
  </div>
{/if}

<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle="Pull local artworks from Juno Gallery directly into your document"
  onSelect={insertGalleryArtwork}
  onClose={() => {
    showGalleryModal = false;
    pendingReplaceImg = null;
  }}
/>

<ContextMenu
  open={ctxMenu.open}
  x={ctxMenu.x}
  y={ctxMenu.y}
  items={ctxMenu.items}
  miniToolbar={wordMiniToolbar}
  onClose={() => (ctxMenu = { ...ctxMenu, open: false })}
/>

<!-- Distraction-Free Full-Screen Read Mode Overlay -->
{#if readMode}
  <div class="read-mode-overlay no-print">
    <div class="rm-hud hairline-b">
      <div class="rm-left">
        <strong class="font-juno-serif">{docTitle || 'Untitled Document'}</strong>
        <span class="rm-meta">{liveWordCount}w · ~{Math.max(1, Math.round(liveWordCount / 220))} min</span>
      </div>
      <div class="rm-right">
        <button type="button" class="mb-btn inner-fill" onclick={() => (readFontPx = Math.max(13, readFontPx - 2))} title="Smaller text">A−</button>
        <span class="rm-meta">{readFontPx}px</span>
        <button type="button" class="mb-btn inner-fill" onclick={() => (readFontPx = Math.min(28, readFontPx + 2))} title="Larger text">A+</button>
        <button type="button" class="mb-btn inner-fill" onclick={() => (readWide = !readWide)}>{readWide ? 'Narrow Column' : 'Wide Column'}</button>
        <button type="button" class="orange-pop-cta mb-cta" onclick={() => (readMode = false)}>Exit Read Mode (Esc)</button>
      </div>
    </div>
    <div class="rm-scroll">
      <article
        class="rm-article"
        class:is-wide={readWide}
        style="font-size: {readFontPx}px; line-height: {lineSpacing};"
      >
        {@html readHtmlSnapshot}
      </article>
    </div>
  </div>
{/if}

<!-- Document Statistics Modal -->
{#if showStatsModal}
  <div class="modal-backdrop no-print" role="presentation" onclick={() => (showStatsModal = false)}>
    <div class="modal-card aerogel-rain" role="dialog" tabindex="-1" aria-label="Document Statistics" onclick={(e) => e.stopPropagation()} onkeydown={(e) => e.key === 'Escape' && (showStatsModal = false)}>
      <div class="modal-head hairline-b">
        <h3 class="font-juno-serif">Word Count &amp; Statistics</h3>
        <button type="button" class="mb-btn inner-fill" onclick={() => (showStatsModal = false)}>×</button>
      </div>
      <div class="stats-grid">
        <div class="stat-row"><span>Pages</span><strong>{pageCount}</strong></div>
        <div class="stat-row"><span>Words</span><strong>{liveWordCount}</strong></div>
        <div class="stat-row"><span>Characters</span><strong>{liveCharCount}</strong></div>
        <div class="stat-row"><span>Paragraphs</span><strong>{liveParaCount}</strong></div>
        {#if grammarResult?.readability}
          <div class="stat-row"><span>Reading Level</span><strong>{grammarResult.readability.grade_label}</strong></div>
          <div class="stat-row"><span>Reading Time</span><strong>{Math.max(1, Math.round(grammarResult.readability.reading_time_seconds / 60))} min</strong></div>
        {/if}
        <label class="stat-row">
          <span>Word Goal</span>
          <input type="number" min="0" step="100" class="goal-in inner-fill" bind:value={wordGoal} oninput={scheduleSave} />
        </label>
      </div>
    </div>
  </div>
{/if}

<!-- Templates Modal -->
{#if showTemplatesModal}
  <div class="modal-backdrop no-print" role="presentation" onclick={() => (showTemplatesModal = false)}>
    <div class="modal-card aerogel-rain wide" role="dialog" tabindex="-1" aria-label="Document Templates" onclick={(e) => e.stopPropagation()} onkeydown={(e) => e.key === 'Escape' && (showTemplatesModal = false)}>
      <div class="modal-head hairline-b">
        <h3 class="font-juno-serif">Document Templates</h3>
        <button type="button" class="mb-btn inner-fill" onclick={() => (showTemplatesModal = false)}>×</button>
      </div>
      <div class="tpl-grid">
        {#each templates as tpl (tpl.id)}
          <button type="button" class="tpl-card inner-fill" onclick={() => createFromTemplate(tpl)}>
            <strong>{tpl.name}</strong>
            <small>{tpl.description}</small>
          </button>
        {/each}
      </div>
    </div>
  </div>
{/if}

<!-- Table Grid Picker & Symbols Popovers -->
{#if showTableGrid}
  <div use:portal class="doc-pop-portal no-print">
    <div class="pop-backdrop no-print" role="presentation" onclick={() => (showTableGrid = false)}></div>
    <div class="grid-pop aerogel-rain no-print" style="left: {tableGridPos.x}px; top: {tableGridPos.y}px;">
      <div class="gp-label">{tableHoverRow} × {tableHoverCol}</div>
      <div class="gp-cells">
        {#each Array.from({ length: 6 }, (_, r) => r + 1) as r}
          {#each Array.from({ length: 6 }, (_, c) => c + 1) as c}
            <button
              type="button"
              class="gp-cell"
              class:lit={r <= tableHoverRow && c <= tableHoverCol}
              onmouseenter={() => {
                tableHoverRow = r;
                tableHoverCol = c;
              }}
              onclick={() => insertTable(r, c)}
              aria-label="{r} by {c} table"
            ></button>
          {/each}
        {/each}
      </div>
    </div>
  </div>
{/if}

{#if showSymbolsMenu}
  <div use:portal class="doc-pop-portal no-print">
    <div class="pop-backdrop no-print" role="presentation" onclick={() => (showSymbolsMenu = false)}></div>
    <div class="sym-pop aerogel-rain no-print" style="left: {symbolsPos.x}px; top: {symbolsPos.y}px;">
      {#each SYMBOLS as sym}
        <button
          type="button"
          class="sym-btn inner-fill"
          onclick={() => {
            insertHtmlAtCaret(escapeHtml(sym));
            showSymbolsMenu = false;
          }}
        >{sym}</button>
      {/each}
    </div>
  </div>
{/if}

{#if selectedImgToolbar}
  <div use:portal class="img-float-bar aerogel-rain no-print" style="left: {selectedImgToolbar.x}px; top: {selectedImgToolbar.y}px;">
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(25)}>25%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(50)}>50%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(75)}>75%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(100)}>100%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('left')}>L</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('center')}>C</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('right')}>R</button>
    <button type="button" class="img-tb-btn del" onclick={deleteSelectedImage}>×</button>
  </div>
{/if}

{#if activePopover}
  <HoverDiffCard
    finding={activePopover.finding}
    x={activePopover.x}
    y={activePopover.y}
    onAccept={applyFindingFix}
    onDismiss={ignoreFinding}
    onAddDictionary={addFindingToDictionary}
    onAskAiRewrite={(f) => {
      activePopover = null;
      onAskAi(`Rewrite this ${dialect} sentence cleanly:\n\n"${f.sentence_text || f.original}"`);
    }}
    onCardEnter={() => {
      pointerInCard = true;
      if (hoverCloseTimer) {
        clearTimeout(hoverCloseTimer);
        hoverCloseTimer = null;
      }
    }}
    onCardLeave={() => {
      pointerInCard = false;
      hoverCloseTimer = setTimeout(() => {
        if (!pointerInCard) {
          activePopover = null;
          paintInlineHighlights(visibleFindings);
        }
        hoverCloseTimer = null;
      }, 220);
    }}
  />
{/if}

<style>
  .word-outer-wrap {
    height: calc(100vh - 92px);
    padding: 6px 12px 10px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow: hidden;
  }
  .word-top-bar {
    border-radius: 14px;
    padding: 5px 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-shrink: 0;
  }
  .wt-left,
  .wt-modes,
  .wt-right {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .wt-brand {
    font-size: 13px;
    letter-spacing: 0.1em;
    color: var(--accent);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .doc-title-inp {
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 14px;
    font-weight: 600;
    width: 200px;
    min-width: 110px;
    padding: 3px 6px;
    border-radius: 7px;
    text-overflow: ellipsis;
  }
  .doc-title-inp:focus {
    outline: 1px solid var(--accent);
    background: rgba(var(--bg-rgb), 0.25);
  }
  .save-dot {
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .wm-tab {
    padding: 4px 11px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.2);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .wm-tab.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .ic-toggle {
    position: relative;
    padding: 4px 9px;
    border-radius: 9px;
    font-size: 13px;
    color: var(--ink);
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .ic-toggle.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .badge-num {
    font-size: 10px;
    font-weight: 700;
  }
  .hidden-file {
    display: none;
  }

  .word-body {
    flex: 1;
    min-height: 0;
    display: flex;
    gap: 10px;
    overflow: hidden;
  }
  .doc-drawer {
    width: 230px;
    flex-shrink: 0;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .dr-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6px;
    gap: 4px;
  }
  .dr-tabs {
    display: flex;
    gap: 4px;
    flex: 1;
  }
  .dr-tab {
    flex: 1;
    padding: 5px 6px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }
  .dr-tab.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .dr-new {
    width: 26px;
    height: 26px;
    border-radius: 8px;
    font-size: 15px;
    color: var(--ink);
  }
  .dr-list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .dr-empty {
    font-size: 11.5px;
    color: var(--muted);
    padding: 8px;
  }
  .doc-item {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 4px;
    border-radius: 9px;
    padding: 5px 7px;
  }
  .doc-item.active {
    box-shadow: inset 0 0 0 1.5px var(--brand);
  }
  .doc-select {
    flex: 1;
    text-align: left;
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .doc-name {
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .doc-meta {
    font-size: 10px;
    color: var(--muted);
  }
  .doc-del {
    padding: 2px 5px;
    color: var(--muted);
  }
  .outline-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 8px;
    text-align: left;
    font-size: 12px;
    color: var(--ink);
  }
  .o-lvl {
    font-size: 10px;
    color: var(--accent);
    font-weight: 700;
  }
  .o-txt {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .word-canvas-shell {
    flex: 1;
    min-width: 0;
    min-height: 0;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .micro-bar {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    background: rgba(var(--bg-rgb), 0.24);
  }
  .mb-inp {
    flex: 1;
    max-width: 340px;
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .mb-btn {
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }

  .desk-host {
    position: relative;
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .hidden-for-storyboard {
    display: none !important;
  }
  .wrap-bar {
    flex-wrap: wrap;
  }
  .mb-sel {
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .mb-cta {
    padding: 4px 11px;
    font-size: 11.5px;
    border-radius: 8px;
  }
  .bm-chips,
  .eq-syms,
  .chart-rows-inline {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
  }
  .bm-chip,
  .eq-sym {
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
  }
  .eq-inp {
    min-width: 240px;
    font-family: 'Cambria Math', Georgia, serif;
  }
  .ch-pair {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 2px 6px;
    border-radius: 8px;
  }
  .ch-lbl {
    width: 62px;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 11px;
    outline: none;
  }
  .ch-val {
    width: 48px;
    background: transparent;
    border: none;
    color: var(--accent);
    font-size: 11px;
    outline: none;
  }
  .ch-rm {
    color: var(--muted);
    font-size: 12px;
  }
  .cit-sm {
    max-width: 155px;
  }
  .cit-yr {
    max-width: 66px;
  }
  .tc-float {
    position: fixed;
    z-index: 155;
    padding: 5px 8px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: rgba(var(--panel-rgb), 0.96);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.28);
  }
  .tc-lbl {
    font-size: 10.5px;
    color: var(--muted);
    font-weight: 600;
  }
  .tc-act {
    padding: 2px 7px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 600;
  }
  .tc-act.acc {
    background: rgba(16, 185, 129, 0.16);
    color: #10b981;
  }
  .tc-act.rej {
    background: rgba(239, 68, 68, 0.16);
    color: #ef4444;
  }
  .en-heading {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 4px;
    opacity: 0.75;
  }
  .word-paper.auto-hyphen {
    hyphens: auto;
    -webkit-hyphens: auto;
    overflow-wrap: break-word;
  }
  /* Formatting Marks (¶), Floating Text Box, Cover Page, Cross-Refs, Page Borders, Line Numbers & Read Mode */
  :global(.word-paper.show-marks p::after),
  :global(.word-paper.show-marks h1::after),
  :global(.word-paper.show-marks h2::after),
  :global(.word-paper.show-marks h3::after),
  :global(.word-paper.show-marks li::after),
  :global(.word-paper.show-marks blockquote::after) {
    content: ' ¶';
    color: rgba(59, 130, 246, 0.58);
    font-weight: 400;
    font-style: normal;
    font-size: 0.82em;
    user-select: none;
    pointer-events: none;
  }
  :global(.word-paper.show-marks hr.juno-page-break) {
    position: relative;
    overflow: visible;
    border-top: 1.5px dashed rgba(59, 130, 246, 0.65);
  }
  :global(.word-paper.show-marks hr.juno-page-break::after) {
    content: 'Page Break ↵';
    position: absolute;
    left: 50%;
    top: -10px;
    transform: translateX(-50%);
    font-size: 9.5px;
    padding: 0 7px;
    border-radius: 999px;
    background: rgba(59, 130, 246, 0.16);
    color: #2563eb;
  }
  :global(.word-paper .doc-textbox) {
    margin: 12px 0;
    padding: 12px 16px;
    border-radius: 10px;
    border: 1.5px solid rgba(59, 130, 246, 0.45);
    background: rgba(59, 130, 246, 0.06);
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
    max-width: 82%;
  }
  :global(.word-paper .doc-cover) {
    padding: 44px 28px;
    margin: 8px 0 20px;
    border-radius: 12px;
  }
  :global(.word-paper .doc-cover.cover-executive) {
    border-left: 6px solid #2563eb;
    background: rgba(37, 99, 235, 0.07);
  }
  :global(.word-paper .doc-cover.cover-academic) {
    border-top: 2px solid currentColor;
    border-bottom: 2px solid currentColor;
  }
  :global(.word-paper a.doc-xref) {
    display: inline-block;
    padding: 0 5px;
    border-radius: 5px;
    background: rgba(16, 185, 129, 0.14);
    color: #059669;
    text-decoration: underline dotted;
    cursor: pointer;
  }
  .paper-sheet.page-card.border-box::after {
    content: '';
    position: absolute;
    inset: 28px;
    border: 2px solid rgba(100, 116, 139, 0.55);
    pointer-events: none;
  }
  .paper-sheet.page-card.border-shadow::after {
    content: '';
    position: absolute;
    inset: 28px;
    border: 1.5px solid rgba(100, 116, 139, 0.6);
    box-shadow: 5px 5px 0 rgba(100, 116, 139, 0.28);
    pointer-events: none;
  }
  .paper-sheet.page-card.border-hairline::after {
    content: '';
    position: absolute;
    inset: 24px;
    border: 1px solid rgba(100, 116, 139, 0.35);
    pointer-events: none;
  }
  .line-num-gutter {
    position: absolute;
    left: 6px;
    text-align: right;
    padding-right: 8px;
    font-family: Consolas, monospace;
    font-size: 11px;
    color: rgba(100, 116, 139, 0.62);
    user-select: none;
    pointer-events: none;
    z-index: 4;
  }
  .read-mode-overlay {
    position: fixed;
    inset: 0;
    z-index: 260;
    background: var(--bg);
    color: var(--ink);
    display: flex;
    flex-direction: column;
  }
  .rm-hud {
    padding: 10px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    background: var(--panel);
  }
  .rm-left,
  .rm-right {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .rm-meta {
    font-size: 11.5px;
    color: var(--muted);
  }
  .rm-scroll {
    flex: 1;
    overflow-y: auto;
    padding: 36px 24px 72px;
  }
  .rm-article {
    max-width: 720px;
    margin: 0 auto;
    color: var(--ink);
  }
  .rm-article.is-wide {
    max-width: 980px;
  }
  .rm-article :global(img) {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
  }
  :global(.word-paper p.doc-dropcap::first-letter) {
    float: left;
    font-size: 3.35em;
    line-height: 0.85;
    padding: 4px 10px 0 0;
    font-weight: 700;
    font-family: Georgia, 'Times New Roman', serif;
  }
  :global(.word-paper .doc-equation) {
    margin: 12px 0;
    padding: 12px 18px;
    border-radius: 10px;
    background: rgba(148, 163, 184, 0.12);
    border: 1px solid rgba(148, 163, 184, 0.3);
    text-align: center;
    font-family: 'Cambria Math', Georgia, serif;
    font-size: 1.12em;
    letter-spacing: 0.02em;
  }
  :global(.word-paper a.doc-bookmark) {
    display: inline-block;
    padding: 1px 6px;
    border-radius: 6px;
    font-size: 0.85em;
    background: rgba(59, 130, 246, 0.14);
    color: #2563eb;
    text-decoration: none;
  }
  :global(.word-paper .tc-ins) {
    background: rgba(16, 185, 129, 0.16);
    text-decoration: underline;
    text-decoration-color: #10b981;
    border-radius: 3px;
    cursor: pointer;
  }
  :global(.word-paper .tc-del) {
    background: rgba(239, 68, 68, 0.14);
    color: #dc2626;
    text-decoration: line-through;
    border-radius: 3px;
    cursor: pointer;
  }
  :global(.word-paper .doc-bib-item) {
    padding-left: 28px;
    text-indent: -28px;
  }
  :global(.word-paper .juno-heading-flash) {
    border-radius: 6px;
    background: rgba(var(--accent-rgb), 0.24);
    box-shadow: 0 0 0 4px rgba(var(--accent-rgb), 0.22);
    transition: background 0.4s ease, box-shadow 0.4s ease;
  }
  /* Neutral MS-Word-style desk surface with safe block scroll (zero left-edge flex clipping!) */
  .paper-scroll {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 22px 34px 48px;
    background: rgba(var(--bg-rgb), 0.34);
  }
  .paper-zoom-frame {
    margin: 0 auto;
    position: relative;
  }
  .paper-scale-stage {
    position: relative;
  }
  .page-sheets-backdrop {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    gap: 24px;
    pointer-events: none;
  }
  .paper-scale-stage.side-by-side .page-sheets-backdrop {
    flex-direction: row;
    flex-wrap: wrap;
    align-content: flex-start;
  }
  .page-card {
    position: relative;
    border-radius: 2px;
    box-shadow: 0 6px 26px rgba(0, 0, 0, 0.26), 0 1px 4px rgba(0, 0, 0, 0.14);
    overflow: hidden;
    flex-shrink: 0;
  }
  .paper-sheet.paper-white {
    color: #111827;
  }
  .paper-sheet.paper-sepia {
    color: #292524;
  }
  .paper-sheet.paper-dark {
    background: #111827;
    color: #e8f0fb;
  }
  .editor-overlay {
    position: relative;
    z-index: 2;
    background: transparent !important;
  }
  .page-watermark {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 68px;
    font-weight: 700;
    letter-spacing: 0.18em;
    opacity: 0.08;
    transform: rotate(-35deg);
    pointer-events: none;
    user-select: none;
  }
  .paper-header-band,
  .paper-footer-band {
    position: absolute;
    left: 0;
    right: 0;
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    align-items: center;
    gap: 8px;
    font-size: 10pt;
    opacity: 0.72;
    pointer-events: none;
  }
  .paper-header-band.has-rule {
    padding-bottom: 5px;
    border-bottom: 1px solid rgba(100, 116, 139, 0.35);
  }
  .paper-footer-band.has-rule {
    padding-top: 5px;
    border-top: 1px solid rgba(100, 116, 139, 0.35);
  }
  .hf-col {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .hf-col.left {
    text-align: left;
  }
  .hf-col.center {
    text-align: center;
  }
  .hf-col.right {
    text-align: right;
  }
  .paper-scale-stage.is-hf-editing .editor-overlay {
    opacity: 0.38;
    pointer-events: none;
    user-select: none;
    filter: saturate(0.7);
    transition: opacity 0.16s ease;
  }
  .page-hf-overlay {
    position: absolute;
    inset: 0;
    z-index: 4;
    display: flex;
    flex-direction: column;
    gap: 24px;
    pointer-events: none;
  }
  .paper-scale-stage.side-by-side .page-hf-overlay {
    flex-direction: row;
    flex-wrap: wrap;
    align-content: flex-start;
  }
  .hf-page-frame {
    position: relative;
    flex-shrink: 0;
    pointer-events: none;
  }
  .hf-page-frame.paper-white {
    color: #111827;
  }
  .hf-page-frame.paper-sepia {
    color: #292524;
  }
  .hf-page-frame.paper-dark {
    color: #e8f0fb;
  }
  .hf-hit-zone {
    position: absolute;
    left: 0;
    right: 0;
    pointer-events: auto;
    cursor: text;
    border-bottom: 1px dashed transparent;
    border-top: 1px dashed transparent;
    transition: background 0.15s ease, border-color 0.15s ease;
  }
  .hf-hit-zone.is-header {
    top: 0;
  }
  .hf-hit-zone.is-footer {
    bottom: 0;
  }
  .hf-hit-zone.is-header:hover {
    background: rgba(59, 130, 246, 0.05);
    border-bottom-color: rgba(59, 130, 246, 0.35);
  }
  .hf-hit-zone.is-footer:hover {
    background: rgba(59, 130, 246, 0.05);
    border-top-color: rgba(59, 130, 246, 0.35);
  }
  .hf-body-exit-shield {
    position: absolute;
    left: 0;
    right: 0;
    pointer-events: auto;
    cursor: default;
  }
  .hf-edit-band {
    position: absolute;
    left: 0;
    right: 0;
    pointer-events: auto;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    box-sizing: border-box;
    background: rgba(59, 130, 246, 0.045);
  }
  .hf-edit-band.is-header {
    top: 0;
    border-bottom: 1.5px dashed #3b82f6;
  }
  .hf-edit-band.is-footer {
    bottom: 0;
    justify-content: flex-end;
    border-top: 1.5px dashed #3b82f6;
  }
  .hf-edit-band.is-focused {
    background: rgba(59, 130, 246, 0.09);
  }
  .hf-zone-tag {
    position: absolute;
    left: 14px;
    padding: 1px 8px;
    border-radius: 0 0 6px 6px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.03em;
    background: #2563eb;
    color: #ffffff;
    pointer-events: none;
    user-select: none;
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.28);
  }
  .hf-zone-tag.is-header {
    bottom: -19px;
  }
  .hf-zone-tag.is-footer {
    top: -19px;
    border-radius: 6px 6px 0 0;
  }
  .hf-slots-row {
    width: 100%;
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 8px;
    align-items: center;
  }
  .hf-edit-band.is-header.has-rule .hf-slots-row {
    padding-bottom: 4px;
    border-bottom: 1px solid rgba(100, 116, 139, 0.45);
  }
  .hf-edit-band.is-footer.has-rule .hf-slots-row {
    padding-top: 4px;
    border-top: 1px solid rgba(100, 116, 139, 0.45);
  }
  .hf-slot-inp {
    width: 100%;
    min-width: 0;
    background: transparent;
    border: 1px dashed rgba(59, 130, 246, 0.25);
    border-radius: 4px;
    padding: 2px 5px;
    color: inherit;
    font: inherit;
    outline: none;
  }
  .hf-slot-inp:focus {
    border-color: #2563eb;
    background: rgba(59, 130, 246, 0.08);
  }
  .hf-slot-inp::placeholder {
    color: currentColor;
    opacity: 0.35;
  }
  .hf-slot-inp.left {
    text-align: left;
  }
  .hf-slot-inp.center {
    text-align: center;
  }
  .hf-slot-inp.right {
    text-align: right;
  }
  .word-paper {
    min-height: 100%;
    outline: none;
    font-size: 12pt;
    overflow-wrap: break-word;
  }
  .word-paper :global(p) {
    margin: 0 0 var(--doc-para-gap, 10px);
    padding-left: var(--doc-ind-left, 0px);
    padding-right: var(--doc-ind-right, 0px);
    text-indent: var(--doc-ind-first, 0px);
  }
  .word-paper :global(h1) {
    font-size: 22pt;
    margin: 0 0 12px;
    font-weight: 700;
  }
  .word-paper :global(h2) {
    font-size: 16pt;
    margin: 14px 0 8px;
    font-weight: 600;
  }
  .word-paper :global(h3) {
    font-size: 13pt;
    margin: 12px 0 6px;
    font-weight: 600;
  }
  .word-paper :global(blockquote) {
    margin: 10px 0;
    padding: 6px 14px;
    border-left: 3px solid currentColor;
    opacity: 0.85;
    font-style: italic;
  }
  .word-paper :global(hr.juno-page-break) {
    border: none;
    border-top: 1px dashed rgba(100, 116, 139, 0.55);
    margin: 26px 0;
    page-break-after: always;
    break-after: page;
  }
  .word-paper :global(table) {
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
  }
  .word-paper :global(th),
  .word-paper :global(td) {
    border: 1px solid rgba(100, 116, 139, 0.35);
    padding: 6px 10px;
    text-align: left;
  }
  .tbl-striped .word-paper :global(tr:nth-child(even) td) {
    background: rgba(148, 163, 184, 0.14);
  }
  .tbl-executive .word-paper :global(th) {
    background: #1e3a5f;
    color: #ffffff;
  }
  .word-paper :global(.doc-callout) {
    padding: 10px 14px;
    border-radius: 8px;
    border-left: 3px solid #2563eb;
    background: rgba(37, 99, 235, 0.08);
    margin: 10px 0;
  }
  .word-paper :global(.juno-code-block) {
    margin: 12px 0;
    border-radius: 9px;
    overflow: hidden;
    border: 1px solid rgba(100, 116, 139, 0.35);
    background: #0f172a;
    color: #e2e8f0;
  }
  .word-paper :global(.juno-code-hdr) {
    padding: 4px 12px;
    font-family: Consolas, 'Cascadia Code', monospace;
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
    background: rgba(255, 255, 255, 0.06);
    border-bottom: 1px solid rgba(148, 163, 184, 0.2);
  }
  .word-paper :global(.juno-code-block pre) {
    margin: 0;
    padding: 11px 14px;
    overflow-x: auto;
    font-family: Consolas, 'Cascadia Code', 'Courier New', monospace;
    font-size: 10.5pt;
    line-height: 1.5;
    white-space: pre-wrap;
  }
  .word-paper :global(.juno-code-block code) {
    font-family: inherit;
    color: inherit;
  }
  .word-paper :global(.juno-toc) {
    padding: 12px 16px;
    border-radius: 10px;
    border: 1px solid rgba(100, 116, 139, 0.32);
    background: rgba(148, 163, 184, 0.09);
    margin: 12px 0;
  }
  .word-paper :global(.juno-toc-head) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 8px;
    padding-bottom: 5px;
    border-bottom: 1px solid rgba(100, 116, 139, 0.25);
  }
  .word-paper :global(.juno-toc-refresh) {
    font-size: 10pt;
    font-weight: 600;
    text-decoration: none;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid rgba(100, 116, 139, 0.35);
    color: inherit;
    opacity: 0.85;
  }
  .word-paper :global(.juno-toc-refresh:hover) {
    opacity: 1;
  }
  .word-paper :global(.juno-toc-item) {
    margin: 2px 0;
    font-size: 11pt;
  }
  .word-paper :global(.juno-toc-link) {
    color: inherit;
    text-decoration: none;
    border-bottom: 1px dotted rgba(100, 116, 139, 0.45);
  }
  .word-paper :global(.juno-toc-link:hover) {
    border-bottom-style: solid;
  }
  .paper-scroll.is-drop-target {
    outline: 2.5px dashed var(--brand, #f97316);
    outline-offset: -8px;
  }
  .code-lang-sel {
    max-width: 132px;
  }
  .paper-footnotes {
    padding-top: 10px;
    padding-bottom: 18px;
    font-size: 10.5pt;
    opacity: 0.85;
  }
  .fn-rule {
    width: 140px;
    height: 1px;
    background: currentColor;
    opacity: 0.35;
    margin-bottom: 6px;
  }

  /* Word-Style Bottom Status Bar */
  .status-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 12px;
    font-size: 11px;
    color: var(--muted);
    flex-shrink: 0;
    gap: 10px;
  }
  .sb-left,
  .sb-right {
    display: flex;
    align-items: center;
    gap: 7px;
  }
  .sep {
    opacity: 0.35;
  }
  .sb-btn,
  .sb-ic {
    padding: 2px 6px;
    border-radius: 6px;
    font-size: 11px;
    color: var(--ink);
  }
  .sb-ic.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .sb-sel {
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 11px;
  }
  .zoom-sl {
    width: 84px;
  }

  /* Modals & Popovers */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 160;
    background: var(--modal-backdrop, rgba(8, 12, 22, 0.62));
    backdrop-filter: blur(6px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-card {
    width: min(400px, 92vw);
    border-radius: 18px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    overflow: hidden;
  }
  .modal-card.wide {
    width: min(620px, 94vw);
  }
  .modal-head {
    padding: 12px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .modal-head h3 {
    margin: 0;
    font-size: 15px;
  }
  .stats-grid {
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 12.5px;
  }
  .stat-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .goal-in {
    width: 90px;
    padding: 4px 8px;
    border-radius: 7px;
    color: var(--ink);
  }
  .tpl-grid {
    padding: 14px 16px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 10px;
  }
  .tpl-card {
    padding: 10px;
    border-radius: 12px;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--ink);
  }
  .tpl-card small {
    font-size: 11px;
    color: var(--muted);
  }
  .doc-pop-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
    pointer-events: none;
  }
  .pop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 9501;
    pointer-events: auto;
  }
  .grid-pop,
  .sym-pop,
  .img-float-bar {
    position: fixed;
    z-index: 9502;
    pointer-events: auto;
    padding: 8px;
    border-radius: 12px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.42);
  }
  .gp-label {
    font-size: 11px;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .gp-cells {
    display: grid;
    grid-template-columns: repeat(6, 20px);
    gap: 3px;
  }
  .gp-cell {
    width: 20px;
    height: 20px;
    border-radius: 4px;
    border: 1px solid rgba(var(--accent-rgb), 0.25);
    background: rgba(var(--bg-rgb), 0.25);
  }
  .gp-cell.lit {
    background: var(--brand);
  }
  .sym-pop {
    display: grid;
    grid-template-columns: repeat(6, 32px);
    gap: 4px;
  }
  .sym-btn {
    height: 30px;
    border-radius: 7px;
    font-size: 13px;
    color: var(--ink);
  }
  .img-float-bar {
    display: flex;
    gap: 4px;
  }
  .img-tb-btn {
    padding: 3px 7px;
    border-radius: 6px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.3);
  }
  .img-tb-btn.del {
    color: var(--danger-soft, #fca5a5);
  }

  @media print {
    .word-outer-wrap,
    .word-body,
    .word-canvas-shell,
    .desk-host,
    .paper-scroll,
    .paper-zoom-frame,
    .paper-scale-stage {
      height: auto !important;
      overflow: visible !important;
      padding: 0 !important;
      margin: 0 !important;
      background: transparent !important;
      transform: none !important;
      width: 100% !important;
    }
    .page-sheets-backdrop {
      display: none !important;
    }
    .editor-overlay {
      width: 100% !important;
      color: #000000 !important;
    }
  }
</style>

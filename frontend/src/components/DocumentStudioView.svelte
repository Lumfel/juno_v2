<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import WordSongwritingMode from './WordSongwritingMode.svelte';
  import WordStoryboardPanel, { normalizeStoryboardGraph, type StoryboardGraph } from './WordStoryboardPanel.svelte';
  import DocumentInspectorDrawer from './word/DocumentInspectorDrawer.svelte';
  import FindReplaceBar from './word/FindReplaceBar.svelte';
  import VersionHistoryDrawer from './word/VersionHistoryDrawer.svelte';
  import WordRibbon, { type WordRibbonTab } from './word/WordRibbon.svelte';
  import WordRulers from './word/WordRulers.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import type { WordGalleryTemplate } from './shared/TemplateGalleryStrip.svelte';
  import { engineScheduler } from '../lib/engineScheduler';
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
  let headerText = $state('');
  let footerText = $state('');
  let showPageNumbers = $state(true);
  let lineSpacing = $state<DocLineSpacing>('1.5');
  let paraSpaceAfterPx = $state(10);
  let customMargins = $state<DocCustomMargins>({ top_in: 1.0, bottom_in: 1.0, left_in: 1.0, right_in: 1.0 });
  let indents = $state<DocIndents>({ first_line_in: 0.0, hanging_in: 0.0, left_in: 0.0, right_in: 0.0 });
  let storyboardGraph = $state<StoryboardGraph>({ scenes: [], edges: [], viewport: { x: 0, y: 0, zoom: 1 } });
  let wordGoal = $state(0);
  let comments = $state<DocumentComment[]>([]);
  let footnotesList = $state<Array<{ num: number; text: string }>>([]);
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
  let showTableGrid = $state(false);
  let tableGridPos = $state({ x: 160, y: 150 });
  let tableHoverRow = $state(3);
  let tableHoverCol = $state(3);
  let showSymbolsMenu = $state(false);
  let symbolsPos = $state({ x: 320, y: 150 });
  let selectedImgToolbar = $state<{ figure: HTMLElement; img: HTMLImageElement; x: number; y: number } | null>(null);

  const SYMBOLS = ['—', '–', '…', '©', '™', '®', '±', '×', '÷', '°', '₱', '$', '€', '¥', '→', '←', '✓', '•'];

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
    const trimmed = text.trim();
    liveCharCount = trimmed.length;
    liveWordCount = trimmed ? trimmed.split(/\s+/).filter(Boolean).length : 0;
    liveParaCount = Math.max(1, editorEl.querySelectorAll('p, h1, h2, h3, li, blockquote').length);
    measuredContentHeight = Math.max(paperMinHeightPx, editorEl.scrollHeight + 48);

    const headings = Array.from(editorEl.querySelectorAll('h1, h2, h3'));
    const nextOutline: OutlineHeading[] = [];
    headings.forEach((el, idx) => {
      const label = (el.textContent || '').trim();
      if (!label) return;
      const id = `juno-h-${idx}`;
      el.setAttribute('data-juno-hid', id);
      nextOutline.push({ id, level: Number(el.tagName.slice(1)) || 1, text: label });
    });
    outlineItems = nextOutline;

    const fnNodes = Array.from(editorEl.querySelectorAll('sup.doc-fn'));
    const nextFns: Array<{ num: number; text: string }> = [];
    fnNodes.forEach((fn, idx) => {
      const n = idx + 1;
      fn.textContent = String(n);
      nextFns.push({ num: n, text: fn.getAttribute('data-fn') || '' });
    });
    footnotesList = nextFns;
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
    const target = editorEl.querySelector(`[data-juno-hid="${id}"]`) as HTMLElement | null;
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

  async function jumpToStoryboardAnchor(anchorHeading: string) {
    const clean = anchorHeading.trim().toLowerCase();
    if (!clean) return;
    wordMode = 'document';
    await tick();
    refreshOutlineAndCounts();
    const hit =
      outlineItems.find((h) => h.text.trim().toLowerCase() === clean) ||
      outlineItems.find((h) => h.text.trim().toLowerCase().includes(clean));
    if (hit) {
      jumpToHeading(hit.id, true);
    } else {
      onNotify(`No heading matching "${anchorHeading}" found in this document.`);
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

  async function handleUploadImage(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) return;
    try {
      const res = await uploadDocumentMedia(file);
      if (!isSafeLocalImgSrc(res.media.url)) throw new Error('Unsafe media URL');
      insertHtmlAtCaret(
        `<figure style="text-align:center;"><img src="${escapeHtml(res.media.url)}" alt="${escapeHtml(file.name)}" style="width:70%;" /><figcaption>${escapeHtml(file.name)}</figcaption></figure><p><br></p>`
      );
      onNotify(`Inserted "${file.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Image upload failed.');
    }
  }

  function insertGalleryArtwork(item: GalleryItem) {
    if (!isSafeLocalImgSrc(item.url)) return;
    const safeTitle = escapeHtml(item.title || item.filename);
    insertHtmlAtCaret(
      `<figure style="text-align:center;"><img src="${escapeHtml(item.url)}" alt="${safeTitle}" style="width:72%;" /><figcaption>${safeTitle}</figcaption></figure><p><br></p>`
    );
    showGalleryModal = false;
  }

  function insertTableOfContents() {
    refreshOutlineAndCounts();
    if (outlineItems.length === 0) {
      onNotify('Add Heading 1 or Heading 2 titles first to build a Table of Contents.');
      return;
    }
    const itemsHtml = outlineItems
      .map((h) => `<p style="margin-left:${(h.level - 1) * 18}px;">${escapeHtml(h.text)}</p>`)
      .join('');
    insertHtmlAtCaret(`<div class="doc-callout"><strong>Table of Contents</strong>${itemsHtml}</div><p><br></p>`);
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

  // Editor Events (strict C-01 paste sanitization)
  function handleEditorPaste(e: ClipboardEvent) {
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

  function handleEditorInput() {
    refreshOutlineAndCounts();
    if (showFindBar) recomputeFindMatches();
    scheduleSave();
    scheduleGrammar();
  }

  function handleEditorKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>');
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

  function handleEditorDblClick() {
    const word = (window.getSelection()?.toString() || '').trim();
    if (word && /^[A-Za-z'-]{2,40}$/.test(word)) {
      dictLookupWord = word;
      rightInspectorOpen = true;
      sidebarTab = 'dictionary';
    }
  }

  function handleStudioKeydown(e: KeyboardEvent) {
    if (wordMode === 'songwriting') return;
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'f' || e.key.toLowerCase() === 'h')) {
      e.preventDefault();
      showFindBar = true;
      recomputeFindMatches();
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
            onTableDelete={() => mutateCurrentTable('delTable')}
            onUploadImage={() => mediaInputEl?.click()}
            onOpenGallery={openGalleryModal}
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
            onLineSpacing={(ls) => {
              lineSpacing = ls;
              scheduleSave();
            }}
            onParaSpaceAfter={(px) => (paraSpaceAfterPx = px)}
            onHeaderText={(t) => {
              headerText = t;
              scheduleSave();
            }}
            onFooterText={(t) => {
              footerText = t;
              scheduleSave();
            }}
            onTogglePageNumbers={() => (showPageNumbers = !showPageNumbers)}
            onInsertToc={insertTableOfContents}
            onOpenFootnote={() => (showFootnoteBar = !showFootnoteBar)}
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
            onAskAi={handleOptInAiPolish}
            onToggleRuler={() => (showRuler = !showRuler)}
            onViewLayout={(v) => (viewLayout = v)}
            onToggleFocus={() => (focusMode = !focusMode)}
            onToggleLeftSidebar={() => (leftSidebarOpen = !leftSidebarOpen)}
            onToggleRightInspector={() => (rightInspectorOpen = !rightInspectorOpen)}
          />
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
        {#if showCommentBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print">
            <input type="text" class="mb-inp inner-fill" bind:value={commentDraftText} placeholder="Comment note…" />
            <button type="button" class="mb-btn inner-fill" onclick={confirmAddComment}>Add Comment</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showCommentBar = false)}>×</button>
          </div>
        {/if}

        <VersionHistoryDrawer
          open={showVersionsPanel && wordMode !== 'storyboard'}
          {versions}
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
          <div class="paper-scroll" bind:this={paperScrollEl} onscroll={handlePaperScroll}>
            <div
              class="paper-zoom-frame"
              style="width: {scaledFrameWidthPx}px; min-height: {scaledFrameHeightPx}px;"
            >
              <div
                class="paper-scale-stage"
                class:side-by-side={viewLayout === 'side_by_side' && pageCount > 1}
                style="width: {effectiveSpreadWidthPx}px; min-height: {effectiveSpreadHeightPx}px; transform: scale({zoom / 100}); transform-origin: top left;"
              >
                <!-- Discrete Paginated Sheet Underlays (Visual Page Breaks, Shadows, Per-Page Header/Footer & Page Numbers) -->
                <div class="page-sheets-backdrop" aria-hidden="true">
                  {#each Array.from({ length: pageCount }, (_, i) => i) as pIdx}
                    <div
                      class="paper-sheet page-card"
                      class:paper-white={paperStyle === 'print_white'}
                      class:paper-sepia={paperStyle === 'sepia'}
                      class:paper-dark={paperStyle === 'dark'}
                      style="width: {paperWidthPx}px; height: {paperMinHeightPx}px; background: {resolvedPaperBg};"
                    >
                      {#if watermarkText.trim()}
                        <div class="page-watermark">{watermarkText}</div>
                      {/if}
                      {#if headerText.trim()}
                        <div class="paper-header-band" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
                          <span>{headerText}</span>
                        </div>
                      {/if}
                      {#if footerText.trim() || showPageNumbers}
                        <div class="paper-footer-band" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
                          <span>{footerText}</span>
                          {#if showPageNumbers}
                            <span>Page {pIdx + 1} of {pageCount}</span>
                          {/if}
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
                  <div
                    bind:this={editorEl}
                    class="word-paper"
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
                  ></div>

                  {#if footnotesList.length > 0}
                    <div class="paper-footnotes" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
                      <div class="fn-rule"></div>
                      {#each footnotesList as fn (fn.num)}
                        <div class="fn-row"><sup>{fn.num}</sup> <span>{fn.text}</span></div>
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
            onChange={(next) => {
              storyboardGraph = next;
              scheduleSave();
            }}
            onJumpAnchor={jumpToStoryboardAnchor}
            {onNotify}
            onClose={() => (wordMode = 'document')}
          />
        {/if}

        <!-- Word-Style Bottom Status Bar -->
        <footer class="status-bar hairline-t no-print" class:hidden-for-storyboard={wordMode === 'storyboard'}>
          <div class="sb-left">
            <span>Page {currentPageNum} of {pageCount}</span>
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
<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle="Pull local artworks from gallery/ directly into your document"
  onSelect={insertGalleryArtwork}
  onClose={() => (showGalleryModal = false)}
/>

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
  <div class="pop-backdrop no-print" role="presentation" onclick={() => (showTableGrid = false)}></div>
  <div class="grid-pop aerogel-rain no-print" style="left: {tableGridPos.x}px; top: {tableGridPos.y}px;">
    <div class="gp-label">Table: {tableHoverRow} × {tableHoverCol}</div>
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
{/if}

{#if showSymbolsMenu}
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
{/if}

{#if selectedImgToolbar}
  <div class="img-float-bar aerogel-rain no-print" style="left: {selectedImgToolbar.x}px; top: {selectedImgToolbar.y}px;">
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
  }
  .doc-title-inp {
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 14px;
    font-weight: 600;
    width: 210px;
    padding: 3px 6px;
    border-radius: 7px;
  }
  .doc-title-inp:focus {
    outline: 1px solid var(--accent);
    background: rgba(var(--bg-rgb), 0.25);
  }
  .save-dot {
    font-size: 11px;
    color: var(--muted);
  }
  .wm-tab {
    padding: 4px 11px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.2);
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
    display: flex;
    justify-content: space-between;
    font-size: 10.5px;
    opacity: 0.62;
    pointer-events: none;
  }
  .paper-header-band {
    top: 22px;
  }
  .paper-footer-band {
    bottom: 22px;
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
  .pop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 150;
  }
  .grid-pop,
  .sym-pop,
  .img-float-bar {
    position: fixed;
    z-index: 155;
    padding: 8px;
    border-radius: 12px;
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

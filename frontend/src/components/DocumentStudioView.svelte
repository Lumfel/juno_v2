<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import ProofreadSidebar from './ProofreadSidebar.svelte';
  import WordDictionarySidebar from './WordDictionarySidebar.svelte';
  import WordSongwritingMode from './WordSongwritingMode.svelte';
  import WordStoryboardPanel from './WordStoryboardPanel.svelte';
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
    type StoryboardScene,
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

  // Document list & active document state
  let documents = $state<WordDocument[]>([]);
  let activeDocId = $state<number | null>(null);
  let docTitle = $state('Untitled Document');
  let dialect = $state<DialectCode>('en-US');
  let grammarRegister = $state<'formal' | 'casual'>('formal');
  let ignoredRules = $state<string[]>([]);
  let saveState = $state<'saved' | 'saving' | 'dirty'>('saved');

  // Word Pro page & layout state (persisted to SQLite & .docx)
  let pageSize = $state<DocPageSize>('a4');
  let margins = $state<DocMargins>('normal');
  let orientation = $state<DocOrientation>('portrait');
  let paperStyle = $state<DocPaperStyle>('print_white');
  let headerText = $state('');
  let footerText = $state('');
  let lineSpacing = $state<DocLineSpacing>('1.5');
  let customMargins = $state<DocCustomMargins>({ top_in: 1.0, bottom_in: 1.0, left_in: 1.0, right_in: 1.0 });
  let indents = $state<DocIndents>({ first_line_in: 0.0, hanging_in: 0.0, left_in: 0.0, right_in: 0.0 });
  let storyboardScenes = $state<StoryboardScene[]>([]);
  let showStoryboard = $state(false);
  let wordMode = $state<'document' | 'storyboard' | 'songwriting'>('document');
  let dictLookupWord = $state('');
  let zoom = $state<number>(100);

  // Navigation & Ribbon state
  let leftRailTab = $state<'docs' | 'outline'>('docs');
  let ribbonTab = $state<'home' | 'insert' | 'layout' | 'review'>('home');
  let sidebarTab = $state<'grammar' | 'dictionary' | 'translate' | 'comments'>('grammar');
  let focusMode = $state(false);
  let showRuler = $state(true);

  // Word Goal & Inline Comments & Footnotes (Phase D2)
  let wordGoal = $state(0);
  let editingGoal = $state(false);
  let comments = $state<DocumentComment[]>([]);
  let showCommentBar = $state(false);
  let commentDraftText = $state('');
  let commentDraftQuote = $state('');
  let showFootnoteBar = $state(false);
  let footnoteDraftText = $state('');
  let footnotesList = $state<Array<{ num: number; text: string }>>([]);

  // Format Painter & Symbol Picker & Floating Image Toolbar (Phase D2)
  let formatPainterActive = $state(false);
  let paintedStyle = $state<{
    bold: boolean;
    italic: boolean;
    underline: boolean;
    color: string;
    fontFamily: string;
    fontSize: string;
  } | null>(null);
  let showSymbolsMenu = $state(false);
  let symbolsPos = $state({ x: 320, y: 150 });
  let selectedImgToolbar = $state<{ figure: HTMLElement; img: HTMLImageElement; x: number; y: number } | null>(null);

  const SYMBOLS = ['—', '–', '…', '©', '™', '®', '±', '×', '÷', '°', '₱', '$', '€', '¥', '→', '←', '✓', '•'];

  // Outline headings extracted from editor DOM
  let outlineItems = $state<OutlineHeading[]>([]);

  // Active formatting helpers & contextual table state
  let fontFamily = $state('Inter, system-ui, sans-serif');
  let fontSize = $state('12pt');
  let blockStyle = $state('P');
  let textColor = $state('#111827');
  let highlightColor = $state('#fef08a');
  let inTable = $state(false);

  // Popovers & Modals (anchored to fixed viewport coordinates so overflow:hidden never clips them)
  let showTableGrid = $state(false);
  let tableGridPos = $state({ x: 160, y: 150 });
  let tableHoverRow = $state(3);
  let tableHoverCol = $state(3);
  let showLinkBar = $state(false);
  let linkUrlInput = $state('https://');
  let showTemplatesModal = $state(false);
  let templates = $state<DocumentTemplate[]>([]);
  let showGalleryModal = $state(false);
  let galleryItems = $state<GalleryItem[]>([]);
  let showExportMenu = $state(false);
  let exportMenuPos = $state({ x: 640, y: 110 });

  function toggleExportMenu(e: MouseEvent) {
    if (showExportMenu) {
      showExportMenu = false;
      return;
    }
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    exportMenuPos = { x: Math.max(12, Math.min(window.innerWidth - 224, r.right - 210)), y: r.bottom + 6 };
    showTableGrid = false;
    showExportMenu = true;
  }

  function toggleTableGrid(e: MouseEvent) {
    if (showTableGrid) {
      showTableGrid = false;
      return;
    }
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    tableGridPos = { x: Math.max(12, Math.min(window.innerWidth - 180, r.left)), y: r.bottom + 6 };
    showExportMenu = false;
    showTableGrid = true;
  }

  // Find & Replace bar
  let showFindBar = $state(false);
  let findQuery = $state('');
  let replaceQuery = $state('');
  let findCaseSensitive = $state(false);
  let findMatchCount = $state(0);

  // Version History drawer
  let showVersionsPanel = $state(false);
  let versions = $state<DocumentVersion[]>([]);
  let versionLabel = $state('');

  // Editor DOM & file input refs
  let editorEl = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let mediaInputEl = $state<HTMLInputElement | null>(null);
  let savedSelectionRange: Range | null = null;

  // Grammar check results + Phase A Hover-to-Improve floating diff card
  let grammarResult = $state<GrammarCheckResult | null>(null);
  let grammarMs = $state('0.0');
  let activePopover = $state<{ finding: GrammarFinding; x: number; y: number } | null>(null);
  let hoveredSidebarId = $state<string | null>(null);
  let pointerInCard = false;
  let hoverOpenTimer: ReturnType<typeof setTimeout> | null = null;
  let hoverCloseTimer: ReturnType<typeof setTimeout> | null = null;
  let lastHoverCandidateId: string | null = null;

  // Translate tab state (6 languages, 0 AI)
  let trSource = $state<LangCode>('en');
  let trTarget = $state<LangCode>('hil');
  let trSelection = $state('');
  let trResult = $state<TranslationResult | null>(null);
  let trMs = $state('0.0');

  // Word / Character live counters
  let liveWordCount = $state(0);
  let liveCharCount = $state(0);

  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let grammarTimer: ReturnType<typeof setTimeout> | null = null;

  const LANG_NAMES: Record<LangCode, string> = {
    en: 'English',
    hil: 'Hiligaynon',
    tl: 'Tagalog',
    fr: 'French',
    es: 'Spanish',
    ja: 'Japanese'
  };
  const LANG_ORDER: LangCode[] = ['en', 'hil', 'tl', 'fr', 'es', 'ja'];
  const TEXT_SWATCHES = ['#111827', '#374151', '#1d4ed8', '#047857', '#b91c1c', '#7c3aed', '#b45309'];
  const HIGHLIGHT_SWATCHES = ['#fef08a', '#bbf7d0', '#bfdbfe', '#fbcfe8', '#fed7aa', 'transparent'];
  const GRID_ROWS = [1, 2, 3, 4, 5, 6];
  const GRID_COLS = [1, 2, 3, 4, 5, 6];

  function ignoreKey(f: GrammarFinding): string {
    return `${f.rule_id}::${f.original.toLowerCase()}`;
  }

  const visibleFindings = $derived.by(() => {
    if (!grammarResult) return [];
    const ignoredSet = new Set(ignoredRules);
    return grammarResult.findings.filter((f) => !ignoredSet.has(ignoreKey(f)));
  });

  const PAGE_PX_MAP: Record<DocPageSize, [number, number]> = {
    a4: [794, 1122],
    letter: [816, 1056],
    legal: [816, 1344],
    a5: [559, 794],
    b5: [665, 945]
  };

  const paperWidthPx = $derived.by(() => {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.a4;
    return orientation === 'landscape' ? ph : pw;
  });

  const paperMinHeightPx = $derived.by(() => {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.a4;
    return orientation === 'landscape' ? pw : ph;
  });

  const SCREEN_DPI = 96;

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

  const paperPaddingPx = $derived(paperMarginPx.left);

  const paperIndentStyle = $derived.by(() => {
    const leftPx = Math.round((indents.left_in + indents.hanging_in) * SCREEN_DPI);
    const rightPx = Math.round(indents.right_in * SCREEN_DPI);
    const firstPx =
      indents.hanging_in > 0
        ? -Math.round(indents.hanging_in * SCREEN_DPI)
        : Math.round(indents.first_line_in * SCREEN_DPI);
    return `--doc-ind-left:${leftPx}px; --doc-ind-right:${rightPx}px; --doc-ind-first:${firstPx}px;`;
  });

  function paintInlineHighlights(findings: GrammarFinding[]) {
    paintGrammarHighlights(editorEl, findings, hoveredSidebarId || activePopover?.finding.id || null);
  }

  function refreshOutlineAndCounts() {
    if (!editorEl) {
      outlineItems = [];
      liveWordCount = 0;
      liveCharCount = 0;
      return;
    }
    const { text } = extractEditorSegments(editorEl);
    const trimmed = text.trim();
    liveCharCount = trimmed.length;
    liveWordCount = trimmed ? trimmed.split(/\s+/).filter(Boolean).length : 0;

    const headings = Array.from(editorEl.querySelectorAll('h1, h2, h3'));
    const nextOutline: OutlineHeading[] = [];
    headings.forEach((el, idx) => {
      const label = (el.textContent || '').trim();
      if (!label) return;
      const id = `juno-h-${idx}`;
      el.setAttribute('data-juno-hid', id);
      const level = Number(el.tagName.slice(1)) || 1;
      nextOutline.push({ id, level, text: label });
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

  function jumpToHeading(id: string) {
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
      editorEl.focus();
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
    if (block) {
      blockStyle = block.tagName.toUpperCase();
    } else {
      blockStyle = 'P';
    }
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

  // ------------------------------------------------------------------
  // Hover-to-Improve (Phase A Grammarly-style Floating Diff Card)
  // ------------------------------------------------------------------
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
        }, 260);
      }
    }
  }

  function handleEditorMouseLeave() {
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
      }, 280);
    }
  }

  async function runGrammarAnalysis() {
    if (!editorEl) return;
    refreshOutlineAndCounts();
    const { text } = extractEditorSegments(editorEl);
    const t0 = performance.now();
    try {
      const res = await checkGrammar(text, dialect, grammarRegister);
      grammarResult = res;
      grammarMs = Math.max(0.1, performance.now() - t0).toFixed(1);
      await tick();
      paintInlineHighlights(visibleFindings);
    } catch {
      // keep existing state on transient error
    }
  }

  function scheduleGrammarCheck() {
    if (grammarTimer) clearTimeout(grammarTimer);
    grammarTimer = setTimeout(() => {
      void runGrammarAnalysis();
    }, 220);
  }

  function scheduleSave() {
    saveState = 'dirty';
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      void persistActiveDocument();
    }, 550);
  }

  async function persistActiveDocument() {
    if (activeDocId === null || !editorEl) return;
    saveState = 'saving';
    const content_html = editorEl.innerHTML;
    const { text } = extractEditorSegments(editorEl);
    try {
      const res = await updateDocument(activeDocId, {
        title: docTitle.trim() || 'Untitled Document',
        content_html,
        plain_text: text.trim(),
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
        storyboard: { scenes: storyboardScenes }
      });
      documents = documents.map((d) => (d.id === res.document.id ? res.document : d));
      saveState = 'saved';
    } catch {
      saveState = 'dirty';
    }
  }

  async function selectDocument(doc: WordDocument) {
    activePopover = null;
    showExportMenu = false;
    activeDocId = doc.id;
    docTitle = doc.title;
    dialect = doc.dialect;
    ignoredRules = [...(doc.ignored_rules || [])];
    pageSize = doc.page_size || 'a4';
    margins = doc.margins || 'normal';
    orientation = doc.orientation || 'portrait';
    paperStyle = doc.paper_style || 'print_white';
    headerText = doc.header_text || '';
    footerText = doc.footer_text || '';
    lineSpacing = doc.line_spacing || '1.5';
    comments = [...(doc.comments || [])];
    wordGoal = doc.word_goal || 0;
    customMargins = {
      top_in: doc.custom_margins?.top_in ?? 1.0,
      bottom_in: doc.custom_margins?.bottom_in ?? 1.0,
      left_in: doc.custom_margins?.left_in ?? 1.0,
      right_in: doc.custom_margins?.right_in ?? 1.0
    };
    indents = {
      first_line_in: doc.indents?.first_line_in ?? 0.0,
      hanging_in: doc.indents?.hanging_in ?? 0.0,
      left_in: doc.indents?.left_in ?? 0.0,
      right_in: doc.indents?.right_in ?? 0.0
    };
    storyboardScenes = [...(doc.storyboard?.scenes || [])];
    selectedImgToolbar = null;
    saveState = 'saved';
    await tick();
    if (editorEl) {
      const fallbackHtml = doc.plain_text
        ? doc.plain_text
            .split('\n')
            .map((ln) => `<p>${escapeHtml(ln)}</p>`)
            .join('')
        : '<p></p>';
      editorEl.innerHTML = sanitizeDocumentHtml(doc.content_html || fallbackHtml) || '<p></p>';
    }
    refreshOutlineAndCounts();
    await runGrammarAnalysis();
    if (sidebarTab === 'translate') {
      void runDocTranslate();
    }
    if (showVersionsPanel) {
      void refreshVersions();
    }
  }

  async function handleNewDocument(withStarter = false) {
    const starterHtml = withStarter
      ? '<h1>Juno Word Pro Draft</h1><p>IT has changed the way information, communication and services are managed in the community. In order to organise our favourite colour notes, i recieved a apple and we could of finished the the draft quickly.</p><h2>Key Milestones</h2><table><thead><tr><th>Deliverable</th><th>Owner</th><th>Status</th></tr></thead><tbody><tr><td>Grammar Hover Engine</td><td>Juno Core</td><td>Active</td></tr><tr><td>Offline .docx Export</td><td>Juno Word Pro</td><td>Ready</td></tr></tbody></table><p>Hover any colored underline to inspect sentence diffs, switch paper themes in <strong>Layout</strong>, or insert images from your local <strong>3D Gallery</strong>.</p>'
      : '<p></p>';
    try {
      const res = await createDocument({
        title: withStarter ? 'Welcome Draft' : 'Untitled Document',
        content_html: starterHtml,
        dialect,
        page_size: 'a4',
        margins: 'normal',
        orientation: 'portrait',
        paper_style: 'print_white',
        line_spacing: '1.5'
      });
      documents = [res.document, ...documents];
      await selectDocument(res.document);
      onNotify(`Created "${res.document.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create document.');
    }
  }

  async function openTemplatesModal() {
    showTemplatesModal = true;
    if (templates.length === 0) {
      try {
        const res = await listDocumentTemplates();
        templates = res.templates;
      } catch {
        onNotify('Could not load document templates.');
      }
    }
  }

  async function createFromTemplate(tpl: DocumentTemplate) {
    try {
      const res = await createDocument({
        title: tpl.title,
        content_html: tpl.content_html,
        dialect,
        page_size: tpl.page_size,
        margins: tpl.margins,
        orientation: tpl.orientation,
        paper_style: 'print_white',
        header_text: tpl.header_text,
        footer_text: tpl.footer_text,
        line_spacing: tpl.line_spacing
      });
      documents = [res.document, ...documents];
      showTemplatesModal = false;
      await selectDocument(res.document);
      onNotify(`Created "${tpl.name}" document.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create document from template.');
    }
  }

  async function handleDeleteDocument(doc: WordDocument) {
    try {
      await deleteDocument(doc.id);
      documents = documents.filter((d) => d.id !== doc.id);
      if (activeDocId === doc.id) {
        if (documents.length > 0) {
          await selectDocument(documents[0]);
        } else {
          await handleNewDocument(false);
        }
      }
      onNotify(`Deleted "${doc.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete document.');
    }
  }

  async function handleImportFile(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    try {
      const res = await importDocxFile(file, dialect);
      documents = [res.document, ...documents];
      await selectDocument(res.document);
      onNotify(`Imported "${file.name}" into Juno Word.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to import document file.');
    }
  }

  async function handleExport(format: DocExportFormat) {
    showExportMenu = false;
    if (activeDocId === null) return;
    await persistActiveDocument();
    const url = getDocumentExportUrl(activeDocId, format);
    try {
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(`Export failed (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = `${docTitle.trim() || 'document'}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
      onNotify(`Exported "${docTitle.trim() || 'document'}.${format}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : `Could not export .${format}.`);
    }
  }

  function handlePrintPdf() {
    showExportMenu = false;
    window.print();
  }

  // ------------------------------------------------------------------
  // Word Pro Formatting & Rich Insertions
  // ------------------------------------------------------------------
  function execFormat(cmd: string, value?: string) {
    if (!editorEl) return;
    restoreSavedSelection();
    document.execCommand(cmd, false, value);
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
    scheduleGrammarCheck();
  }

  function applyFontFamily(family: string) {
    fontFamily = family;
    execFormat('fontName', family);
  }

  function applyFontSize(pt: string) {
    fontSize = pt;
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && !sel.isCollapsed) {
      const range = sel.getRangeAt(0);
      const span = document.createElement('span');
      span.style.fontSize = pt;
      try {
        range.surroundContents(span);
      } catch {
        const frag = range.extractContents();
        span.appendChild(frag);
        range.insertNode(span);
      }
      scheduleSave();
      scheduleGrammarCheck();
    } else {
      editorEl.style.fontSize = pt;
      scheduleSave();
    }
  }

  function applyBlockStyle(tag: string) {
    blockStyle = tag;
    execFormat('formatBlock', tag);
  }

  function applyTextColor(color: string) {
    textColor = color;
    execFormat('foreColor', color);
  }

  function applyHighlightColor(color: string) {
    highlightColor = color;
    execFormat('hiliteColor', color);
  }

  function insertHtmlAtCaret(html: string) {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && editorEl.contains(sel.anchorNode)) {
      document.execCommand('insertHTML', false, html);
    } else {
      editorEl.insertAdjacentHTML('beforeend', html);
    }
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
    scheduleGrammarCheck();
  }

  function insertTable(rows: number, cols: number) {
    showTableGrid = false;
    const headCells = Array.from({ length: cols }, (_, i) => `<th>Header ${i + 1}</th>`).join('');
    const bodyRows = Array.from({ length: Math.max(1, rows - 1) }, () => {
      const cells = Array.from({ length: cols }, () => '<td>&nbsp;</td>').join('');
      return `<tr>${cells}</tr>`;
    }).join('');
    insertHtmlAtCaret(`<table><thead><tr>${headCells}</tr></thead><tbody>${bodyRows}</tbody></table><p><br></p>`);
    onNotify(`Inserted ${rows}×${cols} table.`);
  }

  function getActiveTableContext(): { table: HTMLTableElement; row: HTMLTableRowElement; cell: HTMLTableCellElement } | null {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return null;
    const node = sel.anchorNode;
    if (!node) return null;
    const el = node.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node.parentElement;
    const cell = el?.closest('td, th') as HTMLTableCellElement | null;
    const row = cell?.closest('tr') as HTMLTableRowElement | null;
    const table = row?.closest('table') as HTMLTableElement | null;
    if (!table || !row || !cell) return null;
    return { table, row, cell };
  }

  function tableAddRow() {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    const colCount = ctx.row.cells.length || 2;
    const newRow = document.createElement('tr');
    for (let i = 0; i < colCount; i += 1) {
      const td = document.createElement('td');
      td.innerHTML = '&nbsp;';
      newRow.appendChild(td);
    }
    ctx.row.insertAdjacentElement('afterend', newRow);
    scheduleSave();
  }

  function tableDeleteRow() {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    if (ctx.table.rows.length <= 1) {
      ctx.table.remove();
      inTable = false;
    } else {
      ctx.row.remove();
    }
    scheduleSave();
  }

  function tableAddCol() {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    const colIdx = ctx.cell.cellIndex;
    Array.from(ctx.table.rows).forEach((r, rIdx) => {
      const cell = document.createElement(rIdx === 0 && r.parentElement?.tagName === 'THEAD' ? 'th' : 'td');
      cell.innerHTML = rIdx === 0 && cell.tagName === 'TH' ? 'Column' : '&nbsp;';
      const ref = r.cells[colIdx] || null;
      if (ref) ref.insertAdjacentElement('afterend', cell);
      else r.appendChild(cell);
    });
    scheduleSave();
  }

  function tableDeleteCol() {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    const colIdx = ctx.cell.cellIndex;
    const colCount = ctx.row.cells.length;
    if (colCount <= 1) {
      ctx.table.remove();
      inTable = false;
    } else {
      Array.from(ctx.table.rows).forEach((r) => {
        if (r.cells[colIdx]) r.cells[colIdx].remove();
      });
    }
    scheduleSave();
  }

  function tableDeleteWhole() {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    ctx.table.remove();
    inTable = false;
    scheduleSave();
  }

  function applyTableStyle(styleName: 'minimal' | 'grid' | 'striped' | 'executive') {
    const ctx = getActiveTableContext();
    if (!ctx) return;
    ctx.table.classList.remove('tbl-minimal', 'tbl-grid', 'tbl-striped', 'tbl-executive');
    ctx.table.classList.add(`tbl-${styleName}`);
    scheduleSave();
  }

  // Phase D2 Word Pro tools: Checklist, Symbols, Case Toggle, Format Painter, Comments, Footnotes, Image Toolbar
  function insertChecklist() {
    insertHtmlAtCaret(
      `<ul class="doc-checklist"><li><input type="checkbox" /> <span>Action item</span></li></ul><p><br></p>`
    );
  }

  function toggleSymbolsMenu(e: MouseEvent) {
    if (showSymbolsMenu) {
      showSymbolsMenu = false;
      return;
    }
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    symbolsPos = { x: Math.max(12, Math.min(window.innerWidth - 250, r.left)), y: r.bottom + 6 };
    showSymbolsMenu = true;
  }

  function insertSymbol(sym: string) {
    showSymbolsMenu = false;
    insertHtmlAtCaret(sym);
  }

  function cycleSelectionCase() {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) {
      onNotify('Select text first to change its case.');
      return;
    }
    const raw = sel.toString();
    let next = raw.toUpperCase();
    if (raw === raw.toUpperCase()) {
      next = raw.toLowerCase();
    } else if (raw === raw.toLowerCase()) {
      next = raw.replace(/\b\w/g, (ch) => ch.toUpperCase());
    }
    document.execCommand('insertText', false, next);
    scheduleSave();
    scheduleGrammarCheck();
  }

  function activateFormatPainter() {
    if (!editorEl) return;
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) {
      onNotify('Place caret inside formatted text to copy its style.');
      return;
    }
    const node = sel.anchorNode;
    const el = node?.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node?.parentElement;
    if (!el || !editorEl.contains(el)) return;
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
    onNotify('Format Painter active — select target text to apply style.');
  }

  function applyPaintedStyleIfActive() {
    if (!formatPainterActive || !paintedStyle || !editorEl) return;
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !editorEl.contains(sel.anchorNode)) return;
    const range = sel.getRangeAt(0);
    const span = document.createElement('span');
    span.style.fontFamily = paintedStyle.fontFamily;
    span.style.fontSize = paintedStyle.fontSize;
    span.style.color = paintedStyle.color;
    if (paintedStyle.bold) span.style.fontWeight = '700';
    if (paintedStyle.italic) span.style.fontStyle = 'italic';
    if (paintedStyle.underline) span.style.textDecoration = 'underline';
    try {
      range.surroundContents(span);
    } catch {
      const frag = range.extractContents();
      span.appendChild(frag);
      range.insertNode(span);
    }
    formatPainterActive = false;
    scheduleSave();
    onNotify('Applied copied format.');
  }

  function openCommentComposer() {
    const sel = window.getSelection();
    commentDraftQuote = sel?.toString().trim().slice(0, 120) || '';
    commentDraftText = '';
    showCommentBar = true;
  }

  function submitComment() {
    const txt = commentDraftText.trim();
    if (!txt) return;
    const next: DocumentComment = {
      id: `c_${Date.now().toString(36)}`,
      quote: commentDraftQuote || docTitle,
      text: txt,
      resolved: false,
      created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    comments = [next, ...comments];
    showCommentBar = false;
    commentDraftText = '';
    sidebarTab = 'comments';
    scheduleSave();
    onNotify('Added comment.');
  }

  function submitFootnote() {
    const txt = footnoteDraftText.trim();
    if (!txt) return;
    const esc = txt.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');
    const nextNum = footnotesList.length + 1;
    insertHtmlAtCaret(`<sup class="doc-fn" data-fn="${esc}" title="${esc}">${nextNum}</sup>`);
    showFootnoteBar = false;
    footnoteDraftText = '';
    refreshOutlineAndCounts();
    onNotify(`Inserted footnote #${nextNum}.`);
  }

  function updateSelectedImageWidth(pct: number) {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.img.setAttribute('data-w', String(pct));
    selectedImgToolbar.img.style.width = `${pct}%`;
    scheduleSave();
  }

  function updateSelectedImageAlign(align: 'left' | 'center' | 'right') {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.figure.style.textAlign = align;
    selectedImgToolbar.figure.setAttribute('data-align', align);
    scheduleSave();
  }

  function deleteSelectedImage() {
    if (!selectedImgToolbar) return;
    selectedImgToolbar.figure.remove();
    selectedImgToolbar = null;
    scheduleSave();
  }

  function handleEditorKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      insertPageBreak();
      return;
    }
    if (e.key === 'Tab' && editorEl) {
      const ctx = getActiveTableContext();
      if (ctx) {
        e.preventDefault();
        const cells = Array.from(ctx.table.querySelectorAll('th, td'));
        const idx = cells.indexOf(ctx.cell);
        const nextIdx = e.shiftKey ? idx - 1 : idx + 1;
        const target = cells[nextIdx];
        if (target) {
          const r = document.createRange();
          r.selectNodeContents(target);
          r.collapse(false);
          const sel = window.getSelection();
          sel?.removeAllRanges();
          sel?.addRange(r);
        }
        return;
      }
      const sel = window.getSelection();
      const li = sel?.anchorNode?.parentElement?.closest('li');
      if (li) {
        e.preventDefault();
        execFormat(e.shiftKey ? 'outdent' : 'indent');
      }
    }
  }

  async function handleUploadImage(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    try {
      const res = await uploadDocumentMedia(file);
      const caption = escapeHtml(file.name.replace(/\.[^.]+$/, ''));
      if (!isSafeLocalImgSrc(res.media.url)) {
        onNotify('Rejected unsafe media URL.');
        return;
      }
      insertHtmlAtCaret(
        `<figure class="doc-figure"><img src="${escapeHtml(res.media.url)}" alt="${caption}" /><figcaption>${caption}</figcaption></figure><p><br></p>`
      );
      onNotify(`Inserted image "${file.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Image upload failed.');
    }
  }

  async function openGalleryPicker() {
    showGalleryModal = true;
    try {
      const res = await getGallery();
      galleryItems = res.items;
    } catch {
      onNotify('Could not load local 3D Gallery artworks.');
    }
  }

  function insertGalleryArtwork(item: GalleryItem) {
    showGalleryModal = false;
    if (!isSafeLocalImgSrc(item.url)) {
      onNotify('Rejected unsafe gallery artwork URL.');
      return;
    }
    const rawCaption = item.title || item.filename;
    const caption = escapeHtml(rawCaption);
    const yearStr = item.year ? ` (${escapeHtml(item.year)})` : '';
    insertHtmlAtCaret(
      `<figure class="doc-figure"><img src="${escapeHtml(item.url)}" alt="${caption}" /><figcaption>${caption}${yearStr}</figcaption></figure><p><br></p>`
    );
    onNotify(`Inserted "${rawCaption}" from 3D Gallery.`);
  }

  function insertCalloutBox() {
    insertHtmlAtCaret(
      `<blockquote class="doc-callout"><strong>Note:</strong> Highlight key takeaways, definitions, or callouts here.</blockquote><p><br></p>`
    );
  }

  function insertPageBreak() {
    insertHtmlAtCaret(`<hr class="juno-page-break" data-page-break="true" /><p><br></p>`);
    onNotify('Inserted manual page break (Ctrl+Enter).');
  }

  function handleEditorDblClick() {
    const sel = window.getSelection();
    const raw = sel?.toString().trim() || '';
    const cleaned = raw.replace(/^[^A-Za-zÀ-ÿñÑ0-9']+|[^A-Za-zÀ-ÿñÑ0-9']+$/g, '');
    if (cleaned && cleaned.length >= 2 && cleaned.length <= 40 && !cleaned.includes('\n')) {
      dictLookupWord = cleaned;
      sidebarTab = 'dictionary';
      if (focusMode) focusMode = false;
    }
  }

  function jumpToStoryboardAnchor(anchorText: string) {
    const needle = anchorText.trim().toLowerCase();
    if (!needle) return;
    const match = outlineItems.find((h) => h.text.toLowerCase().includes(needle));
    if (match) {
      jumpToHeading(match.id);
    } else {
      onNotify(`Heading "${anchorText}" not found yet in document.`);
    }
  }

  function insertAutoToc() {
    refreshOutlineAndCounts();
    if (outlineItems.length === 0) {
      onNotify('Add at least one H1, H2, or H3 heading first to generate a Table of Contents.');
      return;
    }
    const rows = outlineItems
      .map(
        (h) =>
          `<li style="margin-left:${(h.level - 1) * 18}px;">${h.text
            .replaceAll('&', '&amp;')
            .replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;')}</li>`
      )
      .join('');
    insertHtmlAtCaret(
      `<div class="doc-toc"><strong>Table of Contents</strong><ul>${rows}</ul></div><p><br></p>`
    );
    onNotify(`Inserted Table of Contents (${outlineItems.length} headings).`);
  }

  function insertDateStamp() {
    const today = new Date().toLocaleDateString(dialect, {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
    insertHtmlAtCaret(`<span>${today}</span> `);
  }

  function applyHyperlink() {
    const url = linkUrlInput.trim();
    if (!url) {
      showLinkBar = false;
      return;
    }
    if (!isSafeHref(url)) {
      onNotify('Only http://, https://, mailto:, or # links are allowed.');
      return;
    }
    restoreSavedSelection();
    const sel = window.getSelection();
    const safeUrl = escapeHtml(url);
    if (sel && !sel.isCollapsed) {
      const label = escapeHtml(sel.toString());
      insertHtmlAtCaret(`<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${label}</a>`);
    } else {
      insertHtmlAtCaret(`<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${safeUrl}</a> `);
    }
    showLinkBar = false;
    linkUrlInput = 'https://';
    scheduleSave();
  }

  function handleEditorPaste(e: ClipboardEvent) {
    e.preventDefault();
    const htmlData = e.clipboardData?.getData('text/html') || '';
    const textData = e.clipboardData?.getData('text/plain') || '';
    if (htmlData.trim()) {
      const cleaned = sanitizeDocumentHtml(htmlData);
      if (cleaned) {
        insertHtmlAtCaret(cleaned);
        return;
      }
    }
    if (textData) {
      const safeLines = textData
        .split(/\r?\n/)
        .map((ln) => escapeHtml(ln))
        .join('<br>');
      insertHtmlAtCaret(safeLines);
    }
  }

  // ------------------------------------------------------------------
  // Find & Replace (offline DOM text-node matcher)
  // ------------------------------------------------------------------
  function recountFindMatches() {
    if (!editorEl || !findQuery) {
      findMatchCount = 0;
      return;
    }
    const { text } = extractEditorSegments(editorEl);
    const hay = findCaseSensitive ? text : text.toLowerCase();
    const needle = findCaseSensitive ? findQuery : findQuery.toLowerCase();
    let count = 0;
    let idx = 0;
    while ((idx = hay.indexOf(needle, idx)) !== -1) {
      count += 1;
      idx += Math.max(1, needle.length);
    }
    findMatchCount = count;
  }

  function findNextMatch() {
    if (!editorEl || !findQuery) return;
    const { text, segments } = extractEditorSegments(editorEl);
    const hay = findCaseSensitive ? text : text.toLowerCase();
    const needle = findCaseSensitive ? findQuery : findQuery.toLowerCase();
    const idx = hay.indexOf(needle);
    if (idx === -1) {
      onNotify(`No matches found for "${findQuery}".`);
      return;
    }
    const range = makeRangeForOffsets(segments, idx, idx + findQuery.length);
    if (range) {
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
      const rect = range.getBoundingClientRect();
      if (rect && rect.height > 0) {
        range.startContainer.parentElement?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }

  function replaceFirstMatch() {
    if (!editorEl || !findQuery) return;
    const { text, segments } = extractEditorSegments(editorEl);
    const hay = findCaseSensitive ? text : text.toLowerCase();
    const needle = findCaseSensitive ? findQuery : findQuery.toLowerCase();
    const idx = hay.indexOf(needle);
    if (idx === -1) {
      onNotify(`No matches found for "${findQuery}".`);
      return;
    }
    const range = makeRangeForOffsets(segments, idx, idx + findQuery.length);
    if (!range) return;
    range.deleteContents();
    range.insertNode(document.createTextNode(replaceQuery));
    editorEl.normalize();
    recountFindMatches();
    scheduleSave();
    void runGrammarAnalysis();
  }

  function replaceAllMatches() {
    if (!editorEl || !findQuery) return;
    const { text, segments } = extractEditorSegments(editorEl);
    const hay = findCaseSensitive ? text : text.toLowerCase();
    const needle = findCaseSensitive ? findQuery : findQuery.toLowerCase();
    const hits: Array<{ start: number; end: number }> = [];
    let idx = 0;
    while ((idx = hay.indexOf(needle, idx)) !== -1) {
      hits.push({ start: idx, end: idx + findQuery.length });
      idx += Math.max(1, needle.length);
    }
    if (hits.length === 0) {
      onNotify(`No matches found for "${findQuery}".`);
      return;
    }
    for (let i = hits.length - 1; i >= 0; i -= 1) {
      const r = makeRangeForOffsets(segments, hits[i].start, hits[i].end);
      if (r) {
        r.deleteContents();
        r.insertNode(document.createTextNode(replaceQuery));
      }
    }
    editorEl.normalize();
    recountFindMatches();
    scheduleSave();
    void runGrammarAnalysis();
    onNotify(`Replaced ${hits.length} occurrence${hits.length === 1 ? '' : 's'}.`);
  }

  // ------------------------------------------------------------------
  // Version History (Checkpoints & 1-Click Restore)
  // ------------------------------------------------------------------
  async function refreshVersions() {
    if (activeDocId === null) return;
    try {
      const res = await listDocumentVersions(activeDocId);
      versions = res.versions;
    } catch {
      versions = [];
    }
  }

  async function toggleVersionsPanel() {
    showVersionsPanel = !showVersionsPanel;
    if (showVersionsPanel) {
      await refreshVersions();
    }
  }

  async function handleSaveCheckpoint() {
    if (activeDocId === null) return;
    await persistActiveDocument();
    const label = versionLabel.trim() || `Checkpoint · ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
    try {
      await createDocumentVersion(activeDocId, label);
      versionLabel = '';
      await refreshVersions();
      showVersionsPanel = true;
      onNotify(`Saved checkpoint "${label}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save checkpoint.');
    }
  }

  async function handleRestoreVersion(ver: DocumentVersion) {
    if (activeDocId === null) return;
    try {
      const res = await restoreDocumentVersion(activeDocId, ver.id);
      documents = documents.map((d) => (d.id === res.document.id ? res.document : d));
      await selectDocument(res.document);
      await refreshVersions();
      onNotify(`Restored "${ver.label}" (auto-saved previous state).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not restore checkpoint.');
    }
  }

  // ------------------------------------------------------------------
  // Editor Input, Click & Grammar Actions
  // ------------------------------------------------------------------
  function handleEditorInput() {
    activePopover = null;
    refreshOutlineAndCounts();
    if (showFindBar) recountFindMatches();
    scheduleSave();
    scheduleGrammarCheck();
  }

  function handleEditorClick(e?: MouseEvent) {
    if (!editorEl) return;
    // Persist checkbox toggle inside interactive checklists
    const target = e?.target as HTMLElement | null;
    if (target && target.tagName === 'INPUT' && (target as HTMLInputElement).type === 'checkbox') {
      const cb = target as HTMLInputElement;
      if (cb.checked) cb.setAttribute('checked', 'checked');
      else cb.removeAttribute('checked');
      scheduleSave();
      return;
    }

    // Floating Image Toolbar when clicking any image inside the paper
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
    } else {
      selectedImgToolbar = null;
    }

    applyPaintedStyleIfActive();
    updateContextualCaretState();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) {
      activePopover = null;
      return;
    }

    const selText = sel.toString().trim();
    trSelection = selText;
    if (selText && sidebarTab === 'translate') {
      void runDocTranslate();
    }

    const caret = sel.getRangeAt(0);
    if (!editorEl.contains(caret.startContainer) || !caret.collapsed) {
      activePopover = null;
      return;
    }

    const { segments } = extractEditorSegments(editorEl);
    let caretOffset = -1;
    for (const seg of segments) {
      if (seg.node === caret.startContainer) {
        caretOffset = seg.start + caret.startOffset;
        break;
      }
    }
    if (caretOffset < 0) {
      activePopover = null;
      return;
    }

    const hit = visibleFindings.find((f) => caretOffset >= f.start && caretOffset <= f.end);
    if (!hit) {
      activePopover = null;
      return;
    }
    const r = makeRangeForOffsets(segments, hit.start, hit.end);
    const rect = r?.getBoundingClientRect();
    if (!rect) {
      activePopover = null;
      return;
    }
    const pos = computeCardAnchor(rect);
    activePopover = { finding: hit, x: pos.x, y: pos.y };
  }

  function handleStudioKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
      e.preventDefault();
      showFindBar = true;
      ribbonTab = 'review';
      recountFindMatches();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'h') {
      e.preventDefault();
      showFindBar = true;
      ribbonTab = 'review';
      recountFindMatches();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      showLinkBar = true;
    } else if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'c') {
      e.preventDefault();
      activateFormatPainter();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      void persistActiveDocument();
      onNotify('Saved document to SQLite.');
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
    scheduleSave();
    void runGrammarAnalysis();
  }

  function ignoreFinding(finding: GrammarFinding) {
    const key = ignoreKey(finding);
    if (!ignoredRules.includes(key)) {
      ignoredRules = [...ignoredRules, key];
    }
    activePopover = null;
    paintInlineHighlights(visibleFindings);
    scheduleSave();
  }

  function clearIgnoredFindings() {
    ignoredRules = [];
    paintInlineHighlights(visibleFindings);
    scheduleSave();
  }

  async function addFindingToDictionary(finding: GrammarFinding) {
    try {
      await addPersonalDictionaryWord(finding.original);
      activePopover = null;
      await runGrammarAnalysis();
      onNotify(`Added "${finding.original}" to personal dictionary.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save dictionary word.');
    }
  }

  async function handleDialectSwitch(next: DialectCode) {
    dialect = next;
    activePopover = null;
    scheduleSave();
    await runGrammarAnalysis();
  }

  async function handleConvertDialect(target: DialectCode) {
    if (!editorEl) return;
    const { text, segments } = extractEditorSegments(editorEl);
    try {
      const res = await convertDialect(text, target);
      dialect = target;
      if (res.changes.length > 0) {
        const sorted = [...res.changes].sort((a, b) => b.start - a.start);
        for (const ch of sorted) {
          const r = makeRangeForOffsets(segments, ch.start, ch.end);
          if (r) {
            r.deleteContents();
            r.insertNode(document.createTextNode(ch.converted));
          }
        }
        editorEl.normalize();
      }
      activePopover = null;
      scheduleSave();
      await runGrammarAnalysis();
      onNotify(
        res.change_count > 0
          ? `Converted ${res.change_count} ${res.change_count === 1 ? 'word' : 'words'} to ${target}.`
          : `Document already matches ${target}.`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Dialect conversion failed.');
    }
  }

  // ------------------------------------------------------------------
  // Built-in 6-Language Translate Tab (0 AI)
  // ------------------------------------------------------------------
  async function runDocTranslate() {
    const sourceText =
      trSelection.trim() || (editorEl ? extractEditorSegments(editorEl).text.trim() : '');
    if (!sourceText) {
      trResult = null;
      return;
    }
    const t0 = performance.now();
    try {
      trResult = await translateOffline(sourceText, trSource, trTarget);
      trMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Translation failed.');
    }
  }

  function swapTrLangs() {
    const tmp = trSource;
    trSource = trTarget;
    trTarget = tmp;
    void runDocTranslate();
  }

  function appendTranslationToDoc() {
    if (!editorEl || !trResult?.translated_text) return;
    const p = document.createElement('p');
    p.textContent = trResult.translated_text;
    editorEl.appendChild(p);
    refreshOutlineAndCounts();
    scheduleSave();
    scheduleGrammarCheck();
    onNotify(`Appended ${LANG_NAMES[trTarget]} translation to document.`);
  }

  // Strictly opt-in AI polish (button-triggered only)
  function handleOptInAiPolish() {
    const snippet =
      trSelection.trim() ||
      (editorEl ? extractEditorSegments(editorEl).text.trim().slice(0, 1500) : '');
    if (!snippet) {
      onNotify('Write or select some text before asking Juno AI to polish.');
      return;
    }
    onAskAi(
      `Polish this ${dialect} excerpt from "${docTitle}" for clarity while preserving my voice:\n\n${snippet}`
    );
  }

  onMount(() => {
    void (async () => {
      try {
        const res = await listDocuments();
        documents = res.documents;
        if (documents.length > 0) {
          await selectDocument(documents[0]);
        } else {
          await handleNewDocument(true);
        }
      } catch {
        onNotify('Could not load documents from local SQLite.');
      }
    })();
  });

  function setWordMode(next: 'document' | 'storyboard' | 'songwriting') {
    wordMode = next;
    if (next === 'storyboard') {
      showStoryboard = true;
    } else if (next === 'document') {
      showStoryboard = false;
    }
  }

  $effect(() => {
    engineScheduler.setUnsaved('word-doc', saveState === 'dirty');
  });

  onDestroy(() => {
    engineScheduler.setUnsaved('word-doc', false);
    clearGrammarHighlights();
    if (saveTimer) clearTimeout(saveTimer);
    if (grammarTimer) clearTimeout(grammarTimer);
    if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
  });
</script>

<svelte:window onkeydown={handleStudioKeydown} />

<div class="word-outer-wrap">
  <div class="word-mode-bar aerogel-rain no-print" role="tablist" aria-label="Juno Word Mode">
    <span class="wm-brand font-juno-serif">Juno Word</span>
    <div class="wm-tabs">
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'document'}
        class="wm-tab hairline-all"
        class:active={wordMode === 'document'}
        onclick={() => setWordMode('document')}
      >
        📄 Document
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'storyboard'}
        class="wm-tab hairline-all"
        class:active={wordMode === 'storyboard'}
        onclick={() => setWordMode('storyboard')}
      >
        🎬 Storyboard{storyboardScenes.length > 0 ? ` (${storyboardScenes.length})` : ''}
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'songwriting'}
        class="wm-tab hairline-all"
        class:active={wordMode === 'songwriting'}
        onclick={() => setWordMode('songwriting')}
      >
        🎸 Songwriting (Versh Mode)
      </button>
    </div>
  </div>

{#if wordMode === 'songwriting'}
  <WordSongwritingMode {onNotify} />
{:else}
<section class="word-studio" class:focus-mode={focusMode}>
  <!-- 1. Left Rail: Documents Library + Clickable Outline Tree -->
  {#if !focusMode}
  <aside class="aerogel-rain doc-rail no-print">
    <div class="rail-head hairline-b">
      <div class="rail-title-row">
        <h2 class="rail-title font-juno-serif">Juno Word</h2>
        <span class="pro-tag">PRO</span>
      </div>
      <div class="rail-actions">
        <button type="button" class="orange-pop-cta rail-cta" onclick={() => handleNewDocument(false)}>
          + Blank
        </button>
        <button type="button" class="pill-btn inner-fill" onclick={openTemplatesModal}>
          Templates
        </button>
        <button
          type="button"
          class="pill-btn inner-fill"
          onclick={() => fileInputEl?.click()}
          title="Import .docx, .md, or .txt file offline"
        >
          Import
        </button>
        <input
          bind:this={fileInputEl}
          type="file"
          accept=".docx,.md,.txt"
          class="hidden-file"
          onchange={handleImportFile}
        />
        <input
          bind:this={mediaInputEl}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          class="hidden-file"
          onchange={handleUploadImage}
        />
      </div>
    </div>

    <div class="rail-tabs hairline-b">
      <button
        type="button"
        class="rail-tab"
        class:active={leftRailTab === 'docs'}
        onclick={() => (leftRailTab = 'docs')}
      >
        Docs ({documents.length})
      </button>
      <button
        type="button"
        class="rail-tab"
        class:active={leftRailTab === 'outline'}
        onclick={() => {
          leftRailTab = 'outline';
          refreshOutlineAndCounts();
        }}
      >
        Outline ({outlineItems.length})
      </button>
    </div>

    {#if leftRailTab === 'docs'}
      <div class="doc-list">
        {#each documents as doc (doc.id)}
          <div class="doc-item inner-fill" class:active={doc.id === activeDocId}>
            <button type="button" class="doc-select" onclick={() => selectDocument(doc)}>
              <span class="doc-name">{doc.title}</span>
              <span class="doc-meta">{doc.word_count} words · {doc.dialect}</span>
            </button>
            <button
              type="button"
              class="doc-del"
              title="Delete document"
              onclick={() => handleDeleteDocument(doc)}
            >
              ×
            </button>
          </div>
        {/each}
      </div>
    {:else}
      <div class="outline-list">
        {#if outlineItems.length === 0}
          <p class="outline-empty">Add H1, H2, or H3 headings to navigate your document outline.</p>
        {:else}
          {#each outlineItems as item (item.id)}
            <button
              type="button"
              class="outline-item inner-fill"
              style="padding-left: {10 + (item.level - 1) * 14}px;"
              onclick={() => jumpToHeading(item.id)}
            >
              <span class="outline-lvl">H{item.level}</span>
              <span class="outline-txt">{item.text}</span>
            </button>
          {/each}
        {/if}
      </div>
    {/if}
  </aside>
  {/if}

  <!-- 2. Center Word Pro Shell (Titlebar + Tabbed Ribbon + Paginated Paper Canvas + Status Bar) -->
  <div class="aerogel-rain editor-shell">
    <!-- Title & Quick Actions -->
    <div class="editor-top hairline-b no-print">
      <input
        type="text"
        bind:value={docTitle}
        oninput={scheduleSave}
        placeholder="Document title..."
        class="title-input font-juno-serif"
      />
      <div class="top-right-tools">
        <span class="save-badge">
          {saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? 'Unsaved' : 'Saved · SQLite'}
        </span>

        <button
          type="button"
          class="pill-btn inner-fill"
          class:active-pill={showStoryboard}
          onclick={() => {
            showStoryboard = !showStoryboard;
            wordMode = showStoryboard ? 'storyboard' : 'document';
          }}
          title="Toggle Storyboard Note Progressions & Anticipation Bar"
        >
          🎬 Storyboard{storyboardScenes.length > 0 ? ` (${storyboardScenes.length})` : ''}
        </button>

        <button
          type="button"
          class="pill-btn inner-fill"
          class:active-pill={focusMode}
          onclick={() => (focusMode = !focusMode)}
          title="Toggle distraction-free Focus Mode"
        >
          {focusMode ? 'Exit Focus' : 'Focus'}
        </button>

        <div class="export-wrap">
          <button
            type="button"
            class="pill-btn inner-fill"
            onclick={toggleExportMenu}
          >
            Export ▾
          </button>
        </div>

        <button
          type="button"
          class="pill-btn ai-opt-btn inner-fill"
          onclick={handleOptInAiPolish}
          title="Optional: send selection or document to Juno Chat Editor (zero automatic AI calls)"
        >
          Ask Juno AI →
        </button>
      </div>
    </div>

    <!-- Tabbed Word Ribbon -->
    <div class="ribbon-shell hairline-b no-print">
      <div class="ribbon-tabs">
        <button
          type="button"
          class="rib-tab"
          class:active={ribbonTab === 'home'}
          onclick={() => (ribbonTab = 'home')}
        >
          Home
        </button>
        <button
          type="button"
          class="rib-tab"
          class:active={ribbonTab === 'insert'}
          onclick={() => (ribbonTab = 'insert')}
        >
          Insert
        </button>
        <button
          type="button"
          class="rib-tab"
          class:active={ribbonTab === 'layout'}
          onclick={() => (ribbonTab = 'layout')}
        >
          Layout
        </button>
        <button
          type="button"
          class="rib-tab"
          class:active={ribbonTab === 'review'}
          onclick={() => (ribbonTab = 'review')}
        >
          Review
        </button>
      </div>

      <div class="ribbon-strip">
        {#if ribbonTab === 'home'}
          <div class="rib-group">
            <button type="button" class="fmt-btn inner-fill" title="Undo" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('undo')}>↶</button>
            <button type="button" class="fmt-btn inner-fill" title="Redo" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('redo')}>↷</button>
          </div>

          <div class="rib-group">
            <select
              class="rib-sel inner-fill"
              aria-label="Block style"
              value={blockStyle}
              onchange={(e) => applyBlockStyle((e.currentTarget as HTMLSelectElement).value)}
            >
              <option value="P">Normal</option>
              <option value="H1">Heading 1</option>
              <option value="H2">Heading 2</option>
              <option value="H3">Heading 3</option>
              <option value="BLOCKQUOTE">Quote</option>
            </select>

            <select
              class="rib-sel inner-fill"
              aria-label="Font family"
              value={fontFamily}
              onchange={(e) => applyFontFamily((e.currentTarget as HTMLSelectElement).value)}
            >
              <option value="Inter, system-ui, sans-serif">Sans (Inter)</option>
              <option value="Georgia, 'Times New Roman', serif">Serif (Georgia)</option>
              <option value="'Segoe UI', Calibri, sans-serif">Calibri / Segoe</option>
              <option value="'Times New Roman', Times, serif">Times New Roman</option>
              <option value="Consolas, 'Courier New', monospace">Monospace</option>
            </select>

            <select
              class="rib-sel size-sel inner-fill"
              aria-label="Font size"
              value={fontSize}
              onchange={(e) => applyFontSize((e.currentTarget as HTMLSelectElement).value)}
            >
              <option value="10pt">10pt</option>
              <option value="11pt">11pt</option>
              <option value="12pt">12pt</option>
              <option value="14pt">14pt</option>
              <option value="18pt">18pt</option>
              <option value="24pt">24pt</option>
              <option value="30pt">30pt</option>
            </select>
          </div>

          <div class="rib-group">
            <button type="button" class="fmt-btn inner-fill" title="Bold" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('bold')}><strong>B</strong></button>
            <button type="button" class="fmt-btn inner-fill" title="Italic" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('italic')}><em>I</em></button>
            <button type="button" class="fmt-btn inner-fill" title="Underline" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('underline')}><u>U</u></button>
            <button type="button" class="fmt-btn inner-fill" title="Strikethrough" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('strikeThrough')}><s>S</s></button>
            <button type="button" class="fmt-btn inner-fill" title="Subscript" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('subscript')}>X₂</button>
            <button type="button" class="fmt-btn inner-fill" title="Superscript" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('superscript')}>X²</button>
            <button type="button" class="fmt-btn inner-fill" title="Clear formatting" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('removeFormat')}>Tx</button>
            <button
              type="button"
              class="fmt-btn inner-fill"
              class:active-pill={formatPainterActive}
              title="Format Painter (Ctrl+Shift+C)"
              onmousedown={(e) => e.preventDefault()}
              onclick={activateFormatPainter}
            >🖌 Paint</button>
            <button
              type="button"
              class="fmt-btn inner-fill"
              title="Cycle case: UPPER / lower / Title"
              onmousedown={(e) => e.preventDefault()}
              onclick={cycleSelectionCase}
            >Aa</button>
          </div>

          <div class="rib-group">
            <span class="swatch-lbl" title="Text color">A</span>
            {#each TEXT_SWATCHES as sw}
              <button
                type="button"
                class="swatch-dot"
                class:active={textColor === sw}
                style="background:{sw};"
                title="Text color {sw}"
                onmousedown={(e) => e.preventDefault()}
                onclick={() => applyTextColor(sw)}
              ></button>
            {/each}
            <span class="swatch-lbl hi-lbl" title="Highlight color">H</span>
            {#each HIGHLIGHT_SWATCHES as hi}
              <button
                type="button"
                class="swatch-dot"
                class:active={highlightColor === hi}
                style="background:{hi === 'transparent' ? 'linear-gradient(135deg,#fff 45%,#ef4444 45%,#ef4444 55%,#fff 55%)' : hi};"
                title={hi === 'transparent' ? 'No highlight' : `Highlight ${hi}`}
                onmousedown={(e) => e.preventDefault()}
                onclick={() => applyHighlightColor(hi)}
              ></button>
            {/each}
          </div>

          <div class="rib-group">
            <button type="button" class="fmt-btn inner-fill" title="Align left" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('justifyLeft')}>≡L</button>
            <button type="button" class="fmt-btn inner-fill" title="Align center" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('justifyCenter')}>≡C</button>
            <button type="button" class="fmt-btn inner-fill" title="Align right" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('justifyRight')}>≡R</button>
            <button type="button" class="fmt-btn inner-fill" title="Justify" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('justifyFull')}>≡J</button>
            <button type="button" class="fmt-btn inner-fill" title="Bullet list" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('insertUnorderedList')}>• List</button>
            <button type="button" class="fmt-btn inner-fill" title="Numbered list" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('insertOrderedList')}>1. List</button>
            <button type="button" class="fmt-btn inner-fill" title="Outdent" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('outdent')}>⇤</button>
            <button type="button" class="fmt-btn inner-fill" title="Indent" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('indent')}>⇥</button>
          </div>
        {:else if ribbonTab === 'insert'}
          <div class="rib-group table-picker-wrap">
            <button
              type="button"
              class="fmt-btn inner-fill"
              onmousedown={(e) => e.preventDefault()}
              onclick={toggleTableGrid}
            >
              ▦ Table ▾
            </button>

            {#if inTable}
              <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableAddRow}>+ Row</button>
              <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteRow}>− Row</button>
              <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableAddCol}>+ Col</button>
              <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteCol}>− Col</button>
              <button type="button" class="fmt-btn inner-fill ctx-btn danger-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteWhole}>Del Table</button>
            {/if}
          </div>

          <div class="rib-group">
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => mediaInputEl?.click()}>
              🖼 Upload Image
            </button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={openGalleryPicker}>
              🎨 From 3D Gallery
            </button>
          </div>

          <div class="rib-group">
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={insertChecklist}>☐ Checklist</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={insertCalloutBox}>❝ Callout</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => execFormat('insertHorizontalRule')}>― Divider</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={insertPageBreak}>⤓ Page Break</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={insertAutoToc}>☰ TOC</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => (showLinkBar = !showLinkBar)}>🔗 Link</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={toggleSymbolsMenu}>Ω Symbols</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => (showFootnoteBar = !showFootnoteBar)}>¹ Footnote</button>
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={insertDateStamp}>📅 Date</button>
          </div>
        {:else if ribbonTab === 'layout'}
          <div class="rib-group">
            <span class="rib-lbl">Paper</span>
            <select
              class="rib-sel inner-fill"
              aria-label="Paper style"
              value={paperStyle}
              onchange={(e) => {
                paperStyle = (e.currentTarget as HTMLSelectElement).value as DocPaperStyle;
                scheduleSave();
              }}
            >
              <option value="print_white">Print White</option>
              <option value="sepia">Warm Sepia</option>
              <option value="dark">Aerogel Dark</option>
            </select>

            <span class="rib-lbl">Size</span>
            <select
              class="rib-sel inner-fill"
              aria-label="Page size"
              value={pageSize}
              onchange={(e) => {
                pageSize = (e.currentTarget as HTMLSelectElement).value as DocPageSize;
                scheduleSave();
              }}
            >
              <option value="a4">A4</option>
              <option value="letter">US Letter</option>
              <option value="legal">Legal</option>
              <option value="a5">A5</option>
              <option value="b5">B5</option>
            </select>

            <span class="rib-lbl">Margins</span>
            <select
              class="rib-sel inner-fill"
              aria-label="Page margins"
              value={margins}
              onchange={(e) => {
                margins = (e.currentTarget as HTMLSelectElement).value as DocMargins;
                scheduleSave();
              }}
            >
              <option value="normal">Normal (1")</option>
              <option value="narrow">Narrow (0.5")</option>
              <option value="wide">Wide (1.25")</option>
              <option value="custom">Custom…</option>
            </select>

            {#if margins === 'custom'}
              <label class="cm-lbl">T<input type="number" step="0.1" min="0.25" max="2.5" class="cm-in inner-fill" bind:value={customMargins.top_in} oninput={scheduleSave} /></label>
              <label class="cm-lbl">B<input type="number" step="0.1" min="0.25" max="2.5" class="cm-in inner-fill" bind:value={customMargins.bottom_in} oninput={scheduleSave} /></label>
              <label class="cm-lbl">L<input type="number" step="0.1" min="0.1" max="2.5" class="cm-in inner-fill" bind:value={customMargins.left_in} oninput={scheduleSave} /></label>
              <label class="cm-lbl">R<input type="number" step="0.1" min="0.1" max="2.5" class="cm-in inner-fill" bind:value={customMargins.right_in} oninput={scheduleSave} /></label>
            {/if}

            <select
              class="rib-sel inner-fill"
              aria-label="Orientation"
              value={orientation}
              onchange={(e) => {
                orientation = (e.currentTarget as HTMLSelectElement).value as DocOrientation;
                scheduleSave();
              }}
            >
              <option value="portrait">Portrait</option>
              <option value="landscape">Landscape</option>
            </select>

            <select
              class="rib-sel inner-fill"
              aria-label="Line spacing"
              value={lineSpacing}
              onchange={(e) => {
                lineSpacing = (e.currentTarget as HTMLSelectElement).value as DocLineSpacing;
                scheduleSave();
              }}
            >
              <option value="1.15">1.15× Line</option>
              <option value="1.5">1.5× Line</option>
              <option value="2.0">2.0× Double</option>
            </select>
          </div>

          <div class="rib-group">
            <input
              type="text"
              bind:value={headerText}
              oninput={scheduleSave}
              placeholder="Running header..."
              class="hf-input inner-fill"
            />
            <input
              type="text"
              bind:value={footerText}
              oninput={scheduleSave}
              placeholder="Running footer..."
              class="hf-input inner-fill"
            />
            <button type="button" class="fmt-btn inner-fill" class:active-pill={showRuler} onclick={() => (showRuler = !showRuler)}>
              📏 Ruler
            </button>
            <button type="button" class="fmt-btn inner-fill" onclick={handlePrintPdf}>
              🖨 Print / PDF
            </button>
          </div>
        {:else}
          <div class="rib-group">
            <button
              type="button"
              class="fmt-btn inner-fill"
              class:active-pill={showFindBar}
              onclick={() => {
                showFindBar = !showFindBar;
                recountFindMatches();
              }}
            >
              🔍 Find &amp; Replace (Ctrl+F)
            </button>
            <select
              value={dialect}
              onchange={(e) => handleDialectSwitch((e.currentTarget as HTMLSelectElement).value as DialectCode)}
              class="rib-sel inner-fill"
              aria-label="Document dialect"
            >
              <option value="en-US">American (en-US)</option>
              <option value="en-GB">British (en-GB)</option>
            </select>
            <button
              type="button"
              class="fmt-btn inner-fill"
              onclick={() => handleConvertDialect(dialect === 'en-US' ? 'en-GB' : 'en-US')}
            >
              → Convert to {dialect === 'en-US' ? 'en-GB' : 'en-US'}
            </button>
          </div>

          <div class="rib-group">
            <input
              type="text"
              bind:value={versionLabel}
              placeholder="Checkpoint name..."
              class="hf-input inner-fill"
            />
            <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={openCommentComposer}>
              💬 + Comment
            </button>
            <button type="button" class="fmt-btn inner-fill" onclick={handleSaveCheckpoint}>
              💾 Save Checkpoint
            </button>
            <button
              type="button"
              class="fmt-btn inner-fill"
              class:active-pill={showVersionsPanel}
              onclick={toggleVersionsPanel}
            >
              ⏱ History ({versions.length})
            </button>
          </div>
        {/if}
      </div>

      <!-- Always-Visible Contextual Table Tools Strip (when caret is inside any table) -->
      {#if inTable}
        <div class="sub-bar ctx-table-bar hairline-t">
          <span class="sub-lbl"><strong>Table Tools:</strong></span>
          <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableAddRow}>+ Row</button>
          <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteRow}>− Row</button>
          <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableAddCol}>+ Col</button>
          <button type="button" class="fmt-btn inner-fill ctx-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteCol}>− Col</button>
          <span class="sub-lbl">Style:</span>
          <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => applyTableStyle('minimal')}>Minimal</button>
          <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => applyTableStyle('grid')}>Grid</button>
          <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => applyTableStyle('striped')}>Striped</button>
          <button type="button" class="fmt-btn inner-fill" onmousedown={(e) => e.preventDefault()} onclick={() => applyTableStyle('executive')}>Executive</button>
          <button type="button" class="fmt-btn inner-fill danger-btn" onmousedown={(e) => e.preventDefault()} onclick={tableDeleteWhole}>Del Table</button>
        </div>
      {/if}

      <!-- Optional Inline Comment Composer -->
      {#if showCommentBar}
        <div class="sub-bar hairline-t">
          <span class="sub-lbl">Comment{commentDraftQuote ? ` on “${commentDraftQuote.slice(0, 32)}…”` : ''}:</span>
          <input
            type="text"
            bind:value={commentDraftText}
            class="sub-input inner-fill"
            placeholder="Write a margin note..."
            onkeydown={(e) => e.key === 'Enter' && submitComment()}
          />
          <button type="button" class="fmt-btn inner-fill" onclick={submitComment}>Add</button>
          <button type="button" class="fmt-btn inner-fill" onclick={() => (showCommentBar = false)}>Cancel</button>
        </div>
      {/if}

      <!-- Optional Footnote Composer -->
      {#if showFootnoteBar}
        <div class="sub-bar hairline-t">
          <span class="sub-lbl">Footnote #{footnotesList.length + 1}:</span>
          <input
            type="text"
            bind:value={footnoteDraftText}
            class="sub-input inner-fill"
            placeholder="Citation or explanatory footnote..."
            onkeydown={(e) => e.key === 'Enter' && submitFootnote()}
          />
          <button type="button" class="fmt-btn inner-fill" onclick={submitFootnote}>Insert</button>
          <button type="button" class="fmt-btn inner-fill" onclick={() => (showFootnoteBar = false)}>Cancel</button>
        </div>
      {/if}

      <!-- Optional Inline Link Input Bar -->
      {#if showLinkBar}
        <div class="sub-bar hairline-t">
          <span class="sub-lbl">Insert Link URL:</span>
          <input
            type="url"
            bind:value={linkUrlInput}
            class="sub-input inner-fill"
            placeholder="https://example.com"
            onkeydown={(e) => e.key === 'Enter' && applyHyperlink()}
          />
          <button type="button" class="fmt-btn inner-fill" onclick={applyHyperlink}>Apply</button>
          <button type="button" class="fmt-btn inner-fill" onclick={() => (showLinkBar = false)}>Cancel</button>
        </div>
      {/if}

      <!-- Optional Find & Replace Bar -->
      {#if showFindBar}
        <div class="sub-bar hairline-t">
          <input
            type="text"
            bind:value={findQuery}
            oninput={recountFindMatches}
            placeholder="Find text..."
            class="sub-input inner-fill"
            onkeydown={(e) => e.key === 'Enter' && findNextMatch()}
          />
          <input
            type="text"
            bind:value={replaceQuery}
            placeholder="Replace with..."
            class="sub-input inner-fill"
          />
          <label class="case-chk">
            <input type="checkbox" bind:checked={findCaseSensitive} onchange={recountFindMatches} />
            Aa
          </label>
          <span class="match-count">{findMatchCount} matches</span>
          <button type="button" class="fmt-btn inner-fill" onclick={findNextMatch}>Find</button>
          <button type="button" class="fmt-btn inner-fill" onclick={replaceFirstMatch}>Replace</button>
          <button type="button" class="fmt-btn inner-fill" onclick={replaceAllMatches}>Replace All</button>
          <button type="button" class="fmt-btn inner-fill" onclick={() => (showFindBar = false)}>×</button>
        </div>
      {/if}

      <!-- Optional Version History Drawer -->
      {#if showVersionsPanel}
        <div class="versions-drawer hairline-t">
          <div class="ver-head">
            <strong>Version History</strong>
            <span class="ver-hint">Snapshots stored locally in SQLite</span>
            <button type="button" class="fmt-btn inner-fill" onclick={() => (showVersionsPanel = false)}>Close</button>
          </div>
          {#if versions.length === 0}
            <p class="ver-empty">No checkpoints saved yet. Click "Save Checkpoint" above to snapshot this draft.</p>
          {:else}
            <div class="ver-list">
              {#each versions as v (v.id)}
                <div class="ver-row inner-fill">
                  <div class="ver-info">
                    <span class="ver-label">{v.label}</span>
                    <span class="ver-meta">{v.word_count} words · {v.created_at}</span>
                  </div>
                  <button type="button" class="pill-btn inner-fill" onclick={() => handleRestoreVersion(v)}>
                    Restore
                  </button>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>

    <!-- Interactive Horizontal Word Indentation Ruler -->
    {#if showRuler}
      <div class="ruler-strip hairline-b no-print">
        <div class="word-ruler" style="width: {Math.round((paperWidthPx * zoom) / 100)}px;">
          <div class="ruler-margin left" style="width: {Math.round((paperMarginPx.left * zoom) / 100)}px;"></div>
          <div class="ruler-ticks">
            {#each rulerInches as inch}
              <span class="ruler-tick">{inch}</span>
            {/each}
            <span
              class="indent-marker first-mk"
              style="left: {Math.min(96, Math.max(0, ((indents.left_in + indents.first_line_in) / usableWidthIn) * 100))}%;"
              title="First-line indent ({indents.first_line_in}&quot;)"
            >▼</span>
            <span
              class="indent-marker left-mk"
              style="left: {Math.min(96, Math.max(0, ((indents.left_in + indents.hanging_in) / usableWidthIn) * 100))}%;"
              title="Left / Hanging indent ({(indents.left_in + indents.hanging_in).toFixed(2)}&quot;)"
            >▲</span>
          </div>
          <div class="ruler-margin right" style="width: {Math.round((paperMarginPx.right * zoom) / 100)}px;"></div>
        </div>
        <div class="indent-controls">
          <label class="cm-lbl" title="First-line paragraph indent (inches)">1st
            <input type="number" step="0.1" min="0" max="2.5" class="cm-in inner-fill" bind:value={indents.first_line_in} oninput={() => { if (indents.first_line_in > 0) indents.hanging_in = 0; scheduleSave(); }} />
          </label>
          <label class="cm-lbl" title="Hanging indent (inches)">Hang
            <input type="number" step="0.1" min="0" max="2.5" class="cm-in inner-fill" bind:value={indents.hanging_in} oninput={() => { if (indents.hanging_in > 0) indents.first_line_in = 0; scheduleSave(); }} />
          </label>
          <label class="cm-lbl" title="Left indent (inches)">Left
            <input type="number" step="0.1" min="0" max="2.5" class="cm-in inner-fill" bind:value={indents.left_in} oninput={scheduleSave} />
          </label>
          <label class="cm-lbl" title="Right indent (inches)">Right
            <input type="number" step="0.1" min="0" max="2.5" class="cm-in inner-fill" bind:value={indents.right_in} oninput={scheduleSave} />
          </label>
          {#if indents.first_line_in > 0 || indents.hanging_in > 0 || indents.left_in > 0 || indents.right_in > 0}
            <button
              type="button"
              class="ind-reset"
              onclick={() => {
                indents = { first_line_in: 0, hanging_in: 0, left_in: 0, right_in: 0 };
                scheduleSave();
              }}
            >Reset</button>
          {/if}
        </div>
      </div>
    {/if}

    <!-- Crisp Paginated Paper Desk Viewport -->
    <div class="paper-scroll" class:desk-dark={paperStyle !== 'dark'}>
      <div
        class="paper-zoom-frame"
        style="width: {Math.round((paperWidthPx * zoom) / 100)}px;"
      >
        <div
          class="paper-sheet"
          class:paper-white={paperStyle === 'print_white'}
          class:paper-sepia={paperStyle === 'sepia'}
          class:paper-dark={paperStyle === 'dark'}
          style="width: {paperWidthPx}px; min-height: {paperMinHeightPx}px; transform: scale({zoom / 100}); transform-origin: top left;"
        >
          {#if headerText.trim()}
            <div class="paper-header-band" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
              <span>{headerText}</span>
              <span>{docTitle}</span>
            </div>
          {/if}

          <div
            bind:this={editorEl}
            class="word-paper"
            style="padding: {paperMarginPx.top}px {paperMarginPx.right}px {paperMarginPx.bottom}px {paperMarginPx.left}px; line-height: {lineSpacing}; {paperIndentStyle}"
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

          <div class="paper-footer-band" style="padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px;">
            <span>{footerText || 'Juno Word Pro · Offline'}</span>
            <span>{pageSize.toUpperCase()} · {orientation}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Toggleable Storyboard Note Progressions Panel -->
    {#if showStoryboard}
      <WordStoryboardPanel
        scenes={storyboardScenes}
        {liveWordCount}
        {wordGoal}
        headingOptions={outlineItems.map((h) => h.text)}
        onChange={(next) => {
          storyboardScenes = next;
          scheduleSave();
        }}
        onJumpAnchor={jumpToStoryboardAnchor}
        onClose={() => (showStoryboard = false)}
      />
    {/if}

    <!-- Word-style Bottom Status Footer -->
    <div class="status-bar hairline-t no-print">
      <div class="status-left">
        <span>{liveWordCount} words</span>
        <span>·</span>
        <span>{liveCharCount} chars</span>
        {#if grammarResult?.readability}
          <span>·</span>
          <span>{grammarResult.readability.grade_label}</span>
          <span>·</span>
          <span>{Math.max(1, Math.round(grammarResult.readability.reading_time_seconds / 60))} min read</span>
        {/if}
        <span>·</span>
        {#if editingGoal}
          <input
            type="number"
            min="0"
            step="100"
            class="goal-inp inner-fill"
            value={wordGoal}
            onchange={(e) => {
              wordGoal = Math.max(0, Number((e.currentTarget as HTMLInputElement).value) || 0);
              editingGoal = false;
              scheduleSave();
            }}
            onblur={() => (editingGoal = false)}
          />
        {:else}
          <button type="button" class="goal-pill" onclick={() => (editingGoal = true)} title="Set word count goal">
            {wordGoal > 0 ? `Goal ${liveWordCount}/${wordGoal} (${Math.min(100, Math.round((liveWordCount / wordGoal) * 100))}%)` : 'Set Goal'}
          </button>
        {/if}
      </div>
      <div class="status-right">
        <span class="status-spec">{pageSize.toUpperCase()} · {margins} · {dialect}</span>
        <div class="zoom-controls">
          <button type="button" class="zoom-btn inner-fill" onclick={() => (zoom = Math.max(75, zoom - 10))}>−</button>
          <span class="zoom-val">{zoom}%</span>
          <button type="button" class="zoom-btn inner-fill" onclick={() => (zoom = Math.min(130, zoom + 10))}>+</button>
        </div>
      </div>
    </div>
  </div>

  <!-- 3. Right Inspector Sidebar (Grammar + Dictionary + Translate + Comments) -->
  {#if !focusMode}
  <aside class="aerogel-rain inspector-rail no-print">
    <div class="insp-tabs four-tabs hairline-b">
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'grammar'}
        onclick={() => (sidebarTab = 'grammar')}
      >
        Grammar ({visibleFindings.length})
      </button>
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'dictionary'}
        onclick={() => (sidebarTab = 'dictionary')}
      >
        Dictionary
      </button>
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'translate'}
        onclick={() => {
          sidebarTab = 'translate';
          void runDocTranslate();
        }}
      >
        Translate
      </button>
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'comments'}
        onclick={() => (sidebarTab = 'comments')}
      >
        Notes ({comments.filter((c) => !c.resolved).length})
      </button>
    </div>

    {#if sidebarTab === 'grammar'}
      <div class="insp-body">
        <ProofreadSidebar
          findings={visibleFindings}
          {dialect}
          register={grammarRegister}
          readability={grammarResult?.readability ?? null}
          elapsedMs={grammarMs}
          ignoredCount={ignoredRules.length}
          activeFindingId={activePopover?.finding.id ?? hoveredSidebarId}
          onAccept={applyFindingFix}
          onDismiss={ignoreFinding}
          onAddDictionary={addFindingToDictionary}
          onRestoreIgnored={clearIgnoredFindings}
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
        />
      </div>
    {:else if sidebarTab === 'dictionary'}
      <div class="insp-body">
        <WordDictionarySidebar externalWord={dictLookupWord} sourceLabel={docTitle || 'Juno Word'} {onNotify} />
      </div>
    {:else if sidebarTab === 'comments'}
      <div class="insp-body">
        <button type="button" class="pill-btn inner-fill" onclick={openCommentComposer}>
          + Add Comment on Selection
        </button>
        {#if comments.length === 0}
          <p class="outline-empty">Select text in the document and click "+ Add Comment" to attach margin notes.</p>
        {:else}
          {#each comments as cm (cm.id)}
            <div class="comment-card inner-fill" class:resolved={cm.resolved}>
              <div class="cm-quote">“{cm.quote}”</div>
              <div class="cm-text">{cm.text}</div>
              <div class="cm-foot">
                <span>{cm.created_at}</span>
                <div class="cm-acts">
                  <button
                    type="button"
                    class="cm-btn"
                    onclick={() => {
                      comments = comments.map((x) => (x.id === cm.id ? { ...x, resolved: !x.resolved } : x));
                      scheduleSave();
                    }}
                  >
                    {cm.resolved ? 'Reopen' : 'Resolve'}
                  </button>
                  <button
                    type="button"
                    class="cm-btn del"
                    onclick={() => {
                      comments = comments.filter((x) => x.id !== cm.id);
                      scheduleSave();
                    }}
                  >
                    ×
                  </button>
                </div>
              </div>
            </div>
          {/each}
        {/if}
      </div>
    {:else}
      <div class="insp-body">
        <div class="tr-controls">
          <select bind:value={trSource} onchange={runDocTranslate} class="rib-sel inner-fill" aria-label="Translate source">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
          <button type="button" class="fmt-btn inner-fill" onclick={swapTrLangs} title="Swap languages">⇄</button>
          <select bind:value={trTarget} onchange={runDocTranslate} class="rib-sel inner-fill" aria-label="Translate target">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
        </div>

        <p class="tr-scope">
          {trSelection ? `Translating selection (${trSelection.length} chars)` : 'Translating full document'} · {trMs} ms · 0 AI
        </p>

        <div class="tr-out inner-fill">
          <div>{trResult?.translated_text || 'Type in the document to translate offline…'}</div>
          {#if trResult?.romaji}
            <div class="tr-rom">Romaji: {trResult.romaji}</div>
          {/if}
        </div>

        <div class="tr-btn-row">
          <button type="button" class="pill-btn inner-fill" onclick={runDocTranslate}>Refresh</button>
          <button
            type="button"
            class="orange-pop-cta rail-cta"
            disabled={!trResult?.translated_text}
            onclick={appendTranslationToDoc}
          >
            Append to Doc
          </button>
        </div>
      </div>
    {/if}
  </aside>
  {/if}
</section>
{/if}
</div>

<!-- Document Templates Modal -->
{#if showTemplatesModal}
  <div class="modal-backdrop no-print" role="presentation" onclick={() => (showTemplatesModal = false)}>
    <div
      class="modal-card aerogel-rain"
      role="dialog"
      tabindex="-1"
      aria-label="Document templates"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && (showTemplatesModal = false)}
    >
      <div class="modal-head hairline-b">
        <div>
          <h3 class="modal-title font-juno-serif">Choose a Template</h3>
          <p class="modal-sub">Pre-formatted A4/Letter layouts ready for offline editing &amp; .docx export</p>
        </div>
        <button type="button" class="fmt-btn inner-fill" onclick={() => (showTemplatesModal = false)}>×</button>
      </div>
      <div class="tpl-grid">
        {#each templates as tpl (tpl.id)}
          <button type="button" class="tpl-card inner-fill" onclick={() => createFromTemplate(tpl)}>
            <span class="tpl-cat">{tpl.category}</span>
            <strong class="tpl-name">{tpl.name}</strong>
            <span class="tpl-desc">{tpl.description}</span>
            <span class="tpl-meta">{tpl.page_size.toUpperCase()} · {tpl.margins} margins</span>
          </button>
        {/each}
      </div>
    </div>
  </div>
{/if}

<!-- Local 3D Gallery Image Picker Modal -->
{#if showGalleryModal}
  <div class="modal-backdrop no-print" role="presentation" onclick={() => (showGalleryModal = false)}>
    <div
      class="modal-card aerogel-rain"
      role="dialog"
      tabindex="-1"
      aria-label="Insert from 3D Gallery"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && (showGalleryModal = false)}
    >
      <div class="modal-head hairline-b">
        <div>
          <h3 class="modal-title font-juno-serif">Insert from 3D Gallery</h3>
          <p class="modal-sub">Pull local artworks from G:\june\juno_v2\gallery\ directly into your document</p>
        </div>
        <button type="button" class="fmt-btn inner-fill" onclick={() => (showGalleryModal = false)}>×</button>
      </div>
      {#if galleryItems.length === 0}
        <p class="modal-empty">No uploaded artworks in your 3D Gallery yet. Upload an image via "Upload Image" or hang pieces in the Gallery view.</p>
      {:else}
        <div class="gal-grid">
          {#each galleryItems as item (item.id)}
            <button type="button" class="gal-card inner-fill" onclick={() => insertGalleryArtwork(item)}>
              <img src={item.url} alt={item.title} class="gal-thumb" />
              <span class="gal-name">{item.title || item.filename}</span>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </div>
{/if}

<!-- Unclipped Fixed-Position Export Menu & Table Grid Picker -->
{#if showExportMenu}
  <div class="pop-backdrop no-print" role="presentation" onclick={() => (showExportMenu = false)}></div>
  <div
    class="dropdown-menu no-print"
    style="left: {exportMenuPos.x}px; top: {exportMenuPos.y}px;"
  >
    <button type="button" class="drop-item" onclick={() => handleExport('docx')}>
      Word Document (.docx)
    </button>
    <button type="button" class="drop-item" onclick={() => handleExport('md')}>
      Markdown (.md)
    </button>
    <button type="button" class="drop-item" onclick={() => handleExport('html')}>
      Standalone Web Page (.html)
    </button>
    <button type="button" class="drop-item" onclick={handlePrintPdf}>
      Print / Save as PDF
    </button>
  </div>
{/if}

{#if showTableGrid}
  <div class="pop-backdrop no-print" role="presentation" onclick={() => (showTableGrid = false)}></div>
  <div
    class="table-grid-pop no-print"
    style="left: {tableGridPos.x}px; top: {tableGridPos.y}px;"
  >
    <div class="tg-title">Insert {tableHoverRow} × {tableHoverCol} Table</div>
    <div class="tg-matrix">
      {#each GRID_ROWS as r}
        <div class="tg-row">
          {#each GRID_COLS as c}
            <button
              type="button"
              class="tg-cell"
              class:lit={r <= tableHoverRow && c <= tableHoverCol}
              aria-label="Insert {r} by {c} table"
              onmousedown={(e) => e.preventDefault()}
              onmouseenter={() => {
                tableHoverRow = r;
                tableHoverCol = c;
              }}
              onclick={() => insertTable(r, c)}
            ></button>
          {/each}
        </div>
      {/each}
    </div>
  </div>
{/if}

<!-- Unclipped Fixed-Position Symbol Picker & Floating Image Resize Toolbar -->
{#if showSymbolsMenu}
  <div class="pop-backdrop no-print" role="presentation" onclick={() => (showSymbolsMenu = false)}></div>
  <div class="symbols-pop no-print" style="left: {symbolsPos.x}px; top: {symbolsPos.y}px;">
    {#each SYMBOLS as sym}
      <button
        type="button"
        class="sym-btn"
        onmousedown={(e) => e.preventDefault()}
        onclick={() => insertSymbol(sym)}
      >
        {sym}
      </button>
    {/each}
  </div>
{/if}

{#if selectedImgToolbar}
  <div
    class="img-float-bar no-print"
    style="left: {selectedImgToolbar.x}px; top: {selectedImgToolbar.y}px;"
  >
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(25)}>25%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(50)}>50%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(75)}>75%</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageWidth(100)}>100%</button>
    <span class="img-tb-sep"></span>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('left')}>L</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('center')}>C</button>
    <button type="button" class="img-tb-btn" onclick={() => updateSelectedImageAlign('right')}>R</button>
    <span class="img-tb-sep"></span>
    <button type="button" class="img-tb-btn del" onclick={deleteSelectedImage}>Delete</button>
  </div>
{/if}

<!-- Floating Juno-Themed Hover & Click "Improve your text" Diff Card -->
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
      onAskAi(
        `Rewrite this ${dialect} sentence cleanly while preserving my meaning:\n\n"${f.sentence_text || f.original}"`
      );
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
    padding: 8px 14px 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-width: 1580px;
    margin: 0 auto;
    overflow: hidden;
  }
  .word-mode-bar {
    border-radius: 14px;
    padding: 6px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-shrink: 0;
  }
  .wm-brand {
    font-size: 13px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .wm-tabs {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .wm-tab {
    padding: 5px 12px;
    border-radius: 10px;
    font-size: 12px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .wm-tab.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .word-studio {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 224px minmax(0, 1fr) 304px;
    gap: 12px;
    width: 100%;
  }
  .word-studio.focus-mode {
    grid-template-columns: minmax(0, 1fr);
    max-width: 1180px;
    margin: 0 auto;
  }
  .ruler-strip {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 5px 16px;
    background: rgba(var(--bg-rgb), 0.2);
  }
  .word-ruler {
    position: relative;
    height: 20px;
    display: flex;
    align-items: center;
    background: rgba(var(--panel-rgb), 0.55);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    border-radius: 4px;
    overflow: hidden;
    font-size: 9px;
    color: var(--muted);
  }
  .ruler-margin {
    height: 100%;
    background: rgba(var(--accent-rgb), 0.14);
    flex-shrink: 0;
  }
  .ruler-ticks {
    position: relative;
    flex: 1;
    display: flex;
    justify-content: space-between;
    padding: 0 6px;
  }
  .ruler-tick {
    opacity: 0.75;
  }
  .ctx-table-bar {
    background: rgba(var(--brand-rgb), 0.14);
  }
  .paper-footnotes {
    padding-top: 10px;
    padding-bottom: 14px;
    font-size: 11.5px;
    opacity: 0.85;
  }
  .fn-rule {
    width: 140px;
    height: 1px;
    background: rgba(128, 128, 128, 0.45);
    margin-bottom: 7px;
  }
  .fn-row {
    margin-bottom: 3px;
  }
  .word-paper :global(ul.doc-checklist) {
    list-style: none;
    padding-left: 4px;
  }
  .word-paper :global(ul.doc-checklist li) {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  .word-paper :global(sup.doc-fn) {
    color: var(--brand, #0b72a8);
    font-weight: 700;
    cursor: help;
    padding: 0 2px;
  }
  .word-paper :global(table.tbl-minimal th),
  .word-paper :global(table.tbl-minimal td) {
    border: none;
    border-bottom: 1px solid rgba(128, 128, 128, 0.25);
  }
  .word-paper :global(table.tbl-striped tbody tr:nth-child(even)) {
    background: rgba(128, 128, 128, 0.09);
  }
  .word-paper :global(table.tbl-executive th) {
    background: #0f172a;
    color: #ffffff;
  }
  .goal-pill {
    font-size: 11px;
    color: var(--accent);
    cursor: pointer;
    padding: 1px 6px;
    border-radius: 999px;
    border: 1px solid rgba(var(--accent-rgb), 0.25);
  }
  .goal-inp {
    width: 72px;
    font-size: 11px;
    padding: 1px 6px;
    border-radius: 6px;
    color: var(--ink);
  }
  .comment-card {
    border-radius: 12px;
    padding: 10px 11px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    font-size: 12px;
  }
  .comment-card.resolved {
    opacity: 0.55;
  }
  .cm-quote {
    font-size: 11px;
    font-style: italic;
    color: var(--accent);
  }
  .cm-text {
    color: var(--ink);
    line-height: 1.45;
  }
  .cm-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 10.5px;
    color: var(--muted);
  }
  .cm-acts {
    display: flex;
    gap: 6px;
  }
  .cm-btn {
    font-size: 11px;
    color: var(--accent);
    cursor: pointer;
  }
  .cm-btn.del {
    color: var(--danger, #f87171);
  }
  .symbols-pop {
    position: fixed;
    z-index: 145;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    border-radius: 14px;
    padding: 8px;
    display: grid;
    grid-template-columns: repeat(6, 32px);
    gap: 4px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.44);
  }
  .sym-btn {
    height: 30px;
    border-radius: 7px;
    font-size: 14px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.32);
    cursor: pointer;
  }
  .sym-btn:hover {
    background: rgba(var(--brand-rgb), 0.35);
  }
  .img-float-bar {
    position: fixed;
    z-index: 145;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    border-radius: 999px;
    padding: 4px 8px;
    display: flex;
    align-items: center;
    gap: 4px;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.42);
  }
  .img-tb-btn {
    font-size: 11px;
    padding: 3px 7px;
    border-radius: 999px;
    color: var(--ink);
    cursor: pointer;
  }
  .img-tb-btn:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .img-tb-btn.del {
    color: var(--danger-soft, #fca5a5);
  }
  .img-tb-sep {
    width: 1px;
    height: 14px;
    background: rgba(var(--accent-rgb), 0.25);
  }
  .doc-rail,
  .editor-shell,
  .inspector-rail {
    border-radius: 20px;
    display: flex;
    flex-direction: column;
    min-height: 0;
    overflow: hidden;
  }
  .rail-head {
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 9px;
  }
  .rail-title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .rail-title {
    margin: 0;
    font-size: 14px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .pro-tag {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.12em;
    padding: 2px 7px;
    border-radius: 999px;
    background: rgba(249, 115, 22, 0.22);
    color: var(--ink);
    border: 1px solid rgba(249, 115, 22, 0.45);
  }
  .rail-actions {
    display: flex;
    gap: 5px;
    flex-wrap: wrap;
  }
  .rail-cta {
    font-size: 11px;
    padding: 5px 10px;
    border-radius: 999px;
    border: none;
    cursor: pointer;
    font-weight: 600;
  }
  .pill-btn {
    font-size: 11px;
    padding: 5px 10px;
    border-radius: 999px;
    cursor: pointer;
    color: var(--ink);
    white-space: nowrap;
  }
  .hidden-file {
    display: none;
  }
  .rail-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .rail-tab {
    background: transparent;
    border: none;
    color: var(--muted);
    padding: 9px 6px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    border-bottom: 2px solid transparent;
  }
  .rail-tab.active {
    color: var(--ink);
    border-bottom-color: var(--accent, #f97316);
  }
  .doc-list,
  .outline-list {
    flex: 1;
    overflow-y: auto;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .doc-item {
    display: flex;
    align-items: center;
    border-radius: 12px;
    padding: 4px 6px;
    gap: 4px;
    border: 1px solid transparent;
  }
  .doc-item.active {
    border-color: var(--accent, #f97316);
  }
  .doc-select {
    flex: 1;
    min-width: 0;
    text-align: left;
    background: transparent;
    border: none;
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 4px;
  }
  .doc-name {
    font-size: 12.5px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .doc-meta {
    font-size: 10.5px;
    color: var(--muted);
  }
  .doc-del {
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
    padding: 2px 6px;
    border-radius: 8px;
  }
  .doc-del:hover {
    color: #ef4444;
  }
  .outline-empty {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.5;
    padding: 8px;
    margin: 0;
  }
  .outline-item {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    text-align: left;
    border-radius: 10px;
    padding: 7px 10px;
    cursor: pointer;
    color: var(--ink);
    font-size: 12px;
  }
  .outline-lvl {
    font-size: 9.5px;
    font-weight: 700;
    color: var(--muted);
    flex-shrink: 0;
  }
  .outline-txt {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Top Editor Header */
  .editor-top {
    padding: 10px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .title-input {
    flex: 1;
    min-width: 120px;
    background: transparent;
    border: none;
    outline: none;
    color: var(--ink);
    font-size: 17px;
    font-weight: 600;
  }
  .top-right-tools {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .save-badge {
    font-size: 11px;
    color: var(--muted);
    margin-right: 2px;
  }
  .export-wrap {
    position: relative;
  }
  .pop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 140;
  }
  .dropdown-menu {
    position: fixed;
    z-index: 145;
    min-width: 210px;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    border-radius: 14px;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.42);
  }
  .drop-item {
    background: transparent;
    border: none;
    color: var(--ink);
    text-align: left;
    padding: 8px 10px;
    font-size: 12px;
    border-radius: 9px;
    cursor: pointer;
  }
  .drop-item:hover {
    background: rgba(255, 255, 255, 0.12);
  }
  .ai-opt-btn {
    border-color: rgba(249, 115, 22, 0.45);
  }

  /* Word Pro Tabbed Ribbon */
  .ribbon-shell {
    display: flex;
    flex-direction: column;
  }
  .ribbon-tabs {
    display: flex;
    gap: 4px;
    padding: 6px 14px 0;
  }
  .rib-tab {
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--muted);
    font-size: 11.5px;
    font-weight: 600;
    padding: 5px 11px 7px;
    cursor: pointer;
  }
  .rib-tab.active {
    color: var(--ink);
    border-bottom-color: var(--accent, #f97316);
  }
  .ribbon-strip {
    padding: 7px 14px 9px;
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .rib-group {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .rib-lbl {
    font-size: 10.5px;
    color: var(--muted);
    margin-left: 2px;
  }
  .rib-sel {
    border-radius: 9px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .size-sel {
    width: 66px;
  }
  .fmt-btn {
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
  }
  .fmt-btn.active-pill {
    border-color: var(--accent, #f97316);
  }
  .ctx-btn {
    border-color: rgba(59, 130, 246, 0.45);
  }
  .danger-btn {
    border-color: rgba(239, 68, 68, 0.45);
    color: var(--danger-soft, #fca5a5);
  }
  .swatch-lbl {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    margin-left: 2px;
  }
  .hi-lbl {
    margin-left: 6px;
  }
  .swatch-dot {
    width: 15px;
    height: 15px;
    border-radius: 50%;
    border: 1.5px solid rgba(255, 255, 255, 0.35);
    cursor: pointer;
    padding: 0;
  }
  .swatch-dot.active {
    outline: 2px solid var(--accent, #f97316);
    outline-offset: 1px;
  }
  .hf-input {
    border-radius: 9px;
    padding: 4px 9px;
    font-size: 11.5px;
    color: var(--ink);
    width: 145px;
  }

  /* Table Grid Picker Popover */
  .table-picker-wrap {
    position: relative;
  }
  .table-grid-pop {
    position: fixed;
    z-index: 145;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    padding: 10px;
    border-radius: 14px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.44);
  }
  .tg-title {
    font-size: 11px;
    font-weight: 600;
    margin-bottom: 7px;
    color: var(--ink);
  }
  .tg-matrix {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .tg-row {
    display: flex;
    gap: 4px;
  }
  .tg-cell {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid rgba(255, 255, 255, 0.25);
    background: rgba(255, 255, 255, 0.06);
    cursor: pointer;
    padding: 0;
  }
  .tg-cell.lit {
    background: rgba(249, 115, 22, 0.65);
    border-color: #f97316;
  }

  /* Sub-bars (Link / Find & Replace / Version History) */
  .sub-bar {
    padding: 7px 14px;
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .sub-lbl {
    font-size: 11.5px;
    color: var(--muted);
  }
  .sub-input {
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 12px;
    color: var(--ink);
    min-width: 150px;
  }
  .case-chk {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 11.5px;
    color: var(--muted);
    cursor: pointer;
  }
  .match-count {
    font-size: 11px;
    color: var(--muted);
    min-width: 68px;
  }
  .versions-drawer {
    padding: 10px 14px;
    max-height: 190px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .ver-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 12px;
  }
  .ver-hint {
    font-size: 11px;
    color: var(--muted);
    margin-right: auto;
  }
  .ver-empty {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .ver-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .ver-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 7px 10px;
    border-radius: 10px;
  }
  .ver-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .ver-label {
    font-size: 12px;
    font-weight: 600;
  }
  .ver-meta {
    font-size: 10.5px;
    color: var(--muted);
  }

  /* Crisp Paginated Paper Canvas */
  .paper-scroll {
    flex: 1;
    overflow: auto;
    padding: 24px 20px 36px;
    display: flex;
    justify-content: center;
    align-items: flex-start;
  }
  .paper-scroll.desk-dark {
    background: rgba(10, 14, 24, 0.28);
  }
  .paper-zoom-frame {
    position: relative;
    flex-shrink: 0;
  }
  .paper-sheet {
    border-radius: 6px;
    display: flex;
    flex-direction: column;
    box-shadow: 0 14px 42px rgba(0, 0, 0, 0.28), 0 1px 3px rgba(0, 0, 0, 0.14);
    transition: background-color 0.2s ease, color 0.2s ease;
  }
  .paper-sheet.paper-white {
    background: #ffffff;
    color: #111827;
  }
  .paper-sheet.paper-sepia {
    background: #fbf6ec;
    color: #292524;
  }
  .paper-sheet.paper-dark {
    background: #111827;
    color: #e8f0fb;
    border: 1px solid rgba(255, 255, 255, 0.14);
  }
  .paper-header-band,
  .paper-footer-band {
    display: flex;
    justify-content: space-between;
    font-size: 10.5px;
    opacity: 0.58;
    padding-top: 14px;
    padding-bottom: 10px;
    user-select: none;
  }
  .paper-header-band {
    border-bottom: 1px solid rgba(128, 128, 128, 0.18);
  }
  .paper-footer-band {
    margin-top: auto;
    border-top: 1px solid rgba(128, 128, 128, 0.18);
  }
  .word-paper {
    flex: 1;
    min-height: 760px;
    outline: none;
    font-size: 15px;
    word-break: break-word;
  }
  .word-paper :global(h1) {
    font-size: 26px;
    margin: 0 0 12px;
    line-height: 1.25;
  }
  .word-paper :global(h2) {
    font-size: 20px;
    margin: 18px 0 9px;
    line-height: 1.3;
  }
  .word-paper :global(h3) {
    font-size: 16px;
    margin: 14px 0 6px;
    line-height: 1.35;
  }
  .word-paper :global(p) {
    margin: 0 0 10px;
  }
  .word-paper :global(ul),
  .word-paper :global(ol) {
    margin: 0 0 12px;
    padding-left: 24px;
  }
  .word-paper :global(blockquote) {
    margin: 12px 0;
    padding: 10px 14px;
    border-left: 4px solid #f97316;
    background: rgba(249, 115, 22, 0.08);
    border-radius: 0 8px 8px 0;
  }
  .word-paper :global(table) {
    width: 100%;
    border-collapse: collapse;
    margin: 14px 0;
    font-size: 13.5px;
  }
  .word-paper :global(th),
  .word-paper :global(td) {
    border: 1px solid rgba(128, 128, 128, 0.35);
    padding: 7px 10px;
    text-align: left;
    min-width: 60px;
  }
  .word-paper :global(th) {
    background: rgba(128, 128, 128, 0.12);
    font-weight: 600;
  }
  .word-paper :global(.doc-figure) {
    margin: 14px 0;
    text-align: center;
  }
  .word-paper :global(.doc-figure img) {
    max-width: 100%;
    max-height: 420px;
    border-radius: 6px;
    object-fit: contain;
  }
  .word-paper :global(.doc-figure figcaption) {
    font-size: 11.5px;
    opacity: 0.7;
    margin-top: 5px;
  }
  .word-paper :global(.doc-page-break) {
    margin: 18px 0;
    border-top: 2px dashed rgba(128, 128, 128, 0.45);
    text-align: center;
    font-size: 10.5px;
    opacity: 0.65;
    padding-top: 4px;
    user-select: none;
    break-after: page;
  }
  .word-paper :global(.doc-toc) {
    margin: 12px 0;
    padding: 12px 16px;
    border: 1px solid rgba(128, 128, 128, 0.25);
    border-radius: 8px;
    background: rgba(128, 128, 128, 0.05);
  }
  .word-paper :global(hr) {
    border: none;
    border-top: 1px solid rgba(128, 128, 128, 0.35);
    margin: 16px 0;
  }

  /* Bottom Status Bar */
  .status-bar {
    padding: 6px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    color: var(--muted);
    gap: 10px;
  }
  .status-left,
  .status-right {
    display: flex;
    align-items: center;
    gap: 7px;
  }
  .status-spec {
    opacity: 0.85;
  }
  .zoom-controls {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .zoom-btn {
    border-radius: 6px;
    width: 22px;
    height: 20px;
    font-size: 12px;
    color: var(--ink);
    cursor: pointer;
    padding: 0;
  }
  .zoom-val {
    min-width: 34px;
    text-align: center;
    font-weight: 600;
    color: var(--ink);
  }

  /* Right Inspector Sidebar */
  .insp-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .insp-tab {
    background: transparent;
    border: none;
    color: var(--muted);
    padding: 12px 8px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    border-bottom: 2px solid transparent;
  }
  .insp-tab.active {
    color: var(--ink);
    border-bottom-color: var(--accent, #f97316);
  }
  .insp-body {
    flex: 1;
    overflow-y: auto;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .tr-controls {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    gap: 6px;
    align-items: center;
  }
  .tr-scope {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
  }
  .tr-out {
    border-radius: 14px;
    padding: 12px;
    min-height: 150px;
    font-size: 13px;
    line-height: 1.55;
    white-space: pre-wrap;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tr-rom {
    font-size: 11.5px;
    color: var(--muted);
    font-style: italic;
  }
  .tr-btn-row {
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }

  /* Templates & Gallery Modals */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 100;
    background: var(--modal-backdrop, rgba(8, 12, 22, 0.65));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-card {
    width: min(720px, 95vw);
    max-height: 82vh;
    border-radius: 22px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.94));
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.5);
  }
  .modal-head {
    padding: 16px 18px;
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }
  .modal-title {
    margin: 0;
    font-size: 18px;
  }
  .modal-sub {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--muted);
  }
  .modal-empty {
    padding: 24px 18px;
    font-size: 13px;
    color: var(--muted);
    margin: 0;
  }
  .tpl-grid {
    padding: 16px 18px;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 12px;
  }
  .tpl-card {
    text-align: left;
    border-radius: 14px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    cursor: pointer;
    color: var(--ink);
    border: 1px solid rgba(255, 255, 255, 0.12);
  }
  .tpl-card:hover {
    border-color: var(--accent, #f97316);
  }
  .tpl-cat {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #f97316;
  }
  .tpl-name {
    font-size: 14px;
  }
  .tpl-desc {
    font-size: 11.5px;
    color: var(--muted);
    line-height: 1.4;
  }
  .tpl-meta {
    margin-top: auto;
    padding-top: 6px;
    font-size: 10.5px;
    color: var(--muted);
  }
  .gal-grid {
    padding: 16px 18px;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    gap: 12px;
  }
  .gal-card {
    border-radius: 14px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    cursor: pointer;
    color: var(--ink);
    border: 1px solid rgba(255, 255, 255, 0.12);
  }
  .gal-card:hover {
    border-color: var(--accent, #f97316);
  }
  .gal-thumb {
    width: 100%;
    height: 104px;
    object-fit: cover;
    border-radius: 8px;
  }
  .gal-name {
    font-size: 11.5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Phase 6: Indentation Ruler, Custom Margins, Page Breaks & 4-Tab Sidebar */
  .cm-lbl {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    font-size: 10.5px;
    color: var(--muted);
  }
  .cm-in {
    width: 48px;
    padding: 2px 5px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    outline: none;
  }
  .indent-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 8px;
    margin-top: 4px;
  }
  .ind-reset {
    font-size: 10.5px;
    color: var(--accent);
    padding: 1px 7px;
    border-radius: 999px;
    border: 1px solid rgba(var(--accent-rgb), 0.28);
  }
  .indent-marker {
    position: absolute;
    font-size: 8px;
    color: var(--accent);
    pointer-events: none;
    transform: translateX(-50%);
  }
  .first-mk {
    top: -1px;
  }
  .left-mk {
    bottom: -1px;
  }
  .word-paper :global(p) {
    padding-left: var(--doc-ind-left, 0px);
    padding-right: var(--doc-ind-right, 0px);
    text-indent: var(--doc-ind-first, 0px);
  }
  .word-paper :global(hr.juno-page-break) {
    border: none;
    border-top: 2px dashed rgba(var(--brand-rgb), 0.55);
    margin: 26px -18px;
    position: relative;
    height: 18px;
    background: rgba(var(--bg-rgb), 0.14);
  }
  .word-paper :global(hr.juno-page-break::after) {
    content: 'Page Break';
    position: absolute;
    left: 50%;
    top: -9px;
    transform: translateX(-50%);
    font-size: 9.5px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 1px 8px;
    border-radius: 999px;
    background: var(--panel);
    color: var(--accent);
    border: 1px solid rgba(var(--accent-rgb), 0.3);
  }
  .insp-tabs.four-tabs {
    grid-template-columns: repeat(4, 1fr);
  }
  .insp-tabs.four-tabs .insp-tab {
    font-size: 10.5px;
    padding: 10px 4px;
  }

  /* Print / Save PDF Styling */
  @media print {
    .word-paper :global(hr.juno-page-break) {
      border: none !important;
      background: transparent !important;
      height: 0 !important;
      margin: 0 !important;
      break-after: page;
      page-break-after: always;
    }
    .word-paper :global(hr.juno-page-break::after) {
      display: none !important;
    }
    .no-print {
      display: none !important;
    }
    .word-studio {
      display: block !important;
      height: auto !important;
      padding: 0 !important;
      max-width: none !important;
    }
    .editor-shell {
      border: none !important;
      background: transparent !important;
      box-shadow: none !important;
      overflow: visible !important;
    }
    .paper-scroll {
      padding: 0 !important;
      overflow: visible !important;
      background: transparent !important;
    }
    .paper-zoom-frame {
      width: 100% !important;
    }
    .paper-sheet {
      width: 100% !important;
      min-height: auto !important;
      transform: none !important;
      box-shadow: none !important;
      border: none !important;
      background: #ffffff !important;
      color: #000000 !important;
    }
  }

  @media (max-width: 1120px) {
    .word-studio {
      grid-template-columns: 1fr;
      height: auto;
    }
    .doc-rail,
    .inspector-rail {
      max-height: 360px;
    }
  }
</style>

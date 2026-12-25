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
  import DocumentCompareModal from './word/DocumentCompareModal.svelte';
  import DocumentInspectorDrawer from './word/DocumentInspectorDrawer.svelte';
  import FindReplaceBar from './word/FindReplaceBar.svelte';
  import HeaderFooterRibbon, { type HfFieldToken, type HfVisualTemplate } from './word/HeaderFooterRibbon.svelte';
  import HfRichSlot from './word/HfRichSlot.svelte';
  import ImageCropModal, { type CropInsets } from './word/ImageCropModal.svelte';
  import MailMergeModal from './word/MailMergeModal.svelte';
  import VersionHistoryDrawer from './word/VersionHistoryDrawer.svelte';
  import WordOutlineView, { type OutlineChapterBlock } from './word/WordOutlineView.svelte';
  import WordRibbon, {
    type SelectedWordImageState,
    type WordImageCropShape,
    type WordImageFilter,
    type WordImageStyle,
    type WordImageWrapMode,
    type WordRibbonTab
  } from './word/WordRibbon.svelte';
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
  import {
    escapeHtml,
    isSafeHref,
    isSafeLocalImgSrc,
    sanitizeCssColor,
    sanitizeDocumentHtml,
    sanitizeHfFontFamily,
    sanitizeHfSlotHtml
  } from '../lib/sanitizeHtml';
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
    createDeck,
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
    type DocPageNumFormat,
    type DocPageSize,
    type DocPaperStyle,
    type DocSectionBreakType,
    type DocSectionConfig,
    type DocStyleDef,
    type DocStyleKey,
    type DocStyleSet,
    type DocTabStop,
    type DocumentComment,
    type DocumentTemplate,
    type DocumentVersion,
    type GalleryItem,
    type GrammarCheckResult,
    type GrammarFinding,
    type LangCode,
    type SlideData,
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
      font_family: '',
      text_color: '',
      bold: false,
      italic: false,
      author: '',
      header_bg_tint: '',
      footer_bg_tint: '',
      header_logo_url: '',
      header_logo_height_px: 32,
      header_logo_align: 'left',
      footer_logo_url: '',
      footer_logo_height_px: 24,
      footer_logo_align: 'left'
    };
  }

  function makeDefaultSection(
    id: string,
    orient: DocOrientation = 'portrait',
    cols: 1 | 2 | 3 = 1,
    hf: DocHeaderFooter = makeDefaultHeaderFooter(),
    breakType: DocSectionBreakType = 'next_page',
    isFirst = false
  ): DocSectionConfig {
    return {
      id,
      break_type: breakType,
      orientation: orient,
      columns: cols,
      page_num_format: hf.page_num_format || 'page_x_of_y',
      page_num_start: isFirst ? (hf.page_num_start ?? 1) : null,
      link_header_prev: true,
      link_footer_prev: true,
      header_footer: { ...hf }
    };
  }

  let headerText = $state('');
  let footerText = $state('');
  let showPageNumbers = $state(true);
  let hfConfig = $state<DocHeaderFooter>(makeDefaultHeaderFooter());
  let docSections = $state<DocSectionConfig[]>([makeDefaultSection('sec_1', 'portrait', 1, makeDefaultHeaderFooter(), 'next_page', true)]);
  let sectionStartPages = $state<number[]>([0]);
  let activeCaretSectionIdx = $state(0);
  let hfEditZone = $state<'header' | 'footer' | null>(null);
  let hfActivePageIdx = $state(0);
  let hfActiveSlot = $state<'left' | 'center' | 'right'>('left');
  let hfLogoInputEl = $state<HTMLInputElement | null>(null);
  let galleryPickTarget = $state<'body' | 'hf_header' | 'hf_footer'>('body');
  let pageHeadingMap = $state<Array<{ h1: string; h2: string }>>([]);
  let hfDragReadout = $state<{ zone: 'header' | 'footer'; inches: number } | null>(null);
  let paperStageEl = $state<HTMLDivElement | null>(null);
  let lineSpacing = $state<DocLineSpacing>('1.5');
  let paraSpaceAfterPx = $state(10);
  let customMargins = $state<DocCustomMargins>({ top_in: 1.0, bottom_in: 1.0, left_in: 1.0, right_in: 1.0 });
  let indents = $state<DocIndents>({ first_line_in: 0.0, hanging_in: 0.0, left_in: 0.0, right_in: 0.0, tab_stops: [] });
  let rulerUnit = $state<'in' | 'cm'>('in');
  let activeParaEl = $state<HTMLElement | null>(null);
  let activeParaIndents = $state<DocIndents | null>(null);
  let activeParaTabStops = $state<DocTabStop[]>([]);
  let docStyleSet = $state<DocStyleSet>({});
  let storyboardGraph = $state<StoryboardGraph>({ scenes: [], edges: [], groups: [], viewport: { x: 0, y: 0, zoom: 1 } });
  let storyboardFocusNodeId = $state<string | null>(null);
  let peekedSbNode = $state<{ node: StoryboardNode; x: number; y: number } | null>(null);
  let headingSbBadges = $state<Array<{ anchorId: string; topPx: number; nodes: StoryboardNode[] }>>([]);
  let wordMentionMenu = $state<{
    query: string;
    x: number;
    y: number;
    activeIdx: number;
    textNode: Text;
    atOffset: number;
    endOffset: number;
  } | null>(null);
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
  let readTheme = $state<'light' | 'sepia' | 'dark'>('sepia');
  let readFontPx = $state(18);
  let readWide = $state(false);
  let readHtmlSnapshot = $state('');
  let outlineViewOpen = $state(false);
  let outlineChapters = $state<OutlineChapterBlock[]>([]);
  let showMailMergeModal = $state(false);
  let showCompareModal = $state(false);
  let activeKeepWithNext = $state(false);
  let activeKeepLines = $state(false);
  let activeWidowControl = $state(false);
  let activeTableRepeatHeader = $state(false);
  let showCoverPageBar = $state(false);
  let coverAuthor = $state('');
  let showDateTimeBar = $state(false);
  let showCrossRefBar = $state(false);
  let figureItems = $state<Array<{ id: string; label: string }>>([]);
  let trackChangesOn = $state(false);
  let markupView = $state<'all' | 'simple' | 'none'>('all');
  let trackedChangeCount = $state(0);
  let selectedTrackedEl = $state<{ el: HTMLElement; kind: 'ins' | 'del'; author: string; ts: string; x: number; y: number } | null>(null);
  let printSections = $state<
    Array<{
      id: string;
      orientation: DocOrientation;
      columns: 1 | 2 | 3;
      breakBefore: boolean;
      headerHtml: { left: string; center: string; right: string };
      footerHtml: { left: string; center: string; right: string };
      hdrCfg: DocHeaderFooter;
      ftrCfg: DocHeaderFooter;
      bodyHtml: string;
    }>
  >([]);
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
  let shapeKind = $state<'rect' | 'rounded' | 'circle' | 'arrow' | 'line' | 'callout'>('rounded');
  let shapeLabel = $state('Process Step');
  let shapeColor = $state('#2E75B6');
  let showSmartArtBar = $state(false);
  let smartArtKind = $state<'process' | 'cycle' | 'hierarchy' | 'list'>('process');
  let smartArtItems = $state('Discover, Design, Build, Launch');
  let showQuickPartsBar = $state(false);
  let quickPartCustomTitle = $state('');
  let quickPartCustomText = $state('');
  interface CustomQuickPart {
    id: string;
    title: string;
    text: string;
  }
  const QUICK_PARTS_KEY = 'juno_word_quick_parts_v1';
  let savedQuickParts = $state<CustomQuickPart[]>(
    (() => {
      if (typeof window === 'undefined') return [];
      try {
        const raw = window.localStorage.getItem(QUICK_PARTS_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        return Array.isArray(parsed) ? parsed.slice(0, 24) : [];
      } catch {
        return [];
      }
    })()
  );
  let showWordArtBar = $state(false);
  let wordArtText = $state('Featured Headline');
  let wordArtPreset = $state<'editorial' | 'gradient' | 'outline' | 'glass'>('editorial');
  let symbolCategory = $state<'greek' | 'math' | 'currency' | 'arrows'>('greek');
  const SYMBOL_GROUPS: Record<'greek' | 'math' | 'currency' | 'arrows', string[]> = {
    greek: ['α', 'β', 'γ', 'δ', 'ε', 'θ', 'λ', 'μ', 'π', 'ρ', 'σ', 'τ', 'φ', 'ω', 'Δ', 'Θ', 'Λ', 'Π', 'Σ', 'Ω'],
    math: ['±', '×', '÷', '≠', '≈', '≤', '≥', '∞', '√', '∑', '∏', '∫', '∂', '∇', '∈', '∉', '⊂', '∪', '∩', '°'],
    currency: ['$', '€', '£', '¥', '₱', '₩', '₹', '¢', '¤', '₿', '©', '®', '™', '§', '¶', '†', '‡', '•', '—', '…'],
    arrows: ['←', '→', '↑', '↓', '↔', '↕', '⇐', '⇒', '⇔', '↗', '↘', '↙', '↖', '↺', '↻', '↵', '⇥', '★', '✦', '✓']
  };
  let showChartBar = $state(false);
  let chartType = $state<'bar' | 'line' | 'pie'>('bar');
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
  let citationStyle = $state<'APA' | 'MLA' | 'Chicago' | 'IEEE'>('APA');
  let citations = $state<CitationEntry[]>([]);
  let showManageSourcesModal = $state(false);
  let activeFootnoteCursor = $state(-1);
  let lastNoteJumpMarker = $state<HTMLElement | null>(null);
  let docViewMode = $state<'print' | 'web' | 'draft'>('print');
  let showGridlines = $state(false);
  let immersiveReaderOpen = $state(false);
  let immersiveLineFocus = $state<'off' | '1' | '3'>('1');
  let immersiveSpacing = $state<'normal' | 'wide' | 'extra'>('wide');
  let immersiveFontPx = $state(20);
  let immersiveTheme = $state<'sepia' | 'light' | 'dark'>('sepia');
  let immersiveBandY = $state(46);
  let immersiveHtmlSnapshot = $state('');
  let splitViewOpen = $state(false);
  let splitHtmlSnapshot = $state('');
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
  type ImageWrapMode = WordImageWrapMode;
  let selectedImgToolbar = $state<{
    figure: HTMLElement;
    img: HTMLImageElement;
    x: number;
    y: number;
    rect: { left: number; top: number; width: number; height: number };
    wrap: ImageWrapMode;
    widthPct: number;
    widthPx: number;
    heightPx: number;
    lockRatio: boolean;
    rotation: number;
    flipH: boolean;
    flipV: boolean;
    brightness: number;
    contrast: number;
    filter: WordImageFilter;
    imgStyle: WordImageStyle;
    cropShape: WordImageCropShape;
    alt: string;
    link: string;
    zIndex: number;
    crop: CropInsets;
  } | null>(null);
  let imgResizeBadge = $state<string | null>(null);
  let showWrapPopover = $state(false);
  let forcePictureTabNonce = $state(0);
  let imgMetaModal = $state<{
    kind: 'alt' | 'link' | 'size';
    altText: string;
    linkUrl: string;
    widthPx: number;
    heightPx: number;
    posX: number;
    posY: number;
  } | null>(null);
  let cropModalOpen = $state(false);

  const selectedImageRibbonState = $derived<SelectedWordImageState | null>(
    selectedImgToolbar
      ? {
          wrap: selectedImgToolbar.wrap,
          widthPx: selectedImgToolbar.widthPx,
          heightPx: selectedImgToolbar.heightPx,
          lockRatio: selectedImgToolbar.lockRatio,
          rotation: selectedImgToolbar.rotation,
          flipH: selectedImgToolbar.flipH,
          flipV: selectedImgToolbar.flipV,
          brightness: selectedImgToolbar.brightness,
          contrast: selectedImgToolbar.contrast,
          filter: selectedImgToolbar.filter,
          imgStyle: selectedImgToolbar.imgStyle,
          cropShape: selectedImgToolbar.cropShape
        }
      : null
  );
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
    const vars: string[] = [
      `--doc-ind-left:${leftPx}px`,
      `--doc-ind-right:${rightPx}px`,
      `--doc-ind-first:${firstPx}px`,
      `--doc-para-gap:${paraSpaceAfterPx}px`
    ];
    const styleKeys: DocStyleKey[] = ['normal', 'h1', 'h2', 'h3', 'quote'];
    for (const k of styleKeys) {
      const def = docStyleSet?.[k];
      if (!def) continue;
      const ff = sanitizeHfFontFamily(def.font_family);
      if (ff) vars.push(`--st-${k}-ff:'${ff}', system-ui, sans-serif`);
      if (def.font_size_pt) vars.push(`--st-${k}-sz:${def.font_size_pt}pt`);
      const col = sanitizeCssColor(def.color, '');
      if (col && col !== 'transparent') vars.push(`--st-${k}-col:${col}`);
      const bcol = sanitizeCssColor(def.border_color, '');
      if (bcol && bcol !== 'transparent') vars.push(`--st-${k}-bcol:${bcol}`);
      if (def.bold !== undefined) vars.push(`--st-${k}-fw:${def.bold ? 700 : 400}`);
      if (def.italic !== undefined) vars.push(`--st-${k}-fs:${def.italic ? 'italic' : 'normal'}`);
      if (def.underline !== undefined) vars.push(`--st-${k}-td:${def.underline ? 'underline' : 'none'}`);
      if (def.line_height) vars.push(`--st-${k}-lh:${def.line_height}`);
      if (def.space_before_px !== undefined) vars.push(`--st-${k}-mt:${def.space_before_px}px`);
      if (def.space_after_px !== undefined) vars.push(`--st-${k}-mb:${def.space_after_px}px`);
    }
    return vars.join('; ') + ';';
  });

  const pageCount = $derived.by(() => {
    const contentPages = Math.max(1, Math.ceil(Math.max(paperMinHeightPx, measuredContentHeight) / paperMinHeightPx));
    const maxSecPage = sectionStartPages.reduce((acc, p) => Math.max(acc, p + 1), 1);
    return Math.max(contentPages, maxSecPage);
  });

  function getPageSectionIdx(pIdx: number): number {
    let secIdx = 0;
    for (let i = 0; i < sectionStartPages.length; i += 1) {
      if (sectionStartPages[i] <= pIdx) secIdx = i;
    }
    return Math.max(0, Math.min(docSections.length - 1, secIdx));
  }

  function getPageDimensions(pIdx: number): { widthPx: number; heightPx: number; orientation: DocOrientation } {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.letter;
    const sec = docSections[getPageSectionIdx(pIdx)];
    const orient: DocOrientation = sec?.orientation ?? orientation;
    return orient === 'landscape'
      ? { widthPx: ph, heightPx: pw, orientation: 'landscape' }
      : { widthPx: pw, heightPx: ph, orientation: 'portrait' };
  }

  const maxPageWidthPx = $derived.by(() => {
    const [pw, ph] = PAGE_PX_MAP[pageSize] ?? PAGE_PX_MAP.letter;
    const hasLand = orientation === 'landscape' || docSections.some((s) => s.orientation === 'landscape');
    return hasLand ? Math.max(pw, ph) : pw;
  });

  const totalSheetsHeightPx = $derived.by(() => {
    let sum = 0;
    for (let i = 0; i < pageCount; i += 1) {
      sum += getPageDimensions(i).heightPx;
      if (i < pageCount - 1) sum += PAGE_GAP_PX;
    }
    return Math.max(paperMinHeightPx, sum);
  });

  const lineNumberList = $derived.by(() => {
    const lhPx = 15 * parseFloat(lineSpacing || '1.5');
    const usableH = Math.max(200, measuredContentHeight - paperMarginPx.top - paperMarginPx.bottom);
    const count = Math.max(12, Math.min(400, Math.ceil(usableH / Math.max(16, lhPx))));
    return Array.from({ length: count }, (_, i) => i + 1);
  });

  const effectiveSpreadWidthPx = $derived(
    viewLayout === 'side_by_side' && pageCount > 1 ? maxPageWidthPx * 2 + 24 : maxPageWidthPx
  );

  const effectiveSpreadHeightPx = $derived(
    viewLayout === 'side_by_side' && pageCount > 1
      ? Math.ceil(pageCount / 2) * paperMinHeightPx + Math.max(0, Math.ceil(pageCount / 2) - 1) * PAGE_GAP_PX
      : totalSheetsHeightPx
  );

  const activeLayoutSection = $derived(docSections[activeCaretSectionIdx] ?? docSections[0]);
  const activeHfSectionIdx = $derived(getPageSectionIdx(hfActivePageIdx));
  const activeHfSection = $derived(docSections[activeHfSectionIdx] ?? docSections[0]);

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

    // Build per-page STYLEREF heading map ({chapter} = active H1, {heading} = active H2 fallback H1)
    const totalPgs = Math.max(1, Math.ceil(Math.max(paperMinHeightPx, measuredContentHeight) / paperMinHeightPx));
    const edRect = editorEl.getBoundingClientRect();
    const scaleFactor = Math.max(0.25, zoom / 100);
    const pagePitchPx = paperMinHeightPx + PAGE_GAP_PX;
    const perPageH1: string[] = new Array(totalPgs).fill('');
    const perPageH2: string[] = new Array(totalPgs).fill('');
    for (const hEl of headings) {
      const txt = (hEl.textContent || '').trim();
      if (!txt) continue;
      const lvl = Number(hEl.tagName.slice(1)) || 1;
      if (lvl !== 1 && lvl !== 2) continue;
      const relTop = Math.max(0, (hEl.getBoundingClientRect().top - edRect.top) / scaleFactor);
      const pgIdx = Math.max(0, Math.min(totalPgs - 1, Math.floor(relTop / pagePitchPx)));
      if (lvl === 1) {
        if (!perPageH1[pgIdx]) perPageH1[pgIdx] = txt;
        else perPageH1[pgIdx] = txt;
      } else if (lvl === 2) {
        perPageH2[pgIdx] = txt;
      }
    }
    const nextMap: Array<{ h1: string; h2: string }> = [];
    let curH1 = '';
    let curH2 = '';
    for (let i = 0; i < totalPgs; i += 1) {
      if (perPageH1[i]) {
        curH1 = perPageH1[i];
        curH2 = perPageH2[i] || '';
      } else if (perPageH2[i]) {
        curH2 = perPageH2[i];
      }
      nextMap.push({ h1: curH1, h2: curH2 || curH1 });
    }
    pageHeadingMap = nextMap;

    // Sync Section Breaks from DOM markers & compute per-section starting page indices
    const breakEls = Array.from(editorEl.querySelectorAll<HTMLElement>('.doc-section-break[data-section-id]'));
    const existingById = new Map<string, DocSectionConfig>(docSections.map((s) => [s.id, s]));
    const sec0 = existingById.get('sec_1') ?? docSections[0] ?? makeDefaultSection('sec_1', orientation, columns, hfConfig, 'next_page', true);
    const syncedSecs: DocSectionConfig[] = [{ ...sec0, id: 'sec_1' }];
    const nextStartPages: number[] = [0];
    let prevStart = 0;

    for (const bEl of breakEls) {
      const sid = (bEl.getAttribute('data-section-id') || '').trim();
      if (!sid) continue;
      const bt: DocSectionBreakType = bEl.getAttribute('data-break-type') === 'continuous' ? 'continuous' : 'next_page';
      const existing = existingById.get(sid);
      const prevSec = syncedSecs[syncedSecs.length - 1];
      syncedSecs.push(
        existing
          ? { ...existing, break_type: bt }
          : makeDefaultSection(sid, prevSec.orientation, prevSec.columns, prevSec.header_footer, bt, false)
      );
      const relTop = Math.max(0, (bEl.getBoundingClientRect().top - edRect.top) / scaleFactor);
      const rawPage = Math.max(0, Math.floor(relTop / pagePitchPx));
      const startPg = bt === 'next_page' ? Math.max(prevStart + 1, rawPage + 1) : Math.max(prevStart, rawPage);
      nextStartPages.push(startPg);
      prevStart = startPg;
    }

    if (
      syncedSecs.length !== docSections.length ||
      syncedSecs.some((s, i) => s.id !== docSections[i]?.id || s.break_type !== docSections[i]?.break_type)
    ) {
      docSections = syncedSecs;
    }
    sectionStartPages = nextStartPages;
    if (activeCaretSectionIdx >= syncedSecs.length) {
      activeCaretSectionIdx = Math.max(0, syncedSecs.length - 1);
    }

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

    trackedChangeCount = editorEl.querySelectorAll('.doc-ins, .doc-del, .tc-ins, .tc-del').length;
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
    if (selectedImgToolbar) refreshSelectedImgOverlay();
  }

  let cachedSanitizedHtml = '';

  function cssEscapeId(raw: string): string {
    if (typeof CSS !== 'undefined' && typeof CSS.escape === 'function') {
      return CSS.escape(raw);
    }
    return raw.replace(/[^A-Za-z0-9_-]/g, '\\$&');
  }

  async function switchWordMode(next: 'document' | 'storyboard' | 'songwriting') {
    if (wordMode === next) return;
    if (wordMode === 'document' && editorEl) {
      cachedSanitizedHtml = sanitizeDocumentHtml(editorEl.innerHTML);
      if (saveTimer) {
        clearTimeout(saveTimer);
        saveTimer = null;
      }
      await persistActiveDocument();
    }
    if (next === 'storyboard') {
      refreshOutlineAndCounts();
    }
    wordMode = next;
    if (next === 'document') {
      await tick();
      if (editorEl && !editorEl.innerHTML.trim() && cachedSanitizedHtml) {
        editorEl.innerHTML = cachedSanitizedHtml;
        refreshOutlineAndCounts();
      }
    }
  }

  function jumpToHeading(id: string, highlight = false) {
    if (!editorEl) return;
    const escId = cssEscapeId(id);
    const target = (editorEl.querySelector(`[data-juno-anchor="${escId}"]`) ||
      editorEl.querySelector(`[data-juno-hid="${escId}"]`)) as HTMLElement | null;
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

  let activeFormats = $state({
    bold: false,
    italic: false,
    underline: false,
    strike: false,
    sub: false,
    sup: false,
    ul: false,
    ol: false
  });

  function queryCmdBool(cmd: string): boolean {
    try {
      return Boolean(document.queryCommandState(cmd));
    } catch {
      return false;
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
    activeFormats = {
      bold: queryCmdBool('bold'),
      italic: queryCmdBool('italic'),
      underline: queryCmdBool('underline'),
      strike: queryCmdBool('strikeThrough'),
      sub: queryCmdBool('subscript'),
      sup: queryCmdBool('superscript'),
      ul: queryCmdBool('insertUnorderedList'),
      ol: queryCmdBool('insertOrderedList')
    };
    savedSelectionRange = sel.getRangeAt(0).cloneRange();
    const el = node.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node.parentElement;
    const tbl = el?.closest('table') as HTMLTableElement | null;
    inTable = Boolean(tbl);
    activeTableRepeatHeader = Boolean(tbl?.getAttribute('data-repeat-header') === 'true' || tbl?.querySelector('thead'));
    const block = el?.closest('h1, h2, h3, blockquote, p, li') as HTMLElement | null;
    blockStyle = block ? block.tagName.toUpperCase() : 'P';
    activeKeepWithNext = block?.getAttribute('data-keep-next') === 'true';
    activeKeepLines = block?.getAttribute('data-keep-lines') === 'true';
    activeWidowControl = block?.getAttribute('data-widow-ctrl') === 'true';

    // Sync Interactive Ruler markers & Tab Stops to the active paragraph
    const para = (el?.closest('p, li, blockquote') as HTMLElement | null) ?? null;
    if (para && editorEl.contains(para)) {
      activeParaEl = para;
      const pInd = readParaIndents(para);
      activeParaIndents = pInd;
      activeParaTabStops = parseParaTabs(para);
    } else {
      activeParaEl = null;
      activeParaIndents = null;
      activeParaTabStops = [...(indents.tab_stops || [])];
    }

    // Determine which document section contains the caret
    const breaks = Array.from(editorEl.querySelectorAll<HTMLElement>('.doc-section-break[data-section-id]'));
    let secIdx = 0;
    for (let i = 0; i < breaks.length; i += 1) {
      const pos = breaks[i].compareDocumentPosition(node);
      if (pos & Node.DOCUMENT_POSITION_FOLLOWING) {
        secIdx = i + 1;
      }
    }
    activeCaretSectionIdx = Math.max(0, Math.min(docSections.length - 1, secIdx));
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

  // Programmatic Word Undo/Redo stack (up to 40 HTML snapshots for table ops: Tab-append, col-resize, sort, repeat-header)
  const MAX_WORD_DOM_UNDO = 40;
  let wordDomUndoStack: string[] = [];
  let wordDomRedoStack: string[] = [];

  function pushWordDomUndo() {
    if (!editorEl) return;
    const snap = editorEl.innerHTML;
    if (wordDomUndoStack.length > 0 && wordDomUndoStack[wordDomUndoStack.length - 1] === snap) return;
    wordDomUndoStack.push(snap);
    if (wordDomUndoStack.length > MAX_WORD_DOM_UNDO) wordDomUndoStack.shift();
    wordDomRedoStack = [];
  }

  function applyWordDomUndo(): boolean {
    if (!editorEl || wordDomUndoStack.length === 0) return false;
    const prev = wordDomUndoStack.pop()!;
    wordDomRedoStack.push(editorEl.innerHTML);
    if (wordDomRedoStack.length > MAX_WORD_DOM_UNDO) wordDomRedoStack.shift();
    editorEl.innerHTML = sanitizeDocumentHtml(prev);
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
    return true;
  }

  function applyWordDomRedo(): boolean {
    if (!editorEl || wordDomRedoStack.length === 0) return false;
    const next = wordDomRedoStack.pop()!;
    wordDomUndoStack.push(editorEl.innerHTML);
    if (wordDomUndoStack.length > MAX_WORD_DOM_UNDO) wordDomUndoStack.shift();
    editorEl.innerHTML = sanitizeDocumentHtml(next);
    refreshOutlineAndCounts();
    updateContextualCaretState();
    scheduleSave();
    return true;
  }

  // Draggable Table Column-Width Resize state
  let tblColResize: {
    table: HTMLTableElement;
    colIdx: number;
    startX: number;
    tableWidthPx: number;
    origWidthsPx: number[];
  } | null = null;
  let hoveringTableColBorder = $state(false);

  function findTableColBorderHit(e: MouseEvent | PointerEvent): { table: HTMLTableElement; colIdx: number } | null {
    if (!editorEl) return null;
    const target = e.target as HTMLElement | null;
    const cell = target?.closest('td, th') as HTMLTableCellElement | null;
    if (!cell || !editorEl.contains(cell)) return null;
    const table = cell.closest('table') as HTMLTableElement | null;
    if (!table || !editorEl.contains(table)) return null;
    const rect = cell.getBoundingClientRect();
    if (rect.width <= 0) return null;
    const distRight = Math.abs(e.clientX - rect.right);
    if (distRight <= 6 && cell.nextElementSibling) {
      return { table, colIdx: cell.cellIndex };
    }
    const distLeft = Math.abs(e.clientX - rect.left);
    if (distLeft <= 6 && cell.cellIndex > 0) {
      return { table, colIdx: cell.cellIndex - 1 };
    }
    return null;
  }

  function handleEditorPointerDown(e: PointerEvent) {
    const hit = findTableColBorderHit(e);
    if (!hit) return;
    const firstRow = hit.table.rows[0];
    if (!firstRow || firstRow.cells.length < 2) return;
    e.preventDefault();
    e.stopPropagation();
    pushWordDomUndo();
    const tableRect = hit.table.getBoundingClientRect();
    const origWidthsPx = Array.from(firstRow.cells).map((c) => Math.max(32, c.getBoundingClientRect().width));
    tblColResize = {
      table: hit.table,
      colIdx: hit.colIdx,
      startX: e.clientX,
      tableWidthPx: Math.max(120, tableRect.width),
      origWidthsPx
    };
    window.addEventListener('pointermove', handleTableColResizeMove);
    window.addEventListener('pointerup', handleTableColResizeUp);
  }

  function handleTableColResizeMove(e: PointerEvent) {
    if (!tblColResize) return;
    const { table, colIdx, startX, tableWidthPx, origWidthsPx } = tblColResize;
    const scale = Math.max(0.25, zoom / 100);
    const dx = (e.clientX - startX) / scale;
    const nextIdx = colIdx + 1;
    if (nextIdx >= origWidthsPx.length) return;
    const minColPx = 36;
    const pairTotal = origWidthsPx[colIdx] + origWidthsPx[nextIdx];
    const nextW1 = Math.max(minColPx, Math.min(pairTotal - minColPx, origWidthsPx[colIdx] + dx));
    const nextW2 = pairTotal - nextW1;

    table.style.tableLayout = 'fixed';
    const pct1 = ((nextW1 / tableWidthPx) * 100).toFixed(2) + '%';
    const pct2 = ((nextW2 / tableWidthPx) * 100).toFixed(2) + '%';
    for (const row of Array.from(table.rows)) {
      if (row.cells[colIdx]) row.cells[colIdx].style.width = pct1;
      if (row.cells[nextIdx]) row.cells[nextIdx].style.width = pct2;
    }
  }

  function handleTableColResizeUp() {
    window.removeEventListener('pointermove', handleTableColResizeMove);
    window.removeEventListener('pointerup', handleTableColResizeUp);
    if (!tblColResize) return;
    tblColResize = null;
    hoveringTableColBorder = false;
    scheduleSave();
  }

  // Persistence
  async function persistActiveDocument() {
    if (activeDocId === null || !editorEl) return;
    saveState = 'saving';
    try {
      const htmlContent = sanitizeDocumentHtml(editorEl.innerHTML);
      cachedSanitizedHtml = htmlContent;
      const { text } = extractEditorSegments(editorEl);
      const mergedHf: DocHeaderFooter = { ...hfConfig, watermark_text: watermarkText };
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
        header_footer: mergedHf,
        watermark_text: watermarkText,
        sections: docSections,
        styles: docStyleSet,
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
    watermarkText = hfConfig.watermark_text || doc.watermark_text || '';
    wordDomUndoStack = [];
    wordDomRedoStack = [];
    docSections =
      Array.isArray(doc.sections) && doc.sections.length > 0
        ? doc.sections.map((s, idx) => ({
            ...makeDefaultSection(s.id || `sec_${idx + 1}`, orientation, columns, hfConfig, s.break_type || 'next_page', idx === 0),
            ...s,
            header_footer: { ...makeDefaultHeaderFooter(), ...(s.header_footer ?? hfConfig) }
          }))
        : [makeDefaultSection('sec_1', orientation, columns, hfConfig, 'next_page', true)];
    sectionStartPages = docSections.map((_, i) => i);
    activeCaretSectionIdx = 0;
    showPageNumbers = hfConfig.show_page_numbers;
    hfEditZone = null;
    hfActivePageIdx = 0;
    lineSpacing = doc.line_spacing || '1.5';
    comments = [...(doc.comments || [])];
    wordGoal = doc.word_goal || 0;
    customMargins = doc.custom_margins ? { ...doc.custom_margins } : { top_in: 1, bottom_in: 1, left_in: 1, right_in: 1 };
    indents = doc.indents
      ? { ...doc.indents, tab_stops: [...(doc.indents.tab_stops || [])] }
      : { first_line_in: 0, hanging_in: 0, left_in: 0, right_in: 0, tab_stops: [] };
    activeParaEl = null;
    activeParaIndents = null;
    activeParaTabStops = [...(indents.tab_stops || [])];
    docStyleSet = doc.styles ? { ...doc.styles } : {};
    selectedImgToolbar = null;
    storyboardGraph = normalizeStoryboardGraph(doc.storyboard);
    activePopover = null;
    saveState = 'saved';

    await tick();
    const safeInitial = sanitizeDocumentHtml(doc.content_html || '<p><br></p>');
    cachedSanitizedHtml = safeInitial;
    if (editorEl) {
      editorEl.innerHTML = safeInitial;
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

  // Hover-to-Improve Diff Card + Table Column Border Resize Cursor
  function handleEditorMouseMove(e: MouseEvent) {
    if (!editorEl) return;
    hoveringTableColBorder = Boolean(tblColResize || findTableColBorderHit(e));
    if (visibleFindings.length === 0) return;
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
    if (cmd === 'undo' && applyWordDomUndo()) return;
    if (cmd === 'redo' && applyWordDomRedo()) return;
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
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    const span = document.createElement('span');
    span.style.fontSize = pt;
    if (sel.isCollapsed) {
      const zwsp = document.createTextNode('\u200B');
      span.appendChild(zwsp);
      range.insertNode(span);
      const nextRange = document.createRange();
      nextRange.setStart(zwsp, 1);
      nextRange.collapse(true);
      sel.removeAllRanges();
      sel.addRange(nextRange);
      editorEl?.focus();
      scheduleSave();
      return;
    }
    try {
      span.appendChild(range.extractContents());
      range.insertNode(span);
    } catch {
      // ignore cross-block split
    }
    scheduleSave();
  }

  function applyStylePreset(preset: 'normal' | 'no_spacing' | 'h1' | 'h2' | 'h3' | 'title' | 'quote') {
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
    } else if (preset === 'h3') {
      document.execCommand('formatBlock', false, 'H3');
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

  // ------------------------------------------------------------------
  // Phase 4: Interactive Ruler Paragraph Sync & Tab Stops
  // ------------------------------------------------------------------
  function readParaIndents(para: HTMLElement): DocIndents {
    const numAttr = (name: string, fallback: number): number => {
      const raw = para.getAttribute(name);
      if (raw === null || raw === '') return fallback;
      const v = Number(raw);
      return Number.isFinite(v) ? Math.round(Math.max(0, Math.min(3.5, v)) * 100) / 100 : fallback;
    };
    return {
      left_in: numAttr('data-p-left', indents.left_in),
      first_line_in: numAttr('data-p-first', indents.first_line_in),
      hanging_in: numAttr('data-p-hang', indents.hanging_in),
      right_in: numAttr('data-p-right', indents.right_in),
      tab_stops: parseParaTabs(para)
    };
  }

  function parseParaTabs(para: HTMLElement): DocTabStop[] {
    const raw = (para.getAttribute('data-p-tabs') || '').trim().toLowerCase();
    if (!raw) return [...(indents.tab_stops || [])];
    const out: DocTabStop[] = [];
    for (const tok of raw.split(',')) {
      const [ps, al] = tok.split(':');
      const v = Number(ps);
      if (Number.isFinite(v) && v >= 0.1 && (al === 'left' || al === 'center' || al === 'right')) {
        out.push({ pos_in: Math.round(v * 100) / 100, align: al });
      }
    }
    return out.sort((a, b) => a.pos_in - b.pos_in);
  }

  function serializeParaTabs(tabs: DocTabStop[]): string {
    return [...tabs]
      .sort((a, b) => a.pos_in - b.pos_in)
      .slice(0, 16)
      .map((t) => `${Math.round(t.pos_in * 100) / 100}:${t.align}`)
      .join(',');
  }

  function applyRulerIndents(next: DocIndents) {
    if (activeParaEl && editorEl?.contains(activeParaEl)) {
      const leftPx = Math.round((next.left_in + next.hanging_in) * SCREEN_DPI);
      const rightPx = Math.round(next.right_in * SCREEN_DPI);
      const firstPx =
        next.hanging_in > 0
          ? -Math.round(next.hanging_in * SCREEN_DPI)
          : Math.round(next.first_line_in * SCREEN_DPI);
      activeParaEl.setAttribute('data-p-left', String(next.left_in));
      activeParaEl.setAttribute('data-p-first', String(next.first_line_in));
      activeParaEl.setAttribute('data-p-hang', String(next.hanging_in));
      activeParaEl.setAttribute('data-p-right', String(next.right_in));
      activeParaEl.style.paddingLeft = `${leftPx}px`;
      activeParaEl.style.paddingRight = `${rightPx}px`;
      activeParaEl.style.textIndent = `${firstPx}px`;
      activeParaIndents = { ...next };
    } else {
      indents = { ...indents, ...next };
    }
    scheduleSave();
  }

  function applyRulerTabStops(nextTabs: DocTabStop[]) {
    const sorted = [...nextTabs].sort((a, b) => a.pos_in - b.pos_in).slice(0, 16);
    activeParaTabStops = sorted;
    indents = { ...indents, tab_stops: sorted };
    if (activeParaEl && editorEl?.contains(activeParaEl)) {
      const ser = serializeParaTabs(sorted);
      if (ser) activeParaEl.setAttribute('data-p-tabs', ser);
      else activeParaEl.removeAttribute('data-p-tabs');
    }
    scheduleSave();
  }

  // ------------------------------------------------------------------
  // Phase 4: Live Style Sets ("Update Style to Match Selection")
  // ------------------------------------------------------------------
  const STYLE_KEY_META: Record<DocStyleKey, { label: string; selector: string }> = {
    normal: { label: 'Normal', selector: 'p' },
    h1: { label: 'Heading 1', selector: 'h1' },
    h2: { label: 'Heading 2', selector: 'h2' },
    h3: { label: 'Heading 3', selector: 'h3' },
    quote: { label: 'Quote', selector: 'blockquote' }
  };

  function rgbCssToHex(cssColor: string): string {
    const clean = sanitizeCssColor(cssColor, '');
    if (!clean || clean === 'transparent') return '';
    if (clean.startsWith('#')) return clean;
    const m = clean.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i);
    if (!m) return '';
    const hex = [Number(m[1]), Number(m[2]), Number(m[3])]
      .map((n) => Math.max(0, Math.min(255, n)).toString(16).padStart(2, '0'))
      .join('');
    return `#${hex}`;
  }

  function updateStyleToMatchSelection(key: DocStyleKey) {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    let sampleEl: HTMLElement | null = null;
    if (sel && sel.rangeCount > 0 && editorEl.contains(sel.anchorNode)) {
      const n = sel.anchorNode;
      sampleEl = n?.nodeType === Node.ELEMENT_NODE ? (n as HTMLElement) : n?.parentElement ?? null;
    }
    if (!sampleEl) {
      sampleEl = editorEl.querySelector<HTMLElement>(STYLE_KEY_META[key].selector);
    }
    if (!sampleEl) {
      onNotify(`Select text in the document first to update ${STYLE_KEY_META[key].label}.`);
      return;
    }
    const cs = getComputedStyle(sampleEl);
    const blockEl = sampleEl.closest('p, h1, h2, h3, blockquote') as HTMLElement | null;
    const bcs = blockEl ? getComputedStyle(blockEl) : cs;

    const primaryFf = sanitizeHfFontFamily((cs.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim());
    const pxSize = parseFloat(cs.fontSize) || 16;
    const ptSize = Math.round(Math.max(7, Math.min(72, pxSize * 0.75)) * 10) / 10;
    const hexCol = rgbCssToHex(cs.color);
    const bold = Number(cs.fontWeight) >= 600 || cs.fontWeight === 'bold';
    const italic = cs.fontStyle === 'italic';
    const underline = (cs.textDecorationLine || '').includes('underline');
    const lhPx = parseFloat(bcs.lineHeight);
    const lhRatio = Number.isFinite(lhPx) && pxSize > 0 ? Math.round(Math.max(1.0, Math.min(3.0, lhPx / pxSize)) * 100) / 100 : undefined;
    const mtPx = Math.max(0, Math.min(64, Math.round(parseFloat(bcs.marginTop) || 0)));
    const mbPx = Math.max(0, Math.min(64, Math.round(parseFloat(bcs.marginBottom) || 0)));

    const nextDef: DocStyleDef = {
      ...(primaryFf ? { font_family: primaryFf } : {}),
      font_size_pt: ptSize,
      ...(hexCol ? { color: hexCol } : {}),
      bold,
      italic,
      underline,
      ...(lhRatio ? { line_height: lhRatio } : {}),
      space_before_px: mtPx,
      space_after_px: mbPx
    };

    docStyleSet = { ...docStyleSet, [key]: nextDef };

    // Propagate cleanly across every matching block by clearing overriding inline styles on matching blocks/spans
    const matchingBlocks = Array.from(editorEl.querySelectorAll<HTMLElement>(STYLE_KEY_META[key].selector)).filter(
      (b) => !b.classList.contains('juno-toc-item') && !b.classList.contains('juno-lof-item') && !b.classList.contains('doc-caption')
    );
    for (const blk of matchingBlocks) {
      blk.style.removeProperty('font-family');
      blk.style.removeProperty('font-size');
      blk.style.removeProperty('color');
      blk.style.removeProperty('font-weight');
      blk.style.removeProperty('font-style');
      blk.style.removeProperty('line-height');
      blk.querySelectorAll<HTMLElement>('span, font').forEach((sp) => {
        if (sp.classList.contains('tc-ins') || sp.classList.contains('doc-tab') || sp.classList.contains('eq-formula')) return;
        sp.style.removeProperty('font-family');
        sp.style.removeProperty('font-size');
        sp.style.removeProperty('color');
        if (sp.tagName === 'FONT') {
          sp.removeAttribute('color');
          sp.removeAttribute('face');
        }
      });
    }

    refreshOutlineAndCounts();
    scheduleSave();
    onNotify(`Updated "${STYLE_KEY_META[key].label}" to match selection (${matchingBlocks.length} blocks synced).`);
  }

  function resetStyleKey(key: DocStyleKey) {
    const next = { ...docStyleSet };
    delete next[key];
    docStyleSet = next;
    scheduleSave();
    onNotify(`Reset "${STYLE_KEY_META[key].label}" style to default.`);
  }

  function openStyleChipContextMenu(key: DocStyleKey, e: MouseEvent) {
    const meta = STYLE_KEY_META[key];
    const items: ContextMenuItem[] = [
      { type: 'header', label: `Style · ${meta.label}` },
      {
        icon: '✦',
        label: `Update ${meta.label} to Match Selection`,
        accent: true,
        action: () => updateStyleToMatchSelection(key)
      },
      {
        icon: 'Aa',
        label: `Apply ${meta.label}`,
        action: () => applyStylePreset(key)
      }
    ];
    if (docStyleSet?.[key]) {
      items.push({ type: 'divider' });
      items.push({
        icon: '↺',
        label: `Reset ${meta.label} to Default`,
        action: () => resetStyleKey(key)
      });
    }
    if (Object.keys(docStyleSet || {}).length > 0) {
      items.push({
        icon: '⌫',
        label: 'Reset All Custom Styles',
        action: () => {
          docStyleSet = {};
          scheduleSave();
          onNotify('Reset all styles to default.');
        }
      });
    }
    ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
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

  // ------------------------------------------------------------------
  // Phase 7: Pagination Toggles, Table Power Features, Outline View & Compare
  // ------------------------------------------------------------------
  function toggleParaPagination(attr: 'data-keep-next' | 'data-keep-lines' | 'data-widow-ctrl') {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    const n = sel?.anchorNode;
    const el = n?.nodeType === Node.ELEMENT_NODE ? (n as HTMLElement) : n?.parentElement;
    const block = el?.closest('p, h1, h2, h3, li, blockquote') as HTMLElement | null;
    if (!block || !editorEl.contains(block)) {
      onNotify('Place your cursor inside a paragraph or heading first.');
      return;
    }
    const nextOn = block.getAttribute(attr) !== 'true';
    if (nextOn) block.setAttribute(attr, 'true');
    else block.removeAttribute(attr);
    updateContextualCaretState();
    scheduleSave();
  }

  function toggleTableRepeatHeader(targetTable?: HTMLTableElement | null) {
    const tbl = targetTable ?? (getActiveTableCell()?.closest('table') as HTMLTableElement | null);
    if (!tbl || !editorEl?.contains(tbl)) {
      onNotify('Place cursor inside a table first.');
      return;
    }
    pushWordDomUndo();
    const nextOn = tbl.getAttribute('data-repeat-header') !== 'true';
    if (nextOn) {
      tbl.setAttribute('data-repeat-header', 'true');
      // Promote first row into <thead> so CSS `thead { display: table-header-group; }` repeats across print/PDF pages
      const firstRow = tbl.rows[0];
      if (firstRow && !tbl.tHead) {
        const thead = document.createElement('thead');
        thead.appendChild(firstRow);
        tbl.insertBefore(thead, tbl.firstChild);
      }
      onNotify('Repeat Header Row ON (repeats across page breaks & .docx).');
    } else {
      tbl.removeAttribute('data-repeat-header');
      onNotify('Repeat Header Row OFF.');
    }
    activeTableRepeatHeader = nextOn;
    scheduleSave();
  }

  function parseTableNumeric(raw: string): number {
    const cleaned = (raw || '').replace(/[^0-9.\-]/g, '');
    const n = parseFloat(cleaned);
    return Number.isFinite(n) ? n : NaN;
  }

  function sortActiveTableColumn(
    mode: 'az' | 'za' | 'num_asc' | 'num_desc',
    targetCell?: HTMLTableCellElement | null
  ) {
    const cell = targetCell ?? getActiveTableCell();
    const tbl = cell?.closest('table') as HTMLTableElement | null;
    if (!cell || !tbl || !editorEl?.contains(tbl)) {
      onNotify('Place cursor inside a table column to sort.');
      return;
    }
    const colIdx = cell.cellIndex;
    const allRows = Array.from(tbl.rows);
    if (allRows.length < 3) {
      onNotify('Add at least 2 data rows to sort.');
      return;
    }
    pushWordDomUndo();
    const hasHeader = Boolean(tbl.tHead) || Array.from(allRows[0].cells).every((c) => c.tagName === 'TH');
    const bodyRows = hasHeader ? allRows.slice(1) : allRows;
    const formulaRows = bodyRows.filter((r) => Array.from(r.cells).some((c) => c.hasAttribute('data-formula')));
    const sortableRows = bodyRows.filter((r) => !formulaRows.includes(r));

    sortableRows.sort((ra, rb) => {
      const ta = (ra.cells[colIdx]?.textContent || '').trim();
      const tb = (rb.cells[colIdx]?.textContent || '').trim();
      if (mode === 'num_asc' || mode === 'num_desc') {
        const na = parseTableNumeric(ta);
        const nb = parseTableNumeric(tb);
        const va = Number.isFinite(na) ? na : -Infinity;
        const vb = Number.isFinite(nb) ? nb : -Infinity;
        return mode === 'num_asc' ? va - vb : vb - va;
      }
      return mode === 'az' ? ta.localeCompare(tb, undefined, { numeric: true }) : tb.localeCompare(ta, undefined, { numeric: true });
    });

    const container = (tbl.tBodies[0] ?? tbl) as HTMLElement;
    for (const r of [...sortableRows, ...formulaRows]) {
      container.appendChild(r);
    }
    recalculateTableFormulas(tbl);
    scheduleSave();
    onNotify(`Sorted column ${colIdx + 1} (${mode.toUpperCase()}).`);
  }

  function evaluateTableFormula(tbl: HTMLTableElement, cell: HTMLTableCellElement, expr: string): string {
    const tr = cell.closest('tr') as HTMLTableRowElement | null;
    if (!tr) return '0';
    const rowIdx = tr.rowIndex;
    const colIdx = cell.cellIndex;
    const upper = expr.trim().toUpperCase();
    const nums: number[] = [];

    if (upper.endsWith('(ABOVE)')) {
      for (let r = rowIdx - 1; r >= 0; r -= 1) {
        const c = tbl.rows[r]?.cells[colIdx];
        if (!c || c.tagName === 'TH' || c.hasAttribute('data-formula')) continue;
        const n = parseTableNumeric(c.textContent || '');
        if (Number.isFinite(n)) nums.push(n);
      }
    } else if (upper.endsWith('(LEFT)')) {
      for (let cIdx = colIdx - 1; cIdx >= 0; cIdx -= 1) {
        const c = tr.cells[cIdx];
        if (!c || c.tagName === 'TH' || c.hasAttribute('data-formula')) continue;
        const n = parseTableNumeric(c.textContent || '');
        if (Number.isFinite(n)) nums.push(n);
      }
    }

    let result = 0;
    if (upper.startsWith('=COUNT')) {
      result = nums.length;
    } else if (upper.startsWith('=AVG')) {
      result = nums.length > 0 ? nums.reduce((a, b) => a + b, 0) / nums.length : 0;
    } else {
      result = nums.reduce((a, b) => a + b, 0);
    }
    return Number.isInteger(result) ? String(result) : result.toFixed(2).replace(/\.?0+$/, '');
  }

  function insertTableFormula(
    expr: '=SUM(ABOVE)' | '=AVG(ABOVE)' | '=COUNT(ABOVE)' | '=SUM(LEFT)',
    targetCell?: HTMLTableCellElement | null
  ) {
    const cell = targetCell ?? getActiveTableCell();
    const tbl = cell?.closest('table') as HTMLTableElement | null;
    if (!cell || !tbl || !editorEl?.contains(tbl)) {
      onNotify('Place cursor inside a table cell to insert a formula.');
      return;
    }
    cell.setAttribute('data-formula', expr);
    cell.textContent = evaluateTableFormula(tbl, cell, expr);
    scheduleSave();
    onNotify(`Computed ${expr} = ${cell.textContent}.`);
  }

  function recalculateTableFormulas(targetTable?: HTMLTableElement | null) {
    const tbl = targetTable ?? (getActiveTableCell()?.closest('table') as HTMLTableElement | null);
    const tables = tbl ? [tbl] : editorEl ? Array.from(editorEl.querySelectorAll('table')) : [];
    let updated = 0;
    for (const t of tables) {
      const fCells = Array.from(t.querySelectorAll<HTMLTableCellElement>('td[data-formula], th[data-formula]'));
      for (const fc of fCells) {
        const expr = fc.getAttribute('data-formula') || '';
        if (!expr) continue;
        fc.textContent = evaluateTableFormula(t, fc, expr);
        updated += 1;
      }
    }
    if (updated > 0) {
      scheduleSave();
      onNotify(`Recalculated ${updated} formula cell${updated === 1 ? '' : 's'}.`);
    } else if (!targetTable) {
      onNotify('No formula cells found in table.');
    }
  }

  function buildOutlineChapters(): OutlineChapterBlock[] {
    if (!editorEl) return [];
    const blocks: OutlineChapterBlock[] = [];
    let current: OutlineChapterBlock | null = null;

    const finalize = () => {
      if (!current) return;
      const plain = [current.headingText, ...current.bodyHtmlList.map((h) => h.replace(/<[^>]+>/g, ' '))].join(' ').trim();
      current.wordCount = plain ? plain.split(/\s+/).filter(Boolean).length : 0;
      blocks.push(current);
    };

    for (const child of Array.from(editorEl.children) as HTMLElement[]) {
      const tag = child.tagName.toUpperCase();
      if (tag === 'H1' || tag === 'H2' || tag === 'H3') {
        finalize();
        const lvl = Number(tag.slice(1)) || 1;
        current = {
          id: child.getAttribute('data-juno-anchor') || `ol_${blocks.length}_${Math.random().toString(36).slice(2, 6)}`,
          level: lvl,
          headingText: (child.textContent || '').trim(),
          headingHtml: child.outerHTML,
          bodyHtmlList: [],
          wordCount: 0,
          collapsed: false
        };
      } else {
        if (!current) {
          current = {
            id: `ol_intro_${Math.random().toString(36).slice(2, 6)}`,
            level: 0,
            headingText: '',
            headingHtml: '',
            bodyHtmlList: [],
            wordCount: 0,
            collapsed: false
          };
        }
        current.bodyHtmlList.push(child.outerHTML);
      }
    }
    finalize();
    return blocks;
  }

  function toggleOutlineView() {
    if (!outlineViewOpen) {
      outlineChapters = buildOutlineChapters();
    }
    outlineViewOpen = !outlineViewOpen;
  }

  function commitOutlineReorder(nextBlocks: OutlineChapterBlock[]) {
    outlineChapters = nextBlocks;
    if (!editorEl) return;
    const rebuilt = nextBlocks
      .map((b) => [b.headingHtml, ...b.bodyHtmlList].filter(Boolean).join('\n'))
      .join('\n');
    editorEl.innerHTML = sanitizeDocumentHtml(rebuilt || '<p><br></p>');
    refreshOutlineAndCounts();
    scheduleSave();
    onNotify('Reordered chapters in document.');
  }

  function changeOutlineHeadingLevel(id: string, delta: -1 | 1) {
    const next = outlineChapters.map((b) => {
      if (b.id !== id || b.level === 0) return b;
      const nextLvl = Math.max(1, Math.min(3, b.level + delta));
      const tmp = document.createElement('div');
      tmp.innerHTML = b.headingHtml;
      const oldH = tmp.firstElementChild as HTMLElement | null;
      if (!oldH) return b;
      const newH = document.createElement(`h${nextLvl}`);
      for (const attr of Array.from(oldH.attributes)) {
        newH.setAttribute(attr.name, attr.value);
      }
      newH.innerHTML = oldH.innerHTML;
      return { ...b, level: nextLvl, headingHtml: newH.outerHTML };
    });
    commitOutlineReorder(next);
  }

  async function handleCreateRedlinedCompareCopy(title: string, redlinedHtml: string) {
    try {
      const res = await createDocument({
        title,
        content_html: redlinedHtml,
        dialect,
        page_size: pageSize,
        margins,
        orientation,
        paper_style: paperStyle,
        line_spacing: lineSpacing
      });
      documents = [res.document, ...documents];
      markupView = 'all';
      await selectDocument(res.document);
      onNotify(`Created redlined compare copy "${res.document.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create compare document.');
    }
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

  // ------------------------------------------------------------------
  // Phase 4: Auto-Numbered Figure / Table Captions & List of Figures / Tables
  // ------------------------------------------------------------------
  function renumberCaptionsAndCollect(): {
    figures: Array<{ id: string; num: number; label: string }>;
    tables: Array<{ id: string; num: number; label: string }>;
  } {
    const figures: Array<{ id: string; num: number; label: string }> = [];
    const tables: Array<{ id: string; num: number; label: string }> = [];
    if (!editorEl) return { figures, tables };

    const capNodes = Array.from(
      editorEl.querySelectorAll<HTMLElement>('figcaption, p.doc-caption[data-caption-kind]')
    );
    let figNum = 0;
    let tblNum = 0;
    for (const cap of capNodes) {
      const kind: 'figure' | 'table' =
        cap.getAttribute('data-caption-kind') === 'table' || cap.tagName !== 'FIGCAPTION'
          ? 'table'
          : 'figure';
      const num = kind === 'figure' ? ++figNum : ++tblNum;
      const prefixWord = kind === 'figure' ? 'Figure' : 'Table';
      let cid = (cap.getAttribute('data-caption-id') || '').trim();
      if (!cid || !/^[A-Za-z0-9_-]{2,48}$/.test(cid)) {
        cid = `cap_${kind === 'figure' ? 'f' : 't'}_${num}_${Math.random().toString(36).slice(2, 6)}`;
      }
      cap.setAttribute('data-caption-kind', kind);
      cap.setAttribute('data-caption-id', cid);
      cap.setAttribute('data-caption-num', String(num));

      const rawText = (cap.textContent || '').trim();
      const body = rawText.replace(/^(?:Figure|Table)\s+\d+\s*[:.—-]?\s*/i, '').trim() || `${prefixWord} description`;
      cap.innerHTML = `<strong>${prefixWord} ${num}:</strong> ${escapeHtml(body)}`;
      const fullLabel = `${prefixWord} ${num}: ${body}`;
      if (kind === 'figure') figures.push({ id: cid, num, label: fullLabel });
      else tables.push({ id: cid, num, label: fullLabel });
    }
    return { figures, tables };
  }

  function addCaptionToImage(img: HTMLImageElement) {
    const existingFig = img.closest('figure');
    let fig: HTMLElement;
    if (existingFig) {
      fig = existingFig as HTMLElement;
    } else {
      fig = document.createElement('figure');
      fig.setAttribute('data-wrap', 'top_bottom');
      fig.setAttribute('data-align', 'center');
      fig.style.textAlign = 'center';
      img.parentNode?.insertBefore(fig, img);
      fig.appendChild(img);
    }
    let cap = fig.querySelector('figcaption') as HTMLElement | null;
    if (!cap) {
      cap = document.createElement('figcaption');
      cap.setAttribute('data-caption-kind', 'figure');
      cap.textContent = img.alt?.trim() || 'Caption description';
      fig.appendChild(cap);
    } else {
      cap.setAttribute('data-caption-kind', 'figure');
    }
    renumberCaptionsAndCollect();
    const sel = window.getSelection();
    if (sel) {
      const range = document.createRange();
      range.selectNodeContents(cap);
      range.collapse(false);
      sel.removeAllRanges();
      sel.addRange(range);
    }
    selectedImgToolbar = null;
    editorEl?.focus();
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function addCaptionToTable(tbl: HTMLTableElement) {
    if (!editorEl || !editorEl.contains(tbl)) return;
    const prev = tbl.previousElementSibling as HTMLElement | null;
    let cap: HTMLElement;
    if (prev && prev.classList.contains('doc-caption') && prev.getAttribute('data-caption-kind') === 'table') {
      cap = prev;
    } else {
      cap = document.createElement('p');
      cap.className = 'doc-caption';
      cap.setAttribute('data-caption-kind', 'table');
      cap.textContent = 'Table summary';
      tbl.parentNode?.insertBefore(cap, tbl);
    }
    renumberCaptionsAndCollect();
    const sel = window.getSelection();
    if (sel) {
      const range = document.createRange();
      range.selectNodeContents(cap);
      range.collapse(false);
      sel.removeAllRanges();
      sel.addRange(range);
    }
    editorEl.focus();
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function insertAutoCaptionForContext() {
    if (selectedImgToolbar?.img && editorEl?.contains(selectedImgToolbar.img)) {
      addCaptionToImage(selectedImgToolbar.img);
      return;
    }
    restoreSavedSelection();
    const sel = window.getSelection();
    const n = sel?.anchorNode;
    const el = n?.nodeType === Node.ELEMENT_NODE ? (n as HTMLElement) : n?.parentElement;
    const tbl = el?.closest('table') as HTMLTableElement | null;
    if (tbl && editorEl?.contains(tbl)) {
      addCaptionToTable(tbl);
      return;
    }
    const figImg = el?.closest('figure')?.querySelector('img') as HTMLImageElement | null;
    if (figImg && editorEl?.contains(figImg)) {
      addCaptionToImage(figImg);
      return;
    }
    insertHtmlAtCaret(`<p class="doc-caption" data-caption-kind="figure"><strong>Figure 1:</strong> Caption description</p><p><br></p>`);
    renumberCaptionsAndCollect();
    scheduleSave();
  }

  function buildLofBodyHtml(
    figures: Array<{ id: string; num: number; label: string }>,
    tables: Array<{ id: string; num: number; label: string }>
  ): string {
    const rows: string[] = [];
    if (figures.length > 0) {
      rows.push(`<p class="juno-lof-sub"><strong>Figures</strong></p>`);
      for (const f of figures) {
        rows.push(
          `<p class="juno-lof-item"><a class="juno-lof-link" href="#cap-${escapeHtml(f.id)}">${escapeHtml(f.label)}</a></p>`
        );
      }
    }
    if (tables.length > 0) {
      rows.push(`<p class="juno-lof-sub"><strong>Tables</strong></p>`);
      for (const t of tables) {
        rows.push(
          `<p class="juno-lof-item"><a class="juno-lof-link" href="#cap-${escapeHtml(t.id)}">${escapeHtml(t.label)}</a></p>`
        );
      }
    }
    return (
      `<div class="juno-toc-head"><strong>List of Figures &amp; Tables</strong> ` +
      `<a class="juno-lof-refresh" href="#lof-refresh">↻ Refresh</a></div>` +
      rows.join('')
    );
  }

  function insertOrRefreshListOfFigures() {
    if (!editorEl) return;
    const { figures, tables } = renumberCaptionsAndCollect();
    const total = figures.length + tables.length;
    if (total === 0) {
      onNotify('Insert at least one Figure or Table caption first (+ Caption).');
      return;
    }
    const bodyHtml = buildLofBodyHtml(figures, tables);
    const existingLofs = Array.from(editorEl.querySelectorAll<HTMLElement>('.juno-lof, [data-juno-lof="true"]'));
    if (existingLofs.length > 0) {
      for (const lof of existingLofs) {
        lof.setAttribute('data-juno-lof', 'true');
        lof.classList.add('juno-lof', 'juno-toc');
        lof.innerHTML = bodyHtml;
      }
      refreshOutlineAndCounts();
      scheduleSave();
      onNotify(`Refreshed List of Figures / Tables (${figures.length} figures, ${tables.length} tables).`);
      return;
    }
    insertHtmlAtCaret(`<div class="juno-toc juno-lof" data-juno-lof="true">${bodyHtml}</div><p><br></p>`);
    onNotify(`Inserted List of Figures / Tables (${figures.length} figures, ${tables.length} tables).`);
  }

  function jumpToCaptionId(capId: string) {
    if (!editorEl) return;
    const target = editorEl.querySelector<HTMLElement>(`[data-caption-id="${capId}"]`);
    if (target) {
      const anchor = (target.closest('figure') as HTMLElement | null) ?? target;
      anchor.scrollIntoView({ behavior: 'smooth', block: 'center' });
      anchor.classList.remove('juno-heading-flash');
      void anchor.offsetWidth;
      anchor.classList.add('juno-heading-flash');
      setTimeout(() => anchor.classList.remove('juno-heading-flash'), 1900);
    } else {
      onNotify('Caption target no longer exists.');
    }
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
    const trackedTarget = target?.closest('.doc-ins, .doc-del, .tc-ins, .tc-del') as HTMLElement | null;
    const flaggedHit =
      visibleFindings.length > 0
        ? findHoveredFindingAtPoint(editorEl, visibleFindings, e.clientX, e.clientY)
        : null;

    const items: ContextMenuItem[] = [];

    // 0. Right-click on a Tracked Change (<ins class="doc-ins"> / <del class="doc-del">)
    if (trackedTarget && editorEl.contains(trackedTarget)) {
      const isDel =
        trackedTarget.tagName === 'DEL' ||
        trackedTarget.classList.contains('doc-del') ||
        trackedTarget.classList.contains('tc-del');
      const auth = trackedTarget.getAttribute('data-author') || hfConfig.author || 'Author';
      const ts = trackedTarget.getAttribute('data-ts') || '';
      items.push(
        {
          type: 'header',
          label: `${isDel ? 'Deletion' : 'Insertion'} · ${auth}${ts ? ` (${ts.slice(0, 16).replace('T', ' ')})` : ''}`
        },
        {
          icon: '✓',
          label: 'Accept Change',
          accent: true,
          action: () => acceptTrackedElement(trackedTarget)
        },
        {
          icon: '✕',
          label: 'Reject Change',
          danger: true,
          action: () => rejectTrackedElement(trackedTarget)
        },
        { type: 'divider' },
        { icon: '✓', label: 'Accept All Changes', action: acceptAllTrackedChanges },
        { icon: '✕', label: 'Reject All Changes', danger: true, action: rejectAllTrackedChanges }
      );
      ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
      return;
    }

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

    // 2. Right-click on an Image (Full Word-Style Menu)
    if (imgTarget) {
      selectImageElement(imgTarget);
      const fig = (imgTarget.closest('figure') as HTMLElement) || imgTarget;
      items.push(
        {
          icon: '✂',
          label: 'Cut',
          shortcut: 'Ctrl+X',
          action: () => copyOrCutSelectedImage(true)
        },
        {
          icon: '⧉',
          label: 'Copy',
          shortcut: 'Ctrl+C',
          action: () => copyOrCutSelectedImage(false)
        },
        { type: 'divider' },
        {
          icon: '🖼',
          label: 'Change Picture',
          children: [
            {
              icon: '⬆',
              label: 'From Disk…',
              action: () => {
                pendingReplaceImg = imgTarget;
                mediaInputEl?.click();
              }
            },
            {
              icon: '🎨',
              label: 'From Juno Gallery…',
              action: () => {
                pendingReplaceImg = imgTarget;
                void openGalleryModal();
              }
            }
          ]
        },
        {
          icon: '⇅',
          label: 'Bring to Front / Send to Back',
          children: [
            { label: 'Bring to Front', action: () => updateSelectedImageLayer('front') },
            { label: 'Bring Forward', action: () => updateSelectedImageLayer('forward') },
            { label: 'Send Backward', action: () => updateSelectedImageLayer('backward') },
            { label: 'Send to Back', action: () => updateSelectedImageLayer('back') }
          ]
        },
        {
          icon: '◫',
          label: 'Wrap Text',
          children: [
            { label: 'In Line with Text', action: () => updateSelectedImageWrap('inline') },
            { label: 'Square (Left)', action: () => updateSelectedImageWrap('square_left') },
            { label: 'Square (Right)', action: () => updateSelectedImageWrap('square_right') },
            { label: 'Tight', action: () => updateSelectedImageWrap('tight') },
            { label: 'Through', action: () => updateSelectedImageWrap('through') },
            { label: 'Top and Bottom', action: () => updateSelectedImageWrap('top_bottom') },
            { type: 'divider' },
            { label: 'Behind Text (Floating)', action: () => updateSelectedImageWrap('behind') },
            { label: 'In Front of Text (Floating)', action: () => updateSelectedImageWrap('in_front') }
          ]
        },
        { type: 'divider' },
        { icon: '🔗', label: 'Link…', action: () => openImageMetaModal('link') },
        { icon: '⬇', label: 'Save as Picture…', action: () => saveImageAsPicture(imgTarget) },
        { icon: '✎', label: 'Insert Caption…', action: () => addCaptionToImage(imgTarget) },
        { icon: 'ⓘ', label: 'Alt Text…', action: () => openImageMetaModal('alt') },
        { icon: '↔', label: 'Size & Position…', action: () => openImageMetaModal('size') },
        {
          icon: '✦',
          label: 'Format Picture…',
          action: () => {
            selectImageElement(imgTarget);
            forcePictureTabNonce += 1;
          }
        },
        { icon: '◈', label: 'Send to Storyboard', action: () => sendImageToStoryboard(imgTarget) },
        { type: 'divider' },
        {
          icon: '🗑',
          label: 'Delete Image',
          danger: true,
          action: () => {
            pushWordDomUndo();
            fig.remove();
            selectedImgToolbar = null;
            showWrapPopover = false;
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
        {
          icon: '✎',
          label: 'Insert Table Caption',
          action: () => {
            if (tbl) addCaptionToTable(tbl as HTMLTableElement);
          }
        },
        {
          icon: '⇅',
          label: 'Sort Column',
          children: [
            { label: 'Sort A → Z', action: () => sortActiveTableColumn('az', cellTarget) },
            { label: 'Sort Z → A', action: () => sortActiveTableColumn('za', cellTarget) },
            { label: 'Numeric ↑', action: () => sortActiveTableColumn('num_asc', cellTarget) },
            { label: 'Numeric ↓', action: () => sortActiveTableColumn('num_desc', cellTarget) }
          ]
        },
        {
          icon: 'ƒx',
          label: 'Formula Cell',
          children: [
            { label: '=SUM(ABOVE)', action: () => insertTableFormula('=SUM(ABOVE)', cellTarget) },
            { label: '=AVG(ABOVE)', action: () => insertTableFormula('=AVG(ABOVE)', cellTarget) },
            { label: '=COUNT(ABOVE)', action: () => insertTableFormula('=COUNT(ABOVE)', cellTarget) },
            { label: '=SUM(LEFT)', action: () => insertTableFormula('=SUM(LEFT)', cellTarget) },
            { type: 'divider' },
            { label: '↻ Recalculate All', action: () => recalculateTableFormulas(tbl as HTMLTableElement) }
          ]
        },
        {
          icon: '⤒',
          label: 'Repeat Header Row',
          checked: Boolean(tbl?.getAttribute('data-repeat-header') === 'true'),
          action: () => toggleTableRepeatHeader(tbl as HTMLTableElement)
        },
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
            { label: 'Heading 3', action: () => applyStylePreset('h3') },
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
    if (galleryPickTarget === 'hf_header') {
      updateHfConfig({ header_logo_url: item.url });
      galleryPickTarget = 'body';
      showGalleryModal = false;
      onNotify(`Header logo set to "${item.title || item.filename}".`);
      return;
    }
    if (galleryPickTarget === 'hf_footer') {
      updateHfConfig({ footer_logo_url: item.url });
      galleryPickTarget = 'body';
      showGalleryModal = false;
      onNotify(`Footer logo set to "${item.title || item.filename}".`);
      return;
    }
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

  function insertTableOfContents(tpl: 'classic' | 'modern' | 'minimal' = 'classic') {
    refreshOutlineAndCounts();
    if (outlineItems.length === 0) {
      onNotify('Add Heading 1, 2, or 3 titles first to build a Table of Contents.');
      return;
    }
    insertHtmlAtCaret(
      `<div class="juno-toc toc-${tpl}" data-juno-toc="true" data-toc-tpl="${tpl}">${buildTocBodyHtml()}</div><p><br></p>`
    );
    onNotify(`Inserted ${tpl} Table of Contents (${outlineItems.length} headings).`);
  }

  function setParagraphTocLevel(lvl: 'h1' | 'h2' | 'h3' | 'none') {
    if (!editorEl) return;
    restoreSavedSelection();
    if (lvl === 'none') {
      execFormat('formatBlock', 'P');
    } else {
      execFormat('formatBlock', lvl.toUpperCase());
    }
    refreshOutlineAndCounts();
    scheduleSave();
  }

  function navigateFootnote(dir: 'prev' | 'next') {
    if (!editorEl) return;
    const markers = Array.from(editorEl.querySelectorAll<HTMLElement>('sup.doc-fn, sup.doc-en'));
    if (markers.length === 0) {
      onNotify('No footnotes or endnotes in this document.');
      return;
    }
    const delta = dir === 'next' ? 1 : -1;
    const nextIdx =
      activeFootnoteCursor < 0
        ? dir === 'next'
          ? 0
          : markers.length - 1
        : (activeFootnoteCursor + delta + markers.length) % markers.length;
    activeFootnoteCursor = nextIdx;
    const target = markers[nextIdx];
    lastNoteJumpMarker = target;
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    target.classList.remove('juno-heading-flash');
    void target.offsetWidth;
    target.classList.add('juno-heading-flash');
    setTimeout(() => target.classList.remove('juno-heading-flash'), 1600);
  }

  function showNotesToggle() {
    if (!editorEl) return;
    const notesBlock = paperStageEl?.querySelector<HTMLElement>('.paper-footnotes');
    const markers = Array.from(editorEl.querySelectorAll<HTMLElement>('sup.doc-fn, sup.doc-en'));
    if (!notesBlock && markers.length === 0) {
      onNotify('No footnotes or endnotes to show yet.');
      return;
    }
    if (notesBlock) {
      const nr = notesBlock.getBoundingClientRect();
      const inView = nr.top >= 40 && nr.top <= window.innerHeight - 60;
      if (inView && (lastNoteJumpMarker || markers[0])) {
        const back = lastNoteJumpMarker && editorEl.contains(lastNoteJumpMarker) ? lastNoteJumpMarker : markers[0];
        back.scrollIntoView({ behavior: 'smooth', block: 'center' });
        back.classList.add('juno-heading-flash');
        setTimeout(() => back.classList.remove('juno-heading-flash'), 1600);
        return;
      }
      if (!lastNoteJumpMarker && markers[0]) lastNoteJumpMarker = markers[0];
      notesBlock.scrollIntoView({ behavior: 'smooth', block: 'center' });
      notesBlock.classList.add('juno-heading-flash');
      setTimeout(() => notesBlock.classList.remove('juno-heading-flash'), 1600);
    }
  }

  function markIndexEntry() {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    const raw = (sel?.toString() || '').trim();
    if (!raw) {
      onNotify('Select a word or phrase first to mark as an Index Entry.');
      return;
    }
    const clean = raw.slice(0, 80);
    insertHtmlAtCaret(
      `<span class="doc-index-mark" data-index-entry="${escapeHtml(clean)}" title="Index Entry: ${escapeHtml(clean)}">${escapeHtml(clean)}</span>`
    );
    onNotify(`Marked "${clean}" as Index Entry.`);
  }

  function buildIndexHtml(): string | null {
    if (!editorEl) return null;
    const marks = Array.from(editorEl.querySelectorAll<HTMLElement>('[data-index-entry]'));
    if (marks.length === 0) return null;
    const seen = new Map<string, string>();
    for (const m of marks) {
      const entry = (m.getAttribute('data-index-entry') || m.textContent || '').trim();
      if (!entry) continue;
      const key = entry.toLowerCase();
      if (!seen.has(key)) seen.set(key, entry);
    }
    const sorted = Array.from(seen.values()).sort((a, b) => a.localeCompare(b));
    const groups = new Map<string, string[]>();
    for (const item of sorted) {
      const ch = item[0]?.toUpperCase() || '#';
      const letter = /[A-Z]/.test(ch) ? ch : '#';
      const arr = groups.get(letter) || [];
      arr.push(item);
      groups.set(letter, arr);
    }
    const sections = Array.from(groups.entries())
      .map(
        ([letter, items]) =>
          `<div class="doc-idx-group"><p class="doc-idx-letter"><strong>${escapeHtml(letter)}</strong></p>` +
          items.map((it) => `<p class="doc-idx-item">${escapeHtml(it)}</p>`).join('') +
          `</div>`
      )
      .join('');
    return `<div class="doc-idx-head"><strong>Index</strong></div><div class="doc-idx-cols">${sections}</div>`;
  }

  function insertIndexBlock() {
    const inner = buildIndexHtml();
    if (!inner) {
      onNotify('Mark at least one Index Entry first.');
      return;
    }
    insertHtmlAtCaret(`<div class="doc-index" data-juno-index="true">${inner}</div><p><br></p>`);
    onNotify('Inserted Alphabetical Index.');
  }

  function updateIndexBlock() {
    if (!editorEl) return;
    const inner = buildIndexHtml();
    if (!inner) {
      onNotify('No marked Index Entries found.');
      return;
    }
    const existing = Array.from(editorEl.querySelectorAll<HTMLElement>('.doc-index, [data-juno-index="true"]'));
    if (existing.length === 0) {
      insertIndexBlock();
      return;
    }
    for (const el of existing) el.innerHTML = inner;
    scheduleSave();
    onNotify('Updated Alphabetical Index.');
  }

  function markAuthorityCitation(category: 'Cases' | 'Statutes' | 'Rules') {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    const raw = (sel?.toString() || '').trim();
    if (!raw) {
      onNotify(`Select citation text first to mark under ${category}.`);
      return;
    }
    const clean = raw.slice(0, 120);
    insertHtmlAtCaret(
      `<span class="doc-toa-mark" data-toa-cat="${category}" data-toa-cite="${escapeHtml(clean)}" title="Authority (${category}): ${escapeHtml(clean)}">${escapeHtml(clean)}</span>`
    );
    onNotify(`Marked "${clean}" under ${category}.`);
  }

  function buildToaHtml(): string | null {
    if (!editorEl) return null;
    const marks = Array.from(editorEl.querySelectorAll<HTMLElement>('[data-toa-cite]'));
    if (marks.length === 0) return null;
    const cats: Array<'Cases' | 'Statutes' | 'Rules'> = ['Cases', 'Statutes', 'Rules'];
    const byCat: Record<string, string[]> = { Cases: [], Statutes: [], Rules: [] };
    const seen = new Set<string>();
    for (const m of marks) {
      const cat = m.getAttribute('data-toa-cat') || 'Cases';
      const cite = (m.getAttribute('data-toa-cite') || m.textContent || '').trim();
      if (!cite) continue;
      const key = `${cat}::${cite.toLowerCase()}`;
      if (seen.has(key)) continue;
      seen.add(key);
      if (!byCat[cat]) byCat[cat] = [];
      byCat[cat].push(cite);
    }
    const blocks = cats
      .filter((c) => byCat[c] && byCat[c].length > 0)
      .map((c) => {
        const items = byCat[c]
          .sort((a, b) => a.localeCompare(b))
          .map((it) => `<p class="doc-toa-item">${escapeHtml(it)}</p>`)
          .join('');
        return `<div class="doc-toa-cat"><p class="doc-toa-cat-h"><strong>${c}</strong></p>${items}</div>`;
      })
      .join('');
    if (!blocks) return null;
    return `<div class="doc-toa-head"><strong>Table of Authorities</strong></div>${blocks}`;
  }

  function insertToaBlock() {
    const inner = buildToaHtml();
    if (!inner) {
      onNotify('Mark at least one legal citation (Case, Statute, or Rule) first.');
      return;
    }
    insertHtmlAtCaret(`<div class="doc-toa" data-juno-toa="true">${inner}</div><p><br></p>`);
    onNotify('Inserted Table of Authorities.');
  }

  function updateToaBlock() {
    if (!editorEl) return;
    const inner = buildToaHtml();
    if (!inner) {
      onNotify('No marked Authorities citations found.');
      return;
    }
    const existing = Array.from(editorEl.querySelectorAll<HTMLElement>('.doc-toa, [data-juno-toa="true"]'));
    if (existing.length === 0) {
      insertToaBlock();
      return;
    }
    for (const el of existing) el.innerHTML = inner;
    scheduleSave();
    onNotify('Updated Table of Authorities.');
  }

  function setDocViewMode(mode: 'print' | 'web' | 'draft') {
    readMode = false;
    outlineViewOpen = false;
    docViewMode = mode;
    if (mode === 'web' || mode === 'draft') {
      viewLayout = 'single';
    }
  }

  function toggleImmersiveReader() {
    if (!immersiveReaderOpen && editorEl) {
      immersiveHtmlSnapshot = sanitizeDocumentHtml(editorEl.innerHTML);
    }
    immersiveReaderOpen = !immersiveReaderOpen;
  }

  function applyZoomPreset(preset: '100' | 'one_page' | 'multi_page' | 'page_width') {
    if (preset === '100') {
      zoom = 100;
      return;
    }
    const hostW = paperScrollEl?.clientWidth || 960;
    const hostH = paperScrollEl?.clientHeight || 720;
    if (preset === 'one_page') {
      viewLayout = 'single';
      docViewMode = 'print';
      const byH = Math.floor(((hostH - 48) / Math.max(400, paperMinHeightPx)) * 100);
      const byW = Math.floor(((hostW - 64) / Math.max(400, paperWidthPx)) * 100);
      zoom = Math.max(50, Math.min(160, Math.min(byH, byW)));
    } else if (preset === 'multi_page') {
      viewLayout = 'side_by_side';
      docViewMode = 'print';
      const spreadW = paperWidthPx * 2 + 28;
      const byW = Math.floor(((hostW - 64) / Math.max(600, spreadW)) * 100);
      zoom = Math.max(50, Math.min(125, byW));
    } else if (preset === 'page_width') {
      viewLayout = 'single';
      const byW = Math.floor(((hostW - 56) / Math.max(400, paperWidthPx)) * 100);
      zoom = Math.max(60, Math.min(200, byW));
    }
  }

  function toggleSplitView() {
    if (!splitViewOpen && editorEl) {
      splitHtmlSnapshot = sanitizeDocumentHtml(editorEl.innerHTML);
    }
    splitViewOpen = !splitViewOpen;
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
    kind: 'rect' | 'rounded' | 'circle' | 'arrow' | 'line' | 'callout',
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
    } else if (kind === 'circle') {
      body = `<ellipse cx="210" cy="68" rx="146" ry="54" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-width="3" />`;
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
    kind: 'bar' | 'line' | 'pie',
    title: string,
    rows: Array<{ label: string; value: number }>
  ): { svg: string; w: number; h: number } {
    const cleanRows = rows.filter((r) => r.label.trim() || Number.isFinite(r.value)).slice(0, 12);
    const data = cleanRows.length > 0 ? cleanRows : [{ label: 'A', value: 10 }];
    const w = 560;
    const h = 300;
    const palette = ['#2E75B6', '#10B981', '#F59E0B', '#EC4899', '#6366F1', '#0EA5E9', '#8B5CF6', '#14B8A6'];

    if (kind === 'pie') {
      const total = Math.max(
        1,
        data.reduce((acc, d) => acc + Math.max(0, Number(d.value) || 0), 0)
      );
      const cx = 178;
      const cy = 166;
      const r = 98;
      let startAng = -Math.PI / 2;
      const slices: string[] = [];
      const legend: string[] = [];
      data.forEach((d, i) => {
        const val = Math.max(0, Number(d.value) || 0);
        const frac = val / total;
        const sweep = frac * Math.PI * 2;
        const endAng = startAng + sweep;
        const col = palette[i % palette.length];
        if (frac >= 0.999) {
          slices.push(`<circle cx="${cx}" cy="${cy}" r="${r}" fill="${col}" stroke="#ffffff" stroke-width="2" />`);
        } else if (sweep > 0.001) {
          const x1 = cx + r * Math.cos(startAng);
          const y1 = cy + r * Math.sin(startAng);
          const x2 = cx + r * Math.cos(endAng);
          const y2 = cy + r * Math.sin(endAng);
          const largeArc = sweep > Math.PI ? 1 : 0;
          slices.push(
            `<path d="M ${cx} ${cy} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${largeArc} 1 ${x2.toFixed(1)} ${y2.toFixed(1)} Z" fill="${col}" stroke="#ffffff" stroke-width="2" />`
          );
        }
        const ly = 78 + i * 24;
        if (ly < h - 18) {
          const pct = Math.round(frac * 100);
          legend.push(
            `<rect x="322" y="${ly - 10}" width="12" height="12" rx="3" fill="${col}" />` +
              `<text x="342" y="${ly}" font-family="Segoe UI, sans-serif" font-size="12" fill="#1e293b">${escapeHtml(d.label.slice(0, 16))} (${pct}%)</text>`
          );
        }
        startAng = endAng;
      });
      const svg =
        `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">` +
        `<rect x="1" y="1" width="${w - 2}" height="${h - 2}" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5" />` +
        `<text x="${w / 2}" y="30" text-anchor="middle" font-family="Segoe UI, system-ui, sans-serif" font-size="15" font-weight="700" fill="#0f172a">${escapeHtml(title.trim() || 'Chart')}</text>` +
        slices.join('') +
        legend.join('') +
        `</svg>`;
      return { svg, w, h };
    }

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
    const supMap: Record<string, string> = {
      '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹', n: 'ⁿ', i: 'ⁱ'
    };
    const subMap: Record<string, string> = {
      '0': '₀', '1': '₁', '2': '₂', '3': '₃', '4': '₄', '5': '₅', '6': '₆', '7': '₇', '8': '₈', '9': '₉', i: 'ᵢ', n: 'ₙ'
    };
    return raw
      .replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '($1)/($2)')
      .replace(/\\sqrt\{([^}]+)\}/g, '√($1)')
      .replace(/\\sum\b/g, '∑')
      .replace(/\\prod\b/g, '∏')
      .replace(/\\int\b/g, '∫')
      .replace(/\\infty\b/g, '∞')
      .replace(/\\pm\b/g, '±')
      .replace(/\\times\b/g, '×')
      .replace(/\\cdot\b/g, '·')
      .replace(/\\div\b/g, '÷')
      .replace(/\\approx\b/g, '≈')
      .replace(/\\neq\b/g, '≠')
      .replace(/\\leq\b/g, '≤')
      .replace(/\\geq\b/g, '≥')
      .replace(/\\alpha\b/g, 'α')
      .replace(/\\beta\b/g, 'β')
      .replace(/\\gamma\b/g, 'γ')
      .replace(/\\delta\b/g, 'δ')
      .replace(/\\theta\b/g, 'θ')
      .replace(/\\lambda\b/g, 'λ')
      .replace(/\\mu\b/g, 'μ')
      .replace(/\\pi\b/g, 'π')
      .replace(/\\sigma\b/g, 'σ')
      .replace(/\\omega\b/g, 'ω')
      .replace(/\\Delta\b/g, 'Δ')
      .replace(/\\Sigma\b/g, 'Σ')
      .replace(/\\Pi\b/g, 'Π')
      .replace(/\\Omega\b/g, 'Ω')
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
      .replace(/\^([0-9ni])/g, (_, ch: string) => supMap[ch] || `^${ch}`)
      .replace(/_([0-9in])/g, (_, ch: string) => subMap[ch] || `_${ch}`);
  }

  function confirmInsertEquation() {
    const clean = formatUnicodeEquation(equationDraft.trim());
    if (!clean) return;
    insertHtmlAtCaret(`<div class="doc-equation"><span class="eq-formula">${escapeHtml(clean)}</span></div><p><br></p>`);
    showEquationBar = false;
  }

  function insertBlankPage() {
    insertHtmlAtCaret(
      '<hr class="juno-page-break" data-page-break="true" /><p><br></p><hr class="juno-page-break" data-page-break="true" /><p><br></p>'
    );
    onNotify('Inserted Blank Page.');
  }

  function insertQuickTable(preset: 'calendar' | 'comparison' | 'pricing' | 'matrix') {
    let html = '';
    if (preset === 'calendar') {
      html =
        `<table class="juno-table"><thead><tr><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th></tr></thead>` +
        `<tbody><tr><td>1</td><td>2</td><td>3</td><td>4</td><td>5</td><td>6</td><td>7</td></tr>` +
        `<tr><td>8</td><td>9</td><td>10</td><td>11</td><td>12</td><td>13</td><td>14</td></tr>` +
        `<tr><td>15</td><td>16</td><td>17</td><td>18</td><td>19</td><td>20</td><td>21</td></tr>` +
        `<tr><td>22</td><td>23</td><td>24</td><td>25</td><td>26</td><td>27</td><td>28</td></tr></tbody></table><p><br></p>`;
    } else if (preset === 'comparison') {
      html =
        `<table class="juno-table"><thead><tr><th>Criteria</th><th>Option A</th><th>Option B</th></tr></thead>` +
        `<tbody><tr><td><strong>Strengths</strong></td><td>Fast local execution</td><td>Extended capacity</td></tr>` +
        `<tr><td><strong>Trade-offs</strong></td><td>Compact footprint</td><td>Higher memory use</td></tr>` +
        `<tr><td><strong>Verdict</strong></td><td>Recommended</td><td>Optional</td></tr></tbody></table><p><br></p>`;
    } else if (preset === 'pricing') {
      html =
        `<table class="juno-table"><thead><tr><th>Deliverable</th><th>Qty</th><th>Rate</th><th>Subtotal</th></tr></thead>` +
        `<tbody><tr><td>Discovery &amp; Architecture</td><td>1</td><td>1200</td><td>1200</td></tr>` +
        `<tr><td>Implementation Sprint</td><td>2</td><td>1500</td><td>3000</td></tr>` +
        `<tr><td><strong>Total</strong></td><td></td><td></td><td><strong>4200</strong></td></tr></tbody></table><p><br></p>`;
    } else {
      html =
        `<table class="juno-table"><thead><tr><th>High Impact / Low Effort</th><th>High Impact / High Effort</th></tr></thead>` +
        `<tbody><tr><td>Quick wins to ship immediately.</td><td>Strategic milestones to schedule.</td></tr>` +
        `<tr><td><strong>Low Impact / Low Effort</strong><br>Batch as fill-in polish.</td><td><strong>Low Impact / High Effort</strong><br>Defer or simplify.</td></tr></tbody></table><p><br></p>`;
    }
    insertHtmlAtCaret(html);
    onNotify(`Inserted ${preset} Quick Table.`);
  }

  function confirmInsertSmartArt() {
    const items = smartArtItems
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 6);
    const list = items.length > 0 ? items : ['Step 1', 'Step 2', 'Step 3'];
    let body = '';
    if (smartArtKind === 'process') {
      body = list
        .map(
          (item, i) =>
            `<div class="sa-node"><span class="sa-idx">${i + 1}</span><p><strong>${escapeHtml(item)}</strong></p></div>` +
            (i < list.length - 1 ? `<span class="sa-arrow">→</span>` : '')
        )
        .join('');
    } else if (smartArtKind === 'cycle') {
      body = list
        .map(
          (item, i) =>
            `<div class="sa-node sa-pill"><span class="sa-idx">${i + 1}</span><p><strong>${escapeHtml(item)}</strong></p></div>` +
            `<span class="sa-arrow">${i < list.length - 1 ? '↻' : '↺'}</span>`
        )
        .join('');
    } else if (smartArtKind === 'hierarchy') {
      const [root, ...children] = list;
      const kids = (children.length > 0 ? children : ['Branch A', 'Branch B'])
        .map((c) => `<div class="sa-node"><p><strong>${escapeHtml(c)}</strong></p></div>`)
        .join('');
      body = `<div class="sa-root"><div class="sa-node sa-root-node"><p><strong>${escapeHtml(root)}</strong></p></div></div><div class="sa-branch-row">${kids}</div>`;
    } else {
      body = list
        .map(
          (item, i) =>
            `<div class="sa-list-row"><span class="sa-idx">${i + 1}</span><div class="sa-list-txt"><strong>${escapeHtml(item)}</strong><p>Click to edit details…</p></div></div>`
        )
        .join('');
    }
    insertHtmlAtCaret(`<div class="doc-smartart sa-${smartArtKind}" data-smartart="${smartArtKind}">${body}</div><p><br></p>`);
    showSmartArtBar = false;
    onNotify(`Inserted ${smartArtKind} SmartArt.`);
  }

  async function insertCanvasSnapshot() {
    try {
      const selText = (window.getSelection()?.toString() || '').trim();
      const rawText = selText || (editorEl?.innerText || '').trim();
      const excerpt = rawText.replace(/\s+/g, ' ').slice(0, 220) || 'Offline snapshot of the current document.';
      const title = (docTitle || 'Untitled Document').slice(0, 48);
      const dateStr = new Date().toLocaleDateString(dialect === 'en-GB' ? 'en-GB' : 'en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      });
      const lines: string[] = [];
      for (let i = 0; i < excerpt.length && lines.length < 4; i += 54) {
        lines.push(excerpt.slice(i, i + 54).trim());
      }
      const lineSvg = lines
        .map(
          (ln, idx) =>
            `<text x="28" y="${84 + idx * 22}" font-family="Segoe UI, system-ui, sans-serif" font-size="13.5" fill="#334155">${escapeHtml(ln)}</text>`
        )
        .join('');
      const w = 520;
      const h = 196;
      const svg =
        `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">` +
        `<rect x="1" y="1" width="${w - 2}" height="${h - 2}" rx="14" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5" />` +
        `<rect x="1" y="1" width="8" height="${h - 2}" rx="4" fill="#2E75B6" />` +
        `<text x="28" y="34" font-family="Segoe UI, system-ui, sans-serif" font-size="16" font-weight="700" fill="#0f172a">${escapeHtml(title)}</text>` +
        `<text x="28" y="54" font-family="Segoe UI, system-ui, sans-serif" font-size="11" fill="#64748b">${escapeHtml(dateStr)} · ${liveWordCount} words · Snapshot</text>` +
        lineSvg +
        `</svg>`;
      await rasterizeSvgAndInsert(svg, `snapshot_${Date.now()}.png`, w, h, `Snapshot: ${title}`, 74);
      onNotify('Inserted Canvas Snapshot.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not insert snapshot.');
    }
  }

  function insertQuickPart(kind: 'author' | 'title' | 'date' | 'wordcount' | 'custom', custom?: CustomQuickPart) {
    if (kind === 'author') {
      insertHtmlAtCaret(`<span class="doc-quickpart" data-qp="author">${escapeHtml(coverAuthor || 'Author Name')}</span> `);
    } else if (kind === 'title') {
      insertHtmlAtCaret(`<span class="doc-quickpart" data-qp="title">${escapeHtml(docTitle || 'Untitled Document')}</span> `);
    } else if (kind === 'date') {
      const d = new Date().toLocaleDateString(dialect === 'en-GB' ? 'en-GB' : 'en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      });
      insertHtmlAtCaret(`<span class="doc-quickpart" data-qp="date">${escapeHtml(d)}</span> `);
    } else if (kind === 'wordcount') {
      insertHtmlAtCaret(`<span class="doc-quickpart" data-qp="wordcount">${liveWordCount} words</span> `);
    } else if (custom) {
      insertHtmlAtCaret(`<div class="doc-quickpart-block"><p>${escapeHtml(custom.text)}</p></div><p><br></p>`);
    }
    showQuickPartsBar = false;
  }

  function saveCustomQuickPart() {
    const t = quickPartCustomTitle.trim();
    const body = quickPartCustomText.trim();
    if (!t || !body) return;
    const next: CustomQuickPart[] = [
      { id: `qp_${Date.now()}`, title: t.slice(0, 40), text: body.slice(0, 600) },
      ...savedQuickParts
    ].slice(0, 24);
    savedQuickParts = next;
    try {
      window.localStorage.setItem(QUICK_PARTS_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors
    }
    quickPartCustomTitle = '';
    quickPartCustomText = '';
    onNotify(`Saved Quick Part "${t}".`);
  }

  function confirmInsertWordArt() {
    const txt = wordArtText.trim() || 'Featured Headline';
    insertHtmlAtCaret(`<div class="doc-wordart wa-${wordArtPreset}" data-wordart="${wordArtPreset}"><p>${escapeHtml(txt)}</p></div><p><br></p>`);
    showWordArtBar = false;
    onNotify('Inserted WordArt.');
  }

  function applyDropCapMode(mode: 'dropped' | 'margin' | 'none') {
    if (!editorEl) return;
    restoreSavedSelection();
    const sel = window.getSelection();
    const node = sel?.anchorNode;
    const el = node?.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node?.parentElement;
    const para = el?.closest('p') as HTMLElement | null;
    if (!para || !editorEl.contains(para)) {
      onNotify('Place your cursor inside a paragraph for Drop Cap.');
      return;
    }
    para.classList.remove('doc-dropcap', 'doc-dropcap-margin');
    if (mode === 'dropped') para.classList.add('doc-dropcap');
    else if (mode === 'margin') para.classList.add('doc-dropcap-margin');
    scheduleSave();
  }

  function insertSignatureLine() {
    const signer = escapeHtml(coverAuthor.trim() || 'Signatory Name');
    const dateStr = escapeHtml(
      new Date().toLocaleDateString(dialect === 'en-GB' ? 'en-GB' : 'en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    );
    insertHtmlAtCaret(
      `<div class="doc-signature" data-signature="true"><div class="sig-line"></div><p class="sig-name"><strong>${signer}</strong></p><p class="sig-role">Title / Role · ${dateStr}</p></div><p><br></p>`
    );
    onNotify('Inserted Signature Line.');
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
    if (para.classList.contains('doc-dropcap') || para.classList.contains('doc-dropcap-margin')) {
      para.classList.remove('doc-dropcap', 'doc-dropcap-margin');
    } else {
      para.classList.add('doc-dropcap');
    }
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
    const escId = cssEscapeId(rawId);
    const target =
      (editorEl.querySelector(`[data-juno-hid="${escId}"]`) as HTMLElement | null) ||
      (editorEl.querySelector(`[data-juno-fid="${escId}"]`) as HTMLElement | null);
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
  function isTrackedDeletion(el: HTMLElement): boolean {
    return (
      el.tagName === 'DEL' ||
      el.classList.contains('doc-del') ||
      el.classList.contains('tc-del')
    );
  }

  function acceptTrackedElement(el: HTMLElement) {
    if (!editorEl || !editorEl.contains(el)) return;
    if (isTrackedDeletion(el)) {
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
    if (!isTrackedDeletion(el)) {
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

  function findActiveOrFirstTrackedElement(): HTMLElement | null {
    if (selectedTrackedEl?.el && editorEl?.contains(selectedTrackedEl.el)) {
      return selectedTrackedEl.el;
    }
    if (!editorEl) return null;
    const sel = window.getSelection();
    const n = sel?.anchorNode;
    const el = n?.nodeType === Node.ELEMENT_NODE ? (n as HTMLElement) : n?.parentElement;
    const inCaret = el?.closest('.doc-ins, .doc-del, .tc-ins, .tc-del') as HTMLElement | null;
    if (inCaret && editorEl.contains(inCaret)) return inCaret;
    return editorEl.querySelector<HTMLElement>('.doc-ins, .doc-del, .tc-ins, .tc-del');
  }

  function acceptOneTrackedChange() {
    const target = findActiveOrFirstTrackedElement();
    if (!target) {
      onNotify('No tracked changes remaining.');
      return;
    }
    acceptTrackedElement(target);
  }

  function rejectOneTrackedChange() {
    const target = findActiveOrFirstTrackedElement();
    if (!target) {
      onNotify('No tracked changes remaining.');
      return;
    }
    rejectTrackedElement(target);
  }

  function acceptAllTrackedChanges() {
    if (!editorEl) return;
    Array.from(editorEl.querySelectorAll('.doc-ins, .doc-del, .tc-ins, .tc-del')).forEach((n) =>
      acceptTrackedElement(n as HTMLElement)
    );
    onNotify('Accepted all tracked changes.');
  }

  function rejectAllTrackedChanges() {
    if (!editorEl) return;
    Array.from(editorEl.querySelectorAll('.doc-ins, .doc-del, .tc-ins, .tc-del')).forEach((n) =>
      rejectTrackedElement(n as HTMLElement)
    );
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

  function formatInTextCitation(entry: CitationEntry, idx: number, style: 'APA' | 'MLA' | 'Chicago' | 'IEEE'): string {
    const surname = entry.author.split(',')[0].trim().split(/\s+/).slice(-1)[0] || entry.author;
    if (style === 'IEEE') return `[${idx + 1}]`;
    if (style === 'MLA') return `(${surname})`;
    if (style === 'Chicago') return `(${surname} ${entry.year})`;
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
    const heading =
      citationStyle === 'MLA' ? 'Works Cited' : citationStyle === 'Chicago' ? 'Bibliography' : 'References';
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
        if (citationStyle === 'Chicago') {
          return `<p class="doc-bib-item">${a}. <em>${t}</em>. ${s}, ${y}.</p>`;
        }
        return `<p class="doc-bib-item">${a} (${y}). <em>${t}</em>. ${s}.</p>`;
      })
      .join('');
    const inner = `<h2>${heading}</h2>${items}`;
    const existing = editorEl?.querySelector<HTMLElement>('.doc-bibliography, [data-bib="true"]');
    if (existing) {
      existing.innerHTML = inner;
      scheduleSave();
      onNotify(`Updated ${citationStyle} bibliography (${ordered.length} sources).`);
      return;
    }
    insertHtmlAtCaret(`<div class="doc-bibliography" data-bib="true">${inner}</div><p><br></p>`);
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

  const WORD_MENTION_TYPE_ORDER: Record<string, number> = {
    character: 0,
    scene: 1,
    image: 2,
    note: 3
  };

  const wordMentionCandidates = $derived.by(() => {
    if (!wordMentionMenu) return [];
    const q = wordMentionMenu.query.trim().toLowerCase();
    return storyboardGraph.scenes
      .filter((n) => n.title.trim().length > 0)
      .filter((n) => !q || n.title.toLowerCase().includes(q) || n.node_type.includes(q))
      .sort((a, b) => {
        const ta = WORD_MENTION_TYPE_ORDER[a.node_type] ?? 9;
        const tb = WORD_MENTION_TYPE_ORDER[b.node_type] ?? 9;
        if (ta !== tb) return ta - tb;
        return a.title.localeCompare(b.title);
      })
      .slice(0, 8);
  });

  const storyboardNodesByAnchor = $derived.by(() => {
    const byAnchor = new Map<string, StoryboardNode[]>();
    for (const node of storyboardGraph.scenes) {
      const anc = node.section_anchor.trim();
      if (!anc) continue;
      const arr = byAnchor.get(anc) ?? [];
      arr.push(node);
      byAnchor.set(anc, arr);
      const low = anc.toLowerCase();
      if (low !== anc) {
        const lArr = byAnchor.get(low) ?? [];
        lArr.push(node);
        byAnchor.set(low, lArr);
      }
    }
    return byAnchor;
  });

  function linkedStoryboardNodesForHeading(item: { id: string; text: string }): StoryboardNode[] {
    const direct = storyboardNodesByAnchor.get(item.id) ?? [];
    const byText = storyboardNodesByAnchor.get(item.text.trim().toLowerCase()) ?? [];
    if (byText.length === 0) return direct;
    const seen = new Set(direct.map((n) => n.id));
    return [...direct, ...byText.filter((n) => !seen.has(n.id))];
  }

  function recomputeHeadingSbBadges() {
    if (!editorEl) {
      headingSbBadges = [];
      return;
    }
    const next: Array<{ anchorId: string; topPx: number; nodes: StoryboardNode[] }> = [];
    const headings = editorEl.querySelectorAll('h1, h2, h3');
    headings.forEach((hEl) => {
      const he = hEl as HTMLElement;
      const id = (he.getAttribute('data-juno-anchor') || '').trim();
      const txt = (he.textContent || '').trim();
      if (!id && !txt) return;
      const linked = linkedStoryboardNodesForHeading({ id, text: txt });
      if (linked.length > 0) {
        next.push({ anchorId: id || txt, topPx: he.offsetTop, nodes: linked });
      }
    });
    headingSbBadges = next;
  }

  $effect(() => {
    void storyboardGraph.scenes;
    void outlineItems;
    queueMicrotask(() => recomputeHeadingSbBadges());
  });

  function openStoryboardForNode(nodeId: string) {
    peekedSbNode = null;
    storyboardFocusNodeId = nodeId;
    wordMode = 'storyboard';
  }

  function openSbPeekCard(node: StoryboardNode, clientX: number, clientY: number) {
    peekedSbNode = {
      node,
      x: Math.max(12, Math.min(window.innerWidth - 310, clientX - 120)),
      y: Math.max(12, Math.min(window.innerHeight - 210, clientY + 12))
    };
  }

  function detectWordAtMention() {
    if (!editorEl || wordMode !== 'document' || storyboardGraph.scenes.length === 0) {
      wordMentionMenu = null;
      return;
    }
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || !sel.isCollapsed || !editorEl.contains(sel.anchorNode)) {
      wordMentionMenu = null;
      return;
    }
    if (sel.anchorNode?.nodeType !== Node.TEXT_NODE) {
      wordMentionMenu = null;
      return;
    }
    const tn = sel.anchorNode as Text;
    if (tn.parentElement?.closest('pre, code, .juno-code-block, .word-sb-mention')) {
      wordMentionMenu = null;
      return;
    }
    const pos = sel.anchorOffset;
    const before = tn.data.slice(0, pos);
    const m = /(?:^|[\s([{"'])@([A-Za-z0-9 _'-]{0,28})$/.exec(before);
    if (!m) {
      wordMentionMenu = null;
      return;
    }
    const query = m[1];
    const atOffset = pos - query.length - 1;
    const r = sel.getRangeAt(0).getBoundingClientRect();
    wordMentionMenu = {
      query,
      x: Math.max(12, Math.min(window.innerWidth - 260, r.left)),
      y: Math.min(window.innerHeight - 250, r.bottom + 6),
      activeIdx: 0,
      textNode: tn,
      atOffset,
      endOffset: pos
    };
  }

  function applyWordAtMention(node: StoryboardNode) {
    if (!wordMentionMenu || !editorEl) return;
    const { textNode, atOffset, endOffset } = wordMentionMenu;
    const sel = window.getSelection();
    if (!sel || !editorEl.contains(textNode)) {
      wordMentionMenu = null;
      return;
    }
    const replaceRange = document.createRange();
    replaceRange.setStart(textNode, Math.max(0, atOffset));
    replaceRange.setEnd(textNode, Math.min(textNode.data.length, endOffset));
    replaceRange.deleteContents();

    const chip = document.createElement('span');
    chip.className = 'word-sb-mention';
    chip.setAttribute('data-sb-node-id', node.id);
    chip.setAttribute('title', `Storyboard ${NODE_TYPE_META[node.node_type]?.label || 'Node'}: ${node.title} (click to peek/jump)`);
    chip.textContent = `@${node.title.trim()}`;
    replaceRange.insertNode(chip);

    const space = document.createTextNode('\u00A0');
    chip.after(space);
    const after = document.createRange();
    after.setStartAfter(space);
    after.collapse(true);
    sel.removeAllRanges();
    sel.addRange(after);

    wordMentionMenu = null;
    refreshOutlineAndCounts();
    scheduleSave();
  }

  let outlineRefreshTimer: ReturnType<typeof setTimeout> | null = null;

  function scheduleOutlineRefresh() {
    if (outlineRefreshTimer) clearTimeout(outlineRefreshTimer);
    outlineRefreshTimer = setTimeout(() => {
      outlineRefreshTimer = null;
      refreshOutlineAndCounts();
    }, 250);
  }

  function handleEditorInput() {
    scheduleOutlineRefresh();
    detectWordAtMention();
    if (showFindBar) recomputeFindMatches();
    scheduleSave();
    scheduleGrammar();
  }

  function handleEditorKeydown(e: KeyboardEvent) {
    if (wordMentionMenu && wordMentionCandidates.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        wordMentionMenu = { ...wordMentionMenu, activeIdx: (wordMentionMenu.activeIdx + 1) % wordMentionCandidates.length };
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        wordMentionMenu = {
          ...wordMentionMenu,
          activeIdx: (wordMentionMenu.activeIdx - 1 + wordMentionCandidates.length) % wordMentionCandidates.length
        };
        return;
      }
      if (e.key === 'Enter' || e.key === 'Tab') {
        e.preventDefault();
        const chosen = wordMentionCandidates[wordMentionMenu.activeIdx] || wordMentionCandidates[0];
        if (chosen) applyWordAtMention(chosen);
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        wordMentionMenu = null;
        return;
      }
    }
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

    // Table Tab-to-next-cell / Shift+Tab-to-previous-cell (auto-appends a row on Tab in last cell)
    if (e.key === 'Tab' && !e.ctrlKey && !e.metaKey && !e.altKey && editorEl) {
      const curCell = getActiveTableCell();
      if (curCell) {
        const tbl = curCell.closest('table') as HTMLTableElement | null;
        if (tbl && editorEl.contains(tbl)) {
          e.preventDefault();
          const allCells = Array.from(tbl.querySelectorAll<HTMLTableCellElement>('th, td'));
          const idx = allCells.indexOf(curCell);
          const placeCaretInCell = (targetCell: HTMLTableCellElement) => {
            const sel = window.getSelection();
            if (!sel) return;
            const r = document.createRange();
            r.selectNodeContents(targetCell);
            r.collapse(false);
            sel.removeAllRanges();
            sel.addRange(r);
            targetCell.scrollIntoView({ block: 'nearest' });
            updateContextualCaretState();
          };
          if (e.shiftKey) {
            if (idx > 0) placeCaretInCell(allCells[idx - 1]);
          } else if (idx >= 0 && idx < allCells.length - 1) {
            placeCaretInCell(allCells[idx + 1]);
          } else if (idx === allCells.length - 1) {
            // Auto-append a new row matching the last row's column count (integrated with Word undo)
            pushWordDomUndo();
            const lastRow = tbl.rows[tbl.rows.length - 1];
            const colCount = Math.max(1, lastRow ? lastRow.cells.length : 1);
            const newTr = document.createElement('tr');
            for (let ci = 0; ci < colCount; ci += 1) {
              const td = document.createElement('td');
              const refW = lastRow?.cells[ci]?.style.width;
              if (refW) td.style.width = refW;
              td.innerHTML = '<br>';
              newTr.appendChild(td);
            }
            const tbody = tbl.tBodies[0] ?? tbl;
            tbody.appendChild(newTr);
            const firstNewCell = newTr.cells[0];
            if (firstNewCell) placeCaretInCell(firstNewCell);
            refreshOutlineAndCounts();
            scheduleSave();
          }
          return;
        }
      }
    }

    // Tab Stop insertion when pressing Tab outside tables
    if (e.key === 'Tab' && !e.ctrlKey && !e.metaKey && !e.altKey && !inTable && editorEl) {
      const sel = window.getSelection();
      if (sel && sel.rangeCount > 0 && editorEl.contains(sel.anchorNode)) {
        e.preventDefault();
        const stops = activeParaTabStops.length > 0 ? activeParaTabStops : (indents.tab_stops || []);
        let gapPx = Math.round(0.5 * SCREEN_DPI);
        let tabAlign: 'left' | 'center' | 'right' = 'left';
        const range = sel.getRangeAt(0);
        const caretRect = range.getBoundingClientRect();
        const edRect = editorEl.getBoundingClientRect();
        const scale = Math.max(0.25, zoom / 100);
        const curIn = Math.max(0, ((caretRect.left - edRect.left) / scale - paperMarginPx.left) / SCREEN_DPI);
        const nextStop = stops.find((t) => t.pos_in > curIn + 0.08);
        if (nextStop) {
          gapPx = Math.max(20, Math.round((nextStop.pos_in - curIn) * SCREEN_DPI));
          tabAlign = nextStop.align;
        }
        const span = document.createElement('span');
        span.className = 'doc-tab';
        span.setAttribute('data-tab-align', tabAlign);
        span.style.minWidth = `${gapPx}px`;
        span.textContent = '\u2003';
        range.deleteContents();
        range.insertNode(span);
        const after = document.createRange();
        after.setStartAfter(span);
        after.collapse(true);
        sel.removeAllRanges();
        sel.addRange(after);
        scheduleSave();
        return;
      }
    }

    // Track Changes interception (wraps typed chars in `<ins class="doc-ins">` and deletions in `<del class="doc-del">`)
    if (trackChangesOn && editorEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const sel = window.getSelection();
      if (!sel || sel.rangeCount === 0) return;
      const range = sel.getRangeAt(0);
      if (!editorEl.contains(range.commonAncestorContainer)) return;
      const tcAuthor = (hfConfig.author || 'Author').trim().slice(0, 80);
      const tcIso = new Date().toISOString();
      const tcShortTime = tcIso.slice(0, 16).replace('T', ' ');

      if (e.key.length === 1) {
        e.preventDefault();
        if (!range.collapsed) {
          const delText = range.toString();
          range.deleteContents();
          if (delText) {
            const delEl = document.createElement('del');
            delEl.className = 'doc-del';
            delEl.setAttribute('data-author', tcAuthor);
            delEl.setAttribute('data-ts', tcIso);
            delEl.setAttribute('title', `Deleted by ${tcAuthor} · ${tcShortTime}`);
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
        const existingIns = anchorEl?.closest('.doc-ins, .tc-ins') as HTMLElement | null;
        if (existingIns && editorEl.contains(existingIns)) {
          const tNode = document.createTextNode(e.key);
          range.insertNode(tNode);
          range.setStartAfter(tNode);
          range.collapse(true);
        } else {
          const ins = document.createElement('ins');
          ins.className = 'doc-ins';
          ins.setAttribute('data-author', tcAuthor);
          ins.setAttribute('data-ts', tcIso);
          ins.setAttribute('title', `Inserted by ${tcAuthor} · ${tcShortTime}`);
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
        // Let normal deletion work inside user's own uncommitted `.doc-ins`/`.tc-ins`
        if (anchorEl?.closest('.doc-ins, .tc-ins')) return;

        if (!range.collapsed) {
          e.preventDefault();
          const delText = range.toString();
          range.deleteContents();
          if (delText) {
            const delEl = document.createElement('del');
            delEl.className = 'doc-del';
            delEl.setAttribute('data-author', tcAuthor);
            delEl.setAttribute('data-ts', tcIso);
            delEl.setAttribute('title', `Deleted by ${tcAuthor} · ${tcShortTime}`);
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

        // Single-character Backspace inside text node -> mark as `<del class="doc-del">`
        if (e.key === 'Backspace' && range.startContainer.nodeType === Node.TEXT_NODE && range.startOffset > 0) {
          e.preventDefault();
          const tn = range.startContainer as Text;
          const pos = range.startOffset;
          const ch = tn.data[pos - 1];
          const before = tn.data.slice(0, pos - 1);
          const after = tn.data.slice(pos);
          tn.data = before;
          const delEl = document.createElement('del');
          delEl.className = 'doc-del';
          delEl.setAttribute('data-author', tcAuthor);
          delEl.setAttribute('data-ts', tcIso);
          delEl.setAttribute('title', `Deleted by ${tcAuthor} · ${tcShortTime}`);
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
    const lofRefreshHit = target?.closest('a.juno-lof-refresh') as HTMLAnchorElement | null;
    if (lofRefreshHit && editorEl?.contains(lofRefreshHit)) {
      e?.preventDefault();
      insertOrRefreshListOfFigures();
      return;
    }
    const lofLinkHit = target?.closest('a.juno-lof-link') as HTMLAnchorElement | null;
    if (lofLinkHit && editorEl?.contains(lofLinkHit)) {
      e?.preventDefault();
      const capId = (lofLinkHit.getAttribute('href') || '').replace(/^#cap-/, '');
      if (capId) jumpToCaptionId(capId);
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
    const sbMentionHit = target?.closest('span.word-sb-mention') as HTMLElement | null;
    if (sbMentionHit && editorEl?.contains(sbMentionHit)) {
      e?.preventDefault();
      const sbId = (sbMentionHit.getAttribute('data-sb-node-id') || '').trim();
      const foundNode = storyboardGraph.scenes.find((n) => n.id === sbId);
      if (foundNode) {
        const r = sbMentionHit.getBoundingClientRect();
        openSbPeekCard(foundNode, r.left, r.bottom);
      }
      return;
    }
    if (peekedSbNode && !target?.closest('.word-sb-peek')) {
      peekedSbNode = null;
    }
    const trackedHit = target?.closest('.doc-ins, .doc-del, .tc-ins, .tc-del') as HTMLElement | null;
    if (trackedHit && editorEl?.contains(trackedHit)) {
      const rect = trackedHit.getBoundingClientRect();
      selectedTrackedEl = {
        el: trackedHit,
        kind: isTrackedDeletion(trackedHit) ? 'del' : 'ins',
        author: trackedHit.getAttribute('data-author') || hfConfig.author || 'Author',
        ts: (trackedHit.getAttribute('data-ts') || '').slice(0, 16).replace('T', ' '),
        x: Math.max(16, Math.min(window.innerWidth - 260, rect.left)),
        y: Math.max(68, rect.top - 42)
      };
      return;
    }
    selectedTrackedEl = null;

    if (target && target.tagName === 'IMG') {
      selectImageElement(target as HTMLImageElement);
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

  function resolveLinkedSectionIdx(secIdx: number, zone: 'header' | 'footer'): number {
    let cur = Math.max(0, Math.min(docSections.length - 1, secIdx));
    while (cur > 0) {
      const sec = docSections[cur];
      const linked = zone === 'header' ? sec.link_header_prev : sec.link_footer_prev;
      if (!linked) break;
      cur -= 1;
    }
    return cur;
  }

  function getEffectiveHfForPage(pIdx: number, zone: 'header' | 'footer'): DocHeaderFooter {
    const secIdx = getPageSectionIdx(pIdx);
    const srcIdx = resolveLinkedSectionIdx(secIdx, zone);
    return docSections[srcIdx]?.header_footer ?? hfConfig;
  }

  function getHfBandLabel(zone: 'header' | 'footer', pIdx: number): string {
    const zLabel = zone === 'header' ? 'Header' : 'Footer';
    const secIdx = getPageSectionIdx(pIdx);
    const secSuffix = docSections.length > 1 ? ` · Section ${secIdx + 1}` : '';
    const effCfg = getEffectiveHfForPage(pIdx, zone);
    if (effCfg.different_first_page && pIdx === (sectionStartPages[secIdx] ?? 0)) return `First Page ${zLabel}${secSuffix}`;
    if (effCfg.different_odd_even) {
      return `${(pIdx + 1) % 2 === 0 ? 'Even Page' : 'Odd Page'} ${zLabel}${secSuffix}`;
    }
    return `${zLabel}${secSuffix}`;
  }

  function isPageBandLinkedToPrev(pIdx: number, zone: 'header' | 'footer'): boolean {
    const secIdx = getPageSectionIdx(pIdx);
    if (secIdx <= 0) return false;
    const sec = docSections[secIdx];
    return zone === 'header' ? Boolean(sec?.link_header_prev) : Boolean(sec?.link_footer_prev);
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

  function formatNumberByStyle(num: number, fmt: DocPageNumFormat): string {
    if (fmt === 'roman_lower') return toRomanNumeral(num, false);
    if (fmt === 'roman_upper') return toRomanNumeral(num, true);
    return String(num);
  }

  function computePageNumberMeta(pIdx: number, total: number): {
    num: number;
    formatted: string;
    totalFormatted: string;
    format: DocPageNumFormat;
  } {
    let curNum = docSections[0]?.page_num_start ?? hfConfig.page_num_start ?? 1;
    for (let p = 0; p <= pIdx; p += 1) {
      const sIdx = getPageSectionIdx(p);
      if (p > 0) {
        if (sIdx > 0 && p === sectionStartPages[sIdx] && docSections[sIdx]?.page_num_start !== null && docSections[sIdx]?.page_num_start !== undefined) {
          curNum = Number(docSections[sIdx].page_num_start);
        } else {
          curNum += 1;
        }
      }
    }
    const secIdx = getPageSectionIdx(pIdx);
    const fmt: DocPageNumFormat = docSections[secIdx]?.page_num_format ?? hfConfig.page_num_format ?? 'page_x_of_y';
    const totalNum = Math.max(curNum, total);
    return {
      num: curNum,
      formatted: formatNumberByStyle(curNum, fmt),
      totalFormatted: formatNumberByStyle(totalNum, fmt),
      format: fmt
    };
  }

  function insertSectionBreak(breakType: DocSectionBreakType) {
    const newId = `sec_${Date.now().toString(36).slice(-4)}_${Math.random().toString(36).slice(2, 5)}`;
    const insertAfter = Math.max(0, Math.min(docSections.length - 1, activeCaretSectionIdx));
    const parentSec = docSections[insertAfter] ?? docSections[0];
    const newSec = makeDefaultSection(
      newId,
      parentSec.orientation,
      parentSec.columns,
      { ...parentSec.header_footer },
      breakType,
      false
    );
    const nextList = [...docSections];
    nextList.splice(insertAfter + 1, 0, newSec);
    docSections = nextList;

    const label = breakType === 'continuous' ? 'Section Break (Continuous)' : 'Section Break (Next Page)';
    insertHtmlAtCaret(
      `<div class="doc-section-break" data-section-id="${newId}" data-break-type="${breakType}" contenteditable="false">─── ${label} ───</div><p><br></p>`
    );
    activeCaretSectionIdx = insertAfter + 1;
    refreshOutlineAndCounts();
    scheduleSave();
    onNotify(`Inserted ${label} (Section ${insertAfter + 2}).`);
  }

  function toggleLinkToPrevious() {
    const zone = hfEditZone ?? 'header';
    const secIdx = getPageSectionIdx(hfActivePageIdx);
    if (secIdx <= 0) return;
    const curSec = docSections[secIdx];
    const wasLinked = zone === 'header' ? curSec.link_header_prev : curSec.link_footer_prev;
    const prevSrcIdx = resolveLinkedSectionIdx(secIdx - 1, zone);
    const prevHf = docSections[prevSrcIdx]?.header_footer ?? hfConfig;

    docSections = docSections.map((s, idx) => {
      if (idx !== secIdx) return s;
      if (wasLinked) {
        return {
          ...s,
          link_header_prev: zone === 'header' ? false : s.link_header_prev,
          link_footer_prev: zone === 'footer' ? false : s.link_footer_prev,
          header_footer: { ...prevHf }
        };
      }
      return {
        ...s,
        link_header_prev: zone === 'header' ? true : s.link_header_prev,
        link_footer_prev: zone === 'footer' ? true : s.link_footer_prev
      };
    });
    scheduleSave();
    onNotify(
      wasLinked
        ? `Section ${secIdx + 1} ${zone} is now Independent.`
        : `Section ${secIdx + 1} ${zone} linked to Previous section.`
    );
  }

  function updateSectionNumbering(fmt: DocPageNumFormat, start: number | null) {
    const secIdx = getPageSectionIdx(hfActivePageIdx);
    docSections = docSections.map((s, idx) => {
      if (idx !== secIdx) return s;
      return {
        ...s,
        page_num_format: fmt,
        page_num_start: start,
        header_footer: {
          ...s.header_footer,
          page_num_format: fmt,
          page_num_start: start ?? s.header_footer.page_num_start
        }
      };
    });
    if (secIdx === 0) {
      hfConfig = { ...hfConfig, page_num_format: fmt, page_num_start: start ?? 1 };
    }
    scheduleSave();
  }

  function updateActiveSectionOrientation(orient: DocOrientation) {
    const sIdx = Math.max(0, Math.min(docSections.length - 1, activeCaretSectionIdx));
    docSections = docSections.map((s, idx) => (idx === sIdx ? { ...s, orientation: orient } : s));
    if (sIdx === 0 || docSections.length <= 1) {
      orientation = orient;
    }
    scheduleSave();
    if (docSections.length > 1) {
      onNotify(`Section ${sIdx + 1} set to ${orient === 'landscape' ? 'Landscape' : 'Portrait'}.`);
    }
  }

  function updateActiveSectionColumns(cols: 1 | 2 | 3) {
    const sIdx = Math.max(0, Math.min(docSections.length - 1, activeCaretSectionIdx));
    docSections = docSections.map((s, idx) => (idx === sIdx ? { ...s, columns: cols } : s));
    if (sIdx === 0 || docSections.length <= 1) {
      columns = cols;
    }
    scheduleSave();
    if (docSections.length > 1) {
      onNotify(`Section ${sIdx + 1} set to ${cols} column${cols > 1 ? 's' : ''}.`);
    }
  }

  function expandHfTokensHtml(rawHtml: string, pIdx: number, total: number, bandCfg: DocHeaderFooter): string {
    const clean = sanitizeHfSlotHtml(rawHtml || '');
    if (!clean) return '';
    const pnMeta = computePageNumberMeta(pIdx, total);
    const loc = dialect === 'en-GB' ? 'en-GB' : 'en-US';
    const now = new Date();
    const today = now.toLocaleDateString(loc, { year: 'numeric', month: 'short', day: 'numeric' });
    const timeStr = now.toLocaleTimeString(loc, { hour: '2-digit', minute: '2-digit' });
    const safeTitle = escapeHtml(docTitle.trim() || 'Untitled Document');
    const safeAuthor = escapeHtml((bandCfg.author || '').trim() || 'Author');
    const safeWc = String(liveWordCount);
    const pgHead = pageHeadingMap[pIdx] || pageHeadingMap[pageHeadingMap.length - 1] || { h1: '', h2: '' };
    const safeChapter = escapeHtml(pgHead.h1 || docTitle.trim() || 'Untitled Document');
    const safeHeading = escapeHtml(pgHead.h2 || pgHead.h1 || docTitle.trim() || 'Untitled Document');

    return clean
      .split(/(<[^>]+>)/g)
      .map((seg) => {
        if (seg.startsWith('<') && seg.endsWith('>')) return seg;
        return seg
          .replace(/\{page\}/gi, escapeHtml(pnMeta.formatted))
          .replace(/\{pages\}/gi, escapeHtml(pnMeta.totalFormatted))
          .replace(/\{date\}/gi, escapeHtml(today))
          .replace(/\{time\}/gi, escapeHtml(timeStr))
          .replace(/\{title\}/gi, safeTitle)
          .replace(/\{author\}/gi, safeAuthor)
          .replace(/\{wordcount\}/gi, safeWc)
          .replace(/\{chapter\}/gi, safeChapter)
          .replace(/\{heading\}/gi, safeHeading);
      })
      .join('');
  }

  function stripHtmlPlain(raw: string): string {
    if (!raw) return '';
    return raw
      .replace(/<\s*(?:br|\/div|\/p)\s*\/?\s*>/gi, ' ')
      .replace(/<[^>]+>/g, '')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function getRenderedHfSlots(zone: 'header' | 'footer', pIdx: number, total: number): { left: string; center: string; right: string } {
    const bandCfg = getEffectiveHfForPage(pIdx, zone);
    const secIdx = getPageSectionIdx(pIdx);
    const secFirstPage = sectionStartPages[secIdx] ?? 0;
    const variant: HfVariant =
      bandCfg.different_first_page && pIdx === secFirstPage
        ? 'first'
        : bandCfg.different_odd_even && (pIdx + 1) % 2 === 0
          ? 'even'
          : 'default';
    const rawL = bandCfg[getHfKey(zone, variant, 'left')] || '';
    const rawC = bandCfg[getHfKey(zone, variant, 'center')] || '';
    const rawR = bandCfg[getHfKey(zone, variant, 'right')] || '';
    let left = expandHfTokensHtml(rawL, pIdx, total, bandCfg);
    let center = expandHfTokensHtml(rawC, pIdx, total, bandCfg);
    let right = expandHfTokensHtml(rawR, pIdx, total, bandCfg);

    const suppressAutoOnFirst = bandCfg.different_first_page && pIdx === secFirstPage;
    const hasExplicitPn = /\{page\}/i.test(`${rawL} ${rawC} ${rawR}`);
    if (bandCfg.show_page_numbers && bandCfg.page_num_position === zone && !suppressAutoOnFirst && !hasExplicitPn) {
      const pnMeta = computePageNumberMeta(pIdx, total);
      const pnStr = escapeHtml(
        pnMeta.format === 'page_x_of_y'
          ? `Page ${pnMeta.formatted} of ${pnMeta.totalFormatted}`
          : pnMeta.formatted
      );
      if (bandCfg.page_num_align === 'left') {
        left = left ? `${left}&nbsp;&nbsp;${pnStr}` : pnStr;
      } else if (bandCfg.page_num_align === 'center') {
        center = center ? `${center}&nbsp;&nbsp;${pnStr}` : pnStr;
      } else {
        right = right ? `${right}&nbsp;&nbsp;${pnStr}` : pnStr;
      }
    }
    return { left, center, right };
  }

  function getHfBandInlineStyle(zone: 'header' | 'footer', bandCfg: DocHeaderFooter = hfConfig): string {
    const ff = sanitizeHfFontFamily(bandCfg.font_family);
    const col = sanitizeCssColor(bandCfg.text_color, '');
    const tint = sanitizeCssColor(zone === 'header' ? bandCfg.header_bg_tint : bandCfg.footer_bg_tint, '');
    const parts = [
      `font-size:${bandCfg.font_size_pt}pt`,
      `font-weight:${bandCfg.bold ? 700 : 400}`,
      `font-style:${bandCfg.italic ? 'italic' : 'normal'}`
    ];
    if (ff) parts.push(`font-family:'${ff}', system-ui, sans-serif`);
    if (col && col !== 'transparent') parts.push(`color:${col}`);
    if (tint && tint !== 'transparent') parts.push(`background:${tint}`);
    return parts.join('; ') + ';';
  }

  function getHfEditBandHeightPx(zone: 'header' | 'footer', bandCfg: DocHeaderFooter = hfConfig): number {
    const edgeIn = zone === 'header' ? bandCfg.header_from_top_in : bandCfg.footer_from_bottom_in;
    const edgePx = Math.round(edgeIn * SCREEN_DPI);
    const logoUrl = zone === 'header' ? bandCfg.header_logo_url : bandCfg.footer_logo_url;
    const logoH = zone === 'header' ? bandCfg.header_logo_height_px || 32 : bandCfg.footer_logo_height_px || 24;
    const marginBase = zone === 'header' ? paperMarginPx.top : paperMarginPx.bottom;
    const contentFloor = edgePx + Math.max(36, logoUrl ? logoH + 14 : 36);
    return Math.max(60, marginBase, contentFloor);
  }

  function updateHfConfig(patch: Partial<DocHeaderFooter>, targetPageIdx = hfActivePageIdx, targetZone: 'header' | 'footer' = hfEditZone ?? 'header') {
    const secIdx = getPageSectionIdx(targetPageIdx);
    const srcIdx = resolveLinkedSectionIdx(secIdx, targetZone);
    const curTarget = docSections[srcIdx]?.header_footer ?? hfConfig;
    const nextCfg: DocHeaderFooter = { ...curTarget, ...patch };

    docSections = docSections.map((s, idx) =>
      idx === srcIdx
        ? {
            ...s,
            page_num_format: patch.page_num_format ?? s.page_num_format,
            page_num_start: idx === 0 && patch.page_num_start !== undefined ? patch.page_num_start : s.page_num_start,
            header_footer: nextCfg
          }
        : s
    );
    if (srcIdx === 0) {
      hfConfig = nextCfg;
      showPageNumbers = hfConfig.show_page_numbers;
      headerText =
        stripHtmlPlain(hfConfig.header_left) ||
        stripHtmlPlain(hfConfig.header_center) ||
        stripHtmlPlain(hfConfig.header_right) ||
        '';
      footerText =
        stripHtmlPlain(hfConfig.footer_left) ||
        stripHtmlPlain(hfConfig.footer_center) ||
        stripHtmlPlain(hfConfig.footer_right) ||
        '';
    }
    scheduleSave();
  }

  function updateHfSlotText(zone: 'header' | 'footer', pIdx: number, slot: HfSlot, value: string) {
    const bandCfg = getEffectiveHfForPage(pIdx, zone);
    const secIdx = getPageSectionIdx(pIdx);
    const secFirstPage = sectionStartPages[secIdx] ?? 0;
    const variant: HfVariant =
      bandCfg.different_first_page && pIdx === secFirstPage
        ? 'first'
        : bandCfg.different_odd_even && (pIdx + 1) % 2 === 0
          ? 'even'
          : 'default';
    const key = getHfKey(zone, variant, slot);
    updateHfConfig({ [key]: sanitizeHfSlotHtml(value) } as Partial<DocHeaderFooter>, pIdx, zone);
  }

  async function enterHeaderFooterMode(zone: 'header' | 'footer', pIdx = 0, slot: HfSlot = 'left') {
    const clampedPage = Math.max(0, Math.min(pageCount - 1, pIdx));
    hfEditZone = zone;
    hfActivePageIdx = clampedPage;
    hfActiveSlot = slot;
    await tick();
    const sel = `[data-hf-slot="${clampedPage}-${zone}-${slot}"]`;
    const el = paperStageEl?.querySelector<HTMLElement>(sel);
    el?.focus();
  }

  function exitHeaderFooterMode() {
    if (hfEditZone === null) return;
    hfEditZone = null;
    hfDragReadout = null;
    scheduleSave();
    void tick().then(() => editorEl?.focus());
  }

  function getActiveHfSlotEl(): HTMLElement | null {
    const zone = hfEditZone ?? 'header';
    const sel = `[data-hf-slot="${hfActivePageIdx}-${zone}-${hfActiveSlot}"]`;
    return paperStageEl?.querySelector<HTMLElement>(sel) ?? null;
  }

  function execHfInline(
    cmd: 'bold' | 'italic' | 'underline' | 'foreColor' | 'fontName' | 'fontSizePt',
    value?: string
  ) {
    const zone = hfEditZone ?? 'header';
    const slotEl = getActiveHfSlotEl();
    const sel = window.getSelection();
    const hasSelInSlot =
      Boolean(slotEl && sel && sel.rangeCount > 0 && !sel.isCollapsed && slotEl.contains(sel.anchorNode));

    if (hasSelInSlot && slotEl && sel) {
      if (cmd === 'fontSizePt' && value) {
        const range = sel.getRangeAt(0);
        const span = document.createElement('span');
        span.style.fontSize = `${Math.max(7, Math.min(28, Number(value) || 10))}pt`;
        try {
          span.appendChild(range.extractContents());
          range.insertNode(span);
        } catch {
          // ignore cross-node split
        }
      } else {
        try {
          document.execCommand(cmd, false, value);
        } catch {
          // ignore unsupported browser command
        }
      }
      const clean = sanitizeHfSlotHtml(slotEl.innerHTML);
      updateHfSlotText(zone, hfActivePageIdx, hfActiveSlot, clean);
      return;
    }

    // No text highlighted -> apply cleanly at band level for the active section
    const activeBand = getEffectiveHfForPage(hfActivePageIdx, zone);
    if (cmd === 'bold') {
      updateHfConfig({ bold: !activeBand.bold }, hfActivePageIdx, zone);
    } else if (cmd === 'italic') {
      updateHfConfig({ italic: !activeBand.italic }, hfActivePageIdx, zone);
    } else if (cmd === 'underline' && slotEl) {
      slotEl.focus();
      try {
        document.execCommand('underline', false);
      } catch {
        // ignore
      }
    } else if (cmd === 'foreColor' && value) {
      const safeCol = sanitizeCssColor(value, '');
      if (safeCol && safeCol !== 'transparent') updateHfConfig({ text_color: safeCol }, hfActivePageIdx, zone);
    } else if (cmd === 'fontName' && value) {
      const safeFf = sanitizeHfFontFamily(value);
      if (safeFf) updateHfConfig({ font_family: safeFf }, hfActivePageIdx, zone);
    } else if (cmd === 'fontSizePt' && value) {
      updateHfConfig({ font_size_pt: Math.max(7, Math.min(18, Number(value) || 10)) }, hfActivePageIdx, zone);
    }
  }

  function insertHfQuickField(token: HfFieldToken) {
    const zone = hfEditZone ?? 'header';
    const bandCfg = getEffectiveHfForPage(hfActivePageIdx, zone);
    const secIdx = getPageSectionIdx(hfActivePageIdx);
    const secFirstPage = sectionStartPages[secIdx] ?? 0;
    const variant: HfVariant =
      bandCfg.different_first_page && hfActivePageIdx === secFirstPage
        ? 'first'
        : bandCfg.different_odd_even && (hfActivePageIdx + 1) % 2 === 0
          ? 'even'
          : 'default';
    const key = getHfKey(zone, variant, hfActiveSlot);
    const slotEl = getActiveHfSlotEl();
    const sel = window.getSelection();
    if (slotEl && sel && sel.rangeCount > 0 && slotEl.contains(sel.anchorNode)) {
      try {
        document.execCommand('insertText', false, token);
        const clean = sanitizeHfSlotHtml(slotEl.innerHTML);
        updateHfSlotText(zone, hfActivePageIdx, hfActiveSlot, clean);
        return;
      } catch {
        // fallback below
      }
    }
    const cur = bandCfg[key] || '';
    const next = cur && !cur.endsWith(' ') && !cur.endsWith('>') ? `${cur} ${token}` : `${cur}${token}`;
    updateHfConfig({ [key]: sanitizeHfSlotHtml(next) } as Partial<DocHeaderFooter>, hfActivePageIdx, zone);
    void tick().then(() => {
      getActiveHfSlotEl()?.focus();
    });
  }

  function applyHfVisualTemplate(tpl: HfVisualTemplate) {
    const zone = hfEditZone ?? 'header';
    const bandCfg = getEffectiveHfForPage(hfActivePageIdx, zone);
    const secIdx = getPageSectionIdx(hfActivePageIdx);
    const secFirstPage = sectionStartPages[secIdx] ?? 0;
    const v: HfVariant =
      bandCfg.different_first_page && hfActivePageIdx === secFirstPage
        ? 'first'
        : bandCfg.different_odd_even && (hfActivePageIdx + 1) % 2 === 0
          ? 'even'
          : 'default';
    const hL = getHfKey('header', v, 'left');
    const hC = getHfKey('header', v, 'center');
    const hR = getHfKey('header', v, 'right');
    const fL = getHfKey('footer', v, 'left');
    const fC = getHfKey('footer', v, 'center');
    const fR = getHfKey('footer', v, 'right');

    if (tpl === 'clear') {
      if (zone === 'header') {
        updateHfConfig({
          [hL]: '',
          [hC]: '',
          [hR]: '',
          header_border: false,
          header_bg_tint: '',
          header_logo_url: ''
        } as Partial<DocHeaderFooter>);
      } else {
        updateHfConfig({
          [fL]: '',
          [fC]: '',
          [fR]: '',
          footer_border: false,
          footer_bg_tint: '',
          footer_logo_url: '',
          show_page_numbers: false
        } as Partial<DocHeaderFooter>);
      }
      return;
    }

    if (tpl === 'letterhead') {
      updateHfConfig({
        [hL]: '<b><span style="font-size: 13pt">{title}</span></b><br /><span style="color: #64748b; font-size: 9pt">{author} · {date}</span>',
        [hC]: '',
        [hR]: '<span style="color: #64748b; font-size: 9pt">Page {page} of {pages}</span>',
        header_border: true,
        header_bg_tint: '',
        header_logo_align: 'left',
        header_from_top_in: 0.3,
        show_page_numbers: false
      } as Partial<DocHeaderFooter>);
      void enterHeaderFooterMode('header', hfActivePageIdx, 'left');
      return;
    }

    if (tpl === 'academic') {
      updateHfConfig({
        [hL]: '<i>{chapter}</i>',
        [hC]: '',
        [hR]: '{page}',
        [fL]: '',
        [fC]: '',
        [fR]: '',
        header_border: true,
        footer_border: false,
        header_bg_tint: '',
        footer_bg_tint: '',
        show_page_numbers: false,
        page_num_format: 'plain'
      } as Partial<DocHeaderFooter>);
      void enterHeaderFooterMode('header', hfActivePageIdx, 'left');
      return;
    }

    if (tpl === 'executive') {
      updateHfConfig({
        [hL]: '<b>{title}</b>',
        [hC]: '',
        [hR]: '{date}',
        [fL]: '{author}',
        [fC]: '',
        [fR]: 'Page {page} of {pages}',
        header_border: false,
        footer_border: false,
        header_bg_tint: '#e2e8f0',
        footer_bg_tint: '#e2e8f0',
        show_page_numbers: true,
        page_num_position: 'footer',
        page_num_align: 'right',
        page_num_format: 'page_x_of_y'
      } as Partial<DocHeaderFooter>);
      void enterHeaderFooterMode('header', hfActivePageIdx, 'left');
      return;
    }

    if (tpl === 'minimal') {
      updateHfConfig({
        [hL]: '',
        [hC]: '<span style="color: #64748b">{title}</span>',
        [hR]: '',
        [fL]: '',
        [fC]: '{page}',
        [fR]: '',
        header_border: false,
        footer_border: false,
        header_bg_tint: '',
        footer_bg_tint: '',
        show_page_numbers: false
      } as Partial<DocHeaderFooter>);
      void enterHeaderFooterMode(zone, hfActivePageIdx, 'center');
    }
  }

  async function handleUploadHfLogo(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) return;
    try {
      const res = await uploadDocumentMedia(file);
      if (!isSafeLocalImgSrc(res.media.url)) return;
      const zone = hfEditZone ?? 'header';
      if (zone === 'header') {
        updateHfConfig({ header_logo_url: res.media.url });
      } else {
        updateHfConfig({ footer_logo_url: res.media.url });
      }
      onNotify(`Inserted ${zone} logo.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Logo upload failed.');
    }
  }

  function startHfEdgeDrag(e: PointerEvent, zone: 'header' | 'footer') {
    e.preventDefault();
    e.stopPropagation();
    const startY = e.clientY;
    const targetPage = hfActivePageIdx;
    const bandCfg = getEffectiveHfForPage(targetPage, zone);
    const startIn = zone === 'header' ? bandCfg.header_from_top_in : bandCfg.footer_from_bottom_in;
    const scale = Math.max(0.25, zoom / 100);
    hfDragReadout = { zone, inches: startIn };

    function onMove(ev: PointerEvent) {
      const deltaPx = (ev.clientY - startY) / scale;
      const deltaIn = (zone === 'header' ? deltaPx : -deltaPx) / SCREEN_DPI;
      const clamped = Math.round(Math.max(0.15, Math.min(1.8, startIn + deltaIn)) * 100) / 100;
      hfDragReadout = { zone, inches: clamped };
      if (zone === 'header') {
        updateHfConfig({ header_from_top_in: clamped }, targetPage, 'header');
      } else {
        updateHfConfig({ footer_from_bottom_in: clamped }, targetPage, 'footer');
      }
    }

    function onUp() {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      hfDragReadout = null;
      scheduleSave();
    }

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
  }

  function detectHfHitFromPointer(e: MouseEvent): { zone: 'header' | 'footer'; pageIdx: number; slot: HfSlot } | null {
    if (!paperStageEl) return null;
    const scale = Math.max(0.25, zoom / 100);
    const sheets = Array.from(paperStageEl.querySelectorAll<HTMLElement>('.paper-sheet'));
    for (let pageIdx = 0; pageIdx < sheets.length; pageIdx++) {
      const sRect = sheets[pageIdx].getBoundingClientRect();
      if (
        e.clientX >= sRect.left &&
        e.clientX <= sRect.right &&
        e.clientY >= sRect.top &&
        e.clientY <= sRect.bottom
      ) {
        const localX = (e.clientX - sRect.left) / scale;
        const localY = (e.clientY - sRect.top) / scale;
        const sheetW = sRect.width / scale;
        const sheetH = sRect.height / scale;
        const innerW = Math.max(60, sheetW - paperMarginPx.left - paperMarginPx.right);
        const relX = (localX - paperMarginPx.left) / innerW;
        const slot: HfSlot = relX > 0.66 ? 'right' : relX > 0.33 ? 'center' : 'left';
        const topBandH = Math.max(46, paperMarginPx.top - 4);
        const botBandH = Math.max(46, paperMarginPx.bottom - 4);
        if (localY <= topBandH) return { zone: 'header', pageIdx, slot };
        if (localY >= sheetH - botBandH) return { zone: 'footer', pageIdx, slot };
        return null;
      }
    }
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
    if (immersiveReaderOpen && e.key === 'Escape') {
      e.preventDefault();
      immersiveReaderOpen = false;
      return;
    }
    if (readMode && e.key === 'Escape') {
      e.preventDefault();
      readMode = false;
      return;
    }
    if (focusMode && e.key === 'Escape') {
      e.preventDefault();
      focusMode = false;
      return;
    }
    if (wordMode !== 'document') return;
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
    } else if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'z' && !e.shiftKey && wordDomUndoStack.length > 0) {
      e.preventDefault();
      applyWordDomUndo();
    } else if (
      (e.ctrlKey || e.metaKey) &&
      !e.altKey &&
      (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z')) &&
      wordDomRedoStack.length > 0
    ) {
      e.preventDefault();
      applyWordDomRedo();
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

  function preparePrintSheet() {
    if (!editorEl) return;
    refreshOutlineAndCounts();
    const cleanHtml = sanitizeDocumentHtml(editorEl.innerHTML);
    const tmp = document.createElement('div');
    tmp.innerHTML = cleanHtml;

    const buckets: Array<{ secIdx: number; breakBefore: boolean; parts: string[] }> = [
      { secIdx: 0, breakBefore: false, parts: [] }
    ];
    let curSecIdx = 0;

    for (const node of Array.from(tmp.childNodes)) {
      if (node.nodeType === Node.ELEMENT_NODE) {
        const el = node as HTMLElement;
        if (el.classList.contains('doc-section-break')) {
          const sid = (el.getAttribute('data-section-id') || '').trim();
          const bt = el.getAttribute('data-break-type') === 'continuous' ? 'continuous' : 'next_page';
          const foundIdx = docSections.findIndex((s) => s.id === sid);
          curSecIdx = foundIdx >= 0 ? foundIdx : Math.min(docSections.length - 1, curSecIdx + 1);
          buckets.push({ secIdx: curSecIdx, breakBefore: bt === 'next_page', parts: [] });
          continue;
        }
        buckets[buckets.length - 1].parts.push(el.outerHTML);
      } else if (node.nodeType === Node.TEXT_NODE && (node.textContent || '').trim()) {
        buckets[buckets.length - 1].parts.push(`<p>${escapeHtml(node.textContent || '')}</p>`);
      }
    }

    printSections = buckets.map((b, bi) => {
      const sec = docSections[b.secIdx] ?? docSections[0];
      const pIdx = sectionStartPages[b.secIdx] ?? bi;
      return {
        id: `${sec?.id || 'sec'}_${bi}`,
        orientation: sec?.orientation ?? orientation,
        columns: sec?.columns ?? columns,
        breakBefore: b.breakBefore,
        headerHtml: getRenderedHfSlots('header', pIdx, Math.max(pageCount, buckets.length)),
        footerHtml: getRenderedHfSlots('footer', pIdx, Math.max(pageCount, buckets.length)),
        hdrCfg: getEffectiveHfForPage(pIdx, 'header'),
        ftrCfg: getEffectiveHfForPage(pIdx, 'footer'),
        bodyHtml: b.parts.join('\n')
      };
    });
  }

  async function handleExport(fmt: DocExportFormat | 'pdf') {
    await persistActiveDocument();
    if (fmt === 'pdf') {
      preparePrintSheet();
      await tick();
      window.print();
      return;
    }
    if (activeDocId === null) return;
    const trackMode = (markupView === 'all' || markupView === 'simple') && trackedChangeCount > 0 ? 'markup' : 'accept';
    const a = document.createElement('a');
    a.href = getDocumentExportUrl(activeDocId, fmt, trackMode);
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

  function parseImgCrop(img: HTMLImageElement): CropInsets {
    const raw = (img.getAttribute('data-crop') || '').trim();
    const parts = raw.split(',').map((x) => Number(x));
    if (parts.length === 4 && parts.every((v) => Number.isFinite(v))) {
      return {
        top: Math.max(0, Math.min(45, Math.round(parts[0]))),
        right: Math.max(0, Math.min(45, Math.round(parts[1]))),
        bottom: Math.max(0, Math.min(45, Math.round(parts[2]))),
        left: Math.max(0, Math.min(45, Math.round(parts[3])))
      };
    }
    return { top: 0, right: 0, bottom: 0, left: 0 };
  }

  function getHfLogoInlineStyle(zone: 'header' | 'footer', cfg: DocHeaderFooter): string {
    const h = zone === 'header' ? (cfg.header_logo_height_px || 32) : (cfg.footer_logo_height_px || 24);
    const op = zone === 'header' ? (cfg.header_logo_opacity ?? 1) : (cfg.footer_logo_opacity ?? 1);
    const wash = zone === 'header' ? Boolean(cfg.header_logo_washout) : Boolean(cfg.footer_logo_washout);
    const behind = zone === 'header' ? Boolean(cfg.header_logo_behind) : Boolean(cfg.footer_logo_behind);
    const bits = [`height:${h}px`, `opacity:${wash ? Math.min(op, 0.55) : op}`];
    if (wash) bits.push('filter:brightness(130%) contrast(65%)');
    if (behind) bits.push('position:relative; z-index:0');
    return bits.join('; ') + ';';
  }

  async function handleHfDropImage(zone: 'header' | 'footer', align: 'left' | 'center' | 'right', file: File) {
    try {
      const res = await uploadDocumentMedia(file);
      if (zone === 'header') {
        updateHfConfig({ header_logo_url: res.media.url, header_logo_align: align });
      } else {
        updateHfConfig({ footer_logo_url: res.media.url, footer_logo_align: align });
      }
      onNotify(`Placed ${zone} logo (${align}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Logo upload failed.');
    }
  }

  function startHfLogoCornerResize(zone: 'header' | 'footer', e: PointerEvent) {
    e.preventDefault();
    e.stopPropagation();
    const startY = e.clientY;
    const baseCfg = getEffectiveHfForPage(hfActivePageIdx, zone);
    const origH = zone === 'header' ? (baseCfg.header_logo_height_px || 32) : (baseCfg.footer_logo_height_px || 24);
    const onMove = (ev: PointerEvent) => {
      const nextH = Math.max(18, Math.min(72, Math.round(origH + (ev.clientY - startY))));
      if (zone === 'header') updateHfConfig({ header_logo_height_px: nextH });
      else updateHfConfig({ footer_logo_height_px: nextH });
    };
    const onUp = () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  }

  function parseImgWidthPct(img: HTMLImageElement): number {
    const dw = Number(img.getAttribute('data-w'));
    if (Number.isFinite(dw) && dw >= 10 && dw <= 100) return Math.round(dw);
    const m = (img.style.width || '').match(/(\d+)%/);
    if (m) return Math.max(10, Math.min(100, Number(m[1])));
    return 70;
  }

  function applyImageVisualAttributes(img: HTMLImageElement) {
    const rot = Number(img.getAttribute('data-rot')) || 0;
    const flipH = img.getAttribute('data-flip-h') === 'true';
    const flipV = img.getAttribute('data-flip-v') === 'true';
    const tfBits: string[] = [];
    if (rot !== 0) tfBits.push(`rotate(${rot}deg)`);
    if (flipH) tfBits.push('scaleX(-1)');
    if (flipV) tfBits.push('scaleY(-1)');
    if (tfBits.length > 0) img.style.transform = tfBits.join(' ');
    else img.style.removeProperty('transform');

    const br = Number(img.getAttribute('data-brightness')) || 100;
    const ct = Number(img.getAttribute('data-contrast')) || 100;
    const flt = (img.getAttribute('data-filter') || 'none').toLowerCase();
    const fltBits: string[] = [];
    if (br !== 100) fltBits.push(`brightness(${br}%)`);
    if (ct !== 100) fltBits.push(`contrast(${ct}%)`);
    if (flt === 'grayscale') fltBits.push('grayscale(100%)');
    else if (flt === 'sepia') fltBits.push('sepia(85%)');
    else if (flt === 'washout') fltBits.push('brightness(130%) contrast(65%) opacity(60%)');
    if (fltBits.length > 0) img.style.filter = fltBits.join(' ');
    else img.style.removeProperty('filter');

    const cs = (img.getAttribute('data-crop-shape') || 'rect').toLowerCase();
    const crop = parseImgCrop(img);
    if (cs === 'circle') img.style.clipPath = 'ellipse(50% 50% at 50% 50%)';
    else if (cs === 'diamond') img.style.clipPath = 'polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)';
    else if (cs === 'hexagon') img.style.clipPath = 'polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%)';
    else if (cs === 'pill') img.style.clipPath = 'inset(0% 0% 0% 0% round 999px)';
    else if (cs === 'triangle') img.style.clipPath = 'polygon(50% 0%, 100% 100%, 0% 100%)';
    else if (cs === 'rounded') img.style.clipPath = 'inset(0% 0% 0% 0% round 16px)';
    else if (crop.top || crop.right || crop.bottom || crop.left) {
      img.style.clipPath = `inset(${crop.top}% ${crop.right}% ${crop.bottom}% ${crop.left}%)`;
    } else {
      img.style.removeProperty('clip-path');
    }
  }

  function selectImageElement(img: HTMLImageElement) {
    const figure = (img.closest('figure') as HTMLElement) || img;
    const r = img.getBoundingClientRect();
    const rawWrap = (figure.getAttribute('data-wrap') || 'top_bottom').toLowerCase();
    const validWraps: ImageWrapMode[] = [
      'inline',
      'square_left',
      'square_right',
      'tight',
      'through',
      'top_bottom',
      'behind',
      'in_front'
    ];
    const wrap: ImageWrapMode = validWraps.includes(rawWrap as ImageWrapMode)
      ? (rawWrap as ImageWrapMode)
      : 'top_bottom';
    const rawFilter = (img.getAttribute('data-filter') || 'none').toLowerCase();
    const filter: WordImageFilter =
      rawFilter === 'grayscale' || rawFilter === 'sepia' || rawFilter === 'washout' ? rawFilter : 'none';
    const rawStyle = (img.getAttribute('data-img-style') || 'none').toLowerCase();
    const imgStyle: WordImageStyle =
      rawStyle === 'rounded' || rawStyle === 'shadow' || rawStyle === 'glass' || rawStyle === 'border'
        ? rawStyle
        : 'none';
    const rawCs = (img.getAttribute('data-crop-shape') || 'rect').toLowerCase();
    const cropShape: WordImageCropShape =
      rawCs === 'rounded' || rawCs === 'circle' || rawCs === 'diamond' || rawCs === 'hexagon' || rawCs === 'pill' || rawCs === 'triangle'
        ? rawCs
        : 'rect';
    const scale = Math.max(0.25, zoom / 100);
    selectedImgToolbar = {
      figure,
      img,
      x: Math.max(14, Math.min(window.innerWidth - 490, r.left)),
      y: r.top > 110 ? r.top - 46 : Math.min(window.innerHeight - 54, r.bottom + 10),
      rect: { left: r.left, top: r.top, width: r.width, height: r.height },
      wrap,
      widthPct: parseImgWidthPct(img),
      widthPx: Number(img.getAttribute('data-w-px')) || Math.max(32, Math.round(r.width / scale)),
      heightPx: Number(img.getAttribute('data-h-px')) || Math.max(32, Math.round(r.height / scale)),
      lockRatio: img.getAttribute('data-lock-ratio') !== 'false',
      rotation: Number(img.getAttribute('data-rot')) || 0,
      flipH: img.getAttribute('data-flip-h') === 'true',
      flipV: img.getAttribute('data-flip-v') === 'true',
      brightness: Number(img.getAttribute('data-brightness')) || 100,
      contrast: Number(img.getAttribute('data-contrast')) || 100,
      filter,
      imgStyle,
      cropShape,
      alt: img.getAttribute('alt') || '',
      link: img.getAttribute('data-link') || '',
      zIndex: Number(figure.getAttribute('data-z')) || (wrap === 'behind' ? 0 : wrap === 'in_front' ? 12 : 2),
      crop: parseImgCrop(img)
    };
  }

  function refreshSelectedImgOverlay() {
    if (!selectedImgToolbar || !editorEl?.contains(selectedImgToolbar.img)) {
      selectedImgToolbar = null;
      showWrapPopover = false;
      return;
    }
    selectImageElement(selectedImgToolbar.img);
  }

  function ensureFigureForSelectedImage(): HTMLElement | null {
    if (!selectedImgToolbar) return null;
    const img = selectedImgToolbar.img;
    let fig = img.closest('figure') as HTMLElement | null;
    if (!fig) {
      fig = document.createElement('figure');
      fig.setAttribute('data-wrap', 'top_bottom');
      fig.setAttribute('data-align', 'center');
      fig.style.textAlign = 'center';
      img.parentNode?.insertBefore(fig, img);
      fig.appendChild(img);
    }
    return fig;
  }

  function updateSelectedImageDimensions(patch: { widthPx?: number; heightPx?: number; lockRatio?: boolean }) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const fig = ensureFigureForSelectedImage();
    const curLock = patch.lockRatio ?? selectedImgToolbar.lockRatio;
    img.setAttribute('data-lock-ratio', curLock ? 'true' : 'false');

    const natRatio =
      img.naturalWidth > 0 && img.naturalHeight > 0
        ? img.naturalWidth / img.naturalHeight
        : selectedImgToolbar.widthPx / Math.max(1, selectedImgToolbar.heightPx);

    let nextW = patch.widthPx !== undefined ? Math.max(32, Math.min(1600, Math.round(patch.widthPx))) : selectedImgToolbar.widthPx;
    let nextH = patch.heightPx !== undefined ? Math.max(32, Math.min(1600, Math.round(patch.heightPx))) : selectedImgToolbar.heightPx;

    if (curLock) {
      if (patch.widthPx !== undefined && patch.heightPx === undefined) {
        nextH = Math.max(24, Math.round(nextW / natRatio));
      } else if (patch.heightPx !== undefined && patch.widthPx === undefined) {
        nextW = Math.max(24, Math.round(nextH * natRatio));
      }
    }

    const usableDocPx = Math.max(120, paperWidthPx - paperMarginPx.left - paperMarginPx.right);
    const pct = Math.max(10, Math.min(100, Math.round((nextW / usableDocPx) * 100)));
    img.setAttribute('data-w', String(pct));
    img.setAttribute('data-w-px', String(nextW));
    img.setAttribute('data-h-px', String(nextH));

    if (fig && selectedImgToolbar.wrap !== 'top_bottom') {
      fig.style.width = `${nextW}px`;
      img.style.width = '100%';
      img.style.height = curLock ? 'auto' : `${nextH}px`;
    } else {
      if (fig) fig.style.removeProperty('width');
      img.style.width = `${nextW}px`;
      img.style.height = curLock ? 'auto' : `${nextH}px`;
    }
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageWrap(mode: ImageWrapMode) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const fig = ensureFigureForSelectedImage();
    if (!fig) return;
    const img = selectedImgToolbar.img;
    const curW = parseImgWidthPct(img);
    const isFloatText = mode === 'square_left' || mode === 'square_right' || mode === 'tight' || mode === 'through' || mode === 'inline';
    const isFreeFloat = mode === 'behind' || mode === 'in_front';
    const nextW = (isFloatText || isFreeFloat) && curW > 68 ? 45 : curW;

    fig.setAttribute('data-wrap', mode);
    if (isFreeFloat) {
      const z = mode === 'behind' ? 0 : 12;
      fig.setAttribute('data-z', String(z));
      fig.style.zIndex = String(z);
      if (!fig.getAttribute('data-x')) {
        fig.setAttribute('data-x', '48');
        fig.style.left = '48px';
      }
      if (!fig.getAttribute('data-y')) {
        fig.setAttribute('data-y', '48');
        fig.style.top = '48px';
      }
      fig.style.width = `${nextW}%`;
      img.setAttribute('data-w', String(nextW));
      img.style.width = '100%';
    } else {
      fig.style.removeProperty('left');
      fig.style.removeProperty('top');
      fig.style.removeProperty('z-index');
      fig.removeAttribute('data-x');
      fig.removeAttribute('data-y');
      if (mode === 'square_right') {
        fig.setAttribute('data-align', 'right');
        fig.style.textAlign = 'right';
        fig.style.width = `${nextW}%`;
        img.setAttribute('data-w', String(nextW));
        img.style.width = '100%';
      } else if (isFloatText) {
        fig.setAttribute('data-align', 'left');
        fig.style.textAlign = 'left';
        fig.style.width = `${nextW}%`;
        img.setAttribute('data-w', String(nextW));
        img.style.width = '100%';
      } else {
        fig.setAttribute('data-align', 'center');
        fig.style.textAlign = 'center';
        fig.style.removeProperty('width');
        img.setAttribute('data-w', String(curW));
        img.style.width = `${curW}%`;
      }
    }
    showWrapPopover = false;
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageLayer(dir: 'front' | 'forward' | 'backward' | 'back') {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const fig = ensureFigureForSelectedImage();
    if (!fig) return;
    const curZ = Number(fig.getAttribute('data-z')) || 2;
    let nextZ = curZ;
    if (dir === 'front') nextZ = 30;
    else if (dir === 'forward') nextZ = Math.min(50, curZ + 2);
    else if (dir === 'backward') nextZ = Math.max(-5, curZ - 2);
    else nextZ = 0;
    fig.setAttribute('data-z', String(nextZ));
    fig.style.zIndex = String(nextZ);
    if (nextZ <= 0 && selectedImgToolbar.wrap === 'in_front') {
      fig.setAttribute('data-wrap', 'behind');
    } else if (nextZ >= 10 && selectedImgToolbar.wrap === 'behind') {
      fig.setAttribute('data-wrap', 'in_front');
    }
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageAlign(al: 'left' | 'center' | 'right') {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const fig = ensureFigureForSelectedImage();
    if (!fig) return;
    fig.setAttribute('data-align', al);
    fig.style.textAlign = al;
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageRotate(deltaDeg: number) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const nextRot = ((selectedImgToolbar.rotation + deltaDeg) % 360 + 360) % 360;
    img.setAttribute('data-rot', String(nextRot));
    applyImageVisualAttributes(img);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageFlip(axis: 'h' | 'v') {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const attr = axis === 'h' ? 'data-flip-h' : 'data-flip-v';
    const nextOn = img.getAttribute(attr) !== 'true';
    if (nextOn) img.setAttribute(attr, 'true');
    else img.removeAttribute(attr);
    applyImageVisualAttributes(img);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageFilter(flt: WordImageFilter) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    if (flt === 'none') img.removeAttribute('data-filter');
    else img.setAttribute('data-filter', flt);
    applyImageVisualAttributes(img);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageAdjust(patch: { brightness?: number; contrast?: number }) {
    if (!selectedImgToolbar) return;
    const img = selectedImgToolbar.img;
    if (patch.brightness !== undefined) {
      img.setAttribute('data-brightness', String(Math.max(40, Math.min(180, Math.round(patch.brightness)))));
    }
    if (patch.contrast !== undefined) {
      img.setAttribute('data-contrast', String(Math.max(40, Math.min(180, Math.round(patch.contrast)))));
    }
    applyImageVisualAttributes(img);
    scheduleSave();
    refreshSelectedImgOverlay();
  }

  function updateSelectedImageStyle(st: WordImageStyle) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    if (st === 'none') img.removeAttribute('data-img-style');
    else img.setAttribute('data-img-style', st);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function updateSelectedImageCropShape(cs: WordImageCropShape) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    if (cs === 'rect') img.removeAttribute('data-crop-shape');
    else img.setAttribute('data-crop-shape', cs);
    applyImageVisualAttributes(img);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function resetSelectedImage() {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    for (const attr of [
      'data-rot',
      'data-flip-h',
      'data-flip-v',
      'data-filter',
      'data-brightness',
      'data-contrast',
      'data-img-style',
      'data-crop-shape',
      'data-crop',
      'data-h-px'
    ]) {
      img.removeAttribute(attr);
    }
    img.style.removeProperty('height');
    applyImageVisualAttributes(img);
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
    onNotify('Reset picture adjustments, crop & rotation.');
  }

  function saveImageAsPicture(img: HTMLImageElement) {
    const src = img.getAttribute('src') || '';
    if (!isSafeLocalImgSrc(src)) return;
    const a = document.createElement('a');
    a.href = src;
    a.download = decodeURIComponent(src.split('/').pop() || 'image.png');
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function copyOrCutSelectedImage(isCut: boolean) {
    if (!selectedImgToolbar) return;
    const fig = selectedImgToolbar.figure;
    try {
      const sel = window.getSelection();
      if (sel) {
        const range = document.createRange();
        range.selectNode(fig);
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand(isCut ? 'cut' : 'copy');
      }
      if (isCut) {
        selectedImgToolbar = null;
        showWrapPopover = false;
        refreshOutlineAndCounts();
        scheduleSave();
      }
      onNotify(isCut ? 'Cut image.' : 'Copied image.');
    } catch {
      onNotify('Clipboard action unavailable.');
    }
  }

  function openImageMetaModal(kind: 'alt' | 'link' | 'size') {
    if (!selectedImgToolbar) return;
    const fig = selectedImgToolbar.figure;
    imgMetaModal = {
      kind,
      altText: selectedImgToolbar.alt,
      linkUrl: selectedImgToolbar.link,
      widthPx: selectedImgToolbar.widthPx,
      heightPx: selectedImgToolbar.heightPx,
      posX: Number(fig.getAttribute('data-x')) || 0,
      posY: Number(fig.getAttribute('data-y')) || 0
    };
  }

  function applyImageMetaModal() {
    if (!imgMetaModal || !selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const fig = ensureFigureForSelectedImage();
    if (imgMetaModal.kind === 'alt') {
      const cleanAlt = imgMetaModal.altText.trim().slice(0, 240);
      if (cleanAlt) img.setAttribute('alt', cleanAlt);
      else img.removeAttribute('alt');
      onNotify('Updated image Alt Text.');
    } else if (imgMetaModal.kind === 'link') {
      const cleanLink = imgMetaModal.linkUrl.trim();
      if (!cleanLink) {
        img.removeAttribute('data-link');
        onNotify('Removed image link.');
      } else if (/^(?:https?:\/\/|mailto:|#)/i.test(cleanLink)) {
        img.setAttribute('data-link', cleanLink.slice(0, 500));
        onNotify('Saved image link.');
      } else {
        onNotify('Use http://, https://, mailto:, or #anchor.');
        return;
      }
    } else if (imgMetaModal.kind === 'size') {
      updateSelectedImageDimensions({
        widthPx: imgMetaModal.widthPx,
        heightPx: imgMetaModal.heightPx
      });
      if (fig && (selectedImgToolbar.wrap === 'behind' || selectedImgToolbar.wrap === 'in_front')) {
        const nx = Math.round(Math.max(-2000, Math.min(2000, imgMetaModal.posX)));
        const ny = Math.round(Math.max(-2000, Math.min(2000, imgMetaModal.posY)));
        fig.setAttribute('data-x', String(nx));
        fig.setAttribute('data-y', String(ny));
        fig.style.left = `${nx}px`;
        fig.style.top = `${ny}px`;
      }
      onNotify('Updated image size & position.');
    }
    imgMetaModal = null;
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
  }

  function startImageHandleResize(handle: 'nw' | 'n' | 'ne' | 'e' | 'se' | 's' | 'sw' | 'w', e: PointerEvent) {
    if (!selectedImgToolbar || !editorEl) return;
    e.preventDefault();
    e.stopPropagation();
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const fig = ensureFigureForSelectedImage();
    const scale = Math.max(0.25, zoom / 100);
    const startX = e.clientX;
    const startY = e.clientY;
    const r0 = img.getBoundingClientRect();
    const startW = Math.max(32, r0.width / scale);
    const startH = Math.max(32, r0.height / scale);
    const natRatio = startW / Math.max(1, startH);
    const isCorner = handle.length === 2;
    const usableDocPx = Math.max(120, paperWidthPx - paperMarginPx.left - paperMarginPx.right);

    function onMove(ev: PointerEvent) {
      const dx = (ev.clientX - startX) / scale;
      const dy = (ev.clientY - startY) / scale;
      const signX = handle.includes('w') ? -1 : handle.includes('e') ? 1 : 0;
      const signY = handle.includes('n') ? -1 : handle.includes('s') ? 1 : 0;

      let nextW = signX !== 0 ? Math.max(32, Math.min(usableDocPx, startW + dx * signX)) : startW;
      let nextH = signY !== 0 ? Math.max(24, Math.min(1200, startH + dy * signY)) : startH;

      // Corner drag locks aspect ratio by default; Shift unlocks
      const lockAspect = isCorner && !ev.shiftKey;
      if (lockAspect) {
        nextH = Math.max(24, nextW / natRatio);
      }

      const wInt = Math.round(nextW);
      const hInt = Math.round(nextH);
      const pct = Math.max(10, Math.min(100, Math.round((wInt / usableDocPx) * 100)));
      imgResizeBadge = `${wInt} × ${hInt}`;

      img.setAttribute('data-w', String(pct));
      img.setAttribute('data-w-px', String(wInt));
      img.setAttribute('data-h-px', String(hInt));
      if (fig && selectedImgToolbar?.wrap !== 'top_bottom') {
        fig.style.width = `${wInt}px`;
        img.style.width = '100%';
        img.style.height = lockAspect ? 'auto' : `${hInt}px`;
      } else {
        if (fig) fig.style.removeProperty('width');
        img.style.width = `${wInt}px`;
        img.style.height = lockAspect ? 'auto' : `${hInt}px`;
      }
      refreshSelectedImgOverlay();
    }

    function onUp() {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      imgResizeBadge = null;
      scheduleSave();
      refreshSelectedImgOverlay();
    }

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
  }

  function startImageRotate(e: PointerEvent) {
    if (!selectedImgToolbar) return;
    e.preventDefault();
    e.stopPropagation();
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const r = img.getBoundingClientRect();
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;

    function onMove(ev: PointerEvent) {
      const rad = Math.atan2(ev.clientY - cy, ev.clientX - cx);
      let deg = Math.round((rad * 180) / Math.PI + 90);
      if (ev.shiftKey) deg = Math.round(deg / 15) * 15;
      deg = ((deg % 360) + 360) % 360;
      imgResizeBadge = `${deg}°`;
      img.setAttribute('data-rot', String(deg));
      applyImageVisualAttributes(img);
      refreshSelectedImgOverlay();
    }

    function onUp() {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      imgResizeBadge = null;
      scheduleSave();
      refreshSelectedImgOverlay();
    }

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
  }

  function startFloatingImageDrag(e: PointerEvent) {
    if (!selectedImgToolbar) return;
    if (selectedImgToolbar.wrap !== 'behind' && selectedImgToolbar.wrap !== 'in_front') return;
    e.preventDefault();
    e.stopPropagation();
    pushWordDomUndo();
    const fig = ensureFigureForSelectedImage();
    if (!fig) return;
    const scale = Math.max(0.25, zoom / 100);
    const startClientX = e.clientX;
    const startClientY = e.clientY;
    const origX = Number(fig.getAttribute('data-x')) || 0;
    const origY = Number(fig.getAttribute('data-y')) || 0;

    function onMove(ev: PointerEvent) {
      const nx = Math.round(origX + (ev.clientX - startClientX) / scale);
      const ny = Math.round(origY + (ev.clientY - startClientY) / scale);
      fig!.setAttribute('data-x', String(nx));
      fig!.setAttribute('data-y', String(ny));
      fig!.style.left = `${nx}px`;
      fig!.style.top = `${ny}px`;
      refreshSelectedImgOverlay();
    }

    function onUp() {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      scheduleSave();
      refreshSelectedImgOverlay();
    }

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
  }

  function applyCropToSelectedImage(crop: CropInsets) {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    const img = selectedImgToolbar.img;
    const { top, right, bottom, left } = crop;
    if (top === 0 && right === 0 && bottom === 0 && left === 0) {
      img.removeAttribute('data-crop');
    } else {
      img.setAttribute('data-crop', `${top},${right},${bottom},${left}`);
    }
    applyImageVisualAttributes(img);
    cropModalOpen = false;
    scheduleSave();
    requestAnimationFrame(() => refreshSelectedImgOverlay());
    onNotify('Applied non-destructive crop.');
  }

  function deleteSelectedImage() {
    if (!selectedImgToolbar) return;
    pushWordDomUndo();
    selectedImgToolbar.figure.remove();
    selectedImgToolbar = null;
    showWrapPopover = false;
    refreshOutlineAndCounts();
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

  async function sendOutlineToSlides() {
    if (!editorEl) return;
    await persistActiveDocument();
    const title = (docTitle || 'Untitled Document').trim();
    const builtSlides: SlideData[] = [];

    // Slide 1: Cover Slide
    const firstP = Array.from(editorEl.querySelectorAll('p'))
      .map((p) => (p.textContent || '').trim())
      .find((t) => t.length > 0 && t.length <= 160);
    builtSlides.push({
      id: `ws_cover_${Date.now().toString(36)}`,
      layout: 'title',
      heading: title,
      subheading: firstP && firstP !== title ? firstP : `Outline from "${title}"`,
      body: '',
      body_right: '',
      image_filename: '',
      notes: `Generated from Juno Word document "${title}".`,
      transition: 'fade'
    });

    // Walk top-level children grouping H1/H2/H3 + paragraphs & bullet lists into slides
    let curHeading = '';
    let curSub = '';
    let curBullets: string[] = [];

    const flushSlide = () => {
      if (!curHeading && curBullets.length === 0) return;
      const chunks: string[][] = [];
      if (curBullets.length <= 6) {
        chunks.push(curBullets);
      } else {
        for (let i = 0; i < curBullets.length; i += 6) {
          chunks.push(curBullets.slice(i, i + 6));
        }
      }
      chunks.forEach((chunk, ci) => {
        builtSlides.push({
          id: `ws_${builtSlides.length}_${Math.random().toString(36).slice(2, 6)}`,
          layout: 'title_body',
          heading: ci === 0 ? (curHeading || `Section ${builtSlides.length}`) : `${curHeading || 'Continued'} (${ci + 1})`,
          subheading: ci === 0 ? curSub : '',
          body: chunk.join('\n'),
          body_right: '',
          image_filename: '',
          notes: '',
          transition: 'fade'
        });
      });
      curHeading = '';
      curSub = '';
      curBullets = [];
    };

    for (const child of Array.from(editorEl.children) as HTMLElement[]) {
      if (
        child.classList.contains('doc-section-break') ||
        child.classList.contains('juno-toc') ||
        child.classList.contains('juno-lof')
      ) {
        continue;
      }
      const tag = child.tagName.toUpperCase();
      if (tag === 'H1' || tag === 'H2' || tag === 'H3') {
        const txt = (child.textContent || '').trim();
        if (!txt) continue;
        if (curHeading || curBullets.length > 0) flushSlide();
        curHeading = txt.slice(0, 110);
        curSub = tag === 'H3' ? 'Sub-section' : '';
      } else if (tag === 'UL' || tag === 'OL') {
        for (const li of Array.from(child.querySelectorAll('li'))) {
          const lt = (li.textContent || '').trim();
          if (lt) curBullets.push(lt.slice(0, 200));
        }
      } else if (tag === 'P' || tag === 'BLOCKQUOTE') {
        const pt = (child.textContent || '').trim();
        if (pt && pt !== firstP) {
          curBullets.push(pt.slice(0, 220));
        }
      }
    }
    flushSlide();

    if (builtSlides.length === 1) {
      const plainLines = extractEditorSegments(editorEl)
        .text.split(/\n+/)
        .map((s) => s.trim())
        .filter(Boolean);
      if (plainLines.length > 0) {
        builtSlides.push({
          id: `ws_body_${Date.now().toString(36)}`,
          layout: 'title_body',
          heading: title,
          subheading: '',
          body: plainLines.slice(0, 6).join('\n'),
          body_right: '',
          image_filename: '',
          notes: '',
          transition: 'fade'
        });
      }
    }

    try {
      const res = await createDeck({
        title,
        dialect,
        theme_preset: 'juno_night',
        slides: builtSlides
      });
      try {
        sessionStorage.setItem('juno_open_deck_id', String(res.deck.id));
      } catch {
        // ignore storage errors
      }
      onNotify(`Sent outline to Slides ("${res.deck.title}" · ${res.deck.slide_count} slides).`);
      window.dispatchEvent(new CustomEvent('juno:navigate-studio', { detail: { page: 'slides' } }));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not send outline to Slides.');
    }
  }

  onMount(() => {
    void (async () => {
      try {
        const res = await listDocuments();
        documents = res.documents;
        let pendingId: number | null = null;
        try {
          const raw = sessionStorage.getItem('juno_open_doc_id');
          if (raw) {
            sessionStorage.removeItem('juno_open_doc_id');
            const parsed = Number(raw);
            if (Number.isFinite(parsed)) pendingId = parsed;
          }
        } catch {
          // ignore
        }
        const targetDoc = pendingId !== null ? documents.find((d) => d.id === pendingId) : null;
        if (targetDoc) await selectDocument(targetDoc);
        else if (documents.length > 0) await selectDocument(documents[0]);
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
    window.removeEventListener('pointermove', handleTableColResizeMove);
    window.removeEventListener('pointerup', handleTableColResizeUp);
    if (saveTimer) clearTimeout(saveTimer);
    if (grammarTimer) clearTimeout(grammarTimer);
    if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
  });
</script>

<svelte:window onkeydown={handleStudioKeydown} onbeforeprint={preparePrintSheet} />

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
        onclick={() => void switchWordMode('document')}
      >Document</button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'storyboard'}
        class="wm-tab"
        class:active={wordMode === 'storyboard'}
        onclick={() => void switchWordMode('storyboard')}
      >Storyboard{storyboardGraph.scenes.length > 0 ? ` (${storyboardGraph.scenes.length})` : ''}</button>
      <button
        type="button"
        role="tab"
        aria-selected={wordMode === 'songwriting'}
        class="wm-tab"
        class:active={wordMode === 'songwriting'}
        title="Songwriting (Versh Mode) — chords, rhymes, voice memos"
        onclick={() => void switchWordMode('songwriting')}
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
  <input bind:this={hfLogoInputEl} type="file" accept="image/png,image/jpeg,image/webp,image/gif" class="hidden-file" onchange={handleUploadHfLogo} />

  {#if wordMode === 'songwriting'}
    <WordSongwritingMode {onNotify} />
  {/if}
  <div class="word-body" class:hidden-for-storyboard={wordMode === 'songwriting'}>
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
                  {@const linkedNodes = linkedStoryboardNodesForHeading(item)}
                  <div class="outline-row">
                    <button
                      type="button"
                      class="outline-item inner-fill"
                      style="padding-left: {10 + (item.level - 1) * 14}px;"
                      onclick={() => jumpToHeading(item.id)}
                    >
                      <span class="o-lvl">H{item.level}</span>
                      <span class="o-txt">{item.text}</span>
                    </button>
                    {#if linkedNodes.length > 0}
                      <button
                        type="button"
                        class="outline-sb-pill"
                        title="Jump to Storyboard: {linkedNodes[0].title}"
                        onclick={() => openStoryboardForNode(linkedNodes[0].id)}
                      >
                        ◈ {linkedNodes.length > 1 ? linkedNodes.length : ''}
                      </button>
                    {/if}
                  </div>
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
            {activeFormats}
            {inTable}
            selectedImageState={selectedImageRibbonState}
            {forcePictureTabNonce}
            {pageSize}
            {margins}
            {customMargins}
            orientation={activeLayoutSection?.orientation ?? orientation}
            {paperStyle}
            {lineSpacing}
            {paraSpaceAfterPx}
            columns={activeLayoutSection?.columns ?? columns}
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
            {outlineViewOpen}
            {autoHyphenation}
            keepWithNext={activeKeepWithNext}
            keepLinesTogether={activeKeepLines}
            widowOrphanControl={activeWidowControl}
            tableRepeatHeader={activeTableRepeatHeader}
            {trackChangesOn}
            {trackedChangeCount}
            {markupView}
            hasSelectedTrackedChange={selectedTrackedEl !== null}
            {dialect}
            {showRuler}
            {showGridlines}
            {docViewMode}
            {immersiveReaderOpen}
            {splitViewOpen}
            {zoom}
            {citationStyle}
            {viewLayout}
            {focusMode}
            {leftSidebarOpen}
            {rightInspectorOpen}
            activeSectionNum={activeCaretSectionIdx + 1}
            totalSections={docSections.length}
            styleSet={docStyleSet}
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
            onSendOutlineToSlides={sendOutlineToSlides}
            onOpenMailMerge={() => (showMailMergeModal = true)}
            onOpenCompare={() => {
              void refreshVersions();
              showCompareModal = true;
            }}
            onExec={execFormat}
            onFontFamily={(f) => {
              fontFamily = f;
              execFormat('fontName', f);
            }}
            onFontSize={applyFontSize}
            onApplyStylePreset={applyStylePreset}
            onStyleChipContextMenu={openStyleChipContextMenu}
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
            onInsertQuickTable={insertQuickTable}
            onTableStyle={(s) => (tableStyle = s)}
            onTableRowAdd={() => mutateCurrentTable('addRow')}
            onTableColAdd={() => mutateCurrentTable('addCol')}
            onTableRowDel={() => mutateCurrentTable('delRow')}
            onTableMergeRight={() => mergeTableCellRight()}
            onTableSplitCell={() => splitTableCell()}
            onTableCellFill={(hex) => setTableCellFill(hex)}
            onTableToggleRepeatHeader={() => toggleTableRepeatHeader()}
            onTableSort={(mode) => sortActiveTableColumn(mode)}
            onTableFormula={(expr) => insertTableFormula(expr)}
            onTableRecalc={() => recalculateTableFormulas()}
            onTableDelete={() => mutateCurrentTable('delTable')}
            onUploadImage={() => mediaInputEl?.click()}
            onOpenGallery={openGalleryModal}
            onOpenShapeBar={() => (showShapeBar = !showShapeBar)}
            onOpenSmartArtBar={() => (showSmartArtBar = !showSmartArtBar)}
            onOpenChartBar={openChartBuilder}
            onInsertCanvasSnapshot={() => void insertCanvasSnapshot()}
            onOpenEquationBar={() => (showEquationBar = !showEquationBar)}
            onOpenCodeBar={() => (showCodeBar = !showCodeBar)}
            onOpenIconPicker={() => (showIconPicker = true)}
            onOpenQuickInsert={() => openWordQuickInsert(false)}
            onOpenQuickPartsBar={() => (showQuickPartsBar = !showQuickPartsBar)}
            onOpenWordArtBar={() => (showWordArtBar = !showWordArtBar)}
            onToggleDropCap={toggleDropCapOnCaret}
            onDropCapMode={applyDropCapMode}
            onInsertSignatureLine={insertSignatureLine}
            onOpenBookmarkBar={() => (showBookmarkBar = !showBookmarkBar)}
            onOpenCrossRefBar={() => {
              refreshOutlineAndCounts();
              showCrossRefBar = !showCrossRefBar;
            }}
            onOpenCoverPageBar={() => (showCoverPageBar = !showCoverPageBar)}
            onInsertBlankPage={insertBlankPage}
            onOpenDateTimeBar={() => (showDateTimeBar = !showDateTimeBar)}
            onInsertTextBox={insertFloatingTextBox}
            onToggleFormattingMarks={() => (showFormattingMarks = !showFormattingMarks)}
            onPageBorder={(b) => (pageBorder = b)}
            onToggleLineNumbers={() => (showLineNumbers = !showLineNumbers)}
            onToggleReadMode={toggleReadMode}
            onToggleOutlineView={toggleOutlineView}
            onToggleKeepWithNext={() => toggleParaPagination('data-keep-next')}
            onToggleKeepLines={() => toggleParaPagination('data-keep-lines')}
            onToggleWidowControl={() => toggleParaPagination('data-widow-ctrl')}
            onOpenLink={() => (showLinkBar = !showLinkBar)}
            onInsertPageBreak={() => insertHtmlAtCaret('<hr class="juno-page-break" data-page-break="true" /><p><br></p>')}
            onInsertSectionBreak={insertSectionBreak}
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
            onWatermark={(txt) => {
              watermarkText = txt;
              hfConfig = { ...hfConfig, watermark_text: txt };
              scheduleSave();
            }}
            onPageSize={(s) => {
              pageSize = s;
              scheduleSave();
            }}
            onOrientation={updateActiveSectionOrientation}
            onMargins={(m) => {
              margins = m;
              scheduleSave();
            }}
            onCustomMargins={(cm) => {
              customMargins = cm;
              margins = 'custom';
              scheduleSave();
            }}
            onColumns={updateActiveSectionColumns}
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
            onInsertToc={() => insertTableOfContents('classic')}
            onInsertTocTemplate={(tpl) => insertTableOfContents(tpl)}
            onSetTocLevel={setParagraphTocLevel}
            onRefreshToc={refreshTableOfContents}
            onInsertCaption={insertAutoCaptionForContext}
            onInsertListOfFigures={insertOrRefreshListOfFigures}
            onRefreshListOfFigures={insertOrRefreshListOfFigures}
            onOpenFootnote={() => (showFootnoteBar = !showFootnoteBar)}
            onOpenEndnote={() => (showEndnoteBar = !showEndnoteBar)}
            onNavigateFootnote={navigateFootnote}
            onShowNotes={showNotesToggle}
            onOpenCitations={() => (showCitationsBar = !showCitationsBar)}
            onOpenManageSources={() => (showManageSourcesModal = true)}
            onCitationStyleChange={(st) => (citationStyle = st)}
            onInsertBibliography={insertBibliographyBlock}
            onMarkIndexEntry={markIndexEntry}
            onInsertIndex={insertIndexBlock}
            onUpdateIndex={updateIndexBlock}
            onMarkAuthority={markAuthorityCitation}
            onInsertToa={insertToaBlock}
            onUpdateToa={updateToaBlock}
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
            onMarkupViewChange={(v) => (markupView = v)}
            onAcceptOneChange={acceptOneTrackedChange}
            onRejectOneChange={rejectOneTrackedChange}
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
            onToggleGridlines={() => (showGridlines = !showGridlines)}
            onDocViewMode={setDocViewMode}
            onToggleImmersiveReader={toggleImmersiveReader}
            onZoomPreset={applyZoomPreset}
            onZoomChange={(z) => (zoom = Math.max(50, Math.min(200, z)))}
            onToggleSplitView={toggleSplitView}
            onViewLayout={(v) => {
              viewLayout = v;
              if (v === 'side_by_side') docViewMode = 'print';
            }}
            onToggleFocus={() => (focusMode = !focusMode)}
            onToggleLeftSidebar={() => (leftSidebarOpen = !leftSidebarOpen)}
            onToggleRightInspector={() => (rightInspectorOpen = !rightInspectorOpen)}
            onImageWrap={updateSelectedImageWrap}
            onImageLayer={updateSelectedImageLayer}
            onImageAlign={updateSelectedImageAlign}
            onImageRotate={updateSelectedImageRotate}
            onImageFlip={updateSelectedImageFlip}
            onImageFilter={updateSelectedImageFilter}
            onImageAdjust={updateSelectedImageAdjust}
            onImageReset={resetSelectedImage}
            onImageStyle={updateSelectedImageStyle}
            onImageOpenCrop={() => (cropModalOpen = true)}
            onImageCropShape={updateSelectedImageCropShape}
            onImageDimensions={updateSelectedImageDimensions}
          />
          {#if hfEditZone !== null}
            <HeaderFooterRibbon
              activeZone={hfEditZone}
              activeVariantLabel={getHfBandLabel(hfEditZone, hfActivePageIdx)}
              sectionNumber={activeHfSectionIdx + 1}
              totalSections={docSections.length}
              linkToPrevious={hfEditZone === 'header' ? Boolean(activeHfSection?.link_header_prev) : Boolean(activeHfSection?.link_footer_prev)}
              sectionPageNumFormat={activeHfSection?.page_num_format ?? hfConfig.page_num_format}
              sectionPageNumStart={activeHfSection?.page_num_start ?? (activeHfSectionIdx === 0 ? hfConfig.page_num_start : null)}
              config={getEffectiveHfForPage(hfActivePageIdx, hfEditZone)}
              onChange={(patch) => updateHfConfig(patch, hfActivePageIdx, hfEditZone ?? 'header')}
              onSwitchZone={(z) => void enterHeaderFooterMode(z, hfActivePageIdx, hfActiveSlot)}
              onToggleLinkToPrevious={toggleLinkToPrevious}
              onSectionNumberingChange={updateSectionNumbering}
              onExecInline={execHfInline}
              onInsertField={insertHfQuickField}
              onApplyTemplate={applyHfVisualTemplate}
              onUploadLogo={() => hfLogoInputEl?.click()}
              onPickGalleryLogo={() => {
                galleryPickTarget = hfEditZone === 'footer' ? 'hf_footer' : 'hf_header';
                void openGalleryModal();
              }}
              onClearLogo={() => {
                if (hfEditZone === 'footer') updateHfConfig({ footer_logo_url: '' }, hfActivePageIdx, 'footer');
                else updateHfConfig({ header_logo_url: '' }, hfActivePageIdx, 'header');
              }}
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
            {#if outlineItems.length === 0 && figureItems.length === 0 && bookmarksList.length === 0}
              <span class="tc-lbl">Add headings, figures, tables, or bookmarks first.</span>
            {:else}
              <div class="bm-chips">
                {#each outlineItems as h (h.id)}
                  <button type="button" class="bm-chip inner-fill" onclick={() => insertCrossReference('heading', h.id, h.text)}>
                    H{h.level}: {h.text.slice(0, 28)}
                  </button>
                {/each}
                {#each figureItems as fg (fg.id)}
                  <button type="button" class="bm-chip inner-fill" onclick={() => insertCrossReference('figure', fg.id, fg.label)}>
                    {fg.label.toLowerCase().startsWith('table') ? '⊞' : '🖼'} {fg.label}
                  </button>
                {/each}
                {#each bookmarksList as bm (bm.href)}
                  <button
                    type="button"
                    class="bm-chip inner-fill"
                    onclick={() => {
                      insertHtmlAtCaret(`<a class="doc-bookmark" href="${escapeHtml(bm.href)}">See ${escapeHtml(bm.label)}</a> `);
                      showCrossRefBar = false;
                    }}
                  >
                    🔖 {bm.label}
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
              <option value="circle">Circle / Oval</option>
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
        {#if showSmartArtBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <select class="mb-sel inner-fill" bind:value={smartArtKind} aria-label="SmartArt template">
              <option value="process">Process Flow</option>
              <option value="cycle">Cycle Loop</option>
              <option value="hierarchy">Hierarchy Tree</option>
              <option value="list">Structured List</option>
            </select>
            <input
              type="text"
              class="mb-inp inner-fill eq-inp"
              bind:value={smartArtItems}
              placeholder="Comma-separated steps (e.g. Plan, Build, Test, Ship)…"
            />
            <button type="button" class="orange-pop-cta mb-cta" onclick={confirmInsertSmartArt}>Insert SmartArt</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showSmartArtBar = false)}>×</button>
          </div>
        {/if}
        {#if showQuickPartsBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <div class="bm-chips">
              <button type="button" class="bm-chip inner-fill" onclick={() => insertQuickPart('author')}>Author</button>
              <button type="button" class="bm-chip inner-fill" onclick={() => insertQuickPart('title')}>Document Title</button>
              <button type="button" class="bm-chip inner-fill" onclick={() => insertQuickPart('date')}>Current Date</button>
              <button type="button" class="bm-chip inner-fill" onclick={() => insertQuickPart('wordcount')}>Word Count</button>
              {#each savedQuickParts as qp (qp.id)}
                <button type="button" class="bm-chip inner-fill" onclick={() => insertQuickPart('custom', qp)} title={qp.text}>
                  ✦ {qp.title}
                </button>
              {/each}
            </div>
            <input type="text" class="mb-inp inner-fill cit-sm" bind:value={quickPartCustomTitle} placeholder="Snippet name…" />
            <input type="text" class="mb-inp inner-fill" bind:value={quickPartCustomText} placeholder="Reusable snippet text…" />
            <button type="button" class="mb-btn inner-fill" onclick={saveCustomQuickPart}>+ Save Snippet</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showQuickPartsBar = false)}>×</button>
          </div>
        {/if}
        {#if showWordArtBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar">
            <select class="mb-sel inner-fill" bind:value={wordArtPreset} aria-label="WordArt preset">
              <option value="editorial">Editorial Serif</option>
              <option value="gradient">Accent Gradient</option>
              <option value="outline">Architectural Outline</option>
              <option value="glass">Liquid Glass Banner</option>
            </select>
            <input type="text" class="mb-inp inner-fill eq-inp" bind:value={wordArtText} placeholder="WordArt headline text…" />
            <button type="button" class="orange-pop-cta mb-cta" onclick={confirmInsertWordArt}>Insert WordArt</button>
            <button type="button" class="mb-btn inner-fill" onclick={() => (showWordArtBar = false)}>×</button>
          </div>
        {/if}
        {#if showChartBar && wordMode !== 'storyboard'}
          <div class="micro-bar hairline-b no-print wrap-bar chart-bar">
            <select class="mb-sel inner-fill" bind:value={chartType} aria-label="Chart type">
              <option value="bar">Bar Chart</option>
              <option value="line">Line Chart</option>
              <option value="pie">Pie Chart</option>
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
              <option value="Chicago">Chicago</option>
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
        <div class="desk-host" class:hidden-for-storyboard={wordMode === 'storyboard' || outlineViewOpen}>
          {#if showRuler && !focusMode}
            <WordRulers
              {paperWidthPx}
              {paperMinHeightPx}
              {zoom}
              screenDpi={SCREEN_DPI}
              marginPx={paperMarginPx}
              indents={activeParaIndents ?? indents}
              tabStops={activeParaTabStops}
              {customMargins}
              {rulerInches}
              {usableWidthIn}
              unit={rulerUnit}
              hasParaSelection={activeParaEl !== null}
              onUnitChange={(u) => (rulerUnit = u)}
              onUpdateIndents={applyRulerIndents}
              onUpdateTabStops={applyRulerTabStops}
              onUpdateMargins={(next) => {
                customMargins = next;
                margins = 'custom';
                scheduleSave();
              }}
            />
          {/if}

          <!-- Split Window Top Reference Pane (Independent Scroll) -->
          {#if splitViewOpen && wordMode === 'document'}
            <div class="split-ref-pane hairline-b no-print" aria-label="Split reference pane">
              <div class="split-ref-bar hairline-b">
                <span>Split Reference View</span>
                <div class="split-ref-acts">
                  <button
                    type="button"
                    class="mb-btn inner-fill"
                    onclick={() => {
                      if (editorEl) splitHtmlSnapshot = sanitizeDocumentHtml(editorEl.innerHTML);
                    }}
                    title="Sync reference pane with latest edits"
                  >↻ Sync</button>
                  <button type="button" class="mb-btn inner-fill" onclick={() => (splitViewOpen = false)} title="Close split view">×</button>
                </div>
              </div>
              <div class="split-ref-body paper-white">
                {@html splitHtmlSnapshot}
              </div>
            </div>
          {/if}

          <!-- Safe Block-Scroll Desk: margin: 0 auto + exact scaled bounding box (ZERO left-edge clipping!) -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="paper-scroll"
            class:is-drop-target={isPaperDropActive}
            class:view-web={docViewMode === 'web'}
            class:view-draft={docViewMode === 'draft'}
            class:show-gridlines={showGridlines}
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
                <!-- Discrete Paginated Sheet Underlays (Mixed Portrait/Landscape, Shadows, Per-Section Header/Footer & Numbering) -->
                <div class="page-sheets-backdrop" aria-hidden="true">
                  {#each Array.from({ length: pageCount }, (_, i) => i) as pIdx}
                    {@const pDim = getPageDimensions(pIdx)}
                    {@const pHdrCfg = getEffectiveHfForPage(pIdx, 'header')}
                    {@const pFtrCfg = getEffectiveHfForPage(pIdx, 'footer')}
                    {@const hdrSlots = getRenderedHfSlots('header', pIdx, pageCount)}
                    {@const ftrSlots = getRenderedHfSlots('footer', pIdx, pageCount)}
                    <div
                      class="paper-sheet page-card border-{pageBorder}"
                      class:paper-white={paperStyle === 'print_white'}
                      class:paper-sepia={paperStyle === 'sepia'}
                      class:paper-dark={paperStyle === 'dark'}
                      style="width: {pDim.widthPx}px; height: {pDim.heightPx}px; background: {resolvedPaperBg}; margin: 0 auto;"
                    >
                      {#if (customMargins.gutter_in ?? 0) > 0}
                        {@const gutterPx = Math.round((customMargins.gutter_in ?? 0) * SCREEN_DPI)}
                        {@const isEvenMirrored = Boolean(customMargins.mirror_margins) && (pIdx + 1) % 2 === 0}
                        <div
                          class="page-gutter-band no-print"
                          class:on-right={isEvenMirrored}
                          style="width: {gutterPx}px;"
                          title="Binding Gutter ({(customMargins.gutter_in ?? 0).toFixed(2)}&quot;{customMargins.mirror_margins ? (isEvenMirrored ? ' · Even Inside' : ' · Odd Inside') : ''})"
                        ></div>
                      {/if}
                      {#if docSections.length > 1 && pDim.orientation !== orientation}
                        <span class="page-orient-pill no-print">
                          Section {getPageSectionIdx(pIdx) + 1} · {pDim.orientation === 'landscape' ? 'Landscape' : 'Portrait'}
                        </span>
                      {/if}
                      {#if watermarkText.trim()}
                        <div class="page-watermark">{watermarkText}</div>
                      {/if}
                      {#if hfEditZone === null && (hdrSlots.left || hdrSlots.center || hdrSlots.right || isSafeLocalImgSrc(pHdrCfg.header_logo_url))}
                        {@const hLogoOk = isSafeLocalImgSrc(pHdrCfg.header_logo_url)}
                        <div
                          class="paper-header-band"
                          class:has-rule={pHdrCfg.header_border}
                          class:has-tint={Boolean(sanitizeCssColor(pHdrCfg.header_bg_tint, ''))}
                          style="top: {Math.round(pHdrCfg.header_from_top_in * SCREEN_DPI)}px; padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px; {getHfBandInlineStyle('header', pHdrCfg)}"
                        >
                          <div class="hf-col left">
                            {#if hLogoOk && pHdrCfg.header_logo_align === 'left'}
                              <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                            {/if}
                            {#if hdrSlots.left}<span class="hf-rich-out">{@html hdrSlots.left}</span>{/if}
                          </div>
                          <div class="hf-col center">
                            {#if hLogoOk && pHdrCfg.header_logo_align === 'center'}
                              <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                            {/if}
                            {#if hdrSlots.center}<span class="hf-rich-out">{@html hdrSlots.center}</span>{/if}
                          </div>
                          <div class="hf-col right">
                            {#if hdrSlots.right}<span class="hf-rich-out">{@html hdrSlots.right}</span>{/if}
                            {#if hLogoOk && pHdrCfg.header_logo_align === 'right'}
                              <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                            {/if}
                          </div>
                        </div>
                      {/if}
                      {#if hfEditZone === null && (ftrSlots.left || ftrSlots.center || ftrSlots.right || isSafeLocalImgSrc(pFtrCfg.footer_logo_url))}
                        {@const fLogoOk = isSafeLocalImgSrc(pFtrCfg.footer_logo_url)}
                        <div
                          class="paper-footer-band"
                          class:has-rule={pFtrCfg.footer_border}
                          class:has-tint={Boolean(sanitizeCssColor(pFtrCfg.footer_bg_tint, ''))}
                          style="bottom: {Math.round(pFtrCfg.footer_from_bottom_in * SCREEN_DPI)}px; padding-left:{paperMarginPx.left}px; padding-right:{paperMarginPx.right}px; {getHfBandInlineStyle('footer', pFtrCfg)}"
                        >
                          <div class="hf-col left">
                            {#if fLogoOk && pFtrCfg.footer_logo_align === 'left'}
                              <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                            {/if}
                            {#if ftrSlots.left}<span class="hf-rich-out">{@html ftrSlots.left}</span>{/if}
                          </div>
                          <div class="hf-col center">
                            {#if fLogoOk && pFtrCfg.footer_logo_align === 'center'}
                              <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                            {/if}
                            {#if ftrSlots.center}<span class="hf-rich-out">{@html ftrSlots.center}</span>{/if}
                          </div>
                          <div class="hf-col right">
                            {#if ftrSlots.right}<span class="hf-rich-out">{@html ftrSlots.right}</span>{/if}
                            {#if fLogoOk && pFtrCfg.footer_logo_align === 'right'}
                              <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                            {/if}
                          </div>
                        </div>
                      {/if}
                    </div>
                  {/each}
                </div>

                <!-- Interactive Per-Page Header & Footer Double-Click Zones + In-Place MS-Word Editors -->
                <div class="page-hf-overlay no-print">
                  {#each Array.from({ length: pageCount }, (_, i) => i) as pIdx}
                    {@const pDim = getPageDimensions(pIdx)}
                    {@const pHdrCfg = getEffectiveHfForPage(pIdx, 'header')}
                    {@const pFtrCfg = getEffectiveHfForPage(pIdx, 'footer')}
                    {@const pSecIdx = getPageSectionIdx(pIdx)}
                    {@const pSecFirst = sectionStartPages[pSecIdx] ?? 0}
                    {@const hdrVariant = pHdrCfg.different_first_page && pIdx === pSecFirst ? 'first' : (pHdrCfg.different_odd_even && (pIdx + 1) % 2 === 0 ? 'even' : 'default')}
                    {@const ftrVariant = pFtrCfg.different_first_page && pIdx === pSecFirst ? 'first' : (pFtrCfg.different_odd_even && (pIdx + 1) % 2 === 0 ? 'even' : 'default')}
                    {@const pnMeta = computePageNumberMeta(pIdx, pageCount)}
                    {@const topBandH = Math.max(46, paperMarginPx.top - 4)}
                    {@const botBandH = Math.max(46, paperMarginPx.bottom - 4)}
                    <div
                      class="hf-page-frame"
                      class:paper-white={paperStyle === 'print_white'}
                      class:paper-sepia={paperStyle === 'sepia'}
                      class:paper-dark={paperStyle === 'dark'}
                      style="width: {pDim.widthPx}px; height: {pDim.heightPx}px; margin: 0 auto;"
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
                        {@const hBandH = getHfEditBandHeightPx('header', pHdrCfg)}
                        {@const fBandH = getHfEditBandHeightPx('footer', pFtrCfg)}
                        {@const hLogoOk = isSafeLocalImgSrc(pHdrCfg.header_logo_url)}
                        {@const fLogoOk = isSafeLocalImgSrc(pFtrCfg.footer_logo_url)}
                        <!-- Active Header In-Place Rich Editor -->
                        <div
                          class="hf-edit-band is-header"
                          class:is-focused={hfEditZone === 'header' && hfActivePageIdx === pIdx}
                          class:has-rule={pHdrCfg.header_border}
                          style="min-height: {hBandH}px; padding: {Math.round(pHdrCfg.header_from_top_in * SCREEN_DPI)}px {paperMarginPx.right}px 8px {paperMarginPx.left}px;"
                        >
                          <div
                            class="hf-slots-row"
                            class:has-tint={Boolean(sanitizeCssColor(pHdrCfg.header_bg_tint, ''))}
                            style={getHfBandInlineStyle('header', pHdrCfg)}
                          >
                            <div class="hf-slot-cell left">
                              {#if hLogoOk && pHdrCfg.header_logo_align === 'left'}
                                <span class="hf-logo-wrap">
                                  <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('header', e)} title="Drag to resize logo" aria-label="Resize header logo"></button>
                                </span>
                              {/if}
                              <HfRichSlot
                                value={pHdrCfg[getHfKey('header', hdrVariant, 'left')]}
                                align="left"
                                placeholder="Type header or drop logo…"
                                ariaLabel="{getHfBandLabel('header', pIdx)} left"
                                dataKey="{pIdx}-header-left"
                                onFocus={() => {
                                  hfEditZone = 'header';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'left';
                                }}
                                onChange={(html) => updateHfSlotText('header', pIdx, 'left', html)}
                                onDropImage={(f) => void handleHfDropImage('header', 'left', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                            </div>
                            <div class="hf-slot-cell center">
                              {#if hLogoOk && pHdrCfg.header_logo_align === 'center'}
                                <span class="hf-logo-wrap">
                                  <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('header', e)} title="Drag to resize logo" aria-label="Resize header logo"></button>
                                </span>
                              {/if}
                              <HfRichSlot
                                value={pHdrCfg[getHfKey('header', hdrVariant, 'center')]}
                                align="center"
                                placeholder="Center"
                                ariaLabel="{getHfBandLabel('header', pIdx)} center"
                                dataKey="{pIdx}-header-center"
                                onFocus={() => {
                                  hfEditZone = 'header';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'center';
                                }}
                                onChange={(html) => updateHfSlotText('header', pIdx, 'center', html)}
                                onDropImage={(f) => void handleHfDropImage('header', 'center', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                            </div>
                            <div class="hf-slot-cell right">
                              <HfRichSlot
                                value={pHdrCfg[getHfKey('header', hdrVariant, 'right')]}
                                align="right"
                                placeholder={pHdrCfg.show_page_numbers && pHdrCfg.page_num_position === 'header' && pHdrCfg.page_num_align === 'right' && !(pHdrCfg.different_first_page && pIdx === pSecFirst) ? pnMeta.formatted : 'Right'}
                                ariaLabel="{getHfBandLabel('header', pIdx)} right"
                                dataKey="{pIdx}-header-right"
                                onFocus={() => {
                                  hfEditZone = 'header';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'right';
                                }}
                                onChange={(html) => updateHfSlotText('header', pIdx, 'right', html)}
                                onDropImage={(f) => void handleHfDropImage('header', 'right', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                              {#if hLogoOk && pHdrCfg.header_logo_align === 'right'}
                                <span class="hf-logo-wrap">
                                  <img src={pHdrCfg.header_logo_url} alt="Header logo" class="hf-logo-img" style={getHfLogoInlineStyle('header', pHdrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('header', e)} title="Drag to resize logo" aria-label="Resize header logo"></button>
                                </span>
                              {/if}
                            </div>
                          </div>
                          <!-- Interactive Vertical Margin Drag Handle -->
                          <!-- svelte-ignore a11y_no_static_element_interactions -->
                          <div
                            class="hf-drag-edge is-header"
                            title="Drag vertically to adjust Header distance from top ({pHdrCfg.header_from_top_in.toFixed(2)}&Prime;)"
                            onpointerdown={(e) => startHfEdgeDrag(e, 'header')}
                          >
                            {#if hfDragReadout?.zone === 'header'}
                              <span class="hf-drag-pill">{hfDragReadout.inches.toFixed(2)}&Prime;</span>
                            {/if}
                          </div>
                          <span class="hf-zone-tag is-header">{getHfBandLabel('header', pIdx)}</span>
                          {#if isPageBandLinkedToPrev(pIdx, 'header')}
                            <span class="hf-same-prev-tag is-header">Same as Previous</span>
                          {/if}
                        </div>

                        <!-- Dimmed Body Exit Shield: double-click anywhere in body to exit Header & Footer mode -->
                        <!-- svelte-ignore a11y_no_static_element_interactions -->
                        <div
                          class="hf-body-exit-shield"
                          style="top: {hBandH}px; bottom: {fBandH}px;"
                          title="Double-click document body to close Header & Footer"
                          ondblclick={(e) => {
                            e.stopPropagation();
                            exitHeaderFooterMode();
                          }}
                        ></div>

                        <!-- Active Footer In-Place Rich Editor -->
                        <div
                          class="hf-edit-band is-footer"
                          class:is-focused={hfEditZone === 'footer' && hfActivePageIdx === pIdx}
                          class:has-rule={pFtrCfg.footer_border}
                          style="min-height: {fBandH}px; padding: 8px {paperMarginPx.right}px {Math.round(pFtrCfg.footer_from_bottom_in * SCREEN_DPI)}px {paperMarginPx.left}px;"
                        >
                          <!-- Interactive Vertical Margin Drag Handle -->
                          <!-- svelte-ignore a11y_no_static_element_interactions -->
                          <div
                            class="hf-drag-edge is-footer"
                            title="Drag vertically to adjust Footer distance from bottom ({pFtrCfg.footer_from_bottom_in.toFixed(2)}&Prime;)"
                            onpointerdown={(e) => startHfEdgeDrag(e, 'footer')}
                          >
                            {#if hfDragReadout?.zone === 'footer'}
                              <span class="hf-drag-pill">{hfDragReadout.inches.toFixed(2)}&Prime;</span>
                            {/if}
                          </div>
                          <span class="hf-zone-tag is-footer">{getHfBandLabel('footer', pIdx)}</span>
                          {#if isPageBandLinkedToPrev(pIdx, 'footer')}
                            <span class="hf-same-prev-tag is-footer">Same as Previous</span>
                          {/if}
                          <div
                            class="hf-slots-row"
                            class:has-tint={Boolean(sanitizeCssColor(pFtrCfg.footer_bg_tint, ''))}
                            style={getHfBandInlineStyle('footer', pFtrCfg)}
                          >
                            <div class="hf-slot-cell left">
                              {#if fLogoOk && pFtrCfg.footer_logo_align === 'left'}
                                <span class="hf-logo-wrap">
                                  <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('footer', e)} title="Drag to resize logo" aria-label="Resize footer logo"></button>
                                </span>
                              {/if}
                              <HfRichSlot
                                value={pFtrCfg[getHfKey('footer', ftrVariant, 'left')]}
                                align="left"
                                placeholder="Type footer or drop logo…"
                                ariaLabel="{getHfBandLabel('footer', pIdx)} left"
                                dataKey="{pIdx}-footer-left"
                                onFocus={() => {
                                  hfEditZone = 'footer';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'left';
                                }}
                                onChange={(html) => updateHfSlotText('footer', pIdx, 'left', html)}
                                onDropImage={(f) => void handleHfDropImage('footer', 'left', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                            </div>
                            <div class="hf-slot-cell center">
                              {#if fLogoOk && pFtrCfg.footer_logo_align === 'center'}
                                <span class="hf-logo-wrap">
                                  <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('footer', e)} title="Drag to resize logo" aria-label="Resize footer logo"></button>
                                </span>
                              {/if}
                              <HfRichSlot
                                value={pFtrCfg[getHfKey('footer', ftrVariant, 'center')]}
                                align="center"
                                placeholder="Center"
                                ariaLabel="{getHfBandLabel('footer', pIdx)} center"
                                dataKey="{pIdx}-footer-center"
                                onFocus={() => {
                                  hfEditZone = 'footer';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'center';
                                }}
                                onChange={(html) => updateHfSlotText('footer', pIdx, 'center', html)}
                                onDropImage={(f) => void handleHfDropImage('footer', 'center', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                            </div>
                            <div class="hf-slot-cell right">
                              <HfRichSlot
                                value={pFtrCfg[getHfKey('footer', ftrVariant, 'right')]}
                                align="right"
                                placeholder={pFtrCfg.show_page_numbers && pFtrCfg.page_num_position === 'footer' && pFtrCfg.page_num_align === 'right' && !(pFtrCfg.different_first_page && pIdx === pSecFirst) ? (pnMeta.format === 'page_x_of_y' ? `Page ${pnMeta.formatted} of ${pnMeta.totalFormatted}` : pnMeta.formatted) : 'Right'}
                                ariaLabel="{getHfBandLabel('footer', pIdx)} right"
                                dataKey="{pIdx}-footer-right"
                                onFocus={() => {
                                  hfEditZone = 'footer';
                                  hfActivePageIdx = pIdx;
                                  hfActiveSlot = 'right';
                                }}
                                onChange={(html) => updateHfSlotText('footer', pIdx, 'right', html)}
                                onDropImage={(f) => void handleHfDropImage('footer', 'right', f)}
                                onEscape={exitHeaderFooterMode}
                              />
                              {#if fLogoOk && pFtrCfg.footer_logo_align === 'right'}
                                <span class="hf-logo-wrap">
                                  <img src={pFtrCfg.footer_logo_url} alt="Footer logo" class="hf-logo-img" style={getHfLogoInlineStyle('footer', pFtrCfg)} />
                                  <button type="button" class="hf-logo-resize" onpointerdown={(e) => startHfLogoCornerResize('footer', e)} title="Drag to resize logo" aria-label="Resize footer logo"></button>
                                </span>
                              {/if}
                            </div>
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
                  style="width: {paperWidthPx}px; min-height: {totalSheetsHeightPx}px; margin: 0 auto;"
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
                    class="word-paper markup-{markupView}"
                    class:auto-hyphen={autoHyphenation}
                    class:show-marks={showFormattingMarks}
                    lang={dialect === 'en-GB' ? 'en-GB' : 'en-US'}
                    style="padding: {paperMarginPx.top}px {paperMarginPx.right}px {paperMarginPx.bottom}px {paperMarginPx.left}px; line-height: {lineSpacing}; column-count: {columns}; column-gap: 32px; {paperIndentStyle}{hoveringTableColBorder ? ' cursor: col-resize;' : ''}"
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
                    onpointerdown={handleEditorPointerDown}
                    onmousemove={handleEditorMouseMove}
                    onmouseleave={handleEditorMouseLeave}
                    oncontextmenu={handleWordContextMenu}
                  ></div>

                  <!-- Clickable Storyboard Back-Link Badges next to Linked Headings -->
                  {#if headingSbBadges.length > 0 && wordMode === 'document'}
                    <div class="paper-sb-badges no-print" aria-label="Storyboard linked heading badges">
                      {#each headingSbBadges as hb (hb.anchorId)}
                        {@const primary = hb.nodes[0]}
                        {@const bCol = primary.color || (NODE_TYPE_META[primary.node_type]?.color ?? '#2E75B6')}
                        <button
                          type="button"
                          class="paper-sb-badge"
                          style="top: {hb.topPx}px; --psb-col: {bCol};"
                          title="Linked Storyboard {NODE_TYPE_META[primary.node_type]?.label}: {primary.title} — click to peek or jump"
                          onclick={(e) => {
                            e.stopPropagation();
                            const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
                            openSbPeekCard(primary, r.left, r.bottom);
                          }}
                        >
                          ◈ {primary.title.slice(0, 18)}{hb.nodes.length > 1 ? ` +${hb.nodes.length - 1}` : ''}
                        </button>
                      {/each}
                    </div>
                  {/if}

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

        <!-- Outline View (Collapse/Expand H1–H3 & Drag-Reorder Whole Chapters) -->
        {#if outlineViewOpen && wordMode === 'document'}
          <WordOutlineView
            blocks={outlineChapters}
            onReorder={commitOutlineReorder}
            onChangeLevel={changeOutlineHeadingLevel}
            onJumpHeading={(txt) => {
              const found = outlineItems.find((h) => h.text.trim() === txt.trim());
              if (found) jumpToHeading(found.id, true);
            }}
            onClose={() => (outlineViewOpen = false)}
          />
        {/if}

        <!-- Full-Viewport Storyboard Workflow Node Canvas -->
        {#if wordMode === 'storyboard'}
          <WordStoryboardPanel
            graph={storyboardGraph}
            headingOptions={outlineItems}
            documentPlainText={docPlainSnapshot}
            focusNodeId={storyboardFocusNodeId}
            onClearFocusNode={() => (storyboardFocusNodeId = null)}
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

        <!-- Portaled Word -> Storyboard Peek Card (from Linked Heading Badge or @Mention chip) -->
        {#if peekedSbNode && wordMode === 'document'}
          {@const pn = peekedSbNode.node}
          {@const ptm = NODE_TYPE_META[pn.node_type] ?? NODE_TYPE_META.scene}
          <div use:portal class="word-sb-portal no-print">
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="word-sb-backdrop" onclick={() => (peekedSbNode = null)}></div>
            <div
              class="word-sb-peek aerogel-rain"
              style="left: {peekedSbNode.x}px; top: {peekedSbNode.y}px; --peek-col: {pn.color || ptm.color};"
            >
              <div class="wsp-head">
                <span class="wsp-type" style="color: {pn.color || ptm.color};">{ptm.label}</span>
                <strong class="wsp-title">{pn.title}</strong>
                <button type="button" class="wsp-x" onclick={() => (peekedSbNode = null)}>×</button>
              </div>
              <p class="wsp-sum">{pn.summary?.trim() || 'No notes written yet for this Storyboard node.'}</p>
              <div class="wsp-foot">
                <button
                  type="button"
                  class="orange-pop-cta wsp-go"
                  onclick={() => openStoryboardForNode(pn.id)}
                >
                  Open in Storyboard →
                </button>
              </div>
            </div>
          </div>
        {/if}

        <!-- Portaled Word Editor @Mention Autocomplete Picker -->
        {#if wordMentionMenu && wordMentionCandidates.length > 0 && wordMode === 'document'}
          <div use:portal class="word-sb-portal no-print">
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div
              class="word-mention-menu aerogel-rain"
              style="left: {wordMentionMenu.x}px; top: {wordMentionMenu.y}px;"
              onmousedown={(e) => e.preventDefault()}
            >
              <div class="wmm-head">Storyboard @Mention (↑↓ Enter)</div>
              {#each wordMentionCandidates as cand, idx (cand.id)}
                {@const tm = NODE_TYPE_META[cand.node_type] ?? NODE_TYPE_META.scene}
                <button
                  type="button"
                  class="wmm-item"
                  class:active={idx === wordMentionMenu.activeIdx}
                  onclick={() => applyWordAtMention(cand)}
                >
                  <span class="wmm-dot" style="background: {cand.color || tm.color};"></span>
                  <span class="wmm-title">{cand.title}</span>
                  <span class="wmm-type">{tm.label}</span>
                </button>
              {/each}
            </div>
          </div>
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
            {#if wordGoal > 0}
              {@const goalPct = Math.min(100, Math.round((liveWordCount / Math.max(1, wordGoal)) * 100))}
              <button
                type="button"
                class="sb-goal-pill"
                class:goal-met={goalPct >= 100}
                onclick={() => (showStatsModal = true)}
                title="Word-Count Goal: {liveWordCount} / {wordGoal} words ({goalPct}%) — click to adjust"
              >
                <span class="sb-goal-txt">🎯 {liveWordCount}/{wordGoal} ({goalPct}%)</span>
                <span class="sb-goal-bar"><span class="sb-goal-fill" style="width:{goalPct}%;"></span></span>
              </button>
            {:else}
              <button type="button" class="sb-btn" onclick={() => (showStatsModal = true)} title="Set an optional word-count target">
                🎯 Goal
              </button>
            {/if}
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
    <span class="tc-lbl">
      {selectedTrackedEl.kind === 'del' ? 'Deletion' : 'Insertion'} · {selectedTrackedEl.author}
    </span>
    <button type="button" class="tc-act acc" onclick={() => selectedTrackedEl && acceptTrackedElement(selectedTrackedEl.el)}>✓ Accept</button>
    <button type="button" class="tc-act rej" onclick={() => selectedTrackedEl && rejectTrackedElement(selectedTrackedEl.el)}>× Reject</button>
  </div>
{/if}

<!-- Print-Exact Multi-Section PDF Sheet (Hidden on Screen, Exact Parity under @media print) -->
<div class="word-print-sheet" aria-hidden="true">
  {#each printSections as ps (ps.id)}
    {@const hLogoOk = isSafeLocalImgSrc(ps.hdrCfg.header_logo_url)}
    {@const fLogoOk = isSafeLocalImgSrc(ps.ftrCfg.footer_logo_url)}
    <section
      class="wps-section border-{pageBorder}"
      class:is-landscape={ps.orientation === 'landscape'}
      class:break-before={ps.breakBefore}
      class:tbl-minimal={tableStyle === 'minimal'}
      class:tbl-striped={tableStyle === 'striped'}
      class:tbl-executive={tableStyle === 'executive'}
      style="padding: {paperMarginPx.top}px {paperMarginPx.right}px {paperMarginPx.bottom}px {paperMarginPx.left}px; background: {resolvedPaperBg};"
    >
      {#if watermarkText.trim()}
        <div class="wps-watermark">{watermarkText}</div>
      {/if}
      {#if ps.headerHtml.left || ps.headerHtml.center || ps.headerHtml.right || hLogoOk}
        <header
          class="wps-hf is-header"
          class:has-rule={ps.hdrCfg.header_border}
          class:has-tint={Boolean(sanitizeCssColor(ps.hdrCfg.header_bg_tint, ''))}
          style="{getHfBandInlineStyle('header', ps.hdrCfg)}"
        >
          <div class="hf-col left">
            {#if hLogoOk && ps.hdrCfg.header_logo_align === 'left'}
              <img src={ps.hdrCfg.header_logo_url} alt="" class="hf-logo-img" style="height:{ps.hdrCfg.header_logo_height_px || 32}px;" />
            {/if}
            {#if ps.headerHtml.left}<span>{@html ps.headerHtml.left}</span>{/if}
          </div>
          <div class="hf-col center">
            {#if hLogoOk && ps.hdrCfg.header_logo_align === 'center'}
              <img src={ps.hdrCfg.header_logo_url} alt="" class="hf-logo-img" style="height:{ps.hdrCfg.header_logo_height_px || 32}px;" />
            {/if}
            {#if ps.headerHtml.center}<span>{@html ps.headerHtml.center}</span>{/if}
          </div>
          <div class="hf-col right">
            {#if ps.headerHtml.right}<span>{@html ps.headerHtml.right}</span>{/if}
            {#if hLogoOk && ps.hdrCfg.header_logo_align === 'right'}
              <img src={ps.hdrCfg.header_logo_url} alt="" class="hf-logo-img" style="height:{ps.hdrCfg.header_logo_height_px || 32}px;" />
            {/if}
          </div>
        </header>
      {/if}

      <div
        class="word-paper markup-{markupView}"
        class:auto-hyphen={autoHyphenation}
        style="line-height: {lineSpacing}; column-count: {ps.columns}; column-gap: 32px; {paperIndentStyle}"
      >
        {@html ps.bodyHtml}
      </div>

      {#if ps.footerHtml.left || ps.footerHtml.center || ps.footerHtml.right || fLogoOk}
        <footer
          class="wps-hf is-footer"
          class:has-rule={ps.ftrCfg.footer_border}
          class:has-tint={Boolean(sanitizeCssColor(ps.ftrCfg.footer_bg_tint, ''))}
          style="{getHfBandInlineStyle('footer', ps.ftrCfg)}"
        >
          <div class="hf-col left">
            {#if fLogoOk && ps.ftrCfg.footer_logo_align === 'left'}
              <img src={ps.ftrCfg.footer_logo_url} alt="" class="hf-logo-img" style="height:{ps.ftrCfg.footer_logo_height_px || 24}px;" />
            {/if}
            {#if ps.footerHtml.left}<span>{@html ps.footerHtml.left}</span>{/if}
          </div>
          <div class="hf-col center">
            {#if fLogoOk && ps.ftrCfg.footer_logo_align === 'center'}
              <img src={ps.ftrCfg.footer_logo_url} alt="" class="hf-logo-img" style="height:{ps.ftrCfg.footer_logo_height_px || 24}px;" />
            {/if}
            {#if ps.footerHtml.center}<span>{@html ps.footerHtml.center}</span>{/if}
          </div>
          <div class="hf-col right">
            {#if ps.footerHtml.right}<span>{@html ps.footerHtml.right}</span>{/if}
            {#if fLogoOk && ps.ftrCfg.footer_logo_align === 'right'}
              <img src={ps.ftrCfg.footer_logo_url} alt="" class="hf-logo-img" style="height:{ps.ftrCfg.footer_logo_height_px || 24}px;" />
            {/if}
          </div>
        </footer>
      {/if}
    </section>
  {/each}
</div>

<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle={galleryPickTarget === 'body' ? 'Pull local artworks from Juno Gallery directly into your document' : 'Choose a local image from Juno Gallery for your Header / Footer logo'}
  onSelect={insertGalleryArtwork}
  onClose={() => {
    showGalleryModal = false;
    pendingReplaceImg = null;
    galleryPickTarget = 'body';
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

<!-- Distraction-Free Full-Screen Read Mode Overlay (Light / Sepia / Dark) -->
{#if readMode}
  <div class="read-mode-overlay read-theme-{readTheme} no-print">
    <div class="rm-hud hairline-b">
      <div class="rm-left">
        <strong class="font-juno-serif">{docTitle || 'Untitled Document'}</strong>
        <span class="rm-meta">{liveWordCount}w · ~{Math.max(1, Math.round(liveWordCount / 220))} min</span>
      </div>
      <div class="rm-right">
        <div class="rm-theme-seg" role="group" aria-label="Read Mode theme">
          <button type="button" class="mb-btn inner-fill" class:active={readTheme === 'light'} onclick={() => (readTheme = 'light')}>Light</button>
          <button type="button" class="mb-btn inner-fill" class:active={readTheme === 'sepia'} onclick={() => (readTheme = 'sepia')}>Sepia</button>
          <button type="button" class="mb-btn inner-fill" class:active={readTheme === 'dark'} onclick={() => (readTheme = 'dark')}>Dark</button>
        </div>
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

<!-- Offline CSV Mail Merge Modal -->
<MailMergeModal
  open={showMailMergeModal}
  docId={activeDocId}
  {docTitle}
  templateHtml={editorEl ? sanitizeDocumentHtml(editorEl.innerHTML) : ''}
  trackMode={markupView === 'all' && trackedChangeCount > 0 ? 'markup' : 'accept'}
  onInsertPlaceholder={(tok) => insertHtmlAtCaret(escapeHtml(tok))}
  {onNotify}
  onClose={() => (showMailMergeModal = false)}
/>

<!-- Offline Side-by-Side Document / Version Compare Modal -->
<DocumentCompareModal
  open={showCompareModal}
  {documents}
  {activeDocId}
  activeTitle={docTitle}
  activePlainText={editorEl ? extractEditorSegments(editorEl).text : docPlainSnapshot}
  {versions}
  onCreateRedlinedCopy={handleCreateRedlinedCompareCopy}
  onClose={() => (showCompareModal = false)}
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

<!-- Manage Citation Sources Modal (Local Per-Document List) -->
{#if showManageSourcesModal}
  <div class="modal-backdrop no-print" role="presentation" onclick={() => (showManageSourcesModal = false)}>
    <div
      class="modal-card aerogel-rain wide"
      role="dialog"
      tabindex="-1"
      aria-label="Manage Citation Sources"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && (showManageSourcesModal = false)}
    >
      <div class="modal-head hairline-b">
        <h3 class="font-juno-serif">Manage Sources ({citationStyle})</h3>
        <button type="button" class="mb-btn inner-fill" onclick={() => (showManageSourcesModal = false)}>×</button>
      </div>
      <div class="src-modal-body">
        <div class="src-form">
          <input type="text" class="mb-inp inner-fill" bind:value={citAuthor} placeholder="Author (e.g. Reyes, M.)" />
          <input type="text" class="mb-inp inner-fill cit-yr" bind:value={citYear} placeholder="Year" />
          <input type="text" class="mb-inp inner-fill" bind:value={citTitle} placeholder="Title" />
          <input type="text" class="mb-inp inner-fill" bind:value={citSource} placeholder="Publisher / Journal" />
          <button type="button" class="orange-pop-cta mb-cta" onclick={addCitationSource}>+ Add</button>
        </div>
        {#if citations.length === 0}
          <p class="dr-empty">No sources added to this document yet.</p>
        {:else}
          <div class="src-list">
            {#each citations as c, idx (c.id)}
              <div class="src-row inner-fill">
                <div class="src-meta">
                  <strong>{c.author} ({c.year})</strong>
                  <span>{c.title} · <em>{c.source}</em></span>
                </div>
                <div class="src-acts">
                  <button
                    type="button"
                    class="mb-btn inner-fill"
                    onclick={() => {
                      insertInTextCitation(c, idx);
                      showManageSourcesModal = false;
                    }}
                  >Insert {formatInTextCitation(c, idx, citationStyle)}</button>
                  <button
                    type="button"
                    class="mb-btn inner-fill"
                    onclick={() => (citations = citations.filter((x) => x.id !== c.id))}
                    title="Remove source"
                  >×</button>
                </div>
              </div>
            {/each}
          </div>
          <div class="src-foot">
            <button
              type="button"
              class="orange-pop-cta mb-cta"
              onclick={() => {
                insertBibliographyBlock();
                showManageSourcesModal = false;
              }}
            >Insert / Update {citationStyle} Bibliography</button>
          </div>
        {/if}
      </div>
    </div>
  </div>
{/if}

<!-- Immersive Reader Overlay (Line-Focus Mask + Adjustable Spacing + Offline Read Aloud) -->
{#if immersiveReaderOpen}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    use:portal
    class="imm-overlay no-print imm-{immersiveTheme}"
    onmousemove={(e) => {
      if (immersiveLineFocus !== 'off') {
        immersiveBandY = Math.max(14, Math.min(86, Math.round((e.clientY / Math.max(1, window.innerHeight)) * 100)));
      }
    }}
  >
    <header class="imm-bar hairline-b">
      <strong class="imm-title">{docTitle || 'Immersive Reader'}</strong>
      <div class="imm-ctrl-row">
        <select class="mb-sel inner-fill" bind:value={immersiveLineFocus} aria-label="Line focus mask" title="Line Focus Mask">
          <option value="off">Line Focus: Off</option>
          <option value="1">Focus: 1 Line</option>
          <option value="3">Focus: 3 Lines</option>
        </select>
        <select class="mb-sel inner-fill" bind:value={immersiveSpacing} aria-label="Text spacing" title="Text Spacing">
          <option value="normal">Spacing: Normal</option>
          <option value="wide">Spacing: Wide</option>
          <option value="extra">Spacing: Extra</option>
        </select>
        <select class="mb-sel inner-fill" bind:value={immersiveTheme} aria-label="Reader theme" title="Reader Theme">
          <option value="sepia">Sepia</option>
          <option value="light">Light</option>
          <option value="dark">Dark</option>
        </select>
        <input
          type="range"
          min="15"
          max="30"
          step="1"
          bind:value={immersiveFontPx}
          aria-label="Immersive font size"
          title="Font size ({immersiveFontPx}px)"
          class="imm-rng"
        />
        <button type="button" class="orange-pop-cta mb-cta" onclick={handleWordReadAloud} title="Read aloud using local offline TTS">
          🔊 Read Aloud
        </button>
        <button type="button" class="mb-btn inner-fill" onclick={() => (immersiveReaderOpen = false)} title="Exit Immersive Reader (Esc)">
          Exit (Esc)
        </button>
      </div>
    </header>
    <div class="imm-scroll">
      <article
        class="imm-doc sp-{immersiveSpacing}"
        style="font-size: {immersiveFontPx}px;"
      >
        {@html immersiveHtmlSnapshot}
      </article>
    </div>
    {#if immersiveLineFocus !== 'off'}
      {@const bandHalf = immersiveLineFocus === '1' ? 5 : 12}
      <div class="imm-mask-top" style="height: {Math.max(0, immersiveBandY - bandHalf)}%;" aria-hidden="true"></div>
      <div class="imm-mask-bot" style="top: {Math.min(100, immersiveBandY + bandHalf)}%;" aria-hidden="true"></div>
    {/if}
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
      <div class="sym-tabs" role="tablist" aria-label="Symbol categories">
        {#each ([
          { id: 'greek', label: 'Greek' },
          { id: 'math', label: 'Math' },
          { id: 'currency', label: 'Currency' },
          { id: 'arrows', label: 'Arrows' }
        ] as const) as cat (cat.id)}
          <button
            type="button"
            role="tab"
            aria-selected={symbolCategory === cat.id}
            class="sym-tab"
            class:active={symbolCategory === cat.id}
            onclick={() => (symbolCategory = cat.id)}
          >{cat.label}</button>
        {/each}
      </div>
      <div class="sym-grid">
        {#each SYMBOL_GROUPS[symbolCategory] as sym}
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
  </div>
{/if}

{#if selectedImgToolbar}
  <!-- 8-Handle Liquid Glass Selection Overlay + Top Rotation Handle + Floating Layout Options -->
  <div
    use:portal
    class="img-resize-frame no-print"
    class:is-floating={selectedImgToolbar.wrap === 'behind' || selectedImgToolbar.wrap === 'in_front'}
    style="left: {selectedImgToolbar.rect.left}px; top: {selectedImgToolbar.rect.top}px; width: {selectedImgToolbar.rect.width}px; height: {selectedImgToolbar.rect.height}px;"
  >
    {#if selectedImgToolbar.wrap === 'behind' || selectedImgToolbar.wrap === 'in_front'}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="img-float-drag-area"
        title="Drag to move floating image"
        onpointerdown={startFloatingImageDrag}
      ></div>
    {/if}

    <!-- Top Rotation Handle (Shift snaps to 15°) -->
    <div class="img-rot-stem" aria-hidden="true"></div>
    <button
      type="button"
      class="img-rot-handle"
      onpointerdown={startImageRotate}
      title="Drag to rotate (hold Shift to snap 15°)"
      aria-label="Rotate image"
    >↻</button>

    <!-- 8 Corner & Edge Resize Handles (Corner locks ratio; Shift unlocks) -->
    <button type="button" class="img-corner nw" onpointerdown={(e) => startImageHandleResize('nw', e)} title="Resize top-left (Shift unlocks ratio)" aria-label="Resize top-left"></button>
    <button type="button" class="img-corner n" onpointerdown={(e) => startImageHandleResize('n', e)} title="Resize top edge" aria-label="Resize top"></button>
    <button type="button" class="img-corner ne" onpointerdown={(e) => startImageHandleResize('ne', e)} title="Resize top-right (Shift unlocks ratio)" aria-label="Resize top-right"></button>
    <button type="button" class="img-corner e" onpointerdown={(e) => startImageHandleResize('e', e)} title="Resize right edge" aria-label="Resize right"></button>
    <button type="button" class="img-corner se" onpointerdown={(e) => startImageHandleResize('se', e)} title="Resize bottom-right (Shift unlocks ratio)" aria-label="Resize bottom-right"></button>
    <button type="button" class="img-corner s" onpointerdown={(e) => startImageHandleResize('s', e)} title="Resize bottom edge" aria-label="Resize bottom"></button>
    <button type="button" class="img-corner sw" onpointerdown={(e) => startImageHandleResize('sw', e)} title="Resize bottom-left (Shift unlocks ratio)" aria-label="Resize bottom-left"></button>
    <button type="button" class="img-corner w" onpointerdown={(e) => startImageHandleResize('w', e)} title="Resize left edge" aria-label="Resize left"></button>

    <!-- Floating Layout Options Trigger (Top-Right) -->
    <button
      type="button"
      class="img-layout-trigger"
      class:active={showWrapPopover}
      onclick={(e) => {
        e.stopPropagation();
        showWrapPopover = !showWrapPopover;
      }}
      title="Layout Options (Wrap Text — 7 modes)"
      aria-label="Layout Options"
    >
      <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round">
        <path d="M3 5h14M3 9h4M13 9h4M3 13h4M13 13h4M3 17h14" />
        <rect x="8.2" y="8" width="3.6" height="5.5" rx="0.8" fill="currentColor" opacity="0.45" />
      </svg>
    </button>

    {#if showWrapPopover}
      <div class="img-wrap-popover aerogel-rain" role="dialog" aria-label="Wrap Text Layout Options">
        <div class="iwp-head">
          <span>Layout Options</span>
          <button type="button" class="iwp-x" onclick={() => (showWrapPopover = false)} aria-label="Close">×</button>
        </div>
        <div class="iwp-sec-lbl">In Line with Text</div>
        <button
          type="button"
          class="iwp-opt"
          class:active={selectedImgToolbar.wrap === 'inline'}
          onclick={() => updateSelectedImageWrap('inline')}
        >
          In Line with Text
        </button>
        <div class="iwp-sec-lbl">With Text Wrapping</div>
        <div class="iwp-grid">
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'square_left'} onclick={() => updateSelectedImageWrap('square_left')}>Square L</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'square_right'} onclick={() => updateSelectedImageWrap('square_right')}>Square R</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'tight'} onclick={() => updateSelectedImageWrap('tight')}>Tight</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'through'} onclick={() => updateSelectedImageWrap('through')}>Through</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'top_bottom'} onclick={() => updateSelectedImageWrap('top_bottom')}>Top &amp; Bot</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'behind'} onclick={() => updateSelectedImageWrap('behind')}>Behind Text</button>
          <button type="button" class="iwp-opt" class:active={selectedImgToolbar.wrap === 'in_front'} onclick={() => updateSelectedImageWrap('in_front')}>In Front</button>
        </div>
      </div>
    {/if}

    {#if imgResizeBadge !== null}
      <span class="img-resize-badge">{imgResizeBadge}</span>
    {/if}
  </div>
{/if}

{#if imgMetaModal}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div use:portal class="img-meta-backdrop no-print" onclick={() => (imgMetaModal = null)}>
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <form
      class="img-meta-modal aerogel-rain"
      onclick={(e) => e.stopPropagation()}
      onsubmit={(e) => {
        e.preventDefault();
        applyImageMetaModal();
      }}
    >
      <div class="imm-head">
        <strong>
          {imgMetaModal.kind === 'alt' ? 'Alt Text' : imgMetaModal.kind === 'link' ? 'Image Hyperlink' : 'Size & Position'}
        </strong>
        <button type="button" class="iwp-x" onclick={() => (imgMetaModal = null)} aria-label="Close">×</button>
      </div>
      {#if imgMetaModal.kind === 'alt'}
        <label class="imm-field">
          <span>Description (for accessibility &amp; screen readers)</span>
          <input type="text" class="imm-inp inner-fill" bind:value={imgMetaModal.altText} placeholder="Describe this image…" />
        </label>
      {:else if imgMetaModal.kind === 'link'}
        <label class="imm-field">
          <span>Target URL (http://, https://, mailto:, or #anchor)</span>
          <input type="text" class="imm-inp inner-fill" bind:value={imgMetaModal.linkUrl} placeholder="https://…" />
        </label>
      {:else}
        <div class="imm-grid">
          <label class="imm-field">
            <span>Width (px)</span>
            <input type="number" min="32" max="1600" class="imm-inp inner-fill" bind:value={imgMetaModal.widthPx} />
          </label>
          <label class="imm-field">
            <span>Height (px)</span>
            <input type="number" min="32" max="1600" class="imm-inp inner-fill" bind:value={imgMetaModal.heightPx} />
          </label>
          <label class="imm-field">
            <span>Offset X (px)</span>
            <input type="number" min="-2000" max="2000" class="imm-inp inner-fill" bind:value={imgMetaModal.posX} />
          </label>
          <label class="imm-field">
            <span>Offset Y (px)</span>
            <input type="number" min="-2000" max="2000" class="imm-inp inner-fill" bind:value={imgMetaModal.posY} />
          </label>
        </div>
      {/if}
      <div class="imm-foot">
        <button type="button" class="img-tb-btn" onclick={() => (imgMetaModal = null)}>Cancel</button>
        <button type="submit" class="img-tb-btn active">Apply</button>
      </div>
    </form>
  </div>
{/if}

<ImageCropModal
  open={cropModalOpen && selectedImgToolbar !== null}
  src={selectedImgToolbar?.img.getAttribute('src') || ''}
  initialCrop={selectedImgToolbar?.crop ?? { top: 0, right: 0, bottom: 0, left: 0 }}
  onApply={applyCropToSelectedImage}
  onClose={() => (cropModalOpen = false)}
/>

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
    color: var(--danger);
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
  .read-mode-overlay.read-theme-light {
    background: #f8fafc;
    color: #0f172a;
  }
  .read-mode-overlay.read-theme-light .rm-hud {
    background: #ffffff;
    color: #0f172a;
  }
  .read-mode-overlay.read-theme-light .rm-article {
    color: #0f172a;
  }
  .read-mode-overlay.read-theme-sepia {
    background: #f5eedc;
    color: #2c241b;
  }
  .read-mode-overlay.read-theme-sepia .rm-hud {
    background: #ece2ca;
    color: #2c241b;
  }
  .read-mode-overlay.read-theme-sepia .rm-article {
    color: #2c241b;
  }
  .read-mode-overlay.read-theme-dark {
    background: #0b1120;
    color: #e2e8f0;
  }
  .read-mode-overlay.read-theme-dark .rm-hud {
    background: #111827;
    color: #e2e8f0;
  }
  .read-mode-overlay.read-theme-dark .rm-article {
    color: #e2e8f0;
  }
  .rm-theme-seg {
    display: inline-flex;
    align-items: center;
    gap: 3px;
  }
  .rm-theme-seg .mb-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 700;
  }
  .sb-goal-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 1px 7px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
    font-size: 11px;
  }
  .sb-goal-pill.goal-met {
    background: rgba(16, 185, 129, 0.2);
    color: var(--ok);
  }
  .sb-goal-bar {
    width: 44px;
    height: 5px;
    border-radius: 999px;
    background: rgba(var(--ink-rgb, 180, 180, 200), 0.22);
    overflow: hidden;
    display: inline-block;
  }
  .sb-goal-fill {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: var(--brand, #f97316);
    transition: width 0.2s ease;
  }
  .sb-goal-pill.goal-met .sb-goal-fill {
    background: #10b981;
  }
  .page-gutter-band {
    position: absolute;
    top: 0;
    bottom: 0;
    left: 0;
    background: repeating-linear-gradient(
      -45deg,
      rgba(59, 130, 246, 0.08),
      rgba(59, 130, 246, 0.08) 4px,
      transparent 4px,
      transparent 8px
    );
    border-right: 1px dashed rgba(59, 130, 246, 0.35);
    pointer-events: none;
    z-index: 1;
  }
  .page-gutter-band.on-right {
    left: auto;
    right: 0;
    border-right: none;
    border-left: 1px dashed rgba(59, 130, 246, 0.35);
  }
  :global(.word-paper [data-keep-next='true']) {
    break-after: avoid;
    page-break-after: avoid;
  }
  :global(.word-paper [data-keep-lines='true']) {
    break-inside: avoid;
    page-break-inside: avoid;
  }
  :global(.word-paper [data-widow-ctrl='true']) {
    orphans: 2;
    widows: 2;
  }
  :global(.word-paper table[data-repeat-header='true'] thead) {
    display: table-header-group;
  }
  :global(.word-paper td[data-formula]),
  :global(.word-paper th[data-formula]) {
    background: rgba(56, 189, 248, 0.1);
    font-weight: 600;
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
  :global(.word-paper.markup-all .doc-ins),
  :global(.word-paper.markup-all .tc-ins) {
    background: rgba(16, 185, 129, 0.16);
    color: #047857;
    text-decoration: underline;
    text-decoration-color: #10b981;
    border-radius: 3px;
    cursor: pointer;
  }
  :global(.word-paper.markup-all .doc-del),
  :global(.word-paper.markup-all .tc-del) {
    background: rgba(239, 68, 68, 0.14);
    color: #dc2626;
    text-decoration: line-through;
    border-radius: 3px;
    cursor: pointer;
  }
  :global(.word-paper.markup-simple .doc-ins),
  :global(.word-paper.markup-simple .tc-ins),
  :global(.word-paper.markup-none .doc-ins),
  :global(.word-paper.markup-none .tc-ins) {
    text-decoration: none;
    background: transparent;
    color: inherit;
  }
  :global(.word-paper.markup-simple .doc-del),
  :global(.word-paper.markup-simple .tc-del),
  :global(.word-paper.markup-none .doc-del),
  :global(.word-paper.markup-none .tc-del) {
    display: none;
  }
  :global(.word-paper.markup-simple p:has(.doc-ins, .doc-del, .tc-ins, .tc-del)),
  :global(.word-paper.markup-simple h1:has(.doc-ins, .doc-del, .tc-ins, .tc-del)),
  :global(.word-paper.markup-simple h2:has(.doc-ins, .doc-del, .tc-ins, .tc-del)),
  :global(.word-paper.markup-simple h3:has(.doc-ins, .doc-del, .tc-ins, .tc-del)),
  :global(.word-paper.markup-simple li:has(.doc-ins, .doc-del, .tc-ins, .tc-del)) {
    border-left: 3px solid #ef4444;
    padding-left: calc(var(--doc-ind-left, 0px) + 10px);
  }
  .word-print-sheet {
    display: none;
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
  .paper-header-band.has-tint,
  .paper-footer-band.has-tint {
    padding-top: 6px;
    padding-bottom: 6px;
    opacity: 0.94;
  }
  .hf-col {
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 8px;
    line-height: 1.3;
  }
  .hf-col.left {
    justify-content: flex-start;
    text-align: left;
  }
  .hf-col.center {
    justify-content: center;
    text-align: center;
  }
  .hf-col.right {
    justify-content: flex-end;
    text-align: right;
  }
  .hf-rich-out {
    min-width: 0;
    overflow-wrap: break-word;
    white-space: pre-wrap;
  }
  .hf-logo-img {
    width: auto;
    max-width: 140px;
    object-fit: contain;
    flex-shrink: 0;
    display: block;
    border-radius: 2px;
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
    border-radius: 4px;
  }
  .hf-slots-row.has-tint {
    padding: 5px 8px;
  }
  .hf-slot-cell {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
  }
  .hf-slot-cell.center {
    justify-content: center;
  }
  .hf-slot-cell.right {
    justify-content: flex-end;
  }
  .hf-edit-band.is-header.has-rule .hf-slots-row {
    padding-bottom: 5px;
    border-bottom: 1px solid rgba(100, 116, 139, 0.45);
  }
  .hf-edit-band.is-footer.has-rule .hf-slots-row {
    padding-top: 5px;
    border-top: 1px solid rgba(100, 116, 139, 0.45);
  }
  .hf-drag-edge {
    position: absolute;
    left: 0;
    right: 0;
    height: 10px;
    cursor: ns-resize;
    z-index: 6;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .hf-drag-edge.is-header {
    bottom: -5px;
  }
  .hf-drag-edge.is-footer {
    top: -5px;
  }
  .hf-drag-edge:hover {
    background: rgba(59, 130, 246, 0.22);
  }
  .hf-drag-pill {
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    background: #2563eb;
    color: #ffffff;
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.35);
    pointer-events: none;
  }
  .hf-same-prev-tag {
    position: absolute;
    right: 14px;
    padding: 1px 8px;
    border-radius: 0 0 6px 6px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.02em;
    background: #0f766e;
    color: #ffffff;
    pointer-events: none;
    user-select: none;
    box-shadow: 0 2px 6px rgba(15, 118, 110, 0.28);
  }
  .hf-same-prev-tag.is-header {
    bottom: -19px;
  }
  .hf-same-prev-tag.is-footer {
    top: -19px;
    border-radius: 6px 6px 0 0;
  }
  .page-orient-pill {
    position: absolute;
    top: 6px;
    right: 10px;
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 9.5px;
    font-weight: 700;
    background: rgba(37, 99, 235, 0.14);
    color: #2563eb;
    pointer-events: none;
    user-select: none;
  }
  :global(.word-paper .doc-section-break) {
    margin: 18px 0;
    padding: 4px 10px;
    border-top: 1.5px dashed rgba(37, 99, 235, 0.55);
    border-bottom: 1.5px dashed rgba(37, 99, 235, 0.55);
    background: rgba(37, 99, 235, 0.06);
    color: #2563eb;
    font-family: Consolas, ui-monospace, monospace;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-align: center;
    border-radius: 4px;
    user-select: none;
    cursor: default;
  }
  @media print {
    :global(.word-paper .doc-section-break) {
      visibility: hidden !important;
      height: 0 !important;
      margin: 0 !important;
      padding: 0 !important;
      border: 0 !important;
      overflow: hidden !important;
    }
    :global(.word-paper .doc-section-break[data-break-type='next_page']) {
      break-after: page;
      page-break-after: always;
    }
  }
  .word-paper {
    min-height: 100%;
    outline: none;
    font-size: 12pt;
    overflow-wrap: break-word;
  }
  .word-paper :global(p) {
    margin: var(--st-normal-mt, 0px) 0 var(--st-normal-mb, var(--doc-para-gap, 10px));
    padding-left: var(--doc-ind-left, 0px);
    padding-right: var(--doc-ind-right, 0px);
    text-indent: var(--doc-ind-first, 0px);
    font-family: var(--st-normal-ff, inherit);
    font-size: var(--st-normal-sz, inherit);
    color: var(--st-normal-col, inherit);
    font-weight: var(--st-normal-fw, inherit);
    font-style: var(--st-normal-fs, inherit);
    text-decoration: var(--st-normal-td, inherit);
    line-height: var(--st-normal-lh, inherit);
  }
  .word-paper :global(h1) {
    font-family: var(--st-h1-ff, inherit);
    font-size: var(--st-h1-sz, 22pt);
    color: var(--st-h1-col, inherit);
    margin: var(--st-h1-mt, 0px) 0 var(--st-h1-mb, 12px);
    font-weight: var(--st-h1-fw, 700);
    font-style: var(--st-h1-fs, normal);
    text-decoration: var(--st-h1-td, none);
    line-height: var(--st-h1-lh, 1.25);
  }
  .word-paper :global(h2) {
    font-family: var(--st-h2-ff, inherit);
    font-size: var(--st-h2-sz, 16pt);
    color: var(--st-h2-col, inherit);
    margin: var(--st-h2-mt, 14px) 0 var(--st-h2-mb, 8px);
    font-weight: var(--st-h2-fw, 600);
    font-style: var(--st-h2-fs, normal);
    text-decoration: var(--st-h2-td, none);
    line-height: var(--st-h2-lh, 1.3);
  }
  .word-paper :global(h3) {
    font-family: var(--st-h3-ff, inherit);
    font-size: var(--st-h3-sz, 13pt);
    color: var(--st-h3-col, inherit);
    margin: var(--st-h3-mt, 12px) 0 var(--st-h3-mb, 6px);
    font-weight: var(--st-h3-fw, 600);
    font-style: var(--st-h3-fs, normal);
    text-decoration: var(--st-h3-td, none);
    line-height: var(--st-h3-lh, 1.35);
  }
  .word-paper :global(blockquote) {
    margin: var(--st-quote-mt, 10px) 0 var(--st-quote-mb, 10px);
    padding: 6px 14px;
    border-left: 3px solid var(--st-quote-bcol, currentColor);
    opacity: 0.88;
    font-family: var(--st-quote-ff, inherit);
    font-size: var(--st-quote-sz, inherit);
    color: var(--st-quote-col, inherit);
    font-weight: var(--st-quote-fw, inherit);
    font-style: var(--st-quote-fs, italic);
    text-decoration: var(--st-quote-td, none);
    line-height: var(--st-quote-lh, inherit);
  }
  .word-paper :global(span.doc-tab) {
    display: inline-block;
    white-space: pre;
    vertical-align: baseline;
  }
  .word-paper :global(figure) {
    margin: 12px auto;
    max-width: 100%;
  }
  .word-paper :global(figure[data-wrap='inline']) {
    display: inline-block;
    vertical-align: middle;
    margin: 4px 10px;
  }
  .word-paper :global(figure[data-wrap='square_left']) {
    float: left;
    margin: 4px 18px 10px 0;
    text-align: left;
  }
  .word-paper :global(figure[data-wrap='square_right']) {
    float: right;
    margin: 4px 0 10px 18px;
    text-align: right;
  }
  .word-paper :global(figure[data-wrap='top_bottom']) {
    display: block;
    clear: both;
    margin: 14px auto;
  }
  .word-paper :global(figure img) {
    max-width: 100%;
    height: auto;
    border-radius: 4px;
    cursor: pointer;
  }
  .word-paper :global(figcaption),
  .word-paper :global(p.doc-caption) {
    font-size: 9.5pt;
    font-style: italic;
    opacity: 0.82;
    margin: 5px 0 10px;
    text-align: center;
    padding-left: 0;
    padding-right: 0;
    text-indent: 0;
  }
  .word-paper :global(.juno-lof-sub) {
    margin: 8px 0 3px;
    font-size: 10pt;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    opacity: 0.72;
  }
  .word-paper :global(.juno-lof-item) {
    margin: 2px 0;
    font-size: 10.5pt;
  }
  .word-paper :global(.juno-lof-link),
  .word-paper :global(.juno-lof-refresh) {
    color: inherit;
    text-decoration: none;
    border-bottom: 1px dotted rgba(100, 116, 139, 0.45);
  }
  .word-paper :global(.juno-lof-refresh) {
    font-size: 10pt;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid rgba(100, 116, 139, 0.35);
    opacity: 0.85;
  }
  .img-resize-frame {
    position: fixed;
    border: 1.5px solid var(--brand, #f97316);
    pointer-events: none;
    z-index: 8400;
    box-sizing: border-box;
  }
  .img-corner {
    position: absolute;
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: #ffffff;
    border: 2px solid var(--brand, #f97316);
    pointer-events: auto;
    padding: 0;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
  }
  .img-corner.nw { top: -6px; left: -6px; cursor: nwse-resize; }
  .img-corner.n { top: -6px; left: calc(50% - 5.5px); cursor: ns-resize; }
  .img-corner.ne { top: -6px; right: -6px; cursor: nesw-resize; }
  .img-corner.e { top: calc(50% - 5.5px); right: -6px; cursor: ew-resize; }
  .img-corner.se { bottom: -6px; right: -6px; cursor: nwse-resize; }
  .img-corner.s { bottom: -6px; left: calc(50% - 5.5px); cursor: ns-resize; }
  .img-corner.sw { bottom: -6px; left: -6px; cursor: nesw-resize; }
  .img-corner.w { top: calc(50% - 5.5px); left: -6px; cursor: ew-resize; }

  .img-rot-stem {
    position: absolute;
    top: -22px;
    left: calc(50% - 0.75px);
    width: 1.5px;
    height: 18px;
    background: var(--brand, #f97316);
    pointer-events: none;
  }
  .img-rot-handle {
    position: absolute;
    top: -36px;
    left: calc(50% - 11px);
    width: 22px;
    height: 22px;
    border-radius: 50%;
    border: 1.5px solid var(--brand, #f97316);
    background: var(--panel, #0f172a);
    color: var(--ink, #f8fafc);
    font-size: 12px;
    line-height: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    pointer-events: auto;
    cursor: grab;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
  }
  .img-float-drag-area {
    position: absolute;
    inset: 6px;
    pointer-events: auto;
    cursor: move;
  }
  .img-layout-trigger {
    position: absolute;
    top: 2px;
    right: -34px;
    width: 26px;
    height: 26px;
    border-radius: 7px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.4);
    background: rgba(var(--panel-rgb), 0.88);
    color: var(--ink);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    pointer-events: auto;
    cursor: pointer;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
  }
  .img-layout-trigger.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
  }
  .img-wrap-popover {
    position: absolute;
    top: 32px;
    right: -34px;
    width: 210px;
    padding: 8px;
    border-radius: 11px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.35);
    pointer-events: auto;
    display: flex;
    flex-direction: column;
    gap: 5px;
    z-index: 8450;
  }
  .iwp-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 600;
    color: var(--ink);
  }
  .iwp-x {
    border: none;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    font-size: 14px;
    line-height: 1;
  }
  .iwp-sec-lbl {
    font-size: 9.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    margin-top: 2px;
  }
  .iwp-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 4px;
  }
  .iwp-opt {
    padding: 4px 7px;
    border-radius: 6px;
    border: 0.65px solid rgba(var(--accent-rgb), 0.28);
    background: transparent;
    color: var(--ink);
    font-size: 10.5px;
    text-align: left;
    cursor: pointer;
  }
  .iwp-opt:hover {
    background: rgba(var(--accent-rgb), 0.14);
  }
  .iwp-opt.active {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .img-meta-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.38);
    z-index: 9000;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .img-meta-modal {
    width: min(360px, calc(100vw - 32px));
    padding: 14px 16px;
    border-radius: 14px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.35);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .imm-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    color: var(--ink);
  }
  .imm-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
  }
  .imm-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
  }
  .imm-inp {
    padding: 6px 9px;
    border-radius: 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .imm-foot {
    display: flex;
    justify-content: flex-end;
    gap: 6px;
  }
  .hf-logo-wrap {
    position: relative;
    display: inline-flex;
    align-items: center;
  }
  .hf-logo-resize {
    position: absolute;
    right: -4px;
    bottom: -4px;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    border: 1.5px solid var(--brand, #f97316);
    background: #ffffff;
    cursor: nwse-resize;
    padding: 0;
  }

  /* Word 7 Wrap Modes & 5 Picture Styles */
  .word-paper :global(figure[data-wrap='tight']),
  .word-paper :global(figure[data-wrap='through']) {
    float: left;
    margin: 4px 14px 8px 0;
    shape-outside: margin-box;
  }
  .word-paper :global(figure[data-wrap='behind']) {
    position: absolute;
    z-index: 0;
    margin: 0;
  }
  .word-paper :global(figure[data-wrap='in_front']) {
    position: absolute;
    z-index: 12;
    margin: 0;
  }
  .word-paper :global(img[data-img-style='rounded']) {
    border-radius: 14px;
  }
  .word-paper :global(img[data-img-style='shadow']) {
    border-radius: 6px;
    box-shadow: 0 10px 24px rgba(15, 23, 42, 0.34);
  }
  .word-paper :global(img[data-img-style='glass']) {
    border-radius: 12px;
    border: 1.5px solid rgba(255, 255, 255, 0.6);
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.24);
  }
  .word-paper :global(img[data-img-style='border']) {
    border: 2px solid #334155;
    padding: 3px;
    background: #ffffff;
  }
  .img-resize-badge {
    position: absolute;
    bottom: 6px;
    right: 6px;
    padding: 1px 6px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
  }
  .img-tb-sep {
    width: 1px;
    height: 16px;
    background: rgba(var(--accent-rgb), 0.25);
    margin: 0 2px;
  }
  .img-tb-btn.active {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
    font-weight: 700;
  }
  .img-tb-btn.accent {
    color: var(--accent);
    font-weight: 600;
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

  @page juno-portrait {
    size: portrait;
    margin: 0;
  }
  @page juno-landscape {
    size: landscape;
    margin: 0;
  }
  @media print {
    .word-outer-wrap {
      display: none !important;
    }
    .word-print-sheet {
      display: block !important;
      width: 100% !important;
      color: #000000 !important;
    }
    .wps-section {
      position: relative;
      box-sizing: border-box;
      width: 100%;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      page: juno-portrait;
      color: #111827;
    }
    .wps-section.is-landscape {
      page: juno-landscape;
    }
    .wps-section.break-before {
      break-before: page;
      page-break-before: always;
    }
    .wps-section.border-box {
      outline: 2px solid rgba(100, 116, 139, 0.65);
      outline-offset: -24px;
    }
    .wps-section.border-shadow {
      outline: 1.5px solid rgba(100, 116, 139, 0.7);
      outline-offset: -24px;
    }
    .wps-section.border-hairline {
      outline: 1px solid rgba(100, 116, 139, 0.45);
      outline-offset: -20px;
    }
    .wps-watermark {
      position: fixed;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%) rotate(-32deg);
      font-size: 54pt;
      font-weight: 700;
      color: rgba(100, 116, 139, 0.12);
      pointer-events: none;
      z-index: 0;
    }
    .wps-hf {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      align-items: center;
      gap: 10px;
      position: relative;
      z-index: 2;
    }
    .wps-hf.is-header {
      margin-bottom: 18px;
    }
    .wps-hf.is-header.has-rule {
      padding-bottom: 6px;
      border-bottom: 1px solid rgba(100, 116, 139, 0.45);
    }
    .wps-hf.is-footer {
      margin-top: auto;
      padding-top: 12px;
    }
    .wps-hf.is-footer.has-rule {
      padding-top: 8px;
      border-top: 1px solid rgba(100, 116, 139, 0.45);
    }
    .wps-hf.has-tint {
      padding: 6px 10px;
      border-radius: 4px;
    }
    .wps-section .word-paper {
      flex: 1;
      position: relative;
      z-index: 1;
    }
  }

  /* Phase 9: Word <-> Storyboard Linked Heading Badges, Peek Card & @Mention Autocomplete */
  .outline-row {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .outline-row .outline-item {
    flex: 1;
    min-width: 0;
  }
  .outline-sb-pill {
    padding: 3px 6px;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 700;
    color: var(--accent);
    background: rgba(var(--accent-rgb), 0.16);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    cursor: pointer;
    flex-shrink: 0;
  }
  .outline-sb-pill:hover {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .paper-sb-badges {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 6;
  }
  .paper-sb-badge {
    position: absolute;
    right: 10px;
    pointer-events: auto;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 700;
    color: #0f172a;
    background: color-mix(in srgb, var(--psb-col, #2e75b6) 20%, #ffffff);
    border: 1px solid color-mix(in srgb, var(--psb-col, #2e75b6) 55%, transparent);
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.12);
    cursor: pointer;
    white-space: nowrap;
  }
  .paper-sb-badge:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 10px rgba(15, 23, 42, 0.2);
  }
  .word-paper :global(span.word-sb-mention) {
    display: inline-block;
    padding: 0 5px;
    border-radius: 5px;
    background: rgba(46, 117, 182, 0.16);
    border: 1px solid rgba(46, 117, 182, 0.35);
    color: #1d4ed8;
    font-weight: 600;
    cursor: pointer;
  }
  .paper-dark .word-paper :global(span.word-sb-mention) {
    color: #93c5fd;
    background: rgba(59, 130, 246, 0.22);
  }
  .word-sb-portal {
    position: fixed;
    inset: 0;
    z-index: 9700;
    pointer-events: none;
  }
  .word-sb-backdrop {
    position: fixed;
    inset: 0;
    pointer-events: auto;
  }
  .word-sb-peek {
    position: fixed;
    pointer-events: auto;
    width: 292px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    border-top: 3px solid var(--peek-col, var(--brand));
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .wsp-head {
    display: flex;
    align-items: center;
    gap: 7px;
  }
  .wsp-type {
    font-size: 9.5px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }
  .wsp-title {
    flex: 1;
    font-size: 13px;
    color: var(--ink);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .wsp-x {
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 15px;
    cursor: pointer;
  }
  .wsp-sum {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--muted);
    max-height: 86px;
    overflow-y: auto;
  }
  .wsp-foot {
    display: flex;
    justify-content: flex-end;
  }
  .wsp-go {
    padding: 4px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
  }
  .word-mention-menu {
    position: fixed;
    pointer-events: auto;
    width: 248px;
    padding: 6px;
    border-radius: 11px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    border: 1px solid rgba(var(--accent-rgb), 0.36);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .wmm-head {
    font-size: 9.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    padding: 2px 6px 4px;
  }
  .wmm-item {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 5px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    text-align: left;
    cursor: pointer;
  }
  .wmm-item:hover,
  .wmm-item.active {
    background: rgba(var(--brand-rgb), 0.24);
  }
  .wmm-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .wmm-title {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 600;
  }
  .wmm-type {
    font-size: 10px;
    color: var(--muted);
  }
  /* Phase 3 Insert Widgets: SmartArt, WordArt, Signature Line, Quick Parts, Drop Cap In Margin, Categorized Symbols */
  .sym-pop {
    display: flex;
    flex-direction: column;
    gap: 6px;
    width: 248px;
    padding: 8px;
  }
  .sym-tabs {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 3px;
  }
  .sym-tab {
    padding: 3px 4px;
    border-radius: 6px;
    font-size: 10px;
    font-weight: 600;
    color: var(--muted);
    background: transparent;
    border: 1px solid transparent;
    cursor: pointer;
  }
  .sym-tab:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .sym-tab.active {
    color: var(--ink);
    background: rgba(var(--brand-rgb), 0.22);
    border-color: rgba(var(--brand-rgb), 0.5);
  }
  .sym-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 4px;
  }
  .word-paper :global(.doc-smartart) {
    margin: 14px 0;
    padding: 12px;
    border-radius: 10px;
    border: 1px solid rgba(46, 117, 182, 0.28);
    background: rgba(46, 117, 182, 0.05);
  }
  .word-paper :global(.doc-smartart.sa-process),
  .word-paper :global(.doc-smartart.sa-cycle) {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }
  .word-paper :global(.doc-smartart .sa-node) {
    flex: 1 1 110px;
    min-width: 96px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1.5px solid rgba(46, 117, 182, 0.48);
    background: rgba(255, 255, 255, 0.72);
    color: #1e293b;
    text-align: center;
  }
  .word-paper :global(.doc-smartart .sa-node.sa-pill) {
    border-radius: 999px;
  }
  .word-paper :global(.doc-smartart .sa-node p) {
    margin: 2px 0 0;
    font-size: 11pt;
  }
  .word-paper :global(.doc-smartart .sa-idx) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #2e75b6;
    color: #ffffff;
    font-size: 9pt;
    font-weight: 700;
  }
  .word-paper :global(.doc-smartart .sa-arrow) {
    font-size: 14pt;
    font-weight: 700;
    color: #2e75b6;
  }
  .word-paper :global(.doc-smartart.sa-hierarchy .sa-root) {
    display: flex;
    justify-content: center;
    margin-bottom: 10px;
  }
  .word-paper :global(.doc-smartart.sa-hierarchy .sa-root-node) {
    max-width: 240px;
    background: rgba(46, 117, 182, 0.14);
  }
  .word-paper :global(.doc-smartart.sa-hierarchy .sa-branch-row) {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: center;
  }
  .word-paper :global(.doc-smartart.sa-list) {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .word-paper :global(.doc-smartart .sa-list-row) {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 7px 10px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.72);
    border-left: 3px solid #2e75b6;
    color: #1e293b;
  }
  .word-paper :global(.doc-smartart .sa-list-txt p) {
    margin: 2px 0 0;
    font-size: 10pt;
    opacity: 0.8;
  }
  .word-paper :global(.doc-wordart) {
    margin: 14px 0;
    padding: 10px 14px;
    text-align: center;
  }
  .word-paper :global(.doc-wordart p) {
    margin: 0;
    font-size: 26pt;
    font-weight: 800;
    line-height: 1.15;
    letter-spacing: -0.02em;
  }
  .word-paper :global(.doc-wordart.wa-editorial p) {
    font-family: Georgia, 'Times New Roman', serif;
    letter-spacing: 0.04em;
    border-bottom: 2px solid currentColor;
    display: inline-block;
    padding-bottom: 4px;
  }
  .word-paper :global(.doc-wordart.wa-gradient p) {
    color: #2e75b6;
    text-shadow: 0 2px 10px rgba(46, 117, 182, 0.28);
  }
  .word-paper :global(.doc-wordart.wa-outline p) {
    color: transparent;
    -webkit-text-stroke: 1.4px #1e293b;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .word-paper :global(.doc-wordart.wa-glass) {
    border-radius: 12px;
    border: 1px solid rgba(46, 117, 182, 0.35);
    background: rgba(46, 117, 182, 0.08);
  }
  .word-paper :global(.doc-signature) {
    margin: 22px 0 12px;
    max-width: 280px;
  }
  .word-paper :global(.doc-signature .sig-line) {
    height: 28px;
    border-bottom: 1.5px solid currentColor;
    margin-bottom: 5px;
    opacity: 0.72;
  }
  .word-paper :global(.doc-signature .sig-name) {
    margin: 0;
    font-size: 11pt;
  }
  .word-paper :global(.doc-signature .sig-role) {
    margin: 1px 0 0;
    font-size: 9.5pt;
    opacity: 0.72;
  }
  .word-paper :global(.doc-quickpart) {
    padding: 0 3px;
    border-radius: 3px;
    background: rgba(46, 117, 182, 0.1);
  }
  .word-paper :global(p.doc-dropcap-margin) {
    position: relative;
    padding-left: 3.1em;
  }
  .word-paper :global(p.doc-dropcap-margin::first-letter) {
    float: left;
    margin-left: -1.1em;
    font-size: 3.1em;
    line-height: 0.82;
    font-weight: 700;
    font-family: Georgia, serif;
  }
  /* Phase 4 References & View Styles */
  .word-paper :global(.juno-toc.toc-modern) {
    border-left: 4px solid #2e75b6;
    background: rgba(46, 117, 182, 0.05);
    padding: 12px 16px;
    border-radius: 8px;
  }
  .word-paper :global(.juno-toc.toc-minimal) {
    border: none;
    border-top: 1px solid rgba(100, 116, 139, 0.32);
    border-bottom: 1px solid rgba(100, 116, 139, 0.32);
    background: transparent;
    padding: 10px 4px;
  }
  .word-paper :global(.doc-index-mark) {
    border-bottom: 1px dotted #10b981;
  }
  .word-paper :global(.doc-toa-mark) {
    border-bottom: 1px dotted #8b5cf6;
  }
  .word-paper :global(.doc-index),
  .word-paper :global(.doc-toa),
  .word-paper :global(.doc-bibliography) {
    margin: 16px 0;
    padding: 12px 16px;
    border-radius: 8px;
    border: 1px solid rgba(100, 116, 139, 0.28);
    background: rgba(100, 116, 139, 0.04);
  }
  .word-paper :global(.doc-idx-cols) {
    column-count: 2;
    column-gap: 24px;
    margin-top: 8px;
  }
  .word-paper :global(.doc-idx-letter) {
    margin: 8px 0 2px;
    font-size: 11.5pt;
    border-bottom: 1px solid rgba(100, 116, 139, 0.25);
  }
  .word-paper :global(.doc-idx-item),
  .word-paper :global(.doc-toa-item) {
    margin: 2px 0;
    font-size: 10.5pt;
  }
  .word-paper :global(.doc-toa-cat-h) {
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-size: 10pt;
  }
  /* View Modes: Web Layout, Draft View, Gridlines, Split Window */
  .paper-scroll.view-web .paper-zoom-frame,
  .paper-scroll.view-web .paper-scale-stage {
    width: 100% !important;
    transform: none !important;
  }
  .paper-scroll.view-web .page-sheets-backdrop {
    display: none;
  }
  .paper-scroll.view-web .word-paper {
    width: 100% !important;
    max-width: 1180px;
    margin: 0 auto;
    background: rgba(255, 255, 255, 0.96);
    color: #1e293b;
    border-radius: 10px;
    min-height: calc(100vh - 180px);
    padding: 28px 44px !important;
  }
  .paper-scroll.view-draft .page-sheets-backdrop {
    display: none;
  }
  .paper-scroll.view-draft .word-paper {
    background: rgba(255, 255, 255, 0.96);
    color: #1e293b;
    border-radius: 6px;
    border: 1px dashed rgba(100, 116, 139, 0.35);
    padding: 20px 36px !important;
  }
  .paper-scroll.show-gridlines .word-paper {
    background-image:
      linear-gradient(to right, rgba(46, 117, 182, 0.14) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(46, 117, 182, 0.14) 1px, transparent 1px);
    background-size: 24px 24px;
  }
  .split-ref-pane {
    height: 36%;
    min-height: 150px;
    max-height: 46%;
    display: flex;
    flex-direction: column;
    background: rgba(var(--panel-rgb), 0.72);
    flex-shrink: 0;
  }
  .split-ref-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
  }
  .split-ref-acts {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .split-ref-body {
    flex: 1;
    overflow-y: auto;
    padding: 16px 28px;
    font-size: 11.5pt;
    line-height: 1.5;
  }
  /* Manage Sources Modal */
  .src-modal-body {
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .src-form {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .src-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    max-height: 260px;
    overflow-y: auto;
  }
  .src-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 8px 10px;
    border-radius: 9px;
  }
  .src-meta {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 12px;
    color: var(--ink);
  }
  .src-meta span {
    font-size: 11px;
    color: var(--muted);
  }
  .src-acts {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }
  .src-foot {
    display: flex;
    justify-content: flex-end;
  }
  /* Immersive Reader Overlay */
  .imm-overlay {
    position: fixed;
    inset: 0;
    z-index: 9500;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .imm-overlay.imm-sepia {
    background: #f6f0e4;
    color: #2b241c;
  }
  .imm-overlay.imm-light {
    background: #ffffff;
    color: #111827;
  }
  .imm-overlay.imm-dark {
    background: #0f172a;
    color: #e2e8f0;
  }
  .imm-bar {
    position: relative;
    z-index: 20;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 18px;
    background: rgba(var(--panel-rgb), 0.92);
    color: var(--ink);
  }
  .imm-title {
    font-size: 13px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .imm-ctrl-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 7px;
  }
  .imm-rng {
    width: 78px;
    accent-color: var(--brand);
  }
  .imm-scroll {
    flex: 1;
    overflow-y: auto;
    padding: 44px 24px 96px;
  }
  .imm-doc {
    max-width: 740px;
    margin: 0 auto;
    font-family: Georgia, 'Times New Roman', serif;
  }
  .imm-doc.sp-normal {
    line-height: 1.65;
    letter-spacing: 0.01em;
    word-spacing: 0.04em;
  }
  .imm-doc.sp-wide {
    line-height: 1.95;
    letter-spacing: 0.04em;
    word-spacing: 0.14em;
  }
  .imm-doc.sp-extra {
    line-height: 2.25;
    letter-spacing: 0.07em;
    word-spacing: 0.24em;
  }
  .imm-mask-top,
  .imm-mask-bot {
    position: fixed;
    left: 0;
    right: 0;
    background: rgba(0, 0, 0, 0.52);
    pointer-events: none;
    z-index: 10;
    transition: height 80ms ease-out, top 80ms ease-out;
  }
  .imm-mask-top {
    top: 52px;
  }
  .imm-mask-bot {
    bottom: 0;
  }
</style>

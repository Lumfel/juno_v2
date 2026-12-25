<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import ProofreadSidebar from './ProofreadSidebar.svelte';
  import SlideCanvas from './SlideCanvas.svelte';
  import WordDictionarySidebar from './WordDictionarySidebar.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import ColorPalettePicker from './shared/ColorPalettePicker.svelte';
  import ContextMenu, { type ContextMenuItem, type ContextMenuMiniToolbar } from './shared/ContextMenu.svelte';
  import FontFamilyPicker from './shared/FontFamilyPicker.svelte';
  import QuickInsertPalette, { type QuickInsertItem } from './shared/QuickInsertPalette.svelte';
  import SvgIconPickerModal from './shared/SvgIconPickerModal.svelte';
  import type { SlidesGalleryTemplate } from './shared/TemplateGalleryStrip.svelte';
  import FindReplaceBar from './word/FindReplaceBar.svelte';
  import { getOfflineIcon, type OfflineIconDef } from '../lib/offlineIcons';
  import SlidesRibbon, {
    LAYOUT_SWITCHER_OPTIONS,
    type ArrangeAction,
    type ExtendedSlideTransition,
    type SlideLayoutPresetId,
    type SlidesRibbonTab,
    type TransitionEasing
  } from './slides/SlidesRibbon.svelte';
  import AnimationTimelinePane from './slides/AnimationTimelinePane.svelte';
  import AccessibilityCheckerModal, { type A11yIssue } from './slides/AccessibilityCheckerModal.svelte';
  import CustomShowsModal from './slides/CustomShowsModal.svelte';
  import HandoutPrintModal, { type SlidePrintLayout } from './slides/HandoutPrintModal.svelte';
  import SpeakerNotesDrawer from './slides/SpeakerNotesDrawer.svelte';
  import EquationInsertModal from './slides/EquationInsertModal.svelte';
  import ImageCropModal from './slides/ImageCropModal.svelte';
  import MediaEmbedModal from './slides/MediaEmbedModal.svelte';
  import PresenterViewOverlay from './slides/PresenterViewOverlay.svelte';
  import SlideHeaderFooterModal from './slides/SlideHeaderFooterModal.svelte';
  import SlideMasterBar from './slides/SlideMasterBar.svelte';
  import SlideRulers from './slides/SlideRulers.svelte';
  import SlideStageEnhancer from './slides/SlideStageEnhancer.svelte';
  import {
    ANIM_PRESETS,
    ANIM_PRESET_MAP,
    defaultSlideHeaderFooter,
    defaultSlideMaster,
    deleteOfflineMediaBlob,
    emptyDeckMeta,
    hasNonEmptyCrop,
    loadDeckMeta,
    resolveEffectiveSlideHf,
    resolveElementAnim,
    resolveSlideSectionName,
    saveDeckMeta,
    type DeckExtendedMeta,
    type ElementAnimConfig,
    type ExtendedAnimPreset,
    type ImageCropRect,
    type MotionPathConfig,
    type MotionPathKind,
    type SlideMediaItem,
    type SlideSectionDivider
  } from './slides/slideMeta';
  import { computeCardAnchor } from '../lib/grammarHighlight';
  import { escapeHtml, isSafeLocalImgSrc, sanitizeCssColor, sanitizeCssGradient } from '../lib/sanitizeHtml';
  import { THEMES as JUNO_THEMES, type ThemeKey } from '../lib/themes';
  import {
    addPersonalDictionaryWord,
    checkGrammar,
    convertDialect,
    createDeck,
    createDocument,
    deleteDeck,
    getDeckExportUrl,
    getGallery,
    importPptxFile,
    listDecks,
    translateOffline,
    updateDeck,
    uploadDocumentMedia,
    type ChartKind,
    type ConnectorPort,
    type ConnectorStyle,
    type DeckThemePreset,
    type DeckThemeSpec,
    type DialectCode,
    type GalleryItem,
    type GrammarCheckResult,
    type GrammarFinding,
    type ImageColorFilter,
    type ImageCropShape,
    type LangCode,
    type MergedSvgPath,
    type ShapeKind,
    type ShapeMergeOp,
    type SlideCustomShow,
    type SlideData,
    type SlideDeck,
    type SlideElement,
    type SlideHeaderFooterConfig,
    type SlideHfZone,
    type SlideLayout,
    type SlideMasterConfig,
    type SlideTransition,
    type TranslationResult
  } from '../lib/bridge';

  interface Props {
    themeKey?: ThemeKey;
    onAskAi: (promptText: string) => void;
    onNotify: (msg: string) => void;
  }

  let { themeKey = 'paul', onAskAi, onNotify }: Props = $props();

  const THEMES: Record<DeckThemePreset, DeckThemeSpec> = {
    match_juno: {
      name: 'Match Juno Theme',
      bg: '#0A1329',
      surface: '#0F2342',
      ink: '#E8F0FB',
      muted: '#9FB9D8',
      accent: '#B9D3EE'
    },
    juno_night: {
      name: 'Juno Night',
      bg: '#0A1329',
      surface: '#112242',
      ink: '#F1F5F9',
      muted: '#B9D3EE',
      accent: '#FF7A3D'
    },
    swiss_white: {
      name: 'Swiss White',
      bg: '#F8FAFC',
      surface: '#FFFFFF',
      ink: '#111827',
      muted: '#475569',
      accent: '#E11D48'
    },
    editorial_warm: {
      name: 'Editorial Warm',
      bg: '#FAF6EE',
      surface: '#F3EBDC',
      ink: '#292524',
      muted: '#78716C',
      accent: '#C2410C'
    },
    emerald_exec: {
      name: 'Emerald Executive',
      bg: '#06281E',
      surface: '#0B3B2D',
      ink: '#ECFDF5',
      muted: '#A7F3D0',
      accent: '#F59E0B'
    },
    monochrome_noir: {
      name: 'Monochrome Noir',
      bg: '#09090B',
      surface: '#18181B',
      ink: '#FAFAFA',
      muted: '#A1A1AA',
      accent: '#E4E4E7'
    },
    gradient_prism: {
      name: 'Gradient Prism',
      bg: '#1E1B4B',
      surface: '#2E1065',
      ink: '#EEF2FF',
      muted: '#C7D2FE',
      accent: '#38BDF8'
    }
  };

  const THEME_KEYS: DeckThemePreset[] = [
    'match_juno',
    'juno_night',
    'swiss_white',
    'editorial_warm',
    'emerald_exec',
    'monochrome_noir',
    'gradient_prism'
  ];

  const GRADIENT_PRESETS: Array<{ label: string; css: string }> = [
    { label: 'None (Theme)', css: '' },
    { label: 'Deep Cosmos', css: 'linear-gradient(135deg, #0a1329 0%, #1d3b72 100%)' },
    { label: 'Sunset Coral', css: 'linear-gradient(135deg, #1e1b4b 0%, #9a3412 100%)' },
    { label: 'Emerald Mist', css: 'linear-gradient(135deg, #052e2b 0%, #0f766e 100%)' },
    { label: 'Swiss Frost', css: 'linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%)' }
  ];

  const STARTER_LAYOUTS: Array<{ id: SlideLayout; label: string }> = [
    { id: 'title', label: 'Title Cover' },
    { id: 'title_body', label: 'Title + Bullets' },
    { id: 'two_column', label: 'Two Columns' },
    { id: 'image_right', label: 'Text + Image' },
    { id: 'image_full', label: 'Full Showcase' },
    { id: 'quote', label: 'Editorial Quote' },
    { id: 'kpi_metrics', label: 'KPI Chart + Table' },
    { id: 'blank', label: 'Blank Canvas' }
  ];

  const LANG_NAMES: Record<LangCode, string> = {
    en: 'English',
    hil: 'Hiligaynon',
    tl: 'Tagalog',
    fr: 'French',
    es: 'Spanish',
    ja: 'Japanese'
  };
  const LANG_ORDER: LangCode[] = ['en', 'hil', 'tl', 'fr', 'es', 'ja'];

  // Deck state
  let decks = $state<SlideDeck[]>([]);
  let activeDeckId = $state<number | null>(null);
  let deckTitle = $state('Untitled Deck');
  let dialect = $state<DialectCode>('en-US');
  let grammarRegister = $state<'formal' | 'casual'>('formal');
  let themePreset = $state<DeckThemePreset>('juno_night');
  let slides = $state<SlideData[]>([]);
  let activeSlideIdx = $state(0);
  let selectedElId = $state<string | null>(null);
  let selectedElIds = $state<string[]>([]);
  let clipboardEls = $state<SlideElement[]>([]);
  let sorterMode = $state(false);
  let dragSlideIdx = $state<number | null>(null);
  let saveState = $state<'saved' | 'saving' | 'dirty'>('saved');

  // Undo / Redo history stacks (serialized slides snapshots)
  let undoStack = $state<string[]>([]);
  let redoStack = $state<string[]>([]);

  // Ribbon & Inspector UI state
  let ribbonTab = $state<SlidesRibbonTab>('home');
  let sidebarTab = $state<'format' | 'grammar' | 'dictionary' | 'translate'>('format');
  let showAddSlideMenu = $state(false);
  let addSlideMenuPos = $state({ x: 260, y: 150 });
  let showGalleryModal = $state(false);
  let showCropModal = $state(false);
  let showEquationModal = $state(false);
  let showMediaModal = $state(false);
  let showWebEmbedModal = $state(false);
  let showAccessibilityModal = $state(false);
  let showHandoutPrintModal = $state(false);
  let printLayout = $state<SlidePrintLayout>('full_slide');
  let showSlidesIconPicker = $state(false);
  let showSlidesQuickInsert = $state(false);
  let slidesQuickInsertPos = $state({ x: 360, y: 190 });
  let isStageDropActive = $state(false);

  // Deck-Wide Find & Replace (`Ctrl+H` / `Ctrl+F`)
  let showDeckFindBar = $state(false);
  let deckFindQuery = $state('');
  let deckReplaceQuery = $state('');
  let deckFindCase = $state(false);
  let deckFindWholeWord = $state(false);
  let deckFindActiveIdx = $state(0);

  interface DeckFindHit {
    slideIdx: number;
    slideId: string;
    target: 'element' | 'table' | 'notes';
    elId?: string;
    rowIdx?: number;
    colIdx?: number;
    start: number;
    end: number;
  }

  const SLIDES_QUICK_INSERT_ITEMS: QuickInsertItem[] = [
    { id: 'text', label: 'Text Box', description: 'Editable typography box', icon: 'T', keywords: ['heading', 'paragraph'] },
    { id: 'shape', label: 'Shape', description: 'Rounded card / vector shape', icon: '▢', keywords: ['box', 'rect', 'circle'] },
    { id: 'code', label: 'Code Block', description: 'Styled monospace code card', icon: '</>', keywords: ['snippet', 'pre', 'program'] },
    { id: 'equation', label: 'Equation', description: 'Math / Unicode formula block', icon: '∑', keywords: ['math', 'formula'] },
    { id: 'table', label: 'Table', description: 'Inline-editable data grid', icon: '▦', keywords: ['grid', 'rows', 'columns'] },
    { id: 'chart', label: 'Chart', description: 'Bar / Line / Donut data visual', icon: '📊', keywords: ['graph', 'metrics', 'kpi'] },
    { id: 'image', label: 'Image', description: 'Upload local image from disk', icon: '🖼', keywords: ['photo', 'picture', 'upload'] },
    { id: 'gallery', label: 'Juno Gallery', description: 'Insert artwork from Juno Gallery', icon: '🎨', keywords: ['art', '3d'] },
    { id: 'icon', label: 'SVG Icon', description: '44 crisp offline stroke icons', icon: '✦', keywords: ['vector', 'symbol', 'graphic'] },
    { id: 'web', label: 'Live Web', description: 'Interactive website embed card', icon: '🌐', keywords: ['iframe', 'demo', 'url'] }
  ];

  function buildDeckFindRegex(): RegExp | null {
    if (!deckFindQuery) return null;
    const escaped = deckFindQuery.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pattern = deckFindWholeWord ? `\\b${escaped}\\b` : escaped;
    return new RegExp(pattern, deckFindCase ? 'g' : 'gi');
  }

  const deckFindMatches = $derived.by<DeckFindHit[]>(() => {
    const re = buildDeckFindRegex();
    if (!re) return [];
    const hits: DeckFindHit[] = [];
    const scanText = (
      txt: string,
      slideIdx: number,
      slideId: string,
      target: DeckFindHit['target'],
      extra: Partial<DeckFindHit> = {}
    ) => {
      if (!txt) return;
      re.lastIndex = 0;
      let m: RegExpExecArray | null;
      while ((m = re.exec(txt)) !== null) {
        hits.push({
          slideIdx,
          slideId,
          target,
          ...extra,
          start: m.index,
          end: m.index + m[0].length
        });
        if (m[0].length === 0) re.lastIndex += 1;
        if (hits.length >= 2000) return;
      }
    };
    for (let sIdx = 0; sIdx < slides.length; sIdx += 1) {
      const s = slides[sIdx];
      for (const el of s.elements ?? []) {
        if ((el.kind === 'text' || el.kind === 'shape') && el.text) {
          scanText(el.text, sIdx, s.id, 'element', { elId: el.id });
        } else if (el.kind === 'table' && el.rows) {
          for (let rIdx = 0; rIdx < el.rows.length; rIdx += 1) {
            for (let cIdx = 0; cIdx < el.rows[rIdx].length; cIdx += 1) {
              scanText(el.rows[rIdx][cIdx], sIdx, s.id, 'table', { elId: el.id, rowIdx: rIdx, colIdx: cIdx });
            }
          }
        }
        if (hits.length >= 2000) return hits;
      }
      if (s.notes) {
        scanText(s.notes, sIdx, s.id, 'notes');
      }
      if (hits.length >= 2000) return hits;
    }
    return hits;
  });

  $effect(() => {
    if (deckFindActiveIdx >= deckFindMatches.length) {
      deckFindActiveIdx = 0;
    }
  });

  function focusDeckFindMatch(idx: number) {
    if (deckFindMatches.length === 0) return;
    const safeIdx = ((idx % deckFindMatches.length) + deckFindMatches.length) % deckFindMatches.length;
    deckFindActiveIdx = safeIdx;
    const hit = deckFindMatches[safeIdx];
    if (!hit) return;
    activeSlideIdx = hit.slideIdx;
    selectedSlideIds = [hit.slideId];
    if (hit.target === 'notes') {
      notesExpanded = true;
      selectedElId = null;
      selectedElIds = [];
    } else if (hit.elId) {
      selectedElId = hit.elId;
      selectedElIds = [hit.elId];
    }
  }

  function replaceCurrentDeckMatch() {
    if (deckFindMatches.length === 0) return;
    const hit = deckFindMatches[deckFindActiveIdx];
    if (!hit) return;
    pushUndoSnapshot();
    slides = slides.map((s, sIdx) => {
      if (sIdx !== hit.slideIdx) return s;
      if (hit.target === 'notes') {
        const txt = s.notes || '';
        return { ...s, notes: txt.slice(0, hit.start) + deckReplaceQuery + txt.slice(hit.end) };
      }
      const nextEls = (s.elements ?? []).map((el) => {
        if (el.id !== hit.elId) return el;
        if (hit.target === 'element') {
          const txt = el.text || '';
          return { ...el, text: txt.slice(0, hit.start) + deckReplaceQuery + txt.slice(hit.end) };
        }
        if (hit.target === 'table' && hit.rowIdx !== undefined && hit.colIdx !== undefined && el.rows) {
          const nextRows = el.rows.map((row, ri) =>
            ri === hit.rowIdx
              ? row.map((cell, ci) =>
                  ci === hit.colIdx ? cell.slice(0, hit.start) + deckReplaceQuery + cell.slice(hit.end) : cell
                )
              : [...row]
          );
          return { ...el, rows: nextRows };
        }
        return el;
      });
      return { ...s, elements: nextEls };
    });
    scheduleSave();
    queueMicrotask(() => {
      if (deckFindMatches.length > 0) focusDeckFindMatch(deckFindActiveIdx);
    });
  }

  function replaceAllDeckMatches() {
    const re = buildDeckFindRegex();
    if (!re || deckFindMatches.length === 0) return;
    const total = deckFindMatches.length;
    const touchedSlides = new Set<number>();
    pushUndoSnapshot();
    const doReplace = (txt: string, sIdx: number): string => {
      re.lastIndex = 0;
      if (!re.test(txt)) return txt;
      touchedSlides.add(sIdx);
      re.lastIndex = 0;
      return txt.replace(re, () => deckReplaceQuery);
    };
    slides = slides.map((s, sIdx) => {
      const nextNotes = s.notes ? doReplace(s.notes, sIdx) : s.notes;
      const nextEls = (s.elements ?? []).map((el) => {
        if ((el.kind === 'text' || el.kind === 'shape') && el.text) {
          return { ...el, text: doReplace(el.text, sIdx) };
        }
        if (el.kind === 'table' && el.rows) {
          return { ...el, rows: el.rows.map((row) => row.map((cell) => doReplace(cell, sIdx))) };
        }
        return el;
      });
      return { ...s, notes: nextNotes, elements: nextEls };
    });
    scheduleSave();
    onNotify(`Replaced ${total} occurrence${total === 1 ? '' : 's'} across ${touchedSlides.size} slide${touchedSlides.size === 1 ? '' : 's'}.`);
  }

  function insertCodeBlockOnSlide() {
    addElementToSlide({
      kind: 'text',
      role: 'code',
      x: 14,
      y: 24,
      w: 72,
      h: 44,
      rotation: 0,
      opacity: 1,
      locked: false,
      shadow: true,
      text: '// typescript\nexport function runJuno(input: string) {\n  return input.trim();\n}',
      font_family: 'Consolas, monospace',
      font_size: 15,
      line_height: 1.45,
      color: '#e2e8f0',
      bg_color: '#0f172a',
      align: 'left'
    });
  }

  function insertOfflineIconOnSlide(icon: OfflineIconDef, color: string) {
    showSlidesIconPicker = false;
    addElementToSlide({
      kind: 'shape',
      shape_kind: 'rounded',
      icon_id: icon.id,
      x: 42,
      y: 34,
      w: 14,
      h: 24,
      rotation: 0,
      opacity: 1,
      locked: false,
      fill: 'transparent',
      stroke: color,
      stroke_width: 2,
      text: '',
      text_color: color,
      font_size: 14
    });
    onNotify(`Inserted "${icon.label}" SVG icon.`);
  }

  async function uploadAndInsertSlideImages(files: File[]) {
    const allowed = files.filter((f) =>
      ['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes((f.type || '').toLowerCase()) ||
      /\.(png|jpe?g|webp|gif)$/i.test(f.name || '')
    );
    if (allowed.length === 0) return;
    let count = 0;
    for (const rawFile of allowed) {
      try {
        const ext = (rawFile.type.split('/')[1] || 'png').replace('jpeg', 'jpg').replace(/[^a-z0-9]/gi, '') || 'png';
        const named = rawFile.name && rawFile.name.includes('.')
          ? rawFile
          : new File([rawFile], `slide_paste_${Date.now()}_${count}.${ext}`, { type: rawFile.type || 'image/png' });
        const res = await uploadDocumentMedia(named);
        addElementToSlide({
          kind: 'image',
          x: Math.min(54, 22 + count * 4),
          y: Math.min(44, 16 + count * 4),
          w: 52,
          h: 60,
          rotation: 0,
          opacity: 1,
          locked: false,
          src_kind: 'media',
          filename: res.media.filename,
          fit: 'contain',
          radius: 10
        });
        count += 1;
      } catch (err) {
        onNotify(err instanceof Error ? err.message : 'Image upload failed.');
      }
    }
    if (count > 0) {
      onNotify(`Inserted ${count} image${count === 1 ? '' : 's'} onto slide.`);
    }
  }

  function handleSlidesPaste(e: ClipboardEvent) {
    if (presenting || sorterMode) return;
    const active = document.activeElement as HTMLElement | null;
    const tag = active?.tagName;
    const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(active?.isContentEditable);
    if (typing) return;

    const items = Array.from(e.clipboardData?.items ?? []);
    const imgs: File[] = [];
    for (const it of items) {
      if (it.kind === 'file' && it.type.startsWith('image/')) {
        const f = it.getAsFile();
        if (f) imgs.push(f);
      }
    }
    if (imgs.length > 0) {
      e.preventDefault();
      void uploadAndInsertSlideImages(imgs);
      return;
    }
    if (clipboardEls.length > 0) {
      e.preventDefault();
      pasteClipboardElements();
    }
  }

  function handleStageDragOver(e: DragEvent) {
    if (presenting || sorterMode) return;
    const types = Array.from(e.dataTransfer?.types ?? []);
    if (types.includes('Files')) {
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      isStageDropActive = true;
    }
  }

  function handleStageDragLeave(e: DragEvent) {
    const rel = e.relatedTarget as Node | null;
    if (!rel || !(e.currentTarget as HTMLElement).contains(rel)) {
      isStageDropActive = false;
    }
  }

  function handleStageDrop(e: DragEvent) {
    isStageDropActive = false;
    if (presenting || sorterMode) return;
    const files = Array.from(e.dataTransfer?.files ?? []);
    const imgs = files.filter((f) => f.type.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(f.name));
    if (imgs.length > 0) {
      e.preventDefault();
      void uploadAndInsertSlideImages(imgs);
    }
  }

  function openSlidesQuickInsert() {
    const rect = editorStageFrameEl?.getBoundingClientRect();
    slidesQuickInsertPos = {
      x: rect ? rect.left + Math.max(24, rect.width * 0.5 - 155) : Math.round(window.innerWidth * 0.5 - 155),
      y: rect ? Math.max(88, rect.top + 48) : 180
    };
    showSlidesQuickInsert = true;
  }

  function handleSlidesQuickInsertSelect(item: QuickInsertItem) {
    showSlidesQuickInsert = false;
    switch (item.id) {
      case 'text':
        insertTextBox();
        break;
      case 'shape':
        insertShape('rounded');
        break;
      case 'code':
        insertCodeBlockOnSlide();
        break;
      case 'equation':
        showEquationModal = true;
        break;
      case 'table':
        insertTable();
        break;
      case 'chart':
        insertChart('bar');
        break;
      case 'image':
        imgInputEl?.click();
        break;
      case 'gallery':
        void openGalleryModal();
        break;
      case 'icon':
        showSlidesIconPicker = true;
        break;
      case 'web':
        webDraftErr = '';
        showWebEmbedModal = true;
        break;
    }
  }
  let webDraftUrl = $state('http://localhost:3000');
  let webDraftTitle = $state('');
  let webDraftZoom = $state(100);
  let webDraftErr = $state('');
  let loadedWebEmbedIds = $state<Record<string, boolean>>({});
  let webReloadNonce = $state<Record<string, number>>({});
  let fullSizeWebElId = $state<string | null>(null);
  let presentStageRect = $state<{ left: number; top: number; width: number; height: number } | null>(null);
  let webDrag: {
    id: string;
    mode: 'move' | 'se';
    startX: number;
    startY: number;
    origX: number;
    origY: number;
    origW: number;
    origH: number;
  } | null = null;
  let editorStageFrameEl = $state<HTMLDivElement | null>(null);

  type ExtSlideElement = Omit<SlideElement, 'kind'> & {
    kind: SlideElement['kind'] | 'web_embed' | 'media';
    morph_id?: string;
    label?: string;
    url?: string;
    zoom?: number;
    interactive?: boolean;
    img_filter?: string;
    media_kind?: 'video' | 'audio';
    poster?: string;
  };
  type ExtSlideData = Omit<SlideData, 'transition' | 'elements'> & {
    transition?: ExtendedSlideTransition;
    transition_easing?: TransitionEasing;
    elements?: ExtSlideElement[];
  };

  interface MorphTrackItem {
    key: string;
    role: 'matched' | 'enter' | 'exit';
    fromEl: ExtSlideElement | null;
    toEl: ExtSlideElement | null;
  }

  let morphOverlay = $state<{
    runId: number;
    target: 'editor' | 'present';
    durationMs: number;
    easing: string;
    fromBgStyle: string;
    bgStyle: string;
    stageWidth: number;
    stageHeight: number;
    items: MorphTrackItem[];
  } | null>(null);
  let morphClearTimer: ReturnType<typeof setTimeout> | null = null;
  let morphRunSeq = 0;
  let morphRunAnims: Animation[] = [];
  let snapToGrid = $state(false);
  let showGuides = $state(false);
  let showRulers = $state(false);
  let notesExpanded = $state(false);
  let aspectRatio = $state<'16:9' | '4:3'>('16:9');
  let stageZoom = $state<number>(100);
  let showLayersPane = $state(false);
  let dragLayerId = $state<string | null>(null);
  let nudgeUndoTimer: ReturnType<typeof setTimeout> | null = null;
  const hasEyeDropper = typeof window !== 'undefined' && 'EyeDropper' in window;
  let highlighterMode = $state(false);
  let highlighterColor = $state('#fde047');
  let hlCanvasEl = $state<HTMLCanvasElement | null>(null);
  let hlDrawing = false;
  let deckMeta = $state<DeckExtendedMeta>(emptyDeckMeta());
  let showHeaderFooterModal = $state(false);
  let slideMasterMode = $state(false);
  let connectorTool = $state<ConnectorStyle | null>(null);
  let showAnimationPane = $state(false);
  let playingAnimElId = $state<string | null>(null);
  let showCustomShowsModal = $state(false);
  let activeCustomShow = $state<SlideCustomShow | null>(null);
  let galleryPickTarget = $state<'slide' | 'master_logo'>('slide');
  let masterLogoInputEl = $state<HTMLInputElement | null>(null);
  let selectedMediaId = $state<string | null>(null);
  let elementGroups = $state<Record<string, string[]>>({});
  let formatPainterStyle = $state<Partial<SlideElement> | null>(null);
  const formatPainterActive = $derived(formatPainterStyle !== null);
  let ctxMenu = $state<{ open: boolean; x: number; y: number; items: ContextMenuItem[] }>({
    open: false,
    x: 0,
    y: 0,
    items: []
  });
  let propTextAreaEl = $state<HTMLTextAreaElement | null>(null);
  let previewRevealStep = $state<number | null>(null);
  let animReplayNonce = $state(0);
  let previewTimers: Array<ReturnType<typeof setTimeout>> = [];

  function toggleAddSlideMenu(e: MouseEvent) {
    if (showAddSlideMenu) {
      showAddSlideMenu = false;
      return;
    }
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    addSlideMenuPos = { x: Math.max(12, Math.min(window.innerWidth - 200, r.left)), y: r.bottom + 6 };
    showAddSlideMenu = true;
  }
  let galleryItems = $state<GalleryItem[]>([]);
  let pptxInputEl = $state<HTMLInputElement | null>(null);
  let imgInputEl = $state<HTMLInputElement | null>(null);

  const SLIDES_UI_PREFS_KEY = 'juno_slides_ui_v1';
  function loadSlidesUiPrefs(): { showLeft: boolean; showRight: boolean; focus: boolean } {
    if (typeof localStorage === 'undefined') return { showLeft: false, showRight: false, focus: false };
    try {
      const raw = JSON.parse(localStorage.getItem(SLIDES_UI_PREFS_KEY) || '{}') as Record<string, unknown>;
      return {
        showLeft: raw.showLeft === true,
        showRight: raw.showRight === true,
        focus: raw.focus === true
      };
    } catch {
      return { showLeft: false, showRight: false, focus: false };
    }
  }
  const initialUiPrefs = loadSlidesUiPrefs();
  let showLeftSidebar = $state(initialUiPrefs.showLeft);
  let showRightSidebar = $state(initialUiPrefs.showRight);
  let focusMode = $state(initialUiPrefs.focus);

  function persistSlidesUiPrefs() {
    if (typeof localStorage === 'undefined') return;
    try {
      localStorage.setItem(
        SLIDES_UI_PREFS_KEY,
        JSON.stringify({ showLeft: showLeftSidebar, showRight: showRightSidebar, focus: focusMode })
      );
    } catch {
      // ignore
    }
  }

  function setLeftSidebarOpen(next: boolean) {
    showLeftSidebar = next;
    if (next && focusMode) focusMode = false;
    persistSlidesUiPrefs();
  }

  function setRightSidebarOpen(next: boolean) {
    showRightSidebar = next;
    if (next && focusMode) focusMode = false;
    persistSlidesUiPrefs();
    if (next && sidebarTab === 'grammar') {
      void runSlideGrammar();
    } else if (next && sidebarTab === 'translate') {
      void runSlideTranslate();
    }
  }

  function toggleFocusMode() {
    focusMode = !focusMode;
    persistSlidesUiPrefs();
  }

  function openInspectorTab(tab: 'format' | 'grammar' | 'dictionary' | 'translate') {
    sidebarTab = tab;
    if (focusMode) focusMode = false;
    if (!showRightSidebar) showRightSidebar = true;
    persistSlidesUiPrefs();
    if (tab === 'grammar') void runSlideGrammar();
    else if (tab === 'translate') void runSlideTranslate();
  }

  let selectedSlideIds = $state<string[]>([]);
  let lastClickedSlideIdx = $state(0);

  let grammarResult = $state<GrammarCheckResult | null>(null);
  let grammarMs = $state('0.0');
  let ignoredKeys = $state<string[]>([]);
  let findingsByElement = $state<Record<string, GrammarFinding[]>>({});
  let hoveredFinding = $state<{ elementId: string; finding: GrammarFinding; x: number; y: number } | null>(null);
  let pointerInCard = false;
  let hoverCloseTimer: ReturnType<typeof setTimeout> | null = null;
  let grammarRunId = 0;
  const slideGrammarCache = new Map<
    string,
    {
      result: GrammarCheckResult;
      findingsByElement: Record<string, GrammarFinding[]>;
      targetMap: Record<string, { targetId: string; start: number; end: number }>;
    }
  >();

  // Translate state
  let trSource = $state<LangCode>('en');
  let trTarget = $state<LangCode>('hil');
  let trResult = $state<TranslationResult | null>(null);
  let trMs = $state('0.0');

  // Pro Presenter Mode & Presenter View state
  let presenting = $state(false);
  let presenterCockpit = $state(false);
  let showPresenterGrid = $state(false);
  let screenBlank = $state<'none' | 'black' | 'white'>('none');
  let revealStep = $state(0);
  let laserMode = $state(false);
  let inkMode = $state(false);
  let spotlightMode = $state(false);
  let magnifyMode = $state(false);
  let presenterOverlayRef = $state<{ clearInk: () => void } | null>(null);
  let presentSeconds = $state(0);
  let slideSeconds = $state(0);
  let timerPaused = $state(false);
  let rehearsing = $state(false);
  let rehearsalDraftTimings = $state<Record<string, number>>({});
  let rehearsalSummary = $state<{
    totalSec: number;
    targetSec: number;
    timings: Record<string, number>;
  } | null>(null);
  let jumpBuffer = $state('');
  let jumpBufferTimer: ReturnType<typeof setTimeout> | null = null;
  let presentTimerHandle: ReturnType<typeof setInterval> | null = null;

  const activeSlideBudgetSec = $derived.by(() => {
    if (!activeSlide) return 0;
    if (deckMeta.useRehearsedTimings) {
      const rehearsed = deckMeta.slideTimings?.[activeSlide.id] ?? 0;
      if (rehearsed > 0) return rehearsed;
    }
    const targetMin = deckMeta.targetTalkMinutes ?? 0;
    if (targetMin > 0) {
      const visCount = Math.max(1, slides.filter((s) => !s.hidden).length);
      return (targetMin * 60) / visCount;
    }
    const autoSec = deckMeta.autoAdvanceBySlide?.[activeSlide.id] ?? 0;
    if (autoSec > 0) return autoSec;
    if (rehearsing) return 60;
    return 0;
  });

  function formatSecClock(sec: number): string {
    const s = Math.max(0, Math.round(sec));
    const mins = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(mins).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
  }

  function setElementActionLink(elId: string, targetSlideId: string) {
    const nextLinks = { ...(deckMeta.actionLinks ?? {}) };
    if (targetSlideId) nextLinks[elId] = targetSlideId;
    else delete nextLinks[elId];
    persistDeckMeta({ ...deckMeta, actionLinks: nextLinks });
  }

  function saveRehearsedTimings() {
    if (!rehearsalSummary) return;
    const merged = { ...(deckMeta.slideTimings ?? {}), ...rehearsalSummary.timings };
    persistDeckMeta({ ...deckMeta, slideTimings: merged });
    const count = Object.keys(rehearsalSummary.timings).length;
    rehearsalSummary = null;
    onNotify(`Saved rehearsed timings for ${count} slide${count === 1 ? '' : 's'}.`);
  }

  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let grammarTimer: ReturnType<typeof setTimeout> | null = null;

  const activeTheme = $derived.by<DeckThemeSpec>(() => {
    if (themePreset === 'match_juno') {
      const ov = deckMeta.junoThemeOverride;
      const effectiveKey: ThemeKey = ov && ov !== 'follow' && ov in JUNO_THEMES ? ov : themeKey;
      const jt = JUNO_THEMES[effectiveKey] ?? JUNO_THEMES.paul;
      return {
        name: ov && ov !== 'follow' ? `Juno · ${jt.name}` : `Juno (${jt.name})`,
        bg: jt.bg,
        surface: jt.panel,
        ink: jt.ink,
        muted: jt.muted,
        accent: jt.accent
      };
    }
    return THEMES[themePreset] ?? THEMES.juno_night;
  });
  const activeSlide = $derived<SlideData | null>(slides[activeSlideIdx] ?? null);
  const nextSlide = $derived.by<SlideData | null>(() => {
    const nxt = findNextVisibleSlideIdx(activeSlideIdx, 1);
    return nxt !== null ? (slides[nxt] ?? null) : null;
  });
  const selectedEl = $derived<SlideElement | null>(
    activeSlide?.elements?.find((e) => e.id === selectedElId) ?? null
  );
  const selectedExtEl = $derived<ExtSlideElement | null>(
    selectedEl ? (selectedEl as unknown as ExtSlideElement) : null
  );
  const activeWebEmbeds = $derived<ExtSlideElement[]>(
    ((activeSlide?.elements ?? []) as unknown as ExtSlideElement[]).filter((e) => e.kind === 'web_embed')
  );
  const layersTopDown = $derived.by<ExtSlideElement[]>(() =>
    [...((activeSlide?.elements ?? []) as unknown as ExtSlideElement[])].sort((a, b) => (b.z ?? 0) - (a.z ?? 0))
  );
  const hiddenElIdSet = $derived.by(() => new Set(deckMeta.hiddenElementIds ?? []));
  const fullSizeWebEl = $derived<ExtSlideElement | null>(
    fullSizeWebElId ? activeWebEmbeds.find((e) => e.id === fullSizeWebElId) ?? null : null
  );
  const morphMatchHint = $derived.by<string>(() => {
    if (!selectedExtEl || !activeSlide) return '';
    const myKey = getMorphMatchKey(selectedExtEl);
    const prevS = slides[activeSlideIdx - 1];
    const nextS = slides[activeSlideIdx + 1];
    const inPrev = ((prevS?.elements ?? []) as unknown as ExtSlideElement[]).some((e) => getMorphMatchKey(e) === myKey);
    const inNext = ((nextS?.elements ?? []) as unknown as ExtSlideElement[]).some((e) => getMorphMatchKey(e) === myKey);
    if (inPrev && inNext) return `Morph-linked with Slide ${activeSlideIdx} & ${activeSlideIdx + 2}`;
    if (inPrev) return `Morph-linked with Slide ${activeSlideIdx}`;
    if (inNext) return `Morph-linked with Slide ${activeSlideIdx + 2}`;
    return '';
  });
  const selectedAnim = $derived<ElementAnimConfig | null>(
    selectedEl ? resolveElementAnim(selectedEl, deckMeta) : null
  );
  const selectedMedia = $derived<SlideMediaItem | null>(
    activeSlide && selectedMediaId
      ? (deckMeta.mediaBySlide[activeSlide.id] ?? []).find((m) => m.id === selectedMediaId) ?? null
      : null
  );
  const selectedElBounds = $derived<{ x: number; y: number; w: number; h: number } | null>(
    selectedEl
      ? { x: selectedEl.x, y: selectedEl.y, w: selectedEl.w, h: selectedEl.h }
      : selectedMedia
        ? { x: selectedMedia.x, y: selectedMedia.y, w: selectedMedia.w, h: selectedMedia.h }
        : null
  );
  const maxBuildStepOnSlide = $derived.by(() => {
    const entries = (activeSlide?.elements ?? [])
      .map((e) => resolveElementAnim(e, deckMeta))
      .filter((c) => (c.preset !== 'none' || Boolean(c.motionPath && c.motionPath.kind !== 'none')) && c.order > 0)
      .sort((a, b) => a.order - b.order);
    let groups = 0;
    for (let i = 0; i < entries.length; i += 1) {
      if (i === 0 || (entries[i].trigger || 'on_click') === 'on_click') {
        groups += 1;
      }
    }
    return groups;
  });

  const visibleFindings = $derived.by(() => {
    if (!grammarResult) return [];
    const ignored = new Set(ignoredKeys);
    return grammarResult.findings.filter((f) => !ignored.has(`${f.rule_id}::${f.original.toLowerCase()}`));
  });

  function uid(prefix: string): string {
    return `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
  }

  function persistDeckMeta(next: DeckExtendedMeta) {
    deckMeta = next;
    saveDeckMeta(activeDeckId, next);
  }

  function clearPreviewTimers() {
    for (const t of previewTimers) clearTimeout(t);
    previewTimers = [];
    playingAnimElId = null;
  }

  function updateElementAnim(elId: string, patch: Partial<ElementAnimConfig>) {
    const target = activeSlide?.elements?.find((e) => e.id === elId);
    if (!target) return;
    const prev = resolveElementAnim(target, deckMeta);
    const nextPreset: ExtendedAnimPreset = patch.preset ?? prev.preset;
    let nextOrder = patch.order !== undefined ? patch.order : prev.order;
    if (nextPreset === 'none') {
      nextOrder = 0;
    } else if (prev.preset === 'none' && nextOrder <= 0) {
      const existingMax = Math.max(
        0,
        ...(activeSlide?.elements ?? []).map((e) => {
          const c = resolveElementAnim(e, deckMeta);
          return c.preset !== 'none' ? c.order : 0;
        })
      );
      nextOrder = Math.min(20, existingMax + 1);
    }
    const nextCfg: ElementAnimConfig = {
      preset: nextPreset,
      order: Math.max(0, Math.min(20, Math.round(nextOrder))),
      delayMs: Math.max(0, Math.min(5000, Math.round(patch.delayMs ?? prev.delayMs))),
      durationMs: Math.max(150, Math.min(4000, Math.round(patch.durationMs ?? prev.durationMs))),
      trigger: patch.trigger ?? prev.trigger ?? 'on_click',
      motionPath: patch.motionPath !== undefined ? patch.motionPath : prev.motionPath
    };
    const nextAnims = { ...deckMeta.anims };
    const hasPath = Boolean(nextCfg.motionPath && nextCfg.motionPath.kind !== 'none');
    if (nextCfg.preset === 'none' && !hasPath) delete nextAnims[elId];
    else nextAnims[elId] = nextCfg;
    persistDeckMeta({ ...deckMeta, anims: nextAnims });
    handleUpdateElement(
      elId,
      {
        anim: ANIM_PRESET_MAP[nextCfg.preset].baseAnim,
        anim_order: nextCfg.order
      },
      true
    );
  }

  function updateElementMotionPath(elId: string, mp: MotionPathConfig) {
    const target = activeSlide?.elements?.find((e) => e.id === elId);
    if (!target) return;
    const prev = resolveElementAnim(target, deckMeta);
    const activeOrder = mp.kind === 'none'
      ? (prev.preset === 'none' ? 0 : prev.order)
      : Math.max(1, prev.order || 1);
    updateElementAnim(elId, {
      motionPath: mp.kind === 'none' ? undefined : mp,
      order: activeOrder
    });
  }

  function setSelectedMotionPathKind(kind: MotionPathKind) {
    if (!selectedEl) return;
    const prev = resolveElementAnim(selectedEl, deckMeta).motionPath;
    if (kind === 'none') {
      updateElementMotionPath(selectedEl.id, { kind: 'none', dxPct: 0, dyPct: 0 });
      onNotify('Motion path removed.');
      return;
    }
    const nextMp: MotionPathConfig = {
      kind,
      dxPct: kind === 'loop' ? (prev?.kind === 'loop' ? prev.dxPct : 18) : (prev && prev.kind !== 'none' && prev.dxPct ? prev.dxPct : 24),
      dyPct: kind === 'arc' ? (prev?.kind === 'arc' ? prev.dyPct : -8) : (prev && prev.kind !== 'none' ? prev.dyPct : 0)
    };
    updateElementMotionPath(selectedEl.id, nextMp);
    onNotify(`Motion path (${kind}) set — drag the orange dot on canvas to adjust endpoint.`);
  }

  const selectedShapeCount = $derived.by(() => {
    if (!activeSlide) return 0;
    const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
    const idSet = new Set(ids);
    return (activeSlide.elements ?? []).filter((e) => idSet.has(e.id) && e.kind === 'shape').length;
  });

  const summaryZoomReturnInfo = $derived.by(() => {
    const zoomId = deckMeta.summaryZoomSlideId;
    if (!zoomId || !activeSlide || activeSlide.id === zoomId) return null;
    const zoomIdx = slides.findIndex((s) => s.id === zoomId);
    if (zoomIdx < 0) return null;
    const secs = deckMeta.sections ?? [];
    const curSec = resolveSlideSectionName(slides, activeSlide.id, secs);
    const nextSl = slides[activeSlideIdx + 1];
    const nextSec = nextSl ? resolveSlideSectionName(slides, nextSl.id, secs) : '';
    const isLastInSection =
      !nextSl ||
      (Boolean(curSec) && nextSec !== curSec) ||
      secs.some((sec) => sec.startSlideId === nextSl.id);
    return { zoomIdx, isLastInSection, sectionLabel: curSec || `Slide ${activeSlideIdx + 1}` };
  });

  function shapeToNormalizedPathD(
    el: SlideElement,
    minX: number,
    minY: number,
    spanW: number,
    spanH: number
  ): string {
    const sx = (v: number) => Number((((v - minX) / Math.max(0.01, spanW)) * 200).toFixed(2));
    const sy = (v: number) => Number((((v - minY) / Math.max(0.01, spanH)) * 120).toFixed(2));
    const x0 = sx(el.x);
    const y0 = sy(el.y);
    const x1 = sx(el.x + el.w);
    const y1 = sy(el.y + el.h);
    const rw = Math.max(1, x1 - x0);
    const rh = Math.max(1, y1 - y0);
    const cx = Number(((x0 + x1) / 2).toFixed(2));
    const cy = Number(((y0 + y1) / 2).toFixed(2));
    const sk = el.shape_kind ?? 'rounded';

    if (sk === 'circle') {
      const rx = Number((rw / 2).toFixed(2));
      const ry = Number((rh / 2).toFixed(2));
      return `M ${x0} ${cy} A ${rx} ${ry} 0 1 0 ${x1} ${cy} A ${rx} ${ry} 0 1 0 ${x0} ${cy} Z`;
    }
    if (sk === 'triangle') {
      return `M ${cx} ${y0} L ${x1} ${y1} L ${x0} ${y1} Z`;
    }
    if (sk === 'diamond') {
      return `M ${cx} ${y0} L ${x1} ${cy} L ${cx} ${y1} L ${x0} ${cy} Z`;
    }
    if (sk === 'star') {
      const pts: Array<[number, number]> = [
        [0.5, 0.04], [0.62, 0.37], [0.96, 0.37], [0.69, 0.58], [0.79, 0.94],
        [0.5, 0.72], [0.21, 0.94], [0.31, 0.58], [0.04, 0.37], [0.38, 0.37]
      ];
      return (
        pts
          .map(([px, py], i) => `${i === 0 ? 'M' : 'L'} ${Number((x0 + px * rw).toFixed(2))} ${Number((y0 + py * rh).toFixed(2))}`)
          .join(' ') + ' Z'
      );
    }
    if (sk === 'arrow') {
      const yTop = Number((y0 + rh * 0.25).toFixed(2));
      const yBot = Number((y0 + rh * 0.75).toFixed(2));
      const xShaft = Number((x0 + rw * 0.64).toFixed(2));
      return `M ${x0} ${yTop} L ${xShaft} ${yTop} L ${xShaft} ${y0} L ${x1} ${cy} L ${xShaft} ${y1} L ${xShaft} ${yBot} L ${x0} ${yBot} Z`;
    }
    if (sk === 'rounded' || sk === 'badge') {
      const r = Number(Math.min(rw / 2, rh / 2, sk === 'badge' ? Math.min(rw, rh) / 2 : Math.min(rw, rh) * 0.18).toFixed(2));
      return `M ${Number((x0 + r).toFixed(2))} ${y0} L ${Number((x1 - r).toFixed(2))} ${y0} Q ${x1} ${y0} ${x1} ${Number((y0 + r).toFixed(2))} L ${x1} ${Number((y1 - r).toFixed(2))} Q ${x1} ${y1} ${Number((x1 - r).toFixed(2))} ${y1} L ${Number((x0 + r).toFixed(2))} ${y1} Q ${x0} ${y1} ${x0} ${Number((y1 - r).toFixed(2))} L ${x0} ${Number((y0 + r).toFixed(2))} Q ${x0} ${y0} ${Number((x0 + r).toFixed(2))} ${y0} Z`;
    }
    return `M ${x0} ${y0} L ${x1} ${y0} L ${x1} ${y1} L ${x0} ${y1} Z`;
  }

  function mergeSelectedShapes(op: ShapeMergeOp) {
    if (!activeSlide) return;
    const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
    const idSet = new Set(ids);
    const targets = (activeSlide.elements ?? []).filter((e) => idSet.has(e.id) && e.kind === 'shape');
    if (targets.length < 2) {
      onNotify('Select 2 or more shapes (Shift+Click) to merge.');
      return;
    }
    const minX = Math.min(...targets.map((e) => e.x));
    const minY = Math.min(...targets.map((e) => e.y));
    const maxX = Math.max(...targets.map((e) => e.x + e.w));
    const maxY = Math.max(...targets.map((e) => e.y + e.h));
    const spanW = Math.max(4, maxX - minX);
    const spanH = Math.max(4, maxY - minY);

    const svgPaths: MergedSvgPath[] = [];
    for (let idx = 0; idx < targets.length; idx += 1) {
      const t = targets[idx];
      const pathOp: MergedSvgPath['op'] =
        op === 'subtract' && idx > 0 ? 'sub' : op === 'intersect' && idx > 0 ? 'int' : 'add';
      if (t.shape_kind === 'custom_svg' && Array.isArray(t.svg_paths) && t.svg_paths.length > 0) {
        svgPaths.push({
          d: shapeToNormalizedPathD({ ...t, shape_kind: 'rect' }, minX, minY, spanW, spanH),
          op: pathOp
        });
      } else {
        svgPaths.push({
          d: shapeToNormalizedPathD(t, minX, minY, spanW, spanH),
          op: pathOp
        });
      }
    }

    const base = targets[0];
    const maxZ = Math.max(1, ...(activeSlide.elements ?? []).map((e) => e.z ?? 1));
    const mergedId = `el_${Math.random().toString(36).slice(2, 10)}`;
    const mergedEl: SlideElement = {
      id: mergedId,
      kind: 'shape',
      shape_kind: 'custom_svg',
      merge_op: op,
      svg_paths: svgPaths,
      x: Number(minX.toFixed(2)),
      y: Number(minY.toFixed(2)),
      w: Number(spanW.toFixed(2)),
      h: Number(spanH.toFixed(2)),
      z: maxZ + 1,
      rotation: 0,
      locked: false,
      fill: sanitizeCssColor(base.fill, activeTheme.surface),
      stroke: sanitizeCssColor(base.stroke, activeTheme.accent),
      stroke_width: base.stroke_width ?? 2,
      text: '',
      color: sanitizeCssColor(base.color, activeTheme.ink),
      font_size: base.font_size ?? 15,
      opacity: base.opacity ?? 1
    };

    pushUndoSnapshot();
    const targetIds = new Set(targets.map((t) => t.id));
    const nextEls = (activeSlide.elements ?? []).filter((e) => !targetIds.has(e.id));
    nextEls.push(mergedEl);
    slides = slides.map((s, idx) => (idx === activeSlideIdx ? { ...s, elements: nextEls } : s));
    selectedElId = mergedId;
    selectedElIds = [mergedId];
    scheduleSave();
    onNotify(`Merged ${targets.length} shapes (${op}). Undo anytime with Ctrl+Z.`);
  }

  function insertSummaryZoomSlide() {
    if (slides.length === 0) return;
    pushUndoSnapshot();

    const existingZoomId = deckMeta.summaryZoomSlideId;
    const contentSlides = slides.filter((s) => s.id !== existingZoomId && !s.hidden);
    if (contentSlides.length === 0) {
      onNotify('Add at least one content slide before generating a Summary Zoom.');
      return;
    }

    // Build section cards from explicit section dividers, or auto-group slides when none exist
    const dividers = deckMeta.sections ?? [];
    const cards: Array<{ title: string; subtitle: string; targetSlideId: string; slideRange: string }> = [];

    if (dividers.length > 0) {
      // Check if slides exist before the first divider
      const firstDivIdx = Math.min(
        ...dividers
          .map((d) => contentSlides.findIndex((s) => s.id === d.startSlideId))
          .filter((idx) => idx >= 0)
      );
      if (Number.isFinite(firstDivIdx) && firstDivIdx > 0) {
        const s0 = contentSlides[0];
        cards.push({
          title: 'Introduction',
          subtitle: s0.heading || 'Opening',
          targetSlideId: s0.id,
          slideRange: firstDivIdx === 1 ? 'Slide 1' : `Slides 1–${firstDivIdx}`
        });
      }
      const orderedDivs = dividers
        .map((d) => ({ div: d, idx: contentSlides.findIndex((s) => s.id === d.startSlideId) }))
        .filter((x) => x.idx >= 0)
        .sort((a, b) => a.idx - b.idx);
      for (let i = 0; i < orderedDivs.length; i += 1) {
        const cur = orderedDivs[i];
        const nextIdx = orderedDivs[i + 1]?.idx ?? contentSlides.length;
        const target = contentSlides[cur.idx];
        const count = Math.max(1, nextIdx - cur.idx);
        cards.push({
          title: cur.div.title,
          subtitle: target.heading || `Section ${i + 1}`,
          targetSlideId: target.id,
          slideRange: count === 1 ? `1 slide` : `${count} slides`
        });
      }
    }

    if (cards.length === 0) {
      // Fallback: pick up to 6 slides (skipping title slide if multiple slides exist)
      const pool = contentSlides.length > 1 ? contentSlides.slice(1, 7) : contentSlides.slice(0, 6);
      pool.forEach((s, i) => {
        cards.push({
          title: s.heading?.trim() || `Section ${i + 1}`,
          subtitle: s.notes?.trim().slice(0, 44) || `Jump to Slide ${slides.indexOf(s) + 1}`,
          targetSlideId: s.id,
          slideRange: `Slide ${slides.indexOf(s) + 1}`
        });
      });
    }

    const cappedCards = cards.slice(0, 6);
    const cols = cappedCards.length <= 2 ? 2 : 3;
    const rows = Math.ceil(cappedCards.length / cols);
    const gapX = 3.5;
    const gapY = 4.5;
    const marginX = 6;
    const topY = 24;
    const availW = 100 - marginX * 2;
    const availH = 66;
    const cardW = (availW - gapX * (cols - 1)) / cols;
    const cardH = Math.min(30, (availH - gapY * (rows - 1)) / Math.max(1, rows));

    const zoomSlideId = existingZoomId && slides.some((s) => s.id === existingZoomId)
      ? existingZoomId
      : `sl_zoom_${Math.random().toString(36).slice(2, 8)}`;

    const nextLinks: Record<string, string> = { ...(deckMeta.actionLinks ?? {}) };
    const els: SlideElement[] = [
      {
        id: `el_zoom_title_${Math.random().toString(36).slice(2, 7)}`,
        kind: 'text',
        x: 6,
        y: 6,
        w: 88,
        h: 12,
        z: 1,
        rotation: 0,
        opacity: 1,
        locked: false,
        text: 'Summary Zoom',
        font_size: 30,
        bold: true,
        color: activeTheme.ink,
        align: 'left'
      }
    ];

    cappedCards.forEach((card, i) => {
      const r = Math.floor(i / cols);
      const c = i % cols;
      const x = Number((marginX + c * (cardW + gapX)).toFixed(2));
      const y = Number((topY + r * (cardH + gapY)).toFixed(2));
      const cardId = `el_zoom_card_${i}_${Math.random().toString(36).slice(2, 7)}`;
      els.push({
        id: cardId,
        kind: 'shape',
        shape_kind: 'rounded',
        x,
        y,
        w: Number(cardW.toFixed(2)),
        h: Number(cardH.toFixed(2)),
        z: i + 2,
        rotation: 0,
        opacity: 1,
        locked: false,
        fill: activeTheme.surface,
        stroke: activeTheme.accent,
        stroke_width: 2,
        color: activeTheme.ink,
        font_size: 14,
        bold: true,
        text: `${i + 1}. ${card.title}\n${card.slideRange}`
      });
      nextLinks[cardId] = card.targetSlideId;
    });

    const zoomSlide: SlideData = {
      id: zoomSlideId,
      layout: 'blank',
      heading: 'Summary Zoom',
      subheading: '',
      body: '',
      body_right: '',
      image_filename: '',
      notes: 'Click any section card in Present Mode to jump directly into that section.',
      transition: 'zoom',
      transition_ms: 520,
      background: { color: '', gradient: '', image_filename: '' },
      elements: els
    };

    const existingIdx = slides.findIndex((s) => s.id === zoomSlideId);
    if (existingIdx >= 0) {
      slides = slides.map((s, idx) => (idx === existingIdx ? zoomSlide : s));
      activeSlideIdx = existingIdx;
    } else {
      const insertAt = slides.length > 1 ? 1 : 0;
      const nextSlides = [...slides];
      nextSlides.splice(insertAt, 0, zoomSlide);
      slides = nextSlides;
      activeSlideIdx = insertAt;
    }

    selectedSlideIds = [zoomSlideId];
    selectedElId = null;
    selectedElIds = [];
    persistDeckMeta({
      ...deckMeta,
      summaryZoomSlideId: zoomSlideId,
      actionLinks: nextLinks
    });
    scheduleSave();
    onNotify(`Summary Zoom slide ready with ${cappedCards.length} clickable section card${cappedCards.length === 1 ? '' : 's'}.`);
  }

  function handleA11yAutoFix(issue: A11yIssue) {
    const sIdx = slides.findIndex((s) => s.id === issue.slideId);
    if (sIdx < 0) return;
    activeSlideIdx = sIdx;
    const targetSlide = slides[sIdx];
    const el = (targetSlide.elements ?? []).find((e) => e.id === issue.elementId);
    if (!el) return;

    pushUndoSnapshot();
    if (issue.kind === 'contrast') {
      // Pick crisp high-contrast ink against slide background
      const bg = (targetSlide.background?.color || activeTheme.bg || '#0a1329').replace('#', '');
      let r = 10;
      let g = 19;
      let b = 41;
      if (bg.length === 6) {
        r = parseInt(bg.slice(0, 2), 16) || 10;
        g = parseInt(bg.slice(2, 4), 16) || 19;
        b = parseInt(bg.slice(4, 6), 16) || 41;
      }
      const luma = 0.299 * r + 0.587 * g + 0.114 * b;
      const highContrast = luma > 135 ? '#0f172a' : '#f8fafc';
      handleUpdateElement(el.id, { color: highContrast }, true);
      onNotify(`Updated text color to ${highContrast} for WCAG AA contrast.`);
    } else if (issue.kind === 'font_size') {
      handleUpdateElement(el.id, { font_size: 14 }, true);
      onNotify('Increased font size to 14pt for readability.');
    } else if (issue.kind === 'alt_text') {
      const cleanName = (el.filename || 'Presentation visual').replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ');
      handleUpdateElement(el.id, { alt_text: cleanName }, true);
      selectedElId = el.id;
      selectedElIds = [el.id];
      openInspectorTab('format');
      onNotify(`Added default alt-text "${cleanName}". You can refine it in the Format inspector.`);
    } else if (issue.kind === 'overlap') {
      const nextY = Math.min(82, Number((el.y + 8).toFixed(1)));
      handleUpdateElement(el.id, { y: nextY }, true);
      onNotify('Nudged overlapping text box downward.');
    }
  }

  function resetSelectedImage() {
    if (!selectedEl || selectedEl.kind !== 'image') return;
    handleUpdateElement(
      selectedEl.id,
      {
        fit: 'contain',
        radius: 8,
        crop_shape: 'rect',
        color_filter: 'none',
        flip_h: false,
        flip_v: false,
        rotation: 0
      },
      true
    );
    applyImageCrop({ top: 0, right: 0, bottom: 0, left: 0 });
    onNotify('Image shape, filter, crop, and rotation reset.');
  }

  function chunkVisibleSlides(perPage: number): Array<Array<{ slide: SlideData; num: number }>> {
    const visible = slides.filter((s) => !s.hidden).map((slide, idx) => ({ slide, num: idx + 1 }));
    const chunks: Array<Array<{ slide: SlideData; num: number }>> = [];
    for (let i = 0; i < visible.length; i += perPage) {
      chunks.push(visible.slice(i, i + perPage));
    }
    return chunks;
  }

  async function triggerHandoutPrint(layout: SlidePrintLayout) {
    printLayout = layout;
    showHandoutPrintModal = false;
    await tick();
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    window.print();
  }

  function reorderSlideAnimations(orderedIds: string[]) {
    if (!activeSlide) return;
    const nextAnims = { ...deckMeta.anims };
    const orderById = new Map<string, number>();
    orderedIds.forEach((id, idx) => {
      const el = activeSlide.elements?.find((e) => e.id === id);
      if (!el) return;
      const cur = resolveElementAnim(el, deckMeta);
      const nextOrd = idx + 1;
      orderById.set(id, nextOrd);
      nextAnims[id] = { ...cur, order: nextOrd };
    });
    persistDeckMeta({ ...deckMeta, anims: nextAnims });
    pushUndoSnapshot();
    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) =>
              orderById.has(el.id) ? { ...el, anim_order: orderById.get(el.id)! } : el
            )
          }
        : s
    );
    scheduleSave();
  }

  function previewSlideAnimations() {
    if (!activeSlide) return;
    clearPreviewTimers();
    const entries = (activeSlide.elements ?? [])
      .map((el) => ({ el, cfg: resolveElementAnim(el, deckMeta) }))
      .filter((x) => (x.cfg.preset !== 'none' || Boolean(x.cfg.motionPath && x.cfg.motionPath.kind !== 'none')) && x.cfg.order > 0)
      .sort((a, b) => a.cfg.order - b.cfg.order);

    if (entries.length === 0) {
      onNotify('Assign an animation preset to at least one element on this slide first.');
      return;
    }

    // Group items by click trigger so On Click, With Previous, and After Previous play accurately
    const groups: Array<{ groupNum: number; items: Array<{ elId: string; effDelayMs: number; durMs: number }>; spanMs: number }> = [];
    for (let i = 0; i < entries.length; i += 1) {
      const { el, cfg } = entries[i];
      const trig = i === 0 ? 'on_click' : (cfg.trigger || 'on_click');
      const d = Math.max(0, cfg.delayMs || 0);
      const dur = Math.max(150, cfg.durationMs || 520);
      if (i === 0 || trig === 'on_click') {
        groups.push({
          groupNum: groups.length + 1,
          items: [{ elId: el.id, effDelayMs: d, durMs: dur }],
          spanMs: d + dur
        });
      } else {
        const curGrp = groups[groups.length - 1];
        const prevItem = curGrp.items[curGrp.items.length - 1];
        const startOff = trig === 'with_previous' ? prevItem.effDelayMs + d : curGrp.spanMs + d;
        curGrp.items.push({ elId: el.id, effDelayMs: startOff, durMs: dur });
        curGrp.spanMs = Math.max(curGrp.spanMs, startOff + dur);
      }
    }

    previewRevealStep = 0;
    animReplayNonce += 1;
    let cursorMs = 150;
    for (const g of groups) {
      const grpStart = cursorMs;
      const t = setTimeout(() => {
        previewRevealStep = g.groupNum;
        animReplayNonce += 1;
      }, grpStart);
      previewTimers.push(t);
      for (const item of g.items) {
        const hl = setTimeout(() => {
          playingAnimElId = item.elId;
        }, grpStart + item.effDelayMs);
        previewTimers.push(hl);
      }
      cursorMs += Math.max(680, g.spanMs + 260);
    }
    const endTimer = setTimeout(() => {
      previewRevealStep = null;
      playingAnimElId = null;
    }, cursorMs + 360);
    previewTimers.push(endTimer);
  }

  function applyImageCrop(crop: ImageCropRect) {
    if (!selectedEl || selectedEl.kind !== 'image') return;
    const nextCrops = { ...deckMeta.crops };
    if (hasNonEmptyCrop(crop)) nextCrops[selectedEl.id] = crop;
    else delete nextCrops[selectedEl.id];
    persistDeckMeta({ ...deckMeta, crops: nextCrops });
    onNotify(hasNonEmptyCrop(crop) ? 'Applied non-destructive crop.' : 'Reset image crop.');
  }

  function insertEquationBlock(payload: { formula: string; fontSize: number; framed: boolean }) {
    addElementToSlide({
      kind: 'text',
      role: 'equation',
      x: 16,
      y: 34,
      w: 68,
      h: 22,
      rotation: 0,
      opacity: 1,
      locked: false,
      text: payload.formula,
      font_family: 'Cambria Math, Georgia, serif',
      font_size: payload.fontSize,
      bold: false,
      italic: false,
      underline: false,
      align: 'center',
      bullets: false,
      bg_color: payload.framed ? activeTheme.surface : ''
    });
    onNotify('Inserted equation block.');
  }

  function insertMediaItem(item: SlideMediaItem) {
    if (!activeSlide) return;
    const existing = deckMeta.mediaBySlide[activeSlide.id] ?? [];
    persistDeckMeta({
      ...deckMeta,
      mediaBySlide: {
        ...deckMeta.mediaBySlide,
        [activeSlide.id]: [...existing, item]
      }
    });
    selectedElId = null;
    selectedElIds = [];
    selectedMediaId = item.id;
    sidebarTab = 'format';
    onNotify(`Embedded ${item.kind}: "${item.title}".`);
  }

  function updateMediaItem(mediaId: string, patch: Partial<SlideMediaItem>) {
    if (!activeSlide) return;
    const existing = deckMeta.mediaBySlide[activeSlide.id] ?? [];
    persistDeckMeta({
      ...deckMeta,
      mediaBySlide: {
        ...deckMeta.mediaBySlide,
        [activeSlide.id]: existing.map((m) => (m.id === mediaId ? { ...m, ...patch } : m))
      }
    });
  }

  function deleteMediaItem(mediaId: string) {
    if (!activeSlide) return;
    const existing = deckMeta.mediaBySlide[activeSlide.id] ?? [];
    const target = existing.find((m) => m.id === mediaId);
    if (target?.srcType === 'idb') {
      void deleteOfflineMediaBlob(target.ref);
    }
    persistDeckMeta({
      ...deckMeta,
      mediaBySlide: {
        ...deckMeta.mediaBySlide,
        [activeSlide.id]: existing.filter((m) => m.id !== mediaId)
      }
    });
    if (selectedMediaId === mediaId) selectedMediaId = null;
    onNotify('Removed embedded media.');
  }

  function resolveImageAssetUrl(el: SlideElement): string {
    if (!el.filename) return '';
    return el.src_kind === 'media'
      ? `/media/${encodeURIComponent(el.filename)}`
      : `/gallery/${encodeURIComponent(el.filename)}`;
  }

  // ------------------------------------------------------------------
  // PowerPoint-Style Morph Transition Engine (WAAPI GPU + SVG Shape Interpolation)
  // ------------------------------------------------------------------
  function contrastInkHex(color: string | undefined): string {
    const raw = (color || '').trim().replace(/^#/, '');
    const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return '#ffffff';
    const r = parseInt(full.slice(0, 2), 16) / 255;
    const g = parseInt(full.slice(2, 4), 16) / 255;
    const b = parseInt(full.slice(4, 6), 16) / 255;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 ? '#0b0b0d' : '#ffffff';
  }

  function getMorphMatchKey(el: ExtSlideElement): string {
    const lbl = (el.label || '').trim();
    if (lbl.startsWith('!!') && lbl.length > 2) {
      return `label:${lbl.toLowerCase()}`;
    }
    return `id:${(el.morph_id || el.id).trim()}`;
  }

  function normalizeMorphShapeKind(el: ExtSlideElement): string {
    if (el.icon_id) return `icon:${el.icon_id}`;
    const sk = (el.shape_kind || 'rounded').trim().toLowerCase();
    return sk === 'oval' ? 'circle' : sk;
  }

  function getMorphRoleFallbackKey(el: ExtSlideElement): string | null {
    if (el.kind === 'text' && el.role) return `role:text:${el.role}`;
    if (el.kind === 'shape') return `role:shape:${normalizeMorphShapeKind(el)}`;
    if (el.kind === 'image' && el.filename) return `role:img:${el.filename}`;
    if (el.kind === 'table' || el.kind === 'chart') return `role:${el.kind}`;
    return null;
  }

  function shapeSignature(el: ExtSlideElement): string {
    return `${(el.fill || '').trim().toLowerCase()}|${(el.stroke || '').trim().toLowerCase()}|${(el.label || '').trim().toLowerCase()}`;
  }

  function elementCenterDist(a: ExtSlideElement, b: ExtSlideElement): number {
    const ax = a.x + a.w / 2;
    const ay = a.y + a.h / 2;
    const bx = b.x + b.w / 2;
    const by = b.y + b.h / 2;
    return Math.hypot(ax - bx, ay - by);
  }

  function slideElementsWithMedia(s: SlideData): ExtSlideElement[] {
    const base = [...((s.elements ?? []) as unknown as ExtSlideElement[])];
    const mediaList = deckMeta.mediaBySlide[s.id] ?? [];
    for (let i = 0; i < mediaList.length; i += 1) {
      const m = mediaList[i];
      base.push({
        id: m.id,
        kind: 'media',
        media_kind: m.kind,
        title: m.title || (m.kind === 'audio' ? 'Audio Clip' : 'Video Clip'),
        url: m.srcType === 'media_url' ? `/media/${encodeURIComponent(m.ref)}` : '',
        x: m.x,
        y: m.y,
        w: m.w,
        h: m.h,
        z: 50 + i,
        rotation: m.rotation ?? 0,
        opacity: 1,
        locked: false,
        radius: 10
      });
    }
    return base.sort((a, b) => (a.z ?? 0) - (b.z ?? 0));
  }

  function computeMorphItems(fromSlide: SlideData, toSlide: SlideData): MorphTrackItem[] {
    const fromEls = slideElementsWithMedia(fromSlide);
    const toEls = slideElementsWithMedia(toSlide);

    const usedFromIds = new Set<string>();
    const matchedToIds = new Set<string>();
    const items: MorphTrackItem[] = [];

    const pairClosest = (fList: ExtSlideElement[], tList: ExtSlideElement[]) => {
      if (fList.length === 0 || tList.length === 0) return;
      const pairs: Array<{ fe: ExtSlideElement; te: ExtSlideElement; dist: number }> = [];
      for (const fe of fList) {
        if (usedFromIds.has(fe.id)) continue;
        for (const te of tList) {
          if (matchedToIds.has(te.id)) continue;
          pairs.push({ fe, te, dist: elementCenterDist(fe, te) });
        }
      }
      pairs.sort((a, b) => a.dist - b.dist);
      for (const p of pairs) {
        if (usedFromIds.has(p.fe.id) || matchedToIds.has(p.te.id)) continue;
        usedFromIds.add(p.fe.id);
        matchedToIds.add(p.te.id);
        items.push({ key: `m_${p.fe.id}_${p.te.id}`, role: 'matched', fromEl: p.fe, toEl: p.te });
      }
    };

    const tryMatchByKey = (keyFn: (e: ExtSlideElement) => string | null) => {
      const fMap = new Map<string, ExtSlideElement[]>();
      const tMap = new Map<string, ExtSlideElement[]>();
      for (const fe of fromEls) {
        if (usedFromIds.has(fe.id)) continue;
        const k = keyFn(fe);
        if (!k) continue;
        const list = fMap.get(k) ?? [];
        list.push(fe);
        fMap.set(k, list);
      }
      for (const te of toEls) {
        if (matchedToIds.has(te.id)) continue;
        const k = keyFn(te);
        if (!k) continue;
        const list = tMap.get(k) ?? [];
        list.push(te);
        tMap.set(k, list);
      }
      for (const [k, tList] of tMap) {
        const fList = fMap.get(k);
        if (fList && fList.length > 0) {
          pairClosest(fList, tList);
        }
      }
    };

    // Tier 1: explicit !!name
    tryMatchByKey((el) => {
      const lbl = (el.label || '').trim();
      return lbl.startsWith('!!') && lbl.length > 2 ? `label:${lbl.toLowerCase()}` : null;
    });
    // Tier 2: shared morph_id or id (duplicated slides match automatically)
    tryMatchByKey((el) => `id:${(el.morph_id || el.id).trim()}`);
    // Tier 3a: identical shapes with exact same (fill, stroke, label) signature
    tryMatchByKey((el) =>
      el.kind === 'shape' ? `shapesig:${normalizeMorphShapeKind(el)}:${shapeSignature(el)}` : null
    );
    // Tier 3b: identical text snippets + same kind/role/shape_kind/image paired by minimum center distance
    tryMatchByKey((el) => {
      if (el.kind === 'text') {
        const snippet = (el.text || '').trim().toLowerCase().slice(0, 80);
        if (snippet) return `texttxt:${snippet}`;
      }
      return null;
    });
    tryMatchByKey(getMorphRoleFallbackKey);
    // Tier 3c: remaining plain text boxes paired by minimum Euclidean center distance (PowerPoint-style text morph)
    tryMatchByKey((el) => (el.kind === 'text' ? 'plain:text' : null));

    for (const te of toEls) {
      if (!matchedToIds.has(te.id)) {
        items.push({ key: `in_${te.id}`, role: 'enter', fromEl: null, toEl: te });
      }
    }
    for (const fe of fromEls) {
      if (!usedFromIds.has(fe.id)) {
        items.push({ key: `out_${fe.id}`, role: 'exit', fromEl: fe, toEl: null });
      }
    }
    return items;
  }

  const morphMatchedCount = $derived.by(() => {
    if (!activeSlide || activeSlideIdx <= 0) return 0;
    const ext = activeSlide as unknown as ExtSlideData;
    if ((ext.transition || 'fade') !== 'morph') return 0;
    const prevSlide = slides[activeSlideIdx - 1];
    if (!prevSlide) return 0;
    return computeMorphItems(prevSlide, activeSlide).filter((it) => it.role === 'matched').length;
  });

  function resolveSlideBgCss(s: SlideData): string {
    const bg = s.background;
    const safeGrad = sanitizeCssGradient(bg?.gradient);
    if (safeGrad) {
      return `background: ${safeGrad};`;
    }
    const safeBg = sanitizeCssColor(bg?.color, '');
    if (safeBg) return `background-color: ${safeBg};`;
    return `background-color: ${sanitizeCssColor(activeTheme.bg, '#0f172a')};`;
  }

  const activeSlideIsMorph = $derived.by(() => {
    if (!activeSlide) return false;
    return ((activeSlide as unknown as ExtSlideData).transition || 'fade') === 'morph';
  });

  function shortestAngleTarget(fromDeg: number, toDeg: number): number {
    let delta = ((toDeg - fromDeg + 180) % 360 + 360) % 360 - 180;
    if (delta < -180) delta += 360;
    return fromDeg + delta;
  }

  function triggerMorphTransition(fromSlide: SlideData, toSlide: SlideData, target: 'editor' | 'present') {
    if (morphClearTimer) {
      clearTimeout(morphClearTimer);
      morphClearTimer = null;
    }
    const toExt = toSlide as unknown as ExtSlideData;
    const durationMs = Math.max(400, Math.min(2000, Number(toExt.transition_ms ?? 800)));
    const easing = toExt.transition_easing || 'cubic-bezier(0.22, 1, 0.36, 1)';
    const items = computeMorphItems(fromSlide, toSlide);

    const aspectH = aspectRatio === '4:3' ? 0.75 : 9 / 16;
    if (target === 'present') {
      syncPresentStageRect();
    }
    const stageW =
      target === 'present'
        ? (presentStageRect?.width || Math.min(window.innerWidth * 0.78, 1160))
        : (editorStageFrameEl?.clientWidth || 920);
    const stageH =
      target === 'present'
        ? (presentStageRect?.height || stageW * aspectH)
        : (editorStageFrameEl?.clientHeight || stageW * aspectH);

    const runId = ++morphRunSeq;
    for (const a of morphRunAnims) {
      try {
        a.cancel();
      } catch {
        // ignore cancelled/finished animations
      }
    }
    morphRunAnims = [];

    morphOverlay = {
      runId,
      target,
      durationMs,
      easing,
      fromBgStyle: resolveSlideBgCss(fromSlide),
      bgStyle: resolveSlideBgCss(toSlide),
      stageWidth: stageW,
      stageHeight: stageH,
      items
    };

    const finishRun = () => {
      if (morphOverlay && morphOverlay.runId === runId) {
        morphOverlay = null;
      }
      if (morphClearTimer) {
        clearTimeout(morphClearTimer);
        morphClearTimer = null;
      }
    };

    // Wait for Svelte DOM mount (`await tick()`) before awaiting WAAPI animation settlement
    void tick().then(() => {
      if (morphRunSeq !== runId) return;
      const animsSnapshot = [...morphRunAnims];
      if (animsSnapshot.length > 0) {
        void Promise.allSettled(animsSnapshot.map((a) => a.finished)).then(() => {
          if (morphRunSeq === runId) finishRun();
        });
      }
    });

    // Safety fallback timeout in case WAAPI is unavailable or an animation stalls
    morphClearTimer = setTimeout(finishRun, durationMs + 280);
  }

  function animateMorphBgCrossfade(node: HTMLElement, params: { runId: number; durationMs: number; easing: string }) {
    const anims: Animation[] = [];
    if (typeof node.animate === 'function') {
      anims.push(
        node.animate([{ opacity: '1' }, { opacity: '0' }], {
          duration: params.durationMs,
          easing: params.easing,
          fill: 'forwards'
        })
      );
    }
    if (params.runId === morphRunSeq && anims.length > 0) {
      morphRunAnims.push(...anims);
    }
    return {
      destroy() {
        for (const a of anims) {
          try {
            a.cancel();
          } catch {
            // ignore
          }
        }
      }
    };
  }

  function resolveMorphCloneBg(el: ExtSlideElement): string {
    if (el.kind === 'text') {
      return sanitizeCssColor(el.bg_color, 'rgba(0, 0, 0, 0)');
    }
    if (el.kind === 'web_embed' || el.kind === 'media') {
      return sanitizeCssColor(activeTheme.surface, '#1e293b');
    }
    return 'rgba(0, 0, 0, 0)';
  }

  function resolveMorphImageClipPath(el: ExtSlideElement, scale: number): string {
    const cs = el.crop_shape || 'rect';
    if (cs === 'circle') return 'ellipse(50% 50% at 50% 50%)';
    if (cs === 'diamond') return 'polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)';
    if (cs === 'hexagon') return 'polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%)';
    if (cs === 'pill') return 'inset(0% round 999px)';
    if (cs === 'triangle') return 'polygon(50% 0%, 100% 100%, 0% 100%)';
    if (cs === 'rounded') return `inset(0% round ${Math.max(8, Math.round((el.radius || 18) * scale))}px)`;
    return '';
  }

  function resolveMorphImageFilter(el: ExtSlideElement): string {
    const cf = el.color_filter || el.img_filter || 'none';
    if (cf === 'grayscale') return 'grayscale(100%)';
    if (cf === 'warm') return 'sepia(35%) saturate(135%) brightness(103%)';
    if (cf === 'high_contrast') return 'contrast(138%) saturate(118%)';
    if (cf === 'soft_fade') return 'brightness(108%) contrast(86%) saturate(78%)';
    return 'none';
  }

  const SAFE_MORPH_SVG_D_RE = /^[0-9MmLlHhVvCcSsQqTtAaZz.,\s-]+$/;
  function safeMorphSvgPaths(el: ExtSlideElement): Array<{ d: string; op: string }> {
    return (el.svg_paths ?? [])
      .filter((p) => typeof p?.d === 'string' && SAFE_MORPH_SVG_D_RE.test(p.d.trim()))
      .map((p) => ({ d: p.d.trim(), op: p.op || 'add' }));
  }

  function animateMorphElement(
    node: HTMLElement,
    params: {
      runId: number;
      item: MorphTrackItem;
      durationMs: number;
      easing: string;
      stageWidth: number;
      stageHeight: number;
    }
  ) {
    const { runId, item, durationMs, easing, stageWidth, stageHeight } = params;
    const scale = Math.max(0.2, stageWidth / 960);
    const anims: Animation[] = [];

    const refEl = item.toEl ?? item.fromEl;
    if (refEl) {
      node.style.transformOrigin = 'center center';
      node.style.borderRadius = `${Math.round((refEl.radius ?? 0) * scale)}px`;
      if (refEl.kind === 'text') {
        node.style.fontSize = `${Math.max(8, Math.round((refEl.font_size || 20) * scale))}px`;
        node.style.color = sanitizeCssColor(refEl.color, sanitizeCssColor(activeTheme.ink, '#f8fafc'));
        node.style.backgroundColor = resolveMorphCloneBg(refEl);
      } else if (refEl.kind === 'web_embed' || refEl.kind === 'media') {
        node.style.backgroundColor = resolveMorphCloneBg(refEl);
      }
      if (refEl.shadow) {
        node.style.filter = 'drop-shadow(0 10px 18px rgba(0, 0, 0, 0.36))';
      }
    }

    let kf: Keyframe[] = [];
    if (item.role === 'matched' && item.fromEl && item.toEl) {
      const f = item.fromEl;
      const t = item.toEl;
      // True center-origin GPU FLIP transform (zero swing/skew on rotated or resized objects)
      const dx = ((f.x + f.w / 2 - (t.x + t.w / 2)) / 100) * stageWidth;
      const dy = ((f.y + f.h / 2 - (t.y + t.h / 2)) / 100) * stageHeight;
      const fromW = Math.max(1, (f.w / 100) * stageWidth);
      const toW = Math.max(1, (t.w / 100) * stageWidth);
      const fromH = Math.max(1, (f.h / 100) * stageHeight);
      const toH = Math.max(1, (t.h / 100) * stageHeight);
      const fFlipX = f.flip_h ? -1 : 1;
      const fFlipY = f.flip_v ? -1 : 1;
      const tFlipX = t.flip_h ? -1 : 1;
      const tFlipY = t.flip_v ? -1 : 1;
      const sx = (fromW / toW) * fFlipX;
      const sy = (fromH / toH) * fFlipY;
      const fRot = f.rotation ?? 0;
      const tRot = shortestAngleTarget(fRot, t.rotation ?? 0);
      const fromRad = `${Math.round((f.radius ?? 0) * scale)}px`;
      const toRad = `${Math.round((t.radius ?? 0) * scale)}px`;
      const fromBg = resolveMorphCloneBg(f);
      const toBg = resolveMorphCloneBg(t);

      kf = [
        {
          transform: `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0) rotate(${fRot}deg) scale(${sx.toFixed(4)}, ${sy.toFixed(4)})`,
          opacity: String(f.opacity ?? 1),
          borderRadius: fromRad,
          backgroundColor: fromBg
        },
        {
          transform: `translate3d(0px, 0px, 0) rotate(${tRot}deg) scale(${tFlipX}, ${tFlipY})`,
          opacity: String(t.opacity ?? 1),
          borderRadius: toRad,
          backgroundColor: toBg
        }
      ];

      // Smooth text cross-dissolve when matched text content/color changes
      const fromLayer = node.querySelector<HTMLElement>('[data-morph-from-layer]');
      const toLayer = node.querySelector<HTMLElement>('[data-morph-to-layer]');
      if (fromLayer && toLayer && typeof fromLayer.animate === 'function') {
        anims.push(
          fromLayer.animate([{ opacity: '1' }, { opacity: '0' }], { duration: durationMs, easing, fill: 'forwards' }),
          toLayer.animate([{ opacity: '0' }, { opacity: '1' }], { duration: durationMs, easing, fill: 'forwards' })
        );
      }

      // Interpolate inner SVG shape fill, stroke, and strokeWidth directly on geometry
      if (f.kind === 'shape' && t.kind === 'shape') {
        const svgShape = node.querySelector<SVGElement>('[data-morph-shape]');
        if (svgShape && typeof svgShape.animate === 'function') {
          const isLine = normalizeMorphShapeKind(t) === 'line' || normalizeMorphShapeKind(f) === 'line';
          const fallbackSurface = sanitizeCssColor(activeTheme.surface, '#1E3A5F');
          const fallbackAccent = sanitizeCssColor(activeTheme.accent, '#FF7A3D');
          const fFill = sanitizeCssColor(f.fill, fallbackSurface);
          const tFill = sanitizeCssColor(t.fill, fallbackSurface);
          const fStroke = isLine
            ? sanitizeCssColor(f.fill || f.stroke, fallbackAccent)
            : sanitizeCssColor(f.stroke, fallbackAccent);
          const tStroke = isLine
            ? sanitizeCssColor(t.fill || t.stroke, fallbackAccent)
            : sanitizeCssColor(t.stroke, fallbackAccent);
          const fSw = isLine ? Math.max(3, (f.stroke_width ?? 2) * 1.8) : (f.stroke_width ?? 2);
          const tSw = isLine ? Math.max(3, (t.stroke_width ?? 2) * 1.8) : (t.stroke_width ?? 2);
          anims.push(
            svgShape.animate(
              [
                { fill: fFill, stroke: fStroke, strokeWidth: `${fSw}px` },
                { fill: tFill, stroke: tStroke, strokeWidth: `${tSw}px` }
              ],
              { duration: durationMs, easing, fill: 'forwards' }
            )
          );
        }
      }
    } else if (item.role === 'enter' && item.toEl) {
      const t = item.toEl;
      const sx = t.flip_h ? -1 : 1;
      const sy = t.flip_v ? -1 : 1;
      kf = [
        { opacity: '0', transform: `translate3d(0px, 0px, 0) rotate(${t.rotation ?? 0}deg) scale(${sx * 0.94}, ${sy * 0.94})` },
        { opacity: String(t.opacity ?? 1), transform: `translate3d(0px, 0px, 0) rotate(${t.rotation ?? 0}deg) scale(${sx}, ${sy})` }
      ];
    } else if (item.role === 'exit' && item.fromEl) {
      const f = item.fromEl;
      const sx = f.flip_h ? -1 : 1;
      const sy = f.flip_v ? -1 : 1;
      kf = [
        { opacity: String(f.opacity ?? 1), transform: `translate3d(0px, 0px, 0) rotate(${f.rotation ?? 0}deg) scale(${sx}, ${sy})` },
        { opacity: '0', transform: `translate3d(0px, 0px, 0) rotate(${f.rotation ?? 0}deg) scale(${sx * 0.94}, ${sy * 0.94})` }
      ];
    }

    if (kf.length >= 2 && typeof node.animate === 'function') {
      anims.push(node.animate(kf, { duration: durationMs, easing, fill: 'forwards' }));
    }

    if (runId === morphRunSeq && anims.length > 0) {
      morphRunAnims.push(...anims);
    }

    return {
      destroy() {
        for (const a of anims) {
          try {
            a.cancel();
          } catch {
            // ignore
          }
        }
      }
    };
  }

  function duplicateAsMorphSlide() {
    if (!activeSlide) return;
    duplicateActiveSlide();
    const cur = slides[activeSlideIdx];
    if (cur) {
      slides = slides.map((s, i) =>
        i === activeSlideIdx
          ? ({
              ...s,
              transition: 'morph',
              transition_ms: Math.max(800, s.transition_ms ?? 800),
              transition_easing: 'cubic-bezier(0.22, 1, 0.36, 1)'
            } as unknown as SlideData)
          : s
      );
      scheduleSave();
      onNotify('Created Morph slide — move, resize, rotate, or recolor objects, then click ▶ Preview!');
    }
  }

  function previewActiveTransition() {
    if (!activeSlide) return;
    const ext = activeSlide as unknown as ExtSlideData;
    if (ext.transition === 'morph') {
      if (activeSlideIdx > 0) {
        triggerMorphTransition(slides[activeSlideIdx - 1], activeSlide, 'editor');
      } else if (slides.length > 1) {
        triggerMorphTransition(activeSlide, slides[1], 'editor');
      } else {
        onNotify('Morph interpolates across consecutive slides — click "✦ + Morph Slide", rearrange objects, then press ▶ Preview.');
      }
    } else {
      onNotify(`Transition "${(ext.transition || 'fade').toUpperCase()}" (${((ext.transition_ms ?? 420) / 1000).toFixed(2)}s) will play in Present Mode.`);
    }
  }

  // ------------------------------------------------------------------
  // Live Website Embed (`web_embed`) & Native Overlay Fallback
  // ------------------------------------------------------------------
  function sanitizeSlideFontFamily(raw: string | undefined): string {
    const str = String(raw || '').trim();
    if (!str) return 'Segoe UI, sans-serif';
    const cut = str.search(/[;{}<>\\]|url\s*\(|expression\s*\(|javascript:/i);
    const base = cut >= 0 ? str.slice(0, cut) : str;
    const cleaned = base.replace(/[^A-Za-z0-9 _,-]+/g, '');
    const parts = cleaned
      .split(',')
      .map((s) => s.trim().replace(/\s+/g, ' '))
      .filter(Boolean);
    return parts.length > 0 ? parts.join(', ').slice(0, 100) : 'Segoe UI, sans-serif';
  }

  function sanitizeWebUrl(raw: string): string {
    const trimmed = (raw || '').trim();
    if (!trimmed || trimmed.length > 2048) return '';
    try {
      const u = new URL(trimmed);
      if (u.protocol !== 'http:' && u.protocol !== 'https:') return '';
      if (!u.hostname) return '';
      if (typeof window !== 'undefined' && u.origin === window.location.origin) {
        return '';
      }
      return u.toString();
    } catch {
      return '';
    }
  }

  function isCrossOriginWebUrl(url: string): boolean {
    if (!url || typeof window === 'undefined') return false;
    try {
      return new URL(url).origin !== window.location.origin;
    } catch {
      return false;
    }
  }

  function webIframeSandbox(url: string): string {
    return isCrossOriginWebUrl(url)
      ? 'allow-scripts allow-same-origin allow-forms allow-popups allow-presentation'
      : 'allow-scripts allow-forms allow-popups allow-presentation';
  }

  function insertWebEmbedFromModal() {
    webDraftErr = '';
    const clean = sanitizeWebUrl(webDraftUrl);
    if (!clean) {
      webDraftErr = 'Enter a valid http:// or https:// URL (javascript:, file:, and data: URLs are blocked).';
      return;
    }
    let hostLabel = 'Live Web';
    try {
      hostLabel = new URL(clean).host;
    } catch {
      // ignore
    }
    const extEl: ExtSlideElement = {
      id: uid('el'),
      kind: 'web_embed',
      x: 10,
      y: 16,
      w: 80,
      h: 72,
      z: Math.max(0, ...(activeSlide?.elements ?? []).map((e) => e.z ?? 0)) + 1,
      rotation: 0,
      opacity: 1,
      locked: false,
      url: clean,
      title: webDraftTitle.trim() || hostLabel,
      zoom: Number((Math.max(50, Math.min(125, webDraftZoom)) / 100).toFixed(2)),
      interactive: false
    };
    extEl.morph_id = extEl.id;
    pushUndoSnapshot();
    slides = slides.map((s, i) =>
      i === activeSlideIdx ? { ...s, elements: [...(s.elements ?? []), extEl as unknown as SlideElement] } : s
    );
    selectedElId = extEl.id;
    selectedElIds = [extEl.id];
    sidebarTab = 'format';
    showWebEmbedModal = false;
    webDraftTitle = '';
    scheduleSave();
    onNotify(`Embedded live website: ${hostLabel}`);
  }

  function reloadWebEmbed(elId: string) {
    webReloadNonce = { ...webReloadNonce, [elId]: (webReloadNonce[elId] ?? 0) + 1 };
  }

  async function openNativeWebOverlay(url: string, title = 'Live Web Demo') {
    const clean = sanitizeWebUrl(url);
    if (!clean) {
      onNotify('Invalid URL — only http:// and https:// URLs are allowed.');
      return;
    }
    const api = (
      window as unknown as {
        pywebview?: {
          api?: {
            open_web_overlay?: (u: string, t: string) => Promise<{ ok: boolean; error?: string }>;
          };
        };
      }
    ).pywebview?.api;

    if (api?.open_web_overlay) {
      try {
        const res = await api.open_web_overlay(clean, title);
        if (res?.ok) {
          onNotify(`Opened native overlay window for ${title}.`);
          return;
        }
        onNotify(res?.error || 'Could not open native overlay window.');
        return;
      } catch {
        // Fall through to clean browser tab
      }
    }
    window.open(clean, '_blank', 'noopener,noreferrer');
  }

  function startWebEmbedDrag(e: PointerEvent, el: ExtSlideElement, mode: 'move' | 'se') {
    if (el.locked) return;
    e.stopPropagation();
    handleSelectElement(el.id, false);
    webDrag = {
      id: el.id,
      mode,
      startX: e.clientX,
      startY: e.clientY,
      origX: el.x,
      origY: el.y,
      origW: el.w,
      origH: el.h
    };
    window.addEventListener('pointermove', onWebDragMove);
    window.addEventListener('pointerup', onWebDragUp);
  }

  function onWebDragMove(e: PointerEvent) {
    if (!webDrag || !editorStageFrameEl) return;
    const r = editorStageFrameEl.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const dx = ((e.clientX - webDrag.startX) / r.width) * 100;
    const dy = ((e.clientY - webDrag.startY) / r.height) * 100;
    if (webDrag.mode === 'move') {
      const nx = Number(Math.max(-5, Math.min(92, webDrag.origX + dx)).toFixed(2));
      const ny = Number(Math.max(-5, Math.min(92, webDrag.origY + dy)).toFixed(2));
      handleUpdateElement(webDrag.id, { x: nx, y: ny }, false);
    } else {
      const nw = Number(Math.max(20, Math.min(100 - webDrag.origX, webDrag.origW + dx)).toFixed(2));
      const nh = Number(Math.max(16, Math.min(100 - webDrag.origY, webDrag.origH + dy)).toFixed(2));
      handleUpdateElement(webDrag.id, { w: nw, h: nh }, false);
    }
  }

  function onWebDragUp() {
    if (webDrag) {
      handleUpdateElement(webDrag.id, {}, true);
      webDrag = null;
    }
    window.removeEventListener('pointermove', onWebDragMove);
    window.removeEventListener('pointerup', onWebDragUp);
  }

  function syncPresentStageRect() {
    if (!presenting) {
      presentStageRect = null;
      return;
    }
    const node = document.querySelector<HTMLElement>('.presenter-overlay .pres-stage-wrap');
    if (!node) {
      presentStageRect = null;
      return;
    }
    const r = node.getBoundingClientRect();
    if (r.width > 10 && r.height > 10) {
      presentStageRect = { left: r.left, top: r.top, width: r.width, height: r.height };
    }
  }

  $effect(() => {
    const _p = presenting;
    const _c = presenterCockpit;
    const _g = showPresenterGrid;
    const _idx = activeSlideIdx;
    void _c;
    void _g;
    void _idx;
    if (!_p) {
      presentStageRect = null;
      return;
    }
    const rafId = requestAnimationFrame(syncPresentStageRect);
    const tId = setTimeout(syncPresentStageRect, 120);
    window.addEventListener('resize', syncPresentStageRect);
    return () => {
      cancelAnimationFrame(rafId);
      clearTimeout(tId);
      window.removeEventListener('resize', syncPresentStageRect);
    };
  });

  // ------------------------------------------------------------------
  // Undo / Redo & Persistence (capped at 20 snapshots, never called on slide nav)
  // ------------------------------------------------------------------
  const MAX_UNDO_HISTORY = 20;

  function pushUndoSnapshot() {
    const snap = JSON.stringify(slides);
    if (undoStack.length > 0 && undoStack[undoStack.length - 1] === snap) return;
    undoStack = [...undoStack.slice(-(MAX_UNDO_HISTORY - 1)), snap];
    redoStack = [];
  }

  function handleUndo() {
    if (undoStack.length === 0) return;
    const currentSnap = JSON.stringify(slides);
    const prevSnap = undoStack[undoStack.length - 1];
    undoStack = undoStack.slice(0, -1);
    redoStack = [...redoStack.slice(-(MAX_UNDO_HISTORY - 1)), currentSnap];
    slides = JSON.parse(prevSnap) as SlideData[];
    activeSlideIdx = Math.min(activeSlideIdx, Math.max(0, slides.length - 1));
    selectedSlideIds = slides[activeSlideIdx] ? [slides[activeSlideIdx].id] : [];
    scheduleSave();
    scheduleGrammarCheck();
  }

  function handleRedo() {
    if (redoStack.length === 0) return;
    const currentSnap = JSON.stringify(slides);
    const nextSnap = redoStack[redoStack.length - 1];
    redoStack = redoStack.slice(0, -1);
    undoStack = [...undoStack.slice(-(MAX_UNDO_HISTORY - 1)), currentSnap];
    slides = JSON.parse(nextSnap) as SlideData[];
    activeSlideIdx = Math.min(activeSlideIdx, Math.max(0, slides.length - 1));
    selectedSlideIds = slides[activeSlideIdx] ? [slides[activeSlideIdx].id] : [];
    scheduleSave();
    scheduleGrammarCheck();
  }

  function scheduleSave() {
    saveState = 'dirty';
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      void persistActiveDeck();
    }, 550);
  }

  async function persistActiveDeck() {
    if (activeDeckId === null) return;
    saveState = 'saving';
    try {
      const syncedSlides = slides.map((s) => ({
        ...s,
        section_name: resolveSlideSectionName(slides, s.id, deckMeta.sections)
      }));
      const res = await updateDeck(activeDeckId, {
        title: deckTitle.trim() || 'Untitled Deck',
        dialect,
        theme_preset: themePreset,
        slides: syncedSlides,
        deck_meta: {
          headerFooter: deckMeta.headerFooter ?? defaultSlideHeaderFooter(),
          slideMaster: deckMeta.slideMaster ?? defaultSlideMaster(),
          sections: deckMeta.sections ?? [],
          customShows: deckMeta.customShows ?? [],
          summaryZoomSlideId: deckMeta.summaryZoomSlideId ?? ''
        }
      });
      decks = decks.map((d) => (d.id === res.deck.id ? res.deck : d));
      saveState = 'saved';
    } catch {
      saveState = 'dirty';
    }
  }

  function selectDeck(deck: SlideDeck) {
    activeDeckId = deck.id;
    deckTitle = deck.title;
    dialect = deck.dialect;
    themePreset = (deck.theme_preset in THEMES ? deck.theme_preset : 'juno_night') as DeckThemePreset;
    slides = deck.slides.map((s) => ({
      ...s,
      background: s.background ? { ...s.background } : { color: '', gradient: '', image_filename: '' },
      transition: s.transition ?? 'fade',
      transition_ms: s.transition_ms ?? 420,
      elements: (s.elements ?? []).map((el) => ({ ...el }))
    }));
    activeSlideIdx = 0;
    selectedSlideIds = slides[0] ? [slides[0].id] : [];
    lastClickedSlideIdx = 0;
    selectedElId = null;
    selectedElIds = [];
    selectedMediaId = null;
    slideMasterMode = false;
    elementGroups = {};
    previewRevealStep = null;
    clearPreviewTimers();
    slideGrammarCache.clear();
    grammarRunId += 1;
    grammarResult = null;
    findingsByElement = {};
    findingTargetMap = {};
    const localMeta = loadDeckMeta(deck.id);
    const serverMeta = deck.deck_meta;
    deckMeta = {
      ...localMeta,
      headerFooter: serverMeta?.headerFooter
        ? { ...defaultSlideHeaderFooter(), ...serverMeta.headerFooter }
        : (localMeta.headerFooter ?? defaultSlideHeaderFooter()),
      slideMaster: serverMeta?.slideMaster
        ? { ...defaultSlideMaster(), ...serverMeta.slideMaster }
        : (localMeta.slideMaster ?? defaultSlideMaster()),
      sections:
        Array.isArray(serverMeta?.sections) && serverMeta.sections.length > 0
          ? serverMeta.sections
          : (localMeta.sections ?? []),
      customShows:
        Array.isArray(serverMeta?.customShows) && serverMeta.customShows.length > 0
          ? serverMeta.customShows
          : (localMeta.customShows ?? []),
      summaryZoomSlideId: serverMeta?.summaryZoomSlideId || localMeta.summaryZoomSlideId || ''
    };
    saveDeckMeta(deck.id, deckMeta);
    try {
      const savedAr = localStorage.getItem(`juno_slides_aspect_v1_${deck.id}`);
      aspectRatio = savedAr === '4:3' ? '4:3' : '16:9';
    } catch {
      aspectRatio = '16:9';
    }
    undoStack = [];
    redoStack = [];
    saveState = 'saved';
    if (showRightSidebar && sidebarTab === 'grammar') void runSlideGrammar();
    if (showRightSidebar && sidebarTab === 'translate') void runSlideTranslate();
  }

  async function handleNewDeck() {
    try {
      const res = await createDeck({
        title: `Presentation ${decks.length + 1}`,
        dialect,
        theme_preset: themePreset
      });
      decks = [res.deck, ...decks];
      selectDeck(res.deck);
      onNotify(`Created "${res.deck.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create deck.');
    }
  }

  async function handleCreateFromSlidesTemplate(tpl: SlidesGalleryTemplate) {
    try {
      const res = await createDeck({
        title: tpl.title,
        dialect,
        theme_preset: tpl.theme_preset,
        slides: tpl.buildSlides()
      });
      decks = [res.deck, ...decks];
      selectDeck(res.deck);
      ribbonTab = 'home';
      onNotify(`Created "${tpl.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create deck from template.');
    }
  }

  async function handleDeleteDeck(deck: SlideDeck) {
    try {
      await deleteDeck(deck.id);
      decks = decks.filter((d) => d.id !== deck.id);
      if (activeDeckId === deck.id) {
        if (decks.length > 0) selectDeck(decks[0]);
        else await handleNewDeck();
      }
      onNotify(`Deleted "${deck.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete deck.');
    }
  }

  async function handleImportPptx(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    try {
      const res = await importPptxFile(file, dialect);
      decks = [res.deck, ...decks];
      selectDeck(res.deck);
      onNotify(`Imported "${file.name}" (${res.deck.slide_count} slides).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to import .pptx file.');
    }
  }

  function handleSetAspectRatio(next: '16:9' | '4:3') {
    aspectRatio = next;
    if (activeDeckId !== null) {
      try {
        localStorage.setItem(`juno_slides_aspect_v1_${activeDeckId}`, next);
      } catch {
        // ignore
      }
    }
    onNotify(`Slide aspect ratio set to ${next === '4:3' ? '4:3 Standard' : '16:9 Widescreen'}.`);
  }

  function handleExportPdf() {
    printLayout = 'full_slide';
    onNotify('Opening landscape 1-slide-per-page PDF export…');
    void tick().then(() => window.print());
  }

  async function exportHandoutToWord() {
    await persistActiveDeck();
    const title = `${deckTitle.trim() || 'Presentation'} — Handout`;
    const parts: string[] = [
      `<h1>${escapeHtml(deckTitle.trim() || 'Presentation')}</h1>`,
      `<p><em>Presentation Handout · ${slides.length} Slide${slides.length === 1 ? '' : 's'}</em></p>`,
      '<hr />'
    ];

    slides.forEach((sl, idx) => {
      const heading = (sl.heading || `Slide ${idx + 1}`).trim();
      parts.push(`<h2>Slide ${idx + 1}: ${escapeHtml(heading)}</h2>`);
      const els = [...(sl.elements ?? [])].sort((a, b) => (a.y - b.y) || (a.x - b.x));
      let skippedFirstHeading = false;
      for (const el of els) {
        if (el.kind === 'text' && el.text?.trim()) {
          const txt = el.text.trim();
          if (!skippedFirstHeading && txt.split('\n')[0].trim() === heading && (el.role === 'heading' || (el.font_size ?? 20) >= 26)) {
            skippedFirstHeading = true;
            continue;
          }
          const lines = txt.split('\n').map((l) => l.trim()).filter(Boolean);
          if (el.bullets && lines.length > 0) {
            parts.push(
              `<ul>${lines.map((l) => `<li>${escapeHtml(l.replace(/^[•\-*]\s*/, ''))}</li>`).join('')}</ul>`
            );
          } else {
            for (const ln of lines) {
              parts.push(`<p>${escapeHtml(ln)}</p>`);
            }
          }
        } else if (el.kind === 'table' && el.rows && el.rows.length > 0) {
          const rowsHtml = el.rows
            .map((row, ri) => {
              const cellTag = ri === 0 && el.header_row !== false ? 'th' : 'td';
              return `<tr>${row.map((c) => `<${cellTag}>${escapeHtml(c)}</${cellTag}>`).join('')}</tr>`;
            })
            .join('');
          parts.push(`<table>${rowsHtml}</table>`);
        } else if (el.kind === 'chart' && el.labels && el.values) {
          const rowsHtml = el.labels
            .map((lbl, ci) => `<tr><td>${escapeHtml(lbl)}</td><td>${escapeHtml(String(el.values?.[ci] ?? 0))}</td></tr>`)
            .join('');
          parts.push(
            `<p><strong>Chart: ${escapeHtml(el.title || 'Data Summary')}</strong></p>` +
              `<table><tr><th>Category</th><th>Value</th></tr>${rowsHtml}</table>`
          );
        }
      }
      if (sl.notes && sl.notes.trim()) {
        parts.push(
          `<div class="doc-callout"><strong>Speaker Notes</strong><p>${escapeHtml(sl.notes.trim())}</p></div>`
        );
      }
    });

    try {
      const res = await createDocument({
        title,
        content_html: parts.join('\n'),
        dialect,
        page_size: 'letter',
        margins: 'normal',
        orientation: 'portrait',
        paper_style: 'print_white',
        line_spacing: '1.5'
      });
      try {
        sessionStorage.setItem('juno_open_doc_id', String(res.document.id));
      } catch {
        // ignore
      }
      onNotify(`Exported handout "${res.document.title}" to Juno Word.`);
      window.dispatchEvent(new CustomEvent('juno:navigate-studio', { detail: { page: 'word' } }));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not export handout to Word.');
    }
  }

  async function sampleEyedropper(target: 'text' | 'fill' | 'accent' | 'slide_bg') {
    if (!hasEyeDropper) return;
    type EyeDropperCtor = new () => { open: () => Promise<{ sRGBHex: string }> };
    const Ctor = (window as unknown as { EyeDropper?: EyeDropperCtor }).EyeDropper;
    if (!Ctor) return;
    try {
      const result = await new Ctor().open();
      const hex = result?.sRGBHex;
      if (!hex) return;
      if (target === 'slide_bg') {
        updateActiveSlide({ background: { color: hex, gradient: '', image_filename: '' } });
      } else if (selectedEl) {
        if (target === 'text') handleUpdateElement(selectedEl.id, { color: hex }, true);
        else if (target === 'fill') handleUpdateElement(selectedEl.id, { fill: hex }, true);
        else if (target === 'accent') handleUpdateElement(selectedEl.id, { accent_color: hex }, true);
      }
      onNotify(`Sampled ${hex.toUpperCase()} with Eyedropper.`);
    } catch {
      // User cancelled eyedropper
    }
  }

  function clearHighlighterCanvas() {
    if (!hlCanvasEl) return;
    const ctx = hlCanvasEl.getContext('2d');
    ctx?.clearRect(0, 0, hlCanvasEl.width, hlCanvasEl.height);
  }

  function handleHlPointerDown(e: PointerEvent) {
    if (!highlighterMode || !hlCanvasEl) return;
    const box = hlCanvasEl.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * hlCanvasEl.width;
    const y = ((e.clientY - box.top) / box.height) * hlCanvasEl.height;
    const ctx = hlCanvasEl.getContext('2d');
    if (!ctx) return;
    hlDrawing = true;
    ctx.save();
    ctx.strokeStyle = highlighterColor;
    ctx.globalAlpha = 0.34;
    ctx.lineWidth = 26;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(x, y);
  }

  function handleHlPointerMove(e: PointerEvent) {
    if (!highlighterMode || !hlDrawing || !hlCanvasEl) return;
    const box = hlCanvasEl.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * hlCanvasEl.width;
    const y = ((e.clientY - box.top) / box.height) * hlCanvasEl.height;
    const ctx = hlCanvasEl.getContext('2d');
    if (!ctx) return;
    ctx.lineTo(x, y);
    ctx.stroke();
  }

  function handleHlPointerUp() {
    if (!hlDrawing || !hlCanvasEl) return;
    hlDrawing = false;
    const ctx = hlCanvasEl.getContext('2d');
    ctx?.restore();
  }

  async function handleExportPptx() {
    if (activeDeckId === null) return;
    await persistActiveDeck();
    try {
      const res = await fetch(getDeckExportUrl(activeDeckId));
      if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
      const blob = await res.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = `${deckTitle.trim() || 'presentation'}.pptx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
      onNotify(`Exported "${deckTitle.trim() || 'presentation'}.pptx".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to export .pptx.');
    }
  }

  // ------------------------------------------------------------------
  // Slide Management (Add from 8 Layouts, Duplicate, Reorder, Delete)
  // ------------------------------------------------------------------
  function buildStarterElements(layout: SlideLayout): SlideElement[] {
    if (layout === 'blank') return [];
    if (layout === 'title') {
      return [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 8,
          y: 28,
          w: 84,
          h: 22,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Presentation Title',
          font_family: 'Georgia',
          font_size: 44,
          bold: true,
          align: 'center'
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'subheading',
          x: 12,
          y: 53,
          w: 76,
          h: 14,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Subtitle · Speaker Name · Date',
          font_family: 'Segoe UI',
          font_size: 20,
          align: 'center'
        }
      ];
    }
    if (layout === 'two_column') {
      return [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 8,
          w: 88,
          h: 13,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Comparison Overview',
          font_family: 'Georgia',
          font_size: 32,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body',
          x: 6,
          y: 26,
          w: 42,
          h: 62,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Left column point 1\nLeft column point 2\nLeft column point 3',
          font_size: 18,
          bullets: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body_right',
          x: 52,
          y: 26,
          w: 42,
          h: 62,
          z: 3,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Right column point 1\nRight column point 2\nRight column point 3',
          font_size: 18,
          bullets: true
        }
      ];
    }
    if (layout === 'image_right') {
      return [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 8,
          w: 46,
          h: 13,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Visual Story',
          font_family: 'Georgia',
          font_size: 30,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body',
          x: 6,
          y: 25,
          w: 45,
          h: 62,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Key visual takeaway\nSupporting metric\nNext milestone',
          font_size: 18,
          bullets: true
        },
        {
          id: uid('el'),
          kind: 'image',
          x: 54,
          y: 12,
          w: 40,
          h: 76,
          z: 3,
          rotation: 0,
          opacity: 1,
          locked: false,
          src_kind: 'gallery',
          filename: galleryItems[0]?.filename ?? '',
          fit: 'contain',
          radius: 10
        }
      ];
    }
    if (layout === 'image_full') {
      return [
        {
          id: uid('el'),
          kind: 'image',
          x: 5,
          y: 6,
          w: 90,
          h: 72,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          src_kind: 'gallery',
          filename: galleryItems[0]?.filename ?? '',
          fit: 'contain',
          radius: 10
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 8,
          y: 81,
          w: 84,
          h: 12,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Showcase Caption',
          font_family: 'Georgia',
          font_size: 24,
          bold: true,
          align: 'center'
        }
      ];
    }
    if (layout === 'quote') {
      return [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 10,
          y: 24,
          w: 80,
          h: 36,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: '“Simplicity is the ultimate sophistication.”',
          font_family: 'Georgia',
          font_size: 34,
          italic: true,
          align: 'center'
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'subheading',
          x: 14,
          y: 64,
          w: 72,
          h: 12,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: '— Attribution',
          font_size: 18,
          align: 'center'
        }
      ];
    }
    if (layout === 'kpi_metrics') {
      return [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 7,
          w: 88,
          h: 12,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: 'Quarterly Performance',
          font_family: 'Georgia',
          font_size: 32,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'chart',
          x: 6,
          y: 22,
          w: 52,
          h: 66,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          chart_type: 'bar',
          title: 'Revenue Growth ($K)',
          labels: ['Q1', 'Q2', 'Q3', 'Q4'],
          values: [28, 42, 59, 84],
          color: activeTheme.accent
        },
        {
          id: uid('el'),
          kind: 'table',
          x: 61,
          y: 26,
          w: 33,
          h: 56,
          z: 3,
          rotation: 0,
          opacity: 1,
          locked: false,
          rows: [
            ['KPI', 'Result'],
            ['Growth', '+42%'],
            ['Retention', '96%'],
            ['Offline', '100%']
          ],
          header_row: true,
          accent_color: activeTheme.accent
        }
      ];
    }
    return [
      {
        id: uid('el'),
        kind: 'text',
        role: 'heading',
        x: 6,
        y: 8,
        w: 88,
        h: 13,
        z: 1,
        rotation: 0,
        opacity: 1,
        locked: false,
        text: `Slide ${slides.length + 1}`,
        font_family: 'Georgia',
        font_size: 32,
        bold: true
      },
      {
        id: uid('el'),
        kind: 'text',
        role: 'body',
        x: 6,
        y: 25,
        w: 88,
        h: 62,
        z: 2,
        rotation: 0,
        opacity: 1,
        locked: false,
        text: 'First talking point\nSecond talking point\nThird talking point',
        font_size: 20,
        bullets: true
      }
    ];
  }

  function addSlide(layout: SlideLayout) {
    showAddSlideMenu = false;
    pushUndoSnapshot();
    const els = buildStarterElements(layout);
    const firstTxt = els.find((e) => e.kind === 'text')?.text?.split('\n')[0] || `Slide ${slides.length + 1}`;
    const newSlide: SlideData = {
      id: uid('s'),
      layout,
      heading: firstTxt,
      subheading: '',
      body: '',
      body_right: '',
      image_filename: '',
      notes: '',
      background: { color: '', gradient: '', image_filename: '' },
      transition: 'fade',
      transition_ms: 420,
      elements: els
    };
    const next = [...slides];
    next.splice(activeSlideIdx + 1, 0, newSlide);
    slides = next;
    activeSlideIdx = activeSlideIdx + 1;
    selectedElId = els[0]?.id ?? null;
    scheduleSave();
    scheduleGrammarCheck();
  }

  function getSelectedSlideIndices(): number[] {
    if (selectedSlideIds.length > 0) {
      const set = new Set(selectedSlideIds);
      const idxs = slides.map((s, i) => (set.has(s.id) ? i : -1)).filter((i) => i >= 0);
      if (idxs.length > 0) return idxs;
    }
    return slides[activeSlideIdx] ? [activeSlideIdx] : [];
  }

  function handleSlideThumbClick(idx: number, e: MouseEvent) {
    const targetSlide = slides[idx];
    if (!targetSlide) return;

    if (e.shiftKey) {
      const start = Math.max(0, Math.min(lastClickedSlideIdx, idx));
      const end = Math.min(slides.length - 1, Math.max(lastClickedSlideIdx, idx));
      selectedSlideIds = slides.slice(start, end + 1).map((s) => s.id);
    } else if (e.ctrlKey || e.metaKey) {
      if (selectedSlideIds.includes(targetSlide.id)) {
        const remaining = selectedSlideIds.filter((id) => id !== targetSlide.id);
        selectedSlideIds = remaining.length > 0 ? remaining : [targetSlide.id];
      } else {
        selectedSlideIds = [...selectedSlideIds, targetSlide.id];
      }
      lastClickedSlideIdx = idx;
    } else {
      selectedSlideIds = [targetSlide.id];
      lastClickedSlideIdx = idx;
    }

    if (activeSlideIdx !== idx || sorterMode) {
      activeSlideIdx = idx;
      sorterMode = false;
      selectedElId = null;
      selectedElIds = [];
      grammarRunId += 1; // Cancel any in-flight grammar check from previous slide immediately
      if (showRightSidebar && sidebarTab === 'grammar') {
        void runSlideGrammar();
      } else {
        // Hydrate instantly from cache if available without hitting backend
        const hit = slideGrammarCache.get(slideGrammarCacheKey(targetSlide));
        if (hit) {
          grammarResult = hit.result;
          findingsByElement = hit.findingsByElement;
          findingTargetMap = hit.targetMap;
        } else {
          findingsByElement = {};
        }
      }
      if (showRightSidebar && sidebarTab === 'translate') void runSlideTranslate();
    }
  }

  function duplicateSelectedSlides() {
    const idxs = getSelectedSlideIndices();
    if (idxs.length === 0) return;
    pushUndoSnapshot();
    const clones: SlideData[] = idxs.map((i) => {
      const clone: SlideData = JSON.parse(JSON.stringify(slides[i]));
      clone.id = uid('s');
      clone.elements = (clone.elements ?? []).map((e) => {
        const ext = e as unknown as ExtSlideElement;
        return {
          ...ext,
          id: uid('el'),
          morph_id: ext.morph_id || ext.id
        } as unknown as SlideElement;
      });
      return clone;
    });
    const insertAt = idxs[idxs.length - 1] + 1;
    const next = [...slides];
    next.splice(insertAt, 0, ...clones);
    slides = next;
    activeSlideIdx = insertAt;
    selectedSlideIds = clones.map((c) => c.id);
    lastClickedSlideIdx = insertAt;
    selectedElId = null;
    selectedElIds = [];
    scheduleSave();
  }

  function duplicateActiveSlide() {
    duplicateSelectedSlides();
  }

  function moveSlide(idx: number, dir: -1 | 1) {
    const target = idx + dir;
    if (target < 0 || target >= slides.length) return;
    pushUndoSnapshot();
    const next = [...slides];
    const [moved] = next.splice(idx, 1);
    next.splice(target, 0, moved);
    slides = next;
    activeSlideIdx = target;
    selectedSlideIds = [moved.id];
    lastClickedSlideIdx = target;
    scheduleSave();
  }

  function deleteSelectedSlides() {
    const idxs = getSelectedSlideIndices();
    if (idxs.length === 0) return;
    if (slides.length - idxs.length < 1) {
      onNotify('A deck must contain at least one slide.');
      return;
    }
    pushUndoSnapshot();
    const dropSet = new Set(idxs);
    slides = slides.filter((_, i) => !dropSet.has(i));
    activeSlideIdx = Math.max(0, Math.min(idxs[0], slides.length - 1));
    selectedSlideIds = slides[activeSlideIdx] ? [slides[activeSlideIdx].id] : [];
    lastClickedSlideIdx = activeSlideIdx;
    selectedElId = null;
    selectedElIds = [];
    scheduleSave();
    scheduleGrammarCheck();
  }

  function deleteSlideAt(idx: number) {
    const target = slides[idx];
    if (target && selectedSlideIds.length > 1 && selectedSlideIds.includes(target.id)) {
      deleteSelectedSlides();
      return;
    }
    if (slides.length <= 1) {
      onNotify('A deck must contain at least one slide.');
      return;
    }
    pushUndoSnapshot();
    slides = slides.filter((_, i) => i !== idx);
    activeSlideIdx = Math.max(0, Math.min(activeSlideIdx, slides.length - 1));
    selectedSlideIds = slides[activeSlideIdx] ? [slides[activeSlideIdx].id] : [];
    lastClickedSlideIdx = activeSlideIdx;
    selectedElId = null;
    scheduleSave();
    scheduleGrammarCheck();
  }

  // ------------------------------------------------------------------
  // Freeform Object Insertion, Editing & Arrangement
  // ------------------------------------------------------------------
  function updateActiveSlide(
    patch: Omit<Partial<SlideData>, 'transition'> & { transition?: ExtendedSlideTransition; transition_easing?: TransitionEasing },
    commit = true
  ) {
    if (!activeSlide) return;
    if (commit) pushUndoSnapshot();
    slides = slides.map((s, i) => (i === activeSlideIdx ? ({ ...s, ...patch } as SlideData) : s));
    scheduleSave();
  }

  function snapCoord(val: number, size: number): number {
    if (!snapToGrid) return val;
    // Magnetic center snap to 50% first
    const center = val + size / 2;
    if (Math.abs(center - 50) <= 1.4) {
      return Number((50 - size / 2).toFixed(2));
    }
    // Snap to 2% grid step
    return Number((Math.round(val / 2) * 2).toFixed(2));
  }

  function applyLayoutToActiveSlide(preset: SlideLayoutPresetId) {
    if (!activeSlide) return;
    pushUndoSnapshot();
    const prevTexts = (activeSlide.elements ?? [])
      .filter((e) => e.kind === 'text' && e.text?.trim())
      .map((e) => e.text!.trim());
    const existingHeading = prevTexts[0] || activeSlide.heading || `Slide ${activeSlideIdx + 1}`;
    const existingBody = prevTexts[1] || 'Key point 1\nKey point 2\nKey point 3';
    const existingRight = prevTexts[2] || 'Right column point 1\nRight column point 2';

    let nextEls: SlideElement[] = [];
    let mappedLayout: SlideLayout = 'title_body';

    if (preset === 'blank') {
      mappedLayout = 'blank';
      nextEls = [];
    } else if (preset === 'title') {
      mappedLayout = 'title';
      nextEls = [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 8,
          y: 28,
          w: 84,
          h: 22,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingHeading,
          font_family: 'Georgia',
          font_size: 44,
          bold: true,
          align: 'center'
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'subheading',
          x: 14,
          y: 54,
          w: 72,
          h: 14,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: prevTexts[1] || 'Subtitle · Speaker Name · Date',
          font_family: 'Segoe UI',
          font_size: 20,
          align: 'center'
        }
      ];
    } else if (preset === 'section_header') {
      mappedLayout = 'title';
      nextEls = [
        {
          id: uid('el'),
          kind: 'shape',
          x: 8,
          y: 34,
          w: 16,
          h: 1.8,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          shape_kind: 'rect',
          fill: activeTheme.accent,
          stroke: activeTheme.accent
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 8,
          y: 40,
          w: 84,
          h: 20,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingHeading,
          font_family: 'Georgia',
          font_size: 42,
          bold: true,
          align: 'left'
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'subheading',
          x: 8,
          y: 62,
          w: 76,
          h: 12,
          z: 3,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: prevTexts[1] || 'Section overview and transition cue',
          font_size: 18,
          align: 'left'
        }
      ];
    } else if (preset === 'two_column') {
      mappedLayout = 'two_column';
      nextEls = [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 8,
          w: 88,
          h: 13,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingHeading,
          font_family: 'Georgia',
          font_size: 32,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body',
          x: 6,
          y: 26,
          w: 42,
          h: 62,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingBody,
          font_size: 18,
          bullets: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body_right',
          x: 52,
          y: 26,
          w: 42,
          h: 62,
          z: 3,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingRight,
          font_size: 18,
          bullets: true
        }
      ];
    } else if (preset === 'comparison') {
      mappedLayout = 'two_column';
      nextEls = [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 7,
          w: 88,
          h: 12,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingHeading,
          font_family: 'Georgia',
          font_size: 32,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'shape',
          x: 6,
          y: 22,
          w: 42,
          h: 66,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.muted,
          stroke_width: 2
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body',
          x: 9,
          y: 26,
          w: 36,
          h: 58,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: `Option A\n${existingBody}`,
          font_size: 18
        },
        {
          id: uid('el'),
          kind: 'shape',
          x: 52,
          y: 22,
          w: 42,
          h: 66,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 3
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body_right',
          x: 55,
          y: 26,
          w: 36,
          h: 58,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: `Option B\n${existingRight}`,
          font_size: 18
        }
      ];
    } else {
      mappedLayout = 'title_body';
      nextEls = [
        {
          id: uid('el'),
          kind: 'text',
          role: 'heading',
          x: 6,
          y: 8,
          w: 88,
          h: 13,
          z: 1,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingHeading,
          font_family: 'Georgia',
          font_size: 32,
          bold: true
        },
        {
          id: uid('el'),
          kind: 'text',
          role: 'body',
          x: 6,
          y: 25,
          w: 88,
          h: 62,
          z: 2,
          rotation: 0,
          opacity: 1,
          locked: false,
          text: existingBody,
          font_size: 20,
          bullets: true
        }
      ];
    }

    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? { ...s, layout: mappedLayout, heading: existingHeading, elements: nextEls }
        : s
    );
    selectedElId = nextEls[0]?.id ?? null;
    selectedElIds = selectedElId ? [selectedElId] : [];
    scheduleSave();
    scheduleGrammarCheck();
    onNotify(`Applied ${preset.replace('_', ' ')} layout.`);
  }

  function syncAttachedConnectorCoords(els: SlideElement[]): SlideElement[] {
    const byId = new Map<string, SlideElement>();
    for (const e of els) byId.set(e.id, e);
    const portCoord = (el: SlideElement, port: ConnectorPort) => {
      if (port === 'top') return { x: Number((el.x + el.w / 2).toFixed(2)), y: Number(el.y.toFixed(2)) };
      if (port === 'bottom') return { x: Number((el.x + el.w / 2).toFixed(2)), y: Number((el.y + el.h).toFixed(2)) };
      if (port === 'left') return { x: Number(el.x.toFixed(2)), y: Number((el.y + el.h / 2).toFixed(2)) };
      return { x: Number((el.x + el.w).toFixed(2)), y: Number((el.y + el.h / 2).toFixed(2)) };
    };
    return els.map((e) => {
      if (e.kind !== 'connector') return e;
      let next = e;
      if (e.start_el_id && byId.has(e.start_el_id)) {
        const pt = portCoord(byId.get(e.start_el_id)!, (e.start_port as ConnectorPort) || 'right');
        next = { ...next, x1: pt.x, y1: pt.y };
      }
      if (e.end_el_id && byId.has(e.end_el_id)) {
        const pt = portCoord(byId.get(e.end_el_id)!, (e.end_port as ConnectorPort) || 'left');
        next = { ...next, x2: pt.x, y2: pt.y };
      }
      return next;
    });
  }

  function handleCreateConnector(conn: {
    style: ConnectorStyle;
    start_el_id: string;
    start_port: ConnectorPort;
    end_el_id: string;
    end_port: ConnectorPort;
    x1: number;
    y1: number;
    x2: number;
    y2: number;
  }) {
    if (!activeSlide) return;
    addElementToSlide({
      kind: 'connector',
      x: Math.min(conn.x1, conn.x2),
      y: Math.min(conn.y1, conn.y2),
      w: Math.max(4, Math.abs(conn.x2 - conn.x1)),
      h: Math.max(4, Math.abs(conn.y2 - conn.y1)),
      rotation: 0,
      opacity: 1,
      locked: false,
      connector_style: conn.style,
      start_el_id: conn.start_el_id,
      start_port: conn.start_port,
      end_el_id: conn.end_el_id,
      end_port: conn.end_port,
      x1: conn.x1,
      y1: conn.y1,
      x2: conn.x2,
      y2: conn.y2,
      stroke: activeTheme.accent || '#FF7A3D',
      stroke_width: 3,
      arrow_end: true,
      arrow_start: false,
      dashed: false
    });
    connectorTool = null;
    onNotify(`Added ${conn.style} connector${conn.start_el_id || conn.end_el_id ? ' (snapped to shape)' : ''}.`);
  }

  function handleUpdateElement(elId: string, patch: Partial<ExtSlideElement>, commit = false) {
    if (!activeSlide) return;
    if (commit) pushUndoSnapshot();
    slides = slides.map((s, i) => {
      if (i !== activeSlideIdx) return s;
      const mapped = (s.elements ?? []).map((el) => {
        if (el.id !== elId) return el;
        const resolved: Partial<ExtSlideElement> = { ...patch };
        if (snapToGrid && resolved.x !== undefined) {
          resolved.x = snapCoord(resolved.x, resolved.w ?? el.w);
        }
        if (snapToGrid && resolved.y !== undefined) {
          resolved.y = snapCoord(resolved.y, resolved.h ?? el.h);
        }
        return { ...el, ...resolved } as SlideElement;
      });
      const nextEls = commit ? syncAttachedConnectorCoords(mapped) : mapped;
      const firstTxt = nextEls.find((e) => e.kind === 'text' && e.text?.trim())?.text?.split('\n')[0];
      return { ...s, heading: firstTxt || s.heading, elements: nextEls };
    });
    scheduleSave();
    if (commit || patch.text !== undefined) {
      scheduleGrammarCheck();
    }
  }

  function addElementToSlide(el: Omit<SlideElement, 'id' | 'z'>) {
    if (!activeSlide) return;
    pushUndoSnapshot();
    const maxZ = Math.max(0, ...(activeSlide.elements ?? []).map((e) => e.z ?? 0));
    const newId = uid('el');
    const created = {
      ...el,
      id: newId,
      morph_id: newId,
      z: maxZ + 1
    } as SlideElement;
    slides = slides.map((s, i) =>
      i === activeSlideIdx ? { ...s, elements: [...(s.elements ?? []), created] } : s
    );
    selectedElId = created.id;
    sidebarTab = 'format';
    scheduleSave();
    scheduleGrammarCheck();
  }

  function insertTextBox(initialText = 'Double-click to edit text') {
    addElementToSlide({
      kind: 'text',
      x: 18,
      y: 35,
      w: 50,
      h: 20,
      rotation: 0,
      opacity: 1,
      locked: false,
      text: initialText,
      font_family: 'Segoe UI',
      font_size: 22,
      bold: false,
      italic: false,
      underline: false,
      align: 'left',
      bullets: false
    });
  }

  function insertWordArtOnSlide() {
    addElementToSlide({
      kind: 'text',
      x: 14,
      y: 26,
      w: 72,
      h: 20,
      rotation: 0,
      opacity: 1,
      locked: false,
      text: 'Featured Title',
      font_family: 'Georgia',
      font_size: 46,
      bold: true,
      italic: false,
      underline: false,
      align: 'center',
      color: activeTheme.accent,
      shadow: true,
      bullets: false
    });
    onNotify('Inserted WordArt headline.');
  }

  function selectAllSlideElements() {
    if (!activeSlide) return;
    const ids = (activeSlide.elements || []).map((el) => el.id);
    if (ids.length === 0) return;
    selectedElIds = ids;
    selectedElId = ids[0];
    onNotify(`Selected ${ids.length} element${ids.length === 1 ? '' : 's'}.`);
  }

  function fitSlideToWindow() {
    sorterMode = false;
    stageZoom = 100;
  }

  function insertShape(shapeKind: ShapeKind) {
    const fillHex = shapeKind === 'star' ? '#F59E0B' : shapeKind === 'arrow' ? activeTheme.accent : activeTheme.surface;
    addElementToSlide({
      kind: 'shape',
      x: 32,
      y: 32,
      w: shapeKind === 'line' ? 40 : 28,
      h: shapeKind === 'line' ? 6 : 22,
      rotation: 0,
      opacity: 1,
      locked: false,
      shape_kind: shapeKind,
      fill: fillHex,
      stroke: shapeKind === 'arrow' || shapeKind === 'star' ? '#FFFFFF' : activeTheme.accent,
      stroke_width: 2,
      radius: shapeKind === 'rounded' ? 16 : 0,
      shadow: shapeKind !== 'line',
      text: shapeKind === 'line' ? '' : shapeKind === 'callout' ? 'Key Insight' : '',
      text_color: contrastInkHex(fillHex),
      font_size: 16
    });
  }

  function insertTable() {
    addElementToSlide({
      kind: 'table',
      x: 16,
      y: 26,
      w: 68,
      h: 44,
      rotation: 0,
      opacity: 1,
      locked: false,
      rows: [
        ['Milestone', 'Owner', 'Status'],
        ['Research', 'Juno Core', 'Complete'],
        ['Delivery', 'Studio Team', 'Active']
      ],
      header_row: true,
      accent_color: activeTheme.accent
    });
  }

  function insertChart(chartType: ChartKind) {
    addElementToSlide({
      kind: 'chart',
      x: 18,
      y: 20,
      w: 62,
      h: 62,
      rotation: 0,
      opacity: 1,
      locked: false,
      chart_type: chartType,
      title: `${chartType.toUpperCase()} Overview`,
      labels: ['Q1', 'Q2', 'Q3', 'Q4'],
      values: [25, 42, 58, 82],
      color: activeTheme.accent
    });
  }

  async function handleUploadImage(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    try {
      const res = await uploadDocumentMedia(file);
      addElementToSlide({
        kind: 'image',
        x: 24,
        y: 18,
        w: 52,
        h: 62,
        rotation: 0,
        opacity: 1,
        locked: false,
        src_kind: 'media',
        filename: res.media.filename,
        fit: 'contain',
        radius: 10
      });
      onNotify(`Inserted "${file.name}" onto slide.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Image upload failed.');
    }
  }

  async function openGalleryModal() {
    showGalleryModal = true;
    try {
      const res = await getGallery();
      galleryItems = res.items;
    } catch {
      onNotify('Could not load local Juno Gallery.');
    }
  }

  function insertGalleryImage(item: GalleryItem) {
    showGalleryModal = false;
    if (galleryPickTarget === 'master_logo') {
      galleryPickTarget = 'slide';
      if (isSafeLocalImgSrc(item.url)) {
        updateSlideMaster({ logo_url: item.url });
        onNotify(`Slide Master logo set to "${item.title || item.filename}".`);
      }
      return;
    }
    if (selectedEl && selectedEl.kind === 'image') {
      handleUpdateElement(selectedEl.id, { src_kind: 'gallery', filename: item.filename }, true);
    } else {
      addElementToSlide({
        kind: 'image',
        x: 26,
        y: 16,
        w: 48,
        h: 66,
        rotation: 0,
        opacity: 1,
        locked: false,
        src_kind: 'gallery',
        filename: item.filename,
        fit: 'contain',
        radius: 10
      });
    }
    onNotify(`Inserted "${item.title || item.filename}" from Juno Gallery.`);
  }

  // ------------------------------------------------------------------
  // PowerPoint-Grade Dynamic Header & Footer + Live Slide Master
  // ------------------------------------------------------------------
  function applyHeaderFooterToSlide(cfg: SlideHeaderFooterConfig) {
    if (!activeSlide) return;
    pushUndoSnapshot();
    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? { ...s, header_footer_override: { ...cfg }, footer_text: '', show_slide_number: false }
        : s
    );
    showHeaderFooterModal = false;
    scheduleSave();
    onNotify(`Applied Header & Footer to Slide ${activeSlideIdx + 1}.`);
  }

  function applyHeaderFooterToAll(cfg: SlideHeaderFooterConfig) {
    pushUndoSnapshot();
    persistDeckMeta({ ...deckMeta, headerFooter: { ...cfg } });
    slides = slides.map((s) => ({
      ...s,
      header_footer_override: null,
      footer_text: '',
      show_slide_number: false
    }));
    showHeaderFooterModal = false;
    scheduleSave();
    onNotify('Applied Header & Footer to all slides.');
  }

  function clearSlideHfOverride() {
    if (!activeSlide) return;
    pushUndoSnapshot();
    slides = slides.map((s, i) => (i === activeSlideIdx ? { ...s, header_footer_override: null } : s));
    showHeaderFooterModal = false;
    scheduleSave();
    onNotify(`Restored deck Header & Footer on Slide ${activeSlideIdx + 1}.`);
  }

  function handleInlineSlideHfZoneChange(zone: SlideHfZone, value: string) {
    if (!activeSlide) return;
    if (activeSlide.header_footer_override) {
      slides = slides.map((s, i) =>
        i === activeSlideIdx
          ? { ...s, header_footer_override: { ...s.header_footer_override, [zone]: value } }
          : s
      );
      scheduleSave();
    } else {
      const nextHf: SlideHeaderFooterConfig = {
        ...(deckMeta.headerFooter ?? defaultSlideHeaderFooter()),
        [zone]: value
      };
      persistDeckMeta({ ...deckMeta, headerFooter: nextHf });
      scheduleSave();
    }
  }

  function updateSlideMaster(patch: Partial<SlideMasterConfig>) {
    const nextMaster: SlideMasterConfig = {
      ...(deckMeta.slideMaster ?? defaultSlideMaster()),
      ...patch
    };
    persistDeckMeta({ ...deckMeta, slideMaster: nextMaster });
    scheduleSave();
  }

  async function handleUploadMasterLogo(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) return;
    try {
      const res = await uploadDocumentMedia(file);
      if (isSafeLocalImgSrc(res.media.url)) {
        updateSlideMaster({ logo_url: res.media.url });
        onNotify('Updated Slide Master corner logo.');
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Master logo upload failed.');
    }
  }

  function applyMasterFontsToSlideElements(els: SlideElement[], master: SlideMasterConfig): SlideElement[] {
    return els.map((el) => {
      if (el.kind !== 'text') return el;
      const isHeading = el.role === 'heading' || (el.font_size ?? 20) >= 26;
      const next: SlideElement = { ...el };
      if (isHeading) {
        if (master.title_font_family) next.font_family = master.title_font_family;
        if (master.title_color) next.color = master.title_color;
      } else {
        if (master.body_font_family) next.font_family = master.body_font_family;
        if (master.body_color) next.color = master.body_color;
      }
      return next;
    });
  }

  function applyMasterFontsToAllSlides() {
    const master = deckMeta.slideMaster ?? defaultSlideMaster();
    pushUndoSnapshot();
    slides = slides.map((s) => ({
      ...s,
      elements: applyMasterFontsToSlideElements(s.elements ?? [], master)
    }));
    scheduleSave();
    onNotify('Applied Slide Master fonts & colors to all slides.');
  }

  function resetActiveSlideToMaster() {
    if (!activeSlide) return;
    const master = deckMeta.slideMaster ?? defaultSlideMaster();
    pushUndoSnapshot();
    slides = slides.map((s, i) => {
      if (i !== activeSlideIdx) return s;
      const resetEls = (s.elements ?? []).map((el) => {
        if (el.kind !== 'text') return el;
        const isHeading = el.role === 'heading' || (el.font_size ?? 20) >= 26;
        return {
          ...el,
          font_family: isHeading
            ? (master.title_font_family || 'Georgia')
            : (master.body_font_family || 'Segoe UI'),
          color: isHeading
            ? (master.title_color || '')
            : (master.body_color || '')
        };
      });
      return {
        ...s,
        background: { color: '', gradient: '', image_filename: '' },
        hide_master_graphics: false,
        header_footer_override: null,
        elements: resetEls
      };
    });
    scheduleSave();
    onNotify(`Reset Slide ${activeSlideIdx + 1} to Slide Master defaults.`);
  }

  function deleteSelectedElement() {
    if (!activeSlide) return;
    const toDelete = new Set(selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : []);
    if (toDelete.size === 0) return;
    pushUndoSnapshot();
    slides = slides.map((s, i) =>
      i === activeSlideIdx ? { ...s, elements: (s.elements ?? []).filter((e) => !toDelete.has(e.id)) } : s
    );
    selectedElId = null;
    selectedElIds = [];
    scheduleSave();
    scheduleGrammarCheck();
  }

  function findGroupKeyForElement(elId: string): string | null {
    for (const [gk, members] of Object.entries(elementGroups)) {
      if (members.includes(elId)) return gk;
    }
    return null;
  }

  function groupSelectedElements() {
    const ids = Array.from(new Set(selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : []));
    if (ids.length < 2) {
      onNotify('Shift-click at least 2 objects to group them.');
      return;
    }
    const cleaned: Record<string, string[]> = {};
    for (const [gk, members] of Object.entries(elementGroups)) {
      const rem = members.filter((m) => !ids.includes(m));
      if (rem.length >= 2) cleaned[gk] = rem;
    }
    cleaned[uid('grp')] = ids;
    elementGroups = cleaned;
    onNotify(`Grouped ${ids.length} objects.`);
  }

  function ungroupSelectedElements() {
    const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
    const next: Record<string, string[]> = {};
    let removed = false;
    for (const [gk, members] of Object.entries(elementGroups)) {
      if (members.some((m) => ids.includes(m))) {
        removed = true;
      } else {
        next[gk] = members;
      }
    }
    elementGroups = next;
    if (removed) onNotify('Ungrouped objects.');
  }

  function cutSelectedElements() {
    copySelectedElements();
    deleteSelectedElement();
  }

  function toggleFormatPainter() {
    if (formatPainterStyle) {
      formatPainterStyle = null;
      return;
    }
    if (!selectedEl) return;
    const styleCopy: Partial<SlideElement> = {
      opacity: selectedEl.opacity,
      shadow: selectedEl.shadow
    };
    if (selectedEl.kind === 'text') {
      Object.assign(styleCopy, {
        font_family: selectedEl.font_family,
        font_size: selectedEl.font_size,
        bold: selectedEl.bold,
        italic: selectedEl.italic,
        underline: selectedEl.underline,
        color: selectedEl.color,
        bg_color: selectedEl.bg_color,
        align: selectedEl.align,
        bullets: selectedEl.bullets,
        auto_fit: selectedEl.auto_fit
      });
    } else if (selectedEl.kind === 'shape') {
      Object.assign(styleCopy, {
        fill: selectedEl.fill,
        stroke: selectedEl.stroke,
        stroke_width: selectedEl.stroke_width,
        text_color: selectedEl.text_color,
        font_size: selectedEl.font_size
      });
    } else if (selectedEl.kind === 'table') {
      Object.assign(styleCopy, {
        accent_color: selectedEl.accent_color,
        header_row: selectedEl.header_row
      });
    } else if (selectedEl.kind === 'chart') {
      Object.assign(styleCopy, { color: selectedEl.color });
    }
    formatPainterStyle = styleCopy;
    onNotify('Format Painter active — click another element to apply style.');
  }

  function addSectionAtSlide(slideId: string) {
    const existing = deckMeta.sections ?? [];
    if (existing.some((sec) => sec.startSlideId === slideId)) {
      onNotify('A section divider already starts at this slide.');
      return;
    }
    const nextSec: SlideSectionDivider = {
      id: uid('sec'),
      title: `Section ${existing.length + 1}`,
      startSlideId: slideId,
      collapsed: false
    };
    persistDeckMeta({ ...deckMeta, sections: [...existing, nextSec] });
  }

  function toggleSectionCollapse(secId: string) {
    const existing = deckMeta.sections ?? [];
    persistDeckMeta({
      ...deckMeta,
      sections: existing.map((s) => (s.id === secId ? { ...s, collapsed: !s.collapsed } : s))
    });
  }

  function renameSection(secId: string, title: string) {
    const existing = deckMeta.sections ?? [];
    persistDeckMeta({
      ...deckMeta,
      sections: existing.map((s) => (s.id === secId ? { ...s, title } : s))
    });
  }

  function removeSection(secId: string) {
    const existing = deckMeta.sections ?? [];
    persistDeckMeta({
      ...deckMeta,
      sections: existing.filter((s) => s.id !== secId)
    });
  }

  const sectionByStartSlideId = $derived.by(() => {
    const m = new Map<string, SlideSectionDivider>();
    for (const sec of deckMeta.sections ?? []) {
      m.set(sec.startSlideId, sec);
    }
    return m;
  });

  const hiddenByCollapsedSection = $derived.by(() => {
    const hidden = new Set<string>();
    let curCollapsed = false;
    for (const sl of slides) {
      const sec = sectionByStartSlideId.get(sl.id);
      if (sec) curCollapsed = sec.collapsed;
      if (curCollapsed) hidden.add(sl.id);
    }
    return hidden;
  });

  function sectionSlideCount(startIdx: number): number {
    let count = 1;
    for (let i = startIdx + 1; i < slides.length; i += 1) {
      if (sectionByStartSlideId.has(slides[i].id)) break;
      count += 1;
    }
    return count;
  }

  function handleSelectElement(id: string | null, additive = false) {
    if (!id) {
      selectedElId = null;
      selectedElIds = [];
      return;
    }
    if (formatPainterStyle && id !== selectedElId) {
      handleUpdateElement(id, formatPainterStyle, true);
      formatPainterStyle = null;
      onNotify('Applied copied style.');
    }
    if (additive) {
      const next = selectedElIds.includes(id)
        ? selectedElIds.filter((x) => x !== id)
        : [...new Set([...selectedElIds, ...(selectedElId ? [selectedElId] : []), id])];
      selectedElIds = next;
      selectedElId = next[next.length - 1] ?? null;
    } else {
      const gk = findGroupKeyForElement(id);
      if (gk && elementGroups[gk]?.length >= 2) {
        selectedElIds = [...elementGroups[gk]];
        selectedElId = id;
      } else {
        selectedElId = id;
        selectedElIds = [id];
      }
    }
    if (selectedElId && sidebarTab !== 'format') sidebarTab = 'format';
  }

  function handleMarqueeSelect(ids: string[], additive: boolean) {
    if (additive) {
      const merged = [...new Set([...selectedElIds, ...ids])];
      selectedElIds = merged;
      selectedElId = merged[merged.length - 1] ?? null;
    } else {
      selectedElIds = [...ids];
      selectedElId = ids[ids.length - 1] ?? null;
    }
  }

  function handleAltCloneDrag(
    ids: string[]
  ): { primaryId: string; origins: Record<string, { x: number; y: number }> } | null {
    if (!activeSlide || ids.length === 0) return null;
    const idSet = new Set(ids);
    const originals = (activeSlide.elements ?? []).filter((e) => idSet.has(e.id) && !e.locked);
    if (originals.length === 0) return null;

    pushUndoSnapshot();
    let maxZ = Math.max(0, ...(activeSlide.elements ?? []).map((e) => e.z ?? 0));
    const origins: Record<string, { x: number; y: number }> = {};
    const clones: SlideElement[] = originals.map((orig) => {
      maxZ += 1;
      const ext = orig as unknown as ExtSlideElement;
      const cloned = JSON.parse(JSON.stringify(ext)) as ExtSlideElement;
      cloned.id = uid('el');
      cloned.z = maxZ;
      cloned.morph_id = ext.morph_id || ext.id;
      origins[cloned.id] = { x: cloned.x, y: cloned.y };
      return cloned as unknown as SlideElement;
    });

    slides = slides.map((s, idx) =>
      idx === activeSlideIdx ? { ...s, elements: [...(s.elements ?? []), ...clones] } : s
    );
    const cloneIds = clones.map((c) => c.id);
    selectedElIds = cloneIds;
    selectedElId = cloneIds[0] ?? null;
    scheduleSave();
    return { primaryId: cloneIds[0], origins };
  }

  function toggleLayerVisibility(elId: string) {
    const cur = new Set(deckMeta.hiddenElementIds ?? []);
    if (cur.has(elId)) cur.delete(elId);
    else cur.add(elId);
    persistDeckMeta({ ...deckMeta, hiddenElementIds: Array.from(cur) });
  }

  function reorderLayerTopDown(sourceId: string, targetId: string) {
    if (!activeSlide || sourceId === targetId) return;
    const list = [...layersTopDown];
    const fromIdx = list.findIndex((e) => e.id === sourceId);
    const toIdx = list.findIndex((e) => e.id === targetId);
    if (fromIdx < 0 || toIdx < 0) return;
    pushUndoSnapshot();
    const [moved] = list.splice(fromIdx, 1);
    list.splice(toIdx, 0, moved);
    // Top-down list index 0 gets highest z-index
    const total = list.length;
    const zMap = new Map<string, number>();
    list.forEach((el, i) => zMap.set(el.id, total - i));
    slides = slides.map((s, idx) =>
      idx === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) => ({ ...el, z: zMap.get(el.id) ?? (el.z ?? 1) }))
          }
        : s
    );
    scheduleSave();
  }

  function isElementOffSlide(el: ExtSlideElement): boolean {
    return el.x + el.w < 0 || el.x > 100 || el.y + el.h < 0 || el.y > 100;
  }

  function layerKindIcon(kind: string): string {
    if (kind === 'text') return 'T';
    if (kind === 'shape') return '▢';
    if (kind === 'image') return '🖼';
    if (kind === 'table') return '▦';
    if (kind === 'chart') return '📊';
    if (kind === 'web_embed') return '🌐';
    return '◆';
  }

  const SLIDE_PT_STEPS = [10, 12, 14, 16, 18, 20, 24, 28, 32, 36, 44, 54, 72];

  const slidesMiniToolbar = $derived.by<ContextMenuMiniToolbar | null>(() => {
    const el = selectedEl;
    if (!el || (el.kind !== 'text' && el.kind !== 'shape')) return null;
    const isShape = el.kind === 'shape';
    return {
      mode: 'slides',
      fontFamily: el.font_family || 'Segoe UI',
      fontSize: el.font_size || (isShape ? 16 : 20),
      bold: Boolean(el.bold),
      italic: Boolean(el.italic),
      underline: Boolean(el.underline),
      textColor: isShape ? (el.text_color || '#f8fafc') : (el.color || activeTheme.ink),
      highlightColor: isShape ? (el.fill || activeTheme.surface) : (el.bg_color || '#fde047'),
      align: el.align || 'left',
      bullets: Boolean(el.bullets),
      formatPainterActive,
      onFontFamily: (f) => handleUpdateElement(el.id, { font_family: f }, true),
      onFontSize: (sz) => handleUpdateElement(el.id, { font_size: sz }, true),
      onStepFontSize: (delta) => {
        const cur = el.font_size || (isShape ? 16 : 20);
        let idx = SLIDE_PT_STEPS.findIndex((v) => v >= cur);
        if (idx < 0) idx = SLIDE_PT_STEPS.length - 1;
        const next = SLIDE_PT_STEPS[Math.max(0, Math.min(SLIDE_PT_STEPS.length - 1, idx + delta))];
        handleUpdateElement(el.id, { font_size: next }, true);
      },
      onFormatPainter: toggleFormatPainter,
      onBold: () => handleUpdateElement(el.id, { bold: !el.bold }, true),
      onItalic: () => handleUpdateElement(el.id, { italic: !el.italic }, true),
      onUnderline: () => handleUpdateElement(el.id, { underline: !el.underline }, true),
      onHighlightColor: (hex) =>
        handleUpdateElement(el.id, isShape ? { fill: hex } : { bg_color: hex }, true),
      onTextColor: (hex) =>
        handleUpdateElement(el.id, isShape ? { text_color: hex } : { color: hex }, true),
      onAlign: (align) => handleUpdateElement(el.id, { align }, true),
      onBullets: () => handleUpdateElement(el.id, { bullets: !el.bullets }, true),
      onDuplicate: () => duplicateElementIds(selectedElIds.length > 0 ? selectedElIds : [el.id])
    };
  });

  function handleSlideStageContextMenu(e: MouseEvent) {
    if (!activeSlide || sorterMode) return;
    e.preventDefault();
    e.stopPropagation();

    const target = e.target as HTMLElement | null;
    const elNode = target?.closest('.slide-el') as HTMLElement | null;
    const stageNode = elNode?.closest('.slide-stage') as HTMLElement | null;

    // 1. Right-click on a Slide Element
    if (elNode && stageNode) {
      const domNodes = Array.from(stageNode.querySelectorAll<HTMLElement>(':scope > .slide-el'));
      const domIdx = domNodes.indexOf(elNode);
      const ordered = [...(activeSlide.elements ?? [])].sort((a, b) => (a.z ?? 0) - (b.z ?? 0));
      const hitEl = domIdx >= 0 ? ordered[domIdx] : null;

      if (hitEl) {
        if (!selectedElIds.includes(hitEl.id) && selectedElId !== hitEl.id) {
          handleSelectElement(hitEl.id, false);
        }
        const selCount = selectedElIds.length > 0 ? selectedElIds.length : 1;
        const inGroup = Boolean(findGroupKeyForElement(hitEl.id));
        const activeAnim = resolveElementAnim(hitEl, deckMeta);

        const items: ContextMenuItem[] = [
          { icon: '✂', label: 'Cut', shortcut: 'Ctrl+X', action: cutSelectedElements },
          { icon: '⧉', label: 'Copy', shortcut: 'Ctrl+C', action: copySelectedElements },
          { icon: '📋', label: 'Paste', shortcut: 'Ctrl+V', disabled: clipboardEls.length === 0, action: pasteClipboardElements },
          {
            icon: '⊕',
            label: 'Duplicate',
            shortcut: 'Ctrl+D',
            action: () => duplicateElementIds(selectedElIds.length > 0 ? selectedElIds : [hitEl.id])
          },
          { type: 'divider' },
          {
            icon: '◰',
            label: 'Order',
            children: [
              { icon: '⇈', label: 'Bring to Front', action: () => arrangeSelected('front') },
              { icon: '↑', label: 'Bring Forward', action: () => arrangeSelected('forward') },
              { icon: '↓', label: 'Send Backward', action: () => arrangeSelected('backward') },
              { icon: '⇊', label: 'Send to Back', action: () => arrangeSelected('back') }
            ]
          },
          {
            icon: '⊞',
            label: 'Align',
            children: [
              { icon: '⇤', label: 'Align Left', action: () => arrangeSelected('left') },
              { icon: '↔', label: 'Align Center', action: () => arrangeSelected('center') },
              { icon: '⇥', label: 'Align Right', action: () => arrangeSelected('right') },
              { type: 'divider' },
              { icon: '⇡', label: 'Align Top', action: () => arrangeSelected('top') },
              { icon: '↕', label: 'Align Middle', action: () => arrangeSelected('middle') },
              { icon: '⇣', label: 'Align Bottom', action: () => arrangeSelected('bottom') },
              { type: 'divider' },
              { icon: '⇿', label: 'Distribute Horizontally', disabled: selCount < 3, action: () => arrangeSelected('dist_h') },
              { icon: '⇳', label: 'Distribute Vertically', disabled: selCount < 3, action: () => arrangeSelected('dist_v') }
            ]
          },
          {
            icon: '⬚',
            label: inGroup ? 'Ungroup' : 'Group',
            disabled: !inGroup && selCount < 2,
            action: () => (inGroup ? ungroupSelectedElements() : groupSelectedElements())
          },
          {
            icon: hitEl.locked ? '🔓' : '🔒',
            label: hitEl.locked ? 'Unlock' : 'Lock',
            action: () => handleUpdateElement(hitEl.id, { locked: !hitEl.locked }, true)
          }
        ];

        if (hitEl.kind === 'image') {
          items.push({
            icon: '✂',
            label: 'Crop Image…',
            disabled: !hitEl.filename,
            action: () => (showCropModal = true)
          });
        }
        if (hitEl.kind === 'text' || hitEl.kind === 'shape') {
          items.push({
            icon: '✎',
            label: 'Edit Text',
            action: () => {
              sidebarTab = 'format';
              setTimeout(() => propTextAreaEl?.focus(), 30);
            }
          });
        }

        items.push(
          {
            icon: '✦',
            label: 'Add Animation',
            children: [
              ...ANIM_PRESETS.map((p) => ({
                icon: p.icon,
                label: p.label,
                checked: activeAnim.preset === p.id,
                action: () => updateElementAnim(hitEl.id, { preset: p.id as ExtendedAnimPreset })
              })),
              { type: 'divider' as const },
              {
                icon: '▶',
                label: 'Open Animations Ribbon…',
                action: () => (ribbonTab = 'animations')
              }
            ]
          },
          { type: 'divider' },
          { icon: '🗑', label: 'Delete', shortcut: 'Del', danger: true, action: deleteSelectedElement }
        );

        ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
        return;
      }
    }

    // 2. Right-click on Blank Slide Canvas
    const blankItems: ContextMenuItem[] = [
      { icon: '📋', label: 'Paste', shortcut: 'Ctrl+V', disabled: clipboardEls.length === 0, action: pasteClipboardElements },
      { type: 'divider' },
      { icon: '＋', label: 'New Slide', action: () => addSlide('title_body') },
      { icon: '❐', label: 'Duplicate Slide', action: duplicateActiveSlide },
      {
        icon: '▤',
        label: 'Change Layout',
        children: LAYOUT_SWITCHER_OPTIONS.map((opt) => ({
          icon: opt.icon,
          label: opt.label,
          action: () => applyLayoutToActiveSlide(opt.id)
        }))
      },
      { type: 'divider' },
      { icon: '🎨', label: 'Background / Palette', action: () => (ribbonTab = 'design') },
      {
        icon: '⌖',
        label: 'Reset Guides',
        action: () => {
          snapToGrid = false;
          showGuides = false;
          showRulers = false;
          onNotify('Reset grid, guides & rulers.');
        }
      },
      {
        icon: '📝',
        label: 'Speaker Notes',
        checked: notesExpanded,
        action: () => (notesExpanded = !notesExpanded)
      }
    ];
    ctxMenu = { open: true, x: e.clientX, y: e.clientY, items: blankItems };
  }

  function handleSlideThumbContextMenu(e: MouseEvent, idx: number) {
    const slideItem = slides[idx];
    if (!slideItem) return;
    e.preventDefault();
    e.stopPropagation();

    if (!selectedSlideIds.includes(slideItem.id)) {
      selectedSlideIds = [slideItem.id];
      activeSlideIdx = idx;
      lastClickedSlideIdx = idx;
    }
    const selIndices = getSelectedSlideIndices();
    const multiCount = selIndices.length;
    const isMulti = multiCount > 1;
    const allHidden = selIndices.every((i) => Boolean(slides[i]?.hidden));

    const items: ContextMenuItem[] = [
      {
        icon: '＋',
        label: 'New Slide After',
        action: () => {
          activeSlideIdx = selIndices[selIndices.length - 1];
          addSlide('title_body');
        }
      },
      {
        icon: '❐',
        label: isMulti ? `Duplicate ${multiCount} Slides` : 'Duplicate Slide',
        action: () => duplicateSelectedSlides()
      },
      {
        icon: '§',
        label: sectionByStartSlideId.has(slideItem.id) ? 'Remove Section Divider' : 'Add Section Before',
        action: () => {
          const existing = sectionByStartSlideId.get(slideItem.id);
          if (existing) removeSection(existing.id);
          else addSectionAtSlide(slideItem.id);
        }
      },
      { type: 'divider' },
      { icon: '↑', label: 'Move Up', disabled: isMulti || idx === 0, action: () => moveSlide(idx, -1) },
      { icon: '↓', label: 'Move Down', disabled: isMulti || idx >= slides.length - 1, action: () => moveSlide(idx, 1) },
      {
        icon: allHidden ? '👁' : '⊘',
        label: isMulti ? (allHidden ? `Show ${multiCount} Slides` : `Hide ${multiCount} Slides`) : slideItem.hidden ? 'Show Slide' : 'Hide Slide',
        action: () => {
          pushUndoSnapshot();
          const set = new Set(selIndices);
          const nextHidden = !allHidden;
          slides = slides.map((sl, i) => (set.has(i) ? { ...sl, hidden: nextHidden } : sl));
          scheduleSave();
        }
      },
      { type: 'divider' },
      {
        icon: '🗑',
        label: isMulti ? `Delete ${multiCount} Slides` : 'Delete Slide',
        disabled: slides.length - multiCount < 1,
        danger: true,
        action: () => deleteSelectedSlides()
      }
    ];
    ctxMenu = { open: true, x: e.clientX, y: e.clientY, items };
  }

  function handleMoveGroup(deltas: Record<string, { x: number; y: number }>, commit = false) {
    if (!activeSlide) return;
    if (commit) {
      pushUndoSnapshot();
      scheduleSave();
      return;
    }
    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) => {
              if (!deltas[el.id]) return el;
              const nx = snapToGrid ? snapCoord(deltas[el.id].x, el.w) : deltas[el.id].x;
              const ny = snapToGrid ? snapCoord(deltas[el.id].y, el.h) : deltas[el.id].y;
              return { ...el, x: nx, y: ny };
            })
          }
        : s
    );
  }

  function copySelectedElements() {
    if (!activeSlide) return;
    const ids = new Set(selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : []);
    if (ids.size === 0) return;
    clipboardEls = JSON.parse(JSON.stringify((activeSlide.elements ?? []).filter((e) => ids.has(e.id))));
    onNotify(`Copied ${clipboardEls.length} object${clipboardEls.length === 1 ? '' : 's'}.`);
  }

  function pasteClipboardElements() {
    if (!activeSlide || clipboardEls.length === 0) return;
    pushUndoSnapshot();
    let maxZ = Math.max(0, ...(activeSlide.elements ?? []).map((e) => e.z ?? 0));
    const clones: SlideElement[] = clipboardEls.map((el) => {
      maxZ += 1;
      return {
        ...JSON.parse(JSON.stringify(el)),
        id: uid('el'),
        x: Number(Math.min(86, el.x + 3).toFixed(2)),
        y: Number(Math.min(86, el.y + 3).toFixed(2)),
        z: maxZ
      };
    });
    slides = slides.map((s, i) =>
      i === activeSlideIdx ? { ...s, elements: [...(s.elements ?? []), ...clones] } : s
    );
    selectedElIds = clones.map((c) => c.id);
    selectedElId = clones[clones.length - 1]?.id ?? null;
    scheduleSave();
  }

  function duplicateElementIds(idsToDup: string[]) {
    if (!activeSlide || idsToDup.length === 0) return;
    const set = new Set(idsToDup);
    clipboardEls = JSON.parse(JSON.stringify((activeSlide.elements ?? []).filter((e) => set.has(e.id))));
    pasteClipboardElements();
  }

  function nudgeSelected(dx: number, dy: number) {
    if (!activeSlide) return;
    const ids = new Set(selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : []);
    if (ids.size === 0) return;
    // Debounced undo snapshot: record once at the start of an arrow-key nudge burst
    if (!nudgeUndoTimer) {
      pushUndoSnapshot();
    } else {
      clearTimeout(nudgeUndoTimer);
    }
    nudgeUndoTimer = setTimeout(() => {
      nudgeUndoTimer = null;
    }, 500);

    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) =>
              ids.has(el.id) && !el.locked
                ? {
                    ...el,
                    x: Number(Math.max(-120, Math.min(220, el.x + dx)).toFixed(2)),
                    y: Number(Math.max(-120, Math.min(220, el.y + dy)).toFixed(2))
                  }
                : el
            )
          }
        : s
    );
    scheduleSave();
  }

  function insertSmartArt(preset: 'process' | 'timeline' | 'matrix' | 'cards' | 'kpi') {
    if (!activeSlide) return;
    pushUndoSnapshot();
    let z = Math.max(0, ...(activeSlide.elements ?? []).map((e) => e.z ?? 0));
    const batch: SlideElement[] = [];
    const pushEl = (partial: Omit<SlideElement, 'id' | 'z'>) => {
      z += 1;
      batch.push({ ...partial, id: uid('el'), z });
    };

    if (preset === 'process') {
      const steps = ['1. Discover', '2. Design', '3. Deliver'];
      steps.forEach((lbl, idx) => {
        pushEl({
          kind: 'shape',
          x: 6 + idx * 31,
          y: 34,
          w: 24,
          h: 28,
          rotation: 0,
          opacity: 1,
          locked: false,
          shadow: true,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 3,
          text: lbl,
          text_color: activeTheme.ink,
          font_size: 18
        });
        if (idx < 2) {
          pushEl({
            kind: 'shape',
            x: 30.8 + idx * 31,
            y: 44,
            w: 5.4,
            h: 8,
            rotation: 0,
            opacity: 1,
            locked: false,
            shape_kind: 'arrow',
            fill: activeTheme.accent,
            stroke: activeTheme.accent,
            stroke_width: 1,
            text: ''
          });
        }
      });
    } else if (preset === 'timeline') {
      pushEl({
        kind: 'shape',
        x: 8,
        y: 48,
        w: 84,
        h: 4,
        rotation: 0,
        opacity: 1,
        locked: false,
        shape_kind: 'line',
        fill: activeTheme.accent,
        stroke: activeTheme.accent,
        stroke_width: 3,
        text: ''
      });
      ['Q1 Launch', 'Q2 Growth', 'Q3 Scale', 'Q4 Global'].forEach((lbl, i) => {
        pushEl({
          kind: 'shape',
          x: 8 + i * 22,
          y: i % 2 === 0 ? 22 : 56,
          w: 19,
          h: 20,
          rotation: 0,
          opacity: 1,
          locked: false,
          shadow: true,
          shape_kind: 'badge',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 2,
          text: lbl,
          text_color: activeTheme.ink,
          font_size: 14
        });
      });
    } else if (preset === 'matrix') {
      const quads = [
        { x: 10, y: 18, lbl: 'High Impact · Quick Win' },
        { x: 52, y: 18, lbl: 'High Impact · Strategic' },
        { x: 10, y: 52, lbl: 'Low Impact · Fill-In' },
        { x: 52, y: 52, lbl: 'Low Impact · Defer' }
      ];
      quads.forEach((q) =>
        pushEl({
          kind: 'shape',
          x: q.x,
          y: q.y,
          w: 38,
          h: 30,
          rotation: 0,
          opacity: 1,
          locked: false,
          shadow: true,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 2,
          text: q.lbl,
          text_color: activeTheme.ink,
          font_size: 16
        })
      );
    } else if (preset === 'cards') {
      ['Speed\nInstant local engine', 'Privacy\n100% offline SQLite', 'Control\nNative .pptx export'].forEach((lbl, i) =>
        pushEl({
          kind: 'shape',
          x: 6 + i * 30.5,
          y: 26,
          w: 27,
          h: 48,
          rotation: 0,
          opacity: 1,
          locked: false,
          shadow: true,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 2,
          text: lbl,
          text_color: activeTheme.ink,
          font_size: 17
        })
      );
    } else {
      ['99.9%\nUptime', '0 GB\nCloud Cost', '6x\nFaster'].forEach((lbl, i) =>
        pushEl({
          kind: 'shape',
          x: 7 + i * 30,
          y: 30,
          w: 26,
          h: 36,
          rotation: 0,
          opacity: 1,
          locked: false,
          shadow: true,
          shape_kind: 'rounded',
          fill: activeTheme.surface,
          stroke: activeTheme.accent,
          stroke_width: 3,
          text: lbl,
          text_color: activeTheme.accent,
          font_size: 24
        })
      );
    }

    slides = slides.map((s, i) =>
      i === activeSlideIdx ? { ...s, elements: [...(s.elements ?? []), ...batch] } : s
    );
    selectedElIds = batch.map((b) => b.id);
    selectedElId = batch[0]?.id ?? null;
    scheduleSave();
    onNotify(`Inserted SmartArt (${preset}).`);
  }

  function reorderSlideDrag(fromIdx: number, toIdx: number) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= slides.length || toIdx >= slides.length) return;
    pushUndoSnapshot();
    const next = [...slides];
    const [moved] = next.splice(fromIdx, 1);
    next.splice(toIdx, 0, moved);
    slides = next;
    activeSlideIdx = toIdx;
    scheduleSave();
  }

  function arrangeSelected(action: ArrangeAction) {
    if (!activeSlide) return;
    const els = activeSlide.elements ?? [];
    const selSet = new Set(selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : []);
    const targets = els.filter((e) => selSet.has(e.id) && !e.locked);

    // Layering (Bring to Front, Bring Forward, Send Backward, Send to Back)
    if (action === 'front' || action === 'back' || action === 'forward' || action === 'backward') {
      if (!selectedEl) return;
      const sorted = [...els].sort((a, b) => (a.z ?? 0) - (b.z ?? 0));
      const idx = sorted.findIndex((e) => e.id === selectedEl.id);
      if (idx === -1) return;
      if (action === 'front') {
        const maxZ = Math.max(0, ...els.map((e) => e.z ?? 0));
        handleUpdateElement(selectedEl.id, { z: maxZ + 1 }, true);
      } else if (action === 'back') {
        const minZ = Math.min(1, ...els.map((e) => e.z ?? 1));
        handleUpdateElement(selectedEl.id, { z: Math.max(0, minZ - 1) }, true);
      } else if (action === 'forward' && idx < sorted.length - 1) {
        pushUndoSnapshot();
        const above = sorted[idx + 1];
        const curZ = selectedEl.z ?? idx;
        const aboveZ = above.z ?? idx + 1;
        const nextCurZ = aboveZ >= curZ ? aboveZ + 1 : curZ + 1;
        slides = slides.map((s, i) =>
          i === activeSlideIdx
            ? {
                ...s,
                elements: (s.elements ?? []).map((e) =>
                  e.id === selectedEl.id ? { ...e, z: nextCurZ } : e.id === above.id ? { ...e, z: curZ } : e
                )
              }
            : s
        );
        scheduleSave();
      } else if (action === 'backward' && idx > 0) {
        pushUndoSnapshot();
        const below = sorted[idx - 1];
        const curZ = selectedEl.z ?? idx;
        const belowZ = below.z ?? idx - 1;
        const nextCurZ = Math.max(0, belowZ <= curZ ? belowZ - 1 : curZ - 1);
        slides = slides.map((s, i) =>
          i === activeSlideIdx
            ? {
                ...s,
                elements: (s.elements ?? []).map((e) =>
                  e.id === selectedEl.id ? { ...e, z: nextCurZ } : e.id === below.id ? { ...e, z: curZ } : e
                )
              }
            : s
        );
        scheduleSave();
      }
      return;
    }

    // Distribute Horizontally / Vertically (3+ selected objects, or all unlocked on slide)
    if (action === 'dist_h' || action === 'dist_v') {
      const pool = targets.length >= 3 ? targets : els.filter((e) => !e.locked);
      if (pool.length < 3) {
        onNotify('Select at least 3 objects to distribute evenly.');
        return;
      }
      pushUndoSnapshot();
      const sorted = [...pool].sort((a, b) => (action === 'dist_h' ? a.x - b.x : a.y - b.y));
      const first = sorted[0];
      const last = sorted[sorted.length - 1];
      const updates: Record<string, { x?: number; y?: number }> = {};

      if (action === 'dist_h') {
        const totalSpan = last.x + last.w - first.x;
        const totalW = sorted.reduce((acc, el) => acc + el.w, 0);
        const gap = (totalSpan - totalW) / (sorted.length - 1);
        let cursor = first.x;
        for (const el of sorted) {
          updates[el.id] = { x: Number(cursor.toFixed(2)) };
          cursor += el.w + gap;
        }
      } else {
        const totalSpan = last.y + last.h - first.y;
        const totalH = sorted.reduce((acc, el) => acc + el.h, 0);
        const gap = (totalSpan - totalH) / (sorted.length - 1);
        let cursor = first.y;
        for (const el of sorted) {
          updates[el.id] = { y: Number(cursor.toFixed(2)) };
          cursor += el.h + gap;
        }
      }

      slides = slides.map((s, i) =>
        i === activeSlideIdx
          ? {
              ...s,
              elements: (s.elements ?? []).map((el) => (updates[el.id] ? { ...el, ...updates[el.id] } : el))
            }
          : s
      );
      scheduleSave();
      onNotify(action === 'dist_h' ? 'Distributed horizontally.' : 'Distributed vertically.');
      return;
    }

    if (targets.length === 0) return;

    // Single selection aligns to slide canvas; multi-selection aligns relative to selection bounding box
    const multi = targets.length > 1;
    const minX = multi ? Math.min(...targets.map((e) => e.x)) : 4;
    const maxX = multi ? Math.max(...targets.map((e) => e.x + e.w)) : 96;
    const midX = (minX + maxX) / 2;
    const minY = multi ? Math.min(...targets.map((e) => e.y)) : 4;
    const maxY = multi ? Math.max(...targets.map((e) => e.y + e.h)) : 96;
    const midY = (minY + maxY) / 2;

    pushUndoSnapshot();
    const tSet = new Set(targets.map((t) => t.id));
    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) => {
              if (!tSet.has(el.id)) return el;
              if (action === 'left') return { ...el, x: Number(minX.toFixed(2)) };
              if (action === 'center') return { ...el, x: Number((midX - el.w / 2).toFixed(2)) };
              if (action === 'right') return { ...el, x: Number((maxX - el.w).toFixed(2)) };
              if (action === 'top') return { ...el, y: Number(minY.toFixed(2)) };
              if (action === 'middle') return { ...el, y: Number((midY - el.h / 2).toFixed(2)) };
              if (action === 'bottom') return { ...el, y: Number((maxY - el.h).toFixed(2)) };
              return el;
            })
          }
        : s
    );
    scheduleSave();
  }

  // Table & Chart data mutators in Format Inspector
  function tableMutate(action: 'addRow' | 'delRow' | 'addCol' | 'delCol') {
    if (!selectedEl || selectedEl.kind !== 'table') return;
    const rows = (selectedEl.rows ?? [['A', 'B']]).map((r) => [...r]);
    if (action === 'addRow') {
      rows.push(Array(rows[0]?.length || 2).fill(''));
    } else if (action === 'delRow' && rows.length > 1) {
      rows.pop();
    } else if (action === 'addCol') {
      rows.forEach((r, idx) => r.push(idx === 0 ? 'Col' : ''));
    } else if (action === 'delCol' && (rows[0]?.length || 0) > 1) {
      rows.forEach((r) => r.pop());
    }
    handleUpdateElement(selectedEl.id, { rows }, true);
  }

  function chartUpdatePoint(idx: number, label: string, value: number) {
    if (!selectedEl || selectedEl.kind !== 'chart') return;
    const labels = [...(selectedEl.labels ?? [])];
    const values = [...(selectedEl.values ?? [])];
    labels[idx] = label;
    values[idx] = Number.isFinite(value) ? value : 0;
    handleUpdateElement(selectedEl.id, { labels, values }, true);
  }

  function chartAddPoint() {
    if (!selectedEl || selectedEl.kind !== 'chart') return;
    const labels = [...(selectedEl.labels ?? []), `P${(selectedEl.labels?.length || 0) + 1}`];
    const values = [...(selectedEl.values ?? []), 35];
    handleUpdateElement(selectedEl.id, { labels, values }, true);
  }

  function chartRemovePoint(idx: number) {
    if (!selectedEl || selectedEl.kind !== 'chart') return;
    if ((selectedEl.labels?.length || 0) <= 2) return;
    const labels = (selectedEl.labels ?? []).filter((_, i) => i !== idx);
    const values = (selectedEl.values ?? []).filter((_, i) => i !== idx);
    handleUpdateElement(selectedEl.id, { labels, values }, true);
  }

  // ------------------------------------------------------------------
  // Grammar Proofread & 6-Language Translate
  // ------------------------------------------------------------------
  function activeSlideAllText(): string {
    if (!activeSlide) return '';
    const elTexts = (activeSlide.elements ?? [])
      .filter((e) => e.kind === 'text' || (e.kind === 'shape' && e.text))
      .map((e) => e.text || '');
    return [...elTexts, activeSlide.notes || ''].filter((s) => s.trim()).join('\n\n');
  }

  let findingTargetMap = $state<Record<string, { targetId: string; start: number; end: number }>>({});

  function slideGrammarCacheKey(s: SlideData): string {
    const elHash = (s.elements ?? [])
      .filter((e) => e.kind === 'text' || (e.kind === 'shape' && e.text))
      .map((e) => `${e.id}:${e.text || ''}`)
      .join('\u0001');
    return `${s.id}::${dialect}|${grammarRegister}|${ignoredKeys.join(',')}|${elHash}|${s.notes || ''}`;
  }

  async function runSlideGrammar(force = false) {
    const targetSlide = activeSlide;
    if (!targetSlide) {
      grammarResult = null;
      findingsByElement = {};
      findingTargetMap = {};
      return;
    }
    if (!force && (!showRightSidebar || sidebarTab !== 'grammar')) {
      return;
    }

    const cacheKey = slideGrammarCacheKey(targetSlide);
    if (!force) {
      const cached = slideGrammarCache.get(cacheKey);
      if (cached) {
        grammarResult = cached.result;
        findingsByElement = cached.findingsByElement;
        findingTargetMap = cached.targetMap;
        grammarMs = '0.1';
        return;
      }
    }

    const myRun = ++grammarRunId;
    const t0 = performance.now();
    try {
      const combined = activeSlideAllText();
      const textEls = (targetSlide.elements ?? []).filter(
        (el) => (el.kind === 'text' || el.kind === 'shape') && Boolean(el.text?.trim())
      );
      const hasNotes = Boolean(targetSlide.notes?.trim());

      // Run all grammar checks concurrently via Promise.all instead of sequential awaits
      const [baseRes, elResults, notesRes] = await Promise.all([
        checkGrammar(combined, dialect, grammarRegister),
        Promise.all(textEls.map((el) => checkGrammar(el.text || '', dialect, grammarRegister))),
        hasNotes ? checkGrammar(targetSlide.notes || '', dialect, grammarRegister) : Promise.resolve(null)
      ]);

      // Discard stale in-flight check if the user switched slides or edited text
      if (myRun !== grammarRunId) return;

      const ignored = new Set(ignoredKeys);
      const nextMap: Record<string, GrammarFinding[]> = {};
      const nextTargetMap: Record<string, { targetId: string; start: number; end: number }> = {};
      const aggregated: GrammarFinding[] = [];

      textEls.forEach((el, idx) => {
        const rEl = elResults[idx];
        const filtered = rEl.findings.filter(
          (f) => !ignored.has(`${f.rule_id}::${f.original.toLowerCase()}`)
        );
        if (filtered.length > 0 && el.kind === 'text') {
          nextMap[el.id] = filtered;
        }
        for (const f of filtered) {
          const scopedId = `${el.id}::${f.id}`;
          nextTargetMap[scopedId] = { targetId: el.id, start: f.start, end: f.end };
          aggregated.push({ ...f, id: scopedId });
        }
      });

      if (notesRes) {
        const filteredNotes = notesRes.findings.filter(
          (f) => !ignored.has(`${f.rule_id}::${f.original.toLowerCase()}`)
        );
        for (const f of filteredNotes) {
          const scopedId = `__notes__::${f.id}`;
          nextTargetMap[scopedId] = { targetId: '__notes__', start: f.start, end: f.end };
          aggregated.push({ ...f, id: scopedId });
        }
      }

      const counts = {
        spelling: aggregated.filter((f) => f.category === 'spelling').length,
        grammar: aggregated.filter((f) => f.category === 'grammar').length,
        style: aggregated.filter((f) => f.category === 'style').length,
        dialect: aggregated.filter((f) => f.category === 'dialect').length,
        total: aggregated.length
      };
      const group_counts = {
        all: aggregated.length,
        grammar: aggregated.filter((f) => f.ui_group === 'grammar').length,
        clarity: aggregated.filter((f) => f.ui_group === 'clarity').length,
        delivery: aggregated.filter((f) => f.ui_group === 'delivery').length,
        dialect: aggregated.filter((f) => f.ui_group === 'dialect').length
      };

      const finalResult: GrammarCheckResult = {
        ...baseRes,
        findings: aggregated,
        counts,
        group_counts
      };

      if (slideGrammarCache.size >= 60) {
        const oldestKey = slideGrammarCache.keys().next().value;
        if (oldestKey) slideGrammarCache.delete(oldestKey);
      }
      slideGrammarCache.set(cacheKey, {
        result: finalResult,
        findingsByElement: nextMap,
        targetMap: nextTargetMap
      });

      grammarResult = finalResult;
      findingsByElement = nextMap;
      findingTargetMap = nextTargetMap;
      grammarMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch {
      // keep existing state
    }
  }

  function scheduleGrammarCheck() {
    if (grammarTimer) clearTimeout(grammarTimer);
    if (!showRightSidebar || sidebarTab !== 'grammar') return;
    grammarTimer = setTimeout(() => {
      void runSlideGrammar();
    }, 350);
  }

  function applyGrammarFixOnSlide(finding: GrammarFinding, replacement: string, targetElementId?: string) {
    if (!activeSlide) return;
    const mapped = targetElementId
      ? { targetId: targetElementId, start: finding.start, end: finding.end }
      : findingTargetMap[finding.id];
    if (!mapped) return;

    pushUndoSnapshot();
    slides = slides.map((s, idx) => {
      if (idx !== activeSlideIdx) return s;
      if (mapped.targetId === '__notes__') {
        const src = s.notes ?? '';
        if (mapped.start >= 0 && mapped.end <= src.length && src.slice(mapped.start, mapped.end) === finding.original) {
          return {
            ...s,
            notes: src.slice(0, mapped.start) + replacement + src.slice(mapped.end)
          };
        }
        return s;
      }
      const nextEls = (s.elements ?? []).map((el) => {
        if (el.id !== mapped.targetId || !el.text) return el;
        if (mapped.start >= 0 && mapped.end <= el.text.length && el.text.slice(mapped.start, mapped.end) === finding.original) {
          return {
            ...el,
            text: el.text.slice(0, mapped.start) + replacement + el.text.slice(mapped.end)
          };
        }
        return el;
      });
      return { ...s, elements: nextEls };
    });
    hoveredFinding = null;
    scheduleSave();
    void runSlideGrammar();
  }

  function dismissGrammarFinding(finding: GrammarFinding) {
    const key = `${finding.rule_id}::${finding.original.toLowerCase()}`;
    if (!ignoredKeys.includes(key)) ignoredKeys = [...ignoredKeys, key];
    hoveredFinding = null;
    void runSlideGrammar();
  }

  async function addWordToDict(finding: GrammarFinding) {
    try {
      await addPersonalDictionaryWord(finding.original);
      hoveredFinding = null;
      await runSlideGrammar();
      onNotify(`Added "${finding.original}" to personal dictionary.`);
    } catch {
      onNotify('Failed to save word to dictionary.');
    }
  }

  async function handleConvertSlideDialect(target: DialectCode) {
    if (!activeSlide) return;
    pushUndoSnapshot();
    dialect = target;
    let totalChanges = 0;
    const nextEls: SlideElement[] = [];
    for (const el of activeSlide.elements ?? []) {
      if (el.kind === 'text' && el.text?.trim()) {
        const res = await convertDialect(el.text, target);
        totalChanges += res.change_count;
        nextEls.push({ ...el, text: res.converted_text });
      } else {
        nextEls.push(el);
      }
    }
    let nextNotes = activeSlide.notes;
    if (nextNotes.trim()) {
      const rn = await convertDialect(nextNotes, target);
      totalChanges += rn.change_count;
      nextNotes = rn.converted_text;
    }
    slides = slides.map((s, i) => (i === activeSlideIdx ? { ...s, elements: nextEls, notes: nextNotes } : s));
    scheduleSave();
    await runSlideGrammar();
    onNotify(totalChanges > 0 ? `Converted ${totalChanges} words to ${target}.` : `Slide already matches ${target}.`);
  }

  async function runSlideTranslate() {
    const sourceText = activeSlideAllText().trim();
    if (!sourceText) {
      trResult = null;
      return;
    }
    const t0 = performance.now();
    try {
      trResult = await translateOffline(sourceText, trSource, trTarget);
      trMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch {
      onNotify('Translation failed.');
    }
  }

  function handleOptInAiRewrite() {
    const text = activeSlideAllText().trim();
    if (!text) {
      onNotify('Add text to this slide before asking Juno AI.');
      return;
    }
    onAskAi(
      `Tighten and elevate Slide ${activeSlideIdx + 1} of "${deckTitle}" (${dialect}) for executive clarity:\n\n${text}`
    );
  }

  // ------------------------------------------------------------------
  // Pro Presenter Mode (Timer, Transitions, Laser Pointer, Ink Pen)
  // ------------------------------------------------------------------
  function findNextVisibleSlideIdx(fromIdx: number, dir: 1 | -1): number | null {
    if (activeCustomShow && activeCustomShow.slideIds.length > 0) {
      const orderedIndices = activeCustomShow.slideIds
        .map((id) => slides.findIndex((s) => s.id === id))
        .filter((idx) => idx >= 0);
      if (orderedIndices.length === 0) return null;
      const curPos = orderedIndices.indexOf(fromIdx);
      const nextPos = curPos >= 0 ? curPos + dir : 0;
      if (nextPos >= 0 && nextPos < orderedIndices.length) {
        return orderedIndices[nextPos];
      }
      return null;
    }
    let i = fromIdx + dir;
    while (i >= 0 && i < slides.length) {
      if (!slides[i].hidden) return i;
      i += dir;
    }
    return null;
  }

  function recordCurrentSlideRehearsalTime() {
    if (!rehearsing || !activeSlide || slideSeconds <= 0) return;
    rehearsalDraftTimings = {
      ...rehearsalDraftTimings,
      [activeSlide.id]: (rehearsalDraftTimings[activeSlide.id] ?? 0) + slideSeconds
    };
  }

  function clearJumpBuffer() {
    jumpBuffer = '';
    if (jumpBufferTimer) {
      clearTimeout(jumpBufferTimer);
      jumpBufferTimer = null;
    }
  }

  function jumpToPresenterSlide(idx: number) {
    if (idx < 0 || idx >= slides.length) return;
    recordCurrentSlideRehearsalTime();
    const fromSlide = slides[activeSlideIdx];
    const toSlide = slides[idx];
    const changed = idx !== activeSlideIdx;
    syncPresentStageRect();
    activeSlideIdx = idx;
    revealStep = 0;
    slideSeconds = 0;
    showPresenterGrid = false;
    presenterOverlayRef?.clearInk();
    clearHighlighterCanvas();
    if (changed && fromSlide && toSlide && (toSlide as unknown as ExtSlideData).transition === 'morph') {
      triggerMorphTransition(fromSlide, toSlide, 'present');
    }
  }

  function startPresenter(fromStart: boolean, cockpit = false, rehearse = false, customShow: SlideCustomShow | null = null) {
    clearPreviewTimers();
    clearJumpBuffer();
    previewRevealStep = null;
    activeCustomShow = customShow;
    if (customShow && customShow.slideIds.length > 0) {
      const firstIdx = slides.findIndex((s) => s.id === customShow.slideIds[0]);
      activeSlideIdx = firstIdx >= 0 ? firstIdx : 0;
    } else if (fromStart) {
      const firstVis = slides.findIndex((s) => !s.hidden);
      activeSlideIdx = firstVis >= 0 ? firstVis : 0;
    }
    presenting = true;
    presenterCockpit = cockpit;
    rehearsing = rehearse;
    rehearsalDraftTimings = {};
    rehearsalSummary = null;
    showPresenterGrid = false;
    screenBlank = 'none';
    revealStep = 0;
    laserMode = false;
    inkMode = false;
    highlighterMode = false;
    spotlightMode = false;
    magnifyMode = false;
    presentSeconds = 0;
    slideSeconds = 0;
    timerPaused = false;
    if (presentTimerHandle) clearInterval(presentTimerHandle);
    presentTimerHandle = setInterval(() => {
      if (timerPaused) return;
      presentSeconds += 1;
      slideSeconds += 1;
      if (
        !rehearsing &&
        !inkMode &&
        !highlighterMode &&
        !spotlightMode &&
        !magnifyMode &&
        !showPresenterGrid &&
        screenBlank === 'none' &&
        !fullSizeWebElId &&
        activeSlide
      ) {
        const autoSec = deckMeta.useRehearsedTimings
          ? (deckMeta.slideTimings?.[activeSlide.id] ?? 0)
          : (deckMeta.autoAdvanceBySlide?.[activeSlide.id] ?? 0);
        if (autoSec > 0 && slideSeconds >= autoSec) {
          presenterAdvance();
        }
      }
    }, 1000);
  }

  function presenterAdvance() {
    if (fullSizeWebElId) return;
    if (screenBlank !== 'none') {
      screenBlank = 'none';
      return;
    }
    if (revealStep < maxBuildStepOnSlide) {
      revealStep += 1;
      return;
    }
    let nxt = findNextVisibleSlideIdx(activeSlideIdx, 1);
    if (nxt === null && deckMeta.loopContinuously) {
      const firstVis = slides.findIndex((s) => !s.hidden);
      if (firstVis >= 0) nxt = firstVis;
    }
    if (nxt !== null) {
      recordCurrentSlideRehearsalTime();
      const fromSlide = slides[activeSlideIdx];
      const toSlide = slides[nxt];
      const changed = nxt !== activeSlideIdx;
      syncPresentStageRect();
      activeSlideIdx = nxt;
      revealStep = 0;
      slideSeconds = 0;
      presenterOverlayRef?.clearInk();
      clearHighlighterCanvas();
      if (changed && fromSlide && toSlide && (toSlide as unknown as ExtSlideData).transition === 'morph') {
        triggerMorphTransition(fromSlide, toSlide, 'present');
      }
    }
  }

  function presenterRetreat() {
    if (fullSizeWebElId) return;
    if (revealStep > 0) {
      revealStep -= 1;
      return;
    }
    const prev = findNextVisibleSlideIdx(activeSlideIdx, -1);
    if (prev !== null) {
      recordCurrentSlideRehearsalTime();
      const fromSlide = slides[activeSlideIdx];
      const toSlide = slides[prev];
      syncPresentStageRect();
      activeSlideIdx = prev;
      revealStep = 99;
      slideSeconds = 0;
      presenterOverlayRef?.clearInk();
      clearHighlighterCanvas();
      if (fromSlide && toSlide && (fromSlide as unknown as ExtSlideData).transition === 'morph') {
        triggerMorphTransition(fromSlide, toSlide, 'present');
      }
    }
  }

  function stopPresenter() {
    const wasRehearsing = rehearsing;
    if (wasRehearsing) {
      recordCurrentSlideRehearsalTime();
      rehearsalSummary = {
        totalSec: presentSeconds,
        targetSec: Math.round((deckMeta.targetTalkMinutes ?? 0) * 60),
        timings: { ...rehearsalDraftTimings }
      };
    }
    presenting = false;
    presenterCockpit = false;
    rehearsing = false;
    activeCustomShow = null;
    showPresenterGrid = false;
    screenBlank = 'none';
    laserMode = false;
    inkMode = false;
    highlighterMode = false;
    spotlightMode = false;
    magnifyMode = false;
    slideSeconds = 0;
    clearJumpBuffer();
    clearHighlighterCanvas();
    fullSizeWebElId = null;
    morphOverlay = null;
    if (morphClearTimer) {
      clearTimeout(morphClearTimer);
      morphClearTimer = null;
    }
    if (presentTimerHandle) {
      clearInterval(presentTimerHandle);
      presentTimerHandle = null;
    }
  }

  function handleKeydown(e: KeyboardEvent) {
    if (presenting) {
      if (e.key === 'Escape') {
        if (fullSizeWebElId) {
          fullSizeWebElId = null;
        } else if (jumpBuffer) {
          clearJumpBuffer();
        } else if (spotlightMode) {
          spotlightMode = false;
        } else if (magnifyMode) {
          magnifyMode = false;
        } else if (showPresenterGrid) {
          showPresenterGrid = false;
        } else if (screenBlank !== 'none') {
          screenBlank = 'none';
        } else {
          stopPresenter();
        }
      } else if (fullSizeWebElId) {
        return;
      } else if (!e.ctrlKey && !e.metaKey && !e.altKey && /^[0-9]$/.test(e.key)) {
        e.preventDefault();
        jumpBuffer = (jumpBuffer + e.key).slice(0, 3);
        if (jumpBufferTimer) clearTimeout(jumpBufferTimer);
        jumpBufferTimer = setTimeout(() => {
          jumpBuffer = '';
          jumpBufferTimer = null;
        }, 1500);
      } else if (e.key === 'Backspace' && jumpBuffer) {
        e.preventDefault();
        jumpBuffer = jumpBuffer.slice(0, -1);
      } else if (e.key === 'Enter' && jumpBuffer) {
        e.preventDefault();
        const num = Number.parseInt(jumpBuffer, 10);
        clearJumpBuffer();
        if (Number.isFinite(num) && slides.length > 0) {
          const targetIdx = Math.max(0, Math.min(slides.length - 1, num - 1));
          jumpToPresenterSlide(targetIdx);
        }
      } else if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {
        e.preventDefault();
        presenterAdvance();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        e.preventDefault();
        presenterRetreat();
      } else if (e.key.toLowerCase() === 'l') {
        laserMode = !laserMode;
        if (laserMode) {
          inkMode = false;
          highlighterMode = false;
          spotlightMode = false;
          magnifyMode = false;
        }
      } else if (e.key.toLowerCase() === 'p') {
        inkMode = !inkMode;
        if (inkMode) {
          laserMode = false;
          highlighterMode = false;
          spotlightMode = false;
          magnifyMode = false;
        }
      } else if (e.key.toLowerCase() === 'h') {
        highlighterMode = !highlighterMode;
        if (highlighterMode) {
          laserMode = false;
          inkMode = false;
          spotlightMode = false;
          magnifyMode = false;
        }
      } else if (e.key.toLowerCase() === 's') {
        spotlightMode = !spotlightMode;
        if (spotlightMode) {
          laserMode = false;
          inkMode = false;
          highlighterMode = false;
          magnifyMode = false;
        }
      } else if (e.key.toLowerCase() === 'z') {
        magnifyMode = !magnifyMode;
        if (magnifyMode) {
          laserMode = false;
          inkMode = false;
          highlighterMode = false;
          spotlightMode = false;
        }
      } else if (e.key.toLowerCase() === 'c') {
        presenterOverlayRef?.clearInk();
        clearHighlighterCanvas();
      } else if (e.key.toLowerCase() === 'n') {
        presenterCockpit = !presenterCockpit;
      } else if (e.key.toLowerCase() === 'g') {
        showPresenterGrid = !showPresenterGrid;
      } else if (e.key.toLowerCase() === 'b') {
        screenBlank = screenBlank === 'black' ? 'none' : 'black';
      } else if (e.key.toLowerCase() === 'w') {
        screenBlank = screenBlank === 'white' ? 'none' : 'white';
      }
      return;
    }

    const targetEl = e.target as HTMLElement | null;
    const tag = targetEl?.tagName;
    const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(targetEl?.isContentEditable);
    if (typing) return;

    if (e.key === 'Escape' && connectorTool) {
      e.preventDefault();
      connectorTool = null;
      return;
    }

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      if (e.shiftKey) handleRedo();
      else handleUndo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
      e.preventDefault();
      handleRedo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'x') {
      e.preventDefault();
      cutSelectedElements();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
      e.preventDefault();
      copySelectedElements();
    } else if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'f' || e.key.toLowerCase() === 'h')) {
      e.preventDefault();
      showDeckFindBar = true;
    } else if (e.key === '/' && !e.altKey) {
      e.preventDefault();
      openSlidesQuickInsert();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
      e.preventDefault();
      const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
      if (ids.length > 0) duplicateElementIds(ids);
      else duplicateSelectedSlides();
    } else if (e.key === 'Delete' || e.key === 'Backspace') {
      if (selectedElId || selectedElIds.length > 0) {
        e.preventDefault();
        deleteSelectedElement();
      } else if (selectedSlideIds.length > 0 && slides.length - selectedSlideIds.length >= 1) {
        e.preventDefault();
        deleteSelectedSlides();
      }
    } else if (!e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase() === 'f') {
      e.preventDefault();
      toggleFocusMode();
    } else if (e.key === 'ArrowLeft' && (selectedElId || selectedElIds.length > 0)) {
      e.preventDefault();
      nudgeSelected(e.shiftKey ? -2 : -0.5, 0);
    } else if (e.key === 'ArrowRight' && (selectedElId || selectedElIds.length > 0)) {
      e.preventDefault();
      nudgeSelected(e.shiftKey ? 2 : 0.5, 0);
    } else if (e.key === 'ArrowUp' && (selectedElId || selectedElIds.length > 0)) {
      e.preventDefault();
      nudgeSelected(0, e.shiftKey ? -2 : -0.5);
    } else if (e.key === 'ArrowDown' && (selectedElId || selectedElIds.length > 0)) {
      e.preventDefault();
      nudgeSelected(0, e.shiftKey ? 2 : 0.5);
    }
  }

  onMount(() => {
    void (async () => {
      try {
        const [dRes, gRes] = await Promise.all([listDecks(), getGallery()]);
        galleryItems = gRes.items;
        decks = dRes.decks;
        let pendingDeckId: number | null = null;
        try {
          const raw = sessionStorage.getItem('juno_open_deck_id');
          if (raw) {
            sessionStorage.removeItem('juno_open_deck_id');
            const parsed = Number(raw);
            if (Number.isFinite(parsed)) pendingDeckId = parsed;
          }
        } catch {
          // ignore
        }
        const targetDeck = pendingDeckId !== null ? decks.find((d) => d.id === pendingDeckId) : null;
        if (targetDeck) {
          selectDeck(targetDeck);
        } else if (decks.length > 0) {
          selectDeck(decks[0]);
        } else {
          await handleNewDeck();
        }
      } catch {
        onNotify('Could not load presentations from SQLite.');
      }
    })();
  });

  onDestroy(() => {
    clearPreviewTimers();
    window.removeEventListener('pointermove', onWebDragMove);
    window.removeEventListener('pointerup', onWebDragUp);
    if (morphClearTimer) clearTimeout(morphClearTimer);
    if (saveTimer) clearTimeout(saveTimer);
    if (grammarTimer) clearTimeout(grammarTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
    if (nudgeUndoTimer) clearTimeout(nudgeUndoTimer);
    if (jumpBufferTimer) clearTimeout(jumpBufferTimer);
    if (presentTimerHandle) clearInterval(presentTimerHandle);
  });
</script>

<svelte:window onkeydown={handleKeydown} onpaste={handleSlidesPaste} />

{#snippet renderMorphCloneBody(refEl: ExtSlideElement, stageW: number)}
  {@const mScale = Math.max(0.2, stageW / 960)}
  {#if refEl.kind === 'image' && refEl.filename}
    {@const imgClip = resolveMorphImageClipPath(refEl, mScale)}
    {@const imgFilter = resolveMorphImageFilter(refEl)}
    <img
      src={resolveImageAssetUrl(refEl as unknown as SlideElement)}
      alt={refEl.alt_text || refEl.filename}
      class="morph-img"
      style="object-fit: {refEl.fit || 'contain'}; border-radius: {Math.round((refEl.radius ?? 0) * mScale)}px;{imgClip ? ` clip-path: ${imgClip};` : ''}{imgFilter !== 'none' ? ` filter: ${imgFilter};` : ''}"
    />
  {:else if refEl.kind === 'shape'}
    {@const mIcon = getOfflineIcon(refEl.icon_id)}
    {@const sFill = sanitizeCssColor(refEl.fill, sanitizeCssColor(activeTheme.surface, '#1E3A5F'))}
    {@const sStroke = sanitizeCssColor(refEl.stroke, sanitizeCssColor(activeTheme.accent, '#FF7A3D'))}
    {@const sSw = refEl.stroke_width ?? 2}
    {@const sRad = Math.max(0, Math.min(54, refEl.radius ?? 16))}
    {@const sInk = sanitizeCssColor(refEl.text_color, contrastInkHex(sFill))}
    <div class="morph-shape-wrap">
      {#if mIcon}
        <svg class="morph-shape-svg" viewBox="0 0 24 24" preserveAspectRatio="xMidYMid meet" fill="none" stroke={sStroke} stroke-width={Math.max(1.5, Math.min(3.2, sSw))} stroke-linecap="round" stroke-linejoin="round">
          {@html mIcon.body}
        </svg>
      {:else}
      <svg class="morph-shape-svg" viewBox="0 0 200 120" preserveAspectRatio="none" shape-rendering="geometricPrecision">
        {#if refEl.shape_kind === 'custom_svg'}
          {@const mPaths = safeMorphSvgPaths(refEl)}
          {@const mOp = refEl.merge_op || 'union'}
          {#if mPaths.length > 0}
            {#if mOp === 'combine'}
              <path
                data-morph-shape
                d={mPaths.map((p) => p.d).join(' ')}
                fill={sFill}
                fill-rule="evenodd"
                stroke={sStroke}
                stroke-width={sSw}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if mOp === 'subtract' && mPaths.length >= 2}
              <defs>
                <mask id="morph_sub_{refEl.id}_{morphOverlay?.runId ?? 0}">
                  <rect x="0" y="0" width="200" height="120" fill="#ffffff" />
                  {#each mPaths.slice(1) as sp}
                    <path d={sp.d} fill="#000000" />
                  {/each}
                </mask>
              </defs>
              <path
                data-morph-shape
                d={mPaths[0].d}
                fill={sFill}
                stroke={sStroke}
                stroke-width={sSw}
                mask="url(#morph_sub_{refEl.id}_{morphOverlay?.runId ?? 0})"
                vector-effect="non-scaling-stroke"
              />
            {:else if mOp === 'intersect' && mPaths.length >= 2}
              <defs>
                <clipPath id="morph_int_{refEl.id}_{morphOverlay?.runId ?? 0}">
                  <path d={mPaths[1].d} />
                </clipPath>
              </defs>
              <path
                data-morph-shape
                d={mPaths[0].d}
                fill={sFill}
                stroke={sStroke}
                stroke-width={sSw}
                clip-path="url(#morph_int_{refEl.id}_{morphOverlay?.runId ?? 0})"
                vector-effect="non-scaling-stroke"
              />
            {:else}
              <path
                data-morph-shape
                d={mPaths.map((p) => p.d).join(' ')}
                fill={sFill}
                stroke={sStroke}
                stroke-width={sSw}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {/if}
          {:else}
            <rect data-morph-shape x="3" y="3" width="194" height="114" rx={sRad} ry={sRad} fill={sFill} stroke={sStroke} stroke-width={sSw} vector-effect="non-scaling-stroke" />
          {/if}
        {:else if refEl.shape_kind === 'circle'}
          <ellipse data-morph-shape cx="100" cy="60" rx="95" ry="55" fill={sFill} stroke={sStroke} stroke-width={sSw} vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'rect'}
          <rect data-morph-shape x="3" y="3" width="194" height="114" rx={refEl.radius ? sRad : 2} ry={refEl.radius ? sRad : 2} fill={sFill} stroke={sStroke} stroke-width={sSw} vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'line'}
          <line data-morph-shape x1="4" y1="60" x2="196" y2="60" stroke={refEl.fill || sStroke} stroke-width={Math.max(3, sSw * 1.8)} stroke-linecap="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'arrow'}
          <polygon data-morph-shape points="6,36 132,36 132,12 194,60 132,108 132,84 6,84" fill={sFill} stroke={sStroke} stroke-width={sSw} stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'callout'}
          <path data-morph-shape d="M14,8 H186 Q194,8 194,16 V80 Q194,88 186,88 H66 L36,114 L42,88 H14 Q6,88 6,80 V16 Q6,8 14,8 Z" fill={sFill} stroke={sStroke} stroke-width={sSw} stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'triangle'}
          <polygon data-morph-shape points="100,6 194,114 6,114" fill={sFill} stroke={sStroke} stroke-width={sSw} stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'diamond'}
          <polygon data-morph-shape points="100,6 194,60 100,114 6,60" fill={sFill} stroke={sStroke} stroke-width={sSw} stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'star'}
          <polygon data-morph-shape points="100,6 124,42 168,46 136,74 146,114 100,92 54,114 64,74 32,46 76,42" fill={sFill} stroke={sStroke} stroke-width={sSw} stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        {:else if refEl.shape_kind === 'badge'}
          <rect data-morph-shape x="4" y="12" width="192" height="96" rx="48" ry="48" fill={sFill} stroke={sStroke} stroke-width={sSw} vector-effect="non-scaling-stroke" />
        {:else}
          <rect data-morph-shape x="3" y="3" width="194" height="114" rx={sRad} ry={sRad} fill={sFill} stroke={sStroke} stroke-width={sSw} vector-effect="non-scaling-stroke" />
        {/if}
      </svg>
      {/if}
      {#if refEl.text}
        <div class="morph-shape-lbl" style="color: {sInk}; font-size: {Math.max(8, Math.round((refEl.font_size || 16) * mScale))}px;">
          {refEl.text}
        </div>
      {/if}
    </div>
  {:else if refEl.kind === 'table'}
    {@const hdrBg = sanitizeCssColor(refEl.accent_color, sanitizeCssColor(activeTheme.accent, '#FF7A3D'))}
    <table class="morph-tbl" style="font-size: {Math.max(7, Math.round(12 * mScale))}px; color: {activeTheme.ink};">
      <tbody>
        {#each (refEl.rows ?? []).slice(0, 6) as row, rIdx}
          <tr>
            {#each row.slice(0, 6) as cell}
              <td style={rIdx === 0 && refEl.header_row !== false ? `background:${hdrBg}; color:${contrastInkHex(hdrBg)}; font-weight:700;` : ''}>
                {cell}
              </td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  {:else if refEl.kind === 'chart'}
    {@const vals = (refEl.values ?? [40, 65, 85]).map((v) => Number(v) || 0)}
    {@const mx = Math.max(1, ...vals.map((v) => Math.abs(v)))}
    <div class="morph-chart" style="background: {activeTheme.surface}; color: {activeTheme.ink};">
      <svg viewBox="0 0 240 120" class="morph-shape-svg" preserveAspectRatio="xMidYMid meet">
        {#each vals as v, i}
          {@const bw = Math.max(12, Math.min(34, 180 / Math.max(1, vals.length) - 8))}
          {@const bh = Math.max(6, (Math.abs(v) / mx) * 86)}
          <rect
            x={24 + i * (192 / Math.max(1, vals.length))}
            y={104 - bh}
            width={bw}
            height={bh}
            rx="4"
            fill={i === vals.length - 1 ? sanitizeCssColor(refEl.color, sanitizeCssColor(activeTheme.accent, '#FF7A3D')) : '#38bdf8'}
          />
        {/each}
      </svg>
    </div>
  {:else if refEl.kind === 'web_embed'}
    <div class="morph-web-pill">🌐 {refEl.title || refEl.url}</div>
  {:else if refEl.kind === 'media'}
    <div class="morph-media-thumb" style="background: {sanitizeCssColor(activeTheme.surface, '#1e293b')}; color: {sanitizeCssColor(activeTheme.ink, '#f8fafc')};">
      <span class="morph-media-ico">{refEl.media_kind === 'audio' ? '🎵' : '🎬'}</span>
      <span class="morph-media-lbl">{refEl.title || (refEl.media_kind === 'audio' ? 'Audio' : 'Video')}</span>
    </div>
  {:else if refEl.role === 'equation'}
    <div
      class="morph-txt morph-equation"
      style="
        font-family: {sanitizeSlideFontFamily(refEl.font_family || 'Cambria Math, Georgia, serif')};
        text-align: {refEl.align || 'center'};
      "
    >
      {refEl.text || ''}
    </div>
  {:else}
    <div
      class="morph-txt"
      style="
        font-family: {sanitizeSlideFontFamily(refEl.font_family)};
        font-weight: {refEl.bold ? 700 : 400};
        font-style: {refEl.italic ? 'italic' : 'normal'};
        text-decoration: {refEl.underline ? 'underline' : 'none'};
        text-align: {refEl.align || 'left'};
      "
    >
      {refEl.text || refEl.title || ''}
    </div>
  {/if}
{/snippet}

<section
  class="slides-studio"
  class:aspect-4-3={aspectRatio === '4:3'}
  class:has-left={!focusMode && showLeftSidebar}
  class:has-right={!focusMode && showRightSidebar}
  class:has-anim={!focusMode && showAnimationPane}
  class:is-focus={focusMode}
>
  <input
    bind:this={pptxInputEl}
    type="file"
    accept=".pptx"
    class="hidden-file"
    onchange={handleImportPptx}
  />
  <input
    bind:this={imgInputEl}
    type="file"
    accept="image/png,image/jpeg,image/webp,image/gif"
    class="hidden-file"
    onchange={handleUploadImage}
  />
  <input
    bind:this={masterLogoInputEl}
    type="file"
    accept="image/png,image/jpeg,image/webp,image/gif"
    class="hidden-file"
    onchange={handleUploadMasterLogo}
  />

  <!-- 1. Left Rail: Deck Selector + Visual 16:9 Slide Thumbnails (default hidden, lazy-mounted) -->
  {#if !focusMode && showLeftSidebar}
  <aside class="aerogel-rain deck-rail">
    <div class="rail-head hairline-b">
      <div class="rail-title-row">
        <h2 class="rail-title font-juno-serif">Juno Slides</h2>
        <div class="rail-title-acts">
          {#if selectedSlideIds.length > 1}
            <span class="sel-count-pill">{selectedSlideIds.length} sel</span>
          {/if}
          <button
            type="button"
            class="mini-act"
            title="Add collapsible section divider before active slide"
            onclick={() => activeSlide && addSectionAtSlide(activeSlide.id)}
          >+ Section</button>
          <button
            type="button"
            class="mini-act"
            title="Hide slide strip"
            aria-label="Hide slide strip"
            onclick={() => setLeftSidebarOpen(false)}
          >✕</button>
        </div>
      </div>
      <div class="rail-actions">
        <button type="button" class="orange-pop-cta rail-cta" onclick={handleNewDeck}>+ Deck</button>
        <button type="button" class="pill-btn inner-fill" onclick={() => pptxInputEl?.click()}>
          Import .pptx
        </button>
      </div>

      <div class="deck-switcher">
        <select
          class="rib-sel inner-fill deck-sel"
          aria-label="Select deck"
          value={activeDeckId ?? ''}
          onchange={(e) => {
            const id = Number((e.currentTarget as HTMLSelectElement).value);
            const found = decks.find((d) => d.id === id);
            if (found) selectDeck(found);
          }}
        >
          {#each decks as d (d.id)}
            <option value={d.id}>{d.title} ({d.slide_count})</option>
          {/each}
        </select>
        {#if decks.length > 1 && activeDeckId !== null}
          <button
            type="button"
            class="fmt-btn inner-fill"
            title="Delete current deck"
            onclick={() => {
              const found = decks.find((d) => d.id === activeDeckId);
              if (found) void handleDeleteDeck(found);
            }}
          >
            🗑
          </button>
        {/if}
      </div>
    </div>

    <div class="thumb-list">
      {#each slides as s, idx (s.id)}
        {@const sec = sectionByStartSlideId.get(s.id)}
        {#if sec}
          <div class="sec-divider inner-fill">
            <button
              type="button"
              class="sec-tog"
              onclick={() => toggleSectionCollapse(sec.id)}
              title={sec.collapsed ? 'Expand section' : 'Collapse section'}
              aria-label="Toggle section"
            >{sec.collapsed ? '▸' : '▾'}</button>
            <input
              type="text"
              class="sec-inp"
              aria-label="Section title"
              value={sec.title}
              oninput={(e) => renameSection(sec.id, (e.currentTarget as HTMLInputElement).value)}
            />
            <span class="sec-cnt">{sectionSlideCount(idx)}</span>
            <button
              type="button"
              class="mini-act del"
              title="Remove section divider"
              onclick={() => removeSection(sec.id)}
            >×</button>
          </div>
        {/if}
        {#if !hiddenByCollapsedSection.has(s.id)}
        <div
          class="thumb-card inner-fill"
          class:active={idx === activeSlideIdx}
          class:multi-selected={selectedSlideIds.length > 1 && selectedSlideIds.includes(s.id)}
          class:is-hidden={Boolean(s.hidden)}
          draggable="true"
          role="listitem"
          ondragstart={() => (dragSlideIdx = idx)}
          ondragover={(e) => e.preventDefault()}
          ondrop={() => {
            if (dragSlideIdx !== null) reorderSlideDrag(dragSlideIdx, idx);
            dragSlideIdx = null;
          }}
          oncontextmenu={(e) => handleSlideThumbContextMenu(e, idx)}
        >
          <div class="thumb-top">
            <span class="thumb-num">{idx + 1}{#if s.hidden} · Hidden{/if}</span>
            {#if ((s as unknown as ExtSlideData).transition || 'fade') === 'morph'}
              <span class="thumb-morph-badge" title="Morph transition enabled on this slide">✦ Morph</span>
            {/if}
          </div>
          <button
            type="button"
            class="thumb-preview-btn"
            onclick={(e) => handleSlideThumbClick(idx, e)}
          >
            <SlideCanvas
              slide={s}
              theme={activeTheme}
              slideNumber={idx + 1}
              totalSlides={slides.length}
              {deckTitle}
              sectionName={resolveSlideSectionName(slides, s.id, deckMeta.sections)}
              {dialect}
              headerFooter={deckMeta.headerFooter}
              slideMaster={deckMeta.slideMaster}
              mini={true}
              readonly={true}
            />
          </button>
          <div class="thumb-cap">{s.heading || `Slide ${idx + 1}`}</div>
        </div>
        {/if}
      {/each}
    </div>
  </aside>
  {/if}

  <!-- 2. Center PowerPoint Pro Shell (Title + Ribbon + 16:9 Direct Canvas + Speaker Notes) -->
  <div class="aerogel-rain stage-shell">
    <!-- Top Deck Bar -->
    <div class="stage-top hairline-b">
      {#if !focusMode}
        <button
          type="button"
          class="edge-pill inner-fill"
          class:active-pill={showLeftSidebar}
          onclick={() => setLeftSidebarOpen(!showLeftSidebar)}
          title={showLeftSidebar ? 'Hide slide strip' : 'Show slide strip'}
          aria-label="Toggle slide strip"
        >
          <span class="ep-ic">◧</span>
          <span class="ep-cnt">{activeSlideIdx + 1}/{slides.length}</span>
        </button>
      {/if}
      <input
        type="text"
        bind:value={deckTitle}
        oninput={scheduleSave}
        placeholder="Presentation title..."
        class="title-input font-juno-serif"
      />
      <div class="top-tools">
        <span class="save-badge" title={saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? 'Unsaved changes' : 'Saved locally'}>
          {saveState === 'saving' ? '…' : saveState === 'dirty' ? '•' : '✓'}
        </span>
        <button
          type="button"
          class="pill-btn inner-fill"
          class:active-pill={focusMode}
          onclick={toggleFocusMode}
          title={focusMode ? 'Exit Focus Mode (F)' : 'Focus Mode — hide sidebars, ribbon & notes (F)'}
        >
          {focusMode ? '✕ Exit Focus' : '⛶ Focus'}
        </button>
        {#if !focusMode}
        <button
          type="button"
          class="pill-btn inner-fill"
          class:active-pill={sorterMode}
          onclick={() => (sorterMode = !sorterMode)}
          title="Toggle Slide Sorter Grid View"
        >
          {sorterMode ? 'Normal View' : '▦ Sorter'}
        </button>
        {/if}
        <button type="button" class="orange-pop-cta rail-cta" onclick={() => startPresenter(false, false)}>
          ▶ Present
        </button>
        {#if !focusMode}
        <button
          type="button"
          class="pill-btn inner-fill"
          onclick={() => startPresenter(false, true)}
          title="Open Presenter View (Current + Next Slide + Speaker Notes + Live Timer)"
        >
          ◧ Presenter
        </button>
        <button type="button" class="pill-btn inner-fill" onclick={handleExportPptx}>
          Export .pptx
        </button>
        <button type="button" class="pill-btn inner-fill" onclick={handleExportPdf} title="Export 1-slide-per-page landscape PDF">
          Export PDF
        </button>
        <button
          type="button"
          class="pill-btn ai-opt-btn inner-fill"
          onclick={handleOptInAiRewrite}
          title="Optional: send slide text to Juno Chat Editor (zero automatic AI calls)"
        >
          Ask Juno AI →
        </button>
        <button
          type="button"
          class="edge-pill inner-fill"
          class:active-pill={showRightSidebar}
          onclick={() => setRightSidebarOpen(!showRightSidebar)}
          title={showRightSidebar ? 'Hide Inspector (Format, Grammar, Dict, Translate)' : 'Open Inspector (Format, Grammar, Dict, Translate)'}
          aria-label="Toggle right inspector"
        >
          <span class="ep-ic">◨</span>
          {#if visibleFindings.length > 0}
            <span class="ep-dot">{visibleFindings.length}</span>
          {/if}
        </button>
        {/if}
      </div>
    </div>

    <!-- Clean Icon-First PowerPoint Ribbon (hidden in Focus Mode) -->
    {#if !focusMode}
    <SlidesRibbon
      {ribbonTab}
      {activeSlide}
      {activeSlideIdx}
      {selectedEl}
      {selectedAnim}
      selectedCount={selectedElIds.length > 0 ? selectedElIds.length : selectedElId ? 1 : 0}
      {selectedShapeCount}
      hasClipboard={clipboardEls.length > 0}
      {formatPainterActive}
      canUndo={undoStack.length > 0}
      canRedo={redoStack.length > 0}
      {snapToGrid}
      {showGuides}
      {showRulers}
      {notesExpanded}
      {sorterMode}
      {stageZoom}
      {focusMode}
      {aspectRatio}
      {hasEyeDropper}
      {themePreset}
      junoThemeKey={deckMeta.junoThemeOverride ?? 'follow'}
      activeJunoThemeKey={themeKey}
      themeKeys={THEME_KEYS}
      themes={THEMES}
      {activeTheme}
      gradientPresets={GRADIENT_PRESETS}
      {dialect}
      onTabChange={(t) => (ribbonTab = t)}
      onNewBlankDeck={handleNewDeck}
      onSelectTemplate={handleCreateFromSlidesTemplate}
      onImportPptx={() => pptxInputEl?.click()}
      onExportPptx={handleExportPptx}
      onPrintPdf={handleExportPdf}
      onOpenHandoutPrint={() => (showHandoutPrintModal = true)}
      onExportHandoutToWord={exportHandoutToWord}
      onToggleAddSlideMenu={toggleAddSlideMenu}
      onDuplicateSlide={duplicateActiveSlide}
      onAddSection={() => activeSlide && addSectionAtSlide(activeSlide.id)}
      onApplyLayout={applyLayoutToActiveSlide}
      onUndo={handleUndo}
      onRedo={handleRedo}
      onCopyEl={copySelectedElements}
      onPasteEl={pasteClipboardElements}
      onDuplicateEl={() => {
        const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
        duplicateElementIds(ids);
      }}
      onSelectAll={selectAllSlideElements}
      onFormatPainter={toggleFormatPainter}
      onFlipH={() => selectedEl && handleUpdateElement(selectedEl.id, { flip_h: !selectedEl.flip_h }, true)}
      onFlipV={() => selectedEl && handleUpdateElement(selectedEl.id, { flip_v: !selectedEl.flip_v }, true)}
      onUpdateEl={(patch) => {
        if (selectedEl) handleUpdateElement(selectedEl.id, patch, true);
      }}
      onResetImage={resetSelectedImage}
      onUpdateAnim={(patch) => {
        if (selectedEl) updateElementAnim(selectedEl.id, patch);
      }}
      onUpdateMotionPath={setSelectedMotionPathKind}
      onPreviewAnims={previewSlideAnimations}
      onMergeShapes={mergeSelectedShapes}
      onArrange={arrangeSelected}
      onToggleSnap={() => {
        snapToGrid = !snapToGrid;
        onNotify(snapToGrid ? 'Gridlines & snap-to-grid enabled.' : 'Gridlines & snap-to-grid disabled.');
      }}
      onToggleGuides={() => (showGuides = !showGuides)}
      onToggleRulers={() => (showRulers = !showRulers)}
      onToggleNotes={() => (notesExpanded = !notesExpanded)}
      onToggleSorter={(enabled) => (sorterMode = enabled)}
      onSetStageZoom={(z) => (stageZoom = Math.max(50, Math.min(150, z)))}
      onFitToWindow={fitSlideToWindow}
      onToggleFocusMode={() => (focusMode = !focusMode)}
      onOpenFormatBackground={() => openInspectorTab('format')}
      onOpenProofread={() => openInspectorTab('grammar')}
      onOpenComment={() => (notesExpanded = true)}
      onOpenCrop={() => {
        if (selectedEl?.kind === 'image' && selectedEl.filename) showCropModal = true;
      }}
      onDeleteEl={deleteSelectedElement}
      onInsertTextBox={() => insertTextBox()}
      onInsertWordArt={insertWordArtOnSlide}
      onInsertShape={insertShape}
      {connectorTool}
      onSelectConnectorTool={(style) => {
        connectorTool = style;
        if (style) onNotify(`Connector mode (${style}): drag between any shape's blue ports — Esc to cancel.`);
      }}
      animationPaneOpen={showAnimationPane}
      onToggleAnimationPane={() => (showAnimationPane = !showAnimationPane)}
      customShowCount={(deckMeta.customShows ?? []).length}
      onOpenCustomShows={() => (showCustomShowsModal = true)}
      onInsertSummaryZoom={insertSummaryZoomSlide}
      onOpenAccessibility={() => (showAccessibilityModal = true)}
      onInsertSmartArt={insertSmartArt}
      onUploadImage={() => imgInputEl?.click()}
      onOpenGallery={openGalleryModal}
      onOpenMediaEmbed={() => (showMediaModal = true)}
      onOpenWebEmbed={() => {
        webDraftErr = '';
        showWebEmbedModal = true;
      }}
      onOpenEquation={() => (showEquationModal = true)}
      onInsertCodeBlock={insertCodeBlockOnSlide}
      onOpenIconPicker={() => (showSlidesIconPicker = true)}
      onOpenQuickInsert={openSlidesQuickInsert}
      onOpenFindReplace={() => (showDeckFindBar = !showDeckFindBar)}
      onInsertTable={insertTable}
      onInsertChart={insertChart}
      onSelectTheme={(tk) => {
        themePreset = tk;
        if (tk !== 'match_juno' && deckMeta.junoThemeOverride !== 'follow') {
          persistDeckMeta({ ...deckMeta, junoThemeOverride: 'follow' });
        }
        scheduleSave();
      }}
      onSelectJunoTheme={(jk) => {
        themePreset = 'match_juno';
        persistDeckMeta({ ...deckMeta, junoThemeOverride: jk });
        scheduleSave();
      }}
      onAspectRatioChange={handleSetAspectRatio}
      onEyedropper={(tgt) => void sampleEyedropper(tgt)}
      onUpdateSlide={updateActiveSlide}
      onApplyDesignToAll={() => {
        if (!activeSlide) return;
        pushUndoSnapshot();
        const bg = { ...(activeSlide.background ?? { color: '', gradient: '', image_filename: '' }) };
        slides = slides.map((s) => ({ ...s, background: { ...bg } }));
        scheduleSave();
        onNotify('Applied slide background to all slides.');
      }}
      {slideMasterMode}
      onOpenHeaderFooter={() => (showHeaderFooterModal = true)}
      onToggleSlideMaster={() => (slideMasterMode = !slideMasterMode)}
      onResetSlide={resetActiveSlideToMaster}
      onApplyTransitionToAll={() => {
        if (!activeSlide) return;
        pushUndoSnapshot();
        const ext = activeSlide as unknown as ExtSlideData;
        const tr = ext.transition ?? 'fade';
        const ms = ext.transition_ms ?? 420;
        const easing = ext.transition_easing ?? 'cubic-bezier(0.22, 1, 0.36, 1)';
        slides = slides.map((s) => ({ ...s, transition: tr, transition_ms: ms, transition_easing: easing } as SlideData));
        scheduleSave();
        onNotify(`Applied ${tr.toUpperCase()} transition to all slides.`);
      }}
      onPreviewTransition={previewActiveTransition}
      onDuplicateAsMorph={duplicateAsMorphSlide}
      {morphMatchedCount}
      onPlayFromStart={() => startPresenter(true, false, false)}
      onPlayFromCurrent={() => startPresenter(false, false, false)}
      onStartPresenterView={() => startPresenter(false, true, false)}
      onStartRehearsal={() => startPresenter(true, true, true)}
      targetTalkMinutes={deckMeta.targetTalkMinutes ?? 0}
      onTargetTalkMinutes={(mins) => {
        persistDeckMeta({ ...deckMeta, targetTalkMinutes: Math.max(0, Math.min(300, Math.round(mins))) });
      }}
      autoAdvanceSec={activeSlide ? (deckMeta.autoAdvanceBySlide?.[activeSlide.id] ?? 0) : 0}
      onAutoAdvanceSec={(sec) => {
        if (!activeSlide) return;
        const clamped = Math.max(0, Math.min(600, Math.round(sec)));
        const nextMap = { ...(deckMeta.autoAdvanceBySlide ?? {}) };
        if (clamped > 0) nextMap[activeSlide.id] = clamped;
        else delete nextMap[activeSlide.id];
        persistDeckMeta({ ...deckMeta, autoAdvanceBySlide: nextMap });
      }}
      useRehearsedTimings={Boolean(deckMeta.useRehearsedTimings)}
      onToggleUseRehearsedTimings={(enabled) => {
        persistDeckMeta({ ...deckMeta, useRehearsedTimings: enabled });
      }}
      loopContinuously={Boolean(deckMeta.loopContinuously)}
      onToggleLoopContinuously={(enabled) => {
        persistDeckMeta({ ...deckMeta, loopContinuously: enabled });
      }}
      onChangeDialect={(d) => {
        dialect = d;
        scheduleSave();
        void runSlideGrammar();
      }}
      onDictate={() => {
        window.dispatchEvent(
          new CustomEvent('juno:open-voice-orb', {
            detail: { mode: 'dictate', autoStart: true }
          })
        );
      }}
      onReadAloud={() => {
        const text = activeSlideAllText().trim().slice(0, 6000);
        if (!text) {
          onNotify('Add text or speaker notes on this slide first to read aloud.');
          return;
        }
        window.dispatchEvent(
          new CustomEvent('juno:open-voice-orb', {
            detail: { mode: 'tts', text, autoStartTts: true }
          })
        );
      }}
    />
    {#if slideMasterMode && activeSlide}
      <SlideMasterBar
        master={deckMeta.slideMaster ?? defaultSlideMaster()}
        hideMasterOnActiveSlide={Boolean(activeSlide.hide_master_graphics)}
        onChangeMaster={updateSlideMaster}
        onToggleHideOnSlide={(hide) => {
          pushUndoSnapshot();
          slides = slides.map((s, i) => (i === activeSlideIdx ? { ...s, hide_master_graphics: hide } : s));
          scheduleSave();
        }}
        onUploadLogo={() => masterLogoInputEl?.click()}
        onPickGalleryLogo={() => {
          galleryPickTarget = 'master_logo';
          void openGalleryModal();
        }}
        onClearLogo={() => updateSlideMaster({ logo_url: '' })}
        onApplyFontsToAll={applyMasterFontsToAllSlides}
        onOpenHeaderFooter={() => (showHeaderFooterModal = true)}
        onResetSlide={resetActiveSlideToMaster}
        onClose={() => (slideMasterMode = false)}
      />
    {/if}
    {/if}

    <!-- Deck-Wide Find & Replace Bar (`Ctrl+H` / `Ctrl+F`) -->
    <FindReplaceBar
      open={showDeckFindBar && !presenting}
      placeholder="Find across all slides & notes…"
      findQuery={deckFindQuery}
      replaceQuery={deckReplaceQuery}
      caseSensitive={deckFindCase}
      wholeWord={deckFindWholeWord}
      matchCount={deckFindMatches.length}
      activeMatchIdx={deckFindActiveIdx}
      onFindChange={(q) => {
        deckFindQuery = q;
        deckFindActiveIdx = 0;
      }}
      onReplaceChange={(r) => (deckReplaceQuery = r)}
      onToggleCase={() => (deckFindCase = !deckFindCase)}
      onToggleWholeWord={() => (deckFindWholeWord = !deckFindWholeWord)}
      onFindPrev={() => focusDeckFindMatch(deckFindActiveIdx - 1)}
      onFindNext={() => focusDeckFindMatch(deckFindActiveIdx + 1)}
      onReplaceOne={replaceCurrentDeckMatch}
      onReplaceAll={replaceAllDeckMatches}
      onClose={() => (showDeckFindBar = false)}
    />

    <!-- Main 16:9 Interactive Stage OR Slide Sorter Light-Table -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="stage-viewport"
      class:is-drop-target={isStageDropActive}
      oncontextmenu={handleSlideStageContextMenu}
      ondragover={handleStageDragOver}
      ondragleave={handleStageDragLeave}
      ondrop={handleStageDrop}
    >
      {#if sorterMode}
        <div class="sorter-grid">
          {#each slides as s, idx (s.id)}
            <div
              class="sorter-card inner-fill"
              class:active={idx === activeSlideIdx}
              class:is-hidden={Boolean(s.hidden)}
              draggable="true"
              role="listitem"
              ondragstart={() => (dragSlideIdx = idx)}
              ondragover={(e) => e.preventDefault()}
              ondrop={() => {
                if (dragSlideIdx !== null) reorderSlideDrag(dragSlideIdx, idx);
                dragSlideIdx = null;
              }}
            >
              <div class="thumb-top">
                <span class="thumb-num">Slide {idx + 1}{#if s.hidden} (Hidden){/if}</span>
                {#if ((s as unknown as ExtSlideData).transition || 'fade') === 'morph'}
                  <span class="thumb-morph-badge" title="Morph transition enabled">✦ Morph</span>
                {/if}
                <button type="button" class="mini-act" onclick={() => { activeSlideIdx = idx; sorterMode = false; }}>Edit</button>
              </div>
              <button
                type="button"
                class="thumb-preview-btn"
                onclick={() => { activeSlideIdx = idx; sorterMode = false; }}
              >
                <SlideCanvas
              slide={s}
              theme={activeTheme}
              slideNumber={idx + 1}
              totalSlides={slides.length}
              {deckTitle}
              sectionName={resolveSlideSectionName(slides, s.id, deckMeta.sections)}
              {dialect}
              headerFooter={deckMeta.headerFooter}
              slideMaster={deckMeta.slideMaster}
              mini={true}
              readonly={true}
            />
              </button>
            </div>
          {/each}
        </div>
      {:else if activeSlide}
        <SlideRulers enabled={showRulers} selectionRect={selectedElBounds}>
          <div
            bind:this={editorStageFrameEl}
            class="stage-frame"
            class:grid-active={snapToGrid}
            style="--stage-zoom: {stageZoom / 100};"
          >
            <SlideStageEnhancer
              slide={activeSlide}
              theme={activeTheme}
              slideNumber={activeSlideIdx + 1}
              totalSlides={slides.length}
              {deckTitle}
              sectionName={resolveSlideSectionName(slides, activeSlide.id, deckMeta.sections)}
              {dialect}
              masterMode={slideMasterMode}
              {connectorTool}
              selectedId={selectedElId}
              selectedIds={selectedElIds}
              {selectedMediaId}
              revealStep={previewRevealStep}
              {animReplayNonce}
              meta={deckMeta}
              {findingsByElement}
              onSelect={handleSelectElement}
              onMarqueeSelect={handleMarqueeSelect}
              onAltCloneDrag={handleAltCloneDrag}
              onUpdateHeaderFooterZone={handleInlineSlideHfZoneChange}
              onOpenHeaderFooterModal={() => (showHeaderFooterModal = true)}
              onSelectMedia={(mid) => {
                selectedMediaId = mid;
                if (mid) {
                  selectedElId = null;
                  selectedElIds = [];
                  openInspectorTab('format');
                }
              }}
              onUpdateElement={handleUpdateElement}
              onUpdateMedia={updateMediaItem}
              onDeleteMedia={deleteMediaItem}
              onMoveGroup={handleMoveGroup}
              onCreateConnector={handleCreateConnector}
              onUpdateMotionPath={updateElementMotionPath}
              onQuickAction={(action, id) => {
                if (action === 'duplicate') duplicateElementIds([id]);
                else if (action === 'front') {
                  selectedElId = id;
                  arrangeSelected('front');
                } else if (action === 'delete') {
                  selectedElId = id;
                  selectedElIds = [id];
                  deleteSelectedElement();
                }
              }}
              onHoverFinding={(payload) => {
                if (!payload) return;
                if (hoverCloseTimer) {
                  clearTimeout(hoverCloseTimer);
                  hoverCloseTimer = null;
                }
                const pos = computeCardAnchor(payload.rect);
                hoveredFinding = {
                  elementId: payload.elementId,
                  finding: payload.finding,
                  x: pos.x,
                  y: pos.y
                };
              }}
            />
            {#if snapToGrid}
              <div class="stage-grid-overlay" aria-hidden="true"></div>
            {/if}
            {#if showGuides}
              <div class="stage-guides-overlay" aria-hidden="true">
                <span class="guide-v"></span>
                <span class="guide-h"></span>
              </div>
            {/if}

            <!-- Live Website Embed (`web_embed`) Editor Preview Cards -->
            {#if activeWebEmbeds.length > 0}
              <div class="web-embed-layer">
                {#each activeWebEmbeds as wel (wel.id)}
                  {@const isSel = selectedElId === wel.id || selectedElIds.includes(wel.id)}
                  {@const zScale = Math.max(0.5, Math.min(1.25, wel.zoom ?? 1))}
                  {@const safeUrl = sanitizeWebUrl(wel.url || '')}
                  <!-- svelte-ignore a11y_no_static_element_interactions -->
                  <div
                    class="web-embed-card"
                    class:selected={isSel}
                    style="left:{wel.x}%; top:{wel.y}%; width:{wel.w}%; height:{wel.h}%; transform: rotate({wel.rotation ?? 0}deg); opacity:{wel.opacity ?? 1};"
                    onpointerdown={(e) => {
                      if (!wel.interactive) startWebEmbedDrag(e, wel, 'move');
                      else handleSelectElement(wel.id, false);
                    }}
                  >
                    <div class="web-chrome" onpointerdown={(e) => startWebEmbedDrag(e, wel, 'move')}>
                      <span class="web-dot">🌐</span>
                      <span class="web-url-pill" title={safeUrl}>{wel.title || safeUrl || 'Invalid URL'}</span>
                      <button
                        type="button"
                        class="web-act"
                        title="Reload live site"
                        onpointerdown={(e) => e.stopPropagation()}
                        onclick={() => reloadWebEmbed(wel.id)}
                      >↻</button>
                      <button
                        type="button"
                        class="web-act"
                        class:is-live={Boolean(wel.interactive)}
                        title={wel.interactive ? 'Lock Drag (enable moving/resizing)' : 'Interact with live page'}
                        onpointerdown={(e) => e.stopPropagation()}
                        onclick={() => handleUpdateElement(wel.id, { interactive: !wel.interactive }, true)}
                      >{wel.interactive ? '🖱 Live' : '✥ Drag'}</button>
                      <button
                        type="button"
                        class="web-act"
                        title="Open in Native Overlay Window (fallback if site blocks iframe)"
                        onpointerdown={(e) => e.stopPropagation()}
                        onclick={() => void openNativeWebOverlay(safeUrl, wel.title || 'Live Web')}
                      >↗</button>
                      <button
                        type="button"
                        class="web-act del"
                        title="Delete web embed"
                        onpointerdown={(e) => e.stopPropagation()}
                        onclick={() => {
                          selectedElId = wel.id;
                          selectedElIds = [wel.id];
                          deleteSelectedElement();
                        }}
                      >×</button>
                    </div>

                    <div class="web-viewport">
                      {#if safeUrl}
                        {#if loadedWebEmbedIds[wel.id]}
                          {#key `${wel.id}_${webReloadNonce[wel.id] ?? 0}`}
                            <iframe
                              src={safeUrl}
                              title={wel.title || 'Live Website Embed'}
                              class="web-iframe"
                              style="width:{(100 / zScale).toFixed(2)}%; height:{(100 / zScale).toFixed(2)}%; transform: scale({zScale});"
                              sandbox={webIframeSandbox(safeUrl)}
                            ></iframe>
                          {/key}
                        {:else}
                          <div class="web-consent-gate">
                            <span class="web-consent-host">{safeUrl}</span>
                            <button
                              type="button"
                              class="web-fallback-btn"
                              onpointerdown={(e) => e.stopPropagation()}
                              onclick={() => (loadedWebEmbedIds = { ...loadedWebEmbedIds, [wel.id]: true })}
                            >
                              Load Live Web Embed
                            </button>
                          </div>
                        {/if}
                      {:else}
                        <div class="web-invalid">Blocked or invalid URL. Only cross-origin http:// and https:// URLs are permitted.</div>
                      {/if}
                      {#if !wel.interactive && loadedWebEmbedIds[wel.id]}
                        <div class="web-drag-shield" title="Drag to move · Click '✥ Drag' to interact live"></div>
                      {/if}
                    </div>

                    <div class="web-fallback-bar" onpointerdown={(e) => e.stopPropagation()}>
                      <span>{Math.round(zScale * 100)}% · Site refusing iframe?</span>
                      <button
                        type="button"
                        class="web-fallback-btn"
                        onclick={() => void openNativeWebOverlay(safeUrl, wel.title || 'Live Web')}
                      >
                        Open Native Overlay Window ↗
                      </button>
                    </div>

                    {#if isSel && !wel.locked}
                      <div
                        class="web-rz-handle"
                        title="Drag to resize web embed"
                        onpointerdown={(e) => startWebEmbedDrag(e, wel, 'se')}
                      ></div>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}

            <!-- Top-Left Morph Watermark (Editor Only — Never Shown in Present Mode or PDF) -->
            {#if activeSlideIsMorph && !morphOverlay}
              <div
                class="morph-stage-watermark no-print"
                title="This slide uses PowerPoint-style Morph transition — click ▶ to preview"
              >
                <span class="mw-star" aria-hidden="true">✦</span>
                <span class="mw-label">MORPH</span>
                <span class="mw-meta">
                  {activeSlideIdx > 0 ? `${morphMatchedCount} matched` : 'Start slide'}
                </span>
                <button
                  type="button"
                  class="mw-play"
                  title="Preview Morph transition"
                  aria-label="Preview Morph transition"
                  onclick={(e) => {
                    e.stopPropagation();
                    previewActiveTransition();
                  }}
                >▶</button>
              </div>
            {/if}

            <!-- Editor Preview GPU-Accelerated Morph Layer -->
            {#if morphOverlay && morphOverlay.target === 'editor'}
              {#key morphOverlay.runId}
                <div class="morph-stage-overlay" style={morphOverlay.bgStyle}>
                  <div
                    class="morph-bg-from"
                    style={morphOverlay.fromBgStyle}
                    use:animateMorphBgCrossfade={{ runId: morphOverlay.runId, durationMs: morphOverlay.durationMs, easing: morphOverlay.easing }}
                  ></div>
                  {#each morphOverlay.items as item (item.key)}
                    {@const refEl = item.toEl ?? item.fromEl}
                    {#if refEl}
                      {@const needsTextCrossfade = Boolean(
                        item.role === 'matched' &&
                        item.fromEl &&
                        item.toEl &&
                        item.fromEl.kind === 'text' &&
                        item.toEl.kind === 'text' &&
                        ((item.fromEl.text || '') !== (item.toEl.text || '') || (item.fromEl.color || '') !== (item.toEl.color || ''))
                      )}
                      <div
                        class="morph-clone"
                        style="left:{refEl.x}%; top:{refEl.y}%; width:{refEl.w}%; height:{refEl.h}%; z-index:{refEl.z ?? 1};"
                        use:animateMorphElement={{ runId: morphOverlay.runId, item, durationMs: morphOverlay.durationMs, easing: morphOverlay.easing, stageWidth: morphOverlay.stageWidth, stageHeight: morphOverlay.stageHeight }}
                      >
                        {#if needsTextCrossfade && item.fromEl && item.toEl}
                          <div class="morph-xfade-layer" data-morph-from-layer style="color:{sanitizeCssColor(item.fromEl.color, sanitizeCssColor(activeTheme.ink, '#f8fafc'))};">
                            {@render renderMorphCloneBody(item.fromEl, morphOverlay.stageWidth)}
                          </div>
                          <div class="morph-xfade-layer" data-morph-to-layer style="color:{sanitizeCssColor(item.toEl.color, sanitizeCssColor(activeTheme.ink, '#f8fafc'))};">
                            {@render renderMorphCloneBody(item.toEl, morphOverlay.stageWidth)}
                          </div>
                        {:else}
                          {@render renderMorphCloneBody(refEl, morphOverlay.stageWidth)}
                        {/if}
                      </div>
                    {/if}
                  {/each}
                </div>
              {/key}
            {/if}
          </div>
        </SlideRulers>
      {/if}
    </div>

    <!-- Compact Floating Layer / Selection Pane (top-to-bottom z-order, drag-to-reorder) -->
    {#if activeSlide && showLayersPane && !focusMode}
      <div class="layers-drawer aerogel-rain no-print" role="region" aria-label="Slide Layers">
        <div class="ld-head hairline-b">
          <span class="ld-title">Layers ({layersTopDown.length})</span>
          <button type="button" class="ld-x" onclick={() => (showLayersPane = false)} aria-label="Close layers">✕</button>
        </div>
        <div class="ld-list">
          {#if layersTopDown.length === 0}
            <div class="ld-empty">No elements on this slide.</div>
          {:else}
            {#each layersTopDown as el (el.id)}
              {@const isSel = selectedElIds.includes(el.id) || selectedElId === el.id}
              {@const isHid = hiddenElIdSet.has(el.id)}
              {@const offSlide = isElementOffSlide(el)}
              <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
              <div
                class="ld-row inner-fill"
                class:selected={isSel}
                class:is-hid={isHid}
                draggable="true"
                role="listitem"
                ondragstart={() => (dragLayerId = el.id)}
                ondragover={(e) => e.preventDefault()}
                ondrop={() => {
                  if (dragLayerId) reorderLayerTopDown(dragLayerId, el.id);
                  dragLayerId = null;
                }}
                onclick={(e) => handleSelectElement(el.id, e.shiftKey || e.ctrlKey || e.metaKey)}
                onkeydown={(e) => e.key === 'Enter' && handleSelectElement(el.id, false)}
              >
                <span class="ld-grip" title="Drag to reorder z-index">⋮⋮</span>
                <span class="ld-ic">{layerKindIcon(el.kind)}</span>
                <input
                  type="text"
                  class="ld-name"
                  value={el.label ?? ''}
                  placeholder={(el.text || el.title || el.shape_kind || el.kind).slice(0, 24)}
                  title="Rename layer (use !!name to link Morph transitions)"
                  aria-label="Layer name or morph name"
                  onclick={(e) => e.stopPropagation()}
                  oninput={(e) =>
                    handleUpdateElement(
                      el.id,
                      { label: (e.currentTarget as HTMLInputElement).value } as unknown as Partial<SlideElement>,
                      false
                    )}
                  onblur={() => handleUpdateElement(el.id, {}, true)}
                />
                {#if offSlide}
                  <span class="ld-off-badge" title="Element is staged outside the slide frame">Off-slide</span>
                {/if}
                <button
                  type="button"
                  class="ld-act"
                  class:on={Boolean(el.locked)}
                  title={el.locked ? 'Unlock layer' : 'Lock layer'}
                  aria-label={el.locked ? 'Unlock layer' : 'Lock layer'}
                  onclick={(e) => {
                    e.stopPropagation();
                    handleUpdateElement(el.id, { locked: !el.locked }, true);
                  }}
                >{el.locked ? '🔒' : '🔓'}</button>
                <button
                  type="button"
                  class="ld-act"
                  class:on={isHid}
                  title={isHid ? 'Show layer' : 'Hide layer'}
                  aria-label={isHid ? 'Show layer' : 'Hide layer'}
                  onclick={(e) => {
                    e.stopPropagation();
                    toggleLayerVisibility(el.id);
                  }}
                >{isHid ? '⊘' : '👁'}</button>
              </div>
            {/each}
          {/if}
        </div>
      </div>
    {/if}

    <!-- Collapsible Speaker Notes Drawer + Bottom Zoom Status Bar (hidden in Focus Mode) -->
    {#if activeSlide && !focusMode}
      <SpeakerNotesDrawer
        slideNumber={activeSlideIdx + 1}
        totalSlides={slides.length}
        notes={activeSlide.notes}
        bind:expanded={notesExpanded}
        onInput={(val) => {
          updateActiveSlide({ notes: val }, false);
          scheduleGrammarCheck();
        }}
      />
      <div class="slides-statusbar hairline-t no-print">
        <div class="ssb-left">
          <button
            type="button"
            class="ssb-layers-btn inner-fill"
            class:active-pill={showLayersPane}
            onclick={() => (showLayersPane = !showLayersPane)}
            title="Toggle Layer &amp; Selection Pane (z-order, !!morphName, lock, visibility)"
          >
            ☰ Layers ({layersTopDown.length})
          </button>
          <span class="ssb-info">
            Slide {activeSlideIdx + 1} of {slides.length} · {aspectRatio}
          </span>
        </div>
        <div class="ssb-zoom" role="group" aria-label="Slide zoom">
          <button
            type="button"
            class="ssb-btn"
            onclick={() => (stageZoom = Math.max(50, stageZoom - 10))}
            title="Zoom out (reveal off-slide pasteboard)"
            aria-label="Zoom out"
          >−</button>
          <input
            type="range"
            min="50"
            max="150"
            step="5"
            bind:value={stageZoom}
            class="ssb-slider"
            aria-label="Stage zoom percentage"
          />
          <button
            type="button"
            class="ssb-btn"
            onclick={() => (stageZoom = Math.min(150, stageZoom + 10))}
            title="Zoom in"
            aria-label="Zoom in"
          >+</button>
          <span class="ssb-pct">{stageZoom}%</span>
          <button
            type="button"
            class="ssb-fit inner-fill"
            onclick={() => (stageZoom = 100)}
            title="Reset zoom to Fit (100%)"
          >Fit</button>
        </div>
      </div>
    {/if}
  </div>

  <!-- 3. Right Inspector Rail: Format Object | Grammar | Dictionary | Translate (default hidden, lazy-mounted) -->
  {#if !focusMode && showRightSidebar}
  <aside class="aerogel-rain inspector-rail">
    <div class="insp-tabs hairline-b">
      <button type="button" class="insp-tab" class:active={sidebarTab === 'format'} onclick={() => openInspectorTab('format')}>
        Format
      </button>
      <button type="button" class="insp-tab" class:active={sidebarTab === 'grammar'} onclick={() => openInspectorTab('grammar')}>
        Grammar ({visibleFindings.length})
      </button>
      <button type="button" class="insp-tab" class:active={sidebarTab === 'dictionary'} onclick={() => openInspectorTab('dictionary')}>
        Dict
      </button>
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'translate'}
        onclick={() => openInspectorTab('translate')}
      >
        Translate
      </button>
      <button
        type="button"
        class="insp-close-btn"
        title="Hide Inspector"
        aria-label="Hide Inspector"
        onclick={() => setRightSidebarOpen(false)}
      >✕</button>
    </div>

    {#if sidebarTab === 'format'}
      <div class="insp-body">
        {#if selectedMedia && !selectedEl}
          <div class="prop-card inner-fill">
            <div class="prop-head">
              <strong>{selectedMedia.kind.toUpperCase()} MEDIA</strong>
              <button type="button" class="mini-act del" onclick={() => deleteMediaItem(selectedMedia.id)}>Remove</button>
            </div>
            <input
              type="text"
              class="prop-input inner-fill"
              value={selectedMedia.title}
              oninput={(e) => updateMediaItem(selectedMedia.id, { title: (e.currentTarget as HTMLInputElement).value })}
            />
            <div class="geom-grid">
              <label>X% <input type="number" value={selectedMedia.x} onchange={(e) => updateMediaItem(selectedMedia.id, { x: Number((e.currentTarget as HTMLInputElement).value) })} /></label>
              <label>Y% <input type="number" value={selectedMedia.y} onchange={(e) => updateMediaItem(selectedMedia.id, { y: Number((e.currentTarget as HTMLInputElement).value) })} /></label>
              <label>W% <input type="number" value={selectedMedia.w} onchange={(e) => updateMediaItem(selectedMedia.id, { w: Number((e.currentTarget as HTMLInputElement).value) })} /></label>
              <label>H% <input type="number" value={selectedMedia.h} onchange={(e) => updateMediaItem(selectedMedia.id, { h: Number((e.currentTarget as HTMLInputElement).value) })} /></label>
              <label>Rot° <input type="number" value={selectedMedia.rotation} onchange={(e) => updateMediaItem(selectedMedia.id, { rotation: Number((e.currentTarget as HTMLInputElement).value) })} /></label>
            </div>
            <div class="prop-row">
              <label class="col-lbl"><input type="checkbox" checked={selectedMedia.autoplay} onchange={(e) => updateMediaItem(selectedMedia.id, { autoplay: (e.currentTarget as HTMLInputElement).checked })} /> Autoplay</label>
              <label class="col-lbl"><input type="checkbox" checked={selectedMedia.loop} onchange={(e) => updateMediaItem(selectedMedia.id, { loop: (e.currentTarget as HTMLInputElement).checked })} /> Loop</label>
              <label class="col-lbl"><input type="checkbox" checked={selectedMedia.muted} onchange={(e) => updateMediaItem(selectedMedia.id, { muted: (e.currentTarget as HTMLInputElement).checked })} /> Muted</label>
            </div>
          </div>
        {:else if !selectedEl}
          <p class="fmt-empty">
            Select any text box, shape, image, table, chart, or media frame on the canvas to adjust geometry, rotation, animations, or data.
          </p>
          <div class="quick-add-box inner-fill">
            <strong>Quick Insert</strong>
            <div class="quick-grid">
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertTextBox()}>+ Text</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertShape('rounded')}>+ Shape</button>
              <button type="button" class="fmt-btn inner-fill" onclick={insertTable}>+ Table</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertChart('bar')}>+ Chart</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => (showEquationModal = true)}>+ Equation</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => (showMediaModal = true)}>+ Video/Audio</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => { webDraftErr = ''; showWebEmbedModal = true; }}>+ Live Web</button>
            </div>
          </div>
        {:else}
          <div class="prop-card inner-fill">
            <div class="prop-head">
              <strong>{selectedEl.kind.toUpperCase()} Object</strong>
              <button type="button" class="mini-act del" onclick={deleteSelectedElement}>Delete</button>
            </div>
            <div class="geom-grid">
              <label>X% <input type="number" value={selectedEl.x} onchange={(e) => handleUpdateElement(selectedEl.id, { x: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>Y% <input type="number" value={selectedEl.y} onchange={(e) => handleUpdateElement(selectedEl.id, { y: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>W% <input type="number" value={selectedEl.w} onchange={(e) => handleUpdateElement(selectedEl.id, { w: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>H% <input type="number" value={selectedEl.h} onchange={(e) => handleUpdateElement(selectedEl.id, { h: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>Rot° <input type="number" min="-360" max="360" value={selectedEl.rotation ?? 0} onchange={(e) => handleUpdateElement(selectedEl.id, { rotation: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>Opacity <input type="number" step="0.1" min="0.1" max="1" value={selectedEl.opacity ?? 1} onchange={(e) => handleUpdateElement(selectedEl.id, { opacity: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
            </div>
            <label class="range-lbl">
              Rotation ({selectedEl.rotation ?? 0}°)
              <input
                type="range"
                min="-180"
                max="180"
                value={selectedEl.rotation ?? 0}
                oninput={(e) => handleUpdateElement(selectedEl.id, { rotation: Number((e.currentTarget as HTMLInputElement).value) }, false)}
                onchange={() => handleUpdateElement(selectedEl.id, {}, true)}
              />
            </label>
            <div class="prop-row">
              <button type="button" class="mini-act" title="Rotate -90°" onclick={() => handleUpdateElement(selectedEl.id, { rotation: ((selectedEl.rotation ?? 0) - 90) }, true)}>−90°</button>
              <button type="button" class="mini-act" title="Reset rotation" onclick={() => handleUpdateElement(selectedEl.id, { rotation: 0 }, true)}>0°</button>
              <button type="button" class="mini-act" title="Rotate +90°" onclick={() => handleUpdateElement(selectedEl.id, { rotation: ((selectedEl.rotation ?? 0) + 90) }, true)}>+90°</button>
              <button type="button" class="mini-act" title="Flip Horizontal" onclick={() => handleUpdateElement(selectedEl.id, { flip_h: !selectedEl.flip_h }, true)}>⇄</button>
              <button type="button" class="mini-act" title="Flip Vertical" onclick={() => handleUpdateElement(selectedEl.id, { flip_v: !selectedEl.flip_v }, true)}>⇅</button>
              <label class="col-lbl">
                <input
                  type="checkbox"
                  checked={Boolean(selectedEl.shadow)}
                  onchange={(e) => handleUpdateElement(selectedEl.id, { shadow: (e.currentTarget as HTMLInputElement).checked }, true)}
                />
                Shadow
              </label>
            </div>
            <div class="morph-row">
              <input
                type="text"
                class="prop-input inner-fill"
                placeholder="!!name"
                aria-label="Morph match name"
                title={morphMatchHint || 'Optional !!name for Morph transition matching'}
                value={selectedExtEl?.label ?? ''}
                oninput={(e) => handleUpdateElement(selectedEl.id, { label: (e.currentTarget as HTMLInputElement).value }, false)}
                onblur={() => handleUpdateElement(selectedEl.id, {}, true)}
              />
              {#if morphMatchHint}
                <span class="morph-dot" title={morphMatchHint}>✦</span>
              {/if}
            </div>
            {#if selectedEl.kind === 'text' || selectedEl.kind === 'shape'}
              <label class="action-link-field">
                <span>Action Link (Present Click)</span>
                <select
                  class="rib-sel inner-fill"
                  aria-label="Action link target slide"
                  value={deckMeta.actionLinks?.[selectedEl.id] ?? ''}
                  onchange={(e) => setElementActionLink(selectedEl.id, (e.currentTarget as HTMLSelectElement).value)}
                >
                  <option value="">None</option>
                  {#each slides as s, idx (s.id)}
                    <option value={s.id}>Slide {idx + 1}: {s.heading || `Slide ${idx + 1}`}</option>
                  {/each}
                </select>
              </label>
            {/if}
          </div>

          <div class="prop-card inner-fill">
            <div class="prop-head">
              <strong>Element Animation</strong>
              <button type="button" class="mini-act" onclick={previewSlideAnimations} title="Preview animations on slide">▶ Preview</button>
            </div>
            <select
              class="rib-sel inner-fill"
              aria-label="Animation preset"
              value={selectedAnim?.preset ?? 'none'}
              onchange={(e) => {
                const nextPreset = (e.currentTarget as HTMLSelectElement).value as ExtendedAnimPreset;
                updateElementAnim(selectedEl.id, { preset: nextPreset });
              }}
            >
              {#each ANIM_PRESETS as p (p.id)}
                <option value={p.id}>{p.icon} {p.label}{p.category !== 'none' ? ` (${p.category})` : ''}</option>
              {/each}
            </select>
            {#if selectedAnim && selectedAnim.preset !== 'none'}
              <div class="geom-grid">
                <label>
                  Order
                  <input
                    type="number"
                    min="1"
                    max="20"
                    value={selectedAnim.order}
                    onchange={(e) => updateElementAnim(selectedEl.id, { order: Number((e.currentTarget as HTMLInputElement).value) })}
                  />
                </label>
                <label>
                  Delay ms
                  <input
                    type="number"
                    min="0"
                    max="5000"
                    step="100"
                    value={selectedAnim.delayMs}
                    onchange={(e) => updateElementAnim(selectedEl.id, { delayMs: Number((e.currentTarget as HTMLInputElement).value) })}
                  />
                </label>
              </div>
            {/if}
          </div>

          {#if selectedEl.kind === 'text'}
            <div class="prop-card inner-fill">
              <strong>Typography</strong>
              <textarea
                bind:this={propTextAreaEl}
                class="prop-textarea inner-fill"
                rows="4"
                value={selectedEl.text ?? ''}
                oninput={(e) => handleUpdateElement(selectedEl.id, { text: (e.currentTarget as HTMLTextAreaElement).value }, false)}
                onblur={() => handleUpdateElement(selectedEl.id, {}, true)}
              ></textarea>
              <div class="prop-row">
                <FontFamilyPicker
                  compact={true}
                  value={selectedEl.font_family || 'Segoe UI'}
                  title="System font family"
                  onChange={(fam) => handleUpdateElement(selectedEl.id, { font_family: fam }, true)}
                />
                <input
                  type="number"
                  min="10"
                  max="84"
                  class="num-sm inner-fill"
                  value={selectedEl.font_size ?? 20}
                  onchange={(e) => handleUpdateElement(selectedEl.id, { font_size: Number((e.currentTarget as HTMLInputElement).value) }, true)}
                />
              </div>
              <div class="prop-row">
                <label class="col-lbl" title="Automatically shrink text to fit inside box">
                  <input
                    type="checkbox"
                    checked={Boolean(selectedEl.auto_fit)}
                    onchange={(e) => handleUpdateElement(selectedEl.id, { auto_fit: (e.currentTarget as HTMLInputElement).checked }, true)}
                  />
                  Auto-Fit Text
                </label>
              </div>
              <div class="prop-row">
                <ColorPalettePicker
                  value={selectedEl.color || activeTheme.ink}
                  variant="text"
                  title="Text color palettes"
                  onChange={(hex) => handleUpdateElement(selectedEl.id, { color: hex }, true)}
                />
                {#if hasEyeDropper}
                  <button type="button" class="fmt-btn inner-fill" title="Sample text color with Eyedropper" onclick={() => void sampleEyedropper('text')}>💧</button>
                {/if}
                <ColorPalettePicker
                  value={selectedEl.bg_color || activeTheme.bg}
                  variant="swatch"
                  label="Fill"
                  title="Text box fill palettes"
                  allowClear={true}
                  onChange={(hex) => handleUpdateElement(selectedEl.id, { bg_color: hex }, true)}
                  onClear={() => handleUpdateElement(selectedEl.id, { bg_color: '' }, true)}
                />
              </div>
            </div>
          {:else if selectedEl.kind === 'shape'}
            <div class="prop-card inner-fill">
              <strong>Shape Style</strong>
              <select
                class="rib-sel inner-fill"
                value={selectedEl.shape_kind || 'rounded'}
                onchange={(e) => handleUpdateElement(selectedEl.id, { shape_kind: (e.currentTarget as HTMLSelectElement).value as ShapeKind }, true)}
              >
                <option value="rounded">Rounded Rect</option>
                <option value="rect">Rectangle</option>
                <option value="circle">Circle / Oval</option>
                <option value="arrow">Right Arrow</option>
                <option value="callout">Callout Bubble</option>
                <option value="triangle">Triangle</option>
                <option value="diamond">Diamond</option>
                <option value="star">5-Point Star</option>
                <option value="badge">Pill Badge</option>
                <option value="line">Line</option>
              </select>
              <input
                type="text"
                class="prop-input inner-fill"
                placeholder="Shape label..."
                value={selectedEl.text ?? ''}
                oninput={(e) => handleUpdateElement(selectedEl.id, { text: (e.currentTarget as HTMLInputElement).value }, false)}
              />
              <div class="prop-row">
                <ColorPalettePicker
                  value={selectedEl.fill || '#1E3A5F'}
                  variant="swatch"
                  label="Fill"
                  title="Shape fill color palettes"
                  onChange={(hex) => handleUpdateElement(selectedEl.id, { fill: hex }, true)}
                />
                {#if hasEyeDropper}
                  <button type="button" class="fmt-btn inner-fill" title="Sample fill color with Eyedropper" onclick={() => void sampleEyedropper('fill')}>💧</button>
                {/if}
                <ColorPalettePicker
                  value={selectedEl.stroke || '#FF7A3D'}
                  variant="swatch"
                  label="Stroke"
                  title="Shape border color palettes"
                  onChange={(hex) => handleUpdateElement(selectedEl.id, { stroke: hex }, true)}
                />
              </div>
            </div>
          {:else if selectedEl.kind === 'image'}
            <div class="prop-card inner-fill">
              <strong>Image Options</strong>
              <div class="prop-row">
                <button type="button" class="fmt-btn inner-fill" class:active-fmt={(selectedEl.fit ?? 'contain') === 'contain'} onclick={() => handleUpdateElement(selectedEl.id, { fit: 'contain' }, true)}>Fit Contain</button>
                <button type="button" class="fmt-btn inner-fill" class:active-fmt={selectedEl.fit === 'cover'} onclick={() => handleUpdateElement(selectedEl.id, { fit: 'cover' }, true)}>Fill Cover</button>
              </div>
              <div class="prop-row">
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  disabled={!selectedEl.filename}
                  onclick={() => (showCropModal = true)}
                >
                  ✂ Crop Box
                </button>
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  onclick={resetSelectedImage}
                  title="Reset shape mask, color filter, crop, flip, and rotation"
                >
                  ↺ Reset Image
                </button>
              </div>

              <div class="img-sub-head">Crop to Shape</div>
              <div class="img-chip-grid">
                {#each ([
                  { id: 'rect', label: '▭ Rect' },
                  { id: 'rounded', label: '▢ Round' },
                  { id: 'circle', label: '◯ Circle' },
                  { id: 'diamond', label: '◇ Diamond' },
                  { id: 'hexagon', label: '⬡ Hex' },
                  { id: 'pill', label: '⬭ Pill' },
                  { id: 'triangle', label: '△ Tri' }
                ] as const) as sh (sh.id)}
                  <button
                    type="button"
                    class="fmt-btn inner-fill"
                    class:active-fmt={(selectedEl.crop_shape ?? 'rect') === sh.id}
                    onclick={() => handleUpdateElement(selectedEl.id, { crop_shape: sh.id as ImageCropShape }, true)}
                  >
                    {sh.label}
                  </button>
                {/each}
              </div>

              <div class="img-sub-head">Color Filter</div>
              <div class="img-chip-grid">
                {#each ([
                  { id: 'none', label: 'None' },
                  { id: 'grayscale', label: 'Grayscale' },
                  { id: 'warm', label: 'Warm' },
                  { id: 'high_contrast', label: 'Hi-Contrast' },
                  { id: 'soft_fade', label: 'Soft Fade' }
                ] as const) as flt (flt.id)}
                  <button
                    type="button"
                    class="fmt-btn inner-fill"
                    class:active-fmt={(selectedEl.color_filter ?? 'none') === flt.id}
                    onclick={() => handleUpdateElement(selectedEl.id, { color_filter: flt.id as ImageColorFilter }, true)}
                  >
                    {flt.label}
                  </button>
                {/each}
              </div>

              <label class="range-lbl">
                Alt-Text (Accessibility)
                <input
                  type="text"
                  class="prop-input inner-fill"
                  placeholder="Describe image for screen readers..."
                  value={selectedEl.alt_text ?? ''}
                  oninput={(e) => handleUpdateElement(selectedEl.id, { alt_text: (e.currentTarget as HTMLInputElement).value }, false)}
                  onblur={() => scheduleSave()}
                />
              </label>

              <label class="range-lbl">
                Corner Radius ({selectedEl.radius ?? 8}px)
                <input type="range" min="0" max="40" value={selectedEl.radius ?? 8} oninput={(e) => handleUpdateElement(selectedEl.id, { radius: Number((e.currentTarget as HTMLInputElement).value) }, false)} />
              </label>
              <button type="button" class="fmt-btn inner-fill" onclick={openGalleryModal}>Swap from Juno Gallery</button>
            </div>
          {:else if selectedEl.kind === 'table'}
            <div class="prop-card inner-fill">
              <strong>Table Grid</strong>
              <div class="quick-grid">
                <button type="button" class="fmt-btn inner-fill" onclick={() => tableMutate('addRow')}>+ Row</button>
                <button type="button" class="fmt-btn inner-fill" onclick={() => tableMutate('delRow')}>− Row</button>
                <button type="button" class="fmt-btn inner-fill" onclick={() => tableMutate('addCol')}>+ Col</button>
                <button type="button" class="fmt-btn inner-fill" onclick={() => tableMutate('delCol')}>− Col</button>
              </div>
              <ColorPalettePicker
                value={selectedEl.accent_color || activeTheme.accent}
                variant="swatch"
                label="Header Accent"
                title="Table header accent palettes"
                onChange={(hex) => handleUpdateElement(selectedEl.id, { accent_color: hex }, true)}
              />
              <p class="fmt-empty">Click any cell directly on the slide canvas to edit its value.</p>
            </div>
          {:else if selectedEl.kind === 'chart'}
            <div class="prop-card inner-fill">
              <strong>Chart Data (Exports Natively to .pptx)</strong>
              <select
                class="rib-sel inner-fill"
                value={selectedEl.chart_type || 'bar'}
                onchange={(e) => handleUpdateElement(selectedEl.id, { chart_type: (e.currentTarget as HTMLSelectElement).value as ChartKind }, true)}
              >
                <option value="bar">Bar Chart</option>
                <option value="line">Line Chart</option>
                <option value="pie">Pie Chart</option>
                <option value="donut">Donut Chart</option>
              </select>
              <input
                type="text"
                class="prop-input inner-fill"
                placeholder="Chart title..."
                value={selectedEl.title ?? ''}
                oninput={(e) => handleUpdateElement(selectedEl.id, { title: (e.currentTarget as HTMLInputElement).value }, false)}
              />
              <div class="chart-rows">
                {#each selectedEl.labels ?? [] as lbl, idx}
                  <div class="chart-row">
                    <input
                      type="text"
                      class="prop-input inner-fill"
                      value={lbl}
                      onchange={(e) => chartUpdatePoint(idx, (e.currentTarget as HTMLInputElement).value, selectedEl.values?.[idx] ?? 0)}
                    />
                    <input
                      type="number"
                      class="num-sm inner-fill"
                      value={selectedEl.values?.[idx] ?? 0}
                      onchange={(e) => chartUpdatePoint(idx, lbl, Number((e.currentTarget as HTMLInputElement).value))}
                    />
                    <button type="button" class="mini-act del" onclick={() => chartRemovePoint(idx)}>×</button>
                  </div>
                {/each}
              </div>
              <button type="button" class="fmt-btn inner-fill" onclick={chartAddPoint}>+ Add Data Point</button>
            </div>
          {:else if selectedEl.kind === 'connector'}
            <div class="prop-card inner-fill">
              <strong>Smart Connector</strong>
              <select
                class="rib-sel inner-fill"
                aria-label="Connector routing style"
                value={selectedEl.connector_style || 'straight'}
                onchange={(e) =>
                  handleUpdateElement(selectedEl.id, { connector_style: (e.currentTarget as HTMLSelectElement).value as ConnectorStyle }, true)}
              >
                <option value="straight">Straight Arrow</option>
                <option value="elbow">Elbow (Orthogonal)</option>
                <option value="curved">Curved Bezier</option>
              </select>
              <ColorPalettePicker
                value={selectedEl.stroke || activeTheme.accent}
                variant="swatch"
                label="Line Color"
                title="Connector stroke color"
                onChange={(hex) => handleUpdateElement(selectedEl.id, { stroke: hex }, true)}
              />
              <label class="range-lbl">
                Stroke Width ({selectedEl.stroke_width ?? 3}px)
                <input
                  type="range"
                  min="1"
                  max="10"
                  step="1"
                  value={selectedEl.stroke_width ?? 3}
                  oninput={(e) => handleUpdateElement(selectedEl.id, { stroke_width: Number((e.currentTarget as HTMLInputElement).value) }, false)}
                  onchange={() => handleUpdateElement(selectedEl.id, {}, true)}
                />
              </label>
              <div class="prop-row">
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  class:active-pill={selectedEl.arrow_end !== false}
                  onclick={() => handleUpdateElement(selectedEl.id, { arrow_end: selectedEl.arrow_end === false }, true)}
                >End Arrow</button>
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  class:active-pill={Boolean(selectedEl.arrow_start)}
                  onclick={() => handleUpdateElement(selectedEl.id, { arrow_start: !selectedEl.arrow_start }, true)}
                >Start Arrow</button>
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  class:active-pill={Boolean(selectedEl.dashed)}
                  onclick={() => handleUpdateElement(selectedEl.id, { dashed: !selectedEl.dashed }, true)}
                >Dashed</button>
              </div>
              <p class="fmt-empty">
                {selectedEl.start_el_id || selectedEl.end_el_id
                  ? 'Snapped to shape ports — moving or resizing connected shapes updates this connector automatically.'
                  : 'Drag either orange endpoint handle onto a shape port to snap.'}
              </p>
            </div>
          {:else if selectedExtEl && selectedExtEl.kind === 'web_embed'}
            <div class="prop-card inner-fill">
              <strong>Live Website Embed</strong>
              <input
                type="url"
                class="prop-input inner-fill"
                placeholder="https://example.com or http://localhost:3000"
                value={selectedExtEl.url ?? ''}
                onchange={(e) => {
                  const clean = sanitizeWebUrl((e.currentTarget as HTMLInputElement).value);
                  if (!clean) {
                    onNotify('Only http:// and https:// URLs are allowed.');
                    return;
                  }
                  handleUpdateElement(selectedExtEl.id, { url: clean }, true);
                  reloadWebEmbed(selectedExtEl.id);
                }}
              />
              <input
                type="text"
                class="prop-input inner-fill"
                placeholder="Display title..."
                value={selectedExtEl.title ?? ''}
                oninput={(e) => handleUpdateElement(selectedExtEl.id, { title: (e.currentTarget as HTMLInputElement).value }, false)}
                onblur={() => handleUpdateElement(selectedExtEl.id, {}, true)}
              />
              <label class="range-lbl">
                Zoom Scale ({Math.round((selectedExtEl.zoom ?? 1) * 100)}%)
                <input
                  type="range"
                  min="50"
                  max="125"
                  step="5"
                  value={Math.round((selectedExtEl.zoom ?? 1) * 100)}
                  oninput={(e) => handleUpdateElement(selectedExtEl.id, { zoom: Number((e.currentTarget as HTMLInputElement).value) / 100 }, false)}
                  onchange={() => handleUpdateElement(selectedExtEl.id, {}, true)}
                />
              </label>
              <div class="prop-row">
                <button
                  type="button"
                  class="fmt-btn inner-fill"
                  onclick={() => handleUpdateElement(selectedExtEl.id, { interactive: !selectedExtEl.interactive }, true)}
                >
                  {selectedExtEl.interactive ? '✥ Lock Drag' : '🖱 Interact'}
                </button>
                <button type="button" class="fmt-btn inner-fill" onclick={() => reloadWebEmbed(selectedExtEl.id)}>↻ Reload</button>
              </div>
              <button
                type="button"
                class="fmt-btn inner-fill"
                onclick={() => void openNativeWebOverlay(selectedExtEl.url || '', selectedExtEl.title || 'Live Web')}
              >
                ↗ Open Native Overlay Window
              </button>
            </div>
          {/if}
        {/if}
      </div>
    {:else if sidebarTab === 'grammar'}
      <div class="insp-body">
        <ProofreadSidebar
          findings={visibleFindings}
          {dialect}
          register={grammarRegister}
          readability={grammarResult?.readability ?? null}
          elapsedMs={grammarMs}
          ignoredCount={ignoredKeys.length}
          activeFindingId={hoveredFinding?.finding.id ?? null}
          onAccept={(f, r) => applyGrammarFixOnSlide(f, r)}
          onDismiss={dismissGrammarFinding}
          onAddDictionary={addWordToDict}
          onRestoreIgnored={() => {
            ignoredKeys = [];
            void runSlideGrammar();
          }}
          onConvertDialect={handleConvertSlideDialect}
          onChangeRegister={(reg) => {
            grammarRegister = reg;
            void runSlideGrammar();
          }}
          onAskAiStrengthen={handleOptInAiRewrite}
        />
      </div>
    {:else if sidebarTab === 'dictionary'}
      <div class="insp-body">
        <WordDictionarySidebar sourceLabel={deckTitle || 'Juno Slides'} {onNotify} />
      </div>
    {:else}
      <div class="insp-body">
        <div class="tr-controls">
          <select bind:value={trSource} onchange={runSlideTranslate} class="rib-sel inner-fill" aria-label="Source language">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
          <button
            type="button"
            class="fmt-btn inner-fill"
            onclick={() => {
              const tmp = trSource;
              trSource = trTarget;
              trTarget = tmp;
              void runSlideTranslate();
            }}
          >⇄</button>
          <select bind:value={trTarget} onchange={runSlideTranslate} class="rib-sel inner-fill" aria-label="Target language">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
        </div>
        <p class="tr-scope">Active slide · {trMs} ms</p>
        <div class="tr-out inner-fill">
          <div>{trResult?.translated_text || 'Add text to this slide to translate offline…'}</div>
          {#if trResult?.romaji}
            <div class="tr-rom">Romaji: {trResult.romaji}</div>
          {/if}
        </div>
        <div class="prop-row">
          <button type="button" class="pill-btn inner-fill" onclick={runSlideTranslate}>Refresh</button>
          <button
            type="button"
            class="orange-pop-cta rail-cta"
            disabled={!trResult?.translated_text}
            onclick={() => {
              if (trResult?.translated_text) {
                insertTextBox(trResult.translated_text);
                onNotify(`Added ${LANG_NAMES[trTarget]} translation box to slide.`);
              }
            }}
          >
            + Add as Text Box
          </button>
        </div>
      </div>
    {/if}
  </aside>
  {/if}

  <!-- Docked Visual Animation Timeline Pane -->
  {#if !focusMode && showAnimationPane && activeSlide}
    <AnimationTimelinePane
      open={showAnimationPane}
      elements={activeSlide.elements ?? []}
      anims={deckMeta.anims}
      selectedId={selectedElId}
      playingElId={playingAnimElId}
      onSelect={(id) => handleSelectElement(id, false)}
      onUpdateAnim={updateElementAnim}
      onReorder={reorderSlideAnimations}
      onRemove={(id) => updateElementAnim(id, { preset: 'none', order: 0 })}
      onPlayAll={previewSlideAnimations}
      onClose={() => (showAnimationPane = false)}
    />
  {/if}
</section>

<!-- Custom Slide Shows Modal -->
<CustomShowsModal
  open={showCustomShowsModal}
  {slides}
  customShows={deckMeta.customShows ?? []}
  onSaveShows={(nextShows) => {
    persistDeckMeta({ ...deckMeta, customShows: nextShows });
    scheduleSave();
    onNotify('Saved Custom Shows.');
  }}
  onPresentShow={(sh, cockpit) => {
    showCustomShowsModal = false;
    startPresenter(true, cockpit, false, sh);
  }}
  onClose={() => (showCustomShowsModal = false)}
/>

<!-- Unclipped Fixed-Position New Slide Layout Picker -->
{#if showAddSlideMenu}
  <div class="pop-backdrop" role="presentation" onclick={() => (showAddSlideMenu = false)}></div>
  <div
    class="layout-menu"
    style="left: {addSlideMenuPos.x}px; top: {addSlideMenuPos.y}px;"
  >
    {#each STARTER_LAYOUTS as lay}
      <button type="button" class="drop-item" onclick={() => addSlide(lay.id)}>
        {lay.label}
      </button>
    {/each}
  </div>
{/if}

<!-- Printable Slide Handout & Notes Pages (@media print) -->
<div class="slides-print-sheet layout-{printLayout}" class:aspect-4-3={aspectRatio === '4:3'}>
  {#if printLayout === 'full_slide'}
    {#each slides.filter((s) => !s.hidden) as s, idx (s.id)}
      <div class="print-slide-page">
        <SlideStageEnhancer
          slide={s}
          theme={activeTheme}
          slideNumber={idx + 1}
          totalSlides={slides.length}
          {deckTitle}
          sectionName={resolveSlideSectionName(slides, s.id, deckMeta.sections)}
          {dialect}
          meta={deckMeta}
          readonly={true}
        />
      </div>
    {/each}
  {:else if printLayout === 'notes_page'}
    {#each slides.filter((s) => !s.hidden) as s, idx (s.id)}
      <div class="print-handout-page is-portrait">
        <div class="print-notes-top">
          <div class="print-slide-frame">
            <SlideStageEnhancer
              slide={s}
              theme={activeTheme}
              slideNumber={idx + 1}
              totalSlides={slides.length}
              {deckTitle}
              sectionName={resolveSlideSectionName(slides, s.id, deckMeta.sections)}
              {dialect}
              meta={deckMeta}
              readonly={true}
            />
          </div>
        </div>
        <div class="print-notes-box">
          <div class="print-notes-label">Slide {idx + 1}: {s.heading || 'Untitled'} — Speaker Notes</div>
          <div class="print-notes-body">{s.notes?.trim() || 'No speaker notes.'}</div>
        </div>
      </div>
    {/each}
  {:else if printLayout === 'handout_3_notes'}
    {#each chunkVisibleSlides(3) as pageChunk, pIdx (pIdx)}
      <div class="print-handout-page is-portrait">
        <div class="print-handout-head">{deckTitle} · Handout Page {pIdx + 1}</div>
        <div class="print-3-rows">
          {#each pageChunk as item (item.slide.id)}
            <div class="print-3-row">
              <div class="print-3-slide">
                <SlideStageEnhancer
                  slide={item.slide}
                  theme={activeTheme}
                  slideNumber={item.num}
                  totalSlides={slides.length}
                  {deckTitle}
                  sectionName={resolveSlideSectionName(slides, item.slide.id, deckMeta.sections)}
                  {dialect}
                  meta={deckMeta}
                  mini={true}
                  readonly={true}
                />
              </div>
              <div class="print-3-lines">
                <div class="print-3-caption">Slide {item.num}: {item.slide.heading || ''}</div>
                <div class="ruled-line"></div>
                <div class="ruled-line"></div>
                <div class="ruled-line"></div>
                <div class="ruled-line"></div>
                <div class="ruled-line"></div>
              </div>
            </div>
          {/each}
        </div>
      </div>
    {/each}
  {:else}
    {@const perPage = printLayout === 'handout_2' ? 2 : printLayout === 'handout_4' ? 4 : 6}
    {#each chunkVisibleSlides(perPage) as pageChunk, pIdx (pIdx)}
      <div
        class="print-handout-page"
        class:is-portrait={printLayout === 'handout_2'}
        class:is-landscape={printLayout !== 'handout_2'}
      >
        <div class="print-handout-head">{deckTitle} · Page {pIdx + 1}</div>
        <div class="print-grid grid-{perPage}">
          {#each pageChunk as item (item.slide.id)}
            <div class="print-grid-cell">
              <div class="print-slide-frame">
                <SlideStageEnhancer
                  slide={item.slide}
                  theme={activeTheme}
                  slideNumber={item.num}
                  totalSlides={slides.length}
                  {deckTitle}
                  sectionName={resolveSlideSectionName(slides, item.slide.id, deckMeta.sections)}
                  {dialect}
                  meta={deckMeta}
                  mini={true}
                  readonly={true}
                />
              </div>
              <div class="print-cell-num">Slide {item.num}</div>
            </div>
          {/each}
        </div>
      </div>
    {/each}
  {/if}
</div>

<!-- Phase 8: Accessibility Checker Modal -->
<AccessibilityCheckerModal
  open={showAccessibilityModal}
  {slides}
  theme={activeTheme}
  onJumpToIssue={(slideIdx, elId) => {
    if (slideIdx >= 0 && slideIdx < slides.length) activeSlideIdx = slideIdx;
    selectedElId = elId;
    selectedElIds = [elId];
    showAccessibilityModal = false;
    openInspectorTab('format');
  }}
  onAutoFix={handleA11yAutoFix}
  onClose={() => (showAccessibilityModal = false)}
/>

<!-- Phase 8: Handout & Notes Page Print Layout Modal -->
<HandoutPrintModal
  open={showHandoutPrintModal}
  layout={printLayout}
  slideCount={slides.filter((s) => !s.hidden).length}
  onSelectLayout={(l) => (printLayout = l)}
  onPrint={() => void triggerHandoutPrint(printLayout)}
  onClose={() => (showHandoutPrintModal = false)}
/>

<!-- Local Juno Gallery Image Picker Modal (shared component) -->
<QuickInsertPalette
  open={showSlidesQuickInsert && !presenting}
  x={slidesQuickInsertPos.x}
  y={slidesQuickInsertPos.y}
  title="Insert on Slide"
  items={SLIDES_QUICK_INSERT_ITEMS}
  onSelect={handleSlidesQuickInsertSelect}
  onClose={() => (showSlidesQuickInsert = false)}
/>

<SvgIconPickerModal
  open={showSlidesIconPicker}
  defaultColor={activeTheme.accent || '#F97316'}
  onSelect={insertOfflineIconOnSlide}
  onClose={() => (showSlidesIconPicker = false)}
/>

<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle={galleryPickTarget === 'master_logo' ? 'Choose a local image from Juno Gallery for your Slide Master corner logo' : 'Select any local artwork from Juno Gallery'}
  onSelect={insertGalleryImage}
  onClose={() => {
    showGalleryModal = false;
    galleryPickTarget = 'slide';
  }}
/>

<!-- PowerPoint-Grade Dynamic Slide Header & Footer Modal -->
{#if activeSlide}
  <SlideHeaderFooterModal
    open={showHeaderFooterModal}
    config={resolveEffectiveSlideHf(deckMeta.headerFooter, activeSlide)}
    hasSlideOverride={Boolean(activeSlide.header_footer_override)}
    activeSlideNumber={activeSlideIdx + 1}
    onApplyToSlide={applyHeaderFooterToSlide}
    onApplyToAll={applyHeaderFooterToAll}
    onClearSlideOverride={clearSlideHfOverride}
    onClose={() => (showHeaderFooterModal = false)}
  />
{/if}

<!-- Non-Destructive Image Crop Modal -->
<ImageCropModal
  open={showCropModal && Boolean(selectedEl && selectedEl.kind === 'image' && selectedEl.filename)}
  imageUrl={selectedEl && selectedEl.kind === 'image' ? resolveImageAssetUrl(selectedEl) : ''}
  imageName={selectedEl?.filename ?? ''}
  initialCrop={(selectedEl && deckMeta.crops[selectedEl.id]) ?? { top: 0, right: 0, bottom: 0, left: 0 }}
  onApply={applyImageCrop}
  onClose={() => (showCropModal = false)}
/>

<!-- Offline Equation Block Modal -->
<EquationInsertModal
  open={showEquationModal}
  onInsert={insertEquationBlock}
  onClose={() => (showEquationModal = false)}
/>

<!-- Local Video / Audio Embed Modal -->
<MediaEmbedModal
  open={showMediaModal}
  onInsert={insertMediaItem}
  onClose={() => (showMediaModal = false)}
/>

<!-- Insert Live Website Embed Modal (`Insert -> Live Web`) -->
{#if showWebEmbedModal}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="web-modal-backdrop" onclick={() => (showWebEmbedModal = false)}>
    <div class="web-modal aerogel-rain" onclick={(e) => e.stopPropagation()}>
      <div class="web-modal-head hairline-b">
        <div>
          <h3 class="font-juno-serif">Insert Live Website Embed</h3>
          <p class="web-modal-sub">Interactive demo in Present Mode · Exports as clickable hyperlink card in .pptx</p>
        </div>
        <button type="button" class="fmt-btn inner-fill" onclick={() => (showWebEmbedModal = false)}>✕</button>
      </div>
      <div class="web-modal-body">
        <label class="web-field">
          Website URL (<code>http://</code> or <code>https://</code>, including <code>localhost</code> / LAN / Tailscale)
          <input
            type="url"
            class="prop-input inner-fill"
            bind:value={webDraftUrl}
            placeholder="http://localhost:3000 or https://example.com"
            onkeydown={(e) => e.key === 'Enter' && insertWebEmbedFromModal()}
          />
        </label>
        <label class="web-field">
          Card Title (optional)
          <input type="text" class="prop-input inner-fill" bind:value={webDraftTitle} placeholder="e.g. Live App Demo" />
        </label>
        <label class="range-lbl">
          Initial Zoom ({webDraftZoom}%)
          <input type="range" min="50" max="125" step="5" bind:value={webDraftZoom} />
        </label>
        {#if webDraftErr}
          <div class="web-err">{webDraftErr}</div>
        {/if}
      </div>
      <div class="web-modal-foot hairline-t">
        <button type="button" class="fmt-btn inner-fill" onclick={() => (showWebEmbedModal = false)}>Cancel</button>
        <button type="button" class="orange-pop-cta rail-cta" onclick={insertWebEmbedFromModal}>Embed Live Web</button>
      </div>
    </div>
  </div>
{/if}

<!-- Hover-to-Improve Grammar Diff Card on Slide Text -->
{#if hoveredFinding}
  <HoverDiffCard
    finding={hoveredFinding.finding}
    x={hoveredFinding.x}
    y={hoveredFinding.y}
    onAccept={(f, r) => applyGrammarFixOnSlide(f, r, hoveredFinding?.elementId)}
    onDismiss={dismissGrammarFinding}
    onAddDictionary={addWordToDict}
    onAskAiRewrite={(f) => {
      hoveredFinding = null;
      onAskAi(`Rewrite this slide sentence (${dialect}) concisely:\n\n"${f.sentence_text || f.original}"`);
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
        if (!pointerInCard) hoveredFinding = null;
        hoverCloseTimer = null;
      }, 220);
    }}
  />
{/if}

<ContextMenu
  open={ctxMenu.open}
  x={ctxMenu.x}
  y={ctxMenu.y}
  items={ctxMenu.items}
  miniToolbar={slidesMiniToolbar}
  onClose={() => (ctxMenu = { ...ctxMenu, open: false })}
/>

<!-- Pro Fullscreen & Presenter View Overlay -->
<div class:aspect-4-3={aspectRatio === '4:3'}>
<PresenterViewOverlay
  bind:this={presenterOverlayRef}
  open={presenting}
  {presenterCockpit}
  {slides}
  {activeSlideIdx}
  {activeSlide}
  {nextSlide}
  {deckTitle}
  {dialect}
  theme={activeTheme}
  meta={deckMeta}
  {revealStep}
  maxBuildStep={maxBuildStepOnSlide}
  {presentSeconds}
  {slideSeconds}
  {rehearsing}
  slideBudgetSec={activeSlideBudgetSec}
  {jumpBuffer}
  {timerPaused}
  {laserMode}
  {inkMode}
  {spotlightMode}
  {magnifyMode}
  showGrid={showPresenterGrid}
  {screenBlank}
  onToggleCockpit={() => (presenterCockpit = !presenterCockpit)}
  onTogglePauseTimer={() => (timerPaused = !timerPaused)}
  onResetTimer={() => {
    presentSeconds = 0;
    slideSeconds = 0;
    timerPaused = false;
  }}
  onToggleLaser={() => {
    laserMode = !laserMode;
    if (laserMode) {
      inkMode = false;
      highlighterMode = false;
      spotlightMode = false;
      magnifyMode = false;
    }
  }}
  onToggleInk={() => {
    inkMode = !inkMode;
    if (inkMode) {
      laserMode = false;
      highlighterMode = false;
      spotlightMode = false;
      magnifyMode = false;
    }
  }}
  onToggleSpotlight={() => {
    spotlightMode = !spotlightMode;
    if (spotlightMode) {
      laserMode = false;
      inkMode = false;
      highlighterMode = false;
      magnifyMode = false;
    }
  }}
  onToggleMagnify={() => {
    magnifyMode = !magnifyMode;
    if (magnifyMode) {
      laserMode = false;
      inkMode = false;
      highlighterMode = false;
      spotlightMode = false;
    }
  }}
  onToggleGrid={() => (showPresenterGrid = !showPresenterGrid)}
  onSetBlank={(mode) => (screenBlank = mode)}
  onJumpSlide={jumpToPresenterSlide}
  onPrev={presenterRetreat}
  onNext={presenterAdvance}
  onResetBuilds={() => {
    revealStep = 0;
  }}
  onExit={stopPresenter}
/>
</div>

<!-- Rehearsal Summary Modal -->
{#if rehearsalSummary}
  {@const sum = rehearsalSummary}
  {@const pacingPct = sum.targetSec > 0 ? Math.round((sum.totalSec / sum.targetSec) * 100) : 0}
  {@const slideRows = Object.entries(sum.timings)
    .map(([sid, sec]) => {
      const idx = slides.findIndex((s) => s.id === sid);
      return {
        id: sid,
        num: idx >= 0 ? idx + 1 : 0,
        title: idx >= 0 ? (slides[idx].heading || `Slide ${idx + 1}`) : 'Removed slide',
        sec
      };
    })
    .sort((a, b) => b.sec - a.sec)}
  {@const maxRowSec = Math.max(1, ...slideRows.map((r) => r.sec))}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="web-modal-backdrop" onclick={() => (rehearsalSummary = null)}>
    <div class="web-modal rehearsal-modal aerogel-rain" onclick={(e) => e.stopPropagation()}>
      <div class="web-modal-head hairline-b">
        <div>
          <h3 class="font-juno-serif">Rehearsal Pacing Summary</h3>
          <p class="web-modal-sub">Review per-slide timing before saving to this deck</p>
        </div>
        <button type="button" class="fmt-btn inner-fill" onclick={() => (rehearsalSummary = null)}>✕</button>
      </div>
      <div class="web-modal-body">
        <div class="reh-metrics">
          <div class="reh-kpi inner-fill">
            <span class="reh-kpi-lbl">Total Time</span>
            <strong class="reh-kpi-val">{formatSecClock(sum.totalSec)}</strong>
          </div>
          <div class="reh-kpi inner-fill">
            <span class="reh-kpi-lbl">Target</span>
            <strong class="reh-kpi-val">{sum.targetSec > 0 ? formatSecClock(sum.targetSec) : 'None'}</strong>
          </div>
          {#if sum.targetSec > 0}
            <div
              class="reh-kpi inner-fill"
              class:reh-ok={pacingPct <= 100}
              class:reh-warn={pacingPct > 100 && pacingPct <= 125}
              class:reh-over={pacingPct > 125}
            >
              <span class="reh-kpi-lbl">Pace</span>
              <strong class="reh-kpi-val">{pacingPct}%</strong>
            </div>
          {/if}
        </div>
        <div class="reh-list-head">Slowest Slides ({slideRows.length} recorded)</div>
        {#if slideRows.length === 0}
          <p class="web-modal-sub">No slide durations recorded.</p>
        {:else}
          <div class="reh-rows">
            {#each slideRows as row (row.id)}
              <div class="reh-row inner-fill">
                <div class="reh-row-top">
                  <span class="reh-row-title">{row.num > 0 ? `${row.num}. ` : ''}{row.title}</span>
                  <strong class="reh-row-sec">{formatSecClock(row.sec)}</strong>
                </div>
                <div class="reh-bar-track">
                  <div class="reh-bar-fill" style="width:{Math.max(4, Math.round((row.sec / maxRowSec) * 100))}%;"></div>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
      <div class="web-modal-foot hairline-t">
        <button type="button" class="fmt-btn inner-fill" onclick={() => (rehearsalSummary = null)}>Discard</button>
        <button
          type="button"
          class="orange-pop-cta rail-cta"
          disabled={slideRows.length === 0}
          onclick={saveRehearsedTimings}
        >Save Timings</button>
      </div>
    </div>
  </div>
{/if}

<!-- Present Mode Highlighter Canvas & Floating Highlighter Pill (alongside Laser & Ink Pen) -->
{#if presenting && !showPresenterGrid && screenBlank === 'none' && presentStageRect && !fullSizeWebEl}
  <canvas
    bind:this={hlCanvasEl}
    class="pres-hl-canvas"
    class:active={highlighterMode}
    width="1280"
    height="720"
    style="left:{presentStageRect.left}px; top:{presentStageRect.top}px; width:{presentStageRect.width}px; height:{presentStageRect.height}px;"
    onpointerdown={handleHlPointerDown}
    onpointermove={handleHlPointerMove}
    onpointerup={handleHlPointerUp}
    onpointerleave={handleHlPointerUp}
  ></canvas>
  <div class="pres-hl-dock">
    <button
      type="button"
      class="pw-btn"
      class:accent={highlighterMode}
      title="Highlighter Pen (H)"
      onclick={() => {
        highlighterMode = !highlighterMode;
        if (highlighterMode) {
          laserMode = false;
          inkMode = false;
          spotlightMode = false;
          magnifyMode = false;
        }
      }}
    >
      🖍 Highlighter (H)
    </button>
    {#if highlighterMode}
      {#each ['#fde047', '#6ee7b7', '#f9a8d4', '#fdba74'] as col}
        <button
          type="button"
          class="hl-dot"
          class:active={highlighterColor === col}
          style="background:{col};"
          aria-label="Highlighter color {col}"
          onclick={() => (highlighterColor = col)}
        ></button>
      {/each}
      <button type="button" class="pw-btn" onclick={clearHighlighterCanvas}>Clear</button>
    {/if}
    {#if summaryZoomReturnInfo}
      <button
        type="button"
        class="pw-btn"
        class:accent={summaryZoomReturnInfo.isLastInSection}
        title="Return to Summary Zoom overview slide"
        onclick={() => jumpToPresenterSlide(summaryZoomReturnInfo.zoomIdx)}
      >
        ↩ {summaryZoomReturnInfo.isLastInSection ? 'End of Section · Summary Zoom' : 'Summary Zoom'}
      </button>
    {/if}
  </div>
{/if}

<!-- Present Mode GPU Morph Overlay (aligned precisely over .pres-stage-wrap) -->
{#if presenting && morphOverlay && morphOverlay.target === 'present' && presentStageRect}
  {#key morphOverlay.runId}
    <div
      class="morph-stage-overlay is-present"
      style="left:{presentStageRect.left}px; top:{presentStageRect.top}px; width:{presentStageRect.width}px; height:{presentStageRect.height}px; {morphOverlay.bgStyle}"
    >
      <div
        class="morph-bg-from"
        style={morphOverlay.fromBgStyle}
        use:animateMorphBgCrossfade={{ runId: morphOverlay.runId, durationMs: morphOverlay.durationMs, easing: morphOverlay.easing }}
      ></div>
      {#each morphOverlay.items as item (item.key)}
        {@const refEl = item.toEl ?? item.fromEl}
        {#if refEl}
          {@const needsTextCrossfade = Boolean(
            item.role === 'matched' &&
            item.fromEl &&
            item.toEl &&
            item.fromEl.kind === 'text' &&
            item.toEl.kind === 'text' &&
            ((item.fromEl.text || '') !== (item.toEl.text || '') || (item.fromEl.color || '') !== (item.toEl.color || ''))
          )}
          <div
            class="morph-clone"
            style="left:{refEl.x}%; top:{refEl.y}%; width:{refEl.w}%; height:{refEl.h}%; z-index:{refEl.z ?? 1};"
            use:animateMorphElement={{ runId: morphOverlay.runId, item, durationMs: morphOverlay.durationMs, easing: morphOverlay.easing, stageWidth: presentStageRect.width, stageHeight: presentStageRect.height }}
          >
            {#if needsTextCrossfade && item.fromEl && item.toEl}
              <div class="morph-xfade-layer" data-morph-from-layer style="color:{sanitizeCssColor(item.fromEl.color, sanitizeCssColor(activeTheme.ink, '#f8fafc'))};">
                {@render renderMorphCloneBody(item.fromEl, presentStageRect.width)}
              </div>
              <div class="morph-xfade-layer" data-morph-to-layer style="color:{sanitizeCssColor(item.toEl.color, sanitizeCssColor(activeTheme.ink, '#f8fafc'))};">
                {@render renderMorphCloneBody(item.toEl, presentStageRect.width)}
              </div>
            {:else}
              {@render renderMorphCloneBody(refEl, presentStageRect.width)}
            {/if}
          </div>
        {/if}
      {/each}
    </div>
  {/key}
{/if}

<!-- Present Mode Live Interactive Website Embeds (with Floating Full-Size Demo Toggle) -->
{#if presenting && !showPresenterGrid && screenBlank === 'none' && activeWebEmbeds.length > 0 && presentStageRect && !fullSizeWebEl}
  <div
    class="present-web-layer"
    style="left:{presentStageRect.left}px; top:{presentStageRect.top}px; width:{presentStageRect.width}px; height:{presentStageRect.height}px;"
  >
    {#each activeWebEmbeds as wel (wel.id)}
      {@const safeUrl = sanitizeWebUrl(wel.url || '')}
      {@const zScale = Math.max(0.5, Math.min(1.25, wel.zoom ?? 1))}
      <div
        class="present-web-frame"
        style="left:{wel.x}%; top:{wel.y}%; width:{wel.w}%; height:{wel.h}%; transform: rotate({wel.rotation ?? 0}deg);"
      >
        <div class="present-web-float">
          <button type="button" class="pw-btn" title="Expand to 100% Full-Size Demo" onclick={() => (fullSizeWebElId = wel.id)}>⛶ Full-Size</button>
          <button type="button" class="pw-btn" title="Reload live website" onclick={() => reloadWebEmbed(wel.id)}>↻</button>
          <button type="button" class="pw-btn" title="Site blocked? Open Native Overlay Window" onclick={() => void openNativeWebOverlay(safeUrl, wel.title || 'Live Web')}>↗ Overlay</button>
        </div>
        {#if safeUrl}
          {#if loadedWebEmbedIds[wel.id]}
            {#key `pres_${wel.id}_${webReloadNonce[wel.id] ?? 0}`}
              <iframe
                src={safeUrl}
                title={wel.title || 'Live Website'}
                class="web-iframe"
                style="width:{(100 / zScale).toFixed(2)}%; height:{(100 / zScale).toFixed(2)}%; transform: scale({zScale});"
                sandbox={webIframeSandbox(safeUrl)}
              ></iframe>
            {/key}
          {:else}
            <div class="web-consent-gate">
              <span class="web-consent-host">{safeUrl}</span>
              <button
                type="button"
                class="pw-btn accent"
                onclick={() => (loadedWebEmbedIds = { ...loadedWebEmbedIds, [wel.id]: true })}
              >
                Click to Load Live Website
              </button>
            </div>
          {/if}
        {:else}
          <div class="web-invalid">Blocked or invalid URL</div>
        {/if}
      </div>
    {/each}
  </div>
{/if}

<!-- Full-Size Live Web Demo Mode (100% Fullscreen over Slide without Leaving Juno) -->
{#if presenting && fullSizeWebEl}
  {@const safeUrl = sanitizeWebUrl(fullSizeWebEl.url || '')}
  <div class="fullsize-web-overlay">
    <div class="fullsize-web-hud">
      <span class="fs-url">🌐 {fullSizeWebEl.title || safeUrl}</span>
      <div class="fs-acts">
        <button type="button" class="pw-btn" onclick={() => reloadWebEmbed(fullSizeWebEl.id)}>↻ Reload</button>
        <button type="button" class="pw-btn" onclick={() => void openNativeWebOverlay(safeUrl, fullSizeWebEl.title || 'Live Web')}>↗ Native Overlay</button>
        <button type="button" class="pw-btn accent" onclick={() => (fullSizeWebElId = null)}>← Back to Slide (Esc)</button>
      </div>
    </div>
    {#if safeUrl}
      {#if loadedWebEmbedIds[fullSizeWebEl.id]}
        {#key `fs_${fullSizeWebEl.id}_${webReloadNonce[fullSizeWebEl.id] ?? 0}`}
          <iframe
            src={safeUrl}
            title={fullSizeWebEl.title || 'Full-Size Live Demo'}
            class="fullsize-iframe"
            sandbox={webIframeSandbox(safeUrl)}
          ></iframe>
        {/key}
      {:else}
        <div class="web-consent-gate is-full">
          <span class="web-consent-host">{safeUrl}</span>
          <button
            type="button"
            class="pw-btn accent"
            onclick={() => (loadedWebEmbedIds = { ...loadedWebEmbedIds, [fullSizeWebEl.id]: true })}
          >
            Click to Load Full-Size Live Demo
          </button>
        </div>
      {/if}
    {/if}
  </div>
{/if}

<style>
  .slides-studio {
    height: calc(100vh - 76px);
    padding: 8px 14px 10px;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    max-width: 1640px;
    margin: 0 auto;
    overflow: hidden;
  }
  .slides-studio.has-left {
    grid-template-columns: 256px minmax(0, 1fr);
  }
  .slides-studio.has-right {
    grid-template-columns: minmax(0, 1fr) 304px;
  }
  .slides-studio.has-left.has-right {
    grid-template-columns: 256px minmax(0, 1fr) 304px;
  }
  .slides-studio.has-anim {
    grid-template-columns: minmax(0, 1fr) 300px;
  }
  .slides-studio.has-left.has-anim {
    grid-template-columns: 256px minmax(0, 1fr) 300px;
  }
  .slides-studio.has-right.has-anim {
    grid-template-columns: minmax(0, 1fr) 304px 300px;
  }
  .slides-studio.has-left.has-right.has-anim {
    grid-template-columns: 256px minmax(0, 1fr) 304px 300px;
  }
  .slides-studio.is-focus {
    grid-template-columns: minmax(0, 1fr);
  }
  .rail-title-acts {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .sel-count-pill {
    font-size: 10px;
    font-weight: 700;
    padding: 2px 7px;
    line-height: 1.25;
    border-radius: 999px;
    background: var(--brand);
    color: var(--brand-ink);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .edge-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
    cursor: pointer;
    flex-shrink: 0;
    white-space: nowrap;
  }
  .ep-ic {
    font-size: 12px;
    line-height: 1;
  }
  .ep-cnt {
    font-variant-numeric: tabular-nums;
    font-weight: 600;
  }
  .ep-dot {
    font-size: 9.5px;
    font-weight: 700;
    padding: 0 5px;
    border-radius: 999px;
    background: var(--pop-orange, #f97316);
    color: #ffffff;
  }
  .insp-close-btn {
    padding: 0 9px;
    font-size: 11px;
    color: var(--muted);
    cursor: pointer;
  }
  .insp-close-btn:hover {
    color: var(--ink);
  }
  .thumb-card.is-hidden,
  .sorter-card.is-hidden {
    opacity: 0.48;
  }
  .sorter-grid {
    width: 100%;
    height: 100%;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 14px;
    align-content: start;
  }
  .sorter-card {
    border-radius: 14px;
    padding: 9px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    border: 1.5px solid transparent;
  }
  .sorter-card.active {
    border-color: var(--accent, #f97316);
  }
  .slides-print-sheet {
    display: none;
  }
  /* 4:3 Standard Aspect Ratio Support across Editor, Presenter View & Print */
  :global(.aspect-4-3 .slide-stage) {
    aspect-ratio: 4 / 3 !important;
  }
  :global(.aspect-4-3) .stage-frame {
    max-width: min(100%, calc((100vh - 290px) * 1.333));
  }
  .pres-hl-canvas {
    position: fixed;
    z-index: 244;
    pointer-events: none;
    border-radius: 12px;
  }
  .pres-hl-canvas.active {
    pointer-events: auto;
    cursor: crosshair;
  }
  .pres-hl-dock {
    position: fixed;
    left: 50%;
    bottom: 14px;
    transform: translateX(-50%);
    z-index: 252;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 9px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(255, 255, 255, 0.16);
    backdrop-filter: blur(10px);
  }
  .hl-dot {
    width: 16px;
    height: 16px;
    border-radius: 50%;
    border: 2px solid transparent;
    cursor: pointer;
    padding: 0;
  }
  .hl-dot.active {
    border-color: #ffffff;
    transform: scale(1.15);
  }
  @page juno-slide-landscape {
    size: landscape;
    margin: 0;
  }
  @page juno-handout-portrait {
    size: portrait;
    margin: 10mm;
  }
  @page juno-handout-landscape {
    size: landscape;
    margin: 10mm;
  }
  .img-sub-head {
    font-size: 10.5px;
    font-weight: 600;
    color: var(--muted);
    margin-top: 4px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }
  .img-chip-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5px;
  }
  .fmt-btn.active-fmt {
    background: var(--brand) !important;
    color: var(--brand-ink) !important;
    font-weight: 600;
  }
  @media print {
    .slides-studio {
      display: none !important;
    }
    .slides-print-sheet {
      display: block !important;
      background: #ffffff;
      color: #0f172a;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }
    .slides-print-sheet.layout-full_slide {
      background: #000000;
    }
    .print-slide-page {
      page: juno-slide-landscape;
      width: 100vw;
      height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      page-break-after: always;
      break-after: page;
      padding: 0;
      margin: 0;
      box-sizing: border-box;
    }
    .print-handout-page {
      page: juno-handout-portrait;
      width: 100%;
      min-height: 94vh;
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding: 6px;
      box-sizing: border-box;
      page-break-after: always;
      break-after: page;
      background: #ffffff;
      color: #0f172a;
    }
    .print-handout-page.is-landscape {
      page: juno-handout-landscape;
    }
    .print-slide-page:last-child,
    .print-handout-page:last-child {
      page-break-after: auto;
      break-after: auto;
    }
    .print-handout-head {
      font-size: 11px;
      font-weight: 700;
      color: #475569;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 4px;
    }
    .print-slide-frame {
      width: 100%;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      overflow: hidden;
    }
    .print-notes-top {
      width: 88%;
      margin: 0 auto;
    }
    .print-notes-box {
      flex: 1;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 14px;
      background: #f8fafc;
    }
    .print-notes-label {
      font-size: 12px;
      font-weight: 700;
      margin-bottom: 8px;
      color: #1e293b;
    }
    .print-notes-body {
      font-size: 12px;
      line-height: 1.55;
      white-space: pre-wrap;
      color: #334155;
    }
    .print-3-rows {
      display: flex;
      flex-direction: column;
      gap: 16px;
      flex: 1;
    }
    .print-3-row {
      display: grid;
      grid-template-columns: 46% 1fr;
      gap: 16px;
      align-items: center;
    }
    .print-3-slide {
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      overflow: hidden;
    }
    .print-3-lines {
      display: flex;
      flex-direction: column;
      gap: 18px;
    }
    .print-3-caption {
      font-size: 11px;
      font-weight: 700;
      color: #334155;
      margin-bottom: -6px;
    }
    .ruled-line {
      border-bottom: 1px solid #94a3b8;
      height: 1px;
      width: 100%;
    }
    .print-grid {
      display: grid;
      gap: 14px;
      flex: 1;
      align-content: start;
    }
    .print-grid.grid-2 {
      grid-template-columns: 1fr;
      width: 78%;
      margin: 0 auto;
    }
    .print-grid.grid-4 {
      grid-template-columns: repeat(2, 1fr);
    }
    .print-grid.grid-6 {
      grid-template-columns: repeat(3, 1fr);
    }
    .print-grid-cell {
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .print-cell-num {
      font-size: 10px;
      color: #64748b;
      text-align: center;
    }
  }
  .deck-rail,
  .stage-shell,
  .inspector-rail {
    position: relative;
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
    gap: 8px;
  }
  .rail-title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    min-width: 0;
  }
  .rail-title {
    margin: 0;
    font-size: 12.5px;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sec-divider {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 4px 6px;
    border-radius: 9px;
    border: 1px solid rgba(var(--accent-rgb), 0.24);
  }
  .sec-tog {
    font-size: 11px;
    color: var(--accent);
    padding: 0 3px;
    cursor: pointer;
  }
  .sec-inp {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    outline: none;
    color: var(--ink);
    font-size: 11px;
    font-weight: 600;
  }
  .sec-cnt {
    font-size: 10px;
    color: var(--muted);
    font-family: Consolas, monospace;
  }
  .rail-actions,
  .deck-switcher {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  .deck-sel {
    flex: 1;
    min-width: 0;
    width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .rail-cta {
    font-size: 11px;
    padding: 5px 10px;
    border-radius: 999px;
    border: none;
    cursor: pointer;
    font-weight: 600;
    white-space: nowrap;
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

  /* Left Thumbnail Rail */
  .thumb-list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .thumb-card {
    flex-shrink: 0;
    border-radius: 12px;
    padding: 7px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    border: 1.5px solid transparent;
    content-visibility: auto;
    contain: layout style paint;
  }
  .thumb-card.active {
    border-color: var(--accent, #f97316);
  }
  .thumb-card.multi-selected {
    border-color: var(--brand);
    box-shadow: 0 0 0 2px rgba(var(--brand-rgb), 0.28);
  }
  .thumb-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11px;
    color: var(--muted);
  }
  .thumb-num {
    font-weight: 700;
  }
  .mini-act {
    background: rgba(var(--accent-rgb), 0.14);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
    color: var(--ink);
    border-radius: 7px;
    font-size: 10.5px;
    line-height: 1.2;
    padding: 3px 7px;
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .mini-act:hover {
    background: rgba(var(--accent-rgb), 0.24);
  }
  .mini-act.del:hover {
    color: var(--danger);
  }
  .thumb-preview-btn {
    width: 100%;
    padding: 0;
    border: none;
    background: transparent;
    cursor: pointer;
    display: block;
  }
  .thumb-cap {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Center Stage Header & Ribbon */
  .stage-top {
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
  .top-tools {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .save-badge {
    font-size: 11px;
    color: var(--muted);
  }
  .ai-opt-btn {
    border-color: rgba(249, 115, 22, 0.45);
  }
  .pop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 140;
  }
  .layout-menu {
    position: fixed;
    z-index: 145;
    min-width: 185px;
    background: var(--panel);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    border-radius: 14px;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.44);
  }
  .drop-item {
    background: transparent;
    border: none;
    color: var(--ink);
    text-align: left;
    padding: 7px 10px;
    font-size: 12px;
    border-radius: 8px;
    cursor: pointer;
  }
  .drop-item:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .fmt-btn {
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
  }
  .fmt-btn:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .rib-sel {
    border-radius: 9px;
    padding: 4px 8px;
    font-size: 11.5px;
    color: var(--ink);
  }

  /* 16:9 Stage Viewport with Off-Slide Pasteboard Padding + Zoom Scaling */
  .stage-viewport {
    flex: 1;
    min-height: 0;
    padding: 64px 96px;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: rgba(8, 12, 22, 0.24);
    background-image: radial-gradient(circle, rgba(var(--accent-rgb), 0.14) 1px, transparent 1px);
    background-size: 20px 20px;
    overflow: auto;
  }
  .stage-frame {
    position: relative;
    width: calc(min(100%, (100vh - 320px) * 1.777) * var(--stage-zoom, 1));
    min-width: 280px;
    flex-shrink: 0;
    margin: auto;
  }
  .slides-statusbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 12px;
    font-size: 11px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.22);
    flex-shrink: 0;
  }
  .ssb-left {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .ssb-layers-btn {
    padding: 2px 8px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    cursor: pointer;
  }
  .ssb-info {
    font-variant-numeric: tabular-nums;
  }
  /* Floating Layer / Selection Pane */
  .layers-drawer {
    position: absolute;
    left: 12px;
    bottom: 72px;
    z-index: 65;
    width: min(304px, calc(100% - 24px));
    max-height: 320px;
    border-radius: 14px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    box-shadow: 0 16px 38px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .ld-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 7px 10px;
  }
  .ld-title {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--accent);
  }
  .ld-x {
    font-size: 12px;
    color: var(--muted);
    padding: 0 4px;
    cursor: pointer;
  }
  .ld-list {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .ld-empty {
    font-size: 11.5px;
    color: var(--muted);
    padding: 10px;
    text-align: center;
  }
  .ld-row {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 4px 6px;
    border-radius: 8px;
    border: 1px solid transparent;
    cursor: pointer;
  }
  .ld-row.selected {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.2);
  }
  .ld-row.is-hid {
    opacity: 0.48;
  }
  .ld-grip {
    font-size: 10px;
    color: var(--muted);
    cursor: grab;
    user-select: none;
  }
  .ld-ic {
    font-size: 11px;
    width: 16px;
    text-align: center;
    flex-shrink: 0;
  }
  .ld-name {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    outline: none;
    color: var(--ink);
    font-size: 11.5px;
  }
  .ld-off-badge {
    font-size: 9px;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 999px;
    background: rgba(249, 115, 22, 0.22);
    color: var(--pop-orange, #f97316);
    white-space: nowrap;
  }
  .ld-act {
    font-size: 11px;
    padding: 1px 4px;
    border-radius: 5px;
    color: var(--muted);
    cursor: pointer;
  }
  .ld-act.on {
    color: var(--accent);
  }
  .ssb-zoom {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .ssb-btn {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    color: var(--ink);
    font-size: 13px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .ssb-btn:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .ssb-slider {
    width: 82px;
    accent-color: var(--brand);
    cursor: pointer;
  }
  .ssb-pct {
    min-width: 34px;
    text-align: right;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }
  .ssb-fit {
    padding: 2px 7px;
    border-radius: 6px;
    font-size: 10.5px;
    color: var(--ink);
  }
  .stage-grid-overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 40;
    background-image: radial-gradient(rgba(var(--accent-rgb), 0.35) 1px, transparent 1px);
    background-size: 4% 7.11%;
    border-radius: 10px;
  }
  .stage-guides-overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 41;
  }
  .guide-v {
    position: absolute;
    top: 0;
    bottom: 0;
    left: 50%;
    width: 1px;
    border-left: 1px dashed rgba(var(--accent-rgb), 0.6);
  }
  .guide-h {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    height: 1px;
    border-top: 1px dashed rgba(var(--accent-rgb), 0.6);
  }

  /* Right Inspector */
  .insp-tabs {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
  }
  .insp-tab {
    background: transparent;
    border: none;
    color: var(--muted);
    padding: 11px 6px;
    font-size: 11.5px;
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
    min-height: 0;
    overflow-y: auto;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .fmt-empty {
    margin: 0;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.5;
  }
  .quick-add-box,
  .prop-card {
    border-radius: 14px;
    padding: 11px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 12px;
  }
  .prop-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .quick-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .geom-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .geom-grid label {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
  }
  .geom-grid input {
    width: 62px;
    border-radius: 6px;
    padding: 3px 5px;
    font-size: 11px;
    background: rgba(var(--bg-rgb), 0.28);
    border: 1px solid rgba(var(--accent-rgb), 0.26);
    color: var(--ink);
  }
  .prop-textarea,
  .prop-input {
    width: 100%;
    border-radius: 9px;
    padding: 6px 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .num-sm {
    width: 66px;
    border-radius: 8px;
    padding: 4px 6px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .prop-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .col-lbl {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .range-lbl {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
  }
  .chart-rows {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .chart-row {
    display: grid;
    grid-template-columns: 1fr 64px auto;
    gap: 4px;
    align-items: center;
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
    min-height: 140px;
    font-size: 13px;
    line-height: 1.5;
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

  /* Morph Inspector & GPU Morph Layer */
  .morph-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .morph-dot {
    color: var(--brand, #f97316);
    font-size: 13px;
    flex-shrink: 0;
  }
  .morph-stage-overlay {
    position: absolute;
    inset: 0;
    z-index: 52;
    border-radius: 12px;
    overflow: hidden;
    pointer-events: none;
  }
  .morph-stage-overlay.is-present {
    position: fixed;
    inset: auto;
    z-index: 248;
  }
  .morph-clone {
    position: absolute;
    box-sizing: border-box;
    border-radius: 8px;
    overflow: visible;
    transform-origin: center center;
    will-change: transform, opacity;
  }
  .morph-bg-from {
    position: absolute;
    inset: 0;
    z-index: 0;
    pointer-events: none;
    will-change: opacity;
  }
  .morph-xfade-layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    will-change: opacity;
  }
  .morph-stage-watermark {
    position: absolute;
    top: 10px;
    left: 12px;
    z-index: 44;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px 4px 9px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.56);
    border: 1px solid rgba(255, 255, 255, 0.24);
    backdrop-filter: blur(8px);
    color: #f8fafc;
    font-size: 10.5px;
    letter-spacing: 0.05em;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22);
    user-select: none;
    opacity: 0.86;
    transition: opacity 0.15s ease, transform 0.15s ease;
  }
  .morph-stage-watermark:hover {
    opacity: 1;
  }
  .mw-star {
    color: #fb923c;
    font-size: 11px;
    line-height: 1;
  }
  .mw-label {
    font-weight: 800;
    letter-spacing: 0.08em;
  }
  .mw-meta {
    opacity: 0.78;
    font-weight: 500;
    letter-spacing: 0.01em;
    font-variant-numeric: tabular-nums;
  }
  .mw-play {
    margin-left: 2px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: none;
    background: rgba(249, 115, 22, 0.88);
    color: #ffffff;
    font-size: 9px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0 0 0 1px;
  }
  .mw-play:hover {
    background: #f97316;
    transform: scale(1.08);
  }
  .thumb-morph-badge {
    font-size: 9.5px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(249, 115, 22, 0.18);
    color: var(--brand, #f97316);
    border: 1px solid rgba(249, 115, 22, 0.35);
    letter-spacing: 0.03em;
  }
  .morph-shape-wrap {
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .morph-shape-svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .morph-shape-lbl {
    position: relative;
    z-index: 2;
    text-align: center;
    font-weight: 600;
    padding: 4px 10px;
    width: 90%;
  }
  .morph-tbl {
    width: 100%;
    height: 100%;
    border-collapse: collapse;
    table-layout: fixed;
    border-radius: 6px;
    overflow: hidden;
  }
  .morph-tbl td {
    border: 1px solid rgba(148, 163, 184, 0.35);
    padding: 3px 5px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .morph-chart {
    position: relative;
    width: 100%;
    height: 100%;
    border-radius: 8px;
    border: 1px solid rgba(148, 163, 184, 0.25);
  }
  .morph-img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
  }
  .morph-txt {
    width: 100%;
    height: 100%;
    padding: 4px 6px;
    white-space: pre-wrap;
    overflow: hidden;
    line-height: 1.28;
  }
  .morph-web-pill,
  .morph-media-thumb {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 8px;
    font-size: 13px;
    font-weight: 600;
    border: 1.5px solid rgba(var(--accent-rgb), 0.45);
    border-radius: 8px;
    box-sizing: border-box;
    text-align: center;
  }
  .morph-media-ico {
    font-size: 26px;
    line-height: 1;
  }
  .morph-media-lbl {
    font-size: 12px;
    max-width: 92%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .morph-equation {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 8px 12px;
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    border-radius: 8px;
    box-sizing: border-box;
  }

  /* Live Website Embed (`web_embed`) Editor & Present Mode */
  .web-embed-layer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 32;
    overflow: hidden;
    border-radius: 12px;
  }
  .web-embed-card {
    position: absolute;
    pointer-events: auto;
    display: flex;
    flex-direction: column;
    border-radius: 10px;
    overflow: hidden;
    background: var(--panel, #0f172a);
    border: 1.5px solid rgba(var(--accent-rgb), 0.4);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.32);
  }
  .web-embed-card.selected {
    outline: 2px solid #38bdf8;
    outline-offset: 2px;
  }
  .web-chrome {
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 4px 7px;
    background: var(--panel, #0f172a);
    color: var(--ink);
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.22);
    cursor: grab;
    flex-shrink: 0;
  }
  .web-dot {
    font-size: 11px;
  }
  .web-url-pill {
    flex: 1;
    min-width: 0;
    font-size: 10.5px;
    font-family: Consolas, monospace;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .web-act {
    font-size: 10.5px;
    padding: 2px 6px;
    border-radius: 5px;
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
  }
  .web-act.is-live {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #fff);
    font-weight: 600;
  }
  .web-act.del {
    color: var(--danger);
  }
  .web-viewport {
    position: relative;
    flex: 1;
    min-height: 0;
    overflow: hidden;
    background: #ffffff;
  }
  .web-iframe {
    border: none;
    transform-origin: top left;
    display: block;
    background: #ffffff;
  }
  .web-drag-shield {
    position: absolute;
    inset: 0;
    z-index: 4;
    background: transparent;
    cursor: grab;
  }
  .web-invalid {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 14px;
    text-align: center;
    font-size: 12px;
    color: var(--danger);
    background: var(--panel);
  }
  .web-consent-gate {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
    padding: 16px;
    text-align: center;
    background: var(--panel);
    color: var(--ink);
  }
  .web-consent-gate.is-full {
    flex: 1;
  }
  .web-consent-host {
    font-size: 11px;
    color: var(--muted);
    max-width: 90%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .web-fallback-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 3px 8px;
    font-size: 10px;
    background: var(--panel);
    color: var(--muted);
    border-top: 1px solid rgba(var(--accent-rgb), 0.2);
    flex-shrink: 0;
  }
  .web-fallback-btn {
    font-size: 10px;
    font-weight: 600;
    color: var(--brand, #f97316);
    cursor: pointer;
  }
  .web-rz-handle {
    position: absolute;
    right: 0;
    bottom: 0;
    width: 13px;
    height: 13px;
    background: var(--brand, #f97316);
    border-top-left-radius: 4px;
    cursor: nwse-resize;
    z-index: 8;
  }

  /* Insert Live Web Modal */
  .web-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 265;
    background: var(--modal-backdrop, rgba(6, 10, 20, 0.72));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .web-modal {
    width: min(520px, 94vw);
    border-radius: 18px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .web-modal-head {
    padding: 14px 18px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
  }
  .web-modal-head h3 {
    margin: 0;
    font-size: 17px;
  }
  .web-modal-sub {
    margin: 3px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .web-modal-body {
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .web-field {
    display: flex;
    flex-direction: column;
    gap: 5px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .web-err {
    font-size: 11.5px;
    color: var(--danger-soft);
    background: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.38);
    border-radius: 8px;
    padding: 7px 10px;
  }
  .web-modal-foot {
    padding: 12px 18px;
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }

  /* Present Mode Live Web & Full-Size Demo Mode */
  .present-web-layer {
    position: fixed;
    z-index: 245;
    pointer-events: none;
    overflow: hidden;
    border-radius: 12px;
  }
  .present-web-frame {
    position: absolute;
    pointer-events: auto;
    border-radius: 10px;
    overflow: hidden;
    border: 1.5px solid rgba(var(--accent-rgb), 0.35);
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.35);
    background: #ffffff;
  }
  .present-web-float {
    position: absolute;
    top: 8px;
    right: 8px;
    z-index: 12;
    display: flex;
    gap: 5px;
    padding: 4px 6px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.84);
    backdrop-filter: blur(8px);
    opacity: 0.72;
    transition: opacity 0.18s ease;
  }
  .present-web-frame:hover .present-web-float {
    opacity: 1;
  }
  .pw-btn {
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.2);
    cursor: pointer;
    white-space: nowrap;
  }
  .pw-btn.accent {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
    border-color: transparent;
    font-weight: 600;
  }
  .fullsize-web-overlay {
    position: fixed;
    inset: 0;
    z-index: 290;
    background: #050811;
    display: flex;
    flex-direction: column;
  }
  .fullsize-web-hud {
    padding: 7px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: rgba(15, 23, 42, 0.94);
    border-bottom: 1px solid rgba(255, 255, 255, 0.14);
    color: #f8fafc;
  }
  .fs-url {
    font-size: 12px;
    font-family: Consolas, monospace;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fs-acts {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-shrink: 0;
  }
  .fullsize-iframe {
    flex: 1;
    width: 100%;
    border: none;
    background: #ffffff;
  }

  .action-link-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-top: 6px;
    font-size: 11px;
    color: var(--muted);
  }
  .action-link-field select {
    width: 100%;
  }
  .rehearsal-modal {
    max-width: 520px;
  }
  .reh-metrics {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    gap: 8px;
  }
  .reh-kpi {
    border-radius: 10px;
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    border: 1px solid var(--line);
  }
  .reh-kpi-lbl {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
  }
  .reh-kpi-val {
    font-size: 17px;
    font-variant-numeric: tabular-nums;
    color: var(--ink);
  }
  .reh-kpi.reh-ok .reh-kpi-val {
    color: #16a34a;
  }
  .reh-kpi.reh-warn .reh-kpi-val {
    color: #d97706;
  }
  .reh-kpi.reh-over .reh-kpi-val {
    color: #dc2626;
  }
  .reh-list-head {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    margin-top: 4px;
  }
  .reh-rows {
    max-height: 240px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .reh-row {
    border-radius: 8px;
    padding: 7px 10px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    border: 1px solid var(--line);
  }
  .reh-row-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 12px;
    color: var(--ink);
  }
  .reh-row-title {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .reh-row-sec {
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
  }
  .reh-bar-track {
    height: 4px;
    border-radius: 999px;
    background: var(--line);
    overflow: hidden;
  }
  .reh-bar-fill {
    height: 100%;
    border-radius: 999px;
    background: var(--brand, #f97316);
  }
  .stage-viewport.is-drop-target {
    outline: 2.5px dashed var(--brand, #f97316);
    outline-offset: -8px;
  }

  @media (max-width: 1120px) {
    .slides-studio {
      grid-template-columns: 1fr;
      height: auto;
    }
    .deck-rail,
    .inspector-rail {
      max-height: 360px;
    }
  }
</style>

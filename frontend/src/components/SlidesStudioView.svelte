<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import ProofreadSidebar from './ProofreadSidebar.svelte';
  import SlideCanvas from './SlideCanvas.svelte';
  import WordDictionarySidebar from './WordDictionarySidebar.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import ColorPalettePicker from './shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from './shared/FontFamilyPicker.svelte';
  import type { SlidesGalleryTemplate } from './shared/TemplateGalleryStrip.svelte';
  import SlidesRibbon, {
    type ArrangeAction,
    type SlideLayoutPresetId,
    type SlidesRibbonTab
  } from './slides/SlidesRibbon.svelte';
  import SpeakerNotesDrawer from './slides/SpeakerNotesDrawer.svelte';
  import { computeCardAnchor } from '../lib/grammarHighlight';
  import { THEMES as JUNO_THEMES, type ThemeKey } from '../lib/themes';
  import {
    addPersonalDictionaryWord,
    checkGrammar,
    convertDialect,
    createDeck,
    deleteDeck,
    getDeckExportUrl,
    getGallery,
    importPptxFile,
    listDecks,
    translateOffline,
    updateDeck,
    uploadDocumentMedia,
    type ChartKind,
    type DeckThemePreset,
    type DeckThemeSpec,
    type DialectCode,
    type ElementAnim,
    type GalleryItem,
    type GrammarCheckResult,
    type GrammarFinding,
    type LangCode,
    type ShapeKind,
    type SlideData,
    type SlideDeck,
    type SlideElement,
    type SlideLayout,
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
  let snapToGrid = $state(false);
  let showGuides = $state(false);
  let notesExpanded = $state(false);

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

  // Grammar & Hover Diff Card state
  let grammarResult = $state<GrammarCheckResult | null>(null);
  let grammarMs = $state('0.0');
  let ignoredKeys = $state<string[]>([]);
  let findingsByElement = $state<Record<string, GrammarFinding[]>>({});
  let hoveredFinding = $state<{ elementId: string; finding: GrammarFinding; x: number; y: number } | null>(null);
  let pointerInCard = false;
  let hoverCloseTimer: ReturnType<typeof setTimeout> | null = null;

  // Translate state
  let trSource = $state<LangCode>('en');
  let trTarget = $state<LangCode>('hil');
  let trResult = $state<TranslationResult | null>(null);
  let trMs = $state('0.0');

  // Pro Presenter Mode state (Click-to-Reveal, Jump Grid, Blackout/Whiteout)
  let presenting = $state(false);
  let showPresenterNotes = $state(true);
  let showPresenterGrid = $state(false);
  let screenBlank = $state<'none' | 'black' | 'white'>('none');
  let revealStep = $state(0);
  let laserMode = $state(false);
  let inkMode = $state(false);
  let laserPos = $state<{ x: number; y: number } | null>(null);
  let inkCanvasEl = $state<HTMLCanvasElement | null>(null);
  let inkDrawing = false;
  let presentSeconds = $state(0);
  let timerPaused = $state(false);
  let presentTimerHandle: ReturnType<typeof setInterval> | null = null;

  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let grammarTimer: ReturnType<typeof setTimeout> | null = null;

  const activeTheme = $derived.by<DeckThemeSpec>(() => {
    if (themePreset === 'match_juno') {
      const jt = JUNO_THEMES[themeKey] ?? JUNO_THEMES.paul;
      return {
        name: `Match Juno (${jt.name})`,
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
  const maxBuildStepOnSlide = $derived.by(() =>
    Math.max(0, ...(activeSlide?.elements ?? []).map((e) => e.anim_order ?? 0))
  );

  const visibleFindings = $derived.by(() => {
    if (!grammarResult) return [];
    const ignored = new Set(ignoredKeys);
    return grammarResult.findings.filter((f) => !ignored.has(`${f.rule_id}::${f.original.toLowerCase()}`));
  });

  function uid(prefix: string): string {
    return `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
  }

  function formatTimer(sec: number): string {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  // ------------------------------------------------------------------
  // Undo / Redo & Persistence
  // ------------------------------------------------------------------
  function pushUndoSnapshot() {
    const snap = JSON.stringify(slides);
    if (undoStack.length > 0 && undoStack[undoStack.length - 1] === snap) return;
    undoStack = [...undoStack.slice(-39), snap];
    redoStack = [];
  }

  function handleUndo() {
    if (undoStack.length === 0) return;
    const currentSnap = JSON.stringify(slides);
    const prevSnap = undoStack[undoStack.length - 1];
    undoStack = undoStack.slice(0, -1);
    redoStack = [...redoStack.slice(-39), currentSnap];
    slides = JSON.parse(prevSnap) as SlideData[];
    activeSlideIdx = Math.min(activeSlideIdx, Math.max(0, slides.length - 1));
    scheduleSave();
    scheduleGrammarCheck();
  }

  function handleRedo() {
    if (redoStack.length === 0) return;
    const currentSnap = JSON.stringify(slides);
    const nextSnap = redoStack[redoStack.length - 1];
    redoStack = redoStack.slice(0, -1);
    undoStack = [...undoStack.slice(-39), currentSnap];
    slides = JSON.parse(nextSnap) as SlideData[];
    activeSlideIdx = Math.min(activeSlideIdx, Math.max(0, slides.length - 1));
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
      const res = await updateDeck(activeDeckId, {
        title: deckTitle.trim() || 'Untitled Deck',
        dialect,
        theme_preset: themePreset,
        slides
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
    selectedElId = null;
    undoStack = [];
    redoStack = [];
    saveState = 'saved';
    void runSlideGrammar();
    if (sidebarTab === 'translate') void runSlideTranslate();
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

  function duplicateActiveSlide() {
    if (!activeSlide) return;
    pushUndoSnapshot();
    const clone: SlideData = JSON.parse(JSON.stringify(activeSlide));
    clone.id = uid('s');
    clone.elements = (clone.elements ?? []).map((e) => ({ ...e, id: uid('el') }));
    const next = [...slides];
    next.splice(activeSlideIdx + 1, 0, clone);
    slides = next;
    activeSlideIdx = activeSlideIdx + 1;
    selectedElId = null;
    scheduleSave();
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
    scheduleSave();
  }

  function deleteSlideAt(idx: number) {
    if (slides.length <= 1) {
      onNotify('A deck must contain at least one slide.');
      return;
    }
    pushUndoSnapshot();
    slides = slides.filter((_, i) => i !== idx);
    activeSlideIdx = Math.max(0, Math.min(activeSlideIdx, slides.length - 1));
    selectedElId = null;
    scheduleSave();
    scheduleGrammarCheck();
  }

  // ------------------------------------------------------------------
  // Freeform Object Insertion, Editing & Arrangement
  // ------------------------------------------------------------------
  function updateActiveSlide(patch: Partial<SlideData>, commit = true) {
    if (!activeSlide) return;
    if (commit) pushUndoSnapshot();
    slides = slides.map((s, i) => (i === activeSlideIdx ? { ...s, ...patch } : s));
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

  function handleUpdateElement(elId: string, patch: Partial<SlideElement>, commit = false) {
    if (!activeSlide) return;
    if (commit) pushUndoSnapshot();
    slides = slides.map((s, i) => {
      if (i !== activeSlideIdx) return s;
      const nextEls = (s.elements ?? []).map((el) => {
        if (el.id !== elId) return el;
        const resolved: Partial<SlideElement> = { ...patch };
        if (snapToGrid && resolved.x !== undefined) {
          resolved.x = snapCoord(resolved.x, resolved.w ?? el.w);
        }
        if (snapToGrid && resolved.y !== undefined) {
          resolved.y = snapCoord(resolved.y, resolved.h ?? el.h);
        }
        return { ...el, ...resolved };
      });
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
    const created: SlideElement = {
      ...el,
      id: uid('el'),
      z: maxZ + 1
    };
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

  function insertShape(shapeKind: ShapeKind) {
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
      fill: activeTheme.surface,
      stroke: activeTheme.accent,
      stroke_width: 3,
      text: shapeKind === 'line' ? '' : shapeKind === 'callout' ? 'Key Insight' : '',
      text_color: activeTheme.ink,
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
      onNotify('Could not load local 3D Gallery.');
    }
  }

  function insertGalleryImage(item: GalleryItem) {
    showGalleryModal = false;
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
    onNotify(`Inserted "${item.title || item.filename}" from 3D Gallery.`);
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

  function handleSelectElement(id: string | null, additive = false) {
    if (!id) {
      selectedElId = null;
      selectedElIds = [];
      return;
    }
    if (additive) {
      const next = selectedElIds.includes(id)
        ? selectedElIds.filter((x) => x !== id)
        : [...new Set([...selectedElIds, ...(selectedElId ? [selectedElId] : []), id])];
      selectedElIds = next;
      selectedElId = next[next.length - 1] ?? null;
    } else {
      selectedElId = id;
      selectedElIds = [id];
    }
    if (selectedElId && sidebarTab !== 'format') sidebarTab = 'format';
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
    pushUndoSnapshot();
    slides = slides.map((s, i) =>
      i === activeSlideIdx
        ? {
            ...s,
            elements: (s.elements ?? []).map((el) =>
              ids.has(el.id) && !el.locked
                ? {
                    ...el,
                    x: Number(Math.max(-8, Math.min(96, el.x + dx)).toFixed(2)),
                    y: Number(Math.max(-8, Math.min(96, el.y + dy)).toFixed(2))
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

  async function runSlideGrammar() {
    if (!activeSlide) {
      grammarResult = null;
      findingsByElement = {};
      findingTargetMap = {};
      return;
    }
    const t0 = performance.now();
    try {
      const combined = activeSlideAllText();
      const baseRes = await checkGrammar(combined, dialect, grammarRegister);
      const ignored = new Set(ignoredKeys);

      // Check each text-bearing element & speaker notes individually so every sidebar & hover fix
      // maps to an exact `(targetId, utf16Start, utf16End)` span (zero substring corruption).
      const nextMap: Record<string, GrammarFinding[]> = {};
      const nextTargetMap: Record<string, { targetId: string; start: number; end: number }> = {};
      const aggregated: GrammarFinding[] = [];

      for (const el of activeSlide.elements ?? []) {
        if ((el.kind === 'text' || el.kind === 'shape') && el.text?.trim()) {
          const rEl = await checkGrammar(el.text, dialect, grammarRegister);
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
        }
      }

      if (activeSlide.notes?.trim()) {
        const rNotes = await checkGrammar(activeSlide.notes, dialect, grammarRegister);
        const filteredNotes = rNotes.findings.filter(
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

      grammarResult = {
        ...baseRes,
        findings: aggregated,
        counts,
        group_counts
      };
      findingsByElement = nextMap;
      findingTargetMap = nextTargetMap;
      grammarMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch {
      // keep existing state
    }
  }

  function scheduleGrammarCheck() {
    if (grammarTimer) clearTimeout(grammarTimer);
    grammarTimer = setTimeout(() => {
      void runSlideGrammar();
    }, 260);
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
    let i = fromIdx + dir;
    while (i >= 0 && i < slides.length) {
      if (!slides[i].hidden) return i;
      i += dir;
    }
    return null;
  }

  function startPresenter(fromStart: boolean) {
    if (fromStart) {
      const firstVis = slides.findIndex((s) => !s.hidden);
      activeSlideIdx = firstVis >= 0 ? firstVis : 0;
    }
    presenting = true;
    showPresenterGrid = false;
    screenBlank = 'none';
    revealStep = 0;
    laserMode = false;
    inkMode = false;
    presentSeconds = 0;
    timerPaused = false;
    if (presentTimerHandle) clearInterval(presentTimerHandle);
    presentTimerHandle = setInterval(() => {
      if (!timerPaused) presentSeconds += 1;
    }, 1000);
  }

  function presenterAdvance() {
    if (screenBlank !== 'none') {
      screenBlank = 'none';
      return;
    }
    if (revealStep < maxBuildStepOnSlide) {
      revealStep += 1;
      return;
    }
    const nxt = findNextVisibleSlideIdx(activeSlideIdx, 1);
    if (nxt !== null) {
      activeSlideIdx = nxt;
      revealStep = 0;
      clearInkCanvas();
    }
  }

  function presenterRetreat() {
    if (revealStep > 0) {
      revealStep -= 1;
      return;
    }
    const prev = findNextVisibleSlideIdx(activeSlideIdx, -1);
    if (prev !== null) {
      activeSlideIdx = prev;
      revealStep = 99;
      clearInkCanvas();
    }
  }

  function stopPresenter() {
    presenting = false;
    showPresenterGrid = false;
    screenBlank = 'none';
    laserMode = false;
    inkMode = false;
    laserPos = null;
    if (presentTimerHandle) {
      clearInterval(presentTimerHandle);
      presentTimerHandle = null;
    }
  }

  function clearInkCanvas() {
    if (!inkCanvasEl) return;
    const ctx = inkCanvasEl.getContext('2d');
    ctx?.clearRect(0, 0, inkCanvasEl.width, inkCanvasEl.height);
  }

  function handlePresenterPointerMove(e: PointerEvent) {
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = e.clientX - box.left;
    const y = e.clientY - box.top;
    if (laserMode) {
      laserPos = { x, y };
    }
    if (inkMode && inkDrawing && inkCanvasEl) {
      const ctx = inkCanvasEl.getContext('2d');
      if (ctx) {
        ctx.strokeStyle = '#ff4d4d';
        ctx.lineWidth = 3.5;
        ctx.lineCap = 'round';
        ctx.lineTo((x / box.width) * inkCanvasEl.width, (y / box.height) * inkCanvasEl.height);
        ctx.stroke();
      }
    }
  }

  function handlePresenterPointerDown(e: PointerEvent) {
    if (!inkMode || !inkCanvasEl) return;
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * inkCanvasEl.width;
    const y = ((e.clientY - box.top) / box.height) * inkCanvasEl.height;
    const ctx = inkCanvasEl.getContext('2d');
    if (ctx) {
      inkDrawing = true;
      ctx.beginPath();
      ctx.moveTo(x, y);
    }
  }

  function handleKeydown(e: KeyboardEvent) {
    if (presenting) {
      if (e.key === 'Escape') {
        if (showPresenterGrid) showPresenterGrid = false;
        else if (screenBlank !== 'none') screenBlank = 'none';
        else stopPresenter();
      } else if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {
        e.preventDefault();
        presenterAdvance();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        e.preventDefault();
        presenterRetreat();
      } else if (e.key.toLowerCase() === 'l') {
        laserMode = !laserMode;
        if (laserMode) inkMode = false;
      } else if (e.key.toLowerCase() === 'p') {
        inkMode = !inkMode;
        if (inkMode) laserMode = false;
      } else if (e.key.toLowerCase() === 'c') {
        clearInkCanvas();
      } else if (e.key.toLowerCase() === 'n') {
        showPresenterNotes = !showPresenterNotes;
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

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      if (e.shiftKey) handleRedo();
      else handleUndo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
      e.preventDefault();
      handleRedo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
      e.preventDefault();
      copySelectedElements();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v') {
      e.preventDefault();
      pasteClipboardElements();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
      e.preventDefault();
      const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
      if (ids.length > 0) duplicateElementIds(ids);
      else duplicateActiveSlide();
    } else if (e.key === 'Delete' || e.key === 'Backspace') {
      if (selectedElId || selectedElIds.length > 0) {
        e.preventDefault();
        deleteSelectedElement();
      }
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
        if (decks.length > 0) {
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
    if (saveTimer) clearTimeout(saveTimer);
    if (grammarTimer) clearTimeout(grammarTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
    if (presentTimerHandle) clearInterval(presentTimerHandle);
  });
</script>

<svelte:window onkeydown={handleKeydown} />

<section class="slides-studio">
  <!-- 1. Left Rail: Deck Selector + Visual 16:9 Slide Thumbnails -->
  <aside class="aerogel-rain deck-rail">
    <div class="rail-head hairline-b">
      <div class="rail-title-row">
        <h2 class="rail-title font-juno-serif">Juno Slides</h2>
        <span class="pro-tag">PRO</span>
      </div>
      <div class="rail-actions">
        <button type="button" class="orange-pop-cta rail-cta" onclick={handleNewDeck}>+ Deck</button>
        <button type="button" class="pill-btn inner-fill" onclick={() => pptxInputEl?.click()}>
          Import .pptx
        </button>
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
        <div
          class="thumb-card inner-fill"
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
            <span class="thumb-num">{idx + 1}{#if s.hidden} · Hidden{/if}</span>
            <div class="thumb-btns">
              <button
                type="button"
                class="mini-act"
                title={s.hidden ? 'Show slide' : 'Hide slide in presentation'}
                onclick={() => {
                  pushUndoSnapshot();
                  slides = slides.map((sl, i) => (i === idx ? { ...sl, hidden: !sl.hidden } : sl));
                  scheduleSave();
                }}
              >{s.hidden ? '👁' : '⊘'}</button>
              <button type="button" class="mini-act" title="Move up" onclick={() => moveSlide(idx, -1)}>↑</button>
              <button type="button" class="mini-act" title="Move down" onclick={() => moveSlide(idx, 1)}>↓</button>
              <button type="button" class="mini-act del" title="Delete slide" onclick={() => deleteSlideAt(idx)}>×</button>
            </div>
          </div>
          <button
            type="button"
            class="thumb-preview-btn"
            onclick={() => {
              activeSlideIdx = idx;
              sorterMode = false;
              selectedElId = null;
              selectedElIds = [];
              void runSlideGrammar();
              if (sidebarTab === 'translate') void runSlideTranslate();
            }}
          >
            <SlideCanvas slide={s} theme={activeTheme} slideNumber={idx + 1} totalSlides={slides.length} mini={true} readonly={true} />
          </button>
          <div class="thumb-cap">{s.heading || `Slide ${idx + 1}`}</div>
        </div>
      {/each}
    </div>
  </aside>

  <!-- 2. Center PowerPoint Pro Shell (Title + Ribbon + 16:9 Direct Canvas + Speaker Notes) -->
  <div class="aerogel-rain stage-shell">
    <!-- Top Deck Bar -->
    <div class="stage-top hairline-b">
      <input
        type="text"
        bind:value={deckTitle}
        oninput={scheduleSave}
        placeholder="Presentation title..."
        class="title-input font-juno-serif"
      />
      <div class="top-tools">
        <span class="save-badge">
          {saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? 'Unsaved' : 'Saved · SQLite'}
        </span>
        <button
          type="button"
          class="pill-btn inner-fill"
          class:active-pill={sorterMode}
          onclick={() => (sorterMode = !sorterMode)}
          title="Toggle Slide Sorter Grid View"
        >
          {sorterMode ? 'Normal View' : '▦ Sorter'}
        </button>
        <button type="button" class="orange-pop-cta rail-cta" onclick={() => startPresenter(false)}>
          ▶ Present
        </button>
        <button type="button" class="pill-btn inner-fill" onclick={handleExportPptx}>
          Export .pptx
        </button>
        <button
          type="button"
          class="pill-btn ai-opt-btn inner-fill"
          onclick={handleOptInAiRewrite}
          title="Optional: send slide text to Juno Chat Editor (zero automatic AI calls)"
        >
          Ask Juno AI →
        </button>
      </div>
    </div>

    <!-- Clean Icon-First PowerPoint Ribbon (extracted component) -->
    <SlidesRibbon
      {ribbonTab}
      {activeSlide}
      {activeSlideIdx}
      {selectedEl}
      selectedCount={selectedElIds.length > 0 ? selectedElIds.length : selectedElId ? 1 : 0}
      hasClipboard={clipboardEls.length > 0}
      canUndo={undoStack.length > 0}
      canRedo={redoStack.length > 0}
      {snapToGrid}
      {showGuides}
      {themePreset}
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
      onPrintPdf={() => window.print()}
      onToggleAddSlideMenu={toggleAddSlideMenu}
      onDuplicateSlide={duplicateActiveSlide}
      onApplyLayout={applyLayoutToActiveSlide}
      onUndo={handleUndo}
      onRedo={handleRedo}
      onCopyEl={copySelectedElements}
      onPasteEl={pasteClipboardElements}
      onDuplicateEl={() => {
        const ids = selectedElIds.length > 0 ? selectedElIds : selectedElId ? [selectedElId] : [];
        duplicateElementIds(ids);
      }}
      onUpdateEl={(patch) => {
        if (selectedEl) handleUpdateElement(selectedEl.id, patch, true);
      }}
      onArrange={arrangeSelected}
      onToggleSnap={() => {
        snapToGrid = !snapToGrid;
        onNotify(snapToGrid ? 'Snap-to-grid enabled (2% grid + center).' : 'Snap-to-grid disabled.');
      }}
      onToggleGuides={() => (showGuides = !showGuides)}
      onDeleteEl={deleteSelectedElement}
      onInsertTextBox={() => insertTextBox()}
      onInsertShape={insertShape}
      onInsertSmartArt={insertSmartArt}
      onUploadImage={() => imgInputEl?.click()}
      onOpenGallery={openGalleryModal}
      onInsertTable={insertTable}
      onInsertChart={insertChart}
      onSelectTheme={(tk) => {
        themePreset = tk;
        scheduleSave();
      }}
      onUpdateSlide={updateActiveSlide}
      onApplyDesignToAll={() => {
        if (!activeSlide) return;
        pushUndoSnapshot();
        const bg = { ...(activeSlide.background ?? { color: '', gradient: '', image_filename: '' }) };
        const ftr = activeSlide.footer_text ?? '';
        const showNum = Boolean(activeSlide.show_slide_number);
        slides = slides.map((s) => ({ ...s, background: { ...bg }, footer_text: ftr, show_slide_number: showNum }));
        scheduleSave();
        onNotify('Applied background, footer & slide numbers to all slides.');
      }}
      onApplyTransitionToAll={() => {
        if (!activeSlide) return;
        pushUndoSnapshot();
        const tr = activeSlide.transition ?? 'fade';
        const ms = activeSlide.transition_ms ?? 420;
        slides = slides.map((s) => ({ ...s, transition: tr, transition_ms: ms }));
        scheduleSave();
        onNotify(`Applied ${tr.toUpperCase()} transition to all slides.`);
      }}
      onPlayFromStart={() => startPresenter(true)}
      onPlayFromCurrent={() => startPresenter(false)}
      onChangeDialect={(d) => {
        dialect = d;
        scheduleSave();
        void runSlideGrammar();
      }}
    />

    <!-- Main 16:9 Interactive Stage OR Slide Sorter Light-Table -->
    <div class="stage-viewport">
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
                <button type="button" class="mini-act" onclick={() => { activeSlideIdx = idx; sorterMode = false; }}>Edit</button>
              </div>
              <button
                type="button"
                class="thumb-preview-btn"
                onclick={() => { activeSlideIdx = idx; sorterMode = false; }}
              >
                <SlideCanvas slide={s} theme={activeTheme} slideNumber={idx + 1} totalSlides={slides.length} mini={true} readonly={true} />
              </button>
            </div>
          {/each}
        </div>
      {:else if activeSlide}
        <div class="stage-frame" class:grid-active={snapToGrid}>
          <SlideCanvas
            slide={activeSlide}
            theme={activeTheme}
            slideNumber={activeSlideIdx + 1}
            totalSlides={slides.length}
            selectedId={selectedElId}
            selectedIds={selectedElIds}
            {findingsByElement}
            onSelect={handleSelectElement}
            onUpdateElement={handleUpdateElement}
            onMoveGroup={handleMoveGroup}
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
        </div>
      {/if}
    </div>

    <!-- Collapsible Speaker Notes Drawer (exported natively to .pptx slide notes) -->
    {#if activeSlide}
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
    {/if}
  </div>

  <!-- 3. Right Inspector Rail: Format Object | Grammar | Dictionary | Translate -->
  <aside class="aerogel-rain inspector-rail">
    <div class="insp-tabs hairline-b">
      <button type="button" class="insp-tab" class:active={sidebarTab === 'format'} onclick={() => (sidebarTab = 'format')}>
        Format
      </button>
      <button type="button" class="insp-tab" class:active={sidebarTab === 'grammar'} onclick={() => (sidebarTab = 'grammar')}>
        Grammar ({visibleFindings.length})
      </button>
      <button type="button" class="insp-tab" class:active={sidebarTab === 'dictionary'} onclick={() => (sidebarTab = 'dictionary')}>
        Dict
      </button>
      <button
        type="button"
        class="insp-tab"
        class:active={sidebarTab === 'translate'}
        onclick={() => {
          sidebarTab = 'translate';
          void runSlideTranslate();
        }}
      >
        Translate
      </button>
    </div>

    {#if sidebarTab === 'format'}
      <div class="insp-body">
        {#if !selectedEl}
          <p class="fmt-empty">
            Select any text box, shape, image, table, or chart on the canvas to adjust geometry, typography, colors, or data.
          </p>
          <div class="quick-add-box inner-fill">
            <strong>Quick Insert</strong>
            <div class="quick-grid">
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertTextBox()}>+ Text</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertShape('rounded')}>+ Shape</button>
              <button type="button" class="fmt-btn inner-fill" onclick={insertTable}>+ Table</button>
              <button type="button" class="fmt-btn inner-fill" onclick={() => insertChart('bar')}>+ Chart</button>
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
              <label>Rot° <input type="number" value={selectedEl.rotation ?? 0} onchange={(e) => handleUpdateElement(selectedEl.id, { rotation: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
              <label>Opacity <input type="number" step="0.1" min="0.1" max="1" value={selectedEl.opacity ?? 1} onchange={(e) => handleUpdateElement(selectedEl.id, { opacity: Number((e.currentTarget as HTMLInputElement).value) }, true)} /></label>
            </div>
            <div class="prop-row">
              <label class="col-lbl">
                <input
                  type="checkbox"
                  checked={Boolean(selectedEl.shadow)}
                  onchange={(e) => handleUpdateElement(selectedEl.id, { shadow: (e.currentTarget as HTMLInputElement).checked }, true)}
                />
                Drop Shadow
              </label>
              <button type="button" class="mini-act" onclick={() => arrangeSelected('middle')}>Center Y</button>
              <button type="button" class="mini-act" onclick={() => duplicateElementIds([selectedEl.id])}>Duplicate</button>
            </div>
            <div class="prop-row">
              <select
                class="rib-sel inner-fill"
                aria-label="Entrance animation"
                value={selectedEl.anim || 'none'}
                onchange={(e) => {
                  const nextAnim = (e.currentTarget as HTMLSelectElement).value as ElementAnim;
                  const nextOrder = nextAnim === 'none' ? 0 : Math.max(1, selectedEl.anim_order || 1);
                  handleUpdateElement(selectedEl.id, { anim: nextAnim, anim_order: nextOrder }, true);
                }}
              >
                <option value="none">Anim: None</option>
                <option value="fade_in">Anim: Fade In</option>
                <option value="fly_up">Anim: Fly Up</option>
                <option value="zoom_in">Anim: Zoom In</option>
              </select>
              <input
                type="number"
                min="0"
                max="20"
                class="num-sm inner-fill"
                title="Click-to-reveal build step (0 = immediate)"
                value={selectedEl.anim_order ?? 0}
                onchange={(e) => handleUpdateElement(selectedEl.id, { anim_order: Number((e.currentTarget as HTMLInputElement).value) }, true)}
              />
            </div>
          </div>

          {#if selectedEl.kind === 'text'}
            <div class="prop-card inner-fill">
              <strong>Typography</strong>
              <textarea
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
                <ColorPalettePicker
                  value={selectedEl.color || activeTheme.ink}
                  variant="text"
                  title="Text color palettes"
                  onChange={(hex) => handleUpdateElement(selectedEl.id, { color: hex }, true)}
                />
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
                <button type="button" class="fmt-btn inner-fill" onclick={() => handleUpdateElement(selectedEl.id, { fit: 'contain' }, true)}>Fit Contain</button>
                <button type="button" class="fmt-btn inner-fill" onclick={() => handleUpdateElement(selectedEl.id, { fit: 'cover' }, true)}>Fill Cover</button>
              </div>
              <label class="range-lbl">
                Corner Radius ({selectedEl.radius ?? 8}px)
                <input type="range" min="0" max="40" value={selectedEl.radius ?? 8} oninput={(e) => handleUpdateElement(selectedEl.id, { radius: Number((e.currentTarget as HTMLInputElement).value) }, false)} />
              </label>
              <button type="button" class="fmt-btn inner-fill" onclick={openGalleryModal}>Swap from 3D Gallery</button>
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
</section>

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

<!-- Printable 16:9 Slide Handout Sheet (visible only under @media print) -->
<div class="slides-print-sheet">
  {#each slides.filter((s) => !s.hidden) as s, idx (s.id)}
    <div class="print-slide-page">
      <SlideCanvas slide={s} theme={activeTheme} slideNumber={idx + 1} totalSlides={slides.length} readonly={true} />
    </div>
  {/each}
</div>

<!-- Local 3D Gallery Image Picker Modal (shared component) -->
<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle="Select any local artwork from gallery/"
  onSelect={insertGalleryImage}
  onClose={() => (showGalleryModal = false)}
/>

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

<!-- Pro Fullscreen Presenter Mode Overlay -->
{#if presenting && activeSlide}
  <div class="presenter-overlay">
    <div class="pres-hud">
      <div class="pres-left">
        <span class="pres-badge">Slide {activeSlideIdx + 1} / {slides.length}</span>
        <span class="pres-timer">{formatTimer(presentSeconds)}</span>
        <button type="button" class="pres-btn" onclick={() => (timerPaused = !timerPaused)}>
          {timerPaused ? 'Resume' : 'Pause'}
        </button>
      </div>
      <div class="pres-center">
        <button type="button" class="pres-btn" class:active={laserMode} onclick={() => { laserMode = !laserMode; if (laserMode) inkMode = false; }}>
          🔴 Laser (L)
        </button>
        <button type="button" class="pres-btn" class:active={inkMode} onclick={() => { inkMode = !inkMode; if (inkMode) laserMode = false; }}>
          ✏ Ink Pen (P)
        </button>
        <button type="button" class="pres-btn" onclick={clearInkCanvas}>Clear Ink (C)</button>
        <button type="button" class="pres-btn" class:active={showPresenterGrid} onclick={() => (showPresenterGrid = !showPresenterGrid)}>
          ▦ Grid (G)
        </button>
        <button type="button" class="pres-btn" class:active={screenBlank === 'black'} onclick={() => (screenBlank = screenBlank === 'black' ? 'none' : 'black')}>
          ⬛ Black (B)
        </button>
        <button type="button" class="pres-btn" class:active={screenBlank === 'white'} onclick={() => (screenBlank = screenBlank === 'white' ? 'none' : 'white')}>
          ⬜ White (W)
        </button>
        <button type="button" class="pres-btn" class:active={showPresenterNotes} onclick={() => (showPresenterNotes = !showPresenterNotes)}>
          Notes (N)
        </button>
      </div>
      <div class="pres-right">
        <button
          type="button"
          class="pres-btn"
          onclick={presenterRetreat}
        >← Prev</button>
        <button
          type="button"
          class="pres-btn"
          onclick={presenterAdvance}
        >Next →</button>
        <button type="button" class="pres-btn exit" onclick={stopPresenter}>Exit (Esc)</button>
      </div>
    </div>

    <div class="pres-main">
      {#if showPresenterGrid}
        <div class="pres-jump-grid">
          {#each slides as s, idx (s.id)}
            <button
              type="button"
              class="pres-jump-card"
              class:active={idx === activeSlideIdx}
              onclick={() => {
                activeSlideIdx = idx;
                revealStep = 0;
                showPresenterGrid = false;
                clearInkCanvas();
              }}
            >
              <SlideCanvas slide={s} theme={activeTheme} slideNumber={idx + 1} totalSlides={slides.length} mini={true} readonly={true} />
              <span>{idx + 1}. {s.heading || `Slide ${idx + 1}`}</span>
            </button>
          {/each}
        </div>
      {:else}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="pres-stage-wrap"
        class:cursor-laser={laserMode}
        class:cursor-ink={inkMode}
        onpointermove={handlePresenterPointerMove}
        onpointerdown={handlePresenterPointerDown}
        onpointerup={() => (inkDrawing = false)}
        onpointerleave={() => {
          inkDrawing = false;
          laserPos = null;
        }}
      >
        {#key activeSlide.id}
          <div
            class="pres-anim tr-{activeSlide.transition || 'fade'}"
            style="animation-duration: {activeSlide.transition_ms ?? 420}ms;"
          >
            <SlideCanvas
              slide={activeSlide}
              theme={activeTheme}
              slideNumber={activeSlideIdx + 1}
              totalSlides={slides.length}
              {revealStep}
              readonly={true}
            />
          </div>
        {/key}

        <canvas bind:this={inkCanvasEl} class="ink-layer" width="1280" height="720"></canvas>

        {#if laserMode && laserPos}
          <div class="laser-dot" style="left:{laserPos.x}px; top:{laserPos.y}px;"></div>
        {/if}

        {#if screenBlank !== 'none'}
          <button
            type="button"
            class="blank-curtain"
            class:is-white={screenBlank === 'white'}
            onclick={() => (screenBlank = 'none')}
          >
            Click or press Esc / {screenBlank === 'black' ? 'B' : 'W'} to resume
          </button>
        {/if}
      </div>

      {#if showPresenterNotes}
        <aside class="pres-side">
          <div class="pres-next-box">
            <span class="pres-sub-lbl">Next Slide</span>
            {#if nextSlide}
              <SlideCanvas slide={nextSlide} theme={activeTheme} mini={true} readonly={true} />
            {:else}
              <div class="pres-end-card">End of Presentation</div>
            {/if}
          </div>
          <div class="pres-notes-box">
            <span class="pres-sub-lbl">Speaker Notes</span>
            <p class="pres-notes-text">{activeSlide.notes || 'No speaker notes for this slide.'}</p>
          </div>
        </aside>
      {/if}
      {/if}
    </div>
  </div>
{/if}

<style>
  .slides-studio {
    height: calc(100vh - 92px);
    padding: 12px 16px 18px;
    display: grid;
    grid-template-columns: 224px minmax(0, 1fr) 304px;
    gap: 12px;
    max-width: 1580px;
    margin: 0 auto;
  }
  .thumb-card.is-hidden,
  .sorter-card.is-hidden {
    opacity: 0.48;
  }
  .rib-chk {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
    cursor: pointer;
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
  .pres-jump-grid {
    width: 100%;
    height: 100%;
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 16px;
    align-content: start;
    padding: 8px;
  }
  .pres-jump-card {
    background: rgba(15, 23, 42, 0.85);
    border: 1.5px solid rgba(255, 255, 255, 0.16);
    border-radius: 12px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    color: #f8fafc;
    font-size: 12px;
    text-align: left;
    cursor: pointer;
  }
  .pres-jump-card.active {
    border-color: #38bdf8;
  }
  .blank-curtain {
    position: absolute;
    inset: 0;
    z-index: 60;
    background: #000000;
    color: rgba(255, 255, 255, 0.45);
    border-radius: 12px;
    font-size: 12px;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding-bottom: 18px;
    cursor: pointer;
  }
  .blank-curtain.is-white {
    background: #ffffff;
    color: rgba(0, 0, 0, 0.45);
  }
  .slides-print-sheet {
    display: none;
  }
  @media print {
    .slides-studio {
      display: none !important;
    }
    .slides-print-sheet {
      display: block !important;
    }
    .print-slide-page {
      break-after: page;
      margin-bottom: 16px;
    }
  }
  .deck-rail,
  .stage-shell,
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
    gap: 8px;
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
    border: 1px solid rgba(249, 115, 22, 0.45);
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
    overflow-y: auto;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .thumb-card {
    border-radius: 12px;
    padding: 7px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    border: 1.5px solid transparent;
  }
  .thumb-card.active {
    border-color: var(--accent, #f97316);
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
  .thumb-btns {
    display: flex;
    gap: 3px;
  }
  .mini-act {
    background: rgba(255, 255, 255, 0.08);
    border: none;
    color: var(--ink);
    border-radius: 6px;
    font-size: 10.5px;
    padding: 2px 6px;
    cursor: pointer;
  }
  .mini-act.del:hover {
    color: #ef4444;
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
    background: rgba(255, 255, 255, 0.12);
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

  /* 16:9 Stage Viewport + Snap Grid & Smart Center Guides */
  .stage-viewport {
    flex: 1;
    min-height: 0;
    padding: 18px 22px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(8, 12, 22, 0.25);
    overflow: auto;
  }
  .stage-frame {
    position: relative;
    width: min(100%, 920px);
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
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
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

  /* Gallery Modal */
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
  }
  .modal-head {
    padding: 16px 18px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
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

  /* Pro Presenter Overlay */
  .presenter-overlay {
    position: fixed;
    inset: 0;
    z-index: 200;
    background: #050811;
    color: #f8fafc;
    display: flex;
    flex-direction: column;
  }
  .pres-hud {
    padding: 10px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    background: rgba(15, 23, 42, 0.85);
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  }
  .pres-left,
  .pres-center,
  .pres-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .pres-badge {
    font-size: 12px;
    font-weight: 700;
    color: #38bdf8;
  }
  .pres-timer {
    font-family: Consolas, monospace;
    font-size: 13px;
    padding: 3px 8px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.08);
  }
  .pres-btn {
    background: rgba(255, 255, 255, 0.1);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #f8fafc;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    cursor: pointer;
  }
  .pres-btn.active {
    background: rgba(249, 115, 22, 0.35);
    border-color: #f97316;
  }
  .pres-btn.exit {
    border-color: rgba(239, 68, 68, 0.55);
  }
  .pres-btn:disabled {
    opacity: 0.35;
    cursor: default;
  }
  .pres-main {
    flex: 1;
    min-height: 0;
    padding: 18px 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 20px;
  }
  .pres-stage-wrap {
    position: relative;
    flex: 1;
    max-width: min(1160px, 76vw);
  }
  .pres-stage-wrap.cursor-laser {
    cursor: none;
  }
  .pres-stage-wrap.cursor-ink {
    cursor: crosshair;
  }
  .ink-layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 30;
  }
  .laser-dot {
    position: absolute;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: radial-gradient(circle, #ffffff 0%, #ef4444 45%, rgba(239, 68, 68, 0) 75%);
    box-shadow: 0 0 18px 6px rgba(239, 68, 68, 0.85);
    transform: translate(-50%, -50%);
    pointer-events: none;
    z-index: 40;
  }
  .pres-side {
    width: 280px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    align-self: stretch;
  }
  .pres-next-box,
  .pres-notes-box {
    background: rgba(15, 23, 42, 0.78);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 14px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .pres-notes-box {
    flex: 1;
    overflow-y: auto;
  }
  .pres-sub-lbl {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #94a3b8;
  }
  .pres-end-card {
    aspect-ratio: 16 / 9;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.05);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    color: #94a3b8;
  }
  .pres-notes-text {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.6;
    white-space: pre-wrap;
    color: #e2e8f0;
  }

  /* Slide Transitions */
  .pres-anim.tr-fade {
    animation: slideFadeIn ease-out;
  }
  .pres-anim.tr-slide {
    animation: slideMoveIn ease-out;
  }
  .pres-anim.tr-zoom {
    animation: slideZoomIn ease-out;
  }
  @keyframes slideFadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes slideMoveIn {
    from { opacity: 0; transform: translateX(48px); }
    to { opacity: 1; transform: translateX(0); }
  }
  @keyframes slideZoomIn {
    from { opacity: 0; transform: scale(0.92); }
    to { opacity: 1; transform: scale(1); }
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

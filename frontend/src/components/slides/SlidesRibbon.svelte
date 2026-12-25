<script module lang="ts">
  export type SlidesRibbonTab =
    | 'file'
    | 'home'
    | 'insert'
    | 'design'
    | 'transitions'
    | 'animations'
    | 'slideshow'
    | 'review'
    | 'view';

  export type SlideLayoutPresetId =
    | 'title'
    | 'title_body'
    | 'two_column'
    | 'comparison'
    | 'section_header'
    | 'blank';

  export type ArrangeAction =
    | 'front'
    | 'forward'
    | 'backward'
    | 'back'
    | 'left'
    | 'center'
    | 'right'
    | 'top'
    | 'middle'
    | 'bottom'
    | 'dist_h'
    | 'dist_v';

  export type TransitionEasing =
    | 'cubic-bezier(0.22, 1, 0.36, 1)'
    | 'ease-in-out'
    | 'ease-out'
    | 'linear';

  export type ExtendedSlideTransition = 'none' | 'fade' | 'slide' | 'wipe' | 'zoom' | 'morph';

  export const LAYOUT_SWITCHER_OPTIONS: Array<{ id: SlideLayoutPresetId; label: string; icon: string }> = [
    { id: 'title', label: 'Title', icon: '▤' },
    { id: 'title_body', label: 'Title + Content', icon: '☰' },
    { id: 'two_column', label: 'Two-Column', icon: '▥' },
    { id: 'comparison', label: 'Comparison', icon: '◫' },
    { id: 'section_header', label: 'Section Header', icon: '▬' },
    { id: 'blank', label: 'Blank', icon: '▢' }
  ];
</script>

<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import GlassRibbonGroup from '../shared/GlassRibbonGroup.svelte';
  import GlassRibbonShell, { type RibbonTabItem } from '../shared/GlassRibbonShell.svelte';
  import TemplateGalleryStrip, { type SlidesGalleryTemplate } from '../shared/TemplateGalleryStrip.svelte';
  import { portal } from '../../lib/portal';
  import { THEMES as JUNO_THEMES, THEME_ORDER as JUNO_THEME_ORDER, type ThemeKey } from '../../lib/themes';
  import {
    ANIM_PRESETS,
    type AnimTrigger,
    type ElementAnimConfig,
    type ExtendedAnimPreset,
    type MotionPathKind
  } from './slideMeta';
  import type {
    ChartKind,
    ConnectorStyle,
    DeckThemePreset,
    DeckThemeSpec,
    DialectCode,
    ImageColorFilter,
    ImageCropShape,
    ShapeKind,
    ShapeMergeOp,
    SlideData,
    SlideElement
  } from '../../lib/bridge';

  type InternalSlidesTab = SlidesRibbonTab | 'picture_format' | 'shape_format';

  interface Props {
    ribbonTab: SlidesRibbonTab;
    activeSlide: (Omit<SlideData, 'transition'> & { transition?: ExtendedSlideTransition; transition_easing?: TransitionEasing }) | null;
    activeSlideIdx: number;
    selectedEl: SlideElement | null;
    selectedAnim: ElementAnimConfig | null;
    selectedCount: number;
    selectedShapeCount?: number;
    hasClipboard: boolean;
    formatPainterActive: boolean;
    canUndo: boolean;
    canRedo: boolean;
    snapToGrid: boolean;
    showGuides: boolean;
    showRulers: boolean;
    notesExpanded: boolean;
    sorterMode?: boolean;
    stageZoom?: number;
    focusMode?: boolean;
    aspectRatio: '16:9' | '4:3';
    hasEyeDropper: boolean;
    themePreset: DeckThemePreset;
    junoThemeKey?: ThemeKey | 'follow';
    activeJunoThemeKey?: ThemeKey;
    themeKeys: DeckThemePreset[];
    themes: Record<DeckThemePreset, DeckThemeSpec>;
    activeTheme: DeckThemeSpec;
    gradientPresets: Array<{ label: string; css: string }>;
    dialect: DialectCode;
    onTabChange: (tab: SlidesRibbonTab) => void;
    onNewBlankDeck: () => void;
    onSelectTemplate: (tpl: SlidesGalleryTemplate) => void;
    onImportPptx: () => void;
    onExportPptx: () => void;
    onPrintPdf: () => void;
    onOpenHandoutPrint?: () => void;
    onExportHandoutToWord?: () => void;
    onToggleAddSlideMenu: (e: MouseEvent) => void;
    onDuplicateSlide: () => void;
    onAddSection?: () => void;
    onApplyLayout: (preset: SlideLayoutPresetId) => void;
    onUndo: () => void;
    onRedo: () => void;
    onCopyEl: () => void;
    onPasteEl: () => void;
    onDuplicateEl: () => void;
    onSelectAll?: () => void;
    onFormatPainter: () => void;
    onFlipH: () => void;
    onFlipV: () => void;
    onUpdateEl: (patch: Partial<SlideElement>) => void;
    onResetImage?: () => void;
    onUpdateAnim: (patch: Partial<ElementAnimConfig>) => void;
    onUpdateMotionPath?: (kind: MotionPathKind) => void;
    onPreviewAnims: () => void;
    onMergeShapes?: (op: ShapeMergeOp) => void;
    onArrange: (action: ArrangeAction) => void;
    onToggleSnap: () => void;
    onToggleGuides: () => void;
    onToggleRulers: () => void;
    onToggleNotes: () => void;
    onToggleSorter?: (enabled: boolean) => void;
    onSetStageZoom?: (z: number) => void;
    onFitToWindow?: () => void;
    onToggleFocusMode?: () => void;
    onOpenFormatBackground?: () => void;
    onOpenProofread?: () => void;
    onOpenComment?: () => void;
    onOpenCrop: () => void;
    onDeleteEl: () => void;
    onInsertTextBox: () => void;
    onInsertWordArt?: () => void;
    onInsertShape: (kind: ShapeKind) => void;
    connectorTool?: ConnectorStyle | null;
    onSelectConnectorTool?: (style: ConnectorStyle | null) => void;
    animationPaneOpen?: boolean;
    onToggleAnimationPane?: () => void;
    customShowCount?: number;
    onOpenCustomShows?: () => void;
    onInsertSummaryZoom?: () => void;
    onOpenAccessibility?: () => void;
    onInsertSmartArt: (preset: 'process' | 'timeline' | 'matrix' | 'cards' | 'kpi') => void;
    onUploadImage: () => void;
    onOpenGallery: () => void;
    onOpenMediaEmbed: () => void;
    onOpenWebEmbed: () => void;
    onOpenEquation: () => void;
    onInsertCodeBlock?: () => void;
    onOpenIconPicker?: () => void;
    onOpenQuickInsert?: () => void;
    onOpenFindReplace?: () => void;
    onInsertTable: () => void;
    onInsertChart: (kind: ChartKind) => void;
    onSelectTheme: (tk: DeckThemePreset) => void;
    onSelectJunoTheme?: (jk: ThemeKey | 'follow') => void;
    onAspectRatioChange: (ratio: '16:9' | '4:3') => void;
    onEyedropper: (target: 'text' | 'fill' | 'slide_bg') => void;
    onUpdateSlide: (
      patch: Omit<Partial<SlideData>, 'transition'> & { transition?: ExtendedSlideTransition; transition_easing?: TransitionEasing },
      commit?: boolean
    ) => void;
    onApplyDesignToAll: () => void;
    slideMasterMode?: boolean;
    onOpenHeaderFooter?: () => void;
    onToggleSlideMaster?: () => void;
    onResetSlide?: () => void;
    onApplyTransitionToAll: () => void;
    onPreviewTransition: () => void;
    onDuplicateAsMorph?: () => void;
    morphMatchedCount?: number;
    onPlayFromStart: () => void;
    onPlayFromCurrent: () => void;
    onStartPresenterView: () => void;
    onStartRehearsal?: () => void;
    targetTalkMinutes?: number;
    onTargetTalkMinutes?: (mins: number) => void;
    autoAdvanceSec?: number;
    onAutoAdvanceSec?: (sec: number) => void;
    useRehearsedTimings?: boolean;
    onToggleUseRehearsedTimings?: (enabled: boolean) => void;
    loopContinuously?: boolean;
    onToggleLoopContinuously?: (enabled: boolean) => void;
    onChangeDialect: (d: DialectCode) => void;
    onDictate?: () => void;
    onReadAloud?: () => void;
  }

  let {
    ribbonTab,
    activeSlide,
    activeSlideIdx,
    selectedEl,
    selectedAnim,
    selectedCount,
    selectedShapeCount = 0,
    hasClipboard,
    formatPainterActive,
    canUndo,
    canRedo,
    snapToGrid,
    showGuides,
    showRulers,
    notesExpanded,
    sorterMode = false,
    stageZoom = 100,
    focusMode = false,
    aspectRatio,
    hasEyeDropper,
    themePreset,
    junoThemeKey = 'follow',
    activeJunoThemeKey = 'paul',
    themeKeys,
    themes,
    activeTheme,
    gradientPresets,
    dialect,
    onTabChange,
    onNewBlankDeck,
    onSelectTemplate,
    onImportPptx,
    onExportPptx,
    onPrintPdf,
    onOpenHandoutPrint,
    onExportHandoutToWord,
    onToggleAddSlideMenu,
    onDuplicateSlide,
    onAddSection,
    onApplyLayout,
    onUndo,
    onRedo,
    onCopyEl,
    onPasteEl,
    onDuplicateEl,
    onSelectAll,
    onFormatPainter,
    onFlipH,
    onFlipV,
    onUpdateEl,
    onResetImage,
    onUpdateAnim,
    onUpdateMotionPath,
    onPreviewAnims,
    onMergeShapes,
    onArrange,
    onToggleSnap,
    onToggleGuides,
    onToggleRulers,
    onToggleNotes,
    onToggleSorter,
    onSetStageZoom,
    onFitToWindow,
    onToggleFocusMode,
    onOpenFormatBackground,
    onOpenProofread,
    onOpenComment,
    onOpenCrop,
    onDeleteEl,
    onInsertTextBox,
    onInsertWordArt,
    onInsertShape,
    connectorTool = null,
    onSelectConnectorTool,
    animationPaneOpen = false,
    onToggleAnimationPane,
    customShowCount = 0,
    onOpenCustomShows,
    onInsertSummaryZoom,
    onOpenAccessibility,
    onInsertSmartArt,
    onUploadImage,
    onOpenGallery,
    onOpenMediaEmbed,
    onOpenWebEmbed,
    onOpenEquation,
    onInsertCodeBlock,
    onOpenIconPicker,
    onOpenQuickInsert,
    onOpenFindReplace,
    onInsertTable,
    onInsertChart,
    onSelectTheme,
    onSelectJunoTheme,
    onAspectRatioChange,
    onEyedropper,
    onUpdateSlide,
    onApplyDesignToAll,
    slideMasterMode = false,
    onOpenHeaderFooter,
    onToggleSlideMaster,
    onResetSlide,
    onApplyTransitionToAll,
    onPreviewTransition,
    onDuplicateAsMorph,
    morphMatchedCount = 0,
    onPlayFromStart,
    onPlayFromCurrent,
    onStartPresenterView,
    onStartRehearsal,
    targetTalkMinutes = 0,
    onTargetTalkMinutes,
    autoAdvanceSec = 0,
    onAutoAdvanceSec,
    useRehearsedTimings = false,
    onToggleUseRehearsedTimings,
    loopContinuously = false,
    onToggleLoopContinuously,
    onChangeDialect,
    onDictate,
    onReadAloud
  }: Props = $props();

  let fileNewExpanded = $state(true);
  let contextualTab = $state<'picture_format' | 'shape_format' | null>(null);

  const hasSelectedImage = $derived(selectedEl?.kind === 'image');
  const hasSelectedShape = $derived(selectedEl?.kind === 'shape' || selectedShapeCount >= 1);

  $effect(() => {
    if (contextualTab === 'picture_format' && !hasSelectedImage) {
      contextualTab = null;
    } else if (contextualTab === 'shape_format' && !hasSelectedShape) {
      contextualTab = null;
    }
  });

  const effectiveTab = $derived<InternalSlidesTab>(
    contextualTab === 'picture_format' && hasSelectedImage
      ? 'picture_format'
      : contextualTab === 'shape_format' && hasSelectedShape
        ? 'shape_format'
        : ribbonTab
  );

  const ribbonTabs = $derived.by<RibbonTabItem[]>(() => {
    const base: RibbonTabItem[] = [
      { id: 'file', label: 'File' },
      { id: 'home', label: 'Home' },
      { id: 'insert', label: 'Insert' },
      { id: 'design', label: 'Design' },
      { id: 'transitions', label: 'Transitions' },
      { id: 'animations', label: 'Animations' },
      { id: 'slideshow', label: 'Slide Show' },
      { id: 'review', label: 'Review' },
      { id: 'view', label: 'View' }
    ];
    if (hasSelectedImage) {
      base.push({ id: 'picture_format', label: 'Picture Format', contextual: true, accent: '#10b981' });
    }
    if (hasSelectedShape) {
      base.push({ id: 'shape_format', label: 'Shape Format', contextual: true, accent: '#f59e0b' });
    }
    return base;
  });

  function handleTabSelect(id: string) {
    openMenu = null;
    if (id === 'picture_format') {
      contextualTab = 'picture_format';
      return;
    }
    if (id === 'shape_format') {
      contextualTab = 'shape_format';
      return;
    }
    contextualTab = null;
    onTabChange(id as SlidesRibbonTab);
  }

  type PopMenu = 'layout' | 'align' | 'layer' | 'merge' | 'shapes' | 'smartart' | 'charts' | 'themes' | null;
  let openMenu = $state<PopMenu>(null);
  let menuPos = $state({ x: 40, y: 120 });

  const presentationThemeKeys = $derived.by(() => themeKeys.filter((k) => k !== 'match_juno'));

  const SHAPE_GALLERY: Array<{ kind: ShapeKind; label: string; icon: string }> = [
    { kind: 'rect', label: 'Rectangle', icon: '▭' },
    { kind: 'rounded', label: 'Rounded', icon: '▢' },
    { kind: 'circle', label: 'Circle', icon: '◯' },
    { kind: 'arrow', label: 'Arrow', icon: '➜' },
    { kind: 'callout', label: 'Callout', icon: '💬' },
    { kind: 'triangle', label: 'Triangle', icon: '△' },
    { kind: 'diamond', label: 'Diamond', icon: '◇' },
    { kind: 'star', label: 'Star', icon: '★' },
    { kind: 'badge', label: 'Pill', icon: '⬭' },
    { kind: 'line', label: 'Line', icon: '―' }
  ];

  const SMARTART_GALLERY: Array<{ id: 'process' | 'timeline' | 'matrix' | 'cards' | 'kpi'; label: string; icon: string }> = [
    { id: 'process', label: 'Process Flow', icon: '⇶' },
    { id: 'timeline', label: 'Timeline', icon: '⋯' },
    { id: 'matrix', label: '2×2 Matrix', icon: '⊞' },
    { id: 'cards', label: 'Feature Cards', icon: '▤' },
    { id: 'kpi', label: 'KPI Strip', icon: '▦' }
  ];

  const CHART_GALLERY: Array<{ kind: ChartKind; label: string; icon: string }> = [
    { kind: 'bar', label: 'Bar Chart', icon: '📊' },
    { kind: 'line', label: 'Line Chart', icon: '📈' },
    { kind: 'pie', label: 'Pie Chart', icon: '◔' },
    { kind: 'donut', label: 'Donut Chart', icon: '🍩' }
  ];

  const TRANSITION_OPTIONS: Array<{ id: ExtendedSlideTransition; label: string }> = [
    { id: 'none', label: 'None' },
    { id: 'fade', label: 'Fade' },
    { id: 'slide', label: 'Push' },
    { id: 'wipe', label: 'Wipe' },
    { id: 'zoom', label: 'Zoom' },
    { id: 'morph', label: '✦ Morph' }
  ];

  function toggleMenu(name: Exclude<PopMenu, null>, e: MouseEvent, width = 230) {
    if (openMenu === name) {
      openMenu = null;
      return;
    }
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    menuPos = {
      x: Math.max(8, Math.min(window.innerWidth - width - 8, r.left)),
      y: Math.min(window.innerHeight - 240, r.bottom + 6)
    };
    openMenu = name;
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (openMenu && e.key === 'Escape') openMenu = null;
  }
</script>

<svelte:window onkeydown={handleWindowKeydown} />

<GlassRibbonShell tabs={ribbonTabs} activeTab={effectiveTab} onTabChange={handleTabSelect} ariaLabel="Slides Ribbon Tabs">
  {#if effectiveTab === 'file'}
    <GlassRibbonGroup label="Deck" priority={1} order={0}>
      <button type="button" class="gr-btn gr-split" onclick={onNewBlankDeck} title="New blank presentation" aria-label="New blank deck">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M5 3h7l3 3v11H5zM12 3v3h3" /></svg>
        <span>New</span>
      </button>
      <div class="gr-rows">
        <button type="button" class="gr-btn" onclick={onImportPptx} title="Import PowerPoint .pptx">Import .pptx</button>
        <button type="button" class="gr-btn" onclick={onExportPptx} title="Export native PowerPoint .pptx">Export .pptx</button>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Print & Export" priority={2} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onPrintPdf} title="Export 1-slide-per-page landscape PDF">Export PDF</button>
          {#if onOpenHandoutPrint}
            <button type="button" class="gr-btn" onclick={onOpenHandoutPrint} title="Handout &amp; Notes Print Layouts">Handouts</button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onExportHandoutToWord}
            <button type="button" class="gr-btn" onclick={onExportHandoutToWord} title="Create formatted Juno Word handout with slide headings, content, and speaker notes">
              Handout → Word
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'home'}
    <GlassRibbonGroup label="Clipboard" priority={2} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" disabled={!canUndo} onclick={onUndo} title="Undo (Ctrl+Z)" aria-label="Undo">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7.5 6L3.5 10l4 4M4 10h8a4 4 0 0 1 0 8h-2" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={!canRedo} onclick={onRedo} title="Redo (Ctrl+Y)" aria-label="Redo">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M12.5 6l4 4-4 4M16 10H8a4 4 0 0 0 0 8h2" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={selectedCount === 0} onclick={onCopyEl} title="Copy (Ctrl+C)" aria-label="Copy">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="7" y="6.5" width="9" height="10" rx="1.4" /><path d="M13 6.5V5a1.4 1.4 0 0 0-1.4-1.4H5.4A1.4 1.4 0 0 0 4 5v8.2a1.4 1.4 0 0 0 1.4 1.4H7" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" disabled={!hasClipboard} onclick={onPasteEl} title="Paste (Ctrl+V)" aria-label="Paste">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="5" y="4.5" width="10" height="12.5" rx="1.5" /><path d="M7.5 4.5V3.2h5v1.3" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={selectedCount === 0} onclick={onDuplicateEl} title="Duplicate (Ctrl+D)" aria-label="Duplicate">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="4" width="8.5" height="8.5" rx="1.2" /><path d="M12.5 8H16v8H8v-3.5" /></svg>
          </button>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={formatPainterActive}
            disabled={!selectedEl && !formatPainterActive}
            onclick={onFormatPainter}
            title="Format Painter"
            aria-label="Format Painter"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5.5h10v4H4zM14 7.5h2v3h-6.5v5.5" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Slides" priority={1} order={1}>
      <button type="button" class="gr-btn gr-split" onclick={onToggleAddSlideMenu} title="New Slide" aria-label="New Slide">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.6" /><path d="M10 7v6M7 10h6" /></svg>
        <span>New</span>
      </button>
      <div class="gr-rows">
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={openMenu === 'layout'}
            onclick={(e) => toggleMenu('layout', e, 220)}
            title="Slide Layout"
            aria-label="Slide Layout"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.4" /><path d="M3 8.5h14M9.5 8.5V16" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onDuplicateSlide} title="Duplicate Slide" aria-label="Duplicate Slide">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="6.5" width="9.5" height="9.5" rx="1.2" /><path d="M7.5 6.5V4h8.5v8.5h-2.5" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if onResetSlide}
            <button type="button" class="gr-btn gr-ic" onclick={onResetSlide} title="Reset Slide to Master" aria-label="Reset Slide">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 8a5.5 5.5 0 1 1 1.5 6.5M5 4.5V8h3.5" /></svg>
            </button>
          {/if}
          {#if onAddSection}
            <button type="button" class="gr-btn gr-ic" onclick={onAddSection} title="Add Section before current slide" aria-label="Add Section">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 6h13M3.5 10h9M3.5 14h11M15.5 11v5M13 13.5h5" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Font" priority={1} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <FontFamilyPicker
            compact={true}
            value={selectedEl?.font_family || 'Segoe UI'}
            title="System font family"
            onChange={(fam) => onUpdateEl({ font_family: fam })}
          />
          <input
            type="number"
            min="8"
            max="144"
            class="gr-num"
            disabled={!selectedEl || selectedEl.kind !== 'text'}
            value={selectedEl?.font_size ?? 24}
            onchange={(e) => onUpdateEl({ font_size: Math.max(8, Math.min(144, Number((e.currentTarget as HTMLInputElement).value) || 24)) })}
            title="Font size (pt)"
            aria-label="Font size"
          />
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={Boolean(selectedEl?.bold)} onclick={() => onUpdateEl({ bold: !selectedEl?.bold })} title="Bold" aria-label="Bold"><strong>B</strong></button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={Boolean(selectedEl?.italic)} onclick={() => onUpdateEl({ italic: !selectedEl?.italic })} title="Italic" aria-label="Italic"><em>I</em></button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={Boolean(selectedEl?.underline)} onclick={() => onUpdateEl({ underline: !selectedEl?.underline })} title="Underline" aria-label="Underline"><u>U</u></button>
          <ColorPalettePicker
            value={selectedEl?.color || activeTheme.ink}
            variant="text"
            title="Text color palettes"
            onChange={(hex) => onUpdateEl({ color: hex })}
          />
          {#if hasEyeDropper}
            <button type="button" class="gr-btn gr-ic" disabled={!selectedEl} onclick={() => onEyedropper('text')} title="Eyedropper text color" aria-label="Eyedropper text color">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M13.5 3.5l3 3-8.5 8.5-3.5.5.5-3.5zM11 6l3 3" /></svg>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={Boolean(selectedEl?.auto_fit)} onclick={() => onUpdateEl({ auto_fit: !selectedEl?.auto_fit })} title="Auto-Fit Text" aria-label="Auto-Fit Text">
            <span class="glyph-txt">↕A</span>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Paragraph" priority={2} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={Boolean(selectedEl?.bullets)} onclick={() => onUpdateEl({ bullets: !selectedEl?.bullets })} title="Toggle Bullet List" aria-label="Bullet List">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7.5 6h9M7.5 10h9M7.5 14h9" /><circle cx="4.5" cy="6" r="1" /><circle cx="4.5" cy="10" r="1" /><circle cx="4.5" cy="14" r="1" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl} class:active={Boolean(selectedEl?.locked)} onclick={() => onUpdateEl({ locked: !selectedEl?.locked })} title={selectedEl?.locked ? 'Unlock element' : 'Lock element'} aria-label="Lock element">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="5" y="9" width="10" height="7" rx="1.4" /><path d="M7.5 9V6.5a2.5 2.5 0 0 1 5 0V9" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic del" disabled={selectedCount === 0} onclick={onDeleteEl} title="Delete selected (Del)" aria-label="Delete selected">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4.5 6h11M8 6V4.5h4V6M6 6l.8 10h6.4L14 6" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={(selectedEl?.align || 'left') === 'left'} onclick={() => onUpdateEl({ align: 'left' })} title="Align Left" aria-label="Align Left">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M3.5 8.5h9M3.5 12h12M3.5 15.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={selectedEl?.align === 'center'} onclick={() => onUpdateEl({ align: 'center' })} title="Align Center" aria-label="Align Center">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M5.5 8.5h9M4 12h12M6 15.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl || selectedEl.kind !== 'text'} class:active={selectedEl?.align === 'right'} onclick={() => onUpdateEl({ align: 'right' })} title="Align Right" aria-label="Align Right">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M7.5 8.5h9M4.5 12h12M8.5 15.5h8" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Drawing" priority={2} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={openMenu === 'shapes'} onclick={(e) => toggleMenu('shapes', e, 280)} title="Shapes &amp; Smart Connectors" aria-label="Shapes gallery">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="7.5" cy="8" r="3.5" /><rect x="9.5" y="9.5" width="7" height="6.5" rx="1.2" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={openMenu === 'align'} disabled={selectedCount === 0} onclick={(e) => toggleMenu('align', e, 236)} title="Align &amp; Distribute" aria-label="Align and Distribute">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 3.5v13M6.5 6h9v3h-9zM6.5 11.5h6v3h-6z" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={openMenu === 'layer'} disabled={!selectedEl} onclick={(e) => toggleMenu('layer', e, 196)} title="Arrange Layer Order" aria-label="Layer Order">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5l6.5 3.8L10 11 3.5 7.3zM3.5 11.2L10 15l6.5-3.8" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <ColorPalettePicker
            value={selectedEl?.fill || activeTheme.accent}
            variant="swatch"
            title="Shape Fill Color"
            onChange={(hex) => onUpdateEl({ fill: hex })}
          />
          <ColorPalettePicker
            value={selectedEl?.stroke || activeTheme.ink}
            variant="swatch"
            title="Shape Outline Color"
            onChange={(hex) => onUpdateEl({ stroke: hex })}
          />
          <button
            type="button"
            class="gr-btn gr-ic"
            disabled={!selectedEl}
            class:active={Boolean(selectedEl?.shadow)}
            onclick={() => onUpdateEl({ shadow: !selectedEl?.shadow })}
            title="Toggle Drop Shadow"
            aria-label="Toggle Drop Shadow"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="4" width="9" height="9" rx="1.4" /><path d="M8 16h8V8" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Editing" priority={3} order={5}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onOpenFindReplace}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenFindReplace} title="Find &amp; Replace across deck (Ctrl+H)" aria-label="Find and Replace">
              <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="8.8" cy="8.8" r="4.8" /><path d="M12.5 12.5L16.5 16.5" /></svg>
            </button>
          {/if}
          {#if onSelectAll}
            <button type="button" class="gr-btn gr-ic" onclick={onSelectAll} title="Select All elements on slide (Ctrl+A)" aria-label="Select All">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="3.5" width="13" height="13" rx="1.5" stroke-dasharray="2.5 2" /><rect x="6.5" y="6.5" width="7" height="7" rx="1" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onDictate}
            <button type="button" class="gr-btn gr-ic" onclick={onDictate} title="Dictate offline" aria-label="Dictate">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="7.5" y="3" width="5" height="8.5" rx="2.5" /><path d="M5 9.8a5 5 0 0 0 10 0M10 14.8V17M7.5 17h5" /></svg>
            </button>
          {/if}
          {#if onReadAloud}
            <button type="button" class="gr-btn gr-ic" onclick={onReadAloud} title="Read slide aloud offline" aria-label="Read Aloud">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 8.2h2.8L11 4.8v10.4L6.8 11.8H4zM13.8 7.5a3.5 3.5 0 0 1 0 5M15.8 5.5a6.2 6.2 0 0 1 0 9" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'insert'}
    <GlassRibbonGroup label="Slides" priority={2} order={0}>
      <div class="gr-rows">
        <button type="button" class="gr-btn gr-ic" onclick={onToggleAddSlideMenu} title="New Slide" aria-label="New Slide">
          <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><path d="M10 7v6M7 10h6" /></svg>
        </button>
        {#if onInsertSummaryZoom}
          <button type="button" class="gr-btn gr-ic" onclick={onInsertSummaryZoom} title="Insert Section Summary Zoom slide" aria-label="Summary Zoom">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="3.5" width="6" height="5.5" rx="1" /><rect x="11" y="3.5" width="6" height="5.5" rx="1" /><rect x="3" y="11" width="6" height="5.5" rx="1" /><rect x="11" y="11" width="6" height="5.5" rx="1" /></svg>
          </button>
        {/if}
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Tables" priority={2} order={1}>
      <button type="button" class="gr-btn gr-split" onclick={onInsertTable} title="Insert Table" aria-label="Insert Table">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><path d="M3 8h14M3 12h14M8 4v12M12.5 4v12" /></svg>
        <span>Table</span>
      </button>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Images" priority={1} order={2}>
      <div class="gr-rows">
        <button type="button" class="gr-btn gr-ic" onclick={onUploadImage} title="Insert Picture from Disk" aria-label="Insert Picture">
          <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><circle cx="7.5" cy="8" r="1.2" /><path d="M4 14.5l3.8-4 3 2.8 2.2-2.2 3 3.4" /></svg>
        </button>
        <button type="button" class="gr-btn gr-ic" onclick={onOpenGallery} title="Insert from Juno Gallery" aria-label="Juno Gallery">
          <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="3.5" width="6" height="6" rx="1" /><rect x="11" y="3.5" width="6" height="6" rx="1" /><rect x="3" y="11" width="6" height="5.5" rx="1" /><rect x="11" y="11" width="6" height="5.5" rx="1" /></svg>
        </button>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Illustrations" priority={1} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={openMenu === 'shapes' || connectorTool !== null}
            onclick={(e) => toggleMenu('shapes', e, 280)}
            title="Shapes &amp; Smart Connectors"
            aria-label="Shapes and Connectors"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="7.5" cy="8" r="3.5" /><rect x="9.5" y="9.5" width="7" height="6.5" rx="1.2" /></svg>
          </button>
          {#if onOpenIconPicker}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenIconPicker} title="Icons (offline SVG icon picker)" aria-label="Insert Icon">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.2l2.1 4.3 4.7.7-3.4 3.3.8 4.7-4.2-2.2-4.2 2.2.8-4.7L3.2 8.2l4.7-.7z" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={openMenu === 'smartart'} onclick={(e) => toggleMenu('smartart', e, 210)} title="SmartArt Diagrams" aria-label="SmartArt">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="7" width="4.5" height="6" rx="1" /><rect x="12.5" y="3.5" width="4.5" height="5" rx="1" /><rect x="12.5" y="11.5" width="4.5" height="5" rx="1" /><path d="M7.5 10h2.5V6h2.5M10 10v4h2.5" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={openMenu === 'charts'} onclick={(e) => toggleMenu('charts', e, 190)} title="Charts (Bar, Line, Pie, Donut)" aria-label="Insert Chart">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 16.5h13M5.5 16.5v-5M10 16.5v-9M14.5 16.5v-7" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Media" priority={2} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenMediaEmbed} title="Insert Local Audio / Video" aria-label="Insert Audio or Video">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4.5" width="14" height="11" rx="1.6" /><path d="M8.5 7.5l4.5 2.5-4.5 2.5z" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenWebEmbed} title="Insert Live Web Embed (click-to-load gated)" aria-label="Insert Live Web">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="6.5" /><path d="M3.5 10h13M10 3.5c2 2 2 11 0 13M10 3.5c-2 2-2 11 0 13" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if connectorTool && onSelectConnectorTool}
            <button type="button" class="gr-btn del" onclick={() => onSelectConnectorTool(null)} title="Exit Connector Mode">× Conn</button>
          {:else if onInsertCodeBlock}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertCodeBlock} title="Insert Code Block" aria-label="Insert Code Block">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7 6.5L3.5 10 7 13.5M13 6.5L16.5 10 13 13.5M11.2 4.5l-2.4 11" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Text" priority={2} order={5}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onInsertTextBox} title="Insert Text Box" aria-label="Insert Text Box">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4" width="13" height="12" rx="1.5" /><path d="M7 8h6M10 8v5" /></svg>
          </button>
          {#if onOpenHeaderFooter}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenHeaderFooter} title="Header &amp; Footer" aria-label="Header and Footer">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3" width="12" height="14" rx="1.5" /><path d="M4 7h12M4 13h12" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onInsertWordArt}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertWordArt} title="Insert WordArt stylized headline" aria-label="Insert WordArt">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 15.5L10 4.5l5 11M6.8 11.8h6.4" /></svg>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" onclick={onOpenEquation} title="Insert Equation" aria-label="Insert Equation">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M14.5 5H6l4.5 5L6 15h8.5" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Comments" priority={3} order={6}>
      <div class="gr-rows">
        <button type="button" class="gr-btn gr-ic" onclick={onOpenComment ?? onToggleNotes} title="Add Note / Comment" aria-label="Comments">
          <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 4.5h12a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5H9l-3.5 2.5v-2.5H4A1.5 1.5 0 0 1 2.5 13V6A1.5 1.5 0 0 1 4 4.5z" /></svg>
        </button>
        {#if onOpenQuickInsert}
          <button type="button" class="gr-btn gr-ic" onclick={onOpenQuickInsert} title="Quick Insert Palette (/)" aria-label="Quick Insert">
            <span class="glyph-txt">/</span>
          </button>
        {/if}
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'design'}
    <GlassRibbonGroup label="Themes" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn theme-gallery-trigger"
            class:active={openMenu === 'themes'}
            onclick={(e) => toggleMenu('themes', e, 368)}
            title="Browse Presentation Themes &amp; Juno Themes subsection"
            aria-label="Design theme gallery"
          >
            <span class="chip-dot" style="background:{activeTheme.bg}; border-color:{activeTheme.accent};"></span>
            <span class="tg-name">{activeTheme.name}</span>
            <span class="tg-caret">▾</span>
          </button>
        </div>
        <div class="gr-row">
          <div class="quick-theme-dots" role="group" aria-label="Quick theme swatches">
            {#each presentationThemeKeys as tk}
              {@const spec = themes[tk]}
              <button
                type="button"
                class="q-dot"
                class:active={themePreset === tk}
                style="background: linear-gradient(135deg, {spec.bg} 55%, {spec.accent} 55%);"
                title="Apply {spec.name}"
                aria-label="Apply {spec.name}"
                onclick={() => onSelectTheme(tk)}
              ></button>
            {/each}
          </div>
        </div>
      </div>
    </GlassRibbonGroup>

    {#if activeSlide}
      <GlassRibbonGroup label="Variants" priority={2} order={1}>
        <div class="gr-rows">
          <div class="gr-row">
            <ColorPalettePicker
              value={activeSlide.background?.color || activeTheme.bg}
              variant="swatch"
              label="BG"
              title="Slide background color"
              allowClear={true}
              onChange={(hex) => onUpdateSlide({ background: { color: hex, gradient: '', image_filename: '' } })}
              onClear={() => onUpdateSlide({ background: { color: '', gradient: '', image_filename: '' } })}
            />
            {#if hasEyeDropper}
              <button type="button" class="gr-btn gr-ic" onclick={() => onEyedropper('slide_bg')} title="Eyedropper slide background" aria-label="Eyedropper">
                <svg class="gr-svg" viewBox="0 0 20 20"><path d="M13.5 3.5l3 3-8.5 8.5-3.5.5.5-3.5zM11 6l3 3" /></svg>
              </button>
            {/if}
            <button type="button" class="gr-btn" onclick={onApplyDesignToAll} title="Apply background to all slides">Apply All</button>
          </div>
          <div class="gr-row">
            <select
              class="gr-sel"
              aria-label="Gradient background"
              value={activeSlide.background?.gradient || ''}
              onchange={(e) =>
                onUpdateSlide({
                  background: { color: '', gradient: (e.currentTarget as HTMLSelectElement).value, image_filename: '' }
                })}
            >
              {#each gradientPresets as g}
                <option value={g.css}>{g.label}</option>
              {/each}
            </select>
          </div>
        </div>
      </GlassRibbonGroup>

      <GlassRibbonGroup label="Customize" priority={2} order={2}>
        <div class="gr-rows">
          <div class="gr-row">
            <select
              class="gr-sel"
              aria-label="Slide size"
              title="Slide Aspect Ratio (16:9 or 4:3)"
              value={aspectRatio}
              onchange={(e) => onAspectRatioChange((e.currentTarget as HTMLSelectElement).value as '16:9' | '4:3')}
            >
              <option value="16:9">16:9</option>
              <option value="4:3">4:3</option>
            </select>
            {#if onOpenFormatBackground}
              <button type="button" class="gr-btn" onclick={onOpenFormatBackground} title="Open Format Background inspector">Format BG</button>
            {/if}
          </div>
          <div class="gr-row">
            {#if onToggleSlideMaster}
              <button type="button" class="gr-btn" class:active={slideMasterMode} onclick={onToggleSlideMaster} title="Edit Slide Master">Master</button>
            {/if}
            {#if onOpenHeaderFooter}
              <button type="button" class="gr-btn" onclick={onOpenHeaderFooter} title="Header &amp; Footer">Header/Footer</button>
            {/if}
            {#if onResetSlide}
              <button type="button" class="gr-btn gr-ic" onclick={onResetSlide} title="Reset Slide" aria-label="Reset Slide">
                <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 8a5.5 5.5 0 1 1 1.5 6.5M5 4.5V8h3.5" /></svg>
              </button>
            {/if}
          </div>
        </div>
      </GlassRibbonGroup>
    {/if}

  {:else if effectiveTab === 'transitions'}
    {#if activeSlide}
      <GlassRibbonGroup label="Preview" priority={1} order={0}>
        <button type="button" class="gr-btn gr-split" onclick={onPreviewTransition} title="Preview slide transition">
          <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M6.5 4.8l9 5.2-9 5.2z" /></svg>
          <span>Preview</span>
        </button>
        {#if onDuplicateAsMorph}
          <button type="button" class="gr-btn" onclick={onDuplicateAsMorph} title="Duplicate current slide and set to Morph">✦ + Morph</button>
        {/if}
      </GlassRibbonGroup>

      <GlassRibbonGroup label="Transition Gallery" priority={1} order={1}>
        <div class="gr-rows">
          <div class="gr-row">
            {#each TRANSITION_OPTIONS.slice(0, 3) as tr (tr.id)}
              <button
                type="button"
                class="gr-btn"
                class:active={(activeSlide.transition || 'fade') === tr.id}
                onclick={() => onUpdateSlide({ transition: tr.id })}
                title="{tr.label} transition"
              >{tr.label}</button>
            {/each}
          </div>
          <div class="gr-row">
            {#each TRANSITION_OPTIONS.slice(3) as tr (tr.id)}
              <button
                type="button"
                class="gr-btn"
                class:active={(activeSlide.transition || 'fade') === tr.id}
                onclick={() => {
                  const patch: Omit<Partial<SlideData>, 'transition'> & {
                    transition?: ExtendedSlideTransition;
                    transition_easing?: TransitionEasing;
                  } = { transition: tr.id };
                  if (tr.id === 'morph' && (activeSlide.transition_ms ?? 420) < 600) patch.transition_ms = 800;
                  onUpdateSlide(patch);
                  if (tr.id === 'morph' && activeSlideIdx > 0) queueMicrotask(() => onPreviewTransition());
                }}
                title="{tr.label} transition"
              >{tr.label}</button>
            {/each}
            {#if (activeSlide.transition || 'fade') === 'morph'}
              <span class="morph-match-pill" title="Matched elements from previous slide">{morphMatchedCount} matched</span>
            {/if}
          </div>
        </div>
      </GlassRibbonGroup>

      <GlassRibbonGroup label="Timing" priority={2} order={2}>
        <div class="gr-rows">
          <div class="gr-row">
            <label class="rib-num-lbl" title="Transition duration">
              <span>{((activeSlide.transition_ms ?? 420) / 1000).toFixed(2)}s</span>
              <input
                type="range"
                min="400"
                max="2000"
                step="50"
                class="tr-rng"
                aria-label="Transition duration"
                value={Math.max(400, activeSlide.transition_ms ?? 420)}
                oninput={(e) => onUpdateSlide({ transition_ms: Number((e.currentTarget as HTMLInputElement).value) }, false)}
              />
            </label>
            <select
              class="gr-sel"
              aria-label="Transition easing"
              value={activeSlide.transition_easing || 'cubic-bezier(0.22, 1, 0.36, 1)'}
              onchange={(e) => onUpdateSlide({ transition_easing: (e.currentTarget as HTMLSelectElement).value as TransitionEasing })}
            >
              <option value="cubic-bezier(0.22, 1, 0.36, 1)">Smooth</option>
              <option value="ease-in-out">Ease In-Out</option>
              <option value="ease-out">Ease Out</option>
              <option value="linear">Linear</option>
            </select>
          </div>
          <div class="gr-row">
            <button type="button" class="gr-btn" onclick={onApplyTransitionToAll} title="Apply transition to all slides">Apply All</button>
            {#if onAutoAdvanceSec}
              <label class="rib-num-lbl" title="Auto-advance seconds (0 = On Click)">
                <span>{autoAdvanceSec > 0 ? 'Auto' : 'Click'}</span>
                <input
                  type="number"
                  min="0"
                  max="600"
                  class="gr-num"
                  aria-label="Auto-advance seconds"
                  value={autoAdvanceSec}
                  onchange={(e) => onAutoAdvanceSec(Math.max(0, Math.min(600, Number((e.currentTarget as HTMLInputElement).value) || 0)))}
                />
                <span>s</span>
              </label>
            {/if}
          </div>
        </div>
      </GlassRibbonGroup>
    {/if}

  {:else if effectiveTab === 'animations'}
    <GlassRibbonGroup label="Preview" priority={1} order={0}>
      <button type="button" class="gr-btn gr-split" onclick={onPreviewAnims} title="Preview element animations">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M6.5 4.8l9 5.2-9 5.2z" /></svg>
        <span>Preview</span>
      </button>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Animation Gallery" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            disabled={!selectedEl}
            value={selectedAnim?.preset ?? 'none'}
            onchange={(e) => {
              const p = (e.currentTarget as HTMLSelectElement).value as ExtendedAnimPreset;
              const nextOrder = p === 'none' ? 0 : Math.max(1, selectedAnim?.order || 1);
              onUpdateAnim({ preset: p, order: nextOrder });
            }}
            aria-label="Element animation preset"
            title="Entrance, Emphasis &amp; Exit Animations"
          >
            {#each ANIM_PRESETS as p (p.id)}
              <option value={p.id}>{p.icon} {p.label}{p.category !== 'none' ? ` (${p.category})` : ''}</option>
            {/each}
          </select>
        </div>
        <div class="gr-row">
          {#if onUpdateMotionPath}
            {#each ([
              { id: 'none', label: 'No Path' },
              { id: 'line', label: '↗ Line' },
              { id: 'arc', label: '⌒ Arc' },
              { id: 'loop', label: '⟳ Loop' }
            ] as const) as mp (mp.id)}
              <button
                type="button"
                class="gr-btn"
                class:active={Boolean(selectedEl && (selectedAnim?.motionPath?.kind ?? 'none') === mp.id)}
                disabled={!selectedEl}
                onclick={() => onUpdateMotionPath(mp.id)}
                title="Motion Path: {mp.label}"
              >{mp.label}</button>
            {/each}
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Advanced" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onToggleAnimationPane}
            <button type="button" class="gr-btn" class:active={animationPaneOpen} onclick={onToggleAnimationPane} title="Toggle Visual Animation Timeline Pane">
              Animation Pane
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <select
            class="gr-sel"
            disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
            value={selectedAnim?.trigger ?? 'on_click'}
            onchange={(e) => onUpdateAnim({ trigger: (e.currentTarget as HTMLSelectElement).value as AnimTrigger })}
            title="Animation Start Trigger"
            aria-label="Animation Trigger"
          >
            <option value="on_click">On Click</option>
            <option value="with_previous">With Previous</option>
            <option value="after_previous">After Previous</option>
          </select>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Timing" priority={2} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <label class="rib-num-lbl" title="Duration (ms)">
            <span>Dur</span>
            <input
              type="number"
              min="100"
              max="5000"
              step="50"
              class="gr-num"
              disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
              value={selectedAnim?.durationMs ?? 450}
              onchange={(e) => onUpdateAnim({ durationMs: Math.max(100, Math.min(5000, Number((e.currentTarget as HTMLInputElement).value) || 450)) })}
              aria-label="Animation duration ms"
            />
          </label>
          <label class="rib-num-lbl" title="Delay (ms)">
            <span>Del</span>
            <input
              type="number"
              min="0"
              max="5000"
              step="100"
              class="gr-num"
              disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
              value={selectedAnim?.delayMs ?? 0}
              onchange={(e) => onUpdateAnim({ delayMs: Math.max(0, Math.min(5000, Number((e.currentTarget as HTMLInputElement).value) || 0)) })}
              aria-label="Animation delay ms"
            />
          </label>
        </div>
        <div class="gr-row">
          <label class="rib-num-lbl" title="Animation order step">
            <span>#</span>
            <input
              type="number"
              min="0"
              max="20"
              class="gr-num"
              disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
              value={selectedAnim?.order ?? 0}
              onchange={(e) => onUpdateAnim({ order: Math.max(0, Math.min(20, Number((e.currentTarget as HTMLInputElement).value) || 0)) })}
              aria-label="Animation order"
            />
          </label>
          <button
            type="button"
            class="gr-btn gr-ic"
            disabled={!selectedEl || (selectedAnim?.order ?? 0) <= 1}
            onclick={() => onUpdateAnim({ order: Math.max(1, (selectedAnim?.order ?? 1) - 1) })}
            title="Move Earlier"
            aria-label="Move animation earlier"
          >↑</button>
          <button
            type="button"
            class="gr-btn gr-ic"
            disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
            onclick={() => onUpdateAnim({ order: Math.min(20, (selectedAnim?.order ?? 0) + 1) })}
            title="Move Later"
            aria-label="Move animation later"
          >↓</button>
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'slideshow'}
    <GlassRibbonGroup label="Start Slide Show" priority={1} order={0}>
      <button type="button" class="gr-btn gr-split" onclick={onPlayFromStart} title="From Beginning (F5)">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M5.5 4.5l10 5.5-10 5.5z" /></svg>
        <span>From Start</span>
      </button>
      <div class="gr-rows">
        <button type="button" class="gr-btn" onclick={onPlayFromCurrent} title="From Current Slide {activeSlideIdx + 1} (Shift+F5)">
          From Slide {activeSlideIdx + 1}
        </button>
        {#if onOpenCustomShows}
          <button type="button" class="gr-btn" onclick={onOpenCustomShows} title="Custom Slide Shows">
            Custom Shows{customShowCount > 0 ? ` (${customShowCount})` : ''}
          </button>
        {/if}
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Set Up" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onStartPresenterView} title="Presenter View (Current + Next + Notes + Timer)">Presenter View</button>
          {#if onStartRehearsal}
            <button type="button" class="gr-btn" onclick={onStartRehearsal} title="Rehearse Timings">Rehearse</button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onToggleLoopContinuously}
            <button type="button" class="gr-btn" class:active={loopContinuously} onclick={() => onToggleLoopContinuously(!loopContinuously)} title="Loop continuously (Kiosk mode)">Loop</button>
          {/if}
          {#if onOpenHandoutPrint}
            <button type="button" class="gr-btn" onclick={onOpenHandoutPrint} title="Handout &amp; Notes Print Layouts">Handout Print</button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Timings" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onTargetTalkMinutes}
            <label class="rib-num-lbl" title="Target talk duration (minutes)">
              <span>Target</span>
              <input
                type="number"
                min="0"
                max="240"
                class="gr-num"
                value={targetTalkMinutes}
                onchange={(e) => onTargetTalkMinutes(Math.max(0, Math.min(240, Number((e.currentTarget as HTMLInputElement).value) || 0)))}
                aria-label="Target minutes"
              />
              <span>m</span>
            </label>
          {/if}
          {#if onAutoAdvanceSec}
            <label class="rib-num-lbl" title="Auto-advance seconds">
              <span>Auto</span>
              <input
                type="number"
                min="0"
                max="600"
                class="gr-num"
                value={autoAdvanceSec}
                onchange={(e) => onAutoAdvanceSec(Math.max(0, Math.min(600, Number((e.currentTarget as HTMLInputElement).value) || 0)))}
                aria-label="Auto advance seconds"
              />
              <span>s</span>
            </label>
          {/if}
        </div>
        <div class="gr-row">
          {#if onToggleUseRehearsedTimings}
            <button type="button" class="gr-btn" class:active={useRehearsedTimings} onclick={() => onToggleUseRehearsedTimings(!useRehearsedTimings)} title="Use saved Rehearse Timings">
              Use Timings
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'review'}
    <GlassRibbonGroup label="Accessibility" priority={1} order={0}>
      {#if onOpenAccessibility}
        <button type="button" class="gr-btn gr-split" onclick={onOpenAccessibility} title="Check Accessibility (WCAG contrast, font sizes, alt-text, overlaps)">
          <svg class="gr-svg-lg" viewBox="0 0 20 20"><circle cx="10" cy="4.8" r="1.6" /><path d="M4.5 8h11M10 8v4l-2.5 4.5M10 12l2.5 4.5" /></svg>
          <span>Check A11y</span>
        </button>
      {/if}
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Proofing" priority={2} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            aria-label="Deck proofing dialect"
            value={dialect}
            onchange={(e) => onChangeDialect((e.currentTarget as HTMLSelectElement).value as DialectCode)}
          >
            <option value="en-US">en-US</option>
            <option value="en-GB">en-GB</option>
          </select>
          {#if onOpenProofread}
            <button type="button" class="gr-btn" onclick={onOpenProofread} title="Open offline 0-AI Grammar &amp; Proofread inspector">Proofread</button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Notes & Comments" priority={1} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" class:active={notesExpanded} onclick={onToggleNotes} title="Toggle Speaker Notes drawer">Speaker Notes</button>
          <button type="button" class="gr-btn" onclick={onOpenComment ?? onToggleNotes} title="Add Slide Comment / Note">Comments</button>
        </div>
        <div class="gr-row">
          {#if onReadAloud}
            <button type="button" class="gr-btn gr-ic" onclick={onReadAloud} title="Read slide &amp; notes aloud offline" aria-label="Read Aloud">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 8.2h2.8L11 4.8v10.4L6.8 11.8H4zM13.8 7.5a3.5 3.5 0 0 1 0 5M15.8 5.5a6.2 6.2 0 0 1 0 9" /></svg>
            </button>
          {/if}
          {#if onDictate}
            <button type="button" class="gr-btn gr-ic" onclick={onDictate} title="Dictate offline" aria-label="Dictate">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="7.5" y="3" width="5" height="8.5" rx="2.5" /><path d="M5 9.8a5 5 0 0 0 10 0M10 14.8V17M7.5 17h5" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'view'}
    <GlassRibbonGroup label="Presentation Views" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn"
            class:active={!sorterMode && !slideMasterMode}
            onclick={() => {
              onToggleSorter?.(false);
              if (slideMasterMode) onToggleSlideMaster?.();
            }}
            title="Normal Slide Editor View"
          >Normal</button>
          <button
            type="button"
            class="gr-btn"
            class:active={sorterMode}
            onclick={() => onToggleSorter?.(!sorterMode)}
            title="Slide Sorter Grid View"
          >Slide Sorter</button>
        </div>
        <div class="gr-row">
          {#if onToggleSlideMaster}
            <button type="button" class="gr-btn" class:active={slideMasterMode} onclick={onToggleSlideMaster} title="Live Slide Master View">Slide Master</button>
          {/if}
          {#if onToggleFocusMode}
            <button type="button" class="gr-btn gr-ic" class:active={focusMode} onclick={onToggleFocusMode} title="Focus Mode" aria-label="Focus Mode">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 7V3.5H7M13 3.5h3.5V7M16.5 13v3.5H13M7 16.5H3.5V13" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Show" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={showRulers} onclick={onToggleRulers} title="Toggle Rulers" aria-label="Toggle Rulers">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="7" width="14" height="6" rx="1" /><path d="M6.5 7v2.5M10 7v3.5M13.5 7v2.5" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={snapToGrid} onclick={onToggleSnap} title="Toggle Gridlines &amp; Snap-to-Grid" aria-label="Toggle Gridlines">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="3.5" width="13" height="13" rx="1" /><path d="M3.5 8h13M3.5 12h13M8 3.5v13M12 3.5v13" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={showGuides} onclick={onToggleGuides} title="Toggle Smart Center Guides" aria-label="Toggle Smart Guides">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3v14M3 10h14" /><circle cx="10" cy="10" r="2.2" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" class:active={notesExpanded} onclick={onToggleNotes} title="Toggle Speaker Notes drawer">Speaker Notes</button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Zoom" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onFitToWindow}
            <button type="button" class="gr-btn" onclick={onFitToWindow} title="Fit Slide to Window">Fit to Window</button>
          {/if}
          {#if onSetStageZoom}
            <button type="button" class="gr-btn" class:active={stageZoom === 100} onclick={() => onSetStageZoom(100)} title="Zoom to 100%">100%</button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onSetStageZoom}
            <select
              class="gr-sel"
              aria-label="Canvas Zoom"
              value={String(stageZoom)}
              onchange={(e) => onSetStageZoom(Number((e.currentTarget as HTMLSelectElement).value) || 100)}
            >
              <option value="50">50%</option>
              <option value="75">75%</option>
              <option value="90">90%</option>
              <option value="100">100%</option>
              <option value="125">125%</option>
              <option value="150">150%</option>
            </select>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'picture_format' && selectedEl && selectedEl.kind === 'image'}
    <GlassRibbonGroup label="Adjust" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            aria-label="Image Color Filter"
            title="Image Color Filter"
            value={selectedEl.color_filter || 'none'}
            onchange={(e) => onUpdateEl({ color_filter: (e.currentTarget as HTMLSelectElement).value as ImageColorFilter })}
          >
            <option value="none">Filter: None</option>
            <option value="grayscale">Grayscale</option>
            <option value="warm">Warm</option>
            <option value="high_contrast">High Contrast</option>
            <option value="soft_fade">Soft Fade</option>
          </select>
          {#if onResetImage}
            <button type="button" class="gr-btn gr-ic" onclick={onResetImage} title="Reset Image (crop, shape, filter, rotation)" aria-label="Reset Image">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 8a5.5 5.5 0 1 1 1.5 6.5M5 4.5V8h3.5" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <input
            type="text"
            class="gr-inp alt-inp"
            value={selectedEl.alt_text || ''}
            placeholder="Alt text description…"
            title="Accessible Alt Text"
            aria-label="Image Alt Text"
            onchange={(e) => onUpdateEl({ alt_text: (e.currentTarget as HTMLInputElement).value })}
          />
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Crop & Shape" priority={1} order={1}>
      <button type="button" class="gr-btn gr-split" onclick={onOpenCrop} title="Non-destructive Image Crop">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M6 3.5V14h10.5M3.5 6H14v10.5" /></svg>
        <span>Crop</span>
      </button>
      <div class="gr-rows">
        <select
          class="gr-sel"
          aria-label="Crop to Shape"
          title="Crop Image to Shape"
          value={selectedEl.crop_shape || 'rect'}
          onchange={(e) => onUpdateEl({ crop_shape: (e.currentTarget as HTMLSelectElement).value as ImageCropShape })}
        >
          <option value="rect">Rect</option>
          <option value="rounded">Rounded</option>
          <option value="circle">Circle / Oval</option>
          <option value="diamond">Diamond</option>
          <option value="hexagon">Hexagon</option>
          <option value="pill">Pill</option>
          <option value="triangle">Triangle</option>
        </select>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Arrange & Size" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={(e) => toggleMenu('align', e, 236)} title="Align Image" aria-label="Align">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 3.5v13M6.5 6h9v3h-9zM6.5 11.5h6v3h-6z" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={(e) => toggleMenu('layer', e, 196)} title="Layer Order" aria-label="Layer">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5l6.5 3.8L10 11 3.5 7.3zM3.5 11.2L10 15l6.5-3.8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={Boolean(selectedEl.flip_h)} onclick={onFlipH} title="Flip Horizontal" aria-label="Flip Horizontal">⇄</button>
          <button type="button" class="gr-btn gr-ic" class:active={Boolean(selectedEl.flip_v)} onclick={onFlipV} title="Flip Vertical" aria-label="Flip Vertical">⇅</button>
        </div>
        <div class="gr-row">
          <label class="rib-num-lbl" title="Width (%)">
            <span>W</span>
            <input
              type="number"
              min="4"
              max="100"
              class="gr-num"
              value={Math.round(selectedEl.w)}
              onchange={(e) => onUpdateEl({ w: Math.max(4, Math.min(100, Number((e.currentTarget as HTMLInputElement).value) || 20)) })}
              aria-label="Width percent"
            />
          </label>
          <label class="rib-num-lbl" title="Height (%)">
            <span>H</span>
            <input
              type="number"
              min="4"
              max="100"
              class="gr-num"
              value={Math.round(selectedEl.h)}
              onchange={(e) => onUpdateEl({ h: Math.max(4, Math.min(100, Number((e.currentTarget as HTMLInputElement).value) || 20)) })}
              aria-label="Height percent"
            />
          </label>
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'shape_format' && hasSelectedShape}
    <GlassRibbonGroup label="Merge Shapes" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" disabled={!onMergeShapes || selectedShapeCount < 2} onclick={() => onMergeShapes?.('union')} title="Union 2+ selected shapes">Union</button>
          <button type="button" class="gr-btn" disabled={!onMergeShapes || selectedShapeCount < 2} onclick={() => onMergeShapes?.('combine')} title="Combine 2+ selected shapes">Combine</button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" disabled={!onMergeShapes || selectedShapeCount < 2} onclick={() => onMergeShapes?.('subtract')} title="Subtract overlapping shapes">Subtract</button>
          <button type="button" class="gr-btn" disabled={!onMergeShapes || selectedShapeCount < 2} onclick={() => onMergeShapes?.('intersect')} title="Intersect selected shapes">Intersect</button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Shape Styles" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <ColorPalettePicker
            value={selectedEl?.fill || activeTheme.accent}
            variant="swatch"
            label="Fill"
            title="Shape Fill Color"
            onChange={(hex) => onUpdateEl({ fill: hex })}
          />
          <ColorPalettePicker
            value={selectedEl?.stroke || activeTheme.ink}
            variant="swatch"
            label="Stroke"
            title="Shape Outline Color"
            onChange={(hex) => onUpdateEl({ stroke: hex })}
          />
        </div>
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn"
            disabled={!selectedEl}
            class:active={Boolean(selectedEl?.shadow)}
            onclick={() => onUpdateEl({ shadow: !selectedEl?.shadow })}
            title="Toggle Drop Shadow"
          >Shadow</button>
          {#if hasEyeDropper}
            <button type="button" class="gr-btn gr-ic" disabled={!selectedEl} onclick={() => onEyedropper('fill')} title="Eyedropper Shape Fill" aria-label="Eyedropper Fill">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M13.5 3.5l3 3-8.5 8.5-3.5.5.5-3.5zM11 6l3 3" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Arrange" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={(e) => toggleMenu('align', e, 236)} title="Align &amp; Distribute" aria-label="Align">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 3.5v13M6.5 6h9v3h-9zM6.5 11.5h6v3h-6z" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={(e) => toggleMenu('layer', e, 196)} title="Layer Order" aria-label="Layer">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5l6.5 3.8L10 11 3.5 7.3zM3.5 11.2L10 15l6.5-3.8" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn gr-ic"
            disabled={!selectedEl}
            onclick={() => onUpdateEl({ rotation: (((selectedEl?.rotation ?? 0) + 90) % 360) })}
            title="Rotate 90° clockwise"
            aria-label="Rotate 90 degrees"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M14.5 7.5A5 5 0 1 0 15 12M14.5 4v3.5H11" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl} class:active={Boolean(selectedEl?.flip_h)} onclick={onFlipH} title="Flip Horizontal" aria-label="Flip Horizontal">⇄</button>
          <button type="button" class="gr-btn gr-ic" disabled={!selectedEl} class:active={Boolean(selectedEl?.flip_v)} onclick={onFlipV} title="Flip Vertical" aria-label="Flip Vertical">⇅</button>
        </div>
      </div>
    </GlassRibbonGroup>

    {#if selectedEl}
      <GlassRibbonGroup label="Size" priority={3} order={3}>
        <div class="gr-rows">
          <div class="gr-row">
            <label class="rib-num-lbl" title="Width (%)">
              <span>W</span>
              <input
                type="number"
                min="2"
                max="100"
                class="gr-num"
                value={Math.round(selectedEl.w)}
                onchange={(e) => onUpdateEl({ w: Math.max(2, Math.min(100, Number((e.currentTarget as HTMLInputElement).value) || 20)) })}
                aria-label="Shape width percent"
              />
            </label>
            <label class="rib-num-lbl" title="Height (%)">
              <span>H</span>
              <input
                type="number"
                min="2"
                max="100"
                class="gr-num"
                value={Math.round(selectedEl.h)}
                onchange={(e) => onUpdateEl({ h: Math.max(2, Math.min(100, Number((e.currentTarget as HTMLInputElement).value) || 20)) })}
                aria-label="Shape height percent"
              />
            </label>
          </div>
          <div class="gr-row">
            <label class="rib-num-lbl" title="Rotation (degrees)">
              <span>↻</span>
              <input
                type="number"
                min="-360"
                max="360"
                class="gr-num"
                value={Math.round(selectedEl.rotation ?? 0)}
                onchange={(e) => onUpdateEl({ rotation: Math.max(-360, Math.min(360, Number((e.currentTarget as HTMLInputElement).value) || 0)) })}
                aria-label="Shape rotation degrees"
              />
              <span>°</span>
            </label>
          </div>
        </div>
      </GlassRibbonGroup>
    {/if}
  {/if}

  {#snippet belowDeck()}
    {#if effectiveTab === 'file'}
      <TemplateGalleryStrip
        mode="slides"
        bind:expanded={fileNewExpanded}
        onSelectSlides={onSelectTemplate}
      />
    {/if}
  {/snippet}
</GlassRibbonShell>

<!-- Portaled Dropdown Popovers -->
{#if openMenu}
  <div use:portal class="pop-portal-root">
    <div class="pop-backdrop" role="presentation" onclick={() => (openMenu = null)}></div>
    <div
      class="pop-panel aerogel-rain"
      class:pop-themes-wide={openMenu === 'themes'}
      style="left:{menuPos.x}px; top:{menuPos.y}px;"
      role="menu"
    >
      {#if openMenu === 'themes'}
        <div class="pop-title">Presentation Themes</div>
        <div class="theme-card-grid">
          {#each presentationThemeKeys as tk (tk)}
            {@const spec = themes[tk]}
            <button
              type="button"
              class="theme-card"
              class:selected={themePreset === tk}
              onclick={() => {
                onSelectTheme(tk);
                openMenu = null;
              }}
            >
              <span class="tc-preview" style="background:{spec.bg}; border-color:{spec.accent};">
                <span class="tc-bar" style="background:{spec.ink};"></span>
                <span class="tc-sub" style="background:{spec.muted};"></span>
                <span class="tc-acc" style="background:{spec.accent};"></span>
              </span>
              <span class="tc-label">{spec.name}</span>
            </button>
          {/each}
        </div>

        <div class="pop-sub-div hairline-t">
          <div class="pop-title">Juno Themes</div>
          <button
            type="button"
            class="juno-follow-btn inner-fill"
            class:selected={themePreset === 'match_juno' && junoThemeKey === 'follow'}
            onclick={() => {
              onSelectJunoTheme?.('follow');
              openMenu = null;
            }}
          >
            <span
              class="chip-dot"
              style="background:{JUNO_THEMES[activeJunoThemeKey]?.bg ?? '#0A1329'}; border-color:{JUNO_THEMES[activeJunoThemeKey]?.accent ?? '#B9D3EE'};"
            ></span>
            <span>Follow Active Juno Theme ({JUNO_THEMES[activeJunoThemeKey]?.name ?? 'Midnight Blue'})</span>
          </button>

          <div class="juno-theme-grid">
            {#each JUNO_THEME_ORDER as jk (jk)}
              {@const jt = JUNO_THEMES[jk]}
              <button
                type="button"
                class="juno-theme-item inner-fill"
                class:selected={themePreset === 'match_juno' && junoThemeKey === jk}
                title="Apply Juno '{jt.name}' palette"
                onclick={() => {
                  onSelectJunoTheme?.(jk);
                  openMenu = null;
                }}
              >
                <span class="jt-orb" style="background: radial-gradient(circle at 35% 35%, {jt.accent}, {jt.brand} 60%, {jt.bg} 100%);"></span>
                <span class="jt-name">{jt.name}</span>
              </button>
            {/each}
          </div>
        </div>

      {:else if openMenu === 'layout'}
        <div class="pop-title">Slide Layout</div>
        <div class="pop-grid-2">
          {#each LAYOUT_SWITCHER_OPTIONS as opt (opt.id)}
            <button
              type="button"
              class="pop-item inner-fill"
              onclick={() => {
                onApplyLayout(opt.id);
                openMenu = null;
              }}
            >
              <span class="pop-ic">{opt.icon}</span>
              <span>{opt.label}</span>
            </button>
          {/each}
        </div>

      {:else if openMenu === 'align'}
        <div class="pop-title">Align ({selectedCount > 1 ? `${selectedCount} selected` : 'to slide'})</div>
        <div class="pop-grid-3">
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('left'); openMenu = null; }}>⇤ Left</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('center'); openMenu = null; }}>↔ Center</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('right'); openMenu = null; }}>⇥ Right</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('top'); openMenu = null; }}>⇡ Top</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('middle'); openMenu = null; }}>↕ Middle</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('bottom'); openMenu = null; }}>⇣ Bottom</button>
        </div>
        <div class="pop-title" style="margin-top:6px;">Distribute</div>
        <div class="pop-grid-2">
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('dist_h'); openMenu = null; }}>⇿ Horiz</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('dist_v'); openMenu = null; }}>⇳ Vert</button>
        </div>

      {:else if openMenu === 'layer'}
        <div class="pop-title">Object Layer Order</div>
        <div class="pop-col">
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('front'); openMenu = null; }}>⇈ Bring to Front</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('forward'); openMenu = null; }}>↑ Bring Forward</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('backward'); openMenu = null; }}>↓ Send Backward</button>
          <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('back'); openMenu = null; }}>⇊ Send to Back</button>
        </div>

      {:else if openMenu === 'shapes'}
        <div class="pop-title">Shapes Gallery</div>
        <div class="pop-grid-shapes">
          {#each SHAPE_GALLERY as sh (sh.kind)}
            <button
              type="button"
              class="shape-cell inner-fill"
              title="Insert {sh.label}"
              aria-label="Insert {sh.label}"
              onclick={() => {
                onSelectConnectorTool?.(null);
                onInsertShape(sh.kind);
                openMenu = null;
              }}
            >
              <span class="sh-ic">{sh.icon}</span>
              <small>{sh.label}</small>
            </button>
          {/each}
        </div>
        {#if onSelectConnectorTool}
          <div class="pop-sub-div hairline-t">
            <div class="pop-title">Smart Connectors</div>
            <div class="pop-grid-3">
              <button type="button" class="pop-item inner-fill" class:active-pill={connectorTool === 'straight'} onclick={() => { onSelectConnectorTool('straight'); openMenu = null; }}>↗ Straight</button>
              <button type="button" class="pop-item inner-fill" class:active-pill={connectorTool === 'elbow'} onclick={() => { onSelectConnectorTool('elbow'); openMenu = null; }}>↱ Elbow</button>
              <button type="button" class="pop-item inner-fill" class:active-pill={connectorTool === 'curved'} onclick={() => { onSelectConnectorTool('curved'); openMenu = null; }}>↝ Curved</button>
            </div>
          </div>
        {/if}

      {:else if openMenu === 'smartart'}
        <div class="pop-title">SmartArt Diagrams</div>
        <div class="pop-col">
          {#each SMARTART_GALLERY as sa (sa.id)}
            <button type="button" class="pop-item inner-fill" onclick={() => { onInsertSmartArt(sa.id); openMenu = null; }}>
              <span class="pop-ic">{sa.icon}</span>
              <span>{sa.label}</span>
            </button>
          {/each}
        </div>

      {:else if openMenu === 'charts'}
        <div class="pop-title">Insert Chart</div>
        <div class="pop-col">
          {#each CHART_GALLERY as ch (ch.kind)}
            <button type="button" class="pop-item inner-fill" onclick={() => { onInsertChart(ch.kind); openMenu = null; }}>
              <span class="pop-ic">{ch.icon}</span>
              <span>{ch.label}</span>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .glyph-txt {
    font-size: 11px;
    font-weight: 700;
    line-height: 1;
  }
  .rib-num-lbl {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .tr-rng {
    width: 66px;
    accent-color: var(--brand);
    cursor: pointer;
  }
  .alt-inp {
    width: 152px;
  }
  .theme-gallery-trigger {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    max-width: 176px;
  }
  .tg-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .tg-caret {
    font-size: 9px;
    opacity: 0.72;
  }
  .quick-theme-dots {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding-left: 2px;
  }
  .q-dot {
    width: 15px;
    height: 15px;
    border-radius: 50%;
    border: 1.5px solid rgba(var(--accent-rgb), 0.35);
    padding: 0;
    cursor: pointer;
    transition: transform 0.12s ease, border-color 0.12s ease;
  }
  .q-dot:hover {
    transform: scale(1.14);
  }
  .q-dot.active {
    border-color: var(--brand);
    box-shadow: 0 0 0 2px rgba(var(--brand-rgb), 0.45);
  }
  .chip-dot {
    width: 11px;
    height: 11px;
    border-radius: 50%;
    border: 2px solid;
    flex-shrink: 0;
  }
  .morph-match-pill {
    font-size: 10px;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 999px;
    color: var(--ink);
    background: rgba(var(--brand-rgb), 0.16);
    border: 0.65px solid rgba(var(--brand-rgb), 0.4);
    white-space: nowrap;
  }

  /* Portaled Dropdown Popovers */
  .pop-portal-root {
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
  .pop-panel {
    position: fixed;
    z-index: 9502;
    pointer-events: auto;
    padding: 10px;
    border-radius: 13px;
    min-width: 185px;
    max-height: calc(100vh - 148px);
    overflow-y: auto;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.44);
    border: 0.8px solid rgba(var(--accent-rgb), 0.34);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .pop-themes-wide {
    width: min(376px, calc(100vw - 24px));
  }
  .theme-card-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 7px;
  }
  .theme-card {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 4px;
    padding: 4px;
    border-radius: 9px;
    border: 1.5px solid rgba(var(--accent-rgb), 0.2);
    background: rgba(var(--bg-rgb), 0.24);
    cursor: pointer;
    text-align: left;
  }
  .theme-card:hover {
    border-color: var(--accent);
  }
  .theme-card.selected {
    border-color: var(--brand);
    box-shadow: 0 0 0 2px rgba(var(--brand-rgb), 0.32);
  }
  .tc-preview {
    position: relative;
    height: 44px;
    border-radius: 6px;
    border: 1px solid;
    padding: 6px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 4px;
    overflow: hidden;
  }
  .tc-bar {
    width: 62%;
    height: 4px;
    border-radius: 2px;
  }
  .tc-sub {
    width: 44%;
    height: 3px;
    border-radius: 2px;
    opacity: 0.72;
  }
  .tc-acc {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 4px;
  }
  .tc-label {
    font-size: 10.5px;
    font-weight: 500;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pop-sub-div {
    margin-top: 4px;
    padding-top: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .juno-follow-btn {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 6px 9px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    text-align: left;
  }
  .juno-follow-btn.selected {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.24);
    font-weight: 600;
  }
  .juno-theme-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 5px;
  }
  .juno-theme-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
    text-align: left;
  }
  .juno-theme-item:hover {
    border-color: var(--accent);
  }
  .juno-theme-item.selected {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.24);
    font-weight: 600;
  }
  .jt-orb {
    width: 13px;
    height: 13px;
    border-radius: 50%;
    flex-shrink: 0;
    border: 1px solid rgba(255, 255, 255, 0.35);
  }
  .jt-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pop-title {
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
  }
  .pop-col {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .pop-grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
  }
  .pop-grid-3 {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 4px;
  }
  .pop-grid-shapes {
    display: grid;
    grid-template-columns: repeat(5, 50px);
    gap: 5px;
  }
  .pop-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    white-space: nowrap;
  }
  .pop-item:hover,
  .shape-cell:hover {
    background: rgba(var(--accent-rgb), 0.18);
  }
  .active-pill {
    background: var(--brand) !important;
    color: var(--brand-ink) !important;
    font-weight: 600;
  }
  .pop-ic {
    font-size: 13px;
    width: 16px;
    text-align: center;
  }
  .shape-cell {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    padding: 6px 2px;
    border-radius: 8px;
    color: var(--ink);
  }
  .sh-ic {
    font-size: 15px;
    line-height: 1;
  }
  .shape-cell small {
    font-size: 9px;
    color: var(--muted);
  }
</style>

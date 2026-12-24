<script module lang="ts">
  export type SlidesRibbonTab = 'file' | 'home' | 'insert' | 'design' | 'transitions' | 'animations' | 'slideshow';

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

  export type ExtendedSlideTransition = 'none' | 'fade' | 'slide' | 'zoom' | 'morph';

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
  import TemplateGalleryStrip, { type SlidesGalleryTemplate } from '../shared/TemplateGalleryStrip.svelte';
  import { portal } from '../../lib/portal';
  import { THEMES as JUNO_THEMES, THEME_ORDER as JUNO_THEME_ORDER, type ThemeKey } from '../../lib/themes';
  import { ANIM_PRESETS, type ElementAnimConfig, type ExtendedAnimPreset, type MotionPathKind } from './slideMeta';
  import type {
    ChartKind,
    ConnectorStyle,
    DeckThemePreset,
    DeckThemeSpec,
    DialectCode,
    ShapeKind,
    ShapeMergeOp,
    SlideData,
    SlideElement
  } from '../../lib/bridge';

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
    onApplyLayout: (preset: SlideLayoutPresetId) => void;
    onUndo: () => void;
    onRedo: () => void;
    onCopyEl: () => void;
    onPasteEl: () => void;
    onDuplicateEl: () => void;
    onFormatPainter: () => void;
    onFlipH: () => void;
    onFlipV: () => void;
    onUpdateEl: (patch: Partial<SlideElement>) => void;
    onUpdateAnim: (patch: Partial<ElementAnimConfig>) => void;
    onUpdateMotionPath?: (kind: MotionPathKind) => void;
    onPreviewAnims: () => void;
    onMergeShapes?: (op: ShapeMergeOp) => void;
    onArrange: (action: ArrangeAction) => void;
    onToggleSnap: () => void;
    onToggleGuides: () => void;
    onToggleRulers: () => void;
    onToggleNotes: () => void;
    onOpenCrop: () => void;
    onDeleteEl: () => void;
    onInsertTextBox: () => void;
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
    onApplyLayout,
    onUndo,
    onRedo,
    onCopyEl,
    onPasteEl,
    onDuplicateEl,
    onFormatPainter,
    onFlipH,
    onFlipV,
    onUpdateEl,
    onUpdateAnim,
    onUpdateMotionPath,
    onPreviewAnims,
    onMergeShapes,
    onArrange,
    onToggleSnap,
    onToggleGuides,
    onToggleRulers,
    onToggleNotes,
    onOpenCrop,
    onDeleteEl,
    onInsertTextBox,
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

<div class="ribbon-shell hairline-b">
  <div class="ribbon-tabs" role="tablist" aria-label="Slides Ribbon Tabs">
    {#each (['file', 'home', 'insert', 'design', 'transitions', 'animations', 'slideshow'] as const) as tabId}
      <button
        type="button"
        role="tab"
        aria-selected={ribbonTab === tabId}
        class="rib-tab"
        class:active={ribbonTab === tabId}
        onclick={() => {
          openMenu = null;
          onTabChange(tabId);
        }}
      >
        {tabId === 'slideshow' ? 'Slide Show' : tabId[0].toUpperCase() + tabId.slice(1)}
      </button>
    {/each}
  </div>

  <div class="ribbon-strip">
    {#if ribbonTab === 'file'}
      <div class="rib-group">
        <button type="button" class="rb inner-fill" onclick={onNewBlankDeck} title="New blank presentation" aria-label="New blank deck">New Blank</button>
        <button type="button" class="rb inner-fill" onclick={onImportPptx} title="Import PowerPoint .pptx" aria-label="Import .pptx">Import .pptx</button>
        <button type="button" class="rb inner-fill" onclick={onExportPptx} title="Export native PowerPoint .pptx" aria-label="Export .pptx">Export .pptx</button>
        <button type="button" class="rb inner-fill" onclick={onPrintPdf} title="Export 1-slide-per-page landscape PDF" aria-label="Export to PDF">📄 Export PDF</button>
        {#if onOpenHandoutPrint}
          <button type="button" class="rb inner-fill" onclick={onOpenHandoutPrint} title="Handout &amp; Notes Print Layouts (1+Notes, 2, 3 Ruled, 4, 6 per page)" aria-label="Handout print layouts">🖨 Handouts</button>
        {/if}
      </div>
      {#if onExportHandoutToWord}
        <span class="rib-div"></span>
        <div class="rib-group">
          <button
            type="button"
            class="rb inner-fill"
            onclick={onExportHandoutToWord}
            title="Create a formatted Juno Word handout with slide headings, content, and speaker notes"
          >
            📝 Export Handout to Word →
          </button>
        </div>
      {/if}

    {:else if ribbonTab === 'home'}
      <!-- Slide ops + Layout Switcher -->
      <div class="rib-group">
        <button type="button" class="rb inner-fill" onclick={onToggleAddSlideMenu} title="Add new slide" aria-label="Add new slide">+ Slide ▾</button>
        <button type="button" class="rb ic inner-fill" onclick={onDuplicateSlide} title="Duplicate current slide" aria-label="Duplicate slide">❐</button>
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'layout'}
          onclick={(e) => toggleMenu('layout', e, 220)}
          title="Change slide layout (Title, Content, Two-Column, Comparison, Section, Blank)"
          aria-label="Slide layout switcher"
        >
          Layout ▾
        </button>
      </div>
      <span class="rib-div"></span>

      <!-- History & Clipboard -->
      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" disabled={!canUndo} onclick={onUndo} title="Undo (Ctrl+Z)" aria-label="Undo">↶</button>
        <button type="button" class="rb ic inner-fill" disabled={!canRedo} onclick={onRedo} title="Redo (Ctrl+Y)" aria-label="Redo">↷</button>
        <button type="button" class="rb ic inner-fill" disabled={selectedCount === 0} onclick={onCopyEl} title="Copy object (Ctrl+C)" aria-label="Copy object">⧉</button>
        <button type="button" class="rb ic inner-fill" disabled={!hasClipboard} onclick={onPasteEl} title="Paste object (Ctrl+V)" aria-label="Paste object">📋</button>
        <button type="button" class="rb ic inner-fill" disabled={selectedCount === 0} onclick={onDuplicateEl} title="Duplicate object (Ctrl+D)" aria-label="Duplicate object">⊕</button>
        <button
          type="button"
          class="rb ic inner-fill"
          class:active-pill={formatPainterActive}
          disabled={!selectedEl && !formatPainterActive}
          onclick={onFormatPainter}
          title={formatPainterActive ? 'Format Painter active — click target element (or click again to cancel)' : 'Format Painter — copy style from selected element'}
          aria-label="Format Painter"
        >🖌</button>
      </div>
      <span class="rib-div"></span>

      <!-- Text Typography (contextual) -->
      {#if selectedEl && selectedEl.kind === 'text'}
        <div class="rib-group">
          <FontFamilyPicker
            compact={true}
            value={selectedEl.font_family || 'Segoe UI'}
            title="System font family"
            onChange={(fam) => onUpdateEl({ font_family: fam })}
          />
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.bold} onclick={() => onUpdateEl({ bold: !selectedEl.bold })} title="Bold" aria-label="Bold"><strong>B</strong></button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.italic} onclick={() => onUpdateEl({ italic: !selectedEl.italic })} title="Italic" aria-label="Italic"><em>I</em></button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.underline} onclick={() => onUpdateEl({ underline: !selectedEl.underline })} title="Underline" aria-label="Underline"><u>U</u></button>
          <ColorPalettePicker
            value={selectedEl.color || activeTheme.ink}
            variant="text"
            title="Text color palettes"
            onChange={(hex) => onUpdateEl({ color: hex })}
          />
          {#if hasEyeDropper}
            <button
              type="button"
              class="rb ic inner-fill"
              onclick={() => onEyedropper('text')}
              title="Sample text color with Eyedropper"
              aria-label="Eyedropper text color"
            >💧</button>
          {/if}
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.bullets} onclick={() => onUpdateEl({ bullets: !selectedEl.bullets })} title="Toggle bullet list" aria-label="Bullets">•≡</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={(selectedEl.align || 'left') === 'left'} onclick={() => onUpdateEl({ align: 'left' })} title="Align Left" aria-label="Align Left">≡</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.align === 'center'} onclick={() => onUpdateEl({ align: 'center' })} title="Align Center" aria-label="Align Center">≣</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.align === 'right'} onclick={() => onUpdateEl({ align: 'right' })} title="Align Right" aria-label="Align Right">⫤</button>
          <button
            type="button"
            class="rb ic inner-fill"
            class:active-pill={Boolean(selectedEl.auto_fit)}
            onclick={() => onUpdateEl({ auto_fit: !selectedEl.auto_fit })}
            title={selectedEl.auto_fit ? 'Auto-Fit Text ON (shrinks text to fit box)' : 'Auto-Fit Text OFF'}
            aria-label="Toggle Auto-Fit Text"
          >↕A</button>
        </div>
        <span class="rib-div"></span>
      {/if}

      <!-- Align, Layering & Snap Grid -->
      <div class="rib-group">
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'align'}
          disabled={selectedCount === 0}
          onclick={(e) => toggleMenu('align', e, 236)}
          title="Align & Distribute objects"
          aria-label="Align and Distribute"
        >
          ⊞ Align ▾
        </button>
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'layer'}
          disabled={!selectedEl}
          onclick={(e) => toggleMenu('layer', e, 196)}
          title="Layer order (Front, Forward, Backward, Back)"
          aria-label="Layering"
        >
          ◰ Layer ▾
        </button>
        {#if onMergeShapes && selectedShapeCount >= 2}
          <button
            type="button"
            class="rb inner-fill"
            class:active-pill={openMenu === 'merge'}
            onclick={(e) => toggleMenu('merge', e, 210)}
            title="Merge {selectedShapeCount} selected shapes (Combine, Union, Subtract, Intersect)"
            aria-label="Merge Shapes"
          >
            ◩ Merge ({selectedShapeCount}) ▾
          </button>
        {/if}
        <button
          type="button"
          class="rb ic inner-fill"
          class:active-pill={snapToGrid}
          onclick={onToggleSnap}
          title={snapToGrid ? 'Snap-to-grid ON (click to disable)' : 'Snap-to-grid OFF (click to enable)'}
          aria-label="Toggle snap to grid"
        >#</button>
        <button
          type="button"
          class="rb ic inner-fill"
          class:active-pill={showGuides}
          onclick={onToggleGuides}
          title={showGuides ? 'Center guides ON' : 'Center guides OFF'}
          aria-label="Toggle smart center guides"
        >⌖</button>
        <button
          type="button"
          class="rb ic inner-fill"
          class:active-pill={showRulers}
          onclick={onToggleRulers}
          title={showRulers ? 'Hide Horizontal & Vertical Rulers' : 'Show Horizontal & Vertical Rulers'}
          aria-label="Toggle canvas rulers"
        >📏</button>
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={notesExpanded}
          onclick={onToggleNotes}
          title="Toggle Speaker Notes drawer"
          aria-label="Toggle Speaker Notes"
        >📝 Notes</button>
        {#if onOpenFindReplace}
          <button
            type="button"
            class="rb ic inner-fill"
            onclick={onOpenFindReplace}
            title="Deck-Wide Find & Replace (Ctrl+H)"
            aria-label="Find and Replace across deck"
          >⌕</button>
        {/if}
        {#if onDictate}
          <button
            type="button"
            class="rb ic inner-fill"
            onclick={onDictate}
            title="Dictate into active slide text or notes (offline faster-whisper)"
            aria-label="Dictate"
          >🎙</button>
        {/if}
        {#if onReadAloud}
          <button
            type="button"
            class="rb ic inner-fill"
            onclick={onReadAloud}
            title="Read current slide &amp; speaker notes aloud offline"
            aria-label="Read slide aloud"
          >🔊</button>
        {/if}
        {#if selectedEl?.kind === 'image'}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onOpenCrop}
            title="Non-destructive Image Crop"
            aria-label="Crop image"
          >✂ Crop</button>
        {/if}
        {#if selectedEl}
          <button
            type="button"
            class="rb ic inner-fill"
            class:active-pill={Boolean(selectedEl.flip_h)}
            onclick={onFlipH}
            title="Flip Horizontal"
            aria-label="Flip Horizontal"
          >⇄</button>
          <button
            type="button"
            class="rb ic inner-fill"
            class:active-pill={Boolean(selectedEl.flip_v)}
            onclick={onFlipV}
            title="Flip Vertical"
            aria-label="Flip Vertical"
          >⇅</button>
          <button
            type="button"
            class="rb ic inner-fill"
            class:active-pill={selectedEl.locked}
            onclick={() => onUpdateEl({ locked: !selectedEl.locked })}
            title={selectedEl.locked ? 'Unlock object' : 'Lock object'}
            aria-label={selectedEl.locked ? 'Unlock object' : 'Lock object'}
          >{selectedEl.locked ? '🔓' : '🔒'}</button>
          <button
            type="button"
            class="rb ic inner-fill danger-btn"
            onclick={onDeleteEl}
            title="Delete selected (Del)"
            aria-label="Delete selected object"
          >🗑</button>
        {/if}
      </div>

    {:else if ribbonTab === 'insert'}
      <!-- Clean, Icon-First Grouped Insert: Text | Shapes ▾ | SmartArt ▾ | Media | Data -->
      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" onclick={onInsertTextBox} title="Insert Text Box" aria-label="Insert Text Box"><strong>T</strong></button>
      </div>
      <span class="rib-div"></span>

      <div class="rib-group">
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'shapes' || connectorTool !== null}
          onclick={(e) => toggleMenu('shapes', e, 280)}
          title="Insert Shape or Smart Connector (Straight / Elbow / Curved)"
          aria-label="Shapes and Connectors gallery"
        >
          {connectorTool ? `↗ Connector (${connectorTool})` : '▢ Shapes ▾'}
        </button>
        {#if connectorTool && onSelectConnectorTool}
          <button
            type="button"
            class="rb ic inner-fill danger-btn"
            onclick={() => onSelectConnectorTool(null)}
            title="Exit Connector drawing mode (Esc)"
          >×</button>
        {/if}
      </div>
      <span class="rib-div"></span>

      <div class="rib-group">
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'smartart'}
          onclick={(e) => toggleMenu('smartart', e, 210)}
          title="Insert SmartArt diagram"
          aria-label="SmartArt gallery"
        >
          ❖ SmartArt ▾
        </button>
      </div>
      <span class="rib-div"></span>

      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" onclick={onUploadImage} title="Upload Image" aria-label="Upload Image">🖼</button>
        <button type="button" class="rb ic inner-fill" onclick={onOpenGallery} title="Insert from Juno Gallery" aria-label="Insert from Juno Gallery">🎨</button>
        <button type="button" class="rb inner-fill" onclick={onOpenMediaEmbed} title="Embed Local Video or Audio (media/)" aria-label="Embed Video or Audio">🎬 Media</button>
        <button type="button" class="rb inner-fill" onclick={onOpenWebEmbed} title="Embed Live Interactive Website (http/https)" aria-label="Insert Live Web Embed">🌐 Live Web</button>
      </div>
      <span class="rib-div"></span>

      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" onclick={onInsertTable} title="Insert Table" aria-label="Insert Table">▦</button>
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={openMenu === 'charts'}
          onclick={(e) => toggleMenu('charts', e, 190)}
          title="Insert Chart (Bar, Line, Pie, Donut)"
          aria-label="Insert Chart"
        >
          📊 Chart ▾
        </button>
        <button type="button" class="rb inner-fill" onclick={onOpenEquation} title="Insert Equation Block" aria-label="Insert Equation Block">∑ Equation</button>
        {#if onInsertCodeBlock}
          <button type="button" class="rb inner-fill" onclick={onInsertCodeBlock} title="Insert Styled Monospace Code Block" aria-label="Insert Code Block">&lt;/&gt; Code</button>
        {/if}
        {#if onOpenIconPicker}
          <button type="button" class="rb inner-fill" onclick={onOpenIconPicker} title="Insert Offline SVG Icon" aria-label="Insert Offline SVG Icon">✦ Icon</button>
        {/if}
        {#if onOpenQuickInsert}
          <button type="button" class="rb inner-fill" onclick={onOpenQuickInsert} title="Quick Insert Palette (press /)" aria-label="Quick Insert">/ Insert</button>
        {/if}
        {#if onOpenHeaderFooter}
          <button type="button" class="rb inner-fill" onclick={onOpenHeaderFooter} title="Insert Dynamic Slide Header, Footer, Date &amp; Slide Number" aria-label="Header and Footer">Header &amp; Footer</button>
        {/if}
        {#if onInsertSummaryZoom}
          <button type="button" class="rb inner-fill" onclick={onInsertSummaryZoom} title="Insert Section Summary Zoom overview slide with clickable section cards" aria-label="Insert Summary Zoom">⊞ + Summary Zoom</button>
        {/if}
      </div>

    {:else if ribbonTab === 'design'}
      <div class="rib-group">
        <button
          type="button"
          class="rb theme-gallery-trigger inner-fill"
          class:active-pill={openMenu === 'themes'}
          onclick={(e) => toggleMenu('themes', e, 368)}
          title="Browse Presentation Themes &amp; Juno Themes subsection"
          aria-label="Design theme gallery"
        >
          <span class="chip-dot" style="background:{activeTheme.bg}; border-color:{activeTheme.accent};"></span>
          <span class="tg-name">{activeTheme.name}</span>
          <span class="tg-caret">▾</span>
        </button>

        <!-- Quick Swatch Strip (fits cleanly without horizontal clipping) -->
        <div class="quick-theme-dots" role="group" aria-label="Quick presentation theme swatches">
          {#each presentationThemeKeys as tk}
            {@const spec = themes[tk]}
            <button
              type="button"
              class="q-dot"
              class:active={themePreset === tk}
              style="background: linear-gradient(135deg, {spec.bg} 55%, {spec.accent} 55%);"
              title="Apply {spec.name}"
              aria-label="Apply {spec.name} theme"
              onclick={() => onSelectTheme(tk)}
            ></button>
          {/each}
        </div>
      </div>
      {#if activeSlide}
        <span class="rib-div"></span>
        <div class="rib-group">
          <select
            class="rib-sel inner-fill"
            aria-label="Slide aspect ratio"
            title="Slide Aspect Ratio (16:9 Widescreen or 4:3 Standard)"
            value={aspectRatio}
            onchange={(e) => onAspectRatioChange((e.currentTarget as HTMLSelectElement).value as '16:9' | '4:3')}
          >
            <option value="16:9">16:9</option>
            <option value="4:3">4:3</option>
          </select>
          <ColorPalettePicker
            value={activeSlide.background?.color || activeTheme.bg}
            variant="swatch"
            label="Slide BG"
            title="Slide background color palettes"
            allowClear={true}
            onChange={(hex) =>
              onUpdateSlide({
                background: { color: hex, gradient: '', image_filename: '' }
              })}
            onClear={() =>
              onUpdateSlide({
                background: { color: '', gradient: '', image_filename: '' }
              })}
          />
          {#if hasEyeDropper}
            <button
              type="button"
              class="rb ic inner-fill"
              onclick={() => onEyedropper('slide_bg')}
              title="Sample slide background color with Eyedropper"
              aria-label="Eyedropper slide background"
            >💧</button>
          {/if}
          <select
            class="rib-sel inner-fill"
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
          <button type="button" class="rb inner-fill" onclick={onApplyDesignToAll} title="Apply background to all slides">Apply All</button>
          {#if onOpenHeaderFooter}
            <button type="button" class="rb inner-fill" onclick={onOpenHeaderFooter} title="Dynamic Header, Footer, Date &amp; Slide Numbers">Header &amp; Footer</button>
          {/if}
          {#if onToggleSlideMaster}
            <button
              type="button"
              class="rb inner-fill"
              class:active-pill={slideMasterMode}
              onclick={onToggleSlideMaster}
              title="Toggle Live Slide Master view (logo, accent bar, default typography)"
            >
              Slide Master
            </button>
          {/if}
          {#if onResetSlide}
            <button
              type="button"
              class="rb inner-fill"
              onclick={onResetSlide}
              title="Reset Slide: restore master fonts, colors, and header/footer"
            >
              ↺ Reset Slide
            </button>
          {/if}
        </div>
      {/if}

    {:else if ribbonTab === 'transitions'}
      {#if activeSlide}
        <div class="rib-group">
          {#each (['none', 'fade', 'slide', 'zoom', 'morph'] as ExtendedSlideTransition[]) as tr}
            <button
              type="button"
              class="rb inner-fill"
              class:active-pill={(activeSlide.transition || 'fade') === tr}
              onclick={() => {
                const patch: Omit<Partial<SlideData>, 'transition'> & { transition?: ExtendedSlideTransition; transition_easing?: TransitionEasing } = { transition: tr };
                if (tr === 'morph' && (activeSlide.transition_ms ?? 420) < 600) {
                  patch.transition_ms = 800;
                }
                onUpdateSlide(patch);
                if (tr === 'morph' && activeSlideIdx > 0) {
                  queueMicrotask(() => onPreviewTransition());
                }
              }}
              title={tr === 'morph' ? 'PowerPoint-style Morph: smoothly interpolates matched elements across consecutive slides' : `${tr} transition`}
            >
              {tr === 'morph' ? '✦ Morph' : tr[0].toUpperCase() + tr.slice(1)}
            </button>
          {/each}
          <span class="rib-lbl">{((activeSlide.transition_ms ?? 420) / 1000).toFixed(2)}s</span>
          <input
            type="range"
            min="400"
            max="2000"
            step="50"
            aria-label="Transition duration"
            value={Math.max(400, activeSlide.transition_ms ?? 420)}
            oninput={(e) =>
              onUpdateSlide({ transition_ms: Number((e.currentTarget as HTMLInputElement).value) }, false)}
          />
          <select
            class="rib-sel inner-fill"
            aria-label="Transition easing"
            value={activeSlide.transition_easing || 'cubic-bezier(0.22, 1, 0.36, 1)'}
            onchange={(e) =>
              onUpdateSlide({ transition_easing: (e.currentTarget as HTMLSelectElement).value as TransitionEasing })}
          >
            <option value="cubic-bezier(0.22, 1, 0.36, 1)">Smooth (Morph)</option>
            <option value="ease-in-out">Ease In-Out</option>
            <option value="ease-out">Ease Out</option>
            <option value="linear">Linear</option>
          </select>
          <button type="button" class="rb inner-fill" onclick={onPreviewTransition} title="Preview transition from previous slide">▶ Preview</button>
          {#if onDuplicateAsMorph}
            <button type="button" class="rb inner-fill" onclick={onDuplicateAsMorph} title="Duplicate current slide and set the new slide to Morph (PowerPoint workflow)">✦ + Morph Slide</button>
          {/if}
          <button type="button" class="rb inner-fill" onclick={onApplyTransitionToAll} title="Apply transition to all slides">Apply All</button>
          {#if (activeSlide.transition || 'fade') === 'morph'}
            <span
              class="morph-match-pill inner-fill"
              title="Elements matched from previous slide for Morph transition"
            >
              Morph: {morphMatchedCount} matched
            </span>
          {/if}
        </div>
      {/if}

    {:else if ribbonTab === 'animations'}
      <div class="rib-group">
        {#each ANIM_PRESETS as p (p.id)}
          <button
            type="button"
            class="rb inner-fill anim-pill cat-{p.category}"
            class:active-pill={Boolean(selectedEl && (selectedAnim?.preset ?? 'none') === p.id)}
            disabled={!selectedEl}
            title="{p.label} ({p.category})"
            onclick={() => {
              const nextOrder = p.id === 'none' ? 0 : Math.max(1, selectedAnim?.order || 1);
              onUpdateAnim({ preset: p.id as ExtendedAnimPreset, order: nextOrder });
            }}
          >
            {p.icon} {p.label}
          </button>
        {/each}
      </div>
      <span class="rib-div"></span>
      <div class="rib-group">
        <input
          type="number"
          min="0"
          max="20"
          class="rib-num inner-fill"
          aria-label="Click order step"
          title="Click order step (1–20)"
          disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
          value={selectedAnim?.order ?? 0}
          onchange={(e) => onUpdateAnim({ order: Math.max(0, Math.min(20, Number((e.currentTarget as HTMLInputElement).value) || 0)) })}
        />
        <label class="rib-num-lbl" title="Timing delay before animation starts (ms)">
          <input
            type="number"
            min="0"
            max="5000"
            step="100"
            class="rib-num inner-fill"
            aria-label="Animation delay in milliseconds"
            disabled={!selectedEl || (selectedAnim?.preset ?? 'none') === 'none'}
            value={selectedAnim?.delayMs ?? 0}
            onchange={(e) => onUpdateAnim({ delayMs: Math.max(0, Math.min(5000, Number((e.currentTarget as HTMLInputElement).value) || 0)) })}
          />
          <span>ms</span>
        </label>
        <button
          type="button"
          class="rb inner-fill"
          onclick={onPreviewAnims}
          title="Preview element animations on active slide"
        >
          ▶ Preview
        </button>
        {#if onToggleAnimationPane}
          <button
            type="button"
            class="rb inner-fill"
            class:active-pill={animationPaneOpen}
            onclick={onToggleAnimationPane}
            title="Toggle Visual Animation Timeline Pane (drag to reorder, triggers, delay/duration bars, Play All)"
          >
            ⏱ Animation Pane
          </button>
        {/if}
      </div>
      {#if onUpdateMotionPath}
        <span class="rib-div"></span>
        <div class="rib-group">
          <span class="rib-lbl">Path</span>
          {#each ([
            { id: 'none', label: 'Off' },
            { id: 'line', label: '↗ Line' },
            { id: 'arc', label: '⌒ Arc' },
            { id: 'loop', label: '⟳ Loop' }
          ] as const) as mp (mp.id)}
            <button
              type="button"
              class="rb inner-fill"
              class:active-pill={Boolean(selectedEl && (selectedAnim?.motionPath?.kind ?? 'none') === mp.id)}
              disabled={!selectedEl}
              title="Motion Path: {mp.label}"
              onclick={() => onUpdateMotionPath(mp.id)}
            >
              {mp.label}
            </button>
          {/each}
        </div>
      {/if}

    {:else}
      <div class="rib-group">
        <button type="button" class="orange-pop-cta rail-cta" onclick={onPlayFromStart} title="Start presentation from Slide 1">▶ From Start</button>
        <button type="button" class="rb inner-fill" onclick={onPlayFromCurrent} title="Start presentation from Slide {activeSlideIdx + 1}">▶ Slide {activeSlideIdx + 1}</button>
        <button type="button" class="rb inner-fill" onclick={onStartPresenterView} title="Open Presenter View (Current + Next Slide + Speaker Notes + Live Timer)">◧ Presenter</button>
        {#if onStartRehearsal}
          <button type="button" class="rb inner-fill" onclick={onStartRehearsal} title="Rehearse Timings — record per-slide seconds &amp; get a pacing report on exit">⏱ Rehearse Timings</button>
        {/if}
        {#if onOpenCustomShows}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onOpenCustomShows}
            title="Create and present named slide subsets (e.g., 5-Min Pitch)"
          >
            🎬 Custom Shows{customShowCount > 0 ? ` (${customShowCount})` : ''}
          </button>
        {/if}
        {#if onInsertSummaryZoom}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onInsertSummaryZoom}
            title="Create/update a Section Summary Zoom overview slide"
          >
            ⊞ + Summary Zoom
          </button>
        {/if}
        {#if onOpenAccessibility}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onOpenAccessibility}
            title="Check Accessibility (WCAG contrast, font size, image alt-text, overlapping boxes)"
          >
            ♿ Check Accessibility
          </button>
        {/if}
        {#if onOpenHandoutPrint}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onOpenHandoutPrint}
            title="Print Handout &amp; Notes Page layouts (1+Notes, 2, 3 Ruled, 4, 6 slides/page)"
          >
            🖨 Handouts
          </button>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-group">
        {#if onTargetTalkMinutes}
          <label class="rib-num-lbl" title="Optional target talk duration in minutes (0 = off)">
            <span>Target</span>
            <input
              type="number"
              min="0"
              max="240"
              step="1"
              class="rib-num inner-fill"
              aria-label="Target talk duration in minutes"
              value={targetTalkMinutes}
              onchange={(e) => onTargetTalkMinutes(Math.max(0, Math.min(240, Number((e.currentTarget as HTMLInputElement).value) || 0)))}
            />
            <span>min</span>
          </label>
        {/if}
        {#if onAutoAdvanceSec}
          <label class="rib-num-lbl" title="Auto-advance this slide after N seconds (0 = manual)">
            <span>Auto</span>
            <input
              type="number"
              min="0"
              max="600"
              step="1"
              class="rib-num inner-fill"
              aria-label="Per-slide auto-advance seconds"
              value={autoAdvanceSec}
              onchange={(e) => onAutoAdvanceSec(Math.max(0, Math.min(600, Number((e.currentTarget as HTMLInputElement).value) || 0)))}
            />
            <span>s</span>
          </label>
        {/if}
        {#if onToggleUseRehearsedTimings}
          <label class="rib-chk" title="Auto-advance slides using your saved Rehearse Timings">
            <input
              type="checkbox"
              checked={useRehearsedTimings}
              onchange={(e) => onToggleUseRehearsedTimings((e.currentTarget as HTMLInputElement).checked)}
            />
            <span>Use Timings</span>
          </label>
        {/if}
        {#if onToggleLoopContinuously}
          <label class="rib-chk" title="Loop continuously back to Slide 1 after the final slide (Kiosk mode)">
            <input
              type="checkbox"
              checked={loopContinuously}
              onchange={(e) => onToggleLoopContinuously((e.currentTarget as HTMLInputElement).checked)}
            />
            <span>Loop</span>
          </label>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-group">
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={notesExpanded}
          onclick={onToggleNotes}
          title="Toggle Speaker Notes drawer"
        >📝 Notes</button>
        <button
          type="button"
          class="rb inner-fill"
          class:active-pill={showRulers}
          onclick={onToggleRulers}
          title="Toggle Horizontal & Vertical Rulers"
        >📏 Rulers</button>
        {#if onReadAloud}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onReadAloud}
            title="Read current slide &amp; speaker notes aloud offline"
          >🔊 Read Slide</button>
        {/if}
        {#if onDictate}
          <button
            type="button"
            class="rb inner-fill"
            onclick={onDictate}
            title="Dictate offline into slide or speaker notes"
          >🎙 Dictate</button>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" onclick={onImportPptx} title="Import .pptx" aria-label="Import .pptx">📥</button>
        <button type="button" class="rb ic inner-fill" onclick={onExportPptx} title="Export .pptx" aria-label="Export .pptx">📤</button>
        <button type="button" class="rb inner-fill" onclick={onPrintPdf} title="Export 1-slide-per-page landscape PDF" aria-label="Export to PDF">📄 Export PDF</button>
        <select
          class="rib-sel inner-fill"
          aria-label="Deck dialect"
          value={dialect}
          onchange={(e) => onChangeDialect((e.currentTarget as HTMLSelectElement).value as DialectCode)}
        >
          <option value="en-US">en-US</option>
          <option value="en-GB">en-GB</option>
        </select>
      </div>
    {/if}
  </div>

  {#if ribbonTab === 'file'}
    <TemplateGalleryStrip
      mode="slides"
      bind:expanded={fileNewExpanded}
      onSelectSlides={onSelectTemplate}
    />
  {/if}
</div>

<!-- Popover Dropdowns (portaled to document.body so canvas/backdrop-filter never traps or clips them) -->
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
      <!-- Subsection 1: Presentation Themes -->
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

      <!-- Subsection 2: Existing Juno Themes -->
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
              title="Apply Juno '{jt.name}' palette to this presentation"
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
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('left'); openMenu = null; }} title="Align Left">⇤ Left</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('center'); openMenu = null; }} title="Align Center">↔ Center</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('right'); openMenu = null; }} title="Align Right">⇥ Right</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('top'); openMenu = null; }} title="Align Top">⇡ Top</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('middle'); openMenu = null; }} title="Align Middle">↕ Middle</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('bottom'); openMenu = null; }} title="Align Bottom">⇣ Bottom</button>
      </div>
      <div class="pop-title" style="margin-top:6px;">Distribute</div>
      <div class="pop-grid-2">
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('dist_h'); openMenu = null; }} title="Distribute Horizontally">⇿ Horiz</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('dist_v'); openMenu = null; }} title="Distribute Vertically">⇳ Vert</button>
      </div>

    {:else if openMenu === 'layer'}
      <div class="pop-title">Object Layer Order</div>
      <div class="pop-col">
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('front'); openMenu = null; }}>⇈ Bring to Front</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('forward'); openMenu = null; }}>↑ Bring Forward</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('backward'); openMenu = null; }}>↓ Send Backward</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onArrange('back'); openMenu = null; }}>⇊ Send to Back</button>
      </div>

    {:else if openMenu === 'merge'}
      <div class="pop-title">Merge Shapes ({selectedShapeCount})</div>
      <div class="pop-col">
        <button type="button" class="pop-item inner-fill" onclick={() => { onMergeShapes?.('combine'); openMenu = null; }} title="Combine into one vector shape (overlap becomes hollow)">◩ Combine (SVG)</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onMergeShapes?.('union'); openMenu = null; }} title="Union all selected shapes into a single silhouette">⊞ Union</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onMergeShapes?.('subtract'); openMenu = null; }} title="Subtract later shapes from the first selected shape">⊟ Subtract</button>
        <button type="button" class="pop-item inner-fill" onclick={() => { onMergeShapes?.('intersect'); openMenu = null; }} title="Keep only the intersecting area of the first two shapes">⊠ Intersect</button>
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
          <div class="pop-title">Smart Connectors (Snap to Shape Ports)</div>
          <div class="pop-grid-3">
            <button
              type="button"
              class="pop-item inner-fill"
              class:active-pill={connectorTool === 'straight'}
              onclick={() => {
                onSelectConnectorTool('straight');
                openMenu = null;
              }}
              title="Straight arrow connector — snaps to Top/Right/Bottom/Left ports"
            >↗ Straight</button>
            <button
              type="button"
              class="pop-item inner-fill"
              class:active-pill={connectorTool === 'elbow'}
              onclick={() => {
                onSelectConnectorTool('elbow');
                openMenu = null;
              }}
              title="Orthogonal elbow arrow connector — snaps to shape ports"
            >↱ Elbow</button>
            <button
              type="button"
              class="pop-item inner-fill"
              class:active-pill={connectorTool === 'curved'}
              onclick={() => {
                onSelectConnectorTool('curved');
                openMenu = null;
              }}
              title="Smooth curved arrow connector — snaps to shape ports"
            >↝ Curved</button>
          </div>
        </div>
      {/if}

    {:else if openMenu === 'smartart'}
      <div class="pop-title">SmartArt Diagrams</div>
      <div class="pop-col">
        {#each SMARTART_GALLERY as sa (sa.id)}
          <button
            type="button"
            class="pop-item inner-fill"
            onclick={() => {
              onInsertSmartArt(sa.id);
              openMenu = null;
            }}
          >
            <span class="pop-ic">{sa.icon}</span>
            <span>{sa.label}</span>
          </button>
        {/each}
      </div>

    {:else if openMenu === 'charts'}
      <div class="pop-title">Insert Chart</div>
      <div class="pop-col">
        {#each CHART_GALLERY as ch (ch.kind)}
          <button
            type="button"
            class="pop-item inner-fill"
            onclick={() => {
              onInsertChart(ch.kind);
              openMenu = null;
            }}
          >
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
  .ribbon-shell {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
  }
  .ribbon-tabs {
    display: flex;
    align-items: center;
    gap: 2px;
    padding: 2px 10px 0;
    overflow-x: auto;
  }
  .rib-tab {
    padding: 5px 11px;
    font-size: 12px;
    color: var(--muted);
    border-bottom: 2px solid transparent;
    white-space: nowrap;
  }
  .rib-tab.active {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--brand);
  }
  .ribbon-strip {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    row-gap: 5px;
    column-gap: 6px;
    padding: 5px 10px;
    overflow-x: auto;
    min-height: 40px;
  }
  .rib-group {
    display: flex;
    align-items: center;
    gap: 3px;
    flex-shrink: 0;
  }
  .rib-div {
    width: 1px;
    height: 20px;
    background: rgba(var(--accent-rgb), 0.22);
    flex-shrink: 0;
  }
  .rb {
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    white-space: nowrap;
  }
  .rb.ic {
    min-width: 26px;
    padding: 4px 5px;
    text-align: center;
  }
  .rb:disabled {
    opacity: 0.42;
    cursor: default;
  }
  .active-pill {
    background: var(--brand) !important;
    color: var(--brand-ink) !important;
    font-weight: 600;
  }
  .danger-btn {
    color: var(--danger-soft, #fca5a5);
  }
  .rib-sel {
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .rib-lbl {
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }
  .rib-num-lbl {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }
  .rib-num {
    width: 56px;
    padding: 3px 6px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .anim-pill.cat-entrance {
    border-left: 3px solid #10b981;
  }
  .anim-pill.cat-emphasis {
    border-left: 3px solid #f59e0b;
  }
  .anim-pill.cat-exit {
    border-left: 3px solid #f43f5e;
  }
  .rib-chk {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .theme-gallery-trigger {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    max-width: 196px;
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
    width: 16px;
    height: 16px;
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
  .rail-cta {
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 600;
    white-space: nowrap;
    flex-shrink: 0;
  }

  /* Dropdown Popovers (portaled to body above all slide canvases) */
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
    border: 1px solid rgba(var(--accent-rgb), 0.34);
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
  .morph-match-pill {
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb, 249, 115, 22), 0.35);
    white-space: nowrap;
  }
</style>

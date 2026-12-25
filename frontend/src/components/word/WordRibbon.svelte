<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import GlassRibbonGroup from '../shared/GlassRibbonGroup.svelte';
  import GlassRibbonShell, { type RibbonTabItem } from '../shared/GlassRibbonShell.svelte';
  import TemplateGalleryStrip, { type WordGalleryTemplate } from '../shared/TemplateGalleryStrip.svelte';
  import { sanitizeCssColor, sanitizeHfFontFamily } from '../../lib/sanitizeHtml';
  import type {
    DialectCode,
    DocCustomMargins,
    DocLineSpacing,
    DocMargins,
    DocOrientation,
    DocPageSize,
    DocPaperStyle,
    DocStyleKey,
    DocStyleSet
  } from '../../lib/bridge';

  export type WordRibbonTab =
    | 'file'
    | 'home'
    | 'insert'
    | 'design'
    | 'layout'
    | 'references'
    | 'review'
    | 'view';

  export type WordImageWrapMode =
    | 'inline'
    | 'square_left'
    | 'square_right'
    | 'tight'
    | 'through'
    | 'top_bottom'
    | 'behind'
    | 'in_front';
  export type WordImageFilter = 'none' | 'grayscale' | 'sepia' | 'washout';
  export type WordImageStyle = 'none' | 'rounded' | 'shadow' | 'glass' | 'border';
  export type WordImageCropShape = 'rect' | 'rounded' | 'circle' | 'diamond' | 'hexagon' | 'pill' | 'triangle';

  export interface SelectedWordImageState {
    wrap: WordImageWrapMode;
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
  }

  interface Props {
    ribbonTab: WordRibbonTab;
    fontFamily: string;
    fontSize: string;
    blockStyle: string;
    textColor: string;
    highlightColor: string;
    formatPainterActive: boolean;
    activeFormats?: {
      bold: boolean;
      italic: boolean;
      underline: boolean;
      strike: boolean;
      sub: boolean;
      sup: boolean;
      ul: boolean;
      ol: boolean;
    };
    inTable: boolean;
    selectedImageState?: SelectedWordImageState | null;
    forcePictureTabNonce?: number;
    pageSize: DocPageSize;
    margins: DocMargins;
    customMargins: DocCustomMargins;
    orientation: DocOrientation;
    paperStyle: DocPaperStyle;
    lineSpacing: DocLineSpacing;
    paraSpaceAfterPx: number;
    columns: 1 | 2 | 3;
    watermarkText: string;
    pageColor: string;
    tableStyle: 'minimal' | 'striped' | 'executive';
    headerText: string;
    footerText: string;
    showPageNumbers: boolean;
    showFormattingMarks: boolean;
    pageBorder: 'none' | 'box' | 'shadow' | 'hairline';
    showLineNumbers: boolean;
    readMode: boolean;
    outlineViewOpen?: boolean;
    autoHyphenation: boolean;
    keepWithNext?: boolean;
    keepLinesTogether?: boolean;
    widowOrphanControl?: boolean;
    tableRepeatHeader?: boolean;
    trackChangesOn: boolean;
    trackedChangeCount: number;
    markupView?: 'all' | 'simple' | 'none';
    hasSelectedTrackedChange?: boolean;
    dialect: DialectCode;
    showRuler: boolean;
    showGridlines?: boolean;
    docViewMode?: 'print' | 'web' | 'draft';
    immersiveReaderOpen?: boolean;
    splitViewOpen?: boolean;
    zoom?: number;
    citationStyle?: 'APA' | 'MLA' | 'Chicago' | 'IEEE';
    viewLayout: 'single' | 'side_by_side';
    focusMode: boolean;
    leftSidebarOpen: boolean;
    rightInspectorOpen: boolean;
    activeSectionNum?: number;
    totalSections?: number;
    styleSet?: DocStyleSet;
    onTabChange: (t: WordRibbonTab) => void;
    onNewDoc: () => void;
    onSelectGalleryTemplate: (tpl: WordGalleryTemplate) => void;
    onOpenTemplates: () => void;
    onImportFile: () => void;
    onExport: (fmt: 'docx' | 'md' | 'html' | 'pdf') => void;
    onSaveNow: () => void;
    onOpenVersions: () => void;
    onSendOutlineToSlides?: () => void;
    onOpenMailMerge?: () => void;
    onOpenCompare?: () => void;
    onExec: (cmd: string, val?: string) => void;
    onFontFamily: (f: string) => void;
    onFontSize: (s: string) => void;
    onApplyStylePreset: (preset: 'normal' | 'no_spacing' | 'h1' | 'h2' | 'h3' | 'title' | 'quote') => void;
    onStyleChipContextMenu?: (key: DocStyleKey, e: MouseEvent) => void;
    onTextColor: (c: string) => void;
    onHighlightColor: (c: string) => void;
    onFormatPainter: () => void;
    onOpenFindReplace: () => void;
    onOpenGoToPage: () => void;
    onOpenTablePicker: (e: MouseEvent) => void;
    onInsertQuickTable?: (preset: 'calendar' | 'comparison' | 'pricing' | 'matrix') => void;
    onTableStyle: (s: 'minimal' | 'striped' | 'executive') => void;
    onTableRowAdd: () => void;
    onTableColAdd: () => void;
    onTableRowDel: () => void;
    onTableMergeRight: () => void;
    onTableSplitCell: () => void;
    onTableCellFill: (hex: string) => void;
    onTableToggleRepeatHeader?: () => void;
    onTableSort?: (mode: 'az' | 'za' | 'num_asc' | 'num_desc') => void;
    onTableFormula?: (expr: '=SUM(ABOVE)' | '=AVG(ABOVE)' | '=COUNT(ABOVE)' | '=SUM(LEFT)') => void;
    onTableRecalc?: () => void;
    onTableDelete: () => void;
    onUploadImage: () => void;
    onOpenGallery: () => void;
    onOpenShapeBar: () => void;
    onOpenSmartArtBar?: () => void;
    onOpenChartBar: () => void;
    onInsertCanvasSnapshot?: () => void;
    onOpenEquationBar: () => void;
    onOpenCodeBar?: () => void;
    onOpenIconPicker?: () => void;
    onOpenQuickInsert?: () => void;
    onOpenQuickPartsBar?: () => void;
    onOpenWordArtBar?: () => void;
    onToggleDropCap: () => void;
    onDropCapMode?: (mode: 'dropped' | 'margin' | 'none') => void;
    onInsertSignatureLine?: () => void;
    onOpenBookmarkBar: () => void;
    onOpenCrossRefBar: () => void;
    onOpenCoverPageBar: () => void;
    onInsertBlankPage?: () => void;
    onOpenDateTimeBar: () => void;
    onInsertTextBox: () => void;
    onToggleFormattingMarks: () => void;
    onPageBorder: (b: 'none' | 'box' | 'shadow' | 'hairline') => void;
    onToggleLineNumbers: () => void;
    onToggleReadMode: () => void;
    onToggleOutlineView?: () => void;
    onToggleKeepWithNext?: () => void;
    onToggleKeepLines?: () => void;
    onToggleWidowControl?: () => void;
    onOpenLink: () => void;
    onInsertPageBreak: () => void;
    onInsertSectionBreak?: (breakType: 'next_page' | 'continuous') => void;
    onInsertChecklist: () => void;
    onInsertCallout: () => void;
    onInsertRule: () => void;
    onOpenSymbols: (e: MouseEvent) => void;
    onPaperStyle: (s: DocPaperStyle) => void;
    onPageColor: (hex: string) => void;
    onWatermark: (txt: string) => void;
    onPageSize: (s: DocPageSize) => void;
    onOrientation: (o: DocOrientation) => void;
    onMargins: (m: DocMargins) => void;
    onCustomMargins: (cm: DocCustomMargins) => void;
    onColumns: (c: 1 | 2 | 3) => void;
    onToggleHyphenation: () => void;
    onLineSpacing: (ls: DocLineSpacing) => void;
    onParaSpaceAfter: (px: number) => void;
    onHeaderText: (t: string) => void;
    onFooterText: (t: string) => void;
    onTogglePageNumbers: () => void;
    onEditHeader?: () => void;
    onEditFooter?: () => void;
    onInsertToc: () => void;
    onInsertTocTemplate?: (tpl: 'classic' | 'modern' | 'minimal') => void;
    onSetTocLevel?: (lvl: 'h1' | 'h2' | 'h3' | 'none') => void;
    onRefreshToc?: () => void;
    onInsertCaption?: () => void;
    onInsertListOfFigures?: () => void;
    onRefreshListOfFigures?: () => void;
    onOpenFootnote: () => void;
    onOpenEndnote: () => void;
    onNavigateFootnote?: (dir: 'prev' | 'next') => void;
    onShowNotes?: () => void;
    onOpenCitations: () => void;
    onOpenManageSources?: () => void;
    onCitationStyleChange?: (style: 'APA' | 'MLA' | 'Chicago' | 'IEEE') => void;
    onInsertBibliography?: () => void;
    onMarkIndexEntry?: () => void;
    onInsertIndex?: () => void;
    onUpdateIndex?: () => void;
    onMarkAuthority?: (cat: 'Cases' | 'Statutes' | 'Rules') => void;
    onInsertToa?: () => void;
    onUpdateToa?: () => void;
    onDialect: (d: DialectCode) => void;
    onRunProofread: () => void;
    onToggleTrackChanges: () => void;
    onMarkupViewChange?: (view: 'all' | 'simple' | 'none') => void;
    onAcceptOneChange?: () => void;
    onRejectOneChange?: () => void;
    onAcceptAllChanges: () => void;
    onRejectAllChanges: () => void;
    onOpenComment: () => void;
    onOpenDictionary: () => void;
    onOpenTranslate: () => void;
    onDictate?: () => void;
    onReadAloud?: () => void;
    onAskAi: () => void;
    onToggleRuler: () => void;
    onToggleGridlines?: () => void;
    onDocViewMode?: (mode: 'print' | 'web' | 'draft') => void;
    onToggleImmersiveReader?: () => void;
    onZoomPreset?: (preset: '100' | 'one_page' | 'multi_page' | 'page_width') => void;
    onZoomChange?: (z: number) => void;
    onToggleSplitView?: () => void;
    onViewLayout: (v: 'single' | 'side_by_side') => void;
    onToggleFocus: () => void;
    onToggleLeftSidebar: () => void;
    onToggleRightInspector: () => void;
    onImageWrap?: (mode: WordImageWrapMode) => void;
    onImageLayer?: (dir: 'front' | 'forward' | 'backward' | 'back') => void;
    onImageAlign?: (align: 'left' | 'center' | 'right') => void;
    onImageRotate?: (deltaDeg: number) => void;
    onImageFlip?: (axis: 'h' | 'v') => void;
    onImageFilter?: (f: WordImageFilter) => void;
    onImageAdjust?: (patch: { brightness?: number; contrast?: number }) => void;
    onImageReset?: () => void;
    onImageStyle?: (s: WordImageStyle) => void;
    onImageOpenCrop?: () => void;
    onImageCropShape?: (s: WordImageCropShape) => void;
    onImageDimensions?: (patch: { widthPx?: number; heightPx?: number; lockRatio?: boolean }) => void;
  }

  let {
    ribbonTab,
    fontFamily,
    fontSize,
    blockStyle,
    textColor,
    highlightColor,
    formatPainterActive,
    activeFormats = {
      bold: false,
      italic: false,
      underline: false,
      strike: false,
      sub: false,
      sup: false,
      ul: false,
      ol: false
    },
    inTable,
    selectedImageState = null,
    forcePictureTabNonce = 0,
    pageSize,
    margins,
    customMargins,
    orientation,
    paperStyle,
    lineSpacing,
    paraSpaceAfterPx,
    columns,
    watermarkText,
    pageColor,
    tableStyle,
    headerText,
    footerText,
    showPageNumbers,
    showFormattingMarks,
    pageBorder,
    showLineNumbers,
    readMode,
    outlineViewOpen = false,
    autoHyphenation,
    keepWithNext = false,
    keepLinesTogether = false,
    widowOrphanControl = false,
    tableRepeatHeader = false,
    trackChangesOn,
    trackedChangeCount,
    markupView = 'all',
    hasSelectedTrackedChange = false,
    dialect,
    showRuler,
    showGridlines = false,
    docViewMode = 'print',
    immersiveReaderOpen = false,
    splitViewOpen = false,
    zoom = 100,
    citationStyle = 'APA',
    viewLayout,
    focusMode,
    leftSidebarOpen,
    rightInspectorOpen,
    activeSectionNum = 1,
    totalSections = 1,
    styleSet = {},
    onTabChange,
    onNewDoc,
    onSelectGalleryTemplate,
    onOpenTemplates,
    onImportFile,
    onExport,
    onSaveNow,
    onOpenVersions,
    onSendOutlineToSlides,
    onOpenMailMerge,
    onOpenCompare,
    onExec,
    onFontFamily,
    onFontSize,
    onApplyStylePreset,
    onStyleChipContextMenu,
    onTextColor,
    onHighlightColor,
    onFormatPainter,
    onOpenFindReplace,
    onOpenGoToPage,
    onOpenTablePicker,
    onInsertQuickTable,
    onTableStyle,
    onTableRowAdd,
    onTableColAdd,
    onTableRowDel,
    onTableMergeRight,
    onTableSplitCell,
    onTableCellFill,
    onTableToggleRepeatHeader,
    onTableSort,
    onTableFormula,
    onTableRecalc,
    onTableDelete,
    onUploadImage,
    onOpenGallery,
    onOpenShapeBar,
    onOpenSmartArtBar,
    onOpenChartBar,
    onInsertCanvasSnapshot,
    onOpenEquationBar,
    onOpenCodeBar,
    onOpenIconPicker,
    onOpenQuickInsert,
    onOpenQuickPartsBar,
    onOpenWordArtBar,
    onToggleDropCap,
    onDropCapMode,
    onInsertSignatureLine,
    onOpenBookmarkBar,
    onOpenCrossRefBar,
    onOpenCoverPageBar,
    onInsertBlankPage,
    onOpenDateTimeBar,
    onInsertTextBox,
    onToggleFormattingMarks,
    onPageBorder,
    onToggleLineNumbers,
    onToggleReadMode,
    onToggleOutlineView,
    onToggleKeepWithNext,
    onToggleKeepLines,
    onToggleWidowControl,
    onOpenLink,
    onInsertPageBreak,
    onInsertSectionBreak,
    onInsertChecklist,
    onInsertCallout,
    onInsertRule,
    onOpenSymbols,
    onPaperStyle,
    onPageColor,
    onWatermark,
    onPageSize,
    onOrientation,
    onMargins,
    onCustomMargins,
    onColumns,
    onToggleHyphenation,
    onLineSpacing,
    onParaSpaceAfter,
    onHeaderText,
    onFooterText,
    onTogglePageNumbers,
    onEditHeader,
    onEditFooter,
    onInsertToc,
    onInsertTocTemplate,
    onSetTocLevel,
    onRefreshToc,
    onInsertCaption,
    onInsertListOfFigures,
    onRefreshListOfFigures,
    onOpenFootnote,
    onOpenEndnote,
    onNavigateFootnote,
    onShowNotes,
    onOpenCitations,
    onOpenManageSources,
    onCitationStyleChange,
    onInsertBibliography,
    onMarkIndexEntry,
    onInsertIndex,
    onUpdateIndex,
    onMarkAuthority,
    onInsertToa,
    onUpdateToa,
    onDialect,
    onRunProofread,
    onToggleTrackChanges,
    onMarkupViewChange,
    onAcceptOneChange,
    onRejectOneChange,
    onAcceptAllChanges,
    onRejectAllChanges,
    onOpenComment,
    onOpenDictionary,
    onOpenTranslate,
    onDictate,
    onReadAloud,
    onAskAi,
    onToggleRuler,
    onToggleGridlines,
    onDocViewMode,
    onToggleImmersiveReader,
    onZoomPreset,
    onZoomChange,
    onToggleSplitView,
    onViewLayout,
    onToggleFocus,
    onToggleLeftSidebar,
    onToggleRightInspector,
    onImageWrap,
    onImageLayer,
    onImageAlign,
    onImageRotate,
    onImageFlip,
    onImageFilter,
    onImageAdjust,
    onImageReset,
    onImageStyle,
    onImageOpenCrop,
    onImageCropShape,
    onImageDimensions
  }: Props = $props();

  const BASE_TABS: RibbonTabItem[] = [
    { id: 'file', label: 'File' },
    { id: 'home', label: 'Home' },
    { id: 'insert', label: 'Insert' },
    { id: 'design', label: 'Design' },
    { id: 'layout', label: 'Layout' },
    { id: 'references', label: 'References' },
    { id: 'review', label: 'Review' },
    { id: 'view', label: 'View' }
  ];

  let activeContextualTab = $state<'table_design' | 'picture_format' | null>(null);
  let lastForcePicNonce = 0;

  $effect(() => {
    if (!inTable && activeContextualTab === 'table_design') {
      activeContextualTab = null;
    }
    if (!selectedImageState && activeContextualTab === 'picture_format') {
      activeContextualTab = null;
    }
  });

  $effect(() => {
    if (selectedImageState && forcePictureTabNonce > lastForcePicNonce) {
      lastForcePicNonce = forcePictureTabNonce;
      activeContextualTab = 'picture_format';
    }
  });

  const visibleTabs = $derived.by<RibbonTabItem[]>(() => {
    const list = [...BASE_TABS];
    if (inTable) {
      list.push({ id: 'table_design', label: 'Table Design', contextual: true });
    }
    if (selectedImageState) {
      list.push({ id: 'picture_format', label: 'Picture Format', contextual: true });
    }
    return list;
  });

  const effectiveTab = $derived<string>(activeContextualTab ?? ribbonTab);

  function handleTabSelect(id: string) {
    if (id === 'table_design' || id === 'picture_format') {
      activeContextualTab = id;
      return;
    }
    activeContextualTab = null;
    onTabChange(id as WordRibbonTab);
  }

  let fileNewExpanded = $state(true);

  function styleChipPreviewCss(key: DocStyleKey): string {
    const def = styleSet?.[key];
    if (!def) return '';
    const bits: string[] = [];
    const ff = sanitizeHfFontFamily(def.font_family);
    if (ff) bits.push(`font-family:'${ff}', system-ui, sans-serif`);
    const col = sanitizeCssColor(def.color, '');
    if (col && col !== 'transparent') bits.push(`color:${col}`);
    if (def.bold === true) bits.push('font-weight:700');
    else if (def.bold === false) bits.push('font-weight:400');
    if (def.italic === true) bits.push('font-style:italic');
    else if (def.italic === false) bits.push('font-style:normal');
    if (def.underline === true) bits.push('text-decoration:underline');
    return bits.join('; ');
  }
</script>

<GlassRibbonShell
  tabs={visibleTabs}
  activeTab={effectiveTab}
  onTabChange={handleTabSelect}
  ariaLabel="Word Ribbon Tabs"
>
  {#if effectiveTab === 'file'}
    <GlassRibbonGroup label="Document" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onNewDoc} title="New blank document">New</button>
          <button type="button" class="gr-btn" onclick={onOpenTemplates} title="Choose a template">Templates</button>
          <button type="button" class="gr-btn" onclick={onImportFile} title="Import .docx, .md, or .txt">Import</button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onSaveNow} title="Save to SQLite (Ctrl+S)">Save</button>
          <button type="button" class="gr-btn" onclick={onOpenVersions} title="Saved version checkpoints">History</button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Export" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={() => onExport('docx')} title="Export Microsoft Word .docx">.docx</button>
          <button type="button" class="gr-btn" onclick={() => onExport('pdf')} title="Print or Save PDF (Ctrl+P)">PDF / Print</button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={() => onExport('md')} title="Export Markdown .md">.md</button>
          <button type="button" class="gr-btn" onclick={() => onExport('html')} title="Export standalone HTML">.html</button>
        </div>
      </div>
    </GlassRibbonGroup>

    {#if onSendOutlineToSlides || onOpenMailMerge}
      <GlassRibbonGroup label="Workflow" priority={2} order={2}>
        <div class="gr-rows">
          {#if onSendOutlineToSlides}
            <button
              type="button"
              class="gr-btn"
              onclick={onSendOutlineToSlides}
              title="Convert H1/H2/H3 headings and bullet points into a new Juno Slides deck in 1 click"
            >
              Send Outline to Slides →
            </button>
          {/if}
          {#if onOpenMailMerge}
            <button
              type="button"
              class="gr-btn"
              onclick={onOpenMailMerge}
              title="Offline CSV Mail Merge — substitute placeholders into .docx pack or printable HTML/PDF"
            >
              Mail Merge
            </button>
          {/if}
        </div>
      </GlassRibbonGroup>
    {/if}

  {:else if effectiveTab === 'home'}
    <!-- Clipboard -->
    <GlassRibbonGroup label="Clipboard" priority={2} order={0}>
      <button
        type="button"
        class="gr-btn gr-split"
        onclick={() => onExec('paste')}
        title="Paste (Ctrl+V)"
      >
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><rect x="5" y="4" width="10" height="13" rx="1.6" /><path d="M7.5 4V3a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v1" /></svg>
        <span>Paste</span>
      </button>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('cut')} title="Cut (Ctrl+X)" aria-label="Cut">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="6" cy="14.5" r="2.2" /><circle cx="14" cy="14.5" r="2.2" /><path d="M7.5 12.8L14 4M12.5 12.8L6 4" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('copy')} title="Copy (Ctrl+C)" aria-label="Copy">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="7" y="6" width="9" height="10" rx="1.5" /><path d="M4.5 13V4.8A1.3 1.3 0 0 1 5.8 3.5H13" /></svg>
          </button>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={formatPainterActive}
            onclick={onFormatPainter}
            title="Format Painter (Ctrl+Shift+C)"
            aria-label="Format Painter"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 4h11v4H4zM9.5 8v3.5l-1 5h2l1-5V8" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('undo')} title="Undo (Ctrl+Z)" aria-label="Undo">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M6.5 7H13a3.8 3.8 0 1 1 0 7.5H9.5M6.5 7l3-3M6.5 7l3 3" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('redo')} title="Redo (Ctrl+Y)" aria-label="Redo">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M13.5 7H7a3.8 3.8 0 1 0 0 7.5h3.5M13.5 7l-3-3M13.5 7l-3 3" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <!-- Font (2-row minimalist) -->
    <GlassRibbonGroup label="Font" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <FontFamilyPicker
            value={fontFamily}
            title="System font family"
            onChange={(fam) => onFontFamily(fam)}
          />
          <select
            class="gr-sel sz-sel"
            value={fontSize}
            onchange={(e) => onFontSize((e.currentTarget as HTMLSelectElement).value)}
            title="Font size"
            aria-label="Font size"
          >
            {#each ['10pt', '11pt', '12pt', '14pt', '16pt', '18pt', '24pt', '32pt'] as sz}
              <option value={sz}>{sz}</option>
            {/each}
          </select>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('removeFormat')} title="Clear formatting" aria-label="Clear formatting">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5h10M9 5l-2.5 10M12.5 11.5l4 4M16.5 11.5l-4 4" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.bold} aria-pressed={activeFormats.bold} onclick={() => onExec('bold')} title="Bold (Ctrl+B)" aria-label="Bold"><strong class="glyph-txt">B</strong></button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.italic} aria-pressed={activeFormats.italic} onclick={() => onExec('italic')} title="Italic (Ctrl+I)" aria-label="Italic"><em class="glyph-txt">I</em></button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.underline} aria-pressed={activeFormats.underline} onclick={() => onExec('underline')} title="Underline (Ctrl+U)" aria-label="Underline"><u class="glyph-txt">U</u></button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.strike} aria-pressed={activeFormats.strike} onclick={() => onExec('strikeThrough')} title="Strikethrough" aria-label="Strikethrough"><s class="glyph-txt">S</s></button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.sub} aria-pressed={activeFormats.sub} onclick={() => onExec('subscript')} title="Subscript" aria-label="Subscript"><span class="glyph-sub">x<sub>2</sub></span></button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.sup} aria-pressed={activeFormats.sup} onclick={() => onExec('superscript')} title="Superscript" aria-label="Superscript"><span class="glyph-sub">x<sup>2</sup></span></button>
          <ColorPalettePicker
            value={textColor}
            variant="text"
            title="Text color palettes"
            onChange={(hex) => onTextColor(hex)}
          />
          <ColorPalettePicker
            value={highlightColor}
            variant="highlight"
            title="Highlight color palettes"
            allowClear={true}
            onChange={(hex) => onHighlightColor(hex)}
            onClear={() => onHighlightColor('transparent')}
          />
        </div>
      </div>
    </GlassRibbonGroup>

    <!-- Paragraph (2-row minimalist) -->
    <GlassRibbonGroup label="Paragraph" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.ul} aria-pressed={activeFormats.ul} onclick={() => onExec('insertUnorderedList')} title="Bullets" aria-label="Bulleted list">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="4.5" cy="5.5" r="1" fill="currentColor" /><circle cx="4.5" cy="10" r="1" fill="currentColor" /><circle cx="4.5" cy="14.5" r="1" fill="currentColor" /><path d="M8 5.5h8.5M8 10h8.5M8 14.5h8.5" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={activeFormats.ol} aria-pressed={activeFormats.ol} onclick={() => onExec('insertOrderedList')} title="Numbering" aria-label="Numbered list">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5.5h1.5v3M4 13.5h2M8.5 5.5h8M8.5 10h8M8.5 14.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('outdent')} title="Decrease indent" aria-label="Decrease indent">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M8 10h8.5M3.5 15h13M6.2 8l-2.5 2 2.5 2" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('indent')} title="Increase indent" aria-label="Increase indent">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M8 10h8.5M3.5 15h13M3.7 8l2.5 2-2.5 2" /></svg>
          </button>
          <select
            class="gr-sel ls-sel"
            value={lineSpacing}
            onchange={(e) => onLineSpacing((e.currentTarget as HTMLSelectElement).value as DocLineSpacing)}
            title="Line spacing"
            aria-label="Line spacing"
          >
            <option value="1.15">1.15×</option>
            <option value="1.5">1.5×</option>
            <option value="2.0">2.0×</option>
          </select>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={showFormattingMarks}
            onclick={onToggleFormattingMarks}
            title="Show/Hide Formatting Marks (¶)"
            aria-label="Show or hide formatting marks"
          >
            <span class="glyph-txt">¶</span>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('justifyLeft')} title="Align Left" aria-label="Align Left">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M3.5 8.5h9M3.5 12h12M3.5 15.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('justifyCenter')} title="Align Center" aria-label="Align Center">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M5.5 8.5h9M4 12h12M6 15.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('justifyRight')} title="Align Right" aria-label="Align Right">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M7.5 8.5h9M4.5 12h12M8.5 15.5h8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onExec('justifyFull')} title="Justify" aria-label="Justify">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h13M3.5 8.5h13M3.5 12h13M3.5 15.5h13" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <!-- Styles Gallery (2-row compact visual chips) -->
    <GlassRibbonGroup label="Styles" priority={3} order={3}>
      <div class="styles-grid" role="group" aria-label="Styles Gallery">
        <button
          type="button"
          class="style-chip"
          class:active={blockStyle === 'P'}
          class:customized={Boolean(styleSet?.normal)}
          onclick={() => onApplyStylePreset('normal')}
          oncontextmenu={(e) => {
            e.preventDefault();
            onStyleChipContextMenu?.('normal', e);
          }}
          title="Normal paragraph style — right-click to Update to Match Selection"
        >
          <span class="st-prev" style={styleChipPreviewCss('normal')}>Normal</span>
        </button>
        <button
          type="button"
          class="style-chip"
          class:active={blockStyle === 'H1'}
          class:customized={Boolean(styleSet?.h1)}
          onclick={() => onApplyStylePreset('h1')}
          oncontextmenu={(e) => {
            e.preventDefault();
            onStyleChipContextMenu?.('h1', e);
          }}
          title="Heading 1 — right-click to Update to Match Selection"
        >
          <span class="st-prev h1" style={styleChipPreviewCss('h1')}>Heading 1</span>
        </button>
        <button
          type="button"
          class="style-chip"
          class:active={blockStyle === 'H2'}
          class:customized={Boolean(styleSet?.h2)}
          onclick={() => onApplyStylePreset('h2')}
          oncontextmenu={(e) => {
            e.preventDefault();
            onStyleChipContextMenu?.('h2', e);
          }}
          title="Heading 2 — right-click to Update to Match Selection"
        >
          <span class="st-prev h2" style={styleChipPreviewCss('h2')}>Heading 2</span>
        </button>
        <button
          type="button"
          class="style-chip"
          class:active={blockStyle === 'H3'}
          class:customized={Boolean(styleSet?.h3)}
          onclick={() => onApplyStylePreset('h3')}
          oncontextmenu={(e) => {
            e.preventDefault();
            onStyleChipContextMenu?.('h3', e);
          }}
          title="Heading 3 — right-click to Update to Match Selection"
        >
          <span class="st-prev h3" style={styleChipPreviewCss('h3')}>Heading 3</span>
        </button>
        <button type="button" class="style-chip" onclick={() => onApplyStylePreset('title')} title="Document Title">
          <span class="st-prev ttl">Title</span>
        </button>
        <button
          type="button"
          class="style-chip"
          class:active={blockStyle === 'BLOCKQUOTE'}
          class:customized={Boolean(styleSet?.quote)}
          onclick={() => onApplyStylePreset('quote')}
          oncontextmenu={(e) => {
            e.preventDefault();
            onStyleChipContextMenu?.('quote', e);
          }}
          title="Quote block — right-click to Update to Match Selection"
        >
          <span class="st-prev qt" style={styleChipPreviewCss('quote')}>“Quote”</span>
        </button>
        <button type="button" class="style-chip" onclick={() => onApplyStylePreset('no_spacing')} title="No Spacing paragraph style">
          <span class="st-prev tight">No Space</span>
        </button>
      </div>
    </GlassRibbonGroup>

    <!-- Editing & Voice -->
    <GlassRibbonGroup label="Editing" priority={4} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenFindReplace} title="Find & Replace (Ctrl+H)" aria-label="Find and Replace">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="8.8" cy="8.8" r="4.8" /><path d="M12.5 12.5L16.5 16.5" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenGoToPage} title="Go to Page (Ctrl+G)" aria-label="Go to Page">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 10h11M11.5 6.5L15 10l-3.5 3.5M16.5 5v10" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if onDictate}
            <button type="button" class="gr-btn gr-ic" onclick={onDictate} title="Dictate directly at cursor (Ctrl+Shift+M)" aria-label="Dictate">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="7.5" y="3" width="5" height="8.5" rx="2.5" /><path d="M5 9.8a5 5 0 0 0 10 0M10 14.8V17M7.5 17h5" /></svg>
            </button>
          {/if}
          {#if onReadAloud}
            <button type="button" class="gr-btn gr-ic" onclick={onReadAloud} title="Read selection or document aloud (offline TTS)" aria-label="Read Aloud">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 8.2h2.8L11 4.8v10.4L6.8 11.8H4zM13.8 7.5a3.5 3.5 0 0 1 0 5M15.8 5.5a6.2 6.2 0 0 1 0 9" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'insert'}
    <GlassRibbonGroup label="Pages" priority={2} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenCoverPageBar} title="Cover Page presets" aria-label="Cover Page presets">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3" width="12" height="14" rx="1.5" /><path d="M6.5 6.5h7M6.5 9.5h5M6.5 13.5h7" /></svg>
          </button>
          {#if onInsertBlankPage}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertBlankPage} title="Insert Blank Page" aria-label="Insert Blank Page">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 3h7l3 3v11H5zM12 3v3h3" /></svg>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" onclick={onInsertPageBreak} title="Page Break (Ctrl+Enter)" aria-label="Insert Page Break">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 3h10v4H5zM5 13h10v4H5zM3 10h3M8.5 10h3M14 10h3" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if onInsertSectionBreak}
            <select
              class="gr-sel ins-sel"
              aria-label="Insert Section Break"
              title="Insert Section Break (Next Page or Continuous)"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'next_page' | 'continuous';
                s.value = '';
                if (v) onInsertSectionBreak(v);
              }}
            >
              <option value="">Section ▾</option>
              <option value="next_page">Next Page</option>
              <option value="continuous">Continuous</option>
            </select>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Tables" priority={1} order={1}>
      <button type="button" class="gr-btn gr-split" onclick={onOpenTablePicker} title="Insert table (hover grid picker)" aria-label="Insert Table">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><path d="M3 8h14M3 12h14M8 4v12M12.5 4v12" /></svg>
        <span>Table</span>
      </button>
      {#if onInsertQuickTable}
        <div class="gr-rows">
          <select
            class="gr-sel ins-sel"
            aria-label="Quick Tables"
            title="Insert Quick Table template"
            onchange={(e) => {
              const s = e.currentTarget as HTMLSelectElement;
              const v = s.value as '' | 'calendar' | 'comparison' | 'pricing' | 'matrix';
              s.value = '';
              if (v) onInsertQuickTable(v);
            }}
          >
            <option value="">Quick ▾</option>
            <option value="calendar">Calendar</option>
            <option value="comparison">Comparison</option>
            <option value="pricing">Pricing Table</option>
            <option value="matrix">2×2 Matrix</option>
          </select>
        </div>
      {/if}
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Illustrations" priority={1} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onUploadImage} title="Insert Picture from Disk" aria-label="Insert Picture from Disk">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><circle cx="7.5" cy="8" r="1.2" /><path d="M4 14.5l3.8-4 3 2.8 2.2-2.2 3 3.4" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenGallery} title="Insert from Juno Gallery" aria-label="Insert from Juno Gallery">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="3.5" width="6" height="6" rx="1" /><rect x="11" y="3.5" width="6" height="6" rx="1" /><rect x="3" y="11" width="6" height="5.5" rx="1" /><rect x="11" y="11" width="6" height="5.5" rx="1" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenShapeBar} title="Shapes (Rect, Rounded, Circle, Arrow, Callout, Line)" aria-label="Insert Shape">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="7.5" cy="8" r="3.5" /><rect x="9.5" y="9.5" width="7" height="6.5" rx="1.2" /></svg>
          </button>
          {#if onOpenIconPicker}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenIconPicker} title="Icons (offline SVG icon picker)" aria-label="Insert Icon">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.2l2.1 4.3 4.7.7-3.4 3.3.8 4.7-4.2-2.2-4.2 2.2.8-4.7L3.2 8.2l4.7-.7z" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onOpenSmartArtBar}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenSmartArtBar} title="SmartArt (Process, Cycle, Hierarchy, List)" aria-label="Insert SmartArt">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="7" width="4.5" height="6" rx="1" /><rect x="12.5" y="3.5" width="4.5" height="5" rx="1" /><rect x="12.5" y="11.5" width="4.5" height="5" rx="1" /><path d="M7.5 10h2.5V6h2.5M10 10v4h2.5" /></svg>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" onclick={onOpenChartBar} title="Chart (Bar, Line, Pie)" aria-label="Insert Chart">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 16.5h13M5.5 16.5v-5M10 16.5v-9M14.5 16.5v-7" /></svg>
          </button>
          {#if onInsertCanvasSnapshot}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertCanvasSnapshot} title="Canvas Snapshot (offline visual summary card)" aria-label="Insert Canvas Snapshot">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="5.5" width="14" height="10.5" rx="1.8" /><path d="M7 5.5l1.2-2h3.6l1.2 2" /><circle cx="10" cy="10.8" r="2.6" /></svg>
            </button>
          {/if}
          {#if onOpenCodeBar}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenCodeBar} title="Code Block" aria-label="Insert Code Block">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7 6.5L3.5 10 7 13.5M13 6.5L16.5 10 13 13.5M11.2 4.5l-2.4 11" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Links" priority={3} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenLink} title="Insert Link (Ctrl+K)" aria-label="Insert Link">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M8.5 11.5l3-3M7 13a3 3 0 0 1 0-4.2l1.8-1.8a3 3 0 0 1 4.2 4.2M13 7a3 3 0 0 1 0 4.2L11.2 13a3 3 0 0 1-4.2-4.2" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenBookmarkBar} title="Bookmark" aria-label="Insert Bookmark">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M6 4h8v12l-4-2.8L6 16z" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenCrossRefBar} title="Cross-reference" aria-label="Insert Cross-reference">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 15L15 5M9 5h6v6M4 7.5h4.5M4 11h3" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenComment} title="New Comment" aria-label="New Comment">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 4.5h12a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5H9l-3.5 2.5v-2.5H4A1.5 1.5 0 0 1 2.5 13V6A1.5 1.5 0 0 1 4 4.5z" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Header & Footer" priority={2} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onEditHeader}
            <button type="button" class="gr-btn gr-ic" onclick={onEditHeader} title="Edit Header (supports logos & dynamic fields)" aria-label="Edit Header">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3" width="12" height="14" rx="1.5" /><path d="M4 7h12M6.5 5h7" /></svg>
            </button>
          {/if}
          {#if onEditFooter}
            <button type="button" class="gr-btn gr-ic" onclick={onEditFooter} title="Edit Footer (supports logos & dynamic fields)" aria-label="Edit Footer">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3" width="12" height="14" rx="1.5" /><path d="M4 13h12M6.5 15h7" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={showPageNumbers} onclick={onTogglePageNumbers} title="Toggle Page Numbers" aria-label="Toggle Page Numbers">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7.5 4.5l-1 11M13.5 4.5l-1 11M4.5 8h11M4 12.5h11" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onInsertRule} title="Insert Horizontal Divider" aria-label="Insert Horizontal Divider">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 10h13" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Text" priority={3} order={5}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onInsertTextBox} title="Floating Text Box (glass callout)" aria-label="Insert Text Box">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4" width="13" height="12" rx="1.5" /><path d="M7 8h6M10 8v5" /></svg>
          </button>
          {#if onOpenQuickPartsBar}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenQuickPartsBar} title="Quick Parts (Author, Title, Date, Custom Snippets)" aria-label="Quick Parts">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4" width="5.5" height="5.5" rx="1" /><rect x="11" y="4" width="5.5" height="5.5" rx="1" /><rect x="3.5" y="11" width="13" height="5" rx="1" /></svg>
            </button>
          {/if}
          {#if onOpenWordArtBar}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenWordArtBar} title="WordArt styled heading presets" aria-label="Insert WordArt">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 15.5L10 4.5l5 11M6.8 11.8h6.4" /></svg>
            </button>
          {/if}
          {#if onInsertSignatureLine}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertSignatureLine} title="Insert Signature Line" aria-label="Insert Signature Line">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 15.5h13M5 12.5c1.5-2.5 2.5-4.5 3.5-2s2 1.5 3.5-1.5 1.8 1 3 1" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onDropCapMode}
            <select
              class="gr-sel ins-sel"
              aria-label="Drop Cap style"
              title="Drop Cap (Dropped, In Margin, or None)"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'dropped' | 'margin' | 'none';
                s.value = '';
                if (v) onDropCapMode(v);
              }}
            >
              <option value="">Drop Cap ▾</option>
              <option value="dropped">Dropped</option>
              <option value="margin">In Margin</option>
              <option value="none">Remove</option>
            </select>
          {:else}
            <button type="button" class="gr-btn gr-ic" onclick={onToggleDropCap} title="Toggle Drop Cap" aria-label="Toggle Drop Cap">
              <span class="glyph-txt">A</span>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" onclick={onOpenDateTimeBar} title="Insert Date & Time" aria-label="Insert Date and Time">
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="6.5" /><path d="M10 6.5V10l2.5 1.8" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onInsertChecklist} title="Insert Checklist" aria-label="Insert Checklist">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="4" width="12" height="12" rx="2" /><path d="M7 10l2 2 4-4" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Symbols" priority={4} order={6}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenEquationBar} title="Insert Equation (offline math / LaTeX renderer)" aria-label="Insert Equation">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M14.5 5H6l4.5 5L6 15h8.5" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenSymbols} title="Insert Symbol (Greek, Math, Currency, Arrows)" aria-label="Insert Symbol">
            <span class="glyph-txt">Ω</span>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onInsertCallout} title="Insert Callout Box" aria-label="Insert Callout">
            <span class="glyph-txt">❝</span>
          </button>
          {#if onOpenQuickInsert}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenQuickInsert} title="Quick Insert Palette (Ctrl+/)" aria-label="Quick Insert Palette">
              <span class="glyph-txt">/</span>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'design'}
    <GlassRibbonGroup label="Paper" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={paperStyle}
            onchange={(e) => onPaperStyle((e.currentTarget as HTMLSelectElement).value as DocPaperStyle)}
            title="Paper appearance"
            aria-label="Paper appearance"
          >
            <option value="print_white">Print White</option>
            <option value="sepia">Warm Sepia</option>
            <option value="dark">Night Dark</option>
          </select>
        </div>
        <div class="gr-row">
          <ColorPalettePicker
            value={pageColor}
            variant="swatch"
            label="Page Color"
            title="Page background color palettes"
            onChange={(hex) => onPageColor(hex)}
          />
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Page Background" priority={2} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <input
            type="text"
            class="gr-inp wm-inp"
            value={watermarkText}
            oninput={(e) => onWatermark((e.currentTarget as HTMLInputElement).value)}
            placeholder="Watermark text…"
            title="Page watermark text (persisted & exported to .docx)"
            aria-label="Page watermark"
          />
        </div>
        <div class="gr-row">
          <select
            class="gr-sel"
            value={pageBorder}
            onchange={(e) => onPageBorder((e.currentTarget as HTMLSelectElement).value as 'none' | 'box' | 'shadow' | 'hairline')}
            title="Page Border style"
            aria-label="Page Border style"
          >
            <option value="none">Border: None</option>
            <option value="box">Border: Box</option>
            <option value="shadow">Border: Shadow</option>
            <option value="hairline">Border: Hairline</option>
          </select>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Table Theme" priority={3} order={2}>
      <div class="gr-rows">
        <select
          class="gr-sel"
          value={tableStyle}
          onchange={(e) => onTableStyle((e.currentTarget as HTMLSelectElement).value as 'minimal' | 'striped' | 'executive')}
          title="Document table style preset"
          aria-label="Document table style"
        >
          <option value="minimal">Table: Minimal</option>
          <option value="striped">Table: Striped</option>
          <option value="executive">Table: Executive</option>
        </select>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'layout'}
    <GlassRibbonGroup label="Page Setup" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={pageSize}
            onchange={(e) => onPageSize((e.currentTarget as HTMLSelectElement).value as DocPageSize)}
            title="Page size"
            aria-label="Page size"
          >
            <option value="letter">US Letter</option>
            <option value="a4">A4</option>
            <option value="legal">Legal</option>
            <option value="a5">A5</option>
            <option value="b5">B5</option>
          </select>
          <select
            class="gr-sel"
            value={orientation}
            onchange={(e) => onOrientation((e.currentTarget as HTMLSelectElement).value as DocOrientation)}
            title="Page orientation"
            aria-label="Page orientation"
          >
            <option value="portrait">Portrait</option>
            <option value="landscape">Landscape</option>
          </select>
          <select
            class="gr-sel"
            value={margins}
            onchange={(e) => onMargins((e.currentTarget as HTMLSelectElement).value as DocMargins)}
            title="Page margins"
            aria-label="Page margins"
          >
            <option value="normal">Normal (1&quot;)</option>
            <option value="narrow">Narrow (0.5&quot;)</option>
            <option value="wide">Wide (1.25&quot;)</option>
            <option value="custom">Custom</option>
          </select>
          {#if margins === 'custom'}
            <input type="number" step="0.1" min="0.25" max="2.5" class="gr-num" value={customMargins.top_in} oninput={(e) => onCustomMargins({ ...customMargins, top_in: Number((e.currentTarget as HTMLInputElement).value) })} title="Top margin (in)" aria-label="Top margin in inches" />
            <input type="number" step="0.1" min="0.25" max="2.5" class="gr-num" value={customMargins.left_in} oninput={(e) => onCustomMargins({ ...customMargins, left_in: Number((e.currentTarget as HTMLInputElement).value) })} title="Left margin (in)" aria-label="Left margin in inches" />
          {/if}
        </div>
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn"
            class:active={Boolean(customMargins.mirror_margins)}
            onclick={() => onCustomMargins({ ...customMargins, mirror_margins: !customMargins.mirror_margins })}
            title="Mirror Margins for book/thesis binding"
          >
            Mirror
          </button>
          <label class="rib-num-lbl" title="Binding Gutter margin in inches">
            <span>Gutter</span>
            <input
              type="number"
              step="0.1"
              min="0"
              max="1.5"
              class="gr-num"
              value={customMargins.gutter_in ?? 0}
              oninput={(e) =>
                onCustomMargins({
                  ...customMargins,
                  gutter_in: Math.max(0, Math.min(1.5, Number((e.currentTarget as HTMLInputElement).value) || 0))
                })}
              aria-label="Gutter margin in inches"
            />
          </label>
          <select
            class="gr-sel"
            aria-label="Insert Page or Section Break"
            title="Insert Page Break or Section Break"
            onchange={(e) => {
              const sel = e.currentTarget as HTMLSelectElement;
              const v = sel.value;
              sel.value = '';
              if (v === 'page') onInsertPageBreak();
              else if (v === 'next_page') onInsertSectionBreak?.('next_page');
              else if (v === 'continuous') onInsertSectionBreak?.('continuous');
            }}
          >
            <option value="">Breaks ▾</option>
            <option value="page">Page Break</option>
            <option value="next_page">Section Break (Next Page)</option>
            <option value="continuous">Section Break (Continuous)</option>
          </select>
          {#if totalSections > 1}
            <span class="sec-pill" title="Orientation &amp; Columns apply to this section">Sec {activeSectionNum}/{totalSections}</span>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Paragraph" priority={2} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={String(columns)}
            onchange={(e) => onColumns(Number((e.currentTarget as HTMLSelectElement).value) as 1 | 2 | 3)}
            title="Columns"
            aria-label="Columns"
          >
            <option value="1">1 Col</option>
            <option value="2">2 Cols</option>
            <option value="3">3 Cols</option>
          </select>
          <select
            class="gr-sel"
            value={String(paraSpaceAfterPx)}
            onchange={(e) => onParaSpaceAfter(Number((e.currentTarget as HTMLSelectElement).value))}
            title="Paragraph spacing after"
            aria-label="Paragraph spacing after"
          >
            <option value="0">After: 0pt</option>
            <option value="8">After: 6pt</option>
            <option value="14">After: 10pt</option>
            <option value="22">After: 16pt</option>
          </select>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" class:active={autoHyphenation} onclick={onToggleHyphenation} title="Toggle automatic word hyphenation">Hyphenate</button>
          <button type="button" class="gr-btn" class:active={showLineNumbers} onclick={onToggleLineNumbers} title="Toggle margin Line Numbers">Line #</button>
        </div>
      </div>
    </GlassRibbonGroup>

    {#if onToggleKeepWithNext || onToggleKeepLines || onToggleWidowControl}
      <GlassRibbonGroup label="Pagination" priority={3} order={2}>
        <div class="gr-rows">
          <div class="gr-row">
            {#if onToggleKeepWithNext}
              <button type="button" class="gr-btn" class:active={keepWithNext} onclick={onToggleKeepWithNext} title="Keep with Next paragraph">Keep Next</button>
            {/if}
            {#if onToggleKeepLines}
              <button type="button" class="gr-btn" class:active={keepLinesTogether} onclick={onToggleKeepLines} title="Keep Lines Together">Keep Lines</button>
            {/if}
          </div>
          <div class="gr-row">
            {#if onToggleWidowControl}
              <button type="button" class="gr-btn" class:active={widowOrphanControl} onclick={onToggleWidowControl} title="Widow/Orphan Control">Widow/Orphan</button>
            {/if}
          </div>
        </div>
      </GlassRibbonGroup>
    {/if}

  {:else if effectiveTab === 'references'}
    <GlassRibbonGroup label="Table of Contents" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onInsertTocTemplate}
            <select
              class="gr-sel ins-sel"
              aria-label="Insert Table of Contents template"
              title="Insert Table of Contents (3 templates)"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'classic' | 'modern' | 'minimal';
                s.value = '';
                if (v) onInsertTocTemplate(v);
              }}
            >
              <option value="">TOC ▾</option>
              <option value="classic">Classic TOC</option>
              <option value="modern">Modern TOC</option>
              <option value="minimal">Minimal TOC</option>
            </select>
          {:else}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertToc} title="Insert Auto Table of Contents" aria-label="Insert Table of Contents">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 5h9M15 5h1.5M5.5 10h7M15 10h1.5M5.5 15h7M15 15h1.5" /></svg>
            </button>
          {/if}
          {#if onRefreshToc}
            <button type="button" class="gr-btn gr-ic" onclick={onRefreshToc} title="Update Table of Contents" aria-label="Update Table of Contents">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M15.5 9.5a5.5 5.5 0 1 1-1.6-3.9M15.5 4.2v3.8h-3.8" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onSetTocLevel}
            <select
              class="gr-sel ins-sel"
              aria-label="Add text to TOC level"
              title="Set paragraph Table of Contents level"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'h1' | 'h2' | 'h3' | 'none';
                s.value = '';
                if (v) onSetTocLevel(v);
              }}
            >
              <option value="">Level ▾</option>
              <option value="h1">Level 1</option>
              <option value="h2">Level 2</option>
              <option value="h3">Level 3</option>
              <option value="none">Do Not Show</option>
            </select>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Footnotes" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenFootnote} title="Insert Footnote" aria-label="Insert Footnote">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4.5 15.5L8 5.5l3.5 10M5.7 12h4.6M14.5 5.5v5.5M13.5 6.8l1-1.3" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={onOpenEndnote} title="Insert Endnote (Roman numeral)" aria-label="Insert Endnote">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4.5 15.5L8 5.5l3.5 10M5.7 12h4.6M15 6.8v4.2M15 4.8h.1" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if onNavigateFootnote}
            <button type="button" class="gr-btn gr-ic" onclick={() => onNavigateFootnote('prev')} title="Previous Footnote" aria-label="Previous Footnote">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M12.5 5.5L7.5 10l5 4.5" /></svg>
            </button>
            <button type="button" class="gr-btn gr-ic" onclick={() => onNavigateFootnote('next')} title="Next Footnote" aria-label="Next Footnote">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M7.5 5.5l5 4.5-5 4.5" /></svg>
            </button>
          {/if}
          {#if onShowNotes}
            <button type="button" class="gr-btn gr-ic" onclick={onShowNotes} title="Show Notes (toggle between body marker and notes)" aria-label="Show Notes">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3.5" width="12" height="13" rx="1.5" /><path d="M4 12.5h12M7 14.5h6" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Citations" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={onOpenCitations} title="Insert Citation" aria-label="Insert Citation">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4.5 10.5c0-3 1.5-5 4-5.5v2c-1.2.4-1.8 1.3-1.8 2.5H8.5v4.5H4.5zM11.5 10.5c0-3 1.5-5 4-5.5v2c-1.2.4-1.8 1.3-1.8 2.5h1.8v4.5h-4z" /></svg>
          </button>
          {#if onOpenManageSources}
            <button type="button" class="gr-btn gr-ic" onclick={onOpenManageSources} title="Manage Sources (local per-document source list)" aria-label="Manage Sources">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4" y="3.5" width="12" height="13" rx="1.5" /><path d="M7 7h6M7 10h6M7 13h4" /></svg>
            </button>
          {/if}
          {#if onInsertBibliography}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertBibliography} title="Insert or Update Bibliography" aria-label="Insert Bibliography">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 4h10v12H5zM7.5 4v12M10 7.5h3M10 10.5h3" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <select
            class="gr-sel ins-sel"
            value={citationStyle}
            onchange={(e) => onCitationStyleChange?.((e.currentTarget as HTMLSelectElement).value as 'APA' | 'MLA' | 'Chicago' | 'IEEE')}
            title="Citation Style (APA, MLA, Chicago, IEEE)"
            aria-label="Citation Style"
          >
            <option value="APA">APA</option>
            <option value="MLA">MLA</option>
            <option value="Chicago">Chicago</option>
            <option value="IEEE">IEEE</option>
          </select>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Captions" priority={2} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onInsertCaption}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertCaption} title="Insert Caption (Figure / Table)" aria-label="Insert Caption">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4" width="13" height="8.5" rx="1.2" /><path d="M5.5 15.5h9" /></svg>
            </button>
          {/if}
          {#if onInsertListOfFigures}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertListOfFigures} title="Insert Table of Figures / Tables" aria-label="Insert Table of Figures">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4.5" width="4" height="3.5" rx=".8" /><path d="M9.5 6.2h7M3.5 11.5h13M3.5 15h10" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onRefreshListOfFigures}
            <button type="button" class="gr-btn gr-ic" onclick={onRefreshListOfFigures} title="Update Table of Figures" aria-label="Update Table of Figures">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M15.5 9.5a5.5 5.5 0 1 1-1.6-3.9M15.5 4.2v3.8h-3.8" /></svg>
            </button>
          {/if}
          <button type="button" class="gr-btn gr-ic" onclick={onOpenCrossRefBar} title="Cross-reference (Headings, Figures, Tables, Bookmarks)" aria-label="Cross-reference">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 15L15 5M9 5h6v6M4 7.5h4.5M4 11h3" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Index" priority={3} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onMarkIndexEntry}
            <button type="button" class="gr-btn gr-ic" onclick={onMarkIndexEntry} title="Mark Entry (tag selected text for A–Z Index)" aria-label="Mark Index Entry">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5h6l5.5 5.5-5 5L5 10V5z" /><circle cx="7.5" cy="8.5" r="1" /></svg>
            </button>
          {/if}
          {#if onInsertIndex}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertIndex} title="Insert Alphabetical A–Z Index" aria-label="Insert Index">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 14l2.5-8L9 14M4.8 11.5h3.4M12 6h4.5l-4.5 8h4.5" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onUpdateIndex}
            <button type="button" class="gr-btn gr-ic" onclick={onUpdateIndex} title="Update Index" aria-label="Update Index">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M15.5 9.5a5.5 5.5 0 1 1-1.6-3.9M15.5 4.2v3.8h-3.8" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Authorities" priority={4} order={5}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onMarkAuthority}
            <select
              class="gr-sel ins-sel"
              aria-label="Mark Legal Citation"
              title="Mark selected text as Table of Authorities citation"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'Cases' | 'Statutes' | 'Rules';
                s.value = '';
                if (v) onMarkAuthority(v);
              }}
            >
              <option value="">Mark ▾</option>
              <option value="Cases">Case</option>
              <option value="Statutes">Statute</option>
              <option value="Rules">Rule</option>
            </select>
          {/if}
        </div>
        <div class="gr-row">
          {#if onInsertToa}
            <button type="button" class="gr-btn gr-ic" onclick={onInsertToa} title="Insert Table of Authorities" aria-label="Insert Table of Authorities">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5v13M5 6.5h10M4 11l1.8-4.5L7.6 11zM12.4 11l1.8-4.5L16 11zM7 16.5h6" /></svg>
            </button>
          {/if}
          {#if onUpdateToa}
            <button type="button" class="gr-btn gr-ic" onclick={onUpdateToa} title="Update Table of Authorities" aria-label="Update Table of Authorities">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M15.5 9.5a5.5 5.5 0 1 1-1.6-3.9M15.5 4.2v3.8h-3.8" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'review'}
    <GlassRibbonGroup label="Proofing" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={dialect}
            onchange={(e) => onDialect((e.currentTarget as HTMLSelectElement).value as DialectCode)}
            title="Proofing dialect"
            aria-label="Proofing dialect"
          >
            <option value="en-US">en-US</option>
            <option value="en-GB">en-GB</option>
          </select>
          <button type="button" class="gr-btn" onclick={onRunProofread} title="Run offline 0-AI proofreading">Proofread</button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onOpenDictionary} title="Open Offline Dictionary">Dictionary</button>
          <button type="button" class="gr-btn" onclick={onOpenTranslate} title="Open Offline Translator">Translate</button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Tracking" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button
            type="button"
            class="gr-btn"
            class:active={trackChangesOn}
            onclick={onToggleTrackChanges}
            title="Track inline insertions (<ins>) and deletions (<del>)"
          >
            Track Changes{trackedChangeCount > 0 ? ` (${trackedChangeCount})` : ''}
          </button>
        </div>
        <div class="gr-row">
          {#if onMarkupViewChange}
            <select
              class="gr-sel"
              value={markupView}
              onchange={(e) => onMarkupViewChange((e.currentTarget as HTMLSelectElement).value as 'all' | 'simple' | 'none')}
              title="Markup display mode"
              aria-label="Markup view"
            >
              <option value="all">All Markup</option>
              <option value="simple">Simple Markup</option>
              <option value="none">No Markup</option>
            </select>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    {#if trackedChangeCount > 0}
      <GlassRibbonGroup label="Changes" priority={2} order={2}>
        <div class="gr-rows">
          <div class="gr-row">
            {#if onAcceptOneChange}
              <button type="button" class="gr-btn" disabled={!hasSelectedTrackedChange && trackedChangeCount === 0} onclick={onAcceptOneChange} title="Accept current or next tracked change">✓ Accept</button>
            {/if}
            {#if onRejectOneChange}
              <button type="button" class="gr-btn del" disabled={!hasSelectedTrackedChange && trackedChangeCount === 0} onclick={onRejectOneChange} title="Reject current or next tracked change">× Reject</button>
            {/if}
          </div>
          <div class="gr-row">
            <button type="button" class="gr-btn" onclick={onAcceptAllChanges} title="Accept all tracked changes">✓ Accept All</button>
            <button type="button" class="gr-btn del" onclick={onRejectAllChanges} title="Reject all tracked changes">× Reject All</button>
          </div>
        </div>
      </GlassRibbonGroup>
    {/if}

    <GlassRibbonGroup label="Comments & Compare" priority={3} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onOpenComment} title="Add comment on selection">Comment</button>
          {#if onOpenCompare}
            <button type="button" class="gr-btn" onclick={onOpenCompare} title="Compare two saved versions or documents">Compare</button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onOpenMailMerge}
            <button type="button" class="gr-btn" onclick={onOpenMailMerge} title="Offline CSV Mail Merge">Mail Merge</button>
          {/if}
          <button type="button" class="gr-btn" onclick={onAskAi} title="Optional: send excerpt to Juno Chat">Ask AI →</button>
        </div>
      </div>
    </GlassRibbonGroup>

    {#if onReadAloud || onDictate}
      <GlassRibbonGroup label="Voice" priority={4} order={4}>
        <div class="gr-rows">
          {#if onReadAloud}
            <button type="button" class="gr-btn" onclick={onReadAloud} title="Read aloud offline">Read Aloud</button>
          {/if}
          {#if onDictate}
            <button type="button" class="gr-btn" onclick={onDictate} title="Dictate to cursor offline">Dictate</button>
          {/if}
        </div>
      </GlassRibbonGroup>
    {/if}

  {:else if effectiveTab === 'table_design' && inTable}
    <GlassRibbonGroup label="Table Style" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={tableStyle}
            onchange={(e) => onTableStyle((e.currentTarget as HTMLSelectElement).value as 'minimal' | 'striped' | 'executive')}
            title="Table style preset"
            aria-label="Table style preset"
          >
            <option value="minimal">Minimal</option>
            <option value="striped">Striped</option>
            <option value="executive">Executive</option>
          </select>
          <ColorPalettePicker
            value="#e2e8f0"
            variant="swatch"
            title="Table cell background fill"
            allowClear={true}
            onChange={(hex) => onTableCellFill(hex)}
            onClear={() => onTableCellFill('')}
          />
        </div>
        <div class="gr-row">
          {#if onTableToggleRepeatHeader}
            <button type="button" class="gr-btn" class:active={tableRepeatHeader} onclick={onTableToggleRepeatHeader} title="Repeat Header Row across page breaks">Repeat Header</button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Rows & Columns" priority={1} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onTableRowAdd} title="Add table row">+ Row</button>
          <button type="button" class="gr-btn" onclick={onTableColAdd} title="Add table column">+ Col</button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn" onclick={onTableRowDel} title="Delete current row">− Row</button>
          <button type="button" class="gr-btn del" onclick={onTableDelete} title="Delete table">× Table</button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Merge" priority={2} order={2}>
      <div class="gr-rows">
        <button type="button" class="gr-btn" onclick={onTableMergeRight} title="Merge cell with right neighbor">Merge Right</button>
        <button type="button" class="gr-btn" onclick={onTableSplitCell} title="Split merged cell">Split Cell</button>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Data" priority={3} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          {#if onTableSort}
            <select
              class="gr-sel"
              aria-label="Sort table column"
              title="Sort table rows by current column"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | 'az' | 'za' | 'num_asc' | 'num_desc';
                s.value = '';
                if (v) onTableSort(v);
              }}
            >
              <option value="">Sort ▾</option>
              <option value="az">Sort A → Z</option>
              <option value="za">Sort Z → A</option>
              <option value="num_asc">Numeric ↑</option>
              <option value="num_desc">Numeric ↓</option>
            </select>
          {/if}
          {#if onTableRecalc}
            <button type="button" class="gr-btn" onclick={onTableRecalc} title="Recalculate formula cells">↻ Recalc</button>
          {/if}
        </div>
        <div class="gr-row">
          {#if onTableFormula}
            <select
              class="gr-sel"
              aria-label="Insert table formula"
              title="Insert formula into current table cell"
              onchange={(e) => {
                const s = e.currentTarget as HTMLSelectElement;
                const v = s.value as '' | '=SUM(ABOVE)' | '=AVG(ABOVE)' | '=COUNT(ABOVE)' | '=SUM(LEFT)';
                s.value = '';
                if (v) onTableFormula(v);
              }}
            >
              <option value="">ƒx Formula ▾</option>
              <option value="=SUM(ABOVE)">=SUM(ABOVE)</option>
              <option value="=AVG(ABOVE)">=AVG(ABOVE)</option>
              <option value="=COUNT(ABOVE)">=COUNT(ABOVE)</option>
              <option value="=SUM(LEFT)">=SUM(LEFT)</option>
            </select>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

  {:else if effectiveTab === 'picture_format' && selectedImageState}
    <!-- Contextual Picture Format Tab -->
    <GlassRibbonGroup label="Adjust" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <label class="rib-num-lbl" title="Brightness ({selectedImageState.brightness}%)">
            <span>☀</span>
            <input
              type="range"
              min="50"
              max="160"
              step="5"
              class="pic-rng"
              value={selectedImageState.brightness}
              oninput={(e) => onImageAdjust?.({ brightness: Number((e.currentTarget as HTMLInputElement).value) })}
              aria-label="Image brightness"
            />
          </label>
          <label class="rib-num-lbl" title="Contrast ({selectedImageState.contrast}%)">
            <span>◐</span>
            <input
              type="range"
              min="50"
              max="160"
              step="5"
              class="pic-rng"
              value={selectedImageState.contrast}
              oninput={(e) => onImageAdjust?.({ contrast: Number((e.currentTarget as HTMLInputElement).value) })}
              aria-label="Image contrast"
            />
          </label>
        </div>
        <div class="gr-row">
          <select
            class="gr-sel"
            value={selectedImageState.filter}
            onchange={(e) => onImageFilter?.((e.currentTarget as HTMLSelectElement).value as WordImageFilter)}
            title="Color filter"
            aria-label="Image color filter"
          >
            <option value="none">Color: Original</option>
            <option value="grayscale">Grayscale</option>
            <option value="sepia">Sepia</option>
            <option value="washout">Washout</option>
          </select>
          <button
            type="button"
            class="gr-btn gr-ic"
            onclick={() => onImageReset?.()}
            title="Reset picture adjustments, crop & rotation"
            aria-label="Reset picture"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M5 8a5.5 5.5 0 1 1 1.5 6.5M5 4.5V8h3.5" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Styles" priority={2} order={1}>
      <div class="pic-style-row" role="group" aria-label="Picture styles">
        {#each ([
          { id: 'none', label: 'Plain' },
          { id: 'rounded', label: 'Rounded' },
          { id: 'shadow', label: 'Shadow' },
          { id: 'glass', label: 'Glass' },
          { id: 'border', label: 'Border' }
        ] as const) as st (st.id)}
          <button
            type="button"
            class="pic-swatch sw-{st.id}"
            class:active={selectedImageState.imgStyle === st.id}
            onclick={() => onImageStyle?.(st.id)}
            title="{st.label} picture style"
          >
            <span class="pic-sw-box"></span>
            <small>{st.label}</small>
          </button>
        {/each}
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Arrange" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={selectedImageState.wrap}
            onchange={(e) => onImageWrap?.((e.currentTarget as HTMLSelectElement).value as WordImageWrapMode)}
            title="Wrap Text layout mode"
            aria-label="Wrap Text"
          >
            <option value="inline">In Line with Text</option>
            <option value="square_left">Square (Left)</option>
            <option value="square_right">Square (Right)</option>
            <option value="tight">Tight</option>
            <option value="through">Through</option>
            <option value="top_bottom">Top and Bottom</option>
            <option value="behind">Behind Text</option>
            <option value="in_front">In Front of Text</option>
          </select>
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageLayer?.('forward')} title="Bring Forward" aria-label="Bring Forward">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="3.5" width="8.5" height="8.5" rx="1.2" /><path d="M12 8h4.5v8.5H8V12" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageLayer?.('backward')} title="Send Backward" aria-label="Send Backward">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="8" y="8" width="8.5" height="8.5" rx="1.2" /><path d="M8 12H3.5V3.5H12V8" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageAlign?.('left')} title="Align Left" aria-label="Align Left">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 3.5v13M6.5 6.5h9M6.5 11.5h6" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageAlign?.('center')} title="Align Center" aria-label="Align Center">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5v13M5 6.5h10M6.5 11.5h7" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageAlign?.('right')} title="Align Right" aria-label="Align Right">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M16.5 3.5v13M4.5 6.5h9M7.5 11.5h6" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onImageRotate?.(90)} title="Rotate 90° clockwise" aria-label="Rotate 90 degrees">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M14.5 7.5A5 5 0 1 0 15 12M14.5 4v3.5H11" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={selectedImageState.flipH} onclick={() => onImageFlip?.('h')} title="Flip Horizontal" aria-label="Flip Horizontal">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M10 3.5v13M4 13.5l3.5-7v7zM16 13.5l-3.5-7v7z" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={selectedImageState.flipV} onclick={() => onImageFlip?.('v')} title="Flip Vertical" aria-label="Flip Vertical">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 10h13M6.5 4l7 3.5h-7zM6.5 16l7-3.5h-7z" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Size" priority={3} order={3}>
      <button type="button" class="gr-btn gr-split" onclick={() => onImageOpenCrop?.()} title="Crop image">
        <svg class="gr-svg-lg" viewBox="0 0 20 20"><path d="M6 3.5V14h10.5M3.5 6H14v10.5" /></svg>
        <span>Crop</span>
      </button>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel"
            value={selectedImageState.cropShape}
            onchange={(e) => onImageCropShape?.((e.currentTarget as HTMLSelectElement).value as WordImageCropShape)}
            title="Crop to Shape"
            aria-label="Crop to Shape"
          >
            <option value="rect">Shape: Rect</option>
            <option value="rounded">Rounded</option>
            <option value="circle">Circle / Oval</option>
            <option value="diamond">Diamond</option>
            <option value="hexagon">Hexagon</option>
            <option value="pill">Pill</option>
            <option value="triangle">Triangle</option>
          </select>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={selectedImageState.lockRatio}
            onclick={() => onImageDimensions?.({ lockRatio: !selectedImageState.lockRatio })}
            title={selectedImageState.lockRatio ? 'Aspect ratio locked (click to unlock)' : 'Aspect ratio unlocked (click to lock)'}
            aria-label="Lock aspect ratio"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="5" y="9" width="10" height="7" rx="1.5" /><path d="M7.5 9V6.5a2.5 2.5 0 0 1 5 0V9" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <label class="rib-num-lbl" title="Width (px)">
            <span>W</span>
            <input
              type="number"
              min="32"
              max="1600"
              step="10"
              class="gr-num"
              value={selectedImageState.widthPx}
              onchange={(e) => onImageDimensions?.({ widthPx: Number((e.currentTarget as HTMLInputElement).value) || 200 })}
              aria-label="Image width in pixels"
            />
          </label>
          <label class="rib-num-lbl" title="Height (px)">
            <span>H</span>
            <input
              type="number"
              min="32"
              max="1600"
              step="10"
              class="gr-num"
              value={selectedImageState.heightPx}
              onchange={(e) => onImageDimensions?.({ heightPx: Number((e.currentTarget as HTMLInputElement).value) || 150 })}
              aria-label="Image height in pixels"
            />
          </label>
        </div>
      </div>
    </GlassRibbonGroup>

  {:else}
    <!-- View (5 clean minimalist GlassRibbonGroup panels) -->
    <GlassRibbonGroup label="Views" priority={1} order={0}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={readMode} onclick={onToggleReadMode} title="Read Mode (distraction-free paged reader)" aria-label="Read Mode">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3 5.5c2.2-.8 4.8-.8 7 .5 2.2-1.3 4.8-1.3 7-.5v9.5c-2.2-.8-4.8-.8-7 .5-2.2-1.3-4.8-1.3-7-.5zM10 6v9.5" /></svg>
          </button>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={!readMode && !outlineViewOpen && docViewMode === 'print'}
            onclick={() => onDocViewMode?.('print')}
            title="Print Layout (paginated sheets)"
            aria-label="Print Layout"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="4.5" y="3" width="11" height="14" rx="1.5" /><path d="M7 7h6M7 10h6M7 13h4" /></svg>
          </button>
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={!readMode && !outlineViewOpen && docViewMode === 'web'}
            onclick={() => onDocViewMode?.('web')}
            title="Web Layout (fluid full-width canvas)"
            aria-label="Web Layout"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="6.5" /><path d="M3.5 10h13M10 3.5c2 2 2 11 0 13M10 3.5c-2 2-2 11 0 13" /></svg>
          </button>
        </div>
        <div class="gr-row">
          {#if onToggleOutlineView}
            <button type="button" class="gr-btn gr-ic" class:active={outlineViewOpen} onclick={onToggleOutlineView} title="Outline View (collapse & drag-reorder chapters)" aria-label="Outline View">
              <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5.5h12M7 10h9M10 14.5h6M4 10h.1M7 14.5h.1" /></svg>
            </button>
          {/if}
          <button
            type="button"
            class="gr-btn gr-ic"
            class:active={!readMode && !outlineViewOpen && docViewMode === 'draft'}
            onclick={() => onDocViewMode?.('draft')}
            title="Draft View (continuous flow without page gaps)"
            aria-label="Draft View"
          >
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M4 5h12M4 8.5h12M4 12h10M4 15.5h8" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Immersive" priority={2} order={1}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={focusMode} onclick={onToggleFocus} title="Focus Mode (hide sidebars & ribbon; Esc exits)" aria-label="Focus Mode">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 7V3.5H7M13 3.5h3.5V7M16.5 13v3.5H13M7 16.5H3.5V13" /></svg>
          </button>
          {#if onToggleImmersiveReader}
            <button
              type="button"
              class="gr-btn gr-ic"
              class:active={immersiveReaderOpen}
              onclick={onToggleImmersiveReader}
              title="Immersive Reader (line-focus mask, adjustable spacing & offline Read Aloud)"
              aria-label="Immersive Reader"
            >
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4.5" width="14" height="11" rx="1.8" /><path d="M5.5 10h9M6.5 7.5h7M6.5 12.5h5" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Page Flow" priority={2} order={2}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={viewLayout === 'single'} onclick={() => onViewLayout('single')} title="Vertical page flow" aria-label="Vertical Page Flow">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="6" y="3" width="8" height="6" rx="1" /><rect x="6" y="11" width="8" height="6" rx="1" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={viewLayout === 'side_by_side'} onclick={() => onViewLayout('side_by_side')} title="Side to Side (2-page horizontal spread)" aria-label="Side to Side Page Flow">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4.5" width="6" height="11" rx="1" /><rect x="11" y="4.5" width="6" height="11" rx="1" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Show" priority={3} order={3}>
      <div class="gr-rows">
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={showRuler} onclick={onToggleRuler} title="Toggle Rulers" aria-label="Toggle Rulers">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="7" width="14" height="6" rx="1" /><path d="M6.5 7v2.5M10 7v3.5M13.5 7v2.5" /></svg>
          </button>
          {#if onToggleGridlines}
            <button type="button" class="gr-btn gr-ic" class:active={showGridlines} onclick={onToggleGridlines} title="Toggle Gridlines overlay" aria-label="Toggle Gridlines">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="3.5" width="13" height="13" rx="1" /><path d="M3.5 8h13M3.5 12h13M8 3.5v13M12 3.5v13" /></svg>
            </button>
          {/if}
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" class:active={leftSidebarOpen} onclick={onToggleLeftSidebar} title="Toggle Navigation Pane (Docs & Outline)" aria-label="Toggle Navigation Pane">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><path d="M7.5 4v12" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" class:active={rightInspectorOpen} onclick={onToggleRightInspector} title="Toggle Inspector Drawer" aria-label="Toggle Inspector">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" /><path d="M12.5 4v12" /></svg>
          </button>
        </div>
      </div>
    </GlassRibbonGroup>

    <GlassRibbonGroup label="Zoom & Window" priority={3} order={4}>
      <div class="gr-rows">
        <div class="gr-row">
          <select
            class="gr-sel ins-sel"
            value={String(zoom)}
            onchange={(e) => onZoomChange?.(Number((e.currentTarget as HTMLSelectElement).value) || 100)}
            title="Zoom level"
            aria-label="Zoom level"
          >
            <option value="50">50%</option>
            <option value="75">75%</option>
            <option value="90">90%</option>
            <option value="100">100%</option>
            <option value="125">125%</option>
            <option value="150">150%</option>
            <option value="200">200%</option>
          </select>
          <button type="button" class="gr-btn gr-ic" onclick={() => onZoomPreset?.('100')} title="Zoom to 100%" aria-label="100 percent zoom">
            <span class="glyph-txt" style="font-size:10px;">100</span>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onZoomPreset?.('one_page')} title="Fit One Page" aria-label="Fit One Page">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="6" y="3.5" width="8" height="13" rx="1.2" /></svg>
          </button>
        </div>
        <div class="gr-row">
          <button type="button" class="gr-btn gr-ic" onclick={() => onZoomPreset?.('multi_page')} title="Multiple Pages" aria-label="Multiple Pages">
            <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="4.5" width="5.5" height="11" rx="1" /><rect x="11" y="4.5" width="5.5" height="11" rx="1" /></svg>
          </button>
          <button type="button" class="gr-btn gr-ic" onclick={() => onZoomPreset?.('page_width')} title="Fit Page Width" aria-label="Fit Page Width">
            <svg class="gr-svg" viewBox="0 0 20 20"><path d="M3.5 10h13M6 7.5L3.5 10 6 12.5M14 7.5l2.5 2.5-2.5 2.5" /></svg>
          </button>
          {#if onToggleSplitView}
            <button type="button" class="gr-btn gr-ic" class:active={splitViewOpen} onclick={onToggleSplitView} title="Split Window (independent top/bottom scroll)" aria-label="Split Window">
              <svg class="gr-svg" viewBox="0 0 20 20"><rect x="3.5" y="3.5" width="13" height="13" rx="1.5" /><path d="M3.5 10h13" /></svg>
            </button>
          {/if}
        </div>
      </div>
    </GlassRibbonGroup>
  {/if}

  {#snippet belowDeck()}
    {#if effectiveTab === 'file'}
      <TemplateGalleryStrip
        mode="word"
        bind:expanded={fileNewExpanded}
        onSelectWord={onSelectGalleryTemplate}
      />
    {/if}
  {/snippet}
</GlassRibbonShell>

<style>
  .glyph-txt {
    font-size: 12.5px;
    line-height: 1;
  }
  .glyph-sub {
    font-size: 11px;
    line-height: 1;
  }
  .sz-sel {
    width: 60px;
  }
  .ls-sel {
    width: 58px;
  }
  .wm-inp {
    width: 132px;
  }
  .rib-num-lbl {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .rib-num-lbl :global(.gr-num) {
    width: 48px;
  }

  /* 2-row compact Styles Gallery (borderless at rest, frosts on hover/active) */
  .styles-grid {
    display: grid;
    grid-template-columns: repeat(4, auto);
    grid-template-rows: repeat(2, 26px);
    gap: 3px;
    align-items: center;
  }
  .style-chip {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    height: 26px;
    padding: 0 8px;
    border-radius: 6px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    white-space: nowrap;
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease;
  }
  .style-chip:hover {
    background: rgba(var(--accent-rgb), 0.13);
    border-color: rgba(var(--accent-rgb), 0.24);
  }
  .style-chip.active {
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.2);
    border-color: rgba(var(--brand-rgb, 255, 122, 61), 0.55);
  }
  .style-chip.customized::after {
    content: '';
    position: absolute;
    top: 3px;
    right: 3px;
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: var(--brand);
  }
  .st-prev {
    font-size: 11px;
    line-height: 1;
  }
  .st-prev.h1 {
    font-weight: 700;
    color: var(--accent);
    font-size: 12px;
  }
  .st-prev.h2 {
    font-weight: 600;
    font-size: 11.5px;
  }
  .st-prev.h3 {
    font-weight: 600;
    font-size: 10.5px;
    opacity: 0.9;
  }
  .st-prev.ttl {
    font-weight: 700;
    letter-spacing: 0.03em;
  }
  .st-prev.qt {
    font-style: italic;
    color: var(--muted);
  }
  .st-prev.tight {
    font-size: 10.5px;
    color: var(--muted);
  }

  .sec-pill {
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 600;
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.18);
    color: var(--brand);
    border: 0.65px solid rgba(var(--brand-rgb, 255, 122, 61), 0.4);
    white-space: nowrap;
  }

  .pic-rng {
    width: 62px;
    height: 4px;
    accent-color: var(--brand);
    cursor: pointer;
  }
  .pic-style-row {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .pic-swatch {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    padding: 4px 6px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease;
  }
  .pic-swatch:hover {
    background: rgba(var(--accent-rgb), 0.13);
    border-color: rgba(var(--accent-rgb), 0.24);
  }
  .pic-swatch.active {
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.2);
    border-color: rgba(var(--brand-rgb, 255, 122, 61), 0.55);
  }
  .pic-swatch small {
    font-size: 9px;
    color: var(--muted);
    line-height: 1;
  }
  .pic-sw-box {
    width: 28px;
    height: 20px;
    background: linear-gradient(135deg, rgba(var(--accent-rgb), 0.36), rgba(var(--brand-rgb, 255, 122, 61), 0.3));
    border: 1px solid rgba(var(--accent-rgb), 0.35);
    display: block;
  }
  .pic-swatch.sw-rounded .pic-sw-box {
    border-radius: 6px;
  }
  .pic-swatch.sw-shadow .pic-sw-box {
    border-radius: 4px;
    box-shadow: 0 3px 8px rgba(0, 0, 0, 0.38);
  }
  .pic-swatch.sw-glass .pic-sw-box {
    border-radius: 6px;
    border: 1.5px solid rgba(255, 255, 255, 0.55);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.65);
  }
  .pic-swatch.sw-border .pic-sw-box {
    border: 2px solid var(--ink);
  }
  .ins-sel {
    max-width: 86px;
    padding: 2px 5px;
    font-size: 10.5px;
  }
</style>

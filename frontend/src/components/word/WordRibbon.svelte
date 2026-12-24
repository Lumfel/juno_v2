<script lang="ts">
  import ColorPalettePicker from '../shared/ColorPalettePicker.svelte';
  import FontFamilyPicker from '../shared/FontFamilyPicker.svelte';
  import TemplateGalleryStrip, { type WordGalleryTemplate } from '../shared/TemplateGalleryStrip.svelte';
  import type {
    DialectCode,
    DocCustomMargins,
    DocLineSpacing,
    DocMargins,
    DocOrientation,
    DocPageSize,
    DocPaperStyle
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

  interface Props {
    ribbonTab: WordRibbonTab;
    fontFamily: string;
    fontSize: string;
    blockStyle: string;
    textColor: string;
    highlightColor: string;
    formatPainterActive: boolean;
    inTable: boolean;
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
    autoHyphenation: boolean;
    trackChangesOn: boolean;
    trackedChangeCount: number;
    dialect: DialectCode;
    showRuler: boolean;
    viewLayout: 'single' | 'side_by_side';
    focusMode: boolean;
    leftSidebarOpen: boolean;
    rightInspectorOpen: boolean;
    onTabChange: (t: WordRibbonTab) => void;
    onNewDoc: () => void;
    onSelectGalleryTemplate: (tpl: WordGalleryTemplate) => void;
    onOpenTemplates: () => void;
    onImportFile: () => void;
    onExport: (fmt: 'docx' | 'md' | 'html' | 'pdf') => void;
    onSaveNow: () => void;
    onOpenVersions: () => void;
    onExec: (cmd: string, val?: string) => void;
    onFontFamily: (f: string) => void;
    onFontSize: (s: string) => void;
    onApplyStylePreset: (preset: 'normal' | 'no_spacing' | 'h1' | 'h2' | 'title' | 'quote') => void;
    onTextColor: (c: string) => void;
    onHighlightColor: (c: string) => void;
    onFormatPainter: () => void;
    onOpenFindReplace: () => void;
    onOpenGoToPage: () => void;
    onOpenTablePicker: (e: MouseEvent) => void;
    onTableStyle: (s: 'minimal' | 'striped' | 'executive') => void;
    onTableRowAdd: () => void;
    onTableColAdd: () => void;
    onTableRowDel: () => void;
    onTableMergeRight: () => void;
    onTableSplitCell: () => void;
    onTableCellFill: (hex: string) => void;
    onTableDelete: () => void;
    onUploadImage: () => void;
    onOpenGallery: () => void;
    onOpenShapeBar: () => void;
    onOpenChartBar: () => void;
    onOpenEquationBar: () => void;
    onOpenCodeBar?: () => void;
    onOpenIconPicker?: () => void;
    onOpenQuickInsert?: () => void;
    onToggleDropCap: () => void;
    onOpenBookmarkBar: () => void;
    onOpenCrossRefBar: () => void;
    onOpenCoverPageBar: () => void;
    onOpenDateTimeBar: () => void;
    onInsertTextBox: () => void;
    onToggleFormattingMarks: () => void;
    onPageBorder: (b: 'none' | 'box' | 'shadow' | 'hairline') => void;
    onToggleLineNumbers: () => void;
    onToggleReadMode: () => void;
    onOpenLink: () => void;
    onInsertPageBreak: () => void;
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
    onRefreshToc?: () => void;
    onOpenFootnote: () => void;
    onOpenEndnote: () => void;
    onOpenCitations: () => void;
    onDialect: (d: DialectCode) => void;
    onRunProofread: () => void;
    onToggleTrackChanges: () => void;
    onAcceptAllChanges: () => void;
    onRejectAllChanges: () => void;
    onOpenComment: () => void;
    onOpenDictionary: () => void;
    onOpenTranslate: () => void;
    onDictate?: () => void;
    onReadAloud?: () => void;
    onAskAi: () => void;
    onToggleRuler: () => void;
    onViewLayout: (v: 'single' | 'side_by_side') => void;
    onToggleFocus: () => void;
    onToggleLeftSidebar: () => void;
    onToggleRightInspector: () => void;
  }

  let {
    ribbonTab,
    fontFamily,
    fontSize,
    blockStyle,
    textColor,
    highlightColor,
    formatPainterActive,
    inTable,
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
    autoHyphenation,
    trackChangesOn,
    trackedChangeCount,
    dialect,
    showRuler,
    viewLayout,
    focusMode,
    leftSidebarOpen,
    rightInspectorOpen,
    onTabChange,
    onNewDoc,
    onSelectGalleryTemplate,
    onOpenTemplates,
    onImportFile,
    onExport,
    onSaveNow,
    onOpenVersions,
    onExec,
    onFontFamily,
    onFontSize,
    onApplyStylePreset,
    onTextColor,
    onHighlightColor,
    onFormatPainter,
    onOpenFindReplace,
    onOpenGoToPage,
    onOpenTablePicker,
    onTableStyle,
    onTableRowAdd,
    onTableColAdd,
    onTableRowDel,
    onTableMergeRight,
    onTableSplitCell,
    onTableCellFill,
    onTableDelete,
    onUploadImage,
    onOpenGallery,
    onOpenShapeBar,
    onOpenChartBar,
    onOpenEquationBar,
    onOpenCodeBar,
    onOpenIconPicker,
    onOpenQuickInsert,
    onToggleDropCap,
    onOpenBookmarkBar,
    onOpenCrossRefBar,
    onOpenCoverPageBar,
    onOpenDateTimeBar,
    onInsertTextBox,
    onToggleFormattingMarks,
    onPageBorder,
    onToggleLineNumbers,
    onToggleReadMode,
    onOpenLink,
    onInsertPageBreak,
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
    onRefreshToc,
    onOpenFootnote,
    onOpenEndnote,
    onOpenCitations,
    onDialect,
    onRunProofread,
    onToggleTrackChanges,
    onAcceptAllChanges,
    onRejectAllChanges,
    onOpenComment,
    onOpenDictionary,
    onOpenTranslate,
    onDictate,
    onReadAloud,
    onAskAi,
    onToggleRuler,
    onViewLayout,
    onToggleFocus,
    onToggleLeftSidebar,
    onToggleRightInspector
  }: Props = $props();

  const TABS: Array<{ id: WordRibbonTab; label: string }> = [
    { id: 'file', label: 'File' },
    { id: 'home', label: 'Home' },
    { id: 'insert', label: 'Insert' },
    { id: 'design', label: 'Design' },
    { id: 'layout', label: 'Layout' },
    { id: 'references', label: 'References' },
    { id: 'review', label: 'Review' },
    { id: 'view', label: 'View' }
  ];

  let fileNewExpanded = $state(true);
</script>

<div class="word-ribbon hairline-b no-print">
  <!-- Ribbon Tabs Strip -->
  <div class="rib-tabbar hairline-b" role="tablist" aria-label="Word Ribbon Tabs">
    {#each TABS as t}
      <button
        type="button"
        role="tab"
        aria-selected={ribbonTab === t.id}
        class="rib-tab"
        class:active={ribbonTab === t.id}
        onclick={() => onTabChange(t.id)}
      >
        {t.label}
      </button>
    {/each}
  </div>

  <!-- Active Ribbon Commands Row -->
  <div class="rib-band">
    {#if ribbonTab === 'file'}
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onNewDoc} title="New blank document">New</button>
        <button type="button" class="rb inner-fill" onclick={onOpenTemplates} title="Choose a template">Templates</button>
        <button type="button" class="rb inner-fill" onclick={onImportFile} title="Import .docx, .md, or .txt">Import</button>
        <button type="button" class="rb inner-fill" onclick={onSaveNow} title="Save to SQLite (Ctrl+S)">Save</button>
        <button type="button" class="rb inner-fill" onclick={onOpenVersions} title="Saved version checkpoints">History</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={() => onExport('docx')} title="Export Microsoft Word .docx">.docx</button>
        <button type="button" class="rb inner-fill" onclick={() => onExport('pdf')} title="Print or Save PDF (Ctrl+P)">PDF / Print</button>
        <button type="button" class="rb inner-fill" onclick={() => onExport('md')} title="Export Markdown .md">.md</button>
        <button type="button" class="rb inner-fill" onclick={() => onExport('html')} title="Export standalone HTML">.html</button>
      </div>

    {:else if ribbonTab === 'home'}
      <!-- Clipboard -->
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('undo')} title="Undo (Ctrl+Z)" aria-label="Undo">↶</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('redo')} title="Redo (Ctrl+Y)" aria-label="Redo">↷</button>
        <button
          type="button"
          class="rb ic inner-fill"
          class:active={formatPainterActive}
          onclick={onFormatPainter}
          title="Format Painter (Ctrl+Shift+C)"
          aria-label="Format Painter"
        >🖌</button>
      </div>
      <span class="rib-div"></span>

      <!-- Font -->
      <div class="rib-grp">
        <FontFamilyPicker
          value={fontFamily}
          title="System font family"
          onChange={(fam) => onFontFamily(fam)}
        />
        <select
          class="rsel inner-fill sz-sel"
          value={fontSize}
          onchange={(e) => onFontSize((e.currentTarget as HTMLSelectElement).value)}
          title="Font size"
          aria-label="Font size"
        >
          {#each ['10pt', '11pt', '12pt', '14pt', '16pt', '18pt', '24pt', '32pt'] as sz}
            <option value={sz}>{sz}</option>
          {/each}
        </select>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('bold')} title="Bold (Ctrl+B)" aria-label="Bold"><strong>B</strong></button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('italic')} title="Italic (Ctrl+I)" aria-label="Italic"><em>I</em></button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('underline')} title="Underline (Ctrl+U)" aria-label="Underline"><u>U</u></button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('strikeThrough')} title="Strikethrough" aria-label="Strikethrough"><s>S</s></button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('subscript')} title="Subscript" aria-label="Subscript">x<sub>2</sub></button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('superscript')} title="Superscript" aria-label="Superscript">x<sup>2</sup></button>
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
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('removeFormat')} title="Clear formatting" aria-label="Clear formatting">Tx</button>
      </div>
      <span class="rib-div"></span>

      <!-- Paragraph -->
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('justifyLeft')} title="Align Left" aria-label="Align Left">≡</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('justifyCenter')} title="Center" aria-label="Align Center">≣</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('justifyRight')} title="Align Right" aria-label="Align Right">⫤</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('justifyFull')} title="Justify" aria-label="Justify">▤</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('insertUnorderedList')} title="Bullets" aria-label="Bulleted list">•≡</button>
        <button type="button" class="rb ic inner-fill" onclick={() => onExec('insertOrderedList')} title="Numbering" aria-label="Numbered list">1.</button>
        <select
          class="rsel inner-fill"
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
          class="rb ic inner-fill"
          class:active={showFormattingMarks}
          onclick={onToggleFormattingMarks}
          title="Show/Hide Formatting Marks (¶)"
          aria-label="Show or hide formatting marks"
        >¶</button>
      </div>
      <span class="rib-div"></span>

      <!-- Visual Styles Gallery -->
      <div class="rib-grp styles-gal" role="group" aria-label="Styles Gallery">
        <button type="button" class="style-chip inner-fill" class:active={blockStyle === 'P'} onclick={() => onApplyStylePreset('normal')} title="Normal paragraph style">
          <span class="st-prev">AaBb</span><small>Normal</small>
        </button>
        <button type="button" class="style-chip inner-fill" onclick={() => onApplyStylePreset('no_spacing')} title="No Spacing paragraph style">
          <span class="st-prev tight">AaBb</span><small>No Space</small>
        </button>
        <button type="button" class="style-chip inner-fill" class:active={blockStyle === 'H1'} onclick={() => onApplyStylePreset('h1')} title="Heading 1">
          <span class="st-prev h1">AaBb</span><small>Heading 1</small>
        </button>
        <button type="button" class="style-chip inner-fill" class:active={blockStyle === 'H2'} onclick={() => onApplyStylePreset('h2')} title="Heading 2">
          <span class="st-prev h2">AaBb</span><small>Heading 2</small>
        </button>
        <button type="button" class="style-chip inner-fill" onclick={() => onApplyStylePreset('title')} title="Document Title">
          <span class="st-prev ttl">Title</span><small>Title</small>
        </button>
        <button type="button" class="style-chip inner-fill" class:active={blockStyle === 'BLOCKQUOTE'} onclick={() => onApplyStylePreset('quote')} title="Quote block">
          <span class="st-prev qt">“Aa”</span><small>Quote</small>
        </button>
      </div>
      <span class="rib-div"></span>

      <!-- Editing & Voice -->
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={onOpenFindReplace} title="Find & Replace (Ctrl+H)" aria-label="Find and Replace">⌕</button>
        <button type="button" class="rb ic inner-fill" onclick={onOpenGoToPage} title="Go to Page (Ctrl+G)" aria-label="Go to Page">↦</button>
        {#if onDictate}
          <button type="button" class="rb inner-fill" onclick={onDictate} title="Dictate directly at cursor (offline faster-whisper CPU · Ctrl+Shift+M)">🎙 Dictate</button>
        {/if}
        {#if onReadAloud}
          <button type="button" class="rb inner-fill" onclick={onReadAloud} title="Read selection or document aloud (offline TTS + prosody)">🔊 Read Aloud</button>
        {/if}
      </div>

    {:else if ribbonTab === 'insert'}
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onOpenCoverPageBar} title="Insert Cover Page preset (Minimal, Executive, Academic)">Cover Page ▾</button>
        <button type="button" class="rb inner-fill" onclick={onInsertPageBreak} title="Insert manual page break (Ctrl+Enter)">Page Break</button>
        <button type="button" class="rb inner-fill" onclick={onInsertTextBox} title="Insert Floating Text Box">Text Box</button>
        <button type="button" class="rb inner-fill" onclick={onOpenTablePicker} title="Insert table">Table ▾</button>
        <button type="button" class="rb inner-fill" onclick={onUploadImage} title="Upload local image">Image</button>
        <button type="button" class="rb inner-fill" onclick={onOpenGallery} title="Insert from Juno Gallery">Juno Gallery</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        {#if onEditHeader}
          <button type="button" class="rb inner-fill" onclick={onEditHeader} title="Edit page Header (or double-click top margin)">Header</button>
        {/if}
        {#if onEditFooter}
          <button type="button" class="rb inner-fill" onclick={onEditFooter} title="Edit page Footer (or double-click bottom margin)">Footer</button>
        {/if}
        <button
          type="button"
          class="rb inner-fill"
          class:active={showPageNumbers}
          onclick={onTogglePageNumbers}
          title="Toggle Page Numbers"
        >
          Page #
        </button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onOpenShapeBar} title="Insert SVG vector shape (Rect, Rounded, Arrow, Line, Callout)">Shape ▾</button>
        {#if onOpenIconPicker}
          <button type="button" class="rb inner-fill" onclick={onOpenIconPicker} title="Insert crisp offline SVG icon">SVG Icon</button>
        {/if}
        {#if onOpenCodeBar}
          <button type="button" class="rb inner-fill" onclick={onOpenCodeBar} title="Insert styled monospace Code Block">&lt;/&gt; Code</button>
        {/if}
        <button type="button" class="rb inner-fill" onclick={onOpenChartBar} title="Insert inline Bar or Line chart from table data">Chart ▾</button>
        <button type="button" class="rb inner-fill" onclick={onOpenEquationBar} title="Insert math / Unicode equation block">Equation</button>
        <button type="button" class="rb inner-fill" onclick={onToggleDropCap} title="Toggle Drop Cap on current paragraph">Drop Cap</button>
        <button type="button" class="rb inner-fill" onclick={onOpenDateTimeBar} title="Insert current Date & Time">Date &amp; Time</button>
        {#if onOpenQuickInsert}
          <button type="button" class="rb inner-fill" onclick={onOpenQuickInsert} title="Open Quick Insert palette (type / or Ctrl+/)">/ Insert</button>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={onOpenBookmarkBar} title="Insert or jump to internal Bookmark" aria-label="Bookmarks">🔖</button>
        <button type="button" class="rb ic inner-fill" onclick={onOpenLink} title="Insert hyperlink (Ctrl+K)" aria-label="Insert hyperlink">🔗</button>
        <button type="button" class="rb ic inner-fill" onclick={onInsertChecklist} title="Insert checklist" aria-label="Insert checklist">☑</button>
        <button type="button" class="rb ic inner-fill" onclick={onInsertCallout} title="Insert callout box" aria-label="Insert callout box">❝</button>
        <button type="button" class="rb ic inner-fill" onclick={onInsertRule} title="Insert horizontal divider" aria-label="Insert divider">—</button>
        <button type="button" class="rb ic inner-fill" onclick={onOpenSymbols} title="Insert symbol" aria-label="Insert symbol">Ω</button>
      </div>
      {#if inTable}
        <span class="rib-div"></span>
        <div class="rib-grp">
          <select
            class="rsel inner-fill"
            value={tableStyle}
            onchange={(e) => onTableStyle((e.currentTarget as HTMLSelectElement).value as 'minimal' | 'striped' | 'executive')}
            title="Table style preset"
            aria-label="Table style preset"
          >
            <option value="minimal">Minimal</option>
            <option value="striped">Striped</option>
            <option value="executive">Executive</option>
          </select>
          <button type="button" class="rb inner-fill" onclick={onTableRowAdd} title="Add table row">+Row</button>
          <button type="button" class="rb inner-fill" onclick={onTableColAdd} title="Add table column">+Col</button>
          <button type="button" class="rb inner-fill" onclick={onTableRowDel} title="Delete current row">−Row</button>
          <button type="button" class="rb ic inner-fill" onclick={onTableMergeRight} title="Merge cell with right neighbor" aria-label="Merge cell right">◫</button>
          <button type="button" class="rb ic inner-fill" onclick={onTableSplitCell} title="Split merged cell" aria-label="Split cell">⊞</button>
          <ColorPalettePicker
            value="#e2e8f0"
            variant="swatch"
            title="Table cell background fill"
            allowClear={true}
            onChange={(hex) => onTableCellFill(hex)}
            onClear={() => onTableCellFill('')}
          />
          <button type="button" class="rb inner-fill del" onclick={onTableDelete} title="Delete table">×Table</button>
        </div>
      {/if}

    {:else if ribbonTab === 'design'}
      <div class="rib-grp">
        <select
          class="rsel inner-fill"
          value={paperStyle}
          onchange={(e) => onPaperStyle((e.currentTarget as HTMLSelectElement).value as DocPaperStyle)}
          title="Paper appearance"
          aria-label="Paper appearance"
        >
          <option value="print_white">Print White</option>
          <option value="sepia">Warm Sepia</option>
          <option value="dark">Night Dark</option>
        </select>
        <ColorPalettePicker
          value={pageColor}
          variant="swatch"
          label="Page"
          title="Page background color palettes"
          onChange={(hex) => onPageColor(hex)}
        />
        <input
          type="text"
          class="rinp inner-fill"
          value={watermarkText}
          oninput={(e) => onWatermark((e.currentTarget as HTMLInputElement).value)}
          placeholder="Watermark…"
          title="Page watermark text"
          aria-label="Page watermark"
        />
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <select
          class="rsel inner-fill"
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
        <select
          class="rsel inner-fill"
          value={tableStyle}
          onchange={(e) => onTableStyle((e.currentTarget as HTMLSelectElement).value as 'minimal' | 'striped' | 'executive')}
          title="Document table style preset"
          aria-label="Document table style"
        >
          <option value="minimal">Minimal</option>
          <option value="striped">Striped</option>
          <option value="executive">Executive</option>
        </select>
      </div>

    {:else if ribbonTab === 'layout'}
      <div class="rib-grp">
        <select
          class="rsel inner-fill"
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
          class="rsel inner-fill"
          value={orientation}
          onchange={(e) => onOrientation((e.currentTarget as HTMLSelectElement).value as DocOrientation)}
          title="Page orientation"
          aria-label="Page orientation"
        >
          <option value="portrait">Portrait</option>
          <option value="landscape">Landscape</option>
        </select>
        <select
          class="rsel inner-fill"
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
          <input type="number" step="0.1" min="0.25" max="2.5" class="rnum inner-fill" value={customMargins.top_in} oninput={(e) => onCustomMargins({ ...customMargins, top_in: Number((e.currentTarget as HTMLInputElement).value) })} title="Top margin (in)" aria-label="Top margin in inches" />
          <input type="number" step="0.1" min="0.25" max="2.5" class="rnum inner-fill" value={customMargins.left_in} oninput={(e) => onCustomMargins({ ...customMargins, left_in: Number((e.currentTarget as HTMLInputElement).value) })} title="Left margin (in)" aria-label="Left margin in inches" />
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <select
          class="rsel inner-fill"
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
          class="rsel inner-fill"
          value={String(paraSpaceAfterPx)}
          onchange={(e) => onParaSpaceAfter(Number((e.currentTarget as HTMLSelectElement).value))}
          title="Paragraph spacing after"
          aria-label="Paragraph spacing after"
        >
          <option value="0">0pt</option>
          <option value="8">6pt</option>
          <option value="14">10pt</option>
          <option value="22">16pt</option>
        </select>
        <button
          type="button"
          class="rb inner-fill"
          class:active={autoHyphenation}
          onclick={onToggleHyphenation}
          title="Toggle automatic word hyphenation across lines"
        >
          Hyphenate
        </button>
        <button
          type="button"
          class="rb inner-fill"
          class:active={showLineNumbers}
          onclick={onToggleLineNumbers}
          title="Toggle margin Line Numbers"
        >
          Line #
        </button>
      </div>

    {:else if ribbonTab === 'references'}
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onInsertToc} title="Insert Auto Table of Contents from H1/H2/H3 headings">TOC</button>
        {#if onRefreshToc}
          <button type="button" class="rb inner-fill" onclick={onRefreshToc} title="Refresh existing Table of Contents from current headings">↻ Refresh TOC</button>
        {/if}
        <button type="button" class="rb inner-fill" onclick={onOpenFootnote} title="Insert footnote">Footnote</button>
        <button type="button" class="rb inner-fill" onclick={onOpenEndnote} title="Insert endnote (Roman numeral)">Endnote</button>
        <button type="button" class="rb inner-fill" onclick={onOpenBookmarkBar} title="Insert or jump to internal Bookmark">Bookmark</button>
        <button type="button" class="rb inner-fill" onclick={onOpenCrossRefBar} title="Insert jumpable Cross-Reference to a heading or figure">Cross-Ref</button>
        <button type="button" class="rb inner-fill" onclick={onOpenCitations} title="Offline APA / MLA / IEEE Citations & Bibliography">Citations</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <input
          type="text"
          class="rinp inner-fill"
          value={headerText}
          oninput={(e) => onHeaderText((e.currentTarget as HTMLInputElement).value)}
          placeholder="Header…"
          title="Running page header"
          aria-label="Running header"
        />
        <input
          type="text"
          class="rinp inner-fill"
          value={footerText}
          oninput={(e) => onFooterText((e.currentTarget as HTMLInputElement).value)}
          placeholder="Footer…"
          title="Running page footer"
          aria-label="Running footer"
        />
        <button
          type="button"
          class="rb ic inner-fill"
          class:active={showPageNumbers}
          onclick={onTogglePageNumbers}
          title="Toggle per-page numbers"
          aria-label="Toggle page numbers"
        >
          #
        </button>
      </div>

    {:else if ribbonTab === 'review'}
      <div class="rib-grp">
        <select
          class="rsel inner-fill"
          value={dialect}
          onchange={(e) => onDialect((e.currentTarget as HTMLSelectElement).value as DialectCode)}
          title="Proofing dialect"
          aria-label="Proofing dialect"
        >
          <option value="en-US">en-US</option>
          <option value="en-GB">en-GB</option>
        </select>
        <button type="button" class="rb inner-fill" onclick={onRunProofread} title="Run proofreading">Proofread</button>
        <button type="button" class="rb inner-fill" onclick={onOpenDictionary} title="Open Dictionary">Dictionary</button>
        <button type="button" class="rb inner-fill" onclick={onOpenTranslate} title="Open Translator">Translate</button>
        {#if onReadAloud}
          <button type="button" class="rb inner-fill" onclick={onReadAloud} title="Read selection or document aloud offline">🔊 Read Aloud</button>
        {/if}
        {#if onDictate}
          <button type="button" class="rb inner-fill" onclick={onDictate} title="Dictate to cursor offline">🎙 Dictate</button>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button
          type="button"
          class="rb inner-fill"
          class:active={trackChangesOn}
          onclick={onToggleTrackChanges}
          title="Track inline insertions and deletions with Accept/Reject"
        >
          Track Changes{trackedChangeCount > 0 ? ` (${trackedChangeCount})` : ''}
        </button>
        {#if trackedChangeCount > 0}
          <button type="button" class="rb inner-fill" onclick={onAcceptAllChanges} title="Accept all tracked insertions and deletions">✓ Accept All</button>
          <button type="button" class="rb inner-fill del" onclick={onRejectAllChanges} title="Reject all tracked insertions and deletions">× Reject All</button>
        {/if}
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={onOpenComment} title="Add comment on selection" aria-label="Add comment">💬</button>
        <button type="button" class="rb ic inner-fill" onclick={onOpenFindReplace} title="Find & Replace (Ctrl+H)" aria-label="Find and Replace">⌕</button>
        <button type="button" class="rb inner-fill" onclick={onAskAi} title="Optional: send excerpt to Juno Chat">Ask AI →</button>
      </div>

    {:else}
      <!-- View -->
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" class:active={readMode} onclick={onToggleReadMode} title="Distraction-free full-screen Read Mode">📖 Read Mode</button>
        <button type="button" class="rb ic inner-fill" class:active={viewLayout === 'single'} onclick={() => onViewLayout('single')} title="Print Layout (Single Page)" aria-label="Single Page">▭</button>
        <button type="button" class="rb ic inner-fill" class:active={viewLayout === 'side_by_side'} onclick={() => onViewLayout('side_by_side')} title="Side-by-Side (2-Page Spread)" aria-label="Side by Side">▯▯</button>
        <button type="button" class="rb ic inner-fill" class:active={focusMode} onclick={onToggleFocus} title="Focus Mode" aria-label="Focus Mode">⛶</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" class:active={showRuler} onclick={onToggleRuler} title="Toggle Horizontal & Vertical Rulers">Rulers</button>
        <button type="button" class="rb inner-fill" class:active={leftSidebarOpen} onclick={onToggleLeftSidebar} title="Toggle Documents & Outline Pane">Navigation</button>
        <button type="button" class="rb inner-fill" class:active={rightInspectorOpen} onclick={onToggleRightInspector} title="Toggle Proofing & Inspector Drawer">Inspector</button>
      </div>
    {/if}
  </div>

  {#if ribbonTab === 'file'}
    <TemplateGalleryStrip
      mode="word"
      bind:expanded={fileNewExpanded}
      onSelectWord={onSelectGalleryTemplate}
    />
  {/if}
</div>

<style>
  .word-ribbon {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
  }
  .rib-tabbar {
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
  .rib-band {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 10px;
    overflow-x: auto;
    min-height: 44px;
  }
  .rib-grp {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .rib-div {
    width: 1px;
    height: 24px;
    background: rgba(var(--accent-rgb), 0.2);
    flex-shrink: 0;
  }
  .rb {
    padding: 4px 9px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    white-space: nowrap;
  }
  .rb.ic {
    min-width: 28px;
    padding: 4px 6px;
    text-align: center;
  }
  .rb.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .rb.del {
    color: var(--danger-soft, #fca5a5);
  }
  .rsel,
  .rinp,
  .rnum {
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .sz-sel {
    width: 62px;
  }
  .rinp {
    width: 145px;
  }
  .rnum {
    width: 54px;
  }
  .styles-gal {
    gap: 5px;
  }
  .style-chip {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 2px 8px;
    border-radius: 7px;
    min-width: 54px;
    height: 34px;
    color: var(--ink);
    line-height: 1.05;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .style-chip.active {
    box-shadow: inset 0 0 0 1.5px var(--brand);
  }
  .style-chip small {
    font-size: 9px;
    color: var(--muted);
  }
  .st-prev {
    font-size: 11.5px;
  }
  .st-prev.h1 {
    font-weight: 700;
    color: var(--accent);
    font-size: 12.5px;
  }
  .st-prev.h2 {
    font-weight: 600;
    font-size: 11.5px;
  }
  .st-prev.ttl {
    font-weight: 700;
    letter-spacing: 0.04em;
  }
  .st-prev.qt {
    font-style: italic;
    color: var(--muted);
  }
</style>

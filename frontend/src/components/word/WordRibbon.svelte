<script lang="ts">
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
    dialect: DialectCode;
    showRuler: boolean;
    viewLayout: 'single' | 'side_by_side';
    focusMode: boolean;
    leftSidebarOpen: boolean;
    rightInspectorOpen: boolean;
    onTabChange: (t: WordRibbonTab) => void;
    onNewDoc: () => void;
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
    onOpenTablePicker: (e: MouseEvent) => void;
    onTableStyle: (s: 'minimal' | 'striped' | 'executive') => void;
    onTableRowAdd: () => void;
    onTableColAdd: () => void;
    onTableRowDel: () => void;
    onTableDelete: () => void;
    onUploadImage: () => void;
    onOpenGallery: () => void;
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
    onLineSpacing: (ls: DocLineSpacing) => void;
    onParaSpaceAfter: (px: number) => void;
    onHeaderText: (t: string) => void;
    onFooterText: (t: string) => void;
    onTogglePageNumbers: () => void;
    onInsertToc: () => void;
    onOpenFootnote: () => void;
    onDialect: (d: DialectCode) => void;
    onRunProofread: () => void;
    onOpenComment: () => void;
    onOpenDictionary: () => void;
    onOpenTranslate: () => void;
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
    dialect,
    showRuler,
    viewLayout,
    focusMode,
    leftSidebarOpen,
    rightInspectorOpen,
    onTabChange,
    onNewDoc,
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
    onOpenTablePicker,
    onTableStyle,
    onTableRowAdd,
    onTableColAdd,
    onTableRowDel,
    onTableDelete,
    onUploadImage,
    onOpenGallery,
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
    onLineSpacing,
    onParaSpaceAfter,
    onHeaderText,
    onFooterText,
    onTogglePageNumbers,
    onInsertToc,
    onOpenFootnote,
    onDialect,
    onRunProofread,
    onOpenComment,
    onOpenDictionary,
    onOpenTranslate,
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
        <select
          class="rsel inner-fill font-sel"
          value={fontFamily}
          onchange={(e) => onFontFamily((e.currentTarget as HTMLSelectElement).value)}
          title="Font family"
          aria-label="Font family"
        >
          <option value="Inter, system-ui, sans-serif">Inter / Calibri</option>
          <option value="Georgia, serif">Georgia</option>
          <option value="'Times New Roman', serif">Times New Roman</option>
          <option value="Arial, sans-serif">Arial</option>
          <option value="'Courier New', monospace">Courier New</option>
        </select>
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
        <label class="color-btn inner-fill" title="Text color">
          <span style="border-bottom: 2px solid {textColor};">A</span>
          <input type="color" value={textColor} oninput={(e) => onTextColor((e.currentTarget as HTMLInputElement).value)} />
        </label>
        <label class="color-btn inner-fill" title="Highlight color">
          <span style="background: {highlightColor}; color:#111; padding:0 3px; border-radius:3px;">ab</span>
          <input type="color" value={highlightColor} oninput={(e) => onHighlightColor((e.currentTarget as HTMLInputElement).value)} />
        </label>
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

      <!-- Editing -->
      <div class="rib-grp">
        <button type="button" class="rb ic inner-fill" onclick={onOpenFindReplace} title="Find & Replace (Ctrl+H)" aria-label="Find and Replace">⌕</button>
      </div>

    {:else if ribbonTab === 'insert'}
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onInsertPageBreak} title="Insert manual page break (Ctrl+Enter)">Page Break</button>
        <button type="button" class="rb inner-fill" onclick={onOpenTablePicker} title="Insert table">Table ▾</button>
        <button type="button" class="rb inner-fill" onclick={onUploadImage} title="Upload local image">Image</button>
        <button type="button" class="rb inner-fill" onclick={onOpenGallery} title="Insert from 3D Gallery">Gallery</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-grp">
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
        <label class="color-btn inner-fill" title="Page background color" aria-label="Page background color">
          <span style="display:inline-block;width:13px;height:13px;border-radius:3px;border:1px solid var(--muted);background:{pageColor};"></span>
          <input type="color" value={pageColor} oninput={(e) => onPageColor((e.currentTarget as HTMLInputElement).value)} />
        </label>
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
      </div>

    {:else if ribbonTab === 'references'}
      <div class="rib-grp">
        <button type="button" class="rb inner-fill" onclick={onInsertToc} title="Insert Table of Contents from headings">TOC</button>
        <button type="button" class="rb inner-fill" onclick={onOpenFootnote} title="Insert footnote">Footnote</button>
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
  .font-sel {
    max-width: 128px;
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
  .color-btn {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    cursor: pointer;
    color: var(--ink);
  }
  .color-btn input[type='color'] {
    position: absolute;
    inset: 0;
    opacity: 0;
    cursor: pointer;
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

<script module lang="ts">
  export type SlidesRibbonTab = 'file' | 'home' | 'insert' | 'design' | 'transitions' | 'slideshow';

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
  import type {
    ChartKind,
    DeckThemePreset,
    DeckThemeSpec,
    DialectCode,
    ShapeKind,
    SlideData,
    SlideElement,
    SlideTransition
  } from '../../lib/bridge';

  interface Props {
    ribbonTab: SlidesRibbonTab;
    activeSlide: SlideData | null;
    activeSlideIdx: number;
    selectedEl: SlideElement | null;
    selectedCount: number;
    hasClipboard: boolean;
    canUndo: boolean;
    canRedo: boolean;
    snapToGrid: boolean;
    showGuides: boolean;
    themePreset: DeckThemePreset;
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
    onToggleAddSlideMenu: (e: MouseEvent) => void;
    onDuplicateSlide: () => void;
    onApplyLayout: (preset: SlideLayoutPresetId) => void;
    onUndo: () => void;
    onRedo: () => void;
    onCopyEl: () => void;
    onPasteEl: () => void;
    onDuplicateEl: () => void;
    onUpdateEl: (patch: Partial<SlideElement>) => void;
    onArrange: (action: ArrangeAction) => void;
    onToggleSnap: () => void;
    onToggleGuides: () => void;
    onDeleteEl: () => void;
    onInsertTextBox: () => void;
    onInsertShape: (kind: ShapeKind) => void;
    onInsertSmartArt: (preset: 'process' | 'timeline' | 'matrix' | 'cards' | 'kpi') => void;
    onUploadImage: () => void;
    onOpenGallery: () => void;
    onInsertTable: () => void;
    onInsertChart: (kind: ChartKind) => void;
    onSelectTheme: (tk: DeckThemePreset) => void;
    onUpdateSlide: (patch: Partial<SlideData>, commit?: boolean) => void;
    onApplyDesignToAll: () => void;
    onApplyTransitionToAll: () => void;
    onPlayFromStart: () => void;
    onPlayFromCurrent: () => void;
    onChangeDialect: (d: DialectCode) => void;
  }

  let {
    ribbonTab,
    activeSlide,
    activeSlideIdx,
    selectedEl,
    selectedCount,
    hasClipboard,
    canUndo,
    canRedo,
    snapToGrid,
    showGuides,
    themePreset,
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
    onToggleAddSlideMenu,
    onDuplicateSlide,
    onApplyLayout,
    onUndo,
    onRedo,
    onCopyEl,
    onPasteEl,
    onDuplicateEl,
    onUpdateEl,
    onArrange,
    onToggleSnap,
    onToggleGuides,
    onDeleteEl,
    onInsertTextBox,
    onInsertShape,
    onInsertSmartArt,
    onUploadImage,
    onOpenGallery,
    onInsertTable,
    onInsertChart,
    onSelectTheme,
    onUpdateSlide,
    onApplyDesignToAll,
    onApplyTransitionToAll,
    onPlayFromStart,
    onPlayFromCurrent,
    onChangeDialect
  }: Props = $props();

  let fileNewExpanded = $state(true);

  type PopMenu = 'layout' | 'align' | 'layer' | 'shapes' | 'smartart' | 'charts' | null;
  let openMenu = $state<PopMenu>(null);
  let menuPos = $state({ x: 40, y: 120 });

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
    {#each (['file', 'home', 'insert', 'design', 'transitions', 'slideshow'] as const) as tabId}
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
        <button type="button" class="rb inner-fill" onclick={onPrintPdf} title="Print or save PDF handouts" aria-label="Print or save PDF">PDF / Print</button>
      </div>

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
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.bullets} onclick={() => onUpdateEl({ bullets: !selectedEl.bullets })} title="Toggle bullet list" aria-label="Bullets">•≡</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={(selectedEl.align || 'left') === 'left'} onclick={() => onUpdateEl({ align: 'left' })} title="Align Left" aria-label="Align Left">≡</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.align === 'center'} onclick={() => onUpdateEl({ align: 'center' })} title="Align Center" aria-label="Align Center">≣</button>
          <button type="button" class="rb ic inner-fill" class:active-pill={selectedEl.align === 'right'} onclick={() => onUpdateEl({ align: 'right' })} title="Align Right" aria-label="Align Right">⫤</button>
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
        {#if selectedEl}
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
          class:active-pill={openMenu === 'shapes'}
          onclick={(e) => toggleMenu('shapes', e, 280)}
          title="Insert Shape (Rect, Rounded, Circle, Arrow, Callout, Triangle, Diamond, Star, Pill, Line)"
          aria-label="Shapes gallery"
        >
          ▢ Shapes ▾
        </button>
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
        <button type="button" class="rb ic inner-fill" onclick={onOpenGallery} title="Insert from 3D Gallery" aria-label="Insert from 3D Gallery">🎨</button>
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
      </div>

    {:else if ribbonTab === 'design'}
      <div class="rib-group theme-swatches">
        {#each themeKeys as tk}
          {@const spec = themes[tk]}
          <button
            type="button"
            class="theme-chip inner-fill"
            class:active-pill={themePreset === tk}
            onclick={() => onSelectTheme(tk)}
            title="Apply {spec.name} theme"
          >
            <span class="chip-dot" style="background:{spec.bg}; border-color:{spec.accent};"></span>
            <span>{spec.name}</span>
          </button>
        {/each}
      </div>
      {#if activeSlide}
        <span class="rib-div"></span>
        <div class="rib-group">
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
          <button type="button" class="rb inner-fill" onclick={onApplyDesignToAll} title="Apply background, footer & slide numbers to all slides">Apply All</button>
          <label class="rib-chk" title="Show slide number">
            <input
              type="checkbox"
              checked={Boolean(activeSlide.show_slide_number)}
              onchange={(e) => onUpdateSlide({ show_slide_number: (e.currentTarget as HTMLInputElement).checked })}
            />
            #
          </label>
          <input
            type="text"
            class="rib-sel inner-fill"
            style="width:120px;"
            placeholder="Footer…"
            aria-label="Master footer"
            value={activeSlide.footer_text ?? ''}
            oninput={(e) => onUpdateSlide({ footer_text: (e.currentTarget as HTMLInputElement).value }, false)}
          />
        </div>
      {/if}

    {:else if ribbonTab === 'transitions'}
      {#if activeSlide}
        <div class="rib-group">
          {#each (['none', 'fade', 'slide', 'zoom'] as SlideTransition[]) as tr}
            <button
              type="button"
              class="rb inner-fill"
              class:active-pill={(activeSlide.transition || 'fade') === tr}
              onclick={() => onUpdateSlide({ transition: tr })}
            >
              {tr[0].toUpperCase() + tr.slice(1)}
            </button>
          {/each}
          <span class="rib-lbl">{activeSlide.transition_ms ?? 420}ms</span>
          <input
            type="range"
            min="150"
            max="1200"
            step="50"
            aria-label="Transition duration"
            value={activeSlide.transition_ms ?? 420}
            oninput={(e) =>
              onUpdateSlide({ transition_ms: Number((e.currentTarget as HTMLInputElement).value) }, false)}
          />
          <button type="button" class="rb inner-fill" onclick={onApplyTransitionToAll} title="Apply transition to all slides">Apply All</button>
        </div>
      {/if}

    {:else}
      <div class="rib-group">
        <button type="button" class="orange-pop-cta rail-cta" onclick={onPlayFromStart} title="Start presentation from Slide 1">▶ From Start</button>
        <button type="button" class="rb inner-fill" onclick={onPlayFromCurrent} title="Start presentation from Slide {activeSlideIdx + 1}">▶ Slide {activeSlideIdx + 1}</button>
      </div>
      <span class="rib-div"></span>
      <div class="rib-group">
        <button type="button" class="rb ic inner-fill" onclick={onImportPptx} title="Import .pptx" aria-label="Import .pptx">📥</button>
        <button type="button" class="rb ic inner-fill" onclick={onExportPptx} title="Export .pptx" aria-label="Export .pptx">📤</button>
        <button type="button" class="rb ic inner-fill" onclick={onPrintPdf} title="Print / PDF Handouts" aria-label="Print or PDF Handouts">🖨</button>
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

<!-- Popover Dropdowns (viewport-clamped, never clipped by ribbon overflow) -->
{#if openMenu}
  <div class="pop-backdrop" role="presentation" onclick={() => (openMenu = null)}></div>
  <div class="pop-panel aerogel-rain" style="left:{menuPos.x}px; top:{menuPos.y}px;" role="menu">
    {#if openMenu === 'layout'}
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
              onInsertShape(sh.kind);
              openMenu = null;
            }}
          >
            <span class="sh-ic">{sh.icon}</span>
            <small>{sh.label}</small>
          </button>
        {/each}
      </div>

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
    gap: 8px;
    padding: 6px 10px;
    overflow-x: auto;
    min-height: 42px;
  }
  .rib-group {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .rib-div {
    width: 1px;
    height: 22px;
    background: rgba(var(--accent-rgb), 0.22);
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
  .rib-chk {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .theme-swatches {
    gap: 5px;
  }
  .theme-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
  }
  .chip-dot {
    width: 11px;
    height: 11px;
    border-radius: 50%;
    border: 2px solid;
  }
  .rail-cta {
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 600;
  }

  /* Dropdown Popovers */
  .pop-backdrop {
    position: fixed;
    inset: 0;
    z-index: 998;
  }
  .pop-panel {
    position: fixed;
    z-index: 999;
    padding: 9px;
    border-radius: 12px;
    min-width: 185px;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.36);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    display: flex;
    flex-direction: column;
    gap: 6px;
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
</style>
